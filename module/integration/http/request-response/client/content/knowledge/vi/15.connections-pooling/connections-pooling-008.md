# DNS cache, thay đổi địa chỉ dịch vụ và kết nối tồn tại lâu

Một HTTP client gọi `https://inventory.example` lúc 09:00 có thể phân giải DNS thành địa chỉ `192.0.2.10`. Đến 09:05, hệ thống triển khai phiên bản mới và DNS đã trỏ sang `192.0.2.20`. Nhưng một request lúc 09:10 vẫn có thể đi qua **kết nối TCP/TLS đang được giữ trong pool tới địa chỉ cũ**, ngay cả khi bản ghi DNS đã hết TTL. Trái lại, nếu kết nối cũ đã đóng, client vẫn có thể tạo kết nối mới tới IP cũ do **cache DNS tại JVM, resolver hoặc OS** chưa cập nhật.

Hai hiện tượng này thường bị gộp thành “DNS cache không hoạt động”, dẫn tới biện pháp sai: chỉ giảm TTL DNS, chỉ tăng `maxConnections`, hoặc retry không giới hạn. Để xử lý đúng, cần phân biệt **phân giải hostname**, **lựa chọn địa chỉ khi tạo connection**, **tái sử dụng connection** và **chính sách chuyển đổi/drain địa chỉ cũ**.

Bài thuộc chương **Kết nối và pool** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, hướng đến HTTP client tích hợp tin cậy với URI, header, phương thức, phản hồi, xác thực, timeout, retry, connection pooling, quan sát và kiểm thử tình huống mạng bất thường. Các ví dụ bao gồm JDK `HttpClient`, OkHttp, Apache HttpClient 5 và Reactor Netty/Spring `WebClient`; cơ chế chi tiết có thể khác theo phiên bản HTTP/1.1, HTTP/2, proxy và transport.

> **Thông điệp cốt lõi:** **DNS TTL** quản lý việc dùng lại *kết quả tra cứu tên*. **Connection lifetime/idle timeout** quản lý việc dùng lại *socket hoặc HTTP connection đã thiết lập*. TTL DNS hết hạn **không bắt buộc** một connection còn sống bị đóng và kết nối lại.

## 1. Một hostname đi qua nhiều tầng trước khi thành socket

Khi client gọi `https://inventory.example/v1/stock/42`, nó cần một hoặc nhiều địa chỉ mạng để thiết lập kết nối mới. Việc đó không nhất thiết là một truy vấn DNS mới cho **mỗi request**.

```mermaid
flowchart TD
    A["Ứng dụng: GET https://inventory.example/v1/stock/42"] --> B["HTTP client và connection pool"]
    B --> C{"Có connection phù hợp còn dùng được?"}
    C -->|Có| D["Reuse TCP/TLS connection đã có"]
    C -->|Không| E["Resolver: JVM / Netty / OS / DNS"]
    E --> F["A / AAAA / CNAME -> danh sách địa chỉ"]
    F --> G["Chọn IP, TCP connect, TLS handshake"]
    G --> H["Lưu connection vào pool"]
    H --> I["Gửi request HTTP"]
    D --> I
    I --> J["Đọc response và trả connection về pool nếu hợp lệ"]
```

Một hostname có thể được phân giải qua nhiều tầng:

| Tầng | Dữ liệu có thể được giữ | Điều cần biết |
| --- | --- | --- |
| **Authoritative DNS** | Bản ghi A/AAAA, CNAME và TTL do quản trị DNS công bố | TTL là gợi ý cache cho DNS data, không phải lệnh đóng socket |
| **Recursive resolver** | DNS answer được cache, negative response, TTL còn lại | Có thể trả kết quả còn cache; có chính sách giới hạn TTL |
| **OS/local stub, container DNS** | Kết quả hoặc đường chuyển tiếp đến resolver nội bộ | Tùy hệ điều hành, DNS daemon, container/Kubernetes và cấu hình runtime |
| **JVM `InetAddress`** | Positive và negative address lookup results | Có chính sách cache riêng cho quá trình phân giải qua JVM |
| **Resolver của HTTP transport** | Ví dụ DNS resolver của Reactor Netty hoặc custom `Dns` của OkHttp | Có thể không dùng đúng một cơ chế cache với `InetAddress` |
| **Connection pool** | Connection đã nối tới một IP cụ thể | Việc reuse có thể bỏ qua DNS hoàn toàn |
| **Proxy/service mesh** | TCP connection tới proxy và phân giải target phía khác | DNS có thể do proxy thực hiện, không phải bởi ứng dụng |

Không có một biến duy nhất mang tên “DNS TTL của ứng dụng” điều khiển toàn bộ bảng. Khi chẩn đoán, phải xác định **request có tạo connection mới không** và **thành phần nào thực hiện phân giải địa chỉ**.

### Route, hostname và IP không phải cùng một đơn vị

HTTP client thường dùng **scheme + host + port**, cùng proxy/route policy, để nhận diện nơi có thể dùng lại connection. Một route `https://inventory.example:443` có thể nối tới nhiều địa chỉ IP theo thời gian. Ngược lại, `/v1/stock/42` và `/v1/stock/99` có path khác nhau nhưng vẫn có thể reuse cùng connection.

Socket đã kết nối tới IP nào thì các byte trên socket đó vẫn đi tới endpoint ấy cho đến khi nó đóng hoặc hỏng; thay đổi DNS không chuyển socket sang IP mới. Với HTTP/2, một connection có thể phục vụ nhiều stream đồng thời; một số client còn hỗ trợ **connection coalescing** giữa những origin đủ điều kiện, khiến ánh xạ host ↔ connection phức tạp hơn. Không suy luận “mỗi request HTTP = một DNS lookup = một socket”.

## 2. DNS TTL không đồng nghĩa connection TTL

Đặt hai đồng hồ cạnh nhau:

- **DNS TTL:** thời gian một kết quả DNS có thể được cache theo chính sách resolver tại một tầng. Hết TTL thường chỉ ảnh hưởng đến **lần phân giải tiếp theo**.
- **Connection TTL / maximum lifetime:** giới hạn tuổi của một connection được quản lý trong pool, nếu client/transport có cơ chế hỗ trợ.
- **Idle timeout:** thời gian không có hoạt động trước khi connection rảnh có thể được đóng hoặc loại khỏi pool.
- **Keep-Alive:** khả năng giữ connection sau một request để phục vụ request khác; không phải hứa hẹn server sẽ giữ socket mãi.
- **Response/read timeout:** thời hạn liên quan tới một exchange đang thực hiện; không tự quyết định tuổi DNS cache.
- **Max connection reuse/requests per connection:** nếu transport/server hỗ trợ, là một chính sách khác nữa.

Ví dụ:

```text
DNS A record: inventory.example -> 192.0.2.10, TTL = 30 giây

09:00:00 DNS lookup, mở TCP/TLS tới 192.0.2.10
09:00:10 Request #2 dùng lại connection đang mở
09:00:30 DNS answer ban đầu hết TTL
09:01:00 DNS authoritative đã trỏ sang 192.0.2.20
09:01:15 Request #3 vẫn reuse socket cũ tới 192.0.2.10
09:02:00 Socket cũ được đóng; request mới cần chọn connection mới
09:02:00 Resolver có thể lấy/cache answer mới tùy cơ chế và TTL hiệu lực
```

