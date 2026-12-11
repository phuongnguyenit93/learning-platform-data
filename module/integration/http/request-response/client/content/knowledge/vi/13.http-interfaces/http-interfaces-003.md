# Kiểu trả về đồng bộ, ResponseEntity, Mono và Flux theo adapter

## 1. Bài toán: cùng một API nhưng không phải client nào cũng trả cùng kiểu

Trong chương **HTTP Interface** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, Spring cho phép mô tả lời gọi HTTP bằng **Java interface có annotation** thay vì viết lại chuỗi gọi `RestClient.get().uri(...).retrieve()` hoặc `WebClient.get().uri(...).retrieve()` trong từng adapter. Cơ chế này thường được gọi là *HTTP Service Client* hoặc *declarative HTTP interface*.

Một interface khai báo *lời gọi cần thực hiện*: method, path, biến URI, header, request body và **kiểu kết quả**. `HttpServiceProxyFactory` tạo đối tượng proxy triển khai interface; adapter quyết định cách thực hiện thật qua một HTTP client.

Chọn sai kiểu trả về có thể dẫn đến lỗi thiết kế:

- Dùng `Mono<Item>` trong interface gắn với `RestClientAdapter` dù adapter chỉ hỗ trợ contract đồng bộ.
- Dùng `Item` đồng bộ qua `WebClientAdapter` ở một luồng event loop, khiến luồng bị block.
- Dùng `Item` trong khi cần status `202`, header `Location` hoặc `Retry-After` để điều phối.
- Dùng `Flux<Item>` như thể server chắc chắn stream từng phần tử dù thực tế trả một JSON array rất lớn.
- Lấy `ResponseEntity<T>` rồi nghĩ tất cả status `4xx/5xx` sẽ được trả về bình thường, bỏ qua status handler mặc định.
- Bỏ `Mono<Void>` không subscribe, khiến lệnh xóa/cập nhật **chưa được gửi**.

Trong module này, cách chọn kiểu trả về phải gắn với mục tiêu thiết kế HTTP client tin cậy: đúng hợp đồng HTTP/nghiệp vụ, có timeout và retry rõ ràng, quản lý body/kết nối, bảo mật credential, quan sát được và kiểm thử khi mạng bất thường.

**Phạm vi:** ví dụ dùng **Spring Framework 6.1–6.2**, Java 17+ và Reactor (nếu chọn reactive); với Spring 7 hoặc các API mới hơn, kiểm tra javadoc của phiên bản dự án. `RestClient` và `RestClientAdapter` có từ Spring 6.1; `HttpServiceProxyFactory` và HTTP interfaces có từ Spring 6.0.

## 2. Thành phần và trách nhiệm trong kiến trúc HTTP Interface

Một HTTP interface không trực tiếp mở socket, không có connection pool riêng và không quyết định toàn bộ chính sách HTTP.

~~~mermaid
flowchart TD
    A["Java interface @HttpExchange / @GetExchange"] --> B["HttpServiceProxyFactory"]
    B --> C{"Adapter được cấu hình"}
    C --> D["RestClientAdapter"]
    C --> E["WebClientAdapter"]
    D --> F["RestClient đồng bộ"]
    E --> G["WebClient reactive"]
    F --> H["ClientHttpRequestFactory / JDK, Apache, ..."]
    G --> I["Reactive ClientHttpConnector / Reactor Netty, ..."]
    H --> J["DNS, TCP, TLS, proxy, pool, HTTP"]
    I --> J
    J --> K["Server trả status, headers và body"]
    K --> L["Adapter ánh xạ thành kiểu return của interface"]
~~~

Các thành phần:

| Thành phần | Vai trò chính | Điều không nên suy diễn |
| --- | --- | --- |
| `@HttpExchange`, `@GetExchange`, ... | Mô tả HTTP request bằng annotation | Không tự chọn client transport |
| `HttpServiceProxyFactory` | Tạo proxy implement interface | Không phải HTTP server hay connection pool |
| `RestClientAdapter` | Cầu nối tới client đồng bộ `RestClient` | Không hỗ trợ tự nhiên `Mono/Flux` theo contract reactive |
| `WebClientAdapter` | Cầu nối tới `WebClient` và Reactor | Không đồng nghĩa mọi lời gọi tự động non-blocking nếu return là kiểu đồng bộ |
| `ResponseEntity<T>` | Giữ status, headers và decoded body | Không mặc định vô hiệu hóa xử lý lỗi `4xx/5xx` |
| `Mono<T>` | Phát tối đa một kết quả hoặc hoàn tất rỗng | Khai báo Mono không khiến request được gửi ngay |
| `Flux<T>` | Phát nhiều phần tử khi decode stream | Không bảo đảm từng phần tử đến tức thì với mọi media type |

Hai contract adapter cơ bản:

- `HttpExchangeAdapter`: các phương thức thực hiện request và nhận giá trị **đồng bộ**.
- `ReactorHttpExchangeAdapter`: mở rộng contract trên bằng các biến thể `Mono` và `Flux`; `WebClientAdapter` triển khai contract này.

**Một phương thức interface là hợp đồng Java, không phải phép màu biến synchronous transport thành streaming reactive.** Việc hỗ trợ kiểu return phụ thuộc proxy/adapter và loại response body.

## 3. Bảng chọn kiểu trả về theo adapter

Dưới đây là bảng các kiểu chính được Spring Framework tài liệu hóa cho HTTP Service Clients.

| Kiểu return trên interface | `RestClientAdapter` | `WebClientAdapter` | Ý nghĩa |
| --- | --- | --- | --- |
| `void` | Có | Có; sẽ chờ đồng bộ khi gọi method kiểu này | Gửi request; không trả body |
| `HttpHeaders` | Có | Có; sẽ chờ đồng bộ | Nhận response headers, không trả body |
| `T`, ví dụ `Item` | Có | Có; sẽ chờ đồng bộ | Decode một body thành object |
| `ResponseEntity<Void>` | Có | Có; sẽ chờ đồng bộ | Nhận status và headers |
| `ResponseEntity<T>` | Có | Có; sẽ chờ đồng bộ | Nhận status, headers và body đã decode |
| `Mono<Void>` | Không phải kiểu reactive được adapter này hỗ trợ | Có | Hoàn tất khi request hoàn thành, không phát body |
| `Mono<HttpHeaders>` | Không | Có | Nhận response headers bất đồng bộ |
| `Mono<T>` | Không | Có | Phát tối đa một body đã decode |
| `Flux<T>` | Không | Có | Decode nhiều phần tử theo khả năng streaming |
| `Mono<ResponseEntity<Void>>` | Không | Có | Nhận status và headers bất đồng bộ |
| `Mono<ResponseEntity<T>>` | Không | Có | Nhận status, headers và body đã decode bất đồng bộ |
| `Mono<ResponseEntity<Flux<T>>>` | Không | Có | Nhận metadata trước, giữ body dưới dạng stream |

**Điểm then chốt:** các kiểu đồng bộ còn có thể được gọi qua `WebClientAdapter`, nhưng proxy phải chờ kết quả nên sẽ **block thread gọi**. Một service đang xử lý request trên event loop thường nên dùng kiểu reactive; ngược lại, một ứng dụng servlet đồng bộ có thể ưu tiên `RestClientAdapter` và return type đồng bộ để đơn giản hóa flow.

