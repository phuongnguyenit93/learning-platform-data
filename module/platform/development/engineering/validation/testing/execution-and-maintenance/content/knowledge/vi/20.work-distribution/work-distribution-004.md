# Bảo đảm test không bị bỏ sót hoặc chạy trùng ngoài chủ đích

Khi một test suite được chia cho nhiều worker, shard hoặc pipeline, hệ thống phải trả lời được ba câu hỏi: test nào cần chạy, worker nào chịu trách nhiệm chạy test đó và kết quả nào chứng minh test đã hoàn tất. Nếu danh sách test thay đổi giữa bước lập kế hoạch và bước thực thi, worker bị mất kết nối, job bị hủy hoặc runner tự retry, một số test có thể không chạy lần nào hoặc chạy nhiều lần ngoài dự kiến.

Phân phối công việc đáng tin cậy bắt đầu từ một inventory có định danh ổn định, tạo manifest cho từng lần chạy, chia manifest thành các shard có thể tái lập và đối chiếu kết quả sau khi mọi worker kết thúc. Cần phân biệt **một test được lên lịch**, **một lần thực thi**, **một attempt** và **một lần chạy lại có chủ đích**. Nếu gộp các khái niệm này thành một trạng thái Pass/Fail duy nhất, hệ thống khó phát hiện test bị bỏ sót, attempt bị chồng lấn hoặc failure đầu tiên bị che bởi lần retry sau.

Bài viết trình bày cách tổ chức inventory, selection, sharding, worker assignment, lease, retry, report aggregation và reconciliation để mỗi test được thực hiện đúng số lần theo policy trong CI/CD.

## 1. Mục tiêu và semantics của phân phối công việc

Phân phối công việc là quá trình chuyển một tập test đã được chọn thành các đơn vị thực thi có owner, lịch sử và kết quả truy vết được. Mục tiêu không đơn thuần là chia đều số lượng test cho worker.

Một hệ thống phân phối cần bảo đảm:

- Mọi test được yêu cầu chạy đều xuất hiện trong kế hoạch.
- Mỗi đơn vị thực thi có một định danh duy nhất trong phạm vi run và cấu hình.
- Mỗi đơn vị có worker hoặc shard chịu trách nhiệm.
- Việc claim, bắt đầu, hoàn tất và retry được ghi nhận.
- Worker lỗi không khiến công việc biến mất khỏi hàng đợi.
- Chạy lại có chủ đích không bị nhầm thành duplicate ngoài ý muốn.
- Kết quả cuối chỉ được công bố khi đã đối chiếu đủ kế hoạch với kết quả.

### 1.1. Phân biệt test, execution và attempt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Test case | Một trường hợp kiểm thử logic trong inventory. | OrderServiceTest creates order. |
| Execution unit | Một test case cần chạy trong một cấu hình cụ thể. | Test đó trên JDK 21 và PostgreSQL 16. |
| Attempt | Một lần thực hiện execution unit. | Lần đầu, retry lần 1, retry lần 2. |
| Run | Một lượt CI hoặc một đợt kiểm thử có manifest riêng. | Pipeline cho commit cụ thể. |
| Rerun | Một lượt chạy lại được yêu cầu sau đó. | Chạy lại failed tests từ run trước. |

Một test case có thể cần nhiều execution unit khi chạy trên nhiều browser, JDK, database engine hoặc locale. Vì vậy không thể chỉ dùng tên method làm khóa duy nhất cho toàn bộ hệ thống.

### 1.2. Định nghĩa “không chạy trùng”

Không phải mọi lần chạy cùng test ID đều là duplicate. Chạy trên hai browser khác nhau là hai execution unit hợp lệ; chạy lại sau một failure theo retry policy là attempt khác; chạy lại failed subset theo yêu cầu người vận hành là một rerun mới.

Duplicate ngoài chủ đích xảy ra khi cùng một execution unit trong cùng một run/configuration bị nhiều worker thực hiện đồng thời hoặc bị lập kế hoạch lặp ngoài policy.

## 2. Xây dựng test inventory đầy đủ

Inventory là danh sách chuẩn các test mà hệ thống có thể lựa chọn. Nếu inventory không đầy đủ, sharding chính xác vẫn có thể bỏ sót test.

### 2.1. Nguồn inventory

