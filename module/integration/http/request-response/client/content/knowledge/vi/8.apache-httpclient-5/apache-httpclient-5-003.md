# PoolingHttpClientConnectionManager và giới hạn tổng, theo route

Trong một ứng dụng tích hợp dịch vụ, một HTTP request không nhất thiết cần mở TCP connection mới. **Apache HttpClient 5** cho phép tái sử dụng kết nối thông qua `PoolingHttpClientConnectionManager`; nhờ đó ứng dụng giảm chi phí kết nối, TLS handshake và có cơ chế giới hạn tài nguyên mạng. Hai thiết lập dễ bị nhầm nhất là **giới hạn tổng connection** và **giới hạn connection cho mỗi route**.

Ví dụ, nếu client gọi đồng thời API tồn kho và API thanh toán, chỉ đặt giới hạn tổng là `100` không có nghĩa mỗi dịch vụ được cấp 100 kết nối; cũng không có nghĩa các dịch vụ sẽ luôn chia đều 50/50. Pool đưa request vào hàng chờ khi hết connection phù hợp, và việc chờ phải có deadline rõ ràng. Nếu một response body không được tiêu thụ hoặc giải phóng, tài nguyên pool có thể bị giữ lâu hơn dự kiến.

Bài thuộc chương **Apache HttpClient 5** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, trong phạm vi xây dựng HTTP client tin cậy với URI, header, request/response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Nội dung tập trung vào **API Classic (blocking) của Apache HttpClient 5**. Các API async và HTTP/2 có cơ chế quản lý pool riêng, được đối chiếu ở phần sau.

## 1. Pool quản lý connection, không trực tiếp quản lý request nghiệp vụ

Một HTTP client có thể thực hiện hàng nghìn request nhưng chỉ giữ một số connection đang hoạt động và một số connection idle để tái sử dụng. `PoolingHttpClientConnectionManager` quản lý vòng đời các connection theo **route** và cho client mượn tài nguyên khi thực hiện request.

| Khái niệm | Ý nghĩa | Tác động khi tải cao |
| --- | --- | --- |
| **Connection** | Kênh vận chuyển HTTP; với Classic HTTP/1.1 thông thường gắn với một socket đang mở | Tốn socket, buffer, TLS state, file descriptor và tài nguyên phía server |
| **Route** | Tuyến đến đích, bao gồm target và có thể có proxy, tunnel/TLS layers | Các kết nối của route A không được coi mặc nhiên là kết nối route B |
| **Lease (thuê)** | Giai đoạn request được cấp connection để thực hiện trao đổi | Connection đang leased thường không thể cho request khác mượn ở cùng thời điểm trong mô hình Classic HTTP/1.1 |
| **Available/idle** | Connection còn hợp lệ đã được trả lại pool và có thể tái sử dụng | Giảm thời gian thiết lập connection mới |
| **Pending** | Yêu cầu đang chờ pool cấp connection vì giới hạn hoặc tài nguyên chưa sẵn sàng | Độ trễ tăng ngay cả khi request chưa đi tới server |
| **MaxTotal** | Trần tổng connection pool được phép quản lý trong chế độ giới hạn chặt | Nhiều route cùng cạnh tranh một ngân sách |
| **DefaultMaxPerRoute** | Trần mặc định áp dụng cho mỗi route | Một route không thể chiếm toàn bộ pool nếu chưa được cấp ngoại lệ |
| **MaxPerRoute(route)** | Trần riêng cho một route được chỉ định | Cho phép dịch vụ quan trọng có nhiều slot hơn những route còn lại |

Một **logical call** như “kiểm tra đơn hàng” có thể phát sinh nhiều **HTTP attempts** khi retry. Mỗi attempt có thể sử dụng connection tái dùng hoặc được mở mới; pool không bảo đảm attempt tiếp theo vẫn dùng cùng socket. Hạn mức pool tính theo connection, không theo số đơn hàng, số thread hay số logical call.

### Vì sao pooling hữu ích?

Mở connection mới có thể phải thực hiện DNS lookup, TCP handshake, TLS handshake và xác thực lớp giao thức; khi TLS được tái sử dụng một phần vẫn có overhead. Dùng pool giữ kết nối còn hợp lệ giúp giảm latency và CPU, đồng thời giới hạn số socket mà ứng dụng có thể mở.

Tuy nhiên, pool không phải công cụ tạo năng lực xử lý vô hạn. Nếu backend chỉ đáp ứng được 30 lời gọi đồng thời, tăng pool từ 30 lên 300 có thể làm latency, lỗi `429`/`503` và số kết nối phía server tăng. Cần kết hợp giới hạn pool với deadline, concurrency limit, rate limiting và chính sách retry an toàn.

## 2. Route là gì và vì sao phải giới hạn theo route?

Đối với Apache HttpClient 5 Classic, một `HttpRoute` mô tả đường đi HTTP tới một target, có thể gồm proxy và cách tunnel/layering. Đây không đồng nghĩa hoàn toàn với **chuỗi URL** hay **một request path**.

Hai request:

```text
GET https://catalog.example/products/A
GET https://catalog.example/products/B
```

thường có cùng một route trực tiếp đến `catalog.example:443`, dù path khác nhau. Hai request:

```text
GET https://catalog.example/products/A
GET https://payment.example/charges/42
```

thường thuộc hai route khác nhau vì target host khác nhau. Cũng không nên mặc định đường đi trực tiếp và đường đi qua proxy là cùng route; các thành phần của `HttpRoute` phải khớp khi định nghĩa ngoại lệ giới hạn.

Sơ đồ minh họa:

```mermaid
flowchart TD
    A[Ứng dụng tích hợp] --> C[CloseableHttpClient dùng chung]
    C --> P[PoolingHttpClientConnectionManager]
    P --> T{Trần MaxTotal}
    T --> R1[Route catalog.example:443]
    T --> R2[Route payment.example:443]
    T --> R3[Route khác]
    R1 --> U1[Leased và idle connections]
    R2 --> U2[Leased và idle connections]
    R3 --> U3[Leased và idle connections]
    R1 -. Quá giới hạn route .-> W1[Pending: chờ slot]
    R2 -. Quá giới hạn route .-> W2[Pending: chờ slot]
```

