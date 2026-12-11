# So sánh RestTemplate, RestClient, WebClient và client khai báo

## 1. Bài toán lựa chọn HTTP client

Trong ứng dụng tích hợp dịch vụ, HTTP client không chỉ có nhiệm vụ gửi một yêu cầu GET rồi nhận JSON. Quyết định chọn thư viện ảnh hưởng đến cách sử dụng luồng, xử lý lỗi, timeout, retry, quản lý kết nối, kiểm thử và khả năng bảo trì mã nguồn.

Bài học này nằm trong chương **Lựa chọn thư viện** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi được đặt trong quy trình thiết kế HTTP client tin cậy: tạo URI và header, chọn phương thức, đọc phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và xử lý các tình huống mạng bất thường. Các ví dụ dùng Java 17 trở lên và API Spring Framework 6.1 trở lên; cấu hình phụ thuộc cụ thể cần tương thích với phiên bản Spring Boot/Spring Framework của dự án.

Sau bài học, bạn có thể:

- Phân biệt **đồng bộ/blocking**, **bất đồng bộ/non-blocking** và **khai báo/declarative**; tránh nhầm chúng thành cùng một trục lựa chọn.
- Nêu điểm mạnh, giới hạn và trường hợp sử dụng thích hợp của `RestTemplate`, `RestClient`, `WebClient` và HTTP interface khai báo.
- Chọn client theo kiểu ứng dụng, mức đồng thời, nhu cầu streaming, quy ước nhóm phát triển và chính sách vận hành.
- Thiết kế timeout, retry, kết nối, bảo mật, quan sát và kiểm thử theo hành vi thực tế của client.

## 2. Phân loại đúng trước khi so sánh

Có **hai trục độc lập** cần phân biệt:

1. **Mô hình thực thi I/O**: blocking (luồng gọi chờ kết quả) hoặc non-blocking (luồng không bị giữ trong lúc chờ socket; kết quả thường biểu diễn bằng kiểu bất đồng bộ).
2. **Hình thức viết API**: gọi từng thao tác bằng API mệnh lệnh (imperative/fluent) hoặc khai báo các endpoint trong một Java interface.

Vì vậy, “client khai báo” **không đồng nghĩa** với “client non-blocking”. Một HTTP interface có thể dùng `RestClient` ở dưới để gọi blocking, hoặc dùng `WebClient` để trả kết quả reactive. Tương tự, `WebClient` có thể được dùng trong ứng dụng Spring MVC, nhưng việc gọi `.block()` sẽ khiến luồng gọi chờ kết quả.

```mermaid
flowchart TD
    A["Cần gọi HTTP từ ứng dụng Java"] --> B{"Có yêu cầu xử lý reactive / streaming?"}
    B -->|Có| C["WebClient"]
    B -->|Không| D{"Muốn hợp đồng API dạng interface?"}
    D -->|Có| E["HTTP interface + RestClient adapter"]
    D -->|Không| F{"Đang duy trì mã RestTemplate?"}
    F -->|Có| G["Giữ RestTemplate khi phù hợp; cân nhắc chuyển dần"]
    F -->|Không| H["RestClient"]
    C --> I{"Muốn API khai báo?"}
    I -->|Có| J["HTTP interface + WebClient adapter"]
    I -->|Không| K["Dùng trực tiếp WebClient"]
```

Sơ đồ là **định hướng ban đầu**. Quyết định cuối cùng vẫn cần xét thư viện đã dùng trong hệ thống, thời gian timeout, tải đồng thời, vận hành và khả năng kiểm thử.

## 3. Bảng so sánh tổng quan

