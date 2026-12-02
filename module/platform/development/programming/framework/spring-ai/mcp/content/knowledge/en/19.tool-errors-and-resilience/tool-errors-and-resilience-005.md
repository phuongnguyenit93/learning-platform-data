# Retry có giới hạn với backoff, jitter và điều kiện phù hợp

> **Chương:** Xử lý lỗi và tăng độ tin cậy khi gọi công cụ  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI dùng Model Context Protocol (MCP) để ứng dụng AI truy cập tools, resources và prompts qua hợp đồng thống nhất. Khi `ChatClient` gọi tool thông qua MCP Client, mạng và backend có thể thất bại tạm thời. Retry giúp khôi phục sau lỗi nhưng **không được** biến một lần gọi thành nhiều hành động nghiệp vụ. Bài này trình bày điều kiện retry, exponential backoff, jitter, ngân sách thời gian, idempotency và chiến lược kiểm thử phù hợp với các phiên bản Spring AI/MCP SDK.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lỗi transport/HTTP, JSON-RPC/MCP, lỗi thực thi tool `isError` và lỗi nghiệp vụ.
2. Xác định một thao tác có thể được phát lại an toàn hay không, nhất là khi kết quả thực thi chưa rõ sau timeout.
3. Thiết kế retry có giới hạn `maxAttempts`, timeout mỗi lần, deadline tổng và ngân sách retry toàn hệ thống.
4. Tính exponential backoff, áp dụng full jitter và xử lý `Retry-After` đúng nghĩa.
5. Không retry mù các lỗi quyền, validation, protocol mismatch hoặc hành động có side effect.
6. Triển khai một retry executor Java đơn giản và hiểu cách phối hợp với Reactor/Resilience4j theo API phiên bản.
7. Đặt retry ở ranh giới đúng trong Spring AI MCP Client, `ToolCallbackProvider`, `ChatClient` và backend.
8. Sử dụng idempotency key, kiểm trạng thái, circuit breaker, bulkhead, quota và audit cho hệ thống production.
9. Kiểm thử số lần gọi thực tế, backoff, cancellation, reconnect, lỗi mơ hồ và việc không ghi dữ liệu trùng.

## 1. Tại sao retry phải có điều kiện?

Giả sử người dùng hỏi trạng thái đơn `DH-108`. `ChatClient` đề nghị MCP Tool:

~~~text
get_order_status(orderId="DH-108")
~~~

Nếu một request chỉ đọc bị lỗi `503` do dịch vụ tạm bảo trì, ứng dụng có thể đợi ngắn rồi thử lại để cung cấp câu trả lời chính xác.

Nhưng nếu người dùng yêu cầu tạo phiếu trả hàng:

~~~text
create_return_request(orderId="DH-108", reason="Damaged")
~~~

MCP Server có thể đã ghi bản ghi thành công, còn client timeout do response bị mất. Retry vô điều kiện có thể tạo **hai phiếu**.

Vì vậy, retry đúng cần thỏa **đồng thời**:

1. **Thao tác an toàn để phát lại:** read-only hoặc có cơ chế idempotency thực sự.
2. **Lỗi có khả năng phục hồi:** tín hiệu transient đáng tin cậy, không phải lỗi quyền hay logic.
3. **Còn ngân sách:** số lần thử, deadline, quota và circuit breaker vẫn cho phép.

~~~mermaid
flowchart TD
    A["MCP tool call thất bại"] --> B{"Replay-safe hoặc được bảo vệ idempotency?"}
    B -- "Không" --> X["Dừng, kiểm trạng thái hoặc báo lỗi"]
    B -- "Có" --> C{"Lỗi tạm thời theo contract?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Còn attempts, deadline và quota?"}
    D -- "Không" --> X
    D -- "Có" --> E["Tính backoff + jitter / Retry-After"]
    E --> F["Kiểm quyền & gửi attempt tiếp"]
    F --> G{"Thành công?"}
    G -- "Có" --> H["Trả kết quả"]
    G -- "Không" --> A
~~~

**Thông điệp xuyên suốt:** retry là cơ chế phục hồi có kiểm soát; không phải cách buộc mọi lời gọi công cụ phải thành công.

## 2. Hiểu nơi phát sinh lỗi trong Spring AI MCP

Một kiến trúc điển hình:

~~~text
User
  -> ChatClient / model tool decision
  -> ToolCallbackProvider (MCP callbacks)
  -> MCP Client
  -> STDIO hoặc Streamable HTTP
  -> MCP Server
  -> Tool handler
  -> Domain service / database / external API
~~~

Mỗi tầng có loại lỗi và tín hiệu khác nhau.

| Tầng | Ví dụ | Điều cần phân biệt |
| --- | --- | --- |
| Transport | Connection refused, reset, broken pipe, DNS timeout | Request đã được gửi bao nhiêu phần? |
| HTTP gateway | `408`, `429`, `502`, `503`, `504` | Có khả năng tạm thời; chưa nói replay-safe |
| HTTP security | `401`, `403` | Lỗi xác thực/quyền; không retry mù |
| JSON-RPC | `method not found`, `invalid params` | Thường là contract/config sai |
| MCP tool execution | `CallToolResult.isError = true` | Cần đọc mã lỗi nghiệp vụ đáng tin |
| Domain validation | `INVALID_ORDER_ID`, `ORDER_NOT_FOUND` | Gửi lại cùng input thường vô ích |
| Backend timeout | Client hết giờ sau khi gửi request | Có thể đã commit thành công |
| Model/provider | Model response timeout | Retry model không đồng nghĩa retry tool an toàn |
| Quota | Rate limit hoặc cooldown | Phải tôn trọng quyền và thời gian chờ |
| Cancellation | User hủy hoặc request deadline hết | Không tiếp tục gửi attempt mới |

### 2.1. Tool execution error và JSON-RPC error là hai thứ khác nhau

Khi handler MCP chạy nhưng báo lỗi:

~~~json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_FOUND"
      }
    ],
    "isError": true
  }
}
~~~

`isError: true` **không có nghĩa** lỗi có thể retry. `ORDER_NOT_FOUND` thường yêu cầu kiểm lại mã đơn hoặc quyền; thử lại ngay sẽ không sửa được input.

Lỗi giao thức JSON-RPC lại có thể là:

