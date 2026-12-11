# exchangeToMono, exchangeToFlux và giải phóng response body

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy phải gửi đúng URI, method, headers và body; biết phân biệt lỗi HTTP với lỗi kết nối, kiểm soát timeout/retry và không làm cạn connection pool khi một dịch vụ đối tác trả response chậm hoặc rất lớn. Với **Spring WebClient**, hai phương thức **`exchangeToMono`** và **`exchangeToFlux`** cho phép đọc **status, headers và body** của `ClientResponse` theo các nhánh xử lý tùy chỉnh, đồng thời đặt ra yêu cầu quan trọng về **vòng đời của response body**.

Bài thuộc chương **Spring WebClient**, dành cho Java 17+, Spring WebFlux 6.1+ và Reactor. Đây là bài về **xử lý phản hồi** chứ không chỉ là cách viết fluent API: từ `ClientResponse` đến DTO/`Flux`, khi nào cần `releaseBody()`, cách tránh giữ kết nối, và cách kiểm thử những nhánh **success, error, empty, streaming, cancellation**. Ví dụ URL `https://api.partner.example` chỉ là minh họa.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt `retrieve()` với `exchangeToMono()`, `exchangeToFlux()` và API `exchange()` cũ.
2. Giải thích vì sao callback của `exchangeToMono/Flux` phải **xử lý body trong publisher mà callback trả về**, thay vì chuyển nguyên `ClientResponse` cho code phía sau.
3. Chọn `bodyToMono(T.class)` cho một payload, `bodyToFlux(T.class)` cho nhiều phần tử, `releaseBody()` khi chủ ý không dùng body.
4. Phân loại **HTTP 2xx/3xx/4xx/5xx** và tạo exception có status khi cần bằng `ClientResponse.createException()`.
5. Hiểu khi nào body tự được giải phóng theo hợp đồng API, khi nào cần tự giải phóng `DataBuffer`, và tại sao “giải phóng” không nhất thiết đồng nghĩa connection được tái sử dụng ngay.
6. Dùng streaming/backpressure/cancellation đúng cách, tránh đưa toàn bộ response nhiều GB vào bộ nhớ.
7. Kiểm thử status, headers, body, error mapping, download/streaming và timeout bằng **MockWebServer + StepVerifier**.
8. Kết hợp observability, timeout, idempotency và retry để tránh rò rỉ connection hoặc tạo side effect trùng.

## 2. Từ request tới ClientResponse: đâu là ranh giới sở hữu?

Trong WebClient, người lập trình xây một pipeline reactive, còn HTTP exchange thường **chỉ bắt đầu khi có subscription**. `ClientResponse` đại diện cho response đang được xử lý: status, headers, cookies, cùng body còn ở dạng dữ liệu nhận qua mạng.

~~~mermaid
flowchart TD
    A["WebClient.get/post..."] --> B["exchangeToMono(fn) hoặc exchangeToFlux(fn)"]
    B --> C["Mono/Flux chưa được subscribe"]
    C --> D["Subscriber / StepVerifier / framework subscribe"]
    D --> E["HTTP request qua connector"]
    E --> F["ClientResponse: status + headers + body"]
    F --> G{"fn(response) chọn nhánh"}
    G --> H["bodyToMono: giải mã một payload"]
    G --> I["bodyToFlux: giải mã nhiều phần tử"]
    G --> J["releaseBody: không dùng body"]
    G --> K["createException: chuyển status lỗi"]
    H --> L["Publisher kết thúc và dọn response"]
    I --> L
    J --> L
    K --> L
~~~

**Điểm thiết kế:** callback không chỉ chọn kết quả Java; nó phải trả một **`Mono` hoặc `Flux` tiêu thụ hoặc xử lý response body** trong đúng vòng đời của response. Sau khi publisher trả về từ callback hoàn tất, WebClient kiểm tra phần body chưa được sử dụng và giải phóng nó để tránh rò rỉ tài nguyên. Vì vậy **không thể giữ `ClientResponse` và mong decode body ở một giai đoạn bất kỳ phía sau**.

### 2.1. Ba loại dữ liệu thường bị nhầm

| Thành phần | Đó là gì? | Có thể lưu lại bao lâu? |
| --- | --- | --- |
| **`ClientResponse`** | Trạng thái, headers và body stream của exchange | Chỉ xử lý trong vòng đời publisher của callback |
| **DTO/`String`/`byte[]`** | Dữ liệu đã được tiêu thụ/giải mã | Có thể truyền ra ngoài callback, theo giới hạn bộ nhớ |
| **`Flux<T>` từ `bodyToFlux`** | Pipeline nhận và giải mã body khi subscribe | Phải được nối trực tiếp vào publisher trả về, có lifecycle và cancellation rõ ràng |

Với các response nhỏ, một DTO là kết quả tự nhiên. Với danh sách rất lớn, có thể xử lý các phần tử **theo dòng**. Với `204 No Content` hoặc một nhánh chỉ cần status, response body có thể được bỏ qua nhưng vẫn phải được dọn đúng cách.

## 3. Phân biệt retrieve, exchangeToMono và exchangeToFlux

| API | Kiểu kết quả | Status handling mặc định | Phù hợp với |
| --- | --- | --- | --- |
| **`retrieve().bodyToMono(T.class)`** | `Mono<T>` | Mặc định 4xx/5xx tạo `WebClientResponseException` | API thường: muốn DTO thành công và xử lý lỗi chuẩn |
| **`retrieve().bodyToFlux(T.class)`** | `Flux<T>` | Mặc định 4xx/5xx tạo lỗi | Response có nhiều phần tử |
| **`exchangeToMono(response -> ...)`** | `Mono<T>` tùy callback | **Tự quyết định** dựa trên `response.statusCode()` | Cần 404→empty, nhiều dạng body, đọc headers/status theo contract |
| **`exchangeToFlux(response -> ...)`** | `Flux<T>` tùy callback | **Tự quyết định** dựa trên status | Streaming và cần nhánh riêng theo response code |
| **`exchange()`** cũ | `Mono<ClientResponse>` | Caller phải xử lý mọi nhánh | API cấp thấp cũ, dễ quên consume/release body; tránh trong mã mới |

`exchangeToMono` và `exchangeToFlux` được đưa vào để xử lý response linh hoạt hơn và giúp bảo đảm dọn body chưa dùng sau khi publisher do callback trả về kết thúc. Tuy nhiên, **không có nghĩa WebClient tự quyết định nghiệp vụ lỗi 404/503 trong callback**.

