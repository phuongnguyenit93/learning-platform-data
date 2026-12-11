# retrieve, onStatus và WebClientResponseException

## 1. Vì sao xử lý phản hồi là trách nhiệm trọng tâm của WebClient?

Trong chương **Spring WebClient** thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một client gọi dịch vụ ngoài không chỉ cần gửi URI, method, header và body đúng. Khi phản hồi đến, ứng dụng còn phải phân biệt:

- Dịch vụ trả thành công ở tầng HTTP nhưng nghiệp vụ đang chờ hoặc bị từ chối.
- Dịch vụ trả `404` vì tài nguyên không tồn tại, có thể là kết quả hợp lệ của một phép tra cứu.
- Dịch vụ trả `429` kèm thời điểm có thể thử lại.
- Dịch vụ trả `422` cùng mã lỗi nghiệp vụ, cần ánh xạ thành lỗi có cấu trúc.
- Dịch vụ trả `503` với HTML thay vì JSON, không nên cố ép giải mã thành DTO thành công.
- DNS, TCP, TLS hoặc timeout thất bại **trước khi nhận được HTTP response hoàn chỉnh**.
- Server trả `200` nhưng JSON không thể giải mã hoặc thiếu trường bắt buộc.

Một client đáng tin cậy cần phân loại những trường hợp này **mà không chặn event loop**, không giữ vô hạn response body, không làm lộ token/PII và không retry thao tác có side effect một cách mù quáng.

Bài tập trung vào ba khái niệm có liên hệ chặt chẽ:

1. `retrieve()` — khai báo cách lấy response body hoặc status/headers ở API mức cao.
2. `onStatus(...)` — tùy biến cách biến HTTP status thành tín hiệu lỗi trong reactive pipeline.
3. `WebClientResponseException` — ngoại lệ mang HTTP status, headers và một số thông tin phản hồi khi response bị coi là lỗi.

Các ví dụ sử dụng **Java 17+**, Reactor `Mono`/`Flux` và Spring Framework **6.1/6.2**. Với Spring 5.x hoặc 7.x, hãy kiểm tra chữ ký API ở phiên bản thực tế, đặc biệt các thay đổi từ `HttpStatus` sang `HttpStatusCode`.

## 2. Vòng đời một lời gọi WebClient trong Reactor

`WebClient` là HTTP client dạng reactive, không tự thực hiện request ngay khi xây chuỗi phương thức. Thông thường request bắt đầu khi một subscriber đăng ký vào `Mono` hoặc `Flux` được tạo.

~~~mermaid
flowchart TD
    A["WebClient.get / post"] --> B["URI, header, body"]
    B --> C["retrieve() tạo ResponseSpec"]
    C --> D["onStatus handlers hoặc mặc định"]
    D --> E["bodyToMono / bodyToFlux / toEntity"]
    E --> F["Reactive publisher: chưa nhất thiết đi mạng"]
    F --> G["subscribe"]
    G --> H["DNS, connect, TLS, HTTP exchange"]
    H --> I{"Có HTTP response?"}
    I -- "Không" --> J["Transport exception: WebClientRequestException, timeout..."]
    I -- "Có" --> K{"Status có bị coi là lỗi?"}
    K -- "Có" --> L["WebClientResponseException hoặc custom exception"]
    K -- "Không" --> M["Decode body / ResponseEntity"]
    M --> N{"Decode và contract hợp lệ?"}
    N -- "Có" --> O["onNext + onComplete / Mono.empty"]
    N -- "Không" --> P["Decoding/contract error"]
    J --> Q["onError"]
    L --> Q
    P --> Q
~~~

Ba tín hiệu chính của Reactor:

| Tín hiệu | Ý nghĩa | Tác động tới caller |
| --- | --- | --- |
| `onNext(value)` | Có giá trị được phát ra | Với `Mono`, tối đa một giá trị |
| `onComplete()` | Luồng kết thúc bình thường | Có thể kết thúc mà không phát giá trị |
| `onError(error)` | Luồng kết thúc bởi lỗi | Error handler phải xử lý hoặc truyền tiếp |

**Không nhầm `Mono.empty()` với HTTP `404`.** Một `Mono` không có phần tử có thể đến từ `204 No Content`, body rỗng hoặc logic `onErrorResume` cố tình bỏ qua một lỗi. Chỉ hợp đồng API mới quyết định một trường hợp vắng dữ liệu là kết quả nghiệp vụ nào.

### 2.1. Một lời gọi GET tối thiểu

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

record Item(String sku, String name) {}

Mono<Item> itemMono = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(Item.class);
~~~

Ở đây `itemMono` là pipeline mô tả thao tác. Trong một ứng dụng WebFlux, thường **trả `Mono` hoặc tiếp tục ghép operator**, để framework subscribe và gửi response cho caller. Nếu dùng `block()` trong event loop, toàn bộ luồng có thể bị nghẽn; chỉ block ở ranh giới đồng bộ có chủ đích và đã đánh giá thread model.

### 2.2. Lấy status/headers cùng body bằng toEntity

~~~java
import org.springframework.http.ResponseEntity;

Mono<ResponseEntity<Item>> entityMono = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .toEntity(Item.class);
~~~

`ResponseEntity` giữ status, headers và body. Nó phù hợp khi caller cần `ETag`, request ID hoặc status thành công. **Nhưng mặc định `retrieve()` vẫn áp quy tắc lỗi HTTP từ status 400 trở lên**: `toEntity(Item.class)` không phải cách để “nhận mọi response 4xx như dữ liệu bình thường”.

Nếu endpoint chỉ quan tâm status/headers khi thành công và không cần body, có thể dùng `toBodilessEntity()`; việc này không làm `4xx/5xx` tự trở thành kết quả thành công.

## 3. Hành vi mặc định của retrieve()

Khi không đăng ký handler phù hợp, `retrieve()` thường biến HTTP status **từ 400 trở lên** thành tín hiệu lỗi với `WebClientResponseException` thông qua cơ chế tạo exception từ response.

