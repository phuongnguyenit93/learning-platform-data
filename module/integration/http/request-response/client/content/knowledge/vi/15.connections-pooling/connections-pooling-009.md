# Tách pool theo hệ thống đích để tránh chiếm hết tài nguyên lẫn nhau

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, client HTTP tin cậy không chỉ phải gửi đúng URI, header, method và body, đọc status/lỗi, xác thực, đặt timeout và retry hợp lý. Nó còn phải **bảo vệ các dịch vụ đích khỏi ảnh hưởng lẫn nhau**: khi hệ thống thanh toán chậm, các kết nối và hàng chờ dành cho thanh toán không được làm nghẽn toàn bộ kết nối của hệ thống tra cứu đơn hàng.

Bài thuộc chương **Kết nối và pool**, tập trung vào cách **tách pool theo hệ thống đích (upstream)** để tránh tình trạng một phụ thuộc chiếm hết tài nguyên. Ta sẽ phân biệt *per-route limit*, *pool độc lập* và *bulkhead concurrency*, thiết kế ngân sách tài nguyên, cấu hình Apache HttpClient 5/Spring RestClient, Reactor Netty/Spring WebClient, OkHttp, JDK HttpClient, và kiểm thử lỗi mạng bất thường bằng HTTP server loopback.

> **Thông điệp chính:** Giới hạn số kết nối *theo host* trong **cùng một pool** không phải lúc nào cũng bảo đảm cô lập hoàn toàn. Khi cần chắc chắn một upstream chậm không làm cạn hạn mức connection/hàng đợi của upstream khác, hãy cấp **ngân sách và pool riêng cho từng hệ thống đích**, đồng thời giới hạn **số lời gọi đồng thời** ở tầng ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một HTTP client/pool dùng chung cho nhiều upstream có thể tạo **resource starvation**.
2. Phân biệt **route**, **origin**, **host**, **logical dependency**, **pool**, **HTTP connection** và **in-flight request**.
3. Phân biệt các giới hạn **max total**, **max per route**, **pool acquire timeout**, **pending acquire count** và **bulkhead semaphore**.
4. Thiết kế pool cho từng đối tác/dịch vụ với ngân sách sockets, threads, pending requests, deadlines và retry rõ ràng.
5. Cấu hình hai `CloseableHttpClient`/connection manager độc lập và tích hợp vào hai Spring `RestClient`.
6. Dùng các `ConnectionProvider` riêng cho Reactor Netty `HttpClient`/Spring `WebClient`; không nhầm một WebClient mới với một pool mới.
7. Hiểu sự khác biệt của OkHttp `ConnectionPool`, `Dispatcher` và JDK `HttpClient` khi tổ chức client theo upstream.
8. Chứng minh bằng test: **A giữ connection lâu nhưng B vẫn truy cập được**.
9. Quan sát pool leased/available/pending, concurrency, 429/5xx, timeout và retry để phát hiện sự cố sớm.
10. Nhận diện trường hợp tách pool chưa đủ: chung event loop, thread pool, CPU, DNS, proxy, database hoặc tổng giới hạn socket hệ điều hành.

## 2. Tình huống: một đối tác chậm làm nghẽn đối tác khác

Một service tích hợp gọi ba hệ thống:

- **Orders API**: tra cứu đơn hàng, cần latency thấp.
- **Payments API**: tạo/đối soát thanh toán, đôi khi phản hồi chậm.
- **Documents API**: tải lên/tải xuống file lớn.

Giả sử ba hệ thống cùng dùng **một** HTTP connection manager có tối đa 40 connections. Trong một đợt sự cố, Payments giữ gần hết connections do response chậm và retry; Orders chỉ cần vài connections nhưng phải đợi pool. Dù bản thân Orders hoạt động bình thường, người dùng vẫn thấy timeout khi tra cứu.

~~~mermaid
flowchart TD
    R["Ứng dụng tích hợp"] --> Q["Pool CHUNG - tổng tối đa 40"]
    Q --> P["Payments: nhiều request chậm"]
    Q --> O["Orders: request nhanh"]
    Q --> D["Documents: download dài"]
    P -. "giữ nhiều slot" .-> Q
    D -. "giữ slot lâu" .-> Q
    Q -. "hết slot / chờ lease" .-> O
~~~

Trong một pool chung có `maxTotal`, một upstream có thể chiếm phần lớn **tổng** tài nguyên nếu per-route cap của nó cao hoặc hệ thống dùng nhiều routes. Ngay cả khi có per-route limit, **các giới hạn dùng chung khác** như worker threads, executor, event loop, connection acquisition queue hay số file descriptors vẫn có thể khiến upstream khác bị ảnh hưởng.

Hướng khắc phục là phân chia tài nguyên dựa theo **hệ thống đích và mức quan trọng của chức năng**, không chỉ theo một con số connection limit toàn ứng dụng.

~~~mermaid
flowchart TD
    R["Ứng dụng tích hợp"] --> O["Orders pool: 12 connections"]
    R --> P["Payments pool: 20 connections"]
    R --> D["Documents pool: 4 connections"]
    O --> OS["Orders upstream"]
    P --> PS["Payments upstream"]
    D --> DS["Documents upstream"]
    P -. "bị treo / hết slot" .-> PS
    O -. "ngân sách riêng" .-> OS
    D -. "download được giới hạn" .-> DS
~~~

**Không nên hiểu “tách pool” là không còn shared failure nào:** các pool vẫn có thể dùng chung CPU, heap, socket file descriptors, DNS resolver, JVM threads, TLS stack, proxy, network interface và cổng NAT. Pool separation là **một lớp bulkhead**, phải kết hợp với các lớp bảo vệ còn lại.

## 3. Nắm đúng thuật ngữ trước khi thiết kế

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Upstream/dependency** | Hệ thống đích ở mức nghiệp vụ | Hệ thống Payments của đối tác X |
| **Origin** | Thường được nhận diện qua scheme, host, port | `https://pay.example:443` |
| **Route** | Cách HTTP engine đi đến đích, có thể gồm target, proxy, TLS layering | Route tới Payments qua proxy |
| **HTTP connection** | Kết nối transport có thể được giữ và tái sử dụng | TCP/TLS connection |
| **Pool** | Nơi quản lý và cấp phát connection, có chính sách hạn mức/vòng đời | Apache pooling manager, Reactor Netty provider |
| **Leased/active** | Connection đang có exchange hoặc được client sử dụng | 18/20 connections đang bận |
| **Available/idle** | Connection còn sống và rảnh, chờ tái sử dụng | 2 connections rảnh |
| **Pending** | Request đang chờ được cấp connection từ pool | 25 yêu cầu đang chờ |
| **Per-route limit** | Hạn mức connections cho một route trong pool | Tối đa 10 kết nối tới route Orders |
| **Global pool limit** | Hạn mức tổng connections do manager quản lý | Tổng 40 connections |
| **Concurrency bulkhead** | Hạn mức số tác vụ HTTP đang chạy, ở tầng ứng dụng | Tối đa 12 lời gọi Payments đồng thời |
| **Queue bound** | Giới hạn số tác vụ chờ slot | Tối đa 24 request pending |

Một **logical upstream** không nhất thiết tương ứng một host. Payments có thể dùng hai host/region và một proxy. Ngược lại, hai dịch vụ nghiệp vụ có thể **cùng host** sau API gateway, ví dụ `/orders` và `/payments`. Chỉ dựa vào hostname/per-route cap không thể tách ngân sách cho hai chức năng cùng origin.

### 3.1. HTTP/1.1 và HTTP/2 khác nhau

Với **HTTP/1.1**, một connection tại một thời điểm thường xử lý một request/response tuần tự trong cấu hình client phổ biến; một response body chưa được tiêu thụ có thể giữ connection không sẵn sàng cho request tiếp theo.