Bảng không bao hàm mọi kiểu tùy biến. Với reactive adapter, Spring có thể hỗ trợ thêm các kiểu bất đồng bộ được đăng ký qua `ReactiveAdapterRegistry`, nhưng không được mặc nhiên cho rằng bất kỳ class generic tùy ý nào cũng được hiểu là reactive.

### 3.1. Cây quyết định nhanh

~~~mermaid
flowchart TD
    A{"Caller có chạy trên reactive event loop?"}
    A -- "Có" --> B{"Server trả một hay nhiều phần tử?"}
    A -- "Không / đồng bộ" --> C{"Cần HTTP status/headers?"}
    B -- "Một / không có" --> D["Mono<T> hoặc Mono<Void>"]
    B -- "Nhiều / streaming" --> E{"Cần headers/status từ sớm?"}
    E -- "Không" --> F["Flux<T>"]
    E -- "Có" --> G["Mono<ResponseEntity<Flux<T>>>"]
    C -- "Không" --> H["T hoặc void"]
    C -- "Có" --> I["ResponseEntity<T/Void> hoặc HttpHeaders"]
    D --> J["WebClientAdapter"]
    F --> J
    G --> J
    H --> K["RestClientAdapter"]
    I --> K
~~~

Đây là hướng dẫn mặc định, không cấm `WebClientAdapter` dùng kiểu đồng bộ trong một ranh giới đồng bộ đã kiểm soát. Tuy nhiên nếu làm vậy, cần đặc biệt chú ý blocking timeout và khả năng nghẽn luồng.

## 4. Tạo interface đồng bộ và gắn với RestClientAdapter

### 4.1. Mô tả HTTP contract bằng annotation

Ví dụ hệ thống Catalog có endpoint:

- `GET /v1/items/{sku}`: nhận một sản phẩm.
- `GET /v1/items/{sku}` nhưng caller muốn cả status/headers.
- `POST /v1/items/reservations`: tạo phiếu giữ hàng, trả `201` hoặc `202` tùy hợp đồng.
- `DELETE /v1/items/reservations/{id}`: hủy một phiếu giữ hàng.

Interface Java:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.DeleteExchange;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

record Item(String sku, String name, int available) {}
record ReserveItem(String sku, int quantity) {}
record Reservation(String id, String state) {}

@HttpExchange(
        url = "/v1/items",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface CatalogSyncApi {

    @GetExchange("/{sku}")
    Item find(@PathVariable("sku") String sku);

    @GetExchange("/{sku}")
    ResponseEntity<Item> findWithMetadata(
            @PathVariable("sku") String sku);

    @GetExchange("/{sku}")
    HttpHeaders headers(
            @PathVariable("sku") String sku);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Reservation> reserve(
            @RequestBody ReserveItem command,
            @RequestHeader("Idempotency-Key") String key);

    @DeleteExchange("/reservations/{id}")
    ResponseEntity<Void> cancel(
            @PathVariable("id") String reservationId);
}
~~~

**Lưu ý Java:** để đặt tất cả declaration vào một file Java độc lập, có thể bỏ `public` khỏi interface hoặc đặt interface trong file `CatalogSyncApi.java`; các record trong ví dụ là kiểu dữ liệu cùng package. Tên class/interface có thể thay bằng tên theo ứng dụng.

Ưu điểm của việc dùng annotation:

- Route, HTTP method và media type được mô tả ở một nơi.
- `@PathVariable` bảo đảm mã SKU được xử lý như URI variable, thay vì nối chuỗi tự do.
- `@RequestBody` và `@RequestHeader` mô tả dữ liệu từng call.
- Các method return type thể hiện **call site cần mức thông tin nào**.

Không nhầm với `@RestController`: đây là interface phía **HTTP client**. Spring có thể dùng annotation tương tự cho server-side controller trong mô hình phù hợp, nhưng một HTTP interface client không tự đăng ký endpoint server.

### 4.2. Tạo proxy với RestClientAdapter

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);

CatalogSyncApi catalog = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(CatalogSyncApi.class);

Item item = catalog.find("SKU-17");

ResponseEntity<Item> withMeta =
        catalog.findWithMetadata("SKU-17");

int status = withMeta.getStatusCode().value();
String etag = withMeta.getHeaders().getETag();
Item decoded = withMeta.getBody();
~~~

Trong đoạn này:

1. `RestClient` xác định base URL, headers, request factory/connection và status handler.
2. `RestClientAdapter.create(restClient)` biến client thành adapter đồng bộ cho proxy.
3. `HttpServiceProxyFactory.builderFor(adapter)` tạo factory cho Spring 6.1+.
4. Proxy implement interface; khi gọi `catalog.find(...)`, method **thực hiện I/O đồng bộ** và chờ kết quả.
5. `ResponseEntity<Item>` giữ status, headers và decoded body để caller xem xét thêm.

**Không tạo proxy và RestClient mới sau mỗi request.** Cấu hình ở startup/DI, dùng lại client và connection pool. Tầng sở hữu HTTP transport có trách nhiệm shutdown đúng quy trình.

### 4.3. Vì sao không chỉ return Item?

Nếu adapter chỉ cần một item và HTTP status khác 2xx được ánh xạ lỗi, `Item` là đủ. Nhưng nếu endpoint sử dụng header như `ETag` hoặc `Location`, chỉ trả `Item` sẽ làm mất metadata mà tầng nghiệp vụ có thể cần.

Một method có thể trả:

~~~java
ResponseEntity<Item> response = catalog.findWithMetadata("SKU-17");

if (response.getStatusCode().is2xxSuccessful()) {
    String etag = response.getHeaders().getETag();
    Item value = response.getBody();
    // Xử lý theo hợp đồng và kiểm tra value có null không.
}
~~~

Không tự suy rằng `getBody()` chắc chắn khác null chỉ vì status 200. Server có thể trả body rỗng, JSON `null` hoặc body không đúng hợp đồng. Tầng adapter vẫn cần validation của DTO.

## 5. DTO, HttpHeaders, void và ResponseEntity trong môi trường đồng bộ

### 5.1. Return T: tập trung vào dữ liệu

~~~java
@GetExchange("/{sku}")
Item find(@PathVariable("sku") String sku);
~~~

Phù hợp khi:

- Endpoint dự kiến trả một representation có schema rõ.
- Caller không cần status và headers của response thành công.
- Các status lỗi đã có chính sách ánh xạ riêng ở RestClient.
- Kết quả nghiệp vụ nằm trong body và được validate trước khi xử lý tiếp.

Nếu muốn trả danh sách:

~~~java
@GetExchange("/search")
java.util.List<Item> search(
        @org.springframework.web.bind.annotation.RequestParam("q")
        String query);
~~~

Một kiểu parameterized như `List<Item>` cho phép Spring giữ generic type từ chữ ký method khi chọn converter. Tránh khai báo raw `List` hoặc `ResponseEntity` không có generic type, vì sẽ khó biết chính xác kiểu dữ liệu được decode.

**Không coi `T` là “không bao giờ null”.** Với body rỗng hoặc nullable, behavior phụ thuộc framework, converter và contract. Trường hợp vắng tài nguyên qua 404 mặc định vẫn là lỗi HTTP; muốn mô hình `Optional<Item>`, hãy quyết định rõ ở adapter/service thay vì mặc định suy từ kiểu return.

