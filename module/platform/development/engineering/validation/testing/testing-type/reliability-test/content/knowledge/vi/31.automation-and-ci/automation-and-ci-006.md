# Timeout toàn phiên và cleanup khi job bị hủy

Một job kiểm thử reliability thường tạo ra nhiều tài nguyên và tác động kéo dài hơn một request đơn lẻ: runner, container, namespace, database tạm, dữ liệu thử, queue, network rule, fault injection, credential và tiến trình nền. Nếu job chạy quá lâu, bị người dùng hủy hoặc CI runner mất kết nối, các tài nguyên này có thể còn tồn tại sau khi phiên kiểm thử kết thúc. Một fault injection chưa được gỡ có thể ảnh hưởng lần chạy sau; lock không được giải phóng có thể chặn pipeline khác; dữ liệu và container mồ côi có thể làm cạn tài nguyên môi trường.

Vì vậy, tự động hóa kiểm thử cần hai cơ chế đi cùng nhau: **timeout toàn phiên** để giới hạn tổng thời gian một job được phép hoạt động, và **cleanup có kiểm soát** để đưa môi trường về trạng thái an toàn khi job hoàn tất, thất bại, timeout hoặc bị hủy. Cleanup phải có thời hạn riêng, có thể chạy lặp an toàn và có phương án dự phòng khi tiến trình chính không còn cơ hội thực hiện.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Tự động hóa và CI, nội dung nhấn mạnh cách thiết kế vòng đời job, truyền deadline và cancellation, xử lý race condition, thu thập bằng chứng trước khi dọn tài nguyên, cũng như xác minh không còn tác động sót lại sau khi job bị hủy.

## 1. Timeout toàn phiên là gì?

Timeout toàn phiên (session-wide timeout) là giới hạn thời gian cho toàn bộ vòng đời của một phiên chạy hoặc một job, tính theo một mốc bắt đầu và một điều kiện kết thúc đã định nghĩa. Khi hết thời gian, hệ thống điều phối yêu cầu job dừng, chuyển sang quy trình hủy và cleanup, sau đó ghi nhận trạng thái cuối.

Timeout toàn phiên khác với timeout của từng thao tác:

- **Request timeout:** giới hạn thời gian chờ một request hoặc một lần gọi dependency.
- **Step timeout:** giới hạn thời gian của một bước trong pipeline, ví dụ build, deploy test environment hoặc chạy test suite.
- **Test-case timeout:** giới hạn thời gian một test case được phép chạy.
- **Idle timeout:** hủy phiên không có hoạt động trong khoảng thời gian định trước.
- **Session/job timeout:** giới hạn tổng thời gian của job hoặc phiên, bao gồm các giai đoạn thuộc phạm vi đã công bố.

Một test case có thể không vượt timeout riêng nhưng toàn bộ job vẫn chạy quá lâu do queue, setup, retry, chờ dependency, upload artifact hoặc cleanup. Timeout toàn phiên bảo vệ pipeline khỏi việc tích lũy nhiều bước chậm thành một phiên không có giới hạn.

### 1.1. Xác định rõ thời điểm bắt đầu và kết thúc

Trước khi cấu hình con số timeout, phải định nghĩa “toàn phiên” bao gồm những giai đoạn nào. Một CI job có thể trải qua:

1. Được tạo và chờ runner.
2. Runner nhận job và khởi tạo môi trường.
3. Checkout mã nguồn, cài dependency và nạp fixture.
4. Khởi tạo dịch vụ phụ thuộc và dữ liệu kiểm thử.
5. Chạy test, fault injection hoặc workload.
6. Retry các thao tác được phép.
7. Thu thập log, metric, trace và artifact.
8. Dừng tiến trình, gỡ fault, xóa tài nguyên tạm và giải phóng lock.
9. Ghi trạng thái cuối và đóng phiên.

Nếu timeout chỉ tính từ lúc test bắt đầu, thời gian chờ runner hoặc setup có thể không nằm trong giới hạn. Nếu timeout dừng ngay khi test process kết thúc, thời gian cleanup có thể bị bỏ ngoài kiểm soát. Hãy xác định rõ timeout áp dụng cho queue time, active execution và teardown; mỗi hệ thống CI có thể định nghĩa job duration khác nhau.

Một mô hình tổng thời gian có thể là:

\[
T_{session} = T_{queue} + T_{setup} + T_{execution} + T_{retry} + T_{artifact} + T_{cleanup}
\]

Đây là cách phân rã để lập ngân sách. Trong thực tế, một số giai đoạn có thể chồng lấn; báo cáo cần dùng timestamp thực tế và tránh cộng hai lần thời gian chạy song song.

### 1.2. Phân biệt deadline với timeout từng bước

Timeout từng bước thường là khoảng thời gian tối đa riêng của bước đó. Deadline toàn phiên là mốc kết thúc chung. Nếu mỗi bước tự bắt đầu một timeout mới mà không tính deadline chung, chuỗi bước có thể vượt tổng thời gian dự kiến.

Ví dụ: job có 6 bước, mỗi bước timeout 10 phút. Nếu mỗi bước đều chạy 9 phút, job có thể kéo dài gần 54 phút dù mục tiêu phiên chỉ là 30 phút. Mỗi bước cần nhận ngân sách riêng và kiểm tra phần thời gian còn lại của phiên trước khi tiếp tục.

