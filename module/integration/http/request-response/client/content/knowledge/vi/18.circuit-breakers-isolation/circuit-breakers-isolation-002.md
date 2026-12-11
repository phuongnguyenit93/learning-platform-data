# Phân biệt timeout, retry, circuit breaker, bulkhead và rate limiter

Một ứng dụng tích hợp HTTP có thể gặp nhiều kiểu sự cố: upstream không trả lời đúng hạn, gateway báo **503 Service Unavailable**, hệ thống đối tác trả **429 Too Many Requests**, một endpoint chậm giữ kín connection pool hoặc một lỗi kéo dài khiến mọi caller tiếp tục dồn yêu cầu vào dịch vụ đã quá tải. Chỉ tăng timeout hoặc thêm retry không giải quyết được tất cả tình huống. Thậm chí, một cấu hình retry thiếu giới hạn có thể làm sự cố lan rộng.

Năm cơ chế thường được sử dụng cùng nhau nhưng có **mục tiêu khác nhau**:

- **Timeout / deadline** giới hạn thời gian một công việc được phép chờ.
- **Retry** thử lại một thao tác có thể phục hồi và an toàn để phát lại.
- **Circuit breaker** tạm ngừng gửi các lời gọi mới khi lịch sử lỗi/chậm cho thấy upstream đang gặp sự cố.
- **Bulkhead** cô lập và giới hạn lượng công việc đang chạy đồng thời để một thành phần chậm không chiếm hết tài nguyên của thành phần khác.
- **Rate limiter** giới hạn tốc độ nhận/gửi yêu cầu theo một đơn vị thời gian hoặc quota.

Bài học thuộc chương **Ngắt mạch và cô lập** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, với mục tiêu thiết kế HTTP client tin cậy: từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Phần này tập trung vào **phân biệt ranh giới trách nhiệm và phối hợp chính sách chống quá tải**, áp dụng cho JDK HttpClient, OkHttp, Spring RestClient và WebClient.

Sau bài học, bạn có thể:

1. Giải thích khi nào dùng timeout, retry, breaker, bulkhead hoặc rate limiter, thay vì dùng sai một cơ chế để thay cơ chế khác.
2. Phân biệt HTTP status **429/503/504** với lỗi DNS/TCP/TLS, timeout local, lỗi deserialize, và lỗi domain như 400/409.
3. Thiết kế retry với **idempotency, Retry-After, exponential backoff, jitter, max attempts, retry budget và overall deadline**.
4. Mô tả máy trạng thái **CLOSED → OPEN → HALF_OPEN** của circuit breaker và ý nghĩa của các phép đo failure rate/slow call rate.
5. Chọn bulkhead semaphore hay thread-pool theo loại workload; tránh chặn Netty event loop và phát sinh hàng chờ không giới hạn.
6. Phân biệt giới hạn concurrency với giới hạn requests/giây, và nhận biết khi cần quota phân tán giữa nhiều instances.
7. Bố trí thứ tự các cơ chế để đo đúng logical operation/attempt, tránh ghi lỗi breaker sai và nhân tải qua retry nhiều tầng.
8. Kiểm thử được tình huống quá tải, tự phục hồi, cancellation và bảo vệ resource bằng server giả lập qua socket.

> **Phạm vi công nghệ:** Ví dụ dùng Java 17+, Spring Framework 6.x, Reactor Core, Resilience4j 2.x và các HTTP transport tương thích khi được nói rõ. API và cách auto-config phụ thuộc phiên bản Spring Boot/Resilience4j; hãy kiểm tra JavaDoc/BOM của dự án trước khi sử dụng. Các con số như 10 calls, 100 requests/giây hay 2 retries là **giả định minh họa**, không phải ngưỡng production mặc định. Host api.example.com chỉ là địa chỉ ví dụ.

## 1. Năm cơ chế giải quyết năm câu hỏi khác nhau

| Cơ chế | Câu hỏi nó trả lời | Đơn vị giới hạn | Tín hiệu chính | Nếu thiếu cơ chế này |
| --- | --- | --- | --- | --- |
| **Timeout** | “Tôi chờ tối đa bao lâu?” | Thời gian/giai đoạn/call | Clock, stage duration, deadline | Request có thể treo quá SLA. |
| **Retry** | “Lỗi này có đáng thử lại không?” | Số attempts và tổng ngân sách retry | Exception/status có khả năng phục hồi | Lỗi ngắn hạn gây thất bại không cần thiết. |
| **Circuit breaker** | “Upstream đang có vẻ hỏng; có nên tiếp tục gọi không?” | Trạng thái dựa trên cửa sổ quan sát | Failure/slow-call rate và mức mẫu | Tiếp tục dồn tải lên downstream đang lỗi. |
| **Bulkhead** | “Có bao nhiêu thao tác được chạy đồng thời?” | In-flight operations/permits/threads | Concurrency, queue fullness | Một upstream chậm chiếm hết thread/connection. |
| **Rate limiter** | “Có bao nhiêu yêu cầu được cho phép theo thời gian?” | Request tokens/quota trên khoảng thời gian | Requests/s hoặc quota | Vượt giới hạn tốc độ, gây 429/throttling. |

**Đừng dùng timeout để thay bulkhead.** Dù mỗi call có timeout 5 giây, một ứng dụng vẫn có thể khởi tạo 10.000 calls đồng thời, làm cạn pool và bộ nhớ. **Đừng dùng bulkhead để thay rate limiter.** Một semaphore chỉ cho 10 calls đồng thời vẫn có thể phát hàng nghìn request/giây khi upstream trả lời rất nhanh.

### 1.1. Sơ đồ phối hợp các lớp bảo vệ

~~~mermaid
flowchart TD
    A["Business caller và overall deadline"] --> B["Admission: rate limiter / bulkhead"]
    B --> C{"Circuit breaker có cho gọi?"}
    C -->|Không: OPEN| D["Fail-fast hoặc fallback hợp lệ"]
    C -->|Có| E["HTTP attempt có timeout"]
    E --> F["DNS / pool / TCP / TLS / HTTP"]
    F -->|"Success"| G["Validate response và trả kết quả"]
    F -->|"Error / timeout"| H{"Được retry an toàn? Còn budget?"}
    H -->|Có| I["Backoff + jitter + Retry-After"]
    I --> B
    H -->|Không| J["Trả lỗi có ngữ nghĩa"]
~~~

Sơ đồ chỉ mô tả **một phương án tổ chức**, không phải thứ tự bắt buộc của mọi thư viện. Nơi đặt bulkhead và rate limiter so với retry có ảnh hưởng lớn: mỗi attempt có thể phải xin quota mới, hoặc cả logical operation giữ một permit qua thời gian backoff. Ta sẽ phân tích cụ thể ở phần sau.

### 1.2. Phân biệt một logical operation với các HTTP attempts

Một logical operation **getInventory("SKU-42")** có thể thực hiện:

~~~text
Logical operation: GET inventory/SKU-42, overall deadline 3s
  Attempt 1 -> HTTP 503
  Backoff 200ms
  Attempt 2 -> HTTP 200
Result: success; 1 logical operation, 2 HTTP attempts.
~~~

**Timeout tổng** thường tính trên toàn logical operation; **per-attempt timeout** áp cho một request mạng. **Rate limiter** có thể tính mỗi HTTP attempt để bảo vệ upstream; **bulkhead** có thể giới hạn attempts hoặc logical operations; **breaker** có thể đo từng attempt hoặc kết quả cuối tùy vị trí decorator. Nếu metric không phân biệt các khái niệm này, một retry thành công có thể bị hiểu nhầm là “upstream luôn khỏe”.

## 2. Chọn đúng cơ chế từ triệu chứng thực tế

| Triệu chứng | Cơ chế nên xem trước | Những yếu tố bổ sung |
| --- | --- | --- |
| Một request chờ mãi, upstream không kết thúc response body. | **Read timeout và overall deadline**. | Cancel/cleanup response, streaming limit. |
| Thỉnh thoảng GET gặp 502 trong 100 ms rồi phục hồi. | **Retry có giới hạn**. | Jitter, idempotency, deadline, breaker. |
| 90% requests tới payment gateway liên tục bị 503. | **Circuit breaker** để fail-fast khi đủ bằng chứng. | Backoff, rate limiter, fallback an toàn. |
| 20 stream exports lâu làm toàn bộ thread/pool phục vụ lookup bị kẹt. | **Bulkhead/isolation**. | Tách pool, giới hạn downloads, cancellation. |
| API đối tác cho 100 requests/giây, client gửi 500 requests/giây. | **Rate limiter**. | Quota theo API key, Retry-After, distributed coordination. |
| HTTP 429 có Retry-After: 30. | **Rate limiter và retry policy tôn trọng hint**. | Deadline và kiểm tra quota. |
| Pool acquire timeout tăng khi concurrent calls tăng. | **Bulkhead/admission control**, xử lý response body và pool sizing. | Không retry ngay khi local pool đã bão hòa. |
| POST timeout sau khi gửi body, server có thể đã tạo đơn. | **Deadline + idempotency/reconciliation**. | Không tự retry nếu chưa có bảo đảm chống trùng. |
| DNS/TLS sai cấu hình liên tục. | **Phân loại lỗi và sửa cấu hình**. | Breaker có thể giảm tải, nhưng retry không chữa certificate sai. |

Năm cơ chế này không giải quyết **SSRF, auth, validation, encryption hoặc circuit riêng của upstream**. Dù có breaker và limiter, HTTP client vẫn phải kiểm tra URI, redirect, TLS certificate và không gửi Authorization sang host không tin cậy.

## 3. Timeout: bảo vệ thời gian, không tự hạn chế tải

Timeout là ngưỡng ngừng chờ; thực tế HTTP call có nhiều giai đoạn khác nhau:

~~~text
Start logical call
  -> admission queue / bulkhead wait
  -> HTTP pool acquire wait
  -> DNS resolution
  -> TCP connect
  -> TLS handshake
  -> upload request headers/body
  -> wait response headers
  -> read response body
  -> decode/validate
  -> maybe retry + backoff
End logical call
~~~

| Timeout | Phạm vi chủ yếu | Lỗi thường gặp nếu cấu hình thiếu |
| --- | --- | --- |
| **Pool acquisition timeout** | Chờ một connection được cấp từ pool. | Backlog nội bộ làm caller hết SLA trước khi request đi. |
| **Connect timeout** | TCP connection establishment. | Thread/operation chờ mạng không thiết lập được. |
| **TLS handshake timeout** | Bắt tay TLS, có thể phụ thuộc transport. | Peer chấp nhận TCP nhưng không hoàn tất TLS. |
| **Read/response timeout** | Chờ dữ liệu response, có thể là idle interval. | Server ngừng gửi body nhưng call không kết thúc. |
| **Write/upload timeout** | Chờ network write, hoặc upload progress. | Gửi body lớn bị tắc do peer không đọc. |
| **Per-attempt timeout** | Một lần HTTP attempt. | Một attempt chậm làm retry loop không tiến triển. |
| **Overall deadline** | Toàn logical operation, bao gồm retries/backoff nếu bố trí đúng. | Tổng thời gian vượt SLA dù từng attempt đúng timeout riêng. |

