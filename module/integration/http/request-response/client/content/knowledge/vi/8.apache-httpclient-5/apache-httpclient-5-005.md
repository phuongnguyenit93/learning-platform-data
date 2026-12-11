# Connection request timeout, connect timeout và response timeout

Khi ứng dụng gọi một dịch vụ bên ngoài bằng Apache HttpClient 5, một request có thể phải chờ ở nhiều nơi: **chờ một connection rảnh trong pool**, **chờ mở connection mới tới máy chủ**, hoặc **chờ máy chủ gửi response**. Nếu gom tất cả thành một con số “timeout 3 giây”, ứng dụng sẽ khó biết tài nguyên nào đang bị giữ, upstream đang chậm ở giai đoạn nào và nên xử lý lỗi ra sao.

Bài học thuộc chương **Apache HttpClient 5** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Ta phân biệt ba timeout chính của Apache HttpClient 5 classic, cấu hình bằng `RequestConfig` và `ConnectionConfig`, kết hợp connection pool, áp dụng cấu hình riêng cho từng request, tích hợp với Spring Framework 6.1, và kiểm thử các tình huống mạng bất thường. Các quyết định này phải gắn với deadline nghiệp vụ, retry, xác thực, quan sát và vòng đời kết nối của ứng dụng.

## 1. Ba timeout bảo vệ ba giai đoạn khác nhau

Giả sử `OrderService` gọi `GET /v1/stock?sku=ABC-123` tới Inventory API. Một HTTP client có connection pool có thể phải thực hiện ba việc trước khi trả response:

1. **Connection request timeout:** chờ connection manager cấp một connection phù hợp từ pool.
2. **Connect timeout:** nếu không có connection tái sử dụng, mở một kết nối mới tới đích.
3. **Response timeout:** sau khi gửi request, chờ response từ server theo giới hạn cấu hình.

| Timeout | Apache HttpClient 5 API | Giai đoạn được giới hạn | Câu hỏi chẩn đoán |
|---|---|---|---|
| **Connection request timeout** | `RequestConfig.setConnectionRequestTimeout(Timeout)` | Chờ thuê/lease connection từ connection manager, thường là pool | Pool hết connection hay connection đang bị giữ quá lâu? |
| **Connect timeout** | `ConnectionConfig.setConnectTimeout(Timeout)` | Thiết lập kết nối mới tới endpoint | TCP/đường kết nối mới có lập được kịp không? |
| **Response timeout** | `RequestConfig.setResponseTimeout(Timeout)` | Chờ response cho một request theo semantics của transport | Server/gateway có phản hồi kịp không? |

Ba giới hạn không thay thế nhau. Nếu pool đã cạn, request có thể hết connection request timeout **trước khi bất kỳ kết nối mới nào được mở**. Nếu pool cấp connection mới được, kết nối có thể hết connect timeout. Nếu kết nối thành công nhưng server không phản hồi, response timeout mới liên quan trực tiếp.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant P as Connection pool
    participant N as Network / Server
    A->>P: Xin lease một connection
    alt Pool chưa có connection phù hợp
        P-->>A: Chờ connection request timeout
        P-->>A: Cấp connection rảnh
    else Cấp connection tái sử dụng được
        P-->>A: Cấp connection
    end
    opt Cần kết nối mới
        A->>N: Mở TCP/TLS connection
        Note over A,N: Connect timeout
    end
    A->>N: Gửi HTTP request
    N-->>A: Response headers / body
    Note over A,N: Response timeout và socket I/O policy
```

Sơ đồ mô tả luồng khái niệm của client classic. Thời điểm bắt đầu/kết thúc timer thực tế còn phụ thuộc transport, route, proxy và loại request. Không nên cộng cơ học ba timeout rồi xem kết quả là deadline chính xác của một nghiệp vụ.

## 2. Connection request timeout: chờ pool cấp connection

### 2.1. Pool giải quyết điều gì?

Một connection manager có pool giữ các kết nối đã thiết lập để request sau có thể tái sử dụng. Khi nhiều request cùng chạy, mỗi request cần một connection phù hợp với route (đích/đường kết nối). Nếu tất cả connection cho route đó đang được sử dụng, request mới phải **chờ một connection được trả về pool**.

Ví dụ pool có giới hạn 10 connection cho Inventory API:

```text
10 request đang giữ 10 connection
             │
             ▼
Request thứ 11 xin connection
             │
             ▼