~~~json
{
  "jsonrpc": "2.0",
  "id": 31,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
~~~

Đây thường là lỗi schema/contract không nên phát lại request cũ. Lỗi HTTP `401` còn có thể xảy ra **trước khi MCP parser nhận request**.

### 2.2. Không giả định có field retry chuẩn cho mọi MCP Tool

MCP không bắt buộc mọi `CallToolResult` đều có `retryable` hoặc `retryAfterMs` như metadata chuẩn. Ứng dụng có thể thiết kế output lỗi có cấu trúc:

~~~json
{
  "code": "UPSTREAM_TEMPORARILY_UNAVAILABLE",
  "retryable": true,
  "retryAfterMs": 1500
}
~~~

Đây là **hợp đồng do ứng dụng định nghĩa**, không phải tính năng bắt buộc của MCP. Nếu tool chỉ trả chuỗi lỗi tự do, không nên parse bằng một regex rồi cho phép retry tool tài chính.

Chỉ tin mã lỗi được phát từ handler/service có contract rõ và được client validate. Nội dung được tìm thấy từ web hoặc tài liệu do người khác tạo **không có quyền sửa retry policy**.

## 3. Xác định replay safety và idempotency

**Idempotent** theo nghĩa nghiệp vụ là thực hiện lại cùng operation không gây tác động ngoài ý muốn khác so với một lần thực thi. Một method được đặt tên `get_*` có thể vẫn ghi dữ liệu; một tool “đọc” có thể tạo báo cáo mới hoặc tăng quota.

| Tool / lời gọi | Hành vi thường gặp | Retry khi lỗi transient? |
| --- | --- | --- |
| `get_order_status` | Chỉ đọc trạng thái hiện hành | Có thể, nếu được xác minh read-only |
| `get_policy` / `resources/read` | Đọc tài liệu | Có thể, nếu quyền còn hợp lệ |
| `search_documents` | Tìm kiếm | Có thể, xét quota và chi phí |
| `prompts/get` | Lấy template | Có thể, nếu chỉ đọc |
| `create_return_request` | Tạo bản ghi | **Không mặc định** |
| `refund_payment` | Thực thi tài chính | Chỉ theo idempotency + approval |
| `send_email` | Tạo tác động bên ngoài | Không mặc định |
| `start_export_job` | Tạo job bất đồng bộ | Cần job key/idempotency |
| `delete_document` | Thay đổi trạng thái | Cần semantics cụ thể |
| `resources/subscribe` | Thay đổi trạng thái subscription | Xét session và kết quả trước khi retry |

### 3.1. Timeout có thể để lại trạng thái không rõ

Ví dụ:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant D as Database
    C->>S: create_return_request(DH-108)
    S->>D: INSERT return request
    D-->>S: COMMIT OK
    S--xC: Response bị mất
    Note over C: Timeout, chưa rõ trạng thái
    Note over S,D: Hành động đã thành công
~~~

Nếu client retry vì thấy timeout, backend có thể tạo bản ghi thứ hai. Đây là **ambiguous outcome**. Timeout ở client không chứng minh rollback trên server.

### 3.2. HTTP method không đủ để suy ra idempotency của MCP tool

Trong Streamable HTTP, nhiều request `tools/call` đều đi qua `POST /mcp`, kể cả tool đọc. HTTP client không tự biết một `POST` chứa tool read-only hay tool ghi. Vì vậy không dựa **riêng** vào HTTP method để phân loại có thể retry.

Với STDIO cũng tương tự: cùng message `tools/call` có thể là đọc hoặc ghi, nên cần policy theo **tên tool và hợp đồng nghiệp vụ**.

### 3.3. JSON-RPC id không phải business idempotency key

`id` của JSON-RPC dùng ghép request và response. Nó không tự có các đảm bảo:

- Bền vững qua khởi động lại.
- Scope theo tenant, user và operation.
- Unique trong database.
- Phát hiện cùng key nhưng payload thay đổi.
- Trả kết quả đã commit cho lần gọi lại.

Muốn chống trùng cần **idempotency key và lưu trạng thái ở domain service**, không chỉ giữ `id` hoặc MCP session ID.

## 4. Giới hạn số lần retry: attempts không phải retries

Một retry policy nên xác định:

- `maxAttempts`: **tổng số calls**, gồm lần đầu.
- `maxRetries`: **số lần bổ sung** sau lần đầu nếu thư viện dùng thuật ngữ này.
- `perAttemptTimeout`: giới hạn một request không phản hồi.
- `totalBudget`: thời gian tối đa cho toàn bộ operation, gồm attempts và các lần nghỉ.
- `retryableFailure`: bộ phân loại lỗi.
- `retryableTool`: whitelist tool replay-safe.
- `retryBudget`: tổng nguồn lực dành cho retries ở hệ thống.

Ví dụ cho một tool đọc:

| Tham số | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| `maxAttempts` | 4 | 1 lần đầu, tối đa 3 retries |
| `baseDelay` | 200 ms | Backoff sau lỗi đầu tiên |
| `maxDelay` | 2 s | Cap thời gian nghỉ |
| `perAttemptTimeout` | 2 s | Timeout mỗi call |
| `totalBudget` | 8 s | Giới hạn cho toàn bộ tool operation |
| `jitter` | Full jitter | Ngẫu nhiên hóa delay |
| `allowedFailures` | Lỗi transport transient, `503`, `429` có cooldown | Không retry lỗi vĩnh viễn |

**Các con số là lựa chọn minh họa, không phải mặc định Spring AI.** Cần điều chỉnh bằng latency thực tế, SLA của chat, số upstream và khả năng xử lý của server.

### 4.1. Không cộng dồn các timeout tùy tiện

Giả sử SLA user là 20 giây:

~~~text
Auth và validation:                  1s
MCP tool gồm các attempts/backoff:   8s
Sanitize/cấu trúc ngữ cảnh:          1s
Model generation:                   8s
Dự phòng response:                  2s
TOTAL:                             20s
~~~

Nếu toàn bộ vòng tool đã dùng gần hết 8 giây, không thêm một vòng retries mới ở service. Mỗi tầng cần biết **deadline chung**.

### 4.2. Retry budget ngăn khuếch đại traffic

100 operations/giây với mỗi operation tối đa 4 attempts có thể tạo tới 400 lời gọi/giây khi sự cố diện rộng. Thêm retry ở HTTP client hoặc downstream có thể tăng tiếp.

Nên giới hạn:

- Phần trăm/tỷ lệ retries so với operations ban đầu.
- Tổng in-flight retries.
- Quota theo tool, tenant và upstream.
- Circuit breaker mở khi dependency quá tải.
- Số attempts xuyên các tầng, không chỉ trong một wrapper.

## 5. Exponential backoff

Backoff theo hàm mũ tăng khoảng nghỉ sau mỗi thất bại. Gọi `n` là **số lần thất bại đã xảy ra**, bắt đầu từ 1:

\[
B_n = \min(B_{\max}, B_{\text{base}}\times 2^{n-1})
\]

Với `B_base = 200 ms`, `B_max = 2.000 ms`:

| Sau lần lỗi thứ `n` | Capped exponential backoff |
| --- | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 2.000 ms |
| 6+ | 2.000 ms |

Đây là **delay giữa attempts**, không phải thời hạn của từng attempt.

### 5.1. Vì sao fixed delay gây vấn đề?

Nếu 1.000 MCP Clients cùng nhận `503` và cùng retry sau đúng 1 giây, chúng có thể tạo một **đỉnh tải** vào thời điểm server vừa phục hồi. Backoff giảm tần suất nhưng những client cùng lịch vẫn có thể đồng bộ. Cần thêm jitter.

## 6. Jitter phân tán retries

**Full jitter** chọn ngẫu nhiên một delay trong khoảng từ 0 đến capped exponential backoff:

\[
W_n \sim \mathrm{Uniform}(0,B_n)
\]

Nếu `B_n = 800 ms`, ba client có thể chọn 90 ms, 350 ms và 720 ms. Những số này chỉ để minh họa, không cố định.

| Cách chọn delay | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| Fixed 1 giây | Dễ hiểu | Dễ retry storm |
| Exponential không jitter | Giảm số lần thử nhanh | Vẫn đồng bộ theo lịch |
| **Full jitter** | Phân tán tải rộng, đơn giản | Có thể chọn delay gần 0 |
| Equal jitter | Giữ mức nghỉ tối thiểu lớn hơn | Ít phân tán ở khoảng ngắn |
| Decorrelated jitter | Giảm tương quan giữa các lần | Khó dự đoán/test hơn |

**Full jitter thường là lựa chọn tốt để bắt đầu**, nhưng cần kết hợp retry budget, deadline và hints từ server. Không để random delay = 0 dẫn đến vòng loop nóng không giới hạn.

### 6.1. Cách tính đơn giản

~~~text
afterFailureN:
  cappedBackoff = min(maxDelay, baseDelay * 2^(N - 1))
  jitter = randomUniform(0, cappedBackoff)
  wait = jitter
~~~

Với `maxAttempts = 4` chỉ có tối đa **3 khoảng nghỉ**; lần thứ tư thất bại thì trả lỗi chứ không tính chờ thứ tư.

### 6.2. Không hiểu jitter là phép bỏ qua chính sách server

Nếu upstream yêu cầu đợi **ít nhất 5 giây**, full jitter từ 0–5 giây không được phép khiến client thử lại sau 100 ms. Phải tôn trọng `Retry-After` hoặc cooldown server có hợp đồng đáng tin.

## 7. Retry-After: tín hiệu về thời gian chờ tối thiểu

HTTP `Retry-After` thường xuất hiện với `429 Too Many Requests` hoặc `503 Service Unavailable`. Nó có thể chứa số giây:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

hoặc HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Sun, 29 Nov 2026 09:00:00 GMT
~~~

Một HTTP adapter nên:

1. Parse số giây hoặc RFC 1123 HTTP-date bằng thư viện phù hợp.
2. Tính thời điểm sớm nhất được retry, xét sai lệch đồng hồ khi cần.
3. Kiểm giá trị âm/quá lớn/sai format và không tin thời gian không được kiểm.
4. Chỉ retry nếu tool replay-safe và lỗi thuộc danh sách cho phép.
5. Kết hợp cooldown với backoff/jitter mà **không thử trước thời điểm server chỉ định**.
6. Nếu thời gian chờ vượt `totalBudget`, **dừng**, không cắt ngắn rồi thử trước.
7. Không để server ngoài ý muốn giữ client treo vô hạn bằng giá trị cực lớn.

Một policy có thể tính:

~~~text
jitterDelay = randomUniform(0, cappedBackoff)
minimumServerWait = parsedRetryAfterOrZero
wait = max(jitterDelay, minimumServerWait)
~~~

Nếu muốn phân tán các client ngay sau cooldown, có thể cộng thêm một khoảng jitter nhỏ **sau** `minimumServerWait`, nhưng vẫn phải nằm trong deadline.

**Retry-After không bắt buộc phải retry**. Nó chỉ quy định cách đợi nếu retry đã được phép.

## 8. Phân loại mã lỗi để retry đúng

### 8.1. HTTP và transport

| Mã/tín hiệu | Tool đọc replay-safe | Tool ghi chưa có idempotency | Lý do |
| --- | --- | --- | --- |
| Kết nối bị từ chối trước khi gửi | Có thể retry | Chỉ khi chắc chưa gửi và policy cho phép | Server có thể tạm chưa sẵn sàng |
| Reset/EOF sau khi gửi | Có thể retry | **Không tự retry** | Không biết server đã commit chưa |
| `408` | Có thể retry | Không mặc định | Request timeout có thể mơ hồ |
| `429` | Tôn trọng cooldown | Chỉ khi idempotent | Server đang giới hạn |
| `502` | Có thể retry | Không mặc định | Gateway có thể lỗi sau xử lý |
| `503` | Có thể retry | Không mặc định | Tạm không khả dụng |
| `504` | Có thể retry | Không mặc định | Backend có thể vẫn chạy |
| `500` | Chỉ khi có contract transient rõ | Không mặc định | Có thể là bug vĩnh viễn |
| `400`/`422` | Không | Không | Sai input |
| `401` | Không retry mù | Không | Cần xử lý auth |
| `403` | Không | Không | Thiếu quyền |
| `404` | Không mặc định | Không | Sai đường dẫn/tài nguyên |
| `409` | Chỉ theo contract cụ thể | Không mặc định | Conflict nghiệp vụ |

### 8.2. HTTP 401 khác OAuth refresh

Token hết hạn có thể khiến client thực hiện **refresh theo OAuth flow hợp lệ**, rồi phát lại một lần khi operation được phép replay. Không thiết kế vòng exponential retry cho mọi `401`. `403` tuyệt đối không phải tín hiệu “cứ thử với quyền cao hơn”.

Không đặt access token trong prompt, tool arguments hoặc query URL để “khắc phục nhanh” lỗi xác thực.

### 8.3. Lỗi tool và protocol

| Lỗi/mã ứng dụng | Retry? |
| --- | --- |
| `INVALID_PARAMS`, JSON-RPC `-32602` | Không |
| `METHOD_NOT_FOUND` hoặc capability không hỗ trợ | Không |
| `ORDER_NOT_FOUND` | Không mặc định |
| `ACCESS_DENIED` | Không |
| `APPROVAL_REQUIRED` | Không; cần phê duyệt |
| `BUSINESS_RULE_VIOLATION` | Không |
| `UPSTREAM_TEMPORARILY_UNAVAILABLE` | Có thể với tool read-only |
| `RATE_LIMITED` với cooldown hợp lệ | Có thể với replay-safe operation |
| `UNKNOWN_WRITE_OUTCOME` | **Không tự retry**; kiểm trạng thái |
| `ALREADY_PROCESSED` | Không gửi action mới; lấy kết quả |

Những mã như `UPSTREAM_TEMPORARILY_UNAVAILABLE` là **minh họa contract do ứng dụng thiết kế**, không phải enum chuẩn luôn có trong MCP Java SDK.

### 8.4. Không retry mọi exception

Nếu cấu hình bắt `Exception.class` và retry tất cả, policy có thể lặp:

- `NullPointerException` do bug.
- Validation hoặc authorization exception.
- Mã lỗi HTTP bị adapter gộp vào một exception chung.
- Cancellation hoặc interruption.
- Lỗi thao tác ghi mà trạng thái chưa biết.

Cần chuyển lỗi ở lớp transport/MCP thành **phân loại ứng dụng có ngữ nghĩa rõ**, không dựa trên chuỗi thông báo lỗi hoặc regex tự do.

## 9. Java: retry executor có giới hạn và full jitter

Đây là ví dụ **Java thuần**, không dựa vào một method nội bộ chưa xác minh của MCP SDK. Nó phù hợp để bọc một operation **read-only và blocking**. Cần cấu hình timeout cho HTTP/MCP Client riêng: executor này không tự ngắt một lời gọi I/O bị treo.

~~~java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Predicate;

record RetryPolicy(
        int maxAttempts,
        Duration baseDelay,
        Duration maxDelay,
        Duration totalBudget) {

    RetryPolicy {
        if (maxAttempts < 1 || maxAttempts > 10
                || baseDelay.isZero() || baseDelay.isNegative()
                || maxDelay.compareTo(baseDelay) < 0
                || totalBudget.isZero() || totalBudget.isNegative()
                || baseDelay.toMillis() < 1) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
    }
}

@FunctionalInterface
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}

