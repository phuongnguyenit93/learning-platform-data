# Giữ kết quả lần đầu cùng lịch sử mọi lần chạy lại

Một test có thể thất bại ở lần chạy đầu rồi pass khi được chạy lại. Nếu hệ thống chỉ giữ kết quả cuối, nhóm sẽ mất thông tin quan trọng: lỗi ban đầu, điều kiện xảy ra lỗi, bằng chứng thu thập được và lý do quyết định retry. Báo cáo khi đó có thể hiển thị test xanh dù lần chạy đầu đã phát hiện một vấn đề về độ ổn định hoặc hạ tầng.

Cần quản lý hai lớp dữ liệu riêng. **Attempt record** lưu bất biến kết quả của từng lần thực thi; **execution summary** tổng hợp trạng thái của toàn bộ chuỗi chạy. Khi retry, hệ thống thêm attempt mới và cập nhật summary, không ghi đè attempt trước. Nếu lần đầu fail và lần sau pass, kết quả tổng hợp có thể là passed-after-retry, nhưng lịch sử vẫn thể hiện lần đầu thất bại.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, giữ kết quả lần đầu cùng lịch sử mọi lần chạy lại giúp phân tích flaky test, xác định lỗi tái diễn, đánh giá hiệu quả retry và truy vết thay đổi giữa các lần thực thi. Bài học này trình bày mô hình dữ liệu, quy trình retry, cách giữ artifact và quy tắc báo cáo để không làm mất tín hiệu của lần chạy đầu.

## 1. Vì sao phải giữ kết quả lần đầu?

Kết quả lần đầu phản ánh điều kiện test gặp phải khi bắt đầu thực thi. Retry diễn ra sau đó có thể gặp môi trường, dữ liệu, tải hệ thống hoặc trạng thái dependency khác. Vì vậy, một lần retry thành công không xóa được sự kiện thất bại ban đầu.

Nếu chỉ lưu kết quả cuối, nhóm có thể bỏ lỡ:

- Một test thường xuyên timeout nhưng đôi khi pass khi chạy lại.
- Lỗi race condition chỉ xuất hiện khi worker chạy đồng thời.
- Dependency khởi động chậm hoặc mất kết nối trong một khoảng thời gian.
- Một assertion fail do dữ liệu cũ, sau đó pass vì retry tạo dữ liệu khác.
- Test có side effect không được cleanup đầy đủ trước lần chạy tiếp theo.
- Một thay đổi code làm tăng số lần retry dù tỷ lệ pass cuối vẫn cao.

Giữ lịch sử đầy đủ giúp trả lời ba câu hỏi khác nhau: lần đầu đã xảy ra chuyện gì, các lần retry thay đổi ra sao và trạng thái cuối của logical test execution là gì.

## 2. Phân biệt test case, logical execution và attempt

Không nên dùng một ID duy nhất cho cả test case và từng lần thực thi.

- **Test case ID:** định danh ổn định của test trong suite, ví dụ TC-ORDER-014.
- **Logical execution ID:** định danh một lần yêu cầu thực thi test case trong một run cụ thể.
- **Attempt ID:** định danh riêng cho từng lần thực thi bên trong logical execution.
- **Run ID:** định danh toàn bộ đợt test, có thể chứa nhiều test case và nhiều worker.
- **Retry parent ID:** liên kết attempt mới với logical execution và attempt đầu tiên.

Ví dụ:

| Trường | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| run_id | RUN-2026-120 | Đợt kiểm thử |
| test_case_id | TC-ORDER-014 | Test case trong suite |
| execution_id | EXE-RUN120-TCORDER014 | Một lần yêu cầu thực thi test |
| attempt_id | ATT-EXE014-01 | Lần chạy đầu |
| attempt_number | 1 | Thứ tự lần chạy |
| retry_of | null | Attempt đầu không có attempt cha |
| attempt_id tiếp theo | ATT-EXE014-02 | Lần retry thứ hai |
| retry_of | ATT-EXE014-01 | Liên kết với attempt đầu |

Một lần chạy lại thủ công vào ngày khác có thể là logical execution mới, dù dùng cùng test case ID. Nếu đó là retry của cùng một execution trong cùng một chuỗi, giữ nguyên execution ID và tăng attempt number. Quy tắc này giúp phân biệt retry tự động với việc người dùng chủ động chạy lại test để điều tra.

## 3. Mô hình hai lớp: attempt history và execution summary

Attempt history là nhật ký các lần thực thi. Mỗi record nên được append sau khi attempt kết thúc và không bị sửa thành kết quả của attempt khác.

Execution summary là bản tổng hợp được cập nhật khi có attempt mới. Nó có thể chứa trạng thái đầu tiên, trạng thái cuối, số attempt, classification và quyết định retry.

