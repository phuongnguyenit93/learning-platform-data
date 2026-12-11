# Phân biệt cấu hình kết nối, request và socket

## 1. Tại sao HTTP client cần nhiều lớp cấu hình?

Giả sử dịch vụ Đặt hàng gọi API Tồn kho qua Apache HttpClient 5. Có ba sự cố trông giống nhau khi nhìn từ phía nghiệp vụ:

1. Thread phải **chờ lấy một kết nối từ pool** vì mọi kết nối đang được dùng.
2. Client đã có quyền sử dụng một kết nối nhưng **chưa thiết lập được TCP connection** đến upstream.
3. Kết nối đã hoạt động, request được gửi, nhưng **server không gửi dữ liệu phản hồi đúng thời gian mong đợi**.

Nếu đặt một giá trị `timeout = 3 giây` mà không xác định nó thuộc giai đoạn nào, rất dễ cấu hình sai. Hơn nữa, một TCP connection thường phục vụ nhiều HTTP request trong vòng đời của nó, nên thuộc tính của **kết nối**, của **socket** và của **request** không thể coi là một.

Trong chương **Apache HttpClient 5** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, mục tiêu là thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method, response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử sự cố mạng. Bài này tập trung vào việc trả lời câu hỏi: **Cấu hình nào đặt ở đâu, có hiệu lực trong giai đoạn nào, và điều gì xảy ra khi chúng kết hợp?**

Sau bài học, bạn có thể:

- Phân biệt `ConnectionConfig`, `RequestConfig` và `SocketConfig` của Apache HttpClient 5.
- Giải thích **pool lease timeout**, **connect timeout**, **response timeout** và **socket I/O timeout**.
- Cấu hình `PoolingHttpClientConnectionManager`, tạo `CloseableHttpClient` tái sử dụng và điều chỉnh request riêng.
- Tránh các nhầm lẫn về thời gian chờ toàn chuỗi, stale connection, TTL, retry và TLS.
- Quan sát các số liệu pool và kiểm thử có kiểm soát các tình huống hết kết nối, không thể kết nối, server trả chậm và đọc body bị gián đoạn.

> **Phạm vi phiên bản:** Ví dụ tập trung vào **Apache HttpClient 5.x Classic API**, đặc biệt những API cấu hình hiện diện trong dòng 5.2+. Một số setter đã được chuyển vị trí hoặc thay đổi trạng thái deprecated trong các bản 5.x; khi triển khai, hãy đối chiếu API của **phiên bản đang được dự án khóa**. Apache HttpClient 4.x dùng package và API khác, không sao chép mã 4.x sang 5.x.

## 2. Vòng đời request và vị trí của từng timeout

Một HTTP request sử dụng connection pool có thể đi qua các bước:

```mermaid
flowchart LR
    A["Ứng dụng gọi execute"] --> B["Chờ lease kết nối từ pool"]
    B --> C{"Có kết nối tái sử dụng?"}
    C -->|Không| D["DNS / TCP connect / TLS"]
    C -->|Có| E["Gửi HTTP request"]
    D --> E
    E --> F["Chờ response headers"]
    F --> G["Đọc response body"]
    G --> H["Consume/close response"]
    H --> I["Trả hoặc loại kết nối khỏi pool"]
```

| Giai đoạn | Cấu hình thường liên quan | Giải thích |
| --- | --- | --- |
| Chờ thuê kết nối từ pool | `RequestConfig.connectionRequestTimeout` | Bao lâu một request được chờ khi pool chưa cấp được connection |
| Thiết lập TCP connection mới | `ConnectionConfig.connectTimeout` | Bao lâu được chờ kết nối mới đến endpoint |
| Cài đặt socket | `SocketConfig` và cấu hình socket trong `ConnectionConfig` | Thuộc tính I/O ở mức socket, như timeout đọc và TCP_NODELAY |
| Chờ response sau khi gửi | `RequestConfig.responseTimeout` | Giới hạn chờ response ở tầng request; không mặc nhiên là deadline cho toàn bộ thao tác |
| Đọc/tiêu thụ response | Socket timeout, body handling, giới hạn dữ liệu | Tùy Classic transport, response timeout có thể tác động đến socket I/O; vẫn phải quản lý stream |
| Tái sử dụng hay hết hạn kết nối | `ConnectionConfig.timeToLive`, `validateAfterInactivity`, keep-alive/eviction | Quyết định tính phù hợp của connection qua nhiều request |

**Lưu ý:** bảng trên là mô hình tư duy cho **Classic I/O**, không phải lời bảo đảm tất cả giai đoạn luôn có một đồng hồ timeout độc lập. DNS lookup, TLS handshake, proxy CONNECT, connection reuse, body streaming và HTTP/2 có thể làm thời điểm áp dụng thay đổi. Những timeout không tạo ra một **deadline end-to-end** được tự động truyền qua mọi proxy hoặc retry.

## 3. Bảng phân biệt nhanh ba kiểu cấu hình