Tùy framework, inventory có thể được lấy từ:

- JUnit Platform test discovery.
- TestNG suite hoặc XML configuration.
- Build tool test task và include/exclude patterns.
- Browser test registry.
- Contract test catalog.
- Test metadata do nhóm quản lý.
- Generated hoặc parameterized test discovery.

Nên có một bước discovery rõ ràng trước khi phân phối. Không nên để mỗi worker tự khám phá test theo môi trường riêng nếu kết quả discovery có thể khác nhau.

### 2.2. Định danh test ổn định

Một test ID nên được tạo từ các thành phần đủ để phân biệt test logic:

- Module hoặc project.
- Test suite/class.
- Test method hoặc test case name.
- Parameterized arguments hoặc dynamic test identifier.
- Phiên bản test discovery/schema nếu cần.

Không nên dựa vào số thứ tự test trong output vì thứ tự có thể thay đổi theo runtime hoặc framework. Với parameterized test, mỗi invocation cần identity riêng nếu chúng là các trường hợp độc lập.

Ví dụ một test ID có thể là:

~~~text
module=orders
suite=OrderServiceTest
case=creates-order
parameters=currency:VND,channel:web
~~~

Định danh nên chuẩn hóa cách viết và encoding trước khi hash. Nếu tên method đổi, hệ thống cần coi đó là identity mới hoặc có mapping migration được quản lý.

### 2.3. Execution key cần bao gồm cấu hình

Execution key có thể được hình thành từ:

~~~text
executionKey = hash(
    runId,
    testId,
    targetConfiguration
)
~~~

Target configuration có thể gồm JDK, OS, browser, database version, locale, feature profile hoặc môi trường khác mà test được yêu cầu chạy trên đó.

Không đưa worker ID vào execution key vì worker có thể thay đổi khi task được claim lại. Worker là owner tạm thời; execution identity phải ổn định qua việc reassignment.

### 2.4. Ghi lại inventory version

Lưu commit SHA, build ID, test discovery version, framework version và manifest hash. Khi một test bị bỏ sót, nhóm cần biết inventory được tạo từ source tree nào và discovery đã áp dụng filter nào.

## 3. Discovery và đối chiếu số lượng test

Discovery phải tạo được danh sách test có thể kiểm tra trước khi chạy.

### 3.1. Đếm theo nhiều cấp

Theo dõi ít nhất:

- Số test case được phát hiện.
- Số parameterized invocation.
- Số execution unit sau khi nhân với matrix cấu hình.
- Số test bị loại theo filter.
- Số test disabled/ignored.
- Số test bị skip do điều kiện runtime.
- Số test được lập kế hoạch.

Không so sánh trực tiếp số method với số execution unit nếu suite có parameterized hoặc dynamic test.

### 3.2. Phân biệt excluded, disabled và skipped

| Trạng thái | Ý nghĩa | Cách ghi nhận |
|---|---|---|
| Excluded | Không được chọn theo policy/filter. | Ghi filter và lý do. |
| Disabled/ignored | Test được inventory biết đến nhưng bị vô hiệu hóa. | Ghi annotation/config và owner. |
| Skipped | Đã được phát hiện hoặc bắt đầu nhưng điều kiện runtime khiến không chạy. | Ghi reason và phase. |
| Planned | Có trong manifest cần chạy. | Phải có execution result cuối. |
| Completed | Đã kết thúc bằng Pass/Fail hoặc trạng thái terminal được định nghĩa. | Đối chiếu attempt và report. |

Không coi test disabled hoặc excluded là “đã chạy”. Báo cáo cần tách chúng để không làm sai tỷ lệ coverage.

### 3.3. Discovery thất bại phải fail closed

Nếu test discovery không hoàn tất, manifest bị lỗi parse hoặc test count giảm bất thường, pipeline nên dừng ở trạng thái planning failure thay vì tiếp tục với danh sách thiếu.

Có thể đặt ngưỡng cảnh báo khi số test giảm mạnh so với baseline, nhưng không tự động bỏ qua các thay đổi hợp lệ. Khi số lượng giảm, cần có diff giải thích: test bị xóa, đổi tên, disable hay filter mới.

## 4. Tạo selection manifest cho mỗi run

Manifest là hợp đồng giữa bộ lập kế hoạch, worker và bộ tổng hợp kết quả. Nó xác định chính xác execution unit nào phải được chạy.

