# Phân loại lỗi sản phẩm, lỗi test, lỗi dữ liệu và lỗi hạ tầng

Một test thất bại chỉ cho biết kết quả quan sát không khớp với điều kiện mong đợi. Nó chưa tự nói nguyên nhân nằm ở sản phẩm, test, dữ liệu hay môi trường chạy. Cùng một biểu hiện như HTTP 500, element không xuất hiện hoặc truy vấn trả về rỗng có thể bắt nguồn từ nhiều lớp khác nhau. Nếu phân loại vội theo exception cuối cùng hoặc theo nơi lỗi được phát hiện, nhóm dễ tạo defect sai owner, sửa nhầm test hoặc bỏ qua lỗi sản phẩm thật.

Phân tích thất bại cần bắt đầu từ bằng chứng và trình tự thực thi. Mục tiêu là xác định **điều gì đã xảy ra, điều kiện nào tạo ra nó, lớp nào chịu trách nhiệm và có thể tái hiện bằng cách nào**. Bốn nhóm chính là lỗi sản phẩm, lỗi test, lỗi dữ liệu và lỗi hạ tầng. Chúng có thể cùng xuất hiện trong một lần chạy; vì vậy cần ghi nguyên nhân chính, yếu tố góp phần và mức độ chắc chắn thay vì ép mọi failure vào một nhãn duy nhất.

Bài viết trình bày cách phân loại bốn nhóm lỗi, thu thập bằng chứng, xác định failure phase, triage, tái hiện, tìm root cause, quản lý flaky test và duy trì báo cáo CI/CD có thể truy vết.

## 1. Failure là triệu chứng, chưa phải nguyên nhân

Một failure là quan sát cho thấy điều kiện kiểm thử không đạt. Root cause là cơ chế hoặc điều kiện đã tạo ra failure đó.

Ví dụ, test đăng nhập thất bại vì trang không điều hướng sau khi submit. Triệu chứng là navigation timeout. Nguyên nhân có thể là:

- Sản phẩm trả lỗi xác thực dù credential hợp lệ.
- Test dùng credential đã hết hạn.
- Fixture chưa tạo user.
- Identity service không reachable.
- Test chờ sai URL hoặc bắt đầu chờ sau khi navigation đã xảy ra.

Mỗi nguyên nhân dẫn đến hành động sửa khác nhau. Tăng timeout có thể che một số trường hợp nhưng không sửa credential sai hoặc service unavailable.

### 1.1. Phân biệt symptom, failure và root cause

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Symptom | Người chạy test nhìn thấy gì? | Không tìm thấy nút Submit. |
| Failure point | Assertion hoặc thao tác nào thất bại? | Locator count bằng 0 sau deadline. |
| Immediate cause | Điều kiện trực tiếp nào khiến assertion fail? | Nút bị render trong dialog chưa mở. |
| Root cause | Vì sao điều kiện đó xuất hiện? | API trả trạng thái PENDING sai nên UI không mở dialog. |
| Contributing factor | Điều gì làm lỗi khó phát hiện/tái hiện? | Test dùng fixed sleep và log thiếu request ID. |

Không dừng ở exception đầu tiên nếu nó chỉ là hậu quả của một lỗi trước đó. Cần xem timeline và trace để xác định điểm sai đầu tiên có ý nghĩa.

### 1.2. Nơi phát hiện không nhất thiết là nơi gây lỗi

Một database timeout có thể xuất hiện trong test API, nhưng nguyên nhân là connection pool bị cạn bởi service khác. Một UI assertion có thể fail vì dữ liệu backend sai. Một test framework exception có thể là lỗi sản phẩm làm response body không đúng schema.

Phân loại theo nguyên nhân được chứng minh, không chỉ theo tầng nơi stack trace kết thúc.

## 2. Bốn nhóm lỗi chính

Bốn nhóm dưới đây giúp xác định owner và hướng điều tra ban đầu.

| Nhóm | Định nghĩa | Ví dụ điển hình |
|---|---|---|
| Lỗi sản phẩm | Sản phẩm không đáp ứng requirement, contract hoặc invariant khi input và môi trường hợp lệ. | API trả sai status, tính sai tổng tiền, UI không lưu thay đổi. |
| Lỗi test | Test hoặc harness không mô tả đúng behavior, đồng bộ sai hoặc có assertion/fixture logic lỗi. | Locator sai, mock không đúng contract, race do test setup. |
| Lỗi dữ liệu | Dữ liệu đầu vào, fixture, seed hoặc trạng thái lưu trữ không đáp ứng điều kiện test. | Thiếu foreign key, record cũ, seed không deterministic. |
| Lỗi hạ tầng | Môi trường thực thi hoặc dependency nền tảng không sẵn sàng/không đáp ứng capacity. | Runner hết disk, network outage, browser crash, database unavailable. |

### 2.1. Lỗi sản phẩm

Được xem là lỗi sản phẩm khi test hợp lệ, dữ liệu đáp ứng precondition, môi trường nằm trong support policy nhưng behavior thực tế vi phạm requirement hoặc contract.

Ví dụ:

- Endpoint trả 200 nhưng payload chứa giá trị sai.
- Transaction commit thiếu một record bắt buộc.
- UI hiển thị trạng thái cũ sau khi backend đã cập nhật.
- Authorization cho phép user không đủ quyền.
- Event bị publish thiếu field bắt buộc.
- Retry tạo side effect trùng.

### 2.2. Lỗi test

Lỗi test xảy ra khi test code, test oracle, harness hoặc cách đồng bộ tạo ra kết luận sai hoặc không ổn định.

Ví dụ:

- Assertion kiểm tra sai field.
- Locator phụ thuộc text hoặc CSS không ổn định.
- Test dùng fixed sleep thay vì condition-based wait.
- Mock trả response khác contract thực tế.
- Test không cleanup static state hoặc ThreadLocal.
- Test phụ thuộc thứ tự chạy.
- Test timeout ngắn hơn giới hạn được định nghĩa cho workflow hợp lệ.

### 2.3. Lỗi dữ liệu

Lỗi dữ liệu xuất hiện khi fixture, seed, record, file hoặc trạng thái database không đúng với precondition của test.

Ví dụ:

- User không tồn tại hoặc đã bị khóa.
- Dataset không có record nằm trong khoảng truy vấn.
- Timestamp fixture phụ thuộc timezone runner.
- Foreign key trỏ tới record đã bị cleanup.
- Hai worker dùng chung identifier và ghi đè dữ liệu.
- Migration/backfill chưa tạo dữ liệu cần thiết.

### 2.4. Lỗi hạ tầng

Lỗi hạ tầng liên quan tới runner, network, container, database service, browser, storage, broker, DNS, certificate hoặc tài nguyên hệ thống.

Ví dụ:

- Container không healthy trước khi test bắt đầu.
- Runner hết memory hoặc disk.
- Browser process bị kill.
- DNS tạm thời không phân giải được.
- Database connection pool không thể mở kết nối vì service unavailable.
- Object storage từ chối upload do quota hoặc permission ở cấp môi trường.

### 2.5. Một failure có thể có nhiều nhãn

Ví dụ database bị quá tải làm request timeout, sau đó test retry và tạo duplicate record vì endpoint không idempotent. Nguyên nhân khởi phát có thể là hạ tầng; lỗi sản phẩm nằm ở cách xử lý retry; test có thể thiếu assertion về duplicate. Ghi một primary cause và các contributing cause để không bỏ mất chuỗi sự kiện.

## 3. Bảng tín hiệu ban đầu để định hướng triage

Bảng dưới đây giúp chọn nơi bắt đầu điều tra. Đây là heuristic, không phải quy tắc kết luận tự động.

| Triệu chứng | Nhóm có thể liên quan | Bằng chứng cần xem |
|---|---|---|
| Expected khác actual một cách ổn định | Sản phẩm, dữ liệu hoặc test oracle | Requirement, payload, fixture, assertion. |
| Test fail ở mọi lần chạy với cùng input | Sản phẩm, test hoặc dữ liệu | Reproduction, contract, seed và state. |
| Test chỉ fail khi chạy song song | Test isolation, dữ liệu hoặc hạ tầng | Worker/thread ID, namespace, lock và resource metrics. |
| Nhiều suite cùng timeout một dependency | Hạ tầng hoặc dependency chung | Health, latency, network, connection pool. |
| Một test fail ngẫu nhiên, test khác ổn định | Test flakiness, race hoặc resource contention | Timeline, trace, thread dump, retry history. |
| Test không tìm thấy record | Dữ liệu, eventual consistency hoặc sản phẩm | Setup result, query, replication lag, operation ID. |
| Browser crash trên một runner | Hạ tầng, browser compatibility hoặc test resource leak | Browser version, memory, crash log, runner image. |
| Assertion pass khi chạy riêng nhưng fail trong suite | Test state leak hoặc dữ liệu chia sẻ | Execution order, static state, cleanup, shared namespace. |
| Nhiều test fail ngay ở setup | Hạ tầng hoặc cấu hình | Readiness probe, secrets, service startup, environment manifest. |
| Chỉ một version/configuration fail | Sản phẩm hoặc compatibility | Version pair, feature flags, runtime và contract. |

## 4. Thu thập bằng chứng trước khi thay đổi môi trường

Bằng chứng ban đầu thường biến mất sau cleanup, retry hoặc deploy mới. Trước khi reset dữ liệu hay chạy lại test, lưu những thông tin cần thiết để tái hiện.

### 4.1. Bộ bằng chứng tối thiểu

- Run ID, build ID, commit SHA và test ID.
- Execution ID, attempt number, worker/shard và thread ID khi có.
- Thời điểm bắt đầu/kết thúc và timezone.
- Test report đầy đủ, assertion message và stack trace.
- Input đã redaction, fixture version, seed và test data namespace.
- Application log, test runner log và trace/correlation ID.
- Environment manifest: OS/image, runtime, browser, database, dependency version.
- Config revision, feature flags và relevant environment settings.
- Resource metrics: CPU, memory, disk, network, connection pool.
- Kết quả setup, teardown và artifact upload.