TTL bằng 30 giây **không có nghĩa** tại 09:00:30 socket phải đóng, không có nghĩa toàn bộ client sẽ đồng loạt chuyển IP, và cũng không bảo đảm **thời gian hội tụ** trong 30 giây. DNS cache nhiều lớp, request đang chạy và các connection pool khác nhau có thể làm một đợt đổi địa chỉ kéo dài hơn.

### Vì sao DNS thay đổi mà vẫn gửi request đến IP cũ?

Có ít nhất bốn cơ chế không được đánh đồng:

1. **Reuse:** socket cũ còn mở, client bỏ qua phân giải hostname.
2. **DNS cache tại runtime:** dù mở connection mới, resolver còn trả IP cũ.
3. **DNS cache trung gian:** recursive resolver, local stub hoặc service mesh chưa làm mới answer.
4. **Load balancer/proxy:** client nối tới một VIP/proxy ổn định, nhưng upstream phía sau được điều phối khác; các metric IP có thể đang đo nhầm tầng.

Vì thế việc chạy `nslookup inventory.example` trong terminal thấy IP mới **không đủ** để kết luận Java client cũng đang giải hostname từ cùng cache/resolver; `nslookup` và JVM/Netty có thể đi qua những API hoặc cache khác nhau.

## 3. Tình huống rollout: DNS thay IP nhưng connection cũ vẫn phục vụ

Giả sử hệ thống chuyển backend từ cụm A sang cụm B. TTL DNS là 60 giây; HTTP client bật pooling và server A cho phép connection keep-alive tồn tại nhiều phút.

```mermaid
sequenceDiagram
    participant App as HTTP client
    participant Pool as Connection pool
    participant DNS as DNS resolver
    participant Old as Backend A (IP cũ)
    participant New as Backend B (IP mới)
    App->>DNS: resolve inventory.example
    DNS-->>App: IP A, TTL 60s
    App->>Old: Mở connection và gửi GET
    Old-->>App: 200 OK, connection còn mở
    App->>Pool: Trả connection A về pool
    Note over DNS: DNS record cập nhật sang IP B
    App->>Pool: Xin connection cùng route
    Pool-->>App: Reuse connection A
    App->>Old: GET tiếp trên socket A
    Old-->>App: 200 OK
    Note over App: Không có DNS lookup ở lần reuse này
    Note over Old: Sau drain/connection close
    App->>Pool: Không còn connection A hợp lệ
    App->>DNS: Resolve hostname khi tạo connection mới
    DNS-->>App: IP B (nếu cache đã cập nhật)
    App->>New: Mở connection và gửi request
```

Nếu Backend A tiếp tục phục vụ trong giai đoạn **draining**, việc reuse một thời gian có thể chấp nhận được. Nhưng nếu A bị gỡ ngay khỏi mạng, socket có thể bị reset/đứt, request đang thực hiện có thể lỗi và retry có thể gây thêm tải cho B.

Một kế hoạch chuyển đổi địa chỉ tin cậy thường cần:

1. **Chuẩn bị backend mới:** health check, chứng chỉ TLS/SNI, auth, capacity và route hợp lệ.
2. **Cập nhật bản ghi hoặc cơ chế service discovery.**
3. **Cho backend cũ tiếp tục phục vụ đủ lâu**, có chuyển sang draining (ngừng cấp công việc mới, hoàn thành công việc đang chạy).
4. **Quản lý vòng đời connection** ở client/server/proxy để socket cũ đóng có kiểm soát thay vì bị cắt đột ngột.
5. **Đo kết nối thực tế theo endpoint**, không chỉ đo answer DNS, rồi mới gỡ tài nguyên cũ.
6. **Kiểm tra retry/idempotency** cho các request có tác dụng phụ nếu có ngắt kết nối giữa chừng.

Đây là vấn đề phối hợp **DNS + pool + deploy/lifecycle**, không thể giải quyết chỉ bằng một TTL.

## 4. DNS caching ở JVM: `InetAddress` và security properties

Với những HTTP client dựa trên Java hostname resolution, `InetAddress.getAllByName(hostname)` có thể trả một danh sách IPv4/IPv6 và sử dụng cache của JDK theo chính sách. Đừng tự giả định JVM luôn lấy lại DNS mỗi lần gọi.

Các security properties thường được mô tả trong tài liệu Java networking:

| Property | Vai trò | Lưu ý |
| --- | --- | --- |
| `networkaddress.cache.ttl` | Chính sách cache các hostname phân giải **thành công** | Đơn vị giây; giá trị hiệu lực và mặc định phụ thuộc JDK/cấu hình bảo mật |
| `networkaddress.cache.negative.ttl` | Chính sách cache tra cứu **không thành công** | Có thể khiến lỗi DNS mới hết không được nhận ra ngay |
| `networkaddress.cache.stale.ttl` | Chính sách dùng kết quả đã stale trong điều kiện cho phép, ở các JDK hỗ trợ | Phải hiểu semantics của phiên bản JDK; không coi là DNS TTL chuẩn |
| `sun.net.inetaddr.ttl` | Cấu hình nội bộ/không chuẩn từng xuất hiện ở một số JDK | Không xem là API portable cho cấu hình sản phẩm |

Đối với `networkaddress.cache.ttl` và `networkaddress.cache.negative.ttl`, ký hiệu thường gặp:

- `-1`: giữ kết quả vô thời hạn theo chính sách tương ứng.
- `0`: không cache theo chính sách tương ứng.
- Số dương: số giây được phép cache theo chính sách tương ứng.

Các thông tin trên mô tả behavior ở tầng **JDK resolver**, không bao gồm mọi cache của OS, recursive resolver hay transport có DNS client riêng. Mặc định **không giống nhau trên mọi phiên bản Java**, và có thể bị ảnh hưởng bởi cấu hình bảo mật. Hãy kiểm tra môi trường thực thay vì mặc định một con số như “JVM luôn cache 30 giây”.

### Cấu hình trong java.security

Các property nói trên là **Java security properties**, không phải chỉ cần thêm `-Dnetworkaddress.cache.ttl=30` rồi mặc định tất cả JDK sẽ áp dụng. Có thể thiết lập trong security configuration của runtime (cấu hình chính xác theo JDK và môi trường đóng gói):

```properties
# Ví dụ chính sách - chỉ áp dụng sau khi đã đánh giá môi trường.
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

Nếu kiểm thử qua API Java:

```java
import java.security.Security;
import java.net.InetAddress;