## 2. Lập ngân sách thời gian cho phiên

Một timeout hợp lý cần dựa trên workload và mục tiêu của job, không chọn tùy ý. Hãy đo thời gian thực tế của các lần chạy trước, phân biệt thời gian bình thường với trường hợp chậm, rồi dành ngân sách cho các giai đoạn bắt buộc.

Ví dụ ngân sách minh họa cho một job reliability:

| Giai đoạn | Ngân sách ví dụ | Nội dung |
|---|---:|---|
| Queue/runner allocation | 3 phút | Chờ runner và cấp tài nguyên |
| Setup | 5 phút | Checkout, build fixture, khởi động dịch vụ |
| Test execution | 25 phút | Workload, assertions và fault injection |
| Retry/settlement | 4 phút | Chờ kết quả cuối và xử lý retry được phép |
| Evidence collection | 3 phút | Thu log, metric, trace và manifest |
| Cleanup | 5 phút | Gỡ fault, dừng process, xóa tài nguyên và giải phóng lock |
| **Tổng** | **45 phút** | Giới hạn tham khảo cho phiên minh họa |

Các con số chỉ để minh họa cách chia ngân sách. Thời gian thực tế phải dựa trên đặc điểm workload, quy mô dataset, tốc độ môi trường và yêu cầu RTO/RPO cần kiểm tra.

### 2.1. Dành riêng ngân sách cleanup

Không để test execution sử dụng hết toàn bộ thời gian rồi mới bắt đầu cleanup. Nếu deadline của phiên là 45 phút, có thể đặt execution deadline sớm hơn để chừa một khoảng teardown. Ví dụ, job dừng nhận test mới ở phút 40, chuyển sang cleanup và có tối đa 5 phút để hoàn tất.

Cleanup cũng cần deadline riêng. Nếu cleanup không giới hạn, job có thể treo mãi khi một dịch vụ ngoài không phản hồi. Nếu cleanup bị cắt ngay khi timeout toàn phiên phát sinh, fault hoặc tài nguyên mồ côi có thể còn tồn tại. Do đó, orchestration cần phân biệt:

- Deadline cho công việc chính.
- Grace period để dừng hợp tác và thu thập bằng chứng.
- Cleanup deadline có giới hạn.
- Cơ chế janitor/reaper độc lập để xử lý tài nguyên còn sót sau khi job kết thúc.

### 2.2. Propagate deadline xuống các bước con

Khi phiên bắt đầu, tạo một deadline chung. Mỗi bước tính thời gian còn lại thay vì tự cấp lại toàn bộ timeout. Nếu còn 90 giây, một bước không nên bắt đầu thao tác cần 3 phút mới hoàn tất.

Với hệ thống nhiều dịch vụ, có thể truyền deadline hoặc thời gian còn lại qua context của request. Cần trừ thời gian đã tiêu thụ ở các hop và áp dụng giới hạn cục bộ. Không truyền một timeout cố định mới ở mỗi hop vì tổng thời gian có thể nhân lên theo số tầng.

Deadline nên được xử lý bằng monotonic clock trong cùng tiến trình để tránh wall clock jump làm sai thời lượng. Khi truyền qua mạng, có thể truyền deadline tuyệt đối theo UTC hoặc ngân sách còn lại theo hợp đồng; phía nhận phải tính đến clock skew và không được gia hạn vượt deadline của caller.

## 3. Timeout toàn phiên và cancellation là hai cơ chế khác nhau

Timeout là điều kiện kích hoạt dừng khi hết ngân sách thời gian. Cancellation là tín hiệu yêu cầu công việc đang chạy kết thúc sớm, có thể do người dùng bấm Cancel, pipeline bị hủy, một stage thất bại hoặc runner nhận tín hiệu shutdown.

Một job có thể bị cancel trước timeout. Một job cũng có thể đạt timeout rồi hệ thống gửi cancellation. Trong cả hai trường hợp, code thực thi cần phản ứng theo một quy trình thống nhất nhưng vẫn giữ nguyên nguyên nhân kết thúc để báo cáo.

| Tình huống | Nguyên nhân | Trạng thái nên ghi nhận |
|---|---|---|
| Đạt mục tiêu và cleanup thành công | Hoàn tất bình thường | `SUCCEEDED` |
| Assertion hoặc bước kiểm thử thất bại | Lỗi kiểm thử hoặc lỗi hệ thống | `FAILED` |
| Người dùng/CI chủ động dừng | Yêu cầu hủy | `CANCELLED` |
| Vượt deadline toàn phiên | Hết ngân sách thời gian | `TIMED_OUT` |
| Cleanup không hoàn tất trong grace period | Lỗi teardown | Giữ nguyên nguyên nhân chính và ghi `CLEANUP_FAILED` riêng |
| Runner mất đột ngột | Mất worker hoặc host | `ABORTED/LOST` theo quy ước nền tảng, cần reconcile |

Không biến `TIMED_OUT` thành `CANCELLED` chỉ vì hệ thống dùng cancellation để thực thi timeout. Nguyên nhân kết thúc cần được lưu riêng với trạng thái cleanup để dashboard và báo cáo reliability phân biệt lỗi test, timeout, hủy chủ động và tài nguyên không được dọn.