| Tiêu chí | `RestTemplate` | `RestClient` | `WebClient` | Client khai báo |
|---|---|---|---|---|
| Hình thức | API mệnh lệnh với `getForObject`, `exchange`... | API fluent với `get()`, `post()`, `retrieve()`... | API fluent và kiểu reactive như `Mono`, `Flux` | Interface Java có annotation mô tả endpoint |
| Kiểu thực thi thường gặp | Đồng bộ, blocking | Đồng bộ, blocking | Non-blocking nếu dùng với connector và chuỗi reactive phù hợp | Phụ thuộc client/adaptor bên dưới |
| Vai trò trong Spring | API HTTP đồng bộ lâu đời | API HTTP đồng bộ hiện đại, có từ Spring Framework 6.1 | API reactive thuộc Spring WebFlux, có từ Spring Framework 5 | HTTP Service Interface có từ Spring Framework 6; Spring Cloud OpenFeign là lựa chọn khác |
| Đọc kết quả | Trả thẳng đối tượng hoặc `ResponseEntity<T>` | Trả đối tượng, `ResponseEntity<T>` hoặc xử lý bằng `exchange` | Trả `Mono<T>`, `Flux<T>`, hoặc xử lý theo luồng sự kiện | Chữ ký phương thức: `T`, `ResponseEntity<T>`, `Mono<T>`... tùy adapter |
| Phù hợp nhất | Hệ thống cũ đã ổn định | Ứng dụng Spring MVC/blocking mới | Ứng dụng WebFlux, nhu cầu I/O concurrent cao, streaming | Nhiều endpoint cần hợp đồng rõ, mã gọi ngắn gọn |
| Hạn chế chính | API dài dòng; không phải lựa chọn ưu tiên cho thiết kế đồng bộ mới | Blocking; không tự tạo tính reactive | Khó hơn nếu nhóm chưa quen Reactor; dễ dùng sai `block()` | Ẩn chi tiết HTTP sau interface; vẫn phải cấu hình transport, lỗi và timeout |
| Quản lý kết nối | Qua `ClientHttpRequestFactory` | Qua `ClientHttpRequestFactory` | Qua `ClientHttpConnector`, thường là Reactor Netty | Kế thừa từ client bên dưới |
| Kiểm thử thường dùng | `MockRestServiceServer`, HTTP stub server | `MockRestServiceServer`, HTTP stub server | Mock HTTP server/WireMock, kiểm thử reactive | Kiểm thử contract qua adapter và HTTP stub server |

**Lưu ý về thuật ngữ:** `RestTemplate`, `RestClient`, `WebClient` là công cụ thực thi HTTP. HTTP Service Interface (`@HttpExchange`, `@GetExchange`...) là **lớp mô tả API**; Spring Cloud OpenFeign cũng theo hướng khai báo nhưng là hệ sinh thái và cơ chế tích hợp riêng. Không nên cộng chúng thành bốn cơ chế vận chuyển độc lập.

### Blocking và non-blocking khác nhau ở đâu?

Giả sử 100 yêu cầu đến một dịch vụ bên ngoài mất 300 ms để phản hồi:

- Với blocking client, **mỗi lời gọi đang chờ** chiếm một luồng gọi trong khoảng chờ đó; số lượng luồng và giới hạn pool trở nên quan trọng.
- Với `WebClient` dùng đúng mô hình non-blocking, một số ít luồng event loop có thể quản lý nhiều kết nối I/O đang chờ. Công việc xử lý CPU hoặc thư viện blocking vẫn phải được bố trí thích hợp.
- **Non-blocking không bảo đảm độ trễ một request thấp hơn**. Lợi thế chủ yếu xuất hiện khi số lượng thao tác I/O đồng thời lớn và kiến trúc đầu-cuối phù hợp. Chi phí CPU, giới hạn downstream, số kết nối và cấu hình pool vẫn quyết định thông lượng.

## 4. RestTemplate: phù hợp để duy trì mã đồng bộ hiện hữu

`RestTemplate` có các phương thức tiện ích như `getForObject`, `postForEntity`, `exchange` và `execute`. Mã dễ hiểu với lập trình viên Java quen kiểu tuần tự. Cần thiết lập request factory và quản lý kết nối phù hợp khi sử dụng trong hệ thống thực tế.

Ví dụ đọc thông tin sách:

```java
record BookDto(String id, String title) {}

RestTemplate template = new RestTemplate();

BookDto book = template.getForObject(
    "https://catalog.example/api/books/{id}",
    BookDto.class,
    "b-42"
);
```

`getForObject` tiện cho tình huống ngắn, nhưng khi cần kiểm tra status, header hoặc kiểu phản hồi phức tạp, có thể dùng `exchange`:

```java
ResponseEntity<BookDto> result = template.exchange(
    "https://catalog.example/api/books/{id}",
    HttpMethod.GET,
    HttpEntity.EMPTY,
    BookDto.class,
    "b-42"
);

HttpStatusCode status = result.getStatusCode();
String requestId = result.getHeaders().getFirst("X-Request-Id");
```

Với cấu hình xử lý lỗi mặc định, các phản hồi 4xx/5xx thường gây exception (ví dụ `HttpClientErrorException` hoặc `HttpServerErrorException`), thay vì chỉ trả `ResponseEntity` để code phía sau tự kiểm tra. Lỗi không có phản hồi HTTP, như timeout kết nối, thuộc nhóm khác (ví dụ `ResourceAccessException`).

**Khi nên giữ RestTemplate:** dự án đang có nhiều adapter, interceptor, test và quy tắc vận hành ổn định; chi phí chuyển đổi chưa đem lại lợi ích tương xứng. **Khi viết code đồng bộ mới:** `RestClient` thường dễ đọc và mở rộng hơn nhờ fluent API. Không cần đổi toàn bộ `RestTemplate` chỉ vì xuất hiện API mới.

