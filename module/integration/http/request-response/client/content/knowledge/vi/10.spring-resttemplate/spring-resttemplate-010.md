# Đánh giá chuyển sang RestClient theo phiên bản và nhu cầu

> **Chương:** Spring RestTemplate  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường.  
> **Bối cảnh:** Ứng dụng Java/Spring đang có code `RestTemplate`, cần quyết định giữ nguyên, cải tiến cấu hình hay chuyển sang `RestClient` mà không làm thay đổi hợp đồng giao tiếp HTTP ngoài ý muốn.

## 1. Vấn đề cần giải: đổi API Java hay cải thiện độ tin cậy tích hợp?

Một service đặt hàng có hàng chục lời gọi `RestTemplate` tới API thanh toán, kho và vận chuyển. Khi nhóm phát triển chuẩn hóa công nghệ, xuất hiện đề xuất: “Thay tất cả bằng `RestClient` vì đây là API mới hơn”.

Đề xuất có thể hợp lý, nhưng **chỉ đổi tên class không bảo đảm xử lý timeout, retry, auth, kết nối hay lỗi tốt hơn**. Nếu vẫn dùng cùng transport không có pool, mất `Authorization`, đổi cách URL encoding hoặc xử lý sai `204`, hệ thống thậm chí có thể kém tin cậy hơn sau khi migrate.

Điều cần đánh giá gồm hai câu hỏi riêng:

1. **Có thể chuyển về mặt phiên bản không?** Spring Framework và Spring Boot đang chạy có hỗ trợ `RestClient`? Nâng cấp Spring kéo theo thay đổi JDK, Jakarta, thư viện, server và kiểm thử nào?
2. **Có đáng chuyển theo nhu cầu không?** Fluent API có làm code rõ hơn? Có cần tương thích phương thức hiện hữu, xử lý streaming, auth, proxy, timeout, retry, telemetry hoặc hỗ trợ nhiều downstream?

`RestTemplate` và `RestClient` đều là **HTTP client đồng bộ** trong hệ sinh thái Spring. `RestClient` cung cấp API fluent mới nhưng **không phải `WebClient`**, không biến call blocking thành non-blocking, và không tự động áp dụng resilience policy hoàn chỉnh.

### Kết quả học tập

- Xác định ngưỡng phiên bản hỗ trợ `RestClient` và chi phí nâng cấp nếu dự án còn ở Spring cũ.
- Lập ma trận quyết định **giữ RestTemplate, cải tiến tại chỗ, migrate dần hay xem xét WebClient**.
- Đối chiếu `RestTemplate.exchange(...)` với `RestClient.retrieve()/exchange(...)`, gồm headers, generic DTO và response body.
- Phát hiện thay đổi hành vi về 4xx/5xx, URI encoding, interceptor, converter, timeout, transport và resource lifecycle.
- Xây lộ trình thay thế có adapter, metrics, feature flag và kiểm thử hồi quy HTTP thật.

## 2. RestTemplate, RestClient và WebClient có quan hệ gì?

| Lựa chọn | Mô hình thực thi | API điển hình | Phù hợp khi | Không tự mang lại |
| --- | --- | --- | --- | --- |
| **RestTemplate** | Đồng bộ, blocking | `getForObject`, `exchange`, `execute` | Ứng dụng hiện hữu hoạt động tốt, tương thích dài hạn, chưa đủ điều kiện nâng Spring | Tự động retry, token refresh, pool, deadline tổng |
| **RestClient** | Đồng bộ, blocking | `get().uri(...).retrieve().body(...)` | Spring Framework hỗ trợ, muốn fluent API và cấu hình client dễ đọc | Reactive non-blocking, retry/circuit breaker mặc định, phân luồng riêng |
| **WebClient** | Reactive API; transport tùy connector | `get().retrieve().bodyToMono(...)` | Ứng dụng WebFlux/reactive, nhiều I/O cần mô hình bất đồng bộ, streaming/backpressure phù hợp | Chắc chắn nhanh hơn trong mọi workload hoặc tự làm request idempotent |
| **JDK HttpClient** | JDK API sync/async | `send`, `sendAsync` | Ít phụ thuộc Spring, cần API JDK trực tiếp | Mapping DTO Spring và các policy ứng dụng |
| **Apache HttpClient 5 / OkHttp** | HTTP transport/client riêng | API tương ứng | Cần khả năng pooling/proxy/TLS/interceptor chuyên biệt | Mặc định có hợp đồng nghiệp vụ, policy retry an toàn |

`RestTemplate` và `RestClient` có thể dùng chung nhiều thành phần Spring như **`ClientHttpRequestFactory`**, `HttpMessageConverter`, request interceptors và cách ánh xạ dữ liệu. Vì vậy, chuyển sang RestClient thường là **thay đổi tầng gọi HTTP**, không nhất thiết phải thay TLS implementation, connection manager hoặc toàn bộ DTO.

### 2.1. Kiến trúc trước và sau

```mermaid
flowchart LR
    A["Nghiệp vụ"] --> B["CatalogGateway interface"]
    B --> C["RestTemplate adapter<br/>(trước migrate)"]
    B --> D["RestClient adapter<br/>(sau migrate)"]
    C --> E["ClientHttpRequestFactory"]
    D --> E
    E --> F["JDK/Apache/transport được cấu hình"]
    F --> G["Gateway / API đích"]
```

Sơ đồ thể hiện **hướng tổ chức kiến trúc**: adapter có thể được thay sau một interface miền nghiệp vụ trong khi hạ tầng transport được giữ nguyên *nếu việc chia sẻ hoặc tái cấu hình được kiểm soát*. Nó không khuyên tạo đồng thời hai lời gọi thật cho mỗi request. Khi chạy shadow traffic cần đánh giá side effect và quyền truy cập trước khi sao chép request.

### 2.2. RestTemplate có “hết dùng được” ngay không?

Không nên suy luận rằng một API cũ hơn lập tức không còn hoạt động hoặc buộc phải xóa toàn bộ code. Trong các dòng Spring đã có `RestClient`, định hướng phát triển tính năng API đồng bộ thường tập trung ở RestClient, còn RestTemplate tiếp tục xuất hiện trong nhiều dự án hiện hữu. **Trạng thái hỗ trợ, khuyến nghị và deprecation của từng API phải kiểm tra theo phiên bản Spring Framework chính xác mà dự án khóa**; đừng gộp mọi dòng 5.x, 6.x, 7.x thành một thông báo chung.

Migrate có thể là quyết định hợp lý **khi đã nâng Spring vì các lý do khác**, hoặc khi việc tái cấu trúc adapter đang được thực hiện. Nếu một service ổn định chạy dòng Spring cũ, nâng toàn bộ nền tảng chỉ để đổi cú pháp GET có thể không có lợi.

## 3. Đầu tiên phải kiểm kê phiên bản

`RestClient` được giới thiệu ở **Spring Framework 6.1**. Một dự án chỉ có Spring Framework 5.x hoặc 6.0 **không thể đơn giản import `org.springframework.web.client.RestClient`** mà không nâng lên dòng có API đó.

### 3.1. Ma trận định hướng theo thế hệ