Ví dụ đơn giản bằng `retrieve()`:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

Mono<OrderView> order = client.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(OrderView.class);

// Chưa có HTTP exchange chỉ vì đã tạo biến order.
~~~

Nếu chỉ cần DTO và mặc định 4xx/5xx là lỗi, `retrieve()` ngắn hơn và thường đủ dùng. Không chuyển mọi lời gọi thành `exchangeToMono` nếu không có yêu cầu xử lý response tùy chỉnh.

## 4. exchangeToMono: đọc status rồi quyết định body

Giả sử API `GET /v1/orders/{id}` có hợp đồng:

- **200 OK:** JSON biểu diễn một đơn hàng.
- **204 No Content:** không có dữ liệu.
- **404 Not Found:** đơn hàng không tồn tại, nghiệp vụ có thể xem như không có kết quả.
- **429/503:** lỗi cần được truyền lên tầng chính sách retry.
- **Lỗi khác:** không giả định body là `OrderView`.

### 4.1. Ví dụ đầy đủ, nhánh thành công/không tồn tại/lỗi

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record OrderView(String id, String status) {}

public final class OrdersReader {
    private final WebClient webClient;

    public OrdersReader(WebClient webClient) {
        this.webClient = webClient;
    }

    // Mono.empty() biểu diễn trường hợp 204/404 theo contract.
    public Mono<OrderView> findById(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
            return Mono.error(
                    new IllegalArgumentException("Order ID không hợp lệ"));
        }

        return webClient.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> mapResponse(response));
    }

    private Mono<OrderView> mapResponse(ClientResponse response) {
        HttpStatusCode status = response.statusCode();

        if (status.value() == 404 || status.value() == 204) {
            // Không sử dụng body: giải phóng tường minh.
            return response.releaseBody().then(Mono.empty());
        }

        if (status.is2xxSuccessful()) {
            return response.bodyToMono(OrderView.class)
                    .switchIfEmpty(Mono.error(
                            new IllegalStateException(
                                    "2xx nhưng thiếu JSON body")));
        }

        // Chuyển status HTTP và error body thành exception có cấu trúc.
        return response.createException()
                .flatMap(error -> Mono.<OrderView>error(error));
    }
}
~~~

Lý do thiết kế:

1. **204/404:** `releaseBody()` thể hiện rõ việc chủ ý bỏ nội dung response. `Mono.empty()` phát ra không phần tử, chứ **không phải** một `OrderView` có trường null.
2. **2xx khác 204:** `bodyToMono(OrderView.class)` dùng codec/JSON decoder. Trong ví dụ, body rỗng bị xem là lỗi contract. Nếu API cho phép 200 body rỗng, sửa theo hợp đồng.
3. **Các status khác:** `createException()` tạo exception phù hợp với response HTTP (ví dụ `WebClientResponseException`), gồm status và một phần body/headers theo khả năng decode và giới hạn buffer.
4. Nếu JSON không hợp lệ, lỗi codec/deserialize đi theo tín hiệu `onError` của Mono; **không biến nó thành response 404**.
5. Không đọc body lỗi trước bằng `bodyToMono(String.class)` rồi gọi tiếp `createException()`: body vốn là stream cần được tiêu thụ theo một nhánh rõ ràng.

**Điểm khác retrieve:** nếu thay `exchangeToMono` bằng `retrieve().bodyToMono(OrderView.class)`, nhánh 404 mặc định đi tới error thay vì `Mono.empty()`; đó là khác biệt nghiệp vụ thật, không chỉ khác cú pháp.

### 4.2. Không lấy ClientResponse ra khỏi callback

Mẫu **không nên dùng**:

~~~java
// Sai về vòng đời body: ClientResponse bị đưa ra ngoài callback.
Mono<ClientResponse> lateResponse = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(Mono::just);

// Decode sau khi callback hoàn tất không được bảo đảm:
Mono<OrderView> unsafe = lateResponse.flatMap(
        resp -> resp.bodyToMono(OrderView.class));
~~~

Khi `exchangeToMono` hoàn tất publisher do callback trả về, body chưa được tiêu thụ có thể bị giải phóng. Hãy **giải mã hoặc chọn dữ liệu cần giữ trong callback**:

~~~java
Mono<OrderView> correct = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.<OrderView>error(error));
        });
~~~

Nếu cần giữ status và headers, hãy chuyển chúng thành **giá trị độc lập**, không giữ stream:

~~~java
record OrderResult(int status, String etag, OrderView order) {}

Mono<OrderResult> detail = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            int code = response.statusCode().value();
            String etag = response.headers().asHttpHeaders().getETag();

            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMap(error -> Mono.<OrderResult>error(error));
            }

            return response.bodyToMono(OrderView.class)
                    .map(order -> new OrderResult(code, etag, order));
        });
~~~

Ở ví dụ này, `etag` là một `String` độc lập, còn body đã giải mã thành `OrderView` trước khi callback publisher kết thúc. Nếu 204 có thể hợp lệ, thêm nhánh riêng trước khi yêu cầu DTO.

## 5. exchangeToFlux: trả một luồng phần tử thay vì gom toàn bộ

`exchangeToFlux` phù hợp khi endpoint trả nhiều phần tử và ứng dụng cần xử lý dần: NDJSON, JSON stream, hoặc event stream có decoder phù hợp. **Việc trả `Flux` không tự chứng minh server đang streaming từng phần tử**; điều đó phụ thuộc media type, codec, response framing và tốc độ producer.

### 5.1. NDJSON với streaming JSON objects

Giả sử server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"id":"A-1","status":"NEW"}
{"id":"A-2","status":"PAID"}
{"id":"A-3","status":"NEW"}
~~~

NDJSON là các JSON objects được ngăn cách bằng newline. Không nên xem đây là một JSON array duy nhất.

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

record OrderView(String id, String status) {}

Flux<OrderView> orders = webClient.get()
        .uri("/v1/orders/stream")
        .accept(MediaType.APPLICATION_NDJSON)
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(OrderView.class);
            }

            return response.createException()
                    .flatMapMany(error ->
                            Flux.<OrderView>error(error));
        });
~~~