### 3.1. Timeout không phải HTTP 408 hay 504

- **HTTP 408 Request Timeout** là status do một HTTP peer trả.
- **HTTP 504 Gateway Timeout** là status do gateway trả khi không nhận được response upstream kịp thời.
- **Client connect/read timeout** thường là lỗi transport không có HTTP status thực.
- **Bulkhead/limiter rejection** là lỗi local admission và có thể xảy ra trước khi mở TCP connection.
- **Circuit breaker OPEN** là lỗi bị từ chối tại ứng dụng; nó không phải response HTTP 503 từ upstream.

Nếu gateway chuyển các lỗi local thành response 503 cho **caller của chính gateway**, vẫn phải giữ **failure kind gốc** trong metrics và error object. Không để một lỗi cấu hình pool biến thành thống kê “đối tác trả 503”.

### 3.2. Deadline tổng bao phủ nhiều attempts

Giả sử một lần GET có response timeout 2 giây, policy thử tối đa ba attempts, backoff giữa attempts 500 ms:

~~~text
Attempt 1: chờ 2.0s -> timeout
Backoff 1: 0.5s
Attempt 2: chờ 2.0s -> timeout
Backoff 2: 0.5s
Attempt 3: chờ 2.0s -> timeout
Total: khoảng 7.0s, chưa kể pool/connect/decode.
~~~

Nếu SLA là 3 giây, **overall deadline 3 giây** phải chặn cả retry loop. Một lựa chọn tốt là trước mỗi attempt, tính **remaining deadline** rồi giới hạn các lần chờ, bao gồm bulkhead, rate limiter, pool, connect, retry delay và response read.

### 3.3. Ví dụ WebClient: timeout đặt ngoài retry

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(error ->
                        error instanceof WebClientResponseException ex
                                && (ex.getStatusCode().value() == 502
                                || ex.getStatusCode().value() == 503
                                || ex.getStatusCode().value() == 504)))
        .timeout(Duration.ofSeconds(3));
~~~

**Retry.backoff(2, ...)** nghĩa là tối đa **hai lần retry sau attempt đầu**. **timeout(3s)** đặt **sau retryWhen**, vì vậy bao phủ toàn publisher gồm attempts và backoff. Code này cố ý **không retry mọi exception**, không retry 400/401/404/409 và không tự phát lại POST. Nó chưa xử lý Retry-After; phần retry tiếp theo bổ sung chính sách cần thiết.

Với RestClient/JDK HttpClient/OkHttp đồng bộ, timeout tại transport chưa chắc bao trùm toàn retry loop do ứng dụng viết. Nếu dùng một thread chờ Future để thực hiện overall deadline, việc cancel/interrupt có thể là best effort; nó **không đảm bảo** request bị dừng ở server hoặc tài nguyên được release ngay lập tức.

### 3.4. Timeout không phải circuit breaker

Một request hết 2 giây không có nghĩa upstream chắc chắn đang hỏng. Có thể thread bị chặn trong pool, DNS, local CPU quá tải hoặc caller áp deadline quá ngắn. Nếu breaker ghi **mọi timeout** là lỗi upstream, nó có thể mở vì cấu hình của **chính client**. Hãy phân loại nguyên nhân, route và tầng gây timeout trước khi chọn loại sự kiện được tính vào breaker.

## 4. Retry: chỉ thử lại khi có cơ hội và an toàn

Retry tạo thêm HTTP attempts nhằm vượt qua lỗi tạm thời, nhưng **không phải công cụ chữa mọi exception**. Với mỗi attempt, phải trả lời:

1. **Lỗi có khả năng phục hồi không?** 502/503/504 có thể tạm thời; 400, 401, 403, 409, 412 và JSON decode error thường cần sửa điều kiện.
2. **Method/operation có an toàn để phát lại không?** GET/HEAD thường dễ retry; POST/PUT/DELETE cần xem idempotency và API contract.
3. **Request body có phát lại được không?** InputStream chỉ dùng một lần có thể không replay được.
4. **Có idempotency key được server hỗ trợ không?** Header tự thêm không tạo bảo đảm.
5. **Còn overall deadline và retry budget không?** Không bắt đầu một attempt chắc chắn không kịp.
6. **Có Retry-After hợp lệ không?** Không retry trước thời gian đối tác yêu cầu.
7. **Nhiều instances có cùng retry đồng loạt không?** Dùng exponential backoff + jitter, giới hạn retries toàn hệ thống.

### 4.1. Retryable không chỉ phụ thuộc mã HTTP

| Tình huống | Policy đề xuất | Vì sao |
| --- | --- | --- |
| GET + HTTP 502/503/504 | Retry có giới hạn nếu còn deadline và upstream còn khả năng phục hồi. | Lỗi gateway/server có thể ngắn hạn. |
| GET + HTTP 429 | Retry sau Retry-After nếu deadline/quota cho phép. | Gửi lại ngay sẽ tiếp tục bị throttle. |
| GET + HTTP 404 | Thường không retry; đôi khi cần polling theo contract eventual consistency. | Không có tài nguyên không tự đổi thành thành công vì retry liên tục. |
| GET + HTTP 400/401/403 | Không retry cùng request vô điều kiện. | Input/auth/permission sai. |
| HTTP 501 Not Implemented | Không retry chỉ vì là 5xx. | Server thường vẫn không hỗ trợ thao tác. |
| POST tạo đơn + 504 hoặc client timeout | Chưa biết kết quả; không retry thiếu bảo đảm chống trùng. | Server có thể đã commit rồi mất response. |
| Connect timeout trước khi gửi body | Có thể cân nhắc retry sau phân loại nguyên nhân. | Vẫn cần deadline, DNS/TLS policy và tránh storm. |
| Pool acquire timeout | Thường không retry ngay; xem local capacity. | Retry làm pending queue tệ hơn. |
| Codec/JSON malformed | Không retry mặc định. | Contract mismatch hiếm khi khỏi bằng cách lặp. |

**HTTP semantics của method chưa thay thế được contract nghiệp vụ.** PUT và DELETE được định nghĩa là idempotent theo semantics, nhưng API đối tác có thể gắn side effects bổ sung, hoặc request chứa điều kiện If-Match/sequence cần xử lý lại theo trạng thái mới. POST có thể retry nếu server hỗ trợ **idempotency key** với phạm vi/thời hạn rõ ràng.

### 4.2. Exponential backoff và jitter

Một công thức minh họa:

\[
\text{backoff}_k=\min(B_{\max},\,B_0 2^{k-1})
\]

Với base delay \(B_0=200\text{ ms}\), tối đa \(B_{\max}=2\text{ s}\):

| Lần retry | Backoff danh nghĩa | Với jitter |
| --- | ---: | --- |
| 1 | 200 ms | Chọn một giá trị theo policy đã định. |
| 2 | 400 ms | Tránh tất cả client cùng retry chính xác sau 400 ms. |
| 3 | 800 ms | Tiếp tục giãn attempts. |
| 4 | 1.600 ms | Đảm bảo không vượt deadline tổng. |
| 5 trở đi | Tối đa 2.000 ms | Vẫn phải có max attempts và budget. |

**Jitter** ngăn các instance cùng retry theo nhịp đồng bộ. Đừng thêm jitter theo cách khiến retry **sớm hơn Retry-After hợp lệ** mà server yêu cầu.

### 4.3. Retry-After là tín hiệu từ server

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2015 07:28:00 GMT
~~~

Header này có thể là **số giây thập phân không âm** hoặc **HTTP-date**. Khi retry được phép, dùng nguyên tắc:

\[
\text{delay}=\max(\text{local backoff với jitter},\ \text{Retry-After hợp lệ})
\]

Nếu server yêu cầu chờ **30 giây**, còn deadline chỉ **2 giây**, dừng logical call hoặc dùng deferred job có lưu trạng thái nếu nghiệp vụ cho phép. Không rút xuống 1 giây rồi gửi lại “để thử vận may”. Validate HTTP-date, giới hạn trị quá lớn, tránh overflow; với ngày đã qua, không tạo delay âm.

### 4.4. Retry storm và retry amplification

~~~mermaid
flowchart LR
    A["Upstream bắt đầu chậm"] --> B["Client request timeout"]
    B --> C["Retry đồng loạt ngay"]
    C --> D["Thêm số attempts vào upstream"]
    D --> E["Queue dài, latency tăng"]
    E --> B
~~~

Giả sử một logical request đi qua **gateway A**, **service B** và **client C**. Nếu mỗi tầng đều retry thêm hai lần, trong kịch bản xấu có thể phát sinh **3 × 3 × 3 = 27 attempts** ở tầng cuối cho một request đầu vào. Thường nên xác định **một tầng sở hữu retry** cho một loại lỗi, giới hạn budget và truyền deadline chung.

Không nhét retry loop vào **status handler** của RestClient hoặc WebClient. Status handler nên phân loại response có cấu trúc, còn retry layer xét method, idempotency, body replay, Retry-After, quota và deadline.

## 5. Circuit breaker: bảo vệ khi upstream có dấu hiệu hỏng kéo dài

**Circuit breaker** không phải một loại timeout, cũng không phải một retry scheduler. Nó quan sát kết quả của các lần gọi và **ngăn phần lớn lời gọi mới** khi lỗi/chậm vượt ngưỡng trong một cửa sổ đủ ý nghĩa. Nhờ đó ứng dụng có thể fail-fast, giảm số request vô ích tới hệ thống đối tác và giải phóng capacity cho xử lý khác.

### 5.1. Ba trạng thái kinh điển

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call rate vượt ngưỡng sau khi đủ mẫu
    OPEN --> HALF_OPEN: Đủ thời gian chờ, cho phép probe
    HALF_OPEN --> CLOSED: Probe cho thấy upstream phục hồi
    HALF_OPEN --> OPEN: Probe vẫn lỗi/chậm
~~~

| Trạng thái | Hành vi | Có gửi request đến upstream? |
| --- | --- | --- |
| **CLOSED** | Cho request đi qua, cập nhật kết quả vào sliding window. | Có, nếu không bị lớp khác từ chối. |
| **OPEN** | Từ chối gần như ngay lập tức; không tiếp tục dồn tải. | Không cho những lời gọi bị breaker chặn. |
| **HALF_OPEN** | Cho **số lượng probe giới hạn** để kiểm tra upstream đã khỏe chưa. | Chỉ các probe được phép. |

Một số implementation như Resilience4j còn có trạng thái đặc biệt (**DISABLED**, **FORCED_OPEN**, **METRICS_ONLY**) dùng cho vận hành/test. Không coi các trạng thái đặc biệt này là một phần bắt buộc của mọi circuit breaker.

### 5.2. Failure-rate threshold phải đi kèm số mẫu tối thiểu

Giả sử cấu hình:

~~~text
slidingWindowSize = 20 calls
minimumNumberOfCalls = 10 calls
failureRateThreshold = 50%
waitDurationInOpenState = 30s
permittedNumberOfCallsInHalfOpenState = 3
~~~

