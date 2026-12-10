# Tương tác giữa retry, timeout, circuit breaker và fallback

## Mục tiêu

Retry, timeout, circuit breaker và fallback thường cùng xuất hiện trong một lời gọi tới dependency. Mỗi cơ chế giải quyết một phần của vấn đề: timeout giới hạn thời gian chờ; retry thử lại lỗi tạm thời; circuit breaker ngăn tiếp tục gọi dependency khi có dấu hiệu lỗi kéo dài; fallback cung cấp một phương án thay thế hoặc phản hồi suy giảm. Nếu phối hợp sai, các cơ chế có thể triệt tiêu tác dụng của nhau. Ví dụ, retry nhiều lần bên trong một timeout dài có thể giữ thread và connection quá lâu; circuit breaker có thể bị mở bởi hàng loạt attempt của cùng một logical request; fallback gọi lại chính dependency đang lỗi; hoặc timeout ở caller kết thúc nhưng server vẫn tiếp tục side effect.

Thiết kế đúng phải xem cả bốn cơ chế như một policy thống nhất cho một logical operation. Policy cần có deadline tổng, timeout cho từng attempt, phân loại lỗi, retry budget, breaker scope, điều kiện dùng fallback và semantics của kết quả trả về. Mỗi lớp phải biết thời gian còn lại và trạng thái của dependency; mọi đường đi phải giữ idempotency, giới hạn tài nguyên và invariant dữ liệu.

Bài học này thuộc chương **Cô lập và ngắt mạch** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách phối hợp thứ tự thực thi, phân bổ timeout budget, xác định lỗi được retry và lỗi làm breaker mở, tránh retry khi breaker đang open, thiết kế fallback an toàn, xử lý outcome không rõ, quan sát hành vi ở cả cấp attempt và logical operation, và kiểm thử các tổ hợp fault. Mục tiêu là chứng minh service phản ứng nhanh với dependency lỗi, không khuếch đại tải và vẫn trả kết quả đúng theo contract.

## 1. Vai trò của từng cơ chế

| Cơ chế | Câu hỏi nó trả lời | Tác dụng chính | Giới hạn |
|---|---|---|---|
| Timeout | Một lần chờ được phép kéo dài bao lâu? | Giải phóng caller và giới hạn thời gian chờ | Không bảo đảm server đã dừng xử lý |
| Retry | Có nên thử lại lỗi vừa gặp không? | Vượt lỗi tạm thời | Có thể nhân tải hoặc tạo side effect trùng |
| Circuit breaker | Có nên tiếp tục gọi dependency lúc này không? | Ngăn request tiếp tục dồn vào dependency đang lỗi | Không tự sửa dependency và không bảo đảm fallback đúng |
| Fallback | Có phương án an toàn nào khi đường chính thất bại? | Duy trì chức năng suy giảm hoặc trả trạng thái rõ | Có thể trả dữ liệu stale hoặc kết quả sai nếu semantics mơ hồ |

Các cơ chế có quan hệ nhưng không thay thế nhau:
- Timeout giới hạn mỗi lần chờ và deadline tổng.
- Retry quyết định có tạo attempt tiếp theo hay không.
- Circuit breaker quyết định có cho phép gọi dependency ở thời điểm hiện tại hay không.
- Fallback quyết định service sẽ làm gì khi không thể tiếp tục đường chính.

Một request có thể hết timeout mà breaker vẫn đóng; một breaker có thể mở trước khi request hết deadline; fallback có thể thành công dù dependency chính vẫn lỗi. Cần quan sát riêng từng quyết định.

## 2. Phân biệt attempt và logical operation

Một logical operation là ý định nghiệp vụ của caller, ví dụ đọc trạng thái đơn hoặc tạo một payment. Operation có thể tạo nhiều attempt tới dependency. Retry làm tăng attempt count nhưng không tạo thêm logical intent.

Phân biệt:
- **Logical operation:** công việc nghiệp vụ cần hoàn tất.
- **Attempt:** một lần gọi dependency.
- **Retry:** attempt tiếp theo của cùng logical operation.
- **Fallback execution:** đường xử lý thay thế khi đường chính không thể tiếp tục.
- **Final outcome:** success, degraded success, rejected, failed hoặc unknown theo contract.