Với **HTTP/2**, nhiều **streams** có thể cùng đi trên một connection nếu client/server thương lượng HTTP/2. Do đó **20 TCP connections không tương đương 20 in-flight requests**: một HTTP/2 connection có thể phục vụ nhiều yêu cầu, phụ thuộc giới hạn concurrent streams, flow control và implementation.

Các hệ quả:

- Connection cap **không tự là concurrency cap** cho mọi giao thức.
- Một stream response lớn hoặc consumer rất chậm vẫn có thể gây áp lực flow control/memory.
- Nếu dùng HTTP/2, cần theo dõi **active streams/requests**, thời gian giữ stream, concurrency và memory bên cạnh số sockets.
- Không cấu hình pool rồi suy rằng request count không thể vượt `maxConnections`.
- Connection reuse/coalescing có thể khác giữa HTTP clients và cấu hình TLS/authority; kiểm tra isolation trên transport thực.

**Bulkhead semaphore ở tầng ứng dụng** vẫn là công cụ hữu ích khi cần hạn mức in-flight requests theo logical dependency, bất kể HTTP/1.1 hay HTTP/2.

## 4. Ba mức cô lập thường gặp

### 4.1. Mức 1: một pool chung, giới hạn theo route

Ví dụ Apache HttpClient 5:

~~~java
var manager = PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(40)
        .setMaxConnPerRoute(10)
        .build();
~~~

Hạn mức per-route `10` ngăn **một route** dùng quá 10 connections trong cấu hình này. Nó vẫn chia sẻ **max total 40** cho mọi route, và nhiều routes của cùng một upstream có thể dùng nhiều phần ngân sách. Khi workload tăng, route này vẫn cạnh tranh với route khác về giới hạn tổng, tài nguyên transport và threads.

**Phù hợp khi:** nhiều upstream có mức tin cậy/tải tương đương, giới hạn tổng không thường xuyên chạm trần và việc cô lập tuyệt đối không phải yêu cầu.

### 4.2. Mức 2: mỗi logical upstream có một pool riêng

Ví dụ:

- Orders: manager A, max total 12.
- Payments: manager B, max total 20.
- Documents: manager C, max total 4.

Khi Payments đầy 20 connections và pending requests của Payments tăng, Orders vẫn có ngân sách connection **riêng** nếu không cạn tài nguyên chung khác.

**Phù hợp khi:** downstream có độ ổn định khác nhau; chức năng critical phải được bảo vệ; endpoint có long polling, streaming, upload/download lớn; hoặc cùng hostname nhưng cần cô lập theo nhóm nghiệp vụ.

### 4.3. Mức 3: pool riêng + concurrency bulkhead + bounded queue

Pool riêng chưa đủ nếu:

- Một request chiếm thread chờ quá lâu.
- HTTP/2 cho nhiều streams trên một connection.
- Tạo quá nhiều async tasks đang chờ acquire.
- Retry tạo thêm request không giới hạn.
- Mỗi service có nhiều routes trong cùng provider.

Hãy thêm hạn mức **số lời gọi concurrent**, hàng đợi có giới hạn, deadline và hành vi từ chối sớm.

| Cấp cô lập | Bảo vệ điều gì? | Không tự bảo vệ |
| --- | --- | --- |
| Per-route connection limit | Số connections của một route | Tổng pool, cùng-host khác path, request/stream concurrency |
| Dedicated connection pool | Connection budget và acquisition queue của một nhóm client | CPU, event loops, threads chung, tất cả socket OS |
| Semaphore bulkhead | Concurrent logical calls vào dependency | Số physical sockets nếu một call tạo nhiều exchanges |
| Bounded queue + acquire timeout | Tránh pending tích tụ vô hạn | Không thay thế deadline tổng hoặc rate limiting |
| Rate limiter | QPS/throttle trên dependency | Concurrent calls giữ connection lâu |
| Circuit breaker | Giảm request khi upstream liên tục lỗi | Không thay thế timeout và cleanup response |
| Deadline + retry budget | Tránh request treo/nhân tải quá lâu | Không tự sửa upstream chậm |

## 5. Chọn ranh giới pool: host, route hay nghiệp vụ?

**Không có quy tắc “một host = một pool” áp dụng cho mọi ứng dụng.** Quyết định nên dựa trên **nhóm lỗi có thể ảnh hưởng lẫn nhau**.

### 5.1. Tách theo hệ thống đối tác

Khi `orders.partner-a.example` và `payments.partner-b.example` là hai nhà cung cấp có SLA/rate limit khác nhau, tách pool riêng giúp giới hạn lỗi của đối tác A trong ngân sách của A.

### 5.2. Tách theo độ quan trọng dù cùng một gateway

Giả sử cả hai chức năng gọi `https://api.example` nhưng path khác nhau:

~~~text
https://api.example/v1/orders/*
https://api.example/v1/reports/export/*
~~~

Một per-route cap có thể xem **cả hai** là cùng route. Export file lâu có thể chiếm phần lớn connections/streams, khiến Orders bị trễ. Nên tạo **client/pool riêng theo logical service** hoặc ít nhất concurrency bulkhead riêng để bảo vệ Orders.

### 5.3. Tách theo loại lưu lượng

- Truy vấn ngắn (small JSON): latency-sensitive, timeout ngắn, pool đủ nhỏ nhưng dự phòng.
- Streaming/SSE/long polling: giữ stream lâu, cần slot/concurrency riêng và cancellation.
- Upload/download file: body lớn, bandwidth và connection hold time khác.
- Batch/background: có thể bị ưu tiên thấp, queue và concurrency riêng.
- Thanh toán/ghi dữ liệu: retry/idempotency nghiêm ngặt, giám sát side effect.

Tách theo **risk profile** có thể quan trọng hơn chỉ tách hostname. Song nếu chia quá nhiều pool, tổng idle sockets/threads/memory sẽ tăng, làm hệ thống khó vận hành. Chọn số pool tối thiểu nhưng bảo vệ được các luồng critical.

### 5.4. Proxy, DNS và nhiều routes

Một upstream qua proxy có thể tạo route khác với gọi trực tiếp. DNS failover, nhiều địa chỉ IP, cross-origin redirect hoặc service discovery cũng làm ranh giới pool thay đổi theo backend. **Không gắn tính độc lập nghiệp vụ vào một key route mà bạn chưa đo trên transport thực**. Dùng service name/configuration cố định làm ranh giới ownership, rồi xác minh request thật đi đến đâu.

## 6. Dự toán ngân sách connections, pending và concurrency

Trước khi cấu hình, ước lượng tải và tài nguyên:

- `λ`: số request đến upstream mỗi giây.
- `W`: thời gian trung bình một request giữ tài nguyên, tính bằng giây.
- `L`: số request đồng thời trung bình.

Trong hệ thống ổn định, luật Little cho xấp xỉ:

\[
L \approx \lambda W
\]

Ví dụ một upstream có **40 requests/giây**, mỗi request giữ connection khoảng **0,2 giây** (HTTP/1.1), thì trung bình có khoảng **8** requests đang dùng connection. Nhưng **8 không phải pool size đủ cho đỉnh tải**: cần xem p95/p99 latency, burst, retries và margin, đồng thời giới hạn downstream capacity.

### 6.1. Một ngân sách minh họa

| Upstream | Đặc tính | Max connections dự kiến | Max in-flight logic | Pending cap |
| --- | --- | ---: | ---: | ---: |
| Orders | JSON ngắn, critical | 12 | 12 | 24 |
| Payments | Ghi dữ liệu, latency dao động | 20 | 16 | 16 |
| Documents | File lớn, giữ connection lâu | 4 | 4 | 4 |
| **Tổng** | Ngân sách local minh họa | **36** | **32** | **44** |

Các giá trị là **ví dụ thiết kế**, không phải thông số tối ưu cho mọi ứng dụng. Hãy đo thực tế, kiểm tra HTTP/2, request fan-out, số replica và giới hạn file descriptors. Một service chạy 20 pods với 36 connections/pod có thể mở tới **720 connections** tới downstream, ngay cả khi trong một pod các pool đã cô lập tốt.