~~~java
Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "missing")
        .retrieve()
        .bodyToMono(Item.class);

// Nếu server trả 404, subscriber thường nhận WebClientResponseException.NotFound.
~~~

| HTTP phản hồi | Hành vi mặc định của retrieve | Điều caller cần biết |
| --- | --- | --- |
| `200 OK` có JSON hợp lệ | Decode `Item` và phát giá trị | Vẫn kiểm tra ràng buộc nghiệp vụ |
| `204 No Content` | `bodyToMono(Item.class)` thường hoàn tất rỗng | Không tự biến thành `Item(null, null)` |
| `202 Accepted` | Decode body nếu có | Có thể chỉ mới tiếp nhận công việc |
| `301/302/307/308` | Không mặc định được coi là status lỗi bởi `retrieve` | Redirect tự động phụ thuộc HTTP connector; không suy đoán |
| `400 Bad Request` | `WebClientResponseException` | Dữ liệu/hợp đồng cần được kiểm tra |
| `401/403` | `WebClientResponseException` với status tương ứng | Xác thực hoặc phân quyền; không log token |
| `404 Not Found` | Thường là `WebClientResponseException.NotFound` | Có thể map thành vắng tài nguyên nếu API định nghĩa |
| `409 Conflict` | HTTP error signal | Có thể do idempotency/xung đột |
| `422 Unprocessable Content` | HTTP error signal | Có thể có business code trong error body |
| `429 Too Many Requests` | `WebClientResponseException.TooManyRequests` | Xét `Retry-After`, deadline và idempotency |
| `500/502/503/504` | HTTP error signal | Có response HTTP, khác lỗi TCP/TLS |
| `200` với JSON không parse được | Decode/codec error | Không gán thành HTTP `500` giả |

**Phân biệt quan trọng:** `retrieve()` không tự quyết định retry, không tự hiểu mã nghiệp vụ trong JSON và không bảo đảm mọi HTTP 2xx là “nghiệp vụ thành công”. Nó cung cấp quy tắc status mặc định và cách giải mã response.

### 3.1. Khác biệt giữa lỗi HTTP và lỗi truyền thông

Nếu DNS không phân giải được, TLS handshake thất bại hoặc kết nối bị từ chối, **không có HTTP status để đọc**. Với `WebClient`, một nhóm lỗi request/transport thường xuất hiện dưới dạng `WebClientRequestException` với cause cụ thể; timeout có thể được biểu diễn khác nhau tùy Reactor Netty, timeout operator và connector.

Do đó không viết:

~~~java
// Cách làm sai: mọi lỗi đều bị coi là HTTP 500.
.onErrorMap(error -> new IllegalStateException("HTTP 500", error))
~~~

Lỗi `400/500` là **status có response**; lỗi `UnknownHostException`/`ConnectException`/SSL là **transport**. Việc tạo status giả sẽ làm sai logic retry, metric, chẩn đoán và thông báo lỗi.

## 4. WebClientResponseException chứa những gì?

`WebClientResponseException` là ngoại lệ do Spring WebClient dùng để biểu diễn một HTTP response bị coi là lỗi. Các thông tin thường có:

- `getStatusCode()`: mã HTTP qua `HttpStatusCode` trong Spring 6.x.
- `getHeaders()`: các response headers có sẵn.
- `getResponseBodyAsByteArray()` và `getResponseBodyAsString()`: body lỗi đã được giữ lại nếu có.
- `getRequest()`: request liên quan khi ngoại lệ có thông tin đó.
- Các subtype theo status thông dụng, chẳng hạn `NotFound`, `TooManyRequests`, `InternalServerError`, `ServiceUnavailable`.

Ví dụ phân loại:

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .doOnError(WebClientResponseException.class, ex -> {
            int status = ex.getStatusCode().value();
            // Log status và operation, không ghi body/header nhạy cảm.
            System.out.println("Catalog HTTP status=" + status);
        });
~~~

`doOnError(...)` là toán tử **quan sát side effect**, không nuốt ngoại lệ. Sau đoạn này, lỗi vẫn đi xuống subscriber. Nếu cần chuyển lỗi thành kết quả hoặc exception khác, dùng `onErrorResume(...)` hoặc `onErrorMap(...)` có điều kiện.

### 4.1. Không log raw exception/body theo mặc định

Mặc dù có ích khi chẩn đoán, body trong `WebClientResponseException` có thể chứa số tài khoản, email, session ID, URL có token hoặc HTML do gateway phản chiếu request. Message của exception và headers cũng có thể chứa dữ liệu nhạy cảm.

Dùng một allowlist dữ liệu chẩn đoán, ví dụ:

| Trường | Cách giữ an toàn |
| --- | --- |
| `dependency` | Tên logic cấu hình sẵn như `catalog-provider` |
| `operation` | `getItem`, không lấy nguyên URI |
| `routeTemplate` | `/v1/items/{sku}` thay vì SKU thực |
| `httpStatus` | Số nguyên khi có response |
| `requestId` | Chỉ lấy header được phép và giới hạn độ dài |
| `retryAfter` | Parse theo hợp đồng, giới hạn giá trị |
| `elapsedMillis` / `attempt` | Số đo với nhãn ít biến động |
| `failureKind` | HTTP_STATUS, TRANSPORT, TIMEOUT, DECODE, CONTRACT |
| `cause` | Giữ nội bộ, kiểm soát việc xuất stack trace |

Không copy toàn bộ `getHeaders()`, response body hay `Throwable.toString()` vào structured logging hoặc error response gửi về phía người dùng.

### 4.2. Giới hạn bộ đệm khi tạo exception

Mặc định error handler của `retrieve()` có thể giữ dữ liệu response để tạo `WebClientResponseException`. Nếu gateway trả body HTML rất lớn, việc đọc và buffer body có thể vượt ngân sách bộ nhớ/codec.

Một cách cấu hình decoder buffer trong Spring WebClient:

~~~java
WebClient boundedClient = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(16 * 1024))
        .build();