Route được xác định từ target, proxy và cấu hình thực tế của HTTP client. Trường hợp đi qua gateway/proxy, custom route planner hoặc nhiều network interface cần kiểm tra route thực tế, không tự tạo `HttpRoute` dựa trên hostname rồi kỳ vọng cấu hình ngoại lệ luôn khớp.

## 3. Hiểu chính xác `maxTotal` và `defaultMaxPerRoute`

Giả sử pool có:

```text
maxTotal = 100
defaultMaxPerRoute = 20
```

Đây là hai **giới hạn đồng thời áp dụng**. Một route thông thường không thể có quá 20 connection do pool quản lý; tổng các connection mọi route không được vượt 100 trong chính sách giới hạn chặt. Không có quy tắc mặc định “5 route sẽ được chia đều 20 connection”; tài nguyên được cấp theo nhu cầu, giới hạn và cơ chế phân bổ của pool.

Ví dụ, khi tất cả connection đang phục vụ request trong mô hình Classic HTTP/1.1:

| Tình huống | Connection tối đa có thể đang cấp | Yêu cầu còn lại |
| --- | --- | --- |
| Chỉ route A có 60 request cùng lúc | A tối đa 20 | Khoảng 40 phải chờ hoặc timeout khi chưa được cấp |
| A có 15, B có 18 request | A 15, B 18 | Không cần chờ do hai trần nếu không có ràng buộc khác |
| A, B, C, D, E đều cần 20 | Tổng có thể đạt 100 | Các request vượt các giới hạn phải chờ |
| Sáu route, mỗi route cần 20 | Tổng chỉ có 100 dù nhu cầu là 120 | Ít nhất 20 kết nối yêu cầu chưa thể được cấp cùng lúc |
| A được nâng giới hạn riêng thành 50, B/C giữ 20 | A có thể chiếm 50, B và C mỗi route tối đa 20 | Còn phụ thuộc trần tổng 100 và nhu cầu thực |

Những con số trên mô tả **trần connection** để giải thích hành vi, không phải cam kết thứ tự ưu tiên, fairness hay thời điểm phục vụ mỗi request. Pool có thể giữ cả connection idle; nếu đạt maxTotal mà một route mới cần kết nối, implementation có thể loại connection idle để tạo chỗ. Yêu cầu không nhất thiết chờ chỉ vì tổng số connection đã từng chạm ngưỡng.

### Công thức kiểm tra nhanh

Gọi `M` là giới hạn tổng, `m(r)` là giới hạn của route `r` và `c(r)` là số connection được pool quản lý cho route đó. Trong cấu hình giới hạn chặt thông thường:

\[
c(r) \le m(r), \qquad \sum_r c(r) \le M
\]

Giới hạn khả dụng cho route A còn phụ thuộc số connection của các route khác. Khi A có 30 slot riêng nhưng `maxTotal=25`, A không thể sử dụng quá 25 connection trong pool dù đã đặt trần riêng là 30. Vì vậy phải chọn **cả hai mức** nhất quán.

### Một route lớn có làm route khác đói tài nguyên?

Có thể. Nếu A được tăng trần riêng lên 90 trên pool 100, A có thể chiếm phần lớn tài nguyên ở thời điểm tải lớn; B/C có thể chờ pool cung cấp slot, kể cả khi chưa đạt trần riêng của chúng. Do đó, ngoài các trần cứng cần xem xét nhu cầu của từng dependency, thời gian giữ connection và mức độ ưu tiên nghiệp vụ.

Pool không tự bảo đảm fairness theo service. Nếu một dependency chậm giữ nhiều connection lâu, tăng maxTotal có thể chỉ làm tăng số request chờ ở upstream. Khi cần cách ly chặt giữa dịch vụ có SLA khác nhau, có thể thiết kế **client/pool riêng** cho từng nhóm dependency thay vì dùng chung một ngân sách toàn ứng dụng, nhưng phải tính tổng tài nguyên mạng trên toàn tiến trình.

## 4. Cấu hình Classic HttpClient 5 dùng chung một pool

Ví dụ dưới đây tập trung vào API `org.apache.hc.client5` (HttpClient **5.x**) để tránh nhầm với các lớp `org.apache.http` của HttpClient 4.x. Cấu hình pool và client được thực hiện **một lần**, không tạo lại cho từng request.

```java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.routing.HttpRoute;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.util.Timeout;

public final class CatalogClientExample {

    public static void main(String[] args) throws Exception {
        PoolingHttpClientConnectionManager manager =
                new PoolingHttpClientConnectionManager();

        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(16);

        // Route trực tiếp; qua proxy/tunnel sẽ cần đúng HttpRoute tương ứng.
        HttpRoute catalogRoute =
                new HttpRoute(new HttpHost("https", "catalog.example", 443));
        manager.setMaxPerRoute(catalogRoute, 32);

        // Timeout mở kết nối mới. Khái niệm khác timeout chờ pool.
        manager.setDefaultConnectionConfig(ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build());

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .build();

        // Client sở hữu manager trong ví dụ; đóng client để giải phóng tài nguyên.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build()) {

            HttpGet request =
                    new HttpGet("https://catalog.example/products/42");

            // Handler-based execute giúp giải phóng response entity/connection
            // khi handler kết thúc theo hợp đồng thực thi của client.
            int httpStatus = client.execute(request,
                    response -> response.getCode());

            System.out.println("HTTP status: " + httpStatus);
        }
    }
}
```

Với cấu hình trên, pool có trần tổng 80, mỗi route mặc định 16, riêng direct route tới catalog được nâng lên 32. Nếu client đang sử dụng proxy, route thực tế có thể khác `new HttpRoute(target)`, và giới hạn 32 có thể **không áp dụng**; phải kiểm tra route planner của client.