| Dữ liệu | Attempt history | Execution summary |
|---|---|---|
| Kết quả lần đầu | Lưu đầy đủ | Tham chiếu attempt đầu |
| Kết quả từng retry | Một record riêng cho mỗi lần | Số attempt và trạng thái cuối |
| Stack trace | Giữ theo attempt | Có thể tham chiếu lỗi đầu và lỗi cuối |
| Artifact | Đường dẫn theo attempt | Danh sách artifact nổi bật |
| Retry reason | Ghi lý do cho attempt tiếp theo | Chính sách retry đã áp dụng |
| Flaky classification | Không sửa kết quả attempt | Trạng thái phân loại của execution |
| Final outcome | Không ghi đè | Cập nhật sau mỗi attempt |

Không đặt kết quả cuối vào trường result của attempt đầu. Nếu schema hiện tại chỉ có một trường status, cần mở rộng thành danh sách attempt hoặc bảng riêng có quan hệ với execution.

## 4. Vòng đời của một logical execution

Một logical execution có thể đi qua các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running: start attempt 1
    Running --> Passed: attempt passes
    Running --> Failed: attempt fails
    Running --> TimedOut: deadline exceeded
    Running --> Cancelled: cancellation confirmed
    Failed --> RetryDecision
    TimedOut --> RetryDecision
    RetryDecision --> Running: retry allowed
    RetryDecision --> Exhausted: retry denied or limit reached
    Passed --> [*]
    Exhausted --> [*]
    Cancelled --> [*]
~~~

Mỗi lần chuyển trạng thái cần ghi timestamp và actor hoặc thành phần tạo ra sự kiện. Trạng thái Queued/Running thuộc execution lifecycle; Passed/Failed/TimedOut/Cancelled thuộc attempt result. RetryDecision là một quyết định riêng, cần lưu policy, reason và số attempt còn lại.

Nếu attempt đầu fail và attempt thứ hai pass, execution summary phải thể hiện đã pass sau retry. Nếu tất cả attempt đều fail, summary là failed-after-retries hoặc exhausted. Nếu không thể xác định kết quả do runner mất liên lạc, dùng trạng thái inconclusive hoặc lost thay vì tự suy ra pass/fail.

## 5. Nội dung tối thiểu của một attempt record

Mỗi attempt cần đủ dữ liệu để hiểu độc lập mà không phải dựa vào trạng thái mutable của attempt khác.

Các trường nên có:

- run_id, test_case_id, execution_id, attempt_id và attempt_number.
- started_at, finished_at và duration.
- Kết quả: passed, failed, timed_out, cancelled, infrastructure_error hoặc lost.
- Failure category và exception/stack trace đã làm sạch.
- Trigger: initial, automatic_retry, manual_retry hoặc CI_rerun.
- Retry reason và policy version nếu attempt được tạo do retry.
- Build ID, commit, suite revision, environment và config fingerprint.
- Worker ID, host/container identity và concurrency setting.
- Seed, test data namespace, dependency versions và correlation IDs nếu có.
- Artifact references: test report, log, screenshot, request/response đã redact, thread dump.
- Cleanup result và tài nguyên còn tồn tại sau attempt.

Không lưu token, password hoặc raw secret trong attempt record. Dùng principal alias, secret version hoặc fingerprint đã được phê duyệt khi cần liên kết cấu hình.

## 6. Append-only history và tính toàn vẹn dữ liệu

Attempt history nên có tính append-only: mỗi attempt được thêm thành một record mới. Khi cần sửa metadata do lỗi nhập liệu, lưu correction event hoặc audit record thay vì âm thầm đổi kết quả gốc.

Một cấu trúc lưu trữ khái niệm:

~~~text
test_execution
  execution_id
  run_id
  test_case_id
  first_attempt_id
  latest_attempt_id
  attempt_count
  aggregate_status
  flaky_classification

test_attempt
  attempt_id
  execution_id
  attempt_number
  trigger
  started_at
  finished_at
  result
  failure_category
  failure_summary
  artifact_manifest
  cleanup_status

retry_decision
  decision_id
  execution_id
  source_attempt_id
  allowed
  reason
  policy_version
  decided_at
~~~

Có thể lưu trong database quan hệ, document store hoặc artifact index. Điều quan trọng là mỗi attempt có ID riêng, liên kết rõ ràng với execution và được ghi trước khi summary được cập nhật.

Nếu cần bảo vệ tính toàn vẹn cao hơn, có thể lưu event sequence hoặc checksum cho manifest. Không cần biến mọi test report thành hệ thống audit phức tạp; mức độ bất biến phải tương xứng với yêu cầu truy vết.

## 7. Ví dụ JSON cho lần đầu và retry

Ví dụ dưới đây mô tả một execution có hai attempt. Lần đầu timeout; lần thứ hai pass:

~~~json
{
  "execution_id": "EXE-RUN120-TCORDER014",
  "run_id": "RUN-2026-120",
  "test_case_id": "TC-ORDER-014",
  "first_attempt_id": "ATT-EXE014-01",
  "latest_attempt_id": "ATT-EXE014-02",
  "attempt_count": 2,
  "aggregate_status": "PASSED_AFTER_RETRY",
  "attempts": [
    {
      "attempt_id": "ATT-EXE014-01",
      "attempt_number": 1,
      "trigger": "INITIAL",
      "result": "TIMED_OUT",
      "failure_category": "DEPENDENCY_TIMEOUT",
      "started_at": "2026-12-11T09:10:00Z",
      "finished_at": "2026-12-11T09:10:30Z",
      "artifacts": [
        "attempt-01/test-report.xml",
        "attempt-01/application.log",
        "attempt-01/dependency-state.json"
      ]
    },
    {
      "attempt_id": "ATT-EXE014-02",
      "attempt_number": 2,
      "trigger": "AUTOMATIC_RETRY",
      "retry_of": "ATT-EXE014-01",
      "retry_reason": "Dependency recovered; operation was safe to retry",
      "result": "PASSED",
      "started_at": "2026-12-11T09:10:42Z",
      "finished_at": "2026-12-11T09:10:51Z",
      "artifacts": [
        "attempt-02/test-report.xml",
        "attempt-02/application.log"
      ]
    }
  ]
}
~~~

Đây là cấu trúc minh họa. Timestamp, ID và đường dẫn thực tế phải được tạo từ lần chạy. Aggregate status không thay thế result của từng attempt.

## 8. Ghi nhận attempt đầu trước khi quyết định retry

Thứ tự xử lý sau khi test kết thúc rất quan trọng. Nếu retry bắt đầu trước khi attempt đầu được lưu, log hoặc report có thể bị ghi đè bởi lần chạy mới.

Quy trình nên là:

1. Thu thập kết quả test và exception.
2. Dừng hoạt động còn sót của attempt nếu cần.
3. Lưu test report, log và diagnostics.
4. Tạo attempt record bất biến.
5. Xác minh attempt record đã được lưu.
6. Đánh giá retry policy.
7. Ghi retry decision.
8. Nếu được phép, tạo attempt ID mới và bắt đầu retry.

Nếu artifact upload tới storage bên ngoài, cần xác nhận upload hoàn tất hoặc ghi rõ artifact còn pending. Không đánh dấu attempt đã có đủ bằng chứng nếu file chưa được lưu thành công.

Nếu hệ thống lưu dữ liệu qua nhiều bước, dùng transaction hoặc trạng thái capture_pending/capture_complete. Khi collector lỗi, giữ failure record tối thiểu và ghi rõ nguồn bằng chứng nào chưa lấy được.

## 9. Giữ nguyên lỗi và stack trace đầu tiên

Failure đầu tiên thường là bằng chứng tốt nhất về điều kiện ban đầu. Khi retry, lỗi sau có thể khác: timeout ban đầu, connection reset ở lần hai hoặc assertion fail ở lần ba.

Không gộp stack trace thành một trường text bị ghi đè. Mỗi attempt cần lưu:

- Exception type và message.
- Stack trace đầy đủ đã loại bỏ dữ liệu nhạy cảm.
- Root cause chain.
- Failure category.
- Request/operation/correlation ID.
- Test step hoặc assertion liên quan.
- Timestamp và duration.
- Artifact chứa log tương ứng.

Execution summary có thể hiển thị first_failure và latest_failure để người đọc xem nhanh. Tuy nhiên, các trường đó chỉ là tham chiếu đến attempt record, không phải bản sao có thể sửa độc lập.

Nếu retry pass, vẫn giữ lỗi đầu tiên để phân tích flaky test. Không chuyển first_failure thành null chỉ vì kết quả cuối đã pass.

## 10. Thu thập artifact riêng cho từng attempt

Mỗi attempt cần thư mục hoặc namespace riêng. Nếu mọi lần chạy ghi vào cùng test-report.xml hoặc application.log, attempt mới có thể ghi đè bằng chứng cũ.

Một cấu trúc thư mục:

~~~text
artifacts/
  RUN-2026-120/
    TC-ORDER-014/
      EXE-RUN120-TCORDER014/
        attempt-01/
          result.json
          test-report.xml
          stdout.log
          application.log
          dependency-state.json
          failure-screenshot.png
          cleanup-summary.json
        attempt-02/
          result.json
          test-report.xml
          stdout.log
          application.log
          cleanup-summary.json
        execution-summary.json
        attempt-history.json
~~~

Artifact path nên chứa execution ID và attempt number hoặc attempt ID. Không chỉ dùng tên test case vì cùng test có thể chạy nhiều lần trong cùng run.

Giữ file gốc của từng attempt. Có thể tạo thêm report tổng hợp cho người đọc, nhưng report tổng hợp không được thay thế artifact gốc.

## 11. Lưu thời điểm và thời lượng nhất quán

Timestamp giúp so sánh các attempt và liên kết với log hệ thống. Dùng định dạng ISO 8601 có timezone, ưu tiên UTC khi lưu dữ liệu tập trung.

Mỗi attempt nên ghi:

- started_at: thời điểm runner bắt đầu attempt.
- test_started_at: thời điểm framework bắt đầu test nếu khác.
- finished_at: thời điểm attempt kết thúc.
- duration_ms: thời lượng đo bằng monotonic clock trong process.
- captured_at: thời điểm artifact được lưu nếu khác thời điểm test kết thúc.

Không tính duration chỉ bằng cách trừ hai wall-clock timestamp nếu đồng hồ có thể điều chỉnh trong lúc chạy. Dùng monotonic clock để đo elapsed time; dùng wall clock để liên kết log giữa hệ thống.

