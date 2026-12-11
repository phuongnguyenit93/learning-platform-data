# Phân biệt lỗi đầu vào, lỗi nghiệp vụ và lỗi tính vào circuit breaker

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy phải xây đúng URI, method, headers và body; xác thực, đọc response, đặt timeout/retry hợp lý, quản lý kết nối và nhận diện các tình huống mạng bất thường. **Circuit breaker (ngắt mạch)** bổ sung một lớp bảo vệ: khi một hệ thống đích có dấu hiệu không khỏe, client có thể **tạm từ chối những lời gọi mới** thay vì tiếp tục dồn tải vào phụ thuộc đang lỗi.

Nhưng circuit breaker chỉ đáng tin nếu **phân loại lỗi đúng**. Một khách hàng nhập sai mã đơn hàng, một đơn hàng không tồn tại, một thanh toán bị từ chối theo quy tắc nghiệp vụ và một upstream trả HTTP 503 là **những loại kết quả khác nhau**. Nếu tất cả cùng được tính là “upstream failure”, breaker có thể mở dù dịch vụ đích hoạt động hoàn toàn bình thường. Ngược lại, nếu mọi HTTP 4xx/5xx đều bị chuyển thành “thành công” hoặc bỏ qua tùy tiện, breaker có thể không phát hiện một sự cố thực.

Bài thuộc chương **Ngắt mạch và cô lập**, tập trung vào chính sách **lỗi nào cần tính vào circuit breaker, lỗi nào phải loại khỏi phép đo, lỗi nào phải được xử lý như kết quả nghiệp vụ**. Ví dụ chính dùng Java 17+, Spring Framework 6.1+ (`RestClient`/`WebClient`), Resilience4j 2.x, JUnit 5 và Spring Test. Tùy phiên bản Spring, Reactor hoặc Resilience4j, cần kiểm tra API thực tế của dependencies; các URL đối tác dưới đây chỉ minh họa.

> **Nguyên tắc:** Circuit breaker đo **khả năng phục vụ của phụ thuộc**, không đo “bao nhiêu thao tác người dùng thất bại vì bất kỳ lý do gì”. Chỉ đưa vào mẫu đo các lời gọi thuộc ranh giới sức khỏe mà breaker thực sự bảo vệ; phân loại theo **nguyên nhân, HTTP contract, pha thất bại và tầng sở hữu lỗi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **lỗi đầu vào** (validation/contract phía caller), **lỗi nghiệp vụ có dự kiến**, **lỗi availability của downstream** và **lỗi hạ tầng nội bộ**.
2. Xác định lỗi nên xảy ra **trước** khi HTTP client/circuit breaker được gọi.
3. Đánh giá status HTTP 400, 401, 403, 404, 408, 409, 412, 422, 429, 500, 502, 503 và 504 theo ngữ cảnh.
4. Hiểu **failed**, **successful**, **ignored** và **not permitted** có ý nghĩa khác nhau trong thống kê circuit breaker.
5. Sử dụng `recordException`, `ignoreException` và `recordResult` của Resilience4j đúng mục đích.
6. Giải thích circuit breaker `CLOSED → OPEN → HALF_OPEN`, sliding window, minimum calls, failure rate và slow-call rate.
7. Bao đúng đoạn HTTP exchange bằng breaker, không để validation, fallback hoặc nhiều retries làm sai số liệu.
8. Phân biệt chính sách lỗi ở Spring `RestClient`, `WebClient`, JDK HttpClient và Feign/OpenFeign.
9. Viết kiểm thử xác minh 404 được bỏ qua, 503 được tính là failure, lỗi đầu vào không tạo HTTP request và breaker OPEN từ chối request mới.
10. Kết hợp breaker với retry, bulkhead, rate limiter, deadline và observability để bảo vệ từng upstream mà không che giấu kết quả nghiệp vụ.

## 2. Bốn nhóm kết quả phải tách biệt

Giả sử ứng dụng gọi `GET /v1/orders/{id}` và `POST /v1/payments` của một đối tác.

| Nhóm | Ví dụ | Bản chất | Chính sách circuit breaker thường hợp lý |
| --- | --- | --- | --- |
| **Lỗi đầu vào / caller** | ID rỗng, ID sai định dạng, quantity âm, JSON do ứng dụng tạo sai | Client đang yêu cầu không hợp lệ | **Không đưa vào breaker**; validate trước khi gọi |
| **Kết quả nghiệp vụ dự kiến** | Order không tồn tại (404), hết hàng (409/422), thanh toán bị từ chối theo rule | Downstream đã xử lý bình thường và đưa ra quyết định | **Không tính failure availability**; có thể ignore hoặc diễn đạt bằng result |
| **Lỗi sức khỏe downstream** | HTTP 502/503/504, connection refused, timeout chờ response, server quá chậm | Khả năng phục vụ bị suy giảm | **Có thể tính failure hoặc slow call** theo policy |
| **Lỗi hạ tầng/cấu hình bên gọi** | Pool riêng của client bị đầy, SSL truststore sai, circuit breaker đã OPEN, bulkhead rejected | Không nhất thiết là upstream không khỏe | **Phân loại riêng**; thường không quy trách nhiệm cho breaker downstream |

Một ngoại lệ `IllegalArgumentException`, một `HttpClientErrorException.NotFound` và một `ResourceAccessException` có thể đều khiến Java method ném lỗi, nhưng **không có cùng ý nghĩa vận hành**.

### 2.1. “Lỗi” của người dùng không đồng nghĩa “lỗi” của dependency

Ví dụ người dùng nhập `id="??"`. Ứng dụng nên từ chối ngay ở validation. Nếu vẫn gửi HTTP và nhận 400, đó là request client tạo sai; nó **không cho thấy Orders API bị outage**.

Ví dụ một ID hợp lệ nhưng không có đơn hàng. Server trả 404 theo contract. Hệ thống vẫn có thể hoàn toàn khỏe: đúng câu trả lời cho câu hỏi “đơn này có tồn tại không?” là “không”.

Ví dụ server trả 503 hoặc không chấp nhận TCP connection. Đây mới là tín hiệu có ý nghĩa đối với khả năng phục vụ của Orders upstream, dù vẫn cần phân loại nguyên nhân cụ thể.

### 2.2. Không chỉ nhìn chữ “exception”

~~~mermaid
flowchart TD
    A["Ứng dụng yêu cầu gọi HTTP"] --> B{"Input hợp lệ?"}
    B -- "Không" --> C["Từ chối cục bộ: không qua breaker"]
    B -- "Có" --> D["Qua circuit breaker của upstream"]
    D --> E{"Breaker cho phép gọi?"}
    E -- "OPEN: từ chối" --> F["CallNotPermitted: không có HTTP request"]
    E -- "Cho phép" --> G["HTTP exchange"]
    G --> H{"Kết quả là gì?"}
    H -- "200/201 hợp lệ" --> I["Ghi thành công"]
    H -- "404/409/422 dự kiến" --> J["Kết quả nghiệp vụ / ignore"]
    H -- "5xx / I-O / timeout do downstream" --> K["Ghi failure"]
    H -- "429 / 401 / TLS / lỗi khác" --> L["Phân loại theo contract và owner"]
~~~

**Bước phân loại phải nằm đúng ranh giới.** Nếu lỗi đầu vào được ném **bên trong supplier** được bao bởi circuit breaker, cấu hình mặc định có thể đếm lỗi đó là downstream failure. Tốt hơn là validate trước khi vào breaker.

## 3. “Tính failure”, “success”, “ignore” và “not permitted” khác nhau

Một circuit breaker không đơn giản là bảng đếm mọi exception. Với Resilience4j:

- **Recorded failure:** lời gọi được breaker cho phép, kết quả hoặc exception khớp chính sách ghi failure.
- **Recorded success:** lời gọi được cho phép và được ghi thành công theo chính sách.
- **Ignored exception:** loại ngoại lệ được tuyên bố **không đóng góp vào mẫu failure/success** của breaker.
- **Not permitted:** breaker đang OPEN hoặc hết giấy phép thử ở HALF_OPEN, nên **từ chối trước khi chạy supplier**. Đây không phải một HTTP failure mới của upstream.

### 3.1. Cần phân biệt ignore với success

Giả sử trong một cửa sổ đã quan sát:

- 2 lần nhận HTTP 200 và được tính **success**.
- 2 lần nhận HTTP 503 và được tính **failure**.
- 3 lần nhận HTTP 404 (“đơn không tồn tại”) và được **ignore**.

Khi đó tỷ lệ lỗi trên **những cuộc gọi được tính** là:

\[
\text{failureRate} = \frac{2}{2+2}\times100\% = 50\%
\]

Không phải:

\[
\frac{2}{2+2+3}\times100\% \approx 28{,}6\%
\]

Ba lần 404 bị ignore **không làm mẫu số lớn hơn**. Nếu thay vì ignore, bạn chủ động coi chúng là success, mẫu số tăng thành 7 và failure rate giảm. Nếu lỡ coi 404 là failure, failure rate tăng thành `5/7`, dễ mở breaker oan.

**Điều này ảnh hưởng trực tiếp việc breaker có mở hay không.** Hãy quyết định có muốn 404 làm “một cuộc gọi service hoàn tất thành công” trong mẫu availability hay muốn loại khỏi mẫu hoàn toàn. Cả hai có thể có lý do, nhưng phải chọn có chủ đích và kiểm thử.

### 3.2. Ignored exception vẫn là exception của caller

`ignoreException` **không biến** exception thành một DTO thành công và **không ngăn caller nhận lỗi**. Nó chỉ quyết định **cách breaker tính metric**. Tầng nghiệp vụ vẫn có thể bắt 404 để trả `Optional.empty()` hoặc một lỗi domain có ý nghĩa.

Nếu 404 đã được chuyển thành `Mono.empty()` **trước khi đi qua breaker**, breaker thấy kết quả hoàn tất bình thường và thường ghi success, **không còn thấy 404 để ignore**. Vị trí error mapping rất quan trọng.

### 3.3. Minimum calls là điều kiện trước khi xét tỷ lệ

Một breaker cấu hình:

- `slidingWindowSize = 20`.
- `minimumNumberOfCalls = 10`.
- `failureRateThreshold = 50%`.

Sẽ **chưa mở chỉ vì 1/1 lần đầu thất bại**. Nó cần đủ số cuộc gọi được ghi nhận theo cấu hình. Khi đã có ít nhất 10 calls trong mẫu thích hợp, nếu 5/10 là failures thì tỷ lệ 50% đạt ngưỡng có thể khiến breaker OPEN.