## 4. Cancellation phải có tính hợp tác

Nhiều runtime không thể dừng an toàn mọi công việc ngay lập tức. Cancellation thường là tín hiệu để code đang chạy kiểm tra và tự kết thúc ở điểm an toàn.

Các cơ chế thường gặp:

- Cancellation token hoặc context được truyền đến các tác vụ con.
- Abort signal cho request, stream hoặc API bất đồng bộ.
- Interrupt hoặc tín hiệu dừng tiến trình.
- Hủy task trong structured concurrency/task group.
- Tín hiệu shutdown từ CI runner hoặc container orchestrator.

Code cần kiểm tra cancellation tại ranh giới hợp lý: trước khi bắt đầu bước mới, giữa các batch, trước retry, sau khi dependency trả kết quả và trước khi tạo tác dụng phụ tiếp theo. Một vòng lặp không kiểm tra cancellation có thể tiếp tục chạy dù phiên đã bị hủy.

### 4.1. Truyền cancellation đến tác vụ con

Nếu job tạo nhiều worker, process hoặc request song song, cancellation phải lan đến các tác vụ thuộc phiên. Không chỉ dừng tiến trình cha trong khi worker con vẫn chạy và tiếp tục ghi dữ liệu.

Structured concurrency giúp nhóm tác vụ có vòng đời gắn với tác vụ cha: khi parent bị hủy, các child được yêu cầu dừng và parent chờ chúng kết thúc trong giới hạn đã định. Với process ngoài hoặc dịch vụ từ xa, cần cơ chế riêng để gửi tín hiệu, thu hồi quyền hoặc đánh dấu tài nguyên cần janitor dọn.

### 4.2. Không retry sau cancellation hoặc deadline

Retry có thể hữu ích khi lỗi tạm thời, nhưng khi job đã bị hủy hoặc deadline đã hết, retry thường làm phiên kéo dài hơn và tạo thêm tác dụng phụ. Trước mỗi lần retry, kiểm tra:

- Cancellation đã được yêu cầu chưa?
- Deadline còn đủ thời gian cho attempt và xử lý kết quả không?
- Thao tác có idempotent hoặc dùng idempotency key không?
- Lỗi có thuộc nhóm được phép retry không?
- Retry có thể làm tăng tải lên dependency đang gặp sự cố không?

Nếu không còn đủ ngân sách, kết thúc attempt và chuyển sang cleanup. Không bắt đầu retry mới chỉ vì một thư viện tự động retry mà không nhận biết deadline của phiên.

## 5. Vòng đời job khi bị hủy

Một mô hình trạng thái giúp mọi thành phần hiểu rõ thời điểm dừng nhận công việc mới và thời điểm cleanup kết thúc.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Runner nhận job
    RUNNING --> SUCCEEDED: Công việc hoàn tất
    RUNNING --> FAILED: Lỗi không phục hồi
    RUNNING --> CANCEL_REQUESTED: Người dùng/CI yêu cầu hủy
    RUNNING --> TIMED_OUT: Hết deadline phiên
    CANCEL_REQUESTED --> CANCELLING: Dừng nhận việc mới
    TIMED_OUT --> CANCELLING: Phát tín hiệu dừng
    CANCELLING --> CLEANING: Tác vụ chính đã dừng hoặc hết grace period
    SUCCEEDED --> CLEANING: Teardown bình thường
    FAILED --> CLEANING: Teardown sau lỗi
    CLEANING --> CANCELLED: Hủy và cleanup hoàn tất
    CLEANING --> TIMED_OUT: Timeout và cleanup hoàn tất
    CLEANING --> FINISHED: Thành công/lỗi và cleanup hoàn tất
    CLEANING --> CLEANUP_FAILED: Cleanup không hoàn tất
    CLEANUP_FAILED --> RECONCILIATION: Đưa tài nguyên vào hàng chờ janitor
    RECONCILIATION --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
    FINISHED --> [*]