public final class DnsPolicyExperiment {
    public static void main(String[] args) throws Exception {
        // Chỉ dùng trong tiến trình test tách biệt, trước mọi DNS lookup.
        Security.setProperty("networkaddress.cache.ttl", "30");
        Security.setProperty("networkaddress.cache.negative.ttl", "5");

        InetAddress[] addresses =
                InetAddress.getAllByName("inventory.example");
        for (InetAddress address : addresses) {
            System.out.println(address.getHostAddress());
        }
    }
}
```

**Cảnh báo quan trọng:** Đổi security property trong tiến trình đã thực hiện DNS lookup **không bảo đảm** cache cũ bị xóa hoặc policy được áp dụng tức thời. Có những property được runtime khởi tạo/đọc sớm; hãy dùng **JVM test process mới** với config được thiết lập trước lookup. Không sử dụng đoạn code này làm “cách xóa DNS cache nóng” trong production.

Nếu ứng dụng dùng Reactor Netty native resolver, cài đặt TTL của `InetAddress` có thể **không kiểm soát** cache DNS của transport đó. Trước khi chỉnh property, xác định resolver thực tế, loại HTTP connector, proxy và đường đi request.


## 5. JDK `HttpClient`: tạo request mới không nhất thiết phân giải DNS mới

JDK `java.net.http.HttpClient` là một client quản lý connection nội bộ và có thể tái sử dụng kết nối giữa nhiều request tới cùng origin/route. Khi một socket đang phù hợp và còn dùng được, việc gọi `client.send(...)` lần hai **không bắt buộc** có thêm DNS lookup.

Ví dụ Java 17+:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkClientReuseExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.example/v1/health"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<Void> first =
                client.send(request, HttpResponse.BodyHandlers.discarding());
        HttpResponse<Void> second =
                client.send(request, HttpResponse.BodyHandlers.discarding());

        System.out.printf("Statuses: %d, %d%n",
                first.statusCode(), second.statusCode());
    }
}
```

Hai request ở đây sử dụng cùng một `HttpClient`; nếu server và connection policy cho phép, request thứ hai có thể reuse connection từ lần thứ nhất. Không có cam kết thứ hai **chắc chắn** dùng lại một socket: server có thể đóng keep-alive, timeout, proxy có thể ngắt kết nối, hoặc client quyết định tạo connection khác.

Điểm cần nhớ với JDK `HttpClient`:

- API chuẩn không đưa một phương thức đơn giản để **xóa DNS cache của mọi resolver** hoặc “bắt request kế tiếp phân giải lại DNS”.
- Không dùng `InetAddress.getAllByName(...)` trước mỗi request rồi coi đó là cách buộc client dùng IP mới: HTTP client có thể reuse connection mà không gọi lookup.
- Tạo một `HttpClient` mới có thể giúp **không dùng lại pool connection của instance cũ**, nhưng các cache DNS của JVM/OS/resolver vẫn có thể trả IP cũ. Cách giải phóng connection của client phụ thuộc phiên bản Java; JDK hiện đại có lifecycle APIs khác JDK 17.
- Các tùy chọn connect/request timeout không đặt tuổi tối đa cho socket hay DNS answer.
- Request đến cùng hostname nhưng khác path không phải lý do mặc định để loại connection đang sống.

Nếu cần chuyển địa chỉ với SLA rõ ràng, cân nhắc **cấu hình vận hành ở reverse proxy/load balancer**, thay đổi cách tổ chức connection lifetime hoặc chọn transport có DNS resolver/connection policy cấu hình tường minh; không dựa vào thao tác “resolve thủ công” cạnh request.

### Không thay HTTPS hostname bằng IP để ép kết nối

Cách khắc phục nóng sau là nguy hiểm:

```text
Cũ: https://inventory.example/v1/stock
Mới: https://192.0.2.20/v1/stock
```

Nó có thể làm sai **TLS hostname verification**, SNI, `Host`, routing trên load balancer và giới hạn quyền truy cập. Đặt thủ công `Host: inventory.example` cũng không tự khôi phục tất cả semantics của SNI/certificate checks. Nếu cần chuyển đích, thay đổi DNS/resolver/routing đúng tầng và giữ URI origin/certificate identity nhất quán. Địa chỉ IP trong ví dụ là địa chỉ minh họa từ dải tài liệu RFC 5737, không phải endpoint thực.

## 6. OkHttp: `Dns` tùy biến và connection pool là hai cơ chế độc lập

OkHttp có interface `okhttp3.Dns`, dùng để cung cấp danh sách `InetAddress` khi client cần phân giải hostname để kết nối. Nhưng **việc một custom Dns có thể trả địa chỉ mới không có nghĩa nó được gọi khi client đang reuse socket cũ**.

Ví dụ Java với OkHttp 4.x, dùng một resolver có thể cập nhật danh sách IP từ discovery/configuration:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import okhttp3.ConnectionPool;
import okhttp3.Dns;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public final class OkHttpDnsExample {
    static final class DynamicDns implements Dns {
        private final AtomicReference<List<InetAddress>> addresses;

        DynamicDns(List<InetAddress> initial) {
            addresses = new AtomicReference<>(List.copyOf(initial));
        }

        void replace(List<InetAddress> updated) {
            addresses.set(List.copyOf(updated));
        }

        @Override
        public List<InetAddress> lookup(String hostname)
                throws UnknownHostException {
            if ("inventory.example".equals(hostname)) {
                List<InetAddress> current = addresses.get();
                if (current.isEmpty()) {
                    throw new UnknownHostException(hostname);
                }
                return current;
            }
            return Dns.SYSTEM.lookup(hostname);
        }
    }

    static OkHttpClient makeClient(DynamicDns dns) {
        return new OkHttpClient.Builder()
                .dns(dns)
                .connectionPool(
                        new ConnectionPool(20, 2, TimeUnit.MINUTES))
                .connectTimeout(2, TimeUnit.SECONDS)
                .readTimeout(5, TimeUnit.SECONDS)
                .callTimeout(8, TimeUnit.SECONDS)
                .build();
    }
}
```

**Cấu hình trên là minh họa kiến trúc**, chưa chạy được đến endpoint thật vì chưa khởi tạo địa chỉ/dịch vụ. Trong production, một custom resolver cần chú ý: đồng bộ cập nhật, TTL chính sách, địa chỉ A/AAAA, DNS failure, bảo mật/allowlist, thứ tự địa chỉ và kiểm tra certificate/TLS. Không nên cập nhật danh sách IP từ nguồn không đáng tin cậy rồi dùng làm đường vòng qua kiểm soát mạng (SSRF/DNS rebinding).

Cách hiểu hành vi:

1. Khi **không có** connection phù hợp, OkHttp có thể gọi `dns.lookup("inventory.example")` để chọn các địa chỉ.
2. Khi đang có keep-alive connection phù hợp, OkHttp có thể dùng lại **socket tới IP cũ**, không gọi `lookup`.
3. Gọi `dynamicDns.replace(newAddresses)` chỉ ảnh hưởng tới các **lượt lookup về sau**.
4. `client.connectionPool().evictAll()` yêu cầu loại bỏ các connection **idle** đang có; không được coi là cơ chế cắt ngay connection đang **active** hoặc hủy HTTP/2 stream đang chạy.
5. Sau khi idle connection cũ bị loại và cần connection mới, resolver **có cơ hội** trả IP mới; hành vi còn phụ thuộc HTTP client policy và proxy.
6. Với `client.newBuilder()`, chú ý builder copy có thể **chia sẻ connection pool/dispatcher** với client gốc. Nếu muốn pool tách biệt thực sự, phải tạo cấu hình có pool riêng và quản lý lifecycle tương ứng.

`ConnectionPool(20, 2, TimeUnit.MINUTES)` trong OkHttp mô tả tối đa **20 idle connections được giữ trong pool** và idle keep-alive 2 phút; **không phải giới hạn cứng 20 connection đang chạy**. Dùng `Dispatcher`/concurrency controls nếu cần giới hạn số HTTP Call đang thực hiện, đặc biệt với tải cao.

### Sửa DNS ở đúng nơi, không sửa mỗi URL request

`Request.url()` vẫn nên dùng hostname `inventory.example` để HTTP Host/SNI/TLS validation đúng. Custom `Dns` ánh xạ hostname sang địa chỉ kết nối; đổi URI thành IP có thể đổi origin và phá tính đúng đắn của certificate/routing. Nếu phía trước có explicit HTTP proxy, DNS của origin có thể được giải ở proxy thay vì bởi custom Dns; cần xác định tuyến thực tế trước khi kết luận interceptor DNS của ứng dụng không hoạt động.

## 7. Apache HttpClient 5: DNS resolver, route và tuổi connection

Với **Apache HttpClient 5 Classic**, `PoolingHttpClientConnectionManager` quản lý một pool connection theo route, hỗ trợ giới hạn tổng và per-route, TTL và validation/idle cleanup theo cấu hình. DNS lookup thường xuất hiện khi transport cần **mở connection mới**; socket đã được cấp cho route phù hợp có thể tiếp tục tồn tại sau khi bản ghi DNS thay đổi.

Ví dụ Java dùng HttpClient 5.x:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class ApachePoolingExample {
    static CloseableHttpClient newClient() {
        PoolingHttpClientConnectionManager manager =
                new PoolingHttpClientConnectionManager();

        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(20);

        manager.setDefaultConnectionConfig(ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setTimeToLive(TimeValue.ofMinutes(3))
                .setValidateAfterInactivity(TimeValue.ofSeconds(5))
                .build());

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }
}
```