| Kiểu | Trả lời câu hỏi | Ví dụ thuộc tính | Thường đặt ở |
| --- | --- | --- | --- |
| **`ConnectionConfig`** | Một **kết nối HTTP** được thiết lập, tồn tại và kiểm tra lại thế nào? | `connectTimeout`, `socketTimeout`, `timeToLive`, `validateAfterInactivity` | `PoolingHttpClientConnectionManagerBuilder.setDefaultConnectionConfig(...)` |
| **`RequestConfig`** | **Lần thực thi request** này nên chờ bao lâu và có chính sách HTTP nào? | `connectionRequestTimeout`, `responseTimeout`, redirect, expect-continue | Default ở `HttpClientBuilder` hoặc cấu hình riêng trên request |
| **`SocketConfig`** | TCP socket có **thuộc tính cấp socket** gì? | `soTimeout`, `tcpNoDelay`, `soKeepAlive`, socket buffer, `soLinger` | `PoolingHttpClientConnectionManagerBuilder.setDefaultSocketConfig(...)` |

Ba lớp cấu hình có thể cùng tồn tại trong một HTTP client. **Không có mâu thuẫn về thiết kế** khi một client có:

- Một `ConnectionConfig` chung cho kết nối tới API đối tác;
- Một `SocketConfig` chung cho socket khi manager tạo kết nối;
- Một `RequestConfig` mặc định, đồng thời request đặc biệt có `RequestConfig` riêng.

Nhưng **không nên đặt timeout ở mọi nơi với các con số ngẫu nhiên**. Cần chính sách và đo lường để giải thích giá trị nào có hiệu lực trong từng tình huống.

## 4. `ConnectionConfig`: chính sách của kết nối

`ConnectionConfig` biểu diễn những đặc tính của connection do manager tạo hoặc quản lý. Trong các bản Apache HttpClient 5.x hiện đại, builder của nó thường có:

| Thuộc tính | Ý nghĩa | Dễ nhầm với |
| --- | --- | --- |
| `setConnectTimeout(Timeout)` | Timeout khi thiết lập kết nối mới | `connectionRequestTimeout`: chỉ là thời gian *chờ pool cấp kết nối* |
| `setSocketTimeout(Timeout)` | Giá trị socket I/O timeout ở mức cấu hình kết nối | `responseTimeout`: cấu hình theo request và có thể chi phối việc chờ response trong Classic |
| `setTimeToLive(TimeValue)` | Tuổi thọ tối đa theo cấu hình cho connection | Keep-alive idle timeout hoặc deadline của request |
| `setValidateAfterInactivity(TimeValue)` | Sau thời gian idle bao lâu thì việc kiểm tra kết nối trước khi tái sử dụng trở nên cần thiết | Ping mọi khoảng thời gian hoặc bảo đảm kết nối luôn sống |

Ví dụ:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(10))
        .build();
```

**Điều không được suy luận:** `connectTimeout(2s)` không có nghĩa *toàn bộ HTTP call* sẽ kết thúc trong hai giây. Request có thể đã chờ trong pool trước khi connect; TLS có thể có chính sách handshake riêng; response có thể đến sau đó nhiều giây.

### 4.1. TTL khác idle timeout

**Time-to-live (TTL)** giới hạn **tuổi của kết nối** tính từ khi tạo, dù kết nối có bận hay nhàn trong khoảng thời gian ấy. Connection manager phải kiểm tra tính đủ điều kiện sử dụng, nhưng một connection đã được thuê có thể cần hoàn thành công việc theo lifecycle của nó; TTL không phải lệnh ngắt ngay một response đang chạy tại đúng thời điểm hết tuổi.

**Idle timeout** nói đến việc đóng những kết nối không dùng trong một khoảng thời gian. Đây là vấn đề khác và thường được quản lý bởi evictor/keep-alive policy hoặc cấu hình riêng. Ví dụ một connection có TTL 5 phút vẫn có thể bị server hoặc load balancer đóng sau 30 giây idle.

### 4.2. validateAfterInactivity không phải health check chủ động

Nếu connection nằm trong pool 15 giây và `validateAfterInactivity` được đặt 10 giây, manager có thể xem xét kiểm tra kết nối trước khi đưa nó vào sử dụng lại theo chính sách/khả năng của implementation. Nó **không** tự phát ping mỗi 10 giây và **không** loại bỏ hoàn toàn tình trạng peer đóng connection ngay sau kiểm tra.

Với kết nối TCP lâu sống, “stale connection” là tình huống bình thường: load balancer, proxy hoặc server có thể đã đóng socket khi client chưa nhận ra. Client phải biết **không coi mọi reset là lỗi nghiệp vụ**, và chỉ retry khi thao tác an toàn.

## 5. `SocketConfig`: thuộc tính I/O ở tầng TCP socket

`SocketConfig` cấu hình hành vi cấp socket. Những lựa chọn thường gặp:

| Thuộc tính | Vai trò | Giới hạn cần nhớ |
| --- | --- | --- |
| `setSoTimeout(Timeout)` | Timeout khi chờ hoạt động đọc dữ liệu từ socket trong Classic I/O | Không phải giới hạn tuyệt đối cho toàn bộ body tải về |
| `setTcpNoDelay(boolean)` | Bật/tắt TCP_NODELAY, liên quan thuật toán Nagle | Không thay đổi hợp đồng HTTP, phải đánh giá theo workload |
| `setSoKeepAlive(boolean)` | Điều khiển tùy chọn TCP keepalive của hệ điều hành | Không phải HTTP keep-alive và không thay thế retry/timeouts |
| `setRcvBufSize(int)`, `setSndBufSize(int)` | Gợi ý kích thước buffer socket | Hệ điều hành có thể điều chỉnh hoặc áp giới hạn |
| `setSoLinger(TimeValue)` | Thiết lập hành vi SO_LINGER khi đóng socket (nếu API/version hỗ trợ) | Không dùng làm timeout xử lý request |

Ví dụ tập trung vào những thuộc tính phổ biến:

```java
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.util.Timeout;

