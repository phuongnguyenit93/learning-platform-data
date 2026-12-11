# Phân biệt API tiện ích và thư viện thực hiện truyền tải bên dưới

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu không chỉ là gọi được một URL mà là thiết kế HTTP client đáng tin cậy: tạo URI, header và body đúng; đọc phản hồi; xử lý xác thực, timeout, retry, kết nối; đồng thời quan sát và kiểm thử các tình huống mạng bất thường. Vì vậy, trước khi chọn thư viện, cần tách rõ **API mà mã ứng dụng sử dụng** khỏi **thành phần thực sự thực hiện truyền tải HTTP**.

Bài học thuộc chương **Lựa chọn thư viện** và tập trung vào câu hỏi: *Khi gọi `RestClient`, `WebClient` hay `HttpClient`, thành phần nào giúp lập trình viên viết request thuận tiện, thành phần nào mở socket, thiết lập TLS, gửi byte và quản lý kết nối?*

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Phân biệt API tiện ích (API ở tầng ứng dụng), adapter kết nối và HTTP transport (bộ máy truyền tải).
- Xác định thành phần chịu trách nhiệm cho URI, header, serialization, HTTP status, DNS, TLS, HTTP/2 và connection pool.
- Giải thích quan hệ giữa JDK `HttpClient`, Spring `RestClient`, Spring `WebClient` và các transport như JDK HttpClient, Apache HttpClient, Reactor Netty.
- Chọn nơi cấu hình timeout, retry, proxy, TLS và quan sát lỗi theo đúng lớp.
- Thay transport mà vẫn giữ cách gọi API cấp cao, đồng thời biết những hành vi nào phải kiểm thử lại.

## 2. Ba lớp của một lời gọi HTTP

Xét lời gọi quen thuộc:

```java
String json = restClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .body(String.class);
```

Dòng mã trông đơn giản, nhưng không cho biết socket được mở bằng thư viện nào, có tái sử dụng kết nối không, proxy hoạt động ra sao, hay timeout kết nối được tính ở đâu. Cần nhìn theo ba lớp:

| Lớp | Vai trò chính | Ví dụ trong Java/Spring | Câu hỏi khi cấu hình |
| --- | --- | --- | --- |
| **API tiện ích / API hướng ứng dụng** | Diễn tả method, URI, header, body, chuyển đổi JSON, cách đọc phản hồi và quy tắc xử lý status; cung cấp API đồng bộ hoặc reactive. | `RestClient`, `WebClient`; một phần API công khai của JDK `HttpClient`. | Mã nghiệp vụ sẽ gọi như thế nào? Xử lý 404 hay 503 ra sao? |
| **Adapter / điểm nối** | Chuyển lệnh từ API cấp cao sang giao diện của bộ máy HTTP cụ thể. | Spring `ClientHttpRequestFactory` (cho `RestClient`), `ClientHttpConnector` (cho `WebClient`). | Đang cắm backend nào? Thay backend tại đâu? |
| **Transport / HTTP engine** | Thực thi trao đổi mạng: kết nối TCP, TLS, proxy, giao thức HTTP, ghi/đọc dữ liệu, tái sử dụng kết nối tùy implementation. | JDK `java.net.http.HttpClient`, Apache HttpClient 5, Reactor Netty, Jetty HttpClient. | Có pool không? Timeout, TLS, HTTP/2, redirect và DNS được xử lý thế nào? |

Sự phân lớp là **phân công trách nhiệm**, không bắt buộc là ba thư viện độc lập. Ví dụ, `java.net.http.HttpClient` của JDK vừa cung cấp API trực tiếp để tạo/gửi request vừa sử dụng bộ máy HTTP của JDK. Khi dùng nó qua Spring `RestClient`, một `JdkClientHttpRequestFactory` sẽ đóng vai trò cầu nối.

