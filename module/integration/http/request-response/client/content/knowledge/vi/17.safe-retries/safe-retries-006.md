# Exponential backoff, jitter và giới hạn số lần thử

Một HTTP client gọi Inventory API nhận `503 Service Unavailable`. Nếu tất cả instance của ứng dụng thử lại **ngay lập tức**, chính chúng có thể làm downstream thêm quá tải. Nếu tất cả instance cùng đợi đúng 1 giây rồi thử lại, các yêu cầu có thể tạo thành **một đợt tăng tải đồng bộ**. Nếu thử lại quá nhiều lần, người dùng phải chờ lâu hơn deadline, connection pool bị lấp đầy và hệ thống khuếch đại lỗi.

Đó là lý do chính sách **retry an toàn** thường kết hợp ba thành phần: **exponential backoff** (giãn thời gian chờ tăng dần), **jitter** (ngẫu nhiên hóa thời điểm thử lại) và **giới hạn số lần thử** (không lặp vô hạn). Nhưng ba thành phần này chỉ hữu ích khi đã biết **request nào được phép retry**, **lỗi nào có khả năng tạm thời**, và **thời gian/ngân sách tải còn lại**.

Bài thuộc chương **Thử lại an toàn** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Ngữ cảnh là thiết kế HTTP client tin cậy từ URI, header, phương thức và response đến xác thực, timeout, quản lý kết nối, quan sát và kiểm thử mạng bất thường trên **Java 21**, **JDK HttpClient**, **Spring Framework 6.1 / Spring Boot 3.3**, **RestClient/WebClient**, Apache HttpClient 5 và Spring Cloud OpenFeign.

## 1. Retry không phải mặc định của mọi lỗi

Một request có thể thất bại theo các cách rất khác nhau:

| Kết quả lần gọi đầu | Ví dụ | Retry có phù hợp không? | Điều kiện cần xem xét |
|---|---|---|---|
| HTTP `429 Too Many Requests` | Bị rate limit | Có thể | Hợp đồng API, `Retry-After`, quota và deadline |
| HTTP `503 Service Unavailable` | Upstream quá tải/bảo trì | Có thể | Backoff, `Retry-After`, có còn ngân sách? |
| HTTP `502 Bad Gateway`/`504 Gateway Timeout` | Gateway báo upstream lỗi | Có thể với GET | Nguyên nhân tạm thời và phương thức/idempotency |
| HTTP `408 Request Timeout` | Server gửi status 408 | Có thể | Phải xét request đã được xử lý chưa và contract |
| HTTP `400`/`415`/`422` | Request/schema/media type không hợp lệ | Thường **không** | Sửa request/contract thay vì thử y nguyên |
| HTTP `401` | Token sai/hết hạn | Không retry mù | Có thể làm mới token có kiểm soát một lần theo chính sách |
| HTTP `403` | Không có quyền | Thường không | Sửa quyền/scope/audience |
| HTTP `404` | Không tìm thấy tài nguyên | Thường không | Trừ trường hợp contract có eventual consistency rõ |
| DNS/TLS/certificate error | Sai DNS/truststore/hostname | Thường không retry liên tục | Phân biệt lỗi cấu hình lâu dài với sự cố thoáng qua |
| Connect timeout/reset trước khi gửi | Lỗi transport | Có thể với GET | Phân loại đúng pha và network cause |
| Response timeout sau `POST` | Không nhận response | **Không tự retry** | Server có thể đã thực hiện tác dụng phụ |
| JSON parse/schema error | HTTP `200` nhưng dữ liệu hỏng | Thường không | Cần sửa dữ liệu/decoder/contract |

**Không nên viết `catch (Exception e) { retry(); }`.** Câu hỏi đầu tiên phải là **“lỗi này có khả năng tự hết trong thời gian ngắn không và việc thực thi lại có an toàn không?”**

Đặc biệt, **HTTP `504` là status mà gateway gửi**, còn local connect/response timeout là exception của client, có thể **không có HTTP status**. Chính sách phân loại và metric cần giữ khác biệt này.

## 2. Ba lớp giới hạn cần kết hợp

Retry an toàn không chỉ có một biến số `retryCount`.

1. **Điều kiện được retry (eligibility):** HTTP method, operation, status/exception, idempotency key, bảo mật và hợp đồng upstream.
2. **Kế hoạch thời gian (scheduling):** base delay, exponential growth, backoff cap, jitter, `Retry-After`.
3. **Ngân sách (budget):** max attempts, max elapsed time/business deadline, tổng request được phép retry, connection pool và concurrency.

```mermaid
flowchart TD
    A["Gửi attempt hiện tại"] --> B{"Thành công theo contract?"}
    B -->|"Có"| C["Trả kết quả, validate body"]
    B -->|"Không"| D{"Lỗi có thể retry và operation an toàn?"}
    D -->|"Không"| E["Trả lỗi đã phân loại"]
    D -->|"Có"| F{"Đã hết maxAttempts / deadline / retry budget?"}
    F -->|"Có"| E
    F -->|"Chưa"| G["Xác định Retry-After nếu có"]
    G --> H["Tính capped exponential backoff + jitter"]
    H --> I{"Đủ thời gian chờ và chạy attempt mới?"}
    I -->|"Không"| E
    I -->|"Có"| J["Chờ không block event loop"]
    J --> A
```

Điểm quan trọng là **mỗi vòng lặp phải có điều kiện dừng**. Một request không được phép đợi vô hạn chỉ vì backoff đang tăng.

## 3. Exponential backoff hoạt động như thế nào?

Một backoff tuyến tính có thể chờ 200 ms, 400 ms, 600 ms. Một backoff cố định có thể chờ 200 ms ở mọi lần. **Exponential backoff** thường tăng theo cấp số nhân:

\[
d_k = \min\left(d_{\max},\ d_0 \times 2^{k-1}\right)
\]

Trong đó:

- \(k = 1,2,\ldots,R\) là **lần retry thứ k**, không tính attempt ban đầu.
- \(d_0\) là độ trễ cơ sở trước retry đầu tiên.
- \(d_{\max}\) là độ trễ tối đa (*backoff cap*).
- \(R\) là số lần retry **bổ sung**, bằng `maxAttempts - 1`.

Ví dụ chọn `baseDelay = 200 ms`, `maxBackoff = 2.000 ms`:

| Lần retry k | Delay không jitter | Cách tính |
|---|---:|---|
| 1 | 200 ms | min(2000, 200 × 1) |
| 2 | 400 ms | min(2000, 200 × 2) |
| 3 | 800 ms | min(2000, 200 × 4) |
| 4 | 1.600 ms | min(2000, 200 × 8) |
| 5 | 2.000 ms | min(2000, 200 × 16) |
| 6 | 2.000 ms | Đã chạm cap |

**Backoff cap khác max attempts.** Cap chỉ ngăn delay tiếp tục tăng; nếu không có max attempts/deadline, client vẫn có thể thử lại mãi với độ trễ 2 giây.

### Ví dụ ba attempts

Với `maxAttempts = 3`:

```text
T = 0 ms    Attempt #1
                └─ lỗi tạm thời
T = 200 ms  Attempt #2 (sau retry delay #1)
                └─ lỗi tạm thời
T = 600 ms  Attempt #3 (sau retry delay #2 = 400 ms)
                └─ nếu vẫn lỗi → DỪNG
```

Sơ đồ bỏ qua thời gian thực hiện từng HTTP attempt để minh họa delay. Trong thực tế, tổng thời gian gồm cả queueing, connect, gửi/nhận, decode, delay và scheduling overhead.

Công thức tổng delay chưa jitter với \(R\) lần retry, **trước khi chạm cap**:

\[
D_R = d_0(2^R-1)
\]

Nếu `base=200 ms` và `R=2`, tổng delay là 600 ms. Đây **không phải tổng thời gian nghiệp vụ**, vì chưa tính request duration.

## 4. Vì sao cần jitter?

Giả sử 1.000 instance gọi cùng một API đúng lúc upstream bị sự cố. Tất cả nhận `503` gần như đồng thời.