Dòng `response.bodyToFlux(OrderView.class)` nằm **bên trong callback**, là nguồn dữ liệu thuộc đúng lifecycle của response. Khi subscribe, codec chuyển các phần tử NDJSON thành `OrderView` theo từng dữ liệu được nhận và decoded.

Với endpoint trả `application/json` chứa một **array** lớn, decoder có thể có khả năng phát các phần tử từ array, nhưng mức buffering/streaming cụ thể phụ thuộc codec và cách server truyền dữ liệu. Nếu contract yêu cầu streaming bền vững, hãy chọn định dạng streaming rõ ràng như NDJSON hoặc SSE thay vì giả định mọi JSON array đều được xử lý từng phần tử ngay.

### 5.2. SSE và luồng sự kiện không kết thúc

Một endpoint `text/event-stream` có thể mở kết nối lâu dài. Khi dùng `exchangeToFlux`, phải biết cách dừng/cancel luồng:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

Flux<ServerSentEvent<String>> events = webClient.get()
        .uri("/v1/orders/events")
        .accept(MediaType.TEXT_EVENT_STREAM)
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(
                        new ParameterizedTypeReference<
                                ServerSentEvent<String>>() {});
            }
            return response.createException()
                    .flatMapMany(error ->
                            Flux.<ServerSentEvent<String>>error(error));
        });

// Caller phải quản lý subscription/cancellation của stream dài hạn.
~~~

Với SSE/stream dài hạn, **không thể đợi response body kết thúc như một JSON nhỏ**. Ứng dụng phải chủ động hủy subscription khi người dùng rời màn hình, job kết thúc hoặc deadline hết; đồng thời tránh giữ stream vô hạn mà không giới hạn concurrency.

### 5.3. Backpressure có ích nhưng không thay thế giới hạn tài nguyên

Reactive backpressure cho phép consumer biểu đạt nhu cầu (demand). Tuy nhiên:

- Server, TCP buffers và HTTP connector có thể giữ dữ liệu tạm thời; backpressure **không đồng nghĩa bộ nhớ dùng bằng 0**.
- Một thao tác như `collectList()` sẽ **gom mọi phần tử** vào RAM, làm mất ý nghĩa streaming đối với kết quả không giới hạn.
- `buffer()`, `window()`, `publishOn()` có thể thay đổi bộ đệm và lịch xử lý; cần đặt capacity và kiểm thử.
- `take(10)` có thể **cancel upstream** sau mười phần tử. Đây không giống server đã hoàn tất body; connection có thể không được giữ lại để tái sử dụng tùy cách hủy và trạng thái response.
- Cần giới hạn số stream đồng thời, tốc độ xử lý và bytes/đối tượng được giữ trong bộ nhớ.

Ví dụ tiêu thụ có giới hạn:

~~~java
Flux<OrderView> firstTen = orders.take(10);

Mono<Long> count = orders
        .take(1000) // Giới hạn nghiệp vụ rõ ràng trong ví dụ.
        .count();
~~~

**Không subscribe hai lần vào `orders` nếu chỉ muốn xử lý một lần.** `WebClient` tạo publisher thường *cold*: mỗi subscription mới có thể phát sinh **một HTTP request mới**. Hai dòng trên là **hai pipeline độc lập**; nếu cả hai được subscribe, server có thể nhận hai requests, không phải cùng một response được chia sẻ.

## 6. Vì sao response body phải được tiêu thụ hoặc release?

HTTP client nhận response qua connection. Body có thể nằm trong các `DataBuffer` sử dụng vùng nhớ do transport quản lý. Nếu response bị bỏ quên, các buffer có thể chưa được giải phóng và connection có thể không được tái sử dụng đúng lúc.

Một số hậu quả phổ biến:

- **Connection pool exhaustion:** request mới phải chờ vì các response cũ còn giữ kết nối.
- **Tăng RAM/off-heap memory:** Netty `ByteBuf` và các buffer khác có thể giữ tài nguyên ngoài heap.
- **Timeout dây chuyền:** khi pool/worker bão hòa, nhiều request độc lập cùng chậm.
- **Khó quan sát:** một chuỗi fluent đã nhận status nhưng body chưa hoàn tất, khiến span/call duration bị kéo dài.

### 6.1. Quy tắc dọn body của exchangeToMono/Flux

Hợp đồng API hiện đại của Spring WebClient: **sau khi `Mono` hoặc `Flux` do callback của `exchangeToMono`/`exchangeToFlux` trả về kết thúc, response body sẽ được kiểm tra và phần chưa được tiêu thụ sẽ được release**. Đây là cơ chế bảo vệ nhằm giảm nguy cơ rò rỉ mà API `exchange()` cũ dễ gặp.

Tuy nhiên, không nên diễn giải sai:

1. Điều này **không cho phép** truyền raw `ClientResponse` ra ngoài rồi decode sau.
2. Nó **không có nghĩa** một đoạn code tự viết giữ `DataBuffer` mãi mà không release vẫn an toàn.
3. Nó **không bảo đảm** connection TCP luôn được tái sử dụng: response bị hủy, lỗi khi đọc hoặc chưa tiêu thụ hết có thể khiến transport phải bỏ/đóng connection.
4. Nó **không loại bỏ** overhead của một response rất lớn chỉ vì caller không quan tâm body; release có thể bao gồm việc đọc bỏ/giải phóng hoặc hủy kết nối theo tình huống.
5. Một `Flux` không kết thúc thì không thể dựa vào “sau khi completed” để dọn theo cách thông thường; cần quản lý cancellation và lifecycle của streaming.

### 6.2. Bỏ body có chủ đích: releaseBody()

Ví dụ chỉ cần status của endpoint kiểm tra:

~~~java
import reactor.core.publisher.Mono;

Mono<Integer> statusOnly = webClient.get()
        .uri("/v1/health")
        .exchangeToMono(response -> {
            int code = response.statusCode().value();
            return response.releaseBody().thenReturn(code);
        });
~~~

`ClientResponse.releaseBody()` trả `Mono<Void>` biểu diễn việc giải phóng response body. `thenReturn(code)` chỉ phát status sau khi publisher release hoàn tất. Đoạn code **thể hiện rõ ý định không decode body**.

Ví dụ với 404 như trạng thái “không có”:

~~~java
Mono<OrderView> maybeOrder = webClient.get()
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
                    .flatMap(e -> Mono.<OrderView>error(e));
        });
~~~