### 5.2. Return HttpHeaders: chỉ quan tâm metadata

~~~java
@GetExchange("/{sku}")
HttpHeaders headers(@PathVariable("sku") String sku);
~~~

Proxy thực hiện request và trả headers; response body không được cung cấp cho caller. Đây không phải là thao tác HTTP HEAD tự động: **method HTTP vẫn là GET** như annotation. Nếu API hỗ trợ HEAD, cần mô tả HEAD một cách tường minh:

~~~java
@HttpExchange(method = "HEAD", url = "/{sku}")
HttpHeaders head(@PathVariable("sku") String sku);
~~~

`HttpHeaders` không chứa status; nếu cần cả HTTP status, return `ResponseEntity<Void>`.

### 5.3. Return void: hoàn tất lời gọi không cần body

~~~java
@DeleteExchange("/reservations/{id}")
void cancelWithoutResult(
        @PathVariable("id") String reservationId);
~~~

Một method return `void` **vẫn gửi request và xử lý lỗi theo adapter**. Nó không có nghĩa client gửi “fire-and-forget” không biết server đã phản hồi. Sử dụng khi contract cho phép bỏ status/body thành công và chỉ quan tâm thành công/ngoại lệ ở mức API.

Với HTTP `202 Accepted`, `void` thường là lựa chọn không tốt nếu caller cần operation ID để theo dõi tác vụ.

### 5.4. Return ResponseEntity<Void>: giữ status mà không giữ body

~~~java
@DeleteExchange("/reservations/{id}")
ResponseEntity<Void> cancel(
        @PathVariable("id") String reservationId);
~~~

Phù hợp khi hợp đồng có thể trả `200/202/204` và caller cần phân biệt hoặc cần header như `Location`, `ETag` hoặc correlation ID. Ví dụ:

~~~java
ResponseEntity<Void> response = catalog.cancel("R-17");
int status = response.getStatusCode().value();

if (status == 202) {
    // Request đã được chấp nhận; cần theo dõi tác vụ nếu hợp đồng yêu cầu.
} else if (status == 204) {
    // Không có body; ý nghĩa hoàn tất do hợp đồng định nghĩa.
}
~~~

Với `ResponseEntity<T>` và `ResponseEntity<Void>`, status 4xx/5xx **không tự động được đưa vào ResponseEntity bình thường** nếu RestClient đang dùng status handler mặc định. Chúng thường gây exception trước khi method trả kết quả; xem phần xử lý lỗi.

## 6. Khác nhau giữa response HTTP và kết quả nghiệp vụ

Chọn đúng return type là bước cần nhưng chưa đủ.

| Tình huống | HTTP | Giá trị proxy có thể trả | Kết luận đúng |
| --- | --- | --- | --- |
| Lấy một item | 200 + JSON | `Item` hoặc `ResponseEntity<Item>` | Validate item theo contract |
| Tạo reservation đồng bộ | 201 + JSON | `ResponseEntity<Reservation>` | Có thể hoàn tất nếu business state xác nhận |
| Tạo tác vụ bất đồng bộ | 202 + operation ID | `ResponseEntity<Reservation>` | **PENDING**, chưa nhất thiết hoàn tất |
| Xóa thành công không body | 204 | `void` hoặc `ResponseEntity<Void>` | Không cần decode body |
| Item không tồn tại | 404 | Thường ném HTTP-status exception | Ánh xạ thành `NOT_FOUND` nếu domain định nghĩa |
| Rate limit | 429 + Retry-After | Thường ném exception | Quyết định retry theo policy/deadline |
| Server báo lỗi JSON | 200 + `{"state":"REJECTED"}` | DTO decode thành công | Vẫn là kết quả nghiệp vụ bị từ chối |
| Socket reset trước response | Không có HTTP status | Exception transport | Không gán status 500 giả |

Một HTTP interface không tự hiểu `PENDING` hay `REJECTED`. Adapter nghiệp vụ phải giải mã DTO và quyết định.

Ví dụ rõ ràng với status:

~~~java
ResponseEntity<Reservation> response =
        catalog.reserve(new ReserveItem("SKU-17", 2), "op-991");

Reservation payload = response.getBody();

if (response.getStatusCode().value() == 202) {
    // Giữ operation ID/status theo hợp đồng rồi chờ xử lý.
} else if (response.getStatusCode().value() == 201) {
    // Xác thực payload.state trước khi coi là completed.
}
~~~

`Idempotency-Key` là giá trị của **một thao tác logic**, không sinh lại một giá trị mới sau mỗi attempt khi server hỗ trợ idempotency theo cách đó.

## 7. Tạo interface reactive với WebClientAdapter

Một API có thể có cùng endpoint HTTP nhưng interface Java khác để phản ánh luồng xử lý reactive. Đừng cố dùng một interface duy nhất cho mọi adapter nếu code caller cần semantics khác nhau.

### 7.1. Interface reactive

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Job(String id, String state) {}
record JobEvent(String id, String state) {}
record CreateJob(String externalRef) {}

@HttpExchange(url = "/v1/jobs", accept = MediaType.APPLICATION_JSON_VALUE)
public interface JobsReactiveApi {

    @GetExchange("/{id}")
    Mono<Job> find(@PathVariable("id") String id);

    @GetExchange("/{id}")
    Mono<ResponseEntity<Job>> findWithMetadata(
            @PathVariable("id") String id);