Nếu mỗi instance chờ **chính xác 200 ms**, tất cả lại gửi request lúc khoảng `T+200ms`. Khi tiếp tục lỗi, tất cả lại thử ở `T+600ms`, rồi `T+1.400ms`. Tải sẽ xuất hiện theo **những đỉnh đồng bộ**.

```text
Không jitter:           Có jitter:
T+200  ████████████     T+  8  ██
                         T+ 35  █
                         T+ 70  ███
                         T+114  ██
                         T+183  ████
T+600  ████████████     Những lần retry sau tiếp tục trải đều
```

**Jitter** chọn một độ trễ ngẫu nhiên để các instance **không cùng thức dậy**. Nó giúp giảm khả năng *thundering herd* và giảm mức cạnh tranh tại downstream.

Jitter **không làm tăng throughput của server** và không thay thế rate limit hay bulkhead. Nếu tất cả client đều gửi quá nhiều request, phải giảm số request/giới hạn retry; phân tán thời điểm chỉ là một cơ chế hỗ trợ.

## 5. Ba biến thể jitter thường gặp

Đặt \(d_k\) là capped exponential delay trước retry thứ k.

### 5.1. Full jitter

Chọn ngẫu nhiên đều:

\[
D_k \sim U(0,d_k)
\]

Ví dụ \(d_k=800\text{ ms}\), delay có thể ở bất kỳ giá trị nào trong khoảng 0–800 ms.

| Thuộc tính | Đặc điểm |
|---|---|
| Biên độ | [0, d_k] |
| Kỳ vọng lý thuyết | \(d_k/2\) |
| Ưu điểm | Trải rộng retry times, giảm đồng bộ |
| Lưu ý | Có thể chọn delay gần 0; max attempts/deadline/quota vẫn bắt buộc |

Full jitter được dùng rộng rãi nhờ đơn giản, phù hợp workload phân tán. Nếu upstream yêu cầu thời gian chờ tối thiểu như `Retry-After`, **không được để full jitter làm client thử lại trước thời điểm server chỉ định**.

### 5.2. Equal jitter

Chọn:

\[
D_k = \frac{d_k}{2} + U\left(0,\frac{d_k}{2}\right)
\]

Ví dụ \(d_k=800\text{ ms}\), delay từ 400–800 ms, kỳ vọng 600 ms.

| Thuộc tính | Đặc điểm |
|---|---|
| Biên độ | [d_k/2, d_k] |
| Kỳ vọng lý thuyết | \(3d_k/4\) |
| Ưu điểm | Tránh delay quá gần 0 |
| Đổi lại | Retry tập trung trong nửa sau của cửa sổ |

Equal jitter phù hợp khi policy muốn có **một lượng đợi tối thiểu theo lịch backoff** nhưng vẫn tránh các instance đồng bộ hoàn toàn.

### 5.3. Decorrelated jitter

Một biến thể thường dùng duy trì **delay thực tế trước đó**:

\[
D_k = \min(d_{\max}, U(d_0, 3D_{k-1}))
\]

với trạng thái khởi đầu thích hợp như \(D_0 = d_0\). Đây không phải cùng công thức exponential backoff xác định trước; nó tạo chuỗi delay ngẫu nhiên phụ thuộc lần trước, dao động theo thời gian.

Ưu điểm: phân tán thời điểm retry và có thể nhanh trong một số điều kiện. Lưu ý: cần lưu trạng thái **riêng cho từng chuỗi retry**, không đặt `previousDelay` làm field mutable chung giữa mọi request.

### Bảng so sánh khi cap chưa chạm

| Loại | Khoảng delay khi d_k = 800 ms | Đặc điểm |
|---|---|---|
| Không jitter | Đúng 800 ms | Dễ tạo retry herd |
| Full jitter | 0–800 ms | Trải rộng nhất trong cửa sổ |
| Equal jitter | 400–800 ms | Giữ sàn delay |
| Decorrelated jitter | Phụ thuộc delay trước đó và base/cap | Có trạng thái theo chuỗi |

Không có một biến thể tối ưu trong mọi trường hợp; quan trọng là chọn **có chủ đích, thống nhất theo service** và đo hiệu quả dưới tải. Với phần lớn ví dụ học, **capped exponential backoff + full jitter + max attempts + deadline** là một điểm bắt đầu dễ hiểu.

## 6. Max attempts và max retries: lỗi off-by-one nguy hiểm

Hai tên cấu hình hay bị dùng lẫn:

- **`maxAttempts = 3`:** tổng cộng **tối đa 3 lời gọi HTTP** = 1 lần đầu + 2 retries.
- **`maxRetries = 3`:** tối đa **3 lần thử lại** sau lần đầu = tối đa 4 lời gọi HTTP.

| Cấu hình | Attempt #1 | Retry #1 | Retry #2 | Retry #3 | Tổng tối đa |
|---|---|---|---|---|---:|
| maxAttempts=1 | Có | Không | Không | Không | 1 |
| maxAttempts=3 | Có | Có | Có | Không | 3 |
| maxRetries=2 | Có | Có | Có | Không | 3 |
| maxRetries=3 | Có | Có | Có | Có | 4 |

**Không sao chép số `3` giữa các thư viện mà không đọc semantics.** Trong Reactor `Retry.backoff(maxAttempts, minBackoff)`, tham số có ý nghĩa **số retries được phép**, trong khi các cấu hình resilience khác có thể đếm **tổng attempts**. Ở cấp nghiệp vụ nên định nghĩa thống nhất: `maxAttempts` bao gồm attempt đầu tiên, và khi map sang thư viện phải chuyển đổi chính xác.

### Điều kiện dừng sau lỗi

Trước khi lên lịch retry mới, kiểm tra:

1. Attempt hiện tại đã đến `maxAttempts` chưa?
2. Lỗi có nằm trong classifier cho phép retry không?
3. Operation có safe/idempotent theo contract không?
4. Header `Retry-After` nếu có yêu cầu đợi bao lâu?
5. Deadline còn đủ cho delay và một lần thử mới không?
6. Retry budget của service/tenant còn quota không?
7. Caller có hủy request hoặc circuit breaker đã mở không?

Nếu **bất kỳ điều kiện bắt buộc nào không thỏa**, trả lỗi thích hợp thay vì trì hoãn rồi tiếp tục.

## 7. Đừng nhầm tính safe với tính idempotent

Theo ngữ nghĩa HTTP:

- **Safe methods** (điển hình GET/HEAD) được dùng để đọc, không yêu cầu thay đổi trạng thái nghiệp vụ ở server. Server vẫn có thể ghi log/metrics.
- **Idempotent methods** (GET/HEAD/PUT/DELETE theo semantics chuẩn) có ý nghĩa: gửi lại **cùng một yêu cầu** sẽ có intended effect như gửi một lần, dù response/status có thể khác.
- **POST** thường không mặc nhiên idempotent; một lệnh `POST /payments` có thể tạo giao dịch mới nếu gửi lại.

Những tính chất này còn phải được **API contract thực tế** bảo đảm. Một endpoint GET có side effect sai thiết kế không tự trở nên an toàn chỉ vì tên method là GET.

| Operation | Chính sách retry khởi đầu |
|---|---|
| `GET /v1/stock?sku=...` | Có thể retry lỗi thoáng qua, có deadline |
| `HEAD /health` | Có thể retry, nhưng health check thường nên fail nhanh |
| `PUT /resource/{id}` | Cân nhắc retry nếu body là trạng thái mong muốn và contract idempotent |
| `DELETE /resource/{id}` | Cân nhắc contract khi lần đầu đã xóa, lần sau trả 404 |
| `PATCH /resource/{id}` | Không mặc định; phụ thuộc patch semantics và concurrency precondition |
| `POST /v1/payments` | Chỉ retry khi có idempotency guarantee/đối soát đáng tin |

Với `POST /payments`, response timeout không cho biết server đã thu tiền hay chưa. Retry với khóa mới có thể tạo giao dịch thứ hai. Nếu đối tác hỗ trợ `Idempotency-Key`, khóa đó phải **giữ nguyên cho một ý định thanh toán qua mọi attempts**, và retention/scope/result replay phải theo tài liệu API đối tác.