Nếu 404 có JSON mô tả lỗi cần hiển thị, **đừng release trước khi parse lỗi**. Hãy chọn một cách xử lý duy nhất: `bodyToMono(ErrorDto.class)` trong callback, hoặc `createException()` để giữ status và error body trong giới hạn cho phép.

### 6.3. Tự động release không có nghĩa khỏi cần đọc body

Ví dụ:

~~~java
Mono<Integer> status = webClient.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                Mono.just(response.statusCode().value()));
~~~

Với `exchangeToMono`, phần body chưa được đọc sẽ được framework xử lý sau khi Mono trả về hoàn tất. Đoạn này có thể hợp lệ, nhưng viết **`response.releaseBody().thenReturn(...)`** làm ý định rõ hơn, hữu ích khi review code và test tài nguyên. Không nên thêm `releaseBody()` sau khi đã đọc `bodyToMono()` của **cùng response**: body không phải nguồn cho phép đọc đi đọc lại tùy ý.

## 7. Khi tự xử lý DataBuffer: người đọc chịu trách nhiệm giải phóng

`bodyToMono(MyDto.class)` và `bodyToFlux(MyDto.class)` dùng codec Spring để quản lý decoding. Nhưng khi chọn đọc raw buffers qua `bodyToFlux(DataBuffer.class)`, code của bạn đang sở hữu dữ liệu ở mức thấp và **phải giải phóng buffer sau khi dùng** nếu loại buffer cần release.

Ví dụ chuyển dữ liệu nhị phân theo từng chunk sang một mảng byte riêng:

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<byte[]> chunks = webClient.get()
        .uri("/v1/reports/42/binary")
        .exchangeToFlux(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMapMany(ex -> Flux.<byte[]>error(ex));
            }

            return response.bodyToFlux(DataBuffer.class)
                    // Bảo vệ các buffer bị discard bởi operator có hỗ trợ.
                    .doOnDiscard(
                            DataBuffer.class, DataBufferUtils::release)
                    .map(buffer -> {
                        try {
                            byte[] copy =
                                    new byte[buffer.readableByteCount()];
                            buffer.read(copy);
                            return copy;
                        } finally {
                            // Raw DataBuffer được giải phóng sau khi copy.
                            DataBufferUtils.release(buffer);
                        }
                    });
        });
~~~

Ví dụ dùng byte array **mới cho mỗi chunk**, không giữ reference đến `DataBuffer` đã release. Nếu downstream giữ tất cả `byte[]` bằng `collectList()` thì lại tốn RAM theo tổng file; mục tiêu là xử lý chunk liên tục, chuyển xuống file/consumer hoặc pipeline có giới hạn.

**Chú ý release đúng một lần theo ownership:** `doOnDiscard` là cơ chế hỗ trợ khi operator loại bỏ dữ liệu; không sử dụng nó như lý do để bỏ `finally` ở nhánh đã nhận buffer. Khi xây pipeline phức tạp với `DataBufferUtils.write(...)`, kiểm tra rõ overload nào tự release buffer và overload nào để caller chịu trách nhiệm. Không được tự giải phóng một buffer đang được codec hoặc subscriber khác sử dụng.

### 7.1. Không giữ InputStream/DataBuffer ra ngoài callback

Không nên:

~~~java
// Không bảo đảm hợp đồng lifecycle: raw response/stream sống ngoài callback.
Mono<ClientResponse> leaked = webClient.get()
        .uri("/v1/reports/42")
        .exchangeToMono(response -> Mono.just(response));
~~~

Thay bằng publisher **chứa việc sử dụng dữ liệu bên trong callback**. Nếu cần download về file, hãy cấu hình pipeline streaming sang file trong callback và trả về metadata/`Path` **sau khi ghi hoàn tất**; quản lý giải phóng buffer, file handle, cancellation và lỗi I/O rõ ràng. Không trả một `InputStream` đang tham chiếu connection đã hết vòng đời.

## 8. Xử lý HTTP errors chính xác với exchangeToMono/Flux

### 8.1. Status lỗi không tự ném exception

Dùng `retrieve()`:

~~~java
Mono<OrderView> order = webClient.get()
        .uri("/v1/orders/A-42")
        .retrieve()
        .bodyToMono(OrderView.class);
// Mặc định 4xx/5xx tạo tín hiệu onError.
~~~

Dùng `exchangeToMono`:

~~~java
Mono<OrderView> order = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response ->
                response.bodyToMono(OrderView.class));
~~~

Ở ví dụ thứ hai, **không có nhánh kiểm tra status**. Nếu upstream trả `404` kèm JSON cấu trúc khác, code có thể cố decode JSON lỗi thành `OrderView` hoặc tạo lỗi decode không phản ánh status; nó **không tự thực hiện mapping 4xx/5xx như retrieve**. Đây là lý do cần nhánh status trong callback.

### 8.2. createException giữ lại status/headers

~~~java
Mono<OrderView> result = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        });
~~~

`createException()` có thể đọc body lỗi để xây `WebClientResponseException`. Đây là cách tiện để caller nhận status, headers và body lỗi trong giới hạn codec. **Không áp dụng vô điều kiện** cho error body rất lớn hoặc binary nhạy cảm: có thể gặp giới hạn buffer, chi phí RAM và rủi ro lưu thông tin nhạy cảm trong exception message/log.

### 8.3. Khi chỉ cần mã lỗi, không cần body

~~~java
Mono<OrderView> result = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();

            if (status == 404) {
                return response.releaseBody()
                        .then(Mono.<OrderView>empty());
            }
            if (status == 429) {
                return response.releaseBody()
                        .then(Mono.<OrderView>error(
                                new IllegalStateException(
                                        "Đối tác đang giới hạn lưu lượng")));
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        });
~~~

Ở nhánh 429, mã minh họa dùng exception đơn giản. Production nên dùng một exception chứa **status, Retry-After được parse hợp lệ, tên upstream và error code**, nhưng không lưu thông tin nhạy cảm. Nếu body lỗi có trường `retryable` hoặc mã lỗi đặc biệt, parse **một lần duy nhất** trong callback, rồi tạo exception nghiệp vụ theo contract.

### 8.4. Các nhánh cần phân biệt