### 6.2. Tính từ đầu xuống

Giả sử ngân sách tối đa dành cho các connection tới đối tác trong **mỗi instance** là 60, nên có phần dự phòng:

\[
\sum_i C_i \le C_{\mathrm{budget}} - C_{\mathrm{reserve}}
\]

Trong đó `Ci` là giới hạn pool của upstream `i`, `reserve` là dung lượng cho những kết nối khác, health checks, thay đổi tải và chi phí hệ điều hành. **Không dùng hết mọi file descriptor cho HTTP client pools**: JVM còn mở database sockets, inbound server sockets, logs và nhiều tài nguyên khác.

Cũng cần hỏi upstream cho phép bao nhiêu **connections/QPS trên toàn bộ replicas**, bởi “mỗi pod cấu hình 20” không phải “cả hệ thống tối đa 20”.

### 6.3. Đừng chỉ dùng p99 để chia pool trực tiếp

`λ × W` hữu ích cho **trung bình** và sanity check, nhưng latency p99 không thể thay thế phép đo concurrency/queue thực tế hoặc mô phỏng traffic burst. Dùng load test, quan sát leased/pending và phân tích lỗi khi một dependency chậm gấp 10 lần. Thay đổi limit từng bước, không lấy các con số mẫu làm “best practice cố định”.

### 6.4. Fail fast thay vì pending vô hạn

Khi Payments đầy connection slots:

1. Cho request chờ một khoảng ngắn trong bounded queue.
2. Nếu hết queue hoặc acquire timeout, trả lỗi “dependency saturated” có cấu trúc ở **tầng tích hợp**.
3. Tránh giữ thread/bộ nhớ chờ vô hạn.
4. Với thao tác idempotent, caller có thể retry trong ngân sách nếu hệ thống cho phép.
5. Với thanh toán, không tự phát lại request nếu không biết trạng thái xử lý trước đó.

**Acquire timeout** là thời gian chờ lấy slot từ pool, khác **TCP connect timeout**, **response/read timeout** và **deadline tổng**.

## 7. Apache HttpClient 5: hai pool thật sự độc lập

Apache HttpClient 5 classic cung cấp `PoolingHttpClientConnectionManager`, có giới hạn tổng và per-route. Để cô lập hai upstream, có thể tạo **hai connection managers riêng**, gắn mỗi manager vào **một `CloseableHttpClient` dùng chung** cho từng đối tác.

### 7.1. Ví dụ factory tạo một client độc lập

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

public final class PartnerClients {
    private PartnerClients() {}

    public static CloseableHttpClient create(int maxConnections) {
        if (maxConnections < 1) {
            throw new IllegalArgumentException("maxConnections < 1");
        }

        var manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(maxConnections)
                        .setMaxConnPerRoute(maxConnections)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }
}
~~~

Sử dụng:

~~~java
CloseableHttpClient ordersClient = PartnerClients.create(12);
CloseableHttpClient paymentsClient = PartnerClients.create(20);

// Sử dụng chung mỗi client trong suốt lifecycle ứng dụng.
// Không tạo mới bên trong mỗi hàm service gọi API.
// Khi ứng dụng dừng: đóng hai client để giải phóng managers/sockets.
~~~

**Các điểm then chốt:**

- Hai lệnh `create(...)` tạo **hai manager object riêng**, không phải hai biến tham chiếu cùng manager.
- `setMaxConnTotal` giới hạn tổng connections của từng manager.
- `setMaxConnPerRoute` giới hạn một route trong manager đó; vì ví dụ mỗi client nhắm một hệ thống, hai giới hạn bằng nhau cho dễ hiểu.
- `setConnectionRequestTimeout` giới hạn **thời gian chờ lease connection**, không phải TCP connect timeout.
- `setResponseTimeout` cấu hình response waiting theo semantics HttpClient 5/transport; **không phải tổng deadline của mọi retry/redirect/streaming**.
- `disableAutomaticRetries` giúp chính sách retry do tầng ứng dụng sở hữu, rất quan trọng với POST/payment.
- `disableRedirectHandling` ngăn client tự theo `Location` sang upstream khác mà chưa kiểm tra security boundary.

**TCP connect timeout** cần cấu hình tại lớp connection manager/connection configuration thích hợp của phiên bản HttpClient 5 bạn dùng; không đánh đồng nó với pool acquire timeout. Tùy nhánh 5.x, cách đặt timeout đó có thể khác, vì vậy phải kiểm tra Javadoc đúng bản và kiểm thử.

### 7.2. Không tách pool theo cách “hai HttpClient nhưng cùng manager”

Ví dụ **không bảo đảm cô lập**:

~~~java
var sharedManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(30)
                .setMaxConnPerRoute(20)
                .build();

CloseableHttpClient orders = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .build();

CloseableHttpClient payments = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .build();
~~~

Hai object client trên **dùng chung một connection manager và cùng tổng budget 30**. Việc một client được đóng còn có thể ảnh hưởng manager còn lại nếu lifecycle không cấu hình chia sẻ đúng, làm xuất hiện lỗi khó tái hiện. Với mục tiêu cô lập rõ ràng, tạo manager riêng và quy định owner đóng từng manager.

### 7.3. Per-route cap không bằng reservation

Một pool chung có `maxTotal=30` và `defaultMaxPerRoute=20` **không dự trữ 10 connections cho Orders**. Khi Payments có nhiều routes hoặc có route khác đang chiếm slot, Orders vẫn phải cạnh tranh với tổng pool. Để đảm bảo một hệ thống có ngân sách độc lập, dùng riêng manager; nếu chỉ muốn giới hạn mỗi route trong một pool chung, per-route caps là đủ trong một số tình huống.

### 7.4. Ghi nhận số connections

Trên Apache manager, có thể theo dõi thông tin tổng:

~~~java
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
~~~

Đoạn code giả định bạn đang giữ reference đến **đúng manager của upstream tương ứng**. Khi đã có mỗi manager một service, có thể gắn nhãn metric `downstream=orders` hoặc `downstream=payments` mà không phải suy route/URI từ số liệu tổng.

Các metric cần phân biệt:

- **Leased tăng**: nhiều connections đang bận, có thể do request count/latency tăng.
- **Pending tăng**: nhiều request chờ lấy connection, có nguy cơ pool saturation.
- **Available tăng**: nhiều connections idle; có thể bình thường, nhưng quá nhiều pool idle gây chi phí sockets/FD.
- **Max luôn chạm**: không kết luận ngay nên tăng pool; xem upstream latency, retry storm, body không được tiêu thụ, thread scheduling và queue.

## 8. Spring RestClient: gắn từng service vào đúng pool

`RestClient` là fluent synchronous HTTP API. Nếu muốn cô lập, tạo **request factory riêng** dùng **Apache HttpClient riêng** cho từng upstream. Chỉ tạo hai `RestClient` object mà để cùng một transport/pool bên dưới thì **không bảo đảm cô lập**.