```

Sơ đồ là mô hình khái niệm. Nền tảng CI có thể đặt tên trạng thái khác, nhưng cần phân biệt trạng thái công việc chính với trạng thái cleanup. Một job đã bị hủy không có nghĩa mọi tài nguyên đã được giải phóng.

### 5.1. Ngừng nhận công việc mới

Ngay khi nhận cancellation hoặc timeout, job nên:

1. Đánh dấu phiên đang dừng để không nhận test case hoặc batch mới.
2. Ngừng lập lịch worker mới và retry mới.
3. Gửi cancellation đến các task, request và process con.
4. Chờ các thao tác đang chạy kết thúc tại điểm an toàn trong grace period.
5. Ghi nhận operation đang pending hoặc trạng thái chưa xác định.
6. Thu thập bằng chứng tối thiểu trước khi teardown làm mất dữ liệu chẩn đoán.

Nếu job đang tạo fault injection, bước đầu tiên của cleanup thường là gỡ fault hoặc kích hoạt cơ chế tự hết hạn của fault. Không để một network impairment, proxy rule hoặc dependency override tồn tại chỉ vì tiến trình test đã dừng.

### 5.2. Xử lý tác vụ đang ở giữa transaction

Cancellation có thể đến khi transaction đang commit hoặc khi client đã timeout nhưng server vẫn xử lý. Không được giả định thao tác đã thất bại chỉ vì job bị hủy. Cần truy vấn operation ID/idempotency key, chờ trạng thái cuối trong giới hạn hoặc đánh dấu unresolved để reconcile.

Với thao tác có tác dụng phụ, ưu tiên:

- Transaction boundary rõ ràng.
- Idempotency key và deduplication.
- Compensation/rollback theo nghiệp vụ nếu transaction phân tán đã đi qua nhiều bước.
- Lưu operation marker để đối chiếu sau khi runner biến mất.

Không chạy cleanup xóa dữ liệu ngay khi còn operation có thể đang ghi. Hãy dừng producer, chờ hoặc fencing worker, xác minh transaction state rồi mới reset namespace.

## 6. Cleanup phải độc lập với cancellation của công việc chính

Một lỗi triển khai phổ biến là dùng cùng cancellation context cho cả test và cleanup. Khi timeout kích hoạt, context bị hủy; các thao tác cleanup dùng context đó lập tức nhận lỗi cancellation và không chạy được.

Thiết kế tốt tách vòng đời:

- **Work context:** hết hạn khi job bị cancel hoặc timeout.
- **Cleanup context:** được tạo khi chuyển sang teardown, có deadline ngắn và độc lập với cancellation của work context.
- **Janitor context:** do dịch vụ quản lý tài nguyên chạy độc lập, xử lý các cleanup còn sót sau khi runner biến mất.

Cleanup context vẫn phải có giới hạn. Không tạo context không timeout hoặc tiến trình cleanup chạy vô hạn. Nếu cleanup không thể hoàn tất trong grace period, ghi nhận lỗi và chuyển tài nguyên sang cơ chế reconcile có giám sát.

Ví dụ giả mã:

```text
function run_job(session_deadline, cancel_signal):
    work_context = context(deadline=session_deadline,
                           cancellation=cancel_signal)
    result = run_tests(work_context)

    // Tách cleanup khỏi cancellation của work context.
    cleanup_context = context(timeout=cleanup_budget)
    cleanup_result = cleanup_resources(cleanup_context)

    persist_job_result(result, cleanup_result)
```

Đây là mã giả để minh họa vòng đời, không phải API cụ thể. Trong thực tế, cần bảo đảm cleanup được gọi cho mọi đường thoát, kể cả exception, panic, signal và timeout; đồng thời có supervisor hoặc nền tảng điều phối để xử lý trường hợp process bị kill cứng.

## 7. Thiết kế cleanup idempotent và có thể tiếp tục

Cleanup có thể bị gọi nhiều lần: job retry teardown, người dùng bấm Cancel hai lần, signal được gửi lặp hoặc janitor xử lý lại một resource. Do đó, cleanup phải an toàn khi lặp.

Một cleanup idempotent có thể:

- Kiểm tra tài nguyên còn tồn tại trước khi xóa.
- Chỉ gỡ rule nếu rule thuộc run ID hiện tại.
- Giải phóng lock theo owner token, không xóa lock của job khác.
- Dừng process theo PID/container ID đã ghi, xác minh đúng owner.
- Thu hồi credential theo ID của phiên.
- Ghi trạng thái từng bước để có thể tiếp tục từ bước chưa hoàn tất.
- Xem trạng thái “đã được dọn” là kết quả hợp lệ khi chạy lại.

Ví dụ, thao tác xóa namespace của run `reliability-20261210-42` có thể trả về “đã xóa” hoặc “không còn tồn tại”; cả hai đều là trạng thái cleanup thành công. Nhưng không được xóa namespace dùng chung chỉ dựa vào tiền tố tên không đủ duy nhất.

### 7.1. Cleanup journal

Với job tạo nhiều tài nguyên, lưu manifest hoặc cleanup journal gồm resource ID, owner/run ID, trạng thái tạo và trạng thái dọn. Khi runner mất, janitor có thể tìm những tài nguyên chưa được giải phóng.

Ví dụ manifest:

```yaml
run_id: reliability-20261210-42
resources:
  - type: namespace
    id: test-run-42
    owner: reliability-20261210-42
    cleanup: pending
  - type: network_rule
    id: fault-rule-42
    owner: reliability-20261210-42
    cleanup: pending
  - type: credential
    id: test-credential-42
    owner: reliability-20261210-42
    cleanup: pending
