# Reactor Netty HttpClient và tùy chỉnh ConnectionProvider trong Spring WebClient

Một ứng dụng gọi HTTP API liên tục không nên mở một kết nối TCP/TLS mới cho từng yêu cầu, nhưng cũng không được tạo vô hạn kết nối khi upstream chậm. **Spring WebClient** có thể sử dụng **Reactor Netty HttpClient** làm HTTP transport; **ConnectionProvider** chịu trách nhiệm cung cấp và tái sử dụng connection, điều phối các yêu cầu lấy connection khi pool đã đạt giới hạn.

Đây là một trong những quyết định quan trọng nhất của HTTP client tin cậy. Một pool quá nhỏ làm tăng thời gian chờ, còn một pool hoặc hàng đợi không được kiểm soát có thể gây quá tải upstream, cạn file descriptor, tăng bộ nhớ và khuếch đại timeout/retry. Sự cố thường không nằm ở cú pháp **webClient.get()** mà ở **tài nguyên bên dưới nó**.

Bài học thuộc chương **Spring WebClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo phạm vi module, chúng ta thiết kế HTTP client đáng tin cậy từ URI, header, method và response đến xác thực, timeout, retry, quan sát, quản lý kết nối và kiểm thử các tình huống mạng bất thường. Trọng tâm ở đây là **Reactor Netty HttpClient**, **ConnectionProvider**, cách tích hợp vào **WebClient**, tuning và quản lý vòng đời.

Sau bài học, bạn có thể:

- Phân biệt **WebClient**, **ReactorClientHttpConnector**, **HttpClient**, **ConnectionProvider**, **LoopResources** và connection thực tế.
- Tạo một ConnectionProvider riêng cho upstream, giới hạn **maxConnections**, **pendingAcquireMaxCount** và **pendingAcquireTimeout**.
- Dùng **maxIdleTime**, **maxLifeTime**, eviction và các lựa chọn FIFO/LIFO khi tái sử dụng connection.
- Cấu hình **connect timeout**, **response timeout** và **deadline tổng**, hiểu lý do chúng không thay thế nhau.
- Quản lý pool và event-loop resources theo vòng đời ứng dụng, không tạo/đóng pool cho từng request.
- Phối hợp pool với **backpressure**, concurrency limit, retry, circuit breaker và streaming response.
- Quan sát pool active/idle/pending, phân biệt pool saturation với upstream response timeout.
- Kiểm thử behavior khi connection chậm, pool hết chỗ, request bị hủy, response body không được tiêu thụ hoặc server đóng idle connection.

> **Giới hạn phiên bản:** Những ví dụ sử dụng API phổ biến của **Spring Framework 6.x**, **Reactor Netty 1.1/1.2** và Java 17+. Spring Boot thường quản lý bộ phiên bản tương thích; không ghép tùy tiện Reactor Netty khác BOM. Tên method/cấu hình và metrics có thể thay đổi theo phiên bản, nên cần đối chiếu JavaDoc của dependency đang chạy. **https://api.example.com** chỉ là upstream minh họa.

## 1. Kiến trúc kết nối của WebClient

**WebClient** là API HTTP client theo phong cách reactive của Spring. Bản thân WebClient không phải socket, pool hay Netty event loop. Khi chọn Reactor Netty làm transport, các lớp kết hợp như sau:

~~~mermaid
flowchart TD
    A["Service / Gateway"] --> B["Spring WebClient"]
    B --> C["ReactorClientHttpConnector"]
    C --> D["Reactor Netty HttpClient"]
    D --> E["ConnectionProvider"]
    E --> F["Pool theo remote endpoint"]
    F --> G["Connection idle / active"]
    D --> H["LoopResources - event loops"]
    G --> I["TCP/TLS hoặc HTTP/2 connection"]
    H --> I
    I --> J["Proxy / API gateway / upstream"]
~~~

| Thành phần | Công việc chính | Không phải là |
| --- | --- | --- |
| **WebClient** | Tạo request fluent, URI, header, body inserter, status/body extraction. | Không trực tiếp quyết định số socket được mở. |
| **ReactorClientHttpConnector** | Cầu nối giao diện WebClient với Reactor Netty HttpClient. | Không phải pool độc lập. |
| **reactor.netty.http.client.HttpClient** | HTTP transport: protocol, connect, TLS, timeout, proxy, wiretap, các handler. | Không giống **java.net.http.HttpClient** của JDK. |
| **ConnectionProvider** | Chọn/tạo/tái sử dụng connection và quản lý các yêu cầu acquire đang chờ. | Không thay thế rate limiter theo số request/giây. |
| **LoopResources** | Quản lý các event loop threads của Reactor Netty. | Không phải một thread riêng cho mỗi request. |
| **Connection** | Liên kết mạng cụ thể; có thể phục vụ nhiều HTTP exchanges theo giao thức. | Không nhất thiết tương ứng một logical WebClient call. |

**Reactor Netty HttpClient** và **JDK HttpClient** là hai implementation khác nhau. Chúng có API, connection pooling, timeout và event-loop model khác nhau. Không import nhầm **java.net.http.HttpClient** vào đoạn cấu hình **ReactorClientHttpConnector**.

### 1.1. Request chỉ thực sự chạy khi được subscribe

~~~java
import reactor.core.publisher.Mono;

Mono<ProductDto> response = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(ProductDto.class);

// Lệnh trên mới xây pipeline. Khi caller subscribe,
// request mới bắt đầu được kích hoạt theo chuỗi reactive.
~~~

**Mono** là mô tả công việc, không phải dữ liệu đã có. Nếu caller không subscribe (hoặc trả Mono cho framework tự subscribe), không nên kỳ vọng request đã đến server. Ngược lại, **subscribe hai lần trên một Mono WebClient cold thông thường có thể tạo hai HTTP request**. Điều đó đặc biệt quan trọng với POST và các thao tác có tác dụng phụ.

### 1.2. Một logical request không phải một socket

- **HTTP/1.1 keep-alive** có thể tái sử dụng một connection cho nhiều request liên tiếp.
- Nhiều request HTTP/1.1 đồng thời thường cần nhiều connection, tùy khả năng transport.
- **HTTP/2** có thể multiplex nhiều stream trên một TCP/TLS connection; số stream không bằng số connection.
- Một request có redirect, retry hoặc authentication challenge có thể đi qua nhiều network exchanges, thậm chí nhiều host.
- Response đã có status/header nhưng body vẫn đang đọc có thể tiếp tục giữ tài nguyên của exchange.

Do đó, phải đo **số connection**, **số pending acquires**, **số logical requests** và **tổng thời gian xử lý** như các đại lượng khác nhau.

## 2. Vì sao cần ConnectionProvider tùy chỉnh?

Ở mức khái niệm, ConnectionProvider theo dõi các connection theo remote endpoint và trạng thái của chúng:

~~~mermaid
flowchart TD
    R["WebClient request đã subscribe"] --> A{"Acquire connection"}
    A -->|"Có connection dùng lại được"| B["Sử dụng connection idle"]
    A -->|"Pool chưa đạt giới hạn"| C["Tạo connection mới"]
    A -->|"Đã đạt giới hạn"| D{"Pending queue còn chỗ?"}
    D -->|Có| E["Chờ connection được trả lại"]
    D -->|Không| F["Acquire thất bại sớm"]
    E -->|"Đến hạn mà chưa có"| G["Pending acquire timeout"]
    E -->|"Có connection phù hợp"| B
    B --> H["Gửi / nhận HTTP"]
    C --> H
    H -->|"Body hoàn tất"| I{"Connection còn tốt?"}
    I -->|Có| J["Trả về pool hoặc tiếp tục dùng"]
    I -->|Không| K["Đóng connection"]
~~~

Đây là mô hình giản lược phù hợp để thiết kế giới hạn. Thực tế còn phụ thuộc HTTP/2 multiplexing, proxy, request cancellation, TLS handshake, idle eviction và sự kiện mạng. **Không được suy rằng mọi request có status 200 đã trả connection về pool ngay khi nhận header**.

Ba thông số cơ bản:

| Thông số | Tác động | Sai lầm phổ biến |
| --- | --- | --- |
| **maxConnections** | Giới hạn số connection mà pool có thể duy trì/tạo cho một nhóm đích theo chính sách provider. | Tưởng đây là giới hạn global request/giây. |
| **pendingAcquireMaxCount** | Giới hạn số yêu cầu acquire phải chờ khi connection không sẵn có. | Đặt hàng đợi cực lớn rồi để caller chờ vô hạn. |
| **pendingAcquireTimeout** | Giới hạn thời gian một yêu cầu được phép chờ lấy connection. | Nhầm với connect timeout tới server. |

Ở Reactor Netty, provider thường quản lý các pool **theo remote address/endpoint**; **maxConnections không nên được hiểu đơn giản là tổng số TCP connection của toàn bộ mọi hostname hoặc mọi instance ứng dụng**. Nếu có 10 instance, mỗi instance chứa pool riêng, tổng kết nối đến đối tác có thể cao hơn nhiều giá trị maxConnections trong một instance.

### 2.1. Tại sao pending queue phải hữu hạn?

Giả sử upstream chỉ xử lý được 20 request đồng thời, mỗi request mất 5 giây. Nếu hàng nghìn request cùng chờ ở client:

- Latency tăng trước khi request được gửi; timeout của caller có thể hết ngay trong queue.
- Bộ nhớ giữ subscription, context, request headers/body và các object liên quan.
- Khi upstream vừa phục hồi, backlog lớn có thể đổ dồn thành một đợt tải mới.
- Các request đã không còn giá trị với nghiệp vụ vẫn nằm trong hàng đợi nếu cancellation không được lan truyền đúng cách.

**Một queue hữu hạn và timeout acquire ngắn có kiểm soát** thường an toàn hơn chấp nhận vô hạn. Nhưng fail-fast phải được ánh xạ thành lỗi **local capacity / pool acquisition**, không gán thành HTTP 503 nếu upstream chưa từng trả 503.

### 2.2. ConnectionProvider có phải semaphore nghiệp vụ không?

Không. ConnectionProvider quản lý connection để giao tiếp HTTP. Nó không biết:

- Tác vụ nào là thanh toán, tạo đơn hàng hay truy vấn tồn kho.
- Quota API key/tenant theo phút.
- Một request tạo tải CPU rất lớn hay nhỏ ở upstream.
- Bao nhiêu stream HTTP/2 được phép trên từng connection trong mọi môi trường.
- Một tác vụ bị retry qua nhiều client/instance.

Vì vậy, cần kết hợp provider với **concurrency limit, rate limiter, retry budget và deadline** ở tầng ứng dụng.

## 3. Tạo ConnectionProvider riêng và gắn vào WebClient

