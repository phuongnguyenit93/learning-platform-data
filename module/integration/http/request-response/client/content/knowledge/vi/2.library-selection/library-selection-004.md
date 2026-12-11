# Phân biệt blocking, non-blocking, asynchronous và reactive trong HTTP client

Khi tích hợp dịch vụ qua HTTP, một lựa chọn thư viện thường kéo theo lựa chọn về cách ứng dụng sử dụng luồng (thread), quản lý kết nối, truyền lỗi và tổ chức mã nguồn. Bốn thuật ngữ **blocking**, **non-blocking**, **asynchronous** và **reactive** hay xuất hiện cạnh nhau nhưng mô tả **những khía cạnh khác nhau**. Một HTTP client có thể bất đồng bộ mà vẫn dùng các luồng chờ I/O ở bên trong; một API reactive có thể chứa thao tác blocking; và một client có I/O non-blocking vẫn có thể bị người gọi chặn bằng lệnh đợi kết quả.

Bài học này đặt các khái niệm vào bối cảnh **thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ**: gửi URI, method, header, nhận response, xử lý lỗi, timeout, retry, quản lý kết nối, quan sát và kiểm thử. Sau bài học, người đọc cần có khả năng:

- Phân biệt **luồng gọi có phải chờ hay không**, **I/O có giữ luồng trong lúc chờ mạng hay không** và **API tổ chức kết quả như thế nào**.
- Giải thích vì sao **JDK HttpClient.send**, **sendAsync**, **Spring RestClient** và **Spring WebClient** có hành vi và cách dùng khác nhau.
- Chọn mô hình phù hợp cho ứng dụng đồng bộ, nhiều yêu cầu đồng thời, luồng dữ liệu dài hoặc pipeline reactive; nhận diện lỗi trộn blocking với event loop.
- Áp dụng timeout, giới hạn đồng thời, retry an toàn và kiểm thử mạng mà không nhầm chúng với khái niệm reactive.

## 1. Bốn khái niệm trả lời bốn câu hỏi khác nhau

| Khái niệm | Câu hỏi cần trả lời | Ý nghĩa thực tế | Không tự động bảo đảm |
| --- | --- | --- | --- |
| **Blocking** | Luồng **gọi hàm** có bị giữ lại để chờ kết quả không? | Lệnh chỉ trả về kết quả sau khi hoàn tất hoặc thất bại; luồng gọi không thể tiếp tục đoạn mã kế tiếp trong lúc chờ. | Không chứng minh transport bên trong dùng blocking I/O. |
| **Non-blocking I/O** | Luồng thực thi có phải đứng chờ socket sẵn sàng đọc/ghi không? | Thường dùng cơ chế sự kiện, selector và event loop: khi socket chưa sẵn sàng, luồng làm việc khác rồi quay lại khi có tín hiệu. | Không đồng nghĩa API nghiệp vụ trả về Future, cũng không tự tạo backpressure cho toàn hệ thống. |
| **Asynchronous** | Kết quả có được chuyển về **sau thời điểm lời gọi trả về** không? | Hàm có thể trả về ngay một Future, callback hoặc handle; việc hoàn tất được thông báo về sau. | Không chứng minh I/O bên dưới không chặn luồng; không có nghĩa là chạy song song trên CPU. |
| **Reactive** | Dữ liệu, lỗi và hoàn tất có được tổ chức thành **luồng tín hiệu có thể kết hợp** không? | Dùng Publisher/Subscriber, các toán tử biến đổi, xử lý lỗi và cơ chế yêu cầu lượng dữ liệu (demand/backpressure theo hợp đồng Reactive Streams). | Không chứng minh mọi toán tử hoặc nguồn dữ liệu đều non-blocking; không thay thế giới hạn kết nối hay rate limit. |

Cần tách ba góc nhìn:

1. **API nhìn từ người gọi:** lời gọi trả kết quả trực tiếp hay trả một đại diện cho kết quả tương lai?
2. **Cách chờ I/O:** một luồng có bị giữ trong lúc chờ socket hoặc tác vụ khác, hay luồng có thể quay lại xử lý công việc?
3. **Mô hình lập trình:** sử dụng lệnh tuần tự, Future/callback hay một luồng tín hiệu reactive có thể kết hợp?