SocketConfig socketConfig = SocketConfig.custom()
        .setSoTimeout(Timeout.ofSeconds(4))
        .setTcpNoDelay(true)
        .setSoKeepAlive(true)
        .build();
```

**`SocketConfig.soTimeout` không có nghĩa socket sẽ tự đóng sau bốn giây kể từ lúc được tạo.** Với socket blocking, một read operation có thể chờ tối đa khoảng thời gian quy định khi chưa nhận được dữ liệu. Một server gửi từng ít byte trước khi mỗi timeout hết hạn có thể giữ một response tồn tại lâu hơn đáng kể. Nếu hệ thống cần **deadline tổng thể 8 giây**, phải có cơ chế kiểm soát toàn chuỗi ngoài socket read timeout.

### 5.1. Vì sao có cả `ConnectionConfig.socketTimeout` và `SocketConfig.soTimeout`?

Hai API điều khiển các khía cạnh gần nhau nhưng xuất phát từ **hai mức cấu hình** khác nhau. `SocketConfig` đưa ra thiết lập cho socket khi manager tạo/chuẩn bị socket; `ConnectionConfig` có thể đặt socket timeout gắn với chính sách quản lý connection; `RequestConfig.responseTimeout` có thể điều chỉnh thời gian chờ response theo **lần thực thi request**.

**Đừng ghi nhớ một quy tắc ưu tiên tuyệt đối áp dụng cho mọi bản 5.x, mọi transport và mọi đoạn lifecycle.** Kết quả thực tế chịu ảnh hưởng phiên bản Apache HttpClient 5, loại connection manager, transport Classic hay Async và khả năng socket timeout được áp dụng lại khi thuê/khi thực thi request.

Trong bài thực hành, đặt giá trị **socket-level và connection-level nhất quán**, sau đó test riêng request override. Nếu bị timeout, quan sát exception, thời điểm thực tế và cả cấu hình của proxy/server để xác định ngưỡng nào đã kích hoạt.

## 6. `RequestConfig`: chính sách của lần thực thi request

`RequestConfig` cấu hình những lựa chọn ở mức **request execution**. Trong bài này, hai trường quan trọng nhất:

| Thuộc tính | Khi nào được kiểm tra? | Ví dụ |
| --- | --- | --- |
| `connectionRequestTimeout` | Khi request muốn **lease** một connection từ connection manager/pool | Pool đã đạt `maxConnPerRoute`, request mới đợi tối đa 1 giây |
| `responseTimeout` | Khi client chờ response ở phần thực thi request | API đối tác xử lý chậm, cần báo lỗi thay vì đợi vô hạn |

Request config còn có thể điều khiển redirect, xác thực, expect-continue và một số hành vi HTTP khác tùy phiên bản.

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig defaultRequestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .setRedirectsEnabled(false)
        .build();
```

### 6.1. Connection request timeout khác connect timeout

Giả sử pool cho phép **2 kết nối trên một route**. Cả hai đã được dùng để tải body lớn; request thứ ba bắt đầu:

- Request thứ ba **chưa có socket riêng**.
- Nó phải **chờ manager cấp/thuê một kết nối**.
- Nếu `connectionRequestTimeout` là một giây và không có kết nối nào khả dụng, request có thể thất bại **trước khi thực hiện TCP connect hoặc gửi một byte đến server**.

Tăng `connectTimeout` từ 2 lên 10 giây **không giải quyết** tình huống chờ lease pool. Cách điều tra đúng là xem số connection **leased**, **available**, **pending**, giới hạn pool và việc tiêu thụ/đóng response.

### 6.2. Response timeout khác deadline của toàn nghiệp vụ

`responseTimeout` thường mô tả giới hạn chờ response từ endpoint. Trong **Classic blocking implementation**, nó có thể được hiện thực thông qua socket timeout trong quá trình chờ/đọc response. Vì vậy:

- Nó không mặc nhiên bao gồm toàn bộ thời gian chờ lease connection + DNS + TLS + upload body + retry.
- Nó **không thay thế** giới hạn kích thước body, streaming cancellation và deadline của nghiệp vụ.
- Với transport có multiplexing như HTTP/2, khả năng áp dụng response timeout có thể khác; tài liệu API của HttpClient 5 có lưu ý một số transport multiplexed không hỗ trợ cơ chế này theo cùng cách.
- Nếu request A đòi thời gian chờ khác request B, cấu hình override **riêng cho request** sẽ rõ ràng hơn thay vì thay đổi config chung giữa các thread.

## 7. Connection pool là lớp quản lý bổ sung, không phải một trong ba config