Đoạn mã đặt **connection TTL khoảng 3 phút**, đồng thời dọn các idle/expired connections theo cơ chế của client; đây là các giá trị **minh họa**, không phải khuyến nghị mặc định. Giới hạn TTL làm giảm khả năng giữ connection cũ quá lâu, nhưng vẫn **không buộc** một connection đang leased/in-flight lập tức bị hủy đúng lúc TTL hết. Không dùng TTL ngắn một cách cực đoan vì nó tăng TCP/TLS handshakes và có thể gây tải tới DNS/upstream.

Các thời hạn có vai trò khác nhau:

| Cấu hình | Giới hạn điều gì? | Không làm được điều gì? |
| --- | --- | --- |
| `ConnectionConfig.setTimeToLive(...)` | Tuổi connection theo policy của manager | Không thay DNS cache tại JVM/OS |
| `setValidateAfterInactivity(...)` | Điều kiện kiểm tra kết nối idle trước reuse | Không bảo đảm server không đóng socket ngay sau kiểm tra |
| `evictIdleConnections(...)` | Loại connection idle vượt ngưỡng | Không hủy an toàn mọi request đang sử dụng connection |
| `setMaxTotal(...)` | Trần tổng connection của pool khi policy áp dụng giới hạn chặt | Không kiểm soát DNS TTL |
| `setDefaultMaxPerRoute(...)` | Trần connection mỗi route | Không bảo đảm route chuyển sang IP mới khi DNS đổi |
| `setConnectionRequestTimeout(...)` | Thời gian chờ thuê connection | Không phải DNS/connect timeout |
| `setConnectTimeout(...)` | Bước kết nối mới | Không áp dụng cho request reuse socket đã mở |

Apache HttpClient 5 còn cho phép sử dụng DNS resolver do người dùng cung cấp ở tầng connection manager/transport theo API của phiên bản cụ thể. Custom resolver có thể cần khi tích hợp service discovery, split-horizon DNS hoặc test, nhưng phải đi kèm chính sách bảo mật và không làm thay đổi HTTP origin/TLS identity. **Chỉ đổi DnsResolver mà không điều chỉnh connection lifetime không làm mất các socket đã kết nối tới IP cũ.**

Trong ứng dụng Spring `RestClient` hoặc `RestTemplate` sử dụng `HttpComponentsClientHttpRequestFactory`, chính manager Apache bên dưới quyết định pooling/connection TTL, không phải chính RestClient/RestTemplate. Nếu request factory thực tế đang dùng JDK hoặc transport khác, cấu hình Apache manager sẽ không có tác dụng.

### Cẩn thận proxy và route khác hostname

`HttpRoute` trong Apache có thể bao gồm proxy, tunnel, target host, transport layering. Một route qua proxy không đồng nghĩa một connection trực tiếp tới IP của target. Proxy có thể đảm nhiệm DNS lookup của origin. Khi log đang quan sát socket tới IP của proxy, bạn không thể từ đó kết luận origin đã chuyển hay chưa.

## 8. Reactor Netty và Spring `WebClient`: resolver có thể cache riêng

Một `WebClient` dùng Reactor Netty thường sử dụng DNS resolver của Netty, có thể khác với chính sách `InetAddress` của JVM. Reactor Netty cung cấp các thiết lập DNS cache TTL cho resolver khi tạo `HttpClient` (API cụ thể tùy phiên bản).

Ví dụ minh họa cho các phiên bản Reactor Netty có hỗ trợ `NameResolverSpec` tương ứng:

```java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory-http")
        .maxConnections(60)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .maxLifeTime(Duration.ofMinutes(3))
        .build();

HttpClient httpClient = HttpClient.create(provider)
        .resolver(spec -> spec
                .cacheMinTimeToLive(Duration.ofSeconds(1))
                .cacheMaxTimeToLive(Duration.ofSeconds(30))
                .cacheNegativeTimeToLive(Duration.ofSeconds(5)))
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

Trong cấu hình này:

- `cacheMinTimeToLive` và `cacheMaxTimeToLive` **ràng buộc TTL cache của resolver** theo semantics Netty, không làm thay đổi TTL bản ghi authoritative DNS.
- `cacheNegativeTimeToLive` liên quan caching của lookup thất bại; đặt quá dài có thể duy trì lỗi `UnknownHostException` sau khi record được sửa.
- `maxIdleTime` và `maxLifeTime` là **policy của connection pool**, không phải DNS TTL.
- `responseTimeout` kiểm soát một khía cạnh chờ response tại transport, không phải tổng deadline của một logical operation có retry.
- Khi pool có connection còn dùng được, request có thể reuse socket cũ và **không hề truy vấn resolver**.

Có thể lựa chọn một DNS client/connector hoặc dùng custom resolver khác theo môi trường. Không mặc định `networkaddress.cache.ttl` trong `java.security` sẽ điều chỉnh resolver native của Reactor Netty. Cần xem chính xác `ClientHttpConnector` mà `WebClient` đang dùng: Reactor Netty, Jetty hay transport khác có hành vi khác nhau.

**HTTP/2 lưu ý đặc biệt:** một connection duy nhất có thể phục vụ nhiều stream. Việc đổi DNS hoặc tăng trần connection không tự khiến các stream đang hoạt động chuyển sang địa chỉ mới. Đóng kết nối đang mang request sống có thể làm fail nhiều stream; dùng draining có kiểm soát và kiểm thử cancellation/retry phù hợp.

## 9. Khi DNS không quyết định đích thật: load balancer, Kubernetes và service mesh

Không phải mọi hệ thống dùng DNS để luân chuyển trực tiếp giữa các backend IP. Nếu ứng dụng gọi một **virtual IP (VIP)** của load balancer, DNS có thể luôn trả một địa chỉ ổn định, còn backend thực phía sau có thể đổi hoàn toàn mà HTTP client không thấy. Trong Kubernetes, sự khác biệt giữa một Service có ClusterIP và headless Service cũng quan trọng:

| Kiến trúc | DNS thường trả gì? | Điều quyết định backend được chọn |
| --- | --- | --- |
| Service trỏ đến một reverse proxy/LB | Địa chỉ proxy/LB | LB chọn và quản lý backend |
| Kubernetes Service kiểu ClusterIP | Thường địa chỉ ảo của Service | kube-proxy/eBPF/dataplane điều phối endpoints |
| Kubernetes headless Service | Địa chỉ endpoint/pod theo DNS | Client resolver và connection selection tham gia trực tiếp |
| Service discovery tích hợp client | Danh sách instance qua registry | Discovery + load balancing do client/service layer thực hiện |
| HTTP proxy / service mesh sidecar | Có thể chỉ thấy socket tới proxy | Proxy có thể phân giải origin và quản lý connection tới backend |
| External DNS / IP failover | Một hoặc nhiều địa chỉ public/private | Resolver/connection pool cùng cơ chế routing phía mạng |

Các hàng trên là mô hình phổ biến, có ngoại lệ tùy CNI, proxy mode, service mesh và cấu hình DNS. **Không dùng một script `nslookup` rồi kết luận request thực sự tới đúng pod**: đối với ClusterIP, DNS không biểu diễn trực tiếp backend pod; đối với proxy, IP mà client kết nối có thể là proxy.

### Đặc điểm của kết nối tồn tại lâu trong rollout

- **L4 connection stickiness:** một TCP connection tới VIP có thể bị gắn với một backend cho đến khi socket đóng. Đổi danh sách endpoints không nhất thiết di chuyển connection ấy.
- **HTTP/1.1 keep-alive:** request liên tiếp trên cùng connection có thể tiếp tục vào backend cũ.
- **HTTP/2 multiplexing:** nhiều request đồng thời có thể chia sẻ connection đã được chọn, kể cả khi backend mới đã sẵn sàng.
- **Draining:** proxy/backend cũ nên ngừng nhận kết nối mới hoặc gửi tín hiệu đóng phù hợp, hoàn thành request in-flight trong ngân sách cho phép.
- **Graceful termination:** readiness, preStop hook, termination grace period và LB drain delay phải được phối hợp; gỡ pod khỏi endpoint list không tự hủy mọi socket theo hướng an toàn.

Vì thế ở những hệ thống Kubernetes dùng **ClusterIP ổn định**, việc chỉnh Java DNS TTL có thể **không giải quyết** vấn đề stickiness tới backend cũ. Cần kiểm tra connection routing và drain behavior ở tầng L4/L7.

### Đừng dùng DNS để thay thế health checking

DNS có thể trả nhiều A/AAAA records. Không phải resolver/client nào cũng hiểu từng IP có còn healthy; thứ tự danh sách có thể ảnh hưởng lựa chọn địa chỉ, retry và IPv4/IPv6 fallback. Khi yêu cầu failover nhanh, thường cần load balancer có health check hoặc service discovery cập nhật trạng thái, thay vì chỉ trông chờ DNS TTL rất ngắn.


## 10. Chẩn đoán “DNS đã đổi nhưng client vẫn đến IP cũ”

Đừng xóa DNS cache hoặc restart ứng dụng trước khi biết request đang **reuse socket cũ** hay **tạo socket mới tới IP cũ**. Hai nguyên nhân đòi hai biện pháp khác nhau.

```mermaid
flowchart TD
    A["Quan sát traffic vẫn tới đích cũ"] --> B{"Có mở TCP connection mới?"}
    B -->|Không| C["Kiểm tra pool, idle, tuổi socket, HTTP/2, draining"]
    B -->|Có| D["Xác định resolver thực của client"]
    D --> E{"Resolver trả địa chỉ cũ?"}
    E -->|Có| F["Kiểm tra JVM/Netty/OS/recursive DNS cache và TTL"]
    E -->|Không| G["Kiểm tra proxy, LB, địa chỉ được chọn và routing"]
    C --> H["Đổi connection lifetime và drain policy"]
    F --> I["Đổi policy TTL/cache ở đúng tầng"]
    G --> J["Sửa route/proxy/LB tương ứng"]
    H --> K["Fault test và đo endpoint cuối"]
    I --> K
    J --> K