Ví dụ cấu hình một upstream dạng catalog. Các giá trị dưới đây chỉ là **giả định khởi đầu để minh họa**, không phải mức tối ưu mặc định:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class PartnerHttpConfiguration {

    @Bean(name = "partnerConnectionProvider", destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-catalog")
                .maxConnections(64)
                .pendingAcquireMaxCount(128)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .evictInBackground(Duration.ofSeconds(30))
                .metrics(true)
                .build();
    }

    @Bean
    WebClient partnerWebClient(
            @Qualifier("partnerConnectionProvider")
            ConnectionProvider provider) {

        HttpClient transport = HttpClient.create(provider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
                .baseUrl("https://api.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
~~~

**Điều đoạn code thực hiện:**

1. Tạo **một ConnectionProvider có tên** giúp nhận diện trong metrics, không tạo mới theo từng request.
2. Đặt giới hạn connection và pending acquisition hữu hạn.
3. Tách **connect timeout** khỏi **response timeout**.
4. Dùng cùng provider cho HttpClient mà WebClient sử dụng.
5. Cấu hình base URL/API Accept cố định cho upstream.
6. Đăng ký **destroyMethod = "dispose"** để container Spring quản lý việc giải phóng provider khi ứng dụng dừng.

**metrics(true)** yêu cầu hệ thống có bộ instrumentation tương thích (thường là Micrometer) nếu muốn thu metrics thực tế. Không nên bật chỉ vì muốn logging body; đây là số liệu tài nguyên, không phải wiretap. Có thể tạm bỏ cấu hình metrics nếu project chưa triển khai registry phù hợp.

### 3.1. Vì sao không viết new ConnectionProvider trong mỗi method?

**Sai mô hình:**

~~~java
Mono<ProductDto> fetch(String id) {
    ConnectionProvider provider = ConnectionProvider.builder(
                    "temp-pool")
            .maxConnections(10)
            .build();
    HttpClient client = HttpClient.create(provider);
    WebClient webClient = WebClient.builder()
            .clientConnector(new ReactorClientHttpConnector(client))
            .build();
    return webClient.get()
            .uri("https://api.example.com/v1/products/{id}", id)
            .retrieve()
            .bodyToMono(ProductDto.class);
}
~~~

Mỗi lần gọi tạo thêm một provider/pool và không quản lý dispose, khiến connection reuse kém, tăng tài nguyên và mất khả năng kiểm soát giới hạn. **WebClient, HttpClient và ConnectionProvider** nên được quản lý theo vòng đời component/upstream, trừ khi có yêu cầu isolation đặc biệt.

### 3.2. Khi nào cần nhiều pool?

| Kiến trúc | Gợi ý |
| --- | --- |
| Nhiều endpoint cùng upstream, cùng policy xác thực/timeout | Có thể dùng một WebClient và pool dùng chung. |
| Tách catalog đọc và thanh toán ghi | Cân nhắc provider và concurrency budgets riêng để không ảnh hưởng lẫn nhau. |
| Upstream khác nhau về proxy/TLS/CA/certificate pinning | Tách transport/client theo ranh giới bảo mật. |
| Một API key có quota thấp hơn API key khác | Có thể cần rate limiter riêng; pool riêng không tự đảm bảo quota. |
| Traffic download lớn và request metadata nhỏ | Cân nhắc pool hoặc bulkhead riêng để streaming dài không chiếm mọi tài nguyên. |

Nếu có nhiều HttpClient cùng dùng một ConnectionProvider, chúng có thể chia sẻ pool theo remote endpoint. Việc tách **WebClient object** không nhất thiết tạo tài nguyên độc lập nếu connector/provider vẫn chung.

## 4. Các nút tuning của ConnectionProvider

ConnectionProvider có nhiều tùy chọn hơn số connection tối đa. Cần hiểu tính chất của từng nút trước khi chỉnh.

| Tùy chọn | Ý nghĩa thực tế | Cần chú ý |
| --- | --- | --- |
| **maxConnections(n)** | Mức tối đa connection được quản lý cho một pool/đích theo implementation. | Tăng quá lớn có thể khiến upstream bị dồn tải, socket tăng. |
| **pendingAcquireMaxCount(n)** | Mức tối đa người xin connection phải chờ. | Giới hạn queue bảo vệ bộ nhớ, độ trễ và caller đã hết hạn. |
| **pendingAcquireTimeout(duration)** | Thời gian tối đa chờ acquire. | Không bao gồm toàn bộ connect, upload và response. |
| **maxIdleTime(duration)** | Giới hạn thời gian connection ở trạng thái nhàn rỗi. | Giảm xác suất dùng lại connection mà server/proxy đã đóng. |
| **maxLifeTime(duration)** | Giới hạn tuổi thọ connection. | Hỗ trợ rotation, không đảm bảo thay thế tức thì khi connection bận. |
| **evictInBackground(duration)** | Chu kỳ quét/loại bỏ connection không còn phù hợp theo policy. | Có chi phí nền; cần quản lý vòng đời provider. |
| **fifo()** | Ưu tiên dùng connection nhàn rỗi đã ở pool lâu hơn. | Có thể chạm connection lâu không dùng và đã stale. |
| **lifo()** | Ưu tiên connection nhàn rỗi gần đây. | Có thể giữ một số connection nhàn rỗi rất lâu tới lúc eviction. |
| **metrics(true)** | Phát số liệu pool khi instrumentation hỗ trợ. | Kiểm soát tags/cardinality và dependency. |

Không có một bộ giá trị đúng cho mọi workload. Một dịch vụ chỉ GET JSON nhỏ với latency 40 ms khác hẳn endpoint tải PDF 500 MB trong vài phút. Hãy lấy **số request đồng thời, thời gian giữ connection và quota upstream** làm cơ sở sizing.

### 4.1. Ví dụ sizing sơ bộ

Theo Little's Law ở trạng thái tương đối ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- **L** là số request đồng thời trung bình.
- **λ** là số request/giây đi vào hệ thống.
- **W** là thời gian request giữ tài nguyên tương ứng, tính bằng giây.

Nếu có khoảng **100 request/giây**, thời gian HTTP exchange giữ connection trung bình **0,2 giây**, mức concurrency trung bình gần **20**. Nhưng không nên đặt maxConnections đúng bằng 20 rồi cho là xong:

- P95/P99 latency có thể cao hơn trung bình nhiều lần.
- Lưu lượng có burst.
- HTTP/2 multiplexing làm quan hệ request/connection khác HTTP/1.1.
- Streaming có thể giữ connection rất lâu.
- Mỗi instance có lưu lượng và pool riêng.
- Giới hạn upstream có thể thấp hơn khả năng kết nối client.

Từ ước lượng, cần **load test** để chọn maxConnections, pending queue và timeout. Tránh coi ví dụ **64/128/2s** là khuyến cáo chung.

### 4.2. maxIdleTime và maxLifeTime khác nhau

**maxIdleTime** xét quãng thời gian connection không được dùng; **maxLifeTime** xét tổng thời gian tồn tại. Một connection mới được tạo có thể vẫn quá tuổi theo maxLifeTime dù gần đây liên tục phục vụ request.

Ví dụ gateway/proxy đóng connection idle sau 60 giây. Đặt **maxIdleTime** thấp hơn ngưỡng này có thể giảm xác suất dùng lại connection stale, nhưng không loại bỏ hoàn toàn race: server có thể đóng socket đúng lúc client đang chuẩn bị sử dụng lại.

**evictInBackground** giúp chủ động quét khi không có request mới, thay vì chỉ loại bỏ connection cũ ở thời điểm acquire/release. Tuy nhiên, cấu hình eviction quá dày có thể gây chi phí không cần thiết. Test kết hợp cả trường hợp server chủ động đóng idle connection.

### 4.3. FIFO hay LIFO?

~~~text
Pool idle:
  A (idle 40s)  B (idle 10s)  C (idle 1s)

FIFO -> ưu tiên A (đã rảnh lâu hơn).
LIFO -> ưu tiên C (được sử dụng gần đây nhất).
~~~

**LIFO** có thể giúp các connection đang được sử dụng thường xuyên giữ trạng thái ấm và dễ có các connection rảnh lâu được eviction; **FIFO** có thể phân phối cơ hội tái sử dụng rộng hơn. Đây là tối ưu phụ, không phải thuốc chữa thiếu giới hạn concurrency hay upstream lỗi. Phải kiểm thử với load balancer/idle timeout trong tuyến mạng thực tế.

## 5. Timeout: chờ pool, kết nối, phản hồi và deadline tổng

Một lỗi “request bị timeout” có thể bắt nguồn từ nhiều giai đoạn:

~~~text
logical request bắt đầu
    |
    v
chờ acquire connection  --> pendingAcquireTimeout
    |
    v
DNS / connect / TLS      --> connect timeout và TLS-specific timeout
    |
    v
gửi HTTP request        --> upload/write progress, transport timeout
    |
    v
nhận headers/body        --> responseTimeout, network read behavior
    |
    v
decode / downstream      --> caller deadline và application processing budget
~~~

| Timeout | Cấu hình ở đâu? | Nó không bảo đảm điều gì? |
| --- | --- | --- |
| **pendingAcquireTimeout** | ConnectionProvider | Không giới hạn thời gian mở TCP hay tải response. |
| **CONNECT_TIMEOUT_MILLIS** | Netty ChannelOption trên HttpClient | Không nhất thiết bao trùm DNS/TLS và toàn bộ request. |
| **responseTimeout** | Reactor Netty HttpClient | Không thay thế overall call deadline; response streaming có thể kéo dài nếu vẫn tiến triển. |
| **SSL handshake timeout** | TLS/SSL provider configuration | Không tự giới hạn HTTP body/JSON processing. |
| **Mono.timeout** | Reactive pipeline ở tầng ứng dụng | Không phân loại nguyên nhân network nếu dùng riêng; cần xem exception/cause. |
| **Overall request deadline** | Policy gọi upstream, bao gồm retry/backoff | Không tự sinh chỉ từ việc thiết lập một trong các timeout trên. |

### 5.1. responseTimeout không phải thời hạn tổng

~~~java
HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));
~~~

**responseTimeout** hướng tới giới hạn chờ các hoạt động đọc response ở mức network theo implementation. Nó hữu ích khi server ngừng gửi dữ liệu, nhưng không nên dùng để suy rằng toàn bộ request bao gồm queue, DNS, upload, retry và xử lý body sẽ luôn hoàn tất trong 5 giây.

Với WebClient, đặt timeout ở pipeline khi có deadline nghiệp vụ:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .timeout(Duration.ofSeconds(8));
~~~

Trong ví dụ, **timeout(8s)** giới hạn thời gian publisher từ lúc được subscribe đến khi hoàn tất; khi timeout, cancellation cần lan xuống network subscription. Với một chain có retry, vị trí đặt **timeout** rất quan trọng (phần 9).

### 5.2. Không gán nhầm timeout local thành HTTP 408 hoặc 504

- **HTTP 408**: một HTTP peer đã gửi response nói rằng nó không nhận đủ request kịp thời.
- **HTTP 504**: gateway đã gửi response nói rằng nó không đợi được upstream đúng hạn.
- **Pending acquire timeout**: client không có connection để dùng kịp thời; có thể chưa gửi gì tới server.
- **Connect timeout**: không hoàn thành việc kết nối theo deadline; thường chưa nhận response.
- **Response timeout**: lỗi transport khi chờ response/read, có thể đã gửi request và server có thể vẫn xử lý.
- **Mono.timeout**: lỗi do deadline ở pipeline; có thể xảy ra tại nhiều giai đoạn.

Phân loại đúng giúp quyết định **retry**, **circuit breaker** và **điều tra nguyên nhân**. Với POST có tác dụng phụ, timeout sau khi gửi request không đảm bảo server chưa commit.

## 6. Vòng đời của ConnectionProvider và event loops

**ConnectionProvider** dùng chung là tài nguyên có vòng đời dài. Khi đóng provider, các connection/pool liên quan bị dispose; thực hiện việc này trong lúc request còn chạy có thể gây lỗi không mong đợi.

### 6.1. Quản lý bằng Spring bean

Ở ví dụ phần 3:

~~~java
@Bean(name = "partnerConnectionProvider", destroyMethod = "dispose")
ConnectionProvider partnerConnectionProvider() {
    return ConnectionProvider.builder("partner-catalog")
            .maxConnections(64)
            .pendingAcquireMaxCount(128)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .build();
}
~~~

Spring gọi destroy method khi ApplicationContext quản lý bean kết thúc. Không tự gọi **provider.dispose()** sau mỗi WebClient request. Khi shutdown, cần tổ chức ngừng nhận công việc mới, xử lý các request đang bay theo deadline và sau đó giải phóng tài nguyên.

Một gateway dùng hai WebClient có thể cùng tham chiếu provider; nếu dispose provider của một client thì client còn lại cũng có thể bị ảnh hưởng. Hãy ghi rõ **ai sở hữu resource** và **ai chịu trách nhiệm đóng**.

### 6.2. ConnectionProvider không phải LoopResources

Reactor Netty còn dùng các **event loop threads** quản lý I/O, thường được cung cấp qua **HttpResources/LoopResources** dùng chung. Tạo ConnectionProvider riêng **không tự động tạo nhóm event-loop threads riêng**.

Trong ứng dụng Spring, **ReactorResourceFactory** có thể được dùng để quản lý tài nguyên Reactor Netty theo lifecycle Spring, kể cả trường hợp sử dụng global resources hoặc cấu hình resource riêng. Nếu triển khai lựa chọn này, cần nhất quán với cách tạo **ReactorClientHttpConnector** và tránh việc vừa dùng global resources vừa tự đóng một provider vẫn đang được các component khác tham chiếu.

Khi thật sự cần isolation event loops, Reactor Netty hỗ trợ cấu hình **LoopResources** trên HttpClient, nhưng đây là quyết định cấp kiến trúc: tăng số event loops không tự giải quyết blocking callbacks, upstream rate limit hay thiếu pool capacity.

### 6.3. Đừng chặn Netty event loop

Sai lầm thường gặp:

~~~java
Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .map(product -> {
            try {
                Thread.sleep(2_000); // SAI: chặn luồng thực thi reactive.
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", ex);
            }
            return product;
        });
~~~

Đoạn trên có cú pháp Java hợp lệ nhưng là **anti-pattern**: việc **sleep/block trực tiếp trong map/doOnNext** có thể chặn event-loop thread và khiến nhiều request khác chậm. Trong code production, không chờ synchronous I/O hoặc sleep ở callback reactive.

Nếu phải gọi một API blocking, chuyển công việc có kiểm soát sang scheduler phù hợp:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<EnrichedProduct> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .publishOn(Schedulers.boundedElastic())
        .map(product -> blockingEnrichment(product));
~~~

**blockingEnrichment** do ứng dụng định nghĩa; đây chỉ là cách ly ví dụ cho công việc blocking bắt buộc. **boundedElastic** cũng có giới hạn; không nên dùng làm nơi chất mọi tác vụ chậm vô hạn. Tốt hơn là dùng toàn bộ API non-blocking nếu có thể.

## 7. Connection pool, streaming và backpressure

Một WebClient request có thể nhận status rất sớm nhưng response body lớn mất nhiều phút. Trong thời gian đó, connection/HTTP stream vẫn có thể bị chiếm dụng.

Ví dụ response DTO nhỏ:

~~~java
Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class);
~~~

Ví dụ xử lý NDJSON theo từng object nếu server cung cấp đúng content type/codec:

~~~java
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

Flux<EventDto> events = webClient.get()
        .uri("/v1/events")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(EventDto.class)
        .doOnNext(event -> processEvent(event));
~~~

**EventDto** và **processEvent** thuộc code ứng dụng. Ví dụ này chỉ đúng nếu server phát dữ liệu theo định dạng mà JSON decoder có thể đọc tiến dần; không phải mọi JSON array đều được tách từng record theo cùng cách.

Các nguyên tắc:

1. Một **Flux** chưa subscribe không mở network request; subscribe bắt đầu pipeline.
2. Chỉ lấy status/header **không bảo đảm body đã được tiêu thụ hết**.
3. Khi body được đọc hoàn chỉnh, connection thường có cơ hội được tái sử dụng nếu transport cho phép.
4. Khi caller cancel hoặc timeout, connection/stream có thể phải đóng thay vì trả về pool rảnh; không hứa tái sử dụng trong mọi trường hợp.
5. **Backpressure** là tín hiệu nhu cầu trong pipeline, không phải giới hạn tổng số byte hoặc số concurrent requests.
6. Nếu downstream xử lý chậm, phải tránh queue không giới hạn giữa network và consumer.

### 7.1. Dùng exchangeToMono đúng vòng đời response

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();

            if (status == 404) {
                return Mono.empty();
            }
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMap(Mono::error);
            }
            return response.bodyToMono(ProductDto.class);
        });