Không cần thu mọi thứ cho mọi test. Chọn bằng chứng theo failure type và rủi ro, đồng thời tránh lưu secret hoặc dữ liệu cá nhân.

### 4.2. Giữ failure đầu tiên

Nếu test runner hoặc application tự retry, lưu từng attempt. Attempt đầu tiên có thể chứa nguyên nhân gốc; attempt sau có thể Pass do timing hoặc state thay đổi.

Report cuối cần thể hiện **PASSED_AFTER_RETRY** hoặc trạng thái tương đương, không ghi đè failure đầu thành Pass thuần túy.

### 4.3. Snapshot trạng thái trước cleanup

Với lỗi dữ liệu hoặc race, cleanup có thể xóa chính record cần điều tra. Thu snapshot có kiểm soát như row ID, state transition, fixture namespace và event ID trước khi teardown. Không dump toàn bộ database nếu chỉ cần một record.

### 4.4. Xác minh artifact đã lưu

Sau khi upload log/trace/screenshot, xác minh artifact tồn tại, checksum hoặc size phù hợp và manifest trỏ đúng attempt. Local file trên worker không phải bằng chứng lâu dài nếu workspace sẽ bị xóa.

## 5. Xác định failure phase

Một timeline theo phase giúp khoanh vùng nơi đầu tiên xuất hiện sai lệch.

| Phase | Hoạt động | Ví dụ lỗi |
|---|---|---|
| Discovery | Tìm và chọn test | Test bị filter nhầm hoặc không được phát hiện. |
| Environment setup | Khởi động dependency và runner | Database/browser/container chưa sẵn sàng. |
| Fixture setup | Tạo dữ liệu và precondition | User/record không tồn tại. |
| Action | Gửi request, click hoặc gọi service | Sản phẩm trả lỗi hoặc test thao tác sai. |
| Observation | Thu response, event hoặc UI state | Listener đăng ký muộn, đọc replica chưa đồng bộ. |
| Assertion | So actual với expected | Product behavior sai hoặc oracle sai. |
| Teardown | Cleanup và giải phóng resource | Cleanup xóa nhầm dữ liệu hoặc ném exception. |
| Reporting | Ghi report và upload artifact | Report thiếu, sai mapping hoặc upload lỗi. |

### 5.1. Tìm sai lệch đầu tiên

Không chỉ nhìn phase có exception cuối cùng. Nếu setup tạo dữ liệu sai, action vẫn chạy và assertion mới phát hiện sau đó. Root cause nằm ở setup/data chứ không phải assertion.

Dùng timestamp, operation ID và trace span để nối sự kiện. Lưu ý clock skew giữa runner và service; correlation ID thường đáng tin hơn việc chỉ so timestamp.

### 5.2. Phân biệt setup failure và product failure

Nếu preflight cho thấy dependency chưa healthy, test chưa có điều kiện hợp lệ để đánh giá behavior sản phẩm. Đánh dấu setup/infrastructure failure và dừng test phụ thuộc, thay vì tạo hàng loạt defect sản phẩm từ các lỗi dây chuyền.

Ngược lại, nếu readiness đã đạt nhưng endpoint trả behavior sai theo contract, tiếp tục điều tra sản phẩm.

## 6. Quy trình triage theo bằng chứng

Một quy trình triage nhất quán giúp nhiều người phân loại cùng một failure theo cách gần giống nhau.

1. **Xác nhận failure:** kiểm tra report, assertion, exit code và artifact.
2. **Xác định phạm vi:** một test, một shard, một dependency hay nhiều suite.
3. **Xác định phase:** discovery, setup, action, observation, assertion, teardown hoặc reporting.
4. **Kiểm tra precondition:** dữ liệu, credential, config và environment có hợp lệ không.
5. **So sánh expected với actual:** dựa trên requirement và contract đã version hóa.
6. **Phân loại sơ bộ:** product, test, data, infrastructure hoặc unknown.
7. **Tái hiện có kiểm soát:** giữ commit, input, seed và environment.
8. **Tìm nguyên nhân chính và yếu tố góp phần:** không dừng ở symptom.
9. **Chọn owner và hành động:** fix product, sửa test, tạo lại fixture, khôi phục infra hoặc thu thêm evidence.
10. **Xác minh sau sửa:** chạy test mục tiêu, regression liên quan và kiểm tra không phát sinh side effect.

### 6.1. Khi chưa đủ bằng chứng

Dùng trạng thái **UNKNOWN** hoặc **NEEDS_TRIAGE**. Không ép thành product defect chỉ vì test đỏ, cũng không đóng thành infrastructure issue chỉ vì test chạy trên CI.

Ghi rõ giả thuyết hiện tại, evidence còn thiếu và bước tiếp theo để phân biệt các giả thuyết.

### 6.2. Tách detection owner và resolution owner

Nhóm QA có thể phát hiện failure và quản lý triage, trong khi owner sửa nằm ở service, data platform hoặc CI infrastructure. Ghi riêng người phát hiện, người chịu trách nhiệm điều tra và người phê duyệt đóng defect.