Ví dụ caller gửi một request đọc hồ sơ:
1. Attempt đầu timeout.
2. Retry thứ nhất nhận 503.
3. Circuit breaker mở do ngưỡng lỗi.
4. Service đọc cache còn trong freshness limit.
5. Caller nhận kết quả degraded có timestamp dữ liệu.

Đây là một logical operation với hai dependency attempts và một fallback execution. Nếu chỉ đếm HTTP request thành công, báo cáo có thể bỏ qua việc dependency đang lỗi và cache đang phục vụ dữ liệu cũ.

Với operation có side effect, mọi attempt phải dùng cùng operation identity/idempotency key. Timeout hoặc response loss không chứng minh attempt trước chưa commit.

## 3. Thứ tự phối hợp trong một request

Một policy điển hình có thể đi theo trình tự:

~~~text
Nhận logical request
        |
        v
Tạo/nhận deadline tổng và operation ID
        |
        v
Kiểm tra deadline còn đủ ngân sách?
        | không
        +----------------------> Trả deadline exceeded
        |
       có
        v
Kiểm tra circuit breaker
        | OPEN
        +----------------------> Thử fallback an toàn
        |
      CLOSED / HALF-OPEN permit
        v
Thực hiện một attempt với timeout giới hạn
        |
        +------ success -------> Trả kết quả chính
        |
        +------ permanent -----> Trả lỗi nghiệp vụ
        |
        +------ transient -----> Xét retry budget, attempts,
        |                         deadline và breaker state
        |                              |
        |                              v
        |                         Backoff + jitter
        |                              |
        |                              v
        |                         Attempt tiếp theo
        |
        +------ unknown -------> Lookup / reconcile
                                       |
                                       v
                               Fallback hoặc kết quả pending
~~~

Sơ đồ là một cách tổ chức policy. Thứ tự callback cụ thể tùy framework, nhưng cần bảo đảm breaker được kiểm tra trước mỗi lần gọi dependency, không chỉ trước logical request đầu tiên. Nếu breaker mở sau attempt đầu, các retry còn lại không được tiếp tục gọi dependency như thể breaker chưa đổi trạng thái.

### Quy tắc cốt lõi

- Mỗi attempt phải nằm trong deadline tổng.
- Mỗi lần gọi dependency phải đi qua breaker phù hợp.
- Không retry lỗi permanent.
- Không retry outcome unknown bằng side effect mới.
- Không dùng fallback nếu nó vi phạm freshness, security hoặc data invariant.
- Khi không còn đường an toàn, trả lỗi hoặc trạng thái pending rõ ràng.

## 4. Timeout mỗi attempt và deadline tổng

Timeout mỗi attempt giới hạn thời gian chờ một lần gọi dependency. Deadline tổng giới hạn thời gian cho toàn logical operation, bao gồm queue wait, connection acquisition, các attempt, backoff và fallback.

Ví dụ:
- Deadline tổng: 4 giây.
- Connection acquisition: tối đa 200 ms.
- Attempt timeout: tối đa 1 giây.
- Backoff: 100 ms rồi 200 ms.
- Fallback: tối đa 300 ms.

Các con số phải được điều chỉnh theo SLO và tail latency. Không thể cộng các timeout cấu hình riêng mà bỏ qua thời gian chờ ở queue, connection pool, serialization hoặc scheduler.

### Tính timeout từ ngân sách còn lại

Trước mỗi attempt:

\[
attemptTimeout = \min(configuredAttemptTimeout,\ remainingDeadline - reserve)
\]

Reserve là thời gian giữ lại cho cleanup, fallback hoặc trả response. Nếu remaining deadline không đủ cho một attempt hữu ích, dừng retry.

### Deadline propagation

Truyền deadline hoặc remaining budget qua các service boundary. Nếu mỗi service tự đặt timeout mới không liên quan deadline caller, tổng thời gian end-to-end có thể vượt SLO. Dùng monotonic clock trong process để đo duration; UTC timestamp dùng để log và correlation.

Timeout ở client chỉ kết thúc việc chờ của client. Nó không tự động hủy công việc phía server hoặc external provider. Với side effect, cần cancellation semantics, idempotency và status lookup.

## 5. Phân loại timeout và kết quả của attempt

Không phải mọi timeout đều có cùng ý nghĩa.