~~~

**exchangeToMono** cho phép phân nhánh theo status. Theo contract Spring WebClient, sau khi Mono trả về từ callback hoàn tất, body còn chưa tiêu thụ được framework xử lý giải phóng phù hợp; đừng tự giữ **ClientResponse** hoặc **DataBuffer** để đọc ngoài vòng đời hợp lệ. Nếu dùng **exchangeToFlux**, phải tiêu thụ hoặc xử lý cancellation của Flux tới khi kết thúc.

Không dùng API **exchange()** cũ/low-level một cách tùy tiện rồi bỏ quên response body. Rò rỉ hoặc không giải phóng body có thể làm connection bị giữ và khiến **pending acquire** tăng.

### 7.2. Giới hạn kích thước dữ liệu trong bộ nhớ

WebClient có thể cấu hình codec buffer limit:

~~~java
WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
~~~

Giới hạn codec áp dụng với các bước cần buffer nội dung theo codec phù hợp; **không phải giới hạn tổng HTTP response byte trong mọi pipeline streaming**. Nếu cần giới hạn tải file hoặc NDJSON, ứng dụng vẫn phải đếm byte/số record, hạn chế buffer downstream và kiểm soát quota đĩa.

Khi tự thao tác **DataBuffer/Netty ByteBuf**, chú ý reference counting và quyền sở hữu. Không giữ một DataBuffer sau callback nếu resource đã được release; dùng **DataBufferUtils** hoặc codec chính thức và xử lý đúng nhánh lỗi/hủy.

