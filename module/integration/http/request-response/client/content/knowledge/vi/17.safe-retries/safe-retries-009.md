# Ngăn retry lồng nhau làm khuếch đại lưu lượng

Một hệ thống nhận 1.000 yêu cầu tạo đơn hàng mỗi giây. Tầng API Gateway cho phép tối đa **3 attempts tổng** (một lần đầu và hai retry), service Order cũng tối đa 3 attempts, SDK gọi dịch vụ kho cũng tối đa 3 attempts. Khi downstream bắt đầu quá tải, mỗi tầng tưởng mình đang “tăng độ tin cậy”, nhưng một yêu cầu có thể gây **27 lần gọi tới cùng một đích**. Downstream càng chậm, timeout càng nhiều; retry bổ sung càng làm hệ thống khó phục hồi.

Đây là vấn đề **retry lồng nhau (nested retries)** và **khuếch đại lưu lượng (retry amplification)**. Mục tiêu không phải “tắt hết retry”, mà là định nghĩa **ai sở hữu quyền retry**, **bao nhiêu lượt thử bổ sung được phép**, **có đủ deadline, năng lực và ngữ nghĩa nghiệp vụ để thử lại không**, rồi kiểm chứng số request *thật* thay vì chỉ đếm số method Java được gọi.

Bài thuộc chương **Thử lại an toàn** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Kiến thức được đặt trong bối cảnh thiết kế HTTP client Java tin cậy từ URI, header, method, response, authentication, timeout, retry, quản lý kết nối đến observability và kiểm thử mạng bất thường. Ví dụ dùng Java 17, JDK `HttpClient`, Spring `RestClient`/`WebClient`, Spring Cloud OpenFeign, OkHttp và Apache HttpClient; một số ví dụ cấu hình phụ thuộc phiên bản thư viện nên cần đối chiếu API của dependency thực tế.

## 1. Retry là một yêu cầu HTTP mới, không phải lời hứa “chỉ thử thêm chút nữa”

Một lần retry có thể tiêu thụ:

- Một lần cấp phát connection/pool slot, TCP/TLS handshake hoặc HTTP/2 stream.
- CPU và bộ nhớ để encode request, parse response, xác thực và ghi log.
- Quota của đối tác, connection limit, thread hoặc event-loop capacity của service.
- Thao tác ghi dữ liệu ở server nếu request có side effect và **không được chống trùng**.

Phân biệt các khái niệm quan trọng:

| Thuật ngữ | Ý nghĩa | Dễ nhầm với |
| --- | --- | --- |
| **Logical request** | Một ý định nghiệp vụ của caller, ví dụ “lấy đơn #42” | Một HTTP network attempt |
| **Attempt** | Một lần thực sự thử thực hiện thao tác | Chỉ một lần gọi API adapter |
| **Retry** | Một attempt bổ sung sau attempt đầu | Tổng attempts |
| **Max attempts = 3** | Tối đa **1 lần đầu + 2 retry** | “Retry ba lần” |
| **Max retries = 3** | Thường là **1 lần đầu + 3 retry = 4 attempts** | “Tối đa 3 attempts” |
| **Fan-out** | Một request gọi nhiều downstream operations | Retry cùng một downstream operation |
| **Hedging** | Gửi song song attempt khác để giảm tail latency | Retry tuần tự sau thất bại |
| **Retry budget** | Quota dành cho request bổ sung, khác lưu lượng gốc | Timeout/deadline hoặc error budget |
| **Overall deadline** | Giới hạn thời gian của *toàn bộ* ý định, gồm retry/backoff | Read timeout của một attempt |

Trong thư viện khác nhau, tên property `maxAttempts`, `maxRetries` hay `maxRetryAttempts` có thể mang quy ước khác nhau. **Phải kiểm tra xem attempt đầu tiên đã được tính chưa**. Chỉ một lỗi “3 attempts” bị hiểu thành “3 retries” đã làm mỗi tầng gửi thêm lượt không dự kiến.

## 2. Vì sao retry ở nhiều tầng nhân nhau?

Giả sử đường đi:

```mermaid
flowchart LR
    U["Caller<br/>1 ý định"] --> G["API Gateway<br/>tối đa 3 attempts"]
    G --> O["Order service<br/>tối đa 3 attempts"]
    O --> S["Warehouse SDK<br/>tối đa 3 attempts"]
    S --> W["Warehouse API"]
```

Nếu mọi attempt đều thất bại theo cách kích hoạt retry và mỗi tầng cho phép tận dụng hết quota, số lần gọi Warehouse API tối đa:

\[
A_{\mathrm{downstream,max}}=\prod_{i=1}^{n}a_i.
\]

Với ba tầng cùng `a_i = 3`:

\[
3\times3\times3=\mathbf{27\ attempts}.
\]

Đây là **cận trên theo cấu hình**, không phải dự đoán số request luôn xảy ra. Deadline, loại lỗi, thời điểm nhận response, backoff, circuit breaker hoặc việc không thể replay body có thể làm số attempt nhỏ hơn. Tuy nhiên trong outage đồng loạt, xác suất tận dụng hết quota có thể tăng rõ rệt.

| Số tầng cho retry | Mỗi tầng tối đa 2 attempts | Mỗi tầng tối đa 3 attempts |
| --- | ---: | ---: |
| 1 | 2 | 3 |
| 2 | 4 | 9 |
| 3 | 8 | 27 |
| 4 | 16 | 81 |
| 5 | 32 | 243 |

Một cấu hình đọc riêng lẻ có vẻ hiền lành: “mỗi tầng chỉ thử lại hai lần”. Khi đặt thành chuỗi, hậu quả **không còn tuyến tính**.

### 2.1. Tác động của fan-out

Order service cần ghi vào ba hệ thống: Inventory, Pricing và Shipping. Nếu toàn bộ operation được thực hiện lại mỗi khi outer request retry, cả ba downstream có thể bị gọi lại.

\[
\text{Tổng số network attempts tối đa}
\;\leq\;
\left(\prod_i a_i\right)\left(\prod_j f_j\right)
\]

trong đó `a_i` là số attempts được cho phép tại các lớp retry, còn `f_j` là độ rộng fan-out của một đường đi *theo giả định mô hình hóa*. Trong thực tế nhánh song song có các chính sách khác nhau; không thể áp dụng công thức tích cho mọi topology một cách máy móc. Hãy dựng **đồ thị call thực** và tính riêng mỗi downstream.

Ví dụ đơn giản: 3 nhánh, 3 outer attempts, mỗi nhánh có 3 attempts nội bộ → nhiều nhất `3 × 3 × 3 = 27` calls phân bố trên ba đích. Nếu một hop khác cũng retry toàn bộ, số này còn tăng. Chỉ số “service Order nhận ba request” không phản ánh áp lực trên các downstream.

### 2.2. Đồ thị khuếch đại dưới tải

```mermaid
flowchart TD
    A["Downstream chậm/quá tải"] --> B["Timeout và 5xx tăng"]
    B --> C["Nhiều tầng kích hoạt retry"]
    C --> D["Số attempts, connections,<br/>threads, CPU và queue tăng"]
    D --> E["Tail latency tăng<br/>pool saturation"]
    E --> A
    C --> F["Caller chạm deadline<br/>nhưng attempt cũ có thể còn chạy"]
    F --> D
```

Đây là vòng phản hồi dương: **một lỗi tạm thời có thể trở thành quá tải kéo dài do chính cơ chế phục hồi**. Nếu retry còn được đồng bộ theo lịch cố định (ví dụ tất cả thử lại chính xác sau 1 giây), downstream còn phải chịu các đợt “retry wave”.

## 3. Định lượng áp lực: dùng attempts thật, không chỉ call Java

Gọi:

- `B`: số logical requests đến mỗi giây.
- `A`: số network attempts trung bình trên mỗi logical request tới một downstream.
- `R`: số *retry attempts* bổ sung mỗi giây.

Quan hệ gần đúng:

\[
\lambda_{\mathrm{downstream}}=B\times A,\qquad
R=B(A-1).
\]

Nếu `B=1.000 requests/s` và outage làm mỗi yêu cầu chạy đủ 3 attempts tại hai tầng, cận trên tương ứng `9.000 attempts/s`, trong đó `8.000` là request bổ sung. Không phải cứ thêm một attempt là toàn bộ mạng lập tức có đủ công suất gửi; queue, deadline và backoff có thể dồn lưu lượng thành từng đợt. Chính vì thế **phải đo cả số attempts và concurrency**.

Theo trực giác từ quan hệ Little's law, khi độ trễ trung bình tăng trong khi tỷ lệ attempt vẫn cao, số công việc đang in-flight cũng có xu hướng tăng:

\[
\text{in-flight}\approx\text{arrival rate}\times\text{latency}.
\]