| Tình huống | Điều có thể biết | Hành động |
|---|---|---|
| Connection acquisition timeout trước khi gửi request | Dependency có thể chưa nhận operation | Retry có điều kiện trong budget |
| Connect timeout | Request có thể chưa tới application, tùy protocol | Phân loại theo client/transport semantics |
| Read timeout sau khi gửi request | Server có thể đã xử lý | Outcome unknown nếu có side effect |
| Server trả 503 rõ ràng | Dependency từ chối hoặc lỗi theo response | Retry có giới hạn nếu policy cho phép |
| Server trả validation error | Input không hợp lệ | Không retry |
| Caller deadline hết trong lúc chờ | Caller không còn thời gian | Dừng attempt mới; xử lý outcome nếu request đã gửi |
| Commit response bị mất | Transaction có thể đã commit | Lookup bằng operation identity |

Nếu breaker tính mọi timeout như lỗi dependency, có thể mở breaker đúng lúc dependency đang xử lý chậm nhưng vẫn hoàn tất một số operation. Điều đó có thể là policy đúng nếu latency vượt SLO, nhưng threshold phải phản ánh mục tiêu và được kiểm thử.

## 6. Retry policy phải nằm trong deadline

Retry chỉ hữu ích nếu còn đủ thời gian để attempt tiếp theo có cơ hội hoàn tất và trả kết quả trước deadline.

Một retry policy cần:
- Danh sách lỗi retryable.
- Maximum attempts hoặc maximum retries.
- Per-attempt timeout.
- Exponential backoff và jitter.
- Retry budget theo dependency/service/tenant.
- Deadline tổng.
- Cancellation behavior.
- Idempotency requirement.
- Quy tắc unknown outcome.

### Ví dụ

Giả sử deadline còn 900 ms, attempt timeout cấu hình 700 ms và backoff tiếp theo có thể là 400 ms. Không thể bắt đầu retry đó rồi hy vọng caller chờ thêm. Policy nên:
- Bỏ attempt mới nếu delay cộng minimum attempt budget vượt deadline.
- Chuyển sang fallback nếu fallback có thể hoàn tất an toàn trong phần budget còn lại.
- Nếu không có fallback hợp lệ, trả deadline exceeded hoặc trạng thái unknown theo contract.

Không kéo dài deadline tự động chỉ vì retry chưa thành công.

## 7. Circuit breaker hoạt động trên attempt nào?

Circuit breaker thường theo dõi kết quả các lời gọi tới một dependency trong một scope. Tuy nhiên, framework có thể đặt breaker bên ngoài hoặc bên trong retry decorator, tạo ra semantics khác nhau.

### Breaker bên trong retry

Mỗi attempt đi qua breaker:
- Attempt đầu lỗi được ghi nhận.
- Retry tiếp theo phải xin permit mới.
- Nếu threshold bị vượt, breaker có thể mở và chặn retry tiếp theo.
- Fallback được chạy sau khi không còn attempt hợp lệ.

Đây thường là cách dễ bảo đảm mỗi dependency call đều được breaker bảo vệ.

### Breaker bên ngoài retry

Một logical operation chứa cả retry loop được xem như một lần gọi qua breaker:
- Một operation có thể tạo nhiều dependency attempts.
- Breaker chỉ nhận một kết quả tổng cuối cùng.
- Một request có thể tiếp tục retry dù dependency đã có nhiều lỗi liên tiếp.
- Breaker mở chậm hơn so với attempt-level accounting.

Cách này có thể phù hợp với một số framework nhưng cần kiểm tra chính xác decorator order và metric semantics. Không giả định tên annotation hoặc wrapper tự nói rõ breaker đếm attempt hay logical operation.

### Quyết định thiết kế

Ghi rõ:
- Breaker đếm từng attempt hay kết quả logical operation.
- Retry loop có kiểm tra breaker trước mỗi attempt không.
- Lỗi nào tăng failure count.
- Timeout/slow call có được tính không.
- Fallback failure có ảnh hưởng breaker của dependency chính không.
- Half-open permit được cấp cho một attempt hay cả một retry sequence.

Tránh để fallback lỗi làm breaker của dependency chính mở sai nguyên nhân. Theo dõi breaker cho từng dependency hoặc operation class phù hợp.

## 8. Circuit breaker state và tương tác với retry

Circuit breaker thường có ba trạng thái:
- **Closed:** cho phép gọi và ghi nhận kết quả.
- **Open:** chặn gọi dependency trong một khoảng thời gian hoặc đến điều kiện reset.
- **Half-open:** cho phép một số probe có giới hạn để đánh giá phục hồi.