## 8. Giới hạn concurrency trước khi yêu cầu connection

Nếu gọi 10.000 request ngay lập tức, ConnectionProvider có queue hữu hạn sẽ bảo vệ transport nhưng không biến một workload vô hạn thành ổn định. Tốt hơn là giới hạn số request đồng thời ở pipeline:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<ProductDto> products = Flux.fromIterable(productIds)
        .flatMap(id -> webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class),
                8); // Tối đa 8 inner publishers đồng thời ở toán tử này.
~~~

Tham số **concurrency = 8** giới hạn các inner subscriptions do flatMap điều phối trong pipeline này. Đây **không phải** giới hạn toàn bộ requests của mọi thread, mọi service instance hoặc mọi WebClient khác; nếu cần global concurrency, hãy áp dụng semaphore/bulkhead tương ứng.

### 8.1. ConnectionProvider và rate limiter không thay nhau

| Chính sách | Nó giới hạn |
| --- | --- |
| ConnectionProvider maxConnections | Số connection vật lý ở pool/đích. |
| pendingAcquireMaxCount | Số request xin connection được xếp chờ. |
| flatMap concurrency / semaphore | Số logical operations đang chạy theo scope ứng dụng. |
| Token bucket / rate limiter | Request được khởi tạo theo cửa sổ thời gian/quota. |
| Circuit breaker | Tạm giảm gọi khi upstream thường xuyên lỗi. |
| Retry budget | Mức lưu lượng phát sinh thêm vì retry. |

Ví dụ API cho tối đa **100 request/giây**. Một pool chỉ có 10 connection vẫn có thể gửi hàng nghìn request/giây nếu mỗi request hoàn tất rất nhanh; cần rate limiter riêng. Ngược lại, pool 100 connection không bảo đảm 100 requests có thể thực thi khi upstream dùng HTTP/2 stream limits hoặc đang quá tải.

### 8.2. Tránh pending queue quá lớn khi có nhiều lớp queue

Nếu ứng dụng đã có queue công việc dài, tiếp đến là bulkhead queue và cuối cùng lại có pending acquire queue, tổng thời gian chờ có thể vượt deadline caller từ lâu. Một thiết kế tốt xác định **một hoặc vài điểm admission control rõ ràng**, để lỗi quá tải được trả sớm thay vì tiếp tục tích lũy request cũ.

## 9. Retry, backoff và deadline không được nhân tải vô hạn

Trong WebClient, lỗi có thể là **WebClientResponseException** khi upstream trả 4xx/5xx qua retrieve, **WebClientRequestException** hoặc exception network khác khi request chưa nhận response phù hợp, hoặc lỗi **codec** khi body không decode được.

Một policy GET có thể cân nhắc 502/503/504, nhưng phải tránh retry 401/403, dữ liệu sai và mọi timeout không rõ nguyên nhân theo một quy tắc chung.

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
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
                        .filter(error ->
                                error instanceof WebClientResponseException ex
                                        && (ex.getStatusCode().value() == 502
                                        || ex.getStatusCode().value() == 503
                                        || ex.getStatusCode().value() == 504)))
        .timeout(Duration.ofSeconds(8));
~~~

Trong ví dụ:

- **Retry.backoff(2, ...)** cho tối đa **2 lần retry** sau lần đầu (tối đa 3 attempts), không phải tổng cộng 2 attempts.
- **retryWhen** chỉ áp dụng cho các exception HTTP 502/503/504 đã chọn.
- **jitter(0.5)** giúp giảm hiện tượng nhiều instance retry đồng loạt.
- **timeout(8s)** đặt **sau retryWhen**, nên giới hạn thời gian của toàn pipeline gồm các attempts và thời gian chờ.
- Code cố ý chưa xử lý **Retry-After**; với upstream có header này phải bổ sung policy tôn trọng delay, không dùng đoạn ví dụ như một retry engine hoàn chỉnh.

Một retry trong lúc pool đang cạn có thể làm tình trạng xấu hơn. Trước khi retry một lỗi pool acquisition, cần xem đây có phải **local overload** và nên fail-fast/rate-limit thay vì tăng lưu lượng.

### 9.1. HTTP 429 và Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

**Retry-After** có thể là số giây thập phân không âm hoặc HTTP-date. Nếu upstream yêu cầu chờ 30 giây nhưng caller chỉ còn deadline 5 giây, **không rút ngắn xuống 1 giây để thử lại**. Trả lỗi có ngữ nghĩa hoặc, nếu workflow cho phép, lưu một job trì hoãn có chống trùng.

ConnectionProvider không hiểu header **Retry-After** và không biết quota API key, nên mọi chính sách rate-limit/retry phải ở tầng khác. Retry phải xét thêm idempotency của method: GET thường dễ thử lại hơn **POST tạo đơn hàng**. Dù response body bị cắt hoặc client timeout, POST có thể đã commit ở server; cần idempotency key hoặc cơ chế đối soát.

### 9.2. Các loại retry ảnh hưởng tới connection như thế nào?

| Sự kiện | Hệ quả có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| HTTP 503 hoàn chỉnh, body đã được xử lý | Connection có thể tái sử dụng. | Đánh giá backoff, deadline, upstream load. |
| Lỗi connect timeout | Không có connection khả dụng cho exchange đó. | Xem DNS/network, không retry ồ ạt. |
| Pool acquire timeout | Không có connection được cấp trong hạn. | Điều tra active/pending; giảm concurrency hoặc tăng năng lực có căn cứ. |
| Network reset khi đọc body | Connection thường không tái sử dụng được. | Hủy/cleanup response; đánh giá an toàn retry. |
| Cancellation ở giữa stream | Có thể đóng connection/stream đang dùng. | Tránh giữ tài nguyên, không coi server rollback. |
| Retry toàn bộ GET nhiều lần đồng thời | Nhân số attempts và gây tăng pool pressure. | Retry budget, backoff, jitter, circuit breaker. |