### 4.1. Thành phần của manifest

Một manifest nên lưu:

- Run ID và commit SHA.
- Thời điểm tạo và phiên bản generator.
- Test inventory version.
- Selection rule và include/exclude filter.
- Execution unit ID và target configuration.
- Shard assignment.
- Test metadata như tag, owner, estimated duration.
- Manifest checksum/hash.
- Số lượng expected execution unit.

Ví dụ rút gọn:

~~~yaml
runId: ci-8421
commit: 9a1b2c3
selection:
  suite: regression
  includeTags:
    - api
    - database
  excludeTags:
    - manual
expectedExecutions: 3
executions:
  - id: orders.create.vnd.jdk21
    testId: orders.create
    target: jdk21-postgres16
    shard: 0
  - id: orders.cancel.vnd.jdk21
    testId: orders.cancel
    target: jdk21-postgres16
    shard: 1
  - id: users.permissions.jdk21
    testId: users.permissions
    target: jdk21-postgres16
    shard: 1
~~~

Đây là cấu trúc minh họa; schema thực tế cần được version hóa và validate.

### 4.2. Manifest phải bất biến sau khi bắt đầu chạy

Khi worker đã nhận manifest, không thay đổi âm thầm danh sách execution unit. Nếu cần thêm test hoặc đổi target configuration, tạo manifest revision hoặc run mới có liên kết tới run gốc.

Manifest bất biến giúp phân biệt test bị bỏ sót với test được thêm sau thời điểm lập kế hoạch.

### 4.3. Kiểm tra manifest trước khi dispatch

Trước khi khởi chạy worker, xác minh:

- Mỗi execution ID là duy nhất.
- Mỗi execution trỏ tới test ID hợp lệ.
- Target configuration tồn tại.
- Mọi execution được gán đúng một shard hoặc queue.
- Tổng số execution theo shard bằng expected total.
- Không có execution nào nằm ngoài selection rule.

Nếu kiểm tra không đạt, dừng ở bước planning.

## 5. Chọn test và tránh bỏ sót do filter

Test selection giúp giảm thời gian CI, nhưng filter sai có thể loại nhầm regression quan trọng.

### 5.1. Kết hợp suite, tag và impact analysis

Có thể chọn test theo:

- Suite: smoke, component, integration, regression.
- Tag: api, database, ui, security, slow.
- Changed component: test có liên quan tới file hoặc module thay đổi.
- Dependency graph: test bao phủ service, schema hoặc contract bị ảnh hưởng.
- Risk policy: test bắt buộc theo mức độ rủi ro.

Không nên chỉ dựa trên file path trực tiếp nếu thay đổi có ảnh hưởng xuyên module.

### 5.2. Impact analysis cần fallback an toàn

Nếu dependency map thiếu, stale hoặc không phân tích được thay đổi, chạy suite rộng hơn hoặc toàn bộ suite liên quan. Không diễn giải “không tìm thấy test liên quan” thành “không có test cần chạy” khi dữ liệu mapping không đáng tin.

### 5.3. Lưu lý do chọn và loại test

Mỗi test được chọn hoặc loại nên có reason code như matched tag, changed dependency, mandatory suite, excluded by policy hoặc disabled. Điều này giúp review selection mà không phải suy luận từ log build dài.

### 5.4. Bảo vệ test bắt buộc

Một số test quan trọng cần luôn được đưa vào run theo policy, chẳng hạn smoke test sau deploy hoặc contract test cho API trọng yếu. Không để filter theo changed files vô tình loại những test bắt buộc này.

## 6. Chia shard deterministic

Sharding chia tập execution unit thành các nhóm để chạy song song. Tính deterministic nghĩa là cùng manifest, thuật toán và số shard tạo ra cùng assignment.

### 6.1. Hash-based sharding

Một cách đơn giản là hash execution ID rồi lấy modulo số shard:

~~~text
shardIndex = stableHash(executionId) modulo shardCount
~~~

Ưu điểm là dễ tái lập và không cần central scheduler. Tuy nhiên, thay đổi shardCount có thể làm nhiều test chuyển shard; thêm test không làm thay đổi assignment của các test hiện có nếu shardCount giữ nguyên.