Sau **2 lỗi trên 2 lời gọi**, breaker **không nên vội OPEN** nếu chưa đạt minimumNumberOfCalls=10. Khi đủ mẫu, ví dụ **6/10 calls được tính là failures**, failure rate 60% vượt ngưỡng 50% nên breaker có thể OPEN theo rule.

Những giá trị này phụ thuộc cấu hình thực tế. Nếu threshold đặt 50% và ứng dụng chỉ có 5 requests mỗi giờ, nên cân nhắc cửa sổ thời gian và yêu cầu mẫu; một breaker mở quá nhanh từ dữ liệu ít có thể che kết quả thật.

**Sliding window không phải giới hạn concurrency.** Circuit breaker dạng count-based/time-based ghi nhận kết quả các calls hoàn tất và dùng chúng để ra quyết định; nó không tự giới hạn số requests đồng thời đang bay. Ngay cả khi CLOSED, 10.000 calls vẫn có thể khởi phát nếu không có bulkhead/rate limiter.

### 5.3. Slow-call rate và timeout

Breaker có thể ghi nhận **slow calls** khi thời gian thực thi vượt một ngưỡng, kể cả khi response cuối là 200. Cần phân biệt:

- **Slow call**: hoàn thành sau ngưỡng duration của breaker, có thể vẫn thành công.
- **Timeout**: caller quyết định dừng chờ, thường phát exception/cancel.
- **HTTP 503**: response status thật của upstream.
- **Pool acquire timeout**: có thể chưa gửi gì tới upstream, là local capacity error.
- **Circuit breaker rejection**: call mới bị từ chối ở client, không có request upstream.

Nếu tính tất cả local queue delays là “upstream slow”, breaker có thể OPEN khi pool của chính client quá nhỏ. Hãy xác định measurement boundary: đo **từ lúc xin bulkhead** hay **từ lúc được cấp connection và gửi request**? Không có câu trả lời chung; quan trọng là metric và chính sách cùng một ý nghĩa.

### 5.4. Ví dụ Resilience4j CircuitBreaker