| Nền tảng dự án | Spring Framework tương ứng thường gặp | RestClient | Đánh giá |
| --- | --- | --- | --- |
| Spring Boot 2.x | Spring Framework 5.x | **Không có** | Giữ/tối ưu RestTemplate trước; nếu cần RestClient, lập dự án nâng nền tảng riêng |
| Spring Boot 3.0–3.1 | Chủ yếu Spring Framework 6.0 | **Chưa có trong 6.0** | Cần nâng lên thế hệ Framework 6.1 trở lên, theo BOM Boot tương thích |
| Spring Boot 3.2–3.3 | Thường đi với Spring Framework 6.1 | **Có** | Có thể chuyển dần adapter; kiểm tra thư viện/transport |
| Spring Boot 3.4–3.5 | Thường đi với Spring Framework 6.2 | **Có** | Đánh giá migrate theo nhu cầu; giữ cấu hình thực tế của transport |
| Nền tảng dùng Spring Framework 7.x | Tùy thế hệ Spring Boot tương thích | **Có** | Xác nhận Java, Jakarta, API lifecycle và trạng thái các API trên đúng phiên bản |
| Ứng dụng Spring không dùng Boot | Tùy dependency khai báo | **Có nếu Framework đủ phiên bản** | Kiểm tra BOM, `spring-web` và thư viện liên quan |

**Bảng là định hướng, không phải cam kết tương thích cho mọi patch release.** Spring Boot quản lý một tập phiên bản phụ thuộc (BOM); không tự nâng riêng `spring-web` lên 6.1 trong một ứng dụng còn các module Spring 6.0 hoặc Boot 3.0 mà không kiểm tra tính tương thích. Khi hệ thống build dùng dependency management, kiểm tra **resolved dependency tree và runtime version**, không chỉ property trong một file cấu hình.

### 3.2. Chi phí nâng từ Boot 2 sang Boot 3 không chỉ là RestClient

Ví dụ dự án Spring Boot 2.x / Spring Framework 5.x muốn sử dụng RestClient. Việc nâng lên một thế hệ Boot 3.x tương thích có thể kéo theo:

1. **JDK:** Spring Framework 6 dùng nền tảng Java 17 trở lên. Kiểm tra build toolchain, runtime container và JVM trên server.
2. **Jakarta:** thay đổi namespace từ nhiều API `javax.*` của Java EE sang `jakarta.*` — thường ảnh hưởng servlet, validation, persistence và các library liên quan.
3. **Thư viện:** Spring Security, Spring Data, test libraries, HTTP clients, instrumentation và các starter cần phiên bản tương thích.
4. **Cấu hình và runtime:** message converters, JSON mapping, SSL, proxy, metrics/tracing và hành vi mặc định có thể thay đổi khi nâng nền tảng.
5. **Triển khai:** smoke test, load test, kiểm thử lỗi mạng và kiểm tra JDK/container image.

Đó là một **migration nền tảng**, không phải một PR thay từ `RestTemplate` thành `RestClient`. Hãy tách chi phí nâng framework ra khỏi lợi ích của fluent API để ra quyết định thực tế.

### 3.3. Câu hỏi kiểm kê tối thiểu

Trước khi viết kế hoạch, ghi lại:

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| Version | JDK runtime thực, Spring Framework/Boot, patch level và BOM nào? |
| Số call sites | Bao nhiêu nơi tạo `RestTemplate`, bao nhiêu gateway được inject, bao nhiêu `exchange`? |
| Hạ tầng HTTP | `ClientHttpRequestFactory` nào? JDK default, Apache HttpClient 5 hay loại khác? |
| Timeout | Đặt ở đâu, có phân biệt connect/read/pool lease và workflow deadline không? |
| Connection | Có pool? Ai sở hữu và đóng manager/client? Có thống kê pending/leased không? |
| Authentication | Bearer token theo request, Basic, proxy auth, mTLS, interceptor nào? |
| Error | Có `ResponseErrorHandler` riêng? 404/409/429/503 được mapping thế nào? |
| Converter | JSON, XML, form, multipart; có custom `HttpMessageConverter` không? |
| URI | Base URL, encoding, template variables, query lặp, chữ `+` và Unicode có được test không? |
| Observability | Trace context, correlation ID, metric naming và redaction được áp ở đâu? |
| Retry | Đang retry tại service, Spring Retry/Resilience4j, gateway, service mesh hoặc transport? |
| Test | Có HTTP contract tests, MockRestServiceServer, WireMock/MockWebServer và fault injection không? |

## 4. Ma trận quyết định: giữ nguyên, tối ưu tại chỗ hay chuyển?

| Điều kiện | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Dự án Boot 2.x ổn định, ít call sites, chưa được phép nâng nền tảng | **Giữ RestTemplate và củng cố độ tin cậy** | Đổi framework để có cú pháp mới không đáng chi phí/rủi ro riêng |
| Đã có RestClient trong Framework 6.1+, đang phát triển adapter mới | **Ưu tiên RestClient cho code mới** | Fluent API, quy tắc request rõ, dễ áp chuẩn nhóm |
| Dự án Framework 6.1+ có nhiều `RestTemplate` hoạt động ổn định | **Migrate dần theo value/risk** | Không cần đổi đồng loạt khi không mang lại lợi ích đo được |
| Có custom `ResponseErrorHandler` và converter phức tạp | **Lập spike/prototype trước** | Mapping lỗi và behavior tương thích không thể suy từ chữ ký phương thức |
| Vấn đề chính là thiếu pooling, TLS/proxy hoặc timeout | **Sửa transport/config trước** | RestClient không tự khắc phục lớp kết nối |
| Cần stream nhiều response lớn hoặc mô hình reactive | **Đánh giá transport và WebClient riêng** | RestClient vẫn synchronous; chuyển API không tạo backpressure/reactive |
| Cần phân quyền, token refresh, idempotency và retries tin cậy | **Thiết kế client adapter/policy trước** | Các policy không tự sinh chỉ nhờ đổi fluent API |
| Service đã có abstraction gateway và test contract tốt | **Thay implementation từng gateway** | Giảm blast radius, có tiêu chí rollback |

### 4.1. Không chạy migration vì một lý do thiếu căn cứ

Những phát biểu cần kiểm chứng:

- “`RestClient` nhanh hơn `RestTemplate`”: chỉ đúng nếu **benchmark thực tế** với transport, pool, payload, concurrency và môi trường tương đương cho thấy khác biệt. Cả hai thường có thể dùng cùng request factory.
- “`RestClient` tự có retry”: **không**. Retry phải do policy hoặc library/transport cụ thể cung cấp, có giới hạn và idempotency.
- “Chuyển RestClient sẽ không còn blocking”: **sai**. RestClient là synchronous API.
- “Chỉ cần thay `exchange` bằng `retrieve`”: có thể sai ở 4xx/5xx, streaming, status handler và cách giải mã body.
- “RestTemplate cũ nên xóa ngay”: quyết định cần xét phiên bản/hỗ trợ, nguy cơ bảo mật, giá trị thay đổi và ngân sách kiểm thử.

### 4.2. Một thuật toán quyết định ngắn