~~~

Giới hạn trên áp cho các thao tác decode/buffer liên quan đến codec, **không phải giới hạn tổng byte HTTP truyền trên mạng**. Khi response lỗi vượt giới hạn, ứng dụng có thể nhận lỗi về data buffer hoặc decode thay vì exception HTTP “đẹp” như kỳ vọng; phải test trường hợp error body lớn theo phiên bản Spring/connector thực tế.

Nếu một API thường trả error body lớn, cân nhắc `onStatus` ánh xạ **chỉ từ status và các header allowlist** mà không buffer toàn bộ body. Nếu cần business code trong JSON lỗi, chỉ decode khi content type, kích thước và schema hợp lệ; có chính sách fallback an toàn khi parse thất bại.

## 5. onStatus: ánh xạ status thành lỗi có ý nghĩa

Chữ ký chính trên Spring 6.x:

~~~java
ResponseSpec onStatus(
        Predicate<HttpStatusCode> statusPredicate,
        Function<ClientResponse, Mono<? extends Throwable>> exceptionFunction);
~~~

`onStatus` nhận:

1. Một predicate xác định status nào cần xử lý.
2. Một hàm từ `ClientResponse` sang `Mono<? extends Throwable>` để tạo lỗi được phát cho subscriber.

Các handler được kiểm tra theo thứ tự đã đăng ký; handler phù hợp trước có thể quyết định kết quả, vì vậy đặt rule cụ thể trước rule rộng.

Ví dụ cho catalog:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class CatalogWebClient {
    public record Item(String sku, String name) {}

    public static final class ItemMissingException
            extends RuntimeException {
        public ItemMissingException() {
            super("Catalog item not found");
        }
    }

    public static final class CatalogUnavailableException
            extends RuntimeException {
        private final int httpStatus;
        public CatalogUnavailableException(int httpStatus) {
            super("Catalog upstream unavailable");
            this.httpStatus = httpStatus;
        }
        public int httpStatus() {
            return httpStatus;
        }
    }

    private final WebClient client;

    public CatalogWebClient(WebClient client) {
        this.client = client;
    }

    public Mono<Item> getItem(String sku) {
        return client.get()
                .uri("/v1/items/{sku}", sku)
                .retrieve()
                .onStatus(
                        status -> status.value() == 404,
                        response -> Mono.just(
                                new ItemMissingException()))
                .onStatus(
                        HttpStatusCode::is5xxServerError,
                        response -> Mono.just(
                                new CatalogUnavailableException(
                                        response.statusCode().value())))
                .bodyToMono(Item.class);
    }
}
~~~

Tại đây:

- `404` được ánh xạ thành exception domain `ItemMissingException`, không giữ SKU người dùng trong exception message.
- `5xx` được chuyển thành `CatalogUnavailableException` mang status.
- `429` và các `4xx` khác không khớp hai handler, nên đi qua cơ chế mặc định và thường tạo `WebClientResponseException`.
- Việc tạo exception trực tiếp từ status **không cần nạp body lỗi vào một String**.
- Tùy vào cách xử lý body của framework, response lỗi không còn được đọc để trả `Item`; cần xác minh resource release trong kiểm thử.

### 5.1. Khi cần đọc mã lỗi nghiệp vụ từ JSON

Ví dụ partner trả:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"QUOTA_EXCEEDED","message":"Account 123... reached limit"}
~~~

Giả sử contract định nghĩa `code` là máy đọc được và `message` có thể chứa thông tin cá nhân, hãy chỉ trích xuất `code`:

~~~java
record PartnerError(String code, String message) {}

static String safeCode(String value) {
    if (value == null || !value.matches("[A-Z][A-Z0-9_]{0,47}")) {
        return "UNSPECIFIED";
    }
    return value;
}

Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .onStatus(
                status -> status.value() == 422,
                response -> response.bodyToMono(PartnerError.class)
                        .map(body -> (Throwable)
                                new PartnerRejectedException(
                                        safeCode(body.code())))
                        .switchIfEmpty(Mono.just(
                                new PartnerRejectedException("UNSPECIFIED"))))
        .bodyToMono(Item.class);
~~~

`PartnerRejectedException` là custom exception do ứng dụng định nghĩa. Đoạn code minh họa kỹ thuật trích xuất mã; muốn chạy độc lập phải định nghĩa class này và các biến `webClient`/`Item` như ở dự án.

**Điểm cần thêm cho production:** kiểm tra response `Content-Type` phù hợp với JSON, cấu hình giới hạn bộ đệm, xác thực code theo danh sách API cho phép, xử lý body lỗi không phải JSON hoặc vượt giới hạn. Nếu parser thất bại bên trong `onStatus`, hãy giữ status ở exception của adapter và không tự coi lỗi decode là lỗi DNS/transport. Không xuất `message` từ partner ra log hay response người dùng.

### 5.2. Sử dụng createException khi cần giữ lỗi HTTP gốc

Trong một số hệ thống, muốn giữ exception gốc của Spring làm `cause`:

~~~java
Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .onStatus(
                HttpStatusCode::is5xxServerError,
                response -> response.createException()
                        .map(ex -> new UpstreamCallException(
                                "Catalog failure",
                                response.statusCode().value(),
                                ex)))
        .bodyToMono(Item.class);
~~~

`UpstreamCallException` là kiểu custom do ứng dụng định nghĩa. Cách này cho phép giữ cause/response từ Spring, **nhưng có thể buffer error body** để tạo `WebClientResponseException`, nên không nên dùng một cách vô thức với response không tin cậy hoặc rất lớn.

Khi chỉ cần status + header request ID, tạo exception nhỏ theo allowlist thường thích hợp hơn. Khi cần điều tra sâu, giữ cause nội bộ với quyền truy cập và retention hợp lý; không tự động in toàn bộ stack trace và response body trong log chung.

## 6. onStatus trả Mono.empty(): có nghĩa chính xác là gì?

Một trường hợp đặc biệt:

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/raw/{id}", "17")
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                response -> Mono.empty())
        .bodyToMono(String.class);