Dùng stable hash được chỉ định rõ, không dùng hash phụ thuộc process/runtime hoặc random seed không được lưu.

### 6.2. Round-robin

Sắp xếp execution unit theo thứ tự ổn định rồi phân lần lượt vào shard 0, 1, 2, ... Cách này đơn giản nhưng cân bằng thời gian không tốt nếu test có duration khác nhau.

Thứ tự sắp xếp phải ổn định và manifest phải ghi lại assignment.

### 6.3. Duration-aware balancing

Dùng thời gian lịch sử để ước lượng duration rồi phân test dài trước vào shard đang có tổng thời gian ước lượng thấp nhất. Đây là cách giảm makespan nhưng assignment có thể thay đổi khi duration history được cập nhật.

Để tái lập, lưu snapshot duration estimate và thuật toán trong manifest; không tính lại giữa các worker.

### 6.4. Consistent hashing và thay đổi số worker

Consistent hashing giảm số assignment thay đổi khi thêm/bớt worker. Nó hữu ích cho hệ thống phân phối động, nhưng vẫn cần manifest hoặc mapping version để có thể đối chiếu.

Không trộn thuật toán shard khác nhau giữa các worker trong cùng run.

## 7. Cân bằng tải mà vẫn giữ tính đầy đủ

Chia đều số lượng test không đồng nghĩa chia đều thời gian. Một shard có vài UI test dài có thể chạy lâu hơn shard chứa nhiều unit test nhanh.

### 7.1. Ước lượng duration

Có thể dùng median hoặc percentile duration của các lần chạy gần nhất theo test ID và target configuration. Tránh để một lần chạy bất thường quyết định toàn bộ assignment.

Nếu không có lịch sử, dùng weight mặc định theo category hoặc phân phối round-robin cho đến khi có dữ liệu.

### 7.2. Giữ lại test chưa có lịch sử

Test mới phải được đưa vào manifest dù chưa có duration estimate. Gán weight mặc định và cập nhật lịch sử sau khi chạy.

Không loại test mới vì scheduler chưa biết thời gian chạy.

### 7.3. Work stealing

Trong queue động, worker rảnh có thể claim task chưa được worker khác giữ lease. Điều này cải thiện sử dụng tài nguyên.

Work stealing chỉ an toàn khi claim nguyên tử và lease được quản lý. Không để hai worker cùng tin rằng họ sở hữu một task đang hoạt động.

## 8. Worker assignment và ownership

Mỗi execution unit cần có owner tại một thời điểm, cùng lịch sử owner trước đó.

### 8.1. Fixed shard và dynamic queue

| Mô hình | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Fixed shard | Mỗi worker nhận một shard đã xác định trước. | CI matrix đơn giản, dễ replay. |
| Dynamic queue | Worker claim từng task khi sẵn sàng. | Duration chênh lệch lớn, cần work stealing. |
| Hybrid | Manifest chia thành nhóm, worker claim task trong nhóm. | Suite lớn, cần cân bằng và audit. |

Fixed shard dễ đối chiếu nhưng worker chậm có thể kéo dài toàn run. Dynamic queue cân bằng tốt hơn nhưng cần cơ chế claim, lease, heartbeat và fencing.

### 8.2. Ownership phải được ghi nhận

Mỗi claim nên lưu:

- Execution ID.
- Run ID.
- Worker ID.
- Claim timestamp.
- Lease expiration.
- Attempt number.
- Fencing token hoặc claim version.
- Worker heartbeat gần nhất.

Không chỉ ghi tên shard trong log; cần biết worker nào thực sự nhận và thực thi task.

### 8.3. Một execution không được claim đồng thời

Claim cần là thao tác nguyên tử. Nếu hai worker đọc cùng trạng thái PENDING rồi cùng cập nhật thành RUNNING, có thể tạo duplicate execution.

Dùng atomic compare-and-set, transaction hoặc queue visibility/claim primitive phù hợp. Kiểm tra uniqueness constraint trên active claim nếu hệ thống lưu trong database.

## 9. Lease, heartbeat và worker failure

Lease là quyền sở hữu có thời hạn. Worker cần gia hạn lease khi vẫn thực hiện task.

### 9.1. Vì sao cần lease?

Worker có thể bị kill, mất kết nối hoặc treo. Nếu ownership không hết hạn, task có thể mắc kẹt mãi ở RUNNING. Lease cho phép scheduler thu hồi task sau một khoảng thời gian không có heartbeat.

