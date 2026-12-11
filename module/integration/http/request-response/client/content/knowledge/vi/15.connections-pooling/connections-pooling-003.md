# Connection leasing, hàng chờ cấp kết nối và giới hạn chờ

Giả sử dịch vụ tích hợp gọi API tồn kho 150 lần mỗi giây. Mỗi phản hồi thường mất 100–250 ms, nhưng khi upstream chậm đến 3 giây, những request mới bắt đầu **chờ được cấp connection từ pool**. Dù không có lỗi DNS hay TCP, số request pending tăng; nhiều caller hết hạn trước khi được gửi đi. Nếu ứng dụng retry ngay sau mỗi lỗi, tình trạng quá tải còn bị khuếch đại.

Bài học thuộc chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo phạm vi module, chúng ta thiết kế HTTP client tin cậy cho tích hợp dịch vụ: từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Trọng tâm ở đây là **connection leasing**, **hàng chờ xin kết nối** và **giới hạn chờ**, không chỉ là cách tăng số lượng socket.

Sau bài học, bạn có thể:

- Phân biệt **connection acquisition/lease**, **idle**, **leased/active**, **pending** và tổng connections.
- Giải thích vòng đời acquire → tạo/kết nối hoặc tái sử dụng → gửi request → đọc response body → release/close.
- Phân biệt **connection request/acquire timeout**, **connect timeout**, **read/response timeout** và **overall deadline**.
- Cấu hình **Apache HttpClient 5** và **Reactor Netty ConnectionProvider** với pool và hàng chờ có giới hạn.
- Hiểu khác biệt của **JDK HttpClient**, **OkHttp Dispatcher** và **HTTP/2 multiplexing**.
- Phối hợp pool với bulkhead, rate limiter, retry budget, cancellation và quản lý response body.
- Quan sát pool saturation, chẩn đoán lỗi, sizing, và kiểm thử tình trạng hết kết nối bằng server thật.

> **Phiên bản minh họa:** Java 17+, Spring Framework 6.x, Apache HttpClient 5.x, Reactor Netty 1.1/1.2 và API phổ biến của OkHttp. Cách đặt timeout hoặc tính tài nguyên có thể khác theo phiên bản và HTTP transport, nên đối chiếu JavaDoc của bộ dependency thực tế. Các tên miền api.example.com chỉ để minh họa.

## 1. Connection leasing là gì?

Trong một HTTP client có pool, **connection leasing** là việc cấp quyền sử dụng một connection thích hợp cho một request/exchange. Một kết nối nhàn rỗi có thể được dùng lại; nếu không có và pool còn capacity, client mở kết nối mới; nếu pool đã chạm giới hạn, request có thể chuyển sang trạng thái **pending acquisition** để chờ connection được release.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Acquire / lease** | Yêu cầu rồi nhận quyền dùng connection. | HTTP/1.1 GET xin connection tới một host. |
| **Release** | Trả connection đủ điều kiện về pool khi exchange kết thúc, hoặc loại bỏ khi không thể tái sử dụng. | Đọc hết response rồi đóng body. |
| **Idle / available** | Connection đang mở, không bận theo định nghĩa pool. | Socket keep-alive chờ request mới. |
| **Leased / active** | Connection đang phục vụ exchange hoặc đang được giữ để phục vụ. | GET đang nhận response body. |
| **Pending acquisition** | Request đang đợi vì chưa được cấp connection. | Tất cả connection phù hợp đang bận. |
| **Pool capacity** | Giới hạn connection có thể quản lý trong một phạm vi. | 20 connections cho một route. |
| **Connection establishment** | Tạo TCP connection, TLS hoặc proxy tunnel khi cần. | Kết nối HTTPS mới. |
| **Acquire timeout** | Thời hạn chờ connection được cấp. | Đợi tối đa 500 ms ở hàng chờ. |

**Leasing không đồng nghĩa TCP connect.** Một lease có thể dùng lại connection idle và không mở socket mới. Ngược lại, pool quyết định tạo connection mới thì vẫn phải qua TCP connect/TLS mới dùng được.

~~~mermaid
flowchart TD
    R["Request bắt đầu"] --> A["Xin connection từ pool"]
    A --> Q{"Có connection phù hợp đang idle?"}
    Q -->|Có| L["Lease connection dùng lại"]
    Q -->|Không, còn capacity| N["Mở connection TCP/TLS mới"]
    Q -->|Đã đạt giới hạn| P{"Pending queue còn chỗ?"}
    P -->|Không| F["Lỗi queue full / fail-fast"]
    P -->|Có| W["Chờ connection được trả lại"]
    W --> T{"Đã hết acquire timeout?"}
    T -->|Có| U["Lỗi acquire timeout"]
    T -->|Không| A
    N -->|Thành công| L
    N -->|Lỗi TCP/TLS| E["Lỗi transport"]
    L --> H["Gửi request, nhận status và body"]
    H --> D{"Exchange hoàn tất, socket còn khỏe?"}
    D -->|Có| I["Release để reuse"]
    D -->|Không / cancel / lỗi| X["Close hoặc discard"]
~~~

Sơ đồ mô tả nguyên lý cơ bản, chủ yếu theo cách hình dung HTTP/1.1. **HTTP/2 có nhiều stream đồng thời trên một socket**, nên một connection active không nhất thiết chỉ mang một request; các chi tiết lease/stream phụ thuộc transport.

### 1.1. Một pool có thể chia theo route hoặc remote address

Apache HttpClient thường có giới hạn **max total** và **max per route**; Reactor Netty ConnectionProvider thường quản lý các pool theo **remote endpoint**. Route có thể phụ thuộc host, port, scheme và proxy/tunnel theo implementation. Một hệ thống 10 application instances mỗi instance mở tối đa 20 connections có thể tạo tổng cộng nhiều hơn 20 connections tới cùng upstream.

**Không so một chỉ số giới hạn per-route với tổng socket của mọi host** rồi kết luận pool đang bị lỗi. Trước tiên phải biết phạm vi và đơn vị đếm mà thư viện thực tế sử dụng.

## 2. Phân biệt active, idle, pending và total

Giả sử một pool HTTP/1.1 tối đa tám connections cho một route:

~~~text
Trạng thái bình thường:
  active / leased:  6   [A A A A A A]
  idle:             2   [I I]
  pending:          0
  total open:       8

Yêu cầu mới có thể sử dụng một connection idle.
~~~

Khi cả tám connections đều đang dùng:

~~~text
Trạng thái bão hòa:
  active / leased:  8   [A A A A A A A A]
  idle:             0
  pending:          4   [Q Q Q Q]
  total open:       8

Yêu cầu tiếp theo: xếp chờ nếu còn queue capacity,
hoặc thất bại khi queue đã đầy.
~~~

Trong mô hình đơn giản, **total open gần bằng active + idle** tại một thời điểm ổn định. Nhưng khi đang kết nối/đóng, hoặc với HTTP/2 multiplexing, các metric có thể có ngữ nghĩa khác. Đừng coi phương trình này là một invariant xuyên thư viện.