## 7. Nhận diện và xác minh lỗi sản phẩm

Lỗi sản phẩm cần được chứng minh bằng một test hợp lệ và một oracle đáng tin cậy.

### 7.1. Xác minh requirement và contract

Kiểm tra:

- Requirement hoặc acceptance criteria đang có hiệu lực.
- API/event/schema contract đúng version.
- Expected behavior có tính đến feature flag và support policy.
- Preconditions của scenario.
- Business invariant phải được giữ.

Nếu expected trong test đã lỗi thời, sửa test theo contract mới có thể là hướng đúng. Nếu implementation vi phạm contract hiện hành, tạo product defect.

### 7.2. Dùng oracle độc lập

Không chỉ so kết quả với cùng một logic được copy từ implementation. Ví dụ test tính phí nên có expected được tính độc lập từ rule đã duyệt hoặc dữ liệu chuẩn. Nếu test và code sản phẩm dùng cùng một hàm tính sai, test có thể Pass giả.

### 7.3. Xác minh side effect

Với thao tác ghi, kiểm tra trạng thái cuối và side effect liên quan:

- Record được tạo đúng một lần.
- Transaction commit/rollback đúng.
- Event được publish đúng payload.
- Audit entry được tạo.
- Permission và ownership được giữ.
- Không có dữ liệu ngoài phạm vi bị thay đổi.

Một HTTP 200 không đủ chứng minh operation thành công.

### 7.4. Kiểm tra trên build và môi trường xác định

Ghi provider/build digest, config, database schema và dependency version. Nếu defect chỉ xảy ra trên một phiên bản, giữ cặp version và environment làm một phần của reproduction.

### 7.5. Khi nào tạo product defect?

Tạo defect khi có thể chỉ ra actual behavior, expected behavior, precondition hợp lệ và evidence. Nếu behavior chưa rõ hoặc test oracle không đáng tin, tiếp tục triage trước khi gán lỗi cho sản phẩm.

## 8. Nhận diện lỗi test và test harness

Một test tốt phải kiểm tra behavior có ý nghĩa, đồng bộ đúng và không tự tạo ra failure.

### 8.1. Assertion sai hoặc oracle yếu

Ví dụ:

- So sánh chuỗi hiển thị phụ thuộc locale trong khi contract chỉ cam kết value.
- Kiểm tra timestamp bằng string thay vì Instant.
- Kỳ vọng thứ tự record mà API không cam kết.
- Assert một implementation detail thay vì behavior.
- Dùng cùng code tính expected và actual.

Xem lại requirement và test design trước khi thay đổi production code.

### 8.2. Synchronization và wait sai

Fixed sleep có thể quá ngắn trên runner chậm và quá dài trên runner nhanh. Dùng wait theo observable condition với deadline, ví dụ chờ response, event hoặc element state.

Nếu listener được đăng ký sau khi action xảy ra, test có thể bỏ lỡ event. Đăng ký observer trước hành động và dùng correlation ID để xác nhận đúng event.

### 8.3. Locator và browser test

Locator phụ thuộc CSS nội bộ hoặc text dễ thay đổi có thể gãy khi UI refactor. Ưu tiên selector ổn định theo role, label hoặc test ID được quản lý. Khi fail, lưu DOM snapshot, screenshot, console và network evidence phù hợp.

Nếu element bị che bởi overlay hoặc chưa enabled, phân biệt behavior UI với locator/wait issue.

### 8.4. Mock và stub không đúng contract

Mock có thể trả status, schema hoặc timing không giống provider thật. Nếu unit test Pass nhưng contract/integration test Fail, so sánh mock behavior với contract artifact và provider version.

Mock không nên trở thành nguồn chân lý riêng cho API.

### 8.5. Test isolation và cleanup

Static field, ThreadLocal, singleton cache, system property hoặc database namespace dùng chung có thể làm test phụ thuộc thứ tự. Kiểm tra:

- Test chạy riêng và trong suite.
- Thứ tự chạy khác nhau.
- Parallel execution.
- Cleanup khi assertion ném exception.
- Worker thread được tái sử dụng.
- Fixture namespace theo test/run.

### 8.6. Test code lỗi nhưng sản phẩm vẫn có thể lỗi

Không kết luận “test defect” chỉ vì sửa assertion làm test xanh. Cần đối chiếu behavior với requirement và kiểm tra regression. Một test sai có thể cùng tồn tại với product bug mà test cũ không phát hiện.

## 9. Nhận diện lỗi dữ liệu và fixture

Dữ liệu là một phần của precondition. Một test chỉ có ý nghĩa khi dữ liệu thực sự đại diện cho scenario đang kiểm tra.

### 9.1. Kiểm tra nguồn gốc dữ liệu

Ghi rõ:

- Fixture ID/version.
- Seed và generator version.
- Dataset hoặc snapshot ID.
- Schema/migration version.
- Namespace/tenant.
- Setup operation result.
- Thời điểm tạo và cleanup.

Nếu không biết dữ liệu đến từ đâu, khó xác định failure do product behavior hay dataset drift.

### 9.2. Kiểm tra tính đầy đủ và quan hệ