### 9.2. Heartbeat

Worker gửi heartbeat theo chu kỳ nhỏ hơn lease duration. Heartbeat nên mang execution ID, attempt ID, worker ID và fencing token.

Scheduler cần phân biệt worker đang bận nhưng vẫn sống với worker đã mất kết nối. Lease duration cần cân bằng giữa tốc độ phát hiện lỗi và nguy cơ reclaim nhầm worker đang chạy chậm.

### 9.3. Fencing token chống worker cũ ghi kết quả muộn

Khi task được claim lại, scheduler cấp fencing token tăng dần. Result writer chỉ chấp nhận kết quả có token hiện hành.

Nếu worker cũ hồi phục sau khi lease hết hạn, nó không được phép ghi đè kết quả của worker mới. Chỉ kiểm tra worker ID là chưa đủ vì cùng worker process có thể restart hoặc task được chuyển owner.

### 9.4. Reclaim cần xác minh attempt cũ

Lease hết hạn không chứng minh process cũ đã dừng. Trước khi khởi chạy attempt mới, hệ thống nên kiểm tra heartbeat, job/container state hoặc cancellation status. Nếu không thể xác nhận, đánh dấu trạng thái uncertain và dùng isolation/idempotency để giảm tác động khi hai attempt chồng lấn.

## 10. At-most-once, at-least-once và giới hạn exactly-once

Cách queue giao task ảnh hưởng trực tiếp đến khả năng bỏ sót hoặc chạy trùng.

| Delivery semantics | Hành vi | Rủi ro |
|---|---|---|
| At-most-once | Task được giao tối đa một lần. | Worker chết sau khi nhận có thể làm task mất. |
| At-least-once | Task được giao lại cho tới khi được xác nhận. | Task có thể chạy nhiều lần nếu worker chết trước khi ack. |
| Exactly-once effect | Side effect cuối cùng chỉ xảy ra một lần theo một phạm vi được bảo đảm. | Cần transaction/idempotency/deduplication; không tự có chỉ nhờ queue. |

Trong thực tế, queue thường chọn at-least-once để tránh mất task. Với test execution, duplicate attempt có thể chấp nhận được nếu được ghi nhận, cô lập dữ liệu và không làm sai kết quả cuối.

Không nên tuyên bố exactly-once execution chỉ vì queue có acknowledgement. Worker có thể hoàn tất test rồi chết trước khi gửi result; scheduler không biết test đã chạy hay chưa. Muốn bảo đảm effect, cần idempotent setup/cleanup và một result ledger có quy tắc chấp nhận kết quả.

## 11. Retry, rerun và duplicate có chủ đích

Retry là attempt khác của cùng execution unit trong cùng run theo policy. Rerun là một yêu cầu chạy lại mới, thường tạo run hoặc rerun ID riêng.

### 11.1. Giữ lịch sử từng attempt

Một record execution có thể có nhiều attempt:

~~~text
runId: ci-8421
executionId: orders.create.jdk21
attempts:
  - attempt: 1
    worker: worker-2
    outcome: TIMEOUT
  - attempt: 2
    worker: worker-4
    outcome: PASSED
finalOutcome: FLAKY_PASSED
~~~

Không ghi đè attempt 1 thành Pass. Kết quả cuối có thể là PASSED_AFTER_RETRY hoặc FLAKY_PASSED theo taxonomy của hệ thống.

### 11.2. Retry chỉ khi được policy cho phép

Ví dụ có thể retry một lần với infrastructure failure đã xác định. Assertion failure hoặc data corruption cần được giữ nguyên để điều tra, không tự động chạy lại như một thao tác làm sạch báo cáo.

### 11.3. Rerun failed subset

Khi người vận hành yêu cầu rerun failed tests, tạo run ID mới có parentRunId trỏ về run gốc. Manifest rerun chứa chính xác failed/selected execution unit và lý do rerun.

Không sửa manifest cũ hoặc thay kết quả run cũ bằng kết quả rerun.

### 11.4. Chống attempt chồng lấn

Nếu attempt 1 timeout nhưng process chưa dừng, attempt 2 có thể chạy cùng lúc. Dùng cancellation, fencing token và resource namespace riêng theo attempt. Nếu test có side effect bên ngoài, cần idempotency hoặc kiểm tra trạng thái trước khi khởi động attempt mới.