### 2.1. Pending request có thể chưa gửi byte nào

Một yêu cầu đang pending có thể **chưa TCP connect và chưa gửi HTTP request tới server**. Vì thế:

- **Pending acquire timeout** là lỗi nguồn lực phía client, **không phải HTTP 503** do upstream trả.
- Một upstream có thể không thấy request lỗi này trong access log.
- Retry request pending thất bại ngay tức thì có thể làm hàng chờ dài hơn.
- Khi caller đã hết deadline, request pending cần được hủy để không phát sinh I/O muộn.

### 2.2. Active không nhất thiết đang trao đổi byte

Một connection có thể đang leased trong lúc chờ response headers, đọc chậm một body lớn, phục vụ một stream kéo dài, hoặc vì ứng dụng quên đóng response. Active cao liên tục không đủ chứng minh connection leak; phải đo **thời gian giữ lease, response latency, body progress và cancellation**.

## 3. Hàng chờ cấp kết nối: sức chứa và thời gian chờ

Khi connection không sẵn sàng, pool thường quyết định có giữ yêu cầu đang chờ hay không. Có hai giới hạn độc lập:

1. **Pending queue capacity**: tối đa bao nhiêu request đang chờ?
2. **Acquire timeout**: mỗi request được chờ trong bao lâu?

| Chính sách | Lợi ích | Rủi ro |
| --- | --- | --- |
| **Không chờ, fail-fast** | Bảo vệ tài nguyên, độ trễ dự đoán tốt. | Có thể từ chối burst cực ngắn dù connection sắp rảnh. |
| **Queue hữu hạn, timeout ngắn** | Hấp thụ spike nhỏ; dừng sớm khi quá tải. | Cần sizing dựa trên SLA, không chỉ cảm tính. |
| **Queue lớn, timeout dài** | Ít lỗi cấp kết nối tức thì. | Request cũ chờ lâu, heap tăng, p99 rất xấu. |
| **Queue vô hạn** | Trông như không từ chối request lúc đầu. | Backlog và bộ nhớ có thể tăng không giới hạn. |

Nếu incoming rate \(\lambda\) cao hơn service rate \(\mu\) trong một thời gian dài, queue có xu hướng tăng:

\[
\Delta Q \approx (\lambda-\mu)t
\]

Ví dụ 100 request/giây đến nhưng pool/upstream chỉ xử lý khoảng 80 request/giây trong điều kiện đang xét. Sau 2 giây, backlog có thể tăng gần 40 requests nếu không có reject, cancel hoặc timeout. Tăng pending capacity từ 40 lên 400 chỉ trì hoãn việc báo quá tải nếu tốc độ phục vụ vẫn thấp hơn tốc độ đến.

### 3.1. Vì sao queue quá lớn làm latency xấu?

Một request mới có thể dùng phần lớn thời gian của mình **chỉ để chờ một connection**, trước khi gửi bytes ra mạng. Nếu thời gian chờ không được tính vào deadline của caller, upstream có thể nhận request sau khi nghiệp vụ đã không còn cần kết quả. Khi upstream phục hồi, backlog lớn còn có thể tạo một đợt tải đột ngột.

Đừng cố sửa mọi lỗi queue-full bằng cách tăng hàng chờ. Cần kiểm tra **upstream throughput**, **thời gian giữ connection** và **lưu lượng retry**.

### 3.2. Pending queue không thay thế admission control

Hệ thống có thể có nhiều tầng chờ:

~~~text
Application queue -> Bulkhead queue -> HTTP pool pending queue -> Network
~~~

Nếu mỗi tầng cho chờ rất lâu và không truyền chung deadline, tổng latency có thể vượt SLA gấp nhiều lần. Nên xác định **một hoặc một vài điểm admission control có chủ đích**, giới hạn backlog và cancel công việc đã hết giá trị.

## 4. Acquire timeout, connect timeout và response timeout khác nhau

Một HTTP request có thể đi qua các giai đoạn:

~~~text
T0: bắt đầu logical request
    |
    | 500 ms chờ pool
    v
T1: acquire thành công
    |
    | 100 ms mở TCP/TLS nếu cần
    v
T2: gửi HTTP request
    |
    | 900 ms chờ response và body
    v
T3: decode + validate 100 ms
    |
T4: kết thúc sau tổng 1.600 ms
~~~

| Timeout | Giới hạn giai đoạn | Điều không được hiểu nhầm |
| --- | --- | --- |
| **Connection request/acquire timeout** | Chờ pool cấp connection. | Không phải connect timeout hoặc HTTP status. |
| **Connect timeout** | Mở kết nối TCP tới peer. | Không giới hạn thời gian queue, body hoặc retry. |
| **TLS handshake timeout** | Bắt tay TLS. | Không tự giới hạn read timeout. |
| **Read/response timeout** | Chờ dữ liệu response theo transport. | Không nhất thiết là thời hạn tổng của một stream dài. |
| **Overall deadline/call timeout** | Toàn logical operation, gồm attempts/backoff khi thiết kế đúng. | Không mặc nhiên tồn tại từ các stage timeouts. |

Nếu SLA là 1.500 ms, một request mất tổng 1.600 ms đã quá hạn dù connect timeout và response timeout đều dưới ngưỡng của riêng chúng. Cần một **deadline tổng có thể truyền xuống cancellation**.

### 4.1. Connection idle có sẵn sẽ bỏ qua một số bước

Khi reuse socket đang mở, TCP connect/TLS handshake mới thường không diễn ra, nên connect timeout không phải nguồn trì hoãn chính. Tuy nhiên, socket idle có thể đã bị server/proxy đóng; request vẫn có thể gặp lỗi reset hoặc I/O error khi sử dụng lại. **Lease thành công không bảo đảm request thành công**.

### 4.2. Acquire timeout không phải HTTP 408/504

**HTTP 408** và **504** là status có trong response do HTTP peer gửi. **Pool acquire timeout** là lỗi local do không được cấp connection kịp thời, có thể chưa gửi HTTP request. Nếu gateway muốn chuyển lỗi này thành status HTTP để trả cho caller của nó, vẫn phải giữ **nguyên nhân nội bộ** như pool_acquire_timeout để quan sát đúng.

### 4.3. Ngân sách thời gian nên gắn với SLA

Ví dụ một lookup có SLA tổng 1.500 ms:

~~~text
SLA tổng:                 1.500 ms
Ngân sách chờ acquire:     250 ms
Ngân sách kết nối/TLS:     200 ms
Ngân sách response/decode: 900 ms
Biên dự phòng:             150 ms
~~~

Đây chỉ là minh họa cách phân bổ budget, không phải quy tắc cộng cứng các timeouts vốn có thể chồng nhau. Nếu caller còn deadline 100 ms, chờ pool tới 2 giây không còn phù hợp cho request hiện tại.

## 5. Apache HttpClient 5: leasing qua connection manager

Trong Apache HttpClient 5, **PoolingHttpClientConnectionManager** quản lý connections và việc lease/release. **RequestConfig.connectionRequestTimeout** là giới hạn thời gian **chờ lấy connection từ pool**.