Kiểm tra required field, unique key, foreign key, reference và trạng thái record. Một test tìm order theo customer ID sẽ trả rỗng nếu fixture tạo order với customer khác.

### 9.3. Kiểm tra freshness và eventual consistency

Một record vừa ghi có thể chưa xuất hiện trên read replica hoặc search index. Test cần chờ condition được contract hỗ trợ trong deadline. Nếu hết deadline vẫn không cập nhật, ghi replication/index lag và operation ID để phân biệt dữ liệu chưa đồng bộ với product bug.

Không dùng sleep cố định để che một consistency contract chưa được hiểu.

### 9.4. Seed và tính tái lập

Dùng seed cố định hoặc ghi seed thực tế cho generator. Với random data, lưu input đã shrink hoặc payload tối thiểu khi fail. Không dùng một global random generator chung cho toàn suite nếu thứ tự tiêu thụ có thể thay đổi.

### 9.5. Data contamination và parallel tests

Hai worker có thể dùng chung email, order number hoặc tenant rồi ghi đè dữ liệu. Tạo namespace theo run/execution/attempt hoặc dùng key duy nhất. Cleanup chỉ xóa resource mà test sở hữu.

### 9.6. Dữ liệu biên và chất lượng dữ liệu

Kiểm tra boundary như null, empty, duplicate, max length, timezone, encoding, precision và ngày chuyển DST. Nếu test data generator tạo dữ liệu không hợp lệ ngoài ý muốn, failure có thể là data defect chứ không phải product defect.

## 10. Nhận diện lỗi hạ tầng và môi trường

Hạ tầng là nền tảng để test thực thi. Một môi trường không đáp ứng precondition có thể tạo ra hàng loạt failure giả.

### 10.1. Readiness khác với process started

Container có process đang chạy chưa chắc service đã sẵn sàng nhận request. Dùng health/readiness probe có kiểm tra dependency cần thiết. Ghi thời điểm service ready và kết quả probe.

### 10.2. Resource exhaustion

Theo dõi:

- CPU throttling và load.
- Memory usage, GC pause và OOM kill.
- Disk usage, inode và temporary storage.
- File descriptor.
- Thread pool và connection pool.
- Browser process count.
- Container restart và eviction.

Một nhóm test fail đồng loạt khi memory hoặc connection pool cạn thường chỉ ra hạ tầng hoặc resource contention.

### 10.3. Network, DNS và TLS

Thu thập DNS result, connect error, route, certificate expiry/hostname và proxy configuration. Phân biệt outage tạm thời với cấu hình sai cố định.

Không tắt TLS verification hoặc retry vô hạn để làm pipeline xanh.

### 10.4. Dependency health

Ghi trạng thái database, broker, object storage, identity provider và service phụ thuộc. Nếu nhiều suite dùng chung dependency cùng fail ở một thời điểm, đó là tín hiệu cần xem xét hệ thống chung trước khi tạo nhiều product defect riêng lẻ.

### 10.5. Runner image và toolchain

Pin hoặc ghi nhận OS/container image, JDK/runtime, browser/driver, test framework, locale và timezone. Một thay đổi runner image có thể làm nhiều test thay đổi behavior cùng lúc.

### 10.6. Cấu hình và secret injection

Config sai thường thuộc environment/configuration, nhưng nếu ứng dụng đọc config đúng mà xử lý sai theo contract thì có thể là product defect. Kiểm tra nguồn config, version, precedence, feature flag và quyền truy cập secret mà không in giá trị bí mật ra log.

## 11. Failure do tương tác giữa các nhóm

Không phải mọi failure chỉ thuộc một nhóm. Hãy ghi chuỗi nhân quả và phân biệt trigger với defect cần sửa.

### 11.1. Ví dụ: infrastructure trigger và product defect

Database tạm thời mất kết nối. Client retry request tạo order. Lần đầu server đã commit nhưng response bị mất; lần retry tạo order thứ hai.

- Trigger: network/database interruption.
- Product defect: endpoint không bảo đảm idempotency cho cùng operation.
- Test gap: suite chưa kiểm tra ambiguous outcome và duplicate side effect.

Fix hạ tầng có thể giảm tần suất, nhưng vẫn cần sửa idempotency và thêm regression test.

### 11.2. Ví dụ: data defect và test defect

Test kỳ vọng tìm thấy một user active nhưng fixture tạo user disabled. Test có thể còn dùng assertion message không chỉ ra trạng thái user.

- Primary cause: fixture sai precondition.
- Contributing test issue: setup không assert trạng thái user sau khi tạo.
- Hành động: sửa fixture và thêm setup assertion.

### 11.3. Ví dụ: product defect bị che bởi test defect

API trả null cho field bắt buộc. Test dùng assertion chỉ kiểm tra object wrapper nhưng không kiểm tra field bên trong. Test Pass giả.

- Product defect: response vi phạm schema.
- Test defect: oracle không kiểm tra required field.
- Hành động: sửa sản phẩm và tăng assertion coverage.

### 11.4. Ghi primary cause và contributing factors