### Khi breaker chuyển Open giữa retry sequence

Ví dụ:
1. Attempt 1 timeout và được tính là failure.
2. Attempt 2 trả 503.
3. Failure threshold đạt ngưỡng.
4. Breaker chuyển Open.
5. Retry loop muốn gửi attempt 3.

Attempt 3 phải bị chặn bởi breaker. Không tiếp tục gọi dependency chỉ vì retry loop đã bắt đầu trước khi breaker mở.

### Half-open và retry

Probe half-open cần được giới hạn. Nếu một probe được retry nhiều lần, một “probe” có thể tạo nhiều request và làm dependency vừa phục hồi bị quá tải. Quy định:
- Một half-open permit tương ứng một attempt, hoặc
- Một logical probe có retry budget cực nhỏ và được tính capacity rõ ràng.

Không để mọi instance cùng chuyển half-open và gửi burst probe đồng thời. Có thể cần jitter, distributed coordination hoặc probe concurrency theo instance để giảm herd behavior.

## 9. Chọn threshold và cửa sổ circuit breaker

Breaker có thể mở dựa trên:
- Failure ratio trong rolling window.
- Số lỗi liên tiếp.
- Slow-call ratio.
- Số request tối thiểu để đánh giá.
- Timeout/error class.
- Rolling count theo thời gian hoặc số lượng request.

Cần cân nhắc:
- Baseline error rate tự nhiên.
- Traffic volume thấp/cao.
- Latency SLO.
- Dependency có burst failure hay không.
- Một tenant hay route riêng lẻ có thể làm mở breaker toàn service không.
- Breaker có bị flapping không.

Nếu traffic thấp, một vài lỗi có thể làm failure ratio tăng mạnh. Minimum call volume hoặc consecutive failure threshold có thể giúp tránh false open. Ngược lại, threshold quá cao làm breaker phản ứng quá chậm.

Breaker scope nên phản ánh failure domain. Một endpoint không quan trọng bị lỗi không nhất thiết phải mở breaker cho mọi operation của cùng host nếu chúng có capacity và semantics độc lập.

## 10. Fallback là một contract, không phải nhánh catch-all

Fallback phải trả một kết quả có semantics rõ ràng. Có thể là:
- Cache còn trong freshness limit.
- Replica có watermark đủ mới.
- Dữ liệu snapshot hoặc static.
- Chức năng rút gọn.
- Kết quả pending được lưu bền vững.
- Từ chối rõ ràng vì không có phương án an toàn.

### Fallback cần định nghĩa

- Điều kiện kích hoạt: timeout, breaker open, 429, lỗi cụ thể hay deadline gần hết.
- Nguồn dữ liệu thay thế.
- Freshness/staleness limit.
- Field hoặc operation không được fallback.
- Response status và degraded indicator.
- Có side effect hay không.
- Timeout và capacity riêng của fallback.
- Điều kiện thoát degraded mode.
- Cách đo tỷ lệ fallback và kết quả.

Không dùng một catch-all trả HTTP 200 với dữ liệu mặc định cho mọi lỗi. Điều đó có thể biến dependency outage thành dữ liệu sai khó phát hiện.

### Fallback phải có timeout riêng

Nếu cache hoặc replica cũng chậm, fallback không được giữ request vô hạn. Dùng budget còn lại, timeout riêng và resource isolation. Nếu fallback thất bại, trả trạng thái rõ thay vì gọi lại dependency chính bằng một đường khác không được kiểm soát.

## 11. Cache fallback và giới hạn stale

Cache có thể duy trì read availability khi dependency chính không sẵn sàng, nhưng dữ liệu cũ có thể không phù hợp với mọi chức năng.

Ví dụ:
- Catalog và nội dung tĩnh có thể chấp nhận stale vài phút.
- Trạng thái shipment có thể chấp nhận stale trong một cửa sổ được công bố.
- Số dư tài khoản, quyền truy cập và tồn kho cần freshness mạnh hơn.
- Payment status không nên suy đoán từ cache stale khi kết quả giao dịch chưa rõ.

Cần ghi:
- Cache timestamp và source version.
- Maximum stale age.
- Read-your-writes requirement.
- Invalidation behavior.
- Fallback khi cache miss.
- Điều kiện không được sử dụng stale value.

### Stale-if-error