Ignored calls không phải mẫu thành công để “bù” cho failure. Một hệ thống có rất nhiều nghiệp vụ 404 nhưng chỉ vài request thật sự đo được availability cần cân nhắc minimum calls, traffic patterns và thời gian của sliding window.

## 4. Ma trận phân loại HTTP status theo hợp đồng

Một mã status có giá trị giải thích nhưng **không đủ thông tin để đưa ra policy cho mọi endpoint**.

| Status | Ý nghĩa thường gặp | Có nên ghi failure availability? | Cần chú ý |
| --- | --- | --- | --- |
| `200/201` | HTTP exchange thành công | Thường success | Body có thể mang lỗi nghiệp vụ hoặc sai schema |
| `202` | Yêu cầu đã được chấp nhận, chưa hoàn tất | Thường success ở tầng HTTP | Không tuyên bố tác vụ nghiệp vụ đã thành công |
| `204` | Không có response body | Thường success | Không cố decode body bắt buộc |
| `301/302/307/308` | Redirect | Không tự coi là outage | Kiểm tra Location, credentials, method/body và policy |
| `400` | Request sai | Thường **ignore** | Nếu client gửi sai có hệ thống, sửa contract/validation |
| `401` | Chưa xác thực | Thường **ignore** trong availability breaker | Token hết hạn/config sai vẫn cần alert khẩn |
| `403` | Không được phép | Thường **ignore** | Có thể là policy hoặc quyền; không retry vô hạn |
| `404` | Không có tài nguyên | Theo endpoint: ignore hoặc success | 404 của API endpoint bắt buộc có thể là routing lỗi |
| `408` | Request timeout do server/intermediary | Có thể record | Cần hiểu request đã tới đâu; không retry POST mù |
| `409` | Conflict | Thường **ignore** | ETag/idempotency/concurrency/business conflict |
| `412` | Precondition failed | Thường **ignore** | If-Match/ETag; cần đọc lại trạng thái |
| `422` | Unprocessable content | Thường **ignore** | Rule/validation nghiệp vụ |
| `425` | Too Early | Chính sách riêng | Liên quan early data, không suy là outage thường xuyên |
| `429` | Rate limited | **Phụ thuộc chính sách** | Có thể là quota của client, cũng có thể phản ánh overload |
| `500` | Internal server error | Thường record | Trừ khi contract chứng minh lỗi tất định không liên quan availability |
| `501` | Not implemented | Thường không retry; phân loại hợp đồng | Không đơn giản xem là lỗi tạm thời sẽ tự khỏi |
| `502` | Bad Gateway | Thường record | Gateway/upstream lỗi; response không xác định side effect |
| `503` | Service Unavailable | Thường record | Có thể có `Retry-After` |
| `504` | Gateway Timeout | Thường record | Backend có thể vẫn xử lý sau khi gateway timeout |

**Cách áp dụng:** đặt chính sách cho **mỗi downstream/service và endpoint class** thay vì một danh sách status toàn công ty không phân biệt mục đích. Cần metric riêng cho mọi 4xx dù breaker ignore, vì một lượng lớn 401/400 cũng báo hiệu lỗi triển khai nghiêm trọng.

### 4.1. Vì sao 404 không có một đáp án duy nhất?

- `GET /orders/A-42` trả 404 khi đơn không tồn tại: **business absence bình thường**.
- `GET /healthz` trả 404 trong khi hợp đồng bắt buộc endpoint tồn tại: có thể là **deployment/routing regression** đáng ghi nhận.
- API version không được hỗ trợ trả 404: có thể là **client sai base URL/version** chứ không phải server tạm thời không khỏe.
- Nếu client gọi URL do người dùng tạo trực tiếp, nguy cơ SSRF/định tuyến sai phải được xử lý ở validation/security.

Không xây predicate kiểu `status != 404` rồi tự động count mọi lỗi khác. Cần xác định nghĩa của endpoint.

### 4.2. Vì sao 429 gây tranh luận?

`429 Too Many Requests` là tín hiệu **quá giới hạn tần suất**. Nếu mỗi tenant bị quota riêng và service vẫn khỏe, việc ghi 429 vào breaker chung của downstream có thể mở mạch cho **mọi tenant**, tạo lỗi không cần thiết. Thường nên:

- Ghi metric riêng `rate_limited`.
- Dùng **RateLimiter**/quota per tenant/service.
- Tôn trọng `Retry-After` và tổng deadline.
- Không retry ngay khi bị 429.
- Không đánh đồng quota của caller với downtime của upstream.

Tuy nhiên, nếu đối tác dùng 429 để báo **quá tải toàn dịch vụ**, hoặc mục tiêu breaker là bảo vệ downstream khỏi bị dồn tải, có thể quyết định **record 429** theo contract. Cần thử hiệu quả trên production-like load và có phân tách theo dependency/traffic class.

### 4.3. 401/403 có thể là sự cố lớn dù không tính breaker

Nếu OAuth token refresh lỗi, **tất cả** calls có thể nhận 401. Nhưng mở breaker availability không tự làm mới token. Đó là vấn đề **authentication/configuration**, nên có alert và repair policy riêng. Không retry cùng credential hết hạn; refresh có giới hạn, tách lỗi refresh token với lỗi upstream unavailable.

### 4.4. Kết quả 2xx vẫn có thể báo lỗi nghiệp vụ

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"REJECTED","reason":"INSUFFICIENT_FUNDS"}
~~~

HTTP exchange và service đều đã xử lý request thành công về mặt giao thức, nhưng nghiệp vụ **không chấp nhận thanh toán**. Không ghi `INSUFFICIENT_FUNDS` là upstream outage. Thay vào đó, client chuyển thành `PaymentDeclined` hoặc trạng thái domain tương ứng.

Ngược lại, nếu API trả `200` kèm `{"error":"SERVICE_UNAVAILABLE"}` theo một contract đặc thù, bạn **có thể** cần `recordResult` hoặc ánh xạ thành exception của availability. Không thể quyết định chỉ bằng HTTP status nếu đối tác thiết kế API theo envelope.

## 5. Phân loại ngoại lệ theo từng HTTP client

| HTTP client / framework | Loại lỗi thường gặp | Nhóm ban đầu | Cần xem thêm |
| --- | --- | --- | --- |
| Spring RestClient | `HttpClientErrorException`, `RestClientResponseException` | Đã có HTTP status | Đọc mã 4xx/5xx và contract |
| Spring RestClient | `ResourceAccessException` | I/O/pool/transport | Root cause: connect, timeout, TLS, local exhaustion |
| Spring WebClient | `WebClientResponseException` | Đã nhận HTTP response lỗi theo policy | `getStatusCode()`, body giới hạn |
| Spring WebClient | `WebClientRequestException` | Lỗi request/transport | DNS/TCP/TLS, cancellation, timeout |
| JDK HttpClient | `HttpResponse.statusCode()` | HTTP status như giá trị thường | Java client không tự throw cho mọi 4xx/5xx |
| JDK HttpClient | `HttpConnectTimeoutException`, `HttpTimeoutException`, `IOException` | Network/call time | Vị trí lỗi; server đã nhận POST chưa? |
| Apache HC5 | `ConnectionRequestTimeoutException` hoặc lỗi I/O tùy version | Pool acquisition/transport | Không nhầm pool cục bộ đầy với upstream outage |
| OkHttp | `Response.code()` hoặc `IOException` | Status là giá trị; I/O là exception | `callTimeout`, connection/route, cancel |
| Feign | `FeignException` | HTTP status/decoder | `status()`, method/key |
| Feign | `RetryableException` | Feign đánh dấu khả năng retry | Không tự là lý do tính breaker failure |
| Resilience4j | `CallNotPermittedException` | Circuit breaker **đã** OPEN | Không có HTTP attempt mới |
| Resilience4j Bulkhead | `BulkheadFullException` | Hết concurrency slot cục bộ | Không tự quy lỗi cho upstream |
| Resilience4j RateLimiter | `RequestNotPermitted` | Bị rate limiter từ chối | Không có phép đo sức khỏe upstream mới |

**Các lớp exception có thể bị bọc** trong `CompletionException`, `ExecutionException` hoặc exception ứng dụng. Khi viết classifier, cần hiểu kiểu/cause của phiên bản và **không bóc cause vô hạn**. Không được làm mất HTTP status và operation context khi ánh xạ thành domain exception.

### 5.1. 5xx, timeout và lỗi TLS không hoàn toàn giống nhau

- **503/502/504** thường là tín hiệu dependency không sẵn sàng và thích hợp ghi failure.
- **Read timeout** thường phản ánh dependency/gateway chậm, nhưng request **có thể đã tạo side effect**.
- **Connect refused** tới host đúng có thể phản ánh upstream không sẵn sàng.
- **TLS certificate invalid/hostname mismatch** thường là lỗi trust/config/security có tính tất định. Nó cần alert và sửa cấu hình, không nhất thiết nên tính như outage có thể tự hồi phục bằng retry.
- **Pool acquire timeout** có thể do pool client quá nhỏ, response body bị leak hoặc concurrency nội bộ cao; mở breaker downstream có thể che vấn đề thật.
- **User cancellation** không phải đo lường chất lượng dịch vụ nếu người dùng chủ động ngừng chờ trước khi upstream thực sự thất bại.

Một policy tốt tách **operational failure metrics** theo nhóm, rồi quyết định nhóm nào đóng góp vào availability breaker.

## 6. Circuit breaker hoạt động thế nào?

Circuit breaker không phải connection pool và cũng không phải retry loop. Các trạng thái cốt lõi:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call rate đạt ngưỡng với đủ mẫu
    OPEN --> HALF_OPEN: Hết wait duration và có trigger transition
    HALF_OPEN --> CLOSED: Probe calls cho thấy upstream khỏe
    HALF_OPEN --> OPEN: Probe calls cho thấy upstream vẫn lỗi
    OPEN --> OPEN: Từ chối lời gọi mới
~~~

### 6.1. CLOSED

Trong `CLOSED`, các lời gọi được phép đi qua; breaker **ghi nhận kết quả** theo sliding window và predicates. Nếu đủ số mẫu và tỷ lệ failure hoặc slow calls đạt ngưỡng, breaker chuyển `OPEN`.

### 6.2. OPEN

Trong `OPEN`, lời gọi mới có thể bị từ chối với `CallNotPermittedException`, **không cần gửi HTTP request**. Đây là cơ chế *fail fast*, giúp tránh dồn thêm tải và giới hạn độ trễ caller.

Breaker OPEN **không xóa** các in-flight requests đã được cho phép từ trước và **không rollback POST**. Nó cũng không có nghĩa chính upstream đã đóng cổng TCP; đây là chính sách của client.