```

| Câu hỏi | Dữ liệu quan sát hữu ích | Tránh kết luận vội |
| --- | --- | --- |
| Request đi đến hostname nào? | Scheme, host, port, URI template | Không log query token hoặc PII |
| DNS authoritative đã đổi lúc nào? | A/AAAA, CNAME, TTL, thời điểm update | Không mặc định mọi cache hết hạn cùng lúc |
| Resolver trong ứng dụng trả gì? | Danh sách IP và thời điểm lookup, lỗi NXDOMAIN | `nslookup` khác cache JVM/Netty |
| Có tạo connection mới? | Connect events, tuổi socket, active/idle pool, peer IP | Không dùng số HTTP Call thay số socket |
| Có proxy/service mesh? | Socket peer, SNI, Host, proxy/LB routing | Peer IP có thể chỉ là proxy/VIP |
| Còn HTTP/2 stream hoặc request in-flight? | Active streams, body chưa close, drain state | Không kill socket đang xử lý tác vụ ghi |
| Backend cũ khỏe không? | Health, access log, active requests, disconnect reason | Một timeout chưa chứng minh DNS stale |
| Lỗi ở giai đoạn nào? | DNS, connect, TLS, write, wait response, body read | Không gộp mọi failure thành “DNS lỗi” |

OkHttp `EventListener` có sự kiện DNS/connect/connection acquisition; Apache HttpClient 5 có thống kê pool và khả năng instrumentation ở tầng transport; Reactor Netty có metrics/logging phù hợp. Kết hợp thông tin HTTP client với log của **proxy và backend** nếu cần phân biệt VIP với đích thật. Không ghi raw request URL chứa token hoặc dùng operation ID làm nhãn metric vì cardinality cao.

### Ba trường hợp khác nhau

- **DNS mới, socket cũ:** Resolver đã trả IP B, nhưng request vẫn tới A qua keep-alive connection. Cần kiểm tra connection lifetime, drain và HTTP/2.
- **Socket mới, DNS cũ:** Client mở connection mới tới A vì cache của JVM/Netty/OS/recursive resolver vẫn trả A. Cần tìm đúng tầng cache để điều chỉnh.
- **Socket tới VIP không đổi:** DNS và peer IP ổn định, nhưng backend đằng sau LB thay đổi. Cần chẩn đoán L4/L7 connection stickiness, không chỉ chỉnh JVM DNS TTL.

## 11. Rollout và draining an toàn khi đổi địa chỉ

DNS update chỉ điều chỉnh nơi **một số kết nối mới** sẽ tới; nó không tự di chuyển giao dịch đang chạy. Kế hoạch thay đổi IP an toàn phải xét cache, connection tồn tại lâu và khả năng giữ backend cũ sống đủ lâu để hoàn tất request.

1. **Đo trạng thái trước rollout:** DNS TTL hiệu lực, connection lifetime, idle timeout, request p99 duration, HTTP/2, số stream đang chạy, proxy/LB drain duration.
2. **Giảm DNS TTL sớm nếu có nhu cầu:** thực hiện trước thay đổi ít nhất đủ để các resolver còn giữ TTL cũ có cơ hội làm mới. Giảm TTL **cùng lúc** đổi IP không ép answer cũ hết hạn ngay.
3. **Chuẩn bị đích mới:** capacity, health/readiness, TLS certificate, SNI, auth, network policy và tương thích giao thức.
4. **Cập nhật DNS, registry hoặc LB:** chuyển traffic mới theo thiết kế; không ngắt backend cũ ngay.
5. **Draining backend cũ:** ngừng nhận công việc mới nếu có thể, xử lý request đang chạy, đóng keep-alive/HTTP2 connection có kiểm soát.
6. **Quan sát hội tụ:** đo tỉ lệ connection mới tới backend mới, số active requests còn ở backend cũ, error/connect-reset rates.
7. **Gỡ backend cũ khi đủ điều kiện:** quyết định dựa trên các metric và thời gian hết hạn vận hành, không chỉ theo một TTL.
8. **Xác minh sau rollout:** latency, retry amplification, socket churn, business outcomes và khả năng rollback.

### Vì sao chỉ đợi DNS TTL là chưa đủ?

Giả sử authoritative DNS TTL là 30 giây nhưng một connection có thể sống 5 phút và một request đang chạy tới 45 giây. Khi TTL DNS hết, connection cũ **vẫn có thể** được reuse. Nếu backend cũ bị tắt ngay sau 30 giây, các request đó có thể lỗi. Ngược lại, đặt TTL connection còn 5 giây có thể gây quá nhiều TCP/TLS handshakes và truy vấn DNS.

Không có một công thức an toàn kiểu `drain_time = DNS_TTL`. Độ dài drain phải dựa trên **thời gian sống thực của connection, request in-flight, proxy/LB policy và tín hiệu từ backend**. Một ứng dụng có kết nối rất dài cần cả server-side graceful close và client-side connection lifecycle hợp lý.

### Giữ connection dài không tự nó là một lỗi

Pooling giảm handshake, CPU, latency và connection churn. Mục tiêu là giữ connection đủ lâu để có lợi nhưng không tồn tại không kiểm soát trong đợt thay đổi endpoint. Một service cần cutover nhanh có thể đòi max life thấp hơn và draining chặt hơn service có endpoint ổn định; phải đo trade-off.

## 12. Đổi IP, connection reset và retry an toàn

Khi backend cũ được gỡ, client có thể thấy EOF, connection reset, TLS handshake failure, connect timeout hoặc HTTP 503. Không được gộp tất cả thành lỗi DNS và tự retry mọi request. Đặc biệt, **request đã gửi** có thể được xử lý ở backend cũ trước khi client mất response.

| Quan sát | Có thể suy luận gì? | Chính sách tham khảo |
| --- | --- | --- |
| DNS lookup fail trước attempt đầu tiên | Attempt đó chưa xác định được đích | Retry theo deadline và DNS recovery policy |
| TCP connect refused trước khi gửi request | Attempt mới chưa gửi bytes đến server mục tiêu | Có thể thử địa chỉ khác khi phù hợp |
| Reuse socket cũ bị reset trong lúc ghi body | Server có thể nhận một phần/toàn bộ body | Không phát lại POST không idempotent một cách mù quáng |
| Read timeout sau POST | **Kết quả nghiệp vụ có thể UNKNOWN** | Idempotency key, operation ID và status lookup |
| HTTP 503 từ backend cũ | Có HTTP error response, nhưng side effect vẫn phụ thuộc contract | Xem `Retry-After`, budget và method |
| HTTP 200 headers nhưng body bị cắt | HTTP response có status, body chưa đầy đủ | Không tự công bố decode/business success |

Khi có retry, cần phân biệt **logical operation** với mỗi HTTP attempt. Một logical operation có thể đã có attempt hoàn tất ở backend A, trong khi attempt sau cùng fail ở backend B. Lỗi của attempt cuối không thể xóa lịch sử thành công có thể có ở attempt đầu.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Backend A đang drain
    participant DB as Shared database
    participant B as Backend B
    C->>A: POST /charges với Idempotency-Key op-42
    A->>DB: Commit charge
    DB-->>A: Đã commit
    A--xC: Response bị mất khi disconnect
    Note over C: UNKNOWN, giữ operation ID ban đầu
    C->>B: GET /operations/op-42
    B-->>C: SUCCEEDED + chargeId
    Note over C: Xác nhận thành công, không tạo khoản thu trùng
```

Nếu retry sang B, **A và B phải chia sẻ/truy cập trạng thái idempotency**, không được chỉ lưu key trong RAM một instance. Client tự gắn header `Idempotency-Key` không tạo bảo đảm dedup nếu server không triển khai cơ chế nhất quán.

### Đề phòng retry storm

Khi nhiều client đồng loạt mất socket cũ, các attempts có thể dồn lên DNS resolver, proxy và backend mới. Cần retry budget, exponential backoff + jitter, giới hạn concurrency/queue, health-aware routing và đo **số HTTP attempts / logical operation**. Với POST/PATCH có side effect, đối soát và idempotency quan trọng hơn cố tăng số lần thử.


## 13. Negative DNS cache, A/AAAA và bảo mật khi đổi IP

### Negative caching khiến dịch vụ đã hồi phục vẫn không được tìm thấy

Một tên miền mới có thể trả `NXDOMAIN` lúc bắt đầu rollout. Sau vài giây, bản ghi được bổ sung, nhưng resolver vẫn có thể giữ **negative answer** cho đến khi chính sách negative TTL hết hiệu lực.

```text
10:00:00 service.example chưa có bản ghi phù hợp
10:00:01 Lookup -> NXDOMAIN, kết quả lỗi có thể được cache
10:00:10 DNS được sửa, bản ghi A xuất hiện
10:00:11 Client có thể vẫn nhận negative cache
10:00:20 Cache tương ứng hết hạn -> lookup tiếp theo có thể thấy IP mới
```

Các thời điểm minh họa, **không phải TTL cố định** của JVM hay Netty. `networkaddress.cache.negative.ttl` ảnh hưởng chính sách cache kết quả thất bại của `InetAddress`, còn Reactor Netty resolver có cấu hình `cacheNegativeTimeToLive` riêng. Không phải mọi lỗi DNS đều giống nhau: NXDOMAIN, SERVFAIL và timeout có nguyên nhân và chính sách caching khác nhau; cần phân loại kết quả thật.

Đặt negative TTL quá dài làm tăng thời gian phục hồi sau khi service mới xuất hiện. Đặt mọi cache về 0 làm tăng số lượng query, đặc biệt khi hàng nghìn instance cùng retry. Chọn theo tải, SLA discovery, khả năng của DNS service và số lượng client.

### Một hostname có thể có IPv4 lẫn IPv6

```text
inventory.example. A     192.0.2.20
inventory.example. AAAA  2001:db8::20
```

Một DNS response thành công không bảo đảm cả hai địa chỉ có mạng khỏe. HTTP client có thể thử lần lượt hoặc dùng thuật toán kết nối/fallback theo phiên bản. Khi IPv6 bị chặn nhưng AAAA vẫn tồn tại, một số kết nối có thể chậm hoặc timeout dù A record khỏe. Kiểm tra **cả A và AAAA**, thứ tự địa chỉ, connect latency và đích thực tế, không chỉ xem một kết quả `nslookup`.