### 5.1. Cấu hình max total, per route và connection request timeout

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(500))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();
~~~

**Ý nghĩa cấu hình:**

- **maxConnTotal(80)**: giới hạn tổng trong phạm vi manager.
- **maxConnPerRoute(20)**: giới hạn cho một route; có thể chạm trước giới hạn tổng.
- **connectionRequestTimeout(500 ms)**: giới hạn chờ lease từ pool.
- **responseTimeout(5s)**: timeout ở giai đoạn response theo Apache transport; không thay overall deadline.
- Client và manager có vòng đời dài; không tạo mới và đóng sau từng request.

Trong Apache HttpClient 5, cấu hình **connect timeout** có thể nằm ở **ConnectionConfig** và connection manager theo phiên bản; không nhầm connect timeout với connection request timeout.

### 5.2. Tích hợp vào Spring RestClient hoặc RestTemplate

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(factory)
        .build();
~~~

RestClient là API cấp cao, còn Apache HttpClient qua factory quyết định việc xin connection. Tương tự, RestTemplate có thể dùng **HttpComponentsClientHttpRequestFactory**. Một HTTP Interface proxy dùng **RestClientAdapter** cũng thừa hưởng pool và timeout từ RestClient nền.

**Đừng đóng apacheClient sau mỗi exchange.** Nếu dùng Spring bean, quản lý CloseableHttpClient bằng destroy method **close** khi application shutdown; pool dùng chung có thể đang phục vụ nhiều request khác.

### 5.3. Per-route saturation khác total saturation

Giả sử **maxTotal=80**, **maxPerRoute=20**. Một host đang dùng đủ 20 connections sẽ bị giới hạn dù tổng manager mới có 20 socket; tăng maxTotal từ 80 lên 100 **không giải quyết** route đó nếu maxPerRoute vẫn 20.

Ngược lại, một hệ thống truy cập mười host có thể chạm maxTotal dù từng route chưa đạt 20. Khi điều tra acquisition timeout, phải xem **cả total pool stats lẫn per-route pool stats**.

### 5.4. Kết thúc exchange phải trả connection đúng cách

Connection HTTP/1.1 thường chỉ có cơ hội được reuse khi response entity đã được **đọc đủ hoặc đóng** theo contract. Nếu application dùng Apache HttpClient trực tiếp hoặc giữ InputStream mở, connection có thể còn leased. Spring thường quản lý response closing cho các đường message conversion thông thường, nhưng code streaming cần hiểu rõ ownership.

Không trả InputStream từ một response đã đóng ra ngoài method, cũng không giữ toàn bộ response body trong RAM chỉ để “giải phóng connection nhanh hơn”. Dùng streaming có giới hạn, consume/close trong scope và kiểm tra lỗi giữa chừng.

## 6. Reactor Netty: ConnectionProvider và pending acquisition

Với Spring WebClient sử dụng Reactor Netty, **ConnectionProvider** cung cấp các nút pool và pending queue rõ ràng:

| Cấu hình | Vai trò |
| --- | --- |
| **maxConnections(n)** | Giới hạn số connections được quản lý cho pool/remote endpoint theo implementation. |
| **pendingAcquireMaxCount(n)** | Giới hạn số yêu cầu chờ cấp connection. |
| **pendingAcquireTimeout(duration)** | Thời gian tối đa một yêu cầu chờ acquire. |
| **maxIdleTime(duration)** | Giới hạn thời gian connection idle. |
| **maxLifeTime(duration)** | Giới hạn tuổi thọ connection. |
| **evictInBackground(duration)** | Quét/loại connection cũ hoặc không hợp lệ theo chu kỳ. |

### 6.1. Cấu hình WebClient với queue hữu hạn

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory-api")
        .maxConnections(24)
        .pendingAcquireMaxCount(48)
        .pendingAcquireTimeout(Duration.ofMillis(750))
        .maxIdleTime(Duration.ofSeconds(30))
        .maxLifeTime(Duration.ofMinutes(5))
        .evictInBackground(Duration.ofSeconds(30))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

**24 connections / 48 pending / 750 ms** chỉ là giá trị minh họa. Cần chọn ngưỡng từ SLA, p95/p99 latency, số instance và quota upstream; không sao chép cho mọi API. Khi pool bận hết, request mới có thể chờ nếu queue còn chỗ; sau 750 ms chưa acquire được thì thất bại. **responseTimeout** không thay thế pendingAcquireTimeout.

### 6.2. Quản lý ConnectionProvider theo vòng đời application

~~~java
import org.springframework.context.annotation.Bean;
import reactor.netty.resources.ConnectionProvider;

@Bean(name = "inventoryConnectionProvider", destroyMethod = "dispose")
ConnectionProvider inventoryConnectionProvider() {
    return ConnectionProvider.builder("inventory-api")
            .maxConnections(24)
            .pendingAcquireMaxCount(48)
            .pendingAcquireTimeout(Duration.ofMillis(750))
            .build();
}
~~~

Không tạo provider mới theo mỗi WebClient request. Khi nhiều WebClient chia sẻ một provider, cần xác định ai sở hữu việc dispose; không đóng provider khi các component khác đang dùng. **ConnectionProvider** và **event loop resources** có vòng đời khác nhau; tạo một provider riêng không nhất thiết tạo thêm event-loop group riêng.

### 6.3. FIFO, LIFO và idle connections

Reactor Netty có thể hỗ trợ lựa chọn **fifo()** và **lifo()** cho thứ tự reuse các connection idle:

~~~text
Connection A: idle 40 giây
Connection B: idle 10 giây
Connection C: idle 1 giây

FIFO -> ưu tiên A (nhàn rỗi lâu).
LIFO -> ưu tiên C (mới được dùng).
~~~

Đây là thứ tự chọn **connection idle**, không tự là chính sách FIFO của mọi request pending. Các kết nối idle lâu có thể đã bị proxy/server đóng. **maxIdleTime** thấp hơn thời gian keep-alive của proxy thường giúp giảm rủi ro stale reuse, nhưng vẫn có race giữa kiểm tra trạng thái và peer đóng socket.

### 6.4. Pending queue quá lớn là rủi ro

Nếu upstream đang phục vụ chậm và hàng chờ tăng, việc cho phép hàng nghìn pending requests có thể giữ nhiều subscriber, request context và dữ liệu cần gửi. Khi upstream hồi phục, backlog có thể dồn tải trở lại. Chọn **pendingAcquireMaxCount hữu hạn**, có timeout và admission control ở tầng ứng dụng khi cần.

## 7. So sánh với JDK HttpClient và OkHttp

Không phải HTTP client nào cũng công bố API leasing giống Apache hoặc Reactor Netty:

| Client | Quản lý kết nối | Giới hạn liên quan | Lưu ý |
| --- | --- | --- | --- |
| **Apache HttpClient 5** | PoolingHttpClientConnectionManager. | Max total, per route, **connectionRequestTimeout**. | Lease và release thể hiện rõ. |
| **Reactor Netty** | ConnectionProvider. | maxConnections, pendingAcquireMaxCount, **pendingAcquireTimeout**. | Reactive, có HTTP/2 multiplexing. |
| **JDK java.net.http.HttpClient** | Internal connection reuse/pooling. | connectTimeout, HttpRequest.timeout, app concurrency. | Không có public API tương đương Apache connectionRequestTimeout. |
| **OkHttp** | ConnectionPool + Dispatcher. | Dispatcher maxRequests/perHost cho enqueue; connect/read/write/call timeouts. | Dispatcher queue không đồng nghĩa pool lease queue. |

### 7.1. JDK HttpClient: kiểm soát concurrency ở gateway

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/inventory/SKU-42"))
        .timeout(Duration.ofSeconds(6))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

Đoạn này không đặt một **pool acquire timeout** như Apache. Nếu cần bảo vệ upstream, gateway có thể áp **semaphore hoặc bounded scheduler** trước khi gọi JDK client, với thời hạn chờ semaphore nằm trong overall deadline. Phải giải phóng permit theo **toàn bộ vòng đời response**, không theo lúc status vừa xuất hiện nếu body còn đang stream.

### 7.2. OkHttp Dispatcher điều phối Call, không chỉ lease socket

~~~java
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(32);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
        .dispatcher(dispatcher)
        .build();
~~~

Dispatcher giới hạn/sắp lịch các **async calls qua enqueue()**, không phải cấu hình trực tiếp tương đương **connectionRequestTimeout** của Apache. Với HTTP/2, nhiều request có thể dùng cùng một connection; số Call và số socket không bằng nhau. Dù dùng client nào, **ResponseBody cần được đọc/đóng** trên mọi nhánh để giải phóng tài nguyên.

## 8. Khi nào connection được release?

**Đã có status 200 không có nghĩa connection đã rảnh**. Body có thể đang được đọc, còn data chưa đến hoặc consumer bị chặn.

~~~text
Lease connection
  -> gửi request
  -> nhận response headers
  -> đọc response body tới EOF hoặc hủy/lỗi
  -> release nếu đủ điều kiện reuse
     hoặc close/discard nếu không an toàn
~~~

### 8.1. Đóng response ở cả nhánh lỗi

Ví dụ OkHttp:

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public String fetchText(OkHttpClient client, Request request)
        throws IOException {
    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            throw new IOException("Upstream HTTP " + response.code());
        }
        if (response.body() == null) {
            throw new IOException("Missing response body");
        }
        return response.body().string();
    }
}
~~~

**try-with-resources** đóng response kể cả khi status là 429/503 hoặc body.read ném lỗi. **body.string()** chỉ phù hợp cho dữ liệu nhỏ có giới hạn; với tệp lớn hãy stream có size cap và cleanup tệp tạm.

### 8.2. WebClient body lifecycle

~~~java
import reactor.core.publisher.Mono;

Mono<ProductDto> product = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return Mono.empty();
            }
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException().flatMap(Mono::error);
            }
            return response.bodyToMono(ProductDto.class);
        });
~~~

**exchangeToMono** giúp xử lý response theo status và quản lý phần body chưa được tiêu thụ khi publisher callback hoàn tất. Không giữ **ClientResponse/DataBuffer** ngoài vòng đời hợp lệ. Nếu caller cancel một stream lớn, cancellation phải được lan tới transport; một connection bị cancel có thể phải đóng thay vì reuse.

### 8.3. Streaming giữ tài nguyên lâu

Một download tệp vài GB, SSE hoặc NDJSON stream kéo dài có thể giữ connection/HTTP stream trong nhiều phút. Nếu pool chỉ 8 HTTP/1.1 connections và cả tám đang tải file, các GET JSON nhỏ có thể phải chờ. Cân nhắc giới hạn download concurrency, phân chia bulkhead/pool khi có căn cứ, không **collectList()** toàn tệp và đóng/hủy stream khi caller không còn cần. Nếu tải dở, chỉ resume bằng **Range/ETag** khi upstream hỗ trợ.

### 8.4. Không nhầm active cao với connection leak

Active cao có thể do upstream chậm, response body còn mở, downstream không tiêu thụ kịp, streaming hợp lệ hoặc thiếu cleanup. Hãy đo **active lease age**, số byte đã nhận, body completion, cancellation và trạng thái response trước khi gọi đó là leak.

## 9. HTTP/2 multiplexing làm thay đổi ý nghĩa của lease

Với HTTP/1.1, việc hình dung một connection phục vụ một exchange đang hoạt động tại một thời điểm thường hữu ích cho bài toán pool. Với HTTP/2, nhiều streams có thể dùng chung một TCP/TLS connection:

~~~text
HTTP/1.1:
  Connection A -> Request #1
  Connection B -> Request #2
  Connection C -> Request #3

HTTP/2:
  Connection A
    Stream 1 -> Request #1
    Stream 3 -> Request #2
    Stream 5 -> Request #3
~~~

Số stream đồng thời phụ thuộc **SETTINGS_MAX_CONCURRENT_STREAMS**, flow control, client implementation, proxy và server. Do đó:

- **maxConnections=1 không nhất thiết giới hạn một HTTP/2 request đồng thời**.
- **Active TCP connection count** không thay thế **in-flight requests/streams count**.
- Nếu một HTTP/2 connection phục vụ nhiều stream, chính sách acquire/lease có thể khác mô hình HTTP/1.1.
- Một request response lớn có thể chiếm flow-control window hoặc tài nguyên downstream dù số socket rất thấp.
- Khi proxy chuyển HTTP/2 thành HTTP/1.1 ở chặng tiếp theo, proxy có pool và giới hạn riêng.

### 9.1. Khi nào nên cố định HTTP/1.1 trong test?

Nếu mục tiêu là kiểm tra **pool maxConnections(1)** và một request giữ toàn connection trong lúc response chưa kết thúc, test qua HTTP/1.1 dễ kiểm soát hơn. Với HTTP/2, hai request có thể cùng dùng một connection mà test không vi phạm giới hạn socket.

Ngược lại, muốn kiểm thử HTTP/2 thì phải quan sát **protocol thực được đàm phán**, số concurrent streams và hành vi multiplexing. Không chỉ bật cấu hình HTTP/2 rồi mặc định kết nối thực tế đã dùng HTTP/2; TLS ALPN, reverse proxy hoặc server có thể dẫn tới fallback.

### 9.2. Không suy capacity của upstream từ số socket

Một HTTP/2 connection mang 100 streams có thể gây tải lớn hơn 10 HTTP/1.1 connections với mỗi connection chỉ một request. **Rate limiter và bulkhead theo số logical operations** vẫn cần thiết. Pool chỉ quản lý một phần tài nguyên của toàn bộ chuỗi tích hợp.

## 10. Sizing pool và pending queue theo latency, throughput và SLA

Một ước lượng concurrency trung bình từ **Little's Law** là:

\[
L \approx \lambda W
\]

Trong đó:

- \(L\): số operations đồng thời trung bình trong một hệ thống tương đối ổn định.
- \(\lambda\): số operations mỗi giây.
- \(W\): thời gian trung bình mỗi operation giữ tài nguyên đang xét, tính bằng giây.