Ví dụ, đặt lời gọi HTTP đồng bộ vào thread pool giúp hàm bên ngoài trả Future và trở thành **asynchronous đối với người gọi**, nhưng từng worker trong pool **vẫn blocking**. Ngược lại, nhiều thư viện dùng non-blocking I/O ở lớp transport nhưng cung cấp phương thức đồng bộ bằng cách chờ kết quả trước khi trả về.

### Blocking không có nghĩa là CPU luôn bận

Giả sử một HTTP request mất 200 ms để server trả lời và chỉ tốn vài mili giây xử lý thực tế. Với cách gọi blocking, phần lớn 200 ms là **thời gian chờ**, không phải 200 ms CPU làm việc liên tục. Dù CPU có thể nhàn, luồng gọi vẫn chưa được giải phóng để xử lý công việc kế tiếp. Việc này ảnh hưởng đến số luồng, bộ nhớ stack, lịch trình thực thi và năng lực tiếp nhận tải; nó không đồng nghĩa CPU đạt 100%.

### Asynchronous không đồng nghĩa parallel

**Asynchronous** mô tả cách nhận kết quả theo thời gian. **Parallel** mô tả nhiều phép tính thật sự thực thi đồng thời trên nhiều đơn vị xử lý. Một event loop có thể phục vụ rất nhiều kết nối theo kiểu bất đồng bộ trên ít luồng mà không chạy song song các callback trên nhiều lõi CPU. Ngược lại, một pool nhiều luồng có thể xử lý các tác vụ blocking song song.

## 2. Đặt vào vòng đời một HTTP request

Trong mô hình blocking, luồng gọi chỉ tiếp tục sau khi có response hoặc exception:

~~~mermaid
sequenceDiagram
    participant A as Luồng ứng dụng
    participant C as HTTP client
    participant S as Dịch vụ từ xa
    A->>C: send(request)
    C->>S: HTTP request
    Note over A: Luồng gọi chờ hoàn tất
    S-->>C: HTTP response
    C-->>A: HttpResponse hoặc exception
    Note over A: Tiếp tục xử lý
~~~

Trong mô hình asynchronous, người gọi có thể tiếp tục ngay sau khi nhận một đối tượng đại diện cho kết quả:

~~~mermaid
sequenceDiagram
    participant A as Luồng ứng dụng
    participant C as HTTP client
    participant S as Dịch vụ từ xa
    A->>C: sendAsync(request)
    C-->>A: CompletableFuture
    Note over A: Có thể làm việc khác
    C->>S: HTTP request
    S-->>C: HTTP response
    C-->>A: Hoàn tất Future hoặc báo lỗi
~~~

Với **non-blocking I/O**, điểm khác biệt nằm sâu hơn: transport không cần giữ một luồng riêng đứng chờ socket của từng request. Event loop thường đăng ký sự kiện đọc/ghi, xử lý socket đã sẵn sàng và quay lại phục vụ các kết nối khác. Điều đó **không có nghĩa** một callback chậm hoặc phép tính nặng sẽ tự động trở thành non-blocking: nếu code trên event loop gọi **Thread.sleep**, truy vấn JDBC blocking hoặc chờ một Future, chính event loop vẫn bị nghẽn.

Với **reactive**, kết quả được nhìn như một chuỗi tín hiệu: có thể có dữ liệu (**onNext**), kết thúc thành công (**onComplete**) hoặc lỗi (**onError**). **Mono&lt;T&gt;** biểu diễn tối đa một phần tử; **Flux&lt;T&gt;** biểu diễn từ không đến nhiều phần tử. Theo hợp đồng Reactive Streams, bên tiêu thụ có thể yêu cầu thêm bao nhiêu phần tử thông qua **request(n)**. Điều này rất hữu ích với response dạng stream, nhưng không mặc nhiên giới hạn số HTTP request độc lập đang bay trên mạng.