Chờ connection được trả về pool
             │
       ┌─────┴─────┐
       ▼           ▼
Có connection    Hết connection request timeout
được trả về      → request thất bại trước khi connect/send
       │
       ▼
Request thứ 11 tiếp tục
```

Nếu một response body không được tiêu thụ/đóng đúng cách, connection có thể không được trả về pool kịp thời. Khi đó connection request timeout tăng dù server vẫn khỏe. Một nguyên nhân khác là giới hạn `maxConnPerRoute` quá thấp so với lưu lượng hợp lệ.

### 2.2. Cấu hình bằng RequestConfig

`RequestConfig` là nơi cấu hình thời gian chờ lấy connection từ connection manager:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .build();
```

Ở đây 300 ms là thời gian tối đa client chờ được cấp connection. Khi pool không đáp ứng trong thời gian này, lời gọi có thể thất bại bằng exception thuộc nhóm connection request timeout (ví dụ `ConnectionRequestTimeoutException` trong HC5). Đây là lỗi **tài nguyên pool/lease**, không phải server trả HTTP `503` và cũng không phải connect timeout.

Nếu không sử dụng pooling connection manager, ý nghĩa chờ lease pool có thể không áp dụng theo cách tương tự. Vì vậy hãy kiểm tra connection manager thực tế, giới hạn pool và đường gọi.

### 2.3. Tăng pool không phải lúc nào cũng là cách sửa

Khi connection request timeout xảy ra, cần xem:

- Số request đồng thời theo từng route.
- `maxConnPerRoute` và `maxConnTotal` có phù hợp lưu lượng không.
- Response body có được đọc hết/đóng không, khiến connection bị giữ quá lâu không.
- Upstream có chậm khiến mỗi connection bị chiếm dụng lâu không.
- Có retry dồn dập làm tăng số request chờ pool không.
- Có một số endpoint/file upload chiếm connection lâu và ảnh hưởng các call ngắn khác không.

Tăng pool quá lớn có thể đẩy nhiều request hơn tới downstream, làm upstream quá tải và kéo dài thời gian xử lý. Cần kết hợp giới hạn đồng thời, bulkhead, timeout và capacity của dịch vụ đích.

## 3. Connect timeout: giới hạn thời gian mở kết nối mới

Connect timeout áp dụng khi client cần thiết lập một kết nối mới. Với HTTPS, đường kết nối còn có thể gồm proxy tunneling và TLS handshake tùy kiến trúc; không nên suy luận mọi giai đoạn đều được một timer bao phủ giống nhau nếu chưa kiểm tra transport.

Trong Apache HttpClient 5 classic, timeout kết nối được đặt qua `ConnectionConfig`:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofMilliseconds(700))
        .build();
```

Sau đó gắn cấu hình mặc định vào connection manager:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

PoolingHttpClientConnectionManager connectionManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connectionConfig)
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();
```

`ConnectionConfig` được áp dụng ở tầng connection manager/connection. Nó còn có các tùy chọn khác như socket timeout và TTL tùy nhu cầu; connect timeout không phải là cấu hình request timeout.

### Connect timeout chỉ có ý nghĩa khi cần kết nối mới

Nếu pool đã có một connection hợp lệ và tái sử dụng được, request không phải mở TCP connection mới. Khi đó connect timeout không phải timer giới hạn thời gian server xử lý. Một call có thể chờ response lâu dù connect timeout đặt 300 ms.

### Connection refused khác connect timeout

| Hiện tượng | Bằng chứng | Phân loại khởi đầu |
|---|---|---|
| TCP bị từ chối ngay | Đích phản hồi từ chối kết nối mới | Connect/network error, thường xảy ra nhanh |
| Mở kết nối không hoàn tất trong hạn | Kết nối mới chờ quá thời gian cấu hình | Connect timeout |
| DNS không phân giải được | Không tìm được địa chỉ host | DNS/network error; không mặc định là connect timeout |
| TLS certificate không hợp lệ | Không thiết lập được kênh tin cậy | TLS/security configuration error |
| Connection đã tái sử dụng, server chậm | Kết nối đã có, response chưa đến | Response timeout hoặc socket I/O timeout tùy tình huống |

Không tắt kiểm tra chứng chỉ TLS để né connect failure. Sửa CA/trust store, hostname, mTLS, proxy và cấu hình route theo đúng nguyên nhân.

## 4. Response timeout: chờ phản hồi sau khi gửi request