### Retry không làm một yêu cầu sai trở nên đúng

Trước khi retry, không tự đổi `URI`, request body, auth audience, tenant hoặc idempotency key. Nếu lần đầu gửi sai `Content-Type` hoặc body JSON, retry với payload khác là **một request mới**, cần được xử lý như thay đổi nghiệp vụ/hợp đồng, không phải “thử lại giống nhau”.

## 8. Retry-After: tôn trọng tín hiệu từ server

HTTP có header `Retry-After` mà server/gateway có thể gửi, đặc biệt trong phản hồi `429` và `503`. Header thường ở một trong hai dạng:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

Hoặc:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 11 Dec 2026 03:30:00 GMT
```

Ý nghĩa:

- **Delta-seconds:** số giây không âm cần chờ.
- **HTTP-date:** thời điểm GMT/RFC HTTP-date mà client không nên thử lại trước đó.
- Header có thể không có, sai cú pháp, quá dài hoặc không phù hợp deadline.

**Không diễn giải `Retry-After: 5` là 5 mili giây.** Và không biến một HTTP-date thành timestamp ở timezone cục bộ nếu chưa parse đúng chuẩn.

### Kết hợp Retry-After với backoff jitter

Giả sử:

- Full jitter tính ra 350 ms.
- Server gửi `Retry-After: 3` (3.000 ms).
- Deadline còn 2.000 ms.

Cách làm sai: ngủ 350 ms rồi retry, vi phạm tín hiệu hạn chế tải từ server.

Cách làm đúng: nhận thấy **không thể đáp ứng Retry-After trong deadline**, nên **không retry** (trả lỗi có thể phân loại là rate limited/service unavailable và cho tầng trên quyết định).

Khi deadline đủ, một chính sách bảo thủ là:

\[
d_{\text{effective}}=\max(d_{\text{jitter}},d_{\text{Retry-After}})
\]

Nhưng cần xác định thêm cap:

- Backoff cap giới hạn delay **tự chọn của client**.
- Không tự **cắt ngắn `Retry-After`** để thấp hơn chỉ dẫn của server.
- Nếu `Retry-After` vượt giới hạn chờ tối đa mà ứng dụng chấp nhận, **dừng retry**, đừng ngủ một phần rồi thử sớm hơn.
- Có thể chọn một lượng jitter **phụ trội sau thời điểm Retry-After** để tránh hàng nghìn client cùng thức dậy đúng thời điểm đó, nhưng phải tính trong deadline.

Nếu server không gửi `Retry-After`, dùng jitter/backoff nội bộ. Nếu header sai cú pháp, ghi nhận có kiểm soát và áp dụng fallback theo policy, không parse gây crash hoặc chờ vô hạn.

### Mẫu parser Java 21 cho Retry-After

Đoạn code sau hỗ trợ cả delta-seconds và HTTP-date, trả về delay không âm. Chính sách production nên giới hạn giá trị quá lớn trước khi chuyển thành nanoseconds hoặc lên lịch.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        String value = raw.trim();

        try {
            long seconds = Long.parseLong(value);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Có thể là HTTP-date, tiếp tục parse.
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration remaining = Duration.between(now, retryAt);
            return Optional.of(
                    remaining.isNegative() ? Duration.ZERO : remaining);
        } catch (DateTimeParseException | ArithmeticException ex) {
            return Optional.empty();
        }
    }
}
```

`now` được truyền vào giúp test deterministic bằng một clock cố định. Đối với HTTP-date, lệch đồng hồ giữa client/server có thể ảnh hưởng delay; cần theo dõi clock synchronization và không hứa độ chính xác tuyệt đối khi đồng hồ lệch.

**Lưu ý:** ở API HTTP chuẩn, có những biến thể ngày cũ hơn RFC-1123; parser ví dụ chỉ hỗ trợ định dạng phổ biến mà Java `RFC_1123_DATE_TIME` xử lý. Nếu cần tuân thủ đầy đủ HTTP-date theo mọi biến thể được cho phép, dùng parser phù hợp RFC và test thêm các dạng ngày/invalid inputs.

## 9. Retry budget và business deadline

Số attempts tối đa bảo vệ **một HTTP call**, nhưng nếu có hàng chục nghìn người dùng cùng retry, tổng tải vẫn rất lớn. Cần thêm:

- **Deadline của operation:** giới hạn thời gian toàn nghiệp vụ.
- **Retry budget tổng:** giới hạn tỷ lệ/số retry trong một khoảng thời gian cho service/downstream.
- **Concurrency limit hoặc bulkhead:** bảo vệ connection pool và upstream.
- **Rate limit/quota:** giới hạn số request tổng.
- **Circuit breaker:** ngừng thử khi downstream liên tục lỗi theo policy.

### Ví dụ tính thời gian

Một luồng đặt hàng có deadline 1.500 ms:

| Thành phần | Thời gian minh họa |
|---|---:|
| GET Inventory lần đầu | 450 ms |
| Backoff jitter lần 1 | 180 ms |
| GET Inventory lần hai | 500 ms |
| Parse + validate DTO | 80 ms |
| Tổng đã dùng | 1.210 ms |
| Còn cho phần việc khác | **290 ms** |

Nếu một lần retry tiếp theo cần chờ 400 ms, **không nên lên lịch** vì đã vượt deadline trước khi bắt đầu attempt.

Không reset deadline về 1.500 ms ở mỗi attempt. Dùng **đồng hồ đơn điệu** như `System.nanoTime()` để đo elapsed/remaining time, tránh thay đổi wall clock ảnh hưởng deadline. Khi nhận `Retry-After` dạng HTTP-date, dùng wall clock để parse thời điểm, rồi chuyển thành delay tương đối và kiểm tra bằng monotonic deadline.

### Retry budget theo hệ thống

Giả sử upstream nhận 1.000 request/giây. Policy retry tối đa 3 attempts có thể đẩy thêm tới 2.000 retries/giây trong tình huống lỗi rộng khắp: tổng request có thể lên **3.000/giây**, gấp 3 tải ban đầu.

Một retry budget ví dụ chỉ cho phép **tối đa một tỷ lệ nhỏ retries so với lưu lượng ban đầu** trong cửa sổ trượt hoặc token bucket. Khi hết budget, fail fast có kiểm soát thay vì tiếp tục tăng tải. Tỷ lệ thực phải chọn theo capacity và thỏa thuận của đối tác.

**Retry budget của hệ thống khác `maxAttempts` của một request.** Cần cả hai.

## 10. Jitter phải được lấy mẫu theo từng chuỗi retry và từng attempt

Không nên gọi một PRNG quá yếu hoặc dùng **một delay ngẫu nhiên được tính một lần rồi tái sử dụng cho mọi request**. Mục tiêu là các client/attempt không đồng bộ.

Ví dụ Java 21 tính capped exponential delay và full jitter:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BackoffPolicy {
    private final long baseMillis;
    private final long capMillis;

    public BackoffPolicy(long baseMillis, long capMillis) {
        if (baseMillis <= 0 || capMillis < baseMillis) {
            throw new IllegalArgumentException("Invalid backoff bounds");
        }
        this.baseMillis = baseMillis;
        this.capMillis = capMillis;
    }

    // retryNumber=1 là retry đầu tiên, KHÔNG phải attempt #1.
    public Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException(
                    "retryNumber must be >= 1");
        }

        long nominal = baseMillis;

        // Nhân đôi an toàn tới khi đạt cap, tránh tràn số.
        for (int i = 1; i < retryNumber && nominal < capMillis; i++) {
            nominal = nominal > capMillis / 2
                    ? capMillis
                    : Math.min(capMillis, nominal * 2);
        }

        // Khoảng [0, nominal], với capMillis phải được cấu hình
        // thấp hơn Long.MAX_VALUE để nominal+1 không tràn.
        long sampled = ThreadLocalRandom.current()
                .nextLong(nominal + 1);

        return Duration.ofMillis(sampled);
    }
}
```

Ví dụ:

```java
BackoffPolicy backoff = new BackoffPolicy(200, 2_000);