| Trạng thái | Cách xử lý khả thi | Không nên làm |
| --- | --- | --- |
| `200` + JSON object | `bodyToMono(Dto.class)` | Giữ response để decode sau |
| `200` + NDJSON | `bodyToFlux(Dto.class)` | `collectList()` trên stream vô hạn |
| `204 No Content` | `releaseBody().then(Mono.empty())` | Cố parse body JSON bắt buộc |
| `404 Not Found` | Trả empty hoặc lỗi nghiệp vụ theo contract | Tự động coi mọi 404 là thành công |
| `429/503` | Parse status/Retry-After, release body hoặc createException | Retry vô hạn / sleep trên event-loop |
| `400/415` | Trả lỗi input/media type | Retry y nguyên request sai |
| `301/302/307/308` | Kiểm tra redirect policy/Location, method/body | Sao chép token sang host không tin cậy |
| Không kết nối/timeout | Xử lý exception transport | Giả định server chưa nhận POST |
| Body decode fail | Exception codec | Che lỗi thành một `Mono.empty()` không lý do |

## 9. Giới hạn bộ nhớ: maxInMemorySize không phải max toàn bộ download

Khi decode một JSON object hoặc chuỗi lớn, Spring codecs có thể cần buffer dữ liệu; một giới hạn cấu hình giúp tránh việc vô tình gom body quá lớn vào heap:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(512 * 1024))
        .build();
~~~

`maxInMemorySize` là **giới hạn cho những thao tác decode/buffer theo codec**, không phải cam kết “mọi response tối đa 512 KB” ở cấp socket. Đối với streaming, tổng bytes có thể lớn hơn giới hạn nhưng từng phần tử/nhóm buffer vẫn phải nằm trong ngân sách codec. Những đầu vào quá lớn có thể tạo `DataBufferLimitException` khi codec phải gom vượt ngưỡng.

Để bảo vệ toàn diện, còn cần:

1. **Giới hạn kích thước payload nghiệp vụ** ở client/server khi contract có max bytes.
2. **Giới hạn số phần tử** và kích thước từng phần tử cho NDJSON/JSON stream.
3. **Giới hạn đồng thời** số download/stream và các buffer trong pipeline.
4. **Timeout/deadline** để không giữ connection vô hạn.
5. **Backpressure và cancellation** khi consumer ngừng nhận dữ liệu.
6. **Không log raw response body** hoặc tạo bản sao String/Base64 quá lớn.

Một `Flux<Dto>` là lựa chọn tốt cho dữ liệu lớn **chỉ khi subscriber xử lý dần**. Phương thức `collectList()` của Flux vẫn có thể giữ tất cả phần tử trong RAM, bất kể decode từng phần tử.

## 10. Cancellation, timeout và rủi ro kết nối bị bỏ

Giả sử consumer chỉ muốn 5 phần tử:

~~~java
Flux<OrderView> firstFive = webClient.get()
        .uri("/v1/orders/stream")
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(OrderView.class);
            }
            return response.createException()
                    .flatMapMany(ex -> Flux.<OrderView>error(ex));
        })
        .take(5);
~~~

Sau phần tử thứ năm, `take(5)` có thể hủy subscription tới nguồn. **Hủy sớm không giống server đã gửi hết body**. Spring/connector cần dọn các buffer đang giữ; transport có thể phải kết thúc exchange/đóng connection nếu body chưa tiêu thụ hết, thay vì đưa connection đó về pool tái sử dụng.

Với timeout do Reactor:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<OrderView> timed = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        })
        .timeout(Duration.ofSeconds(3));
~~~

`timeout` trên publisher đặt giới hạn **thời gian nhận tín hiệu theo toán tử** (ví dụ Mono chờ kết quả), khi hết hạn nó thường hủy upstream. Nhưng nó không thay thế cấu hình **connect timeout, response timeout, pool acquire timeout** của connector. Với các pipeline phức tạp hoặc retry nhiều lần, phải biết deadline áp dụng cho **một attempt** hay toàn nghiệp vụ.

Một lỗi timeout **không chứng minh server chưa xử lý POST**. Khi có side effect, kiểm tra idempotency key hoặc trạng thái nghiệp vụ trước khi phát lại.

### 10.1. Không block event-loop

`WebClient` là reactive. Đừng gọi `block()` trong Reactor Netty event-loop hay callback reactive để chờ HTTP response; điều đó có thể tạo nghẽn thread và deadlock. Nếu ứng dụng thuần đồng bộ, hãy cân nhắc `RestClient`, hoặc chỉ block tại boundary phù hợp của code đồng bộ và hiểu hậu quả về concurrency.

Một số thao tác như ghi file theo API blocking, xử lý ảnh/ZIP hoặc gọi DB blocking cần được chuyển sang scheduler thích hợp hay dùng API bất đồng bộ tương ứng. Nhưng chuyển sang `boundedElastic()` không tự giải quyết mọi memory leak khi DataBuffer không được release.

## 11. Retry: phải kiểm soát subscription và body có thể phát lại

Publisher từ WebClient thường là **cold**. Khi dùng `retryWhen(...)`, Reactor có thể **subscribe lại** vào publisher nguồn, tức là tạo HTTP exchange mới.

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderView> safeGet = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        })
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error ->
                        error instanceof WebClientResponseException ex
                        && ex.getStatusCode().value() == 503));
~~~

Đoạn này minh họa **GET idempotent**, chỉ thử lại status 503 và tối đa hai lần retry bổ sung theo điều kiện. Chính sách production cần quan tâm `Retry-After`, jitter, tổng deadline và cách phối hợp với retry của transport. Không chỉ đếm số subscription Java; kiểm thử request count thực ở server.

Với POST/PUT/PATCH chứa body, việc subscribe lại còn phụ thuộc **body publisher có thể cung cấp lại bytes giống nhau không**. Một `Flux<DataBuffer>` lấy từ nguồn one-shot hoặc InputStream không thể tự rewind có thể làm body lần hai không đúng. Và **body replayable vẫn không đồng nghĩa thao tác có thể thực hiện lại an toàn**: với POST tạo giao dịch, server có thể đã xử lý lần đầu trước khi client thấy lỗi.

Phân biệt ba câu hỏi:

- Lỗi/status này có **tạm thời và đáng retry** không?
- Body của request có **phát lại được đầy đủ** không?
- Thao tác có **idempotent hoặc được server bảo vệ chống trùng** không?

Chỉ khi các điều kiện, số lần thử và deadline đều hợp lý mới nên retry.

## 12. Quan sát và bảo mật trong pipeline exchangeToMono/Flux