```mermaid
flowchart TD
    A["Có yêu cầu chuyển API HTTP client?"] --> B{"Framework hỗ trợ<br/>RestClient (6.1+)?"}
    B -- "Không" --> C{"Có kế hoạch nâng nền tảng<br/>vì bảo trì/an ninh?"}
    C -- "Không" --> D["Giữ RestTemplate;<br/>củng cố transport/tests"]
    C -- "Có" --> E["Nâng nền tảng có kiểm chứng<br/>rồi đánh giá adapter"]
    B -- "Có" --> F{"Cần reactive/streaming<br/>non-blocking?"}
    E --> F
    F -- "Có" --> G["Đánh giá WebClient/<br/>transport async riêng"]
    F -- "Không" --> H{"Lợi ích migration<br/>vượt rủi ro regression?"}
    H -- "Chưa" --> D
    H -- "Có" --> I["Migrating incrementally:<br/>adapter + contract tests"]
```

## 5. So sánh API theo thao tác thật

### 5.1. Đọc tài nguyên bằng GET

**RestTemplate:**

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

RestTemplate template = new RestTemplate();
HttpHeaders headers = new HttpHeaders();
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(accessToken);

ResponseEntity<ProductDto> response = template.exchange(
        "https://catalog.example.test/v1/products/{id}",
        HttpMethod.GET,
        new HttpEntity<Void>(headers),
        ProductDto.class,
        42L);
ProductDto product = response.getBody();
```

**RestClient (Spring Framework 6.1+):**

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .build();

ResponseEntity<ProductDto> response = client.get()
        .uri("/v1/products/{id}", 42L)
        .accept(MediaType.APPLICATION_JSON)
        .headers(h -> h.setBearerAuth(accessToken))
        .retrieve()
        .toEntity(ProductDto.class);
ProductDto product = response.getBody();
```

Hai đoạn đều minh họa **cùng một GET có Bearer token**, nhưng không mặc định hoàn toàn tương đương ở transport, thời gian chờ hoặc error handler: ở ví dụ cả hai client được tạo với default factory theo môi trường đang chạy. Trong dự án, hãy dùng bean được cấu hình chứ không tạo client tạm tại mỗi nơi gọi.

`ProductDto` là DTO do ứng dụng định nghĩa. Khi JSON có field mới/thiếu/sai kiểu, phản ứng cụ thể phụ thuộc JSON converter và cấu hình mapper.

### 5.2. POST JSON và phân biệt 200/201/202/204

`RestTemplate.postForEntity(...)` và `RestClient.post().retrieve().toEntity(...)` đều có thể trả `ResponseEntity`, giúp client đọc **status, headers, body**. Đừng chỉ dùng `body(ProductDto.class)` rồi mất thông tin `Location` trong `201 Created` hoặc coi `202 Accepted` là công việc hoàn tất.

```java
// RestClient đã được cấu hình từ trước.
ResponseEntity<CreateOrderResponse> created = client.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .headers(h -> {
            h.setBearerAuth(accessToken);
            h.set("Idempotency-Key", operationKey);
        })
        .body(new CreateOrderRequest("P-42", 2))
        .retrieve()
        .toEntity(CreateOrderResponse.class);

switch (created.getStatusCode().value()) {
    case 201 -> {
        java.net.URI location = created.getHeaders().getLocation();
        // Kiểm tra URI và hợp đồng API trước khi sử dụng tiếp.
    }
    case 202 -> {
        // Đã chấp nhận nhưng job chưa chắc hoàn tất.
        // Lưu operationId và theo dõi theo hợp đồng endpoint.
    }
    case 200 -> {
        // Thành công theo ngữ nghĩa của API, validate body.
    }
    case 204 -> {
        // Không có HTTP response body; không deserialize JSON.
    }
    default -> {
        // Xử lý status không được liệt kê rõ trong contract.
    }
}
```

**Các class `CreateOrderRequest` và `CreateOrderResponse` là DTO minh họa**, không phải class của Spring. `Idempotency-Key` có ý nghĩa chỉ khi **server hỗ trợ và cam kết** hành vi xử lý trùng; việc client thêm header không tự bảo đảm POST an toàn khi retry.

### 5.3. Body là generic collection

RestTemplate có thể dùng `ParameterizedTypeReference<T>`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<java.util.List<ProductDto>> listType =
        new ParameterizedTypeReference<>() {};

ResponseEntity<java.util.List<ProductDto>> legacy = template.exchange(
        "https://catalog.example.test/v1/products",
        HttpMethod.GET, HttpEntity.EMPTY, listType);
```

RestClient cũng hỗ trợ kiểu tương ứng:

```java
ResponseEntity<java.util.List<ProductDto>> modern = client.get()
        .uri("/v1/products")
        .retrieve()
        .toEntity(new ParameterizedTypeReference<
                java.util.List<ProductDto>>() {});
```

**Giữ nguyên generic type** thay vì đổi thành `List.class` rồi cast, vì type erasure có thể khiến kết quả chỉ chứa `Map` thay vì DTO như mong đợi.

## 6. Bảng mapping API RestTemplate sang RestClient

| RestTemplate hiện tại | RestClient thường dùng | Kiểm tra khi chuyển |
| --- | --- | --- |
| `getForObject(url, T.class)` | `get().uri(...).retrieve().body(T.class)` | `body(...)` có thể trả null khi không có body |
| `getForEntity(...)` | `get().uri(...).retrieve().toEntity(T.class)` | Không bỏ quên status/headers |
| `postForObject(...)` | `post().uri(...).body(dto).retrieve().body(T.class)` | 201/202/204, Content-Type, idempotency |
| `postForEntity(...)` | `post().uri(...).body(dto).retrieve().toEntity(T.class)` | `Location`, `ETag`, body vắng mặt |
| `exchange(..., HttpMethod.PUT, ...)` | `put().uri(...).body(dto).retrieve()...` | Kiểm tra conditional `If-Match` và status |
| `exchange(..., HttpMethod.DELETE, ...)` | `delete().uri(...).retrieve()...` | 204 không body; API có thể trả 404 |
| `exchange(..., ParameterizedTypeReference)` | `retrieve().toEntity(ParameterizedTypeReference)` | Giữ generic type và converter |
| `execute(..., ResponseExtractor)` | `exchange((request,response) -> ...)` hoặc API phù hợp | Body stream và sở hữu response khác nhau; phải test |
| `setErrorHandler(...)` | `defaultStatusHandler(...)` / `onStatus(...)` / mapping ngoại lệ | Không copy logic máy móc; `exchange(...)` có quy tắc khác `retrieve()` |
| `setInterceptors(...)` | `RestClient.Builder.requestInterceptor(...)` | Thứ tự, context, header và redaction |
| `setMessageConverters(...)` | `RestClient.Builder.messageConverters(...)` | Jackson/XML/form và custom converters |
| `setRequestFactory(...)` | `RestClient.Builder.requestFactory(...)` | Pool, TLS, proxy, timeout, close lifecycle |
| `setUriTemplateHandler(...)` | `uriBuilderFactory(...)` / `baseUrl(...)` | Encoding, query, URI template và ký request |

Đây là **bản đồ ý tưởng**, không phải script search-and-replace. Đặc biệt, `RestTemplate.execute` với `ResponseExtractor` có thể stream dữ liệu rất lớn; nếu đổi thành `RestClient.retrieve().body(byte[].class)`, ứng dụng có thể bất ngờ tải toàn bộ body vào heap.

## 7. Điểm nhạy cảm nhất: thay đổi xử lý lỗi HTTP

### 7.1. RestTemplate mặc định

Với `RestTemplate`, hành vi mặc định thông thường là dùng `DefaultResponseErrorHandler`. Nhiều mã HTTP 4xx và 5xx khiến lời gọi ném `HttpClientErrorException` hoặc `HttpServerErrorException`, thay vì trả `ResponseEntity` thông thường.

Ứng dụng có thể đã cài một `ResponseErrorHandler` riêng:

```java
import org.springframework.web.client.DefaultResponseErrorHandler;