### 6.3. HALF_OPEN

Khi hết thời gian chờ theo cấu hình và có cơ chế chuyển trạng thái phù hợp, breaker cho một số **probe calls** đi qua. Nếu các mẫu probe đáp ứng điều kiện, nó đóng mạch; nếu tiếp tục lỗi, nó mở lại.

Thường có cấu hình `permittedNumberOfCallsInHalfOpenState`. Không phải mọi requests đồng thời đều được phép. Probe phải có timeout/deadline, tránh treo HALF_OPEN do một request streaming vô hạn.

### 6.4. Circuit breaker khác Bulkhead

| Circuit breaker | Bulkhead |
| --- | --- |
| Quan sát failure/slow-call rate để tạm từ chối khi dependency không khỏe | Giới hạn **concurrency/queue** để một dependency không chiếm hết tài nguyên |
| OPEN từ chối theo trạng thái sức khỏe | Hết permits từ chối vì vượt capacity ngay cả khi dependency khỏe |
| Không tự quy định số sockets/streams đang chạy | Cần kết hợp với connection pool/HTTP/2 stream limits |
| Không tự ngắt lời gọi đã được phép | Có thể giữ permits tới completion/error/cancel theo implementation |
| Đo theo thời gian và sliding window | Đo in-flight concurrency/queue |
| Không thay thế retry/deadline | Không thay thế status classification |

Một dependency có thể khỏe nhưng rất đông request, cần bulkhead. Một dependency có ít request nhưng tất cả đều 503, cần circuit breaker. Hệ thống production thường phối hợp cả hai.

## 7. Sliding window, slow calls và chính sách đo

Resilience4j hỗ trợ **COUNT_BASED** hoặc **TIME_BASED** sliding window. COUNT_BASED xem số cuộc gọi đã đo trong cửa sổ; TIME_BASED xem kết quả trong một khoảng thời gian theo giây. Dù cách nào, vẫn cần `minimumNumberOfCalls` để tránh quyết định quá sớm khi ít mẫu.

Ví dụ:

~~~java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowType(
                CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(70.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .permittedNumberOfCallsInHalfOpenState(3)
        .build();
~~~

**Diễn giải:**

- `slidingWindowSize(20)`: cửa sổ tối đa 20 kết quả được ghi theo kiểu COUNT_BASED.
- `minimumNumberOfCalls(10)`: ít nhất 10 samples đủ điều kiện trước khi đánh giá ngưỡng.
- `failureRateThreshold(50.0f)`: nếu tỷ lệ failure đạt 50% sau đủ mẫu, có thể OPEN.
- `slowCallDurationThreshold(2s)`: lời gọi được đo dài từ ngưỡng này là slow call.
- `slowCallRateThreshold(70%)`: ngay cả khi response 200, **quá nhiều lời gọi quá chậm** cũng có thể khiến breaker OPEN.
- `waitDurationInOpenState(5s)`: khoảng chờ trước khi xét phép thử HALF_OPEN, không phải HTTP response timeout.
- `permittedNumberOfCallsInHalfOpenState(3)`: hạn mức probes để đánh giá phục hồi.

**Lưu ý vị trí decorator:** nếu circuit breaker bọc **toàn chuỗi retry và backoff**, “duration” mà breaker đo có thể bao gồm retry delays, không phản ánh một HTTP attempt đơn lẻ. Nếu breaker nằm **bên trong retry**, nó có thể đo từng attempt và mở trước khi chuỗi retries hoàn tất. Phải quyết định metric thực sự muốn bảo vệ điều gì.

### 7.1. Slow call không nhất thiết có exception

Ví dụ Orders trả 200 sau 12 giây thay vì dưới 1 giây theo SLO. Không có Java exception, nhưng nếu client chờ lâu và các calls tương tự tăng, availability theo thời gian đáp ứng đã suy giảm. `slowCallRateThreshold` giúp phát hiện tình huống này.

Ngược lại, một request streaming/SSE được **thiết kế để sống hàng giờ** không nên dùng chung một breaker slow-call threshold với GET JSON ngắn. Cần tách theo upstream hoặc **traffic class** và chú ý thời điểm reactive stream hoàn tất.

## 8. Thiết kế ranh giới: validate bên ngoài, đo HTTP bên trong

Một mẫu đúng cho tra cứu đơn hàng:

~~~mermaid
flowchart LR
    V["Validate ID và quyền caller"] --> B["CircuitBreaker: Orders availability"]
    B --> H["RestClient GET /orders/{id}"]
    H --> M["Phân loại HTTP exception trong breaker"]
    M --> D["Map 404 thành not-found/Optional.empty ngoài breaker"]
~~~

Nếu validate bên trong breaker, một caller gửi 100 ID rỗng có thể khiến breaker OPEN, làm **tất cả caller hợp lệ** bị từ chối. Ngược lại, nếu 404 bị chuyển thành `Optional.empty()` **trước khi breaker nhìn thấy**, nó có thể được ghi success thay vì ignored; không nhất thiết sai, nhưng phải biết denominator mình muốn.

### 8.1. Ba lớp lỗi

**Lỗi local validation:** kiểm tra ID, quantity, URI allowlist, required fields, signature/permissions. Thực hiện **trước** khi gọi transport và trước breaker.

**Lỗi response domain:** dựa trên hợp đồng downstream, ví dụ 404 order missing hoặc 409 already paid. Có thể map exception ở tầng client với kiểu riêng rồi đặt ignore predicate; hoặc để HTTP exception đến breaker rồi map domain **sau**. Cần giữ thông tin status.

**Lỗi availability/protocol:** 5xx, network timeout, connection reset, upstream trả body không hợp lệ so với contract bắt buộc. Có thể record failure theo policy. Với protocol mismatch/serialization bug, nên tạo metric riêng để tránh che nguyên nhân.

### 8.2. Không “nuốt lỗi” thành fallback trước breaker

Sai về mặt số liệu nếu chủ ý đo 503:

~~~java
// Anti-pattern: fallback trả giá trị trước khi CB quan sát lỗi.
Supplier<OrderDto> fallbackInside = () -> {
    try {
        return callPartnerOrder();
    } catch (RuntimeException upstreamError) {
        return cachedOrder; // Breaker chỉ thấy success.
    }
};

Supplier<OrderDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, fallbackInside);
~~~

Phù hợp hơn:

~~~java
// CB thấy exception trước; fallback chỉ áp dụng ngoài cùng.
Supplier<OrderDto> raw = () -> callPartnerOrder();
Supplier<OrderDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, raw);

OrderDto result;
try {
    result = guarded.get();
} catch (RuntimeException ex) {
    result = fallbackToCachedOrderIfPermitted(ex);
}
~~~

Đoạn là **fragment** với các method/biến nghiệp vụ minh họa, không phải source class hoàn chỉnh. Fallback **không** có nghĩa thanh toán đã thực hiện thành công; chỉ nên fallback GET/cached reads khi freshness và consistency contract cho phép. Fallback error không nên che security/contract bug.

## 9. Resilience4j: cấu hình recordException và ignoreException

Resilience4j `CircuitBreakerConfig` có các cơ chế tiêu biểu:

- `recordException(Predicate<Throwable>)`: exception nào được xem là **failure**.
- `ignoreException(Predicate<Throwable>)`: exception nào bị **loại khỏi thống kê**.
- `recordResult(Predicate<Object>)`: kết quả trả về (không ném exception) nào được xem là **failure**.
- Cấu hình danh sách `recordExceptions(...)`/`ignoreExceptions(...)` cũng có thể dùng khi chính sách chỉ theo kiểu class; nên kiểm tra API/version thật.

Khi cả `ignoreException` và `recordException` cùng xuất hiện, **ignored exceptions được loại khỏi phép đo**, không phải “thành công”. Nếu một exception không ignored nhưng predicate recordException trả `false`, circuit breaker có thể ghi nhận cuộc gọi như **successful** theo semantics của Resilience4j — điều này dễ gây hiểu nhầm.

**Gợi ý:** nếu dùng custom predicates, hãy viết một **bộ phân loại rõ ràng**, có tests cho từng exception/status. Không dựa vào mặc định “mọi thrown exception là failure”, vì những lỗi hợp lệ như 404/409 cũng sẽ bị tính failure.

### 9.1. Một chính sách mẫu có chủ đích

Policy cho GET Orders trong bài:

- Input sai/OrderNotFound/BusinessConflict: **IGNORE**.
- HTTP 4xx (trừ 408): **IGNORE** cho availability breaker. `429` được thống kê riêng qua rate-limiter/quota trong policy minh họa.
- HTTP 408 và 5xx: **RECORD_FAILURE**.
- `ResourceAccessException` do I/O thực: **RECORD_FAILURE**, trừ lỗi TLS trust/cấu hình nhận diện được.
- `CallNotPermittedException`/lỗi bị chặn local: **không** quy cho upstream.
- Exception bất ngờ **bên trong HTTP-only supplier**: tạm ghi failure và phát alert phân loại, không âm thầm coi là success; sau khi có bằng chứng, chỉnh rule tường minh.

Việc coi HTTP 429 là ignored không phải chân lý chung: một đối tác quá tải toàn cụm có thể cần count 429; lựa chọn phải dựa trên contract/quota và mục đích breaker.

### 9.2. Mã Java: phân loại theo nguyên nhân và status

~~~java
import java.util.HashSet;
import java.util.Set;

import javax.net.ssl.SSLHandshakeException;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

final class InvalidOrderInputException extends RuntimeException {
    InvalidOrderInputException(String message) {
        super(message);
    }
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String message) {
        super(message);
    }
}

final class BusinessConflictException extends RuntimeException {
    BusinessConflictException(String message) {
        super(message);
    }
}

public final class OrdersFailurePolicy {
    private OrdersFailurePolicy() {}