Một defect có thể có primary category cùng một hoặc nhiều contributing category. Ghi rõ mối quan hệ giúp nhóm không chuyển trách nhiệm qua lại và vẫn xử lý hết các nguyên nhân.

## 12. Phân biệt flaky test với lỗi ổn định

Flaky test là test cho kết quả không ổn định khi code, input và điều kiện được cho là tương đương. Nó có thể xuất phát từ test, sản phẩm, dữ liệu hoặc hạ tầng.

### 12.1. Dấu hiệu flakiness

- Fail một lần rồi Pass khi chạy lại.
- Chỉ fail khi chạy song song.
- Chỉ fail trên một worker.
- Failure phụ thuộc timing hoặc thứ tự test.
- Retry success rate cao nhưng first-attempt failure vẫn xuất hiện.
- Cùng commit và seed cho kết quả khác nhau.

### 12.2. Không gắn nhãn flaky quá sớm

Một bug race trong sản phẩm cũng có thể chỉ xuất hiện ngẫu nhiên. Một lỗi network thật cũng có thể biến mất khi retry. Flaky mô tả tính không ổn định của quan sát, không phải root cause.

Phải tiếp tục phân loại nguyên nhân chính.

### 12.3. Đo độ ổn định

Theo dõi first-attempt failure rate, retry count, pass-after-retry, test duration distribution và failure signature. So sánh theo runner, shard, environment và dependency version.

### 12.4. Cách điều tra

- Chạy test riêng với cùng seed.
- Chạy test sau và trước test nghi ngờ.
- Chạy tuần tự và song song.
- Ghi thread/worker ID và resource namespace.
- Thay fixed sleep bằng condition wait.
- Dùng fake clock cho logic thời gian.
- Kiểm tra cleanup và shared state.
- Giữ artifact của tất cả attempt.

### 12.5. Quarantine có kiểm soát

Nếu cần tạm loại test khỏi release gate, ghi owner, defect link, lý do, thời hạn và điều kiện bỏ quarantine. Vẫn chạy test trong job riêng để theo dõi. Quarantine không phải cách đóng failure.

## 13. Tái hiện failure một cách có kiểm soát

Reproduction giúp xác nhận giả thuyết và kiểm tra fix. Một reproduction tốt giữ lại các điều kiện có ảnh hưởng.

### 13.1. Giữ nguyên phiên bản

Ghi commit SHA, build artifact digest, dependency version, schema version và runner image. Nếu code đã thay đổi, reproduction không còn cùng điều kiện ban đầu.

### 13.2. Giữ input và data state

Lưu payload đã redaction, fixture version, seed, namespace và operation ID. Với dữ liệu nhạy cảm, tạo bản synthetic tương đương thay vì copy dữ liệu production.

### 13.3. Giữ environment quan trọng

Pin runtime, timezone, locale, browser, database và feature flags liên quan. Không cần cố định mọi biến nếu chúng không ảnh hưởng failure; ưu tiên các biến đã có bằng chứng liên quan.

### 13.4. Thu nhỏ scenario

Tạo minimal reproducer gồm:

- Một test hoặc operation cần thiết.
- Input tối thiểu vẫn gây lỗi.
- Precondition cụ thể.
- Dependency/config tối thiểu.
- Assertion chỉ kiểm tra invariant bị vi phạm.

Minimal reproducer giúp phân biệt nguyên nhân và giảm thời gian debug.

### 13.5. Thay đổi từng biến

Sau khi tái hiện được, thay từng yếu tố như runtime, fixture, worker count hoặc dependency version. Nếu thay một yếu tố làm failure biến mất, đó là bằng chứng hỗ trợ giả thuyết, nhưng cần kiểm tra không có yếu tố khác thay đổi đồng thời.

## 14. Root cause analysis và fault localization

Root cause analysis tìm điều kiện gốc có thể loại bỏ hoặc kiểm soát để ngăn lỗi tái diễn.

### 14.1. Dựng timeline

Nối các sự kiện theo run ID, correlation ID, operation ID và attempt. Ghi rõ:

- Test setup bắt đầu/kết thúc.
- Fixture được tạo.
- Request được gửi.
- Service nhận và xử lý.
- Transaction commit/rollback.
- Event publish/consume.
- Assertion và teardown.
- Retry hoặc cancellation.

Timeline giúp xác định sai lệch đầu tiên và tránh kết luận từ exception cuối.

### 14.2. Dùng 5 Whys có bằng chứng

Ví dụ:

1. Vì sao test không thấy order? Vì query trả rỗng.
2. Vì sao query trả rỗng? Vì order chưa xuất hiện trong read model.
3. Vì sao read model chưa cập nhật? Vì consumer chưa xử lý event.
4. Vì sao consumer chưa xử lý? Vì message bị retry do schema parse error.
5. Vì sao schema parse error? Provider mới phát enum value mà consumer cũ không hỗ trợ.

Root cause có thể là thiếu compatibility policy hoặc consumer handling cho enum mở rộng. Mỗi bước cần evidence, không chỉ là suy đoán nối tiếp.

### 14.3. Fishbone hoặc fault tree