Mã mẫu lấy status và bỏ nội dung body để minh họa việc trả connection; trong nghiệp vụ thật, phải kiểm tra status, parse body và giới hạn kích thước payload theo contract. Handler-based `execute(request, responseHandler)` được khuyến nghị vì client có thể tự hoàn tất/giải phóng response sau khi handler chạy; nếu dùng API trả `CloseableHttpResponse`, người gọi phải đóng response đúng cách.

**Không tạo manager trong phương thức xử lý một request**: hành vi đó khiến mỗi lượt gọi có pool riêng, bỏ lợi ích reuse, tăng handshake và khó kiểm soát tổng connection. Đặt client/manager trong cấu hình dùng chung với lifecycle rõ ràng, ví dụ bean của Spring.

### Những lựa chọn cấu hình nào tác động ở đâu?

| API | Tác động |
| --- | --- |
| `manager.setMaxTotal(80)` | Trần connection của pool |
| `manager.setDefaultMaxPerRoute(16)` | Trần mặc định cho các route chưa có override |
| `manager.setMaxPerRoute(route, 32)` | Trần riêng cho **đúng route được chỉ định** |
| `ConnectionConfig.setConnectTimeout(...)` | Thời gian tối đa cho bước tạo kết nối mới, tùy transport |
| `RequestConfig.setConnectionRequestTimeout(...)` | Thời gian tối đa chờ thuê connection từ manager |
| `RequestConfig.setResponseTimeout(...)` | Thời gian chờ phản hồi theo semantics của HttpClient 5 Classic |
| `client.close()` | Giải phóng client và tài nguyên do nó sở hữu |

Không nên so sánh max connection với max thread theo công thức 1–1 trong mọi hệ thống. Với Classic HTTP/1.1 blocking, request đang hoạt động thường giữ connection và thread trong giai đoạn I/O; nhưng còn có connection idle, request queue, proxy, retry và các tầng xử lý khác. Trong async/HTTP/2, mối quan hệ giữa request và connection càng khác.


## 5. Chờ thuê connection: request có thể timeout trước khi ra mạng

Hãy tưởng tượng có 50 request đồng thời tới một route HTTP/1.1; giới hạn per-route chỉ là 10. Mười request đầu có thể được cấp connection, còn các request khác **chờ thuê**. Trong khi chờ, chưa có nghĩa chúng đã gửi request đến upstream. Nếu ứng dụng chờ không giới hạn, một đợt traffic bất thường hoặc server chậm có thể làm cạn thread và kéo dài latency.

```mermaid
sequenceDiagram
    participant App as Thread gửi request
    participant Pool as Connection manager
    participant API as Upstream API
    App->>Pool: Lease connection cho route A
    Note over Pool: Route A đã có đủ 10 connection leased
    Pool-->>App: Pending, chờ slot
    alt Một connection được trả lại kịp thời
        Pool-->>App: Cấp connection
        App->>API: HTTP request
        API-->>App: HTTP response
        App->>Pool: Trả connection sau khi xử lý response
    else Hết thời gian chờ pool
        Pool-->>App: Lỗi acquire timeout
        Note over API: Request này chưa được gửi từ slot vừa chờ
    end
```

Thời gian **chờ pool** khác thời gian **connect** và **response**:

- `connectionRequestTimeout`: tối đa chờ manager cấp connection trước khi request được thực thi bằng connection ấy.
- `connectTimeout`: thời gian cho bước kết nối TCP mới; request reuse connection bỏ qua bước này.
- `responseTimeout`: thời gian chờ phản hồi theo ngữ nghĩa của transport Classic.
- **Deadline tổng nghiệp vụ:** thời gian ứng dụng cho phép từ lúc bắt đầu logical call đến khi có kết quả, bao gồm chờ pool, kết nối, đọc phản hồi, xử lý dữ liệu và các attempt nếu có retry.

Ví dụ, nếu SLA của API là 800 ms mà chờ pool đã dùng 500 ms, đặt response timeout 1 giây không bảo đảm SLA. Phải phân bổ deadline và có giới hạn retry tổng thể.

**Không đánh đồng acquire timeout với upstream timeout.** Một request bị từ chối vì hết thời gian chờ pool có thể chưa gửi byte nào qua mạng. Ngược lại, lỗi response timeout có thể đến **sau khi server đã nhận và xử lý request**. Với POST tạo đơn/thanh toán, không tự retry request chưa rõ kết quả nếu API không hỗ trợ idempotency.

### Khi thay đổi giới hạn, nên thay đổi thông số nào?

| Quan sát | Câu hỏi cần trả lời trước khi chỉnh |
| --- | --- |
| `pending` tăng, `leased` đạt trần per-route nhưng tổng pool còn nhiều chỗ | Route này có cần tăng giới hạn riêng? Upstream có chịu thêm concurrency? |
| `pending` ở nhiều route và `leased+available` xấp xỉ maxTotal | Pool tổng quá nhỏ, hay đang có nhiều connection idle/response giữ lâu? |
| `leased` cao, nhiều timeout đọc | Server chậm hay HTTP client giữ response body không giải phóng? |
| `available` cao trong khi `pending` ở route khác | Connection idle thuộc route nào? Route mới có được mở sau khi evict? |
| MaxTotal rất cao, nhưng upstream trả nhiều `429`/`503` | Tăng connection có thể gây hại; cần giảm concurrency/rate, không mở rộng vô điều kiện |
| Timeout khi pending gần 0 | Có thể lỗi DNS, TCP, TLS hoặc upstream, không phải giới hạn pool |

Không nên dùng việc tăng `connectionRequestTimeout` làm biện pháp duy nhất. Nó chỉ cho request **được chờ lâu hơn**, có thể gây cạn worker thread; mục tiêu là kiểm soát tải và giải quyết nguyên nhân đằng sau backlog.

## 6. Quan sát pool theo route bằng `PoolStats`

`PoolingHttpClientConnectionManager` cung cấp thống kê tổng và thống kê theo route. Các phương thức thường dùng:

```java
import org.apache.hc.client5.http.routing.HttpRoute;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.pool.PoolStats;

// manager là connection manager đã tạo và cấp cho CloseableHttpClient.
PoolStats total = manager.getTotalStats();

System.out.printf(
        "total: leased=%d, available=%d, pending=%d, max=%d%n",
        total.getLeased(),
        total.getAvailable(),
        total.getPending(),
        total.getMax());

HttpRoute directCatalog = new HttpRoute(
        new HttpHost("https", "catalog.example", 443));

PoolStats catalog = manager.getStats(directCatalog);

System.out.printf(
        "catalog: leased=%d, available=%d, pending=%d, max=%d%n",
        catalog.getLeased(),
        catalog.getAvailable(),
        catalog.getPending(),
        catalog.getMax());
```

Trong ví dụ, `manager` là biến được khởi tạo ở mục trước, đoạn mã thống kê được đặt trong phạm vi có quyền truy cập tới nó. Khi route thực tế có proxy/tunnel, cần sử dụng **đúng đối tượng route** tương ứng, nếu không thống kê riêng có thể bằng 0 dù request tới cùng hostname đang hoạt động.

Các khái niệm metric:

| Trường của `PoolStats` | Giải thích | Khi cần cảnh báo |
| --- | --- | --- |
| `leased` | Số connection đang được mượn | Luôn sát `max` của route trong giờ cao điểm |
| `available` | Số connection đang rảnh trong pool | Quá nhiều idle có thể tốn tài nguyên; quá ít khi tải ổn định có thể cho thấy churn |
| `pending` | Số yêu cầu đang chờ thuê connection | Tăng kéo dài là tín hiệu nghẽn ngay trong client |
| `max` | Hạn mức do manager báo cho thống kê đang hỏi | Đối chiếu cấu hình đã áp dụng cho route |

`leased + available` là số connection pool đang quản lý ở thời điểm chụp thống kê; `pending` **không phải** số connection thực tế đã mở. Metric là snapshot và có thể đổi ngay sau khi đọc; không dùng chúng như một giao dịch kiểm tra chính xác số slot rồi tự cấp connection bên ngoài manager.

Để giám sát đầy đủ, nên bổ sung:

- HTTP request rate, response status, latency p50/p95/p99 và tỷ lệ timeout theo route template.
- Thời gian **acquire**, connect, TLS handshake và đọc response nếu instrumentation hỗ trợ.
- Tốc độ tạo/đóng connection, lỗi reset/EOF, tỷ lệ retry.
- Hàng đợi thread/executor, CPU, bộ nhớ, file descriptor và số socket phía server.
- Số logical call so với số HTTP attempt; tăng retry có thể đẩy `leased` lên cao dù traffic nghiệp vụ không tăng.

Tránh dùng URL chứa ID, token hoặc query nhạy cảm làm label metric. Thông thường nên tổng hợp theo service/route được kiểm soát; log/traces chứa request ID hoặc correlation ID với chính sách bảo mật tương ứng.

## 7. Giới hạn cứng và chế độ cấp phát: STRICT so với LAX

Ở các phiên bản HttpClient 5 có hỗ trợ builder policy, pooling có thể dùng `PoolConcurrencyPolicy.STRICT` hoặc `PoolConcurrencyPolicy.LAX`. Chúng ảnh hưởng cách pool cân bằng giới hạn/cấp phát:

- **STRICT:** hướng tới tôn trọng các trần connection đã cấu hình trong điều kiện tranh chấp; thích hợp nếu trần tổng và per-route là ràng buộc tài nguyên quan trọng.
- **LAX:** có thể ưu tiên thông lượng/độ linh hoạt và cho phép vượt một số giới hạn trong điều kiện tranh chấp; không nên chọn khi cần bảo đảm giới hạn cứng một cách chặt chẽ.

Ví dụ cấu hình tường minh bằng builder:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolConcurrencyPolicy;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setPoolConcurrencyPolicy(PoolConcurrencyPolicy.STRICT)
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(16)
                .build();
```

Mã này là **một cách khởi tạo thay thế** cho constructor và `setMaxTotal`/`setDefaultMaxPerRoute` trong mục 4; không cần tạo cả hai manager trong cùng cấu hình. Các API builder và chính sách có thể thay đổi nhẹ giữa các minor version; cần chốt một phiên bản thư viện và đọc Javadoc tương ứng. Nếu dùng `LAX`, phải kiểm thử hành vi giới hạn dưới tải thay vì giả định công thức cứng ở mục 3 luôn được giữ.

Chế độ tái sử dụng như `LIFO`/`FIFO` là quyết định khác với concurrency policy: nó ảnh hưởng việc chọn connection idle nào được dùng trước, không thay thế `maxTotal` hay `maxPerRoute`. Tinh chỉnh policy chỉ nên làm sau khi đã có số liệu về tải, độ trễ, vòng đời connection và bottleneck ở upstream.

## 8. Vòng đời connection: idle, TTL và response body

Một connection được tạo thành công **không bảo đảm sống mãi**. Server, proxy, NAT hoặc load balancer có thể đóng khi idle; TLS/session có thể hết hạn; endpoint có thể thay đổi sau DNS update. Pool phải quản lý connection đã hết tuổi, connection hỏng và connection rảnh không còn hữu ích.

Các thời hạn dễ nhầm:

- **Time to live (TTL):** tuổi tối đa dự kiến của connection kể từ khi tạo; tránh giữ một kết nối quá lâu qua nhiều request.
- **Max idle time:** thời gian một connection được phép rảnh trước khi trở thành ứng viên loại khỏi pool.
- **Validate after inactivity:** kiểm tra lại connection idle sau một khoảng không hoạt động, nếu transport cung cấp; điều này không loại bỏ mọi race với server đóng kết nối.
- **Response/read timeout:** áp cho một attempt đang sử dụng connection; không phải thời gian cho connection tồn tại trong pool.
- **Connection request timeout:** thời gian một request có thể chờ *được cấp* connection; không kiểm soát tuổi của connection đã được cấp.

Có thể cấu hình thông tin connection tại manager:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

manager.setDefaultConnectionConfig(ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(5))
        .build());
```