## 10. HTTP/1.1, HTTP/2 và ConnectionProvider

**Reactor Netty HttpClient** có thể hỗ trợ nhiều phiên bản HTTP tùy cấu hình, TLS và khả năng upstream. Phiên bản thực tế ảnh hưởng cách dùng connection.

| Đặc tính | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Nhiều request đồng thời | Thường cần phân bổ kết nối phù hợp. | Có thể multiplex nhiều stream trên một connection. |
| Request body chưa biết độ dài | Có thể dùng chunked transfer coding. | Dùng DATA frames; không dùng Transfer-Encoding: chunked. |
| Backpressure/flow control | Gắn với I/O và connection. | Có flow control ở cấp connection/stream. |
| Số HTTP requests và số connection | Không bằng nhau nhưng quan hệ thường gần hơn. | Có thể khác biệt lớn do multiplex. |
| Điều chỉnh maxConnections | Ảnh hưởng số socket và concurrency tiềm năng. | Không tương đương trực tiếp số stream đồng thời. |

Không bật HTTP/2 trong cấu hình rồi suy ngay tất cả calls sẽ dùng HTTP/2. Việc đàm phán TLS/ALPN, proxy, server support và fallback có thể khiến giao thức thực tế khác mong đợi. Khi đo capacity, cần quan sát **protocol được dùng thật** và số stream/connection nếu implementation/metrics hỗ trợ.

### 10.1. HTTP/2 không giải quyết rate limit

Một HTTP/2 connection có thể mang nhiều stream, khiến pool active connections thấp dù application concurrency rất cao. Nếu thấy connection count chỉ có 1–2, không có nghĩa upstream nhận tải thấp. Vẫn phải đo request rate, số in-flight operations, response latency và lỗi 429/503.

Khi proxy chuyển HTTP/2 sang HTTP/1.1 ở chặng sau, upstream có thể có connection pool và giới hạn riêng. Tuning chỉ ở client không đủ để suy behavior của toàn tuyến.

## 11. TLS, proxy, DNS và bảo vệ đích kết nối

ConnectionProvider là cơ chế quản lý tài nguyên, không kiểm tra URI có được phép gọi hay không. Nếu ứng dụng nhận URL do người dùng cung cấp, cần tránh **SSRF**, truy cập dải IP nội bộ ngoài chính sách và gửi credential sang host lạ.

Các nguyên tắc:

1. **Base URL** phải được lấy từ cấu hình tin cậy; dữ liệu người dùng nên chỉ là path/query variables.
2. Sử dụng **UriBuilder** để encode path/query đúng thành phần; không nối chuỗi tùy ý.
3. Xác thực scheme HTTPS, host/port allowlist và destination IP theo chính sách, đặc biệt khi có DNS rebinding.
4. Kiểm soát auto-follow redirect ở transport và **kiểm tra lại đích trước từng hop** nếu có khả năng đổi host.
5. Không chuyển **Authorization, Cookie, API key hoặc request body** tới origin chưa được phép.
6. Duy trì TLS certificate/hostname verification đúng chuẩn; **không cài trust-all** để khắc phục lỗi chứng chỉ.
7. Khi dùng proxy công ty, cần đo thời gian qua proxy, xác minh chính sách routing/DNS và giới hạn kết nối ở proxy.

### 11.1. TLS và connection reuse

Connection mới dùng HTTPS thường cần TCP connect và TLS handshake. Pool giúp tái sử dụng các kết nối đã xác thực, giảm chi phí lặp lại. Tuy nhiên, connection có thể bị đóng bởi proxy/load balancer, restart server hoặc lifetime policy; client phải chịu được lỗi khi socket đang tái sử dụng trở nên stale.

**Không tắt TLS verification** hoặc pin IP động chỉ để “giữ pool ổn định”. Với dịch vụ cần certificate pinning/mTLS, cấu hình SSL Context an toàn, quản lý vòng đời certificate và kiểm thử quá trình rotation.

### 11.2. DNS không phải một số liệu pool

DNS failure, TCP connection timeout, TLS handshake timeout và pool acquisition timeout là **những loại lỗi khác nhau**. DNS caching, proxy routing và resolved IP có thể làm một hostname tương ứng nhiều đích vật lý theo thời gian. Không gộp tất cả thành “connection pool exhausted”; cần quan sát exception/cause và các giai đoạn timing.

## 12. Metrics và tracing cho ConnectionProvider

Tuning không có metrics thường chỉ là đoán. Khi bật instrumentation và có registry phù hợp, Reactor Netty có thể xuất các số liệu trạng thái pool; tên metric cụ thể phụ thuộc phiên bản.

| Nhóm metric | Điều cần xem | Cách diễn giải |
| --- | --- | --- |
| **Active connections** | Connection đang được sử dụng/active theo định nghĩa pool. | Cao liên tục có thể gần saturation, nhưng HTTP/2 cần xét multiplexing. |
| **Idle connections** | Connection đang rảnh trong pool. | Idle thấp trong lúc active cao có thể báo thiếu capacity; idle cao liên tục cần xem lifetime/keepalive. |
| **Pending acquisitions** | Số yêu cầu đang chờ connection. | Cao kéo dài cho thấy queue pressure; caller latency tăng. |
| **Pending acquire time** | Thời gian chờ lấy connection. | P95/P99 tăng có thể báo contention hoặc upstream response lâu. |
| **Pool errors/timeouts** | Lỗi pending capacity, acquire timeout, close/reset. | Phân loại local overload và network fault. |
| **HTTP client response time** | Latency của HTTP exchanges. | Nếu response chậm, connection bị giữ lâu hơn. |
| **Connect/TLS timing** | Chi phí thiết lập socket mới. | Giúp chẩn đoán connection churn và kết nối stale. |

Các metric Reactor Netty thường có namespace dạng **reactor.netty.connection.provider.*** hoặc **reactor.netty.http.client.***; hãy kiểm tra tên/tag thực tế từ runtime và phiên bản. Không hard-code dashboard theo tên metric đoán trước rồi coi thiếu số liệu là không có lỗi.

### 12.1. Ví dụ dấu hiệu saturation

~~~text
Thời điểm A:
  active = 20, idle = 40, pending = 0
  p95 acquire = 1 ms

Thời điểm B:
  active = 64, idle = 0, pending = 110
  p95 acquire = 1.7 s, timeout rate tăng
~~~

Nếu pool có giới hạn 64, mẫu B gợi ý đang rất căng. Nhưng **không tăng maxConnections ngay** mà phải kiểm tra:

- Upstream đang chậm hoặc trả 503?
- Có response body/stream chưa được tiêu thụ hoặc không được cancel?
- Có blocking code trên event loop?
- Có một loạt retry làm số requests tăng đột biến?
- Có quá nhiều instance cùng gọi vào một upstream có quota thấp?
- HTTP/2 stream limit/proxy có ảnh hưởng?
- Pending queue làm request trễ sau khi deadline nghiệp vụ đã hết?