Ví dụ 2.000 attempts/s với latency 0,2 giây có khoảng 400 attempts đang xử lý; nếu latency tăng thành 2 giây, mức in-flight tương ứng có thể lên khoảng 4.000 khi admission control chưa hạn chế. Những con số chỉ mang tính minh họa và phụ thuộc tính ổn định của dòng công việc.

**Không đánh đồng “tỷ lệ request thành công sau retry cao” với “retry có lợi”.** Nếu hệ thống giảm tỷ lệ lỗi hiển thị từ 5% xuống 1% nhưng làm tăng 6 lần lưu lượng và khiến p99 tăng mạnh, chính sách đó có thể không bền vững khi outage lớn hơn.

## 4. Kiểm kê retry ở mọi tầng trước khi cấu hình

Một ứng dụng Java có thể có retry ở những nơi không nhìn thấy khi đọc lớp service.

| Tầng | Cơ chế thường gặp | Cần kiểm tra |
| --- | --- | --- |
| **Service/controller** | Vòng `for`, `while` hoặc logic fallback gọi lại method | Tổng attempts và deadline |
| **Spring Retry** | `@Retryable`, `RetryTemplate` | `maxAttempts` bao gồm attempt đầu; exception filter |
| **Resilience4j Retry** | `@Retry`, decorator hoặc Registry | Config/name, exception/result predicate, thứ tự AOP |
| **Spring WebClient / Reactor** | `retry()`, `retryWhen(Retry...)` | Số retries, placement của `timeout()` |
| **Spring Cloud OpenFeign** | Feign `Retryer`, `ErrorDecoder` trả `RetryableException` | Spring Cloud có thể dùng `Retryer.NEVER_RETRY`; bean override |
| **OkHttp** | `retryOnConnectionFailure`, khôi phục route/connection | Số network exchanges và replayability |
| **Apache HttpClient 5** | Automatic retry strategy / recovery | Có bật tự retry không, điều kiện và số attempts |
| **JDK HttpClient** | Một số hành vi recovery nội bộ tùy JDK | Không giả định đúng một network attempt trên mọi lỗi |
| **SDK nhà cung cấp** | Retry, fallback hoặc polling ẩn trong SDK | Config riêng, default theo phiên bản |
| **API Gateway / ingress / service mesh** | Retry-on-status/reset, timeout, outlier detection, hedging | Số lượt/route, có thể nhân tất cả lớp phía trong |
| **Job queue / event consumer** | Redelivery, retry job, dead-letter reprocessing | Một logical task có thể chạy lại sau khi HTTP client đã retry |
| **Caller bên ngoài** | Mobile client, cron, orchestration workflow | Request ID/idempotency qua các lần gửi lại |

**Đừng chỉ tìm từ khóa `retry` trong code.** Một thư viện HTTP có thể tự khôi phục kết nối khi gặp stale socket hoặc thử địa chỉ IP khác, trong khi gateway cũng có retry cấu hình bằng YAML. Một số thao tác gọi lại do authentication refresh, redirect hoặc load-balancer failover không được đội ứng dụng đặt tên là retry nhưng vẫn có thể tạo thêm network traffic; đo từ phía upstream để biết thực tế.

### 4.1. Tìm “retry lồng” trong ví dụ Java

```java
// Ví dụ PHẢN MẪU: mỗi tầng chỉ thấy "3 attempts".
@Retryable(maxAttempts = 3)
public OrderDto getOrder(String id) {
    return partnerClient.getOrder(id); // Bên dưới có Retryer(3).
}
```

Giả sử annotation Spring Retry hoạt động đúng trên lời gọi qua proxy, và một Feign `Retryer` được cấu hình tối đa 3 attempts. Trong chuỗi lỗi đủ điều kiện retry, method service có thể gọi Feign **3 lần**, và mỗi lần Feign có thể thực hiện **3 HTTP attempts** → tổng 9. Nếu gateway ngoài cùng retry 3 lần nữa → 27.

Số này còn có thể tăng nếu fallback vô tình **gọi lại cùng endpoint** mà không dùng chung budget hoặc nếu thư viện transport có retry bổ sung.

### 4.2. Phân biệt HTTP retry, redirect và auth refresh

`301`/`302`/`307`/`308` redirect, gửi lại request sau token refresh hay route failover đều có thể phát sinh network exchanges mới. Chúng không luôn mang cùng ngữ nghĩa retry do lỗi tạm thời, nhưng **đều cần quan sát**:

- `307`/`308` có ý nghĩa giữ method/body khi chuyển URI; với POST cần xem cơ chế auth/redirect và phạm vi origin.
- Refresh token có thể thực hiện **một yêu cầu cấp token riêng**; không được tính nhầm là cùng attempt tới API đích, nhưng vẫn gây tải cho hệ thống identity.
- Redirect sang host khác có nguy cơ lộ `Authorization`/cookie nếu client hoặc proxy cấu hình không an toàn.
- Nếu SDK tự retry sau refresh token rồi tầng trên lại retry `401`, có thể tạo vòng lặp không giới hạn.

Vì vậy retry inventory nên ghi rõ **loại mạng phát sinh, host đích và điều kiện** thay vì chỉ đếm tổng số exception.

## 5. Chọn một tầng làm chủ retry cho mỗi đường gọi

Nguyên tắc thiết kế hiệu quả: **chỉ một tầng sở hữu retry cấp request/operation**, và các tầng còn lại chủ yếu chuyển lỗi lên mà không retry trùng lặp. “Một tầng” là quy tắc cho **một đường đi tới cùng một tác dụng nghiệp vụ**, không có nghĩa cả hệ thống chỉ được có một retry engine duy nhất.

### 5.1. Ai nên sở hữu?

Tầng sở hữu nên biết:

1. Operation đang thực hiện là **GET/HEAD/PUT/POST/PATCH/DELETE** và hợp đồng có cho phép replay không.
2. Đã có **idempotency key** hoặc cách đối soát tác dụng ở server chưa.
3. Request body có **replayable** hay là stream một lần.
4. Caller còn **overall deadline** hay đã bị hủy.
5. Có **retry budget** và quota downstream không.
6. Có header `Retry-After`/thông tin rate limit không.
7. Các tầng dưới đã thực hiện attempts bao nhiêu lần.

Thông thường đây là **tầng adapter/service có ngữ cảnh nghiệp vụ và gần HTTP client đủ để thấy response**. Nhưng với những request hạ tầng đơn giản, một SDK có retry được thiết kế tốt cũng có thể làm chủ nếu policy phù hợp, còn tầng trên không retry trùng. Không chọn “luôn gateway” hoặc “luôn service” bất chấp hợp đồng.

```mermaid
flowchart LR
    A["Logical operation"] --> O["Retry owner<br/>status + idempotency + budget"]
    O --> L["HTTP library<br/>không retry application-level"]
    L --> G["Gateway<br/>không retry cùng operation"]
    G --> S["Partner API"]
    O -. "retry attempt thứ 2<br/>nếu được phép" .-> L
```

### 5.2. Chính sách tham chiếu theo tầng

| Thành phần | Chính sách khuyến nghị làm điểm khởi đầu |
| --- | --- |
| Controller/API Gateway | Propagate deadline, auth và lỗi; **không tự retry thao tác có side effect** khi chưa có contract |
| Service orchestrator | Retry ở mức workflow chỉ khi biết trạng thái và chống trùng; không retry toàn bộ fan-out vô điều kiện |
| Partner adapter | Chủ sở hữu retry được chỉ định cho operation; phân loại HTTP/transport |
| HTTP transport | Chỉ tự khôi phục những lỗi thực sự an toàn/phù hợp; đánh giá cách tắt hidden retries |
| Downstream service | Idempotency/deduplication, rate limit, `Retry-After` và phản hồi nhất quán |

**Ngoại lệ có chủ ý:** một transport có thể tự phục hồi stale connection trước khi gửi byte nào, còn adapter retry HTTP `503`. Hai cơ chế không nhất thiết giống nhau, nhưng phải được **ghi nhận như attempts thực**, xác minh rằng chúng không vô tình nhân lên, và không tạo tác dụng phụ khác. Đừng tắt tính năng khôi phục transport quan trọng chỉ vì muốn mọi metric hiển thị đúng một attempt; hãy hiểu và kiểm soát nó.

### 5.3. Hợp đồng giữa các team

Khi service Order gọi Inventory qua gateway/service mesh, cần thống nhất:

- **Operation nào** được retry, status/exception nào được retry.
- Max attempts được tính như thế nào.
- **Ai** cấp phát retry budget và theo partner/route nào.
- Deadline còn lại được truyền hoặc tính ở mỗi hop ra sao.
- Ai phát sinh idempotency key, TTL và phạm vi khóa.
- Bên nào giữ telemetry logical request so với network attempt.
- Hệ thống phải làm gì khi không thể xác định liệu server đã commit.