~~~java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig.SlidingWindowType;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowType(SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(70.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .waitDurationInOpenState(Duration.ofSeconds(30))
        .permittedNumberOfCallsInHalfOpenState(3)
        .recordException(error ->
                error instanceof PartnerTransientHttpException)
        .build();

CircuitBreaker breaker = CircuitBreaker.of(
        "catalog-http", config);
~~~

**PartnerTransientHttpException** là exception do tầng tích hợp định nghĩa và chỉ phát sinh cho những lỗi đã phân loại là transient; ví dụ này cố tình không ghi mọi RuntimeException là lỗi upstream. Nếu upstream có các lỗi mạng riêng muốn tính vào breaker, nên mở rộng predicate có kiểm soát. Tùy version, Resilience4j còn hỗ trợ ignoreExceptions hoặc các predicate; không gắn mọi validation/domain error vào tỷ lệ lỗi.

Để dùng breaker với một supplier đồng bộ:

~~~java
import java.util.function.Supplier;

Supplier<ProductDto> original = () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, original);

ProductDto result = guarded.get();
~~~

**fetchProductFromUpstream** là hàm gateway gọi HTTP thực tế. Khi breaker OPEN, guard có thể ném **CallNotPermittedException** trước khi gọi original. **Exception này không phải một HTTP status từ upstream**; cần metric riêng như **breaker_rejected**.

### 5.5. HALF_OPEN là giai đoạn thử nghiệm có giới hạn

Khi thời gian OPEN đã qua, breaker thường không cho toàn bộ requests đi lại một lúc. Nó chuyển sang trạng thái HALF_OPEN và chỉ cấp một số probe calls. Nếu các probe thành công/đủ nhanh theo ngưỡng, breaker có thể CLOSED; nếu thất bại, nó quay lại OPEN.

**Không coi OPEN 30 giây là “sleep 30 giây rồi tự phục hồi tất cả requests”**. Cần hiểu rõ implementation sẽ chuyển trạng thái chủ động hay theo lời gọi mới, số probe được phép, các probe quá chậm có bị timeout hay không và ngưỡng quyết định khi chưa đủ probe.

### 5.6. Chọn ranh giới breaker

| Phạm vi breaker | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Một breaker cho toàn bộ domain upstream | Đơn giản; hạn chế dồn tải vào một hệ thống lỗi chung. | Một endpoint lỗi có thể chặn cả endpoint khỏe. |
| Một breaker cho từng nhóm endpoint/operation | Giữ isolation: payment-write khác payment-status-read. | Nhiều breaker làm metrics/config phức tạp hơn. |
| Một breaker cho từng URL có ID động | Hầu như không phù hợp. | Cardinality cao, mỗi breaker thiếu mẫu, tốn bộ nhớ. |
| Một breaker dùng chung cho nhiều upstream | Thường không nên. | Upstream A lỗi khiến B bị chặn dù đang khỏe. |

Nên dùng tên **upstream + operation group** ổn định: **catalog-read**, **payment-create**, **payment-status**. Nếu mọi instance có breaker riêng, một instance OPEN không có nghĩa cả cụm đã OPEN. Đây là đặc tính local state, cần hiểu khi thiết kế hệ thống nhiều instances.

### 5.7. Breaker không thay việc kiểm tra lỗi đầu vào

Nếu service gửi ID sai và liên tục nhận **400**, mở breaker không sửa được ID. Nếu mTLS certificate hết hạn, breaker có thể giảm lưu lượng khi lỗi kéo dài nhưng vẫn cần cảnh báo/sửa certificate. Breaker là **cơ chế giảm thiệt hại**, không phải tự phục hồi tất cả kiểu lỗi.

## 6. Bulkhead: giới hạn đồng thời và cô lập tài nguyên

Tên **bulkhead** lấy từ khoang kín trên tàu: một khoang bị ngập không làm toàn bộ tàu chìm. Trong phần mềm, bulkhead **giới hạn số hoạt động cạnh tranh tài nguyên** của một downstream hoặc nhóm nghiệp vụ, để chúng không chiếm hết threads, connection pools, CPU hoặc hàng chờ của phần còn lại.

### 6.1. Semaphore bulkhead và thread-pool bulkhead

| Đặc điểm | **Semaphore bulkhead** | **Thread-pool bulkhead** |
| --- | --- | --- |
| Cơ chế | Giới hạn số calls đồng thời bằng permits. | Dùng nhóm worker threads và queue có giới hạn. |
| Thích hợp | Synchronous hoặc asynchronous calls có vòng đời permit rõ; reactive nếu acquire/release phi chặn. | Tác vụ blocking cần tách khỏi threads của caller. |
| Tài nguyên bổ sung | Không tự thêm threads mới. | Tạo threads và queue cần giám sát. |
| Khi đầy | Từ chối hoặc chờ tối đa theo policy. | Từ chối nếu worker/queue hết capacity. |
| Rủi ro | Giữ permit quá lâu, chờ semaphore trên event loop. | Queue dài, context propagation, thread exhaustion. |
| Không tự làm | Không đặt rate limit/timeout tự động. | Không làm network call trở thành non-blocking. |

**Thread-pool bulkhead** không làm HTTP transport blocking trở thành non-blocking thực sự; nó chỉ chuyển tác vụ blocking sang nhóm threads được cách ly. Với Spring WebClient/Reactor Netty, **không block event loop** để chờ permit. Nếu phải dùng một semaphore trong reactive pipeline, cần chiến lược acquire/release phi chặn hoặc một module operator phù hợp, không gọi blocking acquire trên event-loop thread.

### 6.2. Ví dụ semaphore Bulkhead trong Resilience4j

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(12)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead catalogBulkhead = Bulkhead.of("catalog-read", config);

Supplier<ProductDto> call =
        () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> guarded =
        Bulkhead.decorateSupplier(catalogBulkhead, call);

ProductDto product = guarded.get();
~~~

Với **maxConcurrentCalls(12)**, tối đa 12 protected calls đồng thời giữ permits. **maxWaitDuration(Duration.ZERO)** là policy fail-fast khi hết permits. Lời gọi không được cấp permit có thể ném **BulkheadFullException**, **không phải HTTP 429 hay 503 từ upstream**.

Khi protected supplier kết thúc hoặc ném exception, decorator đảm bảo release permit theo lifecycle của thao tác đồng bộ. Với reactive/async operation, cần đảm bảo permit **được giữ tới terminal signal/cancellation**, không release ngay lúc mới tạo một Mono hoặc Future chưa hoàn tất.

### 6.3. Bulkhead không phải HTTP connection pool

Giả sử WebClient có **maxConnections=20** nhưng bulkhead chỉ cho **12 logical GETs** đồng thời:

- Bulkhead giúp không khởi tạo quá nhiều requests vào pool.
- Pool quản lý socket và pending acquire theo transport.
- Với HTTP/2, 12 requests có thể chia sẻ rất ít socket.
- Với streaming, một call giữ permit bao lâu là quyết định của scope được decorate; nếu release permit trước khi body tải xong, bulkhead có thể không thực sự giới hạn in-flight download.

Ngược lại, pool giới hạn 20 connections **không tương đương** bulkhead 20 logical operations: request có thể chờ pool, HTTP/2 multiplex hoặc dùng nhiều exchanges vì retry/redirect.

### 6.4. Chia bulkhead theo nhóm nghiệp vụ

~~~mermaid
flowchart TD
    A["OrderService"] --> B["Catalog read bulkhead: 12"]
    A --> C["Export download bulkhead: 3"]
    A --> D["Payment create bulkhead: 6"]
    B --> E["Catalog HTTP client / pool"]
    C --> E
    D --> F["Payment HTTP client / pool"]
~~~

Một export mất 5 phút không nên giữ hết capacity dành cho lookup SLA 200 ms. Tuy nhiên, nếu catalog-read và export có hai bulkhead riêng mà vẫn dùng chung pool chỉ có 12 HTTP/1.1 connections, downloads vẫn có thể chiếm socket làm lookups chờ. Để cô lập thực sự, phải xem xét cả **bulkhead, pool, upstream quota và các tài nguyên chia sẻ khác**.

### 6.5. Đợi permit hay fail-fast?

Một bulkhead có thể được cấu hình chờ permit trong một thời gian hữu hạn, nhưng:

- Thời gian chờ permit **tiêu tốn overall deadline**.
- Nếu upstream đang chậm kéo dài, queue lớn chỉ dồn độ trễ.
- Nếu thread đang chờ permit theo kiểu blocking, hệ thống có thể cạn threads trước khi được bảo vệ.
- Nếu caller đã hủy, công việc đang chờ không nên bắt đầu sau khi deadline hết.

Với API request/response có SLA ngắn, **fail-fast hoặc chờ rất ngắn** thường dễ kiểm soát hơn. Với công việc nền có yêu cầu bền vững, cân nhắc durable job queue và worker concurrency, không biến HTTP pool/bulkhead queue trong RAM thành nơi lưu hàng vạn công việc.

### 6.6. BulkheadFullException không phải bằng chứng upstream hỏng

Khi bulkhead từ chối request, upstream có thể **chưa hề nhận gì**. Đừng tính mọi BulkheadFullException vào failure rate của breaker dành cho chất lượng upstream. Nếu breaker nằm **bên ngoài bulkhead**, cần cấu hình ignore/local error mapping hợp lý. Quan sát **bulkhead_available_permissions**, rejected calls và wait duration như local capacity metrics.

## 7. Rate limiter: bảo vệ tốc độ và quota, không giới hạn in-flight một cách trực tiếp

Rate limiter quyết định có cho phép một request bắt đầu **theo tần suất hoặc quota** hay không. Một limiter kiểu token bucket cấp tokens theo tốc độ quy định; một limiter kiểu fixed refresh period cấp quota theo từng khoảng thời gian. Hai cách có burst semantics khác nhau.

Ví dụ đối tác cho **100 requests/giây** trên một API key:

- Pool chỉ có 10 connections vẫn có thể tạo hơn 100 requests/giây nếu response rất nhanh.
- Bulkhead cho 10 calls cùng lúc vẫn có thể bắt đầu hơn 100 calls trong một giây.
- Breaker CLOSED không có nghĩa đối tác cho phép tốc độ tùy ý.
- **Rate limiter** mới là lớp trực tiếp bảo vệ số requests khởi phát theo quota.

### 7.1. Các kiểu rate limit

| Mô hình | Cơ chế trực giác | Điểm cần chú ý |
| --- | --- | --- |
| **Fixed window** | Cho N requests trong một cửa sổ cố định. | Có thể burst sát ranh giới hai windows. |
| **Sliding window** | Đếm requests trong một khoảng thời gian trượt. | Cần state/độ chính xác phù hợp tải. |
| **Token bucket** | Tích tokens theo tốc độ, lấy một token mỗi request. | Cho burst có kiểm soát nhờ bucket capacity. |
| **Leaky bucket** | Làm đều đầu ra như một tốc độ tiêu thụ. | Có thể đưa request vào hàng chờ cần giới hạn. |
| **Resilience4j RateLimiter** | Cho quota theo refresh period tùy cấu hình. | Không mặc nhiên là distributed limiter hoặc token bucket toàn cụm. |

**Rate limit theo API key** khác rate limit theo instance hoặc route. Nếu có 10 instances mỗi instance đặt **100 requests/giây**, tổng có thể lên tới khoảng **1.000 requests/giây**, vượt quota đối tác nếu quota tính chung tenant/API key. Cần **distributed rate limiter**, quota phân bổ per-instance hoặc lớp egress tập trung.

### 7.2. Ví dụ Resilience4j RateLimiter

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

RateLimiterConfig config = RateLimiterConfig.custom()
        .limitForPeriod(100)
        .limitRefreshPeriod(Duration.ofSeconds(1))
        .timeoutDuration(Duration.ZERO)
        .build();

RateLimiter catalogLimiter = RateLimiter.of(
        "catalog-api-key", config);

Supplier<ProductDto> original =
        () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> limited =
        RateLimiter.decorateSupplier(catalogLimiter, original);

ProductDto product = limited.get();
~~~

**limitForPeriod(100)** và **limitRefreshPeriod(1s)** tạo quota trong phạm vi limiter instance theo thuật toán của thư viện, **không cam kết phân bố đều chính xác 100 requests/giây**. **timeoutDuration(Duration.ZERO)** là fail-fast khi không có permit; lời gọi bị từ chối có thể ném **RequestNotPermitted** trước khi gửi HTTP request.

Nếu policy cho phép chờ rate-limit permit, thời gian chờ phải nằm trong overall deadline. Không giữ một request tại limiter 30 giây khi caller chỉ còn 2 giây. Tránh kết hợp ba hàng chờ dài: application queue, limiter wait và pool acquire pending.

### 7.3. HTTP 429 từ upstream khác local rate limiter rejection

| Tình huống | Ai từ chối? | HTTP response có tới không? | Tín hiệu |
| --- | --- | --- | --- |
| **RateLimiter local hết permits** | Client/gateway. | Không cần có response upstream. | RequestNotPermitted hoặc domain capacity error. |
| **HTTP 429 Too Many Requests** | Server/API gateway upstream. | Có. | Status 429; có thể có Retry-After. |
| **HTTP 503 khi quá tải** | Upstream/proxy. | Có. | Status 503; có thể có Retry-After. |
| **BulkheadFullException** | Local bulkhead. | Thường chưa. | Local concurrency rejection. |
| **CircuitBreaker OPEN** | Local breaker. | Không cho request bị chặn. | CallNotPermittedException. |

Không bắt RequestNotPermitted rồi ném một exception với nội dung **“upstream HTTP 429”**. Nếu server phía ứng dụng quyết định trả 429 cho caller theo contract public API của nó, phải phân biệt rõ **response 429 của chính mình** và **429 nhận từ upstream** trong logs/metrics.

### 7.4. Rate limiter cần hiểu quota scopes

Quota có thể theo:

- API key hoặc tenant, không phải mỗi hostname.
- Toàn bộ endpoint hay riêng từng operation.
- Một cửa sổ giây/phút/ngày.
- Số requests, số bytes, số tokens hoặc số thao tác tốn chi phí.
- Từng region, IP hoặc tài khoản.
- Concurrent sessions **và** requests/giây kết hợp.

Nếu upstream trả headers mô tả remaining quota/reset theo contract, có thể sử dụng để cập nhật limiter một cách an toàn. Tuy nhiên, **không giả định tên headers chuẩn thống nhất cho mọi API**, và không tin bất kỳ giá trị reset bất thường nào tới mức treo thread hoặc tạo overflow.

### 7.5. Quota, burst và fairness

Giới hạn **100 requests/giây** không bảo đảm upstream chịu được **100 requests cùng phát trong một mili giây**. Nếu cần smoothing, dùng token bucket/leaky bucket hoặc pacing phù hợp. Khi nhiều tenants chia sẻ client, có thể dùng per-tenant limiter và giới hạn global để tenant lớn không chiếm hết công suất của tenant nhỏ.

Rate limiter cũng không thể sửa một request đơn lẻ mất 90 giây; khi đó cần timeout và có thể bulkhead để giới hạn in-flight work.

## 8. Thứ tự phối hợp: một thay đổi thứ tự có thể đổi toàn bộ ngữ nghĩa

Khi kết hợp năm cơ chế, cần xác định **chúng bảo vệ logical operation hay từng HTTP attempt**. Trong nhiều thư viện decorator, lớp ngoài được gọi trước rồi chuyển quyền điều khiển cho lớp trong. Ví dụ:

~~~text
Caller
  -> Retry (có thể thực thi nhiều attempts)
     -> Rate limiter (mỗi attempt phải có quota)
        -> Bulkhead (mỗi attempt cần concurrency permit)
           -> Circuit breaker (quan sát từng attempt)
              -> HTTP client (per-attempt timeout)
  -> Overall deadline bao trùm toàn logical operation
~~~

Trong bố trí này, một logical operation được retry ba lần có thể:

- Sử dụng **ba permits rate limiter** vì gửi ba HTTP attempts.
- Xin/release **bulkhead permit** riêng cho mỗi attempt.
- Góp **ba kết quả vào sliding window của circuit breaker**, ví dụ 503, 503, 200.
- Dùng tổng thời gian gồm **ba HTTP attempts và hai backoff**.

Nếu circuit breaker được đặt **ngoài Retry**, nó có thể chỉ quan sát **kết quả cuối của logical operation**, ví dụ thành công sau hai lần lỗi. Điều này làm failure rate của breaker thấp hơn thực tế số attempts lỗi mà upstream vừa xử lý. Tùy mục tiêu, có hệ thống muốn breaker đo **per-attempt upstream health**, còn dashboard nghiệp vụ đo **logical success rate**. Cần quyết định rõ thay vì dựa vào thứ tự decorator ngẫu nhiên.

### 8.1. Ma trận thay đổi thứ tự

| Thứ tự/ranh giới | Hành vi | Rủi ro cần tránh |
| --- | --- | --- |
| **Retry ngoài RateLimiter** | Mỗi attempt có thể xin quota mới. | Đúng cho hạn mức outbound attempts, nhưng policy retry có thể bị local limiter từ chối; không retry rejection vô ích. |
| **RateLimiter ngoài Retry** | Logical call chỉ xin quota một lần. | Một call retry ba lần tiêu thụ ba requests upstream nhưng chỉ bị tính một quota local. |
| **Retry ngoài Bulkhead** | Permit có thể được release giữa backoffs. | Các attempts khác chen vào; cần max retry/overall limit. |
| **Bulkhead ngoài Retry** | Một logical operation giữ permit qua cả retry/backoff. | Giảm capacity hiệu quả nếu backoff dài, nhưng giúp giới hạn operations đang dở. |
| **Breaker trong Retry** | Breaker quan sát từng attempt. | Có thể OPEN trong một logical call; retry tiếp có thể bị chặn. |
| **Breaker ngoài Retry** | Breaker có thể quan sát kết quả cuối. | Mất tín hiệu upstream lỗi tạm thời được che bởi retry. |
| **Timeout ngoài Retry** | Tổng thời gian được giới hạn. | Cần lan cancellation xuống attempts đang chạy. |
| **Timeout trong Retry** | Mỗi attempt có giới hạn riêng. | Tổng thời gian có thể vượt SLA nếu thiếu deadline ngoài. |

Không có một thứ tự duy nhất đúng cho mọi workload. Với một hệ thống có quota API key chặt và cần breaker phản ánh **lỗi HTTP attempts**, phương án **Retry → RateLimiter → Bulkhead → CircuitBreaker → HTTP** là khởi điểm dễ giải thích, kèm **overall deadline** bên ngoài. Nhưng phải kiểm tra performance khi limiter tiêu thụ token cho một attempt bị breaker OPEN; nếu muốn fail-fast trước khi xin quota, có thể đổi vị trí breaker hoặc kiểm tra breaker state, đồng thời đánh giá tác động lên metrics.

### 8.2. Code minh họa chuỗi decorators bằng Resilience4j

Giả sử gateway đã ánh xạ **502/503/504** thành **PartnerTransientHttpException** và bỏ qua lỗi domain:

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

RetryConfig retryConfig = RetryConfig.custom()
        .maxAttempts(3)
        .waitDuration(Duration.ofMillis(200))
        .retryOnException(error ->
                error instanceof PartnerTransientHttpException)
        .build();

Retry retry = Retry.of("catalog-retry", retryConfig);

Supplier<ProductDto> rawAttempt =
        () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> protectedAttempt =
        CircuitBreaker.decorateSupplier(breaker, rawAttempt);
protectedAttempt =
        Bulkhead.decorateSupplier(catalogBulkhead, protectedAttempt);
protectedAttempt =
        RateLimiter.decorateSupplier(catalogLimiter, protectedAttempt);

Supplier<ProductDto> logicalCall =
        Retry.decorateSupplier(retry, protectedAttempt);

ProductDto product = logicalCall.get();
~~~

Đoạn code giả định các biến **breaker**, **catalogBulkhead**, **catalogLimiter** đã được khởi tạo trong các mục trước; **fetchProductFromUpstream** là hàm gateway và **PartnerTransientHttpException** là exception được phân loại đúng. Các tên biến là minh họa; trong dự án production hãy khởi tạo policy một lần và inject như các dependency.

**Giới hạn quan trọng của ví dụ:** Retry của supplier đồng bộ có thể giữ thread trong lúc chờ/backoff, và đoạn code **chưa áp overall deadline thực sự**. Khi áp dụng cho dịch vụ blocking, cần quản lý deadline ở tầng orchestration/caller và per-attempt transport timeout; không trình bày decorator như giải pháp tự hoàn thiện mọi yêu cầu production.

### 8.3. Không retry các exception do cơ chế bảo vệ từ chối

Ba loại exception cần tách rõ:

- **CallNotPermittedException**: breaker OPEN không cho gửi.
- **BulkheadFullException**: đã hết concurrent permits.
- **RequestNotPermitted**: limiter không cấp quota.

Mặc định hợp lý thường là **không retry ngay** những rejection này. Chúng không phải bằng chứng server đã trả một response transient. Nếu retry ngay, policy có thể tạo vòng lặp:

~~~text
Breaker OPEN -> CallNotPermittedException
    -> Retry ngay -> CallNotPermittedException
    -> Retry ngay -> CallNotPermittedException
~~~

Một retry policy chỉ dựa trên **error instanceof RuntimeException** là quá rộng. Tạo taxonomy lỗi thống nhất và filter theo **ngữ nghĩa**, không theo superclass Exception.

### 8.4. Biên của timeout và cancellation

Với WebClient reactive, một pipeline có thể dùng **Mono.timeout(totalBudget)** ngoài các retry operators; cancellation cần lan tới HTTP subscription. Nhưng client không thể đảm bảo upstream rollback POST đã gửi.

Với RestClient/JDK/OkHttp đồng bộ, nếu muốn overall deadline chính xác trên nhiều attempts, cần orchestration quản lý remaining time, tính đến thời gian queue và không bắt đầu attempt mới khi không còn budget. Một Future timeout hoặc interrupt có thể yêu cầu hủy network operation, nhưng **không bảo đảm dừng ngay một blocking I/O ở mọi transport**.

### 8.5. Không tạo nhiều lớp hàng chờ chồng lên nhau

~~~text
Application queue
  -> rate limiter wait
     -> bulkhead wait
        -> connection pool pending acquire
           -> TCP/network
~~~

Một request có thể quá hạn trước khi rời hàng chờ đầu tiên. Hãy chọn rõ **điểm admission chính**, giới hạn các hàng chờ khác, lan truyền cancellation và đo **wait duration tại từng tầng**. Với job chạy nền cần tính bền vững, dùng durable queue có trạng thái; không dùng hàng chờ HTTP đang nằm trong bộ nhớ làm hệ thống hàng đợi công việc dài hạn.

## 9. Failure taxonomy: không đổ mọi lỗi vào cùng một breaker và retry

Một gateway nên phân biệt lỗi theo nguồn và tình trạng có HTTP response:

| Failure kind | Ví dụ | Có HTTP response thật? | Có thể record vào upstream breaker? | Retry ngay? |
| --- | --- | --- | --- | --- |
| **http_transient** | 502, 503, 504 | Có | Có thể, nếu chính sách chọn. | Chỉ sau backoff, với idempotency/deadline. |
| **http_rate_limited** | 429 + Retry-After | Có | Thường nên cân nhắc tách metric/quota, không mặc định coi upstream hỏng. | Chỉ khi hint và deadline cho phép. |
| **http_auth** | 401, 403 | Có | Thường không; lỗi credential/quyền. | Không retry cùng token sai. |
| **http_validation** | 400, 422 | Có | Thường không. | Không. |
| **http_conflict** | 409, 412 | Có | Thường không. | Không retry nguyên thao tác vô điều kiện. |
| **http_not_found** | 404 | Có | Tùy contract, thường không. | Thường không. |
| **connect_failure** | TCP connect timeout/refused, DNS failure | Thường không | Có thể nếu phản ánh upstream/network; phân loại kỹ. | Có điều kiện. |
| **tls_configuration** | Certificate expired/hostname mismatch | Thường không | Có thể ghi cảnh báo riêng; retry vô ích. | Không cho đến khi sửa cấu hình. |
| **pool_acquire_timeout** | Client pool hết connection rảnh | Không | Không nên tự coi upstream hỏng. | Thường không. |
| **bulkhead_rejected** | BulkheadFullException | Không | Không, đó là local admission. | Không ngay. |
| **rate_rejected** | RequestNotPermitted | Không | Không, đó là local quota. | Không ngay. |
| **breaker_rejected** | CallNotPermittedException | Không | Không được tính như một HTTP attempt thất bại mới. | Không ngay. |
| **decode_contract_error** | 200 nhưng JSON sai/field bắt buộc thiếu | Có thể 200 | Thường phân loại riêng; contract lỗi có thể kéo dài. | Không mặc định. |
| **response_body_failure** | Header 200, stream bị reset giữa chừng | Đã có headers | Tùy nguyên nhân, có thể tính là failure. | Tùy operation/idempotency. |
| **caller_cancelled** | Người dùng đóng màn hình | Không chắc | Thường không tính là upstream failure. | Không. |

### 9.1. Vì sao không tính 429 như 503 một cách mặc định?

**429** có thể cho thấy upstream đang chủ động bảo vệ quota; việc mở breaker vì mọi 429 có thể làm client ngừng gọi cả những request đủ quota ở tenant khác. Một rate limiter theo API key/tenant và policy Retry-After thường là phản ứng chính. Tuy nhiên, trong một số hợp đồng upstream 429 phản ánh overload toàn cục; khi ấy breaker có thể được dùng nếu dữ liệu vận hành chứng minh phù hợp.

### 9.2. Lỗi local pool không giống upstream đang hỏng

Nếu một client cấu hình pool **maxConnections=2**, còn server khỏe và xử lý 100 concurrent requests, client có thể bị pool acquire timeout hàng loạt. Nếu breaker tính mọi acquire timeout là upstream failure, nó có thể OPEN dù không có request nào tới server. Sửa bằng cách:

1. Đo active/idle/pending connections và acquire wait.
2. Đảm bảo response body được tiêu thụ/đóng.
3. Giới hạn concurrency trước khi request tới pool.
4. Chọn pool limits theo capacity thật.
5. Không lấy lỗi local đó làm bằng chứng upstream 503.

### 9.3. Timeout do caller hủy không đồng nghĩa upstream chậm

Nếu caller huỷ một request vì người dùng đổi màn hình sau 30 ms, đó có thể là hành vi bình thường. Circuit breaker không nên mặc định ghi mọi cancellation vào slow/failure rate. Cần phân biệt **deadline exhausted** với **voluntary cancellation**, và biết một request đã tới server hay chưa.

### 9.4. Phân loại là một contract giữa các lớp

Một error model tối thiểu có thể chứa:

~~~text
operation = catalog.getProduct
upstream = catalog
failure_kind = http_transient
http_status = 503
attempt = 2
max_attempts = 3
retry_after = 2s
remaining_deadline = 800ms
correlation_id = opaque-id
~~~

Không nhất thiết đưa tất cả trường vào một Java exception; một số thuộc về tracing/metrics context. Nhưng tuyệt đối không ghi **Authorization, Cookie, signed URL, raw error body có PII** vào exception message hay metric labels.

## 10. Fall-back: trả dữ liệu thay thế chỉ khi hợp đồng cho phép

Khi breaker OPEN hoặc bulkhead đầy, rất dễ viết **fallback -> null** hoặc **fallback -> success** cho mọi endpoint. Điều này đặc biệt nguy hiểm với tài chính hoặc nghiệp vụ có side effects.

| Endpoint | Fallback có thể hợp lý | Fallback nguy hiểm |
| --- | --- | --- |
| GET catalog display | Dùng cache gần đây có gắn **stale** và thời điểm cập nhật. | Trả giá 0 hoặc tồn kho 0 rồi coi là dữ liệu thật. |
| GET recommendation | Trả danh sách mặc định đã được business chấp nhận. | Tạo ra sản phẩm không tồn tại. |
| GET feature flag | Dùng giá trị fail-safe được thiết kế và kiểm thử. | Bật tính năng nhạy cảm khi không kiểm tra được quyền. |
| POST payment | Trả trạng thái **unknown/pending reconciliation** nếu kết quả không chắc. | Trả “thanh toán thành công” mà không có xác nhận. |
| POST create order | Từ chối có ngữ nghĩa hoặc đưa vào durable job có chống trùng. | Tạo đơn local rồi bỏ qua consistency với upstream. |
| GET balance/quota | Có thể báo tạm thời không khả dụng. | Trả cache cũ như số dư hiện thời mà không ghi nhãn. |

### 10.1. Phân biệt fallback từ cache và retry

Fallback trả một **kết quả thay thế** theo hợp đồng; nó không tạo HTTP attempt mới và không đương nhiên xác minh upstream đã phục hồi. Retry thì **gửi request lại** và có thể gây side effects. Nếu cache dữ liệu cũ, cần thông báo độ mới, TTL/ETag, chính sách invalidation và trường hợp không được dùng stale data.

### 10.2. Fallback khi OPEN phải có giới hạn

Nếu breaker OPEN với catalog-read, fallback từ local cache có thể giữ trải nghiệm người dùng. Nhưng nếu fallback code lại gọi cùng upstream đang OPEN bằng một client khác không bảo vệ, nó **vô hiệu hóa mục tiêu giảm tải**. Cần test rằng fallback không vòng ngược qua retry hoặc breaker khác để tạo thêm traffic không kiểm soát.

### 10.3. Trả lỗi cho caller có ngữ nghĩa

Một gateway nội bộ có thể ánh xạ các lỗi bảo vệ thành response HTTP riêng, nhưng đó là quyết định của API inbound:

- Breaker OPEN có thể phản ánh service tạm không khả dụng.
- Bulkhead đầy có thể phản ánh local capacity.
- Rate limiter inbound có thể trả 429 theo contract.
- Upstream 429/503 vẫn là một nguồn riêng.

Không làm mất **failure_kind**, **operation**, **retry-after hint** và **trace ID** trong log/metrics. Tránh đưa toàn bộ chi tiết topology/stack trace ra response công khai.

## 11. Quan sát năm cơ chế bằng metrics và tracing

Một dashboard tốt phải giúp trả lời **“vì sao request thất bại và đã đi tới upstream chưa?”**.

| Lớp | Metrics/tín hiệu quan trọng | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Timeout** | Stage duration, deadline exhausted, timeout type. | Read timeout cao, overall latency tăng. |
| **Retry** | Attempts/logical operation, retryable errors, backoff, retries exhausted. | Attempts tăng dù success rate không tăng. |
| **Circuit breaker** | State, failure rate, slow-call rate, not-permitted calls, transitions. | OPEN kéo dài, HALF_OPEN probes lỗi, chặn nhiều requests. |
| **Bulkhead** | Available permits, concurrent calls, rejected calls, wait duration. | Rejections tăng trong khi upstream vẫn khỏe. |
| **Rate limiter** | Available permissions/tokens, local rejections, granted permits, wait. | 429 từ upstream tăng dù local quota chưa áp đủ. |
| **Connection pool** | Active, idle, pending, acquire p95/p99, acquire timeout. | Pool saturation gây chậm dù response upstream ngắn. |
| **HTTP transport** | DNS/connect/TLS latency, response status, body duration. | Upstream 5xx, TLS lỗi, body bị cắt. |
| **Business operation** | Logical success/failure, SLA, fallback served, reconciliation. | Retry che quá nhiều lỗi hoặc cache stale tăng. |

### 11.1. Một logical call có nhiều attempts

~~~text
Logical operation span: getProduct(SKU-42)
  request_deadline = 3s
  attempt 1: HTTP 503, 130ms
  retry_backoff: 240ms
  attempt 2: HTTP 200, 160ms
  total = 530ms
  outcome = success
~~~

Hệ thống metrics nên có:

- **logical_success = 1** cho caller.
- **upstream_http_503_attempts = 1** và **upstream_http_200_attempts = 1**.
- **retry_attempts = 1**.
- **circuit breaker** nhận số lần quan sát phù hợp với vị trí decorator.
- **rate limiter** tiêu thụ lượng quota phù hợp với số attempts thực tế.

Nếu chỉ nhìn logical success, upstream có thể đang suy giảm mà bị retry che mất. Nếu chỉ nhìn HTTP attempts, bạn có thể hiểu sai số nghiệp vụ thực sự thất bại.

### 11.2. Đếm rejection theo nguồn

Một request bị **RateLimiter local** từ chối chưa gửi HTTP bytes. Một request bị **CircuitBreaker OPEN** từ chối cũng có thể chưa đi tới server. Nếu ghi cả hai vào **upstream_http_503_count**, alert sẽ sai hướng. Nên dùng labels ổn định như:

~~~text
upstream = catalog
operation = getProduct
failure_kind = breaker_rejected
breaker_name = catalog-read
http_status = absent
~~~

Không dùng raw product ID, email, API key, token hoặc full URL có query nhạy cảm làm labels. Dùng **route templates**, operation name và nhóm status có cardinality thấp.

### 11.3. Cảnh báo cần phối hợp nhiều metrics

| Mẫu quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| Breaker OPEN, upstream 503 tăng trước đó | Upstream có sự cố kéo dài. |
| Bulkhead rejected tăng, pool pending vẫn thấp | Bulkhead nhỏ hoặc concurrency burst, chưa chắc network thiếu socket. |
| Pool pending tăng, breaker failure rate tăng do local timeout | Failure taxonomy có thể tính nhầm local errors. |
| Local rate-limit rejection bằng 0, upstream 429 cao | Quota configured sai, dùng nhiều instances, hoặc server áp quota khác. |
| Retry attempts tăng gấp ba, rate HTTP 503 vẫn tăng | Retry storm và upstream overload. |
| Logical success vẫn cao, attempt error rate tăng | Retry đang che lỗi upstream, cần điều tra sớm. |
| HALF_OPEN liên tục quay lại OPEN | Upstream chưa phục hồi hoặc probes quá gắt. |
| 401/403 tăng nhưng breaker CLOSED | Có thể đúng; cần kiểm tra credential, không nên mở breaker vì auth. |

### 11.4. Trace context và bảo mật

Với Spring RestClient/WebClient, Micrometer Observation/Tracing có thể ghi thời gian HTTP và trace context nếu **ObservationRegistry, tracing bridge và exporter** được cấu hình. Resilience4j có các metrics/event hooks; không giả định bật một decorator là tự động có distributed tracing đầy đủ.

Trace nên phân biệt logical operation và HTTP attempts, giữ correlation ID từ upstream nếu được cung cấp. **Không log Authorization, Cookie, signed URL, error body có PII hoặc tenant identifier không được phép**. Số liệu reject không cần chứa toàn bộ request payload.

## 12. Kiểm thử từng cơ chế riêng trước khi kiểm thử tổ hợp

Muốn chứng minh chính sách resilience thực sự hoạt động, test phải kiểm tra **bằng chứng tại đúng tầng**:

- Timeout: xem thời gian, exception/cause và response body đã tới đâu.
- Retry: đếm số requests thật sự được gửi, quan sát delay và deadline.
- Breaker: sau khi OPEN, **server không nhận thêm request** bị chặn.
- Bulkhead: khi đã có đủ concurrent protected operations, request mới bị từ chối hoặc chờ đúng thời gian cấu hình.
- Rate limiter: request vượt quota bị từ chối/đợi dù các lời gọi trước kết thúc rất nhanh.

Một test chỉ mock **HTTP 503** không chứng minh connect timeout, pool acquisition, TLS handshake, cancellation hay bulkhead hoạt động đúng. Cần tách **unit test policy** và **integration test socket thật**.

### 12.1. Test CircuitBreaker CLOSED → OPEN → HALF_OPEN

Ví dụ với JUnit 5 và Resilience4j:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

class CircuitBreakerPolicyTest {
    @Test
    void opensAndClosesAfterSuccessfulProbes() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .slidingWindowSize(2)
                .minimumNumberOfCalls(2)
                .failureRateThreshold(50.0f)
                .waitDurationInOpenState(Duration.ofSeconds(30))
                .permittedNumberOfCallsInHalfOpenState(2)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of("test", config);

        Supplier<String> failing =
                CircuitBreaker.decorateSupplier(breaker, () -> {
                    throw new IllegalStateException("HTTP 503 demo");
                });

        assertThrows(IllegalStateException.class, failing::get);
        assertThrows(IllegalStateException.class, failing::get);
        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        assertThrows(CallNotPermittedException.class, failing::get);

        // Chuyển trạng thái chủ động để test probe logic
        // mà không phải đợi 30 giây thật.
        breaker.transitionToHalfOpenState();
        assertEquals(CircuitBreaker.State.HALF_OPEN,
                breaker.getState());

        Supplier<String> success =
                CircuitBreaker.decorateSupplier(breaker, () -> "ok");

        assertEquals("ok", success.get());
        assertEquals("ok", success.get());
        assertEquals(CircuitBreaker.State.CLOSED, breaker.getState());
    }
}
~~~