Có thể nhóm giả thuyết theo:

- Product/code.
- Test/harness.
- Data/fixture.
- Infrastructure/environment.
- Dependency/protocol.
- Process/configuration.

Fault tree giúp liệt kê điều kiện cần để symptom xuất hiện. Dùng nó khi failure có nhiều nguyên nhân đồng thời hoặc ảnh hưởng nhiều service.

### 14.4. Phân biệt trigger và root cause

Trigger là sự kiện làm lỗi xuất hiện lần này, ví dụ network reset. Root cause là điểm yếu khiến trigger biến thành failure không được xử lý an toàn, ví dụ thiếu idempotency hoặc timeout policy sai.

Khắc phục trigger có thể giảm sự cố; xử lý root cause giúp hệ thống chịu được trigger tương tự trong tương lai.

### 14.5. Không quy lỗi cho cá nhân

Phân tích tập trung vào thiết kế, guardrail, visibility, ownership và quy trình. Câu hỏi hữu ích là “hệ thống cho phép lỗi lọt qua bằng cách nào?” thay vì “ai đã gây ra lỗi?”.

## 15. Severity, priority và ownership

Không phải mọi test failure đều có cùng mức độ ảnh hưởng. Severity mô tả tác động; priority mô tả thứ tự xử lý.

### 15.1. Tiêu chí severity

Xem xét:

- Phạm vi user/service bị ảnh hưởng.
- Mất dữ liệu hoặc sai dữ liệu.
- Security/privacy impact.
- Khả năng hoàn thành workflow quan trọng.
- Tần suất và khả năng tái hiện.
- Có workaround hay không.
- Release/deployment đang bị chặn hay không.

### 15.2. Tách severity khỏi failure category

Một infrastructure failure có thể severity cao nếu chặn toàn bộ release. Một product bug có thể severity thấp nếu chỉ ảnh hưởng edge case hiếm. Category xác định hướng điều tra; severity xác định tác động.

### 15.3. Ownership theo lớp

| Category | Owner thường gặp | Hành động |
|---|---|---|
| Product | Team sở hữu service/component | Fix behavior và regression test. |
| Test | QA/test platform hoặc author test | Sửa oracle, synchronization, fixture harness. |
| Data | Data/test environment owner | Sửa generator, seed, migration hoặc namespace. |
| Infrastructure | Platform/CI/SRE | Khôi phục runner, dependency, capacity hoặc config. |
| Unknown | Triage owner | Thu thêm evidence và phân tách giả thuyết. |

Owner cụ thể phụ thuộc cơ cấu tổ chức; cần một người chịu trách nhiệm điều phối tới khi có kết luận.

## 16. Viết defect report có thể hành động

Một defect report tốt giúp người nhận tái hiện và xác minh fix mà không phải hỏi lại các thông tin cơ bản.

### 16.1. Nội dung bắt buộc

- Title mô tả symptom và component.
- Category và primary/contributing cause nếu đã biết.
- Expected behavior và nguồn requirement/contract.
- Actual behavior.
- Preconditions và test data.
- Reproduction steps.
- Tần suất và số attempt.
- Build/commit/environment.
- Run/test/execution ID.
- Evidence links và correlation/operation ID.
- Severity, priority và owner.
- Workaround hoặc release impact.
- Hypothesis và mức độ chắc chắn nếu root cause chưa xác nhận.

### 16.2. Ví dụ report ngắn

~~~text
Title: Orders API tạo hai order khi response timeout sau commit

Category:
  Primary: Product
  Contributing: Infrastructure trigger

Expected:
  Cùng một idempotency key chỉ tạo một order.

Actual:
  Client timeout sau lần đầu; retry cùng business request tạo order thứ hai.

Precondition:
  Provider build 4.2.1, PostgreSQL 16, retry policy 2 attempts.

Reproduction:
  1. Gửi POST /orders với idempotency key K.
  2. Cho phép server commit nhưng làm response đầu tiên bị mất.
  3. Client retry cùng request.
  4. Query order theo business reference.

Evidence:
  Run ID, operation ID, request trace, database record IDs.

Impact:
  Có thể tạo đơn hàng trùng trong điều kiện mạng gián đoạn.
~~~

Ví dụ minh họa cấu trúc report; giá trị cụ thể phải lấy từ lần chạy thực tế.

### 16.3. Không nhúng dữ liệu nhạy cảm

Redact token, cookie, password, PII và payload restricted. Dùng Artifact ID hoặc link nội bộ có authorization thay vì đính kèm raw log vào ticket có quyền rộng.

### 16.4. Tiêu chí đóng defect

Defect chỉ nên đóng khi:

- Root cause hoặc nguyên nhân được chấp nhận đã được xử lý.
- Regression test chứng minh behavior mong đợi.
- Test liên quan và môi trường mục tiêu đã được xác minh.
- Không còn side effect hoặc data corruption.
- Evidence sau fix được liên kết.
- Owner/reviewer chấp nhận kết quả.

## 17. Đo lường failure và cải thiện CI/CD

Chỉ đếm tổng số test đỏ không đủ để biết chất lượng suite hoặc độ ổn định của môi trường.