```mermaid
flowchart TD
    A["Mã nghiệp vụ: lấy đơn hàng"] --> B["API tiện ích: RestClient hoặc WebClient"]
    B --> C["Adapter: RequestFactory hoặc ClientHttpConnector"]
    C --> D["HTTP transport: JDK, Apache, Reactor Netty, Jetty..."]
    D --> E["DNS / TCP / TLS / HTTP / kết nối"]
    E --> F["Dịch vụ từ xa"]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

Một số trách nhiệm nằm ở **ranh giới**: redirect, cookie, nén, authentication hoặc quan sát có thể được hỗ trợ ở cả API cấp cao lẫn transport. Không thể suy ra cấu hình cuối cùng chỉ từ tên `RestClient` hay `WebClient`; phải kiểm tra adapter, engine và chính sách đã thiết lập.

## 3. Đối chiếu các lựa chọn quen thuộc

| Lựa chọn dùng trong ứng dụng | Bản chất | Đường đi đến mạng | Phong cách xử lý |
| --- | --- | --- | --- |
| **JDK `HttpClient`** (`java.net.http`) | API gửi HTTP trực tiếp đồng thời sử dụng implementation của JDK. | `HttpClient.send(...)` hoặc `sendAsync(...)` → bộ máy HTTP của JDK. | Đồng bộ với `send`; bất đồng bộ với `CompletableFuture` qua `sendAsync`. |
| **Spring `RestClient`** | API HTTP fluent, đồng bộ; tiện cho mã Spring và chuyển đổi dữ liệu. | `RestClient` → `ClientHttpRequestFactory` → JDK/Apache/Jetty hoặc implementation phù hợp. | Caller chờ kết quả; `retrieve()` có chính sách xử lý lỗi HTTP mặc định. |
| **Spring `WebClient`** | API HTTP reactive dựa trên Reactor, hỗ trợ pipeline bất đồng bộ và streaming. | `WebClient` → `ClientHttpConnector` → Reactor Netty/JDK/Jetty/Apache tùy cấu hình và thư viện. | Trả `Mono`/`Flux`; công việc HTTP thường diễn ra khi có subscription. |

**Điểm then chốt:** `WebClient` không đồng nghĩa với Reactor Netty. Reactor Netty là một transport phổ biến của `WebClient`; có thể cắm transport khác qua connector. Tương tự, `RestClient` không đồng nghĩa với Apache HttpClient hoặc JDK HttpClient. Backend mặc định có thể phụ thuộc phiên bản Spring, thư viện có mặt trên classpath và cấu hình của ứng dụng; khi yêu cầu vận hành quan trọng, hãy **chỉ định tường minh** thay vì đoán mặc định.

Không nên kết luận rằng chỉ cần đổi API thành reactive thì kết nối sẽ nhanh hơn. Khả năng chịu tải còn phụ thuộc cách dùng tài nguyên, connection pool, downstream, mô hình xử lý và việc có gọi `.block()` trong luồng xử lý reactive hay không. `RestClient` có thể dùng transport hiện đại nhưng vẫn là API đồng bộ; `WebClient` trả kiểu reactive nhưng có thể bị sử dụng theo cách chặn luồng.

## 4. Ba ví dụ cùng mục tiêu, khác cách phân lớp

Các URL sau là **địa chỉ minh họa**, không giả định có dịch vụ thật tại đó. Ví dụ phù hợp với JDK 17+ và các API Spring Framework 6.1+ tương ứng; các đoạn mã đặt trong ngữ cảnh method/cấu hình ứng dụng và lược bỏ import để tập trung vào ranh giới thư viện.

### 4.1. Dùng JDK `HttpClient` trực tiếp

```java
HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/orders/42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() >= 400) {
    throw new IllegalStateException(
            "HTTP " + response.statusCode() + ": " + response.body());
}