Ví dụ Spring configuration:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClientsConfig {

    @Bean(name = "ordersApache", destroyMethod = "close")
    CloseableHttpClient ordersApache() {
        return PartnerClients.create(12);
    }

    @Bean(name = "paymentsApache", destroyMethod = "close")
    CloseableHttpClient paymentsApache() {
        return PartnerClients.create(20);
    }

    @Bean("ordersRestClient")
    RestClient ordersRestClient(
            @Qualifier("ordersApache") CloseableHttpClient apache) {
        return RestClient.builder()
                .baseUrl("https://orders.partner.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(apache))
                .build();
    }

    @Bean("paymentsRestClient")
    RestClient paymentsRestClient(
            @Qualifier("paymentsApache") CloseableHttpClient apache) {
        return RestClient.builder()
                .baseUrl("https://payments.partner.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(apache))
                .build();
    }
}
~~~

**Một client Java không phải một socket**. Client và manager được chia sẻ cho nhiều request; pool sở hữu nhiều connections trong giới hạn. Khi Spring ApplicationContext shutdown, hai bean `CloseableHttpClient` được đóng, giải phóng tài nguyên tương ứng.

**Lưu ý lifecycle:** `HttpComponentsClientHttpRequestFactory` cũng có cơ chế destroy/lifecycle và có thể tương tác với connection manager. Khi dùng explicit `CloseableHttpClient` beans, phải định nghĩa **một ownership policy rõ ràng** để manager không bị đóng sớm khi còn client khác dùng chung. Dùng manager riêng tránh phần lớn xung đột, nhưng vẫn cần integration test shutdown/restart context.

### 8.1. Không đặt retry ở nhiều tầng vô tình

Nếu `RestClient` gọi qua Apache và service layer dùng Resilience4j/Spring Retry, hãy kiểm tra Apache `disableAutomaticRetries()` hoặc cấu hình retry tường minh. Nếu không, một lời gọi nghiệp vụ có thể tạo nhiều physical HTTP attempts bên trong transport rồi bị service retry thêm lần nữa.

Đối với Payments, **không tự retry POST** chỉ vì response timeout. Server có thể đã xử lý, nên cần idempotency key theo contract và cách truy vấn trạng thái.

### 8.2. Response handler/response body và pool reuse

Apache HttpClient classic có `HttpClientResponseHandler` để xử lý response trong vòng đời an toàn. Nếu dùng RestClient, Spring xử lý response bằng message converters/status handlers của nó; không nhúng Apache response handler trực tiếp vào fluent API.

Khi gọi tầng Apache cấp thấp, đừng giữ response stream không đóng; khi dùng Spring `exchange(...)` với raw response, đọc/đóng stream trong phạm vi callback thích hợp. **Một response body lớn được đọc quá lâu cũng là một slot pool bị giữ lâu.**

## 9. Reactor Netty: một ConnectionProvider riêng cho mỗi WebClient

Trong Spring WebClient reactive, pool thực tế thường do **Reactor Netty `ConnectionProvider`** quản lý. `WebClient.builder().build()` mới không mặc nhiên đồng nghĩa có **pool độc lập**; hai WebClient có thể dùng chung connector/provider/global resources.

Để tách connection budget cho Orders và Payments, tạo **hai ConnectionProvider riêng** và truyền cho **hai Reactor Netty HttpClient**:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider ordersProvider = ConnectionProvider.builder("orders")
        .maxConnections(12)
        .pendingAcquireMaxCount(24)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

ConnectionProvider paymentsProvider = ConnectionProvider.builder("payments")
        .maxConnections(20)
        .pendingAcquireMaxCount(16)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient ordersHttp = HttpClient.create(ordersProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(3));

HttpClient paymentsHttp = HttpClient.create(paymentsProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(5));
~~~

**Diễn giải cấu hình:**

- `ConnectionProvider.builder("orders")` và `builder("payments")` tạo hai provider độc lập nếu mỗi lần gọi thực sự tạo một instance mới.
- `maxConnections(12)` là giới hạn connection trong **mỗi pool dành cho một remote address/route theo mô hình provider**, không nhất thiết là **một giới hạn tổng 12 cho tất cả hosts** mà HttpClient này có thể gọi.
- `pendingAcquireMaxCount(24)` giới hạn số request đợi acquire của pool tương ứng; cần phân tích fan-out/nhiều addresses và concurrency ở tầng ứng dụng.
- `pendingAcquireTimeout(...)` ngăn request chờ lease quá lâu; không thay thế connect/read timeout.
- `maxIdleTime(...)` kiểm soát idle connections; cùng với eviction và server keep-alive, nó ảnh hưởng tái sử dụng.
- `responseTimeout(...)` giới hạn chờ response I/O theo Reactor Netty; không phải deadline của chuỗi retry qua nhiều subscriptions.
- `CONNECT_TIMEOUT_MILLIS` áp dụng khi mở TCP mới; TLS handshake có timeout/configuration riêng khi yêu cầu.

**Cực kỳ quan trọng:** provider pool thường được chia theo **remote host/address**, nên nếu một provider được dùng để gọi nhiều hosts thì mỗi address có thể có pool và max riêng. Nếu muốn giới hạn **tổng toàn bộ lời gọi** của một logical dependency có nhiều hosts, thêm semaphore/bulkhead logic bên trên.

### 9.1. Gắn provider vào WebClient

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

WebClient ordersWebClient = WebClient.builder()
        .baseUrl("https://orders.partner.example")
        .clientConnector(new ReactorClientHttpConnector(ordersHttp))
        .build();

WebClient paymentsWebClient = WebClient.builder()
        .baseUrl("https://payments.partner.example")
        .clientConnector(new ReactorClientHttpConnector(paymentsHttp))
        .build();
~~~

Sau khi dùng lâu dài, dispose providers khi ứng dụng shutdown. Nếu dùng Spring beans:

~~~java
@Bean(name = "ordersProvider", destroyMethod = "dispose")
ConnectionProvider ordersProvider() {
    return ConnectionProvider.builder("orders")
            .maxConnections(12)
            .pendingAcquireMaxCount(24)
            .pendingAcquireTimeout(Duration.ofMillis(500))
            .build();
}
~~~

Đoạn này là **mảnh cấu hình đưa vào class `@Configuration`** cùng import `@Bean` phù hợp, không phải cả một Java class độc lập. Có thể tạo bean tương tự cho Payments và inject provider đúng tên vào `HttpClient.create(provider)` trước khi tạo WebClient.

**Quyền sở hữu tài nguyên:** khi provider được chia sẻ giữa các HttpClient, đừng dispose provider khi một request/WebClient còn đang dùng nó. Định nghĩa shutdown tại application lifecycle, không dispose sau mỗi lời gọi.

### 9.2. Tách pool chưa chắc tách event loop

Hai `ConnectionProvider` tách **connection pools/queues** nhưng Reactor Netty vẫn có thể dùng **event-loop resources chung**. Nếu một listener/event-loop bị block bởi CPU-heavy/`block()` hoặc một callback synchronous lâu, Orders vẫn bị ảnh hưởng dù socket budget riêng.

Không block event loop bằng parse file lớn, JDBC blocking, `Thread.sleep` hay gọi đồng bộ dài. Cần dùng đúng scheduler/IO model hoặc tách workloads ở cấp service khi độ tin cậy yêu cầu. Pool isolation không thay thế **thread/CPU isolation**.

### 9.3. Quan sát saturation

Reactor Netty có metrics cho active/idle/pending connections theo connection provider khi bật metrics tương ứng. Tên meter/labels phụ thuộc Reactor Netty/Micrometer version, nên kiểm tra actual metrics của phiên bản đang chạy. Đặt tên provider phân biệt `orders`/`payments` để theo dõi upstream nào chạm trần; tránh label bằng URL/tenant ID tùy ý.

## 10. OkHttp: ConnectionPool khác Dispatcher

OkHttp có `ConnectionPool` và `Dispatcher`. Hai khái niệm này thường bị hiểu nhầm:

| Thành phần | Thực sự kiểm soát | Không đồng nghĩa |
| --- | --- | --- |
| `ConnectionPool(maxIdleConnections, keepAliveDuration, unit)` | Số **idle connections** được giữ để tái sử dụng và thời gian idle | **Không phải max active connections** |
| `Dispatcher.setMaxRequests(...)` | Hạn mức request **asynchronous** đang chạy qua dispatcher | Không phải connection pool size |
| `Dispatcher.setMaxRequestsPerHost(...)` | Giới hạn request async đồng thời theo host | Không tự áp đặt lên `Call.execute()` đồng bộ như async scheduling |
| `OkHttpClient.Builder.callTimeout(...)` | Deadline cho một OkHttp `Call` | Không phải deadline nghiệp vụ nếu retry nhiều Call |
| `OkHttpClient.Builder.connectionPool(...)` | Chọn pool object đang dùng | Không phải tạo bulkhead nghiệp vụ toàn diện |

### 10.1. Tạo các client độc lập

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher ordersDispatcher = new Dispatcher();
ordersDispatcher.setMaxRequests(12);
ordersDispatcher.setMaxRequestsPerHost(12);

Dispatcher paymentsDispatcher = new Dispatcher();
paymentsDispatcher.setMaxRequests(16);
paymentsDispatcher.setMaxRequestsPerHost(16);

OkHttpClient ordersClient = new OkHttpClient.Builder()
        .connectionPool(new ConnectionPool(
                6, 5, TimeUnit.MINUTES))
        .dispatcher(ordersDispatcher)
        .callTimeout(3, TimeUnit.SECONDS)
        .build();

OkHttpClient paymentsClient = new OkHttpClient.Builder()
        .connectionPool(new ConnectionPool(
                10, 5, TimeUnit.MINUTES))
        .dispatcher(paymentsDispatcher)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();
~~~

Đoạn này sử dụng các API Java phổ biến của **OkHttp 4.x**; khi dùng 5.x, xác minh dependency và API tương ứng.

**Hai cảnh báo quan trọng:**

1. `new ConnectionPool(6, ...)` có nghĩa giữ tối đa **6 idle connections**, **không** giới hạn 6 active requests hoặc sockets.
2. `Dispatcher` giới hạn concurrency của các **async enqueued calls**. `Call.execute()` đồng bộ không bị “xếp hàng bởi Dispatcher” như `enqueue()`; nếu cần bulkhead cho synchronous calls, dùng semaphore/concurrency limiter ở tầng ứng dụng.

Do đó đoạn này tạo resource ownership độc lập, **không tự là một mô hình max-sockets nghiêm ngặt** tương đương Apache connection pool. Nếu yêu cầu hard cap, kết hợp một bulkhead được kiểm thử, hoặc chọn HTTP engine có connection cap phù hợp.

### 10.2. Bẫy newBuilder()

~~~java
OkHttpClient base = new OkHttpClient.Builder()
        .connectionPool(new ConnectionPool())
        .build();

OkHttpClient copy = base.newBuilder().build();
~~~

`newBuilder()` thường **chia sẻ ConnectionPool và Dispatcher của client gốc**, để tái sử dụng kết nối/cấu hình. Vì vậy tạo `copy` theo cách này **không tách tài nguyên**. Để cô lập, cần đặt explicit `new ConnectionPool(...)`, `new Dispatcher()` vào builder mới hoặc tạo `new OkHttpClient.Builder()` độc lập như phần trước.

**Lifecycle:** đóng response body sau mỗi call (ví dụ `try (Response response = client.newCall(request).execute())`). Khi ngừng sử dụng một client được sở hữu riêng, mới xem xét shutdown dispatcher executor và evict idle connections theo lifecycle ứng dụng. Không gọi shutdown cho resources vẫn đang dùng bởi client khác.

### 10.3. HTTP/2 làm connection count càng không tương đương concurrency

OkHttp có thể dùng HTTP/2 khi điều kiện transport/server cho phép. Nhiều streams trên một connection có thể tạo số in-flight requests cao hơn số idle/active sockets, nên khi muốn bảo vệ upstream, cần giới hạn **logical calls/concurrency** ở tầng thích hợp, không chỉ điều chỉnh ConnectionPool.

## 11. JDK HttpClient: client riêng và semaphore theo downstream

JDK `java.net.http.HttpClient` có connection reuse nội bộ và có thể tạo một instance riêng cho từng upstream để giảm chia sẻ pool. Tuy nhiên API tiêu chuẩn của JDK HttpClient **không cung cấp trực tiếp** một knob đơn giản tương đương Apache `setMaxConnTotal/perRoute` cho số active sockets theo từng hệ thống.

Dùng **một HttpClient mỗi dependency** khi cần cô lập config/connection reuse, kết hợp **semaphore bulkhead** để giới hạn logical calls.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedJdkCaller {
    private final HttpClient client;
    private final Semaphore permits;

    public LimitedJdkCaller(int maxConcurrentCalls) {
        if (maxConcurrentCalls < 1) {
            throw new IllegalArgumentException("maxConcurrentCalls < 1");
        }
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        this.permits = new Semaphore(maxConcurrentCalls, true);
    }

    public String get(URI uri) throws Exception {
        if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Upstream bulkhead đầy");
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(4))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Upstream HTTP " + response.statusCode());
            }
            return response.body();
        } finally {
            permits.release();
        }
    }
}
~~~