### 17.1. Metrics hữu ích

- Failure count theo category và component.
- First-attempt failure rate.
- Pass-after-retry rate.
- Unknown/needs-triage rate.
- Time to triage và time to resolution.
- Reopen rate của defect.
- Flaky test rate theo test ID.
- Setup failure rate theo runner/image.
- Artifact completeness rate.
- Failure concentration theo dependency/version/shard.
- Escaped defect sau release.

### 17.2. Tránh metric gây hành vi sai

Không dùng số lượng test Pass làm mục tiêu duy nhất. Không thưởng cho việc giảm failure bằng cách disable test hoặc tăng retry. Không so sánh team chỉ theo số defect mà thiếu severity và mức độ bao phủ.

Theo dõi xu hướng theo thời gian và điều chỉnh theo số lượng execution unit.

### 17.3. Failure signature và grouping

Có thể nhóm failure theo exception type, normalized stack frame, error code, service, test ID và phase. Không chỉ group theo message text vì message có thể chứa ID ngẫu nhiên hoặc thay đổi theo version.

Grouping giúp phát hiện nhiều test cùng chịu một dependency failure, nhưng vẫn cần mở evidence để xác nhận root cause chung.

### 17.4. Review định kỳ

Trong test operations review, xem:

- Failure category chưa rõ.
- Flaky test có first-attempt failure cao.
- Infrastructure issue lặp lại.
- Fixture hoặc test data bị drift.
- Defect quá hạn hoặc thiếu owner.
- Artifact bị thiếu hoặc hết hạn trước khi điều tra.
- Retry policy che khuất lỗi.

Mỗi xu hướng cần action, owner và thời hạn.

## 18. Checklist và ví dụ quyết định phân loại

### 18.1. Checklist triage

- [ ] Đã giữ report và failure đầu tiên.
- [ ] Đã xác định run, test, attempt và build.
- [ ] Đã xác định phase xuất hiện sai lệch đầu tiên.
- [ ] Precondition, fixture và seed được xác minh.
- [ ] Environment readiness và dependency health được kiểm tra.
- [ ] Expected behavior có nguồn từ requirement/contract.
- [ ] Actual behavior được ghi bằng evidence.
- [ ] Primary category và contributing factors được phân biệt.
- [ ] Đã tái hiện hoặc ghi rõ vì sao chưa thể tái hiện.
- [ ] Có owner và hành động tiếp theo.
- [ ] Defect/report không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Regression evidence được liên kết khi đóng issue.

### 18.2. Ví dụ quyết định

**Trường hợp A: Nhiều test API cùng timeout**

Các test gọi chung database. Health probe cho thấy database restart và connection pool cạn. Phân loại ban đầu là infrastructure; giữ log database, runner metrics và thời điểm restart. Chỉ tạo product defect nếu còn bằng chứng ứng dụng xử lý timeout sai theo contract.

**Trường hợp B: Một test trả sai tổng tiền ổn định**

Fixture và input hợp lệ, kết quả tái hiện trên cùng build và database. Oracle được tính độc lập từ rule nghiệp vụ. Phân loại product defect và tạo regression test cho trường hợp đó.

**Trường hợp C: Test UI fail khi chạy song song**

Test chạy riêng thì Pass; chạy parallel thì user context bị lẫn. Log thread ID và namespace cho thấy ThreadLocal không được clear. Phân loại test/harness hoặc shared-state defect tùy nơi sở hữu code; thêm test chứng minh cleanup giữa hai task trên cùng worker.

**Trường hợp D: Query trả rỗng ngay sau khi tạo record**

Write API trả operation ID và commit thành công; read model cập nhật trễ. Nếu consistency contract cho phép eventual visibility, test cần chờ condition trong deadline. Nếu hết deadline vẫn không cập nhật, điều tra consumer/index pipeline và ghi replication lag.

**Trường hợp E: Test không tìm thấy browser**

Runner image không có browser binary tương ứng với driver. Phân loại infrastructure/toolchain compatibility, ghi image digest và browser/driver version. Không sửa locator hoặc tăng wait timeout.

## Kết luận

Phân loại failure đáng tin cậy cần dựa trên precondition, failure phase, expected contract và evidence. Lỗi sản phẩm là behavior vi phạm yêu cầu trong điều kiện hợp lệ; lỗi test nằm ở oracle, harness, synchronization hoặc isolation; lỗi dữ liệu đến từ fixture, seed hoặc state; lỗi hạ tầng đến từ runner, dependency, network và resource. Một failure có thể có nhiều yếu tố, nên cần ghi primary cause và contributing factors.

Quy trình tốt giữ lại attempt đầu, xác định sai lệch đầu tiên, tái hiện với version/input/environment có thể truy vết và tìm root cause trước khi chọn owner. Khi defect report có expected/actual, reproduction, evidence, severity và regression criteria, còn CI theo dõi failure theo category thay vì chỉ đếm test đỏ, nhóm có thể giảm flaky test, xử lý defect đúng lớp và duy trì kết quả kiểm thử đáng tin cậy.