// RestTemplate có thể được cấu hình:
// template.setErrorHandler(customErrorHandler);
//
// Nếu customErrorHandler xem 404 là response bình thường,
// logic nghiệp vụ hiện tại có thể mong đợi ResponseEntity 404,
// chứ không mong exception.
```

### 7.2. RestClient.retrieve() mặc định

`RestClient.retrieve()` thông thường cũng báo lỗi cho nhiều status 4xx/5xx, nhưng cách gắn handler theo **fluent API** là khác:

```java
import org.springframework.web.client.RestClient;

RestClient api = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException();
                })
        .build();
```

`ProductNotFoundException` ở trên là exception do ứng dụng tự định nghĩa. Khi dùng `defaultStatusHandler` hoặc `onStatus`, thứ tự áp dụng và logic handler mặc định cần được kiểm tra trên phiên bản Spring đang dùng. Đừng giả định handler tùy chỉnh sẽ chạy cho mọi response nếu đã dùng một tầng wrapper khác.

**Khác biệt quan trọng:** `RestClient.exchange(...)` cấp quyền kiểm soát response trực tiếp, và các status handler của `retrieve()` không được áp dụng giống hệt cho nhánh `exchange(...)`. Nếu chuyển một nơi gọi sang `exchange(...)` để đọc header mà quên kiểm tra `response.getStatusCode()`, lỗi 503 có thể bị coi là dữ liệu hợp lệ.

### 7.3. Cách chuẩn hóa lỗi an toàn

Một adapter nên phân biệt:

```text
RemoteSuccess(status, headers, body)
RemoteHttpFailure(actualStatus, problemType, vendorCode, retryAfter)
RemoteTransportFailure(cause)
RemoteOutcomeUnknown(operationKey / reference)
```

- **Status HTTP thực tế** lấy từ response hoặc exception phù hợp; không thay bằng `status` trong body Problem Details nếu mâu thuẫn.
- Problem Details (`application/problem+json`) và schema JSON vendor phải được giải mã theo **Content-Type và hợp đồng API**.
- `Retry-After` có thể hữu ích với `429`/`503`; không tự retry POST có side effect nếu không có idempotency.
- **Transport exception** (DNS, TLS, connect/read timeout, connection reset) không đồng nghĩa server trả 500. Với POST, có thể phải đánh dấu **kết quả chưa xác định**.
- Mọi exception/log phải loại bỏ access token, cookie, dữ liệu cá nhân và body nhạy cảm.

### 7.4. Mẫu chuyển đổi lỗi từ RestClient

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class PaymentLookup {
    private final RestClient api;

    public PaymentLookup(RestClient api) {
        this.api = api;
    }

    public String readStatus(String paymentId) {
        try {
            return api.get()
                    .uri("/v1/payments/{id}", paymentId)
                    .retrieve()
                    .body(String.class);
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            HttpHeaders headers = ex.getResponseHeaders();
            // Chỉ đọc có giới hạn/mask response body theo contract.
            // HTTP status và headers là nguồn phân loại ban đầu.
            throw new UpstreamHttpException("payments", status, ex);
        } catch (ResourceAccessException ex) {
            // Thường gồm lỗi I/O/transport. Không giả lập HTTP 500.
            throw new UpstreamTransportException("payments", ex);
        }
    }
}
```

`UpstreamHttpException` và `UpstreamTransportException` là **kiểu lỗi ứng dụng cần định nghĩa**; mã minh họa đường phân loại, chưa cài chính sách retry. `ResourceAccessException` là wrapper của một số lỗi I/O và chi tiết nguyên nhân cần được phân tích đúng. Nếu project đã có phân cấp exception cho RestTemplate, giữ tương thích contract tầng nghiệp vụ trong giai đoạn migrate sẽ giảm rủi ro.

## 8. URI và encoding: regression khó nhìn thấy nhất

Một trong những thay đổi dễ gây lỗi khi chuyển API là **cách tạo URI và mã hóa path/query**, đặc biệt khi ứng dụng đang ghép chuỗi URL.

Xét đầu vào:

```text
search = "c++ & java"
tenant = "team/a"
path ID = "order/42"
```

Nếu tự nối:

```java
String url = "https://catalog.example.test/search?q=" + search;
```

Kết quả có dấu `+`, `&` hoặc `/` mang ngữ nghĩa riêng trong URL, có thể tạo tham số sai hoặc path sai. Dùng URI builder/template đúng cách:

```java
import org.springframework.web.util.UriComponentsBuilder;
import java.net.URI;

URI uri = UriComponentsBuilder
        .fromUriString("https://catalog.example.test/search")
        .queryParam("q", "{query}")
        .encode()
        .buildAndExpand("c++ & java")
        .toUri();

ResponseEntity<String> result = client.get()
        .uri(uri)
        .retrieve()
        .toEntity(String.class);
```

Ví dụ dùng **URI template** để mã hóa giá trị dữ liệu; không bảo đảm mọi API đều có cùng quy ước decode `+`/`%20` ở query. Nếu ứng dụng có chữ ký HMAC theo canonical URI, **khác một byte encoding cũng có thể làm chữ ký sai**. Cần test URI raw trên wire, không chỉ so sánh một object `URI` trong unit test.

### Các ca bắt buộc so sánh trước/sau

| Đầu vào | Rủi ro cần kiểm tra |
| --- | --- |
| Space trong query | `%20` hay `+` tùy hợp đồng và cách encode |
| Dấu `+` literal | Không bị hiểu nhầm thành khoảng trắng trong form-style decoding |
| Dấu `&` và `=` | Không biến dữ liệu thành tham số mới |
| Unicode tiếng Việt | UTF-8 percent encoding nhất quán |
| Path segment chứa dấu `/` | Không vô tình thành nhiều path segments |
| Query parameter lặp | Giữ số lượng và thứ tự nếu API phụ thuộc |
| URL đã percent-encode | Không **double encode** `%` thành `%25` |
| Base URL có path | Tránh ghép sai slash, query, fragment |
| Header ký request | Canonical path/query giữ đúng byte theo hợp đồng |

**Không tự giả định mọi migration giữ nguyên URI encoding.** Thực thi test với server ghi lại raw path/query là cách đáng tin hơn chỉ review diff.

## 9. Headers và authentication: không chuyển tiếp credential bừa bãi