## 12. Dynamic, parameterized và generated tests

Test được tạo lúc runtime làm inventory khó ổn định hơn.

### 12.1. Parameterized tests

Mỗi bộ tham số cần identity riêng. Nếu framework chỉ xuất hiện một method nhưng tạo nhiều invocation, manifest phải ghi đủ từng invocation hoặc ghi rõ một execution unit bao gồm toàn bộ invocation.

Không dùng index phụ thuộc thứ tự dữ liệu nếu thứ tự có thể thay đổi. Ưu tiên tham số có khóa nghiệp vụ ổn định hoặc hash canonical của input.

### 12.2. Dynamic tests

Dynamic test có thể được tạo sau khi parent test bắt đầu chạy. Nếu scheduler chỉ biết parent ID, report cần chứa child IDs thực tế và số lượng dự kiến hoặc quy tắc sinh.

Nếu cần chia child test cho nhiều worker, phải có discovery phase riêng để materialize danh sách child trước khi dispatch.

### 12.3. Generated tests và property-based tests

Property-based test có thể tạo nhiều case dựa trên seed và shrinking. Lưu seed, property ID, iteration budget và shrunk counterexample để replay.

Một property test method có thể được coi là một execution unit với nhiều generated case nội bộ, nhưng report phải thể hiện số case đã chạy và case nào fail. Nếu chia từng generated case thành task, identity cần bao gồm seed và case input.

### 12.4. Discovery khác nhau giữa worker là dấu hiệu lỗi

Nếu mỗi worker tự generate danh sách khác nhau do random seed, environment hoặc dữ liệu ngoài, manifest không còn là nguồn chuẩn. Hãy tạo inventory tập trung hoặc cố định generator seed và ghi snapshot.

## 13. CI matrix, cancellation và partial run

CI có thể chạy cùng test trên nhiều cấu hình. Mỗi cấu hình là một chiều thực thi cần được tính vào expected inventory.

### 13.1. Matrix dimension

Ví dụ matrix gồm:

- JDK 17 và 21.
- PostgreSQL 15 và 16.
- Chromium và Firefox.
- Locale vi-VN và en-US.

Nếu test cần chạy trên mọi tổ hợp, expected execution count là số test được chọn nhân với số tổ hợp hợp lệ. Nếu có exclude combination, manifest phải ghi rõ.

### 13.2. Fail-fast và cancel

Fail-fast có thể hủy các shard còn lại khi một shard fail. Điều đó tiết kiệm thời gian nhưng khiến run chưa hoàn tất. Report cuối phải ghi CANCELLED/NOT_STARTED cho execution unit chưa chạy, không đánh dấu chúng là Pass hoặc bỏ khỏi denominator.

### 13.3. Partial run

Khi pipeline bị hủy, mất runner hoặc hết quota, run cần trạng thái PARTIAL/INCOMPLETE. Có thể tạo rerun cho phần chưa hoàn tất, nhưng phải liên kết với run gốc và giữ lịch sử.

### 13.4. Matrix expansion cần được snapshot

Không tính lại matrix trong mỗi job bằng biến môi trường có thể thay đổi. Lưu danh sách combination trong manifest để tất cả worker dùng cùng một tập.

## 14. Result aggregation và reconciliation

Kết quả từ worker cần được tổng hợp theo execution ID và attempt ID. Không chỉ ghép JUnit XML theo tên class vì nhiều shard có thể có cùng class/method.

### 14.1. Các tập cần đối chiếu

Đặt:

- E: execution units được kỳ vọng trong manifest.
- A: execution units đã được claim.
- S: execution units đã bắt đầu.
- C: execution units có kết quả terminal hợp lệ.
- X: execution units được loại hoặc skip theo lý do được chấp thuận.

Khi run hoàn tất, mọi phần tử của E phải thuộc một trạng thái terminal hoặc trạng thái ngoại lệ đã được ghi nhận. Các execution chưa có result là missing, không được mặc định Pass.

### 14.2. Kiểm tra duplicate

Với mỗi execution ID, kiểm tra:

- Có bao nhiêu claim active.
- Có bao nhiêu attempt.
- Có attempt nào overlap thời gian không.
- Kết quả nào được chấp nhận theo fencing token.
- Duplicate có phải retry/rerun được policy cho phép không.