~~~

Khi handler trả `Mono.empty()`, Spring **không biến status khớp thành lỗi theo handler đó** mà cho response tiếp tục qua nhánh decode bình thường. Nó **không có nghĩa bỏ qua response 404** và **không bảo đảm kết quả cuối là `Mono.empty()`**.

Nếu server trả `404` cùng body `{"error":"missing"}`, ví dụ trên vẫn có thể phát chuỗi JSON lỗi dưới dạng giá trị thành công! Nếu đổi `String.class` thành DTO nghiệp vụ, decoder có thể fail khi cố parse body lỗi như body thành công.

**Vì vậy không dùng `onStatus(..., response -> Mono.empty())` chỉ để biểu diễn “404 = không tìm thấy”.** Với `404` là sự vắng mặt hợp lệ, cân nhắc hai cách rõ ràng.

### 6.1. Cách 1: chuyển exception 404 thành Mono.empty sau decode

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<Item> itemOrEmpty = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                error -> Mono.empty());
~~~

Cách này có nghĩa rõ ràng: nếu server trả 404, không phát `Item`; nếu lỗi 500 hay DNS, tiếp tục báo lỗi. Tuy nhiên status 404 được Spring xử lý mặc định (có thể giữ body lỗi trong exception), nên cần xét ngân sách bộ đệm như phần trước.

### 6.2. Cách 2: exchangeToMono khi cần kiểm soát riêng từng status

~~~java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

Mono<Optional<Item>> maybeItem = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return Mono.just(Optional.empty());
            }
            if (response.statusCode().equals(HttpStatus.OK)) {
                return response.bodyToMono(Item.class)
                        .map(Optional::of);
            }
            return response.createException()
                    .flatMap(Mono::error);
        });
~~~

Với `exchangeToMono`, code tự kiểm soát status/việc decode, không dựa vào status handler của `retrieve`. Khi publisher trả từ callback hoàn tất, Spring kiểm tra và giải phóng phần response body chưa được tiêu thụ; nếu muốn đọc body, phải thực hiện **bên trong callback**.

Ưu điểm: bạn có thể thực sự coi `404` là vắng tài nguyên thay vì để decoder đọc error JSON. Nhược điểm: cần code đầy đủ cho các trạng thái còn lại và tự tuân thủ contract, nếu không có thể xử lý sai status.

### 6.3. Lựa chọn nào phù hợp?

| Nhu cầu | Cách tiếp cận |
| --- | --- |
| Hầu hết response 2xx bình thường; 4xx/5xx là lỗi | `retrieve().bodyToMono(...)` |
| Chỉ muốn đổi 404 hoặc 429 thành exception domain | `retrieve().onStatus(...)` |
| 404 nghĩa là không có dữ liệu | `onErrorResume(WebClientResponseException.NotFound.class, ...)` hoặc `exchangeToMono` |
| Phải trả các DTO khác nhau tùy status | `exchangeToMono` / `exchangeToFlux` |
| Muốn giữ status + headers của response thành công | `retrieve().toEntity(...)` |
| Chỉ cần status/headers, không cần body | `retrieve().toBodilessEntity()` |
| Muốn giữ trạng thái pending 202 và operation ID | Decode body theo hợp đồng rồi trả `Pending`, không tự suy ra completed |

## 7. onRawStatus, thứ tự handler và hành vi mặc định

Spring `WebClient.ResponseSpec` còn có `onRawStatus(IntPredicate, Function<...>)` cho trường hợp cần so khớp mã HTTP dạng số nguyên, kể cả status không có enum chuẩn tương ứng.

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/health")
        .retrieve()
        .onRawStatus(
                status -> status == 429,
                response -> Mono.just(
                        new IllegalStateException(
                                "Partner rate limited request")))
        .bodyToMono(String.class);
~~~

Khi có nhiều handler, **đăng ký quy tắc cụ thể trước quy tắc rộng**:

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/health")
        .retrieve()
        .onStatus(
                s -> s.value() == 429,
                r -> Mono.just(new RateLimitedException()))
        .onStatus(
                HttpStatusCode::is4xxClientError,
                r -> Mono.just(new PartnerClientErrorException(
                        r.statusCode().value())))
        .onStatus(
                HttpStatusCode::is5xxServerError,
                r -> Mono.just(new PartnerServerErrorException(
                        r.statusCode().value())))
        .bodyToMono(String.class);
~~~

`RateLimitedException`, `PartnerClientErrorException` và `PartnerServerErrorException` là custom classes dùng để minh họa. Nếu đặt handler `is4xxClientError` lên trước handler `429`, quy tắc rộng có thể giữ quyền xử lý 429; ứng dụng mất cơ hội phân loại rate limit riêng.

Một handler chỉ khớp 404 không thay thế cơ chế mặc định đối với 500. Nếu không có handler nào khớp một status lỗi, Spring vẫn dùng xử lý lỗi mặc định.

## 8. Phân loại lỗi trong reactive pipeline

Các ngoại lệ ở tầng adapter thường có các nhóm khác nhau:

| Nhóm lỗi | Dấu hiệu | Ví dụ | Hành động thường thấy |
| --- | --- | --- | --- |
| HTTP_STATUS | Có response HTTP và status lỗi | `WebClientResponseException` 404/429/503 | Xét contract, status, retry policy |
| TRANSPORT | Request không có response thành công | `WebClientRequestException`, cause DNS/TCP/TLS | Chẩn đoán nguyên nhân gốc, timeout/connect |
| TIMEOUT | Vượt ngân sách thời gian | Reactor `TimeoutException` hoặc lỗi từ connector | Trạng thái remote có thể chưa biết |
| DECODE | Body trả không thể giải mã | JSON sai, media type không hỗ trợ | Lỗi hợp đồng/format, không gán thành HTTP 500 |
| BUFFER_LIMIT | Body cần buffer vượt ngưỡng | `DataBufferLimitException` | Giới hạn body và chiến lược decode |
| CONTRACT | Decode được nhưng thiếu dữ liệu bắt buộc | `paymentId` trống trên response 200 | Lỗi hợp đồng response |
| BUSINESS_REJECTED | API báo từ chối nghiệp vụ | `DECLINED` trong response 200 | Trả kết quả nghiệp vụ, không retry như mạng |