## 5. RestClient: lựa chọn đồng bộ hiện đại

`RestClient` đưa cách viết fluent vào HTTP client đồng bộ của Spring. Nó dùng hạ tầng chuyển đổi message, interceptor và request factory quen thuộc với Spring MVC. Phù hợp với các controller/service imperative, tác vụ batch nhỏ hoặc gọi dịch vụ mà mỗi bước phụ thuộc kết quả trước đó.

```java
RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();

BookDto book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);
```

Trong ứng dụng Spring Boot có cấu hình autoconfiguration tương ứng, có thể **inject `RestClient.Builder`** để tận dụng các tùy biến chung của ứng dụng, rồi tạo một bean client theo dịch vụ. Tránh tạo `RestClient` mới trong từng request.

### Chọn retrieve hay exchange

- `retrieve()` phù hợp luồng phổ biến: lấy status/body và dùng cơ chế status handler. Mặc định, 4xx/5xx thường được chuyển thành `RestClientResponseException`.
- `exchange(...)` cho quyền truy cập request/response ở mức thấp hơn. **Các status handler của `retrieve()` không được áp dụng tự động cho `exchange()`**; code trong callback phải tự quyết định cách xử lý lỗi.

Ví dụ ánh xạ HTTP 404 thành lỗi miền:

```java
BookDto book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new CatalogBookNotFoundException("b-42");
        }
    )
    .body(BookDto.class);
```

`CatalogBookNotFoundException` ở đây là exception miền do ứng dụng tự định nghĩa. Không nên trả `null` cho mọi trường hợp lỗi, bởi nó làm mất khả năng phân biệt “không tìm thấy dữ liệu” với “dịch vụ phụ thuộc đang hỏng”.

**Giới hạn:** `RestClient` vẫn blocking dù API trông giống `WebClient`. Đổi cú pháp từ `RestTemplate` sang `RestClient` không tự làm hệ thống non-blocking.

## 6. WebClient: reactive, non-blocking và streaming

`WebClient` thuộc Spring WebFlux, biểu diễn kết quả bằng Reactor `Mono<T>` (0 hoặc 1 kết quả) và `Flux<T>` (nhiều kết quả). Khi được dùng theo chuỗi reactive, nó phù hợp với lượng I/O đồng thời lớn, fan-out nhiều dịch vụ và dữ liệu truyền liên tục như Server-Sent Events (SSE).

```java
WebClient catalogWebClient = WebClient.builder()
    .baseUrl("https://catalog.example")
    .build();

Mono<BookDto> bookMono = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class)
    .timeout(Duration.ofSeconds(3));
```

`bookMono` mô tả công việc bất đồng bộ; request thực tế diễn ra khi có subscriber. `timeout(Duration.ofSeconds(3))` là giới hạn thời gian ở **tầng Reactor cho chuỗi này**, không thay thế đầy đủ timeout mở kết nối hay thời gian chờ pool của HTTP connector.

Ví dụ gọi hai dịch vụ độc lập và kết hợp kết quả:

```java
Mono<BookDto> book = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class);

Mono<InventoryDto> inventory = inventoryWebClient.get()
    .uri("/api/inventory/{id}", "b-42")
    .retrieve()
    .bodyToMono(InventoryDto.class);

Mono<Tuple2<BookDto, InventoryDto>> combined = Mono.zip(book, inventory);
```

`InventoryDto` và `inventoryWebClient` là các kiểu/bean ví dụ. Hai HTTP request độc lập có thể cùng chờ I/O; khi một nhánh lỗi, `Mono.zip` mặc định phát tín hiệu lỗi và các nhánh còn lại có thể bị hủy. Việc tổng hợp lỗi từng phần cần được thiết kế riêng.

Ví dụ đọc luồng SSE khi máy chủ phát từng event:

```java
Flux<ServerSentEvent<String>> events = catalogWebClient.get()
    .uri("/api/books/events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<ServerSentEvent<String>>() {});
```

**Không gọi `.block()` bên trong event-loop handler hoặc pipeline reactive.** Nó có thể làm nghẽn luồng và trong một số ngữ cảnh Reactor sẽ báo lỗi. Nếu phần lớn code là Spring MVC đồng bộ và phải gọi `.block()` ở mọi nơi, hãy đánh giá `RestClient` trước; `WebClient` vẫn có thể hữu ích khi thật sự cần khả năng bất đồng bộ hoặc streaming.

Ngoài I/O mạng, thao tác **blocking khác** (JDBC, đọc file đồng bộ, SDK bên thứ ba) vẫn có thể phá lợi ích non-blocking nếu chạy trực tiếp trên event loop.