Nếu policy cho phép stale-if-error:
- Chỉ dùng khi age nhỏ hơn ngưỡng.
- Gắn nhãn response degraded.
- Không dùng cho write decision hoặc authorization nếu contract không cho.
- Đo stale response count và age distribution.
- Ngừng fallback khi dữ liệu vượt giới hạn.

Không gọi cache hit là success bình thường nếu người dùng nhận dữ liệu cũ; SLI có thể cần phân loại degraded success riêng.

## 12. Fallback có thể tạo ra lỗi dây chuyền

Fallback không miễn phí. Nó có thể làm một dependency khác quá tải:
- Primary database lỗi, mọi request chuyển sang replica read.
- Replica không đủ capacity, latency tăng và breaker của replica mở.
- Service chuyển sang cache miss path, cache stampede tạo tải lên origin.
- Queue fallback nhận toàn bộ request, backlog và storage tăng.
- Static fallback bỏ qua validation và tạo sai business state.

### Kiểm soát fallback

- Bulkhead riêng cho fallback.
- Concurrency cap.
- Cache request coalescing/single-flight.
- Queue capacity và TTL.
- Admission control.
- Freshness guard.
- Retry policy riêng, thường chặt hơn.
- Metric fallback traffic và dependency load.
- Stop condition khi fallback không còn an toàn.

Không tạo fallback chain dài mà không có giới hạn. Nếu primary, secondary và cache đều lỗi, hệ thống cần có terminal behavior rõ.

## 13. Phối hợp fallback với lỗi permanent và unknown outcome

Fallback không được dùng để che mọi loại lỗi.

### Lỗi permanent

Validation, authorization hoặc business rule failure phải được trả đúng. Không fallback sang một giá trị cho phép operation tiếp tục nếu điều đó bỏ qua contract.

### Outcome unknown

Nếu payment request timeout sau khi gửi:
- Không giả định payment thất bại.
- Không fallback bằng cách tạo payment mới.
- Tra cứu trạng thái theo idempotency key/reference.
- Nếu đã thành công, trả kết quả đã lưu.
- Nếu chưa thực hiện có bằng chứng, retry cùng key.
- Nếu vẫn chưa rõ, giữ pending/unresolved và reconciliation.

### Fallback cho read và write khác nhau

Read fallback có thể trả dữ liệu stale theo policy. Write fallback thường khó hơn vì cần bảo đảm durability, ordering và idempotency. Chỉ queue write khi có contract chấp nhận asynchronous processing, durable acceptance, trạng thái pending và reconciliation.

## 14. Tránh retry và fallback lồng nhau

Một lỗi thiết kế phổ biến là fallback gọi một client khác có retry riêng, client đó lại có breaker và fallback khác. Tổng request và thời gian có thể tăng vượt mọi budget.

Ví dụ:
- Service A gọi B, timeout 1 giây.
- A retry 3 lần.
- Fallback của A gọi cache service C.
- C miss rồi gọi B qua một client khác.
- Client đó lại retry 3 lần.

Một logical request có thể tạo nhiều lần gọi B dù breaker của A đã mở.

### Nguyên tắc

- Có một owner cho retry tới mỗi dependency.
- Fallback không được âm thầm quay lại cùng dependency.
- Propagate deadline và operation ID xuyên fallback.
- Đặt retry budget tổng, không chỉ per-client.
- Tách breaker cho dependency khác nhau.
- Dùng trace để xác minh call graph.
- Đặt giới hạn độ sâu fallback chain.
- Nếu fallback gọi một dependency mới, nó cần budget và isolation riêng.

## 15. Ví dụ policy phối hợp

Một policy minh họa cho read operation:

~~~yaml
operation: order-summary-read
deadline_ms: 1800

primary_dependency:
  name: order-query
  attempt_timeout_ms: 500
  retry:
    max_attempts: 2
    retryable:
      - connection_reset
      - http_503
      - timeout_before_response
    backoff:
      type: exponential
      base_ms: 80
      cap_ms: 180
      jitter: full
    retry_budget_ratio: 0.05
  circuit_breaker:
    scope: order-query-read
    minimum_calls: 20
    failure_ratio: 0.5
    slow_call_threshold_ms: 450
    open_duration_ms: 3000
    half_open_max_calls: 2

fallback:
  type: cache
  timeout_ms: 150
  max_stale_ms: 60000
  response_state: degraded
  enabled_for:
    - timeout
    - breaker_open
    - http_503
  disabled_for:
    - authorization_error
    - validation_error
    - unknown_write_outcome