Lỗi HTTP do `retrieve` có thể chứa status và body phản hồi; lỗi transport thường chỉ có request/cause, không tự có status. Nếu `HTTP 200` rồi parse DTO thất bại, hãy giữ status nếu adapter có context đo được, nhưng không gán nó thành `WebClientResponseException 500`.

### 8.1. onErrorMap chuyển sang exception adapter có cấu trúc

Một mô hình đơn giản:

~~~java
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<Item> result = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .onErrorMap(WebClientResponseException.class,
                ex -> new RemoteHttpFailure(
                        ex.getStatusCode().value(), ex))
        .onErrorMap(WebClientRequestException.class,
                ex -> new RemoteTransportFailure(ex));
~~~

`RemoteHttpFailure` và `RemoteTransportFailure` cần được định nghĩa ở adapter. Chúng nên giữ `cause`, loại lỗi và thông tin chẩn đoán **có giới hạn** (dependency, operation, route template, attempt, status khi có), thay vì copy raw response body.

Khi viết `onErrorMap(Throwable.class, ...)` quá rộng, bạn có thể bọc cả lỗi lập trình (ví dụ `NullPointerException` do bug của code) hoặc hủy của Reactor thành “network error”. Nên match các exception lớp cụ thể, giữ nguyên các lỗi chưa biết để chúng được quan sát đúng.

### 8.2. onErrorResume khôi phục có kiểm soát

Ví dụ `404` của API tra cứu biểu thị “không tìm thấy”, còn `503` phải là lỗi:

~~~java
Mono<Item> itemOrEmpty = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
~~~

**Không viết** `onErrorResume(error -> Mono.empty())` cho mọi lỗi. Nếu nuốt `503`, TLS error và decode failure, caller có thể nhầm hạ tầng bị hỏng với tài nguyên không tồn tại, dẫn tới dữ liệu sai.

Nếu cần fallback từ cache cục bộ sau lỗi 503, hãy giới hạn nó vào dữ liệu và tình huống nghiệp vụ chấp nhận stale data, đồng thời ghi nhận nguồn fallback trong kết quả và metrics. Không áp dụng tùy tiện cho thanh toán, tồn kho chính xác hay dữ liệu phân quyền.

## 9. Retry và giới hạn số lần gọi

`retryWhen(...)` của Reactor **resubscribe** nguồn khi lỗi và điều kiện retry khớp. Với HTTP call, điều đó thường tạo một lần gửi HTTP mới. Nếu chạy sau `bodyToMono`, lỗi có thể đến từ status, transport hoặc decode; cần lọc cẩn thận.

Ví dụ **chỉ dành cho GET an toàn theo hợp đồng**:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

static boolean retryableStatus(Throwable error) {
    if (!(error instanceof WebClientResponseException ex)) {
        return false;
    }
    int status = ex.getStatusCode().value();
    return status == 429 || status == 502
            || status == 503 || status == 504;
}

Mono<Item> item = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .bodyToMono(Item.class)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .filter(ExampleClass::retryableStatus)
                        .onRetryExhaustedThrow(
                                (spec, signal) -> signal.failure()))
        .timeout(Duration.ofSeconds(5));
~~~

`ExampleClass` là lớp chứa phương thức `retryableStatus` minh họa. Trong code thực tế, dùng tên class của bạn hoặc viết predicate inline. Với `Retry.backoff(2, ...)`, giá trị `2` là **tối đa hai lần retry**, tức tối đa ba attempts nếu liên tục lỗi và còn deadline.

**Cảnh báo:**

- `Retry-After` của server có thể yêu cầu chờ khác backoff; cần parse và tôn trọng trong khả năng deadline.
- `timeout(5s)` ở **sau** `retryWhen` giới hạn thời gian của cả pipeline phía trước theo ngữ nghĩa của Reactor; không phải thay thế hoàn toàn connect/read/write timeout của transport.
- Một request body stream chỉ đọc một lần có thể không phát lại được khi resubscribe.
- Với `POST` tạo đơn hoặc thanh toán, chỉ retry khi API hỗ trợ idempotency key/operation ID hoặc cơ chế đối soát. Timeout không chứng minh server chưa nhận request.
- Không retry mặc định các lỗi `400`, `401`, `403`, `404`, `422` hoặc parse JSON sai.
- Một số connector có recovery nội bộ và redirect, nên **số attempt do ứng dụng đếm có thể khác số network exchange thực tế**.

### 9.1. Cancel và trạng thái kết quả chưa xác định

Trong reactive HTTP client, một caller có thể cancel subscription do deadline hoặc do downstream không còn cần kết quả. Cancel thường yêu cầu transport dừng công việc đang chạy nhưng **không rollback side effect phía server**.

Với `POST /payments`:

~~~mermaid
sequenceDiagram
    participant C as WebClient
    participant S as Payment API
    C->>S: POST /payments (Idempotency-Key: op-123)
    Note over S: Server có thể đã ghi thanh toán
    S--xC: Response mất hoặc caller cancel
    Note over C: Outcome từ xa chưa xác định
    C->>S: Tra cứu operation op-123
    S-->>C: Đã hoàn tất hoặc chưa tạo
    Note over C: Chỉ retry theo hợp đồng idempotency
~~~

Đây là **bất định về kết quả từ xa**. Adapter nên giữ một trạng thái như `UNKNOWN` nếu server có thể đã xử lý; không chuyển thẳng sang `FAILED` rồi gửi lại với key mới.

## 10. onStatus và tiêu thụ response body: tránh rò rỉ và vượt bộ nhớ