    @GetExchange(
            url = "/events",
            accept = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<JobEvent> events(@RequestParam("cursor") String cursor);

    @GetExchange(
            url = "/events",
            accept = MediaType.TEXT_EVENT_STREAM_VALUE)
    Mono<ResponseEntity<Flux<JobEvent>>> eventsWithMetadata(
            @RequestParam("cursor") String cursor);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<Job>> create(
            @RequestBody CreateJob command,
            @RequestHeader("Idempotency-Key") String key);

    @GetExchange("/{id}")
    Mono<HttpHeaders> headers(@PathVariable("id") String id);
}
~~~

Trong ví dụ:

- `Mono<Job>` phù hợp với một response JSON.
- `Mono<ResponseEntity<Job>>` phù hợp với response một giá trị nhưng vẫn cần status, ETag, request ID.
- `Flux<JobEvent>` phù hợp với endpoint stream sự kiện đã khai báo `text/event-stream`.
- `Mono<ResponseEntity<Flux<JobEvent>>>` giữ status/headers cùng một Flux body còn có thể phát tiếp sự kiện.
- `Mono<HttpHeaders>` cho metadata bất đồng bộ.
- `Mono<ResponseEntity<Job>>` cho POST cho phép phân biệt 201/202, nhưng vẫn cần body chứa state/op ID.

Đây là API contract ví dụ; muốn decode `JobEvent` qua SSE, server phải phát sự kiện có dữ liệu JSON tương thích và codec WebClient phải được cấu hình phù hợp. Nếu server trả một JSON array lớn thay vì SSE, streaming behavior sẽ khác.

### 7.2. Tạo proxy WebClientAdapter

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

WebClientAdapter adapter = WebClientAdapter.create(webClient);

JobsReactiveApi jobs = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(JobsReactiveApi.class);

Mono<Job> pendingResult = jobs.find("J-17");
~~~

Gọi `jobs.find("J-17")` trả một `Mono<Job>` đại diện công việc reactive; **request thường chưa được gửi cho đến khi có subscription**. Trong handler WebFlux, thay vì gọi `block()`, trả pipeline:

~~~java
public Mono<Job> getJob(String id) {
    return jobs.find(id)
            .map(job -> new Job(job.id(), job.state()));
}
~~~

Việc `map(...)` không tự làm lời gọi HTTP đồng bộ. Reactor truyền dữ liệu qua signal theo mô hình subscribe.

## 8. Mono<T> và Mono<Void>: lazy execution, empty và lỗi

### 8.1. Mono<T>: tối đa một phần tử

Một `Mono<T>` có thể:

1. Phát đúng một `T` rồi hoàn tất.
2. Hoàn tất rỗng mà không phát `T`.
3. Phát tín hiệu lỗi.

~~~java
Mono<Job> jobMono = jobs.find("J-17")
        .map(job -> {
            if (job.id() == null || job.id().isBlank()) {
                throw new IllegalStateException(
                        "Upstream contract: missing job id");
            }
            return job;
        });
~~~

Đừng hiểu `Mono.empty()` là HTTP `404`. Với `204 No Content`, body không có giá trị. Với 404, WebClient thường phát `WebClientResponseException.NotFound` nếu giữ default status handling. Nếu muốn `404 → vắng tài nguyên`, quyết định đó phải được thực hiện rõ trong tầng adapter.

### 8.2. Mono<Void>: request phải được subscribe

Một HTTP interface reactive có thể khai báo:

~~~java
@DeleteExchange("/{id}")
Mono<Void> delete(@PathVariable("id") String id);
~~~

Nếu chỉ gọi:

~~~java
jobsApi.delete("J-17"); // Tạo Mono rồi bỏ đi.
~~~

thì trong kịch bản thông thường **request chưa hề được thực thi**, vì không có subscriber. Trong một method WebFlux, hãy trả kết quả:

~~~java
public Mono<Void> deleteJob(String id) {
    return jobsApi.delete(id);
}
~~~

Hoặc ghép vào một pipeline khác:

~~~java
Mono<String> result = jobsApi.delete("J-17")
        .thenReturn("deleted");
~~~

Khi downstream subscribe, DELETE được thực hiện, rồi `thenReturn("deleted")` chỉ phát sau khi thao tác hoàn tất thành công.

**Cảnh báo:** “Mono hoàn tất thành công” chỉ nói lời gọi HTTP kết thúc bình thường theo adapter/status handlers. Nếu server trả `202 Accepted`, nghiệp vụ có thể mới ở trạng thái đang xử lý.

### 8.3. Mono<ResponseEntity<T>>: lấy metadata khi có kết quả

~~~java
Mono<String> result = jobs.findWithMetadata("J-17")
        .map(response -> {
            int status = response.getStatusCode().value();
            String etag = response.getHeaders().getETag();
            Job job = response.getBody();

            if (job == null) {
                throw new IllegalStateException(
                        "Expected job body was absent");
            }
            return job.id() + ":" + status;
        });
~~~

`ResponseEntity` được nhận bên trong signal Mono; không thể đọc headers trước khi Mono phát ra đối tượng này. Nếu cần body stream chưa hoàn tất nhưng muốn có headers sớm, xem `Mono<ResponseEntity<Flux<T>>>`.

## 9. Flux<T>: streaming, backpressure và body lifecycle

### 9.1. Flux<T> biểu diễn dòng nhiều phần tử

Trong HTTP interface:

~~~java
@GetExchange(
        url = "/events",
        accept = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<JobEvent> events(@RequestParam("cursor") String cursor);
~~~

Với `text/event-stream`, server có thể phát nhiều sự kiện độc lập theo thời gian. Consumer có thể:

~~~java
Flux<JobEvent> stream = jobs.events("cursor-100")
        .filter(event -> "READY".equals(event.state()))
        .take(5);
~~~

Khi subscriber đăng ký, pipeline yêu cầu dữ liệu; sau đủ năm sự kiện hợp lệ, `take(5)` thường cancel upstream subscription. Tầng HTTP transport cần xử lý hủy stream và dọn resources theo contract của connector.

**Lưu ý backpressure:** Reactive Streams cho phép subscriber điều tiết nhu cầu dữ liệu. Điều đó không nghĩa server TCP/HTTP luôn dừng sản xuất ngay lập tức khi subscriber chậm, hoặc không còn bất kỳ buffer nào. Cần cấu hình kích thước buffer, tốc độ đọc, số lượng stream đồng thời và deadline của ứng dụng.

### 9.2. JSON array không tự trở thành streaming chuẩn

Có hai loại response dễ gây nhầm:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[{"id":"a"},{"id":"b"},{"id":"c"}]
~~~

và:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream

data: {"id":"a","state":"READY"}

data: {"id":"b","state":"READY"}

~~~

- Với `application/json` là một JSON document, codec có thể cần xử lý cấu trúc document và việc phát từng phần tử phụ thuộc codec/configuration.
- Với `text/event-stream`, response được thiết kế để liên tục phát các event.
- Với newline-delimited JSON hoặc streaming JSON, server phải chọn media type/format tương thích, ví dụ `application/x-ndjson` khi hai phía hỗ trợ.

Vì vậy, **chọn `Flux<T>` không tự biến một endpoint trả JSON array thành server streaming event feed**. Test với server thật, nội dung thực tế và codec đang chạy.

### 9.3. Quản lý stream không có điểm kết thúc

Một SSE feed có thể tồn tại nhiều giờ. Cần làm rõ:

- Ai tạo subscription và ai hủy khi client/user rời đi?
- Có reconnect/backoff không, cursor/Last-Event-ID có được server hỗ trợ không?
- Có giới hạn số phần tử, thời gian, byte/buffer và số stream hoạt động đồng thời không?
- Nếu mất kết nối giữa stream, có thể nhận sự kiện lặp hoặc mất sự kiện không?
- Có cần heartbeat/idle timeout để phát hiện silent half-open không?

Nếu dùng `Flux.collectList()` trên nguồn vô hạn hoặc rất lớn, ứng dụng có thể **không bao giờ hoàn tất** hoặc cấp phát bộ nhớ không giới hạn. Không dùng `collectList()` chỉ để “dễ trả danh sách” nếu chưa biết tổng phần tử và có giới hạn.

## 10. Mono<ResponseEntity<Flux<T>>>: metadata trước, body phát dần

Đây là kiểu return đặc biệt quan trọng khi endpoint vừa stream dữ liệu vừa có status và headers:

~~~java
@GetExchange(
        url = "/events",
        accept = MediaType.TEXT_EVENT_STREAM_VALUE)
Mono<ResponseEntity<Flux<JobEvent>>> eventsWithMetadata(
        @RequestParam("cursor") String cursor);
~~~

Ý nghĩa hai lớp bất đồng bộ:

1. `Mono<...>` hoàn tất phần đầu đủ để cung cấp một `ResponseEntity` với status/headers và reference đến body publisher.
2. `ResponseEntity<Flux<JobEvent>>` chứa một **Flux còn phải được tiêu thụ** để lấy toàn bộ sự kiện trong body.
3. Khi subscribe Flux, các phần tử bắt đầu/tiếp tục được đọc theo lifecycle của connection; nếu không dùng, phải cancel/dọn theo contract.

~~~mermaid
sequenceDiagram
    participant Caller as Caller
    participant Proxy as HTTP Interface proxy
    participant Upstream as Upstream HTTP
    Caller->>Proxy: eventsWithMetadata(cursor)
    Proxy-->>Caller: Mono<ResponseEntity<Flux<Event>>>
    Caller->>Proxy: subscribe Mono
    Proxy->>Upstream: HTTP GET /events
    Upstream-->>Proxy: Status + headers
    Proxy-->>Caller: ResponseEntity(status, headers, Flux)
    Caller->>Caller: Kiểm tra status, headers
    Caller->>Proxy: subscribe body Flux
    Upstream-->>Proxy: Event 1, Event 2, ...
    Proxy-->>Caller: onNext(Event)
    Caller-->>Proxy: cancel hoặc onComplete
~~~

Ví dụ xử lý:

~~~java
Mono<Void> processed = jobs.eventsWithMetadata("cursor-100")
        .flatMap(entity -> {
            String requestId = entity.getHeaders()
                    .getFirst("X-Request-ID");

            Flux<JobEvent> body = entity.getBody();
            if (body == null) {
                return Mono.empty();
            }

            return body
                    .take(100)
                    .doOnNext(event ->
                            System.out.println(event.state()))
                    .then();
        });
~~~

Đoạn code đọc tối đa 100 sự kiện rồi kết thúc; với nguồn không hoàn tất, cần thêm timeout/cancel theo yêu cầu nghiệp vụ. `requestId` chỉ nên được ghi log nếu đã kiểm tra tập ký tự/độ dài; ví dụ không in nó ra để tránh dữ liệu ngoài không đáng tin cậy.

**Sai lầm phổ biến:** lấy `ResponseEntity<Flux<T>>` rồi để body trong field lâu dài, không subscribe hoặc cancel. Việc đó có thể giữ tài nguyên HTTP theo hành vi connector. Cách đúng là xử lý body trong một flow có ownership và vòng đời rõ.

### 10.1. Tại sao không dùng Flux<ResponseEntity<T>>?

`Flux<ResponseEntity<T>>` mang ý nghĩa khác: *mỗi phần tử* có một bộ HTTP status/headers. Nhưng một HTTP response thông thường có **một status và một tập response headers**, không phải một status riêng cho từng event.

Bảng return type chính thức của HTTP Service Client hỗ trợ dạng `Mono<ResponseEntity<Flux<T>>>` để diễn đạt **một HTTP response có body stream**. Đừng tự suy luận rằng `Flux<ResponseEntity<T>>` được proxy hỗ trợ giống hệt.

## 11. WebClientAdapter vẫn có thể trả kiểu đồng bộ — nhưng phải trả giá blocking

Một `WebClientAdapter` triển khai cả contract sync và reactive. Vì vậy một method trả:

~~~java
@GetExchange("/{id}")
Job findBlocking(@PathVariable("id") String id);
~~~

có thể hoạt động với proxy WebClient, nhưng khi gọi `findBlocking(...)`, adapter phải chờ body decode thành một `Job` trước khi return cho caller.

Kết quả:

- Có thể phù hợp ở code đồng bộ có giới hạn thread và timeout.
- Không nên dùng trên Reactor Netty event-loop thread; có thể gây lỗi blocking operation hoặc nghẽn request processing.
- Không mang lại lợi ích streaming của `Flux` cho method đó.
- Thêm một tầng blocking cần quản lý thread pool và deadline như mọi lời gọi đồng bộ.

Trong Spring 6.1–6.2, `WebClientAdapter` có thể cấu hình **block timeout** cho các synchronous-return methods:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;

WebClientAdapter adapter = WebClientAdapter.create(webClient);
adapter.setBlockTimeout(Duration.ofSeconds(5));
~~~

Đây là **giới hạn chờ ở tầng adapter đối với phương thức sync**, không thay thế timeout connect/response/read/write của HTTP connector, và không giới hạn toàn bộ retry nghiệp vụ ở tầng trên. Tài liệu Spring khuyến nghị cấu hình timeout ở underlying client vì có kiểm soát tốt hơn.

**Chọn chiến lược nhất quán:** service đồng bộ có thể dùng `RestClientAdapter`; service reactive ưu tiên `WebClientAdapter` với `Mono/Flux`. Không ép API interface chung trả `Object` hoặc `Publisher<?>` mơ hồ chỉ để tái sử dụng mọi nơi.

## 12. ResponseEntity<T> không thay thế xử lý lỗi HTTP

Cả RestClient và WebClient đều thường xử lý status `4xx/5xx` thành exception theo mặc định, kể cả khi interface khai báo `ResponseEntity<T>` hoặc `Mono<ResponseEntity<T>>`.

Ví dụ response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 3

{"code":"RATE_LIMITED"}
~~~

Với method:

~~~java
@GetExchange("/{id}")
ResponseEntity<Job> findWithMetadata(@PathVariable("id") String id);
~~~

caller **không nên viết** logic giả định `findWithMetadata(...)` luôn trả `ResponseEntity` có status 429 để kiểm tra `Retry-After`. Theo cấu hình mặc định, có thể ném `RestClientResponseException`.

Tương tự:

~~~java
@GetExchange("/{id}")
Mono<ResponseEntity<Job>> findWithMetadata(
        @PathVariable("id") String id);
~~~

pipeline reactive thường phát `WebClientResponseException` khi server trả 429, thay vì phát entity bình thường.

### 12.1. Bảng lỗi theo transport

| Nguồn sự cố | RestClientAdapter | WebClientAdapter | Có HTTP status thật không? |
| --- | --- | --- | --- |
| HTTP 404/429/503 | Thường `RestClientResponseException` hoặc subtype | Thường `WebClientResponseException` hoặc subtype | **Có** |
| DNS, connect, TLS, socket I/O | Thường `ResourceAccessException` hoặc cause liên quan | Thường `WebClientRequestException` hoặc cause liên quan | **Không**, nếu chưa có response |
| HTTP 200 nhưng JSON hỏng | Lỗi message conversion/decoding | Lỗi codec/decoding | Có thể đã có 200; không gán status 500 giả |
| Timeout sau POST có side effect | Timeout/transport exception | Timeout/error signal tùy connector/operator | Outcome phía server có thể **UNKNOWN** |
| HTTP 202 với operation ID | Entity/body thành công theo HTTP | Entity/body thành công theo HTTP | Có 202, nghiệp vụ có thể pending |

Một HTTP status thuộc phản hồi thật, không phải thứ tự tự đặt cho mọi exception. Nếu client chưa có response mà wrapper tự gán `500`, hệ thống sẽ đếm sai metric và retry sai.

### 12.2. Cấu hình status handler trên underlying client

HTTP interface không có logic `onStatus()` trong annotation. Thay vào đó, cấu hình status handler ở `RestClient` hoặc `WebClient` được đưa vào adapter.

RestClient, ví dụ sơ đồ cấu hình:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultStatusHandler(
                HttpStatusCode::is5xxServerError,
                (request, response) -> {
                    int status = response.getStatusCode().value();
                    throw new IllegalStateException(
                            "Jobs upstream HTTP " + status);
                })
        .build();

// Sau đó gắn RestClientAdapter vào HttpServiceProxyFactory.
~~~

Dùng `defaultStatusHandler` giúp áp một chính sách toàn client. Ví dụ này chỉ minh họa status mapping: production cần exception có cấu trúc, metadata an toàn, cause và timeout/retry chính xác.

WebClient, ví dụ:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultStatusHandler(
                HttpStatusCode::is5xxServerError,
                response -> Mono.just(new IllegalStateException(
                        "Jobs upstream HTTP " +
                        response.statusCode().value())))
        .build();

// Sau đó gắn WebClientAdapter vào HttpServiceProxyFactory.
~~~

Với WebClient, handler tạo tín hiệu lỗi thông qua `Mono<? extends Throwable>`. Không đọc raw error body tùy ý để nối vào message; có thể chứa PII, token, HTML lớn hoặc byte không đúng schema. Muốn lấy business code, giới hạn byte decode, kiểm tra content type và allowlist field.

### 12.3. Xử lý 404 như kết quả vắng mặt

Ở service đồng bộ:

~~~java
import org.springframework.web.client.HttpClientErrorException;

public Item findOrNull(CatalogSyncApi api, String sku) {
    try {
        return api.find(sku);
    } catch (HttpClientErrorException.NotFound ex) {
        return null; // Hoặc Optional.empty(), theo contract của service.
    }
}
~~~

Không bắt mọi exception rồi trả null: lỗi TLS, HTTP 503 và JSON sai phải được báo đúng loại.

Ở reactive service:

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<Job> maybeJob = jobs.find("J-17")
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                error -> Mono.empty());
~~~

`Mono.empty()` ở đây là lựa chọn rõ ràng của domain cho 404; nó **không phải** hành vi mặc định của WebClient đối với 404.

## 13. Timeout, retry và idempotency không được ẩn trong kiểu return

Chọn `Mono<T>` hay `ResponseEntity<T>` không tự giải quyết chuyện retry an toàn.

### 13.1. Phân biệt thời hạn

| Thời hạn | Phạm vi | Nơi cấu hình thường gặp |
| --- | --- | --- |
| Connect timeout | Mở TCP/TLS connection theo connector | JDK/Apache/Netty transport |
| Response/read timeout | Chờ response hoặc dữ liệu đọc theo connector | RestClient request factory / WebClient connector |
| Reactive pipeline timeout | Thời gian subscriber chờ tín hiệu | `Mono.timeout(Duration)`, `Flux.timeout(...)` |
| Synchronous bridge blockTimeout | Thời gian WebClientAdapter chờ một sync-return method | `WebClientAdapter.setBlockTimeout` |
| Logical operation deadline | Tổng thời gian request, retry, backoff, parse và đối soát | Application/service orchestration |

Timeout ở tầng thấp không tự cộng thành deadline tổng. Một retry policy có thể tạo nhiều attempts, nên tổng thời gian có thể vượt timeout của một request.

### 13.2. Reactor retry tạo thêm HTTP attempts

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Job> result = jobs.find("J-17")
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .filter(error ->
                                error instanceof
                                        WebClientResponseException ex
                                && (ex.getStatusCode().value() == 429
                                    || ex.getStatusCode().value() == 503)))
        .timeout(Duration.ofSeconds(5));
