# Duy trì kết nối HTTP/1.1 và ghép nhiều luồng trên HTTP/2

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy không chỉ gửi đúng URI, method và header. Client còn phải sử dụng kết nối hợp lý, xử lý timeout và lỗi khi phía mạng thay đổi, đồng thời cho phép quan sát hiệu quả thực tế. Bài này thuộc chương **Vòng đời lời gọi**, tập trung vào hai cơ chế nền tảng: **duy trì kết nối (persistent connection) của HTTP/1.1** và **ghép nhiều luồng (multiplexing) của HTTP/2**.

Hai cơ chế giải quyết những vấn đề có liên quan nhưng không giống nhau:

- **HTTP/1.1 keep-alive:** sau khi hoàn thành một HTTP exchange, kết nối còn sống có thể được dùng lại cho exchange tiếp theo, giảm số lần thiết lập TCP/TLS.
- **HTTP/2 multiplexing:** nhiều HTTP stream có thể đang hoạt động cùng lúc trên một kết nối, các frame từ các stream được xen kẽ; nhờ vậy một response chậm không nhất thiết buộc các response khác chờ đến lượt ở tầng HTTP.

Không nên suy ra rằng HTTP/2 luôn nhanh hơn, hoặc một HTTP client dùng keep-alive thì mặc nhiên hỗ trợ nhiều request đồng thời trên cùng một kết nối. Hiệu quả phụ thuộc vào phiên bản đã thương lượng, đặc tính server, network, pool và cách ứng dụng đọc dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả các bước chọn, thiết lập, sử dụng lại và đóng một kết nối HTTP client.
2. Giải thích chính xác lợi ích và giới hạn của persistent connection trong HTTP/1.1, kể cả trường hợp server đóng kết nối nhàn rỗi.
3. Phân biệt HTTP/1.1 pipelining với HTTP/2 multiplexing và hiện tượng head-of-line blocking.
4. Giải thích stream, frame, flow control, giới hạn concurrent streams và tín hiệu đóng kết nối của HTTP/2.
5. Cấu hình JDK HttpClient ưu tiên HTTP/2, kiểm tra phiên bản thực tế, và hiểu vai trò của Spring RestClient/WebClient.
6. Thiết kế thử nghiệm cho timeout, pool saturation, kết nối bị cắt và HTTP/2 downgrade.

## 2. Kết nối nằm ở đâu trong vòng đời lời gọi?

Một yêu cầu HTTPS thường đi qua một chuỗi công việc như sau; thứ tự chi tiết và việc một pha có xảy ra hay không tùy môi trường:

~~~mermaid
flowchart TD
    A["Ứng dụng tạo request"] --> B{"Pool có kết nối tái sử dụng được?"}
    B -- "Có" --> F["Gửi HTTP request / mở HTTP/2 stream"]
    B -- "Không" --> C["DNS / định tuyến / proxy (nếu cần)"]
    C --> D["Thiết lập TCP"]
    D --> E["TLS, ALPN và chọn giao thức (HTTPS)"]
    E --> F
    F --> G["Nhận headers và response body"]
    G --> H{"Exchange hoàn tất, kết nối còn dùng được?"}
    H -- "Có" --> I["Giữ/đưa kết nối về pool hoặc tiếp tục stream khác"]
    H -- "Không" --> J["Đóng hoặc loại bỏ kết nối"]
~~~

**TCP connection** là kênh truyền byte theo thứ tự giữa hai đầu; với HTTPS, TLS hoạt động phía trên TCP. **HTTP exchange** là một request kèm response tương ứng. **HTTP/2 stream** là đơn vị trao đổi logic độc lập theo giao thức HTTP/2, được mang bằng các frame trên một connection.

Thời gian thiết lập kết nối mới có thể gồm DNS, TCP handshake và TLS handshake. Khi giữ được kết nối có thể dùng lại, client giảm chi phí tạo kết nối ở những lời gọi tiếp theo; tuy vậy, kết nối dùng lại vẫn có thể hỏng vì load balancer, firewall, server restart hoặc idle timeout.

**Một kết nối không tương đương một request:** với HTTP/1.1, một kết nối thường phục vụ lần lượt nhiều exchange theo thời gian; với HTTP/2, một kết nối có thể chứa đồng thời nhiều stream.