Duration retry1 = backoff.fullJitter(1); // 0..200 ms
Duration retry2 = backoff.fullJitter(2); // 0..400 ms
Duration retry3 = backoff.fullJitter(3); // 0..800 ms
```

Giới hạn `capMillis < Long.MAX_VALUE` nên được **validate ngay trong constructor** nếu dùng code trong production. Đoạn minh họa chủ yếu thể hiện **không nhân `2^n` trực tiếp** khi n lớn và phân biệt retry number với attempt number.

**Lưu ý security:** jitter dùng PRNG thông thường là đủ cho việc trải tải; **không sử dụng giá trị jitter làm token, khóa bảo mật hoặc idempotency key**. Các giá trị bảo mật cần nguồn ngẫu nhiên/thiết kế phù hợp riêng.

### Vì sao không dùng Math.pow không kiểm soát?

Một cách viết dễ lỗi:

```java
// Tránh nếu retryCount không có giới hạn và thiếu kiểm tra overflow:
long delay = (long) (baseMillis * Math.pow(2, retryCount));
```

Số mũ lớn làm tràn hoặc mất độ chính xác. Với retry count nhỏ có thể không thấy lỗi, nhưng thư viện cấu hình động nên dùng **saturating multiplication** hoặc phép tính có cap trước khi nhân.

## 11. Ví dụ Java 21 JDK HttpClient: giới hạn attempts và deadline

Đoạn code sau minh họa một client đồng bộ chỉ retry **GET tồn kho** khi HTTP status là `429`, `502`, `503` hoặc `504`. Nó dùng:

- 3 attempts tối đa (2 retries).
- Full jitter với base 200 ms và cap 2.000 ms.
- Operation deadline 3 giây theo `System.nanoTime()`.
- Request-level timeout được giới hạn bởi thời gian còn lại.
- `Retry-After` (nếu có) được xem là ngưỡng chờ tối thiểu; nếu không đủ deadline thì dừng.
- Không retry mọi `IOException` một cách mù quáng.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class RetryingInventoryClient {
    private static final int MAX_ATTEMPTS = 3;
    private static final long BASE_DELAY_MS = 200;
    private static final long MAX_BACKOFF_MS = 2_000;
    private static final long SAFETY_MARGIN_NS =
            TimeUnit.MILLISECONDS.toNanos(10);

    private final HttpClient http;

    public RetryingInventoryClient(HttpClient http) {
        this.http = http;
    }

    public String getStock() throws IOException, InterruptedException {
        long deadline = System.nanoTime()
                + Duration.ofSeconds(3).toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= SAFETY_MARGIN_NS) {
                throw new IOException("Inventory deadline exhausted");
            }

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "https://inventory.example.com/v1/stock?sku=A1"))
                    .timeout(Duration.ofNanos(Math.min(
                            remaining,
                            Duration.ofMillis(900).toNanos())))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = http.send(
                        request, HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                if (status >= 200 && status < 300) {
                    // Production: validate Content-Type, body size và DTO.
                    return response.body();
                }

                if (!isRetryableStatus(status)
                        || attempt == MAX_ATTEMPTS) {
                    throw new IOException(
                            "Inventory HTTP status " + status);
                }

                Optional<Duration> serverDelay =
                        response.headers().firstValue("Retry-After")
                                .flatMap(raw -> RetryAfterParser.parse(
                                        raw, Instant.now()));

                waitBeforeRetry(attempt, serverDelay, deadline);
            } catch (HttpTimeoutException ex) {
                if (attempt == MAX_ATTEMPTS) {
                    throw ex;
                }
                waitBeforeRetry(attempt, Optional.empty(), deadline);
            }
        }

        throw new IOException("Inventory attempts exhausted");
    }

    private static boolean isRetryableStatus(int status) {
        return status == 429 || status == 502
                || status == 503 || status == 504;
    }

    private static void waitBeforeRetry(
            int attempt,
            Optional<Duration> serverDelay,
            long deadline) throws IOException, InterruptedException {

        long nominal = BASE_DELAY_MS;
        for (int k = 1; k < attempt; k++) {
            nominal = Math.min(MAX_BACKOFF_MS, nominal * 2);
        }

        long jitterMillis = ThreadLocalRandom.current()
                .nextLong(nominal + 1);

        long waitNanos = Duration.ofMillis(jitterMillis).toNanos();

        if (serverDelay.isPresent()) {
            long suggested;
            try {
                suggested = serverDelay.get().toNanos();
            } catch (ArithmeticException ex) {
                throw new IOException("Retry-After too large", ex);
            }
            waitNanos = Math.max(waitNanos, suggested);
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= waitNanos + SAFETY_MARGIN_NS) {
            throw new IOException(
                    "Not enough deadline for next retry");
        }

        TimeUnit.NANOSECONDS.sleep(waitNanos);
    }
}
```

Đoạn code còn cần lớp `RetryAfterParser` đã định nghĩa ở phần 8. Đây là **ví dụ cấu trúc retry**, chưa phải thư viện resilience production hoàn chỉnh:

- Nó dùng URI cố định; nếu nhận SKU động, phải dựng URI bằng URI builder/encode đúng component, không nối chuỗi raw tùy ý.
- Chỉ retry các status cụ thể và `HttpTimeoutException` của **GET**. Các IOException khác được ném lên để tầng trên phân loại; không gom DNS/TLS/certificate failure vào retries.
- Khi `InterruptedException` phát sinh, caller ở ranh giới xử lý task phải **restore interrupt flag** và ngừng thao tác; không tiếp tục retry.
- Nếu `Retry-After` hợp lệ nhưng quá lớn, ví dụ **dừng** thay vì thử sớm hơn.
- Response body qua `BodyHandlers.ofString()` được gom vào memory; production cần giới hạn payload và kiểm tra schema.
- `IOException("HTTP status ...")` chỉ minh họa đơn giản; production nên dùng **exception type giữ status/header/cause**, tránh làm mất HTTP metadata.
- Business deadline được kiểm tra trước attempt và trước delay, nhưng scheduling/transport/callback không bảo đảm độ chính xác tuyệt đối tới nanosecond.
- Không có global retry budget/circuit breaker; chúng phải được bổ sung ở tầng policy.

### Bắt InterruptedException đúng ở caller

```java
try {
    String json = retryingInventoryClient.getStock();
    // Validate JSON và chuyển DTO tại ranh giới gateway.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Inventory call interrupted; no further retry", ex);
} catch (IOException ex) {
    throw new IllegalStateException(
            "Inventory request failed after policy checks", ex);
}
```

Không swallow interruption rồi ngủ/retry tiếp. Java 21 virtual threads có thể làm mô hình blocking I/O phù hợp hơn cho một số workload, nhưng **không loại bỏ connection pool limits, retry quota và deadline**.

## 12. Spring WebClient: Retry.backoff và vị trí timeout

Trong ứng dụng Spring Framework 6.1/Spring Boot 3.3 dùng Reactor, một `Mono` của WebClient thường là cold publisher: khi subscribe và retry resubscribe, HTTP exchange có thể được thực hiện thêm lần nữa.