    // Chỉ để phát hiện nhóm root cause đáng chú ý.
    // Không duyệt cause vô hạn, không phân loại bằng message string.
    private static boolean causedBy(
            Throwable error, Class<? extends Throwable> type) {
        Set<Throwable> seen = new HashSet<>();
        Throwable current = error;

        for (int depth = 0;
             current != null && depth < 12 && seen.add(current);
             depth++, current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }

    public static boolean ignoreForAvailability(Throwable error) {
        if (error instanceof InvalidOrderInputException
                || error instanceof OrderNotFoundException
                || error instanceof BusinessConflictException
                || error instanceof CallNotPermittedException) {
            return true;
        }

        // Lỗi certificate/trust config cần alert riêng,
        // nhưng không nhất thiết phản ánh downstream overload.
        if (causedBy(error, SSLHandshakeException.class)) {
            return true;
        }

        if (error instanceof RestClientResponseException http) {
            int status = http.getStatusCode().value();

            // Policy riêng cho Orders trong bài:
            // 429 thuộc metric/rate-limit riêng, 408 được ghi failure.
            return status >= 400 && status < 500 && status != 408;
        }
        return false;
    }

    public static boolean recordAvailabilityFailure(Throwable error) {
        if (ignoreForAvailability(error)) {
            return false; // Bị ignore hoàn toàn ở cấu hình bên dưới.
        }

        if (error instanceof RestClientResponseException http) {
            int status = http.getStatusCode().value();
            return status == 408 || status >= 500;
        }

        if (error instanceof ResourceAccessException) {
            return true; // Transport I/O; TLS trust đã bị ignore.
        }

        // Chỉ dùng predicate này quanh supplier HTTP rất hẹp:
        // nếu còn lỗi bất ngờ, ghi failure rồi điều tra class/stack.
        return true;
    }
}
~~~

Chính sách dùng `HashSet` chống cause cycle và giới hạn depth; không biến mọi lỗi có tên `timeout` trong message thành network failure. Thực tế, `SSLHandshakeException` có thể do server ngừng handshake hoặc lỗi certificate; **phải phân loại thêm theo môi trường**. Trong ứng dụng production, không nên mặc định ignore mọi TLS handshake error mà không alert; bài đưa ra một policy minh họa thiên về đo **availability**, tách lỗi trust/config ra dashboard khác.

**Cần phân biệt lỗi “đến từ HTTP-only supplier” với lỗi lập trình của ứng dụng.** Nếu bạn đưa xử lý tính giá, database và local validation vào cùng supplier, fallback `return true` cho exception lạ sẽ làm breaker quy sai lỗi nội bộ thành lỗi downstream. Chỉ bảo vệ phạm vi request/response decode cần đo, và đưa các kiểm tra nghiệp vụ khác ra ngoài.

### 9.3. Xây breaker với phân loại trên

~~~java
import java.time.Duration;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
        .slidingWindowType(
                CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(70.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .permittedNumberOfCallsInHalfOpenState(3)
        .ignoreException(OrdersFailurePolicy::ignoreForAvailability)
        .recordException(OrdersFailurePolicy::recordAvailabilityFailure)
        .build();

CircuitBreaker ordersBreaker =
        CircuitBreaker.of("orders-availability", cfg);
~~~

Ở đây `ignoreException` được cấu hình tường minh để 404/409/422 và input exceptions **không làm thay đổi failure rate**. `recordException` chỉ ghi các lỗi không ignored và được phân loại failure. Các lỗi **bất ngờ trong scope HTTP-only** được xử lý bảo thủ như failure kèm alert, không âm thầm làm mẫu thành công.

**Không dùng tên breaker theo Order ID/User ID**: `"orders-availability"` là tên ổn định, cardinality thấp. Nếu toàn hệ thống có nhiều đối tác, tạo breaker riêng theo **logical dependency và operation class** để một đối tác hoặc một luồng streaming không phá lưu lượng critical khác.

## 10. Ví dụ đầy đủ: Spring RestClient và Orders circuit breaker

Giả sử `GET /v1/orders/{id}` có contract:

- `200` + JSON: trả `OrderView`.
- `404`: đơn hàng không tồn tại (kết quả nghiệp vụ dự kiến).
- `400`: request sai (lỗi client).
- `503`/`504`: downstream không sẵn sàng.
- Timeout/DNS/TCP: phân loại I/O và tính failure availability trừ nhóm lỗi cấu hình đã biết.

### 10.1. Class tích hợp

~~~java
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record OrderView(String id, String status) {}

public final class OrdersGateway {
    private final RestClient restClient;
    private final CircuitBreaker breaker;

    public OrdersGateway(
            RestClient restClient, CircuitBreaker breaker) {
        this.restClient = restClient;
        this.breaker = breaker;
    }

    public OrderView getById(String id) {
        // Validation chạy TRƯỚC breaker.
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new InvalidOrderInputException(
                    "Order ID không hợp lệ");
        }

        Supplier<OrderView> httpOnly = () -> restClient.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderView.class);

        // CB chỉ bao HTTP exchange + decode response.
        return CircuitBreaker.decorateSupplier(
                breaker, httpOnly).get();
    }
}
~~~

Đoạn này cần class `InvalidOrderInputException` và `OrdersFailurePolicy` như phần trước. Với Spring RestClient default status handling, HTTP 404/503 thường trở thành subtype tương ứng của `RestClientResponseException`; policy dùng `getStatusCode()` để phân loại. Nếu dự án cấu hình `onStatus` hoặc `defaultStatusHandler`, hãy kiểm tra loại exception mới và giữ status/contract.

**Tại sao không bắt lỗi 404 trong supplier rồi trả null?** Nếu làm thế, breaker có thể ghi **success**; bạn đã thay đổi mẫu số thống kê. Trong thiết kế này, 404 được ném ra và **ignored**. Tầng domain phía ngoài có thể đổi 404 thành `Optional.empty()` nếu API service muốn:

~~~java
import java.util.Optional;
import org.springframework.web.client.HttpClientErrorException;

public Optional<OrderView> findOrder(
        OrdersGateway gateway, String id) {
    try {
        return Optional.ofNullable(gateway.getById(id));
    } catch (HttpClientErrorException.NotFound missing) {
        // CB phía trong đã xem 404 là ignored.
        return Optional.empty();
    }
}
~~~

Đây là fragment phương thức, cần đặt trong một class service phù hợp. **Nếu hợp đồng nói 200 luôn có body**, cần kiểm tra DTO null và tạo lỗi protocol khi response rỗng thay vì im lặng coi là không có đơn; còn ví dụ 204 hợp lệ cần nhánh riêng.

### 10.2. Không tạo một breaker object mới mỗi request

Sai:

~~~java
public OrderView get(String id) {
    CircuitBreaker fresh =
            CircuitBreaker.ofDefaults("orders-availability");
    // Mỗi lần gọi có state/window mới -> không tích lũy lỗi.
    return CircuitBreaker.decorateSupplier(
            fresh, () -> callPartner(id)).get();
}
~~~

Breaker phải **được dùng chung** theo logical dependency trong phạm vi application instance, thường là bean/registry. Nó không được tái tạo trong mỗi request vì sẽ làm mất sliding-window history. Tương tự, phải tái sử dụng `RestClient`, HTTP connection pool và metrics registry phù hợp, không tạo TCP pool mới cho mỗi invocation.

### 10.3. Cấu hình theo từng hệ thống đích

Nên có breaker riêng cho `orders` và `payments` khi hai upstream/loại lưu lượng có SLA và failure modes khác nhau. `GET Orders` có 404 normal; `POST Payments` có các lỗi nghiệp vụ từ chối, idempotency và trạng thái chưa chắc chắn sau timeout. **Một predicate dùng chung toàn ứng dụng thường quá thô**.

Nếu hai API dùng chung hostname qua gateway nhưng rủi ro khác nhau, tên breaker có thể theo `logical dependency + traffic class`, không nhất thiết theo IP. Cần có bulkhead/pool riêng nếu một loại request stream dài chiếm hết tài nguyên.

## 11. Kiểm thử chính sách bằng MockRestServiceServer

Một policy chỉ được viết trên giấy chưa đủ. Test cần chứng minh **input invalid không gửi request**, **404 không ảnh hưởng mẫu breaker**, **503 tính failure**, và **OPEN chặn request mới**.

Ví dụ sử dụng JUnit 5, `spring-test`, `spring-web` và `resilience4j-circuitbreaker` tương thích với build.

### 11.1. Test 400/404 bị ignore và 503 được record

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;

class OrdersBreakerClassificationTest {

    private static CircuitBreaker newBreaker() {
        CircuitBreakerConfig config =
                CircuitBreakerConfig.custom()
                        .slidingWindowSize(10)
                        .minimumNumberOfCalls(4)
                        .failureRateThreshold(50.0f)
                        .ignoreException(
                                OrdersFailurePolicy::ignoreForAvailability)
                        .recordException(
                                OrdersFailurePolicy::recordAvailabilityFailure)
                        .build();

        return CircuitBreaker.of("orders-test", config);
    }

    @Test
    void inputIsRejectedBeforeHttpAndBreaker() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        CircuitBreaker breaker = newBreaker();
        OrdersGateway gateway = new OrdersGateway(
                builder.build(), breaker);

        assertThrows(InvalidOrderInputException.class,
                () -> gateway.getById("!"));

        assertEquals(
                0, breaker.getMetrics().getNumberOfBufferedCalls());
        server.verify(); // Không có request đã được đăng ký.
    }

    @Test
    void ignores404ButRecords503() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders/A-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.NOT_FOUND));

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders/A-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

        CircuitBreaker breaker = newBreaker();
        OrdersGateway gateway = new OrdersGateway(
                builder.build(), breaker);

        assertThrows(HttpClientErrorException.NotFound.class,
                () -> gateway.getById("A-42"));

        // 404 thuộc exception ignored: không là sample.
        assertEquals(
                0, breaker.getMetrics().getNumberOfBufferedCalls());

        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> gateway.getById("A-42"));

        assertEquals(
                1, breaker.getMetrics().getNumberOfFailedCalls());
        assertEquals(
                1, breaker.getMetrics().getNumberOfBufferedCalls());

        server.verify(); // Đúng hai HTTP requests theo expectations.
    }
}
~~~

**Giải thích:** HTTP client đã nhận status 404/503 thật ở tầng Spring Test; breaker được bọc quanh đúng method HTTP. Test không suy từ exception type riêng lẻ mà còn kiểm tra **counters**. `MockRestServiceServer` kiểm tra Spring request specification nhưng **không** mô phỏng TCP/TLS/pool thực: để kiểm tra network errors cần HTTP server loopback hoặc test proxy.

Các subtype `HttpClientErrorException.NotFound` và `HttpServerErrorException.ServiceUnavailable` tương ứng cách Spring default mapping; nếu client có custom `onStatus`, exception class có thể khác. Tạo expectation trước khi phát request; không gắn mock server vào một builder khác sau khi đã build client.

### 11.2. Test CLOSED → OPEN: không gửi HTTP khi đã OPEN

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;

class OrdersBreakerOpenTest {

    @Test
    void opensAfterTwoFailuresOutOfFourMeasuredCalls() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        String endpoint =
                "https://api.partner.example/v1/orders/A-42";