`PoolingHttpClientConnectionManager` quản lý các connection có thể tái sử dụng và cho phép **nhiều request cạnh tranh tài nguyên**. Những giá trị như `maxConnTotal` và `maxConnPerRoute` là **giới hạn pool**; chúng không thuộc `RequestConfig`, `SocketConfig` hoặc `ConnectionConfig`.

```mermaid
flowchart TD
    R1["Request A"] --> P["Connection pool"]
    R2["Request B"] --> P
    R3["Request C"] --> P
    P --> L["Lease connection"]
    P --> Q["Pending / chờ lease"]
    L --> S["API upstream"]
    S --> X["Read/consume/close response"]
    X --> P
```

| Thiết lập pool | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `maxConnTotal` | Giới hạn tổng kết nối do pool quản lý | Ngăn số kết nối tới nhiều route tăng không kiểm soát |
| `maxConnPerRoute` | Giới hạn số kết nối cho mỗi route | Một API chậm có thể tạo hàng đợi request cùng route |
| Close/consume response | Trả tài nguyên thích hợp cho pool | Không đóng/không đọc body có thể làm pool cạn |
| Evict idle/expired | Dọn những connection không nên giữ lâu | Tránh tích lũy kết nối hết hạn hoặc không sử dụng |
| Pool statistics | Quan sát leased/available/pending/max | Phân biệt nghẽn pool với upstream chậm |

**Route không nhất thiết chỉ là hostname của API logic.** Proxy, target host, scheme, port và định tuyến của transport ảnh hưởng đến phân loại route. Không giả định `maxConnPerRoute = 20` đồng nghĩa mọi backend phía sau load balancer đều nhận tối đa 20 request.

### 7.1. Giới hạn pool không phải rate limiting

Pool giới hạn số connection đang được sử dụng; nó không tự đảm bảo **20 request/giây**. Một connection có thể phục vụ nhiều request lần lượt và HTTP/2 multiplexing có nhiều stream trên một connection trong những stack hỗ trợ. Nếu đối tác cho phép 100 request/giây, bạn cần một **rate limiter**/chính sách concurrency phù hợp ngoài các giới hạn pool.

## 8. Ví dụ tổng hợp Apache HttpClient 5 Classic

Đoạn mã sau dùng **Apache HttpClient 5.2+ Classic** để minh họa thiết lập tại ba tầng và pool. Thư viện cần được thêm vào dự án qua dependency Apache HttpClient 5 phù hợp. URL là **địa chỉ ví dụ**, không phải API đang chạy.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class InventoryClientExample {
    public static void main(String[] args) throws IOException {
        // 1. Cấu hình vòng đời connection.
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setSocketTimeout(Timeout.ofSeconds(4))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .setValidateAfterInactivity(TimeValue.ofSeconds(10))
                .build();

        // 2. Thuộc tính socket cơ bản.
        SocketConfig socketConfig = SocketConfig.custom()
                .setSoTimeout(Timeout.ofSeconds(4))
                .setTcpNoDelay(true)
                .setSoKeepAlive(true)
                .build();

        // 3. Chính sách mặc định cho mỗi lần thực thi request.
        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .setRedirectsEnabled(false)
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .setDefaultConnectionConfig(connectionConfig)
                        .setDefaultSocketConfig(socketConfig)
                        .build();

        // Client và connection manager được tạo một lần.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build()) {

            HttpGet get = new HttpGet(
                    "https://inventory.example.com/v1/stocks/SKU-42");
            get.setHeader("Accept", "application/json");
            get.setHeader("X-Client-Name", "order-service");

            // Request này có thời gian chờ response riêng.
            get.setConfig(RequestConfig.copy(requestConfig)
                    .setResponseTimeout(Timeout.ofSeconds(2))
                    .build());

            String json = client.execute(get, response -> {
                int status = response.getCode();
                if (status != 200) {
                    throw new IOException("Inventory API trả HTTP " + status);
                }

                HttpEntity entity = response.getEntity();
                return entity == null
                        ? ""
                        : EntityUtils.toString(entity, StandardCharsets.UTF_8);
            });

            System.out.println("Đã nhận " + json.length() + " ký tự");
        }
    }
}
```

**Cách đọc ví dụ:**

1. `ConnectionConfig` và `SocketConfig` được đưa vào **connection manager**; mọi request không tự tạo một pool mới.
2. `maxConnTotal = 100` và `maxConnPerRoute = 20` kiểm soát pool, **không** thay thế timeout.
3. `setDefaultRequestConfig` cung cấp chính sách thực thi mặc định; `get.setConfig(...)` chỉ thay `responseTimeout` của **request này** bằng bản copy, không sửa shared config.
4. `client.execute(get, responseHandler)` giúp gắn việc tiêu thụ response vào lifecycle do client quản lý. Khi dùng API trả response mở trực tiếp, phải **đóng response** và bảo đảm entity được xử lý phù hợp.
5. Ví dụ chỉ ánh xạ `status != 200` thành lỗi kỹ thuật; production phải đọc body lỗi, `Retry-After`, request ID và contract tương ứng.
6. Một ứng dụng chạy lâu nên sở hữu `CloseableHttpClient` như **singleton/bean có lifecycle**, chỉ close khi shutdown. Không tạo và close client trong mỗi request.

**Không chạy ví dụ với URL minh họa để đánh giá mạng thực tế.** Thay bằng test server hoặc endpoint đã được cấp quyền và có chứng chỉ TLS hợp lệ.

## 9. Request override: tránh sửa cấu hình dùng chung khi có nhiều thread

Giả sử các API dùng chung một client:

| Endpoint | Request config đề xuất | Lý do |
| --- | --- | --- |
| `GET /v1/stocks/{sku}` | Response timeout ngắn | Endpoint tra cứu cần phản hồi nhanh |
| `GET /v1/reports/{id}` | Response timeout phù hợp đặc điểm API | Báo cáo có thể sinh chậm; vẫn cần deadline tổng |
| `POST /v1/payments` | Timeout và retry policy riêng | Tránh tình trạng kết quả chưa rõ và gửi trùng |

**Không đổi default config của shared client theo từng request bằng cách sửa một đối tượng mutable**. Các cấu hình builder như `RequestConfig` là đối tượng dùng để thiết lập chính sách; muốn thay một giá trị, tạo **request config mới từ bản mặc định**:

```java
RequestConfig reportRequestConfig = RequestConfig.copy(requestConfig)
        .setResponseTimeout(Timeout.ofSeconds(10))
        .build();