## 3. Nhìn vào các HTTP client phổ biến trong Java/Spring

| API/giải pháp | Giao diện lập trình | Khi gọi thông thường | Lưu ý về thực thi |
| --- | --- | --- | --- |
| **JDK HttpClient.send** | Đồng bộ, trả **HttpResponse** | **Blocking** đối với luồng gọi | Không thể từ đó kết luận transport nội bộ luôn dùng blocking socket. |
| **JDK HttpClient.sendAsync** | Bất đồng bộ, trả **CompletableFuture&lt;HttpResponse&gt;** | Người gọi không phải chờ response ngay | Có thể ghép các giai đoạn bằng **thenApply**, **thenCompose**, **exceptionally**; Future không phải là Reactive Streams Publisher. |
| **Spring RestClient** | Fluent API đồng bộ | **Blocking** cho tới khi nhận và xử lý response | Request factory/HTTP implementation có thể cấu hình; phù hợp luồng xử lý imperative. |
| **Spring WebClient** | Reactive API trả **Mono**/**Flux** | Thường thực thi khi Publisher được **subscribe** | Với connector như Reactor Netty, network I/O thường non-blocking; hành vi thực tế phụ thuộc connector và các toán tử ứng dụng. |
| **Bọc RestClient trong CompletableFuture.supplyAsync** | Future ở bên ngoài | Luồng gọi không chờ ngay | Worker chạy lời gọi RestClient vẫn blocking; cần đủ tài nguyên cho pool. |
| **Gọi WebClient rồi .block()** | Reactive ở bên trong, kết quả đồng bộ ở ngoài | **Blocking** ở chỗ gọi **block()** | Transport vẫn có thể non-blocking, nhưng lợi thế giải phóng luồng gọi đã mất; không gọi trên event loop. |

### 3.1. JDK HttpClient: cùng một client, hai cách nhận kết quả

Ví dụ dưới đây sử dụng một endpoint minh họa. **HttpClient** được tái sử dụng giữa các request để tận dụng quản lý kết nối; hai phương thức có cùng URI, HTTP method và timeout. Đặt đoạn mã trong ứng dụng Java hỗ trợ **java.net.http**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class CatalogHttpClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private HttpRequest request() {
        return HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/items/42"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    // Luồng gọi chờ cho đến khi HTTP hoàn tất.
    public String fetchBlocking() throws IOException, InterruptedException {
        HttpResponse<String> response =
                client.send(request(), HttpResponse.BodyHandlers.ofString());
        return checkedBody(response);
    }

    // Trả Future trước; khi HTTP hoàn tất thì chạy bước chuyển đổi.
    public CompletableFuture<String> fetchAsync() {
        return client.sendAsync(request(), HttpResponse.BodyHandlers.ofString())
                .thenApply(this::checkedBody);
    }

    private String checkedBody(HttpResponse<String> response) {
        if (response.statusCode() >= 400) {
            throw new IllegalStateException("Upstream HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Ở **fetchBlocking**, thread gọi đợi **send** trả về hoặc ném **IOException**/**InterruptedException**. Với code thật, nếu bắt **InterruptedException**, cần bảo toàn trạng thái ngắt khi thích hợp và thực hiện hủy công việc theo chính sách của ứng dụng.

Ở **fetchAsync**, lời gọi trả **CompletableFuture**; khi request thất bại hoặc bước **thenApply** ném lỗi, Future hoàn tất ở trạng thái lỗi. Code gọi có thể ghép xử lý tiếp hoặc đăng ký callback. Nhưng nếu ngay sau đó gọi **fetchAsync().join()** hoặc **get()** thì thread tại vị trí đó vẫn chờ; bản thân **sendAsync** không ngăn được code của người gọi tự blocking.

**HttpClient** không tự coi HTTP 4xx/5xx là exception chỉ vì server trả status đó, nên ví dụ kiểm tra **statusCode()** rõ ràng. Ngoài ra, timeout kết nối và timeout request là hai giới hạn khác nhau. Đoạn mã chỉ minh họa; URL **api.example.com** là địa chỉ giả định, không phải dịch vụ được bảo đảm tồn tại.