        server.expect(requestTo(endpoint))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(endpoint))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(endpoint))
                .andRespond(withSuccess(
                        "{\"id\":\"A-42\",\"status\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));
        server.expect(requestTo(endpoint))
                .andRespond(withSuccess(
                        "{\"id\":\"A-42\",\"status\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));

        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .failureRateThreshold(50.0f)
                .ignoreException(
                        OrdersFailurePolicy::ignoreForAvailability)
                .recordException(
                        OrdersFailurePolicy::recordAvailabilityFailure)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of(
                "orders-open-test", config);
        OrdersGateway gateway = new OrdersGateway(
                builder.build(), breaker);

        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> gateway.getById("A-42"));
        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> gateway.getById("A-42"));

        assertEquals("PAID", gateway.getById("A-42").status());
        assertEquals("PAID", gateway.getById("A-42").status());

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        // Không đăng ký response thứ năm: nếu HTTP được gửi sẽ là lỗi.
        assertThrows(CallNotPermittedException.class,
                () -> gateway.getById("A-42"));

        assertEquals(
                1, breaker.getMetrics().getNumberOfNotPermittedCalls());
        server.verify(); // Chỉ bốn requests thật qua mock transport.
    }
}
~~~

Trong test này, khi đã có bốn samples, hai trong số đó thất bại (50%), breaker OPEN. Lời gọi thứ năm bị `CallNotPermittedException` **ngay tại client**: không tạo request đến server. `CallNotPermittedException` bản thân nó không chứng minh một HTTP response mới bị lỗi.

**Không chọn ngưỡng nhỏ như 4/50% chỉ vì test chạy dễ.** Production cần sample size, SLO, traffic distribution, wait duration/half-open probes và dashboard phù hợp.

## 12. WebClient: status mapping, reactive errors và vị trí operator

Spring WebClient `retrieve()` mặc định ánh xạ HTTP 4xx/5xx thành `WebClientResponseException`. Khi dùng `exchangeToMono`/`exchangeToFlux`, callback **tự quyết định** status nào thành error hoặc result. Vì vậy breaker có thể quan sát hai dạng khác nhau chỉ vì thứ tự operator thay đổi.

### 12.1. Ví dụ WebClient + Reactor CircuitBreakerOperator

Để dùng adapter reactive của Resilience4j, dependency test/runtime cần có module **`resilience4j-reactor`** tương thích với Resilience4j core.

~~~java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;

Mono<OrderView> order = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(OrderView.class)
        // CB quan sát exception HTTP trước khi business mapping.
        .transformDeferred(CircuitBreakerOperator.of(ordersBreaker))
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                notFound -> Mono.empty());
~~~

Ở đây `onErrorResume(NotFound → Mono.empty())` **nằm ngoài** breaker. Nếu predicate đã cấu hình ignore HTTP 404, breaker loại 404 khỏi mẫu; caller vẫn nhận `Mono.empty()`. Nếu chuyển `onErrorResume` **lên trước** `transformDeferred`, breaker thường thấy `onComplete` thành công, dẫn tới một sample success thay vì ignored.

**Lưu ý:** `OrdersFailurePolicy` ở phần trước phân loại **Spring RestClient** exceptions, chưa tự phân loại `WebClientResponseException`. Cho WebClient, phải dùng một **predicate cùng semantics nhưng đúng exception type**:

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.reactive.function.client.WebClientRequestException;

static boolean ignoreWebError(Throwable error) {
    if (error instanceof WebClientResponseException response) {
        int code = response.getStatusCode().value();
        return code >= 400 && code < 500 && code != 408;
    }
    return error instanceof InvalidOrderInputException
            || error instanceof OrderNotFoundException;
}

static boolean recordWebError(Throwable error) {
    if (ignoreWebError(error)) {
        return false;
    }
    if (error instanceof WebClientResponseException response) {
        return response.getStatusCode().value() == 408
                || response.getStatusCode().is5xxServerError();
    }
    if (error instanceof WebClientRequestException) {
        return true;
    }
    // Fallback bảo thủ chỉ khi source được giới hạn HTTP-only.
    return true;
}
~~~

Đây là **hai static methods minh họa** cần đặt trong class policy Java, không phải top-level methods hợp lệ của Java 17. Tạo một `CircuitBreakerConfig` riêng với `ignoreException(...)/recordException(...)` tương ứng rồi áp dụng `CircuitBreakerOperator`; không dùng nhầm RestClient classifier cho WebClient.

### 12.2. exchangeToMono khác retrieve

~~~java
Mono<OrderView> custom = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .then(Mono.<OrderView>empty());
            }

            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }

            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        });
~~~

Ở ví dụ này, 404 đã được chuyển thành **empty success** trước khi breaker bên ngoài quan sát. Nếu yêu cầu 404 phải là **ignored exception** thay vì success, hãy cho nó đi qua dưới dạng typed error tới breakpoint đo lường rồi chuyển thành empty **sau breaker**. Không giữ raw `ClientResponse` ra ngoài callback rồi decode body sau, vì response body sẽ được xử lý/release theo lifecycle của callback.

### 12.3. Cancellation và timeout

`Mono.timeout(...)` thường phát `TimeoutException` xuống subscriber và cancel upstream; nhưng **circuit breaker đo gì** tùy thứ tự:

~~~java
// Breaker bên trong timeout:
// timeout bên ngoài có thể hủy nguồn trước khi breaker nhận terminal error.
Mono<OrderView> outerTimeout = source
        .transformDeferred(CircuitBreakerOperator.of(breaker))
        .timeout(java.time.Duration.ofSeconds(2));

// Timeout bên trong breaker:
// breaker có thể quan sát TimeoutException như một error.
Mono<OrderView> measuredTimeout = source
        .timeout(java.time.Duration.ofSeconds(2))
        .transformDeferred(CircuitBreakerOperator.of(breaker));
~~~

`source` là `Mono<OrderView>` từ WebClient, `breaker` là circuit breaker được cấu hình. Đây là **mảnh code minh họa thứ tự operator**, không phải một công thức hoàn chỉnh cho mọi timeout. Điều kiện loại timeout vào breaker phải gắn với upstream availability; timeout vì **caller tự đặt quá thấp** hoặc **local event loop bị block** có thể là lỗi vận hành của chính client.

Hủy reactive subscription hay timeout phía client **không tự rollback** giao dịch đã commit phía server, đặc biệt với POST/PATCH. Nếu có side effect, thêm idempotency/reconciliation.

## 13. Resilience4j recordResult: khi API không ném exception

Không phải mọi HTTP API đều ném exception cho status lỗi. JDK `HttpClient.send(...)` thường trả `HttpResponse<T>` có `statusCode()` ngay cả với 404/503. OkHttp trả `Response.code()`. Một HTTP facade có thể trả `PartnerReply(status, body)` cho tất cả status.

Nếu breaker chỉ nhìn thrown exceptions, nó sẽ xem response `503` là **success** dù upstream không khỏe. Khi đó có thể dùng `recordResult`:

~~~java
record PartnerReply(int httpStatus, String body) {}

CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .recordResult(value ->
                value instanceof PartnerReply reply
                && (reply.httpStatus() == 408
                    || reply.httpStatus() >= 500))
        .build();
~~~

`recordResult` nhận kết quả bình thường của lời gọi đã được cho phép; nếu predicate trả true, breaker ghi failure theo cấu hình. Nó **không đọc lại response body**, không biến result thành exception cho caller và không tự retry. Với 404/409/422 được trả bình thường, chúng sẽ thường được đếm success nếu predicate không match — khác với **ignored exception**. Nếu muốn loại những kết quả nghiệp vụ ấy khỏi mẫu, cần thiết kế cách truyền tín hiệu/ignore tương ứng, chứ không thể nghĩ `recordResult(false)` nghĩa là ignore.

### 13.1. JDK HttpClient cần kiểm tra status như giá trị

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

int code = response.statusCode();
if (code == 503) {
    // Đây là HTTP response bình thường về mặt API JDK,
    // không mặc nhiên là exception.
}
~~~

Đoạn cần `client`/`request` đã định nghĩa; không dùng riêng như một chương trình đầy đủ. Chọn hoặc **recordResult trên DTO chứa status**, hoặc **map status thành exception có status** trước breaker. Đừng vừa recordResult 503 vừa tự ném một lần nữa ở cùng scope làm khó hiểu metric.

### 13.2. Feign ErrorDecoder có thể thay đổi loại exception

Feign `ErrorDecoder` chuyển HTTP response thành Java exception; `FeignException` giữ status trong nhiều phiên bản. Một decoder custom có thể biến 404 thành `OrderNotFoundException`. Khi đó classifier cần biết kiểu exception nghiệp vụ hoặc giữ metadata status, không chỉ tìm `FeignException`.

Spring Cloud OpenFeign có cấu hình `Retryer.NEVER_RETRY` làm mặc định ở các nhánh thông dụng; **retryer** và **circuit breaker** là hai cơ chế khác nhau. Breaker không tự thử lại một request; retry có thể khiến một logical operation đi qua breaker nhiều lần.

## 14. Thứ tự CircuitBreaker, Retry và Fallback làm đổi số liệu

Giả sử một GET thất bại 503 hai lần rồi thành công ở attempt thứ ba.

### 14.1. CircuitBreaker bên trong Retry

~~~java
Supplier<OrderView> eachAttemptThroughBreaker =
        Retry.decorateSupplier(
                retry,
                CircuitBreaker.decorateSupplier(
                        breaker, rawHttpGet));
~~~

Nếu retry cho phép, **mỗi attempt** đi qua breaker. Breaker có thể ghi hai failures và một success; nếu nó mở giữa các lần thử, attempt kế tiếp có thể bị `CallNotPermittedException`. Filter retry phải **không retry** các exception bị breaker từ chối.

### 14.2. CircuitBreaker bên ngoài Retry

~~~java
Supplier<OrderView> wholeSequenceThroughBreaker =
        CircuitBreaker.decorateSupplier(
                breaker,
                Retry.decorateSupplier(retry, rawHttpGet));
~~~

Breaker quan sát **kết quả cuối của cả chuỗi**. Nếu attempt thứ ba thành công, breaker có thể ghi **một success** và không thấy hai lỗi 503 bên trong. Duration được đo có thể bao gồm attempts và backoff, nên slow-call rate có thể tăng.