Ví dụ **chỉ cho GET**:

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class InventoryReactiveGateway {
    private final WebClient client;

    public InventoryReactiveGateway(WebClient client) {
        this.client = client;
    }

    public Mono<Stock> getStock(String sku) {
        Retry retry = Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isRetryable)
                .onRetryExhaustedThrow(
                        (spec, signal) -> signal.failure());

        return client.get()
                .uri("/v1/stock?sku={sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                            "Inventory response body missing")))
                .retryWhen(retry)
                .timeout(Duration.ofSeconds(3));
    }

    private boolean isRetryable(Throwable error) {
        if (error instanceof WebClientResponseException ex) {
            int code = ex.getStatusCode().value();
            return code == 429 || code == 502
                    || code == 503 || code == 504;
        }
        return false;
    }

    public record Stock(String sku, Integer available) {}
}
```

**Phân tích chính xác:**

- `Retry.backoff(2, ...)` nghĩa là **tối đa 2 retries sau attempt đầu**, tức tối đa 3 HTTP attempts.
- `maxBackoff(2s)` đặt cap cho khoảng chờ do Reactor backoff policy tính.
- `jitter(0.5)` là mức randomization **theo semantics Reactor RetryBackoffSpec**, **không đồng nghĩa công thức full jitter U(0,d)**. Muốn full jitter chính xác, cần custom `Retry` scheduler hoặc thư viện có tùy chọn tương ứng.
- `filter(...)` chỉ retry các HTTP status cụ thể; không retry lỗi JSON/schema hoặc cancellation do người dùng.
- `timeout(3s)` đặt **ngoài** `retryWhen`, nên giới hạn cả chuỗi retry/backoff từ vị trí operator này.
- `switchIfEmpty` chuyển response không có body thành lỗi, nhưng `isRetryable` không cho retry lỗi contract này.

**Ví dụ chưa xử lý `Retry-After`.** `Retry.backoff(...)` không mặc định đọc header `Retry-After` từ `WebClientResponseException` rồi tự áp chính sách ngưỡng chờ theo HTTP. Nếu downstream trả 429 kèm thời điểm phải đợi, cần **custom retry companion/delay policy** hoặc tầng admission/rate limit phù hợp trước khi retry. Nếu không xử lý được mà header yêu cầu chờ dài, chọn dừng retry an toàn thay vì cố gửi sớm.

### Timeout đặt trước hay sau retry?

```java
// Timeout riêng cho mỗi attempt (có thể được retry nếu classifier cho phép).
Mono<Stock> perAttempt = fetchStock()
        .timeout(Duration.ofMillis(700))
        .retryWhen(retrySpec);

// Deadline của toàn chuỗi gồm retries và backoff.
Mono<Stock> wholeOperation = fetchStock()
        .retryWhen(retrySpec)
        .timeout(Duration.ofSeconds(3));
```

`fetchStock()` và `retrySpec` là các thành phần minh họa được tạo ở nơi khác. Trong production có thể dùng cả hai:

```java
Mono<Stock> bounded = fetchStock()
        .timeout(Duration.ofMillis(700))  // per attempt
        .retryWhen(retrySpec)
        .timeout(Duration.ofSeconds(3)); // whole operation
```

Khi đặt nhiều timeout, phải phân loại rõ lỗi nào đến từ attempt và lỗi nào từ deadline tổng. **Không để retry operator bao ngoài deadline tổng**, vì như vậy một deadline hết hạn có thể lại trở thành lý do bắt đầu một chuỗi thử mới.

### Không block event loop khi backoff

Trong WebClient/Reactor, **không gọi `Thread.sleep()` trong `map`, `filter` hoặc `doOnError`** để chờ backoff. `Retry.backoff(...)` sử dụng scheduling reactive phù hợp; một custom retry policy nên dùng scheduler/operator non-blocking như `Mono.delay(...)`, tránh chiếm Reactor Netty event loop.

## 13. Spring RestClient/RestTemplate: retry ở adapter/policy layer

`RestClient` và `RestTemplate` là HTTP client đồng bộ của Spring; chúng không tự quyết định operation nào được retry an toàn. Với ứng dụng Spring Boot 3.3, có thể dùng Resilience4j hoặc policy wrapper riêng quanh gateway.

Một thiết kế phân lớp:

```text
OrderService
    |
    v
InventoryGateway (contract, validation, retry eligibility)
    |
    v
Retry policy + deadline + bulkhead
    |
    v
RestClient / RestTemplate / HttpComponents request factory
    |
    v
Apache HttpClient 5 connection pool + connect/response timeouts
    |
    v
Inventory API
```

Ví dụ dùng một abstraction policy có contract rõ:

```java
public interface RetryPolicy {
    <T> T execute(
            String operation,
            java.util.concurrent.Callable<T> action)
            throws Exception;
}

public final class InventoryGateway {
    private final org.springframework.web.client.RestClient client;
    private final RetryPolicy retryPolicy;

    public InventoryGateway(
            org.springframework.web.client.RestClient client,
            RetryPolicy retryPolicy) {
        this.client = client;
        this.retryPolicy = retryPolicy;
    }

    public Stock getStock(String sku) throws Exception {
        return retryPolicy.execute("inventory-get-stock", () -> {
            Stock result = client.get()
                    .uri("/v1/stock?sku={sku}", sku)
                    .retrieve()
                    .body(Stock.class);

            if (result == null || result.available() == null
                    || result.available() < 0) {
                throw new IllegalStateException(
                        "Invalid stock contract");
            }
            return result;
        });
    }