## 3. HTTP/1.1: giữ kết nối sau response

### 3.1. Persistent connection hoạt động thế nào?

HTTP/1.1 mặc định cho phép **persistent connection** trừ khi một bên báo muốn đóng, chẳng hạn dùng header **Connection: close**. Với một kết nối có thể duy trì:

1. Client gửi request A.
2. Server gửi đủ response A, bao gồm body đúng framing.
3. Hai phía giữ TCP/TLS connection còn mở.
4. Client gửi request B trên connection đó, không cần tạo kết nối mới nếu connection vẫn hợp lệ.

~~~text
HTTP/1.1 trên một TCP/TLS connection (luồng phổ biến, không pipelining)

Client  ---- Request A --------------------> Server
Client  <------------------- Response A ---- Server
Client  ---- Request B --------------------> Server
Client  <------------------- Response B ---- Server
          ^ cùng một kết nối được tái sử dụng ^
~~~

**Connection: keep-alive** trong HTTP/1.1 thường không cần gửi để bật persistent connection vì đây là hành vi mặc định. Một số hệ thống trung gian hoặc phiên bản giao thức cũ có quy tắc riêng; luôn kiểm tra hiện trạng thực tế thay vì tự thêm header này vào mọi request.

Client chỉ có thể tái sử dụng connection hiệu quả khi response trước đã được xử lý hoàn chỉnh hoặc được xử lý/đóng theo đúng API streaming của thư viện. Ví dụ, nếu đọc response dưới dạng stream nhưng không tiêu thụ hoặc đóng stream, connection có thể không được giải phóng về pool đúng lúc.

### 3.2. HTTP/1.1 có thể gửi song song trên một connection không?

HTTP/1.1 có khái niệm **pipelining**: gửi nhiều request liên tiếp trước khi response đầu tiên hoàn thành. Tuy nhiên, response của các request pipelined phải được trả theo **đúng thứ tự** request. Do rủi ro tương thích với các server/proxy cũ và vấn đề head-of-line blocking, nhiều HTTP client hiện đại không sử dụng pipelining theo mặc định.

Vì vậy, mô hình thực tế thông dụng là **mỗi kết nối HTTP/1.1 xử lý một exchange đang hoạt động tại một thời điểm**. Khi có nhiều request cần chạy đồng thời, client thường sử dụng **nhiều connection** trong pool.

~~~text
HTTP/1.1: hai request đồng thời, hai connection (mô hình thường gặp)

Connection #1  ---- Request A ---->  Server
               <---- Response A ---

Connection #2  ---- Request B ---->  Server
               <---- Response B ---
~~~

Đừng nhầm **kết nối duy trì qua nhiều exchange** với **nhiều exchange đang hoạt động song song**. Đó là hai khả năng riêng biệt.

### 3.3. Keep-alive có nghĩa là giữ kết nối mãi mãi?

Không. Server hoặc một proxy có thể chủ động đóng connection sau một khoảng nhàn rỗi, khi đạt giới hạn số request hoặc lúc cần giải phóng tài nguyên. Client cũng có thể loại bỏ kết nối khỏi pool theo idle timeout hoặc vòng đời cấu hình riêng.

Một tình huống thường gặp:

- Client giữ connection A trong pool.
- Load balancer đóng A vì idle timeout.
- Client tưởng A còn hợp lệ và thử dùng lại.
- Request gặp lỗi I/O hoặc thư viện phát hiện connection đã đóng, sau đó có thể tạo connection mới tùy implementation.

Trường hợp này không chứng minh dịch vụ từ xa bị ngừng; nó cho thấy pool và thiết bị mạng đang có trạng thái khác nhau. Hành vi retry phụ thuộc loại request, khả năng idempotent và chính sách của client.

**TCP keepalive** (cơ chế probe ở hệ điều hành) và **HTTP persistent connection** là hai khái niệm khác nhau. Cấu hình TCP keepalive không biến HTTP/1.1 thành HTTP/2, và cũng không đảm bảo kết nối tồn tại vô hạn. Từ “keep-alive” trong log/config cần được xác định thuộc lớp TCP, HTTP hay pool.