HttpGet report = new HttpGet(
        "https://inventory.example.com/v1/reports/R-42");
report.setConfig(reportRequestConfig);
```

Trong ví dụ, `requestConfig` là chính sách mặc định đã tạo trước. Hành vi retry, độ dài body và tổng deadline vẫn cần thiết kế ngoài `setResponseTimeout(...)`. Một báo cáo trả stream liên tục không thể được giới hạn toàn bộ bằng một socket/read timeout đơn thuần.

## 10. Cấu hình theo route và tính chất đa upstream

Khi một connection manager dùng cho nhiều API, mỗi upstream có thể cần:

- Connect timeout khác nhau do độ trễ mạng;
- Chính sách TTL khác nhau vì proxy/load balancer đóng idle connection khác nhau;
- Giới hạn concurrency riêng để một upstream chậm không làm cạn toàn bộ pool;
- TLS, proxy hoặc authentication riêng theo hợp đồng.

Apache HttpClient 5 có khả năng cấu hình một số chính sách **theo route** ở connection manager phù hợp; khả năng và tên hook của builder thay đổi theo phiên bản. Đừng áp đặt một `ConnectionConfig` duy nhất chỉ vì nó tiện: một API nội bộ latency thấp và một API qua mạng quốc tế có đặc điểm khác nhau.

**Phân biệt default và per-route/per-request:**

```text
Connection manager:
  default ConnectionConfig -> hầu hết route
  route-specific policy    -> những route có yêu cầu riêng
  SocketConfig             -> thuộc tính socket khi tạo/thiết lập

HttpClient:
  default RequestConfig    -> request không override

HttpRequest:
  RequestConfig riêng      -> một lời gọi hoặc loại endpoint cụ thể