## 7. Client khai báo: hợp đồng rõ ràng, adapter quyết định thực thi

Với **Spring HTTP Service Interface**, ta mô tả endpoint bằng annotation tại một interface. Proxy thực thi yêu cầu thông qua một HTTP client adapter. Khai báo giảm lặp URI/method/header và giúp code nghiệp vụ tập trung vào mục đích của lời gọi.

```java
@HttpExchange(url = "/api/books", accept = "application/json")
public interface CatalogApi {
    @GetExchange("/{id}")
    BookDto findById(@PathVariable("id") String id);

    @PostExchange
    BookDto create(@RequestBody CreateBookRequest request);
}
```

Các kiểu `BookDto` và `CreateBookRequest` là DTO của ứng dụng. Ví dụ dựng proxy **blocking** bằng `RestClient`:

```java
RestClient restClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);
HttpServiceProxyFactory factory =
    HttpServiceProxyFactory.builderFor(adapter).build();

CatalogApi catalogApi = factory.createClient(CatalogApi.class);
BookDto book = catalogApi.findById("b-42");
```

Trong ứng dụng Spring, cấu hình proxy một lần thành bean và inject `CatalogApi` vào service. Ví dụ dùng WebClient làm transport:

```java
@HttpExchange("/api/books")
interface ReactiveCatalogApi {
    @GetExchange("/{id}")
    Mono<BookDto> findById(@PathVariable("id") String id);
}

WebClient webClient = WebClient.builder()
    .baseUrl("https://catalog.example")
    .build();

WebClientAdapter adapter = WebClientAdapter.create(webClient);
ReactiveCatalogApi api = HttpServiceProxyFactory
    .builderFor(adapter)
    .build()
    .createClient(ReactiveCatalogApi.class);
```

Kiểu trả về phải **phù hợp adapter và mô hình xử lý**. Interface trả `BookDto` qua `RestClientAdapter` vẫn blocking; interface trả `Mono<BookDto>` qua `WebClientAdapter` mới thể hiện chuỗi reactive. Không nên dùng chung interface nếu làm người đọc hiểu nhầm cam kết thực thi.

### HTTP interface và Spring Cloud OpenFeign

Đây là **hai cách tiếp cận khai báo** có sự khác nhau:

- **Spring HTTP Service Interface:** API thuộc Spring Framework, dùng các annotation `@HttpExchange`, `@GetExchange`, `@PostExchange`, `@RequestHeader`... và tích hợp với HTTP client adapter mà ứng dụng lựa chọn.
- **Spring Cloud OpenFeign:** thường định nghĩa interface bằng `@FeignClient` và mapping annotation, đồng thời tận dụng cấu hình và tích hợp của hệ sinh thái Spring Cloud. Tính năng phụ thuộc phiên bản Spring Cloud/Feign và starter đã chọn.

Không thể mặc định HTTP interface hoặc Feign “tự có” retry an toàn, circuit breaker, token refresh hoặc chính sách timeout đúng chuẩn. Mỗi chức năng phải được xác định, bật và kiểm chứng ở **lớp client/transport/tích hợp** tương ứng. Trước khi chọn Feign, hãy đối chiếu ma trận tương thích với phiên bản Spring Boot/Spring Cloud đang vận hành.

**Khi client khai báo phù hợp:** hệ thống gọi nhiều endpoint thuộc một dịch vụ, muốn hợp đồng chung, dễ thay thế stub trong unit test và có cấu hình client tập trung. **Khi không cần:** chỉ có một lời gọi đơn giản hoặc logic HTTP rất động khiến interface có quá nhiều annotation/phương thức khó đọc.

## 8. Các yếu tố vận hành phải chọn cùng thư viện

### 8.1 URI, header và xác thực

Ưu tiên URI template hoặc URI builder thay vì nối chuỗi URL với dữ liệu người dùng:

```java
BookDto book = catalogClient.get()
    .uri(uriBuilder -> uriBuilder
        .path("/api/books/{id}")
        .queryParam("lang", "vi")
        .build("b-42"))
    .header("X-Correlation-Id", correlationId)
    .retrieve()
    .body(BookDto.class);
```

URI template và builder giúp encode tham số đúng ngữ cảnh, tránh nhầm ký tự như khoảng trắng, `?`, `&` hoặc `/#` thành cấu trúc URI. Với base URL do cấu hình cung cấp, nên giới hạn host/scheme được phép, đặc biệt nếu URL có thể bị dữ liệu bên ngoài chi phối, để tránh SSRF.

Cấu hình xác thực thường nằm ở một thành phần dùng chung:

- `RestTemplate`: `ClientHttpRequestInterceptor`; `RestClient`: request interceptor/default header; `WebClient`: `ExchangeFilterFunction` hoặc tích hợp Spring Security OAuth2 phù hợp.
- Token phải được cấp, làm mới và giới hạn quyền theo cơ chế của ứng dụng. Không nhúng secret hay access token cố định trong ví dụ, log hoặc mã nguồn.
- Khi log request/response, cần che `Authorization`, cookie, khóa API và dữ liệu cá nhân; bảo đảm TLS và cấu hình trust store đúng môi trường.

**Chú ý:** Header HTTP không thay thế được chính sách xác thực/ủy quyền, và có gửi `X-Correlation-Id` cũng không đồng nghĩa tracing phân tán đã được thiết lập đầy đủ.

### 8.2 Timeout: cần nói rõ chờ ở giai đoạn nào

| Loại giới hạn | Mục đích | Sai lầm thường gặp |
|---|---|---|
| Connect timeout | Giới hạn thời gian thiết lập kết nối TCP | Cho rằng nó giới hạn toàn bộ request |
| Pool acquire timeout | Giới hạn thời gian đợi có kết nối rảnh trong pool | Tăng vô hạn pool khi xuất hiện hàng đợi |
| Response/read timeout | Giới hạn thời gian chờ dữ liệu/phản hồi theo semantics connector | Nhầm với tổng deadline từ đầu đến cuối |
| Deadline tổng / reactive timeout | Giới hạn ngân sách thời gian của toàn lời gọi, hoặc toàn chuỗi xử lý | Cấu hình chỉ ở một lớp rồi nghĩ các lớp khác tự đồng bộ |

Ví dụ chính sách yêu cầu: connect tối đa 500 ms, đợi pool tối đa 200 ms, đọc phản hồi tối đa 2 s và ngân sách nghiệp vụ tối đa 3 s. **Những con số chỉ minh họa**, phải đo p95/p99 và SLO thật của downstream trước khi chọn.

`RestClient` và `RestTemplate` nhận timeout từ `ClientHttpRequestFactory` hoặc cấu hình builder/auto-configuration phù hợp. `WebClient` nhận timeout mạng từ connector (ví dụ Reactor Netty `HttpClient`), trong khi toán tử Reactor `timeout` áp dụng lên publisher. Tên option và chính xác thời điểm hết hạn khác nhau giữa transport; hãy test bằng server giả lập có độ trễ kiểm soát.

### 8.3 Retry chỉ an toàn khi có điều kiện

Một retry thường chỉ đáng cân nhắc cho **lỗi có thể phục hồi tạm thời**, chẳng hạn lỗi kết nối, gateway 502/503/504 hoặc 429 khi server thực sự cho phép thử lại. Ngược lại, 400/401/403 hoặc lỗi xác thực dữ liệu hầu như không nên retry tự động.

Thiết kế retry cần làm rõ:

1. **Idempotency:** GET thường có tính idempotent về ngữ nghĩa; POST tạo tài nguyên không mặc nhiên an toàn để gọi lại. Với nghiệp vụ tạo giao dịch, dùng `Idempotency-Key` hoặc cơ chế deduplication ở server khi có hợp đồng hỗ trợ.
2. **Giới hạn lần thử:** “2 retry” nghĩa là tối đa **3 lần gửi**; đừng nhầm thành 2 lần tổng.
3. **Backoff, jitter và Retry-After:** lùi dần để tránh dồn tải; với 429/503 có hướng dẫn `Retry-After`, áp dụng chính sách phù hợp.
4. **Ngân sách tổng:** timeout của từng lần gửi cộng delay retry không được vượt deadline nghiệp vụ.
5. **Đặc điểm request body:** body dạng stream hoặc publisher tiêu thụ một lần có thể không gửi lại được; cần kiểm tra khả năng replay.

Ví dụ **chỉ minh họa retry ở tầng Reactor**; `isTransientFailure` phải được cài đặt cẩn thận để chọn đúng lỗi, không nên retry toàn bộ exception:

```java
Mono<BookDto> result = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(1))
            .jitter(0.5)
            .filter(this::isTransientFailure)
    );
```

Đoạn trên có thể thử gửi tối đa 3 lần; `retryWhen` **không tự phân loại HTTP status theo chính sách nghiệp vụ**. Nếu có deadline tổng, cần đặt và kiểm thử vị trí `timeout` trong chuỗi đúng với ngân sách mong muốn. Retry ở client, API gateway và service mesh nếu cùng hoạt động có thể nhân số lần gửi ngoài dự kiến.

### 8.4 Connection pooling và giới hạn concurrency