Tại callback, bạn có `ClientResponse.statusCode()` và headers, nhưng đừng biến chúng thành logs có thông tin nhạy cảm.

~~~java
Mono<OrderView> observed = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            // Gửi status, route template, dependency name tới metric.
            // Không log Authorization, Cookie, body hoặc URL chứa token.

            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        })
        .doOnError(error -> {
            // Phân loại error class, tránh in raw body/token.
        });
~~~

| Metric/tín hiệu | Phản ánh điều gì? | Giới hạn |
| --- | --- | --- |
| HTTP status | Server đã trả headers với status | Chưa chắc body được đọc xong |
| Duration tổng publisher | Thời gian cho subscription hoàn tất/lỗi/hủy | Có thể bao gồm thời gian decode/consumer, khác latency tới headers |
| Lỗi `WebClientResponseException` | Status HTTP đã được ánh xạ thành error | Không đồng nghĩa lỗi kết nối |
| Lỗi `WebClientRequestException` | Request thất bại ở lớp thực thi | Không chứng minh server chưa nhận body |
| `DataBufferLimitException` | Decode/buffering vượt giới hạn | Không tự kết luận transport làm hỏng body |
| Pool pending/active connections | Nhu cầu connection và tài nguyên | Phụ thuộc connector; WebClient facade không tự cung cấp đầy đủ |
| Số phần tử Flux | Lượng dữ liệu consumer đã nhận | Không phải tổng bytes server đã gửi nếu cancel sớm |
| Retry count | Số lần source subscribe lại hoặc policy retry | Cần đối chiếu số HTTP requests thực |

Không thêm `Authorization`/`Cookie` và raw body vào metric labels/traces. Nên dùng tên upstream, HTTP method, URI template, status class, exception class và correlation ID không nhạy cảm. Với JSON chứa PII, không dump nội dung vào exception/log chỉ vì decode lỗi.

## 13. Cấu hình WebClient/connector hợp lý

Một ví dụ WebClient dùng Reactor Netty làm connector và hạn chế thời gian chờ response:

~~~java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(5))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(512 * 1024))
        .build();
~~~

`responseTimeout` của Reactor Netty không thay thế **deadline toàn giao dịch**, cũng không bảo đảm pool acquire/connect timeout. Những thông số đó cần được cấu hình ở `ConnectionProvider`, client TCP/SSL và lớp nghiệp vụ tương ứng nếu cần. Các giá trị timeout trong ví dụ chỉ để học; hãy đo upstream thực và chốt SLO/budget.

`followRedirect(false)` giúp ứng dụng tự nhìn thấy response 3xx thay vì transport tự theo `Location`. Với redirect có chứa request body, đặc biệt POST sang host khác, cần kiểm tra method/body, credential scope, HTTPS downgrade và replayability. Không cho phép tự follow tùy ý đến host private/loopback hoặc endpoint ngoài allowlist khi đầu vào có thể điều khiển URL.

**Quản lý tài nguyên:** WebClient/connector nên được dùng chung ở phạm vi phù hợp. Nếu tạo custom connection provider/event loop resources, ứng dụng phải quản lý shutdown của chúng; đừng tạo một Reactor Netty client mới và resource set mới cho mỗi API call.

## 14. Kiểm thử bằng MockWebServer và StepVerifier

Một test chỉ mock `ClientResponse` có thể kiểm tra nhánh map status, nhưng chưa chứng minh body thật được truyền qua HTTP và decode đúng. **MockWebServer** mở HTTP socket cục bộ, gửi response theo kịch bản và ghi nhận raw request. **StepVerifier** subscribe vào Mono/Flux, kiểm tra dữ liệu, error và hoàn tất/cancellation.

Ví dụ dưới đây sử dụng Spring WebFlux 6.1+, Reactor Test/JUnit 5 và **MockWebServer 4.12.x** (package `okhttp3.mockwebserver`). Phiên bản OkHttp 5 có thể dùng artifact/package MockWebServer khác: cần đồng bộ với thư viện test của dự án, không trộn import mù quáng.

### 14.1. Dependencies tham khảo

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

Đoạn Gradle minh họa **dự án đã cấu hình Spring Boot plugin/BOM** để quản lý versions của các starter/Reactor. Nếu không dùng Spring Boot, cần khai báo Spring WebFlux, Reactor Netty và versions tương thích theo build của bạn; không suy rằng chỉ khai báo snippet sẽ tự chạy trong mọi dự án.

### 14.2. Test GET 200, 404 và status error

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.test.StepVerifier;

class WebClientExchangeTest {

    @Test
    void maps200ToDtoAnd404ToEmpty() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            OrdersReader reader = new OrdersReader(client);

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\",\"status\":\"PAID\"}"));

            StepVerifier.create(reader.findById("A-42"))
                    .expectNextMatches(o ->
                            "A-42".equals(o.id())
                            && "PAID".equals(o.status()))
                    .verifyComplete();

            server.enqueue(new MockResponse()
                    .setResponseCode(404)
                    .addHeader("Content-Type", "text/plain")
                    .setBody("not found: ignored body"));

            StepVerifier.create(reader.findById("missing"))
                    .verifyComplete();

            RecordedRequest first =
                    server.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("GET", first.getMethod());
            assertEquals("/v1/orders/A-42", first.getPath());
            assertEquals("/v1/orders/missing", second.getPath());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void createsExceptionFor503() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Content-Type", "text/plain")
                    .setBody("unavailable"));

            StepVerifier.create(new OrdersReader(client)
                            .findById("A-42"))
                    .expectErrorMatches(error ->
                            error instanceof WebClientResponseException ex
                            && ex.getStatusCode().value() == 503)
                    .verify();
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test dùng `StepVerifier` để **thực sự subscribe**, nên HTTP request mới được gửi. Hai response được enqueue rồi request được kiểm tra qua `RecordedRequest`. Nhánh 404 có body text nhưng `OrdersReader` **release body** trước khi hoàn tất `Mono.empty()`; test xác nhận cách xử lý nghiệp vụ và number of requests. Nó chưa đo trực tiếp mọi native buffer release, nên muốn kiểm tra memory leak phải dùng thêm công cụ quan sát tài nguyên phù hợp.

### 14.3. Test exchangeToFlux với NDJSON

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