### DNS rebinding và HTTPS identity

Nếu hostname/base URL đến từ người dùng hoặc tenant, DNS có thể chuyển từ public IP sang loopback, private address hoặc metadata service giữa các lần lookup. Để chống **SSRF/DNS rebinding**, cần validate đích theo chính sách ngay tại tầng sử dụng địa chỉ kết nối, đồng thời áp egress firewall/network policy phù hợp; allowlist hostname lúc nhập dữ liệu **chưa đủ** trong mọi kiến trúc.

Không tắt `TLS hostname verification`, thay `Host` tùy tiện hoặc gắn IP trực tiếp vào HTTPS URL chỉ để ép traffic đi nhanh tới backend mới. TLS SNI, certificate verification và virtual-host routing dựa vào danh tính hostname và không được bỏ qua.

## 14. Kiểm thử DNS cache và connection reuse bằng server cục bộ

Một test tốt phải **tách ba giả thuyết**:

1. Khi một connection còn dùng được, request sau có cần gọi resolver lại hay không?
2. Sau khi loại connection idle, lần mở socket mới có gọi resolver hay không?
3. Nếu resolver trả IP mới, request thực sự có chuyển đến backend mới không?

Hai câu đầu có thể kiểm thử bằng một server localhost và fake DNS. Câu thứ ba cần một môi trường có **hai IP/endpoint khác nhau dưới cùng hostname/port** hoặc một proxy/router điều khiển được, vì việc thay IP phải là thay đích mạng thật sự.

### JUnit + MockWebServer + custom OkHttp Dns