Test này chứng minh **máy trạng thái và probe policy**, không chứng minh upstream thật hoặc cơ chế chuyển **OPEN → HALF_OPEN theo thời gian**. Vì dùng manual transition, không cần Thread.sleep 30 giây. Một test khác có thể kiểm tra clock/transition behavior của thư viện nếu đó là yêu cầu quan trọng, với timeout test hữu hạn.

**Điểm cần chú ý:** Ở test, default circuit breaker recording coi IllegalStateException là failure. Trong production, nên dùng **recordException/ignoreExceptions** có phân loại; không record mọi local rejection hoặc validation error như upstream failure.

### 12.2. Test breaker bằng MockWebServer: sau OPEN không gửi network request

Ví dụ JUnit 5 dùng MockWebServer 4.x và Spring RestClient:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.Supplier;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

class BreakerHttpIntegrationTest {
    @Test
    void openBreakerStopsFurtherHttpRequests() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse().setResponseCode(503));
            server.enqueue(new MockResponse().setResponseCode(503));

            RestClient http = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            CircuitBreakerConfig config =
                    CircuitBreakerConfig.custom()
                            .slidingWindowSize(2)
                            .minimumNumberOfCalls(2)
                            .failureRateThreshold(50.0f)
                            .build();
            CircuitBreaker breaker = CircuitBreaker.of(
                    "catalog-test", config);

            Supplier<String> guarded =
                    CircuitBreaker.decorateSupplier(
                            breaker,
                            () -> http.get()
                                    .uri("/v1/items")
                                    .retrieve()
                                    .body(String.class));

            assertThrows(HttpServerErrorException.class, guarded::get);
            assertThrows(HttpServerErrorException.class, guarded::get);
            assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

            assertThrows(CallNotPermittedException.class, guarded::get);
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Quan trọng nhất là **server.getRequestCount() == 2** sau lần gọi thứ ba bị breaker từ chối. Điều đó chứng minh breaker ngăn được một HTTP attempt; chỉ assert exception mà không đếm network request có thể bỏ sót decorator gắn sai vị trí.

