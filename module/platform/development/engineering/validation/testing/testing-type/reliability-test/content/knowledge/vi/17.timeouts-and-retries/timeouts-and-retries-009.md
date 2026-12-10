# Xác minh số lần gọi, tổng thời gian và trạng thái cuối cùng

Retry có thể giúp một thao tác vượt qua lỗi tạm thời, nhưng mỗi lần thử lại cũng tạo thêm lời gọi, độ trễ và tải lên dependency. Một request nghiệp vụ có thể phát sinh nhiều lần gọi mạng; một lần gọi có thể timeout ở client dù dependency đã xử lý xong; và một thao tác có thể kết thúc bằng lỗi sau khi đã tiêu thụ gần hết deadline. Vì vậy, kiểm thử timeout và retry phải xác minh đồng thời **số lần gọi thực tế**, **tổng thời gian từ đầu đến cuối** và **trạng thái cuối cùng**.

Chỉ kiểm tra rằng client cuối cùng nhận được HTTP 200 là chưa đủ. Test cần chứng minh retry không vượt giới hạn, tổng thời gian không vượt deadline, lỗi không retry được được trả về ngay, cancellation được tôn trọng và thao tác ghi không tạo tác dụng nghiệp vụ trùng. Khi dependency phục hồi, ứng dụng phải kết thúc ở trạng thái rõ ràng thay vì tiếp tục retry vô hạn hoặc để request ở trạng thái không xác định.

## 1. Ba điều cần xác minh trong một retry flow

Mỗi kịch bản nên trả lời ba câu hỏi riêng:

1. **Số lần gọi:** Có bao nhiêu attempt được bắt đầu? Có bao nhiêu request đến dependency? Có attempt nào được gửi lại bởi HTTP client, SDK, proxy hoặc tầng khác ngoài retry policy đang kiểm tra?
2. **Tổng thời gian:** Từ lúc caller bắt đầu thao tác đến lúc nhận kết quả cuối cùng mất bao lâu? Thời gian đó gồm connect, TLS, request, response, backoff, queue, retry và xử lý cuối như thế nào?
3. **Trạng thái cuối:** Thao tác thành công, thất bại do lỗi không retry được, hết số attempt, hết deadline, bị hủy hay có kết quả chưa xác định?

Ba câu hỏi liên quan nhưng không thay thế nhau. Ví dụ, policy có thể gọi đúng ba lần nhưng tổng thời gian vượt deadline do backoff và connect timeout. Ngược lại, tổng thời gian ngắn nhưng client đã gửi nhiều request hơn dự kiến do retry ẩn ở transport. Một thao tác có thể trả lỗi timeout dù dependency đã commit; trạng thái cuối ở client khi đó là UNKNOWN chứ không thể khẳng định thao tác thất bại.

## 2. Phân biệt logical operation, attempt và request đến dependency

Đếm retry dễ sai nếu không xác định đơn vị:

- **Logical operation:** một thao tác nghiệp vụ do caller yêu cầu, ví dụ tạo đơn hàng hoặc đọc trạng thái thanh toán.
- **Attempt:** một lần policy thực hiện lời gọi để hoàn thành logical operation. Attempt đầu tiên cũng được tính là một attempt.
- **Wire request:** một request thực sự được gửi qua mạng. Một attempt có thể tạo nhiều wire request nếu transport tự retry, redirect hoặc gửi lại sau lỗi kết nối.
- **Server execution:** số lần dependency thực sự bắt đầu xử lý request.
- **Business effect:** số lần thay đổi nghiệp vụ được commit, ví dụ tạo giao dịch hoặc trừ tiền.

Các con số này có thể khác nhau. Client có thể ghi nhận một attempt nhưng không có request đến server vì DNS/connect thất bại. Server có thể nhận request và commit, nhưng client không nhận response nên gửi attempt tiếp theo. Một proxy hoặc SDK có thể tự retry khiến server thấy nhiều wire request trong một attempt của policy bên ngoài.

Khi viết test, ghi rõ đang xác minh con số nào. Đối với retry policy, thường cần kiểm tra số attempt do policy tạo. Để xác minh tác động thực tế lên dependency, cần đếm request tại server/stub hoặc gateway. Đối với thao tác ghi, cần đối soát số business effect đã commit.