@FunctionalInterface
interface RandomSource {
    double nextDouble(); // [0.0, 1.0)
}

final class RetryExecutor {

    private final RetryPolicy policy;
    private final Sleeper sleeper;
    private final RandomSource random;

    RetryExecutor(
            RetryPolicy policy, Sleeper sleeper, RandomSource random) {
        this.policy = policy;
        this.sleeper = sleeper;
        this.random = random;
    }

    <T> T execute(
            Callable<T> operation,
            Predicate<Exception> retryable) throws Exception {

        final long started = System.nanoTime();

        for (int attempt = 1; ; attempt++) {
            // Timeout cho mỗi attempt phải nằm ở transport adapter.
            try {
                return operation.call();
            } catch (Exception failed) {
                if (attempt >= policy.maxAttempts()
                        || !retryable.test(failed)) {
                    throw failed;
                }

                long elapsed = System.nanoTime() - started;
                long remaining =
                        policy.totalBudget().toNanos() - elapsed;
                if (remaining <= 0) {
                    throw failed;
                }

                long cap = policy.maxDelay().toMillis();
                long backoff = policy.baseDelay().toMillis();

                // attempt = 1 -> backoff base, attempt = 2 -> 2*base.
                for (int i = 1; i < attempt; i++) {
                    backoff = backoff > cap / 2
                            ? cap : Math.min(cap, backoff * 2);
                }

                // Giữ tối thiểu 1 ms tránh loop nóng.
                long jitter = Math.max(
                        1L, (long) (random.nextDouble() * backoff));

                if (Duration.ofMillis(jitter).toNanos() >= remaining) {
                    throw failed;
                }

                try {
                    sleeper.sleep(Duration.ofMillis(jitter));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
    }
}
~~~

Cách dùng minh họa:

~~~java
RetryPolicy policy = new RetryPolicy(
        4,
        Duration.ofMillis(200),
        Duration.ofSeconds(2),
        Duration.ofSeconds(8));

RetryExecutor executor = new RetryExecutor(
        policy,
        duration -> Thread.sleep(duration.toMillis()),
        () -> ThreadLocalRandom.current().nextDouble());

// TransientReadFailure và callMcpReadTool là API ứng dụng.
String result = executor.execute(
        () -> callMcpReadTool("DH-108"),
        failure -> failure instanceof TransientReadFailure);
~~~

`TransientReadFailure` và `callMcpReadTool` **không phải API có sẵn của Spring AI/MCP SDK**. Ứng dụng phải tự định nghĩa adapter lỗi, xác định chính xác loại tool có thể replay và giữ context xác thực đúng.

### 9.1. Giới hạn của mã mẫu

Ví dụ giải thích thuật toán, chưa là thư viện production:

- `RandomSource` phải cung cấp số hợp lệ trong [0,1); không đưa random không kiểm soát.
- `baseDelay` và `maxDelay` cần giới hạn để tránh overflow/độ phân giải bất thường.
- `System.nanoTime()` đo elapsed monotonic; **không tự hủy operation.call()` đang chạy quá deadline**.
- Cần per-attempt timeout ở transport, deadline ở tầng điều phối và cancellation propagation.
- Chưa có `Retry-After`, circuit breaker, distributed retry budget hay tracing; tích hợp tại adapter.
- `Thread.sleep` chặn thread; **không dùng trong WebFlux event loop**.
- Không dùng executor trên cho tool ghi khi chưa chứng minh idempotency và kiểm trạng thái.
- Khi phép phân loại lỗi không đáng tin, ưu tiên dừng.
- Max attempts **bao gồm lần đầu**; đừng nhầm với `maxRetries` của thư viện khác.

### 9.2. Bounded retry không đảm bảo end-to-end deadline

Nếu operation đang bị treo, tính remaining sau khi exception xuất hiện là chưa đủ. Production phải cấu hình:

~~~text
totalDeadline = min(userSlaBudget, callerRemainingBudget)
perAttemptTimeout <= remainingTotalBudget
retryDelay < remainingTotalBudget
no new attempt when deadline/cancelled
~~~

Timeout và cancellation không đồng nghĩa rollback một transaction đã commit.

## 10. Reactor, Spring Retry và Resilience4j

Trong Spring Boot, bạn có thể dùng thư viện retry thay vì vòng lặp thủ công. Quan trọng là **semantics của configuration** chứ không phải chọn một annotation bất kỳ.

### 10.1. Reactor: retry nonblocking

Với MCP Client asynchronous/reactive, dùng cơ chế lên lịch thay vì `Thread.sleep`.

Pseudocode minh họa:

~~~text
Mono.defer(() -> invokeReplaySafeMcpRead())
    .timeout(perAttemptTimeout)
    .retryWhen(
        Retry.backoff(maxRetries, baseDelay)
            .maxBackoff(maxDelay)
            .jitter(0.5)
            .filter(error -> isTransient(error) && isReplaySafe)
    )
    .timeout(totalBudget)
~~~

`Retry.backoff`, `maxBackoff`, `jitter`, `filter` là API thuộc một số dòng Reactor; cần đối chiếu chính xác phiên bản dependency. `maxRetries` thường đếm các lần retry, không tính lần đầu. `timeout(totalBudget)` ngoài pipeline bảo vệ tổng thời gian. Với tình huống thực, cần xác minh timeout mỗi subscription/attempt và dữ liệu context không mất khi đổi scheduler.

**Cancellation chỉ dừng subscription/attempt theo khả năng client**; không mặc định làm giao dịch đã commit biến mất.

### 10.2. Resilience4j và Spring Retry

Một cấu hình mô tả mong muốn:

~~~yaml
# YAML MÔ TẢ policy của ứng dụng, không phải properties
# mặc định có thể copy nguyên sang Resilience4j.
mcpRetry:
  readOnly:
    maxAttempts: 4
    baseDelay: 200ms
    maxDelay: 2s
    jitter: full
    totalBudget: 8s
    allowedErrors:
      - TRANSIENT_CONNECTION
      - RATE_LIMITED
      - TEMPORARY_UNAVAILABLE
    deniedErrors:
      - INVALID_ARGUMENTS
      - ACCESS_DENIED
      - BUSINESS_FAILURE
      - UNKNOWN_WRITE_OUTCOME
~~~

Khi dùng `RetryConfig`, `IntervalFunction`, event listeners hoặc Spring Retry, kiểm Javadoc của **version đang dùng**. Không tự kết luận mọi phiên bản thư viện hỗ trợ `Retry-After`, retry budget và full jitter mà không cần custom logic.

### 10.3. Chỉ nên có một retry owner

Một dự án có thể bật retry ở:

- HTTP client bên dưới MCP transport.
- MCP Client adapter.
- Tool callback wrapper.
- ChatClient/model adapter.
- Business service/downstream HTTP client.

Nếu các tầng cùng retry độc lập, attempts **nhân lên**, không chỉ cộng lại. Chọn layer có đủ thông tin về tool name, trạng thái và idempotency để làm **retry owner**, rồi giảm/disable retries không cần ở những tầng khác.

## 11. Tích hợp Spring AI MCP ToolCallbackProvider

Spring AI cho phép cấu hình các MCP tools vào `ChatClient` theo API phiên bản:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildClient(
        ChatModel model, ToolCallbackProvider mcpTools) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpTools)
            .build();
}
~~~

`defaultToolCallbacks(mcpTools)` không tự chứng minh mọi tool đều replay-safe. Có thể xây wrapper/policy adapter tại thời điểm callback được resolve; method chính xác phụ thuộc Spring AI BOM và MCP Java SDK.

Ví dụ **pseudocode**, không phải interface Java SDK:

~~~text
callback = approvedMcpProvider.resolve(toolName, trustedCaller)
policy = registry.getRetryPolicy(toolName)

executeTool(arguments, invocationContext):
    verify caller permission and input
    if policy has side effects and no safe replay:
        invoke exactly one business attempt
    else:
        invoke with bounded retry(
            maxAttempts,
            perAttemptTimeout,
            totalDeadline,
            classifyMcpFailure,
            backoffWithJitter,
            retryAfterPolicy
        )
    validate and sanitize result before model
~~~

### 11.1. Không retry toàn bộ ChatClient lượt gọi một cách mù quáng

Ví dụ anti-pattern:

~~~text
retry(() -> chatClient.prompt(userQuestion).call())
~~~

Một lần gọi model mới có thể đề nghị lại tool `refund_payment` hoặc `send_email`. Retry **cả lượt chat** có thể phát lại side effects mà client không kiểm soát.

Với hành động có tác dụng phụ, nên tách:

1. Model đề nghị thao tác.
2. Ứng dụng kiểm dữ liệu và quyền; lấy approval nếu cần.
3. Backend dùng operation ID/idempotency để thực thi tối đa một kết quả nghiệp vụ.
4. Ứng dụng lấy lại trạng thái chắc chắn.
5. Model chỉ dùng kết quả đã xác nhận để giải thích cho người dùng.

### 11.2. Quyền có thể thay đổi giữa attempts

Nếu một user mất quyền giữa lần đầu và lần retry, server **phải kiểm quyền tại attempt sau**. Không cache mutable `currentTenant` toàn cục và không gắn callback của user A cho user B khi ứng dụng xử lý đồng thời. Nếu cần refresh token, sử dụng credential đúng caller và đúng MCP Server audience, không tự đổi sang token admin.

## 12. Tool ghi dữ liệu: idempotency và reconciliation

Trong MCP, không có bảo đảm chung rằng `tools/call` thực thi đúng một lần đối với mọi backend. Muốn retry tool ghi, hệ thống nghiệp vụ cần hợp đồng cụ thể.

### 12.1. Thiết kế khóa thao tác

Ví dụ:

~~~text
tenantId = tenant-a
subject = user-42
operationType = create_return_request
operationId = return-demo-123
orderId = DH-108
requestFingerprint = hash(canonicalBusinessPayload)
~~~

Các giá trị là minh họa, không phải MCP fields mặc định. `operationId` phải được workflow/ứng dụng đáng tin cậy quản lý, gắn với identity và target; không coi `id` JSON-RPC hay một Boolean do model gửi là đủ.

Backend lưu bản ghi idempotency, có unique key theo phạm vi và trạng thái:

| Trạng thái | Hành vi khi nhận lại cùng key |
| --- | --- |
| Chưa tồn tại | Kiểm quyền và tạo operation atomically |
| `IN_PROGRESS` | Trả trạng thái đang xử lý, không tạo hành động thứ hai |
| `SUCCEEDED` | Trả kết quả đã lưu |
| `FAILED_FINAL` | Trả lỗi đã xác định |
| Cùng key nhưng khác fingerprint | Từ chối conflict |
| Không biết trạng thái | Reconcile; không replay bừa |
| Quyền/approval hết hạn | Từ chối theo chính sách hiện tại |

### 12.2. Những bất biến cần có

- Unique key/transaction đảm bảo hai requests đồng thời không cùng tạo action.
- Scope của key phải có tenant, operation và caller/workflow theo policy.
- Cùng key + payload khác **không** thực hiện một hành động mới.
- Có retention dài đủ cho cửa sổ retry/replay; không xóa record quá sớm.
- Approval gắn chính xác với amount, recipient, target và người phê duyệt, không dùng `approved=true` do model tự khai.
- Nếu downstream payment/email API có cơ chế idempotency riêng, sử dụng đúng cách.
- Audit ghi business operation ID và outcome, không ghi credential hoặc PII không cần.

**Idempotency không tự cấp quyền**. Dù request có key hợp lệ, caller vẫn phải được xác thực và được phép thao tác.

### 12.3. Ambiguous outcome: phải kiểm trạng thái

~~~text
Client gửi create_return_request(opId=X)
  -> Server commit thành công
  -> Response mất
  -> Client timeout

Xử lý:
  1. Không tự tạo opId=Y và gọi lại ngay.
  2. Tra trạng thái theo X qua API được phép.
  3. Nếu SUCCEEDED: lấy kết quả trước đó.
  4. Nếu IN_PROGRESS: chờ/poll có giới hạn.
  5. Nếu FAILED_FINAL: trả lỗi đúng.
  6. Nếu không thể xác minh: báo trạng thái chưa rõ,
     không tự tuyên bố thành công/thất bại.
~~~

Không hứa **exactly-once effects** xuyên qua nhiều backend chỉ nhờ MCP transport. Phải kiểm từng ranh giới: database, queue, payment provider và notification.

## 13. Kết nối lại MCP khác việc retry lời gọi tool

Một MCP Client dùng Streamable HTTP/SSE hoặc STDIO có thể bị ngắt và cần khôi phục.

Phân biệt:

| Việc | Mục đích | Có được tự phát lại tool ghi? |
| --- | --- | --- |
| Reconnect transport/session | Khôi phục kênh giao tiếp | **Không** |
| Thực hiện handshake khi protocol yêu cầu | Khôi phục trạng thái kết nối | Không |
| Retry `resources/read` | Đọc lại dữ liệu | Có thể nếu replay-safe |
| Retry `prompts/get` | Lấy template | Có thể nếu chỉ đọc |
| Resubscribe `resources/subscribe` | Khôi phục đăng ký khi hỗ trợ | Cần xét session/capability/trạng thái |
| Replay `tools/call` có side effect | Phát lại hành động nghiệp vụ | Chỉ khi có hợp đồng idempotency |

### 13.1. Lifecycle phụ thuộc protocol và SDK

Với những phiên bản MCP cần `initialize`, client phải hoàn tất bắt tay trước khi thực hiện các lời gọi tiếp. Dòng legacy và modern của MCP Java SDK/Spring AI có thể khác về khởi tạo/lazy connection và handling server unavailable.

**Không retry một protocol mismatch hoặc capability unsupported vô hạn**. Nếu server không hỗ trợ subscription, sampling hay một method khác, đó không phải transient outage chỉ vì client chưa nhận được dữ liệu mong muốn.

### 13.2. Subscription notification không phải cơ chế đảm bảo delivery

Khi có `notifications/resources/updated` hoặc thay đổi catalog, reconnect có thể làm mất thông báo. Ứng dụng cần reconcile/read lại theo quyền và phiên bản; không mặc nhiên tin server replay đầy đủ mọi event. Không nhân bản subscriber chỉ vì reconnect.

### 13.3. SSE reconnect và OAuth

Kết nối stream mới vẫn cần xác thực theo kiến trúc HTTP. `401` có thể yêu cầu token refresh hợp lệ; `403` không phải lý do thử bằng credential quyền cao hơn. `Mcp-Session-Id` không phải bearer token và không được dùng như bằng chứng quyền truy cập.

## 14. Circuit breaker, bulkhead, rate limit và load shedding

Retry hữu ích khi một số lỗi là tạm thời; nó nguy hiểm khi upstream đã quá tải.

~~~mermaid
flowchart LR
    A["Tool requests"] --> B["Rate limiter / quota"]
    B --> C["Bulkhead / concurrency"]
    C --> D["Circuit breaker"]
    D --> E["Bounded retry<br/>backoff + jitter"]
    E --> F["MCP Server"]
    F --> G["Domain service"]
~~~

### 14.1. Circuit breaker

Một circuit breaker theo dõi lỗi/latency, có thể:

- `CLOSED`: cho phép requests bình thường.
- `OPEN`: từ chối nhanh trong một khoảng thời gian khi upstream liên tục lỗi.
- `HALF_OPEN`: cho một lượng nhỏ attempts kiểm tra phục hồi.

Đừng để wrapper retry bỏ qua circuit breaker đang OPEN. Cần quyết định rõ thứ tự lồng các decorators theo mục tiêu: circuit breaker có đếm mỗi attempt hay cả operation, retry nằm trong hay ngoài breaker, và quota có tính attempts lại hay không.

### 14.2. Bulkhead và rate limit

Bulkhead giới hạn số operations/attempts đồng thời. Rate limiter có thể giữ quota riêng cho tenant/tool/upstream. Retry sau `429` phải tính vào budget; không cho client gây tắc nghẽn cả hệ thống khi một tenant tải lớn.

### 14.3. Retry nhiều tầng có thể nhân số lần gọi

Ví dụ:

~~~text
ChatClient retry toàn lượt:       3 attempts
MCP adapter retry:                3 attempts
HTTP client retry:                2 attempts
Downstream service retry:         3 attempts

Worst-case: 3 x 3 x 2 x 3 = 54 calls ở tầng sâu
~~~

Chỉ một hành động của người dùng có thể tạo **54 lần** ở downstream nếu nhiều policy xếp chồng. Cần một **retry owner** và budget thống nhất.

## 15. Timeout, cancellation và fallback an toàn

### 15.1. Nhiều loại timeout

| Timeout | Vấn đề giải quyết | Giới hạn |
| --- | --- | --- |
| Connection timeout | Không kết nối được TCP/TLS | Không quyết định action đã commit |
| Per-request/response timeout | Không nhận kết quả đúng lúc | Outcome có thể chưa rõ |
| Per-attempt timeout | Một lần thử không treo vô hạn | Cần cấu hình ở transport |
| Overall deadline | Tất cả attempts + backoffs | Không tự rollback backend |
| Server execution timeout | Giới hạn xử lý phía server | Có thể job vẫn commit từng phần |
| Model generation timeout | LLM quá chậm | Không tự replay tool ghi |

### 15.2. Cancellation phải dừng retry mới

Nếu người dùng hủy lượt chat hoặc request mất hiệu lực:

- Không lên lịch attempt tiếp.
- Hủy timers/subscriptions khi framework hỗ trợ.
- Không biến interruption/cancellation thành lỗi transient để retry.
- Dọn các tài nguyên local như stream/connection.
- Nếu tool ghi đã bắt đầu, truy vấn trạng thái theo idempotency key khi cần.
- Không tuyên bố “đã hủy giao dịch” trừ khi backend xác minh.

### 15.3. Fallback không được bịa kết quả

Khi không tra được trạng thái đơn, thông báo phù hợp:

> Hiện chưa thể xác minh trạng thái đơn hàng từ hệ thống. Vui lòng thử lại sau hoặc kiểm tra trong ứng dụng quản lý đơn.

Không biến lỗi upstream thành “Đã giao thành công” hay “Không tìm thấy đơn” nếu không có bằng chứng.

Nếu có cache, chỉ dùng dữ liệu stale khi chính sách **cho phép độ cũ đó**, caller còn quyền và câu trả lời nêu rõ thời điểm cập nhật nếu quan trọng.

## 16. Logging, metrics và dữ liệu nhạy cảm

Để chẩn đoán retry, cần biết **một operation có bao nhiêu attempts**. Một log cấu trúc do ứng dụng định nghĩa:

~~~json
{
  "correlationId": "trace-demo-42",
  "operation": "tool:get_order_status",
  "attempt": 2,
  "maxAttempts": 4,
  "failureClass": "UPSTREAM_503",
  "scheduledDelayMs": 325,
  "decision": "RETRY_SCHEDULED",
  "policyVersion": "mcp-read-v1"
}
~~~

Không log bearer token, raw tool arguments chứa PII, đầy đủ tool result, SQL hoặc stack trace hạ tầng nhạy cảm.

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `mcp_tool_attempts_total` | Tổng số attempts |
| `mcp_tool_retries_total` | Số retries thực tế |
| `mcp_tool_retry_exhausted_total` | Operations hết attempts |
| `mcp_tool_retry_suppressed_total` | Retry bị chặn bởi policy |
| `mcp_tool_retry_delay_seconds` | Phân phối thời gian backoff |
| `mcp_tool_duration_seconds` | Latency gồm mọi attempts |
| `mcp_tool_attempt_duration_seconds` | Latency mỗi attempt |
| `mcp_tool_ambiguous_outcome_total` | Tool ghi có outcome chưa rõ |
| `mcp_tool_idempotency_replayed_total` | Request dùng lại kết quả cũ |
| `mcp_tool_circuit_open_total` | Calls bị breaker từ chối |
| `mcp_tool_rate_limited_total` | Lần gặp quota/cooldown |

Đây là tên metrics **đề xuất cho ứng dụng**, không phải lời khẳng định Spring AI/MCP SDK tự phát sẵn. Labels nên có cardinality thấp như tool name, outcome và policy version; không dùng `orderId`/token/email làm label.

### 16.1. Một dashboard nên trả lời

1. Retry success rate cao hơn bao nhiêu so với không retry?
2. Bao nhiêu lần thành công ở attempt 2, 3, 4?
3. Bao nhiêu operations bị dừng vì `Retry-After` quá dài hoặc total deadline?
4. Có tool ghi nào được thực thi hai lần sau timeout không?
5. Có circuit breaker OPEN hoặc tenant nào gây retry storm không?
6. Có attempts tiếp tục chạy sau cancellation không?
7. Error classifier có vô tình retry `401`/`403`/validation không?
8. Sau nâng Spring AI/MCP SDK, số attempts và phân loại lỗi có thay đổi không?

## 17. Ma trận kiểm thử retry

Dùng fake MCP Server, fault injection, business recorder và virtual time/fake sleeper để đo hiệu ứng thật.

| Mã | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| R1 | Read tool thành công lần đầu | Một attempt, không sleep |
| R2 | Read tool lỗi tạm thời rồi thành công | Retry có giới hạn |
| R3 | Tool đọc lỗi liên tục với `maxAttempts=4` | Chính xác bốn calls |
| R4 | JSON-RPC `invalid params` | Không retry |
| R5 | `isError=true` vì `INVALID_ORDER_ID` | Không retry |
| R6 | `isError=true` với mã transient đáng tin | Retry nếu replay-safe |
| R7 | HTTP `429` + `Retry-After: 3` | Không retry trước 3 giây |
| R8 | `Retry-After` vượt deadline | Dừng, không retry sớm |
| R9 | `503` với tool đọc | Backoff + jitter |
| R10 | HTTP `403` | Không retry |
| R11 | HTTP `401` token hết hạn | Chỉ OAuth refresh hợp lệ và replay-safe |
| R12 | `500` chưa xác định lỗi tạm thời | Không tự retry |
| R13 | Tool ghi timeout sau DB commit | Không tạo side effect thứ hai |
| R14 | Cùng idempotency key/cùng payload | Trả kết quả cũ |
| R15 | Cùng key khác payload | Conflict, không thực thi |
| R16 | Hai requests đồng thời cùng key | Một business commit |
| R17 | Fake random xác định | Jitter nằm trong giới hạn |
| R18 | Backoff tăng đến cap | Không vượt maxDelay |
| R19 | Overall budget hết | Không có attempt tiếp |
| R20 | Per-attempt timeout | Không treo vô hạn |
| R21 | User cancellation | Không retry mới |
| R22 | Breaker OPEN | Không gây traffic tới upstream |
| R23 | Tenant A retry quá nhiều | Tenant B không bị chiếm mọi tài nguyên |
| R24 | HTTP + MCP + model retries cùng bật | Số attempts không nhân ngoài dự kiến |
| R25 | SSE reconnect | Không replay tool ghi |
| R26 | Capability không hỗ trợ | Không retry yêu cầu unsupported |
| R27 | Error có credential/stack trace | Không log/gửi secret tới model |
| R28 | Model bị gọi lại sau lỗi | Không lặp hành động tài chính |
| R29 | Thu hồi quyền giữa attempts | Attempt sau bị từ chối |
| R30 | Nâng Spring AI/MCP Java SDK | Phân loại lỗi và behavior giữ đúng |

### 17.1. Test số calls chứ không chỉ câu trả lời

Fake MCP Server:

~~~text
Attempt 1: HTTP 503
Attempt 2: HTTP 503
Attempt 3: success
~~~

Kỳ vọng:

- Ba calls tới server, hai delays đã được ghi nhận.
- Không attempt sau khi deadline hết.
- Chỉ một tool result cuối được đưa vào model.
- Không có credential hoặc PII nhạy cảm trong trace.
- Độ trễ tính **cả** retry, không chỉ attempt cuối.

Một câu trả lời đúng của `ChatClient` không chứng minh server chỉ nhận đúng số calls.

### 17.2. Test ambiguous outcome

~~~text
1. Client gọi create_return_request(opId=X).
2. Backend INSERT + COMMIT xong.
3. Fake transport cắt response.
4. Client nhận timeout.
5. Assert client không tự tạo opId mới và gọi lặp.
6. Reconcile theo opId=X hoặc retry cùng key nếu contract cho phép.
7. Assert business table có đúng một return request.
8. Gửi cùng X nhưng payload khác -> conflict.
~~~

### 17.3. Test backoff không ngủ thật

Dùng `RandomSource` và `Sleeper` giả từ Java demo:

1. Cho random trả `0.25`.
2. Operation lỗi lần một, lỗi lần hai, thành công lần ba.
3. Sleeper chỉ ghi các `Duration` vào một danh sách.
4. Assert lần một nghỉ trong 0…200ms, lần hai trong 0…400ms.
5. Tạo clock/remaining-budget giả nếu cần test chính xác deadline.
6. Với Reactor, dùng virtual time/StepVerifier khi phiên bản hỗ trợ.

Đừng dựa vào wall-clock trong CI để xác nhận jitter chính xác đến từng millisecond; jitter phải có nguồn random thay thế trong test.

## 18. Bài thực hành: MCP Client ổn định, không lặp hành động

**Bối cảnh:** Spring Boot application tích hợp Spring AI `ChatClient` và MCP Client; MCP Server cung cấp:

- `get_order_status(orderId)`: chỉ đọc.
- `create_return_request(orderId, reason)`: ghi dữ liệu.

**Yêu cầu thực hiện:**

1. Xác định Spring AI BOM/MCP Java SDK/transport thực tế và điểm nào đang tự retry.
2. Lập bảng phân loại lỗi HTTP, JSON-RPC và `CallToolResult.isError`; không suy rằng mọi `isError` được retry.
3. Với `get_order_status`, cấu hình tối đa bốn attempts, base 200ms, max delay 2s, full jitter, total budget 8s.
4. Đặt per-attempt timeout riêng tại MCP/HTTP client và overall deadline ở tầng điều phối.
5. Xử lý `Retry-After` cho `429`/`503` mà không retry trước thời gian server yêu cầu.
6. Không dùng blocking sleep trên WebFlux/reactive event loop.
7. Tạo operation ID và cơ chế idempotency atomic cho `create_return_request`.
8. Giả lập server commit rồi mất response; kiểm reconciliation và database không tạo trùng.
9. Thêm circuit breaker, giới hạn in-flight và retry budget theo tool/tenant.
10. Chỉ cho `ChatClient` dùng callbacks theo quyền caller; backend vẫn phải cưỡng chế ACL mỗi attempt.
11. Không retry toàn bộ lời gọi `chatClient.prompt(...).call()` khi nó có thể chứa tool có side effect.
12. Ghi metrics số attempts, retry suppressed, backoff, ambiguous outcomes và latency; log không chứa token/PII.
13. Kiểm thử R1–R30 bằng fake server, fake clock và test database.
14. Thử hai tenant đồng thời, quyền bị thu hồi và SSE reconnect.
15. Cung cấp phản hồi fallback trung thực khi nguồn không thể xác minh dữ liệu.

**Tiêu chí hoàn thành:** retry chỉ diễn ra cho lỗi tạm thời và tool replay-safe; không vượt attempt/deadline; jitter và server cooldown được áp đúng; không có thao tác ghi trùng; metric/log minh bạch và model không bịa dữ liệu khi công cụ thất bại.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `CallToolResult.isError=true` không tự có nghĩa nên retry?  
**Đáp án:** Tool execution error có thể là sai input, thiếu quyền hoặc lỗi nghiệp vụ. Cần error contract và policy theo tool.

**Câu 2.** `maxAttempts=4` trong bài nghĩa là bốn retries sau lần đầu?  
**Đáp án:** Không. Tổng bốn attempts gồm lần đầu, có tối đa ba retries.

**Câu 3.** Exponential backoff và jitter giải quyết hai vấn đề nào?  
**Đáp án:** Backoff làm giảm tần suất retry sau lỗi lặp; jitter phân tán lịch để tránh các client đồng bộ gây đỉnh tải.

**Câu 4.** HTTP `Retry-After: 5`, có thể dùng full jitter để thử lại sau 100ms?  
**Đáp án:** Không. Phải đợi ít nhất thời gian server chỉ định nếu quyết định retry; deadline không đủ thì dừng.

**Câu 5.** `create_return_request` timeout có chắc server chưa ghi bản ghi?  
**Đáp án:** Không. Server có thể đã commit trước khi response mất. Cần idempotency/reconciliation.

**Câu 6.** Có thể dùng `id` JSON-RPC làm business idempotency key không?  
**Đáp án:** Không mặc nhiên. `id` chỉ ghép request/response, không tự quản lý state hoặc unique transaction.

**Câu 7.** Vì sao không retry toàn bộ `ChatClient.prompt().call()` khi có tool ghi?  
**Đáp án:** Model có thể quyết định gọi lại tool, gây side effect trùng.

**Câu 8.** HTTP `401`/`403` có phù hợp exponential retry không?  
**Đáp án:** Không. 401 có thể xử lý credential/refresh qua OAuth hợp lệ; 403 là thiếu quyền, không được thử nâng quyền.

**Câu 9.** Vì sao có `maxAttempts` vẫn cần `overallDeadline`?  
**Đáp án:** Mỗi attempt và khoảng nghỉ có thể kéo dài quá SLA; deadline tổng ngăn request giữ tài nguyên vô hạn.

**Câu 10.** Reconnect SSE có đồng nghĩa phải replay `refund_payment`?  
**Đáp án:** Không. Khôi phục transport khác với tái thực hiện business action.

**Câu 11.** Retry ở HTTP client, MCP adapter, ChatClient và downstream cùng lúc nguy hiểm thế nào?  
**Đáp án:** Attempts có thể nhân nhau, gây retry storm và tăng rủi ro side effect trùng.

**Câu 12.** Nếu tool đọc hết attempts và không có nguồn chắc chắn, model nên trả gì?  
**Đáp án:** Nêu rõ hiện chưa thể xác minh dữ liệu và cách kiểm tra lại, không bịa kết quả nghiệp vụ.

## Ghi nhớ

Trong Spring AI MCP, retry chỉ hợp lý khi **lỗi tạm thời, thao tác có thể phát lại an toàn và vẫn còn giới hạn về attempts/deadline/quota**. Exponential backoff kết hợp jitter giúp giảm retry storm; `Retry-After` phải được tôn trọng và không dùng để hợp thức hóa retry sai quyền. Tool ghi có thể đã commit dù client timeout: cần **idempotency, approval và reconciliation** thay vì gửi lại vô điều kiện. Không nhầm reconnect transport với replay `tools/call`, không retry mù cả lượt `ChatClient` và không để nhiều tầng nhân attempts. Một hệ thống đáng tin cậy không phải hệ thống thử mãi cho đến khi thành công, mà là hệ thống **biết khi nào được phép thử lại và khi nào bắt buộc dừng**.