HTTP response body liên quan trực tiếp đến kết nối và bộ đệm. Khi dùng `retrieve().bodyToMono(...)` hoặc `bodyToFlux(...)`, Spring và codec quản lý việc tiêu thụ response trong pipeline. Khi viết handler tùy biến, phải hiểu ai sẽ decode hoặc release body.

### 10.1. Các mô hình quản lý body

| Cách xử lý | Điều xảy ra | Lưu ý |
| --- | --- | --- |
| `retrieve().bodyToMono(Dto.class)` | Decode body theo codec | 4xx/5xx mặc định thành lỗi; vẫn cần limit decode |
| `onStatus(..., response -> Mono.just(ex))` | Ánh xạ lỗi từ status/header | Tránh buffer raw body; framework cần release body chưa dùng |
| `onStatus(..., response -> response.bodyToMono(ErrorDto.class)...)` | Decode error body rồi tạo Throwable | Bảo đảm giới hạn body, schema/charset và fallback |
| `onStatus(..., response -> Mono.empty())` | Bỏ việc coi status là lỗi, tiếp tục decode response | Không tự biến 404 thành Mono rỗng |
| `exchangeToMono(...)` | Callback kiểm soát cách xử lý từng status | Body chưa tiêu thụ được Spring kiểm tra/release khi publisher callback hoàn tất |
| `bodyToFlux(DataBuffer.class)` | Truy cập buffer mức thấp | Cần tuân thủ ownership/release của `DataBuffer`; tránh rò rỉ pooled buffers |

Không dùng API cũ `exchange()` nếu không có lý do tương thích và kế hoạch quản lý body. Spring khuyến nghị `exchangeToMono`/`exchangeToFlux` cho các trường hợp cần điều khiển sâu nhằm giảm nguy cơ response body không được release.

### 10.2. Không giữ JSON lỗi vô hạn

Giả sử gateway trả HTTP `500` với 10 MB HTML. Nếu dùng:

~~~java
.onStatus(HttpStatusCode::is5xxServerError,
        response -> response.bodyToMono(String.class)
                .map(html -> new IllegalStateException(html)))
~~~

ứng dụng vừa tiêu tốn bộ nhớ vừa có nguy cơ làm lộ URL/secret. Thay vào đó, thường chỉ cần status + một request ID header đã được kiểm tra:

~~~java
static String safeRequestId(String raw) {
    return raw != null && raw.matches("[A-Za-z0-9._:-]{1,96}")
            ? raw : null;
}

Mono<Item> safe = webClient.get()
        .uri("/v1/items/{sku}", "SKU-17")
        .retrieve()
        .onStatus(HttpStatusCode::is5xxServerError, response -> {
            int status = response.statusCode().value();
            String requestId = safeRequestId(
                    response.headers().asHttpHeaders()
                            .getFirst("X-Request-ID"));
            return Mono.just(
                    new RemoteServiceException(status, requestId));
        })
        .bodyToMono(Item.class);
~~~

`RemoteServiceException` là custom exception chứa hai trường giới hạn và message an toàn. Không lưu `response.headers().asHttpHeaders()` nguyên bộ và không ghi body HTML vào log. Khi cần parse business code, hãy kiểm tra `Content-Type` và ngân sách kích thước bằng cấu hình codec/thao tác đọc có giới hạn.

## 11. Khi nào dùng exchangeToMono thay cho retrieve?

`retrieve()` là lựa chọn mặc định dễ hiểu nếu phần lớn status 2xx cần decode thành một loại DTO và những status lỗi cần ánh xạ thành exception. `exchangeToMono()` phù hợp nếu mỗi status dẫn tới một **kiểu kết quả khác**, hoặc cần quyết định dựa trên header/status trước khi đọc body.

Ví dụ endpoint tạo tác vụ trả `201 Created` hoặc `202 Accepted`:

~~~java
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

sealed interface SubmissionResult
        permits Completed, Pending {}

record Completed(String id) implements SubmissionResult {}
record Pending(String operationId) implements SubmissionResult {}

record CreatedPayload(String id) {}
record AcceptedPayload(String operationId) {}

Mono<SubmissionResult> submission =
        webClient.post()
                .uri("/v1/imports")
                .bodyValue(new ImportCommand("batch-17"))
                .exchangeToMono(response -> {
                    if (response.statusCode().equals(HttpStatus.CREATED)) {
                        return response.bodyToMono(CreatedPayload.class)
                                .map(payload -> (SubmissionResult)
                                        new Completed(payload.id()));
                    }
                    if (response.statusCode().equals(HttpStatus.ACCEPTED)) {
                        return response.bodyToMono(AcceptedPayload.class)
                                .map(payload -> (SubmissionResult)
                                        new Pending(payload.operationId()));
                    }
                    return response.createException().flatMap(Mono::error);
                });
~~~

`ImportCommand` là DTO minh họa cần được định nghĩa theo API thực tế. Response `202` được ánh xạ thành `Pending`, không thành `Completed`. `exchangeToMono` không tự thực hiện default `retrieve` error handler; code phải có nhánh rõ cho status không hỗ trợ.

**Lưu ý về resource release:** sau khi `Mono`/`Flux` do callback trả về hoàn tất, Spring kiểm tra và release body chưa được tiêu thụ. Nếu cần giải mã response, hãy thực hiện bên trong callback; không giữ một `ClientResponse` rồi decode ngoài lifecycle.

## 12. Quan sát và bảo mật khi ánh xạ response

Trong ứng dụng tích hợp dịch vụ, log/metrics nên phân biệt **HTTP status, lỗi connector, lỗi decode và kết quả nghiệp vụ**.

~~~json
{
  "dependency": "catalog-provider",
  "operation": "getItem",
  "method": "GET",
  "routeTemplate": "/v1/items/{sku}",
  "httpStatus": 429,
  "failureKind": "HTTP_STATUS",
  "attempt": 2,
  "elapsedMillis": 381,
  "providerRequestId": "req_8fa2",
  "businessOutcome": "NOT_DETERMINED"
}
~~~