Mẫu này là **JDK client đồng bộ**, dùng `BodyHandlers.ofString()` để body được đọc hoàn chỉnh trước khi thả permit. Không áp dụng ngây thơ cho streaming:

- Nếu dùng `BodyHandlers.ofInputStream()`, hãy giữ permit cho **đến khi caller đọc/đóng stream xong**.
- Nếu dùng `sendAsync()`, phải release permit bằng completion/cancellation lifecycle phù hợp, **không** release ngay khi `sendAsync()` trả về `CompletableFuture`.
- Với Java 21+, `HttpClient` có thêm khả năng đóng theo lifecycle; Java 17 có API/vòng đời khác. Kiểm tra phiên bản JDK thay vì tự gọi `close()` mà không biên dịch được.

**Bảo mật:** nếu caller có thể cung cấp `URI` tùy ý, phải validate scheme/host/port/allowlist trước khi gửi, và tránh redirect/SSRF. Semaphore không thay thế kiểm tra destination.

## 12. Bulkhead không chỉ là connection pool

Một request từ một upstream có thể tiêu thụ nhiều loại tài nguyên:

~~~mermaid
flowchart LR
    A["Logical request"] --> B["Permit / concurrency slot"]
    B --> C["Pending pool acquire"]
    C --> D["TCP/TLS connection hoặc HTTP/2 stream"]
    D --> E["Response body consumption"]
    E --> F["Release permit + connection/stream"]
~~~

Cần xác định **permit được giữ trong giai đoạn nào**. Với HTTP response body streaming, chỉ thả permit sau khi nhận **headers** sẽ khiến downstream còn chiếm connection/stream mà ứng dụng cho phép thêm hàng loạt calls mới. Hãy giữ permit tới khi stream hoàn tất/đóng/hủy.

### 12.1. Synchronous bulkhead

Với RestClient hoặc JDK HttpClient blocking, `Semaphore.tryAcquire(timeout)` có thể bao quanh toàn bộ lời gọi và xử lý body. Điều kiện cần:

- Lấy permit trước network call.
- Không chờ permit vô hạn.
- Thả permit trong `finally`.
- Không giữ permit trong backoff khi không có HTTP call nếu policy không yêu cầu (tránh chặn người khác không cần thiết).
- Giới hạn số lời gọi đồng thời **cho từng upstream**, không dùng một semaphore chung nếu muốn cô lập.

### 12.2. Reactive bulkhead

Với WebClient, không dùng `Semaphore.acquire()` blocking trên Reactor event loop. Có thể dùng operator/bulkhead hỗ trợ Reactor và **release on completion/error/cancel**, chẳng hạn `usingWhen` hoặc một integration Resilience4j có Reactor module phù hợp. Cần tránh lỗi release permit hai lần khi xảy ra cancellation race.

Nếu ứng dụng triển khai semaphore tự chế, test kỹ `onError`, `onComplete`, `cancel`, retry/resubscribe và việc trả permit khi downstream không subscribe. Có thể ưu tiên thư viện bulkhead đã được kiểm thử thay vì tự viết concurrent primitive phức tạp.

### 12.3. Không dùng bounded queue quá lớn để che quá tải

Một hàng chờ 10.000 requests có thể chỉ chuyển sự cố upstream thành heap pressure và timeout đồng loạt. Mục tiêu là **bounded waiting + fail fast + backpressure**, với thông điệp lỗi cho caller và retry policy phù hợp, chứ không phải cố xếp mọi request vào hàng đợi.

## 13. Timeout và retry phải phù hợp ranh giới pool

Tách pool giúp giảm blast radius, nhưng retry có thể gây **retry storm bên trong pool riêng**:

- Payments chậm, 20 connections đều bận.
- 200 requests chờ pool.
- Sau 5 giây timeout, caller retry lại.
- Pending tăng thêm, pool saturation kéo dài.
- Orders độc lập vẫn ổn nếu không chạm shared CPU/threads, nhưng Payments tự làm nặng sự cố của mình.

Một retry policy tin cậy cần:

1. **Phân loại lỗi**: HTTP 429/503 khác 400/401/415; timeout không bảo đảm server chưa xử lý.
2. **Idempotency**: GET thường có thể retry có giới hạn; POST ghi dữ liệu cần key/contract hoặc đối soát. Ví dụ, header `Idempotency-Key` chỉ có tác dụng chống trùng khi **server triển khai và cam kết** semantics tương ứng; phải giữ cùng key/payload qua các attempts của một thao tác.
3. **Body replayability**: streaming upload/input stream một lần có thể không phát lại.
4. **Attempt limit và deadline tổng**: mọi retries và backoff phải nằm trong budget.
5. **Backoff + jitter**: tránh đồng loạt retry sau một sự cố.
6. **Retry-After**: parse delta-seconds/HTTP-date khi server cung cấp, trong deadline.
7. **Connection acquire behavior**: không retry ngay vô hạn khi pool đã đầy; saturation thường cần backpressure hoặc circuit breaker.
8. **Layer ownership**: Apache automatic retry + Spring retry + gateway retry có thể nhân số attempts; không bật chồng tầng ngoài ý muốn.

**Đừng biến pool acquire timeout thành một lỗi “network transient chắc chắn retryable”.** Khi pool đầy vì request đang chậm, retry ngay thường chỉ làm hàng đợi lớn hơn.

### 13.1. Phân biệt bốn timeout

| Timeout | Ví dụ nguồn | Câu hỏi |
| --- | --- | --- |
| Pool acquire | Apache `connectionRequestTimeout`, Netty `pendingAcquireTimeout` | Chờ lấy slot bao lâu? |
| TCP connect | JDK `connectTimeout`, Netty `CONNECT_TIMEOUT_MILLIS` | Mở kết nối mới bao lâu? |
| Response/read | Apache `responseTimeout`, Netty `responseTimeout`, OkHttp `readTimeout` | Chờ phản hồi/bytes bao lâu? |
| Total deadline | JDK request timeout, OkHttp callTimeout, Reactor operators + business deadline | Một attempt/toàn nghiệp vụ được bao lâu? |

Các API timeout có semantics khác nhau và có thể áp dụng cho một attempt hoặc cả Call; đừng kết luận chúng tương đương chỉ vì cùng đơn vị giây. **Tổng deadline của nghiệp vụ nhiều attempts** thường cần được quản lý ở tầng orchestration.

## 14. Đọc/đóng response body: điều kiện để pool hoạt động đúng

Khi một response giữ connection, connection đó có thể không được pool cấp cho request khác. Vì vậy giải quyết starvation không chỉ là tăng pool; phải **tiêu thụ và giải phóng entity/body đúng cách**.

| Client API | Cách dùng an toàn | Bẫy thường gặp |
| --- | --- | --- |
| Apache HttpClient 5 classic | `client.execute(request, HttpClientResponseHandler<T>)` | Giữ raw response/stream không đóng |
| Spring RestClient | `retrieve().body(...)`, `toEntity(...)` hoặc đọc trong `exchange(...)` | Trả InputStream raw ra ngoài callback |
| Spring WebClient | `retrieve().bodyToMono/Flux`, `exchangeToMono/Flux` xử lý trong callback | Không consume/release body, raw `DataBuffer` không release |
| OkHttp | `try (Response response = call.execute()) { ... }` | Quên `Response.close()` |
| JDK HttpClient | `BodyHandlers.ofString/ofByteArray`; stream handler phải đóng | `ofInputStream()` rồi giữ stream vô hạn |

### 14.1. Apache response handler

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.io.entity.EntityUtils;

String result = ordersClient.execute(
        new HttpGet("https://orders.partner.example/v1/health"),
        response -> {
            if (response.getCode() != 200) {
                throw new IllegalStateException(
                        "Orders HTTP " + response.getCode());
            }
            return response.getEntity() == null
                    ? ""
                    : EntityUtils.toString(response.getEntity());
        });
~~~

Handler giúp xử lý response trong vòng đời quản lý tài nguyên của API execute. Không đọc body nhiều GB bằng `EntityUtils.toString(...)`; ví dụ phù hợp body nhỏ và cần có giới hạn kích thước ở production.

### 14.2. WebClient với response code nhưng không cần body

~~~java
Mono<Integer> code = ordersWebClient.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                response.releaseBody()
                        .thenReturn(response.statusCode().value()));
~~~

Đoạn này nằm trong ngữ cảnh có `ordersWebClient` và import `reactor.core.publisher.Mono`. `releaseBody()` thể hiện việc chủ động bỏ qua body. Với streaming Flux, giữ đúng lifecycle cho đến complete/error/cancel; không giữ raw `ClientResponse` để đọc sau callback.

### 14.3. Long-running streams phải có ngân sách riêng

SSE, gRPC-like streaming, NDJSON rất dài hoặc download lớn có thể giữ connection/stream **hàng phút hoặc hàng giờ**. Nếu chung pool với lookup quan trọng, lookup có thể bị nghẽn dù streaming không hỏng. Hãy tách nhóm lưu lượng hoặc đặt concurrency caps riêng và xử lý cancellation rõ ràng.

## 15. Test cô lập: upstream A treo, B vẫn trả lời

Một test đáng tin cậy phải chứng minh **sự khác biệt ở tài nguyên** chứ không chỉ đọc configuration. Ta tạo hai HTTP servers loopback:

- Server **A** nhận request rồi đợi một latch trước khi trả body.
- Server **B** trả response ngay.
- Client A có manager riêng max 1 connection, Client B có manager riêng max 1 connection.
- Khi A đang giữ kết nối, B vẫn trả về `"B-OK"`.

### 15.1. Ví dụ Java 17+ và Apache HttpClient 5

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class PoolIsolationProbe {

    private static void reply(
            com.sun.net.httpserver.HttpExchange exchange,
            String value) throws java.io.IOException {

        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(200, bytes.length);
        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch aArrived = new CountDownLatch(1);
        CountDownLatch releaseA = new CountDownLatch(1);

        HttpServer serverA = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        serverA.createContext("/slow", exchange -> {
            try {
                aArrived.countDown();

                if (!releaseA.await(5, TimeUnit.SECONDS)) {
                    reply(exchange, "A-TIMEOUT");
                    return;
                }
                reply(exchange, "A-OK");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            }
        });

        HttpServer serverB = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        serverB.createContext("/fast", exchange -> reply(exchange, "B-OK"));

        serverA.start();
        serverB.start();

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try (CloseableHttpClient clientA = PartnerClients.create(1);
             CloseableHttpClient clientB = PartnerClients.create(1)) {

            String urlA = "http://127.0.0.1:"
                    + serverA.getAddress().getPort() + "/slow";
            String urlB = "http://127.0.0.1:"
                    + serverB.getAddress().getPort() + "/fast";

            Future<String> slowA = executor.submit(() ->
                    clientA.execute(new HttpGet(urlA), response ->
                            EntityUtils.toString(response.getEntity())));

            if (!aArrived.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("A chưa nhận request");
            }

            // A vẫn đang chiếm slot của manager A.
            String fastB = clientB.execute(
                    new HttpGet(urlB),
                    response -> EntityUtils.toString(response.getEntity()));

            if (!"B-OK".equals(fastB)) {
                throw new AssertionError("B bị ảnh hưởng");
            }

            releaseA.countDown();
            String aResult = slowA.get(3, TimeUnit.SECONDS);

            if (!"A-OK".equals(aResult)) {
                throw new AssertionError("A sai kết quả");
            }

            System.out.println("PASS: A chậm không chặn B");
        } finally {
            releaseA.countDown();
            executor.shutdownNow();
            serverA.stop(0);
            serverB.stop(0);
        }
    }
}
~~~