Một số thiết lập connection config có thể được cấu hình theo route qua API của phiên bản sử dụng. Giá trị trong ví dụ mang tính minh họa, **không phải giá trị áp dụng mọi hệ thống**. Việc đọc/chuyển đổi connection sang trạng thái đóng khi hết tuổi tùy cách pool kiểm tra và dọn tài nguyên.

Để dọn connection không dùng trong thời gian dài, có thể chọn cơ chế evict của `HttpClientBuilder` hoặc gọi thao tác dọn idle/expired của manager tại những thời điểm được quản lý. Khi bật background eviction, cần chắc chắn client/manager được đóng khi ứng dụng shutdown để không để lại thread và socket.

### Đọc và đóng response quyết định khả năng reuse

Một nguồn cạn pool phổ biến là code nhận response rồi chỉ đọc status mà không xử lý/đóng entity theo hợp đồng. Trong Classic HttpClient 5:

```java
// Cách được khuyên dùng: response handler.
// Thư viện có thể tự giải phóng response khi handler trả về.
String body = client.execute(new HttpGet(
                "https://catalog.example/products/42"),
        response -> {
            int status = response.getCode();
            // Chỉ minh họa cho body văn bản nhỏ; cần giới hạn kích thước thực tế.
            String text = response.getEntity() == null
                    ? "" : org.apache.hc.core5.http.io.entity.EntityUtils
                            .toString(response.getEntity());

            if (status < 200 || status >= 300) {
                throw new IllegalStateException(
                        "Catalog returned HTTP " + status);
            }
            return text;
        });
```

Ví dụ giả định `client` là `CloseableHttpClient` còn sống. Handler xử lý response trong một phạm vi rõ ràng, và phần `EntityUtils.toString(...)` nạp body vào RAM; **không dùng cách này cho response kích thước lớn hoặc không được giới hạn**. Trong code production, cần kiểm tra media type, size limit và mapping lỗi tương ứng.

Nếu sử dụng biến thể `executeOpen(...)`/response kiểu `CloseableHttpResponse`, phải đóng bằng `try-with-resources` và xử lý/đóng content stream. Đóng response sớm khi body chưa được tiêu thụ có thể khiến connection bị đóng thay vì tái sử dụng; đó vẫn tốt hơn làm rò rỉ tài nguyên, nhưng nên chọn cách đọc body phù hợp để tận dụng reuse.

Các điểm cần theo dõi khi pool thường xuyên cạn dù upstream nhanh: request bị treo trong streaming, không close response, body download lớn, transaction giữ luồng chờ, hoặc handler làm việc CPU nặng trước khi trả connection. Giới hạn pool chỉ phơi bày điểm nghẽn; nó không tự giải quyết vòng đời response bị kéo dài.


## 9. Tích hợp pool Apache HttpClient 5 với Spring `RestClient`

Spring Framework 6.1+ có `RestClient` đồng bộ; khi dùng `HttpComponentsClientHttpRequestFactory`, phần vận chuyển có thể chạy qua **Apache HttpClient 5 Classic**. Nhờ vậy cấu hình `PoolingHttpClientConnectionManager` trong module này có thể được chia sẻ giữa các lời gọi do `RestClient` thực hiện.