Sau khi xác định nguyên nhân mới quyết định **giảm concurrency, giới hạn retry, tối ưu response handling** hay tăng capacity có căn cứ.

### 12.2. Tránh metric cardinality cao và log nhạy cảm

Metric label nên dùng **upstream name**, **route template**, **method**, **status family** và pool name ổn định. Không gắn raw URL chứa product ID, email, token hoặc query tùy ý vào metric tags, vì cardinality sẽ tăng nhanh.

**Wiretap/DEBUG network logging** có thể lộ header/body nhạy cảm nếu cấu hình không cẩn thận. Chỉ bật khi có mục đích điều tra rõ ràng, giới hạn thời gian/phạm vi và có cơ chế che Authorization/Cookie, tránh sử dụng nó làm giải pháp giám sát mặc định.

## 13. Kiểm thử ConnectionProvider và HttpClient thực tế

Để kiểm thử cấu hình pool, cần **transport qua socket thật**. Một **WebClient mock** hoặc **mock HTTP exchange** không tạo connection nên không thể chứng minh maxConnections, pendingAcquireTimeout, idle eviction hay HTTP/2 multiplexing. Có thể dùng **Reactor Netty HttpServer**, **MockWebServer** hoặc **WireMock** theo dependency của dự án.

### 13.1. Test cơ bản với Reactor Netty HttpServer

Ví dụ sử dụng JUnit 5 và StepVerifier:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.client.HttpClient;
import reactor.netty.http.server.HttpServer;
import reactor.netty.resources.ConnectionProvider;
import reactor.test.StepVerifier;

class ReactorNettyPoolTest {
    @Test
    void requestUsesConfiguredTransport() {
        DisposableServer server = HttpServer.create()
                .host("127.0.0.1")
                .port(0)
                .route(routes -> routes.get("/health",
                        (req, res) -> res.sendString(Mono.just("ok"))))
                .bindNow();

        ConnectionProvider pool = ConnectionProvider.builder("test-pool")
                .maxConnections(2)
                .pendingAcquireMaxCount(2)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();

        try {
            HttpClient transport = HttpClient.create(pool)
                    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
                    .responseTimeout(Duration.ofSeconds(2));

            WebClient client = WebClient.builder()
                    .baseUrl("http://127.0.0.1:" + server.port())
                    .clientConnector(
                            new ReactorClientHttpConnector(transport))
                    .build();

            StepVerifier.create(client.get()
                            .uri("/health")
                            .retrieve()
                            .bodyToMono(String.class))
                    .expectNext("ok")
                    .verifyComplete();
        } finally {
            pool.dispose();
            server.disposeNow();
        }
    }
}
~~~

Đây là **integration test local qua TCP** (dùng HTTP không mã hóa chỉ trên loopback test). Nó xác nhận WebClient dùng connector/transport đã cấu hình và đọc response được. **Nó chưa chứng minh giới hạn pool đạt tải**, vì chỉ gửi một request; các kịch bản saturation bên dưới phải được kiểm thử riêng.

### 13.2. Ma trận kiểm thử quan trọng

| Kịch bản | Điều cần quan sát |
| --- | --- |
| Một GET trả **200** | Request đi qua HttpClient/connector đã cấu hình, body decode đúng. |
| Nhiều GET nối tiếp | Connection có thể tái sử dụng; không tạo pool cho mỗi request. |
| Concurrent GET vượt maxConnections HTTP/1.1 | Pending acquires tăng; không mở connection vô hạn. |
| Pending queue đạt giới hạn | Request ngoài quota chờ bị từ chối có kiểm soát. |
| Pending acquire quá hạn | Phát sinh lỗi local acquire, không ngụy tạo HTTP 503 từ server. |
| Server trả response chậm | responseTimeout/deadline hoạt động theo phạm vi cấu hình. |
| Server chỉ gửi headers rồi treo body | Không coi status 200 là hoàn thành; timeout/cancel body. |
| Upstream đóng idle socket | Client không dùng mãi stale connection; recovery an toàn. |
| maxIdleTime và eviction | Connection rảnh quá hạn được loại bỏ theo lifecycle. |
| maxLifeTime hết hạn | Connection không được giữ vô hạn bất chấp policy, xét active exchange. |
| Caller cancel khi đang chờ pool | Pending request được hủy; không tiếp tục gửi ngoài ý muốn. |
| Caller cancel khi đang stream | Network resources được xử lý, không giữ active connection vô hạn. |
| Flux có downstream chậm | Không tích lũy DataBuffer không giới hạn, xử lý backpressure/cancellation. |
| HTTP/2 cùng endpoint | Multiplexing khác HTTP/1.1; không so request count với socket count trực tiếp. |
| 429/503 đồng loạt và retry | Tổng attempts bị giới hạn, không tạo retry storm. |
| Context shutdown | Pool được dispose đúng sau khi ngừng công việc, không rò socket/thread. |

### 13.3. Kiểm thử pool saturation

Một kịch bản kiểm thử có thể:

1. Tạo **ConnectionProvider.maxConnections(1)**, **pendingAcquireMaxCount(1)** và pendingAcquireTimeout rất ngắn, chẳng hạn 100 ms.
2. Dùng server HTTP/1.1 giữ response của request đầu trong khoảng lớn hơn 100 ms.
3. Kích hoạt **ba request đồng thời** tới cùng host, bảo đảm cả ba cùng yêu cầu connection.
4. Quan sát: một request có connection, tối đa một request được chờ, request vượt quota có thể bị từ chối; một request chờ quá hạn có thể gặp acquire timeout.
5. Xác minh **không có ba connection cùng được mở**, số requests tới server đúng thực tế và tất cả tài nguyên được dọn.

Kết quả cụ thể còn phụ thuộc scheduler và cuộc đua thời gian, vì vậy test nên có synchronization/latch phù hợp thay vì chỉ **Thread.sleep** rồi đoán thứ tự. Với HTTP/2, giới hạn stream có thể thay đổi điều kiện: hãy ép HTTP/1.1 trong test nếu muốn kiểm tra số connection theo mô hình một exchange đồng thời trên một connection.

### 13.4. Test lỗi mạng khác lỗi pool

Nên có server giả lập cho:

- DNS không giải được tên, lỗi connect và TLS handshake (không có HTTP status).
- 503 có Retry-After, server thực sự trả response.
- Server đóng kết nối sau khi đã trả một phần body.
- Proxy/nginx giả lập đóng keep-alive idle socket.
- Streaming không kết thúc và caller cancel.
- 302 trỏ sang host bị cấm, xác nhận **không có request tới host đó**.
- Một POST được server xử lý nhưng response bị mất, xác minh policy không tạo side effect trùng.

Nếu dùng **MockWebServer**, giữ phiên bản mock artifact tương thích với OkHttp đang dùng trong test. Nếu dùng **Reactor Netty HttpServer**, không chia sẻ các resource test chưa được dispose giữa các trường hợp nếu test cần isolation.