## 3. Định nghĩa rõ ý nghĩa của maxAttempts và maxRetries

Thư viện retry không dùng thuật ngữ thống nhất:

- `maxAttempts` thường là tổng số lần gọi, bao gồm lần đầu.
- `maxRetries` thường là số lần gọi thêm sau lần đầu.

Vì vậy, `maxAttempts = 3` có thể nghĩa là một lần đầu và tối đa hai lần retry. `maxRetries = 3` có thể tạo tối đa bốn lần gọi tổng cộng.

Trước khi test, ghi rõ chính sách bằng một cách diễn đạt không mơ hồ:

> Một logical operation được phép có tối đa 3 attempts tổng cộng: attempt đầu và tối đa 2 retry.

Không chỉ ghi “retry 3 lần”. Người đọc có thể hiểu là ba lần gọi tổng hoặc ba lần gọi lại sau lần đầu.

Nếu có retry ở nhiều tầng, số lần gọi có thể nhân lên. Ví dụ, service retry tối đa 3 attempts và SDK bên dưới cũng retry tối đa 3 attempts cho mỗi lần gọi, có thể tạo đến 9 wire requests. Cần kiểm kê mọi tầng có retry: ứng dụng, HTTP client, database driver, message client, service mesh, gateway và caller bên ngoài.

## 4. Đếm attempt và request bằng correlation ID

Mỗi logical operation nên có một operation ID ổn định. Mỗi attempt có một attempt number riêng:

| Trường | Mục đích |
| --- | --- |
| operation_id | Liên kết tất cả attempt của cùng một thao tác |
| attempt_number | Phân biệt lần gọi thứ 1, 2, 3... |
| request_id | Định danh một wire request cụ thể |
| idempotency_key | Bảo vệ business effect khi request ghi được gửi lại |
| dependency | Xác định dependency nhận lời gọi |
| outcome | Kết quả của attempt: success, timeout, reset, rejected... |
| retry_decision | Retry, stop hoặc cancel cùng lý do |

Trong test, có thể dùng stub server đếm request theo operation ID và lưu timestamp. Nếu mỗi attempt tạo request ID mới, operation ID vẫn phải giữ nguyên để nhóm được cả chuỗi.

Không dùng operation ID làm metric label nếu mỗi thao tác có giá trị riêng, vì cardinality sẽ tăng rất nhanh. Đặt ID trong log/trace; metric chỉ nên dùng nhãn có tập giá trị giới hạn như dependency, endpoint, outcome và retry reason.

## 5. Xác định lỗi nào được retry

Retry chỉ phù hợp với lỗi có khả năng tạm thời và khi việc gửi lại an toàn. Không phải mọi lỗi đều nên retry.

| Loại lỗi | Hành vi thường cần kiểm tra |
| --- | --- |
| Connection reset hoặc connect timeout | Có thể retry trong giới hạn |
| HTTP 429 hoặc throttling | Tuân theo retry-after hoặc backoff đã định |
| HTTP 502/503/504 | Có thể retry nếu request an toàn và còn deadline |
| Lỗi DNS tạm thời | Retry có giới hạn; ghi nhận thời gian phân giải |
| Authentication/authorization failure | Dừng, không retry liên tục cùng credential |
| Request/schema không hợp lệ | Dừng ngay; sửa request hoặc contract |
| Business rejection | Thường không retry nếu trạng thái nghiệp vụ không thay đổi |
| Deadline/cancellation | Dừng attempt và không khởi tạo retry mới |
| Kết quả ghi chưa xác định | Tra cứu bằng operation ID hoặc idempotency key trước khi gửi lại |

Quy tắc chính xác phụ thuộc API và hợp đồng. Ví dụ, HTTP 409 có thể là xung đột tạm thời trong một API nhưng là business conflict không thể retry trong API khác. Test phải xác minh classification thực tế, không suy luận chỉ từ mã status.

## 6. Tính tổng thời gian của một retry flow

Tổng thời gian không chỉ là tổng thời gian chờ response. Một mô hình đơn giản:

`T_total = T_setup + Σ(T_attempt_i + T_backoff_i) + T_finalize`

Trong đó:

- `T_setup` gồm thời gian xếp hàng, lấy connection, DNS, connect và TLS nếu các bước này xảy ra trước hoặc trong attempt.
- `T_attempt_i` là thời gian của từng attempt, bao gồm thời gian chờ response hoặc timeout.
- `T_backoff_i` là thời gian chờ trước attempt tiếp theo.
- `T_finalize` là thời gian parse, validate, commit kết quả hoặc chuyển trạng thái lỗi cuối.

Thực tế, một số thời gian nằm chồng lấp hoặc được tính trong timeout tổng của attempt. Cần xác định cách đo của client thay vì cộng máy móc các metric có thể trùng nhau.

Ví dụ, policy có tối đa 3 attempts; mỗi attempt có timeout 800 ms; backoff giữa lần 1 và 2 là 100 ms, giữa lần 2 và 3 là 200 ms; setup/finalize tổng cộng 150 ms. Nếu cả ba attempt đều chạm timeout:

`T_total ≈ 150 + 800 + 100 + 800 + 200 + 800 = 2.850 ms`

Nếu caller deadline chỉ là 2 giây, policy này không thể hoàn thành đủ ba attempt trong deadline. Cần giảm số lần thử, timeout mỗi attempt hoặc backoff, hoặc dừng retry khi thời gian còn lại không đủ.

## 7. Deadline tổng khác timeout mỗi attempt

**Attempt timeout** giới hạn thời gian một lần gọi được phép chờ. **Overall deadline** giới hạn thời gian của toàn logical operation, tính từ lúc caller bắt đầu đến lúc kết quả cuối phải được trả về.

Một cấu hình có timeout mỗi attempt 2 giây và ba attempts có thể mất hơn 6 giây nếu còn backoff và setup. Nếu caller chỉ cho phép 3 giây, cần deadline tổng để ngăn retry tiếp tục sau khi kết quả không còn hữu ích.

Khi bắt đầu attempt mới, tính thời gian còn lại:

`remaining = overall_deadline - now`

Chỉ bắt đầu attempt nếu thời gian còn lại đủ cho một lần gọi có ý nghĩa theo chính sách. Timeout attempt nên bị giới hạn bởi thời gian còn lại:

`attempt_timeout = min(configured_attempt_timeout, remaining)`

Nếu remaining đã hết hoặc thấp hơn ngưỡng tối thiểu, kết thúc với trạng thái deadline exceeded; không sleep backoff rồi mới phát hiện hết giờ.

Deadline nên được truyền xuyên các tầng. Nếu mỗi service tạo timeout mới đầy đủ khi nhận request, một chuỗi nhiều service có thể vượt xa deadline ban đầu của caller.

## 8. Backoff và tác động lên tổng thời gian

Backoff tạo khoảng nghỉ giữa các attempts. Các chính sách phổ biến:

- **Fixed delay:** mỗi lần chờ cùng một khoảng.
- **Exponential backoff:** thời gian chờ tăng theo số lần thử.
- **Exponential backoff with cap:** tăng dần nhưng không vượt mức tối đa.
- **Jitter:** thêm biến thiên để tránh nhiều client retry cùng thời điểm.

Một dạng exponential backoff có cap:

`delay_n = min(max_delay, initial_delay × multiplier^(n-1))`

Jitter có thể được thêm theo một chính sách cụ thể như full jitter hoặc equal jitter. Test phải ghi rõ loại jitter, seed hoặc cách kiểm tra theo khoảng giá trị. Không nên assert một thời điểm backoff chính xác nếu thuật toán có random jitter; thay vào đó kiểm tra delay nằm trong giới hạn và tổng thời gian vẫn trong deadline.

Backoff quá ngắn có thể gây retry storm. Backoff quá dài có thể khiến thao tác hết deadline dù dependency đã phục hồi. Cần cân bằng với thời gian phục hồi dự kiến và SLO.

## 9. Trạng thái cuối cùng phải rõ ràng