Đây là ví dụ dữ liệu đã chọn lọc. Các trường được lấy từ header ngoài phải được validate; không dùng user ID, full URL/query, exception message hay request ID duy nhất cho từng request làm nhãn metric có cardinality cao.

### 12.1. Các mức lỗi nên phân biệt

| Mức | Ví dụ | Nơi phân loại |
| --- | --- | --- |
| Lỗi HTTP | 404, 429, 503 | `onStatus` hoặc `WebClientResponseException` |
| Lỗi mạng | DNS, connect reset, TLS | `WebClientRequestException` và cause chain |
| Lỗi codec | JSON không hợp lệ, content type khác contract | Decoder, `onErrorMap` cho lỗi phù hợp |
| Lỗi hợp đồng | Response 200 thiếu `operationId` | Validation sau decode |
| Lỗi nghiệp vụ | Status `DECLINED` trong body 200 | Adapter/Domain layer |
| Kết quả chưa xác định | Timeout sau POST | Orchestration và đối soát |

### 12.2. MDC và context reactive

Trong reactive pipeline, một tác vụ có thể chạy qua nhiều thread. Không mặc định các giá trị lưu trong `ThreadLocal` hoặc MDC sẽ tự hiện diện ở tất cả operator/luồng khi chưa cấu hình context propagation. Dùng Reactor `Context`, Micrometer Observation/Tracing và cơ chế tích hợp phù hợp để truyền correlation/trace ID mà không phụ thuộc thread identity.

Không gắn toàn bộ auth token, cookie hay body nhạy cảm vào Reactor Context vì chúng có thể bị các component/logging hook khác đọc ngoài ý muốn. Chỉ giữ metadata cần thiết, với scope rõ.

## 13. Kiểm thử retrieve/onStatus theo từng lớp

Bộ test cần xác minh cả **tín hiệu Reactor** lẫn **số HTTP request thực tế**, thay vì chỉ assert exception message.

### 13.1. Ma trận kiểm thử cơ bản

| Test case | Phản hồi / lỗi giả lập | Kỳ vọng |
| --- | --- | --- |
| HTTP 200 JSON hợp lệ | `{"sku":"SKU-17","name":"Demo"}` | `Mono<Item>` phát một DTO và complete |
| HTTP 204 không body | `204 No Content` | `bodyToMono` hoàn tất rỗng |
| HTTP 202 pending | JSON operation ID | Trả `Pending`, không `Completed` |
| HTTP 404 mặc định | `404` + JSON lỗi | `WebClientResponseException.NotFound` |
| HTTP 404 ánh xạ custom | `onStatus(404, ...)` | Lỗi domain đúng loại, không nuốt 500 |
| HTTP 404 như vắng mặt | `onErrorResume(NotFound.class,...)` | `Mono.empty()`, không decode error body thành DTO |
| `onStatus(404, Mono.empty())` | `404` có error JSON | Decoder vẫn xử lý body; test ngăn hiểu nhầm là Mono rỗng |
| HTTP 422 có code hợp lệ | ErrorDto đúng schema | Custom exception giữ code, bỏ PII message |
| HTTP 422 body không phải JSON | HTML hoặc JSON sai | Phân loại lỗi decode/fallback an toàn, không log raw body |
| HTTP 429 | `Retry-After: 3` | Nhận status/rate limit và xác định điều kiện retry |
| HTTP 500/503 | Body lỗi nhỏ | Phân loại đúng HTTP status, có/không custom exception |
| HTTP 500 body lớn | > configured buffer budget | Không buffer vô hạn, xử lý lỗi giới hạn body |
| Kết nối bị từ chối | Không có HTTP response | `WebClientRequestException` hoặc lỗi transport, status null |
| DNS lỗi | Host không resolve | Phân loại DNS/transport, status null |
| TLS handshake lỗi | Chứng chỉ không tin cậy | Không map thành HTTP 500 giả |
| Timeout trước response | Delay > deadline | Phân loại timeout, không kết luận remote chưa commit |
| HTTP 200 JSON hỏng | Body không parse được | Decode/contract error, không coi là HTTP 500 |
| RetryWhen sau HTTP 503 | Server trả 503 liên tục | Số attempts giới hạn đúng, giữ deadline |
| POST nhận đủ rồi mất response | Server lưu side effect rồi reset | Không retry mù; có idempotency/đối soát |
| Downstream cancel | Subscriber hủy | Cleanup và kết quả unknown được xét riêng |

### 13.2. Test pipeline với StepVerifier

Một test có thể xác minh mã `404` được ánh xạ thành custom exception:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void mapsNotFoundToDomainError() {
    // fakeWebClient được cấu hình với mock server trả HTTP 404.
    CatalogWebClient gateway = new CatalogWebClient(fakeWebClient);

    StepVerifier.create(gateway.getItem("missing-sku"))
            .expectError(CatalogWebClient.ItemMissingException.class)
            .verify();
}
~~~

Đoạn trên giả định `fakeWebClient` là một fixture được dựng trong lớp test. Để chạy test cần cung cấp WebClient dùng `MockWebServer`, WireMock hoặc mock `ExchangeFunction` phù hợp; không nên khởi tạo một WebClient trỏ ra Internet thật trong unit test.

Với test 429 và retry, mock server cần ghi số request nhận được để kiểm tra pipeline có tối đa bao nhiêu lần gọi. `StepVerifier` chỉ nhìn output reactive, không tự chứng minh số HTTP exchanges trong transport.

### 13.3. Kiểm tra tài nguyên và bộ nhớ

Khi response body lớn, cần test cả giới hạn decode và cleanup:

- Server trả `503` với HTML nhiều MB, adapter chỉ giữ status và ID an toàn.
- Trả JSON lỗi quá dài, bảo đảm parser không cấp phát vô hạn.
- Cancel `Flux<DataBuffer>` giữa chừng, xác minh pooled buffer/connection được release.
- Giả lập response headers đến rồi body đứng yên, timeout của connector và operator hoạt động.
- Nếu dùng `exchangeToMono`, không giữ `ClientResponse` ra khỏi callback rồi dùng muộn.
- Kiểm tra log thử nghiệm **không có token, cookie, PII hay raw body**.