Mỗi lời gọi mạng thường có chi phí DNS, TCP, TLS và tài nguyên socket. Client dùng lại nên được **quản lý theo vòng đời ứng dụng** thay vì tạo mới trong từng request. Cấu hình pool và keep-alive phụ thuộc HTTP transport:

- Với `RestTemplate`/`RestClient`, `ClientHttpRequestFactory` lựa chọn cơ chế gửi request; nếu cần pool có thể dùng transport thích hợp (ví dụ Apache HttpComponents) và cấu hình giới hạn tổng/per-host.
- Với `WebClient` dùng Reactor Netty, `ConnectionProvider` quản lý số kết nối, hàng đợi chờ và thời gian acquisition; connector còn có các timeout mạng khác.
- Pool quá nhỏ tạo hàng đợi và làm deadline trôi qua; pool quá lớn có thể gây quá tải downstream. Giới hạn đồng thời, rate limiting và bulkhead phải cùng mục tiêu với pool.

Không nên đo hiệu năng bằng một request đơn lẻ rồi kết luận client nào “nhanh hơn”. Hãy đo throughput, latency p95/p99, socket đang mở, số request chờ pool, lỗi timeout và CPU khi chạy tải tương đương.

### 8.5 Xử lý phản hồi và ánh xạ lỗi nhất quán

Một adapter HTTP tốt nên trả lỗi có **ý nghĩa miền** thay vì để các tầng nghiệp vụ biết mọi lớp exception của Spring. Phân nhóm tối thiểu:

| Sự kiện | Trường hợp điển hình | Hành động gợi ý |
|---|---|---|
| 2xx | JSON hợp lệ; 204 không có body | Decode đúng kiểu; xử lý body rỗng có chủ đích |
| 3xx | Redirect từ upstream | Xác định có cho phép follow redirect và giới hạn host hay không |
| 400/422 | Request không hợp lệ | Sửa đầu vào/hợp đồng; không retry mù |
| 401/403 | Thiếu xác thực/không đủ quyền | Kiểm tra token/quyền; tránh lặp vô hạn |
| 404 | Không tìm thấy tài nguyên | Ánh xạ sang “not found” nếu nghiệp vụ định nghĩa vậy |
| 409 | Xung đột trạng thái | Quyết định theo quy tắc nghiệp vụ |
| 429 | Upstream giới hạn tần suất | Backoff, xét `Retry-After` và ngân sách còn lại |
| 502/503/504 | Lỗi gateway/tạm thời | Có thể retry có giới hạn nếu an toàn |
| Timeout/DNS/TLS/reset | Không có HTTP response hoàn chỉnh | Phân biệt lỗi mạng với lỗi HTTP; cảnh giác trạng thái request đã được server xử lý |
| Decode/contract error | JSON sai schema, content type không phù hợp | Cảnh báo sự thay đổi hợp đồng; không mặc định retry |

Ở tầng client, **timeout khi nhận phản hồi không chứng minh server chưa xử lý request**. Đây là lý do lệnh ghi phải có idempotency hoặc cơ chế đối soát trước khi tự retry.

## 9. Chọn theo tình huống thực tế

| Tình huống | Lựa chọn khởi đầu | Vì sao |
|---|---|---|
| Ứng dụng Spring MVC gọi vài REST API bằng luồng đồng bộ | `RestClient` | API gọn, đơn giản, phù hợp kiểu xử lý hiện tại |
| Service đang dùng `RestTemplate` với nhiều interceptor/test ổn định | Tiếp tục `RestTemplate`; chuyển theo nhu cầu | Hạn chế thay đổi không cần thiết |
| Ứng dụng WebFlux với luồng `Mono`/`Flux` xuyên suốt | `WebClient` | Không giữ luồng chờ I/O, hỗ trợ streaming và kết hợp publisher |
| API SSE hoặc nhiều sự kiện trả dần | `WebClient` | Có thể tiêu thụ `Flux` theo từng phần |
| Nhiều endpoint cùng một upstream cần hợp đồng rõ | HTTP interface + `RestClient` hoặc `WebClient` | Interface cô lập mô tả API khỏi logic nghiệp vụ |
| Dự án đã chuẩn hóa Spring Cloud OpenFeign | Đánh giá OpenFeign theo nền tảng hiện có | Tận dụng cấu hình/khả năng tương thích đang được kiểm chứng |
| Ứng dụng Java thuần, không sử dụng Spring | Cân nhắc JDK `java.net.http.HttpClient` | Tránh thêm Spring chỉ để gọi HTTP; API JDK hỗ trợ đồng bộ và `sendAsync` |