Nếu không có thỏa thuận này, mỗi team tối ưu độ tin cậy cục bộ rồi gây outage liên tầng.

## 6. Chọn đúng lỗi để retry: HTTP status khác transport failure

Không phải lỗi nào cũng tạm thời; cũng không phải mọi lỗi tạm thời đều an toàn để retry.

| Tình huống | Khả năng retry | Điều kiện |
| --- | --- | --- |
| GET `502`/`503`/`504` | Có thể | Bounded attempts, backoff, còn deadline/quota |
| GET `429 Too Many Requests` | Có thể | Tôn trọng `Retry-After`/quota, không retry sớm |
| GET `500` không rõ nguyên nhân | Cần hợp đồng/quan sát | Có thể là lỗi logic cố định; không retry blanket |
| `408 Request Timeout` từ server | Theo contract | Tách khỏi timeout I/O phía client; xem request đã xử lý chưa |
| `401` do token hết hạn | Có thể có **một** lần refresh có kiểm soát | Không dùng chung với retry 5xx, không lặp vô hạn |
| `403`/`404` | Thông thường không | Có thể do quyền, route, tài nguyên không tồn tại |
| `409`/`412` | Không retry mù quáng | Giải quyết xung đột/ETag, không ghi đè phiên bản mới |
| `422` hoặc JSON request sai schema | Không | Sửa request/hợp đồng |
| DNS tạm thời, connect timeout, reset | Có thể với request replayable/safe | Không biết chắc mức tiến triển của request; giới hạn attempt |
| TLS certificate/hostname invalid | Không | Lỗi cấu hình/trust; không tắt xác minh TLS |
| `200` nhưng body JSON hỏng | Không mặc định | Lỗi hợp đồng dữ liệu, không coi như quá tải tạm thời |
| Caller đã cancel hoặc overall deadline hết | **Không** | Không tiếp tục phát sinh traffic khi không còn người nhận kết quả |

`HTTP 503` là **response có status**, còn socket reset, TLS handshake thất bại hoặc read timeout trước response có thể **không có HTTP status**. Không biến tất cả thành `503` nội bộ rồi cho cùng retry policy; điều đó vừa sai telemetry vừa làm mất căn cứ chọn retry.

### 6.1. Status 429 và 503 với Retry-After

`Retry-After` có hai dạng phổ biến:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Dec 2037 10:00:00 GMT
```

`5` là số giây, còn ngày giờ dùng cú pháp HTTP-date. Nếu header yêu cầu chờ **30 giây** nhưng logical request chỉ còn deadline **2 giây**, **không** được “clamp xuống 2 giây rồi thử lại sớm”; phải ngừng retry, trả lỗi/quyết định phù hợp để caller xử lý về sau. Chỉ dùng độ trễ ngắn hơn lời gợi ý của server khi contract và policy thực sự cho phép; mặc định nên coi đó là giới hạn không được thử lại sớm.

Header có thể thiếu hoặc sai; dùng parser có giới hạn độ dài, kiểm tra ngày, clock skew và deadline. Không dùng số từ header làm thời gian ngủ vô hạn, cũng không gắn raw giá trị đó thành metric label.

## 7. An toàn nghiệp vụ: replayable body không thay thế idempotency

`GET`/`HEAD` là safe theo ngữ nghĩa HTTP; `PUT`/`DELETE` idempotent theo tác dụng dự kiến; `POST`/`PATCH` **không mặc định idempotent**. Nhưng quyết định retry thực tế vẫn phải dựa trên contract, authorization, conditional headers và trạng thái mạng.

```mermaid
sequenceDiagram
    participant A as Retry owner
    participant P as Payment API
    A->>P: POST /payments + Idempotency-Key K
    P->>P: Ghi giao dịch thành công
    P--xA: Response mất do reset/timeout
    Note over A: Không biết server đã commit
    A->>P: Tra cứu theo K hoặc transaction reference
    P-->>A: Giao dịch đã tồn tại
    Note over A: Không gửi POST mới với key khác
```

### 7.1. Thế nào là retry POST được phép?

Chỉ retry POST có side effect khi API đối tác công bố một cơ chế đủ mạnh, chẳng hạn:

- `Idempotency-Key` ổn định cho cùng **ý định nghiệp vụ**, và server dedupe trong phạm vi/thời gian được định nghĩa.
- API tra cứu trạng thái theo mã giao dịch đã biết trước khi gửi lại.
- Giao thức có bảo đảm riêng về request uniqueness, conditional create hoặc transaction token.

Ngay cả khi có key, cần hiểu cơ chế xử lý payload khác nhau với cùng key, TTL của key, phản hồi khi request đầu vẫn đang xử lý và trường hợp key đã hết hạn. Không tự đặt một giá trị `Idempotency-Key` mặc định toàn client; mỗi ý định nghiệp vụ mới cần key mới, còn mọi retry của **cùng ý định** phải giữ key.

### 7.2. Body có thể phát lại không?

| Nguồn request body | Có thể tạo lại bytes? | Ý nghĩa |
| --- | --- | --- |
| DTO immutable serialize bằng Jackson | Thường có, với serialization ổn định | POST vẫn cần chống trùng |
| `byte[]` snapshot bất biến theo nghiệp vụ | Có | Cần quản lý memory/size |
| File được giữ snapshot và mở lại từ đầu | Có thể | Không để file thay đổi giữa attempts |
| `InputStream` chỉ đọc một lần | Thường không | Không retry nếu chưa tạo nguồn replayable |
| `Flux` từ hot publisher/socket | Không bảo đảm | Lần subscribe lại có thể thiếu/sai events |
| Multipart với tệp bị chỉnh sửa giữa chừng | Không bảo đảm cùng bytes | Không dùng lại idempotency key cho payload thay đổi |

Một transport có retry connection nội bộ **không được tự khẳng định body luôn gửi lại an toàn**, nhất là stream có thể đã được server nhận một phần. Đo số request mà server *thực sự thấy*, không suy ra từ số `newCall(...)` hoặc số subscription ở client.

## 8. Backoff có jitter để tránh retry đồng bộ

Không nên thiết kế mọi instance thử lại chính xác `100ms, 200ms, 400ms` không có jitter. Khi 1.000 clients cùng thấy `503`, chúng sẽ cùng quay lại ở mỗi mốc.

Một lựa chọn phổ biến là **exponential backoff với full jitter**:

\[
C_k=\min(C_{\max},C_{\mathrm{base}}\times 2^{k-1}),
\qquad
W_k\sim U(0,C_k),
\]

trong đó `k=1` là **lần retry thứ nhất**, `C_base` là mức trễ nền và `C_max` là trần. Ví dụ `C_base=100ms`, `C_max=1.600ms`:

| Retry thứ | Trần chờ `C_k` | Full-jitter delay |
| --- | ---: | --- |
| 1 | 100 ms | Ngẫu nhiên 0–100 ms |
| 2 | 200 ms | Ngẫu nhiên 0–200 ms |
| 3 | 400 ms | Ngẫu nhiên 0–400 ms |
| 4 | 800 ms | Ngẫu nhiên 0–800 ms |
| 5 trở lên | Tăng đến tối đa 1.600 ms | Không vượt trần đã định |

**Không** dùng jitter để bỏ qua `Retry-After`. Khi server yêu cầu chờ tối thiểu `5s`, một jitter `200ms` không phải lý do hợp lệ để gửi sớm. Nếu còn deadline, có thể đợi tối thiểu thời gian server yêu cầu cộng jitter bổ sung theo policy; nếu không còn, dừng.

Full jitter có thể trả `0ms`. Nếu hệ thống yêu cầu tránh retry tức thì dưới quá tải, chính sách có thể đặt **minimum delay** hoặc token bucket; đó là quyết định vận hành cần test.

### 8.1. Backoff không sửa được nested retries

Nếu 3 tầng đều retry ba attempts, thêm jitter có thể làm các đợt ít trùng thời điểm, nhưng **cận trên vẫn là 27 attempts**. Backoff giải quyết *phân bố thời gian*, còn **single owner và retry budget** mới giải quyết *số lượng*.

## 9. Retry budget: khóa chi phí bổ sung ở mức hệ thống

`maxAttempts=3` chỉ hạn chế một logical operation. Khi có 100.000 logical requests, cùng một cấu hình vẫn có thể tạo **200.000 retries**. Một **retry budget** giới hạn tổng traffic thử lại theo client, partner, endpoint category hoặc vùng triển khai.

Ví dụ:

- Lưu lượng gốc `B=1.000 requests/s`.
- SRE/đối tác cho phép thêm tối đa `10%` lưu lượng do retry trong điều kiện mục tiêu.
- Retry budget tương ứng khoảng `100 retry attempts/s`, không phải `1.000`.
- `maxAttempts=3` là **trần per operation**; token budget có thể chặn retry thứ nhất ngay khi aggregate limit đã đầy.

```mermaid
flowchart TD
    A["HTTP attempt thất bại"] --> B{"Lỗi thuộc tập transient?"}
    B -->|Không| Z["Stop: trả lỗi"]
    B -->|Có| C{"Operation safe hoặc<br/>idempotency contract?"}
    C -->|Không| Z
    C -->|Có| D{"Còn total deadline?"}
    D -->|Không| Z
    D -->|Có| E{"Còn max attempts?"}
    E -->|Không| Z
    E -->|Có| F{"Có retry token và<br/>concurrency capacity?"}
    F -->|Không| Z
    F -->|Có| G["Wait backoff / Retry-After"]
    G --> H{"Vẫn còn deadline,<br/>chưa bị cancel?"}
    H -->|Không| Z
    H -->|Có| I["Gửi attempt mới"]