// Bên trong một phương thức @Test có throws Exception:
MockWebServer server = new MockWebServer();
server.start();
try {
    WebClient client = WebClient.builder()
            .baseUrl(server.url("/").toString())
            .build();

    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/x-ndjson")
            .setBody(
                    "{\"id\":\"A-1\",\"status\":\"NEW\"}\n"
                    + "{\"id\":\"A-2\",\"status\":\"PAID\"}\n"));

    Flux<OrderView> stream = client.get()
            .uri("/v1/orders/stream")
            .accept(MediaType.APPLICATION_NDJSON)
            .exchangeToFlux(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToFlux(OrderView.class);
                }
                return response.createException()
                        .flatMapMany(ex ->
                                Flux.<OrderView>error(ex));
            });

    StepVerifier.create(stream)
            .expectNextMatches(order ->
                    "A-1".equals(order.id()))
            .expectNextMatches(order ->
                    "A-2".equals(order.id()))
            .verifyComplete();

    assertEquals(1, server.getRequestCount());
} finally {
    server.shutdown();
}
~~~

Đoạn code cần kiểu `OrderView` đã được định nghĩa như phần 4.1 trong source test hoặc class dùng chung. Test này xác nhận **hai object được decode** theo định dạng NDJSON, không phải toàn response được gom vào `List`.

### 14.4. Test một nhánh bỏ body mà không leak

Một bài thử hữu ích là trả response body lớn (trong giới hạn test), chỉ lấy status thông qua:

~~~java
Mono<Integer> code = client.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                response.releaseBody()
                        .thenReturn(response.statusCode().value()));

StepVerifier.create(code)
        .expectNext(200)
        .verifyComplete();
~~~

Sau đó gửi request tiếp theo qua cùng WebClient để xác minh client vẫn vận hành ổn định. **Không suy ra chỉ từ kết quả request thứ hai rằng không có native-memory leak**; hãy kết hợp đo pool, memory, và test lặp lại có giới hạn.

### 14.5. Test timeout và cancellation

Dùng `MockResponse.setHeadersDelay(...)` hoặc `setBodyDelay(...)` để tạo response chậm, sau đó dùng `StepVerifier` xác nhận tín hiệu lỗi timeout theo operator/connector đang cấu hình. Ví dụ:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.test.StepVerifier;

Mono<OrderView> timed = reader.findById("A-42")
        .timeout(Duration.ofMillis(100));

StepVerifier.create(timed)
        .expectError(TimeoutException.class)
        .verify(Duration.ofSeconds(5));
~~~

Snippet chỉ minh họa **assertion**: test phải cấu hình server trì hoãn đủ lâu, thay vì gửi 200 ngay. `verify(Duration...)` là **giới hạn thời gian của chính bài test**, không phải timeout HTTP của ứng dụng. Với test mạng, dùng khoảng delay đủ tách biệt và đồng bộ hóa hợp lý để giảm flaky; không dùng `Thread.sleep` ngẫu nhiên như điều kiện quyết định duy nhất.

Với cancellation của `Flux`, có thể kiểm tra:

~~~java
StepVerifier.create(stream)
        .expectNextCount(1)
        .thenCancel()
        .verify();
~~~

`stream` phải là nguồn streaming đã cấu hình trong test. Kiểm thử thêm tài nguyên bên connector nếu mục tiêu là xác minh cancellation không giữ kết nối; một `StepVerifier` pass không tự chứng minh toàn bộ buffer native đã được release.

## 15. Ma trận lỗi và kiểm thử bắt buộc

| Tình huống | Nhánh WebClient | Điều phải xác minh |
| --- | --- | --- |
| `200` JSON nhỏ | `exchangeToMono → bodyToMono(DTO)` | DTO đúng schema, body được tiêu thụ |
| `200` NDJSON nhiều dòng | `exchangeToFlux → bodyToFlux(DTO)` | Các phần tử đến theo thứ tự contract |
| `204 No Content` | `releaseBody().then(Mono.empty())` | Không decode JSON rỗng |
| `404` được coi là vắng mặt | `releaseBody()` rồi empty | Không tự ném 4xx nếu contract quy định absent |
| `404` được coi là lỗi | `createException()` | Exception có HTTP status |
| `429` có `Retry-After` | Xem header, map lỗi có cấu trúc | Không retry vô hạn, áp dụng budget |
| `503` body text | `createException()` hoặc release + custom error | Không nhầm HTTP status với connection error |
| JSON hỏng | `bodyToMono`/`bodyToFlux` ném decode error | Không che thành success/empty |
| Response lớn | Streaming + giới hạn | Không `collectList()` vô hạn hoặc `bodyToMono(String)` lớn |
| Raw DataBuffer | Tự đọc chunks | Release buffer đúng ownership, kể cả discard |
| Subscriber hủy sớm | `take(n)`/`thenCancel()` | Response/connector được dọn theo lifecycle |
| Đọc body quá chậm | Connector/operator timeout | Không treo vô hạn, không giữ stream mãi |
| Retry GET 503 | `retryWhen` có filter | Số attempts đúng, có deadline tổng |
| POST timeout sau upload | Không retry mù | Idempotency hoặc kiểm tra trạng thái |
| Redirect cross-origin | Policy connector | Không rò credential/body |
| Nhiều subscriptions | Publisher cold | Số HTTP requests phản ánh số subscriptions |

Trong môi trường production, nên kiểm thử cả request body và response body tại **server thật kiểm soát được** khi mô phỏng lỗi mạng. Mock mỗi `ClientResponse` không đủ để đánh giá connection pool/TLS/HTTP framing.

## 16. Những lỗi lập trình thường gặp

**“`exchangeToMono` giống hệt `retrieve().bodyToMono`.”** Không. `retrieve` xử lý 4xx/5xx mặc định; callback `exchangeToMono` phải tự xem status và quyết định.

**“Có thể trả `ClientResponse` ra ngoài callback để decode sau.”** Không đúng với vòng đời của `exchangeToMono/Flux`: body chưa dùng được release sau publisher của callback, nên decode sau không đáng tin cậy.

**“Không dùng body thì không cần làm gì.”** API hiện đại có cơ chế release sau callback kết thúc, nhưng `releaseBody()` thể hiện ý định rõ ràng và giúp kiểm soát thứ tự hoàn tất trước khi trả status.

**“Giải phóng response luôn giữ connection TCP để tái sử dụng.”** Không. Hủy sớm, lỗi đọc hoặc body chưa được tiêu thụ hết có thể khiến transport bỏ connection.