### 10.1. Ví dụ sizing GET tồn kho

Một instance phục vụ **80 GET/giây**, HTTP exchange qua HTTP/1.1 giữ connection trung bình **0,25 giây**:

\[
L \approx 80 \times 0{,}25 = 20
\]

Con số 20 là concurrency trung bình ước tính, **không phải cấu hình maxConnections chính xác**. Tại sao phải có biên?

1. P95/P99 response latency có thể cao hơn trung bình.
2. Request đến theo burst, không hoàn toàn đều.
3. Một số exchange dùng connection idle, một số phải thiết lập TCP/TLS.
4. Retry/redirect có thể tăng số attempts mà upstream nhận.
5. Số instance tăng làm tổng connection tăng.
6. Streaming và HTTP/2 làm quan hệ request/socket khác mô hình đơn giản.
7. Upstream có thể áp quota còn thấp hơn mức client có thể tạo connection.

Thay vì chọn 20 rồi coi như xong, load test một vài điểm cấu hình như **16, 24, 32** trong điều kiện giả định và đo throughput, acquire p99, response p99, errors và upstream CPU/connection pressure. Không tăng pool nếu upstream đã vượt năng lực phục vụ.

### 10.2. Chọn timeout acquire theo deadline còn lại

Một lookup có SLA **1,5 giây** có thể phân bổ các budget minh họa:

| Giai đoạn | Ngân sách tham khảo |
| --- | ---: |
| Chờ acquire | 250 ms |
| TCP/TLS khi cần | 200 ms |
| Response và giải mã | 900 ms |
| Biên dự phòng | 150 ms |
| **Tổng SLA** | **1.500 ms** |

Các budget trên là sơ đồ tư duy, không nhất thiết là các timeout cộng tuyến tính, vì phạm vi một số timeout có thể chồng lên nhau. Nếu caller chỉ còn 100 ms trước deadline, xin pool với giới hạn 2 giây là không phù hợp. Cần ràng buộc thời gian chờ bằng **minimum(acquire cap, remaining deadline)** hoặc hủy toàn pipeline khi deadline tổng hết.

### 10.3. Không tăng queue như một cách chữa latency

~~~text
Giả sử upstream chỉ xử lý bền vững được 80 requests/giây,
nhưng client đang nhận 110 requests/giây.

Pool A: max=20, pendingMax=20, acquireTimeout=200ms
  -> Fail-fast một phần tải quá mức.

Pool B: max=20, pendingMax=2000, acquireTimeout=30s
  -> Tích lũy nhiều caller, p99 cao, RAM tăng,
     công việc được gửi sau khi đã hết giá trị.
~~~

Pool B không làm upstream xử lý nhanh hơn. Với hệ thống yêu cầu mọi công việc đều phải được xử lý, nên đặt việc chờ dài hạn vào **durable job queue có deadline/idempotency**, không dùng connection acquisition queue trong RAM làm hệ thống hàng đợi nghiệp vụ.

### 10.4. Sizing nhiều upstream và nhiều instance

Nếu mỗi instance được phép mở 24 connections cho một upstream và có 12 instances, tổng lý thuyết lên tới **288 connections** (bỏ qua socket phát sinh khác và điều kiện thực tế). Nếu đối tác chỉ cho 100 connections toàn bộ tenant, mỗi instance không thể tự quyết định độc lập mà không có phân chia capacity.

Các lựa chọn gồm:

- Chia quota connection/concurrency theo số instances.
- Dùng rate limiter hoặc bulkhead ở ranh giới tập trung.
- Điều chỉnh auto-scaling để không làm tổng tải vượt quota.
- Theo dõi 429/503 và latency của đối tác, không chỉ pool metrics phía mình.
- Tách traffic quan trọng và traffic nền khi SLA khác nhau, nhưng giữ tổng capacity trong giới hạn chung.

## 11. Backpressure, semaphore và rate limiter không thay thế pool

**Connection pool** kiểm soát khả năng kết nối; **bulkhead/semaphore** giới hạn logical operations đang hoạt động; **rate limiter** giới hạn số request trên mỗi đơn vị thời gian.

| Cơ chế | Giới hạn cái gì? | Ví dụ |
| --- | --- | --- |
| Pool max connections | Connections đang dùng/được quản lý. | 24 sockets tới inventory API. |
| Pending acquire queue | Yêu cầu chờ có connection. | Tối đa 48 requests pending. |
| Semaphore/bulkhead | Logical operations cùng lúc trong một scope. | Tối đa 12 lookups đồng thời. |
| Rate limiter | Requests theo thời gian/API key/tenant. | Tối đa 100 request/giây. |
| Circuit breaker | Gọi mới khi upstream có tỉ lệ lỗi bất thường. | Mở breaker để giảm tải một thời gian. |
| Retry budget | Số attempts bổ sung khi gặp lỗi. | Tối đa 2 retries cho GET an toàn. |

### 11.1. Giới hạn concurrency ở reactive pipeline

~~~java
import reactor.core.publisher.Flux;

Flux<ProductDto> result = Flux.fromIterable(productIds)
        .flatMap(id -> webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class),
                8);
~~~

**flatMap(..., 8)** giới hạn tám inner publishers đồng thời trong pipeline này, không phải toàn bộ số requests trong mọi component/instance. Nếu nhiều services cùng gửi qua một pool, dùng một bulkhead/rate budget chung khi cần ràng buộc tổng.

### 11.2. Giới hạn concurrent calls ở gateway đồng bộ

JDK HttpClient không công bố pool leasing config giống Apache. Có thể đặt một **Semaphore** bên ngoài:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class LimitedJdkGateway {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(12);

    public LimitedJdkGateway(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> send(HttpRequest request)
            throws Exception {
        if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Local concurrency limit");
        }
        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }
}
~~~

Đây là **application concurrency limit**, không phải pool acquire timeout của JDK. Đoạn code dùng **ofString** nên toàn body được đọc trước khi trả kết quả; nếu thay bằng **ofInputStream** hoặc **ofPublisher**, phải giữ permit tới khi stream/body được đọc/đóng hoặc hủy, không release permit ngay khi có headers.

### 11.3. Khi upstream phản hồi nhanh, pool nhỏ vẫn có thể vượt quota

Một connection HTTP/1.1 xử lý 200 request mỗi giây nếu từng request rất ngắn (tùy thực tế), nên **maxConnections=10 không có nghĩa tối đa 10 request/giây**. Nếu đối tác giới hạn 100 request/giây, phải dùng rate limiter theo contract, không dựa vào số connection.

## 12. Retry trên pool bão hòa có thể tạo vòng lặp xấu

~~~mermaid
flowchart LR
    A["Pool đang bão hòa"] --> B["Acquire timeout"]
    B --> C["Retry ngay tức thì"]
    C --> D["Thêm pending requests"]
    D --> E["Queue dài hơn, timeout nhiều hơn"]
    E --> B
~~~