Ghi nhận clock skew nếu runner và service có thời gian không đồng bộ. Timestamp khác nhau vài giây có thể khiến nhóm hiểu sai thứ tự giữa timeout, retry và event.

## 12. Retry không được ghi đè hoặc tái sử dụng attempt ID

Mỗi lần retry cần có attempt ID mới và attempt number tăng đơn điệu trong logical execution. Không tái sử dụng ID ngay cả khi attempt trước bị hủy giữa setup.

Nếu runner crash trước khi ghi attempt hoàn chỉnh, có thể tạo attempt record trạng thái LOST hoặc INCOMPLETE dựa trên lease/heartbeat và metadata đã có. Khi chạy lại, attempt mới vẫn nhận ID mới; không giả vờ attempt cũ chưa từng tồn tại.

Để tránh hai worker cùng tạo attempt number giống nhau, cấp attempt number bằng transaction hoặc atomic counter ở nơi lưu execution. Unique constraint trên (execution_id, attempt_number) giúp phát hiện race. Nếu hai retry được yêu cầu đồng thời, chỉ một retry decision/claim được phép tạo attempt kế tiếp.

## 13. Phân biệt retry, rerun và resume

Các hành động này có ý nghĩa khác nhau:

| Hành động | Ý nghĩa | Liên kết lịch sử |
|---|---|---|
| Retry | Chạy lại cùng logical execution theo policy | Cùng execution ID, attempt mới |
| Manual retry | Người dùng yêu cầu thử lại sau khi xem failure | Cùng execution nếu tiếp tục điều tra cùng sự kiện |
| Rerun | Tạo lần thực thi mới của test hoặc suite | Execution ID mới, có thể tham chiếu execution trước |
| Resume | Tiếp tục workflow hoặc run bị gián đoạn | Cùng run/workflow ID, ghi resume event |
| Rebuild/retest | Chạy với build hoặc commit khác | Execution mới và liên kết với build cũ để so sánh |

Không gộp một lần rerun sau khi sửa code vào chuỗi retry của build cũ. Nếu commit hoặc test suite revision thay đổi, cần logical execution mới để kết quả có thể so sánh đúng.

## 14. Quyết định retry dựa trên failure category

Không phải lỗi nào cũng nên retry. Retry phù hợp nhất với lỗi tạm thời có bằng chứng và thao tác có thể thực hiện lại an toàn.

| Failure category | Retry? | Điều kiện |
|---|---|---|
| Dependency unavailable tạm thời | Có thể | Dependency đã phục hồi và dữ liệu có thể reset |
| Network timeout | Có điều kiện | Xác minh request có thể đã được xử lý hay chưa |
| HTTP 429 | Có thể | Tôn trọng Retry-After và deadline tổng |
| HTTP 5xx tạm thời | Có điều kiện | Side effect và idempotency đã được đánh giá |
| Assertion mismatch | Thường không | Chỉ retry nếu có policy điều tra flaky cụ thể |
| Validation error/4xx xác định | Không | Sửa input hoặc test expectation |
| Authentication/authorization error | Không tự động | Kiểm tra credential, scope và cấu hình |
| Test data collision | Không retry mù quáng | Cô lập hoặc tạo namespace hợp lệ |
| Runner crash/lost | Có thể rerun | Lưu trạng thái incomplete và kiểm tra side effect |
| Cleanup failure | Không chạy lại test ngay | Xử lý resource còn sót trước |

Failure category phải được ghi theo bằng chứng, không chỉ dựa vào tên exception. Một SocketTimeoutException có thể xảy ra trước khi server nhận request hoặc sau khi server đã commit side effect nhưng response bị mất.

## 15. Giới hạn số lần retry và tổng thời gian

Retry policy cần giới hạn:

- Số attempt tối đa.
- Deadline tổng cho toàn logical execution.
- Thời gian chờ giữa các attempt.
- Backoff và jitter.
- Timeout của từng attempt.
- Thời gian tối đa dành cho diagnostics và cleanup.

Ví dụ policy:

~~~yaml
retry:
  max_attempts: 3
  retryable_categories:
    - DEPENDENCY_TIMEOUT
    - TRANSIENT_NETWORK
    - HTTP_429
  backoff:
    initial_ms: 500
    multiplier: 2
    max_ms: 4000
    jitter: true
  execution_deadline_ms: 90000
  preserve_first_failure: true
  preserve_all_attempt_artifacts: true
~~~

Trong ví dụ, max_attempts bao gồm lần đầu. Một execution có thể chạy tối đa ba lần, không phải một lần đầu cộng thêm ba retry. Cần ghi rõ quy ước này trong policy để người vận hành không hiểu sai.

Deadline tổng bao gồm thời gian chạy attempt, thu thập artifact, cleanup và backoff nếu những bước này nằm trong execution budget. Không để mỗi attempt có timeout riêng nhưng toàn bộ chuỗi retry kéo dài vô hạn.

## 16. Backoff và jitter

Nếu nhiều test cùng retry ngay sau một outage, chúng có thể tạo tải đột biến lên dependency vừa phục hồi. Exponential backoff làm tăng khoảng chờ giữa các attempt; jitter thêm biến thiên để phân tán request.