String json = response.body();
```

Ở đây, JDK cung cấp cả API tạo request và implementation thực hiện truyền tải. `.connectTimeout(...)` thuộc cấu hình client; `.timeout(...)` là timeout dành cho request theo semantics của JDK. Hai giá trị này **không mặc nhiên là deadline tổng thể** cho toàn bộ nghiệp vụ, gồm retry và xử lý body.

Đặc biệt, phản hồi `404` hoặc `503` **vẫn là phản hồi HTTP bình thường đối với `send(...)`**: JDK trả về `HttpResponse` để ứng dụng tự quyết định xử lý status. Ngoại lệ I/O, timeout, TLS hay ngắt luồng là nhóm lỗi khác. Client nên được tái sử dụng qua nhiều request để có cơ hội tái sử dụng kết nối.

### 4.2. Dùng Spring `RestClient` với JDK transport

```java
HttpClient jdkEngine = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(new JdkClientHttpRequestFactory(jdkEngine))
        .build();

String json = restClient.get()
        .uri("/orders/{id}", 42)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(String.class);
```

Phân công trách nhiệm trong ví dụ:

1. `RestClient` xây URI từ base URL và biến `{id}`, quản lý API gọi và cách đọc body.
2. `JdkClientHttpRequestFactory` chuyển request Spring sang JDK HttpClient.
3. `jdkEngine` đảm nhiệm phần truyền tải kết nối và HTTP.

Với `RestClient.retrieve()`, các HTTP status 4xx/5xx **mặc định được biến thành exception** của Spring (như `RestClientResponseException`); có thể tùy chỉnh bằng `onStatus(...)`. Đây là hành vi ở API cấp cao, khác ví dụ JDK `send(...)` trả `HttpResponse` ngay cả khi status 4xx/5xx.

Muốn dùng Apache HttpClient 5, có thể chọn `HttpComponentsClientHttpRequestFactory` với Apache client được cấu hình riêng. **Cú pháp gọi `restClient.get().uri(...)` có thể giữ nguyên**, nhưng pool, proxy, TLS, redirect và các đặc tính của transport phải xem xét lại theo backend mới. Một số timeout/phương thức quan sát cũng được cấu hình riêng tại factory hoặc engine, không tự xuất hiện từ `RestClient`.

### 4.3. Dùng Spring `WebClient` với Reactor Netty

```java
ConnectionProvider pool = ConnectionProvider.builder("partner-api")
        .maxConnections(50)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

reactor.netty.http.client.HttpClient nettyEngine =
        reactor.netty.http.client.HttpClient.create(pool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyEngine))
        .build();