### 12.3. Test Bulkhead với một permit bị giữ

Một test bulkhead không cần HTTP server để chứng minh giới hạn concurrency; có thể dùng latch và executor:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;

class BulkheadPolicyTest {
    @Test
    void rejectsWhenOnlyPermitIsBusy() throws Exception {
        BulkheadConfig config = BulkheadConfig.custom()
                .maxConcurrentCalls(1)
                .maxWaitDuration(Duration.ZERO)
                .build();
        Bulkhead bulkhead = Bulkhead.of("one-at-a-time", config);

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Runnable holding = Bulkhead.decorateRunnable(bulkhead, () -> {
            entered.countDown();
            try {
                if (!release.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test gate expired");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
        });

        Future<?> first = executor.submit(holding);
        try {
            assertTrue(entered.await(2, TimeUnit.SECONDS));

            Runnable next = Bulkhead.decorateRunnable(
                    bulkhead, () -> {});
            assertThrows(BulkheadFullException.class, next::run);
        } finally {
            release.countDown();
            first.get(4, TimeUnit.SECONDS);
            executor.shutdownNow();
        }
    }
}
~~~

**Điểm kiểm tra:** vì request đầu đang giữ permit, lời gọi tiếp theo bị từ chối ngay. Đây là một **local concurrency rejection**, không phải lỗi upstream. Với test tích hợp HTTP, có thể thay gate bằng MockWebServer giữ body và xác nhận request thứ hai **chưa đến server**, đồng thời kiểm tra permit được release sau timeout/cancellation.

Nếu cần test lúc nhiều threads đang đua acquire, dùng barrier/latch để đồng bộ thay vì Thread.sleep tùy ý. Giới hạn thời gian của chính test phải đủ rộng để tránh treo CI khi assertion thất bại.

### 12.4. Test RateLimiter khi request đã hoàn thành nhưng quota vẫn hết

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;
import io.github.resilience4j.ratelimiter.RequestNotPermitted;

class RateLimiterPolicyTest {
    @Test
    void rejectsSecondFastCallInSamePeriod() {
        RateLimiter limiter = RateLimiter.of(
                "quota-test",
                RateLimiterConfig.custom()
                        .limitForPeriod(1)
                        .limitRefreshPeriod(Duration.ofMinutes(5))
                        .timeoutDuration(Duration.ZERO)
                        .build());

        Runnable operation =
                RateLimiter.decorateRunnable(limiter, () -> {});

        operation.run(); // Đã hoàn tất, không còn call đang chạy.
        assertThrows(RequestNotPermitted.class, operation::run);
    }
}
~~~

Vì operation đầu tiên đã hoàn thành, đây không phải một concurrency rejection. Limiter từ chối lời gọi thứ hai do quota theo period đã hết. Test không cần chờ 5 phút để refresh; nếu muốn kiểm tra replenishment theo thời gian, nên có một test riêng phù hợp với cơ chế thời gian của implementation.

### 12.5. Test retry và timeout tổng bằng response sequence

Một integration test GET có thể xếp response:

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("{\"id\":\"SKU-42\",\"name\":\"Demo\"}"));
~~~

Sau đó, với retry policy **maxAttempts=3** và chỉ retry 503:

- Assert logical operation thành công với DTO mong đợi.
- Assert server nhận đúng **3 requests**, không phải 1 hoặc 9.
- Ghi thời gian giữa attempts để kiểm tra backoff/jitter trong giới hạn được phép.
- Kiểm tra **rate limiter** tiêu thụ quota cho từng attempt nếu đó là thứ tự thiết kế.
- Kiểm tra **breaker** có ghi ba kết quả hay chỉ logical result theo vị trí decorator.
- Đặt overall deadline ngắn hơn tổng retry/backoff dự định và xác minh không có attempt sau deadline.

Đừng chỉ assert “trả HTTP 200” — client có thể đã thực hiện số lần gọi nhiều hơn mong muốn. Với POST, test side-effect counter và idempotency key thay vì chỉ so sánh response.

### 12.6. Test HTTP 429 và Retry-After

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(429)
        .addHeader("Retry-After", "2"));