Ví dụ:

~~~text
attempt 1 fails
wait about 500 ms
attempt 2 fails
wait about 1000 ms plus/minus jitter
attempt 3 starts if deadline and policy allow
~~~

Giá trị thực tế phải phù hợp với SLA, Retry-After và deadline tổng. Nếu server trả Retry-After, policy cần tôn trọng giá trị đó trong giới hạn được cấu hình.

Không dùng backoff để che lỗi kéo dài hoặc retry không giới hạn. Nếu dependency không phục hồi trong deadline, kết thúc execution với trạng thái rõ ràng và giữ bằng chứng.

## 17. Timeout và trạng thái không xác định

Timeout không luôn có nghĩa thao tác thất bại. Client có thể hết thời gian chờ trong khi server vẫn đang xử lý hoặc đã commit dữ liệu.

Khi timeout:

1. Ghi timeout phase: connect, response, async operation, test framework hay cleanup.
2. Lưu request ID, correlation ID, operation ID và idempotency key.
3. Xác minh server đã nhận hoặc xử lý request chưa.
4. Nếu có operation status endpoint, truy vấn trạng thái trước khi gửi lại command.
5. Nếu không thể xác định outcome, đánh dấu attempt là TIMED_OUT hoặc OUTCOME_UNKNOWN.
6. Chỉ retry khi side effect được kiểm soát và policy cho phép.

Không đổi timeout thành FAILED chung chung rồi retry mọi request. Một lần POST đã được server xử lý nhưng response bị mất có thể tạo dữ liệu trùng nếu retry với idempotency key mới.

## 18. Không để attempt timeout tiếp tục chạy song song với retry

Một vấn đề nghiêm trọng là attempt cũ bị timeout ở phía runner nhưng thread/process hoặc request phía server vẫn tiếp tục hoạt động. Nếu attempt mới bắt đầu ngay, hai attempt có thể cùng thay đổi database, queue hoặc tài nguyên test.

Trước khi retry:

- Hủy task hoặc process cũ nếu có thể.
- Chờ xác nhận cancellation hoặc hết lease của attempt cũ.
- Đóng connection/subscription của attempt cũ.
- Kiểm tra operation server-side theo operation ID.
- Dùng namespace attempt riêng nếu dữ liệu có thể tách.
- Dùng fencing/version để ngăn attempt cũ ghi sau khi attempt mới bắt đầu, nếu hệ thống hỗ trợ.

Nếu không thể chứng minh attempt cũ đã dừng, không chạy retry có side effect trên cùng tài nguyên. Đánh dấu execution inconclusive hoặc cần điều tra. Chỉ timeout ở client không phải bằng chứng rằng worker phía server đã dừng.

## 19. Idempotency và dữ liệu giữa các attempt

Retry một thao tác ghi cần hiểu idempotency. Với cùng một ý định nghiệp vụ, idempotency key nên được giữ ổn định nếu API hỗ trợ. Tạo key mới cho mỗi retry có thể khiến server tạo nhiều resource.

Phân biệt hai loại định danh:

- Logical operation key: ổn định qua retry của cùng một thao tác nghiệp vụ.
- Attempt resource namespace: riêng cho từng attempt để lưu log, screenshot, report và dữ liệu chẩn đoán.

Dữ liệu test có thể được reuse hoặc tạo mới tùy mục tiêu:

| Trường hợp | Chiến lược dữ liệu |
|---|---|
| Replay cùng lỗi với cùng state | Giữ cùng fixture/seed và namespace đã lưu |
| Retry thao tác idempotent | Giữ logical idempotency key |
| Test cần môi trường sạch | Tạo namespace attempt mới và ghi liên kết với execution |
| Attempt trước tạo side effect chưa rõ | Tra cứu và reconcile trước khi tạo lại |
| Cleanup chưa hoàn tất | Dừng retry cho tới khi xử lý residue |

Không xóa dữ liệu attempt đầu trước khi đã thu thập artifact và xác minh side effect. Nếu attempt mới dùng dữ liệu mới, báo cáo cần ghi rõ để người đọc không coi hai lần chạy là hoàn toàn cùng điều kiện.

## 20. Phân loại flaky test mà không xóa tín hiệu lần đầu

Một test pass sau retry có thể được phân loại là passed-after-retry hoặc flaky-candidate. Không nên tự động coi mọi pass sau retry là flaky đã xác nhận; cần xem failure category, lịch sử nhiều lần chạy và thay đổi môi trường.

Một số phân loại hữu ích:

- **Stable pass:** attempt đầu pass.
- **Stable fail:** attempt đầu fail và không có retry hoặc retry đều fail.
- **Passed after retry:** attempt đầu fail, một attempt sau pass.
- **Flaky confirmed:** có bằng chứng test cho kết quả không ổn định trong điều kiện tương đương.
- **Infrastructure transient:** failure có nguyên nhân hạ tầng tạm thời được xác nhận.
- **Inconclusive:** không đủ bằng chứng để kết luận do runner mất hoặc outcome không rõ.
- **Retry exhausted:** đã dùng hết giới hạn mà không pass.