Khi chuyển sang RestClient, phải giữ nguyên chính sách về:

- `Authorization: Bearer ...` đúng audience/scope, lấy token theo request hoặc principal.
- `User-Agent` dùng để tự mô tả client, **không** xác thực.
- `X-Correlation-ID` và W3C `traceparent` nếu hạ tầng propagate tracing.
- Custom header như `X-Tenant-ID` chỉ theo hợp đồng; server không được tin làm nguồn quyền tự động.
- `Content-Type` mô tả **request body**, còn `Accept` mô tả định dạng mong muốn.
- `Idempotency-Key` nếu đối tác hỗ trợ và caller có yêu cầu thử lại thao tác có side effect.

Ví dụ:

```java
RestClient partner = RestClient.builder()
        .baseUrl("https://partner.example.test")
        .defaultHeader("User-Agent", "inventory-sync/2.1")
        .build();

ResponseEntity<String> response = partner.get()
        .uri("/v1/orders/{id}", orderId)
        .headers(h -> {
            h.setBearerAuth(tokenForCurrentPrincipal);
            h.set("X-Correlation-ID", correlationId);
            h.set("X-Tenant-ID", tenantId);
        })
        .retrieve()
        .toEntity(String.class);
```

**Không đặt `tokenForCurrentPrincipal` làm `defaultHeader` trên một builder dùng chung cho nhiều người dùng.** Giá trị default có thể bị dùng sai scope khi client tái sử dụng. Token và correlation ID thường cần xác định theo request.

### 9.1. Interceptor và thứ tự áp dụng

`RestTemplate` thường cấu hình `ClientHttpRequestInterceptor` trên template. `RestClient.Builder` cũng hỗ trợ request interceptor. Khi migrate:

1. Liệt kê toàn bộ interceptor hiện tại và xác định thứ tự của chúng.
2. Kiểm tra interceptor gắn token **trước** tracing/logging hay sau; tránh log credential.
3. Nếu có retry interceptor, xác định request body có thể replay và response cũ được giải phóng đúng.
4. Không để hai tầng cùng retry (interceptor + gateway/mesh) làm tăng số request ngoài dự kiến.
5. Xác định context propagation nếu request được gọi từ thread pool hoặc xử lý async.
6. Test redirect sang host khác: không chuyển `Authorization` hoặc custom secret ra ngoài allowlist.

Việc cấu hình một interceptor giống tên không đủ chứng minh hành vi **giống hệt**: đường đi giữa handler, factory, tracing và message converter có thể khác do version.

## 10. Transport và timeout: thường quan trọng hơn fluent API

`RestTemplate` và `RestClient` đều dựa trên **`ClientHttpRequestFactory`** để thực thi HTTP. Nếu chuyển từ Apache HttpClient 5 có pool sang request factory mặc định khác, throughput, latency, TLS/proxy và cookie handling có thể thay đổi dù code gọi API trông ngắn hơn.

### 10.1. Chọn và giữ transport một cách tường minh

Ví dụ Spring Framework 6.1+ với Apache HttpClient 5 Classic:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apache);

RestClient restClient = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .requestFactory(factory)
        .build();

// Quan trọng: Bean/factory quản lý lifecycle của apache và pool
// theo quyền sở hữu được thiết kế; không đóng mỗi request.
```

Đây là cấu hình pooling cơ bản, **chưa phải production-ready**: cần timeout, proxy, TLS, idle eviction, policy redirect và graceful shutdown. Một số phương thức cấu hình timeout thay đổi giữa các minor version của Spring Framework/Apache HC5; khóa phiên bản rồi xác minh API trước khi áp dụng.

### 10.2. Ba timeout khác nhau

| Giới hạn | Tác dụng | Điều không thay thế |
| --- | --- | --- |
| **Pool connection-request timeout** | Thời gian chờ lấy connection từ pool | Không giới hạn toàn bộ thời gian kết nối và xử lý response |
| **Connect timeout** | Thời gian thiết lập connection mới | Không bảo đảm server sẽ gửi body nhanh |
| **Response/read timeout** | Thời gian chờ dữ liệu phản hồi theo transport | Không phải deadline tổng nếu có retries/backoff |
| **Workflow deadline** | Tổng ngân sách cho một thao tác nghiệp vụ qua nhiều HTTP calls | Không tự sinh chỉ từ connect/read timeout |

Nếu RestTemplate cũ đã cấu hình các timeout trên, migration phải **giữ semantics**, không chỉ giữ giá trị số. Ví dụ `setReadTimeout(5000)` trong một request factory không nhất thiết tương đương trực tiếp với timeout của transport khác; cần fault injection với slow headers, slow body và pool cạn.

### 10.3. Connection manager và resource lifecycle

Khi dùng Apache HttpClient 5, đóng `CloseableHttpClient` và connection manager theo **owner** của bean. Đừng đóng mỗi request khiến pool không tái sử dụng được; cũng đừng quên đóng manager khi ứng dụng shutdown.

Nếu dùng chung manager giữa nhiều client, phải cấu hình quyền sở hữu thích hợp và đóng **sau cùng** khi mọi client ngừng sử dụng. Một RestClient facade không thay thế nhiệm vụ đó. Khi streaming response, bảo đảm body được đọc/giải phóng trong phạm vi hợp lệ để connection không bị giữ vô hạn.

### 10.4. Boot-managed RestClient.Builder

Ở các thế hệ Spring Boot có hỗ trợ RestClient, ứng dụng có thể dùng **builder được Boot cấu hình** qua dependency injection thay vì tự gọi `RestClient.create()` ở từng service. Điều này giúp áp dụng những customizer và conventions chung do Boot/layer ứng dụng cung cấp.

```java
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class InventoryGateway {
    private final RestClient rest;

    public InventoryGateway(RestClient.Builder builder) {
        this.rest = builder
                .baseUrl("https://inventory.example.test")
                .build();
    }
}
```

**Điểm phải xác minh:** builder được inject có những customizations nào trong **phiên bản Boot đang dùng** — request factory, message converters, metrics/observation, SSL, proxy và timeout? Không mặc định mọi auto-configuration đều áp dụng đúng chính sách của RestTemplate cũ. Nếu nhiều gateway cấu hình riêng, nên dùng builder copy/clone hoặc cơ chế bean configuration phù hợp phiên bản để tránh làm nhiễm cấu hình giữa downstream.

## 11. Retry, backoff và idempotency: không phải quà tặng của RestClient

Một migration nguy hiểm là thêm `retryWhen` hoặc annotation retry một cách đại trà “để client mới tin cậy hơn”.

| Sự cố | Có nên retry? | Yêu cầu trước khi thử lại |
| --- | --- | --- |
| GET nhận `503` | Có thể | Backoff/jitter, `Retry-After` nếu có, deadline và giới hạn attempt |
| GET nhận `429` | Có thể sau khi giảm tải | Rate limit policy và khoảng chờ của upstream |
| POST tạo đơn bị timeout | **Không tự động** | Idempotency key được server hỗ trợ hoặc tra cứu/đối soát |
| POST nhận `202 Accepted` | Không retry POST chỉ vì job chưa xong | Poll trạng thái operation theo contract |
| `401` do token hết hạn | Có thể gửi lại sau refresh hợp lệ **một lần có giới hạn** | Credential scope, audience, request replay safety |
| `403` do thiếu quyền | Thường không | Sửa quyền hoặc cấu hình; retry y nguyên không hữu ích |
| `409`/`412` do xung đột | Thường không retry mù | Giải quyết conflict/precondition theo nghiệp vụ |
| SSL certificate/hostname error | Không | Sửa trust/TLS; không tắt verification |

**Retry là đặc tính của policy ứng dụng**. RestClient có thể hoạt động với Spring Retry, Resilience4j hoặc giải pháp khác, nhưng mỗi bộ có chi phí cấu hình, giám sát và tương tác với gateway retry. Phải đo **tổng attempts qua mọi tầng**, không chỉ attempts ở một method Java.

Đặc biệt, timeout sau POST có thể xảy ra **sau khi server đã tạo đơn** nhưng trước khi response được giao tới client. Kết quả là *outcome unknown*, không phải bằng chứng server chưa xử lý.

## 12. Streaming và response lớn: đừng thay thành body(byte[])

Một integration hiện hữu có thể dùng `RestTemplate.execute(...)` cùng `ResponseExtractor` để stream file hoặc đọc body có giới hạn. Nếu chuyển thành:

```java
byte[] entireFile = client.get()
        .uri("/downloads/large-file")
        .retrieve()
        .body(byte[].class);