~~~

Các giá trị chỉ minh họa. Cấu hình thực tế phải khớp SLO, dependency capacity, traffic profile và framework semantics. Nếu framework đặt retry ngoài breaker, cần xác minh mỗi attempt vẫn kiểm tra breaker như thiết kế.

## 16. Ví dụ pseudocode

~~~text
function execute(operation, deadline, operationId):
    remaining = deadline.remaining()

    if remaining <= 0:
        return DEADLINE_EXCEEDED

    while attempts < maxAttempts:
        if deadline.remaining() < minimumAttemptBudget:
            break

        permit = breaker.acquirePermit()

        if permit.denied:
            return executeSafeFallbackOrUnavailable(
                operation,
                deadline.remaining()
            )

        attemptTimeout = min(
            configuredAttemptTimeout,
            deadline.remaining() - fallbackReserve
        )

        result = callPrimary(
            operation,
            operationId,
            attemptTimeout
        )

        breaker.record(permit, result)

        if result.success:
            return PRIMARY_SUCCESS(result)

        if result.permanent:
            return mapPermanentError(result)

        if result.outcomeUnknown:
            return lookupOrReconcile(operationId, deadline)

        if not result.retryable:
            break

        if attempts == maxAttempts:
            break

        delay = backoffWithJitter(attempts)

        if delay + minimumAttemptBudget > deadline.remaining():
            break

        if retryBudget.exhausted:
            break

        sleepWithCancellation(delay)
        attempts = attempts + 1

    return executeSafeFallbackOrUnavailable(
        operation,
        deadline.remaining()
    )
~~~

Pseudocode minh họa các quyết định chính. Production implementation phải xử lý race khi breaker chuyển state, permit lifecycle, cancellation, late response, telemetry và semantics của timeout/unknown outcome.

## 17. Quan sát tương tác của bốn cơ chế

Cần theo dõi cả logical operation lẫn dependency attempt.

### Metrics

- Logical request count và completion rate.
- Attempt count theo dependency.
- Retry/initial ratio.
- Attempt timeout và end-to-end deadline exceeded.
- Circuit breaker state/transition.
- Breaker rejected/short-circuited calls.
- Half-open probe success/failure.
- Fallback activation rate theo reason.
- Fallback success/failure và stale age.
- Retry budget exhaustion.
- Dependency latency/error rate.
- Bulkhead saturation và queue wait.
- Unknown outcome và reconciliation age.
- Verified goodput và business invariant violation.

Không dùng operation ID hoặc user ID cardinality cao làm metric label. Dùng log/trace để truy nguyên một operation.

### Trace span

Một trace nên thể hiện:
- Logical operation span.
- Mỗi dependency attempt.
- Timeout và remaining deadline.
- Breaker permit/state.
- Retry delay và attempt number.
- Fallback span và source.
- Final outcome: primary, degraded, rejected, failed hoặc unknown.

Nếu fallback chạy nhưng trace chỉ hiện request thành công, nhóm không thể biết dependency chính đang lỗi.

### Log

Ghi policy version, dependency, error class, attempt number, breaker state, fallback reason, stale age, operation ID đã redact và final outcome. Không log payload nhạy cảm hoặc secret.

## 18. Fault injection matrix cho tương tác retry, timeout, breaker và fallback

| Scenario | Fault | Hành vi mong đợi |
|---|---|---|
| Lỗi thoáng qua | Một vài 503 rồi phục hồi | Retry trong budget, request thành công |
| Dependency treo | Không trả response | Attempt timeout, breaker tích lũy lỗi, fallback hoặc fail-fast |
| Slow-call degradation | Response chậm hơn threshold | Breaker phản ứng theo slow-call policy |
| Breaker open | Dependency tiếp tục lỗi | Không gửi thêm primary attempt |
| Breaker half-open | Dependency mới hồi phục | Probe có giới hạn, không tạo burst |
| Retry budget cạn | Nhiều operation cùng lỗi | Retry bị chặn, fallback theo contract |
| Deadline gần hết | Backoff lớn hơn thời gian còn | Không bắt đầu attempt vô ích |
| Fallback chậm | Cache/replica cũng bị delay | Fallback timeout và terminal response rõ |
| Fallback stale | Cache vượt freshness limit | Không dùng dữ liệu stale ngoài contract |
| Fallback stampede | Nhiều cache miss đồng thời | Request coalescing/concurrency cap bảo vệ origin |
| Unknown write outcome | Response mất sau commit | Status lookup, không retry side effect mù |
| Permanent error | 400/403/business reject | Không retry hoặc fallback bỏ qua validation |
| Dependency flapping | Up/down liên tục | Breaker ổn định, không retry đồng bộ |
| Multi-layer retry | Nhiều client cùng retry | Tổng attempts nằm trong budget |
| Caller cancellation | Caller hủy trong backoff | Không tạo attempt mới |
| Recovery burst | Dependency vừa phục hồi | Half-open và ramp-up không overload |