    public record Stock(String sku, Integer available) {}
}
```

`RetryPolicy` trong ví dụ **chưa có implementation**, để làm rõ rằng policy phải được thiết kế/cấu hình riêng: maxAttempts, jitter, exception classifier, `Retry-After`, deadline, concurrency và metric. Không dùng interface này như một lời hứa “Spring đã tự retry”.

Nếu dùng **Resilience4j Retry**, cần map cấu hình theo đúng semantics version thực tế. Chẳng hạn nhiều cấu hình Resilience4j dùng `maxAttempts` **bao gồm attempt đầu**, và `waitDuration`/`IntervalFunction` định nghĩa delay. Muốn exponential random backoff có thể dùng interval function thích hợp với dependency/version, nhưng phải kiểm tra:

- Library version có hỗ trợ đúng biến thể jitter cần không?
- Exception predicate có phân biệt status `429`, `503` với `400`/TLS error không?
- `Retry-After` có được đọc từ HTTP response/exception rồi thành delay phù hợp không?
- Tổng deadline/circuit breaker/bulkhead được áp dụng theo thứ tự nào?
- Có tầng retry khác như Feign Retryer/transport retry đang hoạt động không?

**Không tạo policy mới trong mỗi request** nếu nó chứa metrics/budget; quản lý singleton theo downstream/operation, nhưng trạng thái delay/counter của một request phải độc lập theo execution.

## 14. Apache HttpClient 5 và JDK HttpClient không tự biết business idempotency

Ở tầng transport, một thư viện có thể tự thực hiện một số retry hoặc follow-up dưới những điều kiện nhất định. Ví dụ Apache HttpClient 5 hỗ trợ chính sách retry theo execution chain; OkHttp cũng có cơ chế retry/follow-up nội bộ trong những trường hợp nhất định. JDK HttpClient có những chính sách redirect và xử lý mạng riêng.

**Không nên chồng policy mà không kiểm tra default của transport.** Nếu adapter retry 3 attempts và transport tự thử lại 2 lần bên trong, số exchange thực có thể cao hơn số attempts ở metric của adapter.

Với Apache HC5 classic, cần xem:

- Execution chain có retry strategy nào đang được bật?
- Có retry theo status hoặc I/O exception không?
- Request body có repeatable không?
- Retry có thể phát sinh lại sau khi đã gửi body chưa?
- HTTP method và server-side idempotency có được bảo vệ ở tầng nghiệp vụ không?

Bởi vậy, metric **application attempts** và metric **wire-level HTTP exchanges** có thể khác nhau. Trong kiểm thử production-like, nên đếm request mock server thực nhận và so với chính sách đã định.

### Spring Cloud OpenFeign

Spring Cloud OpenFeign 4.x có `Retryer` và cấu hình per client. Trong nhiều phiên bản Spring Cloud OpenFeign, mặc định Spring khai `Retryer.NEVER_RETRY`, khác với mặc định của Feign core. Không suy luận rằng OpenFeign tự thực hiện backoff chỉ vì interface có `@FeignClient`.

Nếu cần retry trên OpenFeign, đặt policy ở một tầng được kiểm soát. Có thể cấu hình `Retryer` riêng cho một client, nhưng đừng đồng thời bật retry ở gateway/Resilience4j và HTTP transport mà không có tổng budget.

### Retry ảnh hưởng connection pool

Mỗi retry có thể:

- Xin lại connection từ pool.
- Mở TCP/TLS connection mới nếu không reuse được.
- Giữ connection đang leased trong một khoảng thời gian.
- Làm tăng số request chờ pool nếu nhiều client retry đồng thời.

Backoff nên **diễn ra ngoài thời gian giữ connection** nếu transport đã trả response/đóng resource. Không giữ `CloseableHttpResponse` hoặc HTTP body stream mở trong lúc `Thread.sleep(backoff)`; như vậy request khác không được cấp connection dù upstream đang idle.

## 15. Những giới hạn toán học: thời gian và tải có thể tăng rất nhanh

### 15.1. Tổng số attempts của nhiều tầng retry

Nếu cả gateway, service và HTTP client đều retry:

```text
Gateway:         3 attempts
OrderService:    3 attempts cho mỗi lần Gateway gọi
HTTP client:     3 attempts cho mỗi lần service gọi
-----------------------------------------------
Tối đa có thể:  3 × 3 × 3 = 27 wire-level attempts
```

Một thao tác của người dùng có thể biến thành 27 request tới downstream. Đây là **retry amplification**. Chọn một tầng sở hữu retry policy chính; các tầng còn lại không tự thêm retry trừ khi hiểu rõ giới hạn chung.

### 15.2. Exponential backoff không thay cho timeout mỗi attempt

Giả sử `maxAttempts = 3`, `responseTimeout = 2s`, backoff 200 ms rồi 400 ms. Tổng tệ nhất có thể đạt:

\[
3 \times 2\text{ s} + 0{,}2\text{ s} + 0{,}4\text{ s}
= 6{,}6\text{ s}
\]

Chưa tính queue acquisition, connect, JSON parsing, backoff scheduler overhead. Nếu SLA của endpoint là 3 giây, policy trên **không phù hợp**.

Với full jitter, thời gian chờ trung bình có thể nhỏ hơn, nhưng **không được dùng kỳ vọng trung bình để cam kết worst-case deadline**.

### 15.3. Backoff nên giảm tải, không kéo dài outage vô nghĩa

Nếu downstream công bố bảo trì 10 phút trong `Retry-After`, một luồng HTTP đồng bộ có deadline 2 giây không nên giữ thread/socket chờ. Trả lỗi có thể phân loại hoặc đẩy sang **workflow bất đồng bộ có hàng đợi bền vững** nếu bài toán thật sự cho phép xử lý sau. Một synchronous API không thể “thử đến khi thành công” mà vẫn đảm bảo latency thấp.

## 16. Retry-After và rate limits trong hệ thống nhiều tenant

Giả sử Inventory API có quota:

- 200 request/giây cho toàn service account.
- 20 request/giây cho mỗi tenant.
- Trả `429` kèm `Retry-After: 2` khi vượt quota.

Nếu một tenant bị rate limit mà cả service retry ngay, những tenant khác có thể bị ảnh hưởng. Policy cần phân biệt **phạm vi quota**:

1. Header retry theo server là tín hiệu cần tôn trọng.
2. Local rate limiter/bulkhead nên được key theo đúng scope quota, có thể là service account hoặc tenant theo contract.
3. Không để token hoặc raw tenant ID thành metric label có cardinality cao hoặc lộ dữ liệu.
4. Không retry nhiều requests đồng thời sau cùng thời điểm `Retry-After` nếu có thể trải bổ sung jitter.
5. Nếu deadline user-facing đã hết, không giữ hàng đợi vô hạn; có thể trả response phù hợp để caller tự thử lại sau.

**Không tự suy rằng `Retry-After` dùng cho mọi API hoặc mọi 4xx.** Chỉ áp dụng theo semantics của response và hợp đồng.

## 17. Quan sát retry: đo số attempts, không chỉ lỗi cuối cùng

Một client có thể trả kết quả thành công sau 3 attempts nhưng vẫn gây tải gấp 3. Nếu dashboard chỉ đo HTTP call thành công ở service method, retry amplification sẽ bị che giấu.

Những metric nên theo dõi:

| Metric/thuộc tính | Ví dụ | Tác dụng |
|---|---|---|
| `downstream.service` | `inventory` | Tách đối tác |
| `operation` | `get-stock` | Tách use case |
| `retry.attempt` | 1,2,3 | Số lần gửi thực |
| `retry.count` | 0,1,2 | Số lần thử lại bổ sung |
| `retry.reason` | `HTTP_503`, `HTTP_429`, `CONNECT_TIMEOUT` | Tìm nguồn lỗi |
| `retry.delay_ms` | 210 | Kiểm tra backoff/jitter |
| `retry.suppressed.reason` | `deadline`, `max_attempts`, `budget`, `non_idempotent` | Vì sao không thử tiếp |
| `retry_after_ms` | 3000 | Theo dõi tín hiệu server |
| `http.client.duration` | p95/p99 | Độ trễ toàn call |
| `pool.pending/leased` | Theo route | Phát hiện áp lực kết nối |
| `http.status_code` | 429/503 nếu có | Status HTTP thực, không tự bịa |
| `outcome.certainty` | known/unknown | Quan trọng với POST |

Cần biết metric là **theo attempt** hay **theo operation gốc**. Một operation 3 attempts có thể ghi 3 HTTP spans nhưng chỉ một business span; nếu cộng sai, số request hoặc error rate bị hiểu sai.

Không log bearer token, idempotency key nhạy cảm, body thanh toán hoặc raw URI chứa user identifier. Dùng endpoint template và service name ổn định để tránh cardinality cao.

### Retry success rate có thể gây hiểu nhầm

Nếu 80% request thành công lần đầu, 15% thành công sau retry và 5% thất bại, nhìn riêng success=95% có vẻ tốt. Nhưng retry có thể làm latency p99 và cost tăng lớn; cần đồng thời đo:

- Tỷ lệ phải retry.
- Mean/p95/p99 attempts per operation.
- Delay thực và timeout suppression.
- Số request wire-level tới upstream.
- Thành công cuối cùng **trước** hay **sau** SLA deadline.

Mục tiêu là **độ tin cậy của cả hệ thống**, không phải tối đa hóa phần trăm success bằng cách thử mãi.

## 18. Kiểm thử deterministic cho backoff và jitter

Randomness tạo khó khăn trong unit test: nếu assert chính xác một delay ngẫu nhiên, test sẽ flaky. Cách tốt hơn là **tách thuật toán khỏi nguồn random và scheduler**.

Ví dụ abstraction:

```java
import java.time.Duration;

@FunctionalInterface
public interface RandomLong {
    long nextLongExclusive(long upperExclusive);
}

public final class FullJitterCalculator {
    private final long baseMs;
    private final long capMs;
    private final RandomLong random;

    public FullJitterCalculator(
            long baseMs, long capMs, RandomLong random) {
        if (baseMs <= 0 || capMs < baseMs
                || capMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid config");
        }
        this.baseMs = baseMs;
        this.capMs = capMs;
        this.random = random;
    }

    public Duration delay(int retryNumber) {
        if (retryNumber <= 0) {
            throw new IllegalArgumentException("Invalid retry number");
        }

        long nominal = baseMs;
        for (int i = 1; i < retryNumber && nominal < capMs; i++) {
            nominal = nominal > capMs / 2
                    ? capMs
                    : Math.min(capMs, nominal * 2);
        }

        // [0, nominal] vì upper bound là exclusive.
        return Duration.ofMillis(
                random.nextLongExclusive(nominal + 1));
    }
}
```

Unit test với random cố định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class FullJitterCalculatorTest {
    @Test
    void returnsValidDelayForRetryTwo() {
        RandomLong deterministic = upperExclusive -> 150L;
        FullJitterCalculator policy =
                new FullJitterCalculator(200, 2_000, deterministic);

        Duration delay = policy.delay(2); // nominal 400 ms

        assertEquals(Duration.ofMillis(150), delay);
    }

    @Test
    void honorsCapForLargeRetryIndex() {
        RandomLong maximum = bound -> bound - 1;
        FullJitterCalculator policy =
                new FullJitterCalculator(200, 2_000, maximum);

        assertEquals(
                Duration.ofMillis(2_000),
                policy.delay(100));
    }
}
```