**Giả định:** `PartnerClients.create(1)` là helper ở phần 7, tạo manager **mới cho mỗi lần gọi**; dependency Apache HttpClient 5 tương thích. Java module system có thể cần `requires jdk.httpserver;` nếu dự án chạy theo module path.

Bài thử thể hiện **B không phải chờ slot của manager A**. Nó không chứng minh B luôn đạt latency SLA trong mọi điều kiện vì JVM thread scheduling, OS và network vẫn là tài nguyên chung. Muốn benchmark, phải đo nhiều mẫu, có ngưỡng latency hợp lý và tải thực tế.

### 15.2. Negative test: dùng một manager tổng max=1

Để làm rõ **vì sao cần tách pool**, hãy dựng một biến thể:

1. Tạo **một** `PoolingHttpClientConnectionManager` với `maxTotal=1` và `maxPerRoute=1`.
2. Gắn **cùng manager** vào client A và client B (chỉ trong phạm vi test, quản lý lifetime đúng).
3. Cho A giữ connection trong khi chưa phản hồi.
4. Cho B thực hiện GET; request B phải chờ hoặc hết **connection request timeout**, dù B là route khác.
5. Release A, xác nhận B có thể tiếp tục nếu chưa timeout.

**Cẩn thận:** không để client A đóng shared manager trước khi B đang dùng. Đối với demo này, quản lý manager qua một owner duy nhất hoặc đặt `setConnectionManagerShared(true)` theo API phù hợp, rồi đóng manager sau test. Trong production, tránh ownership mơ hồ.

### 15.3. Test nhiều routes, cùng host và HTTP/2

Ngoài test A/B khác port, hãy tạo test **cùng host khác path**. Hai path có thể chia sẻ một route và per-route limit không phân biệt chúng. Tạo pool/bulkhead riêng theo logical dependency để chứng minh một long download không chặn GET ngắn.

Nếu test HTTP/2 multiplexing, hãy dùng test server thực sự hỗ trợ h2/TLS ALPN đúng cách và đo **concurrent streams**. Không suy ra HTTP/2 chỉ từ việc client cấu hình `HTTP_2` nhưng server vẫn trả HTTP/1.1.

## 16. Ma trận kiểm thử lỗi mạng và nguồn tài nguyên

| Kịch bản | Thiết lập | Quan sát/khẳng định |
| --- | --- | --- |
| A chậm, B bình thường | A giữ response; B GET nhanh | B dùng pool riêng, không pending vì A |
| Shared manager maxTotal=1 | A giữ connection | B phải chờ/timeout pool dù host khác |
| Per-route cap trên pool chung | A nhiều requests, B ít | A không vượt cap route, nhưng tổng vẫn chia sẻ |
| Cùng host khác path | A download lâu, B lookup | Per-route không tự cô lập theo path |
| HTTP/2 nhiều streams | h2 server thật | Connection count khác request concurrency |
| Pool pending đầy | Burst request > limits | Fail fast; pending không tăng vô hạn |
| Pool acquire timeout | Mọi slot đang dùng | Lỗi pool wait, khác connect timeout |
| Connect timeout | Target không accept TCP | Lỗi network, không coi là HTTP status |
| Response timeout | Server không trả headers/body | Exception theo transport; cleanup tài nguyên |
| 429/503 | Upstream quá tải | Retry có giới hạn, có backoff/Retry-After |
| POST response lost | Server ghi rồi cắt response | Không retry trùng nghiệp vụ |
| Streaming body không đóng | Consumer giữ stream | Leased/pending tăng; test sửa bằng close/cancel |
| Multiple app replicas | Tăng số pods | Kiểm tra tổng connection budget của upstream |
| DNS/proxy change | Route thay đổi | Không suy pool key bằng hostname một cách máy móc |
| Redirect cross-origin | `Location` tới host khác | Không rò token; budget route/pool đúng |
| Shutdown | AppContext đóng clients/providers | Không còn idle sockets/threads bị giữ |
| Load spike | Đầu vào vượt concurrency | Các critical upstream vẫn có headroom |

Không chỉ mock method `client.get(...)` rồi kết luận isolation thành công; việc quan sát **connection manager stats, server request count và latency dưới tải có kiểm soát** là phần quan trọng của kiểm thử.

## 17. Observability cho nhiều pool

Một pool tách riêng thường dễ vận hành hơn vì mỗi metric được gắn với dependency rõ ràng:

| Metric | Ý nghĩa | Hành động khi xấu |
| --- | --- | --- |
| `pool.leased` / `active` | Số connections đang dùng | Xem body hold time, response latency, retries |
| `pool.available` / `idle` | Số connections tái sử dụng được | Kiểm tra overprovision và idle retention |
| `pool.pending` | Số requests chờ acquire | Điều tra saturation/burst/downstream chậm |
| `pool.max` | Giới hạn connection hiện tại | Đối chiếu ngân sách socket và upstream cap |
| `pool.acquire.duration` | Thời gian đợi slot | Phân biệt với connect và response time |
| `http.client.inflight` | Logical calls đang chạy | Cần thêm vì HTTP/2 có nhiều streams/connection |
| `http.client.duration` | Latency theo dependency, method, route template | Xem p95/p99 và timeout distribution |
| `http.client.status` | 429/5xx, 4xx theo upstream | Kiểm tra quota/contract |
| `retry.attempts` | Attempts bổ sung trên một nghiệp vụ | Ngăn retry amplification |
| `bulkhead.rejected` | Requests bị từ chối vì hết slot/queue | Cho biết cần backpressure/capacity |
| `connection.open.failures` | DNS/TCP/TLS issues | Không đánh đồng với HTTP 500 |

Đề xuất labels ít cardinality: `downstream=orders`, `method=GET`, `route=/v1/orders/{id}`, `status_class=5xx`. Tránh nhãn bằng raw URI, user ID, email, token hoặc idempotency key; log/trace phải che `Authorization`/`Cookie` và body nhạy cảm.

### 17.1. Triệu chứng và cách phân biệt

**Orders pending cao, Payments bình thường:** có thể Orders pool quá nhỏ hoặc Orders upstream chậm. Kiểm tra leased/pending và response timings riêng của Orders.

**Orders và Payments pending cùng cao:** xem tài nguyên chia sẻ (CPU, event loop, threads, proxy, file descriptors, DNS), retry amplification hoặc bài toán tổng concurrency. Tách pools không chữa được mọi nút cổ chai.

**Leased cao nhưng QPS không tăng:** có thể response đọc lâu, streaming dài, leak body, connection stall hoặc upstream latency tăng. Đừng tăng maxConnections ngay trước khi tìm nguyên nhân.

**Available nhiều nhưng timeout vẫn cao:** có thể lỗi connect/TLS, route mismatch, pending trên một sub-pool khác, server xử lý chậm hoặc deadlock thread; không kết luận “pool đủ nên không thể có timeout”.

## 18. Triển khai và vận hành: checklist

Trước khi đưa cấu hình pool separation vào production:

- [ ] Xác định logical upstream và nhóm lưu lượng critical/long-running.
- [ ] Chọn ranh giới pool dựa trên dependency, không chỉ DNS hostname.
- [ ] Đo traffic, latency, bursts, body size và connection hold time.
- [ ] Dự toán tổng connections **per instance và across replicas**.
- [ ] Xác nhận per-route cap và tổng pool cap có semantics đúng phiên bản HTTP engine.
- [ ] Tạo **manager/provider riêng** cho từng nhóm cần isolation.
- [ ] Không chia sẻ ngầm pool qua `newBuilder()`/global provider hoặc cùng manager.
- [ ] Có bulkhead concurrency riêng theo upstream, nhất là khi HTTP/2/streaming.
- [ ] Có bounded pending queue, acquire timeout và hành vi fail fast.
- [ ] Có connect, response/read timeout và total business deadline.
- [ ] Retry có giới hạn, backoff/jitter, `Retry-After` và idempotency policy.
- [ ] Response body được tiêu thụ/đóng/cancel đúng vòng đời.
- [ ] Quản lý shutdown clients, providers, connection managers và executor có owner.
- [ ] Theo dõi active/leased/idle/pending/acquire duration theo dependency.
- [ ] Test một upstream chậm/cắt kết nối, upstream khác vẫn hoạt động.
- [ ] Load test concurrency và nhiều replicas để không vượt upstream capacity.
- [ ] Kiểm tra proxy, redirects, TLS và không rò credential qua destination khác.
- [ ] Không log token, PII, body tài chính hay raw URI chứa dữ liệu nhạy cảm.