Ví dụ cấu hình bean dùng chung:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class IntegrationHttpConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient sharedApacheClient() {
        PoolingHttpClientConnectionManager manager =
                new PoolingHttpClientConnectionManager();

        manager.setMaxTotal(100);
        manager.setDefaultMaxPerRoute(20);

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build();
    }

    @Bean
    RestClient catalogRestClient(CloseableHttpClient sharedApacheClient) {
        return RestClient.builder()
                .baseUrl("https://catalog.example")
                .requestFactory(new HttpComponentsClientHttpRequestFactory(
                        sharedApacheClient))
                .build();
    }
}
```

Mỗi lần gọi `catalogRestClient.get().uri(...).retrieve()...` tạo HTTP request mới, nhưng các request đó dùng chung HTTP client/connection manager. `destroyMethod = "close"` đảm bảo client được đóng khi Spring context dừng; trong cấu hình này client sở hữu manager. Nếu chủ động chia sẻ cùng một manager cho **nhiều** `CloseableHttpClient`, phải thống nhất ownership và không đóng manager khi client khác còn sử dụng.

Không suy diễn `RestClient` luôn dùng Apache: request factory mặc định có thể thay đổi theo thư viện hiện diện và cấu hình Spring. Để kiểm soát pool, hãy **chỉ định request factory tường minh** như ví dụ.

### Đừng áp cấu hình Classic cho `WebClient` một cách máy móc

Spring `WebClient` có thể dùng Reactor Netty, Jetty hoặc Apache **async** connector. Nếu sử dụng Reactor Netty, pooling được cấu hình bằng `reactor.netty.resources.ConnectionProvider`, **không** sử dụng instance `PoolingHttpClientConnectionManager` của Classic. Apache HttpClient 5 async có manager như `PoolingAsyncClientConnectionManager` và mô hình I/O khác. Nếu transport dùng HTTP/2 multiplexing, một connection có thể mang nhiều stream nên cách suy ra “N request đồng thời cần N connection” của Classic HTTP/1.1 không còn đúng.

Trước khi chỉnh pool trong ứng dụng Spring, phải xác định request factory/connector **thực tế đang chạy**. Không nên cấu hình Apache Classic manager rồi kỳ vọng nó điều chỉnh pool của `WebClient` đang dùng Reactor Netty.

## 10. Chọn giới hạn theo số liệu tải

Không có một cặp `maxTotal`/`maxPerRoute` tối ưu cho mọi hệ thống. Cần căn cứ vào lưu lượng, độ trễ upstream, bùng nổ tải, giới hạn upstream và tài nguyên máy chủ.

Giả sử dịch vụ gọi `inventory.example` với tốc độ trung bình 200 request/giây và thời gian một request chiếm connection trung bình 250 ms. Theo định luật Little, số request đang hoạt động trung bình khoảng:

\[
L = \lambda W = 200 \times 0{,}25 = 50
\]

Với **Classic HTTP/1.1**, một ước lượng ban đầu có thể cần cỡ 50 connection đang hoạt động để xử lý tải trung bình đó, nếu muốn tránh xếp hàng quá nhiều. Nhưng kết quả này **không phải con số pool khuyến nghị trực tiếp**:

- Độ trễ trung bình chưa phản ánh p95/p99 và burst; thời gian giữ connection cũng có thể vượt thời gian xử lý server vì download body, giải mã hoặc delay ở client.
- Nếu upstream chỉ cho phép 30 request đồng thời, tăng pool lên 60 không biến nó thành dịch vụ chịu được 60 request; cần điều tiết concurrency/rate.
- Một pool chung nhiều route có trần tổng; phải xét cả tải của các route khác.
- Retries tạo thêm attempts, có thể tăng lưu lượng mạng nhiều hơn lưu lượng nghiệp vụ.
- Khi ứng dụng có nhiều replica, **giới hạn tổng phía upstream** phải tính theo tất cả replica: 10 replica × 40 connection mỗi replica có thể tạo hàng trăm connection đến một dịch vụ.

### Quy trình tinh chỉnh thực tế

1. Đặt baseline có giới hạn rõ ràng cho `maxTotal`, `defaultMaxPerRoute` và `connectionRequestTimeout`; kiểm tra trực tiếp con số đang áp dụng.
2. Chạy tải gần thực tế, gồm spike và endpoint chậm; đo `leased`, `available`, `pending`, acquire time, p95/p99 latency và lỗi.
3. Nếu route thường đạt trần trong khi upstream còn sức xử lý và tổng pool có chỗ, thử tăng **per-route** từng bước.
4. Nếu nhiều route cùng cần thêm connection và tài nguyên ứng dụng/upstream cho phép, cân nhắc tăng **maxTotal**; không chỉ tăng riêng per-route.
5. Nếu upstream bị quá tải hoặc lỗi 429/503 tăng, giảm concurrency, áp rate limit, circuit breaker hoặc bulkhead thay vì tiếp tục tăng pool.
6. So sánh kết quả bằng throughput, latency, tỷ lệ lỗi và sử dụng tài nguyên; chốt giới hạn trong cấu hình triển khai và theo dõi sau phát hành.

**Ví dụ đánh đổi:** Pool tổng 100 và 4 route cùng trần 40 không bảo đảm mỗi route có 40 slot tại cùng thời điểm. Nếu ưu tiên tài nguyên chặt theo từng dịch vụ, cân nhắc chia các nhóm nghiệp vụ thành nhiều client/pool độc lập, mỗi nhóm có ngân sách riêng. Khi đó tổng kết nối toàn process là **tổng ngân sách** các pool, cần giám sát tập trung.

### Kiểm soát số request chờ

Classic HTTP client thường dùng thread cho các lời gọi blocking. Khi chờ lease, thread vẫn có thể bị chiếm dù chưa gửi request; pending tăng quá lâu là tín hiệu cần giới hạn cả **số tác vụ nộp vào executor** hoặc thiết kế backpressure ở tầng ứng dụng. Chỉ đặt `maxTotal` không tự tạo một hàng đợi có dung lượng hữu hạn ở mọi tầng.

Đặt giới hạn request đồng thời qua semaphore/bulkhead hoặc executor có queue hữu hạn khi phù hợp; đặt deadline tổng để tránh tích lũy tác vụ cũ. Cần kiểm tra client có retry tự động những loại lỗi nào theo cấu hình hiện hành, bởi retry đồng thời có thể gây hiệu ứng “thundering herd”.

## 11. Tình huống lỗi thường gặp khi cấu hình pool

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng và điều chỉnh |
| --- | --- | --- |
| Chỉ một API chậm và pending cao | Trần per-route thấp, response giữ connection lâu hoặc upstream chậm | So sánh `getStats(route)`, latency và số response chưa giải phóng |
| Nhiều route chờ dù từng route chưa đạt trần | Pool tổng bão hòa | Quan sát `getTotalStats()`, kết nối idle và nhu cầu các route khác |
| Đặt `setMaxPerRoute` nhưng không thay đổi hành vi | `HttpRoute` cấu hình khác route thực (proxy, scheme, port, tunnel) | Xác định route planner và thống kê đúng route |
| Connection được tạo liên tục, TLS handshake tăng | Tạo client/manager mỗi request, server đóng keep-alive, TTL/idle quá ngắn | Xác minh lifecycle client, thời gian idle, header/proxy và connection churn |
| `leased` cao lâu dù server nhanh | Streaming/response entity không đóng, handler xử lý quá lâu | Kiểm tra code đọc body, lifecycle response và thread dump |
| `connectionRequestTimeout` nhưng upstream không thấy request | Hết slot pool khi acquire | Theo dõi pending/acquire time; không quy lỗi cho upstream |
| HTTP `Read timed out` dù pool vẫn rảnh | Server chậm, response không đến, mạng lỗi | Theo dõi response timeout, upstream timing, traces |
| Tăng maxTotal nhưng latency xấu hơn | Upstream bị quá tải hoặc máy client thiếu tài nguyên | So sánh p99, socket, CPU, FD, 429/503 và queue |
| Sau deploy/restart nhiều connection lỗi reset | Connection idle stale, load balancer đóng kết nối, DNS thay đổi | Cấu hình idle/TTL phù hợp; xử lý lỗi kết nối và retry an toàn |
| Một tenant/route chiếm nhiều tài nguyên | Pool chung thiếu cách ly hoặc route được override quá cao | Dùng concurrency limit riêng, giới hạn per-route hoặc pool riêng |

**Bẫy quan trọng:** pool quản lý **connection**, không xác nhận request đã được server xử lý thành công hay thất bại. Khi lỗi xảy ra sau khi request được gửi, đặc biệt với `POST` không idempotent, client không được mặc định rằng có thể phát lại an toàn chỉ vì socket reset hoặc timeout. Dùng idempotency key do server hỗ trợ, đối soát operation ID hoặc quy trình xử lý trạng thái UNKNOWN.

## 12. Kiểm thử giới hạn tổng và giới hạn theo route

Các bài kiểm thử hữu ích nhất phải buộc pool **thực sự chịu cạnh tranh**, rồi quan sát request nào đi được và request nào phải chờ. Có thể dùng MockWebServer, WireMock hoặc HTTP test server tự xây dựng; không nên dựa vào dịch vụ public hoặc sleep tùy tiện khi có thể điều khiển bằng latch/barrier.

### Kịch bản A — chạm trần per-route

Cấu hình `maxTotal=10`, `defaultMaxPerRoute=1`, `connectionRequestTimeout=300 ms`. Tạo một server test chấp nhận request đầu nhưng giữ response chưa hoàn tất, khiến request đầu giữ connection leased. Khi server đã xác nhận nhận request đầu, phát request thứ hai tới **cùng route**.

Kết quả mong muốn:

1. Request thứ nhất đã tới server và giữ connection.
2. Request thứ hai **chờ thuê**, có thể quan sát `pending > 0` trong khoảng chờ.
3. Nếu không có slot được trả trước deadline, request thứ hai kết thúc bằng lỗi acquire timeout.
4. Server chỉ nhận request thứ hai nếu pool thực sự đã cấp slot; nếu request thứ hai timeout khi acquire, đừng suy diễn server đã xử lý nó.
5. Cho server hoàn tất request thứ nhất, tiêu thụ/đóng response và xác nhận `leased` giảm, connection được dùng lại nếu vẫn hợp lệ.

Tránh khẳng định một class exception duy nhất cho mọi minor version; kiểm tra loại lỗi do phiên bản HttpClient 5 đang dùng và xác định rõ acquire timeout khác response timeout.

### Kịch bản B — trần tổng cản route khác

Cấu hình `maxTotal=1` và `defaultMaxPerRoute=2`, tạo **hai route riêng** (ví dụ hai test server ở hai port). Giữ một request ở route A, rồi gửi request khác tới route B.

Dù B chưa đạt trần per-route 2, B vẫn **không thể nhận thêm connection cùng lúc** khi trần tổng 1 đang bị A sử dụng (với chính sách STRICT). Test này chứng minh hai giới hạn hoạt động đồng thời.

### Kịch bản C — trần riêng route

Cấu hình `maxTotal=8`, `defaultMaxPerRoute=2` và `setMaxPerRoute(routeA, 5)`. Dùng các request chậm có thể điều khiển trên hai route:

- Route A cần 5 request đồng thời: có thể được cấp tối đa 5 connection nếu còn tài nguyên tổng.
- Route B cần 5 request đồng thời: chỉ có tối đa 2 connection cùng lúc; phần còn lại chờ.
- Sau khi tạo đủ 5 ở A và 2 ở B, tổng đang dùng 7; kết quả phụ thuộc thời điểm request thực tế, không dùng thứ tự đến để suy ra fairness.

Test nên assert giới hạn liên quan từ `getStats(route)` và hành vi server, đồng thời giải phóng mọi request đang giữ kết nối trước khi kết thúc.

### Kịch bản D — body chưa được giải phóng

Tạo endpoint streaming gửi body dài hoặc chậm. Với `maxPerRoute=1`:

1. Gọi API lấy `CloseableHttpResponse`, chưa đọc hết và chưa close; request thứ hai có thể phải chờ.
2. Thêm `try-with-resources` và đóng/tiêu thụ response, rồi lặp lại.
3. Xác nhận không còn `leased` kéo dài ngoài ý muốn. Nếu đóng sớm khi body chưa đọc hết, connection có thể phải bị đóng và được tạo lại, nhưng sẽ không bị rò rỉ.

Cần chọn mô hình test có cơ chế timeout phù hợp để không treo test vô hạn.

### Kịch bản E — proxy/route và mạng bất thường

Chạy test qua proxy hoặc route planner có cấu hình. Tạo `setMaxPerRoute` cho một direct route, sau đó quan sát nếu request thực tế đi qua proxy thì số liệu riêng không khớp. Sửa cấu hình để giới hạn route thực sự. Đồng thời mô phỏng proxy đóng connection idle, server trả `503` hoặc gửi response dang dở; xác nhận pool loại connection lỗi và client xử lý retry/idempotency đúng contract.

### Kịch bản F — policy STRICT so với LAX

Nếu bản thư viện hỗ trợ hai policy, thực hiện cùng một bài stress test cho cả hai, đo max leased thực tế và mức trễ. Trong môi trường cần ràng buộc nghiêm ngặt, test phải xác minh số connection không vượt giới hạn đã cấp khi dùng STRICT. Không thiết lập thông số bằng trực giác từ kết quả một lần chạy ngắn; kết quả phụ thuộc request pattern và scheduler.


## 13. Bài tập thiết kế: một client gọi ba dịch vụ

Ứng dụng đặt hàng sử dụng Apache HttpClient 5 Classic để gọi:

- `inventory.example`: thường nhận khoảng 250 request/giây, response trung bình 120 ms nhưng đôi khi tăng đến 900 ms; đây là API truy vấn tồn kho.
- `payment.example`: nhận khoảng 20 request/giây, response trung bình 300 ms; đây là API có thể tạo giao dịch tài chính.
- `profile.example`: nhận khoảng 50 request/giây, response trung bình 100 ms; truy vấn thông tin người mua.

Giả sử một bản thử nghiệm dùng pool `maxTotal=64`, `defaultMaxPerRoute=8`, và override inventory thành 32, payment thành 12. Ba đích trên giả định là direct HTTPS routes (chưa có proxy).

### Phân tích ban đầu

Theo định luật Little, ước lượng concurrency trung bình từ tải và response time:

| Route | Ước lượng trung bình `RPS × giây` | Giới hạn thử nghiệm | Nhận xét |
| --- | ---: | ---: | --- |
| Inventory | `250 × 0,12 = 30` | 32 | Gần chạm trần ngay ở tải trung bình; spike/latency cao dễ tăng pending |
| Payment | `20 × 0,30 = 6` | 12 | Có dư địa cho tải tăng, nhưng phải tuân thủ năng lực upstream |
| Profile | `50 × 0,10 = 5` | 8 | Có thể đủ ở tải trung bình, cần kiểm tra đỉnh và p99 |
| **Tổng trung bình** | **41** | **64** | Trần tổng còn dư, nhưng từng route vẫn có thể bị nghẽn |

Các ước lượng dựa trên thời gian trung bình, chưa bao gồm queue, retry và body processing. Không thể quyết định cấu hình production chỉ từ bảng này.

Giả sử lúc đỉnh có 40 request inventory, 10 request payment và 20 request profile cùng tranh chấp kết nối. Do giới hạn riêng, pool có thể phục vụ tối đa 32 inventory, 10 payment, 8 profile cùng lúc, tổng 50; các request còn lại **chờ** dù `maxTotal=64` chưa bị dùng hết. Vì vậy, tăng `maxTotal` lên 128 **không giải quyết** sự chờ này nếu không xét trần per-route.

Tuy nhiên, cũng không nên tăng route inventory lên 100 ngay: upstream có thể bị quá tải khi response tăng từ 120 ms lên 900 ms. Cần so sánh pending, p99 latency, mức lỗi và giới hạn server, đồng thời cân nhắc timeout/bulkhead. Payment cần chính sách retry và idempotency riêng, không áp dụng retry GET tồn kho cho POST thanh toán.

### Câu hỏi thực hành

1. Nếu chỉ route inventory có `pending` tăng mà `getTotalStats()` cho thấy nhiều slot tổng còn trống, giới hạn nào nên kiểm tra trước?
2. Nếu `maxTotal=64` và các route cùng có thể chiếm tổng 64 connection đang leased, việc tăng riêng `maxPerRoute(inventory)` có bảo đảm cấp thêm kết nối không?
3. Hai request GET khác path nhưng cùng scheme/host/port có mặc nhiên là hai route khác nhau không?
4. Nếu client sử dụng proxy, vì sao `setMaxPerRoute(new HttpRoute(target), 32)` có thể không ảnh hưởng tới request thực tế?
5. Nếu `pending=30` nhưng `leased=8` của route vừa đúng trần, liệu tất cả 30 request pending đã tới upstream chưa?
6. Nếu code không đóng streaming response, việc tăng pool có xử lý tận gốc sự cố không?
7. Giữa lỗi acquire timeout và response timeout của POST thanh toán, lỗi nào có thể diễn giải an toàn hơn về việc attempt đã tới server? Những điều kiện nào vẫn phải kiểm tra?

**Gợi ý trả lời:** (1) Giới hạn per-route và thời gian giữ connection. (2) Không; trần tổng và route khác vẫn cạnh tranh tài nguyên. (3) Không, path không tự tạo route riêng. (4) Route bao gồm proxy/tunnel/layers; phải khớp route planner. (5) Không; pending nghĩa là chưa có connection được cấp. (6) Không; phải giải phóng body/response đúng cách. (7) Acquire timeout của một attempt chưa được cấp connection thường cho biết attempt đó chưa gửi trên connection, trong khi response timeout sau khi gửi có thể là kết quả nghiệp vụ UNKNOWN; vẫn phải tính mọi attempt trước đó của logical call.

## 14. Checklist triển khai `PoolingHttpClientConnectionManager`

- [ ] Xác nhận dùng **Apache HttpClient 5 Classic**, đúng package `org.apache.hc.client5` và request factory thực tế.
- [ ] Dùng chung một hoặc một số pool có lifecycle rõ ràng; không tạo `CloseableHttpClient` mới trên mỗi request.
- [ ] Cấu hình cả `maxTotal` lẫn `defaultMaxPerRoute`; chỉ override `setMaxPerRoute` khi có số liệu.
- [ ] Kiểm tra `HttpRoute` thật: scheme, host, port, proxy/tunnel và routing policy.
- [ ] Nếu cần ràng buộc cứng, cấu hình/kiểm tra policy **STRICT** tương ứng phiên bản thư viện.
- [ ] Đặt `connectionRequestTimeout` để request không chờ pool vô hạn; phân biệt với connect/response timeout và deadline tổng.
- [ ] Đọc/đóng response entity đúng cách; ưu tiên response handler khi phù hợp.
- [ ] Cấu hình TTL/idle cleanup và đóng client/pool khi shutdown; kiểm tra connection reset do proxy/LB.
- [ ] Đo `leased`, `available`, `pending`, `max` tổng và theo route; bổ sung p95/p99, retry, thread và upstream saturation.
- [ ] Giới hạn concurrency và queue ở tầng ứng dụng; tránh tăng connection khi upstream đã quá tải.
- [ ] Kiểm thử chạm per-route, chạm tổng, override route, response chưa close và mạng bị gián đoạn.
- [ ] Với các lệnh tạo tác dụng phụ, thiết kế retry/idempotency theo API contract, không đồng nhất timeout với thất bại nghiệp vụ.
- [ ] Nếu dùng Spring, chỉ định `HttpComponentsClientHttpRequestFactory` với `RestClient`; không áp nhầm manager Classic vào `WebClient` Reactor Netty/Apache async.

### Tài liệu tham khảo

- [Apache HttpComponents Client 5](https://hc.apache.org/httpcomponents-client-5.5.x/) — tài liệu và Javadoc theo phiên bản cho Apache HttpClient 5.
- [Apache HttpClient 5 Javadoc: PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — giới hạn tổng, theo route, thống kê và vòng đời connection manager.
- [Apache HttpClient 5 Javadoc: RequestConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html) — connection request timeout, response timeout và các tùy chọn request.
- [Apache HttpClient 5 Javadoc: ConnectionConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.html) — connect timeout, TTL và validate-after-inactivity.
- [Apache HttpComponents Core 5](https://hc.apache.org/httpcomponents-core-5.3.x/) — các kiểu `HttpHost`, `PoolStats`, `Timeout` và pool policy.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`, client request factory và tích hợp Apache HttpClient.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — các HTTP connector reactive, phân biệt transport Classic và async.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — giao thức HTTP/1.1, connection persistence và message framing.