```

…client có thể tải cả file vào heap, thay đổi hoàn toàn footprint và hành vi khi body quá lớn. Với file vài GB, cần **streaming có kiểm soát** và giải phóng connection đúng lúc.

Một ví dụ kiểm soát response trực tiếp qua `RestClient.exchange(...)` (cú pháp cho Spring Framework 6.1+):

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

public final class DocumentDownloader {
    private final RestClient client;

    public DocumentDownloader(RestClient client) {
        this.client = client;
    }

    public Path download(Path destination) {
        return client.get()
                .uri("/v1/documents/export")
                .exchange((request, response) -> {
                    HttpStatusCode status = response.getStatusCode();
                    if (!status.is2xxSuccessful()) {
                        // exchange(...) phải xử lý status rõ ràng.
                        throw new IOException(
                                "Export returned HTTP " + status.value());
                    }
                    Path temp = Files.createTempFile(
                            destination.getParent(), "export-", ".part");
                    try {
                        try (InputStream in = response.getBody()) {
                            Files.copy(in, temp,
                                    StandardCopyOption.REPLACE_EXISTING);
                        }
                        return Files.move(temp, destination,
                                StandardCopyOption.REPLACE_EXISTING);
                    } finally {
                        Files.deleteIfExists(temp);
                    }
                });
    }
}
```

Đây là ví dụ minh họa xử lý stream **bên trong callback**; ở production phải bổ sung giới hạn kích thước tải, quota disk, deadline, đường dẫn an toàn, kiểm tra `Content-Type`, checksum và chính sách ghi đè. Đừng trả `InputStream` từ callback rồi giả định nó sẽ sống sau khi response được giải phóng.

**Cảnh báo:** Dùng `exchange(...)` nghĩa là bạn tự phân loại lỗi trong callback; status handler mặc định của `retrieve()` không được áp dụng tương đương. Nếu body lỗi cần parse Problem Details, hãy làm trong phạm vi có kiểm soát, không đọc vô hạn rồi log nguyên body.

## 13. Chiến lược migration ít rủi ro: adapter và feature flag

Một service ổn định không nên đổi đồng thời toàn bộ call sites rồi mới phát hiện response 404 đã thay đổi từ exception sang null. Cách an toàn hơn là **một lớp adapter cho một downstream/use case**, có contract tests chung.

### 13.1. Định nghĩa interface ở tầng nghiệp vụ

```java
import java.util.Optional;

public interface CatalogGateway {
    Optional<ProductDto> findById(String id);
}
```

Interface này chỉ thể hiện kết quả nghiệp vụ. Nó **không lộ** `RestTemplate`, `RestClient`, `ResponseEntity` hoặc exception Spring ra các service phía trên.

### 13.2. Adapter hiện hữu dùng RestTemplate

```java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestTemplate;

public final class LegacyCatalogGateway implements CatalogGateway {
    private final RestTemplate rest;
    private final String baseUrl;

    public LegacyCatalogGateway(RestTemplate rest, String baseUrl) {
        this.rest = rest;
        this.baseUrl = baseUrl;
    }

    @Override
    public Optional<ProductDto> findById(String id) {
        try {
            ProductDto dto = rest.getForObject(
                    baseUrl + "/v1/products/{id}", ProductDto.class, id);
            return Optional.ofNullable(dto);
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }
}
```

**Lưu ý:** ví dụ giả định API quy định 404 = không tìm thấy product. Nếu 404 có thể nghĩa route sai hoặc token không có quyền nhìn thấy tài nguyên, phải có contract và observability phù hợp; không biến mọi 404 thành `Optional.empty()` theo thói quen.

### 13.3. Adapter mới dùng RestClient

```java
import java.util.Optional;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.HttpClientErrorException;

public final class ModernCatalogGateway implements CatalogGateway {
    private final RestClient client;

    public ModernCatalogGateway(RestClient client) {
        this.client = client;
    }

    @Override
    public Optional<ProductDto> findById(String id) {
        try {
            ProductDto dto = client.get()
                    .uri("/v1/products/{id}", id)
                    .retrieve()
                    .body(ProductDto.class);
            return Optional.ofNullable(dto);
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }
}
```

Hai adapter vẫn phải dùng cùng **hợp đồng error/status, timeout, proxy và auth**. Trong Spring, `RestClientResponseException` là một superclass hữu ích để xử lý nhiều response errors; khi chuyển, nên kiểm tra loại exception thực tế theo phiên bản để tránh bắt thiếu các biến thể.

### 13.4. Feature flag để bật dần

```text
CatalogGateway (business contract)
   |
   +-- Feature flag OFF -> LegacyCatalogGateway
   |
   +-- Feature flag ON  -> ModernCatalogGateway
```

Lộ trình thực tiễn:

1. Thêm adapter mới và chạy **contract tests** chung, chưa đổi traffic.
2. Bật cho môi trường thử nghiệm có gateway/SSL/proxy tương đương production.
3. Bật cho một tỷ lệ traffic **được phép** bằng flag hoặc cấu hình theo service instance; kiểm tra latency/error.
4. So sánh URI raw, headers, status, loại lỗi, attempts, pool metrics và request size.
5. Rollback nhanh về adapter cũ nếu có sai khác quan trọng.
6. Chỉ xóa RestTemplate cũ khi không còn caller phụ thuộc và đã qua ít nhất một chu kỳ vận hành phù hợp.

**Không “shadow” các thao tác POST/PUT/DELETE có side effect** bằng cách gửi cả request thật tới cả hai adapter. Việc đó có thể tạo giao dịch trùng, gửi email hai lần hoặc làm thay đổi dữ liệu. Đối chứng với **mock server**, sandbox, GET an toàn hoặc các phép so sánh không phát request thứ hai.