## 4. HTTP/2: nhiều stream trên một connection

HTTP/2 vẫn mang ý nghĩa request/response của HTTP nhưng thay cách biểu diễn trên đường truyền bằng **binary frames** và chia trao đổi logic thành **streams**. Mỗi stream có ID; các frame của nhiều stream có thể đan xen trên một TCP connection.

Ví dụ ba request A, B, C gửi gần như đồng thời:

~~~text
HTTP/2 trên cùng một TCP/TLS connection (minh họa luồng frame)

Client -> Server:
    [HEADERS A, stream=1]
    [HEADERS B, stream=3]
    [HEADERS C, stream=5]

Server -> Client (frame có thể xen kẽ):
    [HEADERS B, stream=3]
    [DATA B, stream=3]
    [HEADERS A, stream=1]
    [DATA A, stream=1]
    [HEADERS C, stream=5]
    [DATA C, stream=5]
    [DATA A, stream=1]
    [DATA C, stream=5]
    ...

Ứng dụng ghép các frame theo stream ID để nhận response A, B, C.
~~~

Các stream do client khởi tạo thông thường có ID lẻ; ví dụ 1, 3, 5 chỉ nhằm minh họa. Các frame không được gửi “đồng thời” ở cấp byte trên cùng TCP connection: chúng **được xen kẽ theo lịch gửi**. Đây là khác biệt quan trọng so với nhiều TCP connection song song.

### 4.1. HTTP/2 cải thiện vấn đề chờ đầu hàng ở lớp HTTP

Trong HTTP/1.1 pipelining, nếu response A chậm thì response B, dù đã xử lý xong ở server, vẫn phải chờ đúng thứ tự để gửi. Hiện tượng này gọi là **head-of-line blocking ở lớp HTTP**.

Trong HTTP/2, response B có thể gửi frame và hoàn tất trước response A, dù request A được tạo trước. Mỗi stream có trạng thái riêng, nên ứng dụng có thể tiếp tục xử lý response B.

Tuy nhiên, **HTTP/2 vẫn chạy trên TCP**. TCP cung cấp một luồng byte có thứ tự: nếu một segment TCP bị mất, việc tái truyền có thể tạm thời chặn dữ liệu của **tất cả** HTTP/2 streams dùng connection đó. Vì vậy, HTTP/2 giảm head-of-line blocking do thứ tự response ở lớp HTTP, **không xóa hoàn toàn head-of-line blocking ở lớp vận chuyển**.

Khi độ trễ do packet loss lớn, một connection HTTP/2 chia sẻ có thể là nút thắt. Việc so sánh phải dựa trên workload, RTT, packet loss và phép đo thực tế, không chỉ dựa vào số phiên bản.

### 4.2. Stream khác connection thế nào?

| Thuộc tính | Connection TCP/TLS | HTTP/2 stream |
| --- | --- | --- |
| Phạm vi | Kênh vận chuyển giữa các endpoint | Một request/response logic trong connection |
| Định danh | Socket/connection do hệ thống và client quản lý | Stream ID do HTTP/2 quy định |
| Số lượng | Pool có thể giữ một hoặc nhiều connection | Nhiều stream có thể hoạt động trên một connection |
| Lỗi | TCP reset thường ảnh hưởng mọi stream trên connection | Reset riêng một stream thường không bắt buộc đóng toàn connection |
| Kết thúc | Close/timeout/GOAWAY và giải phóng tài nguyên | Stream kết thúc khi đủ frame và trạng thái đóng tương ứng |
| Điều khiển lưu lượng | TCP congestion control; HTTP/2 flow control ở cấp connection | HTTP/2 flow control ở cấp stream |

Một HTTP/2 connection không bắt buộc chỉ có một stream, nhưng cũng **không bảo đảm vô hạn stream**.

### 4.3. SETTINGS và giới hạn concurrent streams

HTTP/2 cho phép peer thông báo **SETTINGS_MAX_CONCURRENT_STREAMS** để giới hạn số stream đồng thời mà peer chấp nhận. Nếu client tạo nhiều request hơn khả năng cho phép, connector có thể phải xếp hàng, điều phối hoặc sử dụng connection khác tùy implementation và cấu hình.