Giữ classification tách khỏi attempt result. Một attempt vẫn là FAILED dù execution sau đó được phân loại PASSED_AFTER_RETRY. Điều này giúp dashboard vừa thể hiện kết quả cuối, vừa đo được độ ổn định.

## 21. Báo cáo kết quả đầu tiên và kết quả cuối cùng

Báo cáo cần hiển thị tối thiểu:

- First attempt result.
- Final/aggregate result.
- Attempt count.
- Retry reason và policy.
- Thời gian tổng và thời gian từng attempt.
- Failure category đầu tiên và lỗi gần nhất.
- Artifact link theo attempt.
- Flaky classification hoặc trạng thái điều tra.
- Cleanup status của từng attempt.

Ví dụ bảng hiển thị:

| Attempt | Kết quả | Thời lượng | Lý do |
|---|---|---:|---|
| 1 | TIMED_OUT | 30 s | Dependency timeout |
| 2 | FAILED | 8 s | Assertion mismatch |
| 3 | PASSED | 7 s | Retry cuối thành công |

Execution summary trong trường hợp này là PASSED_AFTER_RETRY, nhưng test có hai attempt thất bại và cần được điều tra. Không hiển thị đơn giản là PASS màu xanh mà bỏ đi thông tin retry.

## 22. Tổng hợp JUnit XML và report của CI

Nhiều test framework tạo report JUnit XML cho mỗi lần chạy. Định dạng này không có một quy ước thống nhất để biểu diễn mọi lần retry và lịch sử của chúng. Nếu retry ghi đè file XML cũ, kết quả đầu tiên có thể biến mất.

Cách tổ chức an toàn:

1. Mỗi attempt ghi report vào đường dẫn riêng.
2. Giữ file report gốc của framework.
3. Tạo attempt manifest chứa execution ID, attempt ID và report path.
4. Tạo report tổng hợp riêng, có quy tắc rõ về final status và retry history.
5. Không xóa report đầu tiên khi tạo report tổng hợp.
6. Khi upload artifact, dùng điều kiện luôn chạy kể cả khi test fail hoặc timeout.

Nếu cần xuất một JUnit XML tổng hợp cho CI, ghi chú retry trong properties, system-out hoặc cấu trúc report mà công cụ CI hỗ trợ. Giữ attempt manifest làm nguồn dữ liệu đầy đủ vì một XML duy nhất có thể không biểu diễn hết lịch sử.

## 23. Phân tích xu hướng retry

Lịch sử attempt giúp theo dõi độ ổn định qua build và môi trường.

Một số chỉ số:

| Chỉ số | Cách hiểu |
|---|---|
| First-attempt pass rate | Tỷ lệ logical execution pass ngay lần đầu |
| Passed-after-retry rate | Tỷ lệ execution chỉ pass sau ít nhất một retry |
| Retry rate | Tỷ lệ execution có nhiều hơn một attempt |
| Retry exhaustion rate | Tỷ lệ execution dùng hết attempt mà vẫn không pass |
| Attempts per execution | Số attempt trung bình trên mỗi logical execution |
| Retry recovery rate | Tỷ lệ execution có retry và sau đó pass |
| First-failure category distribution | Nhóm nguyên nhân của failure đầu tiên |
| Artifact completeness | Tỷ lệ attempt có đủ artifact bắt buộc |

Cần định nghĩa mẫu số. Ví dụ first-attempt pass rate dùng số logical execution có attempt đầu hợp lệ làm mẫu số; không tính từng attempt như một test case riêng. Nếu tính pass rate từ attempt cuối, hãy đặt tên khác để tránh nhầm với first-attempt pass rate.

Theo dõi theo test suite, build, worker, dependency và môi trường. Retry rate tăng đột ngột có thể báo hiệu hạ tầng suy giảm dù final pass rate vẫn cao.

## 24. Retention và bảo vệ artifact

Attempt history và artifact có thể tăng nhanh nếu retry nhiều. Cần có retention policy theo mức độ điều tra và dữ liệu chứa trong artifact.

Nguyên tắc:

- Giữ đầy đủ attempt history trong thời gian cần cho phân tích xu hướng và audit.
- Giữ lâu hơn artifact của failure đầu tiên hoặc execution có flaky classification.
- Có thể rút ngắn retention của artifact pass ổn định nhưng vẫn giữ metadata.
- Redact token, cookie, password, dữ liệu cá nhân và payload nhạy cảm.
- Phân quyền artifact theo nhóm cần điều tra.
- Lưu checksum hoặc manifest nếu cần xác minh file không bị thay đổi.
- Không lưu raw secret chỉ để hỗ trợ replay.
- Ghi rõ artifact nào hết hạn hoặc không upload được.

Khi xóa artifact theo retention, không xóa metadata attempt. Có thể giữ record và thay artifact reference bằng trạng thái expired để lịch sử vẫn phản ánh sự kiện đã xảy ra.

## 25. Retry thủ công và ghi nhận người quyết định

Retry thủ công cần được phân biệt với automatic retry. Lưu:

- Actor hoặc role yêu cầu retry.
- Thời điểm và lý do.
- Attempt nguồn được chọn để retry.
- Build/commit có giữ nguyên hay đã thay đổi.
- Policy override nếu có.
- Quyết định về reuse data hoặc tạo namespace mới.

Nếu người vận hành thay đổi commit hoặc cấu hình trước khi chạy lại, đó có thể là execution mới chứ không còn là retry của cùng điều kiện. Liên kết execution mới với execution cũ bằng rerun_of hoặc investigation_reference để giữ quan hệ lịch sử.

Không xóa attempt cũ hoặc sửa kết quả gốc để phản ánh quyết định thủ công sau đó.

## 26. Ví dụ orchestrator quản lý retry

Ví dụ Java dưới đây minh họa append attempt record và giữ kết quả đầu tiên. Các interface store, runner và policy đại diện cho thành phần của dự án:

~~~java
public final class RetryCoordinator {
    private final AttemptStore attemptStore;
    private final ExecutionStore executionStore;
    private final RetryPolicy retryPolicy;
    private final AttemptRunner runner;

    public RetryCoordinator(
            AttemptStore attemptStore,
            ExecutionStore executionStore,
            RetryPolicy retryPolicy,
            AttemptRunner runner) {
        this.attemptStore = attemptStore;
        this.executionStore = executionStore;
        this.retryPolicy = retryPolicy;
        this.runner = runner;
    }

    public ExecutionSummary execute(ExecutionRequest request) {
        ExecutionSummary summary =
            executionStore.createIfAbsent(request.executionId());

        int nextAttempt = summary.attemptCount() + 1;

        while (true) {
            AttemptResult result = runner.run(
                request,
                nextAttempt
            );

            AttemptRecord record = AttemptRecord.from(
                request,
                nextAttempt,
                result
            );

            attemptStore.append(record);

            summary = executionStore.recordAttempt(
                request.executionId(),
                record
            );

            if (result.isPassed()) {
                return summary;
            }

            RetryDecision decision = retryPolicy.evaluate(
                request,
                record,
                summary
            );

            executionStore.recordRetryDecision(
                request.executionId(),
                decision
            );

            if (!decision.allowed()) {
                return executionStore.markExhaustedOrFailed(
                    request.executionId(),
                    decision.reason()
                );
            }

            nextAttempt++;
        }
    }
}
~~~

Đây là pseudocode về orchestration, chưa bao gồm deadline, backoff, cancellation và diagnostics. Trong triển khai thực tế, runner phải bảo đảm attempt cũ đã kết thúc hoặc được cô lập trước khi attempt mới bắt đầu. attemptStore.append nên có unique constraint cho attempt ID và attempt number; executionStore.recordAttempt phải giữ first_attempt_id bất biến.

Nếu process chết sau khi append attempt nhưng trước khi cập nhật summary, summary cần được rebuild từ attempt history hoặc cập nhật qua transaction/outbox. Không tạo attempt mới dựa trên summary cũ nếu store đã có attempt vừa ghi.

## 27. Ví dụ retry policy và retry decision record

Một retry decision cần có lý do có thể kiểm tra:

~~~json
{
  "decision_id": "DEC-EXE014-01",
  "execution_id": "EXE-RUN120-TCORDER014",
  "source_attempt_id": "ATT-EXE014-01",
  "allowed": true,
  "reason": "DEPENDENCY_TIMEOUT",
  "policy_version": "retry-policy-v3",
  "attempt_limit": 3,
  "attempts_used": 1,
  "remaining_deadline_ms": 48000,
  "decided_at": "2026-12-11T09:10:31Z"
}
~~~

Không chỉ ghi retry_allowed=true. Cần lưu category, policy version và các giới hạn tại thời điểm quyết định. Nếu policy thay đổi sau đó, người điều tra vẫn biết vì sao attempt thứ hai đã được phép chạy.

## 28. Khi retry thành công nhưng lần đầu vẫn cần defect

Không phải mọi lần đầu fail rồi retry pass đều cần defect sản phẩm. Tuy nhiên, không nên bỏ qua failure đầu tiên.

Tạo hoặc liên kết defect khi:

- Failure đầu tiên chỉ ra lỗi chức năng có thể tái hiện.
- Flaky behavior ảnh hưởng người dùng hoặc pipeline thường xuyên.
- Dependency hoặc test infrastructure không đáp ứng SLO.
- Race condition hoặc data leakage xuất hiện khi parallel execution.
- Retry che giấu một lỗi nghiêm trọng hoặc side effect sai.
- Tỷ lệ first-attempt failure tăng sau một thay đổi.

Defect record nên tham chiếu execution ID và attempt ID cụ thể, nhất là attempt đầu. Nếu defect đã tồn tại, thêm execution mới làm bằng chứng thay vì tạo defect trùng.

## 29. Những sai lầm thường gặp

**Chỉ lưu kết quả cuối:** mất failure ban đầu và làm sai số liệu độ ổn định. Giữ attempt history bất biến.

**Retry ghi đè test-report.xml:** artifact cũ biến mất. Dùng thư mục riêng theo attempt.