~~~

Trong ví dụ, `Retry.backoff(2,...)` cho phép **tối đa 2 lần retry** sau attempt đầu. `timeout(5s)` ở bên ngoài bao trùm chuỗi retry phía trước theo semantics của Reactor. Thực tế còn cần tôn trọng `Retry-After`, backoff/jitter, giới hạn concurrency và connector timeout.

**Đừng sao chép retry này sang `POST` tạo thanh toán hoặc import file** khi chưa có hợp đồng idempotency. Nếu timeout sau khi body đã gửi, server có thể đã xử lý; retry có thể tạo hai giao dịch.

### 13.3. Retry trên API tạo tác vụ

Với method:

~~~java
@PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
Mono<ResponseEntity<Job>> create(
        @RequestBody CreateJob command,
        @RequestHeader("Idempotency-Key") String key);
~~~

hãy tạo `key` theo **một thao tác logic** và giữ nguyên qua những attempt mà đối tác hỗ trợ:

~~~java
String idempotencyKey = "op-991"; // Ví dụ; production sinh an toàn.

Mono<ResponseEntity<Job>> created =
        jobs.create(new CreateJob("external-17"), idempotencyKey);
~~~

Khi timeout/cancel, **không tự cho rằng server không nhận request**. Trạng thái nghiệp vụ có thể `UNKNOWN`; ưu tiên tra cứu operation ID hoặc retry theo idempotency contract trước khi tạo thao tác mới.