### 3.2. Spring RestClient: mã tuần tự, dễ diễn đạt

~~~java
RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

String body = restClient.get()
        .uri("/items/{id}", 42)
        .header("Accept", "application/json")
        .retrieve()
        .body(String.class);

// Dòng này chạy khi thao tác phía trên đã trả về.
process(body);
~~~

**RestClient** có fluent API nhưng **không phải reactive**. Phương thức **body(String.class)** thực hiện lời gọi đồng bộ và trả về nội dung đã đọc, hoặc ném lỗi. Với **retrieve()**, các phản hồi lỗi 4xx/5xx theo mặc định được ánh xạ thành exception của Spring (có thể tùy biến status handler). Việc cấu hình connect timeout, read/response timeout, pool và TLS phụ thuộc **ClientHttpRequestFactory**/HTTP client được chọn, không nên suy đoán chỉ từ cú pháp **RestClient**.

Ưu điểm chính là luồng điều khiển dễ theo dõi, stack trace gần với dòng gọi, thuận tiện trong ứng dụng Spring MVC hoặc service imperative. Khi đồng thời có nhiều request chậm, cần xem xét kích thước pool, hàng đợi, giới hạn kết nối và chi phí các thread đang chờ.

### 3.3. Spring WebClient: trả một pipeline reactive

~~~java
WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<String> response = webClient.get()
        .uri("/items/{id}", 42)
        .header("Accept", "application/json")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(5));

// 'response' là mô tả công việc. HTTP thường bắt đầu khi được subscribe.
~~~

**WebClient** biểu diễn kết quả bằng một Publisher. Với pipeline HTTP thông thường của WebClient, request **chưa được phát đi chỉ vì khai báo biến response**: quá trình thực thi diễn ra khi có subscriber. Trong Spring WebFlux controller, thường **trả về Mono/Flux** để framework quản lý việc subscribe, truyền dữ liệu, lỗi và hủy bỏ:

~~~java
@GetMapping("/items/{id}")
public Mono<String> getItem(@PathVariable long id) {
    return webClient.get()
            .uri("/items/{id}", id)
            .retrieve()
            .bodyToMono(String.class);
}
~~~

Trong ví dụ trên, giả định **webClient** là dependency đã được cấu hình và inject vào controller. Với **retrieve()**, status 4xx/5xx mặc định trở thành tín hiệu lỗi (thường là **WebClientResponseException**), thay vì đi theo nhánh dữ liệu thành công.

Nếu tự gọi **subscribe()** rồi trả về trước khi công việc hoàn tất, code bên ngoài rất dễ mất thông tin kết quả, xử lý lỗi và ngữ cảnh request. Nếu gọi **block()** trong handler chạy trên Reactor Netty event loop, code có thể bị lỗi hoặc làm nghẽn xử lý I/O; hãy giữ chuỗi reactive xuyên suốt ranh giới xử lý, hoặc chủ động chọn mô hình imperative tại tầng phù hợp.

**WebClient không đồng nghĩa “mọi thứ non-blocking”.** Một hàm **map** gọi thư viện blocking vẫn chặn thread chạy toán tử đó. Nếu phải tích hợp tạm với API blocking từ một pipeline reactive, có thể chuyển việc blocking sang scheduler chuyên dụng:

~~~java
Mono<String> wrappedBlockingCall = Mono.fromCallable(() ->
        restClient.get()
                .uri("/items/{id}", 42)
                .retrieve()
                .body(String.class))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Đoạn này **không biến RestClient thành non-blocking I/O**: nó chỉ chuyển thời gian chờ sang nguồn worker khác, có giới hạn. Cần import các kiểu tương ứng từ Spring WebFlux và Reactor. Giải pháp này hữu ích khi kết nối hệ thống cũ nhưng vẫn phải theo dõi sức chứa scheduler và số kết nối outbound.

## 4. Reactive Streams, backpressure và giới hạn đồng thời

Một Publisher reactive truyền dữ liệu qua các sự kiện theo hợp đồng:

1. Subscriber đăng ký (**onSubscribe**) và nhận Subscription.
2. Subscriber phát biểu nhu cầu bằng **request(n)** (số phần tử muốn nhận).
3. Publisher phát tối đa lượng phần tử được yêu cầu qua **onNext** rồi kết thúc bằng **onComplete**, hoặc kết thúc bằng **onError**.
4. Subscriber có thể **cancel** khi không cần dữ liệu nữa.

**Backpressure** giúp phối hợp tốc độ truyền phần tử giữa producer và consumer trong chuỗi Reactive Streams. Nó phát huy tác dụng khi một response phát dần nhiều phần tử, chẳng hạn server-sent events (SSE), NDJSON hoặc luồng lớn. Tuy nhiên cần phân biệt các giới hạn:

| Cơ chế | Nó kiểm soát điều gì? | Ví dụ |
| --- | --- | --- |
| **Reactive demand/backpressure** | Số phần tử downstream yêu cầu từ upstream trong pipeline Publisher. | Subscriber yêu cầu thêm một nhóm phần tử từ Flux. |
| **Giới hạn số request đồng thời** | Có bao nhiêu lời gọi HTTP đang thực thi cùng lúc. | **flatMap(..., 8)** hạn chế số inner Publisher đang được subscribe đồng thời. |
| **Connection pool / HTTP/2 stream limits** | Số kết nối hoặc stream có thể sử dụng tới host. | Pool chờ slot; giới hạn do client/server cấu hình. |
| **Rate limiting** | Tần suất gửi request theo thời gian. | Tối đa 100 request/giây tới API đối tác. |
| **Timeout** | Thời gian một thao tác được phép kéo dài. | Dừng đợi response nếu vượt ngưỡng. |

Ví dụ gọi nhiều item với **WebClient** và giới hạn số lượt đang xử lý trong phép **flatMap**:

~~~java
Flux<Item> items = Flux.fromIterable(ids)
        .flatMap(id ->
                webClient.get()
                        .uri("/items/{id}", id)
                        .retrieve()
                        .bodyToMono(Item.class),
                8);
~~~

Trong đoạn này, **ids** là tập mã item, **Item** là DTO của ứng dụng. Con số **8** giới hạn số inner subscription đồng thời trong toán tử này; **không có nghĩa** endpoint được bảo đảm chỉ nhận tối đa 8 request ở toàn hệ thống, bởi các request từ pipeline hoặc instance khác vẫn tồn tại. Muốn giới hạn tổng tải cần bổ sung pool, bulkhead, rate limit và chính sách triển khai.

Backpressure ở tầng Publisher cũng **không bảo đảm** có thể điều khiển tốc độ phát của mọi HTTP server. Sự phối hợp còn chịu ảnh hưởng của bộ đệm, cách giải mã, transport, HTTP/2 flow control và việc server có hỗ trợ streaming thực sự hay không. Gọi **collectList()** trên Flux dài hoặc vô hạn sẽ tích lũy dữ liệu trong bộ nhớ; reactive không tự giúp tránh vấn đề này.

Khi subscriber hủy, WebClient/connector thường cố gắng dừng đọc và giải phóng tài nguyên tương ứng. Nhưng **cancel ở client không có nghĩa server chắc chắn hủy một nghiệp vụ đã bắt đầu**; điều này đặc biệt quan trọng với thao tác tạo thanh toán, ghi đơn hàng hay gửi thông báo.

## 5. Hiệu năng: điều gì cải thiện và điều gì không?

Giả sử ứng dụng cần gửi **500 request/giây** tới một dịch vụ có thời gian phản hồi trung bình **200 ms**. Theo ước tính trạng thái ổn định của Little's Law:

> Số request đồng thời đang xử lý ≈ tốc độ hoàn tất × thời gian xử lý = 500 × 0,2 = **100 request đang bay**.

Với cách triển khai mỗi request giữ một platform thread trong suốt thời gian gọi HTTP, khoảng 100 request đang bay có thể tương ứng với nhiều thread chờ. Non-blocking I/O giúp giảm nhu cầu giữ thread chờ theo kết nối; **nó không làm server phản hồi nhanh hơn**, không giảm số kết nối cần thiết theo cách thần kỳ và không bảo đảm throughput tăng nếu nút thắt nằm ở server, mạng, DNS, TLS, pool hoặc CPU xử lý dữ liệu.