Mono<String> result = webClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .bodyToMono(String.class);
```

Ở đây:

- `WebClient` tổ chức HTTP request và chuyển response thành `Mono<String>`.
- `ReactorClientHttpConnector` nối API Spring vào Reactor Netty.
- `ConnectionProvider` quản lý tài nguyên pool, còn `nettyEngine` xử lý kết nối, protocol và thời gian chờ ở tầng tương ứng.

`Mono` là mô tả một chuỗi thao tác: nếu không có subscription hoặc terminal operation phù hợp, request thường chưa được thực hiện. Đừng gọi `.block()` trên event-loop phục vụ request reactive. Trong ứng dụng tồn tại lâu dài, hãy quản lý lifecycle và giải phóng `ConnectionProvider` khi ứng dụng dừng; không tạo pool mới cho mỗi request.

`responseTimeout(...)` của Reactor Netty kiểm soát thời gian chờ phản hồi ở tầng transport theo semantics riêng của Reactor Netty; nó **không thay thế hoàn toàn** deadline cho cả chuỗi nghiệp vụ, đặc biệt khi còn thời gian chờ trong pool, retry, đọc/biến đổi dữ liệu và các thao tác khác. `WebClient.retrieve()` cũng mặc định ánh xạ 4xx/5xx thành lỗi (`WebClientResponseException`), có thể tùy chỉnh qua `onStatus(...)` hoặc chọn `exchangeToMono(...)` để tự xử lý response.

## 5. Đặt trách nhiệm đúng chỗ

Khi thiết kế HTTP client tin cậy, mỗi yêu cầu nên được gắn vào nơi cấu hình hoặc kiểm thử thích hợp:

| Mối quan tâm | Điểm khởi đầu hợp lý | Điều cần kiểm chứng |
| --- | --- | --- |
| URI, path/query, header, `Content-Type`, `Accept`, JSON | API tiện ích, codec và cấu hình request | Encoding ký tự đặc biệt, cấu trúc payload, tương thích schema. |
| Đọc body, phân loại 2xx/4xx/5xx, ánh xạ exception nghiệp vụ | API tiện ích và lớp dịch vụ | 404 có thể là “không tìm thấy” hợp lệ; 401/403 không nên retry mù quáng. |
| DNS, TCP connect, TLS, chứng chỉ, proxy, HTTP/1.1/HTTP/2 | Transport và cấu hình mạng | Lỗi bắt tay TLS, proxy, thay đổi endpoint, version negotiation. |
| Connection pool, reuse, giới hạn kết nối, hàng đợi chờ kết nối | Transport và tài nguyên dùng chung | Pool bão hòa, connection leak, keep-alive, backend đóng kết nối cũ. |
| Connect timeout, response/read timeout, thời gian đợi pool | Transport / factory / connector tùy thư viện | Đo và mô phỏng riêng từng pha; tên setting giống nhau không đảm bảo semantics giống nhau. |
| Deadline cho cả thao tác gồm các lần retry | Lớp điều phối ứng dụng / reactive pipeline | Tổng thời gian không vượt ngân sách latency; hủy đúng cách khi hết hạn. |
| Retry, backoff, jitter, circuit breaker | Chính sách tại lớp ứng dụng hoặc thành phần resilience, phối hợp transport | Chỉ retry lỗi tạm thời và thao tác an toàn/idempotent; giới hạn số lần và thời gian. |
| Metrics, trace, log | Instrumentation ở API/facade, interceptor/filter và transport | Có thể đối chiếu status, latency, pool metrics, trace ID; không lộ token hoặc dữ liệu nhạy cảm. |
| Xác thực | API/header, bộ cấp credential; TLS ở transport | Bearer token, làm mới token, mTLS, proxy auth là các cơ chế khác nhau. |

### 5.1. Timeout không phải một nút duy nhất

Một lời gọi đến `GET /orders/42` có thể trải qua: chờ slot trong pool → DNS → TCP connect → TLS handshake → gửi request → chờ/đọc response → giải mã body. Chỉ đặt `connectTimeout = 2s` không giới hạn các pha khác. Chỉ đặt `responseTimeout = 5s` cũng không nhất thiết ràng buộc mọi pha và mọi retry.

Ví dụ, ngân sách nghiệp vụ là 8 giây, mỗi lần gọi có timeout transport 5 giây nhưng được retry hai lần. Nếu không có deadline tổng, thời gian thực tế có thể vượt 8 giây vì cộng thêm chờ pool và backoff. Thiết kế đáng tin cậy cần **ngân sách thời gian tổng** lẫn giới hạn phù hợp cho từng pha, đồng thời kiểm tra chính xác semantics của transport đã chọn.

### 5.2. Retry không tự động an toàn

Lỗi `SocketTimeoutException` hoặc kết nối bị đóng không chứng minh server chưa xử lý request. Với `POST /payments`, client có thể mất response **sau khi** server đã ghi nhận thanh toán. Retry không có idempotency key có nguy cơ tạo giao dịch trùng.

Hãy phân biệt:

- **HTTP response nhận được:** `429` và `503` có thể là lỗi tạm thời; xem `Retry-After`, giới hạn retry, backoff có jitter và khả năng idempotent của operation.
- **Network exception/timeout:** chưa chắc server chưa xử lý; cần thiết kế lại an toàn cho thao tác có side effect.
- **HTTP 400/401/403:** thường cần sửa request, credential hoặc quyền; retry y nguyên thường vô ích.

Transport có thể có cơ chế tự xử lý một số lỗi ở mức thấp; **không dựa vào một giả định về retry mặc định** khi thay thư viện. Chính sách retry nghiệp vụ phải rõ ràng và được kiểm thử độc lập.

### 5.3. Quan sát ở hai phía của adapter

Log ở API cấp cao cho thấy: method, URI template, status, correlation ID và exception sau khi được chuyển đổi. Metrics ở transport cho thấy: số connection đang dùng, số request đợi pool, lỗi connect/TLS, thời gian giữa các pha hoặc số connection tái sử dụng (tùy engine và cấu hình).

Nếu ứng dụng báo timeout nhưng server không thấy request, hãy kiểm tra trước liệu request có đang chờ pool, DNS, TCP connect hoặc TLS hay không. Nếu server đã trả `503`, đó là phản hồi HTTP có status, không phải lỗi thiết lập TCP. Giữ trace/correlation ID xuyên suốt để nối hai góc nhìn; che token, cookie và payload nhạy cảm trong log.

## 6. Khi đổi thư viện, điều gì giữ nguyên và điều gì thay đổi?

Giả sử dự án đang có `RestClient` kết nối qua JDK HttpClient và cần chuyển sang Apache HttpClient 5 vì yêu cầu quản lý pool/proxy cụ thể.

**Thường có thể giữ:** mã nghiệp vụ gọi `get()`, `uri()`, `header()`, `retrieve()`, DTO, đa số bộ xử lý JSON và quy ước status ở Spring.

**Phải xem xét lại:** cách cấu hình timeout, redirect, cookie, proxy, TLS/truststore, pool sizing và lifecycle, HTTP version, instrumentation ở tầng mạng, loại exception I/O và hành vi với connection hỏng. Dù API cấp cao không đổi, kết quả dưới điều kiện mạng bất thường có thể thay đổi.

Quy trình thay backend có kiểm soát:

1. Ghi nhận backend thực tế đang sử dụng cùng phiên bản JDK/Spring/transport và các cấu hình hiện hành.
2. Tạo engine mới bằng cấu hình tường minh; nối nó vào `ClientHttpRequestFactory` hoặc `ClientHttpConnector` phù hợp.
3. Kiểm tra hợp đồng ứng dụng: URI encoding, header, JSON, 2xx/4xx/5xx, response rỗng và streaming (nếu có).
4. Kiểm thử trên HTTP server giả lập chạy qua network thực cho các tình huống: kết nối bị từ chối, response chậm, server đóng kết nối, phản hồi không đầy đủ, redirect, pool bão hòa; thêm TLS/proxy nếu hệ thống sử dụng.
5. Quan sát latency, tỷ lệ lỗi, số connection và khả năng hủy request; điều chỉnh timeout, pool và retry theo mục tiêu của hệ thống.

`MockRestServiceServer` hoặc việc mock `ExchangeFunction` có ích để kiểm tra cách ứng dụng xây/diễn giải request. Nhưng mock bỏ qua socket và TLS nên **không đủ** để xác nhận connect timeout, connection pool, proxy hay hành vi khi server cắt kết nối. Các vấn đề đó cần bài kiểm thử sử dụng transport thực với server kiểm soát được (chẳng hạn WireMock hoặc MockWebServer).

## 7. Hướng chọn cho từng tình huống

| Bối cảnh | Hướng khởi đầu | Lý do và lưu ý |
| --- | --- | --- |
| Ứng dụng Java nhỏ, ít phụ thuộc, gọi vài API theo kiểu đồng bộ/bất đồng bộ đơn giản | JDK `HttpClient` trực tiếp | Có sẵn từ JDK 11; ứng dụng chủ động xử lý status, serialization, retry và policy. |
| Ứng dụng Spring MVC hoặc service đồng bộ, muốn API fluent và tích hợp chuyển đổi JSON | Spring `RestClient` với `ClientHttpRequestFactory` được chọn rõ | API ứng dụng gọn; transport có thể thay theo yêu cầu pool, proxy, TLS và tổ chức vận hành. |
| Ứng dụng reactive cần streaming, composition và backpressure | Spring `WebClient` với connector phù hợp, thường là Reactor Netty | Giữ chuỗi reactive không chặn event loop; quản lý pool và timeout tại transport. |
| Có yêu cầu đặc thù về pool, proxy, TLS hoặc HTTP protocol | Chọn engine đáp ứng yêu cầu rồi nối vào API thích hợp | Đọc tài liệu và kiểm thử **implementation thực tế**, không chọn chỉ theo tên facade. |

Khi đánh giá thư viện, lập bảng yêu cầu trước: API sync/async/reactive; phiên bản Java/Spring; HTTP/2; proxy/mTLS; pool; deadline; retry; metrics/tracing; lifecycle; và khả năng kiểm thử sự cố. Sự quen thuộc của cú pháp chỉ là một tiêu chí.

## 8. Sai lầm phổ biến

**“Dùng WebClient là chắc chắn đang chạy Reactor Netty.”** Không chính xác: connector có thể được cấu hình khác. Hãy kiểm tra bean `WebClient`, dependencies và connector đã chọn.

**“RestClient tự quản lý hết timeout và pool.”** `RestClient` cung cấp API ở tầng ứng dụng; timeout/pool hiệu lực phụ thuộc request factory và transport. Mỗi engine có đặc tính và API cấu hình riêng.

**“Gọi HTTP 500 sẽ luôn ném IOException.”** Sai ở nhiều API: HTTP 500 là một response nhận được; JDK `send()` trả status, trong khi `RestClient.retrieve()` hoặc `WebClient.retrieve()` thường ánh xạ status lỗi thành exception ở tầng API.

**“Đổi từ JDK sang Apache thì chỉ đổi import.”** Cần kiểm tra hành vi kết nối, TLS, redirect, timeout, pool và exception; ngay cả khi signature gọi nghiệp vụ giữ nguyên.

**“Tạo HTTP client mới cho mỗi request để an toàn.”** Cách này tốn chi phí tạo tài nguyên và làm giảm khả năng tái sử dụng connection. Nên quản lý client/engine và pool như tài nguyên dùng chung với lifecycle rõ ràng, phù hợp phạm vi ứng dụng.

## 9. Tự kiểm tra và bài tập áp dụng

**Câu 1.** Trong chuỗi `WebClient → ReactorClientHttpConnector → Reactor Netty → TCP/TLS`, thành phần nào cung cấp `.bodyToMono(...)`, thành phần nào cấu hình pool?  
**Đáp án:** `WebClient` cung cấp `.bodyToMono(...)`; Reactor Netty sử dụng `ConnectionProvider` để quản lý pool. Connector nối hai bên.

**Câu 2.** Cùng một endpoint trả 404: gọi bằng `HttpClient.send()` và `RestClient.retrieve().body(...)` có mặc định như nhau không?  
**Đáp án:** Không. JDK `send()` trả `HttpResponse` chứa status 404; Spring `RestClient.retrieve()` mặc định ánh xạ 4xx thành exception. Ứng dụng có thể tùy chỉnh việc xử lý.

**Câu 3.** Có `connectTimeout = 2s`, `responseTimeout = 5s`, nhưng tác vụ mất 15s khi downstream quá tải. Có thể do đâu?  
**Gợi ý:** Kiểm tra chờ pool, DNS/TLS, thời gian giữa các lần retry, backoff và thiếu deadline tổng; đồng thời xác minh `responseTimeout` có ý nghĩa cụ thể gì đối với engine đang dùng.

**Bài thực hành:** Trong một ứng dụng Spring, viết `RestClient` dùng `JdkClientHttpRequestFactory`. Ghi nhận response 200, 404, 503 và lỗi server ngắt kết nối giữa chừng. Sau đó thay bằng `HttpComponentsClientHttpRequestFactory` với Apache HttpClient 5, giữ nguyên mã gọi `restClient.get().uri(...).retrieve()`. So sánh status mapping, exception, timeout, connection reuse và log mạng; giải thích điểm nào thuộc facade, adapter hoặc transport.

> **Ghi nhớ:** API tiện ích quyết định *mã ứng dụng biểu đạt một HTTP call như thế nào*; adapter quyết định *lệnh đi vào engine nào*; transport quyết định *HTTP call được thực thi trên mạng ra sao*. Một HTTP client tin cậy phải cấu hình và kiểm thử cả ba lớp.