```

Đây là ví dụ cấu trúc. Manifest cần được lưu ở nơi vẫn tồn tại khi runner bị xóa. Không đặt nguồn thông tin duy nhất về tài nguyên trong filesystem tạm của runner.

### 7.2. Thứ tự cleanup

Thứ tự phụ thuộc kiến trúc, nhưng một trình tự thường dùng là:

1. Ngừng phát tải và ngừng tạo request/job mới.
2. Gỡ fault injection hoặc khôi phục cấu hình điều khiển.
3. Dừng worker và process con; ngăn chúng tiếp tục ghi.
4. Đối soát operation đang xử lý, commit và message còn pending.
5. Thu thập log, metric, trace và artifact cần giữ.
6. Xóa dữ liệu và namespace riêng của run theo chính sách.
7. Thu hồi credential, token, certificate tạm và network rule.
8. Giải phóng lock, quota reservation và runner resource.
9. Xác minh không còn tài nguyên mồ côi; ghi cleanup result.

Ở một số bài fault injection, cần thu log và snapshot trước khi gỡ fault để giữ bằng chứng. Tuy nhiên, nếu fault có thể gây tác động lan rộng, ưu tiên khôi phục trạng thái an toàn trước rồi mới thu thập dữ liệu còn lại. Thứ tự phải được thiết kế theo mức độ rủi ro và khả năng bảo toàn bằng chứng.

## 8. Xử lý SIGTERM, SIGKILL và runner mất đột ngột

Trong môi trường CI/container, job có thể nhận tín hiệu dừng trước khi bị kết thúc cưỡng bức. Thông thường, `SIGTERM` cho tiến trình cơ hội dừng hợp tác; sau một grace period, nền tảng có thể gửi `SIGKILL` hoặc xóa container/VM.

Không thể dựa vào handler của `SIGKILL` để cleanup vì tiến trình không thể bắt hoặc xử lý tín hiệu này. Ngoài ra, runner có thể mất điện, host crash, network partition hoặc control plane không nhận được trạng thái cuối.

Thiết kế nên có nhiều lớp:

- Handler dừng hợp tác khi nhận tín hiệu có thể xử lý.
- Supervisor theo dõi process group và dừng tiến trình con.
- Resource lease/TTL để tài nguyên tự hết hạn khi owner mất liên lạc.
- Manifest lưu ngoài runner để janitor tìm resource mồ côi.
- Cleanup service độc lập với vòng đời job.
- Reconciliation định kỳ kiểm tra resource theo owner tag và thời hạn.

### 8.1. Process group và tiến trình con

Một test runner có thể khởi chạy browser, load generator, proxy, database container hoặc script phụ. Dừng parent không bảo đảm mọi child process dừng. Nên quản lý process group/job object/container scope để tín hiệu shutdown được truyền tới toàn bộ tiến trình thuộc phiên.

Sau khi gửi tín hiệu dừng, chờ trong grace period và kiểm tra process còn sống hay không. Nếu cần terminate cưỡng bức, ghi lại PID/resource ID và kết quả. Không kill theo tên tiến trình chung nếu có thể ảnh hưởng job khác.

### 8.2. TTL và lease cho tài nguyên ngoài tiến trình

Tài nguyên cloud hoặc dịch vụ ngoài có thể tồn tại sau khi runner biến mất. Gắn owner ID, run ID, creation time và expiration/lease cho mỗi resource. Một janitor có thể xóa resource hết hạn khi xác minh owner không còn active.

TTL chỉ là lớp bảo vệ bổ sung. Không phải mọi loại resource tự hỗ trợ TTL, và việc hết hạn có thể không tức thời. Với fault rule hoặc quyền truy cập có tác động lớn, cần cơ chế tự hết hạn ở chính control plane nếu có, cùng xác minh độc lập sau cleanup.

## 9. Timeout trong các pipeline reliability và CI

Các pipeline reliability có đặc điểm là chạy nhiều dịch vụ, tạo tải kéo dài hoặc chủ động làm suy giảm một dependency. Vì vậy, timeout và cleanup cần gắn với loại thử nghiệm.

### 9.1. Build và setup

Build có thể bị treo do dependency registry, compile hoặc process con. Setup có thể tạo namespace, volume, database và credential. Mỗi bước cần timeout cục bộ, nhưng vẫn phải tuân theo deadline toàn phiên. Nếu setup thất bại giữa chừng, cleanup phải dọn phần tài nguyên đã tạo trước đó.

### 9.2. Soak/endurance test

Soak test thường chạy lâu để phát hiện memory leak, queue tích lũy hoặc suy giảm dần. Session timeout cần đủ dài để quan sát hiện tượng, nhưng vẫn có giới hạn tuyệt đối. Nếu timeout xảy ra, lưu đầy đủ dữ liệu chuỗi thời gian, mốc workload và trạng thái queue trước khi teardown.

Không tự động coi timeout của soak test là test pass chỉ vì đã chạy được phần lớn thời lượng. Kết quả phải ghi `TIMED_OUT` hoặc trạng thái phù hợp, kèm thời lượng thực tế và phần mục tiêu chưa hoàn tất.

### 9.3. Fault injection và chaos test

Job có thể cài network impairment, dừng node, thay đổi routing hoặc tạo dependency latency. Khi cancellation đến, bước ưu tiên là gỡ fault và xác minh hệ thống trở về trạng thái an toàn. Fault controller cần có TTL/lease để rule tự hết hạn nếu runner không thể cleanup.

Một test chỉ được xem là cleanup thành công khi xác minh rule đã gỡ ở điểm điều khiển và traffic/health đã trở về trạng thái dự kiến. Chỉ ghi log “đã gọi lệnh remove” chưa đủ.

### 9.4. Failover và restore test

Job có thể promote replica, thay đổi quyền ghi hoặc khởi động database phục hồi. Nếu bị hủy giữa quá trình, cleanup không được tùy tiện promote lại hoặc xóa dữ liệu đang cần reconcile. Phải xác định trạng thái cluster, fencing, primary hiện hành và transaction đang xử lý trước khi quyết định hành động bù trừ.

Với các thao tác stateful, cleanup có thể chuyển sang trạng thái `NEEDS_RECONCILIATION` để người hoặc controller có quyền chuyên môn tiếp tục. Không ép job thành công nếu môi trường chưa được xác minh an toàn.

## 10. Ví dụ: CI job chạy fault injection và bị hủy

Giả sử pipeline tạo một namespace riêng, chạy load generator, áp dụng network latency cho payment dependency trong 90 giây và đo SLI của luồng tạo đơn. Job có timeout toàn phiên 30 phút và cleanup budget 4 phút.

### 10.1. Chuẩn bị

Trước khi chạy, pipeline tạo run ID duy nhất và lưu manifest gồm namespace, network rule, credential, process ID, dataset marker và dashboard link. Mọi tài nguyên đều có owner tag theo run ID. Fault rule có TTL để tự gỡ nếu controller mất liên lạc.

### 10.2. Nhận cancellation

Sau 12 phút, người dùng hủy pipeline. Orchestrator ghi `CANCEL_REQUESTED` và gửi cancellation tới runner. Runner:

1. Dừng phát request mới.
2. Ngừng retry và yêu cầu worker dừng.
3. Ghi nhận các operation còn pending hoặc chưa rõ kết quả.
4. Gỡ network impairment và xác minh rule không còn hiệu lực.
5. Thu log/metric/trace cùng fault timeline.
6. Dừng process con và xóa namespace riêng.
7. Thu hồi credential, giải phóng lock và ghi cleanup result.

### 10.3. Runner mất trước khi cleanup xong

Giả sử runner bị terminate cưỡng bức sau bước gỡ fault nhưng trước khi xóa namespace. Janitor độc lập đọc manifest, xác minh lease đã hết hạn và runner không còn active, sau đó tiếp tục cleanup namespace và credential. Nếu transaction marker vẫn unresolved, janitor không tự xóa dữ liệu đối chiếu; resource được giữ theo retention để reconciliation.

### 10.4. Kết quả cuối

Job được ghi `CANCELLED`, `cleanup_status=COMPLETED` nếu mọi resource đã được xác minh dọn sạch. Nếu namespace còn tồn tại, job vẫn là `CANCELLED` nhưng cleanup status là `PENDING_RECONCILIATION` hoặc `FAILED`. Báo cáo giữ nguyên nguyên nhân hủy và cung cấp danh sách resource còn lại.

## 11. Ví dụ mã giả cho timeout và cleanup

Mẫu sau minh họa việc tách deadline công việc khỏi cleanup và bảo đảm cleanup chạy trên mọi đường thoát:

```text
function execute_session(config):
    run_id = create_run_id()
    manifest = create_external_manifest(run_id)
    work_deadline = monotonic_now() + config.session_budget
    primary_result = UNKNOWN
    cleanup_result = NOT_STARTED

    try:
        work_context = new_context(deadline=work_deadline)
        resources = provision_resources(work_context, manifest)
        run_tests(work_context, resources)
        primary_result = SUCCEEDED
    catch Timeout:
        primary_result = TIMED_OUT
    catch Cancellation:
        primary_result = CANCELLED
    catch Error as error:
        primary_result = FAILED(error)
    finally:
        stop_accepting_new_work()
        cleanup_context = new_context(timeout=config.cleanup_budget)
        cleanup_result = cleanup_idempotently(cleanup_context, manifest)
        persist_final_state(run_id, primary_result, cleanup_result)

    return primary_result, cleanup_result