```

### 9.1. Token bucket và giới hạn chung

Token bucket có tốc độ nạp `r` tokens/s, sức chứa `b` tokens, mỗi **retry attempt** tiêu thụ một token. Lưu lượng gốc không bị trừ token retry. Nếu hết token thì **fail fast/propagate error**, không tạo hàng chờ retry vô hạn.

Trong Java, có thể dùng rate limiter hoặc token bucket dùng chung theo partner; không nên tạo token bucket mới cho mỗi request vì mỗi bucket riêng sẽ lại cho phép retry không giới hạn ở cấp tổng thể.

Với ứng dụng chạy nhiều pod/instance:

- Budget **per instance** không bảo đảm tổng cụm; 20 instance cùng cấp 100 tokens/s có thể tạo 2.000 retries/s.
- Có thể chia budget theo năng lực dự kiến, dùng quản lý tập trung hoặc cơ chế thích ứng theo tải.
- Nếu phải đồng bộ Redis/central limiter trên đường hot path, chính bộ hạn chế cũng có latency và lỗi; cần chính sách fail-safe và giới hạn local.
- Không dùng retry token chung cho các đối tác có SLA/quota khác nhau khi một đối tác lỗi có thể làm hết budget của bên còn lại.

### 9.2. Budget khác circuit breaker và bulkhead

| Cơ chế | Mục tiêu |
| --- | --- |
| Retry max attempts | Ngăn một ý định tạo quá nhiều lượt thử |
| Retry budget | Ngăn tất cả ý định tạo quá nhiều lượt thử bổ sung |
| Circuit breaker | Ngừng/giảm request tới downstream đang lỗi dựa trên trạng thái thống kê |
| Bulkhead / concurrency limit | Giới hạn số tác vụ đồng thời để tránh cạn tài nguyên |
| Rate limiter | Giới hạn tốc độ gửi request |
| Deadline | Giới hạn tổng thời gian còn hữu ích của operation |
| Timeout transport | Giới hạn thời gian chờ một giai đoạn I/O |
| Load shedding | Từ chối bớt công việc khi hệ thống quá tải |

Chúng bổ trợ nhau nhưng **không thay thế nhau**. Circuit breaker có thể giảm tải khi downstream outage, còn retry budget giảm tải ngay trong quá trình lỗi đang tăng. Bulkhead ngăn cạn thread/connection nhưng không tự quyết định POST có được gửi lại hay không.

## 10. Deadline đầu-cuối: mọi tầng phải biết thời gian còn lại

Giả sử API của ứng dụng có SLO **2 giây**. Nếu gateway cho 2 giây rồi service Order cũng cho 2 giây *mỗi attempt*, SDK lại đặt read timeout 5 giây, logical operation đã mất tính giới hạn.

Một chính sách đúng bắt đầu bằng **deadline từ caller** và tính thời gian còn lại trên đồng hồ monotonic trong từng process:

\[
D_{\mathrm{remain}}=D_{\mathrm{deadline}}-t_{\mathrm{now}}.
\]

Trước mỗi attempt:

1. Kiểm tra caller đã cancel hoặc interrupted chưa.
2. Tính thời gian còn lại **sau** khi đã xếp hàng/chờ connection.
3. Nếu `Retry-After` hoặc backoff dài hơn remaining budget (có trừ chi phí tối thiểu cần thiết), **không gửi lại**.
4. Giới hạn timeout của attempt bằng remaining time và các giới hạn transport.
5. Không để retry tiếp tục chạy ở background sau khi caller không còn chờ.

### 10.1. Placement của timeout rất quan trọng

Ví dụ Reactor:

```java
// Deadline đặt SAU retryWhen áp lên toàn bộ retry + backoff:
Mono<OrderDto> operation = client.get()
    .uri("/v1/orders/{id}", id)
    .retrieve()
    .bodyToMono(OrderDto.class)
    .retryWhen(retryPolicy)
    .timeout(Duration.ofSeconds(2));
```

Nếu `timeout(Duration.ofSeconds(2))` nằm **trước** `retryWhen`, timeout signal của một attempt có thể được retry và toàn bộ logical operation vượt 2 giây. Trong cấu hình thực tế, còn phải đặt connect/read timeout ở connector; reactive `timeout` không đồng nghĩa mọi socket/side effect được dừng tức thì.

### 10.2. Deadline xuyên các service

Các hop có thể truyền “thời gian còn lại” hoặc một deadline tuyệt đối bằng **header nội bộ đã thống nhất**, nhưng phải quan tâm:

- Đồng hồ giữa host có thể lệch; timestamp tuyệt đối cần quy ước thời gian/clock skew rõ.
- Header từ client ngoài Internet là dữ liệu **không tin cậy**, phải validate và giới hạn trên/dưới.
- Không để downstream “tự tạo thêm 5 giây” mỗi hop nếu upstream chỉ còn 1 giây.
- Không dùng một header tùy biến làm chuẩn HTTP chung; đây là **hợp đồng riêng giữa các service**.
- Khi caller cancel, cần truyền hủy nếu transport/framework hỗ trợ; không bảo đảm downstream rollback.

## 11. Java 17: một retry owner cho GET bằng JDK HttpClient

Ví dụ sau chỉ cho phép retry **GET**; không cung cấp API chung để vô tình retry POST. Nó giới hạn 3 **attempts tổng**, dùng một **overall budget**, phân biệt lỗi HTTP với lỗi I/O, tuân thủ `Retry-After` khi hợp lệ và nhận một **retry permit provider** dùng chung (ví dụ token bucket của partner).

`SafeGetRetrier` là lớp minh họa hoàn chỉnh về cấu trúc, không thay thế client production đã có metrics, tracing, giới hạn body hoặc TLS/mTLS.

```java
import java.io.EOFException;
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

public final class SafeGetRetrier {
    private static final int MAX_ATTEMPTS = 3;
    private final HttpClient http;
    private final Duration totalBudget;
    private final BooleanSupplier retryPermit;

    public SafeGetRetrier(
            HttpClient http, Duration totalBudget,
            BooleanSupplier retryPermit) {
        if (http == null || retryPermit == null ||
                totalBudget == null || totalBudget.isZero() ||
                totalBudget.isNegative() ||
                totalBudget.compareTo(Duration.ofMinutes(1)) > 0) {
            throw new IllegalArgumentException("Invalid retry configuration");
        }
        this.http = http;
        this.totalBudget = totalBudget;
        this.retryPermit = retryPermit;
    }

    public HttpResponse<String> get(URI approvedUri)
            throws IOException, InterruptedException {
        // URI phải được tạo/allowlist ở adapter theo đối tác.
        long deadline = System.nanoTime() + totalBudget.toNanos();
        HttpResponse<String> lastResponse = null;
        IOException lastIoError = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Caller interrupted");
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("Logical GET deadline exceeded");
            }
            if (attempt > 1 && !retryPermit.getAsBoolean()) {
                if (lastResponse != null) return lastResponse;
                throw lastIoError;
            }

            remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("Logical GET deadline exceeded");
            }
            HttpRequest request = HttpRequest.newBuilder(approvedUri)
                .timeout(Duration.ofNanos(remaining))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = http.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                lastResponse = response;
                lastIoError = null;

                if (!retryableStatus(response.statusCode())
                        || attempt == MAX_ATTEMPTS) {
                    return response; // Caller vẫn thấy 429/503 nếu hết attempts.
                }

                Duration wait = retryDelay(
                    response.headers().firstValue("Retry-After"),
                    attempt);
                if (wait == null || !sleepIfWithinDeadline(wait, deadline)) {
                    return response; // Không retry sớm hơn Retry-After.
                }
            } catch (IOException ex) {
                lastResponse = null;
                lastIoError = ex;
                if (!retryableTransportError(ex)
                        || attempt == MAX_ATTEMPTS) {
                    throw ex;
                }
                if (!sleepIfWithinDeadline(jitter(attempt), deadline)) {
                    throw ex;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean retryableStatus(int code) {
        return code == 429 || code == 502 ||
            code == 503 || code == 504;
    }

    private static boolean retryableTransportError(IOException ex) {
        // Không retry blanket mọi IOException, đặc biệt SSL/TLS errors.
        return ex instanceof HttpTimeoutException ||
            ex instanceof ConnectException ||
            ex instanceof SocketException ||
            ex instanceof EOFException;
    }

    private static Duration retryDelay(
            Optional<String> retryAfter, int attempt) {
        if (retryAfter.isEmpty()) {
            return jitter(attempt);
        }
        String raw = retryAfter.get().trim();
        if (raw.length() > 128) return null;

        try {
            long seconds = Long.parseLong(raw);
            return seconds < 0 ? null : Duration.ofSeconds(seconds);
        } catch (NumberFormatException ignored) {
            // Thử dạng HTTP-date bên dưới.
        }
        try {
            Instant target = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
            Duration until = Duration.between(Instant.now(), target);
            return until.isNegative() ? Duration.ZERO : until;
        } catch (DateTimeException ignored) {
            // Header không hợp lệ: không retry thay vì retry quá sớm.
            return null;
        }
    }

    private static Duration jitter(int attempt) {
        long capMillis = 100L << Math.min(attempt - 1, 4);
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMillis + 1));
    }

    private static boolean sleepIfWithinDeadline(
            Duration wait, long deadline) throws InterruptedException {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0 ||
                wait.compareTo(Duration.ofNanos(remaining)) >= 0) {
            return false;
        }
        TimeUnit.NANOSECONDS.sleep(wait.toNanos());
        return true;
    }
}
```

### 11.1. Cách dùng với retry permit được chia sẻ

```java
HttpClient sharedHttp = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(1))
    .build();

// retryBudget là bộ điều phối retry có scope theo partner.
// tryAcquire() phải thread-safe và chỉ cấp token cho retry.
SafeGetRetrier retrier = new SafeGetRetrier(
    sharedHttp,
    Duration.ofSeconds(3),
    () -> retryBudget.tryAcquire());

HttpResponse<String> response = retrier.get(
    URI.create("https://api.partner.example/v1/orders/42"));

if (response.statusCode() != 200) {
    throw new IllegalStateException(
        "Partner HTTP " + response.statusCode());
}
// Parse/validate JSON theo contract; không dùng body lớn không giới hạn.
```

`retryBudget` là abstraction do ứng dụng cung cấp, **không phải API có sẵn của JDK**. Đoạn sử dụng này nằm trong một method/class Java đã có context; đừng tạo bucket mới mỗi lần gọi `get`. URI trong production phải được tạo từ base URL đã kiểm tra, tránh SSRF.

### 11.2. Vì sao ví dụ tránh khuếch đại?

- **Chỉ một vòng retry** cho GET trong adapter; tầng trên không gọi lại vòng này vô điều kiện.
- `MAX_ATTEMPTS=3` là **tổng**, không phải ba retries ngoài lần đầu.
- **Retry budget** được trừ chỉ khi sắp có attempt bổ sung; thiếu token thì trả response lỗi cuối hoặc ném lỗi I/O đã quan sát.
- **Overall deadline** giới hạn cả network attempt và backoff; nếu `Retry-After` dài hơn remaining budget, không thử lại sớm.
- Lỗi HTTP `429`/`503` được giữ dưới dạng `HttpResponse` khi hết policy; caller **phải đọc status**, không xem nhận object là thành công.
- `IOException` được phân loại riêng; không tùy tiện retry TLS handshake lỗi cấu hình.
- `InterruptedException` được **truyền lên**, để caller có thể dừng hẳn mà không phát thêm attempt.

### 11.3. Giới hạn của ví dụ

`HttpResponse.BodyHandlers.ofString` có thể buffer response lớn; production cần giới hạn body phù hợp, streaming và cleanup. `HttpClient`/JDK version hoặc proxy có thể tự thực hiện recovery nội bộ trước khi vòng retry được quan sát; phải đo network attempts thực. Logic `Retry-After` dùng clock wall cho HTTP-date và clock monotonic cho deadline, nên sai lệch đồng hồ cần được xem xét. Một `BooleanSupplier` đơn giản chưa quản lý distributed budget, ưu tiên theo đối tác hay metrics.

Trong hệ thống có nhiều hop, việc chỉ giới hạn `MAX_ATTEMPTS` ở lớp này **không ngăn** tầng gateway hoặc caller khác retry toàn bộ phương thức; vẫn cần cấu hình **single owner** trên cả đường đi.

## 12. Spring WebClient: tránh double retry trong Reactor

Trong Reactor, `retryWhen` có thể subscribe lại upstream và gửi **HTTP request mới**. Nếu method cũng được bọc bởi `@Retryable` hoặc Resilience4j `@Retry`, hai cơ chế này sẽ nhân attempts.

### 12.1. Ví dụ phản mẫu

```java
// PHẢN MẪU: Spring Retry 3 attempts + Reactor 2 retries.
@Retryable(maxAttempts = 3)
public OrderDto load(String id) {
    return webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100)))
        .block();
}
```

Nếu cả hai lớp retry cùng có hiệu lực và mọi attempt đều lỗi theo điều kiện, `3 × (1+2) = 9` HTTP requests là có thể. Trong WebFlux reactive thật, `@Retryable` của Spring Retry trên method **trả publisher** có thể chỉ bọc việc tạo `Mono` thay vì việc subscribe và xử lý error signal; phải kiểm tra proxy/aspect/version. Ví dụ trên cố ý dùng `block()` ở **ranh giới imperative** để minh họa sự lồng retry, **không** được đưa nguyên vào event loop.

### 12.2. Ví dụ chỉ một retry owner ở reactive chain

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<OrderDto> getOrderWithSingleRetry(
        WebClient client, String id) {
    Retry policy = Retry.backoff(2, Duration.ofMillis(150))
        .maxBackoff(Duration.ofMillis(600))
        .jitter(0.5)
        .filter(error -> {
            if (!(error instanceof WebClientResponseException ex)) {
                return false;
            }
            int code = ex.getStatusCode().value();
            // Minh họa chỉ retry 502/504. 429/503 cần policy
            // tôn trọng Retry-After nên không nằm trong ví dụ này.
            return code == 502 || code == 504;
        });

    return client.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderDto.class)
        .retryWhen(policy)              // Một retry operator.
        .timeout(Duration.ofSeconds(2)); // Deadline tổng sau retry.
}
```

Ở đây `Retry.backoff(2, ...)` nghĩa là **tối đa 2 retries sau attempt đầu**, thành 3 HTTP attempts. Ví dụ cố ý không retry `429`/`503` vì chưa xử lý `Retry-After`; production có thể bổ sung policy đọc header và remaining deadline một cách tường minh.

**Chú ý:** method này không tự triển khai retry budget chia sẻ giữa nhiều subscriptions, không xử lý circuit breaker/bulkhead và không tự biết downstream có limit nào. Muốn dùng làm production policy cần tích hợp token budget (hoặc một cơ chế admission control chung) và instrument số attempts.

### 12.3. Thứ tự của circuit breaker, retry và timeout

`Retry`, `CircuitBreaker`, `Bulkhead` và `Timeout` không giao hoán. Ví dụ:

- Retry **bên ngoài** circuit breaker: mỗi attempt có thể được circuit breaker ghi nhận, tùy cách decorator được áp.
- Circuit breaker **bên ngoài** retry: có thể nhìn một logical operation thay vì từng attempt.
- Timeout sau `retryWhen` là giới hạn **toàn chuỗi**; timeout trước `retryWhen` dễ trở thành timeout *mỗi attempt*.
- Một fallback gọi lại downstream theo đường khác **vẫn là một network attempt**, phải tính vào budget.

Không kết luận thứ tự chỉ từ thứ tự dòng annotation khi dùng Spring AOP: có thứ tự aspect/config, phiên bản và cả code imperative/reactive cần kiểm tra. Ghi rõ thứ tự thực bằng test và telemetry.

## 13. Spring Cloud OpenFeign và các retry tự động phía dưới

Trong Spring Cloud OpenFeign, có thể đăng ký bean `Retryer` cho từng client:

```java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class PartnerFeignConfiguration {
    @Bean
    Retryer partnerRetryer() {
        // Đặt Feign không retry ở tầng này khi adapter/service
        // được chỉ định làm owner của application-level retry.
        return Retryer.NEVER_RETRY;
    }
}
```