Kể từ **Java 21**, **virtual threads** đem lại một hướng thực tế khác: code blocking vẫn có phong cách tuần tự nhưng có thể phục vụ nhiều thao tác I/O chờ mà không cần một platform thread cho mỗi tác vụ. Đây là một lựa chọn đáng cân nhắc cho ứng dụng imperative có nhiều request đồng thời. Virtual threads vẫn không loại bỏ giới hạn kết nối, tốc độ upstream, bộ nhớ, timeout và các điểm có thể khiến virtual thread bị pin hoặc giữ tài nguyên lâu.

Tương tự, reactive không thay thế thiết kế pool. Dù chỉ dùng vài event loop threads, hệ thống vẫn cần kiểm soát **pending requests**, **connection acquisition timeout**, số request đồng thời tới một upstream, lượng response đang buffer và khả năng downstream xử lý kịp. Trong mô hình blocking, một số vấn đề lộ rõ qua số thread chờ; trong mô hình non-blocking, chúng có thể lộ rõ qua hàng đợi, bộ nhớ và độ trễ tăng cao.

### Lỗi thường gặp khi phối hợp các mô hình

| Cách viết / nhận định | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| **sendAsync(...).join()** ngay tại nơi gọi | Biến luồng gọi thành chờ đồng bộ. | Trả Future lên tầng trên hoặc ghép bằng **thenCompose/thenApply** nếu tầng trên hỗ trợ async. |
| **CompletableFuture.supplyAsync(() -> restClient... )** là non-blocking I/O | Worker của executor vẫn phải chờ HTTP. | Gọi đúng tên là async wrapper; định cỡ executor và giới hạn request, hoặc dùng client async thực sự. |
| **webClient...block()** trong handler WebFlux | Chặn event loop hoặc gây lỗi tại runtime. | Trả **Mono/Flux**, dùng **flatMap** để ghép các thao tác. |
| **Mono.just(blockingCall())** để làm việc blocking “về sau” | **blockingCall()** đã chạy ngay khi tạo Mono, trước khi subscribe. | Dùng **Mono.fromCallable** và scheduler phù hợp nếu bắt buộc bọc API blocking. |
| Tạo **HttpClient/WebClient** mới cho từng request | Bỏ lỡ lợi ích tái sử dụng kết nối và cấu hình chung; có thể tốn tài nguyên. | Tạo client cấu hình sẵn, tái sử dụng ở phạm vi phù hợp. |
| **flatMap** không giới hạn với hàng nghìn ID | Có thể làm cạn connection pool hoặc gây quá tải upstream. | Giới hạn concurrency, theo dõi pool và rate limit. |
| Dùng **retry** cho mọi lỗi | Có thể khuếch đại sự cố hoặc lặp thao tác ghi không an toàn. | Phân loại lỗi, giới hạn số lần, dùng backoff/jitter và cân nhắc idempotency. |
| Cho rằng mọi **Flux** đều chạy đa luồng | Publisher có thể phát đồng bộ ngay trên thread đăng ký. | Hiểu scheduler và điểm chuyển execution context; đo thực tế khi cần. |

## 6. Độ tin cậy của HTTP client không phụ thuộc vào việc có reactive hay không

Cả client blocking, async và reactive đều cần chính sách mạng rõ ràng:

**Timeout.** Phân biệt ít nhất thời hạn thiết lập kết nối, thời gian đợi response/đọc dữ liệu và thời gian tối đa của toàn bộ thao tác. Trong JDK HttpClient, **connectTimeout** trên builder và **HttpRequest.Builder.timeout** có phạm vi khác nhau. Với Spring RestClient, các timeout phụ thuộc HTTP request factory; với WebClient, timeout của Reactor **Mono.timeout** cho toàn pipeline khác với timeout ở connection pool hoặc Netty response timeout. Không nên gộp mọi loại timeout thành một tham số mà không kiểm tra tầng áp dụng.