Ví dụ server giới hạn 100 concurrent streams. Có 300 request đồng thời tới cùng service **không có nghĩa** client sẽ chạy ngay 300 streams trên một connection. Các request còn lại có thể chờ. Nếu cấu hình hàng đợi quá dài, request có thể hết deadline trước khi tới server.

Tương tự, **flow control** ở HTTP/2 dùng cửa sổ lưu lượng ở cấp stream và connection, được cập nhật thông qua **WINDOW_UPDATE**. Một consumer đọc body chậm có thể khiến phía gửi phải ngừng truyền thêm DATA cho stream đó; giới hạn cửa sổ cấp connection cũng có thể tác động tới stream khác. Flow control là điều tiết bộ nhớ và tốc độ tiếp nhận dữ liệu ở tầng HTTP/2; nó khác với congestion control của TCP.

**Backpressure ở ứng dụng reactive** giúp ứng dụng điều phối lượng dữ liệu tiêu thụ, nhưng không nên đồng nhất máy móc mọi tín hiệu reactive với một frame WINDOW_UPDATE. Mapping cụ thể phụ thuộc transport và codec.

### 4.4. Header compression, TLS và thương lượng phiên bản

HTTP/2 sử dụng **HPACK** để nén header, tránh truyền lặp lại nhiều tên/giá trị header trong cùng ngữ cảnh. Điều này hữu ích khi ứng dụng gọi nhiều API có bộ header tương tự, nhưng không loại bỏ mọi chi phí TLS, JSON hoặc ứng dụng.

Với HTTPS, client và server thường thương lượng HTTP/2 qua **ALPN** trong TLS handshake. Client có thể **ưu tiên** HTTP/2 nhưng server, proxy hoặc điều kiện mạng chỉ hỗ trợ HTTP/1.1. Khi có fallback, request vẫn có thể thành công ở HTTP/1.1.

HTTP/2 cũng có cơ chế hoạt động trên cleartext (h2c) trong những môi trường phù hợp, nhưng hỗ trợ và cách cấu hình tùy client/server. Với tích hợp dịch vụ qua Internet, nên lấy HTTPS và ALPN làm tình huống chính để học, đồng thời **đọc phiên bản của response đã nhận** khi xác thực hành vi.

**Không gửi header Connection, Keep-Alive, Upgrade hoặc các connection-specific headers của HTTP/1.x vào request HTTP/2**. HTTP/2 cấm những header dạng này, ngoại trừ quy tắc đặc biệt cho TE: trailers. Client library có thể tự xử lý, từ chối hoặc chuẩn hóa; ứng dụng không nên ép thêm Connection: keep-alive để “bật HTTP/2”.

## 5. So sánh hai cơ chế qua tình huống thực tế

Giả sử service tích hợp cần gửi sáu request độc lập tới cùng đối tác. Mỗi request mất khoảng 100 ms ở server. Bỏ qua chi phí DNS/TCP/TLS, hạn chế phía server, nghẽn mạng và phần mềm:

| Cách thực hiện | Hình dung trên mạng | Thời gian lý tưởng chỉ để hoàn tất sáu response |
| --- | --- | --- |
| HTTP/1.1, một persistent connection, gửi lần lượt | A → B → C → D → E → F | Xấp xỉ 600 ms |
| HTTP/1.1, pool sáu connection, gửi song song | A–F trên sáu connection | Xấp xỉ 100 ms |
| HTTP/2, một connection, sáu stream đồng thời | A–F trên sáu stream cùng connection | Xấp xỉ 100 ms |

Đây là **mô hình tư duy**, không phải benchmark. HTTP/2 không tự làm mỗi request xử lý nhanh hơn. Ưu thế có thể đến từ giảm nhu cầu mở nhiều TCP/TLS connection và cho phép nhiều exchange chồng lấp trên một connection. Ngược lại, giới hạn streams, flow control, một TCP connection chịu packet loss, proxy hoặc server quá tải đều có thể khiến kết quả khác.

Với API yêu cầu thứ tự hoặc có side effect, “gửi được song song” cũng không đồng nghĩa “nên gửi song song”. Cần bảo đảm phụ thuộc nghiệp vụ và idempotency trước khi tối ưu concurrency.

## 6. Thực hành với JDK HttpClient

