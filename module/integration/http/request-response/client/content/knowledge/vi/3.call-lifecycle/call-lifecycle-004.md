# Quan hệ giữa ứng dụng, nhóm luồng, vòng lặp sự kiện và nhóm kết nối

Một HTTP client không chỉ có phương thức gửi request và đọc response. Khi ứng dụng đồng thời gọi hàng chục hoặc hàng nghìn dịch vụ bên ngoài, mỗi lời gọi đi qua nhiều lớp tài nguyên: nơi tiếp nhận công việc của ứng dụng, luồng thực thi mã, cơ chế xử lý I/O, hàng chờ lấy kết nối và kết nối mạng thực tế. Hiểu quan hệ giữa các lớp này giúp thiết kế tích hợp **không treo luồng, không làm cạn kết nối, có timeout đúng chỗ và đo được nguyên nhân chậm**.

Bài thuộc chương **Vòng đời lời gọi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nó đặt JDK `HttpClient`, Spring `RestClient` và `WebClient` trong cùng một bức tranh vận hành: từ URI, header, phương thức, phản hồi, xác thực đến timeout, retry, connection pooling, quan sát và kiểm thử lỗi mạng. Trọng tâm của bài là **ai thực thi việc gì, tài nguyên nào đang bận và điều gì xảy ra khi có nhiều lời gọi cùng lúc**.

## 1. Một tình huống cụ thể

Giả sử ứng dụng đặt hàng gọi `GET https://inventory.example/api/stocks?sku=SKU-42` để lấy tồn kho trước khi xác nhận đơn. Trong giờ cao điểm, ứng dụng nhận 200 yêu cầu/giây; mỗi yêu cầu phải gọi dịch vụ kho.

Một lời gọi lý tưởng mất 100 ms, nhưng thỉnh thoảng kho mất 2 giây mới phản hồi. Khi đó những câu hỏi quan trọng không chỉ là “server có trả 200 không?” mà còn là:

- Thread xử lý đơn hàng có phải đứng chờ suốt 2 giây không?
- Dữ liệu đến từ socket được đọc bởi thread nào?
- Nếu chỉ có 30 kết nối HTTP dùng được, 200 lời gọi đang chờ ở đâu?
- Khi hàng chờ dài, timeout nào có hiệu lực, và ai đóng hoặc tái sử dụng kết nối?
- Nếu retry, có bao nhiêu công việc mới được tạo và liệu có khuếch đại quá tải?

Không có một đáp án chung cho mọi thư viện. Phải xác định **mô hình blocking hay non-blocking**, HTTP transport đang dùng và chính sách giới hạn tài nguyên của chính ứng dụng.

## 2. Phân biệt năm khái niệm thường bị trộn lẫn

| Thành phần | Chức năng | Thứ thực sự bị giới hạn | Ví dụ khi bão hòa |
| --- | --- | --- | --- |
| Ứng dụng / request handler | Tiếp nhận công việc, điều phối nghiệp vụ, gọi HTTP client | Lưu lượng đầu vào, số lời gọi đồng thời, deadline | Đơn hàng xếp hàng trước khi bắt đầu gọi kho |
| Thread / thread pool | Chạy mã Java; với lời gọi blocking, thread có thể đứng chờ I/O | Số thread thực thi, hàng chờ executor, CPU/bộ nhớ | Hết thread rảnh để xử lý yêu cầu mới |
| Event loop | Chạy các tác vụ I/O non-blocking và callback ngắn cho nhiều socket | Thời gian CPU của một event-loop thread, độ trễ callback | Một callback chạy lâu làm chậm nhiều kết nối |
| Connection pool | Giữ và tái sử dụng kết nối vật lý/logical với dịch vụ đích | Số kết nối, số lượt cấp kết nối, hàng chờ acquire | Lời gọi đã bắt đầu nhưng chưa lấy được kết nối |
| Hệ điều hành và server đích | DNS, TCP/TLS, socket, nhận và xử lý request | File descriptor, cổng, tài nguyên mạng, năng lực server | Kết nối bị từ chối, lỗi TLS hoặc trả 503 |

**Thread không phải connection.** Một thread blocking thường đợi một lời gọi tại một thời điểm, nhưng một kết nối HTTP/2 có thể mang nhiều stream đồng thời; với non-blocking I/O, một event-loop thread có thể quản lý rất nhiều kết nối. Ngược lại, một connection pool có 50 kết nối không có nghĩa hệ thống sở hữu 50 thread.

**Event loop cũng không đồng nghĩa với thread pool tổng quát.** Event loop là vòng xử lý sự kiện I/O, thường hoạt động trên một nhóm thread cố định hoặc tương đối nhỏ. Thread pool cho tác vụ nghiệp vụ có thể là executor khác. Một số HTTP transport không dùng event loop theo cách Reactor Netty dùng; vì vậy không nên áp đặt cùng sơ đồ chi tiết cho mọi `HttpClient`.