| Vị trí | Breaker quan sát | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **CB trong Retry** | Mỗi attempt được bao bởi CB | Phát hiện lỗi upstream theo attempts | CB có thể mở giữa chuỗi; cần filter `CallNotPermittedException` |
| **CB ngoài Retry** | Kết quả của logical operation qua Retry | Đo tỷ lệ call cuối thành công/thất bại | Có thể che các lỗi 503 trung gian; duration chứa backoff |
| **Fallback trước CB** | Giá trị fallback | Có thể che hoàn toàn outage | Không phù hợp nếu muốn CB phát hiện 503 |
| **Fallback sau CB** | Raw failure được quan sát | CB thống kê đúng, caller có kết quả dự phòng khi hợp lệ | Cần chú thích fallback không phải upstream success |

Mục tiêu là quyết định **circuit breaker đang đo sức khỏe HTTP attempts hay chất lượng toàn nghiệp vụ**, rồi cấu hình nhất quán. Với upstream availability, nhiều hệ thống muốn CB thấy **mỗi attempt thực**, còn một số kiến trúc đặt CB ngoài Retry có lý do riêng nhưng phải bổ sung metrics retry-level.

### 14.3. Spring Retry, Resilience4j và Feign có thể chồng nhau

Nếu Spring Retry cho 3 attempts, Feign Retryer cho 2 attempts mỗi lần và transport tự hồi phục thêm một lượt, số physical HTTP exchanges trong trường hợp xấu **có thể nhân lên**. Circuit breaker đặt sai tầng sẽ **đếm thiếu hoặc đếm dư** tỷ lệ failures.

Hãy đặt **một tổng attempt/deadline budget**, biết tất cả retry layers đang bật và đo server request count. Đừng retry `CallNotPermittedException` vô hạn: breaker OPEN là tín hiệu **ngừng gửi** chứ không phải “thử lại ngay”.

## 15. RateLimiter và Bulkhead: tránh tính lỗi cục bộ thành lỗi upstream

Một hệ thống có 20 concurrent calls chờ Payments. Nếu **bulkhead** từ chối call thứ 21, upstream chưa chắc nhận request mới; đó không phải bằng chứng Payments bị outage. Tương tự, **rate limiter** có thể từ chối vì ứng dụng vượt quota mà không đụng HTTP socket.

### 15.1. Cách tổ chức hợp lý

~~~mermaid
flowchart TD
    A["Validation / authentication của caller"] --> B["RateLimiter per-upstream"]
    B --> C["Bulkhead per-upstream"]
    C --> D["CircuitBreaker per-upstream"]
    D --> E["HTTP client/pool"]
    E --> F["Server đích"]
    B -- "reject" --> G["Local rate limit: metric riêng"]
    C -- "reject" --> H["Local bulkhead full: metric riêng"]
    D -- "OPEN" --> I["CallNotPermitted: không gửi HTTP"]
~~~

Đây là **một** cấu trúc có thể dùng, không phải thứ tự bắt buộc cho mọi application. Nếu Retry nằm trong RateLimiter hoặc Bulkhead, phải xét từng attempt có cần permit mới không và permit được giữ trong backoff bao lâu.

**Điều quan trọng:** tránh để một breaker của Orders bị mở chỉ vì **rate limiter/bulkhead của Payments hoặc pool chung** bị quá tải. Cần cô lập theo logical upstream và theo critical traffic class.

### 15.2. Connection pool acquire timeout có phải lỗi upstream không?

Không nhất thiết. Pool có thể đầy vì:

- `maxConnections` quá thấp so với QPS.
- Response body/stream bị giữ không đóng.
- Caller tạo nhiều parallel requests không giới hạn.
- Upstream thực sự chậm khiến connections giữ lâu.
- Retry storm làm pending queue phình to.

Nếu nguyên nhân là local pool leak, ghi mọi `pool acquire timeout` là lỗi upstream có thể mở breaker che bug. Hãy theo dõi `active/leased/idle/pending`, pool wait, response latency và phase của timeout; sau đó quyết định chính sách count/ignore cụ thể. Trong một số hệ thống, mở breaker khi pool bão hòa vẫn có thể giúp load shedding, nhưng nên gọi đó là **bảo vệ capacity** thay vì chẩn đoán upstream outage.

## 16. Khi nào lỗi HTTP 200 nên tính failure?

Một số đối tác trả status HTTP 200 cho mọi response, nhưng payload có `resultCode`:

~~~json
{"resultCode":"OUT_OF_STOCK","message":"Không còn hàng"}
~~~

~~~json
{"resultCode":"REMOTE_DATABASE_UNAVAILABLE","message":"Backend lỗi"}
~~~

Hai response đều 200 về mặt giao thức nhưng:

- `OUT_OF_STOCK`: **quyết định nghiệp vụ**; không tính availability failure.
- `REMOTE_DATABASE_UNAVAILABLE`: có thể là **sự cố thực** và cần count failure theo contract.

Một façade có thể chuẩn hóa kết quả:

~~~java
record PartnerResult(String resultCode, String message) {}

CircuitBreakerConfig cfg = CircuitBreakerConfig.custom()
        .recordResult(value ->
                value instanceof PartnerResult result
                && "REMOTE_DATABASE_UNAVAILABLE"
                        .equals(result.resultCode()))
        .build();
~~~

Trong production, không chỉ so sánh message text: dùng **stable error code theo hợp đồng**, versioned schema và có alert khi gặp mã lạ. Đừng coi mọi `resultCode != SUCCESS` là upstream outage; điều đó sẽ tính cả lỗi thiếu tiền, hết hàng hay dữ liệu nhập sai.

### 16.1. Decode lỗi schema có nên count?

Nếu server trả 200 nhưng body JSON không đúng schema bắt buộc, client không thể phục vụ người dùng. Tùy mục đích breaker:

- Có thể tính là **upstream protocol failure** để chặn flood requests lặp lỗi.
- Có thể phân loại thành **incompatibility/configuration bug** và alert riêng, nếu mở breaker không giúp phục hồi.
- Không nên im lặng chuyển lỗi decode thành `Mono.empty()` hoặc `null` khiến CB ghi success mà hệ thống không phát hiện.

Giải pháp là xác định **error taxonomy** rõ ràng: `UPSTREAM_UNAVAILABLE`, `UPSTREAM_PROTOCOL_ERROR`, `CALLER_INPUT_INVALID`, `BUSINESS_REJECTED`, `LOCAL_RESOURCE_EXHAUSTED`.

## 17. Quan sát event và metrics của circuit breaker

Một circuit breaker có thể cung cấp:

- Trạng thái `CLOSED/OPEN/HALF_OPEN` theo thời gian.
- Failure rate và slow-call rate.
- Số buffered calls, failed calls, successful calls.
- Not-permitted calls.
- Event `onError`, `onSuccess`, `onIgnoredError`, `onStateTransition`.
- Latency của các calls đã được đo.

Ví dụ đăng ký event listener:

~~~java
ordersBreaker.getEventPublisher()
        .onStateTransition(event ->
                System.out.println("CB state: " + event))
        .onIgnoredError(event ->
                System.out.println("CB ignored an error"))
        .onError(event ->
                System.out.println("CB recorded a failure"));
~~~

Đoạn minh họa không log exception message/body, tránh lộ token hoặc PII. Event listeners nên nhẹ và non-blocking; đừng thực hiện network call dài bên trong callback metrics.

### 17.1. Một dashboard cần cả error groups ngoài breaker

| Metric | Câu hỏi trả lời | Ý nghĩa khi tăng |
| --- | --- | --- |
| `http.client.status.4xx` | Có nhiều lỗi client/business không? | Input/contract/quota có vấn đề |
| `http.client.status.5xx` | Upstream có lỗi server không? | Cần kiểm tra dependency |
| `cb.failure.rate` | Tỷ lệ lỗi trong mẫu breaker | Có thể dẫn đến OPEN |
| `cb.slow.call.rate` | Nhiều call quá chậm không? | Có thể OPEN dù status 200 |
| `cb.ignored.calls` | Bao nhiêu lỗi bị loại khỏi mẫu? | Phát hiện 404/401 nhiều dù breaker CLOSED |
| `cb.not.permitted` | Bao nhiêu call bị breaker từ chối? | Downstream đã được load shed |
| `bulkhead.rejected` | Có thiếu concurrency permits không? | Local capacity hoặc upstream chậm |
| `ratelimiter.rejected` | Có vượt quota không? | Policy traffic |
| `pool.pending` | Chờ connection nhiều không? | Pool saturation/body leak/downstream chậm |
| `retry.attempts` | Bao nhiêu attempts tới upstream? | Retry amplification |
| `business.reject.count` | Từ chối nghiệp vụ bao nhiêu? | Quy tắc/business outcome, không phải availability |
| `outcome.unknown` | POST mất kết quả do timeout? | Cần idempotency/reconciliation |

Tên metric là **minh họa**, không khẳng định tất cả đã được library tạo sẵn. Với Micrometer/Resilience4j, meter names và tags phụ thuộc phiên bản/integration. Cần xác minh dashboard đang thu từ đúng bean/registry.

**Labels nên có cardinality thấp:** `downstream=orders`, `operation=get-order`, `method=GET`, `status_class=5xx`, `exception_class=...`. Không dùng user ID, order ID, raw URL, access token hoặc idempotency key làm tag.

### 17.2. Breaker OPEN không thay thế incident diagnostics

Breaker OPEN là **tác động bảo vệ**, không phải nguyên nhân gốc. Cần phân biệt:

- 503 do upstream rolling restart hay database outage.
- 401 do credential hết hạn.
- 429 do quota riêng tenant.
- Client pool cạn vì quên đóng response.
- TLS truststore sai sau deploy.
- Slow call tăng do streaming bị dùng chung breaker với GET ngắn.

Nếu chỉ ghi “circuit breaker open”, kỹ sư có thể tăng retry hoặc pool vô tội vạ, làm sự cố nặng hơn.

## 18. Sự khác biệt giữa “business error” và “đúng trả lỗi HTTP”

Một response 4xx theo HTTP là một lỗi từ góc nhìn giao thức/điều kiện của request, nhưng **không mặc nhiên là failure availability**. Ví dụ:

- `400` vì ID không hợp lệ: ứng dụng client có lỗi input.
- `404` vì đơn không tồn tại: hợp đồng tìm kiếm có thể xem đây là kết quả bình thường.
- `409` vì trạng thái đã thay đổi: optimistic concurrency hoạt động đúng.
- `422` vì quy tắc nghiệp vụ không cho tạo đơn: server đang bảo vệ invariant.
- `401` vì token hết hạn: lỗi xác thực/refresh, không phải server downtime.

Một số status 4xx có thể phản ánh **vi phạm contract của ứng dụng** và cần cảnh báo mức cao. “Ignore trong CB” không có nghĩa “không giám sát” hoặc “không xử lý”.

### 18.1. Fallback theo nghiệp vụ chứ không phải exception catch-all