```

Đây là mã giả, cần điều chỉnh theo runtime. Trong ngôn ngữ có exception hoặc cancellation propagation, phải bảo đảm cleanup không bị bỏ qua khi cancellation được ném ra. Trong môi trường process có thể bị kill cứng, `finally` không phải cơ chế bảo đảm; manifest, TTL và janitor mới xử lý được phần còn sót.

### 11.1. Cleanup từng bước có trạng thái

Thay vì một lệnh teardown lớn khó biết đã làm đến đâu, có thể ghi nhận từng bước:

```text
cleanup:
  stop_load_generator: completed
  remove_fault_rule: completed
  stop_child_processes: completed
  reconcile_operations: pending
  collect_artifacts: completed
  delete_namespace: pending
  revoke_credentials: pending
  release_lock: completed
```

Nếu runner bị mất, janitor tiếp tục từ những mục chưa hoàn tất. Mỗi bước phải có thể chạy lại và xác minh kết quả. Không đánh dấu completed chỉ vì command đã trả exit code 0 nếu trạng thái thực tế của resource chưa được kiểm tra.

## 12. Thiết kế guardrail cho timeout và cleanup

Guardrail giúp job dừng đúng lúc và giảm nguy cơ cleanup gây ảnh hưởng ngoài phạm vi.

- **Maximum session duration:** giới hạn tuyệt đối cho job.
- **Phase deadline:** giới hạn riêng cho setup, execution, evidence và cleanup.
- **Cancellation grace period:** khoảng thời gian cho tác vụ dừng hợp tác.
- **Cleanup budget:** thời gian tối đa để teardown.
- **Resource TTL/lease:** giới hạn tuổi thọ của tài nguyên ngoài runner.
- **Owner/run tag:** xác định chính xác resource thuộc phiên nào.
- **Kill switch:** dừng workload hoặc fault injection ngay khi có điều kiện bất thường.
- **Retry budget:** giới hạn số lần retry và tổng thời gian retry.
- **Artifact retention:** giữ bằng chứng đủ lâu để điều tra, không giữ dữ liệu nhạy cảm ngoài chính sách.
- **Janitor/reconciliation:** phát hiện và xử lý tài nguyên mồ côi.

Ngưỡng cần phù hợp với tác động. Ví dụ, fault injection trong môi trường dùng chung cần giới hạn tenant và thời gian nghiêm ngặt hơn một job unit test thuần túy. Cleanup không được xóa resource không có owner tag rõ hoặc resource thuộc job khác.

## 13. Kiểm thử chính cơ chế timeout và cleanup

Không nên chỉ tin rằng framework có callback teardown. Cần tạo các tình huống hủy ở nhiều thời điểm và xác minh kết quả sau đó.

| Kịch bản | Điểm kích hoạt | Điều cần xác minh |
|---|---|---|
| Hủy trong setup | Sau khi tạo một phần tài nguyên | Tài nguyên đã tạo được dọn, phần chưa tạo không gây lỗi |
| Hủy giữa test case | Khi request hoặc transaction đang chạy | Không tạo tác dụng phụ trùng; trạng thái unknown được reconcile |
| Hết session deadline | Khi workload còn hoạt động | Không nhận việc mới, retry dừng và cleanup có ngân sách riêng |
| Hủy trong fault injection | Khi network rule hoặc dependency override đang bật | Fault được gỡ hoặc TTL tự hết hạn; hệ thống trở lại trạng thái dự kiến |
| Hủy hai lần | Hai cancellation gần nhau | Cleanup idempotent, không xóa nhầm resource |
| Cleanup timeout | Dependency cleanup không phản hồi | Job báo cleanup failure và resource được đưa vào reconciliation |
| SIGTERM rồi SIGKILL | Runner không dừng trong grace period | Janitor tìm và dọn resource còn lại |
| Runner mất mạng | Control plane không nhận heartbeat | Lease hết hạn và cleanup ngoài tiến trình tiếp tục |
| Job thành công nhưng cleanup lỗi | Test pass, teardown fail | Kết quả test và cleanup được báo riêng |
| Job timeout sau khi artifact được tạo | Hết hạn trong giai đoạn upload/teardown | Artifact cần thiết còn được giữ và job không bị báo pass giả |
| Job chạy lại cùng pipeline | Retry pipeline sau lần hủy | Run ID mới cô lập resource; resource cũ được reconcile |

### 13.1. Xác minh không còn tác động sót lại

Sau cleanup, kiểm tra:

- Không còn fault rule, proxy override hoặc network impairment thuộc run ID.
- Không còn process, container, pod hoặc worker thuộc phiên.
- Không còn lock, lease hoặc quota reservation không cần thiết.
- Namespace, volume, database tạm và queue được xóa hoặc chuyển vào trạng thái lưu giữ có chủ đích.
- Credential, token và certificate tạm đã bị thu hồi hoặc hết hiệu lực.
- Không còn operation đang chạy có thể ghi vào dữ liệu đã dọn.
- Probe và SLI của môi trường trở lại baseline theo tiêu chí.
- Manifest phản ánh đúng resource còn tồn tại và cleanup state.

Nếu một resource không thể dọn, ghi owner, lý do, tuổi, mức độ ảnh hưởng và thời hạn xử lý. Không giấu lỗi cleanup trong log debug không được theo dõi.

## 14. Chỉ số cần theo dõi

| Nhóm | Metric/event | Ý nghĩa |
|---|---|---|
| Session | Session duration, queue time, phase duration | Phiên tiêu thụ thời gian ở giai đoạn nào? |
| Deadline | Deadline remaining, timeout count, timeout reason | Job dừng vì giới hạn nào? |
| Cancellation | Cancel requested, cancel-to-stop latency, child task remaining | Tín hiệu hủy được truyền và thực thi nhanh không? |
| Cleanup | Cleanup duration, cleanup success/failure, retry count | Teardown có hoàn tất trong budget không? |
| Resource | Orphan resource count/age, active lease, process/container count | Có tài nguyên còn sót sau phiên không? |
| Fault injection | Active fault count, fault TTL remaining, removal verification | Có fault nào còn hiệu lực ngoài ý muốn không? |
| Reconciliation | Pending cleanup item, janitor age, reconcile success | Tài nguyên mồ côi được xử lý ra sao? |
| Evidence | Artifact upload duration, missing log/trace, retention result | Bằng chứng có được lưu trước khi dọn không? |
| Reliability | SLI during test, recovery time, data integrity | Cleanup có đưa hệ thống về trạng thái an toàn không? |

Phân rã theo job type, runner pool, môi trường, loại tài nguyên và nguyên nhân kết thúc. Tránh chỉ theo dõi tỷ lệ job thành công; một pipeline có thể có test pass nhưng để lại nhiều tài nguyên mồ côi.

## 15. Những sai lầm thường gặp

- **Chỉ đặt timeout cho từng step:** tổng phiên vẫn có thể kéo dài không giới hạn.
- **Không tính queue/setup/cleanup:** báo cáo thời gian job không phản ánh toàn bộ vòng đời thực tế.
- **Dùng một context đã bị hủy cho cleanup:** teardown bị hủy ngay cùng công việc chính.
- **Giả định `finally` luôn chạy:** process có thể bị SIGKILL, host crash hoặc runner mất đột ngột.
- **Không truyền cancellation đến child process:** worker và generator vẫn chạy sau khi job cha kết thúc.
- **Retry sau khi hết deadline:** tạo thêm tải và làm chậm cleanup.
- **Cleanup không idempotent:** cancellation lặp có thể xóa nhầm hoặc gây lỗi khi resource đã biến mất.
- **Xóa tài nguyên trước khi đối soát transaction:** mất bằng chứng hoặc để thao tác đang chạy ghi vào resource đã xóa.
- **Không gỡ fault injection đầu tiên:** môi trường có thể tiếp tục bị suy giảm sau khi pipeline bị hủy.
- **Chỉ ghi log lệnh cleanup:** không xác minh trạng thái resource thực tế.
- **Không có TTL/lease/janitor:** runner mất là tài nguyên mồ côi vô thời hạn.
- **Dùng tên resource chung:** cleanup có thể ảnh hưởng phiên chạy khác.
- **Gộp cleanup failure vào job status mà không phân biệt:** khó biết test thất bại hay teardown thất bại.
- **Báo timeout như pass vì đã chạy gần hết thời lượng:** che giấu phần kiểm thử chưa hoàn thành.

## 16. Quy trình triển khai timeout và cleanup

1. **Xác định vòng đời phiên:** nêu rõ thời điểm bắt đầu, kết thúc và các giai đoạn thuộc timeout.
2. **Lập ngân sách:** phân bổ queue, setup, execution, retry, evidence và cleanup; chừa grace period.
3. **Tạo deadline chung:** dùng monotonic clock trong tiến trình và propagate ngân sách còn lại xuống task con.
4. **Thiết kế cancellation:** định nghĩa tín hiệu, điểm kiểm tra, cách dừng child process và hành vi khi hủy trong transaction.
5. **Thiết kế resource ownership:** gắn run ID/owner tag, manifest, TTL hoặc lease cho mọi tài nguyên ngoài runner.
6. **Viết cleanup idempotent:** tách cleanup context, có deadline riêng và journal từng bước.
7. **Thiết lập janitor:** lưu manifest ngoài runner, tìm resource hết lease và reconcile có kiểm soát.
8. **Bảo toàn bằng chứng:** thu log, metric, trace, operation marker trước khi xóa dữ liệu cần điều tra.
9. **Kiểm thử các đường hủy:** timeout, cancel, SIGTERM, runner loss, cleanup timeout và cancellation lặp.
10. **Xác minh trạng thái cuối:** kiểm tra fault, process, namespace, lock, credential và operation pending; báo riêng job result và cleanup result.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Khởi tạo run ID và manifest] --> B[Thiết lập session deadline]
    B --> C[Setup và chạy workload]
    C --> D{Hoàn tất hay bị hủy/timeout?}
    D -->|Hoàn tất| E[Thu bằng chứng]
    D -->|Hủy/timeout| F[Ngừng việc mới và truyền cancellation]
    F --> G[Chờ grace period]
    G --> H[Đối soát operation đang chạy]
    H --> I[Gỡ fault và cleanup idempotent]
    E --> I
    I --> J{Cleanup đã xác minh?}
    J -->|Có| K[Ghi trạng thái cuối]
    J -->|Không| L[Đưa vào janitor/reconciliation]
    L --> K
```