server.enqueue(new MockResponse().setResponseCode(200).setBody("ok"));
~~~

Nếu deadline caller chỉ còn 500 ms, policy đúng phải **không gửi request thứ hai** vì server yêu cầu chờ tối thiểu 2 giây. Assert server request count giữ ở 1. Nếu workflow hỗ trợ deferred job, đây là test riêng của durable scheduling, không phải giữ thread đợi vô hạn.

### 12.7. Phân loại kiểm thử

| Loại test | Kiểm tra tốt | Không tự chứng minh |
| --- | --- | --- |
| **Unit test Resilience4j** | Threshold, breaker transitions, permit/rejection, retry filter. | TCP/TLS, pooling, real HTTP status processing. |
| **MockRestServiceServer** | URI/headers/status mapping của RestClient. | Network connect/read timeout và pool saturation thật. |
| **MockWebServer/WireMock qua socket** | HTTP 429/503, delayed headers/body, request count, cancel. | DNS/SYN drop và TLS stall trừ khi cấu hình thêm tầng mạng. |
| **Reactor Netty HttpServer** | Reactive I/O qua socket, delayed body, cancellation, pool. | Mọi loại network fault trên đường đi production. |
| **Controlled network fault injection** | DNS/TCP/TLS/proxy stall, packet loss, real timeout. | Không nên chạy trên mạng production hoặc thay firewall máy chính. |
| **Load/soak test** | Throughput, p95/p99 latency, retry amplification, breaker oscillation. | Không thay thế các unit assertions deterministic. |

## 13. Kịch bản vận hành: catalog, export và payment trong cùng ứng dụng

Giả sử một dịch vụ bán hàng tích hợp ba nhóm request:

~~~text
Catalog GET /v1/products/{id}
  - Tần suất cao; response JSON nhỏ.
  - Có cache chấp nhận stale trong thời gian ngắn.
  - GET an toàn để retry trong phạm vi hợp đồng.

Export GET /v1/exports/{jobId}
  - Download dài, có thể giữ HTTP connection nhiều phút.
  - Không được làm chậm lookup nhanh.

Payment POST /v1/payments
  - Có side effects về tiền và trạng thái giao dịch.
  - Timeout/mất response không chứng minh thất bại.
  - Cần idempotency và reconciliation.
~~~

Một thiết kế tham khảo:

| Cơ chế | Catalog read | Export download | Payment create |
| --- | --- | --- | --- |
| **Timeout** | Connect ngắn, response/overall SLA theo lookup. | Idle read timeout và overall job deadline dài hơn. | Deadline thao tác, sau đó có trạng thái unknown để đối soát. |
| **Retry** | GET 502/503/504 hoặc 429 có điều kiện. | Retry/resume theo Range + ETag nếu hợp đồng hỗ trợ. | Chỉ khi có idempotency key/server contract rõ. |
| **Circuit breaker** | Theo nhóm catalog-read. | Có thể breaker riêng để lỗi export không chặn lookup. | Breaker payment-create riêng, probe/fallback rất thận trọng. |
| **Bulkhead** | Nhiều concurrent reads hơn. | Ít downloads, pool/bulkhead cô lập. | Giới hạn in-flight payment attempts. |
| **Rate limiter** | Theo quota catalog API key. | Theo download/byte quota nếu có. | Theo quota payment và chống burst. |
| **Fallback** | Cache có thông báo freshness. | Job status retry later hoặc báo không khả dụng. | Unknown/pending reconciliation, không giả success. |
| **Metrics** | Hit rate, retries, breaker open, cache stale. | Active streams, bytes, cancellation, job duration. | Idempotency hits, pending reconciliation, double-charge prevention. |

### 13.1. Catalog gặp một đợt 503 kéo dài

Giả sử upstream catalog nhận 200 requests/giây từ sáu instances và bắt đầu trả nhiều 503:

1. **Per-attempt timeout** ngăn requests treo vô hạn.
2. **Retry filter** chỉ thử lại GET 503 khi an toàn, với backoff/jitter và max attempts.
3. **Rate limiter** chặn tốc độ gửi requests vượt quota, **kể cả attempts do retry sinh ra**.
4. **Bulkhead** giữ số in-flight catalog requests trong giới hạn, không chiếm hết threads/pool phục vụ payment.
5. **Circuit breaker** sau đủ mẫu có thể OPEN, từ chối phần lớn requests mới để upstream có cơ hội phục hồi.
6. **Fallback cache** có thể phục vụ một phần màn hình nếu contract cho phép dữ liệu stale.
7. Khi đủ thời gian, breaker HALF_OPEN cho phép probe hữu hạn; nếu upstream vẫn lỗi, quay lại OPEN.
8. Metrics phân biệt user success nhờ cache, upstream 503 rate và số local breaker rejections.

Nếu code chỉ thêm **3 retries ngay lập tức** mà không có limiter/breaker/bulkhead, số HTTP attempts có thể tăng gấp ba trong lúc upstream đang quá tải, làm tình trạng xấu hơn.

### 13.2. Export kéo dài chiếm connection

Giả sử 12 downloads cùng giữ HTTP/1.1 connection, pool chung chỉ có 16 connections; catalog lookups phải chờ. Một breaker cho catalog **không giải quyết nguyên nhân** nếu server khỏe và vấn đề nằm ở local pool. Cần:

- Bulkhead giới hạn export concurrency.
- Cân nhắc pool riêng cho export nếu upstream capacity và tổng connection quota cho phép.
- Chỉ tiêu thụ response body theo luồng; không giữ toàn bộ tệp trong RAM.
- Cancellation khi caller hủy export, đóng response và dọn file tạm.
- Metrics active/idle/pending connections để xác nhận giảm pool starvation.

Đừng tăng maxConnections vô hạn; nếu upstream cũng bị giới hạn connection, đó có thể làm 503 tăng.

### 13.3. Payment response timeout sau khi server đã commit

Một payment POST được server xử lý, nhưng response bị mất trên đường về. Client nhìn thấy timeout và **không biết chắc** kết quả:

~~~mermaid
sequenceDiagram
    participant App as PaymentGateway
    participant API as Payment upstream
    App->>API: POST /payments với Idempotency-Key
    API->>API: Commit giao dịch
    API--xApp: Response mất / timeout
    App->>App: Đánh dấu trạng thái UNKNOWN
    App->>API: Tra cứu trạng thái theo key/id
    API-->>App: Trạng thái đã xác nhận
    App->>App: Reconcile, không ghi charge trùng
~~~

Circuit breaker có thể giảm tải khi payment service lỗi kéo dài, bulkhead giới hạn số attempts thanh toán cùng lúc, rate limiter giữ quota, timeout bảo vệ thời gian. Nhưng **không cơ chế nào trong năm cơ chế tự đảm bảo giao dịch tiền tệ exactly-once**. Cần idempotency contract, trạng thái nghiệp vụ, khóa chống trùng và đối soát.

### 13.4. Nhiều instances làm quota phức tạp hơn

Nếu quota đối tác là **300 requests/giây trên toàn API key** và dịch vụ có 6 instances, đặt limiter local **300/giây mỗi instance** có thể tạo tổng tới 1.800 requests/giây. Có thể phân bổ ngân sách theo instance, ví dụ 40 requests/giây mỗi instance để chừa headroom; nhưng nếu traffic giữa các instances không đều, cách chia tĩnh có thể lãng phí capacity.

Trong hệ thống lớn, cân nhắc **distributed limiter** hoặc egress gateway tập trung, cùng với bộ đếm attempts và autoscaling-awareness. Đừng giả định circuit breaker OPEN ở một instance đồng bộ trạng thái với các instance khác; các breaker thường độc lập nếu không có thiết kế chia sẻ state.

## 14. Những nhầm lẫn triển khai thường gặp

| Nhầm lẫn | Hệ quả | Cách xử lý đúng |
| --- | --- | --- |
| Đặt **read timeout** rồi nghĩ request không thể vượt SLA. | Pool wait, DNS, TLS, retries/backoff có thể làm tổng thời gian lớn. | Đặt **overall deadline** ngoài per-stage/per-attempt timeouts. |
| Retry mọi **RestClientException/WebClientException/IOException**. | Retry cả 400, lỗi codec, TLS certificate, local overload. | Filter bằng **failure kind + operation safety**. |
| Retry POST vì “timeout nghĩa server chưa nhận”. | Có thể tạo đơn/thanh toán hai lần. | Idempotency key được server hỗ trợ và đối soát trạng thái. |
| Retry HTTP 429 ngay tức thì. | Tiếp tục vi phạm quota, làm rate limiter upstream chặt hơn. | Parse/validate Retry-After, tôn trọng backoff và deadline. |
| Cho mỗi tầng trong chuỗi service retry ba lần. | Khuếch đại số attempts theo cấp số nhân. | Xác định một tầng sở hữu retry, dùng budget chung. |
| Circuit breaker dùng như semaphore. | Breaker CLOSED vẫn cho rất nhiều requests đồng thời. | Dùng bulkhead hoặc concurrency limiter. |
| Bulkhead dùng như requests/giây limiter. | Requests nhanh vẫn vượt quota upstream. | Dùng rate limiter theo thời gian và quota. |
| Rate limiter dùng như timeout. | Một call được phép vẫn có thể treo lâu. | Dùng timeout và cancel/cleanup. |
| Breaker OPEN thì kết luận upstream trả HTTP 503. | Request có thể chưa gửi HTTP, méo số liệu upstream. | Phân biệt CallNotPermittedException với response 503. |
| Tính BulkheadFullException vào failure rate upstream. | Breaker có thể OPEN do local concurrency limit. | Tách local capacity rejection, không record như upstream fault. |
| Tính 401/403/404 như transient HTTP failures. | Breaker mở vì input/authorization hoặc missing resource. | Phân loại business/auth errors; thiết kế fallback riêng. |
| Không đặt minimumNumberOfCalls cho breaker. | Breaker dao động do rất ít mẫu. | Chọn sample window và threshold theo lưu lượng thực. |
| Cho mọi requests đi sau khi hết OPEN time. | Dồn tải mạnh vào upstream vừa phục hồi. | HALF_OPEN probes hữu hạn, đo kết quả rồi quyết định. |
| Chia breaker theo raw URL có ID động. | Cardinality cao, thiếu số liệu và khó theo dõi. | Nhóm theo upstream/operation ổn định. |
| Đặt limiter ngoài retry nhưng nghĩ mỗi attempt đều bị giới hạn. | Một permit có thể cho nhiều retries vượt quota. | Quyết định rõ permit theo attempt hay logical operation. |
| Đặt bulkhead ngoài retry trong khi backoff dài. | Giữ permit qua thời gian chờ làm giảm capacity. | Cân nhắc bulkhead per-attempt hoặc overall bulkhead tùy workload. |
| Ba hàng chờ dài: limiter, bulkhead, pool. | Request hết deadline trước khi chạm network. | Admission control và cancellation theo deadline chung. |
| Tăng pool/concurrency khi upstream 503 tăng. | Tải gửi sang hệ thống đang quá tải còn lớn hơn. | Đo server capacity, giảm rate/retry nếu cần. |
| Fallback mọi lỗi sang null hoặc success. | Giấu thanh toán chưa rõ kết quả, dữ liệu sai có thể lan rộng. | Fallback theo hợp đồng; không giả trạng thái giao dịch. |
| Circuit breaker được cấu hình nhưng không có metrics. | Không biết khi nào OPEN, vì sao OPEN hoặc bao nhiêu requests bị chặn. | Instrument state/transitions, exception groups và denied calls. |
| Chỉ test custom exception mà không đếm HTTP attempts. | Không phát hiện retry ngoài ý muốn hoặc breaker không chặn network. | Test bằng server qua socket, đếm request count. |