**Phân loại lỗi.** Phân biệt DNS/TCP/TLS, connection reset, timeout, HTTP status 4xx/5xx, response body sai định dạng và lỗi nghiệp vụ. JDK HttpClient thường trả **HttpResponse** ngay cả khi status là 4xx/5xx; **RestClient.retrieve()** và **WebClient.retrieve()** có xử lý status lỗi mặc định. Chuẩn hóa các loại lỗi tại ranh giới tích hợp để caller không phải phụ thuộc hoàn toàn vào exception riêng của thư viện.

**Retry.** Chỉ retry khi nguyên nhân có thể tạm thời và thao tác an toàn để lặp lại. GET thường là lựa chọn tự nhiên hơn thao tác POST tạo tài nguyên; với POST, cần giao thức hỗ trợ **idempotency key** hoặc cơ chế chống xử lý lặp đáng tin cậy. Đặt giới hạn số lần thử, deadline tổng, exponential backoff có jitter và xét **Retry-After** cho tình huống 429/503 nếu phù hợp. Không retry vô hạn hoặc retry đồng loạt khi upstream đang quá tải.

**Tài nguyên.** Tái sử dụng client; đặt giới hạn số kết nối/stream và request đồng thời; cấu hình kích thước buffer, executor/scheduler và hàng đợi; giải phóng response đúng cách với API streaming. Với blocking API, chú ý thread pool hoặc virtual thread; với reactive, chú ý event loop và những đoạn code vô tình blocking.

**Quan sát.** Ghi nhận request latency, tỉ lệ lỗi theo loại/status, số lần retry, thời gian chờ connection pool, số request đồng thời, timeout và thông tin tracing/correlation. Không ghi token xác thực, cookie hay dữ liệu nhạy cảm vào log. Trong pipeline reactive, ngữ cảnh có thể di chuyển giữa các thread; không mặc định dựa vào **ThreadLocal** như trong luồng tuần tự mà không có cơ chế truyền context phù hợp.

**Hủy bỏ.** Khi client disconnect hoặc yêu cầu nghiệp vụ đã hết deadline, cân nhắc hủy Future/Subscription và ngừng các bước không còn cần thiết. Việc hủy ở client là tín hiệu tiết kiệm tài nguyên, **không phải giao dịch rollback được bảo đảm ở server**.

## 7. Chọn mô hình theo hoàn cảnh thực tế

| Bối cảnh | Lựa chọn thường phù hợp | Lý do và điều kiện |
| --- | --- | --- |
| Ứng dụng Java thuần, số request vừa phải, luồng xử lý tuần tự | **JDK HttpClient.send** | Ít phụ thuộc, code rõ ràng, dễ kiểm soát exception; cần quản lý thời gian chờ và đồng thời. |
| Java thuần cần gọi nhiều dịch vụ mà không giữ thread gọi | **JDK HttpClient.sendAsync** | **CompletableFuture** thuận tiện ghép kết quả và lỗi; không cần chuyển cả hệ thống sang Reactor. |
| Spring MVC/service imperative, đội ngũ ưu tiên mã tuần tự | **Spring RestClient** | Tích hợp Spring và xử lý đồng bộ trực quan; có thể kết hợp virtual threads nếu môi trường hỗ trợ. |
| Spring WebFlux hoặc hệ thống đã dùng Reactor | **Spring WebClient** | Ghép pipeline, phân phối tín hiệu lỗi/hủy, tận dụng non-blocking I/O với connector phù hợp. |
| Response stream liên tục (SSE/NDJSON), cần xử lý từng phần tử | **WebClient + Flux** | Đọc và xử lý tiến dần, tận dụng toán tử reactive; vẫn phải đánh giá buffer và backpressure từ đầu đến cuối. |
| Đang dùng WebFlux nhưng dependency bắt buộc blocking | **Cô lập blocking work** hoặc đổi ranh giới kiến trúc | **boundedElastic** có thể giúp cô lập tạm thời; cần đo tải và giới hạn tài nguyên. |