Một lỗi acquire timeout chưa chắc server từng nhận request. Nhưng việc retry vô điều kiện vẫn có thể gây bão tải ở client và downstream. Một request GET bị acquire timeout có thể được thử lại **có điều kiện** sau backoff nếu còn deadline và hệ thống chưa quá tải; không được mặc định retry ngay cho mọi caller.

| Sự kiện | Có HTTP status thực? | Hướng xử lý |
| --- | --- | --- |
| **Pool acquire timeout** | Thường không. | Điều tra local saturation; admission control/fail-fast; thận trọng retry. |
| **Connect timeout** | Thường không. | Kiểm tra network/DNS/transport; retry có giới hạn nếu an toàn. |
| **HTTP 429 + Retry-After** | Có. | Giảm tải, không retry trước thời điểm được phép. |
| **HTTP 503** | Có. | Đánh giá backoff, overall deadline và năng lực upstream. |
| **HTTP 504** | Có. | Gateway timeout; request ghi có thể đã được xử lý. |
| **Body read timeout** | Có thể đã có status. | Cleanup body, không coi response hoàn chỉnh. |
| **POST bị mất response** | Kết quả không chắc chắn. | Idempotency/reconciliation trước khi gửi lại. |

### 12.1. Retry và overall timeout với Reactor

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(error -> isRetryableGetError(error)))
        .timeout(Duration.ofSeconds(5));
~~~

**isRetryableGetError** phải do ứng dụng triển khai để chỉ chọn exception/status an toàn; không đặt true cho mọi lỗi. **Retry.backoff(2)** cho tối đa hai lần retry ngoài lần đầu. **timeout** đặt sau **retryWhen**, nhằm giới hạn tổng publisher gồm các attempts và backoff.

Nếu đặt timeout trước retryWhen, mỗi lần retry có thể được cấp lại timeout và tổng thời gian vượt SLA. Ví dụ chưa xử lý Retry-After; nếu upstream trả 429/503 kèm header này, retry policy phải tôn trọng hint và deadline.

### 12.2. Retry-After không áp cho lỗi chưa có response

**Retry-After** là HTTP response header, thường đi với 429 hoặc 503. Khi pool acquire thất bại trước khi có HTTP response, không có Retry-After từ lần thử đó. Client có thể dùng local backoff/rate budget nhưng không được diễn giải như server yêu cầu chờ.

Với POST tạo đơn hoặc thanh toán, việc mất response sau khi gửi có thể che một giao dịch đã commit. Không retry nếu thiếu idempotency key được upstream hỗ trợ hoặc cách tra cứu trạng thái.

### 12.3. Circuit breaker và bulkhead phải phân loại nguồn lỗi

Nếu circuit breaker đếm mọi local pool saturation như lỗi upstream, nó có thể mở vì cấu hình **pool của chính ứng dụng** quá nhỏ chứ không phải server hỏng. Nên gắn nhãn **local_capacity**, **connect_failure**, **http_5xx**, **http_429**, **body_failure** và dùng policy riêng để điều chỉnh breaker, alert và retry.

## 13. Observability: đo connection wait thay vì chỉ thời gian HTTP response

Để phân biệt pool starvation với upstream chậm, cần quan sát nhiều tầng:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Active/leased connections** | Connection đang được sử dụng theo pool implementation. | Chạm capacity liên tục. |
| **Idle/available connections** | Connection có thể reuse. | Gần 0 khi active tăng. |
| **Pending acquire requests** | Số yêu cầu đang đợi connection. | Tăng trước khi caller timeout. |
| **Acquire wait p50/p95/p99** | Thời gian xin connection. | p99 tăng vào giờ cao điểm. |
| **Acquire timeout / queue rejected** | Lỗi local capacity. | Lỗi request nhưng upstream không có status tương ứng. |
| **Connection create/close rate** | Tần suất socket được mở/đóng. | Churn tăng vì stale/idle policy sai hoặc thiếu reuse. |
| **Response body duration** | Thời gian giữ connection để đọc dữ liệu. | Streaming kéo dài hoặc consumer bị nghẽn. |
| **HTTP status/latency** | Tình trạng upstream. | 429/503 và p99 response tăng. |
| **Retry attempts** | Lưu lượng bổ sung do retry. | Retry storm khuếch đại pending queue. |

Reactor Netty có nhóm metrics thường mang prefix **reactor.netty.connection.provider.***, nhưng tên/tags cụ thể phụ thuộc version và registry. Apache HttpClient 5 có các thống kê từ connection manager như **leased, available, pending, max**, có thể instrument theo nhu cầu. Không tự khẳng định metrics thiếu nghĩa là không có vấn đề nếu instrumentation chưa bật.

### 13.1. Mẫu số liệu bình thường và bão hòa

~~~text
Bình thường:
  active = 10, idle = 14, pending = 0
  acquire p99 = 2 ms
  response p99 = 250 ms

Khi upstream chậm:
  active = 24, idle = 0, pending = 45
  acquire p99 = 690 ms
  response p99 = 4,2 s
  acquire timeouts tăng
~~~

Mẫu thứ hai có thể báo pool bị saturated do **response giữ connection lâu hơn**. Tăng pool có thể giúp nếu upstream còn capacity, nhưng có thể gây thêm 503 nếu server đã quá tải. Cần đối chiếu metrics server, số retry, body completion và trạng thái pending.

### 13.2. Tracing một logical request bị chờ pool

~~~text
Operation: fetch inventory SKU-42
  application admission:        10 ms
  pool acquire wait:           680 ms
  TCP/TLS connect:               0 ms  (reuse)
  HTTP response:               120 ms
  decode/validation:            12 ms
  total:                       822 ms
~~~

Nếu chỉ đo time-to-response-headers 120 ms, hệ thống bỏ qua 680 ms trong pool. Nên quan sát cả thời gian từ **logical call bắt đầu** tới lúc acquire và tới khi hoàn tất. Không phải thư viện nào tự tạo span cho pool acquisition; đôi khi phải kết hợp metrics từ pool và tracing ở gateway.

### 13.3. Phân biệt long-running stream và connection leak

Active cao có thể do:

- Download hoặc SSE/NDJSON stream đang hoạt động hợp lệ.
- Upstream chưa gửi EOF hoặc gửi quá chậm.
- Caller không đọc/đóng body ở đường exception.
- Downstream callback bị chặn hoặc queue đầy.
- Caller đã cancel nhưng cancellation không lan tới transport.
- HTTP/2 socket active đang mang nhiều streams.

Đo thời gian giữ lease và **bytes received**; nếu không có body progress lâu hơn deadline, kiểm tra timeout, cancel và cleanup. **Không gọi mọi active connection dài là leak**.

### 13.4. Metric tags không được mang dữ liệu nhạy cảm

Sử dụng **upstream name**, **route template**, **method**, **pool name** và **failure kind**. Không gắn raw URL chứa product ID, query token, email, API key hoặc Authorization vào metric labels. Trên hệ thống nhiều tenant, cardinality cao có thể gây quá tải chính hệ thống giám sát.

## 14. Kiểm thử pool exhaustion qua socket thật

Một test chỉ mock RestClient/WebClient response 503 **không tạo connection thật** và không thể xác nhận leasing, pending queue, timeouts hay stale socket. Hãy dùng một HTTP server giả lập qua socket và request factory/connector giống production.