## 17. Tiêu chí hoàn tất và báo cáo

Một job automation có timeout và cleanup đáng tin cậy cần ghi:

- Định nghĩa session start/end và phạm vi timeout.
- Timeout tổng, timeout từng phase, grace period và cleanup budget.
- Cách tạo và propagate deadline; loại clock dùng để đo duration.
- Nguyên nhân kết thúc: success, failure, cancellation, timeout hoặc runner loss.
- Cancellation signal, thời gian truyền đến task/process con và kết quả dừng.
- Run ID, manifest, owner tag, resource ID, TTL/lease và cleanup journal.
- Trạng thái operation đang xử lý, transaction chưa rõ kết quả và cách reconcile.
- Kết quả từng bước cleanup, thời gian cleanup và tài nguyên còn sót.
- Bằng chứng fault đã được gỡ, process đã dừng, credential đã thu hồi và môi trường đã trở về baseline.
- Artifact/log/metric/trace được giữ lại và giới hạn retention.
- Kết quả janitor/reconciliation nếu runner không hoàn tất cleanup.

Không kết luận cleanup thành công chỉ vì hàm teardown đã được gọi. Phải xác minh trạng thái tài nguyên ở nơi quản lý thực tế. Nếu runner bị kill cứng, báo rõ phần cleanup do janitor thực hiện hoặc còn pending. Nếu test đã đạt nhưng cleanup thất bại, báo hai kết quả riêng để người vận hành biết môi trường có an toàn cho lần chạy tiếp theo hay không.

Timeout toàn phiên giới hạn thời gian và ngăn job kéo dài ngoài ngân sách. Cleanup khi job bị hủy bảo đảm các tác động tạm thời được gỡ, dữ liệu cần thiết được đối soát và tài nguyên được giải phóng. Khi kết hợp deadline chung, cancellation có tính hợp tác, cleanup độc lập có giới hạn, manifest bền vững và janitor, pipeline reliability có thể kết thúc có kiểm soát ngay cả khi runner hoặc môi trường gặp sự cố.