`RequestConfig.setResponseTimeout(Timeout)` đặt giới hạn chờ response cho request. Ví dụ:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(2))
        .build();
```

Response timeout khác connect timeout ở chỗ connection có thể đã được cấp và request đã được gửi. Nếu Inventory API xử lý quá lâu, client không nên giữ tài nguyên vô hạn.

### Response timeout không phải deadline tổng nghiệp vụ

Một request có thể trải qua pool lease, mở connection, gửi body, chờ response và xử lý body. Một nghiệp vụ lại có thể gọi nhiều endpoint và retry. Response timeout của một request **không tự đặt deadline cho tất cả những bước khác**.

### Response timeout và socket timeout

Apache HttpClient 5 còn có `ConnectionConfig.setSocketTimeout(Timeout)` để cấu hình socket timeout mặc định cho I/O trên connection. Hai cấu hình có phạm vi khác nhau:

| Cấu hình | Ý nghĩa khởi đầu | Nơi đặt |
|---|---|---|
| `RequestConfig.setResponseTimeout(...)` | Giới hạn chờ response cho request | RequestConfig, có thể đặt mặc định hoặc riêng request |
| `ConnectionConfig.setSocketTimeout(...)` | Timeout I/O socket mặc định cho connection | ConnectionConfig trên connection manager |

Socket timeout thường là giới hạn chờ dữ liệu giữa các thao tác đọc, không phải một timer tổng cho toàn bộ body bất kể số byte. Response timeout cũng không nên được diễn giải thành SLA end-to-end cho mọi hoạt động parse, lưu DB hoặc xử lý stream sau khi response đã được bàn giao. Kiểm tra tài liệu minor version và transport cụ thể nếu cần bảo đảm chính xác về việc timeout áp dụng khi nhận headers hay khi đọc body.

Ví dụ cấu hình socket timeout mặc định:

```java
ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofMilliseconds(700))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .build();
```

Nếu request cần một response timeout riêng, đặt trong RequestConfig cho request đó. Tránh tạo nhiều timer không rõ thứ tự khiến code khó chẩn đoán.

## 5. Cấu hình Apache HttpClient 5 classic đầy đủ với connection pool

Ví dụ sau ghép các phần cấu hình:

- Pool có giới hạn tổng và theo route.
- Connection timeout cho kết nối mới.
- Socket timeout mặc định trên connection.
- Connection request timeout để chờ lease.
- Response timeout cho request.
- Client được tái sử dụng và connection manager có lifecycle rõ ràng.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

public final class ApacheClientFactory {
    public static CloseableHttpClient create() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .setSocketTimeout(Timeout.ofSeconds(4))
                .build();

        PoolingHttpClientConnectionManager connectionManager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connectionConfig)
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(2))
                .build();

        return HttpClients.custom()
                .setConnectionManager(connectionManager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build();
    }
}
```

Các giá trị 700 ms, 4 giây, 300 ms và 2 giây chỉ là **giá trị minh họa**, không phải khuyến nghị áp dụng cho mọi hệ thống. Hãy chọn dựa trên latency p95/p99, pool contention, thời gian xử lý của upstream và business deadline.

Client cần được giữ trong lifecycle ứng dụng. Ví dụ dùng trong một chương trình ngắn:

```java
try (CloseableHttpClient client = ApacheClientFactory.create()) {
    // Thực hiện các request cần thiết bằng cùng client.
}
// Client đóng khi chương trình kết thúc.
```

Trong ứng dụng Spring, hãy tạo client/connection manager như bean singleton và đóng khi application context dừng. Không gọi `ApacheClientFactory.create()` mỗi request; việc đó làm mất tái sử dụng connection, tăng chi phí TLS/TCP và tạo áp lực tài nguyên.

## 6. Đặt timeout riêng cho từng request

Một client thường gọi nhiều endpoint có SLA khác nhau. Có thể giữ cấu hình mặc định ở client, rồi ghi đè RequestConfig cho một request cụ thể.

```java
import java.net.URI;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.util.Timeout;

RequestConfig fastRequestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(150))
        .setResponseTimeout(Timeout.ofMilliseconds(500))
        .build();

HttpGet healthRequest = new HttpGet(
        URI.create("https://inventory.example.com/health"));
healthRequest.setConfig(fastRequestConfig);
```