Sau chuỗi attempts, logical operation cần kết thúc trong một trạng thái có ý nghĩa. Một tập trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| SUCCESS | Một attempt hoàn tất và kết quả được xác nhận hợp lệ | Dependency trả dữ liệu đúng trong lần 2 |
| FAILED_NON_RETRYABLE | Lỗi không được retry | 400, schema invalid hoặc permission denied theo hợp đồng |
| FAILED_RETRY_EXHAUSTED | Đã dùng hết số attempts mà không thành công | Ba lần timeout |
| DEADLINE_EXCEEDED | Deadline tổng hết trước khi có kết quả cuối hợp lệ | Backoff hoặc attempt không còn đủ thời gian |
| CANCELLED | Caller hoặc hệ thống chủ động hủy | Client disconnect hoặc cancellation token |
| UNKNOWN | Không xác định được dependency đã thực hiện thao tác hay chưa | Timeout sau khi gửi lệnh ghi, response bị mất |
| REJECTED_BY_POLICY | Không bắt đầu hoặc không tiếp tục do retry budget/circuit breaker | Retry budget cạn hoặc breaker OPEN |

Không gộp tất cả thành “failed”. UNKNOWN cần reconciliation; CANCELLED cần dừng công việc và giải phóng tài nguyên; DEADLINE_EXCEEDED khác RETRY_EXHAUSTED vì nguyên nhân dừng khác nhau. Một lỗi cuối cùng cần giữ nguyên nguyên nhân gốc và thông tin attempts.

## 10. State machine cho retry

Có thể mô hình hóa flow:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> IN_FLIGHT: start attempt
    IN_FLIGHT --> SUCCESS: valid response
    IN_FLIGHT --> CLASSIFY: error or timeout
    CLASSIFY --> FAILED_NON_RETRYABLE: permanent error
    CLASSIFY --> WAIT_BACKOFF: retryable and attempts remain
    CLASSIFY --> FAILED_RETRY_EXHAUSTED: no attempts remain
    CLASSIFY --> DEADLINE_EXCEEDED: deadline expired
    WAIT_BACKOFF --> IN_FLIGHT: delay elapsed and budget remains
    READY --> CANCELLED: cancelled
    IN_FLIGHT --> CANCELLED: cancellation observed
    WAIT_BACKOFF --> CANCELLED: cancellation observed
    IN_FLIGHT --> UNKNOWN: write outcome uncertain
    UNKNOWN --> RECONCILING: lookup operation state
    RECONCILING --> SUCCESS: effect confirmed
    RECONCILING --> READY: safe retry confirmed
    RECONCILING --> FAILED_NON_RETRYABLE: cannot safely continue
    SUCCESS --> [*]
    FAILED_NON_RETRYABLE --> [*]
    FAILED_RETRY_EXHAUSTED --> [*]
    DEADLINE_EXCEEDED --> [*]
    CANCELLED --> [*]