```

Với pool dùng chung nhiều host, xem đồng thời tổng leased, pending và số connection mỗi route. Nếu một API chậm chiếm gần hết quota tổng, hãy cân nhắc giới hạn per-route, bulkhead hoặc client/pool riêng cho nhóm API nhạy cảm. Không mặc nhiên tăng `maxConnTotal` vì như vậy có thể chỉ đẩy vấn đề quá tải sang upstream.

## 11. Apache HttpClient 5 Classic khác Async như thế nào?

Apache HttpClient 5 có cả **Classic blocking API** và **Async API**. Những lớp trong ví dụ dùng `CloseableHttpClient`/`PoolingHttpClientConnectionManager` của **Classic**. Async client dùng các thành phần kết nối và cấu hình I/O riêng; không sao chép máy móc cấu hình Classic sang Async rồi giả định cùng ý nghĩa và khả năng.

| Khía cạnh | Classic | Async |
| --- | --- | --- |
| Mô hình | Gọi đồng bộ, thread chờ việc thực thi I/O | I/O bất đồng bộ, completion callback/future |
| Client | `CloseableHttpClient` | `CloseableHttpAsyncClient` |
| Quản lý kết nối | Pooling classic manager | Async connection manager/IO reactor tương ứng |
| Socket timeout | Có các thiết lập Classic socket | Cần xem timeout/I/O reactor và giao thức của Async stack |
| HTTP/2 multiplexing | Không suy luận từ ví dụ Classic | Có thể sử dụng stack Async hỗ trợ HTTP/2 theo version/config |

**Khi học tên `SocketConfig`, hãy đọc cả package import.** Việc hai loại client đều nói đến “socket” không có nghĩa mọi setter hoặc thời điểm áp dụng giống nhau. Với HTTP/2, một connection có thể mang nhiều stream, làm khái niệm “timeout trên một socket” khác với “timeout từng response”.

## 12. Tích hợp Apache HttpClient 5 vào Spring RestClient

Ứng dụng Spring MVC dùng `RestClient` vẫn có thể chọn Apache HttpClient 5 làm **HTTP transport** thông qua `HttpComponentsClientHttpRequestFactory` của Spring. Khi ấy `RestClient` chịu trách nhiệm fluent API, còn Apache connection manager sở hữu pool và các chính sách kết nối/socket:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;

// apacheClient là CloseableHttpClient đã được tạo/cấu hình
// qua connection manager ở phần trước.
HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .requestFactory(factory)
        .baseUrl("https://inventory.example.com")
        .build();

String body = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

**`apacheClient` là biến giả định đã khởi tạo**, đoạn ví dụ không đứng độc lập. Với Spring Boot, có thể cấu hình các thành phần thành bean để framework quản lý vòng đời. Nếu nhiều bean cùng chia sẻ một manager/client, phải quyết định rõ **ai đóng tài nguyên khi shutdown**, tránh việc một component đóng pool trong khi component khác còn dùng.

Thêm một lớp Spring **không xóa đi** các timeout của Apache; ngược lại, cấu hình timeout tại `HttpComponentsClientHttpRequestFactory` (nếu dùng) có thể tác động đến cấu hình thực thi tương ứng. Không mặc định rằng setter cùng tên trên các version Spring đều tương ứng cùng lớp Apache 5.x. **Kiểm tra phiên bản Spring và integration layer** để tránh giá trị bị ghi đè hoặc cấu hình không tác động như kỳ vọng.

## 13. Những ngộ nhận phổ biến về timeout

### 13.1. “Connect timeout 2 giây thì tổng request chỉ mất 2 giây”

Sai. Client có thể chờ pool, kết nối, hoàn tất TLS, gửi request, chờ response, đọc body, retry; mỗi pha có thời gian riêng. Một tổng deadline 2 giây cần được **điều phối ở cấp nghiệp vụ/operation** và truyền qua các attempt theo khả năng API.

### 13.2. “Response timeout 3 giây thì body chắc chắn xong trong 3 giây”

Không có bảo đảm như vậy. Với Classic implementation, timeout thường liên quan đến **việc chờ dữ liệu/response I/O**, không nhất thiết là giới hạn đồng hồ cho tổng thời gian tải mọi byte. Một body lớn có thể được tải trong nhiều lần đọc; streaming càng cần deadline và giới hạn kích thước riêng.

### 13.3. “Socket keepalive thay thế HTTP keep-alive và stale validation”

Không. TCP `SO_KEEPALIVE` là một tùy chọn hệ điều hành nhằm phát hiện một số kết nối không còn sống; các tham số probe có thể do OS kiểm soát. **HTTP keep-alive** là việc tái sử dụng kết nối theo HTTP và chính sách của client/server. `validateAfterInactivity` hỗ trợ kiểm tra trước reuse khi đã idle; cả ba có tác dụng khác nhau.

### 13.4. “Tăng maxConnTotal sẽ làm mọi request nhanh hơn”

Chỉ khi bottleneck thực sự là thiếu connection và upstream có năng lực xử lý. Nếu server đang quá tải hoặc rate-limited, tăng pool có thể đẩy thêm request gây `429`/`503` hoặc timeout. Phải xem cả `leased`, `pending`, latency theo chặng và quota của đối tác.

### 13.5. “Request timeout sẽ làm POST an toàn để retry”

Không. Nếu server đã xử lý `POST /payments` nhưng response bị mất, client có thể thấy timeout dù giao dịch đã tạo. Retry phải dựa vào idempotency, contract, hạn mức và trạng thái nghiệp vụ, không dựa duy nhất vào ngoại lệ timeout.

## 14. Phân loại lỗi theo giai đoạn

| Triệu chứng | Giai đoạn đáng điều tra | Cấu hình/nguồn quan sát |
| --- | --- | --- |
| Nhiều request chờ dù server phản hồi nhanh | **Pool lease** | `connectionRequestTimeout`, `maxConnPerRoute`, `getTotalStats().getPending()` |
| Không kết nối được IP/cổng | **TCP connect** | `connectTimeout`, route, DNS, firewall |
| SSL handshake thất bại | **TLS** | Truststore, hostname, TLS policy, proxy CONNECT, handshake timeout riêng nếu có |
| Server không trả response đúng kỳ vọng | **Waiting for response** | `responseTimeout`, application latency, gateway timeout |
| Đọc body chậm/bị ngắt | **Socket read / entity streaming** | Socket timeout, body consumption, kích thước, network reset |
| Request sau idle bị reset | **Connection reuse** | TTL, stale validation, LB idle timeout, connection eviction |
| `429 Too Many Requests` | **HTTP application/gateway policy** | Rate limit, quota, `Retry-After`, concurrency |
| `502`/`503`/`504` | **HTTP intermediary/upstream** | Gateway/mesh logs, status, per-hop timeout |

**Phân biệt lỗi HTTP và lỗi I/O:** Nếu nhận được HTTP `503`, server hoặc trung gian **đã trả response có status**. Nếu DNS/TCP/TLS hỏng trước khi nhận response thì **không có status HTTP** để đọc; đừng ghi log “HTTP 500” như thể server đã phản hồi. Với client dùng response handler, policy của ứng dụng quyết định status nào thành exception.

Apache HttpClient có thể dùng các exception thuộc Java networking hoặc các lớp riêng của HttpComponents. Tên exception chính xác có thể phụ thuộc tình huống/version; đặt hệ thống phân loại lỗi dựa trên **pha, trạng thái đã có response hay chưa, cùng ngữ cảnh an toàn**, thay vì bắt một lớp exception rồi quy hết về một nguyên nhân.

## 15. Quan sát connection pool và hành vi request

Connection manager có thống kê phục vụ chẩn đoán. Với `PoolingHttpClientConnectionManager`:

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = manager.getTotalStats();

System.out.println("leased=" + stats.getLeased());
System.out.println("available=" + stats.getAvailable());
System.out.println("pending=" + stats.getPending());
System.out.println("max=" + stats.getMax());
```