Một endpoint health check có thể có response timeout 500 ms, trong khi báo cáo lớn được phép chờ lâu hơn. Tuy nhiên, timeout dài hơn không đồng nghĩa có thể chiếm connection pool vô hạn; cần tách workload hoặc giới hạn concurrency nếu endpoint dài làm ảnh hưởng request ngắn.

RequestConfig nên được tạo từ policy rõ ràng. Đừng rải các con số tùy ý vào mọi caller vì khó điều chỉnh và không có cách thống nhất để so sánh với deadline nghiệp vụ.

## 7. Gửi request và phân biệt status với timeout/transport error

Ví dụ sử dụng response handler của Apache HttpClient 5 classic để xử lý status và tiêu thụ body trong cùng callback:

```java
import java.io.IOException;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class InventoryApacheGateway {
    private final CloseableHttpClient client;

    public InventoryApacheGateway(CloseableHttpClient client) {
        this.client = client;
    }

    public String getStockJson(String uri) throws IOException {
        HttpGet request = new HttpGet(uri);

        return client.execute(request, response -> {
            int status = response.getCode();
            HttpEntity entity = response.getEntity();
            String body = entity == null
                    ? ""
                    : EntityUtils.toString(entity);

            if (status == 404) {
                throw new ProductNotFoundException();
            }
            if (status < 200 || status >= 300) {
                throw new DownstreamHttpException(status, body);
            }
            if (status == 204) {
                return "";
            }
            if (body.isEmpty()) {
                throw new IllegalStateException(
                        "Response body is missing");
            }
            return body;
        });
    }

    static final class ProductNotFoundException
            extends RuntimeException {}

    static final class DownstreamHttpException
            extends RuntimeException {
        final int status;
        DownstreamHttpException(int status, String body) {
            super("Downstream HTTP " + status + ": " + body);
            this.status = status;
        }
    }
}
```

Ví dụ tập trung vào việc **status HTTP chỉ được xử lý khi đã nhận response**. Trong production:

- Kiểm tra `Content-Type` trước khi parse JSON và validate schema.
- Giới hạn kích thước response body; không đọc một payload không giới hạn vào heap.
- Không đưa raw body lỗi chứa token hoặc thông tin cá nhân vào exception/log.
- Dùng error type riêng cho timeout lease, connect, response và lỗi giải mã; kiểm tra nguyên nhân gốc của IOException.
- Với `404`, chỉ ánh xạ thành “không tìm thấy sản phẩm” khi endpoint/contract xác định đúng ngữ nghĩa đó.

Response handler giúp client xử lý/tiêu thụ response và giải phóng tài nguyên theo cơ chế thực thi. Nếu dùng API trả về response/stream trực tiếp, phải đảm bảo body được tiêu thụ hoặc đóng để connection có thể được tái sử dụng.

### Phân biệt các lỗi thường gặp

| Tình huống | Nhóm lỗi | HTTP status? | Hành động chẩn đoán |
|---|---|---|---|
| Chờ connection pool quá lâu | Connection request timeout | Không | Xem pool stats, response body lifecycle, max per route |
| Mở connection mới quá lâu | Connect timeout | Không | Xem DNS, route, TCP, proxy/TLS |
| Đã gửi request nhưng response không tới | Response timeout | Không có response hoàn chỉnh cho caller | Xem upstream latency, gateway và request ID nếu có |
| Server trả `504 Gateway Timeout` | HTTP error | **Có: 504** | Giữ status và body/header lỗi |
| Server trả `503 Service Unavailable` | HTTP error | **Có: 503** | Xem `Retry-After` và chính sách retry |
| Response body bị ngắt | I/O/response read failure | Có thể headers đã được nhận, nhưng body không hoàn chỉnh | Không parse partial body thành thành công |
| JSON sai cú pháp | Decode error | Có thể status 2xx | Giữ status response và phân loại parser error |
| JSON hợp lệ nhưng sai schema | Contract/validation error | Có thể status 2xx | Báo lỗi dữ liệu tích hợp, không retry nguyên trạng |

Không gán HTTP `504` cho mọi timeout exception. `504` là status mà một gateway thực sự gửi; timeout local là client hết thời gian chờ và có thể không có response.

## 8. Kết hợp với Spring Framework 6.1 và Spring Boot 3.3

Spring `RestClient`/`WebClient` là API ở tầng ứng dụng; Apache HttpClient 5 có thể là transport được dùng bên dưới trong một số cấu hình. Khi dùng Spring Framework 6.1, `HttpComponentsClientHttpRequestFactory` cho phép kết nối Spring blocking client với Apache HttpClient 5 classic.