## 3. Nhìn vòng đời theo hai góc: công việc và tài nguyên

Một request HTTP thường đi qua các giai đoạn logic sau:

~~~mermaid
flowchart TD
    A["Ứng dụng nhận công việc"] --> B["Kiểm tra deadline, input, token"]
    B --> C["Tạo URI, method, headers, body"]
    C --> D["Được phép thực hiện lời gọi?"]
    D -->|Có| E["Yêu cầu kết nối từ HTTP transport"]
    D -->|Quá tải| X["Từ chối sớm hoặc fallback"]
    E --> F{"Có kết nối phù hợp?"}
    F -->|Có| G["Dùng kết nối hiện có"]
    F -->|Không, còn quota| H["DNS / TCP / TLS; tạo kết nối"]
    F -->|Hết quota| I["Đợi acquire trong hàng chờ hữu hạn"]
    I --> F
    G --> J["Gửi request và nhận response"]
    H --> J
    J --> K["Đọc status/headers/body, giải mã"]
    K --> L["Chuyển kết quả hoặc lỗi về ứng dụng"]
    L --> M["Trả hoặc đóng kết nối theo trạng thái"]
~~~

Sơ đồ là **mô hình khái niệm**, không phải khẳng định mọi transport đều có cùng các hàng chờ hay cùng thứ tự implementation. Ví dụ, HTTP/2 có thể cấp một stream trên kết nối đang mở, và phản hồi có thể được xử lý theo luồng thay vì đọc toàn bộ body.

Khi chẩn đoán, cần trả lời hai câu hỏi độc lập:

1. **Công việc đang chạy ở đâu?** Thread xử lý request của ứng dụng, worker executor, event loop hay executor chuyên cho tác vụ blocking?
2. **Công việc đang chờ tài nguyên nào?** Đang nằm trong hàng chờ executor, chờ suất đồng thời, chờ connection pool, chờ DNS/TCP/TLS, chờ byte đầu tiên hay đang đọc body?

Chỉ nhìn tổng thời gian 2 giây sẽ không phân biệt được các tình huống này.

## 4. Lời gọi blocking: thread của ứng dụng bị giữ trong thời gian chờ

Với kiến trúc Spring MVC và `RestClient`, ví dụ:

~~~java
// Minh họa: restClient đã được cấu hình và tái sử dụng.
StockDto stock = restClient.get()
        .uri(uriBuilder -> uriBuilder
                .path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .retrieve()
        .body(StockDto.class);

// Thread gọi tiếp tục xử lý sau khi có response hoặc exception.
if (stock != null && stock.available() > 0) {
    // Tiếp tục luồng nghiệp vụ.
}
~~~

Lời gọi `body(StockDto.class)` mang ngữ nghĩa đồng bộ: thread gọi chờ kết quả. Nếu đây là request handler của servlet, thread xử lý request sẽ bận/chờ cho đến khi lời gọi kết thúc. HTTP engine phía dưới có thể xử lý socket theo cơ chế riêng, nhưng **caller vẫn phải đợi**.

~~~mermaid
sequenceDiagram
    participant U as Request HTTP vào
    participant T as Thread xử lý ứng dụng
    participant P as Connection pool
    participant S as Dịch vụ kho
    U->>T: Nhận yêu cầu đặt hàng
    T->>P: Xin dùng kết nối
    Note over T: Caller bị chặn trong lời gọi
    P-->>T: Cấp kết nối hoặc báo timeout
    T->>S: GET /api/stocks
    S-->>T: HTTP response
    T->>P: Hoàn tất và trả kết nối phù hợp
    T-->>U: Trả kết quả nghiệp vụ
~~~

Trong sơ đồ, các mũi tên được giản lược để tập trung vào trạng thái thread; thao tác mạng thực tế đi qua HTTP transport.

Nếu 100 request đồng thời đều đang chờ kho, có thể có tới khoảng 100 caller thread bị giữ trong mô hình một thread blocking cho mỗi request. Với thread pool giới hạn 100 thread, yêu cầu mới có thể phải xếp hàng dù CPU chưa dùng hết. Đây là **thread starvation do chờ I/O**, không nhất thiết là CPU quá tải.

**Các điểm cần nhớ:**

- Tăng số thread chỉ tăng khả năng chấp nhận thêm công việc chờ; không làm dịch vụ kho trả lời nhanh hơn.
- Tạo thread mới cho mỗi request không thay thế giới hạn đồng thời hay timeout.
- Với Java 21+, virtual thread có thể giảm chi phí chờ blocking ở phía ứng dụng khi dùng đúng mô hình, nhưng vẫn phải giới hạn số lời gọi tới server và số kết nối. Virtual thread không làm connection pool vô hạn.

## 5. Lời gọi non-blocking: event loop xử lý I/O, kết quả đến sau

`WebClient` thường dùng cùng Reactor Netty trong ứng dụng Spring WebFlux. Khi một pipeline được **subscribe**, I/O có thể được xử lý bất đồng bộ; luồng caller không cần chờ server để tiếp tục công việc khác. Các sự kiện socket và callback ngắn được xử lý qua event-loop threads của transport.

~~~java
// Minh họa trong một ứng dụng dùng WebClient đã được cấu hình.
Mono<StockDto> stock = webClient.get()
        .uri(uriBuilder -> uriBuilder
                .path("/api/stocks")
                .queryParam("sku", sku)
                .build())
        .retrieve()
        .bodyToMono(StockDto.class);

// Trả Mono cho tầng WebFlux để framework subscribe.
return stock.map(value -> new StockView(value.sku(), value.available()));
~~~

`Mono` mô tả một phép tính có thể phát ra kết quả trong tương lai; tạo `Mono` chưa đồng nghĩa đã gửi request. Trong luồng reactive thông thường, subscribe kích hoạt pipeline. Đừng gọi `subscribe()` thủ công rồi bỏ mặc kết quả trong controller nếu framework cần quản lý lỗi, hủy và response.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng WebFlux
    participant E as Event loop
    participant P as Connection pool
    participant S as Dịch vụ kho
    A->>E: Subscribe pipeline HTTP
    E->>P: Acquire kết nối
    P-->>E: Kết nối/stream sẵn sàng
    E->>S: Gửi request
    Note over A: Không cần giữ caller thread để chờ mạng
    Note over E: Có thể phục vụ socket khác
    S-->>E: Có dữ liệu phản hồi
    E->>A: Phát tín hiệu onNext/onComplete hoặc onError
    A-->>A: Xử lý tiếp pipeline
~~~

Điều này **không có nghĩa là không có thread**. Mã xây dựng request, xử lý response, decode dữ liệu và callback đều cần CPU và chạy trên thread nào đó. Khác biệt là không giữ một thread chỉ để đứng chờ một socket trả dữ liệu.

### Vì sao không được block event loop?

Ví dụ sau là lỗi thiết kế khi chạy ngay trong event-loop thread:

~~~java
// KHÔNG đặt tác vụ blocking này trong callback của event loop.
return webClient.get()
        .uri("/api/stocks?sku=SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .map(stock -> legacyDatabaseCall(stock)); // JDBC đồng bộ, có thể block
~~~

Nếu `legacyDatabaseCall` chờ JDBC trong 1 giây, thread đang chạy callback có thể không xử lý kịp các socket khác. Nhiều lời gọi cùng dùng event loop này bị ảnh hưởng dù chúng không liên quan đến database.

Khi bắt buộc dùng API blocking, cô lập nó trên scheduler phù hợp, có giới hạn:

~~~java
return webClient.get()
        .uri("/api/stocks?sku=SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .flatMap(stock -> Mono.fromCallable(() -> legacyDatabaseCall(stock))
                .subscribeOn(Schedulers.boundedElastic()));
~~~

`Schedulers.boundedElastic()` dành cho công việc blocking cần được chuyển khỏi event loop, **không phải tài nguyên vô hạn**. Khi lượng việc blocking tăng vượt giới hạn, nó cũng có thể hình thành hàng chờ. Tối ưu hơn về lâu dài là dùng driver bất đồng bộ đúng nghĩa nếu kiến trúc và hệ thống phụ thuộc cho phép.

**Cảnh báo:** gọi `block()`, `Thread.sleep()`, thao tác file đồng bộ hoặc xử lý CPU nặng ngay trong callback event loop có thể gây chậm lan truyền; `block()` trên thread Reactor được đánh dấu non-blocking còn có thể bị thư viện từ chối bằng exception. Dùng `WebClient` trong ứng dụng MVC với `block()` vẫn giữ caller thread theo cách sử dụng đó.

## 6. Một sơ đồ so sánh bốn nguồn giới hạn

~~~mermaid
flowchart LR
    subgraph APP["Tầng ứng dụng"]
        IN["Yêu cầu vào"]
        LIMIT["Giới hạn in-flight / bulkhead"]
        WORK["Executor / caller threads"]
        IN --> LIMIT --> WORK
    end
    subgraph HTTP["HTTP client / transport"]
        ACQ["Hàng chờ acquire"]
        POOL["Nhóm kết nối"]
        LOOP["Event loops nếu transport dùng non-blocking I/O"]
        ACQ --> POOL
        LOOP <--> POOL
    end
    WORK -->|"blocking send hoặc đăng ký async"| ACQ
    POOL --> NET["TCP/TLS → Dịch vụ đích"]
~~~

Các thành phần ở đây có thể tồn tại ở những lớp implementation khác nhau. Mục tiêu của sơ đồ là phân biệt **nơi giữ công việc**, **nơi thực thi callback** và **nơi giữ socket**, thay vì ngầm hiểu một đường mũi tên tương đương một thread hay một kết nối.

Đặc biệt, hệ thống có thể có **nhiều hàng chờ cùng lúc**:

| Hàng chờ / vùng chờ | Thường nằm ở đâu | Dấu hiệu | Cách khống chế |
| --- | --- | --- | --- |
| Hàng chờ công việc | Executor hoặc server nhận request | Queue depth lớn, thiếu worker thread | Giới hạn queue và đầu vào; trả lỗi quá tải có kiểm soát |
| Chờ suất đồng thời | Semaphore, bulkhead, rate limiter | In-flight đạt trần dù pool có thể còn kết nối | Giới hạn số lời gọi, phân bổ quota cho dependency |
| Chờ lấy kết nối | HTTP connection provider | Pending acquire tăng, acquire timeout | Cân đối pool, giới hạn pending, tối ưu latency server |
| Chờ phản hồi | Socket/transport sau khi gửi request | Active connections cao, response latency tăng | Response timeout, deadline, backpressure |
| Chờ worker cho tác vụ blocking | Bounded elastic / worker executor | Scheduler bị kín, tác vụ đợi dài | Giảm blocking, giới hạn và cô lập công việc |

Timeout cho một hàng chờ **không nhất thiết** bao gồm các hàng chờ khác. Phải thiết kế deadline toàn thao tác từ lúc ứng dụng nhận công việc, kể cả lúc chưa bắt đầu gửi HTTP.

## 7. Connection pool hoạt động ra sao?

Khi gọi cùng một origin nhiều lần, HTTP client có thể tái sử dụng kết nối đã thiết lập để tránh lặp lại DNS/TCP/TLS. “Origin” trong ngữ cảnh HTTP thường gồm **scheme, host và port**; chính sách ghép nhóm cụ thể còn phụ thuộc transport, proxy và thiết lập TLS.

Vòng đời cơ bản của một kết nối:

1. Client yêu cầu kết nối/stream phù hợp.
2. Nếu kết nối còn dùng được và có khả năng phục vụ, client có thể tái sử dụng.
3. Nếu không có và pool chưa chạm giới hạn, transport có thể mở kết nối mới; DNS, TCP và TLS làm tăng thời gian khởi tạo.
4. Nếu pool đạt giới hạn, yêu cầu có thể chờ trong hàng đợi acquire hoặc bị từ chối, tùy chính sách.
5. Khi phản hồi được tiêu thụ và trao đổi kết thúc, transport quyết định giữ kết nối để dùng lại hoặc đóng nếu bị lỗi, quá tuổi, server yêu cầu đóng, v.v.

Với HTTP/1.1, mỗi kết nối thường xử lý một request đang chờ response tại một thời điểm trong cách dùng phổ biến (không tính HTTP pipelining). Với HTTP/2, một kết nối có thể **multiplex** nhiều request trên các stream, nhưng vẫn chịu giới hạn stream đồng thời, flow control và năng lực server. Do vậy không thể kết luận “pool 30 kết nối = tối đa 30 HTTP requests” cho mọi giao thức.

**Khác biệt giữa pool và cache:** connection pool giữ tài nguyên truyền thông để dùng lại; nó không cache kết quả JSON. Một connection còn mở không có nghĩa phản hồi cũ có thể dùng cho request mới.

### Ví dụ giới hạn pool với Reactor Netty

Đây là cấu hình minh họa cho `WebClient` sử dụng **Reactor Netty**. Các con số cần được đo và điều chỉnh theo tải thật:

~~~java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory")
        .maxConnections(30)
        .pendingAcquireMaxCount(60)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .build();

HttpClient nettyClient = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
~~~

Ở ví dụ này:

- `maxConnections(30)` hạn chế số kết nối trong phạm vi pool theo cơ chế provider, **không phải đặt 30 event-loop threads**.
- `pendingAcquireMaxCount(60)` đặt giới hạn số yêu cầu acquire đang chờ; nó không phải số request HTTP được phép xếp hàng ở mọi tầng.
- `pendingAcquireTimeout(500 ms)` giới hạn thời gian chờ cấp kết nối; khác với thời gian chờ response.
- `CONNECT_TIMEOUT_MILLIS` giới hạn khâu kết nối; `responseTimeout` là thời gian chờ phản hồi theo ngữ nghĩa của Reactor Netty.

Trong ứng dụng thật, tạo và chia sẻ provider/client theo vòng đời bean, rồi đóng/dispose tài nguyên do ứng dụng sở hữu khi tắt ứng dụng. Nếu dùng cơ chế quản lý resource của Spring, tránh tự đóng các shared resource còn được thành phần khác sử dụng. Giới hạn pool có thể được áp dụng theo nhóm địa chỉ đích; không suy ra tổng kết nối toàn ứng dụng chỉ từ một con số trong ví dụ.

### JDK HttpClient và RestClient thì sao?

- **JDK `HttpClient`:** tái sử dụng một instance giúp dùng lại kết nối; implementation quản lý I/O và kết nối bên trong. API công khai chuẩn không cung cấp cùng bộ núm chỉnh `maxConnections/pendingAcquire` như `ConnectionProvider` của Reactor Netty. Khi cần quota rõ ràng cho dependency, có thể đặt semaphore/bulkhead tại ứng dụng và quản lý thời gian chờ cấp suất riêng.
- **Spring `RestClient`:** đây là API client đồng bộ; cách pooling, connection timeout, read timeout phụ thuộc `ClientHttpRequestFactory`/HTTP engine được cấu hình (ví dụ JDK hoặc Apache HttpClient). Chỉ nhìn mã `RestClient.create(...)` chưa thể suy ra giới hạn pool cụ thể.
- **Spring `WebClient`:** là API reactive, có thể dùng các connector khác nhau; hành vi event loop và pooling trong ví dụ trên gắn với **Reactor Netty**, không phải thuộc tính cố định của mọi `WebClient`.

## 8. Khi nào thread pool, event loop và pool kết nối trở thành nút thắt?

Một phép tính gần đúng hữu ích là **Little's Law** trong trạng thái ổn định:

\[
L \approx \lambda \times W
\]

Trong đó `L` là số công việc trung bình đang ở trong hệ thống, `λ` là tốc độ đến (request/giây) và `W` là thời gian mỗi công việc ở trong hệ thống (giây). Đây là quan hệ giữa các đại lượng trung bình, không phải công thức chọn thẳng số thread hoặc số connection.

Giả sử mỗi request ứng dụng tạo đúng một lời gọi kho và không có cache:

| Kịch bản | Tốc độ lời gọi | Thời gian trung bình | Số lời gọi đang ở hệ thống xấp xỉ |
| --- | ---: | ---: | ---: |
| Bình thường | 200/s | 0,10 s | 20 |
| Kho bắt đầu chậm | 200/s | 0,50 s | 100 |
| Kho chậm nghiêm trọng | 200/s | 2,00 s | 400 |

Nếu hệ thống tiếp tục nhận 200 lời gọi mỗi giây trong khi kho chậm hơn, số công việc đồng thời và số công việc chờ sẽ tăng mạnh. Trong kiến trúc blocking, nhiều caller threads có thể bị giữ. Trong kiến trúc reactive, ít thread I/O hơn có thể phục vụ lượng socket lớn hơn, **nhưng lượng request in-flight, bộ nhớ, queue và áp lực lên dịch vụ kho vẫn tăng**.

Nếu HTTP/1.1 pool chỉ cho phép 30 request thực sự đang truyền cùng lúc mà phía ứng dụng phát sinh 100 request đồng thời, khoảng 70 request có thể phải đợi (nếu transport có hàng chờ và các điều kiện khác tương đương). Tăng pool từ 30 lên 300 không chắc giải quyết được vấn đề: dịch vụ kho có thể chỉ xử lý hiệu quả một mức đồng thời thấp và sẽ trả 429/503 khi bị dồn tải.

**Nên đặt hai giới hạn khác nhau:** giới hạn connection theo transport và giới hạn in-flight request theo dependency/endpoint ở tầng ứng dụng. Với hệ reactive, có thể giới hạn số publisher con được subscribe cùng lúc:

~~~java
// skus: danh sách SKU; webClient được tái sử dụng.
Flux<StockDto> stocks = Flux.fromIterable(skus)
        .flatMap(sku -> webClient.get()
                        .uri(builder -> builder.path("/api/stocks")
                                .queryParam("sku", sku)
                                .build())
                        .retrieve()
                        .bodyToMono(StockDto.class),
                20); // Tối đa 20 inner publisher đang hoạt động trong pipeline này.
~~~

Thông số `20` chỉ giới hạn **pipeline này**. Nếu có 50 request đầu vào, mỗi request tự tạo một pipeline với concurrency 20, tổng concurrency vẫn có thể cao. Giới hạn tổng thể cần giải pháp được chia sẻ ở cấp dependency (bulkhead, limiter hoặc admission control). Tránh dùng một semaphore blocking ngay trên event loop vì chính hành động đợi semaphore sẽ gây nghẽn.

## 9. Timeout nằm ở đâu trong vòng đời?

Không có một “HTTP timeout” duy nhất bao phủ tự động mọi công đoạn ở mọi thư viện.

~~~text
Nhận yêu cầu
   |
   +-- [1] Chờ executor / suất đồng thời
   |
   +-- [2] Chờ acquire connection / HTTP/2 stream
   |
   +-- [3] DNS, TCP, TLS
   |
   +-- [4] Gửi request
   |
   +-- [5] Chờ response headers / đọc response body
   |
   +-- [6] Parse, kiểm tra dữ liệu, xử lý nghiệp vụ
   |
   v
Trả kết quả hoặc lỗi
~~~

| Giới hạn | Để ngăn | Lưu ý |
| --- | --- | --- |
| Executor/admission timeout | Chờ công việc được nhận quá lâu | Thường do ứng dụng tự quản lý |
| Pending acquire timeout | Chờ kết nối pool quá lâu | Cần transport có hỗ trợ; không thay thế connect timeout |
| Connect timeout | Khâu thiết lập kết nối bị treo | Không bao trùm việc chờ pool hoặc response |
| Response/read timeout | Dịch vụ không trả dữ liệu kịp thời | Ngữ nghĩa giữa byte đầu, các lần đọc, toàn response tùy HTTP engine |
| Request timeout | Một request gửi/nhận quá lâu | Phạm vi cụ thể phụ thuộc client/handler |
| Deadline tổng thể | Toàn bộ thao tác, gồm mọi lần thử, vượt SLA | Phải tính cả queue, backoff, retry, parse và fallback |

Ví dụ ứng dụng phải trả kết quả trong 3 giây. Nếu nó đứng trong hàng chờ executor 1 giây, chờ pool 800 ms, truyền HTTP 1,5 giây và parse 200 ms thì tổng là **3,5 giây**, dù từng pha riêng lẻ đều dưới timeout 2 giây. Deadline tổng thể phải được truyền và kiểm tra từ điểm bắt đầu nghiệp vụ, không đặt lại đồng hồ cho mỗi pha.

**Khi hủy:** `CompletableFuture.cancel(...)`, hủy `Mono` hoặc timeout có thể dừng một phần công việc phía client và giúp giải phóng tài nguyên theo implementation, nhưng **không bảo đảm server chưa nhận hoặc chưa xử lý request**. Với POST tạo trạng thái, retry sau hủy/timeout chỉ an toàn khi đã thiết kế idempotency hoặc tra cứu trạng thái.

## 10. Cùng JDK HttpClient, hai cách gọi vẫn có vòng đời khác nhau

### Đồng bộ: caller đợi kết quả

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example/api/stocks?sku=SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

// Đang block thread gọi cho đến khi có response hoặc lỗi.
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

### Bất đồng bộ: trả future, hoàn tất sau

~~~java
CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<String> decoded = future.thenApply(response -> {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Inventory HTTP " + response.statusCode());
    }
    return response.body();
});

// Tầng gọi sử dụng hoặc kết hợp future; không join() ngay
// trên event-loop thread hay một thread cần phục vụ nhiều request.
~~~

Hai mẫu trên dùng **cùng một HTTP client**. `sendAsync` không yêu cầu caller chờ đồng bộ để nhận `HttpResponse`; song các completion stage cũng cần thread thực thi. `thenApply` có thể chạy trên thread hoàn tất future hoặc một thread tham gia hoàn tất, nên tránh thực hiện công việc chặn lâu ở đây. Nếu phải chạy phần tính toán nặng, dùng `thenApplyAsync(..., executor)` với executor có giới hạn phù hợp.

Đừng suy ra từ `sendAsync` rằng JDK cung cấp chính xác cùng loại Reactor Netty event loop hoặc cùng giới hạn connection pool. Đây là **hai API với implementation và điểm cấu hình khác nhau**.

## 11. Retry, callback và nguy cơ khuếch đại tải

Khi một dịch vụ bị chậm, retry vô điều kiện tạo thêm request đúng lúc hệ thống thiếu tài nguyên. Ví dụ:

~~~text
100 yêu cầu nghiệp vụ đang xử lý
     x 1 lời gọi mỗi yêu cầu = 100 HTTP attempts
     x tối đa 3 attempts   = có thể tới 300 HTTP attempts
~~~

Đó là tổng số attempt tối đa nếu tất cả đều được thử lại; **không có nghĩa luôn có 300 attempt đồng thời**. Mức đồng thời phụ thuộc thời điểm retry, delay/backoff, pool và admission control. Tuy nhiên, retry vẫn có thể tăng queue, số lần acquire và độ trễ tổng thể.

Áp dụng chính sách phục hồi theo đúng vòng đời:

1. Giới hạn tổng số attempt, deadline tổng thể và số request đang in-flight.
2. Chỉ retry nhóm lỗi tạm thời được hợp đồng cho phép, chẳng hạn một số 429/502/503/504 và lỗi mạng phù hợp.
3. Với retry có thể xảy ra đồng thời, dùng exponential backoff có trần và jitter; tôn trọng `Retry-After` hợp lệ khi còn ngân sách.
4. Không retry mặc định POST có tác dụng phụ khi kết quả trước đó chưa xác định; sử dụng `Idempotency-Key` nếu server cam kết hỗ trợ hoặc cơ chế đối soát.
5. Đếm cả attempt đầu tiên và các attempt bổ sung khi đo metric; kiểm tra retry có đang tăng áp lực lên pool hoặc event loop hay không.

Một circuit breaker có thể ngắt sớm khi dependency đang lỗi liên tiếp; bulkhead giới hạn tác động sang các luồng nghiệp vụ khác. Chúng hỗ trợ nhưng không thay thế timeout, hợp đồng idempotency hoặc giới hạn tải.

## 12. Quan sát và khoanh vùng nút thắt

Khi người dùng báo “lấy tồn kho mất 5 giây”, chỉ số `http_client_duration=5s` chưa đủ. Nên theo dõi các nhóm dữ liệu sau:

| Lớp | Metric / tín hiệu | Câu hỏi giải đáp |
| --- | --- | --- |
| Ứng dụng | RPS, requests in-flight, deadline exceeded, thời gian chờ đầu vào | Ứng dụng nhận quá nhiều việc hay không? |
| Thread pool | Active thread, queue depth, rejected tasks, thời gian chờ queue | Caller/worker threads đang thiếu? |
| Event loop | Event-loop scheduling delay, blocked-thread warning, CPU theo thread | Callback có chặn vòng lặp sự kiện? |
| Connection provider | Active/idle connections, pending acquire, acquire timeouts | Đang phải đợi pool hay server? |
| HTTP | Status 2xx/4xx/5xx, connect errors, TLS errors, time-to-first-byte, body duration | Phản hồi chậm ở pha nào? |
| Chính sách phục hồi | Attempts/request, retry count, backoff, circuit-breaker state | Retry có khuếch đại lỗi hay không? |
| Nghiệp vụ | Deadline tổng thể, tỷ lệ thành công cuối cùng, lỗi kết quả chưa xác định | Người dùng thực sự nhận được gì? |

Nhãn metric nên dùng tên dependency, method, route mẫu, status nhóm và exception nhóm. Tránh đưa SKU, user ID, token hoặc URL chứa query nhạy cảm làm nhãn có cardinality cao. Log và distributed trace có thể ghi correlation/trace ID đã kiểm soát, thời gian từng attempt và giai đoạn thất bại, nhưng **không ghi bearer token, cookie hay body chứa bí mật**.

Một trace minh họa:

~~~text
checkout.accept                  0–2800 ms
  inventory.admission            0– 100 ms
  inventory.pool_acquire       100– 600 ms
  inventory.http attempt=1     600–1700 ms  -> 503
  inventory.backoff           1700–1900 ms
  inventory.http attempt=2    1900–2700 ms  -> 200
  inventory.decode            2700–2800 ms
~~~

Trong ví dụ này, tăng pool có thể giảm 500 ms chờ acquire **nếu** server có thêm năng lực phục vụ; ngược lại cũng có thể làm tỷ lệ 503 tăng. Trace phải kết hợp với metric tải và sức khỏe dịch vụ phụ thuộc trước khi điều chỉnh.

### Chẩn đoán qua triệu chứng

| Triệu chứng | Giả thuyết ưu tiên | Phép kiểm chứng |
| --- | --- | --- |
| CPU thấp nhưng servlet thread luôn kín | Blocking I/O giữ caller thread | Thread dump, thời gian chờ dependency |
| Response chậm đồng loạt, event-loop lag tăng | Có code block/CPU nặng trên event loop | Blocked-thread warning, profiler, stack trace |
| Pending acquire cao, kết nối đạt trần | Pool quá ít so với in-flight hoặc server quá chậm | Pool metrics, request duration, capacity phía server |
| 429/503 tăng sau khi nâng pool | Đẩy quá nhiều tải sang upstream | So sánh throughput, concurrency, retries, status |
| App deadline vượt nhưng per-request timeout không báo | Chờ ở queue/pha chưa được timeout bao phủ | Trace từng pha, đặt deadline end-to-end |
| POST bị tạo trùng sau timeout | Retry khi trạng thái xử lý phía server chưa rõ | Audit idempotency key, request ID và dữ liệu server |

## 13. Kiểm thử hành vi dưới tải và sự cố mạng

Mock server có điều khiển độ trễ là bước đầu tốt; với kiểm thử connection pool/event loop thật nên dùng integration test qua HTTP transport thực tế. Tách rõ **kiểm thử chính sách** và **kiểm thử năng lực**.

| Ca thử | Giả lập | Điều phải chứng minh |
| --- | --- | --- |
| 20 GET đồng thời, server nhanh | 200 sau 20 ms | Đúng dữ liệu, không có chờ pool bất thường |
| Server phản hồi chậm | 200 sau 2 giây | Blocking giữ caller; reactive không block event loop |
| Connection pool đầy | Quota pool nhỏ, nhiều GET đồng thời | Pending bounded và acquire timeout/từ chối được ghi nhận |
| Executor bão hòa | Worker pool nhỏ, queue có giới hạn | Không tạo queue vô hạn, ứng dụng từ chối sớm có kiểm soát |
| Event loop bị block | Chèn API blocking trong callback của môi trường test | Phát hiện lag; chuyển blocking work ra scheduler phù hợp cải thiện độ trễ |
| DNS/TCP/TLS lỗi | Địa chỉ không hợp lệ, cổng đóng, chứng chỉ test sai | Phân loại đúng lỗi từng pha; không tắt TLS verification |
| Read timeout | Server nhận request nhưng không gửi body | Client dừng đúng hạn; không giữ connection/scheduler vô hạn |
| HTTP/2 multiplex | Nhiều stream cùng kết nối khi hai phía hỗ trợ | Không giả định một request luôn cần một TCP connection |
| Retry khi upstream 503 | 503, 503, 200 | Số attempt hữu hạn; deadline và backoff được giữ |
| POST mất response | Server xử lý POST rồi ngắt kết nối | Không tạo tác dụng phụ trùng khi gửi lại theo contract |
| Client bị cancel | Hủy future/subscription giữa chừng | Giải phóng tài nguyên phía client; xử lý kết quả server chưa xác định |

Để kiểm thử có ý nghĩa, đo đồng thời **tổng thời gian nghiệp vụ, số active threads, pending acquire, số active connections và event-loop lag**, thay vì chỉ assert status. Hãy đặt giới hạn tải và thời gian trước khi chạy để ca test không vô tình gây nghẽn môi trường dùng chung.

## 14. Bài thực hành: quyết định giới hạn và xác định nguyên nhân chậm

**Đề bài.** Xây dựng `InventoryGateway` cho 2 endpoint:

- `GET /api/stocks?sku=...`: truy vấn tồn kho, có thể retry hữu hạn.
- `POST /api/reservations`: giữ hàng, có tác dụng phụ và phải có chiến lược idempotency hoặc đối soát.

Thực hiện theo hai nhánh hoặc chọn một nhánh phù hợp ứng dụng:

1. **Spring MVC + RestClient:** chỉ ra thread caller đang chờ ở đâu; cấu hình HTTP engine có timeout và pool theo nhu cầu; giới hạn request in-flight để tránh chiếm hết servlet threads.
2. **Spring WebFlux + WebClient/Reactor Netty:** cấu hình pool hữu hạn, pending acquire timeout, connect/response timeout; trả `Mono` cho framework, không gọi `block()` trong event loop; nếu phải dùng API blocking bên ngoài, cô lập nó với scheduler có giới hạn.

Cho cả hai nhánh, tạo mock server cho 200, 429, 503, chậm phản hồi và ngắt kết nối. Tăng concurrency theo từng bước và ghi bảng kết quả:

| Thử nghiệm | Concurrent requests | Active threads | Active connections | Pending acquire | p95 latency | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Server nhanh | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Server chậm | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Pool bão hòa | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |
| Timeout/retry | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* |

**Tiêu chí hoàn thành:** giải thích được nguyên nhân của mỗi dòng đo, chỉ ra lời gọi đang chờ ở lớp nào, chọn thay đổi có căn cứ và chứng minh không vượt deadline hoặc tạo tác dụng phụ trùng lặp. Không lấy “tăng maxConnections” hoặc “tăng thread pool” làm đáp án tự động.

### Tự kiểm tra

1. Vì sao 100 request bất đồng bộ không nhất thiết cần 100 thread, nhưng vẫn có thể làm connection pool quá tải?
2. Một executor có 200 threads và pool có 20 HTTP/1.1 connections có nghĩa tối đa 200 lời gọi song song tới cùng server không?
3. Nếu dùng `WebClient` mà gọi `block()` trong Spring MVC, thread caller có được giải phóng trong lúc chờ mạng không?
4. Vì sao `pendingAcquireTimeout` khác với `connectTimeout` và response timeout?
5. Khi event-loop lag tăng còn CPU toàn máy thấp, cần kiểm tra code callback nào?
6. Vì sao thêm retry khi upstream trả 503 có thể làm cả thread pool lẫn connection pool chịu tải lớn hơn?
7. Vì sao tăng connection pool có thể làm dịch vụ đích trả 429/503 nhiều hơn?
8. Sau timeout của POST, việc hủy subscription có chứng minh server chưa tạo đơn giữ hàng không?

**Điểm cốt lõi:** ứng dụng quyết định *lúc nào cần gọi và giới hạn bao nhiêu công việc*; thread pool quyết định *mã nào có thread để chạy*; event loop điều phối *các sự kiện I/O không chặn*; connection pool quản lý *các kết nối tới dịch vụ đích*. Thiết kế HTTP client tin cậy là phối hợp bốn lớp này cùng timeout, backpressure, bảo mật và quan sát, chứ không chỉ chọn một thư viện có cú pháp gửi request thuận tiện.