**Đếm mỗi attempt như một test case:** làm sai mẫu số pass rate. Tính metrics theo logical execution.

**Gọi mọi pass sau retry là flaky:** có thể là lỗi hạ tầng tạm thời hoặc dữ liệu. Phân loại theo bằng chứng và lịch sử.

**Retry assertion failure vô điều kiện:** kéo dài pipeline và che lỗi sản phẩm. Retry theo failure category và policy.

**Tạo idempotency key mới ở mỗi retry:** tạo side effect trùng. Giữ key của cùng ý định nghiệp vụ.

**Retry khi attempt timeout vẫn đang chạy:** hai attempt cùng sửa tài nguyên. Xác nhận cancellation hoặc cô lập trước.

**Không lưu retry decision:** không biết vì sao hệ thống chạy lại. Ghi policy version, reason và actor.

**Dùng build mới trong cùng chuỗi retry:** kết quả không còn cùng điều kiện. Tạo execution mới và liên kết rerun_of.

**Xóa artifact sau khi retry pass:** mất bằng chứng của lỗi đầu. Áp dụng retention riêng cho failure artifact.

**Để cleanup failure che test failure:** mất nguyên nhân chính. Giữ lỗi test làm primary và ghi teardown failure riêng.

**Không giới hạn tổng thời gian:** retry khiến pipeline kéo dài vô hạn. Đặt max attempts và execution deadline.

## 30. Checklist giữ kết quả lần đầu và lịch sử retry

**Trước khi chạy**

- [ ] Tạo run ID, test case ID và logical execution ID.
- [ ] Quy định attempt ID và attempt number duy nhất.
- [ ] Xác định schema lưu attempt history và execution summary riêng.
- [ ] Cấu hình retryable failure categories và max attempts.
- [ ] Đặt deadline tổng, timeout từng attempt và backoff.
- [ ] Xác định artifact bắt buộc cho lần đầu và các lần retry.
- [ ] Quy định idempotency key và cách cô lập test data.
- [ ] Đặt retention, redaction và quyền truy cập artifact.

**Sau mỗi attempt**

- [ ] Lưu result, exception, stack trace và failure category.
- [ ] Thu thập log, report, screenshot và dependency state.
- [ ] Lưu attempt record mới, không ghi đè record cũ.
- [ ] Giữ first_attempt_id và first failure bất biến.
- [ ] Ghi cleanup result và resource còn sót.
- [ ] Tạo retry decision có reason và policy version.
- [ ] Xác nhận attempt cũ đã dừng hoặc được cô lập trước retry.

**Khi tổng hợp execution**

- [ ] Hiển thị first result và final result riêng.
- [ ] Hiển thị attempt count và toàn bộ lịch sử.
- [ ] Phân biệt passed-after-retry với stable pass.
- [ ] Giữ artifact link theo attempt.
- [ ] Tính first-attempt pass rate theo logical execution.
- [ ] Liên kết defect với attempt cụ thể.
- [ ] Ghi rõ nếu outcome inconclusive hoặc artifact thiếu.

**Sau khi chạy**

- [ ] Xác minh manifest và artifact đã được lưu.
- [ ] Kiểm tra không có retry vượt max attempts hoặc deadline.
- [ ] Kiểm tra không có side effect trùng do retry.
- [ ] Giữ metadata attempt ngay cả khi artifact hết retention.
- [ ] Theo dõi retry rate, recovery rate và failure category.
- [ ] Xem xét test có passed-after-retry để xử lý flaky behavior.

## 31. Nguyên tắc vận hành

Giữ kết quả lần đầu cùng lịch sử mọi lần chạy lại cần tuân thủ các nguyên tắc sau:

1. **Mỗi attempt là một record riêng:** không ghi đè kết quả hoặc artifact của lần trước.
2. **Tách execution và attempt:** một logical execution có thể chứa nhiều attempt.
3. **Giữ failure đầu tiên:** lưu exception, stack trace, timestamp và diagnostics trước retry.
4. **Retry có lý do:** ghi failure category, policy version, actor và decision.
5. **Giới hạn retry:** đặt max attempts, backoff và deadline tổng.
6. **Kiểm soát side effect:** xác minh outcome timeout, idempotency và cleanup trước khi chạy lại.
7. **Ngăn attempt chồng lấn:** xác nhận attempt cũ đã dừng hoặc cô lập tài nguyên.
8. **Báo cáo hai kết quả:** first result và aggregate/final result phải được hiển thị riêng.
9. **Đo độ ổn định:** phân biệt stable pass, passed-after-retry, flaky và inconclusive.
10. **Giữ bằng chứng có kiểm soát:** artifact riêng theo attempt, được redact và áp dụng retention rõ ràng.

Khi mỗi lần chạy được lưu như một sự kiện riêng và execution summary chỉ tổng hợp lịch sử, nhóm có thể biết test đã thất bại ra sao trước khi pass, retry có thực sự cần thiết hay đang che giấu vấn đề, và thay đổi nào làm độ ổn định suy giảm. Lần chạy lại trở thành dữ liệu để cải thiện test suite thay vì cách xóa dấu vết của lần thất bại đầu tiên.