## 19. Test case mẫu: dependency lỗi kéo dài rồi phục hồi

**ID:** ICB-RETRY-FALLBACK-01

**Mục tiêu:** chứng minh retry, timeout, breaker và fallback phối hợp để giữ deadline và không tạo retry storm.

**Tiền điều kiện:**
- Có primary dependency và fallback cache/snapshot.
- Có deadline tổng và per-attempt timeout.
- Retry policy có max attempts, backoff, jitter và budget.
- Breaker có closed/open/half-open threshold.
- Fallback có freshness limit và timeout riêng.
- Có metric/trace theo operation và attempt.
- Có kill switch và stop condition.

**Thực hiện:**
1. Chạy baseline khi primary khỏe.
2. Gây latency cao rồi chuyển sang timeout/503 có kiểm soát.
3. Gửi workload đồng thời theo profile đã định.
4. Xác minh attempt timeout không vượt deadline.
5. Xác minh retry dùng backoff/jitter và dừng khi budget/attempt limit cạn.
6. Theo dõi breaker chuyển Open theo threshold.
7. Xác minh request mới không tiếp tục gọi primary khi breaker Open.
8. Xác minh fallback chỉ dùng dữ liệu trong freshness limit và trả trạng thái degraded.
9. Làm fallback chậm hoặc cache miss để kiểm tra timeout/isolation.
10. Khôi phục primary.
11. Theo dõi Half-open probe với concurrency giới hạn.
12. Tăng traffic dần khi probe thành công.
13. Đo retry burst, dependency saturation, goodput và latency.
14. Đối soát operation ID, duplicate effect và unknown outcome.

**Tiêu chí đạt:**
- Mọi attempt nằm trong deadline và retry budget.
- Breaker chặn primary calls khi Open.
- Half-open probe có giới hạn.
- Fallback không vượt freshness hoặc correctness contract.
- Permanent/unknown outcome không bị retry mù.
- Dependency không bị overload lại khi phục hồi.
- Logical operation có kết quả cuối truy nguyên được.
- SLI, goodput và invariant đạt acceptance criteria.

## 20. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Timeout | Per-attempt và total deadline được tuân thủ | Request giữ tài nguyên quá deadline |
| Retry | Chỉ retry lỗi phù hợp, có attempt/budget limit | Retry permanent hoặc vô hạn |
| Breaker | Mọi primary attempt được kiểm tra breaker | Retry tiếp tục gọi khi breaker Open |
| Breaker accounting | Failure/slow-call semantics rõ | Một logical operation làm sai lệch metric hoặc breaker scope |
| Half-open | Probe concurrency giới hạn | Nhiều instance tạo recovery burst |
| Fallback | Đúng freshness, security và business semantics | Trả success giả hoặc dữ liệu sai |
| Unknown outcome | Lookup/reconciliation trước side effect retry | Timeout bị coi là rollback |
| Resource isolation | Fallback và primary có budget phù hợp | Fallback làm cạn tài nguyên khác |
| Recovery | Traffic tăng dần và dependency ổn định | Dependency bị sập lại do burst |
| Observability | Attempt và logical outcome phân biệt được | Chỉ thấy một response cuối không rõ nguyên nhân |

Một request kết thúc bằng fallback degraded có thể đạt nếu contract cho phép, dữ liệu nằm trong freshness limit và journey vẫn giữ invariant. Một request trả HTTP 200 nhưng dùng dữ liệu sai hoặc bỏ qua authorization là không đạt.

## 21. Những sai lầm thường gặp

**Đặt retry ngoài breaker mà không kiểm tra từng attempt.** Breaker có thể không chặn retry tiếp theo. Xác minh decorator order và permit lifecycle.