```

State machine là công cụ làm rõ chuyển trạng thái. Triển khai thực tế có thể có thêm trạng thái như QUEUED, CIRCUIT_OPEN hoặc RETRY_BUDGET_REJECTED. Điều quan trọng là không có vòng lặp vô hạn, không có transition từ trạng thái terminal trở lại IN_FLIGHT và mọi attempt đều có kết quả được ghi nhận.

## 11. Kiểm tra cancellation và không tạo attempt sau khi đã hủy

Caller có thể hủy thao tác trước khi deadline hết. Ví dụ người dùng đóng trang, request upstream bị cancel hoặc job không còn cần kết quả.

Test cần xác minh:

- Cancellation được truyền đến retry loop và transport.
- Backoff đang chờ bị hủy ngay hoặc trong giới hạn nhỏ đã định.
- Không bắt đầu attempt mới sau khi cancellation được quan sát.
- Attempt đang chạy được cancel nếu transport hỗ trợ.
- Connection, response body, timer và future được giải phóng.
- Trạng thái cuối là CANCELLED, không bị đổi thành RETRY_EXHAUSTED.

Có thể có race giữa cancellation và response thành công. Cần định nghĩa quy tắc: nếu response đã được xác nhận trước thời điểm cancellation được xử lý thì operation có thể là SUCCESS; nếu cancellation thắng trước khi commit kết quả, operation là CANCELLED. Test nên tạo cả hai thứ tự để xác minh.

## 12. Ghi chưa xác định và idempotency

Timeout không chứng minh dependency chưa thực hiện thao tác. Một request ghi có thể được server xử lý và commit nhưng response bị mất. Nếu client gửi lại một thao tác không idempotent, business effect có thể xảy ra hai lần.

Ví dụ:

1. Client gửi lệnh tạo thanh toán.
2. Dependency tạo payment và commit.
3. Response bị mất trên mạng.
4. Client timeout và retry.
5. Dependency tạo payment thứ hai nếu không có idempotency protection.

Để kiểm thử an toàn:

- Dùng một idempotency key ổn định cho cùng logical operation.
- Gửi cùng key qua mọi attempt của thao tác đó.
- Xác minh dependency trả cùng kết quả hoặc trạng thái đã ghi nhận khi nhận duplicate.
- Đếm business effect ở source of truth, không chỉ đếm HTTP requests.
- Với kết quả UNKNOWN, tra cứu operation trước khi retry nếu API hỗ trợ.

Retry policy có thể gọi đúng số lần và vẫn gây lỗi dữ liệu nếu idempotency không được bảo vệ. Do đó, kiểm tra trạng thái cuối phải bao gồm số business effect và invariant dữ liệu.

## 13. Ví dụ bảng thời gian của một logical operation

Giả sử policy cho tối đa 3 attempts, timeout mỗi attempt 500 ms, backoff 100 ms rồi 200 ms. Kết quả:

| Mốc | Sự kiện | Thời gian tương đối |
| --- | --- | ---: |
| 0 ms | Caller bắt đầu operation | 0 |
| 0–500 ms | Attempt 1 timeout | 500 |
| 500–600 ms | Backoff 1 | 100 |
| 600–1.100 ms | Attempt 2 nhận 503 | 500 |
| 1.100–1.300 ms | Backoff 2 | 200 |
| 1.300–1.420 ms | Attempt 3 thành công | 120 |
| 1.420 ms | Kết quả cuối được trả về | 1.420 |

Kết luận:

- Logical operations: 1.
- Attempts: 3.
- Wire requests: 3 nếu không có retry ẩn.
- Tổng thời gian quan sát: 1.420 ms, chưa kể setup/finalize nếu chúng nằm ngoài các mốc.
- Trạng thái cuối: SUCCESS.

Nếu deadline tổng là 1.000 ms, attempt 3 không được bắt đầu sau khi deadline đã hết. Một test chỉ assert có 3 attempts sẽ bỏ sót vi phạm deadline.

## 14. Ví dụ kiểm thử với WireMock và JUnit

WireMock có thể trả một chuỗi phản hồi xác định để đếm request và kiểm tra thứ tự retry. Đoạn mã dưới đây minh họa ý tưởng; cách cấu hình client và retry policy phụ thuộc thư viện của dự án:

```java
stubFor(get(urlEqualTo("/dependency/status"))
    .inScenario("retry-then-success")
    .whenScenarioStateIs(Scenario.STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("second"));

stubFor(get(urlEqualTo("/dependency/status"))
    .inScenario("retry-then-success")
    .whenScenarioStateIs("second")
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("third"));

stubFor(get(urlEqualTo("/dependency/status"))
    .inScenario("retry-then-success")
    .whenScenarioStateIs("third")
    .willReturn(okJson("{\"state\":\"READY\"}")));

var started = System.nanoTime();
var result = client.fetchWithRetry();
var elapsed = Duration.ofNanos(System.nanoTime() - started);

assertEquals("READY", result.state());
verify(3, getRequestedFor(urlEqualTo("/dependency/status")));
assertTrue(elapsed.compareTo(maxAllowedDuration) <= 0);
```

Ví dụ cần được hoàn thiện theo API WireMock và client thực tế của dự án. Assertion thời gian dùng đồng hồ monotonic như `System.nanoTime()` để đo duration, không dùng wall clock có thể bị chỉnh giờ. Không assert thời gian chính xác đến millisecond trên CI; dùng ngưỡng có tolerance và kiểm tra riêng từng backoff bằng clock giả nếu có thể.

## 15. Dùng fake clock để kiểm tra thời gian một cách ổn định

Test thời gian thực dễ flaky vì scheduler, CPU contention, GC và CI load. Nếu retry implementation cho phép inject clock và sleeper, có thể dùng fake clock để tiến thời gian mà không phải chờ thật:

```java
interface TimeSource {
    Instant now();
    void sleep(Duration duration);
}

final class RetryPolicy {
    private final TimeSource time;
    // attempt limit, deadline and backoff configuration
}
```

Với fake clock, test có thể xác minh:

- Backoff được yêu cầu đúng số lần và đúng khoảng.
- Deadline hết trước attempt tiếp theo thì không có lời gọi mới.
- Cancellation trong lúc chờ làm kết thúc ngay.
- Jitter nằm trong khoảng hợp lệ nếu random source cũng được inject.
- Tổng thời gian logic đúng theo lịch retry.

Fake clock không thay thế hoàn toàn integration test thời gian thực. Vẫn cần một số test để xác minh timeout transport, socket và scheduler hoạt động như mong đợi trong runtime thật.

## 16. Tránh đo thời gian sai

Đo tổng thời gian bằng wall clock có thể sai nếu đồng hồ hệ thống bị điều chỉnh bởi NTP hoặc thao tác thủ công. Với duration trong cùng process, dùng monotonic clock.

Phân biệt:

- **Wall-clock timestamp:** thời điểm lịch, hữu ích để liên kết log giữa nhiều máy khi đồng hồ đồng bộ.
- **Monotonic duration:** thời gian trôi qua trong một process, phù hợp đo timeout và elapsed time.

Không trừ timestamp từ hai host chưa đồng bộ rồi coi kết quả là duration chính xác. Khi cần timeline liên máy, ghi nguồn đồng hồ, timezone, clock offset ước tính và dùng trace/span context để liên kết.

Test timing cần tính đến:

- DNS resolution và cache.
- TCP connect timeout.
- TLS handshake timeout.
- Request/response timeout.
- Queueing và connection pool wait.
- Backoff và jitter.
- Serialization/deserialization.
- Retry policy overhead và finalize.
- Caller deadline và thời gian truyền request qua các service.

Nếu timeout chỉ áp dụng cho response body mà không áp dụng cho pool wait hoặc connect, tổng thời gian có thể lớn hơn nhiều so với giá trị timeout được cấu hình. Hãy đo từ caller boundary và kiểm tra từng phase.

## 17. Retry budget và bảo vệ dependency

Ngay cả khi mỗi operation có số attempts hữu hạn, tổng retry từ nhiều caller có thể làm dependency quá tải. Retry budget giới hạn tỷ lệ hoặc số lượng retry trong một cửa sổ.

Ví dụ, policy có thể cho phép tối đa một retry trên mỗi một số lượng request gốc hoặc giới hạn tổng retry rate theo dependency. Khi budget cạn, operation mới có thể bị từ chối retry và kết thúc theo trạng thái policy.

Test cần xác minh:

- Retry budget được tính theo đúng dependency và cửa sổ.
- Attempt đầu không bị tính nhầm là retry nếu chính sách phân biệt.
- Khi budget cạn, không phát request retry mới.
- Metric cho budget exhaustion được tăng.
- Budget được phục hồi theo cửa sổ hoặc quy tắc cấu hình.
- Một dependency lỗi không làm retry budget của dependency khác bị ảnh hưởng ngoài thiết kế.

Retry budget khác maxAttempts. MaxAttempts giới hạn số lần thử của một operation; retry budget giới hạn tổng tải retry từ nhiều operation.

## 18. Circuit breaker và retry phối hợp

Retry và circuit breaker có thể cùng hoạt động. Retry xử lý lỗi tạm thời trong một operation; circuit breaker ngăn tiếp tục gọi dependency đang lỗi trên diện rộng.

Thứ tự áp dụng policy có ảnh hưởng đến số lần gọi. Nếu retry loop nằm bên trong breaker, breaker có thể ghi nhận một logical operation sau nhiều attempts. Nếu breaker nằm bên trong retry loop, mỗi attempt có thể đi qua breaker và bị từ chối riêng. Cần hiểu thứ tự thực tế.

Test cần xác minh:

- Breaker OPEN ngăn attempt mới theo chính sách.
- Request bị breaker chặn không bị tính nhầm thành wire request đã gửi.
- Retry loop kết thúc với trạng thái phù hợp như REJECTED_BY_POLICY.
- Khi breaker HALF-OPEN, số probe được giới hạn.
- Retry không tạo nhiều probe song song vượt giới hạn.
- Sau khi dependency phục hồi, lưu lượng tăng lại có kiểm soát.

Không nên để retry loop tiếp tục sleep/backoff khi breaker đã mở và policy xác định không được retry. Việc dừng sớm cần được thể hiện trong trạng thái cuối và trace.

## 19. Ma trận kịch bản xác minh

| Kịch bản | Kết quả dependency | Số lần gọi mong đợi | Trạng thái cuối |
| --- | --- | ---: | --- |
| Thành công lần đầu | 200/OK hợp lệ | 1 | SUCCESS |
| Lỗi tạm thời rồi thành công | 503, 503, 200 | 3 | SUCCESS |
| Lỗi không retry được | 400 hoặc lỗi contract | 1 | FAILED_NON_RETRYABLE |
| Luôn timeout | Timeout ở mọi attempt | Đúng maxAttempts | FAILED_RETRY_EXHAUSTED hoặc DEADLINE_EXCEEDED |
| Deadline hết trong backoff | Chưa đến attempt tiếp theo | Số attempt đã bắt đầu | DEADLINE_EXCEEDED |
| Caller cancel trong backoff | Cancellation signal | Không có attempt sau cancel | CANCELLED |
| Caller cancel trong attempt | Request đang chờ | Không có retry sau cancel | CANCELLED hoặc kết quả theo race rule |
| Kết quả ghi không rõ | Server commit, response mất | Theo policy và idempotency | UNKNOWN rồi reconcile |
| Retry budget cạn | Dependency lỗi diện rộng | Không thêm retry | REJECTED_BY_POLICY |
| Circuit breaker OPEN | Request bị chặn trước network | 0 wire request mới | REJECTED_BY_POLICY |
| SDK có retry ẩn | Lỗi transport | Số wire request lớn hơn policy attempt | Test phải phát hiện số thực tế |
| Backoff có jitter | Lỗi tạm thời lặp lại | Không vượt attempt limit | Theo kết quả và deadline |

Với từng kịch bản, lưu số logical operation, attempts, wire requests, thời gian từng attempt, backoff, tổng elapsed time, lỗi cuối, trạng thái cuối và business effect count nếu có thao tác ghi.

## 20. Assertion cần có trong test

Một test đầy đủ nên kiểm tra nhiều lớp assertion:

**Số lần gọi**

- Tổng attempts đúng với policy.
- Không có attempt sau maxAttempts.
- Không có attempt mới sau deadline hoặc cancellation.
- Wire request count khớp kỳ vọng sau khi tính các tầng retry khác.

**Thời gian**

- Mỗi attempt không vượt timeout cho phép, với tolerance phù hợp.
- Backoff nằm trong khoảng cấu hình.
- Tổng elapsed time không vượt overall deadline.
- Không có sleep hoặc queue wait ngoài ngân sách không được đo.

**Trạng thái**

- Logical operation kết thúc ở đúng terminal state.
- Lỗi cuối giữ đúng nguyên nhân và thông tin attempt.
- UNKNOWN được reconciliation thay vì đánh dấu thất bại chắc chắn.
- Không có transition từ terminal state sang retry mới.

**Tính đúng dữ liệu**

- Business effect chỉ xảy ra đúng số lần mong đợi.
- Idempotency key ổn định qua các attempts.
- Không mất hoặc nhân đôi transaction/message.
- Trạng thái cuối trong source of truth phù hợp với kết quả client.

Chỉ assert exception type là chưa đủ. Một exception timeout có thể che việc policy gọi quá nhiều lần hoặc dependency đã commit thao tác.

## 21. Observability để điều tra retry

Metric và trace cần giúp người vận hành trả lời cùng ba câu hỏi:

- Bao nhiêu logical operation, attempts và wire requests?
- Thời gian tiêu thụ ở attempt, backoff hay setup?
- Vì sao operation kết thúc ở trạng thái đó?

Các metric gợi ý:

- dependency_operations_total theo outcome.
- dependency_attempts_total theo dependency và attempt outcome.
- dependency_retries_total theo retry reason.
- dependency_retry_exhausted_total.
- dependency_deadline_exceeded_total.
- dependency_cancelled_total.
- dependency_retry_budget_rejected_total.
- Histogram dependency_operation_duration_seconds.
- Histogram dependency_attempt_duration_seconds.
- Histogram dependency_backoff_duration_seconds.
- Gauge hoặc counter phù hợp cho retry budget và circuit state.

Tên metric cần theo convention hiện có. Tránh label có cardinality cao như operation ID, request ID hoặc user ID. Các ID đó nên nằm trong log và trace.

Trace nên có một span cho logical operation và span con cho từng attempt, kèm attempt number, retry reason, timeout, backoff và terminal outcome. Không ghi secret, token hoặc payload nhạy cảm. Đồng bộ timestamp và giữ trace context xuyên các service để phân biệt retry của caller với retry của dependency client.

## 22. Những lỗi thường gặp

- Nhầm maxRetries với maxAttempts.
- Chỉ đếm logical operation mà không đếm wire requests.
- Bỏ qua retry ẩn trong SDK, proxy hoặc service mesh.
- Kiểm tra từng attempt timeout nhưng không kiểm tra overall deadline.
- Cộng trùng thời gian connect, pool wait hoặc backoff.
- Retry lỗi không thể khắc phục như credential sai hoặc schema invalid.
- Bắt đầu attempt mới sau khi caller đã cancel.
- Không phân biệt RETRY_EXHAUSTED với DEADLINE_EXCEEDED.
- Coi timeout của thao tác ghi là bằng chứng server chưa commit.
- Tạo idempotency key mới cho mỗi attempt.
- Assert thời gian chính xác khiến test flaky trên CI.
- Dùng wall clock để đo elapsed time.
- Không kiểm tra trạng thái cuối hoặc business effect.
- Không ghi lý do retry và terminal outcome trong telemetry.

## 23. Checklist nghiệm thu timeout và retry

- [ ] Logical operation, attempt, wire request và business effect được phân biệt.
- [ ] Ý nghĩa maxAttempts/maxRetries được ghi rõ.
- [ ] Mọi tầng có retry ẩn đã được kiểm kê.
- [ ] Lỗi retryable và non-retryable được phân loại theo hợp đồng.
- [ ] Timeout từng attempt và deadline tổng được xác định.
- [ ] Backoff, cap và jitter được mô tả và kiểm tra.
- [ ] Không bắt đầu attempt mới khi deadline đã hết.
- [ ] Cancellation dừng backoff và ngăn retry tiếp theo.
- [ ] Terminal state phân biệt success, non-retryable, exhausted, deadline, cancelled, unknown và policy rejection.
- [ ] Thời gian được đo từ caller boundary bằng monotonic clock.
- [ ] Request ghi dùng idempotency hoặc reconciliation khi kết quả chưa xác định.
- [ ] Số business effect được đối soát với số logical operation.
- [ ] Retry budget và circuit breaker phối hợp đúng.
- [ ] Metric/log/trace ghi số lần gọi, thời gian và lý do kết thúc.
- [ ] Test bao phủ success, transient failure, permanent failure, timeout, cancellation, deadline và hidden retry.

Một retry policy chỉ đáng tin khi số lần gọi nằm trong giới hạn đã công bố, tổng thời gian nằm trong deadline của caller và logical operation kết thúc ở trạng thái có thể giải thích. Hãy đo từ đầu đến cuối, đếm riêng attempt và request thực tế, giữ idempotency cho thao tác ghi và đối soát kết quả cuối. Nhờ vậy, retry có thể tăng khả năng phục hồi mà không tạo tải vô hạn, kéo dài request quá mức hoặc làm sai dữ liệu.