Không có lựa chọn nào tối ưu chỉ vì tên gọi. Hãy đối chiếu **stack hiện tại**, lượng request đồng thời, yêu cầu streaming, kỹ năng vận hành, chi phí chuyển mô hình và cách thư viện triển khai I/O thực tế. Với ứng dụng có virtual threads, mô hình synchronous có thể đáp ứng tải cao với độ phức tạp thấp hơn; với pipeline WebFlux toàn diện, việc giữ Publisher xuyên suốt thường hợp lý hơn.

## 8. Kiểm thử đúng bản chất hành vi

Kiểm thử HTTP client nên dùng server giả lập có thể điều khiển trạng thái, độ trễ và việc ngắt kết nối (ví dụ WireMock hoặc MockWebServer), kết hợp công cụ kiểm thử phù hợp với stack. Bên cạnh unit test ánh xạ JSON, hãy xác minh các tình huống:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Response 200, 204, 404, 429, 500 | Status được diễn giải đúng; body rỗng, lỗi nghiệp vụ và exception không bị nhầm lẫn. |
| Chậm kết nối hoặc server chậm gửi response | Timeout phù hợp được kích hoạt; request không giữ tài nguyên vô hạn. |
| Kết nối reset giữa chừng, body bị cắt | Lỗi transport được phát hiện, không vô tình coi kết quả thiếu là thành công. |
| Nhiều request đồng thời tới một upstream | Concurrency và giới hạn pool hoạt động; không phát sinh hàng đợi không kiểm soát. |
| Thất bại tạm thời rồi thành công | Retry có giới hạn và backoff; không retry với lỗi vĩnh viễn hay thao tác ghi không an toàn. |
| Cancel Future/Subscription hoặc client ngắt kết nối | Quan sát giải phóng tài nguyên; không giả định server đã rollback tác vụ. |
| Gọi thư viện blocking trong pipeline WebFlux | Phát hiện event loop bị blocking bằng kiểm thử tích hợp, đo độ trễ hoặc công cụ phát hiện thích hợp. |

Đối với code reactive, kiểm thử tín hiệu **onNext/onError/onComplete**, việc subscribe và cancel; Reactor **StepVerifier** hữu ích cho các pipeline thuần Reactor. Đối với client async dùng Future, xác minh cả hoàn tất thành công lẫn hoàn tất ngoại lệ. Với client blocking, ngoài kết quả còn cần xác minh deadline và cách ứng dụng xử lý **InterruptedException** khi hủy.

## 9. Ghi nhớ khi ra quyết định

**Blocking** nói về việc luồng gọi phải chờ. **Non-blocking I/O** nói về cách transport chờ socket. **Asynchronous** nói về cách kết quả được trả về sau. **Reactive** nói về cách biểu diễn và kết hợp tín hiệu dữ liệu, lỗi, hoàn tất cùng backpressure. Chúng có thể xuất hiện đồng thời nhưng **không phải bốn mức trưởng thành của cùng một kỹ thuật**.

Khi chọn HTTP client, nên hỏi theo thứ tự: ứng dụng cần kết quả tuần tự hay handle kết quả tương lai; đang sử dụng Spring MVC, WebFlux hay Java thuần; có streaming hay nhiều request đang bay; có thể giữ một mô hình xuyên suốt hay phải tích hợp API blocking; và đã có timeout, retry, giới hạn tài nguyên, quan sát, kiểm thử lỗi mạng hay chưa. Trả lời các câu hỏi đó giúp chọn công cụ dựa trên hành vi cần thiết, thay vì chọn chỉ vì thấy tên **reactive** hoặc **non-blocking**.

### Tài liệu tham khảo

- [Java HttpClient API (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — API **send**, **sendAsync**, cấu hình client.
- [Spring Framework: REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — **RestClient**, **WebClient** và xử lý HTTP.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — mô hình reactive HTTP client.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/) — **Mono**, **Flux**, scheduler, error và backpressure.
- [Reactive Streams](https://www.reactive-streams.org/) — hợp đồng Publisher/Subscriber và demand.