Ví dụ tạo client Apache rồi gắn vào RestClient:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryRestConfiguration {
    @Bean(destroyMethod = "close")
    CloseableHttpClient apacheHttpClient() {
        return ApacheClientFactory.create();
    }

    @Bean
    RestClient inventoryRestClient(CloseableHttpClient apacheHttpClient) {
        HttpComponentsClientHttpRequestFactory factory =
                new HttpComponentsClientHttpRequestFactory(apacheHttpClient);

        return RestClient.builder()
                .baseUrl("https://inventory.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

Bean `CloseableHttpClient` được quản lý vòng đời; khi ứng dụng dừng, Spring gọi phương thức close theo cấu hình bean. Nếu dùng factory có quản lý đóng client riêng, cần tránh đóng hai lần hoặc đóng client quá sớm trong khi request còn chạy.

**Lưu ý:** timeout thực tế trong Spring phụ thuộc request factory và transport. Khi gắn Apache HttpClient 5, các timeout trong `RequestConfig`/`ConnectionConfig` của Apache mới là cấu hình cần kiểm tra. Không mặc định một thuộc tính `setReadTimeout` trên factory tương đương chính xác với ba timeout này ở Apache.

Với `WebClient`, transport thường là connector reactive (chẳng hạn Reactor Netty); không thể cắm trực tiếp một Apache **classic blocking client** rồi mong có reactive non-blocking semantics. Apache HttpClient 5 có API async riêng, nhưng phải dùng async connection manager/client và cấu hình tương ứng. Chọn transport theo mô hình xử lý thay vì chỉ theo tên thư viện.

## 9. Connection pool: giới hạn tổng và theo route

Pool làm giảm chi phí tạo kết nối nhưng cũng tạo ra một tài nguyên hữu hạn. Apache HttpClient 5 classic có thể cấu hình:

- `maxConnTotal`: số connection tối đa toàn pool.
- `maxConnPerRoute`: số connection tối đa cho một route.
- `connectionRequestTimeout`: thời gian chờ cấp connection khi pool không còn connection phù hợp.
- `connectTimeout`: thời gian lập kết nối mới.
- `responseTimeout`: giới hạn chờ response của request.
- `socketTimeout`: timeout I/O socket mặc định theo connection config.

Ví dụ pool có tổng 100 connection và tối đa 20 cho mỗi route:

```text
Route Inventory API: 20 connections
Route Pricing API:   20 connections
Route Payment API:   20 connections
Route Other APIs:    dùng phần capacity còn lại, theo giới hạn route
Pool total:         tối đa 100 connections
```

Giới hạn theo route ngăn một upstream chiếm toàn bộ pool. Tuy nhiên, nếu ứng dụng có 500 request đồng thời tới một route mà chỉ cho phép 20 connection, các request còn lại sẽ chờ lease. Connection request timeout quá ngắn có thể tạo nhiều lỗi dù upstream xử lý ổn; timeout quá dài có thể khiến queue và memory tăng.

### Dấu hiệu pool đang là nút thắt

- Connection request timeout tăng nhưng connect timeout không tăng tương ứng.
- Pool leased connections thường xuyên sát max.
- Pending requests tăng, trong khi upstream latency có thể bình thường hoặc chỉ tăng nhẹ.
- Response body chưa được đóng/tiêu thụ, giữ connection lâu.
- Một route có lưu lượng lớn làm các call khác chờ.

Nên thu thập pool stats theo route, đồng thời quan sát request duration và concurrency. Không chỉ tăng max connection; hãy xác định downstream chịu được bao nhiêu request đồng thời và ứng dụng có đủ tài nguyên để xử lý chúng không.

## 10. Tổng deadline và retry không tự có từ ba timeout

Giả sử một nghiệp vụ có deadline 1.500 ms và một request phải trải qua:

```text
Chờ pool lease:          150 ms
Connect mới:             300 ms
Chờ response:            500 ms
Backoff retry:           100 ms
Request lần hai:         500 ms
Xử lý nội bộ:            150 ms
                        -------
Tổng minh họa:         1.700 ms  → vượt deadline 1.500 ms
```

Ba timeout riêng không bảo đảm tổng này nhỏ hơn deadline. Nếu ứng dụng có retry, cần:

1. Dùng đồng hồ đơn điệu (ví dụ `System.nanoTime()`) để đo thời gian còn lại.
2. Trước khi xin connection hoặc bắt đầu request tiếp theo, kiểm tra còn đủ thời gian.
3. Đặt timeout request/response không vượt ngân sách còn lại theo policy.
4. Tính cả thời gian backoff, serialization, đọc body và xử lý nghiệp vụ.
5. Không retry nếu request có tác dụng phụ và kết quả lần trước chưa xác định.

Một request có thể timeout ở response phase sau khi server đã xử lý xong. Với `POST /payments`, cần idempotency key hoặc API đối soát trạng thái. Với `GET /stock`, retry có giới hạn thường dễ an toàn hơn, nhưng vẫn phải xét deadline và quota.

### Retry không sửa lỗi cấu hình

| Nhóm lỗi | Retry có thể hữu ích? | Lưu ý |
|---|---|---|
| Pool lease timeout do tải đột biến | Có thể, nếu giảm concurrency và còn deadline | Retry ngay lập tức có thể làm queue dài hơn |
| Connect timeout tạm thời | Có thể, giới hạn số lần và backoff | Không retry lỗi cấu hình TLS/DNS bền vững vô hạn |
| Response timeout với GET | Có thể, nếu upstream tạm thời chậm và còn deadline | Quan sát upstream latency và số lần thử |
| Response timeout với POST | Chỉ khi idempotency/đối soát bảo đảm | Không biết chắc tác dụng phụ đã xảy ra chưa |
| HTTP `400`/`415` | Thường không | Sửa request/contract |
| HTTP `429`/`503` | Có thể theo `Retry-After` và contract | Giới hạn tải và deadline |
| JSON/schema decode error | Thường không | Retry nguyên dữ liệu thường không sửa lỗi ổn định |

## 11. Timeout value phải chọn từ mục tiêu vận hành

Không có một bộ số đúng cho mọi downstream. Hãy đo:

- Latency p50/p95/p99 của upstream theo operation.
- Tỷ lệ connect mới so với connection reuse.
- Pool leased/pending/max theo route.
- Thời gian upload/download và kích thước body.
- Số timeout từng giai đoạn, số lần retry và thời gian tổng nghiệp vụ.
- Giới hạn đồng thời và quota mà đối tác công bố.

Ví dụ API inventory cần phản hồi nhanh có thể đặt connection request timeout 100–200 ms, connect timeout 300–500 ms, response timeout 500–800 ms **nếu dữ liệu thực tế chứng minh hợp lý**. Endpoint báo cáo lớn có thể cần response timeout dài hơn, nhưng nên dùng route/pool hoặc concurrency budget riêng để không làm ảnh hưởng các call ngắn.

Cần chú ý các giá trị đặc biệt:

- `Timeout.ofMilliseconds(0)` hoặc duration zero có thể mang nghĩa vô hạn/không giới hạn tùy API Apache Core 5 và cấu hình tương ứng; không dùng 0 với ý định “fail ngay”.
- Timeout âm không phải giá trị cấu hình hợp lệ trong trường hợp thông thường.
- Khi cần fail fast, dùng một timeout dương nhỏ phù hợp hoặc không cho request vào queue theo policy; không suy ra semantics từ một con số 0.
- Giá trị mặc định có thể khác theo minor version, nên cấu hình tường minh cho tích hợp quan trọng.

## 12. Kiểm thử ba timeout riêng biệt

Không thể dùng một test “server ngủ 2 giây” để xác minh cả ba loại timeout. Cần tạo điều kiện riêng cho từng giai đoạn.

| Kịch bản | Cách dựng test | Kỳ vọng |
|---|---|---|
| **Connection request timeout** | Pool chỉ cho 1 connection; request thứ nhất giữ connection; request thứ hai xin lease | Request thứ hai hết lease timeout trước khi gửi |
| **Connect timeout** | Dùng network fault injection/proxy khiến kết nối mới không hoàn tất | Connect timeout phát sinh ở giai đoạn tạo connection |
| **Connection refused** | TCP port không có listener | Lỗi kết nối nhanh, không nhầm thành timeout |
| **Response timeout** | Server nhận connection/request nhưng cố ý không trả response trong hạn | Response timeout của request |
| **Reuse connection** | Gọi nhiều request cùng route qua pool; lần sau server phản hồi chậm | Không coi connect timeout là giới hạn response |
| **Socket read inactivity** | Server gửi response chậm theo từng đoạn hoặc ngừng gửi giữa chừng | Kiểm tra socket timeout và response timeout theo transport |
| **Body bị cắt** | Server gửi headers và một phần body rồi đóng socket | I/O error; không dùng partial payload |
| **HTTP 504** | Mock server trả status 504 trong thời gian hợp lệ | HTTP error có status, không phải local timeout |
| **Pool saturation nhiều route** | Dồn tải một route và theo dõi route khác | Giới hạn per-route/bulkhead hoạt động đúng |
| **POST timeout sau xử lý** | Server ghi giao dịch rồi trì hoãn response | Không tạo giao dịch trùng khi retry |

### 12.1. Test connection request timeout

Một test có thể dùng pool giới hạn một connection:

1. Request A lấy connection và giữ response body chưa được tiêu thụ/đóng trong khoảng thời gian xác định.
2. Request B tới cùng route và xin connection thứ hai.
3. Pool không cấp được connection vì max per route là 1.
4. Request B phải kết thúc theo `connectionRequestTimeout`.
5. Đóng/tiêu thụ response A; kiểm tra connection được trả lại pool và request tiếp theo có thể chạy.

Khi viết test, cần điều khiển thứ tự bằng latch/barrier thay vì dựa vào `Thread.sleep()` thiếu kiểm soát. Dùng response handler đọc hết body có thể tự trả connection quá nhanh; muốn giữ lease, test phải chủ động giữ response/stream và giải phóng trong finally.

### 12.2. Test connect timeout

Server handler ngủ sau khi đã nhận request **không kiểm tra connect timeout** vì TCP connection đã thiết lập thành công. Cần một proxy hoặc network fault injection tạo trạng thái kết nối mới bị treo trong quá trình thiết lập. Kiểm tra test thật sự tạo một connection mới, không tái sử dụng connection cũ từ pool.

### 12.3. Test response timeout

Mock server chấp nhận connection, đọc request rồi trì hoãn response headers lâu hơn response timeout. Khi đó client đã vượt qua bước lấy connection và thiết lập kết nối; test tập trung vào việc chờ response. Một test khác nên gửi headers sớm nhưng body chậm để quan sát hành vi đọc body/socket timeout của đúng transport.

## 13. Observability: ghi nhận đúng giai đoạn timeout

Một metric duy nhất `http_client_timeout_total` không đủ để xác định nguyên nhân. Nên phân loại ít nhất:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `downstream.service` | `inventory` | Dịch vụ đích |
| `operation` | `get-stock` | Endpoint theo template |
| `timeout.phase` | `pool_lease`, `connect`, `response`, `business_deadline` | Giai đoạn vượt hạn |
| `http.status_code` | `503` hoặc không có | Chỉ ghi khi thực sự nhận HTTP response |
| `pool.leased` | `20` | Số connection đang được sử dụng |
| `pool.pending` | `15` | Số request chờ connection |
| `pool.max_per_route` | `20` | Giới hạn theo route |
| `duration_ms` | `420` | Thời gian đo bằng đồng hồ đơn điệu |
| `retry.attempt` | `1`, `2` | Số lần đã thử |

Không tự gán `http.status_code=504` cho connection request timeout hoặc connect timeout. Khi không có response, ghi rõ **không có HTTP status** và dùng failure kind tương ứng.

Log/trace nên có request ID, route template, pool stats phù hợp và nguyên nhân exception chain. Không ghi access token, cookie, raw body nhạy cảm hoặc URL chứa định danh khách hàng. Tránh đưa route động thành metric label có cardinality cao.

## 14. Tích hợp Spring RestClient và giới hạn của facade

Trong Spring Framework 6.1, `HttpComponentsClientHttpRequestFactory` cho phép `RestClient` sử dụng Apache HttpClient 5 classic:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class DownstreamConfiguration {
    @Bean(destroyMethod = "close")
    CloseableHttpClient apacheClient() {
        return ApacheClientFactory.create();
    }

    @Bean
    RestClient inventoryClient(CloseableHttpClient apacheClient) {
        HttpComponentsClientHttpRequestFactory factory =
                new HttpComponentsClientHttpRequestFactory(apacheClient);

        return RestClient.builder()
                .baseUrl("https://inventory.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

Trong mô hình này, `RestClient` cung cấp API gọi đồng bộ, còn pool và timeout ở ví dụ do Apache HttpClient 5 quản lý. Không nên đặt một bộ timeout khác ở factory mà không hiểu precedence và cách nó được áp dụng. Kiểm tra cấu hình minor version của Spring và Apache thực tế trong dependency management.

Với `WebClient`, không dùng blocking Apache classic client như một connector reactive. Nếu cần Apache HttpClient 5 async, phải cấu hình async client/connection manager tương ứng hoặc dùng transport reactive khác. Timeout của Reactor Netty, Reactor pipeline và Apache async client có API/semantics riêng; không chuyển nguyên cấu hình classic sang đó.

## 15. Tình huống tổng hợp: ba timeout trong một luồng đặt hàng

Giả sử hệ thống đặt hàng có các phụ thuộc sau:

- Inventory API: `GET /stock`, cần phản hồi nhanh.
- Pricing API: `GET /prices/{sku}`, có thể chậm hơn.
- Payment API: `POST /payments`, có tác dụng phụ và hỗ trợ idempotency key.

Deadline của toàn bộ luồng là **1.500 ms**. Một chính sách minh họa:

```text
Inventory route:
  connection request timeout: 150 ms
  connect timeout:             300 ms
  response timeout:            450 ms

Pricing route:
  connection request timeout: 200 ms
  connect timeout:             400 ms
  response timeout:            600 ms

Payment route:
  connection request timeout: 150 ms
  connect timeout:             400 ms
  response timeout:            650 ms
  idempotency key:             bắt buộc theo contract
```

Các số trên không được cộng lại để kết luận mỗi request tối đa bằng tổng ba số. Chúng là giới hạn ở các pha khác nhau và một pha có thể không xảy ra (ví dụ connection reuse). Đồng thời nhiều lời gọi có thể được thực hiện song song hoặc tuần tự. Deadline 1.500 ms cần được điều phối ở lớp nghiệp vụ.

Nếu Inventory hết connection request timeout, kiểm tra pool/concurrency trước khi tăng connect timeout. Nếu connect timeout, kiểm tra route/network. Nếu response timeout, xem server latency và body transfer. Nếu Payment response timeout sau khi gửi request, giữ trạng thái giao dịch chưa xác định và đối soát bằng idempotency key. Mỗi trường hợp có cách khôi phục khác nhau.

## 16. Câu hỏi tự kiểm tra

1. `connectionRequestTimeout` khác `connectTimeout` ở giai đoạn nào?
2. Vì sao pool cạn có thể gây lỗi trước khi client mở kết nối TCP mới?
3. `responseTimeout` khác `socketTimeout` ra sao và vì sao không nên coi cả hai là deadline toàn bộ body/luồng nghiệp vụ?
4. Nếu server handler ngủ sau khi nhận request, test đó đang kiểm tra timeout nào?
5. Vì sao connection request timeout tăng nhưng connect timeout vẫn thấp có thể gợi ý pool saturation?
6. Một HTTP response `504` khác gì với exception do response timeout?
7. Vì sao cần giới hạn `maxConnPerRoute` cùng `maxConnTotal`?
8. Vì sao không nên tạo một Apache HttpClient mới cho từng request?
9. Khi response body chưa được consume/close, điều gì có thể xảy ra với pool?
10. Nếu `POST /payments` bị response timeout, có thể retry với idempotency key nào và phải dựa trên contract nào?
11. Vì sao ba timeout riêng không bảo đảm deadline nghiệp vụ?
12. Khi tích hợp Apache HttpClient 5 vào Spring RestClient, timeout thực tế do lớp nào quản lý?
13. Vì sao Apache classic client không thể được coi như một reactive WebClient connector?
14. Khi nào cần kiểm thử bằng proxy/network fault injection thay vì chỉ dùng mock server handler?
15. Những metric nào giúp phân biệt pool lease timeout, connect timeout và response timeout?

**Ghi nhớ:** **Connection request timeout** giới hạn thời gian chờ pool cấp connection; **connect timeout** giới hạn việc mở kết nối mới; **response timeout** giới hạn thời gian chờ response cho request theo semantics của transport. Chúng không thay thế deadline nghiệp vụ, giới hạn thời gian đọc stream, retry policy hoặc idempotency. Hãy cấu hình cả ba theo đúng tầng, tái sử dụng pool, đo số connection đang chờ/đang dùng, và kiểm thử riêng từng giai đoạn để biết ứng dụng đang chờ ở đâu.