Các biến `manager` và pool đã được tạo theo ví dụ tổng hợp. Kết quả nên đưa vào metric có tên và đơn vị rõ ràng thay vì chỉ in khi debug.

| Chỉ số | Giải thích |
| --- | --- |
| **Leased** | Số connection đang được thuê/sử dụng |
| **Available** | Connection trong pool có thể được cấp lại |
| **Pending** | Các yêu cầu cấp connection đang đợi |
| **Max** | Giới hạn capacity hiện hành của pool |
| **Connect latency** | Thời gian giai đoạn kết nối khi cần tạo connection |
| **Request/response latency** | Độ trễ lời gọi, nên tách từng attempt và tổng operation |
| **Status/error class** | Phân biệt HTTP response, transport error, decode error, timeout |

Nếu `pending` thường xuyên tăng nhưng `leased` cao sát giới hạn, rất có thể pool đang là bottleneck. Nếu `pending = 0` mà response latency lớn, hãy tìm trong network, proxy, server processing hoặc body streaming. Cần xem thêm chỉ số per-route và backend concurrency để không kết luận từ một snapshot duy nhất.

Không log `Authorization`, `Cookie` hoặc nguyên response body để theo dõi timeout. Metric nên gắn route chuẩn hóa, method và status; tránh sử dụng full URI có ID người dùng làm label có cardinality cao.

## 16. Kết nối qua proxy, TLS và service mesh

Trong hệ thống thật, Apache HttpClient có thể kết nối đến một **forward proxy**, một **API gateway**, hoặc đi qua service mesh thay vì tiếp cận trực tiếp ứng dụng đích. Điều này làm thay đổi cách hiểu các timeout:

- **Connect timeout** có thể áp dụng tới điểm mạng mà client trực tiếp mở TCP connection, chẳng hạn proxy, thay vì service đích.
- **HTTP CONNECT** cho HTTPS qua forward proxy có giai đoạn tunnel riêng; chính sách xác thực proxy và timeout tunnel cần kiểm tra với stack/version thực tế.
- **TLS handshake** có thể cần timeout riêng bên cạnh TCP connect; **không** tắt kiểm tra chứng chỉ/hostname để vượt lỗi handshake.
- **Gateway upstream timeout** có thể trả `504` **trước** khi response timeout ở client xảy ra.
- **Service mesh** có thể retry, load balance hoặc dùng mTLS ở từng hop. Nếu ứng dụng cũng retry, số attempt thực tới backend có thể lớn hơn số lời gọi nghiệp vụ.

Ví dụ client chờ response 5 giây nhưng gateway có upstream timeout 2 giây. Sau 2 giây, client có thể nhận **HTTP `504`**, chứ không phải socket timeout 5 giây. Đó là một phản hồi hợp lệ về mặt HTTP từ gateway, cần phân loại dựa trên status và tracing.

**Ghi nhớ:** Apache HttpClient có thể quyết định thời gian chờ ở chặng client, nhưng không điều khiển mọi đồng hồ tại proxy, gateway, load balancer và server. Hãy xây timeout budget tổng thể, rồi điều chỉnh timeout trên từng hop phù hợp.

## 17. Ma trận kiểm thử ba tầng cấu hình

Dùng một HTTP test server và, khi cần, một proxy hoặc gateway giả lập. Đếm số request đã thực sự đến backend, theo dõi pool stats và kiểm tra exception/status. **Không chỉ khẳng định qua thời gian đo bằng `Thread.sleep`** vì kết quả có thể phụ thuộc scheduler; dùng điều phối có kiểm soát và giới hạn sai số hợp lý.