Hai report cùng test name nhưng khác target configuration không phải duplicate. Khóa đối chiếu phải bao gồm execution identity.

### 14.3. Quy tắc kết quả cuối

Một execution có thể có trạng thái:

- PASSED.
- FAILED.
- FLAKY_PASSED.
- SKIPPED_WITH_REASON.
- CANCELLED.
- NOT_STARTED.
- LOST/UNKNOWN.
- BLOCKED_BY_SETUP.

Chỉ trạng thái được định nghĩa là hoàn tất thành công mới được tính Pass. LOST/UNKNOWN hoặc missing result cần điều tra hoặc rerun theo policy.

### 14.4. Kiểm tra tổng số

Đối chiếu expected, assigned, started, completed, skipped, cancelled và missing. Tổng các trạng thái phải giải thích được toàn bộ execution units trong manifest. Nếu số result lớn hơn expected, tìm duplicate hoặc execution ngoài manifest.

## 15. Bảo vệ dữ liệu và tài nguyên khi chạy phân tán

Ngay cả khi scheduler không dispatch trùng, test có thể tạo dữ liệu trùng hoặc xung đột tài nguyên do các execution unit khác nhau chạy song song.

### 15.1. Namespace theo run, execution và attempt

Dùng namespace riêng cho database record, tenant, file, queue, bucket prefix hoặc browser context. Có thể hình thành từ run ID và execution ID; thêm attempt ID nếu các attempt có thể chồng lấn.

Không dùng một email, order number hoặc file path cố định cho mọi worker.

### 15.2. Idempotent fixture và cleanup

Setup có thể được gọi lại khi worker retry. Fixture nên có key xác định và hành vi create-or-verify khi phù hợp. Cleanup chỉ xóa resource thuộc execution hiện tại.

Nếu test cần kiểm tra duplicate behavior, dữ liệu fixture phải được thiết kế để kiểm tra side effect lặp mà không gây ảnh hưởng hệ thống dùng chung.

### 15.3. Shared environment cần giới hạn concurrency

Một môi trường integration dùng chung có thể bị quá tải khi mọi shard chạy cùng lúc. Giới hạn concurrency theo database connection, browser capacity, API rate limit hoặc test data domain.

Scheduler nên hỗ trợ resource constraint hoặc semaphore khi một số test không thể chạy song song an toàn.

### 15.4. Test cần chạy độc quyền

Một số test thay global configuration, migration schema hoặc reset shared service. Gắn metadata exclusive/resource lock để scheduler chạy chúng tuần tự hoặc trong environment riêng.

Không dựa vào tên test để đoán test nào cần độc quyền; ownership và resource requirement cần được khai báo.

## 16. Phát hiện và xử lý test bị bỏ sót

Missing test có thể phát sinh từ discovery, filter, sharding, dispatch, worker crash hoặc report aggregation.

### 16.1. Chẩn đoán theo pipeline

~~~text
Source tests
    |
    v
Discovery inventory
    |
    v
Selection manifest
    |
    v
Shard assignment
    |
    v
Worker claim and execute
    |
    v
Attempt result store
    |
    v
Aggregation and reconciliation
    |
    v
Final run status
~~~

Nếu test không có trong inventory, điều tra discovery/build configuration. Nếu có trong manifest nhưng không được assign, lỗi planner. Nếu được assign nhưng không claim, lỗi dispatch. Nếu đã start nhưng không có result, điều tra worker crash, timeout hoặc result upload.

### 16.2. Missing result không phải skipped hợp lệ

Một test bị worker mất tích không tương đương test bị skip có reason. Dùng trạng thái LOST hoặc MISSING_RESULT để buộc điều tra.

### 16.3. So sánh với baseline

Theo dõi test inventory count, execution count theo suite/tag và số disabled/excluded. Khi có biến động lớn, yêu cầu review hoặc reason code. Baseline chỉ là tín hiệu phát hiện thay đổi, không thay thế manifest của run hiện tại.

### 16.4. Xác minh artifact của từng shard

Mỗi shard nên upload report có run ID, shard ID, manifest hash và danh sách execution ID. Nếu artifact thiếu hoặc hash không khớp, aggregation không nên âm thầm bỏ qua shard.