## 14. Kiểm thử hành vi trước/sau: quan trọng hơn kiểm tra cú pháp

### 14.1. Bảng contract parity

| Nội dung | Dữ liệu test | Kỳ vọng trước và sau migration |
| --- | --- | --- |
| GET 200 JSON | JSON hợp lệ | DTO tương đương, cùng converters và charset |
| GET 404 | HTTP 404 + Problem Details | Cùng domain result/exception; không tự đổi thành null |
| POST 201 | `Location` + body | Giữ status, URI và ID resource |
| POST 202 | Operation ID/status URL | Không đánh dấu nghiệp vụ completed sớm |
| DELETE 204 | Không body | Thành công, không cố parse JSON |
| 401 Bearer | Challenge và expired token | Token refresh có giới hạn, không loop |
| 403 | Scope không đủ | Không retry vô ích |
| 409/412 | Conflict/precondition | Giữ mã domain, không bỏ `If-Match` |
| 429/503 | `Retry-After` + error JSON | Phân loại đúng và retry chỉ khi an toàn |
| Body error HTML | Proxy trả HTML | Fallback, không cố parse JSON rồi crash |
| Unicode, `+`, `%20`, `/` | URI variables/query | Same raw URI semantics, không double encode |
| Header custom | Correlation, tenant, User-Agent | Không bị mất, không lộ token |
| Timeout connect/response | Server delay | Tương đương class lỗi/deadline dự kiến |
| Pool cạn | Nhiều request đồng thời | Không tạo kết nối vô hạn hoặc chờ quá ngưỡng |
| Redirect cross-origin | 302/307 | Không rò credential, body/method đúng policy |
| Response streaming | Body lớn/slow/chunked | Không OOM, giải phóng connection |
| Reset sau POST | Server xử lý rồi cắt connection | Outcome unknown, không tạo lại giao dịch mù |
| Tracing/logging | traceparent/correlation | Đồng nhất trace/log và redaction |

**Không thể kết luận parity chỉ từ việc mock `RestClient` hay `RestTemplate` trong unit test**. Ít nhất cần test gửi request HTTP tới server cục bộ để quan sát thực tế path/query/headers/body, và một số test qua proxy hoặc gateway khi kiến trúc sử dụng chúng.

### 14.2. MockRestServiceServer với RestClient.Builder

Spring Test hỗ trợ `MockRestServiceServer` để kiểm tra HTTP calls được tạo bởi Spring client. Với `RestClient`, có thể bind server giả vào `RestClient.Builder`:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientContractTest {
    @Test
    void preservesUriAndParsesJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.example.test");
        MockRestServiceServer mock =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        mock.expect(requestTo(
                    "https://catalog.example.test/v1/products/42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                    "{\"id\":\"42\",\"name\":\"Desk\"}",
                    MediaType.APPLICATION_JSON));

        ProductDto product = client.get()
                .uri("/v1/products/{id}", "42")
                .retrieve()
                .body(ProductDto.class);

        assertNotNull(product);
        assertEquals("42", product.id());
        mock.verify();
    }
}
```

Ở đây `ProductDto` là **record/DTO do bài thực hành cung cấp**, ví dụ `record ProductDto(String id, String name) {}` với Java 17+. Test minh họa cần `spring-test` và JUnit Jupiter tương thích phiên bản. Một unit/contract test bằng mock có thể kiểm tra URI/method/converter nhưng **không đo TLS, proxy, connection pool hoặc timeout thật**.

### 14.3. Test cùng một bộ case cho hai adapter

Giả sử `LegacyCatalogGateway` và `ModernCatalogGateway` cùng implement `CatalogGateway`. Tạo bộ ca kiểm thử chung ở mức **interface/adapter contract**:

```text
Given HTTP 200 + Product JSON
  When findById("42")
  Then Optional<ProductDto> chứa dữ liệu tương đương

Given HTTP 404
  When findById("missing")
  Then Optional.empty() đúng contract

Given HTTP 503 + Retry-After
  When findById("42")
  Then map thành UpstreamUnavailable, không tự tạo 3 requests vô hạn

Given transport reset trước response
  When gọi GET
  Then phân loại TransportFailure, có deadline
```

Để kiểm tra các request **thật trên wire**, dùng HTTP server cục bộ như WireMock, MockWebServer hoặc JDK HttpServer và chạy cả hai adapter trước cùng kịch bản. Test độ lệch URI encoding bằng cách server **ghi raw query/path**; kiểm thử `MockRestServiceServer` đơn thuần có thể không phơi bày mọi khác biệt transport.

### 14.4. Test migration với side effect

Cho API POST tạo đơn:

```text
POST /orders + Idempotency-Key=op-42
  -> server tạo order-8431
  -> response 201 bị mất do reset