## 14. Tình huống thực tế: Catalog API và Export API

Giả sử một ứng dụng đồng bộ dữ liệu từ hai endpoint:

~~~text
GET /v1/products/{id}       JSON nhỏ, latency thấp, lưu lượng lớn.
GET /v1/exports/{jobId}     Tệp lớn, streaming nhiều phút.
~~~

Nếu cả hai dùng một pool không giới hạn logic, các download dài có thể làm các GET nhỏ chờ connection, đặc biệt qua HTTP/1.1. Thiết kế có thể tách:

| Thành phần | Catalog reads | Export downloads |
| --- | --- | --- |
| **WebClient** | Client chuyên request/response nhỏ | Client chuyên streaming |
| **ConnectionProvider** | Pool và queue theo latency thấp | Pool/queue nhỏ hơn, chỉ cho số download đồng thời phù hợp |
| **Timeout** | Deadline tổng ngắn | Deadline theo nghiệp vụ download, xử lý tiến độ |
| **Response body** | DTO có kích thước giới hạn | Flux/DataBuffer hoặc ghi file theo luồng, quota đĩa |
| **Retry** | GET retry hạn chế nếu 502/503/504 | Nếu tải dở, cần Range/ETag hoặc resumable protocol theo server |
| **Rate limit** | Theo quota API key | Có thể dùng quota riêng theo endpoint |

Không phải tách hai pool luôn là tốt hơn: nếu cùng upstream có giới hạn connection tổng thấp, tách pool có thể làm **tổng connection tăng vượt quota**. Cần phối hợp với concurrency limit global hoặc chính sách của gateway.

### 14.1. Dấu hiệu cần cải thiện

Một đợt export gây:

~~~text
active pool = maxConnections
idle = 0
pending tăng từ 0 lên gần maxPending
p99 product lookup tăng từ 100ms lên 4s
HTTP 503/504 từ upstream cũng tăng
~~~

Đừng ngay lập tức tăng pool gấp đôi. Kiểm tra:

1. Response export có được đọc dần và cancel khi caller không còn cần?
2. Có một lớp **collectList()** hoặc **bodyToMono(byte[].class)** gom toàn file vào RAM?
3. Concurrency của export có giới hạn riêng không?
4. Upstream đã đạt quota, tiếp tục tăng connections có làm nặng hơn?
5. Có retry nhiều lần hoặc redirect tạo thêm request?
6. Timeout acquire/deadline có phù hợp với SLA lookup nhỏ?

Một hướng giải quyết có thể là **tách bulkhead hoặc pool cho export**, giảm download concurrency, không buffer file, giữ tổng request rate trong quota và ưu tiên lookup có SLA thấp. Tất cả cần được xác nhận qua metrics và load test.

## 15. Checklist vận hành Reactor Netty HttpClient

1. **Xác nhận transport thật**: WebClient đang dùng Reactor Netty hay một connector khác? Không nhầm với JDK HttpClient.
2. **Quản lý WebClient/HttpClient/ConnectionProvider theo lifecycle ứng dụng**, không tạo pool theo từng request.
3. **Đặt maxConnections, pendingAcquireMaxCount, pendingAcquireTimeout hữu hạn** theo nhu cầu và capacity upstream.
4. **Chọn maxIdleTime, maxLifeTime, eviction** dựa trên keep-alive và hành vi proxy/load balancer.
5. **Hiểu FIFO/LIFO** và đo tác động, không dùng để thay thế timeout/concurrency control.
6. **Tách các loại timeout**: acquire, connect, TLS, response, tổng deadline.
7. **Không block event loop** bằng Thread.sleep hoặc I/O blocking trong reactive callbacks.
8. **Giới hạn concurrency ở application layer**; pool không phải rate limiter hay quota chung của nhiều instance.
9. **Tiêu thụ/giải phóng response body đúng cách**, đặc biệt với exchangeToMono/Flux và DataBuffer tùy chỉnh.
10. **Retry có điều kiện** theo status, idempotency, Retry-After, budget và deadline; không retry mọi exception.
11. **Kiểm tra URI, redirect, credential và TLS**; ConnectionProvider không tự ngăn SSRF.
12. **Theo dõi active/idle/pending/acquire time, latency và errors**, không log payload/token nhạy cảm.
13. **Test qua socket thật** cho pool saturation, timeout, cancel, stale connections và streaming.
14. **Kiểm tra HTTP version thực tế**, đặc biệt khi HTTP/2 multiplexing làm socket count khác request count.
15. **Shutdown có kiểm soát**, đóng provider/loop resources khi toàn bộ công việc đã ngừng và không còn component dùng chúng.

### Câu hỏi tự kiểm tra

1. Vì sao **maxConnections(64)** không có nghĩa ứng dụng chỉ được thực hiện 64 HTTP requests/giây?
2. **pendingAcquireTimeout** khác **connect timeout** và **responseTimeout** như thế nào?
3. Nếu HTTP/2 multiplex 100 stream trên một connection, chỉ nhìn active connections có đủ để đánh giá upstream load không?
4. Tại sao không nên tạo **ConnectionProvider** trong mỗi hàm gọi API?
5. Nếu đã nhận status 200 nhưng caller không đọc hoặc cancel body, connection pool có thể chịu hậu quả gì?
6. Khi pool cạn, tăng số attempts retry có thể gây ra vấn đề gì?
7. Nếu server yêu cầu **Retry-After: 60** nhưng deadline của caller còn 4 giây, client nên làm gì?
8. Vì sao một test chỉ mock WebClient không đủ chứng minh maxConnections hoặc idle eviction?

**Kết luận:** **Reactor Netty HttpClient** là HTTP transport của một cấu hình Spring WebClient; **ConnectionProvider** giúp tái sử dụng và giới hạn connection, đồng thời đặt giới hạn cho các yêu cầu chờ acquire. Tuy nhiên, pool không thay thế timeout tổng, backpressure, concurrency/rate limit, retry có idempotency hoặc chính sách bảo mật. Một tích hợp đáng tin cậy cần cấu hình các tầng này cùng nhau, quản lý vòng đời tài nguyên và xác minh bằng **metrics cùng kiểm thử mạng thực**.

### Tài liệu tham khảo

- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — tạo WebClient, connector, retrieve/exchangeToMono và xử lý body.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — clientConnector, Reactor Netty resources, codecs.
- [Spring Framework — ReactorClientHttpConnector API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/reactive/ReactorClientHttpConnector.html) — cầu nối với Reactor Netty.
- [Spring Framework — ReactorResourceFactory API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/reactive/ReactorResourceFactory.html) — lifecycle resource Reactor Netty.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — HttpClient, timeouts, TLS, transport, metrics và connection provider.
- [Reactor Netty — ConnectionProvider API](https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html) — builder, pool sizing, pending acquire, dispose.
- [Reactor Core — Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html) — Publisher/subscription và reactive pipeline.
- [Reactor Core — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — retryWhen, backoff và xử lý lỗi.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status, Retry-After, redirect, idempotency.