Không nên xem bảng như một hệ thống thứ hạng tuyệt đối. Tải nghiệp vụ, độ trưởng thành của nhóm, khả năng truy vết sự cố và nhất quán với kiến trúc hiện có quan trọng hơn sở thích cú pháp.

### Ví dụ chọn client cho ba dịch vụ

**Dịch vụ A — quản trị đơn hàng (Spring MVC).** Khi người dùng xem một đơn hàng, backend cần đọc hồ sơ vận chuyển và kho, mỗi request trả JSON nhỏ; team đang xử lý đồng bộ. Dùng một `RestClient` bean cho mỗi upstream, đặt connect/read timeout, ánh xạ 404 và 503, và có policy retry GET hữu hạn. Nếu số endpoint lớn, có thể đặt HTTP interface trên `RestClient`.

**Dịch vụ B — tổng hợp hoạt động theo thời gian thực (Spring WebFlux).** Endpoint cần đọc nhiều nguồn và stream sự kiện về UI. Dùng `WebClient`, trả `Flux`/`Mono` xuyên suốt, giới hạn concurrency, bảo đảm không đưa DB/SDK blocking lên event loop và xác minh cơ chế backpressure.

**Dịch vụ C — hệ thống lâu năm đã dùng `RestTemplate`.** Có hàng chục integration test và interceptor chuẩn hóa logging, auth, retry. Nếu không có vấn đề hiệu năng hoặc bảo trì rõ ràng, giữ nguyên các call đã được kiểm chứng; khi phát triển endpoint mới có thể cân nhắc `RestClient`, chuẩn hóa chung metrics và lỗi.

## 10. Kiểm thử: thử hành vi mạng, không chỉ mock phương thức

Unit test chỉ mock `CatalogApi.findById()` chứng minh logic nghiệp vụ xử lý kết quả, **không chứng minh HTTP client thực sự gửi request đúng**. Cần các bài test adapter hoặc component test dùng HTTP stub server:

| Kịch bản | Điều cần xác minh |
|---|---|
| 200 + JSON hợp lệ | HTTP method, URI encode, header và deserialization đúng |
| 204 không body | Không lỗi giả khi phản hồi thực sự không có nội dung |
| 404/409/422 | Ánh xạ thành lỗi miền đã công bố |
| 401/403 | Token/header đúng, không rò secret, không retry vô hạn |
| 429 + `Retry-After` | Chỉ retry khi policy cho phép; không vượt deadline |
| 502/503 rồi 200 | Số lần gọi đúng, backoff phù hợp, metrics ghi nhận retry |
| TCP connection refused/DNS failure | Xử lý lỗi không có HTTP status |
| Server trì hoãn, treo hoặc trả dữ liệu chậm từng phần | Phân biệt connect/read/total timeout |
| Cắt kết nối khi đang gửi/nhận | Hành vi ngoại lệ và idempotency khi retry |
| JSON sai schema/content type | Báo lỗi chuyển đổi hợp đồng, không nuốt lỗi |
| Tải đồng thời lớn | Pool acquisition, latency tail, giới hạn downstream và cancellation |

**Công cụ gợi ý:**

- `MockRestServiceServer` có thể kiểm tra các request tạo qua `RestTemplate` hoặc `RestClient.Builder` (tùy API Spring đang dùng); phù hợp cho kiểm thử request/response ở tầng client.
- WireMock hoặc MockWebServer cho phép mô phỏng HTTP thật, delay và nhiều dạng lỗi mạng, đặc biệt hữu ích với `WebClient` và interface khai báo.
- `WebTestClient` chủ yếu dùng để test **HTTP server endpoint** (nhất là WebFlux), không nên mặc nhiên xem là công cụ thay thế HTTP stub server khi kiểm tra outbound `WebClient`.

Ví dụ ý tưởng kiểm thử với `RestClient.Builder`:

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

RestClient client = builder.build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"HTTP Client\"}",
        MediaType.APPLICATION_JSON
    ));

BookDto actual = client.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