Một phương thức trả `void` làm mất thông tin operation ID/status nếu server trả `202`; hãy chọn `ResponseEntity<Job>` hoặc `Mono<ResponseEntity<Job>>` khi cần quản lý trạng thái pending.

## 14. Khi nào dùng Flux nhưng không được dùng collectList?

Ví dụ hệ thống trả hàng triệu bản ghi dưới dạng event stream:

~~~java
Flux<JobEvent> events = jobs.events("cursor-100");
~~~

Sai lầm:

~~~java
Mono<java.util.List<JobEvent>> all = events.collectList();
// Nếu stream vô hạn: không bao giờ complete, bộ nhớ tăng.
~~~

Thay vì thu tất cả, xử lý từng phần tử theo backpressure:

~~~java
Mono<Long> countReady = jobs.events("cursor-100")
        .take(1000)
        .filter(event -> "READY".equals(event.state()))
        .count();
~~~

Nếu API có pagination bình thường trả JSON array hữu hạn, `List<JobEvent>` trong sync interface hoặc `Mono<List<JobEvent>>` trong reactive interface có thể hợp lý hơn, với giới hạn số lượng/kích thước ở tầng server và client.

**Một Flux không phải luôn là lựa chọn tốt hơn Mono<List<T>>.** Chọn theo semantics response, số lượng phần tử, tốc độ sản xuất, yêu cầu streaming và giới hạn memory.

## 15. Bảo mật và quan sát với HTTP Interface

Một interface có annotation khiến mã gọi nhìn gọn, nhưng các rủi ro URI, header và body vẫn nguyên vẹn.

### 15.1. Cấu hình theo dependency

Không đặt URL/Authorization token cứng trong interface nếu cùng hợp đồng có nhiều môi trường hoặc nhiều hệ thống đích. Ví dụ:

~~~java
RestClient restClient = RestClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .build();
~~~

Gắn token cho đúng origin/identity tại tầng HTTP client hoặc request interceptor có kiểm soát. Không chia sẻ một interceptor gắn bearer token vô điều kiện cho các host khác nhau hay qua redirect ngoài allowlist.

### 15.2. Những trường nên log

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `dependency` | `jobs-provider` | Cấu hình sẵn, ít cardinality |
| `operation` | `createJob`, `getJob` | Từ method logic, không lấy raw URL |
| `routeTemplate` | `/v1/jobs/{id}` | Không lộ ID thật trong path |
| `httpStatus` | `200`, `202`, `429` | Chỉ có khi HTTP response thật sự đến |
| `failureKind` | `HTTP_STATUS`, `TLS`, `TIMEOUT`, `DECODE` | Phân loại có cấu trúc |
| `attempt` | `1`, `2` | Đếm logical attempt, tách khỏi retry transport |
| `elapsedMillis` | `173` | Đo monotonic clock / telemetry |
| `providerRequestId` | Giá trị đã giới hạn và lọc | Không dùng làm metric label |