Ví dụ Java, JUnit Jupiter, OkHttp 4.12.x và MockWebServer 4.12.x:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.ConnectionPool;
import okhttp3.Dns;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class DnsAndPoolReuseTest {

    @Test
    void idleSocketReuseCanSkipDnsLookup() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse().setBody("one"));
            server.enqueue(new MockResponse().setBody("two"));
            server.enqueue(new MockResponse().setBody("three"));
            server.start();

            AtomicInteger lookupCount = new AtomicInteger();

            Dns fakeDns = hostname -> {
                if ("inventory.test".equals(hostname)) {
                    lookupCount.incrementAndGet();
                    return List.of(InetAddress.getByAddress(
                            new byte[] {127, 0, 0, 1}));
                }
                return Dns.SYSTEM.lookup(hostname);
            };

            OkHttpClient client = new OkHttpClient.Builder()
                    .dns(fakeDns)
                    .connectionPool(
                            new ConnectionPool(5, 1, TimeUnit.MINUTES))
                    .retryOnConnectionFailure(false)
                    .build();

            String origin = "http://inventory.test:"
                    + server.getPort();
            for (int i = 0; i < 2; i++) {
                Request request = new Request.Builder()
                        .url(origin + "/stock")
                        .get()
                        .build();

                try (Response response =
                        client.newCall(request).execute()) {
                    assertEquals(200, response.code());
                    assertNotNull(response.body());
                    response.body().string(); // Tiêu thụ body và close.
                }
            }

            // Trong môi trường test keep-alive ổn định,
            // request thứ hai reuse socket, không cần DNS lần hai.
            assertEquals(1, lookupCount.get());

            // evictAll() loại connection IDLE, không hủy active call.
            client.connectionPool().evictAll();

            Request third = new Request.Builder()
                    .url(origin + "/stock")
                    .get()
                    .build();
            try (Response response = client.newCall(third).execute()) {
                assertEquals(200, response.code());
                assertNotNull(response.body());
                response.body().string();
            }

            assertEquals(2, lookupCount.get());
            assertEquals(3, server.getRequestCount());
        }
    }
}
```

Test có **một** địa chỉ localhost nhưng sử dụng hostname `inventory.test` để chứng minh lookup được gọi khi cần kết nối. Sau hai request đã tiêu thụ/đóng response body, connection có thể trở lại pool; ở test controlled này, kỳ vọng request hai reuse socket và lookup count vẫn là 1. `evictAll()` loại socket idle nên lần ba cần mở socket mới, lookup count tăng lên 2.

Hành vi reuse phụ thuộc server keep-alive và phiên bản client; nếu test không ổn định, dùng kiểm soát protocol/connection events để khẳng định socket còn mở và đã quay về pool trước khi assert. Không áp kết luận **“cứ 2 request luôn 1 DNS lookup”** cho traffic production.

### Kiểm thử đổi IP thật sự

Một test end-to-end khác cần hai test endpoints A và B có thể được truy cập dưới **cùng hostname và port** thông qua DNS giả lập, IP alias phù hợp hoặc router/proxy kiểm soát được:

1. Fake resolver ban đầu trả IP A, gửi request, xác nhận log Backend A.
2. Thay resolver trả IP B nhưng **giữ socket tới A** sống; request tiếp theo có thể vẫn vào A vì pool reuse.
3. Đóng/evict **idle** connection của route trong một thời điểm không có request in-flight.
4. Gửi request mới, xác nhận resolver trả B và request tới Backend B.
5. Tiếp tục mô phỏng backend A bị ngắt giữa response; xác minh lỗi được phân loại, không công bố success khi body chưa đầy đủ.
6. Nếu thử HTTPS, giữ hostname/certificate/SNI đúng; không vô hiệu hóa TLS verification để làm test “chạy xanh”.

Không giả định mọi máy có địa chỉ `127.0.0.2` sẵn và hoạt động như nhau. Có thể dùng container network hoặc proxy thử nghiệm có định tuyến kiểm soát để tránh test phụ thuộc OS.

### Test JVM negative cache cần tiến trình riêng

Để thử `networkaddress.cache.ttl` và `networkaddress.cache.negative.ttl`, khởi động **JVM process độc lập**, đặt security properties **trước lần lookup đầu tiên**, rồi dùng một DNS test server kiểm soát được để chuyển từ NXDOMAIN sang bản ghi hợp lệ. Không cố thay property trong cùng JVM sau khi cache đã được khởi tạo rồi suy diễn kết quả.

### Ma trận fault injection

| Test | Điều phải xác minh |
| --- | --- |
| DNS TTL hết nhưng connection còn active | Request có thể tiếp tục qua connection cũ; không bắt buộc lookup |
| Connection idle bị evict | Lần tạo socket mới dùng resolver theo policy |
| DNS answer đổi IP | Connection mới hội tụ tới IP mới, connection cũ xử lý theo drain |
| NXDOMAIN rồi record xuất hiện | Negative cache hết hạn đúng dự kiến |
| Resolver trả A/AAAA, một đường mạng lỗi | Fallback/connect timeouts có giới hạn |
| Server cũ đóng idle socket | Client phát hiện và khôi phục hợp lý, không treo vô hạn |
| HTTP/2 có nhiều stream | Draining không cắt hàng loạt stream chưa xử lý |
| Proxy/LB đổi target nhưng VIP không đổi | Quan sát backend thực, không đổ lỗi DNS |
| Server commit POST rồi mất response | Operation UNKNOWN và được đối soát bằng ID |
| Nhiều client reconnect cùng lúc | Không gây retry storm, DNS overload hoặc cạn connection |
| Proxy/TLS certificate thay đổi | SNI và hostname verification vẫn đúng |
| Response body chưa close | Không rò rỉ connection khi thay endpoint |

## 15. Bài tập tình huống: chuyển hệ thống Inventory sang cụm mới

Giả sử một hệ thống xử lý 800 request/giây tới `inventory.example`. Hiện tại:

- DNS trả IP A với TTL `30 giây`.
- HTTP client sử dụng keep-alive, connection max lifetime `10 phút` hoặc không đặt trần tuổi rõ ràng.
- Mỗi request mất trung bình 50 ms, nhưng có các request kéo dài 8–15 giây.
- Backend A cần được thay thế bởi Backend B, và toàn bộ instance client không thể restart cùng lúc.
- Ứng dụng cũng thực hiện POST xác nhận xuất kho, có khả năng tạo side effect.

### Vì sao đổi TTL về 5 giây chưa đủ?

Vì sau khi client đã mở socket tới A, các request có thể reuse nó mà không cần phân giải lại. TTL bằng 5 giây chỉ tác động tới những lần lookup trong tương lai, còn recursive resolver/JVM/Netty cache có thể đang giữ answer cũ theo chính sách riêng. Nếu B là backend đằng sau cùng một VIP, DNS TTL thậm chí không phải cơ chế chuyển backend chính.

### Đề xuất thực hành

1. Xác định client/transport/resolver thực tế và topology: DNS trực tiếp, proxy, VIP hay Kubernetes Service.
2. Đo DNS lookup events, connection reuse, socket age, requests in-flight và HTTP/2 streams.
3. Định cấu hình TTL cache theo yêu cầu hội tụ, nhưng tránh zero TTL không cần thiết.
4. Định connection maximum lifetime và idle cleanup phù hợp với mục tiêu chuyển đổi, kiểm thử overhead handshake.
5. Deploy B với health/TLS/auth đầy đủ rồi cập nhật DNS/discovery/LB.
6. Cho A draining đủ lâu theo các request đang chạy và connection thực sự tồn tại, không chỉ theo DNS TTL.
7. Với GET inventory, retry có backoff/jitter và budget có thể phù hợp; với POST xuất kho, cần idempotency key và status lookup.
8. Giám sát tỷ lệ kết nối mới tới B, request còn lại ở A, connect/reset errors, retry attempts và p99 latency.
9. Chỉ gỡ A sau khi có bằng chứng traffic đã hội tụ và tiến trình xử lý dở có phương án an toàn.

### Câu hỏi tự kiểm tra

1. DNS TTL 30 giây có buộc một socket HTTP/2 đang hoạt động phải đóng sau 30 giây không?
2. Vì sao `nslookup` đã trả IP mới nhưng Java client vẫn gọi IP cũ?
3. Thay `networkaddress.cache.ttl` có luôn ảnh hưởng tới Reactor Netty native resolver không?
4. Trong OkHttp, `connectionPool().evictAll()` có bảo đảm mọi active Call đều chuyển sang IP mới ngay không?
5. Trong Apache HttpClient 5, TTL connection và timeout chờ thuê connection khác nhau như thế nào?
6. Trong Kubernetes ClusterIP, DNS record có nhất thiết liệt kê IP các pod không?
7. Một lỗi read timeout sau POST xác nhận xuất kho có đủ cơ sở để retry với một idempotency key mới không?
8. Vì sao negative DNS cache có thể khiến ứng dụng tiếp tục báo `UnknownHostException` sau khi record đã được tạo?
9. Vì sao cần test cả A và AAAA khi failover?
10. Điều kiện an toàn để gỡ backend A sau rollout là gì?

**Gợi ý trả lời:** (1) Không. (2) Socket cũ hoặc cache ở một tầng khác. (3) Không. (4) Không, chỉ evict idle connection. (5) Tuổi socket khác thời gian request đợi connection. (6) Thường không; ClusterIP là VIP. (7) Không; kết quả có thể UNKNOWN. (8) Resolver giữ negative answer theo TTL. (9) IPv4/IPv6 có đường mạng/fallback khác nhau. (10) Đã kiểm chứng hội tụ và không còn request cần được hoàn tất trên A hoặc đã có kế hoạch drain/rollback an toàn.

## 16. Checklist triển khai và tài liệu tham khảo

- [ ] Hiểu khác biệt **DNS cache**, **connection pool**, **route**, **idle timeout**, **connection TTL** và **response timeout**.
- [ ] Xác định resolver thực tế: JVM `InetAddress`, Reactor Netty, custom OkHttp Dns, proxy hay service mesh.
- [ ] Không mặc định security property `networkaddress.cache.ttl` điều khiển mọi HTTP client.
- [ ] Không xem `nslookup` hoặc authoritative DNS answer là bằng chứng application đã chuyển connection.
- [ ] Cấu hình DNS positive/negative TTL phù hợp, xét cache tại resolver trung gian.
- [ ] Cấu hình connection lifecycle và graceful draining, không chỉ giảm DNS TTL.
- [ ] Xem xét HTTP/1.1 keep-alive, HTTP/2 multiplexing và connection pooling theo route.
- [ ] Trước thay đổi, chuẩn bị backend mới, TLS/SNI, authentication và health checks.
- [ ] Trong rollout, quan sát các connection mới và request còn chạy trên backend cũ.
- [ ] Với LB/Kubernetes ClusterIP, kiểm tra routing và connection stickiness bên dưới VIP.
- [ ] Không thay HTTPS hostname bằng IP hoặc tắt hostname verification.
- [ ] Chống SSRF/DNS rebinding nếu hostname hoặc IP có nguồn gốc không tin cậy.
- [ ] Có timeout, bounded retries, backoff/jitter và concurrency limit cho reconnect surge.
- [ ] Với POST/PATCH có side effect, giữ operation ID/idempotency key và đối soát kết quả UNKNOWN.
- [ ] Test DNS change, idle eviction, negative cache, proxy, IPv4/IPv6, connection reset và in-flight requests.
- [ ] Ghi metrics cho lookup, connect, connection age/active/idle, latency, retry và lỗi, không log token/PII.
- [ ] Quản lý lifecycle của HTTP client/connection manager và các resource khi ứng dụng shutdown.

### Tài liệu tham khảo

- [Oracle JDK — Networking Properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/doc-files/net-properties.html) — chính sách cache địa chỉ, positive/negative TTL và các thông số networking của JDK.
- [Java SE — InetAddress](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/InetAddress.html) — hostname lookup và caching.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP client, connection management và lifecycle theo JDK.
- [OkHttp — Connections](https://square.github.io/okhttp/features/connections/) — connection reuse, routes và recovery.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/) — EventListener quan sát DNS, connect và connection.
- [OkHttp — Configuration](https://square.github.io/okhttp/features/configuration/) — Dns, ConnectionPool và timeout.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.5.x/current/tutorial/html/connmgmt.html) — route, connection manager và pooling.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — giới hạn pool, TTL và stats.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — resolver, connection provider và timeouts.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, headless Service và service endpoints.
- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034) — DNS namespace và caching.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035) — DNS resource records và TTL.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308) — negative DNS responses và cache.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737) — các IP ví dụ trong tài liệu.