### 14.1. Test Reactor Netty với một connection đang được giữ

Ví dụ JUnit 5 và Reactor Test StepVerifier. Server chờ một tín hiệu mới hoàn tất body request đầu; request tiếp theo tới cùng endpoint phải chờ pool:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.Disposable;
import reactor.core.publisher.Sinks;
import reactor.netty.DisposableServer;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.http.server.HttpServer;
import reactor.netty.resources.ConnectionProvider;
import reactor.test.StepVerifier;

class ConnectionLeasingTest {
    @Test
    void pendingAcquireTimesOutWhenConnectionBusy() throws Exception {
        CountDownLatch requestArrived = new CountDownLatch(1);
        Sinks.One<String> gate = Sinks.one();

        DisposableServer server = HttpServer.create()
                .host("127.0.0.1")
                .port(0)
                .protocol(HttpProtocol.HTTP11)
                .handle((req, res) -> {
                    requestArrived.countDown();
                    return res.sendString(gate.asMono());
                })
                .bindNow();

        ConnectionProvider pool = ConnectionProvider.builder("test")
                .maxConnections(1)
                .pendingAcquireMaxCount(1)
                .pendingAcquireTimeout(Duration.ofMillis(150))
                .build();

        Disposable first = null;
        try {
            HttpClient transport = HttpClient.create(pool)
                    .protocol(HttpProtocol.HTTP11);
            WebClient client = WebClient.builder()
                    .baseUrl("http://127.0.0.1:" + server.port())
                    .clientConnector(
                            new ReactorClientHttpConnector(transport))
                    .build();

            first = client.get().uri("/slow")
                    .retrieve()
                    .bodyToMono(String.class)
                    .subscribe(v -> {}, e -> {});

            assertTrue(requestArrived.await(2, TimeUnit.SECONDS));

            StepVerifier.create(client.get().uri("/slow")
                            .retrieve()
                            .bodyToMono(String.class))
                    .expectError()
                    .verify(Duration.ofSeconds(3));
        } finally {
            gate.tryEmitValue("done");
            if (first != null) {
                first.dispose();
            }
            pool.dispose();
            server.disposeNow();
        }
    }
}
~~~

**Tại sao test này có ý nghĩa?** Server dùng HTTP/1.1 để tránh multiplexing; latch xác nhận request đầu đã tới server; body đầu chờ gate nên giữ connection active; pool chỉ cho một connection và pending timeout 150 ms. Request thứ hai phải thất bại khi không thể acquire đúng hạn.

Đây là bài test minh họa ý tưởng. Trong code test của dự án nên **assert nguyên nhân exception cụ thể của phiên bản Reactor Netty**, đo pending acquisition và xác minh server thực nhận bao nhiêu requests. Giữ biên thời gian hợp lý khi chạy CI chậm; tránh dùng Thread.sleep để đoán chắc thứ tự.

### 14.2. Kịch bản Apache HttpClient 5

Test riêng với **PoolingHttpClientConnectionManager maxTotal=1, maxPerRoute=1**, **connectionRequestTimeout=200 ms**:

1. Server HTTP/1.1 trả một response chậm cho request A; giữ response entity/stream chưa hoàn tất.
2. Xác nhận A đã tới server và đang giữ connection.
3. Gửi request B tới cùng route.
4. B phải không được lease connection đúng hạn; ghi nhận acquire timeout **không có HTTP status**.
5. Đóng/tiêu thụ response A, rồi gửi request C.
6. Xác minh C có thể hoàn tất, tài nguyên được release.
7. Trong teardown đóng Apache CloseableHttpClient và server.

Không dùng MockRestServiceServer làm bằng chứng cho connectionRequestTimeout thật vì mock factory không đi qua socket/pool Apache. Cần server thực và đúng **HttpComponentsClientHttpRequestFactory** được cấu hình.

### 14.3. Ma trận kiểm thử thiết yếu

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Nhiều GET nối tiếp | Connection được reuse nếu hợp lệ. |
| Concurrent GET dưới giới hạn | Không có pending bất thường. |
| Concurrent GET vượt per-route | Pending tăng, socket không vượt giới hạn. |
| Pending queue đầy | Request mới fail-fast thay vì queue vô hạn. |
| Pending timeout | Lỗi local acquire, không có HTTP status giả. |
| Response headers nhanh, body chậm | Lease/stream còn giữ đến khi body hoàn tất/cancel. |
| Server trả 200 rồi cắt body | Caller nhận lỗi body read, không báo thành công. |
| Server đóng socket idle | Client phát hiện stale socket, không reuse vô hạn. |
| Response được close đúng | Pool có cơ hội reuse connection. |
| Caller cancel khi pending | Request đã hết hạn không tiếp tục được gửi. |
| Caller cancel giữa download | Active lease không bị giữ vô hạn. |
| HTTP/2 multiplexing | Số socket không bằng số streams. |
| 429/503 nhiều request | Retry budget/backoff không gây bão tải. |
| Application shutdown | Provider/manager được đóng khi không còn request. |

### 14.4. Tránh test thời gian bị flaky

Không dùng **Thread.sleep(200)** rồi cho rằng request A chắc chắn đã acquire thành công; dùng **CountDownLatch/Sinks** hoặc barrier để đồng bộ. Timeout xác minh trong test nên dài hơn acquire timeout vài lần nhằm tránh scheduler nhiễu. Luôn cleanup socket/provider trong finally/teardown.

Nếu request B vẫn tới server khi test muốn nó pending, kiểm tra A có release sớm không, test có đang dùng HTTP/2 không, pool/route có đúng đối tượng không và request thực tế đã đi qua connector dự định chưa.

## 15. Tình huống vận hành: tra cứu nhanh và export dài

Giả sử cùng một upstream có:

~~~text
GET /v1/inventory/{sku}
  - JSON nhỏ, SLA 1 giây.
  - Lưu lượng cao.

GET /v1/exports/{jobId}
  - File lớn, streaming vài phút.
  - Khoảng 12 downloads đồng thời.
~~~

Nếu cùng dùng pool 16 HTTP/1.1 connections, 12 downloads dài có thể chiếm phần lớn pool, khiến lookup nhỏ phải chờ và vượt SLA.

| Thành phần | Inventory lookup | Export download |
| --- | --- | --- |
| Concurrency | Bulkhead theo SLA thấp. | Giới hạn download đồng thời. |
| Pool | Có thể tách nếu cần isolation. | Pool/queue riêng cho stream dài. |
| Acquire timeout | Ngắn theo ngân sách caller. | Có thể dài hơn nhưng vẫn hữu hạn. |
| Response timeout | Phù hợp JSON nhỏ. | Phù hợp tiến độ stream và overall job. |
| Body | DTO có size cap. | Streaming/ghi file có quota/checksum. |
| Retry | GET được phép, theo 429/503, backoff+jitter. | Resume theo Range/ETag nếu có hợp đồng. |
| Metrics | Acquire p99, latency, status. | Stream duration, bytes, cancellation. |