Không log Authorization, Cookie, raw URL chứa token/query, file upload, response body nhạy cảm hay message ngoại lệ chưa được lọc.

### 15.3. Quan sát streaming khác unary call

Một request trả `Flux<JobEvent>` có thể chạy hàng giờ. Cần đo:

- Thời gian từ lúc subscribe đến khi nhận response headers.
- Thời gian tới phần tử đầu tiên.
- Số phần tử nhận được, độ trễ giữa các event.
- Thời gian stream tồn tại và lý do kết thúc (complete, error, cancel).
- Số subscription/cancel và giới hạn đồng thời.

Không gộp thời gian sống của stream vô hạn vào một metric “HTTP request latency” thông thường mà không nêu rõ ý nghĩa. Với `Mono<ResponseEntity<Flux<T>>>`, **khi Mono phát entity không có nghĩa body stream đã kết thúc**.

## 16. Kiểm thử interface đồng bộ bằng MockRestServiceServer

Để kiểm chứng annotation, URI variable, method và deserialization của proxy, có thể dùng `MockRestServiceServer` với một `RestClient.Builder`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class CatalogSyncApiTest {

    @Test
    void mapsInterfaceToGetAndDto() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.test");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        CatalogSyncApi api = HttpServiceProxyFactory
                .builderFor(
                        RestClientAdapter.create(builder.build()))
                .build()
                .createClient(CatalogSyncApi.class);

        server.expect(requestTo(
                "https://catalog.test/v1/items/SKU-17"))
                .andExpect(method(org.springframework.http.HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-17\","
                                + "\"name\":\"Demo\","
                                + "\"available\":5}",
                        MediaType.APPLICATION_JSON));

        Item item = api.find("SKU-17");
        assertEquals("SKU-17", item.sku());
        server.verify();
    }
}
~~~

Thứ tự quan trọng: **bind mock server với builder trước khi gọi `build()`**, rồi tạo proxy từ RestClient đã dùng request factory của test. Nếu build RestClient trước, mock request factory có thể không được gắn vào instance đó.

Bài test này chứng minh interface mapping và decode ở mức API; không chứng minh DNS/TCP/TLS, proxy hoặc connection timeout thực. Cần integration test riêng với HTTP test server và transport cấu hình giống production.

### 16.1. Test ResponseEntity status/header

Tạo mock response trả `201 Created` và header `Location: /v1/items/reservations/R-17`, sau đó assert:

~~~java
ResponseEntity<Reservation> result =
        api.reserve(new ReserveItem("SKU-17", 1), "op-991");

assertEquals(201, result.getStatusCode().value());
assertNotNull(result.getHeaders().getLocation());
assertNotNull(result.getBody());
~~~

Đoạn trên là **phần assert minh họa**, giả định fixture `server.expect(...).andRespond(...)` và `api` đã được dựng. Cần test thêm 202 và 204 để không nhầm pending/completed. Với 404/429/503, assert loại exception và policy thay vì đòi `ResponseEntity` luôn trả thành công.

## 17. Kiểm thử HTTP interface reactive bằng StepVerifier

Có thể mock tầng `ExchangeFunction` của WebClient để test hoàn toàn không ra mạng, hoặc dùng MockWebServer/WireMock khi cần kiểm tra transport.

Ví dụ tạo WebClient với exchange function giả:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class JobsReactiveApiTest {

    @Test
    void decodesReactiveResult() {
        ExchangeFunction fakeExchange = request ->
                Mono.just(ClientResponse.create(HttpStatus.OK)
                        .header(
                                HttpHeaders.CONTENT_TYPE,
                                "application/json")
                        .body(
                                "{\"id\":\"J-17\","
                                        + "\"state\":\"READY\"}")
                        .build());

        WebClient client = WebClient.builder()
                .baseUrl("https://jobs.test")
                .exchangeFunction(fakeExchange)
                .build();

        JobsReactiveApi api = HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(client))
                .build()
                .createClient(JobsReactiveApi.class);

        StepVerifier.create(api.find("J-17"))
                .assertNext(job -> {
                    assertEquals("J-17", job.id());
                    assertEquals("READY", job.state());
                })
                .verifyComplete();
    }
}
~~~

Lưu ý: `StepVerifier` nằm trong `reactor-test`. Test fake exchange kiểm tra proxy + codec + reactive signal, **không kiểm chứng socket thật**, response streaming TCP, network reconnect hay connection pool.

### 17.1. Các tình huống cần test thực tế

| Trường hợp | RestClientAdapter | WebClientAdapter |
| --- | --- | --- |
| 200 JSON hợp lệ | `T` / `ResponseEntity<T>` đúng dữ liệu | `Mono<T>` phát DTO và complete |
| 204 No Content | `void` / `ResponseEntity<Void>` | `Mono<Void>` complete không onNext |
| 201 Created, Location header | `ResponseEntity<T>` giữ 201 + Location | `Mono<ResponseEntity<T>>` giữ 201 + Location |
| 202 Accepted có operation ID | Domain phải trả PENDING | Domain phải trả PENDING |
| 404 | Mặc định ném HTTP-status exception | Mặc định phát error signal |
| 429 Retry-After | Đọc header từ exception/status handler | Đọc header từ `WebClientResponseException` hoặc custom handler |
| 503 error body rất lớn | Không buffer/log vô giới hạn | Giới hạn codec/buffer và error body |
| DNS/TLS/connect failure | Lỗi transport, không có HTTP status | Lỗi transport signal, không có HTTP status |
| JSON hỏng trên 200 | Conversion error | Decode error, không giả HTTP 500 |
| Mono chưa subscribe | Không áp dụng | Chưa thực hiện request theo reactive model |
| SSE phát 5 events rồi cancel | Sync interface không có `Flux` contract | `take(5)` hủy body stream |
| Mono<ResponseEntity<Flux<T>>> | Không được hỗ trợ | Metadata phát trước, body tiếp tục stream |
| Timeout sau POST | Outcome có thể UNKNOWN | Outcome có thể UNKNOWN |
| Hai upstream khác nhau | Không lẫn base URL/token | Không lẫn base URL/token |

**Với SSE**, test phải quan sát các event được phát theo thời gian, số subscription, cancel cleanup và giới hạn bộ đệm. Đừng chỉ test một JSON array làm giả SSE rồi kết luận `Flux` đã streaming đúng.

## 18. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Trả `Mono<T>` trên proxy `RestClientAdapter` | Adapter không có contract reactive tương ứng | Dùng `WebClientAdapter` hoặc kiểu đồng bộ |
| Dùng `T` thông qua `WebClientAdapter` trên event loop | Có thể block hoặc gây lỗi blocking | Dùng `Mono<T>` |
| Trả `T` khi cần ETag/Location/202 | Mất status/headers | `ResponseEntity<T>` hoặc `Mono<ResponseEntity<T>>` |
| Tưởng `ResponseEntity<T>` nhận mọi 4xx/5xx | Không xử lý được lỗi đúng | Cấu hình status handler/catch exception |
| Gọi `Mono<Void>` rồi bỏ đi | Request có thể chưa gửi | Return/compose/subscribe đúng ownership |
| Coi `Mono.empty()` là 404 | Nuốt nhầm lỗi hoặc hiểu sai body rỗng | Map 404 rõ ở tầng domain |
| Dùng `Flux<T>` trên JSON array bất kỳ | Không bảo đảm streaming event-by-event | Chọn media type/codec và test với server |
| Gọi `collectList()` trên stream vô hạn | OOM hoặc chờ vô tận | Xử lý incrementally, giới hạn số event |
| Đọc `Mono<ResponseEntity<Flux<T>>>` nhưng bỏ body Flux | Có nguy cơ giữ tài nguyên | Consume/cancel body Flux có chủ đích |
| Trả `Flux<ResponseEntity<T>>` như một HTTP stream | Sai mô hình một response nhiều events | `Mono<ResponseEntity<Flux<T>>>` |
| Retry POST sau timeout không có idempotency | Có thể tạo giao dịch trùng | Idempotency key, tra cứu operation |
| Gán lỗi DNS/TLS thành HTTP 500 | Sai metric và retry | Phân loại transport riêng |
| Đưa token vào annotation/header cứng | Secret leak, hết hạn | Auth provider và per-target policy |
| Tạo proxy/client cho từng request | Mất connection reuse, tốn tài nguyên | Bean dùng chung, shutdown đúng vòng đời |