Chỉ dùng fallback nếu hợp đồng cho phép:

| Trường hợp | Fallback hợp lý? | Cảnh báo |
| --- | --- | --- |
| GET catalog/cache chấp nhận stale | Có thể dùng cached result có hạn | Ghi `stale=true`/tuổi dữ liệu |
| GET 404 order missing | Có thể trả empty theo contract | Không biến thành đơn giả |
| POST thanh toán timeout | **Không trả fake success** | Kết quả chưa chắc chắn, cần đối soát |
| 401/403 | Không tự dùng stale credential | Sửa quyền/refresh token có kiểm soát |
| 429 | Có thể defer/rate limit | Respect Retry-After, không retry ngay |
| Circuit breaker OPEN với read-only health | Có thể dùng snapshot/503 phù hợp | Không che rằng dependency đang bị chặn |
| Decoder schema mismatch | Thường không | Không dùng fallback để che lỗi tích hợp nghiêm trọng |

Một method `recover(Exception e)` không phân biệt nguyên nhân có thể biến tất cả lỗi — kể cả bug ứng dụng và lỗi bảo mật — thành dữ liệu thành công giả.

## 19. Kiểm thử mạng thật: MockWebServer và status/timeout

`MockRestServiceServer` kiểm tra request specs và mapping Spring; muốn đánh giá lỗi I/O/cancellation/connections trên socket, dùng **MockWebServer** hoặc HTTP server cục bộ có kịch bản lỗi. Ví dụ sau sử dụng MockWebServer 4.12.x (package `okhttp3.mockwebserver`), Spring RestClient và JUnit 5.

### 19.1. Test response 503 từ HTTP socket

~~~java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.HttpServerErrorException;

class OrdersBreakerHttpIntegrationTest {

    @Test
    void recordsReal503FromLoopbackServer() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Content-Type", "text/plain")
                    .setBody("temporarily unavailable"));

            var config =
                    io.github.resilience4j.circuitbreaker
                            .CircuitBreakerConfig.custom()
                            .slidingWindowSize(4)
                            .minimumNumberOfCalls(4)
                            .failureRateThreshold(50.0f)
                            .ignoreException(
                                    OrdersFailurePolicy::ignoreForAvailability)
                            .recordException(
                                    OrdersFailurePolicy::recordAvailabilityFailure)
                            .build();

            var breaker =
                    io.github.resilience4j.circuitbreaker
                            .CircuitBreaker.of("orders-http-test", config);

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            OrdersGateway gateway =
                    new OrdersGateway(client, breaker);

            assertThrows(
                    HttpServerErrorException.ServiceUnavailable.class,
                    () -> gateway.getById("A-42"));

            assertEquals(1, server.getRequestCount());
            assertEquals(
                    1, breaker.getMetrics().getNumberOfFailedCalls());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test khẳng định 503 **đến từ server thật** (loopback socket) và breaker ghi một failure. Không cần giả định 503 sẽ được retry; `OrdersGateway` trong bài không gắn retry. Nếu HTTP engine đang có retry tự động, request count có thể khác — phải khóa chính sách transport trong production/integration tests.

### 19.2. Test timeout: số lỗi và điểm thất bại

Dùng `MockResponse.setHeadersDelay(...)` hoặc `setBodyDelay(...)` để mô phỏng server trả chậm, cấu hình HTTP engine timeout thích hợp rồi xem:

1. Client exception là loại network/timeout nào.
2. Breaker ghi failure hay ignore theo predicate.
3. Server đã nhận request chưa (`getRequestCount()`).
4. Body/connection có được dọn sau lỗi không.
5. Có retry ở transport/service ngoài breaker không.

**Không dùng chỉ thời gian `Thread.sleep` nhỏ và assertion tuyệt đối theo mili-giây**. Dùng khoảng cách timeout/delay đủ lớn, đồng bộ hóa bằng latch khi cần và timeout giới hạn riêng cho chính test để tránh flaky.

### 19.3. Test 429 có quota riêng

Với policy minh họa, HTTP 429 bị ignore khỏi availability metrics. Viết test 429 và xác nhận:

- Caller vẫn nhận status exception hoặc rate-limit response.
- Breaker metrics **không** tăng failed calls/buffered calls do status này.
- RateLimiter/quota metric riêng tăng.
- Không retry ngay nếu có `Retry-After`.
- Một tenant bị 429 không khiến toàn bộ downstream breaker OPEN ngoài ý muốn.

Nếu quyết định policy khác (429 phản ánh overload toàn server), chỉnh predicate và **tên/ý nghĩa metric** tương ứng; không để test thành công nhờ tình cờ bị mapping trước breaker.

## 20. Cảnh báo về slow-call measurement, timeout và cancellation

Các thành phần resilience có thể thấy tín hiệu khác nhau khi dùng reactive/callback APIs:

- **TimeLimiter** có thể báo timeout cho caller trong khi task/network operation vẫn tiếp tục nếu không có hủy hiệu quả.
- **CircuitBreaker bên ngoài TimeLimiter** có thể ghi timeout error; nếu ở bên trong, có thể chỉ thấy upstream cancellation hoặc không thấy terminal error theo semantics decorator.
- **CircuitBreaker bên ngoài Retry** thấy thời gian gồm nhiều attempts; bên trong Retry thấy từng attempt.
- **Response body streaming** có thể kéo dài rất lâu: slow-call threshold cho GET JSON không phù hợp với SSE.
- **HTTP/2 stream cancellation** không đồng nghĩa server-side transaction rollback.
- Một POST đã commit nhưng mất response **không được retry mù**, kể cả khi breaker ghi một network failure.

Khi muốn đo **availability của HTTP call**, chọn một ranh giới có thể quan sát completion/error và tránh cancellation làm mẫu biến mất không được giải thích. Kết hợp metrics phía server theo correlation ID để biết side effect đã xảy ra hay chưa.

## 21. Phân biệt breaker threshold với chính sách retry

Circuit breaker **không chủ động gửi lại** request. Retry **không tự đo tỷ lệ lỗi để từ chối lâu dài**. Cả hai cần phối hợp:

| Cơ chế | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Retry | Lỗi này có đáng thử thêm **một lần trong budget** không? | GET nhận 503, còn 2 giây deadline |
| Circuit breaker | Có nên **tiếp tục cho phép các calls mới** vào upstream đang lỗi không? | 10 calls gần nhất có 60% 503 |
| Bulkhead | Có bao nhiêu calls được chạy đồng thời? | Orders tối đa 12 in-flight |
| RateLimiter | Có bao nhiêu attempts được phép mỗi giây? | Payments tối đa 50 req/s |
| Timeout/deadline | Cần dừng chờ khi nào? | Whole operation tối đa 3 giây |
| Fallback | Có kết quả dự phòng nào hợp lệ về nghiệp vụ? | Cached read, không phải fake payment success |
| Reconciliation | Sau timeout POST, làm sao xác nhận kết quả thật? | Query theo idempotency key |

**Một circuit breaker đúng cũng không làm POST trở nên idempotent**. Khi upstream lỗi 503 hoặc client timeout sau khi gửi body, request có thể đã được server xử lý; idempotency key/transaction status là yêu cầu của hợp đồng nghiệp vụ.

Ví dụ với `POST /v1/payments`, client có thể gửi header `Idempotency-Key: payment-order-A42-v1` **chỉ khi phía server có contract chống trùng thực sự**. Nếu response bị mất sau khi gửi request, breaker có thể ghi một lỗi I/O, trong khi caller nên lưu kết quả nghiệp vụ là `PENDING_VERIFICATION` hoặc `OUTCOME_UNKNOWN`, rồi truy vấn trạng thái giao dịch theo operation ID trước khi cân nhắc retry. Không tạo idempotency key mới cho mỗi attempt của cùng thao tác và không suy ra server đã rollback chỉ vì breaker ghi failure.

## 22. Bảng quyết định thực hành: nhóm nào tính vào breaker?

Giả sử có hai upstream: **Orders** (tra cứu) và **Payments** (ghi giao dịch). Chính sách ví dụ:

| Tình huống | Orders GET availability breaker | Payments POST availability breaker | Giải thích |
| --- | --- | --- | --- |
| Input ID invalid trước HTTP | Không đi qua breaker | Không đi qua breaker | Caller validation |
| GET order 404 | Ignore | Không áp dụng | Kết quả nghiệp vụ bình thường |
| POST insufficient funds (200 + code) | Không áp dụng | Không record failure | Payment business declined |
| HTTP 400/422 | Ignore + alert contract khi nhiều | Ignore + alert contract khi nhiều | Request/business rules |
| HTTP 409 conflict | Ignore theo contract | Ignore theo idempotency/concurrency contract | Không phải outage mặc định |
| HTTP 401/403 | Ignore + security alert | Ignore + security alert | Credential/permission |
| HTTP 429 | Ignore + rate-limit metrics | Ignore/rate-limit; đánh giá riêng | Quota vs upstream overload |
| HTTP 500 | Record (trừ exception hợp đồng đặc biệt) | Record nhưng **không retry mù** | Availability vs retry là hai quyết định khác |
| HTTP 502/503/504 | Record | Record, business outcome có thể unknown | Downstream/gateway |
| Connect refused | Record | Record, cần phân tích điểm gửi request | Network/availability |
| Read timeout sau POST body | Không áp dụng | Record lỗi call, outcome **UNKNOWN** | CB classification không xác nhận business failure |
| SSL truststore sai | Metric/alert riêng, ignore theo policy | Metric/alert riêng | Lỗi cấu hình/bảo mật |
| Local pool acquire timeout | Điều tra và phân loại riêng | Điều tra và phân loại riêng | Có thể local saturation |
| Circuit breaker OPEN | Not permitted, không gửi HTTP | Not permitted, không gửi HTTP | Cơ chế bảo vệ, không phải server failure mới |
| Bulkhead rejected | Metric riêng | Metric riêng | Client concurrency |
| Downstream 200 nhưng body schema sai | Có thể record protocol failure | Có thể record, không fake success | Contract mismatch cần alert |

Đừng chỉ dựa vào bảng để thiết lập chính sách trên môi trường thật. Tài liệu API downstream, topology proxy, loại timeout, nhánh hạ tầng và định nghĩa SLO phải được đối chiếu. Bảng là **khung quyết định**, không phải phân loại “cứng” cho mọi tổ chức.

## 23. Những sai lầm thường gặp

**“Mọi exception đều là lỗi downstream.”** Không. Validation, domain conflict, circuit-open và pool cạn đều có thể ném exception.