**Timeout quá dài.** Thread và connection bị giữ trong lúc dependency không phản hồi. Phân bổ deadline theo journey.

**Retry mọi timeout.** Timeout sau khi gửi side effect có thể là unknown outcome. Lookup trước khi retry.

**Không có jitter.** Nhiều client retry cùng lúc. Dùng jitter và retry budget.

**Breaker mở quá chậm.** Retry attempts tiếp tục dồn vào dependency. Kiểm tra attempt-level accounting và threshold.

**Breaker mở quá nhạy.** Một vài lỗi ngắn làm chức năng bị chặn. Chọn minimum calls, rolling window và scope phù hợp.

**Fallback gọi lại primary.** Hệ thống tiếp tục dồn tải vào dependency lỗi qua một đường khác. Tách dependency và giới hạn fallback chain.

**Fallback không có timeout.** Đường dự phòng cũng có thể treo. Dùng remaining deadline và timeout riêng.

**Dùng stale cache cho mọi dữ liệu.** Có thể làm sai quyền, số dư hoặc tồn kho. Đặt freshness contract theo field/journey.

**Half-open cho quá nhiều probe.** Dependency vừa hồi phục lại bị quá tải. Giới hạn concurrency và ramp-up.

**Không phân biệt degraded success với normal success.** SLI có thể che dependency outage. Gắn outcome và fallback reason.

**Chỉ đếm logical request.** Không thấy attempt amplification. Đo attempt rate và logical goodput riêng.

**Không kiểm tra cancellation.** Retry loop tiếp tục sau khi caller đã bỏ cuộc. Propagate cancellation và deadline.

## 22. Checklist phối hợp retry, timeout, circuit breaker và fallback

### Policy và thời gian

- [ ] Deadline tổng được truyền xuyên service.
- [ ] Per-attempt timeout nằm trong remaining budget.
- [ ] Connection/queue wait được tính vào deadline.
- [ ] Retryable, permanent và unknown outcome được phân biệt.
- [ ] Maximum attempts, backoff, jitter và retry budget được định nghĩa.
- [ ] Không bắt đầu retry nếu không đủ thời gian hữu ích.
- [ ] Cancellation dừng backoff và attempt mới.

### Circuit breaker

- [ ] Breaker scope theo dependency/operation phù hợp.
- [ ] Xác định breaker đếm attempt hay logical operation.
- [ ] Retry sequence kiểm tra breaker trước mỗi primary attempt.
- [ ] Failure và slow-call threshold được kiểm chứng.
- [ ] Open state chặn primary call.
- [ ] Half-open probe có concurrency và budget giới hạn.
- [ ] Fallback failure không làm sai breaker accounting của primary.

### Fallback và correctness

- [ ] Fallback có contract, timeout và resource budget riêng.
- [ ] Cache/replica có freshness limit và source version.
- [ ] Security và business invariant không bị bỏ qua.
- [ ] Fallback chain có giới hạn và không quay lại dependency lỗi.
- [ ] Unknown write outcome được lookup/reconcile.
- [ ] Side effect có idempotency key ổn định.
- [ ] Degraded response được phân biệt với normal success.

### Kiểm thử và evidence

- [ ] Lỗi transient, permanent, timeout và slow-call.
- [ ] Breaker Open/Half-open và dependency flapping.
- [ ] Retry budget exhaustion và deadline gần hết.
- [ ] Fallback chậm, stale, miss và stampede.
- [ ] Multi-layer retry và cancellation.
- [ ] Recovery burst và traffic ramp-up.
- [ ] Attempt-level và logical-level metrics được lưu.
- [ ] Trace thể hiện breaker, retry và fallback path.
- [ ] SLI, goodput, invariant và limitation được báo cáo.

Retry, timeout, circuit breaker và fallback chỉ tạo thành một cơ chế phục hồi đáng tin cậy khi chúng dùng chung deadline, retry budget và semantics của logical operation. Timeout giới hạn thời gian, retry xử lý lỗi tạm thời, breaker bảo vệ dependency khỏi các lời gọi tiếp diễn khi đang suy giảm, còn fallback duy trì phần chức năng có thể phục vụ an toàn. Khi từng attempt được kiểm soát, fallback có freshness và capacity riêng, outcome không rõ được đối soát, và quá trình phục hồi được ramp-up có giới hạn, hệ thống có thể giảm blast radius mà không che giấu lỗi hoặc tạo dữ liệu sai.