Spring Cloud OpenFeign ở nhiều phiên bản thường cung cấp `Retryer.NEVER_RETRY` làm mặc định, khác với Feign core ở một số môi trường. Không dựa vào ký ức về default: **kiểm tra bean đang có hiệu lực, dependency và property**. Nếu client cố ý giao quyền retry cho Feign thì tầng trên **không** lại đặt `@Retryable` cho cùng operation, trừ những ngoại lệ có budget liên tầng được thiết kế và kiểm thử.

### 13.1. ErrorDecoder không tự cấp quyền retry

`feign.codec.ErrorDecoder` chuyển HTTP error thành exception. Nó có thể tạo `RetryableException` trong một số chính sách, nhưng **việc retry thực sự** còn phụ thuộc `Retryer` và contract. Đừng để decoder trả retryable cho mọi `5xx` khiến Feign thử lại POST thanh toán.

Với `429`/`503` có `Retry-After`, decoder nên giữ status/header và để tầng owner có khả năng tính deadline quyết định; không ngủ trong decoder và không tự viết một vòng retry mới nằm trong `decode(...)`.

### 13.2. OkHttp: recovery kết nối cũng phải được tính

```java
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
    .retryOnConnectionFailure(false)
    .build();
```

Thiết lập trên có thể hữu ích khi đội hệ thống muốn làm rõ “retry chỉ ở adapter”. **Nhưng** nó cũng tắt một số cơ chế OkHttp tự khôi phục kết nối/route an toàn, có thể làm tăng lỗi từ stale connection hoặc multi-IP failover. Không lấy cấu hình này làm mặc định chung cho mọi dịch vụ. Quyết định phải dựa trên loại request, test số attempts thực, hành vi transport và chi phí tính sẵn sàng.

Nếu giữ `retryOnConnectionFailure(true)`, hãy ghi nhận nó trong retry inventory. Nó không tương đương một policy retry HTTP `503`, và cách hoạt động có thể khác giữa OkHttp versions/method/body.

### 13.3. Apache HttpClient 5

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apacheClient = HttpClients.custom()
    .disableAutomaticRetries()
    .build();
```

`disableAutomaticRetries()` tắt automatic retries thuộc Apache HC5 ở những version hỗ trợ API này; nó **không tắt** retry của Resilience4j, gateway hay caller. Nếu Spring `RestClient`/`RestTemplate` đang dùng Apache client khác được Boot auto-configure, thay đổi bean `apacheClient` mà không wire đúng request factory **không có tác dụng** tới đường request thực.

Không vô hiệu hóa một cơ chế recovery mà không có phép đo/trade-off. Đối với các transport, cần phân biệt **network exchange retries tự động** với **application-level retries theo status**, và tính cả hai trong load test.

### 13.4. JDK HttpClient và SDK của đối tác

`java.net.http.HttpClient` có thể phục hồi một số tình huống kết nối ở tầng implementation. Các system properties và cơ chế retry nội bộ có thể thay đổi theo JDK; không tự khẳng định mỗi lần `client.send(...)` tương ứng đúng một HTTP network attempt.

SDK của đối tác có thể đặt retry mặc định dù ứng dụng không hề gọi `@Retryable`. Đọc tài liệu cấu hình của SDK/HTTP transport thực tế và kiểm chứng qua stub với lỗi nhất định. Nếu SDK không cho điều khiển retry, tầng trên có thể phải **giảm hoặc bỏ retry bổ sung** và điều chỉnh deadline/budget để bù.

## 14. Gateway, service mesh và orchestration: nơi khuếch đại thường bị bỏ sót

Tại ingress/gateway/service mesh, retry thường được cấu hình theo route, status code, lỗi kết nối hoặc response timeout. Người viết Java có thể không thấy những luật này trong repository của microservice.

```mermaid
sequenceDiagram
    participant C as Caller
    participant G as Gateway (3 attempts)
    participant O as Order service (3 attempts)
    participant W as Warehouse SDK (3 attempts)
    C->>G: Một logical request
    loop Tối đa 3 gateway attempts
        G->>O: Thử gọi Order
        loop Tối đa 3 service attempts
            O->>W: Thử gọi Warehouse
            loop Tối đa 3 SDK attempts
                W--xO: Network / 503
            end
        end
        O--xG: Operation failed
    end
    G-->>C: Cuối cùng thất bại
    Note over C,W: Có thể đã có 27 calls<br/>tới Warehouse API
```

### 14.1. Service mesh có thể không biết nghiệp vụ

Gateway nhìn thấy `POST` và `503`, nhưng không biết server đã tạo đơn trước khi response mất hay chưa. Một cấu hình retry ở mesh áp dụng “mọi 5xx” có thể nhân đôi thao tác; kể cả GET, tăng mạnh lưu lượng có thể làm quá tải nhanh hơn.

Thỏa thuận với nhóm platform:

- Disable retry ở gateway/mesh cho những route có side effect, trừ khi đã có bảo đảm rõ.
- Với route GET, nếu retry ở gateway thì cân nhắc **không retry thêm cùng endpoint ở application**.
- Propagate deadline và cancellation; hạn chế attempts ở mọi hop.
- Dùng circuit breaker/rate limiter để giảm tải thay vì tăng số request.
- Ghi metric retry ở **cả gateway và ứng dụng**, có correlation để phân tích amplification.

### 14.2. Workflow/event consumer có thể phát lại toàn bộ công việc

Một job gọi POST, đã gửi thành công nhưng mất response; consumer báo lỗi và queue redeliver job. Nếu chính job cũng retry HTTP 3 lần, còn queue gửi lại 5 lần, tổng số POST có thể rất lớn. **Message redelivery cũng phải được tính là một dạng retry nghiệp vụ**, dù không diễn ra trong HTTP client.

Để an toàn, thiết kế outbox/inbox, idempotent consumer hoặc business operation ID, rồi đối soát theo operation ID xuyên các lần delivery.

## 15. Quan sát: logical requests, attempts và amplification ratio

Chỉ log `"getOrder failed"` một lần mỗi method call sẽ không phát hiện SDK/gateway đang thử lại nhiều lần. Nên đo ở hai cấp:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `logical_requests_total` | Số ý định nghiệp vụ gốc, không tăng khi retry cùng ý định |
| `http_client_attempts_total` | Số HTTP attempts được ứng dụng chủ động tạo |
| `http_transport_exchanges_total` (nếu có) | Số network exchanges thực tế do transport báo |
| `retry_attempts_total` | Tổng attempts bổ sung do retry owner chủ động gửi |
| `retry_denied_total` | Attempts bị chặn bởi budget, deadline, cancellation hoặc policy |
| `retry_recovered_total` | Logical requests thành công sau ít nhất một attempt thất bại |
| `retry_exhausted_total` | Logical requests đã hết max attempts |
| `retry_delay_seconds` | Phân phối thời gian backoff / Retry-After |
| `inflight_requests` / `pool_pending` | Mức cạnh tranh connection/thread và queue |
| `downstream_status_total` | HTTP status thực `429`/`503`..., tách transport failures |

**Amplification ratio** đơn giản:

\[
\mathrm{Amplification}
=\frac{\text{HTTP network attempts đến một đích}}
{\text{logical operations ban đầu gọi đích đó}}.
\]

Nếu một triệu logical GET tạo 1,2 triệu network attempts thì ratio `1,2`; 200.000 attempts là bổ sung. Với fan-out, tính ratio **theo downstream/operation** thay vì lấy tổng network attempts của tất cả đối tác chia cho tổng top-level API requests; số 3 trong hệ thống có ba downstream không nhất thiết là retry.

### 15.1. Phân biệt attempt ở các tầng

```text
logical_operation_id=order-lookup-intent-42
partner=warehouse
http_method=GET
route=/v1/orders/{id}
retry_owner=order-adapter
logical_attempt=2
retry_reason=http_503
retry_permit_granted=true
http_status=503
remaining_deadline_ms=850
transport_exchanges=unknown
trace_id=<trace-id>
```

Các trường là **ví dụ telemetry nội bộ**, không phải tên metrics tự động do Spring/Feign cung cấp. Chỉ điền `transport_exchanges` khi instrumentation thực sự có dữ liệu, đừng mặc định bằng `logical_attempt`. Tránh dùng order ID, token, query nhạy cảm hoặc raw request body làm metric labels/cardinality cao.

### 15.2. Alert theo triệu chứng quan trọng

- Amplification ratio tăng nhanh khi downstream `503`/`429` tăng.
- Retry budget cạn kéo dài nhưng original load vẫn tiếp tục tăng.
- `retry_recovered_total` thấp nhưng `retry_attempts_total` cao: retry tốn tài nguyên mà ít cứu được request.
- `pending acquire` tăng đồng thời với retries: pool saturation do traffic phụ thêm.
- p99 latency cao do nhiều attempts và backoff dồn trong cùng deadline.
- Error rate của downstream tăng sau mỗi đợt retry wave đồng bộ.
- Số transaction duplicate tăng sau timeout của POST.

Một hệ thống có nhiều fallback/hedging có thể cần metric riêng cho hedged attempts và duplicate suppression; không gộp tất cả vào retry cho dễ báo cáo.

## 16. Kiểm thử số attempts thực bằng HTTP stub

Mục tiêu kiểm thử retry không chỉ là “cuối cùng trả `200`”, mà còn là **chính xác bao nhiêu request thật được gửi**, **khi nào dừng**, **có giữ business key không** và **có vô tình retry ở tầng khác không**.

### 16.1. Test JDK HttpClient retrier với MockWebServer

Ví dụ dùng JUnit 5, OkHttp MockWebServer có API `okhttp3.mockwebserver` và class `SafeGetRetrier` ở mục 11:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class SafeGetRetrierTest {
    @Test
    void exactlyThreeAttemptsForTwo503Then200() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(503));
        server.enqueue(new MockResponse().setResponseCode(503));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"42\"}"));
        server.start();

        try {
            SafeGetRetrier retrier = new SafeGetRetrier(
                HttpClient.newHttpClient(),
                Duration.ofSeconds(3),
                () -> true); // Test có vô hạn permit, nhưng max attempts=3.

            var response = retrier.get(server.url("/v1/orders/42").uri());

            assertEquals(200, response.statusCode());
            assertEquals(3, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void doesNotRetryBeforeLongRetryAfter() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(429)
            .addHeader("Retry-After", "30"));
        server.start();

        try {
            SafeGetRetrier retrier = new SafeGetRetrier(
                HttpClient.newHttpClient(),
                Duration.ofSeconds(2),
                () -> true);

            var response = retrier.get(server.url("/limited").uri());

            assertEquals(429, response.statusCode());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Hai test xác minh rằng phép đếm network requests và giới hạn `Retry-After` đúng với request thật. Với test timing phụ thuộc jitter, dùng deadline đủ rộng và không khẳng định độ trễ chính xác tới mili giây; để test chính sách thời gian quyết định một cách deterministic, tách `Clock`, random supplier và sleeper thành dependency có thể điều khiển.

### 16.2. Test mô phỏng số attempt nhân lên khi lồng hai tầng

Test đơn vị sau cố ý biểu diễn **phản mẫu**, không khuyến nghị đem vào production:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class NestedRetryAmplificationTest {
    private static void repeatUpTo(int maxAttempts, Runnable operation) {
        RuntimeException last = null;
        for (int i = 0; i < maxAttempts; i++) {
            try {
                operation.run();
                return;
            } catch (RuntimeException ex) {
                last = ex;
            }
        }
        throw last;
    }

    @Test
    void twoLayersOfThreeAttemptsBecomeNineCalls() {
        AtomicInteger networkAttempts = new AtomicInteger();

        assertThrows(IllegalStateException.class, () ->
            repeatUpTo(3, () ->
                repeatUpTo(3, () -> {
                    networkAttempts.incrementAndGet();
                    throw new IllegalStateException("503 simulated");
                })));

        assertEquals(9, networkAttempts.get());
    }
}
```