## 17. Ví dụ quy trình phân phối và đối chiếu

Giả sử một regression suite có 120 test method. Trong đó, 10 method là parameterized và mỗi method tạo 5 invocation. Sau discovery, inventory có 110 test thường cộng 50 invocation, tổng cộng 160 execution unit cho một target configuration. Matrix chạy trên hai JDK nên manifest có 320 execution units nếu mọi trường hợp đều áp dụng cho cả hai JDK.

Quy trình:

1. Discovery tạo inventory và định danh từng invocation.
2. Selection áp dụng suite/tag/impact policy và ghi lý do.
3. Matrix expansion tạo execution unit cho từng target.
4. Planner tạo manifest bất biến, tính checksum và expected count.
5. Sharder phân 320 unit vào 8 shard theo duration estimate đã snapshot.
6. Worker claim task bằng thao tác nguyên tử và nhận lease/fencing token.
7. Worker ghi attempt start, heartbeat và kết quả theo execution ID.
8. Nếu worker mất kết nối, scheduler chờ lease hết hạn, kiểm tra attempt cũ rồi reclaim theo policy.
9. Result aggregator thu report của tất cả shard và kiểm tra manifest hash.
10. Reconciliation xác minh 320 execution units đều có terminal outcome hoặc reason hợp lệ.
11. Nếu 2 execution thiếu result, run được đánh dấu INCOMPLETE; chỉ tạo rerun cho đúng 2 unit đó trong run mới liên kết với run gốc.

Không dùng số lượng test method trong IDE để đối chiếu với 320 execution units. Phải so cùng cấp identity và cùng target configuration.

## 18. Checklist vận hành

### Trước khi chạy

- [ ] Discovery hoàn tất và inventory có version.
- [ ] Test ID ổn định, parameterized/dynamic identity được xác định.
- [ ] Selection manifest lưu include/exclude rule và lý do.
- [ ] Execution identity bao gồm target configuration.
- [ ] Manifest có expected count, checksum và commit SHA.
- [ ] Shard assignment deterministic hoặc được snapshot.
- [ ] Mỗi execution unit được gán đúng một shard/queue.
- [ ] Resource requirement và exclusive test được khai báo.
- [ ] Worker concurrency phù hợp capacity của môi trường.

### Trong khi chạy

- [ ] Claim là thao tác nguyên tử.
- [ ] Lease và heartbeat được theo dõi.
- [ ] Fencing token ngăn worker cũ ghi kết quả muộn.
- [ ] Attempt ID tách biệt với execution ID.
- [ ] Retry dùng đúng policy và giữ lịch sử attempt.
- [ ] Cancellation không bị ghi thành Pass.
- [ ] Mỗi worker upload artifact có run/shard/manifest identity.
- [ ] Resource namespace tách biệt theo execution/attempt.

### Sau khi chạy

- [ ] Report của mọi shard đã được thu nhận.
- [ ] Manifest hash trong report khớp run.
- [ ] Expected, assigned, started và completed được đối chiếu.
- [ ] Missing result, duplicate claim và overlapping attempt được phát hiện.
- [ ] Skipped/excluded/disabled có reason riêng.
- [ ] Failure đầu tiên vẫn được lưu sau retry.
- [ ] Rerun có run ID riêng và liên kết run gốc.
- [ ] Run chỉ được đánh dấu complete khi mọi execution có outcome giải thích được.
- [ ] Test inventory thay đổi bất thường có review và owner.

## Kết luận

Muốn không bỏ sót hoặc chạy trùng test ngoài chủ đích, cần một nguồn inventory thống nhất, test identity ổn định và manifest bất biến cho từng run. Sharding phải deterministic hoặc lưu lại assignment; worker claim cần nguyên tử; lease, heartbeat và fencing token giúp phục hồi khi worker lỗi mà không để kết quả cũ ghi đè kết quả mới.

Retry và rerun phải có attempt/run identity riêng, còn result aggregation phải đối chiếu toàn bộ expected execution units với kết quả thực tế. Khi mọi test được giải thích bằng trạng thái planned, started, completed, skipped, cancelled hoặc missing, nhóm có thể phát hiện chính xác test bị mất, duplicate ngoài policy và các run chưa hoàn tất, từ đó giữ CI/CD có thể tái lập và truy vết.