| Kịch bản | Cách tạo tình huống | Kỳ vọng cần xác minh |
| --- | --- | --- |
| **Pool lease timeout** | `maxConnPerRoute=1`; giữ response A đang được dùng, request B đến | B chờ và thất bại theo `connectionRequestTimeout`; chưa chắc gửi tới server |
| **Connect timeout** | Điểm đích không hoàn tất TCP connect trong giới hạn | Connect stage kết thúc lỗi phù hợp; không nhầm với lease |
| **Response timeout** | Server nhận request nhưng trì hoãn response | Request báo lỗi theo policy timeout, nếu không có intermediary trả status trước |
| **Socket read timeout** | Server gửi headers/body rồi dừng gửi dữ liệu giữa body | Đọc body không chờ vô hạn, tài nguyên được đóng |
| **Response chậm nhưng vẫn có byte** | Server gửi từng phần đều đặn | Kiểm tra read timeout không phải deadline toàn body |
| **Request override** | Mặc định response timeout 3 s; request A override 1 s | A có hành vi khác request B mà không làm đổi shared config |
| **Kết nối tái sử dụng** | Hai request tuần tự cùng route | Kiểm tra reuse/pool; không mặc định connect mới cho mỗi request |
| **Connection hết TTL** | Duy trì pool vượt TTL rồi gửi request tiếp | Connection hết hạn không được reuse trái policy |
| **Stale connection** | Proxy/LB đóng kết nối idle | Client xử lý lỗi/reconnect có kiểm soát; retry chỉ khi an toàn |
| **Pool bị rò rỉ** | Không consume/close response ở một nhánh lỗi | Kiểm tra `leased`/`pending` tăng; sửa lifecycle |
| **HTTP `429`** | Test server trả `429` + `Retry-After` | Đọc status/header, giới hạn tốc độ và policy retry |
| **Gateway `504`** | Proxy trả `504` trước response timeout client | Phân biệt HTTP response từ proxy với timeout exception |
| **TLS failure** | Chứng chỉ không hợp lệ hoặc hostname sai | Fail an toàn, không bypass TLS |
| **POST xử lý rồi mất response** | Backend ghi giao dịch rồi reset connection | Không gửi trùng nếu thiếu idempotency/đối soát |

### 17.1. Cách kiểm tra rằng pool đã được trả connection

Khi request hoàn tất và response được tiêu thụ/đóng đúng cách, số `leased` sẽ giảm phù hợp, còn `available` có thể tăng nếu connection đủ điều kiện tái sử dụng. Test cần thực thi cả:

1. Response thành công nhỏ;
2. Response có status lỗi;
3. Body lớn hoặc đọc một phần;
4. Ngoại lệ khi parse body;
5. Bị timeout/ngắt kết nối trong lúc đang nhận body.

Không nên đo một snapshot duy nhất rồi kết luận leak; quan sát sau khi công việc đồng bộ hoàn tất, có xét các hành động dọn connection/evictor có thể diễn ra sau đó.

## 18. Checklist lựa chọn giá trị và nơi cấu hình

Khi triển khai một client Apache HttpClient 5 Classic, nên trả lời:

1. **Đã dùng đúng Apache HttpClient 5.x chưa?** Import package `org.apache.hc.client5...` và `org.apache.hc.core5...`, không lẫn API HttpClient 4.x.
2. **Ai sở hữu connection manager?** Pool dùng chung theo ứng dụng hay tách theo upstream/nhóm nghiệp vụ? Lifecycle đóng tài nguyên thế nào?
3. **Giới hạn pool:** `maxConnTotal`/`maxConnPerRoute` có dựa trên tải và quota upstream không? Có theo dõi pending/leased?
4. **ConnectionConfig:** cần connect timeout, TTL, validate-after-inactivity và socket timeout ở mức connection bao nhiêu?
5. **SocketConfig:** có thực sự cần thay `SO_TIMEOUT`, TCP_NODELAY hoặc SO_KEEPALIVE? Đã kiểm tra ảnh hưởng và khả năng override?
6. **RequestConfig:** lease timeout và response timeout bao nhiêu? Redirect/expect-continue có phù hợp contract?
7. **Request riêng:** endpoint cần timeout khác có tạo `RequestConfig.copy(default)` và gắn vào request thay vì sửa config chung không?
8. **Deadline tổng:** tổng thời gian từ nhận yêu cầu đến trả kết quả có bao gồm DNS, TLS, queue, retry và body không?
9. **Retry/idempotency:** trường hợp request đã tới server nhưng response mất, ứng dụng biết hành động tiếp theo an toàn là gì không?
10. **Quan sát và kiểm thử:** có test pool saturation, connect failure, read stall, stale connection, 429/503/504 và body lifecycle chưa?

## 19. Tổng kết

**`ConnectionConfig`**, **`RequestConfig`** và **`SocketConfig`** giải quyết ba phạm vi khác nhau của HTTP client:

- **`ConnectionConfig`:** chính sách thiết lập và vòng đời kết nối, như connect timeout, TTL, kiểm tra kết nối sau idle và socket timeout mức connection.
- **`RequestConfig`:** hành vi của từng request, đặc biệt thời gian **chờ thuê connection từ pool** và **chờ response**, cùng những lựa chọn HTTP khác.
- **`SocketConfig`:** các thuộc tính của socket như thời gian chờ đọc, TCP_NODELAY và TCP keepalive.

**Connection pool** là lớp thứ tư phải xét riêng vì `maxConnTotal`/`maxConnPerRoute` chi phối số connection và khả năng bị tắc ở bước lease. Trong dự án Spring, `RestClient` có thể sử dụng Apache HttpClient 5 qua `HttpComponentsClientHttpRequestFactory`; lúc ấy cấu hình transport vẫn nằm trong Apache manager/client.

Một HTTP client tin cậy không đến từ việc tăng mọi timeout hoặc số kết nối. Hãy đặt cấu hình theo đúng **giai đoạn vòng đời**, thiết kế deadline tổng, xử lý response/body đúng cách, phối hợp retry an toàn và kiểm thử những lỗi khó tái hiện bằng HTTP test server. Khi xác định được request **đang đợi pool, đang kết nối, đang chờ response hay đang đọc body**, bạn mới có đủ thông tin để khắc phục đúng nguyên nhân.