Ở đây inner retry có 3 attempts và outer retry có 3 attempts, nên `9` được quan sát khi tất cả đều thất bại. Bài học là phép đếm **phát sinh từ cấu trúc call**, không chỉ là lý thuyết toán học. Production nên chỉ có một owner và không viết helper `repeatUpTo` bắt mọi RuntimeException như ví dụ phản mẫu.

### 16.3. Test retry budget đã cạn

Với `SafeGetRetrier`, dùng `BooleanSupplier` cho phép một lần retry, sau đó từ chối. Bổ sung method vào `SafeGetRetrierTest` cùng các imports của mục 16.1 và `java.util.concurrent.atomic.AtomicInteger`:

```java
@Test
void budgetDeniesThirdAttemptEvenWhenMaxAllowsIt() throws Exception {
    MockWebServer server = new MockWebServer();
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(200));
    server.start();

    try {
        AtomicInteger permitChecks = new AtomicInteger();
        SafeGetRetrier retrier = new SafeGetRetrier(
            HttpClient.newHttpClient(),
            Duration.ofSeconds(3),
            () -> permitChecks.getAndIncrement() == 0);

        var response = retrier.get(server.url("/v1/orders/42").uri());

        assertEquals(503, response.statusCode());
        assertEquals(2, server.getRequestCount());
        assertEquals(2, permitChecks.get());
    } finally {
        server.shutdown();
    }
}
```

Mẫu này kiểm tra **thứ tự**: chỉ xin retry permit khi cần có attempt mới. Lần đầu không tiêu thụ token; lần thứ hai được cấp, lần thứ ba bị từ chối dù `MAX_ATTEMPTS=3`. Trong ứng dụng thật, token budget phải thread-safe, dùng chung scope phù hợp và không reset mỗi logical request.

### 16.4. Ma trận test áp dụng cho mọi HTTP client

| Tình huống | Assert cần có |
| --- | --- |
| GET `503`, `503`, `200` | Tối đa 3 attempts và kết quả cuối `200` |
| GET `503` lặp > max attempts | Dừng đúng tổng số attempts, không vòng vô hạn |
| GET `429` + `Retry-After: 30`, deadline 2 giây | Không gửi retry sớm, chỉ một attempt |
| GET `503` + HTTP-date quá xa | Không override deadline để ngủ rất lâu |
| Budget rỗng sau attempt đầu | Không phát sinh retry dù max attempts chưa hết |
| Caller đã cancel | Không gửi thêm request, dọn transport/worker |
| TLS hostname/certificate lỗi | Không retry và không tắt TLS validation |
| `200` JSON sai schema | Không bị coi là lỗi `503` rồi retry vô hạn |
| POST sau server commit mất response | Không tạo giao dịch trùng; key được giữ/đối soát |
| PUT `If-Match` nhận `412` | Không bỏ precondition rồi retry |
| Upload body một lần | Không gửi lại stream đã tiêu thụ |
| Gateway + SDK + application retry | Đếm attempts **trên server**, không chỉ method call |
| HTTP client recovery ẩn | Số network exchanges có thể khác số attempts của adapter; phải đo |
| Nhiều callers cùng `503` | Token bucket giới hạn aggregate retries |
| Fan-out gồm nhiều downstream | Budget theo partner, không tính nhầm fan-out bình thường |
| Downstream chậm + pool đầy | Deadline/acquire timeout và bulkhead ngăn queue vô hạn |
| Retry + circuit breaker | Kiểm chứng thứ tự thực và số lần gọi backend |
| Fallback gọi lại endpoint | Cũng tiêu hao attempt/budget |
| Queue redelivery sau HTTP timeout | Cùng operation ID, không tạo side effect mới |
| Load test sau thời gian idle | Không sinh bão retry vì connection stale |

MockWebServer phù hợp xác minh số HTTP requests và status trên loopback; để kiểm tra reset giữa body, TLS, proxy, service mesh retry hoặc LB idle timeout, cần HTTP/HTTPS stub/fault injection với **transport thực** và cấu hình gần deployment.

## 17. Quy trình xử lý sự cố “retry storm”

Khi downstream báo `503` tăng và CPU/connection pool cạn, thực hiện theo thứ tự:

1. **Dừng khuếch đại trước.** Điều chỉnh config retry ở gateway/service/SDK theo phương án an toàn đã duyệt, giới hạn attempts và/hoặc bật circuit breaker/load shedding. Không tăng max attempts để “cứu thành công”.
2. **Đo logical vs network attempts.** Tính amplification ratio theo partner, route và time window; đừng nhầm ba downstream fan-out với ba retries.
3. **Vẽ call graph.** Ghi mọi vị trí retry, kể cả transport, SDK, gateway, service mesh, job redelivery và fallback.
4. **Xác định retry owner.** Chọn tầng có đủ contract, deadline và idempotency; vô hiệu hóa/giới hạn các tầng retry application-level còn lại.
5. **Phân loại lỗi thực.** Tách HTTP `429`/`503`, reset, connect timeout, TLS, JSON hỏng và caller cancellation.
6. **Kiểm tra budget và quota.** Thiết lập hạn mức retry tổng theo partner, limit concurrency, pending acquire và rate.
7. **Điều chỉnh backoff.** Jitter để tránh synchronized waves; tôn trọng `Retry-After`, deadline và cancellation.
8. **Kiểm tra side effects.** Đối soát POST/PATCH có outcome không xác định, tìm duplicate business operations.
9. **Chạy thử trên stub/fault injection.** Assert số attempts thật và số transaction thực sự commit, kiểm tra cả network recovery ẩn.
10. **Rollout có quan sát.** Theo dõi error rate, p95/p99, retries per logical operation, retry budget exhaustion, pool saturation và chi phí đối tác; có phương án rollback.