## 19. Sai lầm thường gặp

**“Có `maxConnPerRoute` thì mọi upstream đã cô lập hoàn toàn.”** Sai. Tổng pool và các tài nguyên chung vẫn bị cạnh tranh; cùng-host khác path có thể chung route.

**“Tách hai RestClient object chắc chắn có hai connection pools.”** Sai. Cần kiểm tra request factory/HTTP engine và manager thực tế.

**“`ConnectionProvider.maxConnections(20)` nghĩa cả ứng dụng tối đa 20 sockets.”** Không mặc nhiên. Reactor Netty thường quản lý pool theo remote destination, một provider có thể có nhiều pools; các clients/providers khác vẫn mở connections.

**“OkHttp ConnectionPool(10, ...) giới hạn 10 active requests.”** Sai. Nó kiểm soát số idle connections giữ lại, không phải hard cap active calls.

**“OkHttp Dispatcher giới hạn cả các synchronous Call.execute giống enqueue.”** Sai. Cấu hình dispatcher giới hạn scheduling async requests; synchronous calls cần bulkhead riêng nếu muốn hard concurrency cap.

**“OkHttp newBuilder() tạo pool mới.”** Không mặc nhiên. Nó thường chia sẻ ConnectionPool/Dispatcher trừ khi thay tường minh.

**“JDK HttpClient có thể setMaxConnPerRoute như Apache.”** API chuẩn không cung cấp knob tương đương; có thể tách HttpClient theo upstream và dùng semaphore/concurrency limits.

**“HTTP/2 một connection = một request.”** Sai. Nhiều streams có thể chung connection, vì vậy cần giới hạn in-flight logic.

**“Tăng pool sửa được mọi timeout.”** Sai. Có thể chỉ che leak body, downstream chậm, retry storm hoặc shared CPU bottleneck.

**“Connection acquire timeout là TCP connect timeout.”** Sai. Một cái đợi slot pool, cái kia đợi mở kết nối mạng mới.

**“Pool riêng đảm bảo A không thể ảnh hưởng B.”** Không tuyệt đối. Event loops, threads, FD, proxy, DNS và CPU vẫn có thể chung.

**“Response headers đã đến thì trả connection về pool.”** Không mặc nhiên. Body streaming/chưa đóng có thể tiếp tục giữ connection hoặc stream.

**“Retry liên tục khi pool pending đầy là tốt.”** Thường làm hàng chờ lớn hơn; cần backpressure, circuit breaker, deadline và fail fast.

**“Mỗi lần gọi API nên tạo client/pool mới để cô lập.”** Không. Pool cần được **dùng chung trong scope của upstream** và đóng khi ứng dụng shutdown, không tạo/đóng trên mỗi request.

## 20. Bài tập tổng hợp

Bạn đang vận hành một ứng dụng Java gọi ba đối tác: Orders (latency-sensitive), Payments (ghi giao dịch), Documents (stream file). Thực hiện:

1. Đo QPS, p95/p99 latency, pool leased/pending và số requests chờ cho từng upstream.
2. Tạo kiến trúc **mỗi upstream một pool**, với connection caps/timeout cụ thể phù hợp budget đã đo.
3. Với Apache HC5, tạo ba `PoolingHttpClientConnectionManager` và `CloseableHttpClient` riêng. Đưa vào Spring `RestClient` bằng `HttpComponentsClientHttpRequestFactory`.
4. Với WebClient/Reactor Netty, tạo các `ConnectionProvider` riêng và kiểm chứng provider không còn dùng chung ngầm.
5. Thêm concurrency bulkhead cho Documents streaming và Payments; đảm bảo permit release khi complete/error/cancel.
6. Dùng test server A chậm ở phần 15; xác minh Orders B vẫn đáp ứng khi A có toàn bộ slots leased.
7. Tạo negative test một manager maxTotal=1; quan sát B pending/acquire timeout khi A còn giữ connection.
8. Bật HTTP/2 nếu test server hỗ trợ, kiểm tra concurrency request khác connection count.
9. Mô phỏng Payments 503/timeout sau POST, xác nhận không tự retry trùng transaction và không vượt queue budget.
10. Scale ứng dụng lên nhiều replicas; tính tổng số connections có thể tới mỗi upstream, tránh vượt quota/SLA đối tác.
11. Thu thập metrics theo tên dependency, không dùng raw URI/user ID làm label.
12. Thực hiện chaos test: A treo, A DNS fail, A reset TCP, A trả body lớn; xác nhận B không bị kéo theo ngoài các shared bottlenecks đã biết.

### Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `maxConnPerRoute` không bảo đảm cô lập hoàn toàn?  
**Đáp án:** Các route vẫn chia sẻ max total và nhiều tài nguyên khác; một upstream có nhiều routes hoặc cùng-host khác path có thể cạnh tranh ngân sách.

**Câu 2.** Muốn hai Spring RestClient dùng pool độc lập với Apache HttpClient 5, cần tách gì?  
**Đáp án:** Tạo hai connection manager và hai `CloseableHttpClient` riêng, rồi gắn vào hai request factories/RestClient đúng upstream.

**Câu 3.** Với Reactor Netty, tạo WebClient mới có bảo đảm pool mới không?  
**Đáp án:** Không. Cần kiểm tra connector và `ConnectionProvider`; dùng provider riêng nếu muốn pool isolation thực sự.

**Câu 4.** OkHttp `ConnectionPool(maxIdle=10, ...)` có giới hạn 10 concurrent calls không?  
**Đáp án:** Không. Nó chủ yếu giới hạn idle connections; concurrency phải quản lý bằng dispatcher/bulkhead phù hợp.

**Câu 5.** Vì sao HTTP/2 cần bulkhead ngoài connection count?  
**Đáp án:** Một connection có thể mang nhiều concurrent streams, nên request concurrency không bằng số connection.

**Câu 6.** Khi response body download chưa đóng, connection có thể bị ảnh hưởng thế nào?  
**Đáp án:** Nó có thể tiếp tục bị giữ/không sẵn sàng để tái sử dụng, làm leased/pending tăng và gây saturation.

**Câu 7.** Pool acquire timeout khác read timeout như thế nào?  
**Đáp án:** Acquire timeout giới hạn chờ connection slot; read/response timeout liên quan chờ phản hồi/bytes khi trao đổi HTTP.

**Câu 8.** Nếu Payments có pool riêng nhưng ứng dụng vẫn block toàn bộ Reactor event loop, Orders có được bảo đảm không ảnh hưởng không?  
**Đáp án:** Không. Pool isolation không tách CPU/event loop/thread resources; phải tránh blocking và bảo vệ các tài nguyên chia sẻ.

> **Ghi nhớ:** Tách pool theo **logical hệ thống đích** giúp đặt ngân sách connection/hàng chờ riêng để lỗi của một upstream không chiếm hết tài nguyên của upstream khác. Nhưng **per-route cap không phải reservation**, **connection cap không luôn bằng request concurrency**, và **pool riêng không cô lập mọi shared resource**. Hãy kết hợp dedicated pools, bounded queue, semaphore bulkhead, timeout/deadline, retry đúng ngữ nghĩa và test server A chậm/B nhanh để chứng minh khả năng chống ảnh hưởng dây chuyền.