JDK HttpClient từ Java 11 hỗ trợ HTTP/2 và HTTP/1.1. Ta có thể **ưu tiên HTTP/2** khi tạo client, tái sử dụng client cho nhiều request và kiểm tra phiên bản thực tế của từng response.

Ví dụ dưới đây phù hợp JDK 17+, dùng URL minh họa cần thay bằng service thực trước khi chạy:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public class ProtocolDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest first = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpRequest second = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders/43"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> a =
                client.sendAsync(first, HttpResponse.BodyHandlers.ofString());

        CompletableFuture<HttpResponse<String>> b =
                client.sendAsync(second, HttpResponse.BodyHandlers.ofString());

        CompletableFuture.allOf(a, b).join();

        for (HttpResponse<String> response : List.of(a.join(), b.join())) {
            System.out.println("Negotiated: " + response.version());
            System.out.println("Status: " + response.statusCode());
            System.out.println("Bytes (chars): " + response.body().length());
        }
    }
}
~~~

**Cần đọc đúng các tín hiệu:**

- **HttpClient.Version.HTTP_2** trên builder là *phiên bản được ưu tiên*; **response.version()** cho biết phiên bản thực tế đã dùng cho exchange, có thể là HTTP_1_1 khi fallback. Không thể chỉ dựa vào thuộc tính builder để khẳng định request đã multiplex.
- **sendAsync** gửi lời gọi bất đồng bộ; hai request có thể đang hoạt động đồng thời. Tuy nhiên, việc chúng có thực sự dùng **cùng một HTTP/2 connection** còn phải xác nhận bằng log/telemetry ở transport hoặc phía server.
- **HttpResponse.BodyHandlers.ofString()** đọc toàn bộ body thành chuỗi. Với dữ liệu lớn/streaming, cần chọn body handler phù hợp và tiêu thụ hoặc đóng body đúng cách để giải phóng tài nguyên.
- **connectTimeout** giới hạn kết nối ở pha tương ứng; **request.timeout** đặt giới hạn thời gian request theo semantics của JDK. Chúng không tự giới hạn toàn bộ một workflow gồm nhiều lần thử và thời gian xử lý phía ứng dụng.
- Ví dụ sử dụng **allOf(...).join()** để minh họa concurrency, chưa triển khai deadline tổng, cancellation và chính sách retry của ứng dụng sản xuất.
- Khi nhận HTTP 429, 503 hoặc 500, **sendAsync** vẫn có thể hoàn tất bình thường với HttpResponse chứa status. HTTP status lỗi và exception do DNS/TLS/socket là hai nhóm tín hiệu cần xử lý riêng.

Một cách kiểm chứng có giá trị là chạy đoạn mã với hai endpoint thử nghiệm: server thứ nhất hỗ trợ ALPN h2, server thứ hai chỉ hỗ trợ HTTP/1.1. So sánh **response.version()**, thời gian hoàn tất và connection identifiers trên server.

## 7. Vai trò của Spring RestClient và WebClient

Trong ứng dụng Spring, API cấp cao và bộ máy truyền tải được cấu hình tách biệt. Vì vậy **API Spring không tự khẳng định phiên bản HTTP trên mạng**.

### 7.1. RestClient dùng JDK transport

~~~java
java.net.http.HttpClient jdkEngine = java.net.http.HttpClient.newBuilder()
        .version(java.net.http.HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(new JdkClientHttpRequestFactory(jdkEngine))
        .build();

String orderJson = restClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .body(String.class);
~~~

**RestClient** cung cấp API đồng bộ; **JdkClientHttpRequestFactory** là cầu nối đến **JDK HttpClient**. Đoạn mã này ưu tiên HTTP/2 ở transport nhưng **một lời gọi RestClient đồng bộ vẫn chặn luồng đang gọi** cho tới khi có kết quả. Muốn có nhiều lời gọi đồng thời, ứng dụng cần mô hình concurrency phù hợp; không phải chỉ cấu hình HTTP/2 là tự động biến mã tuần tự thành song song.

Spring **retrieve()** mặc định ánh xạ 4xx/5xx sang exception, khác với JDK send/ sendAsync trả HttpResponse chứa status. Đây là khác biệt ở tầng API, không chứng minh exchange dùng HTTP/1.1 hay HTTP/2.

### 7.2. WebClient dùng Reactor Netty transport

Trong ứng dụng Spring WebFlux, có thể chọn connector Reactor Netty, cấu hình các protocol được phép và thực hiện lời gọi theo mô hình reactive. Ví dụ minh họa (import tương ứng Spring WebFlux và Reactor Netty):

~~~java
reactor.netty.http.client.HttpClient nettyEngine =
        reactor.netty.http.client.HttpClient.create()
                .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
                .secure();

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyEngine))
        .build();