## 15. Chọn policy theo đường đi của một request

Một decision tree ngắn cho một **outbound HTTP operation**:

~~~mermaid
flowchart TD
    A["Có operation muốn gọi upstream"] --> B{"Deadline còn đủ?"}
    B -->|Không| X["Dừng: deadline_exhausted"]
    B -->|Có| C{"Quota/rate còn?"}
    C -->|Không| L["Local rate rejection hoặc deferred work"]
    C -->|Có| D{"Bulkhead còn permit?"}
    D -->|Không| U["Local capacity rejection"]
    D -->|Có| E{"Breaker cho attempt?"}
    E -->|OPEN| O["Breaker rejection; fallback nếu hợp đồng cho"]
    E -->|Có| F["Gửi HTTP attempt có timeout"]
    F --> G{"Kết quả"}
    G -->|2xx hợp lệ| S["Trả success"]
    G -->|4xx/domain| H["Ánh xạ domain error; thường không retry"]
    G -->|Transient HTTP / network| I{"An toàn retry? Còn attempts và deadline?"}
    I -->|Không| J["Trả lỗi đã phân loại"]
    I -->|Có| K["Backoff, jitter, Retry-After"]
    K --> B
~~~

**Lưu ý về thứ tự:** Decision tree ưu tiên dễ hiểu. Trong implementation, rate limiter, bulkhead và breaker có thể được đặt theo thứ tự khác để đạt semantics mong muốn. Không dùng sơ đồ làm bằng chứng rằng một framework tự áp policy theo đúng thứ tự này.

### 15.1. Bộ câu hỏi trước khi bật retry

Một reviewer nên hỏi:

- Đây là GET/HEAD, PUT/DELETE hay POST? Hợp đồng server có idempotency không?
- Request body có thể replay chính xác byte-for-byte không?
- Lỗi là HTTP status thật hay local timeout/rejection?
- Nếu có 429/503, Retry-After có hợp lệ không và còn đủ deadline để chờ?
- Một logical call có thể tạo tối đa bao nhiêu network attempts?
- Nếu mọi instance cùng retry, aggregate request rate có vượt quota không?
- Retry được thực hiện ở tầng nào; có tầng khác cũng retry không?
- Nếu caller cancel, request đang pending/backoff có dừng không?
- Nếu server đã commit POST nhưng response mất, cách reconcile là gì?

### 15.2. Bộ câu hỏi trước khi bật breaker

- Đo lỗi nào: upstream 5xx, connect failure, slow responses hay tất cả?
- Có bỏ qua local rate/bulkhead rejections, validation và voluntary cancellation không?
- Sliding window/count, minimumNumberOfCalls và threshold có ý nghĩa với traffic thật không?
- Breaker bảo vệ một upstream hay một nhóm operations có cùng đặc tính phục hồi?
- Khi HALF_OPEN, probes được giới hạn bao nhiêu, có deadline không?
- Có thể chuyển trạng thái thủ công khi bảo trì không, và ai có quyền làm điều đó?
- Nếu breaker OPEN, có fallback hợp đồng chấp nhận không?
- Metrics/logs có phân biệt breaker rejection với upstream HTTP 503 không?

### 15.3. Bộ câu hỏi trước khi bật bulkhead hoặc limiter

- Giới hạn ở mức **request/giây**, **concurrent calls**, **connections** hay một kết hợp?
- Phạm vi của quota: mỗi instance, mỗi tenant, mỗi API key hay toàn cụm?
- Permit được release **sau khi body hoàn tất/cancel** hay quá sớm lúc nhận headers?
- Nếu phải chờ permit, thời gian chờ có nằm trong overall deadline không?
- Có đang blocking trên Reactor/Netty event loop không?
- Hàng chờ có giới hạn và cleanup đúng khi caller hủy không?
- Nếu service tự autoscale thêm replicas, tổng quota có bị nhân lên không?
- Pool/connection manager có giới hạn riêng làm bulkhead không hiệu quả không?

## 16. Checklist triển khai production

1. **Viết chính sách theo từng upstream/operation**: không dùng một cấu hình timeout/retry/breaker chung cho mọi API.
2. **Thiết lập per-stage/per-attempt timeouts** ở request factory/connector phù hợp.
3. **Thiết lập overall deadline** bao gồm admission, pool, I/O, retry/backoff và giải mã nếu cần.
4. **Tách HTTP status và lỗi transport**: 429/503/504 thật khác pool acquire timeout, connect timeout và local rejection.
5. **Retry có filter cụ thể**, không retry mọi exception; giữ max attempts, jitter, budget và deadline.
6. **Tôn trọng Retry-After**, không gửi sớm hơn hint hợp lệ chỉ vì sắp hết SLA.
7. **Đảm bảo idempotency/body replayability** trước khi thử lại POST hoặc thao tác có side effects.
8. **Chọn breakpoint breaker theo traffic**, đủ mẫu để tránh mở/đóng thất thường.
9. **Định nghĩa record/ignore exception** của breaker để không tính local limit, auth, input và cancellation sai.
10. **Bảo vệ HALF_OPEN bằng probes hữu hạn**, không cho toàn bộ backlog chạy cùng lúc.
11. **Áp bulkhead theo nhóm tài nguyên**: catalog lookup, exports dài, payment; không block event loop.
12. **Áp rate limiter đúng quota scope**, tính cả attempts do retry sinh ra nếu quota dựa trên requests upstream.
13. **Tách limiter/bulkhead/pool capacity**; biết phạm vi và tác động của từng hàng chờ.
14. **Không mặc định fallback thành success/null**; chỉ dùng cache/stale/reconciliation khi hợp đồng cho phép.
15. **Quản lý resource lifecycle**: response body, connection pool, thread pool, subscription và cancellation.
16. **Ghi metrics ở cả logical call và attempt level**, phân biệt timeout, HTTP error và local rejection.
17. **Không lộ credential/PII** trong log, metric tags, exception message hoặc tracing attributes.
18. **Test failure injection có kiểm soát**: 429/503, slow body, breaker OPEN, queue full, cancel và retry storm.
19. **Test nhiều instances/quota tổng**, không xem giới hạn mỗi instance là giới hạn toàn hệ thống.
20. **Review policy sau load test và incident**: xác minh cấu hình đang bảo vệ ứng dụng, không vô tình chuyển tải lỗi tới upstream.

### Câu hỏi tự kiểm tra

1. Tại sao response timeout 2 giây không bảo đảm một logical call ba attempts kết thúc trong 2 giây?
2. Nếu một upstream trả 429 kèm Retry-After 30 giây nhưng deadline còn 3 giây, nên làm gì?
3. Circuit breaker khác bulkhead ở chỗ nào khi upstream trả lời rất chậm nhưng chưa có nhiều lỗi?
4. Một semaphore giới hạn 10 concurrent calls có bảo đảm không vượt 100 requests/giây không?
5. Khi breaker OPEN, upstream có thực sự trả HTTP 503 cho mỗi request bị chặn không?
6. Nếu retry decorator ở ngoài rate limiter, một logical call ba attempts có thể tốn bao nhiêu permits?
7. Tại sao breaker đặt ngoài retry có thể che đi tỷ lệ upstream attempts lỗi?
8. Vì sao không tính BulkheadFullException, RequestNotPermitted hoặc CallNotPermittedException như lỗi HTTP upstream?
9. Bulkhead bên ngoài retry và bên trong retry khác nhau ra sao về thời gian giữ permit?
10. Nếu một GET sau retry thành công, nên đo bao nhiêu logical successes và bao nhiêu HTTP attempts?
11. Tại sao một API POST có Idempotency-Key vẫn cần xác nhận server thực sự hỗ trợ chống trùng?
12. Trong một cụm 10 instances, điều gì xảy ra nếu mỗi instance đặt rate limiter bằng đúng quota toàn tenant?
13. Một breaker OPEN sau 2 lỗi/2 calls có thể là cấu hình quá nhạy không? Liên quan minimumNumberOfCalls thế nào?
14. Một slow stream export làm lookup chậm; nên ưu tiên bulkhead/pool isolation hay tăng breaker failure threshold?
15. Một MockWebServer chỉ nhận 2 requests sau 3 lần gọi proxy có thể chứng minh gì nếu breaker đã OPEN?

**Kết luận:** **Timeout** giới hạn thời gian chờ; **retry** thử lại những thao tác có thể phục hồi một cách an toàn; **circuit breaker** ngừng dồn request vào upstream đang có dấu hiệu lỗi kéo dài; **bulkhead** bảo vệ concurrency và cô lập tài nguyên; **rate limiter** bảo vệ tốc độ/quota. Chúng không thay thế nhau. Một HTTP client tin cậy cần **phân loại lỗi chính xác, thiết lập overall deadline, kiểm soát idempotency, chọn thứ tự decorator rõ ràng, giới hạn mọi hàng chờ và giám sát cả logical operations lẫn network attempts**.

### Tài liệu tham khảo

- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — states, sliding window, thresholds và failure/slow-call recording.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry) — max attempts, interval functions, exception predicates.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead) — semaphore/thread-pool bulkhead và rejected calls.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter) — periods, permissions và local rate rejection.
- [Resilience4j — TimeLimiter](https://resilience4j.readme.io/docs/timeout) — giới hạn thời gian chạy với Future/CompletionStage theo API.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, WebClient adapters và HTTP status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client, status/body handling và cancellation.
- [Reactor Core — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — retryWhen, backoff và onError operators.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connect/response timeouts, pooling, pending acquisition và metrics.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — observation registry, metrics và tracing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, idempotency, 4xx/5xx và Retry-After.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — 429 Too Many Requests.