## 19. Bài tập tổng hợp: hệ thống xử lý đơn nhập kho

Một ứng dụng tích hợp dịch vụ nhận nhiệm vụ tạo phiếu nhập kho qua partner:

- `POST /v1/imports`: trả `201` với dữ liệu hoàn tất hoặc `202` với `operationId`.
- `GET /v1/imports/{id}`: trả JSON một phiếu, header `ETag`.
- `GET /v1/imports/events?cursor=...`: trả SSE liên tục.
- `DELETE /v1/imports/{id}`: trả `204` khi đã hủy.
- Đôi khi upstream trả `429`; proxy có thể cắt socket khi đang stream.

Yêu cầu:

1. Viết một **interface đồng bộ** gắn RestClientAdapter, sử dụng `ResponseEntity<ImportResult>` cho POST và GET metadata, `ResponseEntity<Void>` cho DELETE.
2. Viết một **interface reactive** gắn WebClientAdapter, dùng `Mono<ResponseEntity<ImportResult>>`, `Mono<Void>` và `Flux<ImportEvent>`.
3. Bổ sung method `Mono<ResponseEntity<Flux<ImportEvent>>>` để caller có thể đọc status/headers của SSE trước khi xử lý body.
4. Với POST `202`, trả `PENDING` kèm operation ID thay vì `COMPLETED`.
5. Mô phỏng `404` của GET và quyết định rõ đó là kết quả “không có” hay lỗi hợp đồng; không nuốt mọi lỗi.
6. Mô phỏng `429` có `Retry-After`; áp retry phù hợp budget và idempotency.
7. Mô phỏng timeout sau POST đã được server xử lý; không tạo giao dịch mới với idempotency key khác.
8. Test SSE nhận 10 events, cancel, và xác nhận transport không giữ stream vô hạn.
9. Đo logical operations, HTTP attempts, time-to-first-event, stream termination, status và error kind; không log token/body.
10. Chạy kiểm thử với MockRestServiceServer/ExchangeFunction và một HTTP test server thật để xác minh hành vi mạng.

**Tiêu chí hoàn thành:** chọn đúng return type và adapter, không block event loop, không bỏ quên body, giữ HTTP metadata khi cần, phân biệt HTTP/transport/business và retry đúng hợp đồng.

## 20. Checklist khi review một HTTP Interface

1. Spring version có hỗ trợ `RestClientAdapter.create`/`WebClientAdapter.create` và `HttpServiceProxyFactory.builderFor` không?
2. Interface mô tả chính xác HTTP method, URL, URI variables, headers và request body không?
3. Kiểu return có được adapter hỗ trợ không, hay dựa trên suy đoán “mọi client đều có Mono/Flux”?
4. Với kết quả đồng bộ, có cần `ResponseEntity<T>` thay cho `T` để giữ status/headers không?
5. Với phản hồi không body, có cần `ResponseEntity<Void>` hơn `void` không?
6. Với `Mono<Void>`, caller có return/compose/subscribe để request thực sự chạy không?
7. Với `Flux<T>`, server/media type có thực sự hỗ trợ streaming và backpressure không?
8. Với `Mono<ResponseEntity<Flux<T>>>`, có tiêu thụ/cancel Flux body sau khi nhận headers không?
9. Mọi lỗi 4xx/5xx có được ánh xạ có chủ đích không? Có phân biệt HTTP status và lỗi DNS/TCP/TLS/codec không?
10. Với timeout, retry và idempotency, có chính sách tổng cho logical operation không?
11. Có test exception và signal rỗng ở cả sync/reactive không?
12. Proxy/client/transport có owner, lifecycle và cấu hình theo dependency rõ không?

## 21. Tài liệu đối chiếu

- [Spring Framework — REST Clients / HTTP Service Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): cấu hình interface, adapter, bảng return values và status handlers.
- [Spring Framework 6.2 — HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html): `builderFor` và `createClient`.
- [Spring Framework 6.2 — RestClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html): adapter đồng bộ.
- [Spring Framework 6.2 — WebClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html): adapter reactive.
- [Spring Framework 6.2 — ReactorHttpExchangeAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/service/invoker/ReactorHttpExchangeAdapter.html): contract reactive.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, backpressure, cancellation, retry và test.
- [Spring WebClient — retrieve và exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): status handling và body extraction.

## 22. Ghi nhớ

1. **HTTP Interface chỉ mô tả request contract**; `HttpServiceProxyFactory` và adapter mới thực thi qua RestClient/WebClient.
2. **RestClientAdapter** hỗ trợ các kiểu đồng bộ: `void`, `HttpHeaders`, `T`, `ResponseEntity<Void>` và `ResponseEntity<T>`.
3. **WebClientAdapter** hỗ trợ các kiểu đồng bộ nói trên **và** `Mono<Void>`, `Mono<T>`, `Flux<T>`, `Mono<ResponseEntity<T>>`, `Mono<ResponseEntity<Flux<T>>>`.
4. **ResponseEntity<T>** cần khi caller phải biết HTTP status và headers; nó không tự bỏ qua xử lý lỗi 4xx/5xx.
5. **Mono** là mô tả một thao tác reactive có thể chưa thực thi trước khi subscribe. `Mono.empty()` không tự tương đương HTTP 404.
6. **Flux** cho phép nhiều phần tử và hỗ trợ backpressure, nhưng streaming thực tế còn phụ thuộc server, media type, decoder và cách subscriber tiêu thụ.
7. **Mono<ResponseEntity<Flux<T>>>** tách vòng đời nhận metadata khỏi vòng đời body stream; phải tiêu thụ hoặc cancel body có chủ đích.
8. **WebClientAdapter với method sync** vẫn phải chờ đồng bộ; tránh block event loop.
9. **Timeout/cancel và retry** không chứng minh request có side effect chưa được server xử lý; dùng idempotency hoặc đối soát.
10. **Kiểm thử theo adapter** để bảo đảm kiểu return, URI, response metadata, error signal và resource lifecycle phù hợp với các tình huống mạng bất thường.

Chọn đúng kiểu trả về theo adapter giúp HTTP Interface giữ được lợi thế khai báo gọn và tái sử dụng hợp đồng, đồng thời bảo toàn thông tin phản hồi, tính nhất quán của luồng xử lý và độ tin cậy khi tích hợp dịch vụ trong môi trường thực tế.