**Không khắc phục outage bằng cách bật retry mạnh hơn ở mọi tầng.** Điều đó có thể tạm làm đẹp một metric success rate cục bộ nhưng làm toàn bộ hệ thống yếu hơn.

## 18. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mỗi tầng tự đặt `maxAttempts=3` | Attempts nhân lên 3×3×3 | Xác định một retry owner theo call path |
| Nhầm `maxRetries` với `maxAttempts` | Thêm một attempt ngoài dự kiến mỗi tầng | Ghi rõ total vs additional attempts |
| Chỉ tính retry trong service, bỏ qua gateway/SDK | Amplification ratio thấp giả | Instrument từ server/gateway và HTTP stack |
| Retry mọi HTTP `5xx` | Retry lỗi logic cố định và POST có side effect | Allowlist transient status theo contract |
| Retry `429` sau jitter 200ms dù `Retry-After: 30` | Vi phạm rate limit, bị chặn lâu hơn | Chờ đủ hoặc dừng khi deadline không cho phép |
| Đặt timeout **trước** `retryWhen` nhưng tưởng là tổng | Logical request vượt SLO nhiều lần | Đặt overall deadline bao trùm retry/backoff |
| Không có retry budget tổng | Load lớn sinh vô số attempts dù mỗi request có limit | Token budget theo partner, giới hạn concurrency |
| Tạo token bucket riêng cho mỗi request | Budget thực tế không giới hạn aggregate | Dùng shared/cluster-aware admission control |
| Retry POST chỉ vì JSON có thể serialize lại | Tạo đơn/thanh toán trùng | Idempotency key được server hỗ trợ hoặc đối soát |
| Sau timeout tạo idempotency key mới | Mất khả năng dedupe cùng ý định | Giữ key qua mọi attempt của một business operation |
| Nuốt `InterruptedException` rồi retry | Vẫn gửi traffic sau khi caller hủy | Propagate/restore cờ và dừng |
| Dùng `retry()` không filter ở WebClient | Retry lỗi auth/schema/validation | Predicate rõ status/exception và deadline |
| Để decoder và Retryer Feign đều “thông minh” | Retry ẩn khó truy vết | Ghi rõ trách nhiệm, cấu hình per-client |
| Tắt hết transport recovery mà không đánh giá | Tăng lỗi stale connection/route failure | Đo, chọn mức recovery phù hợp |
| Hedging mà không tính là extra attempts | Tăng tải đột biến ở tail latency | Budget chung cho retry và hedge khi cần |
| Fallback gọi lại cùng API không tính vào quota | Khuếch đại âm thầm | Đếm mọi network exchange |
| Ghi raw request URL/token để debug retries | Rò PII/credential, metric cardinality cao | Route template, redaction, IDs an toàn |
| Chỉ test “sau retry thành công” | Không biết đã gửi 2 hay 20 requests | Assert server-side request count và timings |

## 19. Bài tập suy luận

**Tình huống 1.** Gateway tối đa 2 attempts, service tối đa 3, SDK tối đa 4. Trong outage, tối đa bao nhiêu network attempts đi tới đích nếu không có deadline/budget ngăn?

**Đáp án:** `2 × 3 × 4 = 24`. Đây là cận trên trong điều kiện tất cả retry conditions xảy ra và mọi attempt đủ thời gian chạy. Không phải 2+3+4=9.

**Tình huống 2.** 1.000 logical GET/s, mỗi GET có tối đa 3 attempts. Team dự định thêm retry budget 10% traffic gốc. Budget tối đa bao nhiêu retries/s?

**Đáp án:** Khoảng `100 attempts bổ sung/s` ở giả định lưu lượng và policy đã nêu; `maxAttempts=3` vẫn là giới hạn của từng operation. Budget có thể từ chối retry ngay cả khi chưa dùng hết 3 attempts.

**Tình huống 3.** API `POST /payments` timeout sau khi client gửi đủ body. Gateway sẽ tự retry tối đa hai lần vì “HTTP timeout là transient”. Nguy cơ gì?

**Đáp án:** Server có thể đã commit. Body replayable không đủ để đảm bảo an toàn. Disable/giới hạn retry gateway cho route này, dùng idempotency key hoặc đối soát.

**Tình huống 4.** WebClient có `.timeout(2s).retryWhen(Retry.backoff(2,...))`. Có chắc overall deadline 2 giây?

**Đáp án:** Không. `timeout` đặt trước retry có thể giới hạn từng attempt, rồi retry bắt đầu một upstream subscription khác. Đặt deadline bao trùm toàn bộ chuỗi (thường sau `retryWhen`) và kiểm thử network cancellation.

**Tình huống 5.** Server trả `429 Retry-After: 20`, caller còn 1 giây. Có nên giới hạn delay thành 1 giây rồi thử lại không?

**Đáp án:** Không. Rút ngắn dưới thời gian server yêu cầu có thể vi phạm quota. Dừng retry, trả kết quả `429` hoặc lỗi đã chuẩn hóa để caller xử lý sau.

**Tình huống 6.** OkHttp có retry khi lỗi kết nối, service dùng Resilience4j, mesh cũng retry. Sau khi chỉ bỏ Resilience4j, lỗi vẫn tạo nhiều attempts. Vì sao?

**Đáp án:** Transport recovery và mesh retry còn tồn tại. Cần kiểm kê cả hai, xác định tính an toàn và đo request count trên downstream; không chỉ tìm annotation Java.

**Tình huống 7.** Có ba API downstream được gọi một lần trong một logical request. Telemetry thấy 3 HTTP calls/logical request. Có kết luận “amplification ratio=3 do retry” không?

**Đáp án:** Không. Đó có thể là fan-out bình thường. Cần tính ratio **theo downstream operation** hoặc theo call graph và phân biệt original calls với retry attempts.

**Tình huống 8.** `GET` lỗi `503` lần đầu, token bucket không còn token, maxAttempts=3 và deadline còn 5 giây. Nên làm gì?

**Đáp án:** Không retry chỉ vì còn attempts/time. Trả lỗi `503` đã quan sát; retry budget là cơ chế bảo vệ tải downstream.

## 20. Checklist triển khai production

### Chính sách và topology

- [ ] Vẽ call graph có gateway, service, SDK, HTTP transport, mesh, job redelivery và fallback.
- [ ] Ghi rõ **total attempts** và **additional retries** tại mọi cấu hình.
- [ ] Chọn một tầng retry owner cho từng downstream operation, tránh policy application-level trùng nhau.
- [ ] Xác minh retry mặc định thực tế của Feign, OkHttp, Apache HC5, JDK HttpClient và proxy theo version.
- [ ] Không đặt retry ở gateway/mesh cho POST/PATCH có side effect nếu không có contract.
- [ ] Tách fan-out, hedging và redirect khỏi retry tuần tự khi tính lưu lượng.

### An toàn, quota và deadline

- [ ] Phân loại HTTP status, transport error, JSON/schema error và cancellation riêng.
- [ ] Retry chỉ khi method/idempotency/body replayability cho phép.
- [ ] Dùng idempotency key ổn định cho cùng business intent; có cơ chế đối soát outcome unknown.
- [ ] Có max attempts, shared retry budget, concurrency/bulkhead và overall deadline.
- [ ] Backoff có jitter nhưng không thử sớm hơn `Retry-After`.
- [ ] Dừng retry khi caller cancel, thread interrupted hoặc deadline không còn.
- [ ] Không có queue retry vô hạn hoặc retry chồng giữa task/job và HTTP client.

### Quan sát và kiểm chứng

- [ ] Đo logical requests, retry attempts, transport exchanges (nếu có), amplification ratio và recovery value.
- [ ] Metric theo partner/route template, không gắn token, PII, raw URL hoặc body làm label.
- [ ] Có HTTP stub test assert **số attempts thật**, timeout, budget rỗng, Retry-After, 503→200 và lỗi TLS.
- [ ] Test POST commit rồi mất response: không nhân đôi transaction.
- [ ] Test cấu hình gateway/SDK/transport và fault injection, không chỉ mock service method.
- [ ] Rollout theo canary, so sánh p99, error rate, retry traffic, connection pool pressure và downstream quotas.

**Ghi nhớ:** Retry là **lưu lượng thật và có thể tạo tác dụng phụ thật**. Khi nhiều tầng tự retry cùng một operation, số attempts có thể **nhân nhau**, khiến downstream càng quá tải càng bị gọi nhiều hơn. Giải pháp là **một retry owner có ngữ cảnh**, **max attempts + retry budget + overall deadline**, **backoff có jitter và tôn trọng `Retry-After`**, cùng **idempotency/đối soát** và **đo network attempts thực**. Một HTTP client tin cậy không phải client thử nhiều nhất, mà là client biết **khi nào không được thử lại**.