```

Client phải báo **outcome unknown** hoặc đối soát theo contract, không mặc định retry tạo đơn lần thứ hai. Migration không được đổi behavior thành “cứ exception thì chạy lại lambda” mà chưa xét idempotency.

## 15. Vận hành: chứng minh migration tốt hơn bằng số liệu

Trước và sau migration, đo:

| Nhóm | Metric/quan sát |
| --- | --- |
| HTTP | Requests/sec, status distribution 2xx/3xx/4xx/5xx, latency p50/p95/p99 |
| Network | DNS/TLS/connect/read timeout, reset, proxy 407, redirect count |
| Pool | Leased/available/pending connections nếu transport hỗ trợ |
| Retry | Attempts/logical call, retry amplification, backoff duration |
| Error contract | Số response sai schema, Problem Details vs vendor format, unexpected 204 |
| Business | Tỷ lệ tạo đơn thành công cuối, duplicate transaction, accepted vs completed |
| Security | Header/token redaction, sai scope/tenant, cross-origin redirect |
| Observability | Trace continuity, correlation ID, route template và log context |
| Resources | Heap, CPU, thread count, open sockets/file descriptors, GC |

Tránh metric labels chứa token, user ID, correlation ID riêng từng request hoặc raw URL có query nhạy cảm. Nếu mục tiêu migration là **giảm mã lặp**, đo thêm số dòng code adapter, tần suất lỗi do thiếu header, độ bao phủ test và thời gian sửa một tích hợp mới.

### 15.1. Một số bất thường có thể gặp khi bật RestClient

- HTTP latency tăng nhưng CPU không tăng: có thể pool chờ lease, connect timeout hoặc proxy khác.
- HTTP status 404 tăng: có thể encoding path/query khác; kiểm tra raw request trước khi thay logic lỗi.
- 401 tăng: Bearer token interceptor hoặc propagation context không được chuyển đúng.
- 429 tăng: có thể retry nhiều tầng, không phải do fluent API.
- 200 có body nhưng DTO lỗi: message converter/Jackson settings khác.
- 204 gây null pointer: caller đã giả định mọi 2xx có body.
- 202 được coi đã hoàn tất: adapter làm mất trạng thái operation.
- Heap tăng đột biến: code streaming chuyển thành `body(byte[].class)`.

**Giữ nguyên transport rồi đổi API** giúp cô lập ảnh hưởng một phần: nếu kết quả thay đổi, dễ tập trung vào API invocation/status/URI/converter hơn. Ngược lại, nếu muốn thay transport, nên làm thành một thay đổi được đo lường riêng.

## 16. Bài tập tình huống và lời giải định hướng

### Tình huống A — Spring Boot 2.7 và yêu cầu “chuyển ngay”

Một service Spring Boot 2.7 chạy Java 11. Có 40 `RestTemplate` call sites và mọi tích hợp đang ổn định. Nhóm muốn thêm RestClient mà không nâng Java/framework.

**Câu hỏi:** Vì sao không thể chỉ thêm import? Kế hoạch hợp lý là gì?

**Gợi ý:** RestClient chỉ có từ Spring Framework 6.1. Dự án Boot 2.x thường dùng Spring Framework 5.x; muốn chuyển cần kế hoạch nâng nền tảng (bao gồm Java 17+, Jakarta và các dependency liên quan). Trước đó có thể **đóng gói RestTemplate trong adapter**, bổ sung timeout/pool/test; không nên hack nâng riêng một số module Spring để ép API mới.

### Tình huống B — Chuyển xong, GET không tìm thấy không còn là Optional.empty

Adapter RestTemplate cũ có `ResponseErrorHandler` tùy chỉnh biến HTTP 404 thành kết quả bình thường. Adapter RestClient mới dùng `retrieve().body(...)` và hiện ném exception.

**Câu hỏi:** Cần sửa code hay thay contract?

**Gợi ý:** Giữ cùng **domain contract** nếu chưa có lý do đổi. Cấu hình status handler hoặc bắt đúng exception 404 trong adapter mới, test lại 404/401/409/503. Không lan truyền khác biệt của thư viện HTTP lên service nghiệp vụ.

### Tình huống C — RestClient “chậm hơn” vì mất pool

RestTemplate dùng Apache HttpClient 5 với pool 100 connections. Trong PR migrate, RestClient được tạo bằng `RestClient.create()` không dùng request factory cũ. Dưới tải, latency p99 tăng.

**Câu hỏi:** Có đủ căn cứ kết luận RestClient kém hiệu năng không?

**Gợi ý:** Chưa. So sánh request factory thực tế, connection reuse, per-route pool limit, proxy/TLS, timeout và số connect mới. Giữ cùng transport trong benchmark trước khi so sánh hai API.

### Tình huống D — URL ký HMAC thất bại sau đổi builder

RestTemplate cũ gửi `q=c%2B%2B%20%26%20java`; RestClient mới gửi query với quy tắc khác khiến đối tác từ chối chữ ký.

**Câu hỏi:** Nên kiểm tra gì?

**Gợi ý:** Raw URI path/query, thứ tự tham số, percent-encoding UTF-8, `+` và `%20`, double encoding, canonicalization của HMAC. Tránh so sánh bằng cách decode hai URL rồi kết luận chúng tương đương khi signature tính trên bytes của request URI.

### Tình huống E — POST tạo báo cáo trả 202

Service cũ lưu `operationId` từ 202 rồi poll; code RestClient mới chỉ trả DTO body và ghi nhận “completed” ngay sau `retrieve()`.

**Câu hỏi:** Cần sửa gì?

**Gợi ý:** Giữ status và headers bằng `toEntity(...)` hoặc wrapper phù hợp; map 202 thành `Accepted(operationId)` và theo dõi workflow. Không retry POST chỉ vì chưa thấy báo cáo.

### Tình huống F — Migration có cần thay bằng WebClient?

Service Spring MVC blocking thực hiện 20 lời gọi đồng bộ/s, thời gian chờ chủ yếu nằm ở API đối tác. Nhóm đề nghị chuyển ngay sang WebClient vì “non-blocking chắc chắn nhanh hơn”.

**Gợi ý:** WebClient có thể hữu ích cho hệ thống cần mô hình reactive/bất đồng bộ, nhưng thay đổi programming model, cancellation/context propagation, error mapping và test. Nếu service hiện tại đủ tải và không có mục tiêu reactive, RestClient là lựa chọn fluent sync ít xáo trộn hơn; vẫn cần timeout, pool, rate limiting và đo lường.

## 17. Checklist quyết định và triển khai migration

### Trước khi quyết định

- [ ] Ghi nhận JDK, Spring Framework/Boot, BOM và runtime **thực tế**.
- [ ] Xác minh Framework có RestClient (6.1+) và kế hoạch tương thích nếu phải nâng Spring.
- [ ] Liệt kê call sites, custom `ResponseErrorHandler`, interceptors, converters, URI builder, transport và proxy/TLS.
- [ ] Có mục tiêu đo được: giảm code lặp, thống nhất API, sửa lỗi quan sát, giảm rủi ro hay cải thiện vận hành.
- [ ] Đã xét phương án **giữ RestTemplate và tối ưu config**; không mặc định migration luôn tốt hơn.

### Khi thực hiện

- [ ] Tạo interface adapter để caller không phụ thuộc RestTemplate/RestClient.
- [ ] Giữ status/header/body semantics, kể cả `201`/`202`/`204` và lỗi `4xx/5xx`.
- [ ] Giữ message converters, JSON settings, URI encoding, Content-Type/Accept và generic types.
- [ ] Bảo toàn Bearer token theo request, correlation/trace, User-Agent, tenant boundary và redaction.
- [ ] Dùng request factory/connection pool/timeout rõ ràng; không thay transport vô tình.
- [ ] Không tự thêm retry POST/PUT/DELETE khi chưa có idempotency và contract.
- [ ] Với `exchange(...)`, **tự kiểm tra status** và đóng/tiêu thụ body đúng phạm vi.
- [ ] Có test HTTP thật cho raw URI, headers, status, lỗi mạng, retry, proxy, streaming và response lớn.
- [ ] Migrate theo adapter/use case, có rollback và không shadow thao tác có side effect.

### Sau khi triển khai

- [ ] Theo dõi HTTP p95/p99, status/error mapping, pool pending/leased, timeout, retry attempts và resource usage.
- [ ] Kiểm tra tỉ lệ nghiệp vụ **thành công cuối**, không chỉ tỷ lệ request nhận 2xx.
- [ ] Kiểm tra không lộ token, cookie, PII trong log/trace và không gửi credential sang redirect host sai.
- [ ] Xóa adapter cũ **chỉ khi** không còn nơi gọi và đã vượt qua giai đoạn quan sát vận hành.
- [ ] Chốt ownership của client/connection manager trong lifecycle bean, đảm bảo shutdown đúng.

**Kết luận:** Chuyển từ `RestTemplate` sang `RestClient` là một **quyết định về phiên bản nền tảng và thiết kế adapter**, không chỉ là đổi cú pháp Java. Với Spring Framework 6.1+ và những tích hợp đồng bộ mới, RestClient thường đem lại fluent API rõ ràng; với hệ thống cũ còn ổn định, việc giữ RestTemplate và sửa hạ tầng HTTP đôi khi đem lại giá trị lớn hơn. Quyết định đúng là quyết định **giữ nguyên hoặc cải thiện hợp đồng HTTP thực tế** — URI, auth, lỗi, timeout, pool, retry, quan sát và kết quả nghiệp vụ — được chứng minh bằng kiểm thử và số liệu sau triển khai.