Mono<String> order = webClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .bodyToMono(String.class);
~~~

**WebClient** là API reactive, **ReactorClientHttpConnector** là adapter, còn **Reactor Netty** quản lý transport. Với HTTPS, khả năng thương lượng h2 còn phụ thuộc cấu hình TLS/ALPN và phía server; cần đo hoặc kiểm tra protocol đang dùng. **Mono** không đồng nghĩa exchange đã diễn ra ngay lúc tạo biến: execution phụ thuộc subscription.

Cấu hình pool, idle timeout, connect/response timeout và lifecycle được đặt ở transport hoặc tài nguyên tương ứng. Không tạo một Netty engine và connection pool mới cho từng request. Trong reactive code, việc gọi **block()** trên event-loop có thể làm nghẽn khả năng xử lý đồng thời.

Trong các phiên bản Spring/Reactor Netty khác nhau, default connector, backend và chi tiết cấu hình có thể thay đổi. Chọn rõ engine và xác thực giao thức thực tế bằng thử nghiệm.

## 8. Pool và vòng đời connection trong hệ thống tích hợp

HTTP client có thể quản lý pool theo origin/authority, proxy, TLS và tiêu chí nội bộ khác. Một số thư viện cho phép **connection coalescing** với HTTP/2 để dùng một connection cho nhiều origin trong điều kiện chứng chỉ, DNS/authority và chính sách an toàn phù hợp; **không mặc định** rằng các hostname khác nhau luôn chia sẻ kết nối.

Một thiết kế HTTP client bền vững nên trả lời được:

| Quyết định | Với HTTP/1.1 | Với HTTP/2 |
| --- | --- | --- |
| Số kết nối | Cần cân bằng số connection song song và tải server | Có thể chở nhiều stream trên connection, nhưng không mặc nhiên chỉ dùng một connection |
| Độ song song | Thường theo số connection có thể sử dụng | Theo số stream đồng thời, giới hạn peer và tài nguyên |
| Thời gian nhàn rỗi | Idle connection có thể bị server/LB đóng | Connection HTTP/2 nhàn rỗi cũng có thể bị đóng |
| Đọc response | Phải hoàn tất/đóng body để dùng lại tài nguyên | Phải tiêu thụ/đóng/hủy stream, tôn trọng flow control |
| Hết hạn thời gian | Connect, queue/pool acquire, response/read, deadline tổng | Các timeout tương tự cộng theo dõi stream và flow control |
| Tắt client | Đóng hoặc giải phóng pool/engine theo lifecycle | Ngừng tạo stream mới, drain và đóng kết nối theo implementation |

**Không tạo client mỗi lần gọi:** Client/transport nên được tái sử dụng trong phạm vi dịch vụ hoặc thành phần, với lifecycle rõ ràng. Tạo liên tục nhiều connection mới có thể làm tăng latency, tải TLS và số socket.

**Không chỉ tăng maxConnections:** Khi backend bão hòa, tăng connection hoặc stream có thể làm trầm trọng quá tải. Cần đặt giới hạn in-flight requests, hàng đợi, timeout và cơ chế load shedding phù hợp.

**Không giữ body stream vô hạn:** Streaming giúp giảm bộ nhớ, nhưng cần xử lý backpressure và bảo đảm close/cancel đúng lúc; nếu consumer không đọc, tài nguyên ở client và peer có thể bị chiếm giữ.

## 9. Xử lý khi HTTP/2 stream và connection gặp lỗi

HTTP/2 có cơ chế kết thúc trao đổi thông thường và báo lỗi ở nhiều mức:

- **END_STREAM:** đánh dấu bên gửi đã hoàn tất phần gửi của stream; toàn bộ response có thể gồm nhiều HEADERS/DATA trước đó.
- **RST_STREAM:** hủy hoặc báo lỗi một stream. Các stream khác trên cùng connection có thể tiếp tục nếu connection vẫn lành mạnh.
- **GOAWAY:** peer thông báo sẽ ngừng nhận stream mới trên connection; các stream đã tồn tại có quy tắc xử lý/drain theo thông tin trong frame, gồm last-stream-ID. Client thường phải chuyển request mới sang connection khác.
- **TCP reset / lỗi TLS / mất kết nối:** có thể làm hỏng **tất cả** in-flight streams trên connection đó, khác với chỉ reset một stream.
- **HTTP 429/503/504:** là response có status, cần chính sách lỗi ứng dụng; không phải cứ xuất hiện status này là connection đã hỏng.

Đặc biệt, khi connection đứt giữa chừng, **không thể suy ra request chưa đến server**. Server có thể đã thực hiện thao tác, nhưng response không đến client. Với POST tạo đơn/thu tiền, retry tự động có thể gây bản ghi trùng nếu không dùng idempotency key hoặc cơ chế tương đương.

Một số stream sau tín hiệu GOAWAY có thể được thực hiện lại một cách an toàn theo quy định giao thức và client, nhưng với operation có side effect cần kiểm tra stream đã được xử lý hay chưa, semantics của operation và khả năng chống lặp. Đừng cấu hình retry mọi timeout hoặc RST_STREAM mà không phân loại.

## 10. Quan sát và kiểm thử đúng tầng

Để chứng minh một ứng dụng đang dùng multiplexing, **chỉ xem response nhanh hơn là không đủ**. Nên quan sát kết hợp:

1. **Trên client:** phiên bản HTTP thực tế, latency tổng, lỗi timeout, số kết nối active/idle, số request đợi connection hoặc đợi stream, lỗi TLS/ALPN; mức độ metrics phụ thuộc thư viện.
2. **Trên server hoặc test proxy:** connection ID, HTTP protocol, stream ID, thời điểm request đến và response kết thúc.
3. **Trong logic ứng dụng:** số request đang in-flight, thời gian chạy/đợi, tỷ lệ 429/503, số lần retry, deadline và cancellation.
4. **Tại ranh giới mạng:** trạng thái TCP reset, TLS handshake, đóng idle connection và ảnh hưởng của proxy/load balancer.

Các phép thử nên sử dụng HTTP test server **thực sự nói HTTP/2** và kiểm soát được delay/frame/connection, không chỉ mock một hàm trả về response. Mock đơn vị hữu ích để xác nhận mapping DTO và status; nó không chứng minh HTTP/2 negotiation hay pooling.

| Kịch bản thử nghiệm | Cách thiết lập | Điều cần xác minh |
| --- | --- | --- |
| Reuse HTTP/1.1 | Gọi nhiều request tuần tự qua cùng client, server giữ connection sống | Các exchange có thể dùng lại cùng connection, không handshake lại mỗi lần |
| Server đóng idle connection | Server/LB đóng connection sau thời gian nhàn rỗi | Client loại bỏ connection hỏng, không treo, retry đúng policy |
| HTTP/2 multiplexing | Server h2 trì hoãn response A nhưng trả B nhanh | B có thể hoàn tất khi A vẫn đang chờ; nhiều stream chạy trên một connection |
| HTTP/2 downgrade | Server chỉ cho HTTP/1.1 qua ALPN | Client báo protocol thực tế là HTTP/1.1, không giả định đã dùng h2 |
| Giới hạn concurrent streams | Server h2 hạ SETTINGS_MAX_CONCURRENT_STREAMS | Request vượt giới hạn được xếp hàng/điều phối; deadline và metrics rõ ràng |
| Stream bị reset | Server gửi RST_STREAM cho một exchange | Ứng dụng phân loại lỗi stream, các stream còn lại có thể tiếp tục |
| Connection bị reset | Ngắt TCP/TLS khi nhiều stream đang chạy | Nhiều stream có thể lỗi; retry chỉ khi phù hợp idempotency |
| Response body chậm | Server gửi body từ từ hoặc client tiêu thụ chậm | Flow control, response timeout, cancellation và memory behavior phù hợp |
| Pool bão hòa | Tạo tải vượt giới hạn connection/streams | Không có hàng đợi vô hạn; timeout và backpressure có thể quan sát |