**“`bodyToFlux` luôn dùng rất ít RAM.”** Không nếu downstream `collectList()`, buffer nhiều, hoặc một phần tử quá lớn cho codec.

**“`createException` luôn an toàn với error body không giới hạn.”** Không. Việc đọc body lỗi vẫn chịu memory limit và có thể chứa dữ liệu nhạy cảm; cần chính sách giới hạn.

**“`DataBuffer` đã có garbage collector nên không cần release.”** Sai với pooled/reference-counted buffers của Netty. Với raw DataBuffer do ứng dụng xử lý, cần tuân thủ ownership và release.

**“Một `Mono/Flux` chỉ gửi HTTP một lần dù subscribe nhiều lần.”** Không. Publisher HTTP thường cold; mỗi subscription mới có thể tạo một call.

**“`retryWhen` làm POST an toàn.”** Không. Retry có thể tạo nhiều side effects; cần idempotency/khả năng phát lại body/deadline.

**“`TimeoutException` chứng minh server không xử lý POST.”** Không. Request có thể đã tới server trước khi client timeout.

**“Có thể block trên Reactor event loop để lấy String cho tiện.”** Không nên: có thể gây nghẽn/deadlock; chọn mô hình reactive từ đầu đến cuối hoặc API đồng bộ phù hợp.

**“StepVerifier pass nghĩa không rò rỉ DataBuffer.”** Không tự động. Unit/integration test xác nhận tín hiệu; memory/pool instrumentation và các test hủy/lỗi mới giúp đánh giá leak.

## 17. Thực hành tổng hợp

Bạn đang xây client tích hợp đối tác đơn hàng và báo cáo. Hãy triển khai:

1. **GET một đơn hàng:** dùng `exchangeToMono`; 200 parse `OrderView`, 404/204 tạo `Mono.empty()`, lỗi khác dùng `createException()`. Giới hạn, kiểm tra path ID trước khi gửi.
2. **GET stream đơn hàng:** API trả `application/x-ndjson`; dùng `exchangeToFlux` và `bodyToFlux(OrderView.class)`, xử lý từng item, không gom toàn bộ stream vô hạn.
3. **Status-only call:** dùng `response.releaseBody().thenReturn(status)` và chứng minh hệ thống xử lý được request tiếp theo.
4. **Raw binary report:** chuyển `DataBuffer` thành chunks với release trong `finally` hoặc dùng API streaming file được kiểm thử theo ownership; đảm bảo hủy giữa chừng không để file hỏng được dùng như bản hoàn chỉnh.
5. **Lỗi HTTP:** test 400, 404, 429, 503 và JSON hỏng. Phân biệt lỗi parse với `WebClientResponseException` và lỗi transport.
6. **Timeout:** cấu hình connector và `Mono.timeout` có mục đích rõ ràng; tạo server delay headers và delay body, đối chiếu pha lỗi.
7. **Cancel Flux:** dùng `take(10)`/`StepVerifier.thenCancel()` để xem behavior khi chưa đọc hết body; quan sát pool/memory.
8. **Retry:** thực hiện retry có giới hạn cho GET 503, đo request count thật; với POST, áp dụng idempotency key chỉ khi server hỗ trợ và giữ body replayable.
9. **Observability:** ghi method, URI template, status, thời gian, số attempts, exception class, nhưng che token/body và giới hạn label cardinality.
10. **Network resilience:** thêm test reset TCP sau khi server nhận body, redirect 307/308 và nhiều request đồng thời để kiểm tra deadline và lifecycle.

### Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `exchangeToMono` có thể trả empty cho 404, trong khi `retrieve` mặc định tạo lỗi?  
**Đáp án:** `exchangeToMono` để callback tự quyết định dựa trên status; `retrieve` mặc định map 4xx/5xx sang exception.

**Câu 2.** Có thể trả raw `ClientResponse` ra ngoài rồi decode sau `exchangeToMono` không?  
**Đáp án:** Không nên. Sau khi publisher do callback trả về hoàn tất, phần body chưa dùng có thể được release; cần decode ngay trong publisher của callback.

**Câu 3.** Khi chỉ cần HTTP status, làm thế nào để xử lý body đúng?  
**Đáp án:** `response.releaseBody().thenReturn(response.statusCode().value())` thể hiện chủ đích giải phóng body trước khi phát kết quả.

**Câu 4.** `exchangeToFlux` có bảo đảm không tốn RAM nếu caller dùng `collectList()` không?  
**Đáp án:** Không. `collectList()` vẫn giữ mọi phần tử; muốn streaming phải xử lý dần, có giới hạn.

**Câu 5.** Khi nào cần gọi `DataBufferUtils.release`?  
**Đáp án:** Khi tự nhận và sở hữu raw `DataBuffer` cần giải phóng, ví dụ tự đọc bytes trong `map`; không tự giải phóng buffer đã chuyển quyền quản lý cho codec mà không rõ ownership.

**Câu 6.** Nếu `take(5)` hủy Flux trước khi server gửi hết body, connection có chắc được tái sử dụng không?  
**Đáp án:** Không. Transport có thể phải đóng/bỏ connection; cần quan sát và kiểm thử behavior thực tế.

**Câu 7.** `retryWhen` trên WebClient có thể gửi lại request không?  
**Đáp án:** Có. Khi resubscribe vào publisher HTTP cold, exchange mới có thể được thực hiện; cần giới hạn attempts và kiểm tra idempotency, body replayability, deadline.

**Câu 8.** Vì sao `createException()` có thể không thích hợp cho error body nhiều GB?  
**Đáp án:** Nó có thể buffer dữ liệu body lỗi để tạo exception, chịu giới hạn bộ nhớ/codec và tăng nguy cơ rò nội dung nhạy cảm; khi đó nên release hoặc parse lỗi giới hạn.

> **Ghi nhớ:** `exchangeToMono` và `exchangeToFlux` trao quyền quyết định **status, headers và body** cho callback. Muốn an toàn, hãy **decode body bên trong publisher trả về**, `releaseBody()` khi bỏ qua, quản lý `DataBuffer` nếu tự xử lý raw bytes, và xác định rõ điểm hoàn tất/cancellation. Kết hợp streaming có giới hạn, timeout/retry đúng ngữ nghĩa và test HTTP thật để tránh rò rỉ tài nguyên khi mạng bất thường.