Với random thật, kiểm tra **invariant** `0 <= delay <= cappedExponentialDelay` qua nhiều mẫu, không assert một chuỗi ngẫu nhiên cố định. Test phân phối thống kê nếu cần phải có seed/sample size/tolerance rõ, không dựa vào một lần lấy mẫu.

### Tests cần thêm

- `retryNumber=0` phải bị từ chối.
- Base/cap âm hoặc cap nhỏ hơn base bị từ chối.
- Retry number rất lớn không gây overflow.
- Equal jitter không nhỏ hơn nửa nominal delay.
- Decorrelated jitter dùng trạng thái riêng mỗi chuỗi.
- Max attempts=1 không bao giờ gọi retry scheduler.
- Với maxAttempts=3, mock server thấy nhiều nhất 3 exchange ở tầng có policy sở hữu.
- Nếu status là 400/401/403/422, chỉ một attempt trừ trường hợp contract đặc thù.
- Nếu cancellation xảy ra trong backoff, scheduler ngừng attempt tiếp theo.

## 19. Kiểm thử Retry-After và deadline không cần ngủ thật

Thay vì viết unit test dùng `Thread.sleep(3000)`, hãy inject:

- `Clock` để parse HTTP-date.
- Một monotonic time source hoặc deadline evaluator.
- `Sleeper/Scheduler` giả để ghi lại delay đã yêu cầu.
- Random generator deterministic.

Ma trận parser:

| Header | Thời điểm now | Kỳ vọng |
|---|---|---|
| `Retry-After: 5` | Bất kỳ | Delay 5 giây |
| `Retry-After: 0` | Bất kỳ | Delay 0, nhưng vẫn tuân retry budget |
| HTTP-date trong tương lai | Clock cố định | Delay đến thời điểm chỉ định |
| HTTP-date đã qua | Clock cố định | Delay 0 |
| Negative delta-seconds | Bất kỳ | Header không hợp lệ |
| Chuỗi rỗng, text không parse được | Bất kỳ | Fallback có kiểm soát |
| Delta-seconds rất lớn | Bất kỳ | Dừng retry nếu quá deadline/cap policy |
| Có Retry-After nhưng deadline không đủ | Deadline ngắn | **Không retry sớm hơn header** |

Một unit test về deadline nên xác minh policy **không gọi scheduler hoặc HTTP attempt mới** khi remaining time không đủ, thay vì đợi thật đến timeout rồi tính thời lượng bằng wall clock.

Với Reactor, `StepVerifier.withVirtualTime(...)` có thể mô phỏng thời gian của retry/backoff pipeline khi scheduler được tạo đúng bên trong supplier. Nhưng **virtual time test không chứng minh connection pool/TCP timeout**; phần đó cần integration test thực sự.

## 20. Kiểm thử qua HTTP mock server và fault injection

Một policy retry có thể đúng về toán nhưng sai khi triển khai vào transport. Cần test số request thực đến server, status, headers, body và resource release.

| Tình huống | Mock/fault injection | Kỳ vọng |
|---|---|---|
| `503` rồi `200` cho GET | Hai responses tuần tự | Đúng 2 HTTP attempts; kết quả thành công |
| `503` ba lần | Luôn 503 | Dừng ở maxAttempts=3 |
| `429 Retry-After: 2` | Mock 429 kèm header | Không retry trước 2 giây theo policy |
| `429 Retry-After: 30`, deadline 3s | Header quá deadline | Không retry |
| `400` | Body hợp lệ/không hợp lệ | Không retry |
| `401` | Token sai | Không retry mù; auth refresh có giới hạn riêng |
| `502 text/html` | Gateway error body | Giữ HTTP status; không parse thành Stock DTO |
| `200` nhưng JSON sai | Invalid JSON | Decode/contract error; không retry |
| Server accept rồi giữ response | Response timeout | Phân loại local timeout, retry GET nếu policy cho phép |
| TCP connection refused | Không có listener | Phân loại connection error; không coi là HTTP 503 |
| TLS certificate mismatch | HTTPS mock | Fail TLS; không tắt verification |
| Connection pool full | Giữ các connections đang leased | Pending/acquisition timeout, không tạo retry storm |
| Cancel trong backoff | Hủy future/subscription | Không có attempt bổ sung |
| POST đã commit rồi mất response | Mock ghi transaction rồi cắt response | Không tạo transaction trùng |
| Có hai tầng retry cùng bật | Đếm wire requests | Phát hiện amplification |
| Nhiều client cùng bị 503 | Load test có jitter | Retry không đồng bộ đỉnh tải |
| Shutdown trong backoff | Dừng app | Scheduler/client resources giải phóng |

### Vì sao một mock server ngủ chưa phải test connect timeout?

Một server nhận TCP connection rồi ngủ trước khi trả headers chỉ giúp kiểm tra **response/read timeout**. Muốn kiểm tra connect timeout cần proxy/fault injection khiến **thiết lập kết nối mới** không hoàn tất. Pool acquisition timeout lại cần giữ connection của pool để request mới chờ cấp lease.

Nếu nhầm các pha timeout, retry classifier có thể sai; ví dụ retry ồ ạt khi pool cạn sẽ làm queue lớn hơn, không giúp mở kết nối nhanh hơn.

## 21. Khi nào nên từ bỏ retry và dùng workflow khác?

Retry đồng bộ phù hợp khi lỗi có khả năng tự hết **trong deadline ngắn** và operation có thể lặp lại an toàn. Với công việc có tác dụng phụ dài hoặc cần đối soát, thường phải dùng mô hình khác.

Ví dụ:

- Giao dịch thanh toán đã gửi request nhưng client mất response.
- Đối tác yêu cầu chờ 10 phút theo `Retry-After`.
- Gửi chứng từ hoặc đồng bộ đơn hàng có SLA hàng giờ.
- Một batch lớn không thể được thực hiện trong HTTP request người dùng.
- Upstream có quota thấp, yêu cầu trải tải theo lịch.

Khi đó có thể:

1. Lưu **ý định nghiệp vụ** với operation ID/idempotency key bền vững.
2. Đẩy vào hàng đợi/job có retry policy riêng, delayed scheduling và dead-letter handling.
3. Kiểm tra trạng thái remote trước khi thử lại một operation có tác dụng phụ.
4. Áp dụng retry budget, rate limit và circuit breaker tại worker.
5. Cung cấp endpoint tra cứu tiến độ/thông báo kết quả cho caller thay vì giữ kết nối HTTP đồng bộ vô hạn.

Đây không phải cách “retry cho đến khi thành công bất kể nguyên nhân”. Những lỗi không thể tự phục hồi như sai schema/credential cần đưa vào luồng sửa lỗi hoặc trạng thái terminal phù hợp.

## 22. Tình huống tổng hợp: OrderService gọi Inventory, Pricing và Payment

Giả sử một ứng dụng Spring Boot 3.3:

- `GET Inventory /stock`: quan trọng, response nhanh; có thể retry 503/429 trong deadline.
- `GET Pricing /prices/{sku}`: có thể chậm hơn, không cần retry nếu đã hết ngân sách.
- `POST Payment /payments`: tạo tác dụng phụ, dùng idempotency key và cơ chế đối soát.

```mermaid
flowchart TB
    A["OrderService, deadline 1.5s"] --> B["Inventory Gateway"]
    A --> C["Pricing Gateway"]
    A --> D["Payment Gateway"]
    B --> E["GET + bounded retry + jitter"]
    C --> F["GET + policy riêng"]
    D --> G["POST + idempotency / reconciliation"]
    E --> H["HTTP transport / pool"]
    F --> H
    G --> I["Payment transport / TLS + pool"]
    H --> J["Inventory / Pricing APIs"]
    I --> K["Payment API"]
```

Một chính sách minh họa dành cho Inventory:

```yaml
integration:
  inventory:
    retry:
      max-attempts: 3
      base-delay: 200ms
      max-delay: 2s
      jitter: full
    deadline: 1200ms
    response-timeout: 700ms
```

**Đây là YAML cấu hình tự định nghĩa của ứng dụng**, không phải Spring Boot tự động áp các key `integration.inventory.retry.*` vào JDK HttpClient/RestClient/WebClient. Phải bind bằng `@ConfigurationProperties`, validate và ánh xạ sang policy thực tế.