Nếu hệ thống đi qua API gateway/proxy, phiên bản giao thức có thể **khác nhau ở từng chặng**: client ↔ gateway chạy HTTP/2, gateway ↔ backend lại chạy HTTP/1.1. Hãy nói rõ bạn đang đo **chặng nào** trước khi kết luận server “hỗ trợ h2”.

### 10.1. Một checklist trước khi đưa vào production

- Xác định yêu cầu về throughput, latency P95/P99, số request in-flight và giới hạn đối tác.
- Chọn engine JDK HttpClient, Apache HttpClient, Reactor Netty hoặc backend khác dựa trên tính năng thật sự cần.
- Cấu hình rõ connect timeout, response/read timeout, pool/stream acquire timeout (nếu có) và deadline tổng của thao tác.
- Giới hạn concurrency phù hợp với downstream; đo hiệu ứng của HTTP/1.1 pool và HTTP/2 streams dưới tải gần thực tế.
- Tách lỗi network, stream và HTTP response; retry có kiểm soát cho thao tác an toàn hoặc idempotent.
- Dùng TLS đúng chính sách, xác thực certificate, kiểm tra ALPN khi cần h2 và giám sát fallback.
- Quản lý vòng đời client/pool, tiêu thụ hoặc đóng response bodies, drain khi shutdown.

## 11. Câu hỏi tự kiểm tra và bài tập

**Câu 1.** HTTP/1.1 persistent connection có đồng nghĩa hai response chạy song song trên cùng connection không?

**Đáp án:** Không. Persistent connection là tái sử dụng connection theo thời gian. Pipelining HTTP/1.1 tồn tại nhưng response phải đúng thứ tự và nhiều client không sử dụng nó; thông thường client dùng nhiều connection để xử lý request song song.

**Câu 2.** Vì sao HTTP/2 vẫn có head-of-line blocking khi mất gói TCP?

**Đáp án:** Mỗi stream là logic riêng tại HTTP/2, nhưng toàn bộ frames vẫn nằm trong một luồng byte TCP có thứ tự. Một segment bị mất có thể ngăn các segment phía sau được giao lên lớp HTTP/2 cho đến khi tái truyền xong.

**Câu 3.** Ứng dụng đặt HTTP_2 trong JDK HttpClient nhưng log cho thấy HTTP_1_1. Đây có phải lỗi lập trình?

**Đáp án:** Chưa chắc. HTTP_2 là ưu tiên; ALPN, khả năng của server/proxy và kết quả thương lượng quyết định phiên bản thực tế. Kiểm tra response.version(), TLS/ALPN và tuyến proxy.

**Câu 4.** Một stream HTTP/2 bị RST_STREAM có nhất thiết phải đóng TCP connection?

**Đáp án:** Không. Reset stream có thể chỉ ảnh hưởng stream đó; nếu lỗi ở mức connection/TCP thì các stream khác mới có thể cùng bị ảnh hưởng.

**Bài thực hành:** Tạo một HTTPS test server hỗ trợ HTTP/1.1 và HTTP/2, có endpoint A trả response sau 1 giây và endpoint B trả sau 50 ms. Dùng một JDK HttpClient tái sử dụng, gọi A/B đồng thời bằng sendAsync(), ghi response.version(), thời điểm hoàn tất và connection/stream ID tại server. Chạy lại với server chỉ hỗ trợ HTTP/1.1 và một pool giới hạn một connection. Sau đó cho server chủ động đóng idle connection, rồi gửi lại request và phân loại kết quả. Trong báo cáo, tách rõ kết quả đo thực tế khỏi kỳ vọng về giao thức.

> **Ghi nhớ:** HTTP/1.1 keep-alive giúp **tái sử dụng** kết nối; HTTP/2 multiplexing cho phép **nhiều stream chồng lấp** trên kết nối. Cả hai vẫn cần giới hạn tài nguyên, timeout, xử lý lỗi và đo đạc ở transport thật để vận hành đáng tin cậy.