assertEquals("b-42", actual.id());
server.verify();
```

Đoạn minh họa lược bỏ imports và thiết lập test framework. Để kiểm tra timeout socket hoặc kết nối bị reset, cần server mô phỏng mạng ở mức thích hợp; mock response trong bộ nhớ không thể đại diện đầy đủ cho lỗi mạng thật.

## 11. Các lỗi thiết kế thường gặp

1. **Chọn WebClient chỉ vì “hiện đại hơn”.** Nếu pipeline vẫn blocking, lợi ích non-blocking không xuất hiện; chi phí học và debug Reactor có thể tăng.
2. **Tạo HTTP client/connection pool mới theo mỗi request.** Mất khả năng tái sử dụng và khó kiểm soát tài nguyên.
3. **Không cấu hình timeout hoặc nhầm thời gian chờ.** Một lời gọi có thể giữ tài nguyên rất lâu, hoặc retry vượt SLO.
4. **Retry mọi exception, kể cả POST và 4xx.** Có thể nhân tác vụ ghi hoặc làm quá tải upstream.
5. **Giấu lỗi bằng `catch (Exception) { return null; }`.** Xóa thông tin trạng thái, nguyên nhân và khả năng theo dõi.
6. **Tin rằng interface khai báo tự giải quyết resilience.** Annotation mô tả hợp đồng; retry, pool, TLS, token và metrics vẫn cần chính sách riêng.
7. **Dùng URL, user ID hoặc request ID thô làm metric label.** Gây bùng nổ cardinality; ưu tiên tên route template và nhãn có tập giá trị hữu hạn.
8. **Đặt log toàn bộ body/header ở production.** Rủi ro lộ thông tin nhạy cảm và tốn chi phí lưu trữ.

## 12. Checklist ra quyết định

Trước khi chốt một thư viện HTTP client, trả lời lần lượt:

- Ứng dụng hiện tại chạy Spring MVC blocking, WebFlux reactive hay Java thuần?
- Có yêu cầu streaming/fan-out đồng thời, hay chỉ JSON request/response thông thường?
- Có cần nhiều interface endpoint để dùng chung hợp đồng và dễ mock?
- Các phiên bản Spring Framework, Spring Boot, Spring Cloud và connector có tương thích không?
- Deadline nghiệp vụ là bao nhiêu; connect, acquire pool và response timeout đã được đặt và thử chưa?
- Retry cho lỗi nào, tối đa bao nhiêu lần, request ghi có idempotency không?
- Connection pool, giới hạn đồng thời, TLS, auth và secret redaction do lớp nào quản lý?
- Logs, metrics, traces có đủ để phân biệt HTTP 5xx, lỗi timeout và lỗi DNS/TLS không?
- HTTP stub tests đã mô phỏng 4xx/5xx, độ trễ, kết nối bị cắt và phản hồi sai schema chưa?

**Quy tắc ghi nhớ:** `RestTemplate` chủ yếu phục vụ mã đồng bộ hiện hữu; `RestClient` là điểm xuất phát tốt cho **đồng bộ mới** trong Spring; `WebClient` hợp với **non-blocking/streaming**; client khai báo là cách **định nghĩa hợp đồng** và phải gắn với một transport phù hợp. Độ tin cậy phụ thuộc vào thiết kế timeout, retry, connection pooling, xác thực, quan sát và kiểm thử, không được bảo đảm chỉ bằng tên thư viện.

## 13. Câu hỏi tự kiểm tra

1. Một dịch vụ Spring MVC đang gọi 4 API JSON tuần tự, không dùng Reactor. Nêu hai lý do chọn `RestClient` và một trường hợp nên tiếp tục `RestTemplate`.
2. Vì sao interface `@HttpExchange` trả `BookDto` qua `RestClientAdapter` không phải client non-blocking? Cần thay đổi gì khi sử dụng `WebClientAdapter`?
3. Server trả 503 sau khi đã thực hiện thành công lệnh tạo đơn hàng. Những điều kiện nào phải được kiểm tra trước khi retry?
4. Với 300 request đồng thời và pool chỉ có 20 kết nối, hiện tượng gì có thể xảy ra dù connect timeout đã đặt ngắn?
5. Hãy thiết kế một bài test phân biệt HTTP 504, read timeout và mất kết nối; giải thích vì sao không thể gom cả ba vào cùng một thông báo “server lỗi”.

## 14. Thuật ngữ và tài liệu gốc để tra cứu

- **Spring Framework — REST Clients:** `RestClient`, `RestTemplate`, `WebClient` và HTTP Service Interfaces. Tài liệu: https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — HTTP Interface:** `@HttpExchange`, adapter và `HttpServiceProxyFactory`. Tài liệu: https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface
- **Spring Framework — WebClient:** cách dùng `retrieve`, `exchangeToMono`, bộ lọc và cấu hình connector. Tài liệu: https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Project Reactor:** `Mono`, `Flux`, `Retry`, `timeout`, scheduling và backpressure. Tài liệu: https://projectreactor.io/docs/core/release/reference/
- **Spring Cloud OpenFeign:** API declarative riêng, yêu cầu tương thích theo release train Spring Cloud. Tài liệu: https://docs.spring.io/spring-cloud-openfeign/reference/

Các URL trên là điểm bắt đầu tra cứu API theo phiên bản dự án. Ví dụ trong bài nhằm giải thích mô hình và cần bổ sung import, DTO, exception, xác thực và cấu hình transport trước khi đưa vào production.