Từng quyết định:

1. Max 3 attempts bao gồm attempt đầu.
2. Full jitter làm mỗi retry được phân tán trong cửa sổ.
3. Deadline 1.200 ms giới hạn cả tries/backoff; không phải mỗi attempt được thêm 1.200 ms.
4. `Retry-After` từ server được tôn trọng; nếu chỉ dẫn chờ vượt deadline, dừng retry.
5. Chỉ retry status/cause cho phép với GET; không retry decode/contract error.
6. Payment dùng policy khác: timeout sau khi gửi là outcome chưa xác định, không thử lại mù.
7. Mỗi client có connection pool/transport config phù hợp, không giữ leased connection trong lúc backoff.
8. Metrics ghi attempts và delay theo service, tránh lộ token/URI nhạy cảm.
9. Tests xác nhận số wire requests, idempotency, deadline và resource cleanup.

### Tại sao retry “thành công” vẫn có thể là sai?

Nếu Inventory lần đầu trả `503`, lần hai trả `200` sau 1,8 giây nhưng deadline đặt hàng là 1,5 giây, về mặt HTTP kết quả đã thành công, nhưng **nghiệp vụ vẫn vi phạm SLA**. Một retry policy tốt phải tối ưu **độ tin cậy trong giới hạn ngân sách**, không chỉ cố lấy được response 2xx bất kể thời gian.

## 23. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Retry tất cả exceptions | Thử lại lỗi schema, TLS và auth không phục hồi | Dùng classifier theo status/cause/operation |
| Retry POST mất response không idempotency | Giao dịch trùng | Idempotency key + reconciliation |
| Không đặt max attempts | Lặp vô hạn, tăng tải | Giới hạn tổng attempts |
| Có max attempts nhưng không có deadline | SLA bị phá bởi response timeout + backoff | Tổng deadline theo monotonic clock |
| Backoff cố định, không jitter | Thundering herd | Capped exponential + jitter |
| Backoff tăng mà không cap | Delay quá lớn/overflow | Saturating cap và validate bounds |
| Dùng cùng random delay cho mọi caller | Các request vẫn đồng bộ | Sample theo mỗi retry attempt |
| Nhầm maxRetries với maxAttempts | Off-by-one | Chuẩn hóa tên và test wire count |
| Bỏ qua Retry-After | Vi phạm rate limit/quota | Parse delta/date, đừng retry sớm |
| Clamp Retry-After xuống dưới chỉ dẫn | Gửi trước thời gian server yêu cầu | Dừng retry nếu không đủ budget |
| Chồng retry ở 3 tầng | 27 wire attempts từ một call | Một tầng sở hữu policy, tổng budget |
| Ngủ backoff trong Reactor event loop | Nghẽn I/O | Dùng non-blocking scheduler/operator |
| Giữ response stream mở trong lúc backoff | Connection pool starvation | Đọc/đóng response trước delay |
| Không giới hạn retry toàn service | Retry storm ở quy mô lớn | Token bucket/bulkhead/circuit breaker |
| Chỉ đo success cuối | Che latency/cost của retries | Đo mỗi attempt và operation |
| Test jitter bằng một delay cố định | Flaky tests | Inject random/scheduler, assert invariants |
| Dùng HTTP 504 như local timeout | Sai error taxonomy | Giữ HTTP status khi có response |
| Coi HTTP GET luôn safe dù API có side effect | Hậu quả nghiệp vụ | Kiểm tra contract thật |

## 24. Câu hỏi tự kiểm tra

1. Retry khác việc gửi lại request vô hạn như thế nào?
2. Với `baseDelay=200ms`, `cap=2s`, delay exponential chưa jitter của retry thứ 1 đến 5 là bao nhiêu?
3. Vì sao cần backoff cap ngay cả khi đã có exponential growth?
4. Full jitter, equal jitter và decorrelated jitter khác nhau ở công thức và phân phối nào?
5. Vì sao full jitter giúp giảm thundering herd nhưng không tăng capacity server?
6. `maxAttempts=3` và `maxRetries=3` có cùng số HTTP attempts không?
7. Vì sao phải dùng monotonic clock để quản lý deadline nghiệp vụ?
8. Vì sao không được reset deadline 1,5 giây ở mỗi attempt?
9. Khi server gửi `Retry-After: 5`, đó là giây hay mili giây?
10. Khi server gửi HTTP-date, cần parse theo timezone nào?
11. Nếu Retry-After=3s và deadline còn 2s, phải làm gì?
12. Có được clamp Retry-After xuống 1s để vừa backoff cap không?
13. Một POST thanh toán timeout có chứng minh server chưa thu tiền không?
14. Vì sao giữ nguyên idempotency key qua các attempts quan trọng?
15. Vì sao 401, 403, JSON schema error thường không nên retry nguyên dạng?
16. HTTP 504 khác local response timeout ở đâu?
17. Vì sao retry khi connection pool cạn có thể làm tình hình tệ hơn?
18. Một hệ thống có 3 tầng, mỗi tầng 3 attempts có thể tạo bao nhiêu wire requests?
19. Reactor `Retry.backoff(2,...)` cho phép tối đa bao nhiêu attempts?
20. Vì sao `jitter(0.5)` của Reactor không nên được gọi là full jitter một cách máy móc?
21. `timeout` đặt trước và sau `retryWhen` làm thay đổi phạm vi thế nào?
22. Vì sao `Retry.backoff` không tự áp đúng mọi `Retry-After`?
23. Những thành phần nào nên thuộc retry policy và những thành phần nào thuộc transport?
24. Test nào chứng minh max attempts trên **wire-level HTTP** thay vì chỉ trong mock policy?
25. Làm sao kiểm thử jitter mà không phụ thuộc vào ngẫu nhiên?
26. Những metric nào giúp phát hiện retry amplification và SLA bị phá?
27. Vì sao retry budget toàn service khác max attempts của một call?
28. Khi nào cần chuyển một operation sang queue/job bền vững thay vì giữ synchronous retry?
29. Với Payment API, làm sao phân biệt HTTP retry với quy trình đối soát trạng thái?
30. Trong Spring Boot 3.3, YAML `integration.inventory.retry.*` có tự áp dụng nếu không bind property không?

## 25. Tài liệu và chuẩn cần đối chiếu khi triển khai

- **HTTP Semantics (RFC 9110):** khái niệm phương thức safe/idempotent và header `Retry-After`. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
- **HTTP 429:** định nghĩa status `Too Many Requests` và sử dụng `Retry-After`. [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585).
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) và `Duration`/`System.nanoTime()`.
- **Project Reactor:** [Retry API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html) và `RetryBackoffSpec`; lưu ý semantics số retries và jitter của phiên bản được dùng.
- **Spring Framework 6.1:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), bao gồm RestClient/WebClient và error handling.
- **Resilience4j:** [Retry documentation](https://resilience4j.readme.io/docs/retry), kiểm tra semantics `maxAttempts`, interval function và exception predicates theo phiên bản tích hợp.

Các liên kết là nguồn tra cứu khái niệm/API; cần đối chiếu dependency management thực tế và hợp đồng upstream trước khi sao chép cấu hình.

**Ghi nhớ:** **Exponential backoff** tăng dần khoảng đợi giữa các lần thử lại, **jitter** phân tán thời điểm để tránh retry đồng bộ, còn **max attempts** ngăn request lặp vô hạn. Nhưng một HTTP client tin cậy cần thêm **retry eligibility theo method/status/exception, `Retry-After`, business deadline, tổng retry budget, giới hạn đồng thời và idempotency**. Với GET, thử lại lỗi thoáng qua có thể cải thiện độ tin cậy; với POST có tác dụng phụ, timeout không bảo đảm server chưa xử lý. Hãy bảo đảm số attempts và delay được đo đúng, không chồng policy nhiều tầng, tôn trọng tín hiệu server, kiểm thử bằng mock/fault injection và trả lỗi khi không còn ngân sách thay vì thử mãi.