## 14. Tình huống thực hành tổng hợp

Một hệ thống đặt lịch tích hợp với API đối tác có ba endpoint:

1. `GET /slots/{id}`: trả `200` với dữ liệu slot hoặc `404` nếu không tồn tại.
2. `POST /reservations`: trả `201` nếu đặt thành công, `202` nếu đang xử lý, `422` với mã `NO_CAPACITY` nếu hết chỗ.
3. `GET /operations/{operationId}`: tra cứu kết quả khi POST timeout hoặc trả 202.

Nhiệm vụ:

- Dùng `retrieve().bodyToMono(Slot.class)` cho GET; ánh xạ 404 thành kết quả vắng mặt rõ ràng.
- Dùng `onStatus` để chuyển `422` thành exception nghiệp vụ chứa mã `NO_CAPACITY` mà không log message thô.
- Dùng `exchangeToMono` cho POST nếu muốn trả các kiểu `Completed`/`Pending` khác nhau dựa trên `201/202`.
- Phân biệt HTTP `429`, `503` với `WebClientRequestException` do DNS hoặc TLS.
- Đặt connect/response/call deadline hợp lý ở transport và Reactor; timeout không được tự chuyển thành “đặt lịch thất bại”.
- Khi POST có thể đã được server xử lý trước timeout, tra cứu operation ID hoặc dùng idempotency key theo contract.
- Viết test cho `200/201/202/404/422/429/503`, JSON sai, body lỗi lớn, socket reset và retry count.
- Ghi structured telemetry có dependency, route template, HTTP status, failure kind, attempt và business outcome, nhưng không có token, số điện thoại hoặc payload người dùng.

**Tiêu chí đạt:** các status được ánh xạ đúng semantics, lỗi transport khác lỗi HTTP, dữ liệu nhạy cảm được bảo vệ, retry có giới hạn và kết quả chưa xác định được xử lý qua cơ chế đối soát.

## 15. Checklist khi triển khai

1. Có phân biệt `retrieve()` mặc định biến response từ `400` trở lên thành lỗi, còn `2xx` cần decode và validate riêng không?
2. `onStatus` có predicate cụ thể và thứ tự handler đúng chưa?
3. Handler trả `Mono.empty()` có được hiểu chính xác là **suppress error mapping**, không phải bỏ response?
4. Với 404 hợp lệ, đã chọn `onErrorResume(NotFound.class,...)` hay `exchangeToMono` thay vì decode error JSON như success DTO chưa?
5. `WebClientResponseException` có được giới hạn việc ghi body/header/message không?
6. Lỗi transport/DNS/TLS có được phân biệt với status HTTP có response không?
7. Lỗi giải mã JSON trên HTTP 200 có được phân loại là decode/contract thay vì gán HTTP 500 không?
8. Body lỗi lớn và `DataBufferLimitException` đã có test chưa?
9. `exchangeToMono` có consume/release body đúng lifecycle không?
10. `retryWhen` có filter status, deadline, backoff và giới hạn attempts rõ chưa?
11. Với POST side effect, có idempotency key hoặc cách tra cứu kết quả trước khi retry không?
12. Reactor Context/tracing có giữ correlation ID qua thread hop mà không lộ secret không?
13. Các bài test có đo cả số network exchanges và trạng thái nghiệp vụ không?

## 16. Tài liệu tham khảo

- [Spring Framework — WebClient retrieve](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): quy tắc mặc định 4xx/5xx và sử dụng `onStatus`.
- [Spring Framework 6.2 — WebClient.ResponseSpec API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.ResponseSpec.html): chữ ký `onStatus`, `onRawStatus`, `bodyToMono`, `toEntity` và semantics của `Mono.empty()`.
- [Spring Framework — WebClient exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono`, `exchangeToFlux` và release body.
- [Spring Framework — WebClient configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): cấu hình connector, codec và client.
- [Project Reactor — error handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onErrorResume`, `onErrorMap`, `doOnError`.
- [Project Reactor — retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html#_retrying): retry signal và backoff.

## 17. Ghi nhớ

- `retrieve()` là API thuận tiện để trích xuất body/entity. Mặc định nó báo lỗi cho HTTP status từ 400 trở lên bằng `WebClientResponseException`; không tự suy ra kết quả nghiệp vụ từ status 2xx.
- `onStatus(predicate, handler)` cho phép chuyển status thành exception có cấu trúc. Handler cụ thể cần đặt trước handler rộng.
- `onStatus(..., response -> Mono.empty())` **không bỏ response**, mà chỉ bỏ việc map status đó thành lỗi; body vẫn đi qua decoder bình thường.
- `WebClientResponseException` chứa status/headers/body lỗi có thể hữu ích nhưng nhạy cảm. Chỉ giữ dữ liệu chẩn đoán được kiểm tra và giới hạn.
- `WebClientRequestException` và lỗi DNS/TCP/TLS là lỗi transport, không phải HTTP status 500 giả. JSON sai ở HTTP 200 là lỗi decode/contract.
- `exchangeToMono` phù hợp khi cần điều khiển sâu theo status, giải mã body trong callback và để Spring release phần chưa được tiêu thụ.
- `retryWhen` có thể tạo thêm network requests. Chỉ retry khi phương thức, body và nghiệp vụ cho phép; timeout/cancel sau POST không chứng minh server chưa commit.
- Kiểm thử đồng thời status, error signal, body limit, resource release, số attempts và kết quả nghiệp vụ giúp HTTP client tích hợp tin cậy hơn.

Khi xác định rõ ranh giới giữa status HTTP, lỗi truyền thông, lỗi giải mã và từ chối nghiệp vụ, Spring WebClient sẽ trả về dữ liệu hoặc lỗi có nghĩa, đồng thời bảo đảm an toàn dữ liệu, khả năng quan sát và cơ chế phục hồi phù hợp với các tình huống mạng bất thường.