**“4xx thì luôn tính success trong breaker.”** Không. 404 trên endpoint bắt buộc có thể phản ánh deployment/route lỗi; 429 có thể báo overload. Hợp đồng quyết định.

**“404 ignored cũng làm failure rate giảm.”** Không. Ignored exception không tăng mẫu số success; success và ignored là hai lựa chọn khác nhau.

**“ignoreException nghĩa exception bị nuốt.”** Không. Caller vẫn nhận exception; chỉ metrics breaker loại nó khỏi tỷ lệ.

**“recordException trả false nghĩa ignore.”** Không hẳn. Với Resilience4j, một exception không ignored nhưng record predicate false có thể được ghi là **success**. Muốn loại khỏi phép đo, dùng `ignoreException`.

**“Không cần validate input trước CB.”** Sai. Dữ liệu sai liên tục có thể mở breaker của một upstream khỏe.

**“RestClient trả 503 rồi ném exception nghĩa đã retry.”** Không. Status mapping khác cơ chế retry.

**“WebClient.exchangeToMono sẽ tự ném mọi 5xx.”** Không. Callback phải xử lý status; nếu trả Mono.empty thì breaker có thể ghi success.

**“Một HTTP 200 luôn là nghiệp vụ thành công.”** Không. API có thể dùng envelope result codes, ví dụ thanh toán bị từ chối.

**“Rate limiter rejected chứng minh server đang không khỏe.”** Không. Request có thể chưa hề ra mạng.

**“Circuit breaker OPEN là thêm một lỗi 503 từ server.”** Không. OPEN thường từ chối tại client với `CallNotPermittedException`.

**“Circuit breaker giới hạn concurrency.”** Không. Đó là nhiệm vụ của Bulkhead/pool, dù OPEN có tác dụng từ chối.

**“Vị trí Retry/CircuitBreaker không ảnh hưởng metric.”** Sai. Một bên đo từng attempt, một bên đo logical operation và cả backoff.

**“Fallback luôn an toàn.”** Không. Đặc biệt không biến payment timeout thành fake success.

**“Timeout chứng minh server không commit POST.”** Không. Client ngừng chờ và server side effect có vòng đời khác nhau.

**“Gắn breaker theo từng user/Order ID sẽ cô lập tốt hơn.”** Thường gây bùng nổ số breaker/metrics, mất đủ mẫu và tăng cardinality.

**“Chỉ cần test config object.”** Không. Phải test behavior, status mapping, call counts và trạng thái OPEN.

**“Tăng failure threshold sẽ sửa mọi false opening.”** Không. Trước hết phải phân loại lỗi đúng; tăng threshold có thể che outage thật.

## 24. Checklist trước khi triển khai

- [ ] Xác định **logical upstream** và operation class của từng breaker.
- [ ] Validate input/caller authorization **trước** circuit breaker.
- [ ] Viết taxonomy cho caller input, domain outcome, upstream availability, local infrastructure.
- [ ] Với mỗi HTTP status/exception, chỉ rõ **RECORD / IGNORE / SUCCESS / HANDLE_SEPARATELY**.
- [ ] Quy định 404, 409, 422 theo từng endpoint contract.
- [ ] Quy định 429 theo quota vs overload và metric/rate limiter riêng.
- [ ] Không ghi 401/403 vào availability breaker một cách vô thức; vẫn alert credentials.
- [ ] Phân loại timeout theo pool acquire, TCP connect, read/response, whole operation.
- [ ] Kiểm tra lỗi TLS trust/config, proxy và cancellation.
- [ ] Dùng `ignoreException` để loại ngoại lệ không thuộc mẫu đo, không dùng `recordException(false)` thay thế tùy tiện.
- [ ] Nếu client trả status làm giá trị, dùng `recordResult` hoặc map thành typed error đúng cách.
- [ ] Xác định CB nằm trong hay ngoài Retry/TimeLimiter/Fallback và tài nguyên được tính mỗi attempt.
- [ ] Cấu hình sliding window/minimum calls, failure/slow thresholds theo traffic/SLO thật.
- [ ] Cấu hình wait duration/HALF_OPEN probes và timeout cho các probes.
- [ ] Không retry `CallNotPermittedException` hoặc BulkheadFullException ngay vô hạn.
- [ ] Có max attempts/deadline, backoff/jitter, `Retry-After` và idempotency.
- [ ] Có riêng concurrency Bulkhead/rate limit/connection pool budgets theo upstream.
- [ ] HTTP response body/stream được đọc/đóng/release đúng, kể cả khi lỗi/hủy.
- [ ] Metrics theo dependency/URI template, không theo user/order/token.
- [ ] Có test input invalid không gửi HTTP và không ghi breaker sample.
- [ ] Có test 404 ignored, 503 recorded, 200 success và breaker OPEN từ chối.
- [ ] Có test 429/401 và TLS/pool saturation theo policy.
- [ ] Có test HTTP loopback cho timeout và HTTP 503 thật.
- [ ] Có test POST lost response và trạng thái `OUTCOME_UNKNOWN`/reconciliation.
- [ ] Có cảnh báo riêng cho error rates 4xx/business rejects dù breaker vẫn CLOSED.

## 25. Bài tập tổng hợp

Bạn xây một service kết nối **Orders**, **Payments** và **Documents**. Orders trả 404 cho ID không tồn tại, Payments trả 409 cho giao dịch đã xử lý, Documents có streaming lâu.

1. Viết bảng các trường hợp đầu vào không hợp lệ và chặn chúng **trước khi gọi** bất kỳ breaker/HTTP client.
2. Với Orders, cấu hình breaker ignore 404/400/422, record 502/503/504 và network timeout. Viết test chứng minh ignored không làm mẫu số tăng.
3. Thiết kế policy cho 429 khi mỗi tenant có quota riêng. Quyết định có count vào breaker toàn hệ thống không và giải thích.
4. Dùng Spring RestClient, bảo vệ đúng supplier HTTP bằng `CircuitBreaker.decorateSupplier`; không đưa database hoặc local validation vào cùng supplier.
5. Dùng MockRestServiceServer test 404 ignored và 503 recorded, assert metrics của breaker.
6. Với 2 failures/4 recorded calls ở ngưỡng 50%, kiểm tra breaker OPEN; lời gọi sau bị `CallNotPermittedException` và không gửi HTTP.
7. Với Spring WebClient, dùng `CircuitBreakerOperator` và predicate đúng `WebClientResponseException`; đảo vị trí `onErrorResume(NotFound → empty)` để xem metrics đổi.
8. Với `exchangeToMono`, parse status và giải phóng body đúng; thử 503 thành error, 404 thành empty và giải thích hậu quả metrics.
9. Dùng HTTP client trả status làm giá trị (JDK/OkHttp), thêm `recordResult` để ghi failure cho 503; kiểm tra 404 đang là success hay cần xử lý khác.
10. Bọc Retry ở trong và ngoài CircuitBreaker; gửi 503, 503, 200 và so sánh số failure samples, slow-call measurements.
11. Đặt fallback cached GET **sau** breaker và kiểm tra breaker vẫn nhìn thấy upstream failure.
12. Giả lập pool acquire timeout và SSL trust failure; quyết định vì sao cần metric riêng thay vì quy tất cả là upstream failure.
13. Tạo Payments POST mất response sau commit; circuit breaker có thể ghi failure nhưng business status phải là `OUTCOME_UNKNOWN` và được đối soát.
14. Tách breaker/bulkhead của Documents streaming để không làm mở breaker của Orders GET.
15. Làm dashboard có trạng thái OPEN/HALF_OPEN, failure/slow rates, ignored 4xx, not-permitted calls, retry attempts, pool pending và business rejects.

### Câu hỏi tự kiểm tra

**Câu 1.** Vì sao lỗi input ID rỗng không nên tính vào availability breaker?  
**Đáp án:** Nó do caller/ứng dụng tạo ra, không phản ánh sức khỏe upstream; nên bị chặn trước HTTP call và trước breaker.

**Câu 2.** HTTP 404 luôn là failure availability đúng không?  
**Đáp án:** Không. Với tra cứu không tìm thấy là kết quả dự kiến; với endpoint bắt buộc lại có thể là lỗi routing/deployment. Phải theo contract.

**Câu 3.** `ignoreException` có khiến caller không nhận exception nữa không?  
**Đáp án:** Không. Nó chỉ loại lời gọi khỏi thống kê breaker.

**Câu 4.** Vì sao ignored khác successful?  
**Đáp án:** Successful đóng góp vào mẫu số và làm failure rate thấp hơn; ignored không đóng góp failure hoặc success.

**Câu 5.** Nếu API trả `PartnerReply(status=503)` bình thường, breaker chỉ dựa vào exceptions có ghi failure không?  
**Đáp án:** Không nhất thiết. Cần `recordResult` hoặc chuyển status thành một exception trước khi breaker ghi nhận.

**Câu 6.** Lời gọi bị `CallNotPermittedException` khi OPEN có phải HTTP 503 mới từ server?  
**Đáp án:** Không. Breaker từ chối cục bộ, có thể không gửi request nào.

**Câu 7.** RateLimiter từ chối có chứng minh upstream outage không?  
**Đáp án:** Không. Đây có thể là quota/capacity policy ở client trước khi gửi mạng.

**Câu 8.** Đảo thứ tự CircuitBreaker và Retry có đổi số liệu không?  
**Đáp án:** Có. CB bên trong Retry có thể quan sát từng attempt; CB bên ngoài thường quan sát kết quả tổng và duration gồm backoff.

**Câu 9.** Tại sao 401/403 thường không nên count vào availability breaker, nhưng vẫn cần alert?  
**Đáp án:** Nó thường phản ánh credential/quyền, không phải service outage; cần sửa/refresh auth thay vì mở mạch theo health.

**Câu 10.** Một POST timeout sau khi server commit có thể được tính là breaker failure và business success đồng thời không?  
**Đáp án:** Có. Breaker đo kết quả HTTP call không khỏe; server có thể đã thực hiện tác dụng phụ. Caller cần idempotency/reconciliation, không tự gắn business FAILED.

> **Ghi nhớ:** Circuit breaker phải đo **lỗi thuộc phạm vi sức khỏe dependency**, không phải mọi exception của ứng dụng. **Input invalid** nên bị chặn trước khi gọi; **business outcomes** như not-found/conflict phải được diễn đạt hoặc ignore theo contract; **5xx, connection failures và latency quá mức** thường là tín hiệu availability. Phân biệt **ignored với successful**, kiểm soát thứ tự Retry/CB/Fallback, và kiểm thử cả breaker metrics lẫn số HTTP requests thật để ngắt mạch đúng mà không che lỗi nghiệp vụ.