**Tách pool không tự động tăng tổng quota upstream**. Nếu server chỉ cho 20 connections trên một tenant, hai pool độc lập cùng mở 20 sockets có thể làm tình trạng tệ hơn. Cần global concurrency/rate budget phù hợp.

### 15.1. Quy trình điều tra p99 lookup tăng

1. Xem **pending count** và **acquire wait p99** có tăng trước hay sau end-to-end p99.
2. Nếu pending cao, đo **active/idle**, per-route limit và pool total.
3. Kiểm tra **response/body duration**, streaming và event-loop/thread blocking.
4. Xác minh mọi code path có đọc/đóng response khi gặp 4xx/5xx hoặc exception.
5. Đếm retry attempts và xem có retry storm sau timeout/503 không.
6. So sánh số requests trong upstream access logs với logical operations bên client.
7. Nếu upstream khỏe nhưng pool nhỏ, thử tăng capacity có kiểm soát và đo lại.
8. Nếu upstream quá tải, giảm concurrency/rate và retry, không tăng socket vô điều kiện.

Tránh thay cùng lúc maxConnections, pendingMaxCount, acquireTimeout và retry policy rồi kết luận “đã tối ưu”; rất khó tìm nguyên nhân thật.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách đúng |
| --- | --- | --- |
| Acquire timeout chính là connect timeout. | Chờ pool khác với mở TCP connection. | Cấu hình/quan sát riêng. |
| Pool 20 connections nghĩa tối đa 20 requests/giây. | Một connection phục vụ nhiều requests qua thời gian. | Rate limiter riêng. |
| Pool 20 nghĩa tối đa 20 HTTP/2 requests đồng thời. | Một connection có thể multiplex nhiều streams. | Đếm streams/logical operations. |
| Pending queue rất lớn luôn tốt. | Backlog tăng độ trễ, RAM và requests lỗi thời. | Queue hữu hạn theo SLA/capacity. |
| Tăng maxTotal sửa ngay một route đã đầy. | Per-route limit vẫn có thể chạm trần. | Xem cả maxTotal/perRoute. |
| Nhận 200 là connection đã release. | Body có thể chưa tải hết hoặc chưa đóng. | Đọc/close đúng lifecycle. |
| Pool acquire timeout là upstream 503. | Client có thể chưa gửi request. | Phân loại local saturation. |
| Retry ngay sau acquire timeout sẽ giải quyết nghẽn. | Thêm pending khi pool đã quá tải. | Admission control/backoff có giới hạn. |
| JDK HttpClient có API leasing giống Apache. | Public API và pool implementation khác. | Giới hạn ở gateway nếu cần. |
| OkHttp Dispatcher là pending connection queue. | Dispatcher điều phối async Calls, không giống lease queue. | Hiểu đúng phạm vi từng cấu hình. |
| Active cao chắc chắn là leak. | Stream dài/upstream chậm cũng giữ connection. | Đo lease age, bytes, completion. |
| Mock status 503 chứng minh pool exhaustion. | Mock không tạo socket thật. | Test transport thực. |
| Tăng pool luôn cải thiện upstream lỗi. | Có thể làm server quá tải nặng hơn. | Xem capacity hai phía. |

## 17. Checklist triển khai production

1. **Biết client nền**: Apache HttpClient 5, Reactor Netty, JDK HttpClient hay OkHttp; không áp nhầm API leasing.
2. **Xác định scope pool**: global, per-route/remote address, proxy và theo application instance.
3. **Đặt giới hạn connection** dựa trên SLA, latency, upstream quota và HTTP/1.1/HTTP/2 thực tế.
4. **Đặt giới hạn pending queue** để không tích lũy vô hạn.
5. **Cấu hình acquire timeout theo deadline còn lại**, không cho request đã hết giá trị gửi đi muộn.
6. **Phân biệt acquire, connect, TLS, response/read và overall timeout**; ghi nhận nguyên nhân thật.
7. **Đọc/đóng response body** trên mọi nhánh, đặc biệt với streaming, 4xx/5xx và cancellation.
8. **Giới hạn concurrency và request rate ngoài pool** theo API key/tenant nếu cần.
9. **Retry có điều kiện** với method/idempotency, body replayability, Retry-After, jitter và max attempts.
10. **Không retry acquire timeout vô điều kiện** khi pool đang saturated.
11. **Theo dõi active, idle, pending, acquire p99, lỗi acquire và response body duration**.
12. **Kiểm tra HTTP/2 multiplexing** trước khi suy từ số connections ra số requests.
13. **Quản lý pool theo vòng đời ứng dụng**; không tạo mới/close trên mỗi request.
14. **Test qua socket thật** cho pool exhaustion, timeout, cancel, stale socket và response body bị giữ.
15. **Không đưa token, raw URI hoặc ID động** vào metric tags/log; dùng route template và tên upstream ổn định.

### Câu hỏi tự kiểm tra

1. Một request chờ pool 500 ms rồi mới TCP connect; timeout nào giới hạn 500 ms đầu?
2. Pool có maxTotal 100 và maxPerRoute 10; vì sao một host có thể chờ khi toàn pool mới mở 10 connections?
3. Tại sao HTTP 200 không chứng minh connection đã sẵn sàng reuse?
4. maxConnections=20 có giới hạn số request mỗi giây không? Điều gì thay đổi với HTTP/2?
5. Nếu caller còn 100 ms deadline mà acquire timeout 3 giây, điểm không phù hợp ở đâu?
6. Khi pending queue tăng do upstream chậm, retry ngay có giúp giảm latency không?
7. Vì sao việc đóng ResponseBody đúng có thể hữu ích hơn tăng maxConnections?
8. Vì sao MockRestServiceServer không chứng minh connectionRequestTimeout thật?
9. Làm thế nào phân biệt local acquire timeout với HTTP 503 từ server?
10. Nếu tách pool lookup/export, cần giới hạn gì để không vượt quota tổng của upstream?

**Kết luận:** **Connection leasing** là quá trình xin quyền dùng connection từ pool; **pending acquisition queue** giữ requests khi chưa được cấp; **connection request/acquire timeout** giới hạn khoảng chờ đó. Một client tin cậy không chỉ tăng pool size, mà phải phối hợp **connection capacity, queue, deadlines, response body lifecycle, concurrency, rate limiting, retry/idempotency và kiểm thử qua mạng thật**. Khi các tầng này được quan sát và giới hạn rõ ràng, ứng dụng có thể fail-fast khi quá tải và duy trì độ trễ ổn định hơn.

### Tài liệu tham khảo

- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html) — connection request timeout và response timeout.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — leasing, release, total/per-route capacity.
- [Apache HttpClient 5 — Connection manager builder](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html) — cấu hình pool.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient/RestTemplate và request factory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — connector và response lifecycle.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pool, timeout, metrics.
- [Reactor Netty — ConnectionProvider](https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html) — pending acquire, maxConnections và dispose.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HttpClient API.
- [OkHttp — Connections](https://square.github.io/okhttp/features/connections/) — connection reuse và multiplexing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status và HTTP connection semantics.
