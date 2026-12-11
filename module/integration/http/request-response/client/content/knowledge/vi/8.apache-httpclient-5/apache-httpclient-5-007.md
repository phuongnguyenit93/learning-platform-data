# Keep-alive, time-to-live, kết nối nhàn rỗi và kiểm tra kết nối cũ

## 1. Vấn đề thực tế: kết nối dùng lại có thể vừa nhanh vừa rủi ro

Trong chương **Apache HttpClient 5** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client cần được thiết kế để dùng lại kết nối đến dịch vụ ngoài mà vẫn xử lý ổn định khi mạng, proxy hoặc load balancer thay đổi. Mỗi kết nối HTTPS mới thường tốn chi phí thiết lập TCP và TLS. Dùng lại kết nối giúp giảm độ trễ và tiêu thụ tài nguyên, nhưng nếu kết nối đã bị phía server đóng trong lúc nhàn rỗi, request đầu tiên sau khoảng nghỉ có thể gặp lỗi I/O.

Một hệ thống thanh toán gọi nhà cung cấp theo các đợt có thể gặp chuỗi sự kiện:

1. Client mở TCP/TLS, thực hiện request thành công rồi trả kết nối về pool.
2. Trong 90 giây không có request, load balancer của đối tác đóng kết nối nhàn rỗi sau 60 giây.
3. Client vẫn còn một entry trong pool và định dùng lại.
4. Nếu không phát hiện được kết nối đã chết, thao tác gửi tiếp theo có thể thất bại với lỗi đọc/ghi hoặc thiếu phản hồi.
5. Nếu retry là `POST` có tác dụng phụ, phải xét idempotency và kết quả từ xa chưa xác định; không thể coi mọi lỗi socket đều an toàn để thử lại.

Bài này giải thích **HTTP keep-alive, connection time-to-live (TTL), idle timeout, eviction và validate-after-inactivity** trong Apache HttpClient 5, cách kết hợp chúng với timeout, retry, quản lý vòng đời pool, quan sát và kiểm thử. Ví dụ cấu hình chính dùng **Apache HttpClient 5.6.x với classic (blocking) I/O**. Phần tương thích chỉ rõ API có thể khác ở các bản 5.2–5.5; không áp dụng nguyên xi mã classic cho async client.

## 2. Kết nối persistent và pool của Apache HttpClient 5

### 2.1. Không phải mỗi HTTP request đều tạo một socket mới

Với HTTP/1.1 persistent connection, khi request/response trước kết thúc đúng cách và giao thức cho phép, client có thể dùng cùng kết nối TCP/TLS cho request tiếp theo. Kết nối này giúp tránh chi phí mở socket, bắt tay TLS và các bước thiết lập liên quan.

**Keep-alive ở tầng HTTP** quyết định liệu connection có thể tiếp tục được giữ để dùng lại sau một response và trong bao lâu. Nó **khác với TCP SO_KEEPALIVE**, tức cơ chế probe ở tầng TCP để phát hiện peer chết trong những điều kiện cấu hình của hệ điều hành. Bật TCP keepalive không thay thế được chiến lược hết hạn của connection pool.

Ví dụ response HTTP/1.1:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: keep-alive
Keep-Alive: timeout=15

{"ok":true}
~~~

`Keep-Alive: timeout=15` là gợi ý một kết nối persistent có thể ở trạng thái nhàn rỗi khoảng **15 giây** trước khi không còn phù hợp để dùng lại. Giá trị này không phải thời gian xử lý tối đa của request. Server hoặc proxy vẫn có thể đóng kết nối sớm hơn. Header `Connection: close` thể hiện phía gửi không muốn duy trì connection sau response; client không được cố dùng lại kết nối đó.

Trong HTTP/1.1, kết nối persistent là hành vi thông thường trừ khi có tín hiệu đóng hoặc quy tắc giao thức khác. Không tự thêm `Connection: keep-alive` vào mọi request để “ép” phía server giữ socket.

Với HTTP/2, nhiều stream có thể được ghép trên một kết nối và cơ chế quản lý connection khác HTTP/1.1. Các header connection-specific kiểu `Connection` không được sử dụng theo cách HTTP/1.1. Ví dụ `PoolingHttpClientConnectionManager` ở phần sau phục vụ **classic I/O**; khi dùng HTTP/2/async cần xem cấu hình manager và client tương ứng, không suy luận từ header keep-alive HTTP/1.1.

### 2.2. Connection manager và các trạng thái trong pool

`PoolingHttpClientConnectionManager` duy trì kết nối theo route (đích, proxy và các yếu tố đường đi), với giới hạn tổng và giới hạn trên mỗi route.

~~~mermaid
flowchart LR
    A["Các request từ ứng dụng"] --> B["Xin lease kết nối"]
    B --> C{"Pool có kết nối phù hợp?"}
    C -- "Có, còn dùng được" --> D["Lease kết nối đã có"]
    C -- "Không; còn quota" --> E["Mở TCP/TLS mới"]
    C -- "Hết quota" --> F["Pending, chờ slot"]
    D --> G["Gửi HTTP request và nhận response"]
    E --> G
    G --> H{"Response đã tiêu thụ/đóng?"}
    H -- "Có, tái sử dụng được" --> I["Release: Available/Idle"]
    H -- "Không hoặc lỗi" --> J["Giữ lease hoặc bỏ connection"]
    I --> C
    F --> B
~~~

Ba con số quan sát phổ biến:

| Chỉ số pool | Ý nghĩa | Ví dụ diễn giải |
| --- | --- | --- |
| `leased` | Kết nối đã được giao cho request đang hoạt động | Cao kéo dài có thể do concurrency thật hoặc response chưa release |
| `available` | Kết nối đang nhàn rỗi và có thể được xét dùng lại | Cao không mặc nhiên là lỗi, nhưng chiếm socket/tài nguyên |
| `pending` | Request đang chờ có connection được cấp từ pool | Tăng kéo dài gợi ý cạn pool, request chậm hoặc rò rỉ response |
| `max` | Giới hạn kết nối tại phạm vi thống kê | Cần cân với tải đồng thời và khả năng của dịch vụ đích |

Một connection nhàn rỗi là connection không được lease cho request hiện tại, còn giữ trong pool để chờ dùng lại. Idle lâu **không nhất thiết đã hỏng**, và một socket nhìn như còn mở **không chắc còn kết nối thực sự sử dụng được**: peer hoặc thành phần mạng có thể đóng nó mà client chưa phát hiện.

### 2.3. Trả connection về pool đúng cách

Với classic client, ưu tiên phiên bản `execute(request, responseHandler)` vì HttpClient quản lý tiêu thụ response entity và release kết nối khi handler hoàn tất. Nếu sử dụng luồng response thô, phải đóng response trong mọi nhánh, kể cả exception.

~~~java
int code = client.execute(
        new HttpGet("https://api.example.com/health"),
        response -> response.getCode());
~~~

Đây là ví dụ rút gọn, trong đó biến `client` đã được tạo ở ứng dụng. Response handler giải phóng tài nguyên phù hợp theo cơ chế của thư viện; cách sử dụng này thích hợp khi chỉ cần status. Nếu response body lớn hoặc không đáng tin cậy, vẫn cần cân nhắc chiến lược đọc/giới hạn ở tầng dữ liệu thay vì dùng một handler tự buffer body không giới hạn.

## 3. Năm cơ chế thường bị nhầm lẫn

| Cơ chế | Bắt đầu tính từ đâu? | Dùng để quyết định điều gì? | Không phải |
| --- | --- | --- | --- |
| **HTTP keep-alive duration** | Sau response và thời điểm connection có thể nhàn rỗi | Khoảng thời gian connection được phép lưu lại để dùng lại theo chính sách/response | Timeout xử lý HTTP request |
| **Connection TTL** | Thời điểm connection được tạo | Giới hạn tuổi thọ tổng của một connection cho việc tiếp tục tái sử dụng | DNS TTL; deadline của nghiệp vụ |
| **Idle timeout** | Thời gian connection không hoạt động trong pool | Connection nhàn rỗi quá lâu không còn đủ điều kiện reuse | TCP read timeout |
| **Validate after inactivity** | Khoảng thời gian idle từ lần hoạt động trước | Khi lease connection sau khoảng nghỉ dài, kiểm tra nhanh nó có dấu hiệu stale không | Ping định kỳ hoặc bảo đảm kết nối sẽ hoạt động |
| **Eviction** | Theo lần quét do code hoặc background worker kích hoạt | Chủ động đóng các connection idle/expired khỏi pool | Lệnh hủy mọi request đang chạy |

Một connection muốn được dùng lại phải đáp ứng **đồng thời** các điều kiện: cho phép reuse theo HTTP, chưa hết giới hạn thời gian liên quan, đáp ứng điều kiện của pool và không bị phát hiện stale trong lần kiểm tra cần thiết. Khi một điều kiện không đạt, client phải mở connection khác nếu còn đủ khả năng.

### 3.1. Keep-alive duration: máy chủ gợi ý, client giữ có giới hạn

`ConnectionKeepAliveStrategy` được gọi để xác định thời lượng có thể duy trì một connection nhàn rỗi dựa trên HTTP response và context. Trong HttpClient 5, chiến lược mặc định xem gợi ý `Keep-Alive: timeout=...` khi có; cấu hình `RequestConfig.setConnectionKeepAlive(...)` quy định giá trị mặc định khi response không cung cấp gợi ý tương ứng.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Keep-Alive: timeout=10
~~~

Nếu response được coi là tái sử dụng được, gợi ý trên hướng đến thời lượng nhàn rỗi khoảng 10 giây. Tuy nhiên, server có thể đóng sau 5 giây do cấu hình khác hoặc vì proxy trung gian. Chiến lược client **không thể buộc server giữ connection**.

Nếu response có `Connection: close`, việc có strategy keep-alive 30 giây không làm connection được reuse. Cơ chế cho phép reuse và cơ chế tính **bao lâu** được reuse là hai quyết định khác nhau.

Khi API cần chính sách khác, có thể cấu hình `setKeepAliveStrategy(...)`, nhưng cần tôn trọng header/cấu hình hạ tầng và kiểm thử với proxy thực tế. Việc chọn giá trị quá dài khi server thường đóng sớm làm tăng khả năng chọn phải socket stale; giá trị quá ngắn khiến số kết nối mới/TLS handshake tăng.

### 3.2. TTL: chặn một connection sống quá lâu

`ConnectionConfig.setTimeToLive(TimeValue)` giới hạn tuổi tổng của connection từ khi được tạo. Ví dụ TTL 5 phút có nghĩa một connection đã dùng qua nhiều request trong 5 phút sẽ không tiếp tục được tái sử dụng quá giới hạn đó theo chính sách manager.

TTL hữu ích khi:

- Hạ tầng phía đích thay đổi IP hoặc load balancing backend theo thời gian.
- Connection sống quá lâu làm client tiếp tục “dính” vào một backend cũ.
- Chính sách vận hành muốn luân chuyển connection định kỳ.

**TTL của connection không phải TTL của DNS record**. Giảm TTL connection có thể tăng tần suất mở kết nối mới, từ đó có thể dẫn đến DNS lookup mới theo cơ chế của client/resolver, nhưng không thay đổi trực tiếp caching DNS. TTL cũng không phải watchdog cắt ngang một request đang chạy ở thời điểm hết hạn: nó chủ yếu hạn chế reuse và được xử lý ở điểm quản lý pool. Nếu cần dừng request lâu, dùng timeout/deadline phù hợp.

### 3.3. Idle timeout: một socket chỉ có thể nằm chờ có giới hạn

Từ **Apache HttpClient 5.6**, `ConnectionConfig.Builder.setIdleTimeout(Timeout)` cho phép đặt thời gian nhàn rỗi tối đa trước khi connection không còn đủ điều kiện tái sử dụng. Ví dụ `Timeout.ofSeconds(45)` nghĩa là không nên reuse socket đã idle lâu hơn ngưỡng đó.

TTL và idle timeout phục vụ mục tiêu khác nhau:

- Connection A được tạo 4 phút trước nhưng vừa xử lý request 1 giây trước: **idle thấp, tuổi cao**.
- Connection B được tạo 40 giây trước nhưng nhàn rỗi suốt 35 giây: **idle cao, tuổi thấp**.

Dựa trên TTL đơn lẻ, A có thể gần hết tuổi nhưng B còn rất mới. Dựa trên idle timeout đơn lẻ, B có thể gần bị loại trước A. Kết hợp hai cấu hình giúp giới hạn cả hai chiều.

**Tương thích:** `setIdleTimeout(...)` là API được tài liệu hóa từ 5.6; nếu dự án đang dùng HttpClient 5.2–5.5, không sao chép nguyên dòng mã này. Có thể sử dụng giới hạn keep-alive thích hợp và dọn các connection idle bằng `manager.closeIdle(TimeValue)` hoặc công cụ eviction sẵn có ở phiên bản đang chạy.

### 3.4. Validate after inactivity: kiểm tra trước khi cho mượn lại

Khi connection ở pool lâu mà chưa được sử dụng, Apache HttpClient có thể thực hiện kiểm tra nhẹ `isStale()` **trước khi lease** nếu thời gian idle vượt ngưỡng `validateAfterInactivity`.

Ví dụ đặt 2 giây:

- Vừa release 500 ms trước: thông thường không cần thêm stale check do ngưỡng này.
- Không dùng trong 15 giây: thực hiện stale check khi chuẩn bị lease.
- Phát hiện connection stale: bỏ connection cũ, sau đó tìm hoặc tạo connection khác.

**Đây là một ngưỡng để kích hoạt kiểm tra khi có yêu cầu tái sử dụng, không phải một tác vụ chạy mỗi 2 giây.** Kết quả kiểm tra không đảm bảo tuyệt đối: peer hoặc proxy có thể đóng socket ngay **sau** khi kiểm tra, hoặc một dạng half-open không thể phát hiện nhanh. Client vẫn phải xử lý lỗi I/O lúc gửi/đọc response.

Đặt ngưỡng quá nhỏ có thể làm kiểm tra xảy ra thường xuyên; quá lớn có thể tăng request lỗi sau khoảng nghỉ. Chọn giá trị theo idle timeout thực tế của load balancer, tần suất request, chi phí kiểm tra và thống kê stale reuse.

### 3.5. Eviction: chủ động dọn pool

Một connection đã hết TTL hoặc keep-alive có thể chỉ được phát hiện khi manager xét cho thuê lại. Nếu ứng dụng lâu không gửi request, nó có thể còn nằm trong pool cho đến đợt dọn. **Eviction** chủ động làm sạch connection idle/expired để giải phóng tài nguyên.

Với classic `HttpClients.custom()` có thể dùng:

~~~java
HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

Ví dụ này dựa trên biến `manager` đã tạo. Tùy ownership, HttpClient sẽ chạy tác vụ nền dọn kết nối hết hạn. **Phải đóng `CloseableHttpClient` khi ứng dụng dừng** để giải phóng thread eviction. Nếu cấu hình `setConnectionManagerShared(true)`, tác vụ eviction của builder không có tác dụng theo tài liệu; khi đó chủ sở hữu connection manager phải chủ động lên lịch dọn và đóng manager.

Có thể gọi trực tiếp `manager.closeExpired()` hoặc `manager.closeIdle(TimeValue.ofSeconds(60))` theo nhịp của một scheduler do ứng dụng quản lý. Không dùng vòng lặp quét quá dày nếu hệ thống có nhiều connection; đo hiệu quả và overhead.

## 4. Một ví dụ theo trục thời gian

Giả sử cấu hình minh họa:

- Server trả `Keep-Alive: timeout=90`.
- Client đặt keep-alive mặc định 30 giây nếu server không gợi ý.
- `TTL = 5 phút` tính từ lúc mở connection.
- `idle timeout = 60 giây` tính khi connection không hoạt động.
- `validateAfterInactivity = 2 giây`.

Với một connection được tạo ở phút thứ 0 và response đầu tiên kết thúc ở giây 1:

~~~mermaid
timeline
    title Minh họa đời sống một kết nối
    0s : TCP/TLS được thiết lập
    1s : Kết thúc request và release vào pool
    3s : Qua ngưỡng cần validate nếu lease lại
    25s : Lease lại, có thể stale-check
    26s : Request thứ hai kết thúc, idle tính lại
    86s : Hết 60s idle nếu không có request khác
    300s : Đạt TTL từ lúc connection tạo
~~~

Ở giây 25, connection vẫn dưới các ngưỡng hết hạn từ response đầu, nhưng do idle hơn 2 giây nên có thể được kiểm tra stale trước khi reuse. Sau request thứ hai, thời gian idle tính lại; **TTL vẫn tính từ giây 0** chứ không được reset.

Trong một lần xét reuse, deadline thực tế có thể bị ràng buộc bởi cả keep-alive do response trước, idle timeout và TTL. Không thể chỉ nhìn một trong ba giá trị để khẳng định chắc chắn socket sẽ được dùng lại. Việc connection bị đóng từ xa sớm hơn cũng có thể khiến client phải thay socket.

## 5. Cấu hình thực hành trên Apache HttpClient 5.6.x (classic)

Đoạn mã sau minh họa một HTTP client dùng chung cho ứng dụng tích hợp. Các con số chỉ là **điểm khởi đầu để thử nghiệm**, cần điều chỉnh theo tải thực tế và chính sách của đối tác.

~~~java
import java.io.IOException;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class KeepAliveClientExample {
    public static void main(String[] args) throws IOException {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(10))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .setIdleTimeout(Timeout.ofSeconds(60)) // 5.6+
                .setValidateAfterInactivity(TimeValue.ofSeconds(2))
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .setDefaultConnectionConfig(connectionConfig)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(10))
                .setConnectionKeepAlive(TimeValue.ofSeconds(30))
                .build();

        // Manager không được khai báo shared; client sở hữu tài nguyên.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build()) {

            for (int i = 0; i < 3; i++) {
                int status = client.execute(
                        new HttpGet("https://api.example.com/health"),
                        response -> response.getCode());

                System.out.println("HTTP status = " + status);
            }

            // Có thể quan sát số leased/available/pending qua manager.
            System.out.println("Pool = " + manager.getTotalStats());
        }
    }
}
~~~

### 5.1. Đọc cấu hình đúng ngữ nghĩa

| Dòng cấu hình | Ý nghĩa |
| --- | --- |
| `setConnectTimeout(3s)` | Giới hạn thiết lập kết nối mới; không phải timeout toàn bộ request |
| `setSocketTimeout(10s)` | Mức timeout I/O trên connection trong phạm vi áp dụng |
| `setTimeToLive(5m)` | Tuổi tối đa để reuse connection |
| `setIdleTimeout(60s)` | Giới hạn connection nhàn rỗi; API từ HttpClient 5.6 |
| `setValidateAfterInactivity(2s)` | Kiểm tra stale trước khi lease connection idle trên 2s |
| `setMaxConnTotal(100)` | Tối đa 100 connection trong pool |
| `setMaxConnPerRoute(20)` | Tối đa 20 connection cho một route |
| `setConnectionRequestTimeout(2s)` | Thời gian request chờ lấy connection từ pool |
| `setResponseTimeout(10s)` | Timeout chờ response theo ngữ nghĩa của HttpClient; không phải deadline của mọi retry |
| `setConnectionKeepAlive(30s)` | Giá trị keep-alive mặc định khi không có gợi ý từ server |
| `evictExpiredConnections()` | Dọn kết nối hết hạn chủ động bằng tác vụ nền |
| `try-with-resources` | Đóng client khi owner kết thúc |

`manager.getTotalStats()` trả thống kê cho pool; không cung cấp phân tích đầy đủ từng DNS/TCP/TLS step. Đối với endpoint production, client nên được tạo ở lifecycle ứng dụng hoặc dependency injection và đóng khi dừng, thay vì đặt `try-with-resources` trong mỗi method gọi API.

### 5.2. Vì sao dùng response handler?

`client.execute(request, responseHandler)` bảo đảm kết thúc xử lý response entity và giải phóng tài nguyên theo contract của classic HttpClient. Trong ví dụ chỉ lấy status, thư viện có thể tiêu thụ/discard response entity trước khi tái sử dụng connection. Khi cần xử lý body, hãy dùng handler đọc có giới hạn và validate schema.

Tránh cách:

~~~java
// Không nên tạo response rồi bỏ quên:
var response = client.execute(new HttpGet(url));
// ... thoát nhánh lỗi mà không close/consume response
~~~

Trong các bản HttpClient 5 mới, nhiều overload `execute(...)` trả `CloseableHttpResponse` đã bị đánh dấu deprecated; tài liệu khuyên dùng overload nhận `HttpClientResponseHandler`. Nếu thực sự cần giữ stream mở, phải dùng API thích hợp và đóng response trong mọi nhánh. Rò rỉ response có thể khiến `leased` tăng mãi dù mã keep-alive/TTL rất hợp lý.

### 5.3. Ownership của connection manager

Có hai mô hình:

- **Client sở hữu manager:** ví dụ ở trên không đặt `setConnectionManagerShared(true)`. Đóng client sẽ đóng các thành phần được nó quản lý, gồm tiến trình eviction của client.
- **Nhiều client cùng chia sẻ manager:** cần dùng cấu hình chia sẻ theo API và quy định một owner riêng chịu trách nhiệm đóng manager. Eviction từ builder khi manager shared có thể không chạy; owner phải lên lịch dọn pool và dừng scheduler rõ ràng.

Đừng đóng một manager đang được client khác sử dụng. Cũng đừng suy luận việc đóng một response sẽ đóng luôn connection manager.

## 6. Những khác biệt phiên bản 5.2–5.5 và 5.6

Các dự án dùng Apache HttpClient 5 có thể phụ thuộc phiên bản khác nhau do BOM Spring Boot hoặc thư viện nền. Không lấy tên major version `5` làm bảo đảm mọi method ở 5.6 đều tồn tại.

| Nhu cầu | HttpClient 5.6.x | Khi dùng bản 5.2–5.5 |
| --- | --- | --- |
| TTL | `ConnectionConfig.Builder.setTimeToLive(...)` | Có thể dùng `ConnectionConfig` (5.2+); tra API đúng minor |
| Validate after inactivity | `ConnectionConfig.Builder.setValidateAfterInactivity(...)` | Có thể dùng `ConnectionConfig` (5.2+); tra API đúng minor |
| Idle timeout tích hợp trên ConnectionConfig | `setIdleTimeout(...)` | **Không** sao chép dòng này: API được giới thiệu từ 5.6 |
| Dọn idle thủ công | `manager.closeIdle(TimeValue)` | Có thể dùng API dọn idle hiện có theo bản tương ứng |
| Dọn expired thủ công | `manager.closeExpired()` | Có thể dùng với pool classic có hỗ trợ |
| Eviction qua HttpClientBuilder | `evictExpiredConnections()` | Đối chiếu API builder đang dùng |

Một số API cũ như `PoolingHttpClientConnectionManagerBuilder.setConnectionTimeToLive(...)` hoặc `setValidateAfterInactivity(...)` ở **builder** đã deprecated và được thay bằng cấu hình qua `setDefaultConnectionConfig(ConnectionConfig)`. Bản mới nên dùng `ConnectionConfig` để các thông số liên quan đến lifetime nằm cùng một nơi.

Nếu tổ chức đang ở 5.5, ví dụ tương đương về mặt **ý định** là cấu hình TTL, validate-after-inactivity và keep-alive phù hợp rồi chạy dọn idle bằng scheduler do owner quản lý. Cần kiểm tra sự khác biệt của minor API trước khi áp dụng source code ở trên.

## 7. Các timeout khác với keep-alive và TTL

Một HTTP client thường có nhiều giới hạn thời gian đồng thời. Nhầm các giới hạn này là nguyên nhân thường gặp của cấu hình tưởng đúng nhưng vẫn bị treo.

| Tham số | Bắt đầu khi nào? | Khi vượt giới hạn |
| --- | --- | --- |
| `connectionRequestTimeout` | Request xếp hàng chờ lease từ pool | Thao tác có thể lỗi do hết quota pool, dù mạng/server còn tốt |
| `connectTimeout` | Bắt đầu mở connection mới | Lỗi kết nối; không suy luận server đã trả HTTP status |
| `responseTimeout` | Thời gian chờ response theo từng exchange | Lỗi timeout; không phải tự động giới hạn toàn bộ luồng retry |
| `socketTimeout` | Trong các thao tác I/O theo cấu hình | Timeout đọc/ghi tương ứng; không phải tuổi connection |
| `connectionKeepAlive` | Khi connection sẵn sàng giữ idle sau response | Không cho reuse quá thời lượng keep-alive |
| `timeToLive` | Từ lúc tạo connection | Connection không tiếp tục được reuse vượt tuổi cho phép |
| `idleTimeout` | Trong quãng không hoạt động | Connection quá lâu idle không đủ điều kiện reuse |
| `validateAfterInactivity` | Khi xem xét lease một connection đã idle | Quyết định có cần stale check; không trực tiếp là timeout request |

Giả sử `connectionRequestTimeout = 1s`, `connectTimeout = 3s` và `responseTimeout = 10s`. Nếu ứng dụng có ba lần retry, tổng thời gian có thể dài hơn 10 giây vì các ngưỡng không cùng phạm vi. Cần thêm **deadline tổng của caller**, giới hạn số lần retry và ngân sách chờ backoff.

Trong những trường hợp upload hoặc response streaming, việc nhận headers không luôn đồng nghĩa đã tiêu thụ xong body; có thể cần giới hạn thời gian/byte để đọc body. Khi request gửi một `POST` có side effect rồi timeout, server có thể đã xử lý. Không tự coi `SocketTimeoutException` hoặc `NoHttpResponseException` là bằng chứng giao dịch chưa xảy ra.

## 8. Dọn connection nhàn rỗi đúng cách

### 8.1. Hai cách dọn pool

**Cách A — dùng eviction do HttpClient quản lý:** cấu hình TTL/idle timeout trong `ConnectionConfig` và bật `evictExpiredConnections()`. Việc client được đóng đúng lifecycle là bắt buộc để dừng thread nền. Đây là cách thuận tiện khi client là owner của manager.

**Cách B — dùng scheduler của ứng dụng:** owner giữ manager và gọi:

~~~java
manager.closeExpired();
manager.closeIdle(TimeValue.ofSeconds(60));
~~~

Ví dụ này giả định `manager` là một connection manager đang hoạt động. Scheduler có thể chạy định kỳ theo chu kỳ hợp lý do nhóm vận hành chọn. Cần dừng scheduler khi ứng dụng dừng. Nếu cùng một pool được chia sẻ cho nhiều component, chỉ một owner nên quyết định dọn và đóng.

`closeIdle(...)` chủ động loại các connection có thời gian idle dài hơn ngưỡng chỉ định, dù những connection đó có thể chưa vượt TTL. `closeExpired()` dọn các entry đã hết hạn theo policy. Không nên dùng các lệnh này để “reset” toàn bộ pool liên tục hay chữa lỗi response không được giải phóng.

### 8.2. Tác động tới tài nguyên

Quá nhiều connection nhàn rỗi có thể tiêu thụ file descriptors, socket, trạng thái TLS, bộ nhớ quản lý và quota upstream. Nhưng dọn quá thường xuyên sẽ tăng số lần TCP/TLS handshake, latency và CPU.

Một connection đang **leased** cho request tích cực không phải là connection nhàn rỗi. Hoạt động eviction dành cho idle/expired pool entries không được dùng thay cho timeout của request đang chạy.

### 8.3. Chọn interval và ngưỡng ban đầu

Một chính sách ví dụ có thể là:

- Pool limit dựa trên concurrency và quota của upstream.
- Keep-alive mặc định 20–30 giây nếu server không chỉ dẫn; đọc gợi ý của server khi có.
- TTL 5–10 phút để tái tạo connection định kỳ.
- Idle timeout khoảng 30–60 giây nếu load balancer phía đối tác đóng sau 60–120 giây.
- Validate after inactivity sau 1–3 giây khi hệ thống thường có các đợt request cách nhau lâu.
- Eviction định kỳ theo yêu cầu thu hồi tài nguyên và tải thực tế.

**Đây không phải bộ giá trị chuẩn cho mọi hệ thống.** Nếu server timeout 10 giây hoặc client thường giữ kết nối hàng chục nghìn routes, các giá trị cần thay đổi. Thử nghiệm trước/sau về connection reuse, stale failures, latency, CPU, số socket và tỷ lệ timeout sẽ tốt hơn áp dụng một cấu hình “được truyền miệng”.

## 9. Stale connection: tại sao validate vẫn không đủ?

Một stale connection là socket vẫn được pool ghi nhận nhưng không còn sử dụng được như client mong đợi. Nguyên nhân thường gặp:

- Server hoặc load balancer đóng TCP connection khi nó idle.
- Proxy thay đổi routing, có chính sách NAT idle timeout hoặc reset socket.
- Server restart, triển khai mới hoặc node biến mất.
- Mất kết nối bất thường khiến client chưa nhận được tín hiệu đóng phù hợp.
- TLS termination ở proxy đóng kênh trong khi application chưa sử dụng lại.

~~~mermaid
sequenceDiagram
    participant C as HttpClient
    participant P as Connection pool
    participant L as Load balancer / proxy
    C->>L: GET /health trên TCP/TLS
    L-->>C: HTTP 200
    C->>P: Release connection
    Note over P,L: Connection idle
    L--xP: Proxy đóng socket do idle timeout
    C->>P: Lease để gửi request mới
    P->>P: isStale() nếu vượt ngưỡng validate
    alt Phát hiện kết nối không còn dùng được
        P-->>C: Bỏ socket cũ, tạo connection mới
    else Chưa phát hiện hoặc peer đóng sau check
        P-->>C: Trả connection được cho là hợp lệ
        C->>L: Request có thể gặp lỗi I/O
    end
~~~

**Validate after inactivity giảm xác suất gặp lỗi từ socket cũ, không triệt tiêu hoàn toàn race condition.** Một socket có thể hợp lệ tại lúc kiểm tra nhưng bị đóng ngay sau đó. Thậm chí nếu socket còn tốt, request có thể lỗi vì DNS, TLS, server quá tải hoặc proxy. Vì vậy vẫn cần xử lý exception, quan sát và retry policy theo tính idempotent của thao tác.

Các lỗi điển hình có thể gồm `NoHttpResponseException`, `SocketException: Connection reset`, lỗi I/O khi đọc response hoặc IOException khác. Không nên phân loại tất cả là “stale” chỉ từ tên exception; cùng lỗi có thể có nguyên nhân khác.

### 9.1. Có nên đặt validate threshold bằng 0?

Không nên đặt tùy tiện. Một số phiên bản/mô tả API quy định giá trị âm tắt validation, trong khi tài liệu quản lý connection 5.6 nêu giá trị không dương có thể tắt. Để tránh mơ hồ giữa minor versions, **chọn một ngưỡng dương rõ ràng** và test behavior của phiên bản thực tế. Việc yêu cầu kiểm tra mọi lần lease có thể tăng overhead mà không bảo đảm loại mọi lỗi.

### 9.2. TTL không sửa được mọi lỗi DNS

Khi dùng lại một connection đang mở, client không cần phân giải DNS cho lần gọi đó. TTL buộc pool thay connection cũ theo thời gian, nhưng **DNS caching** còn tùy JVM, hệ điều hành, proxy và resolver. Nếu có sự cố DNS failover, cần quan sát IP thực tế, TTL DNS và chính sách refresh của runtime bên cạnh TTL của connection.

## 10. Liên hệ với retry và xử lý lỗi

Một HTTP client tin cậy không nên “chữa” stale connection bằng cách retry mọi request vô hạn. Quyết định retry cần xét tầng lỗi, method, khả năng lặp lại và trạng thái nghiệp vụ:

| Sự kiện | Kết luận chắc chắn | Hành động gợi ý |
| --- | --- | --- |
| Pool đang full, hết hạn `connectionRequestTimeout` | Chưa lease được connection trong thời gian cho phép | Tìm nguyên nhân `leased/pending` cao, giới hạn concurrency |
| Connection idle bị phát hiện stale khi lease | Connection hiện tại không nên dùng lại | Thư viện có thể mở connection khác; theo dõi tần suất |
| Socket reset khi gửi GET | Exchange thất bại ở tầng truyền thông | Có thể retry hạn chế khi GET an toàn và còn deadline |
| Timeout sau khi gửi POST tạo thanh toán | Không rõ server đã commit hay chưa | Dùng idempotency key/đối soát; không retry mù |
| HTTP `429` | Có response HTTP, bị rate limit | Xem `Retry-After`, số attempt và hợp đồng |
| HTTP `503` | Có response từ server/gateway | Backoff có giới hạn, xét nguy cơ side effect |
| HTTP `200` nhưng dữ liệu không hợp đồng | Kết nối và HTTP không đủ bảo đảm nghiệp vụ | Báo lỗi hợp đồng, không suy ra là lỗi stale socket |

Đối với `GET`, retry có thể hợp lý nếu thao tác thực sự chỉ đọc và có deadline. Với `POST`, việc request chưa nhận response **không chứng minh server chưa tạo giao dịch**. Nếu upstream hỗ trợ `Idempotency-Key`, giữ nguyên key trong các attempt của cùng thao tác logic theo contract.

Các chính sách retry tự động của HttpClient cũng cần được kiểm soát. Không dựa vào thư viện để tự quyết định an toàn nghiệp vụ; cấu hình strategy phù hợp và test số request/side effect mà server thực tế nhận được. Một RetryStrategy có thể xử lý I/O failures trước khi caller nhìn thấy lỗi, nên metrics phải phân biệt **attempt** và **logical operation**.

## 11. Theo dõi pool để quyết định có nên chỉnh cấu hình

Những tín hiệu có ích:

~~~java
var stats = manager.getTotalStats();
System.out.println("leased=" + stats.getLeased());
System.out.println("available=" + stats.getAvailable());
System.out.println("pending=" + stats.getPending());
System.out.println("max=" + stats.getMax());
~~~

Tất cả các trường trong ví dụ thuộc phạm vi thống kê pool, không phải số kết nối socket ở toàn máy hay số HTTP/2 stream của một client khác.

| Tín hiệu | Điều có thể xảy ra | Bước kiểm chứng |
| --- | --- | --- |
| `pending` tăng, `leased` sát `max` | Pool thiếu capacity hoặc có request giữ connection quá lâu | Kiểm tra concurrency, response close, response timeout và downstream latency |
| `available` cao kéo dài | Nhiều connection nhàn rỗi | Xem nhu cầu thực, eviction, idle timeout và file descriptor |
| Số TCP/TLS handshake tăng mạnh | Keep-alive/TTL/idle ngắn, proxy đóng sớm hoặc reuse thất bại | So latency, proxy timeout và log connection close |
| Request đầu tiên sau giờ nghỉ lỗi nhiều | Stale reuse, server/proxy đóng idle | Kiểm tra validate threshold, idle timeout và network logs |
| Ổn định sau khi giảm keep-alive, nhưng latency tăng | Dùng connection mới nhiều hơn | Định lượng trade-off, không tối ưu một chỉ số |
| Thời gian chờ pool lớn nhưng server nhanh | Kẹt lease hoặc pool quá nhỏ | Theo dõi pool stats ở thời điểm cao điểm |
| Timeout sau POST tăng | Có nguy cơ trạng thái remote chưa xác định | Đối soát idempotency, server logs, retry count |

Khi tạo metrics, dùng `dependency`, `route template`, nhóm lỗi, status và pool name ổn định. Không dùng raw URL có query, access token, customer ID hay request ID làm metric label. Ghi correlation ID theo cơ chế tracing có kiểm soát để đối chiếu một sự cố cụ thể.

### 11.1. Phân biệt giới hạn kết nối và nghẽn dịch vụ đích

Tăng `maxConnPerRoute` có thể giảm thời gian chờ pool trong ngắn hạn, nhưng cũng làm tăng đồng thời request đến upstream. Nếu đối tác chỉ cho phép ít request, thay vì tăng pool vô hạn cần giới hạn concurrency, rate limit hoặc circuit breaker. Cấu hình connection pool phải phản ánh **năng lực của cả hai phía**.

## 12. Kiểm thử keep-alive, TTL, idle và stale bằng server có kiểm soát

Chỉ mock status `200` không thể chứng minh connection reuse. Cần HTTP test server thực hoặc proxy test có thể theo dõi connection ID, socket accept count và thời điểm đóng socket.

| Ca kiểm thử | Cách dựng tình huống | Kỳ vọng |
| --- | --- | --- |
| Reuse khi request liền nhau | Server HTTP/1.1 giữ connection, gọi GET hai lần | Có thể tái sử dụng cùng TCP connection nếu policy cho phép |
| `Connection: close` | Server trả header close | Request tiếp theo dùng connection mới |
| Keep-Alive timeout ngắn | Server trả `Keep-Alive: timeout=1`, gọi lại sau hơn 1 giây | Không reuse connection quá thời lượng được phép |
| TTL ngắn | TTL 2 giây, nhiều request trong 3–4 giây | Connection không được reuse sau khi hết tuổi theo policy |
| Idle timeout | Để socket available vượt idle threshold | Manager bỏ connection idle quá lâu khi xét reuse/eviction |
| Validate after inactivity | Server đóng socket idle trong lúc pool chưa biết | Manager cố kiểm tra stale trước lease sau ngưỡng |
| Race sau stale validation | Server đóng ngay sau thời điểm check | Client vẫn phải xử lý IOException; không giả định tuyệt đối |
| Manual eviction | Gọi `closeExpired()` và `closeIdle(...)` | Available sockets phù hợp bị dọn, không lẫn leased requests |
| Pool quota | Nhiều request chậm hơn `maxConnPerRoute` | Pending xuất hiện; `connectionRequestTimeout` có thể xảy ra |
| Response không consume | Giữ response stream không đóng | Leased không trở về như mong đợi; test dọn để tránh treo |
| Eviction background | Bật builder eviction, giữ client sống qua kỳ quét | Connection expired được dọn; khi close client thread nền dừng |
| Shared manager | Dùng manager shared, không chạy riêng scheduler | Không kỳ vọng builder eviction tự dọn theo chính sách shared |
| Fault retry POST | Server nhận request rồi cắt connection trước response | Hệ thống không tạo side effect trùng khi retry/đối soát |
| Proxy idle timeout | Proxy đóng kết nối sớm hơn client | Giảm stale failures bằng policy và xử lý transport lỗi |

### 12.1. Thứ tự quan sát quan trọng

Với test TTL hoặc idle timeout, cần phân biệt:

1. **Connection có thực sự được release về pool không?** Nếu response chưa đóng, test TTL sẽ bị nhiễu bởi connection leased.
2. **Server cho phép keep-alive không?** Nếu server đóng sau mọi response, không thể chứng minh pool reuse.
3. **Manager đang bật policy gì?** Phải xác nhận version Apache HttpClient và connection config thực tế.
4. **Khi nào connection được dọn?** Hết TTL về mặt chính sách khác với socket vật lý được đóng ngay tức thì. Eviction hoặc lần lease tiếp theo có thể là điểm tác động.
5. **Quan sát qua socket hoặc connection ID:** chỉ nhìn HTTP `200` không chứng minh được connection mới hay cũ.

### 12.2. Test không dựa hoàn toàn vào Thread.sleep

Các bài test cần đợi thời gian hết hạn nhưng cũng cần tránh chờ mơ hồ. Có thể dùng server có bộ đếm connection, latch để điều khiển thứ tự, hoặc đồng hồ giả ở tầng chính sách do ứng dụng sở hữu. Với cấu hình TTL ngắn và kiểm thử mạng thật, giữ khoảng đệm hợp lý và đặt deadline cho test để giảm flakiness. Không thay thế kiểm chứng I/O bằng mock thuần khiến kết luận về TCP connection reuse sai.

## 13. Vận hành với Spring RestClient/WebClient

Apache HttpClient 5 có thể là transport của Spring `RestClient` khi ứng dụng cấu hình `HttpComponentsClientHttpRequestFactory` với classic Apache HttpClient. Lúc đó:

- Các policy pool, keep-alive, TTL và stale validation thuộc **Apache HttpClient**/connection manager được đưa vào request factory.
- Cần xác định bean nào sở hữu `CloseableHttpClient` và manager để đóng đúng khi Spring context dừng.
- Không tạo factory/client/pool mới cho mỗi lần gọi API.
- Bên caller vẫn cần phân biệt HTTP error do Spring báo và transport IOException; chính sách retry phải thuộc tầng tích hợp phù hợp.

Với `WebClient`, không được mặc định nó sử dụng Apache classic connection manager: transport mặc định thường có thể là Reactor Netty tùy môi trường và cấu hình. Nếu dùng Apache async connector, cấu hình phải dựa trên `PoolingAsyncClientConnectionManager` và lifecycle của async client; ý nghĩa TTL/idle/validation tương tự nhưng API và thực thi khác classic.

Trong hệ thống có cả JDK `HttpClient`, Spring `RestClient`/`WebClient` và Apache HC5, không có một bộ knob chung áp dụng tự động cho mọi transport. Hãy xác minh **connection manager thực sự đang phục vụ request** trước khi điều chỉnh thông số.

## 14. Bài tập thiết kế: upstream đóng connection idle sớm

Một ứng dụng đặt vé gọi `https://booking.partner.example` bằng Apache HttpClient 5.6 classic:

- Ở giờ cao điểm, mỗi phút khoảng 1.000 GET và 100 POST.
- Ngoài giờ cao điểm, service có thể nghỉ giữa hai đợt request 2 phút.
- Proxy upstream đóng socket không hoạt động quá 45 giây.
- Mỗi POST tạo đơn có idempotency key được đối tác hỗ trợ.
- Pool hiện có `maxConnPerRoute=10`, `responseTimeout=10s`, không có số liệu `pending`.

Nhiệm vụ:

1. Đặt cấu hình ban đầu cho `connectionKeepAlive`, TTL, idle timeout và validate-after-inactivity. Giải thích vì sao chỉ đổi một giá trị `setKeepAliveStrategy(...)` chưa chắc giải quyết được stale socket.
2. Thu thập `leased/available/pending` trong giờ cao điểm, thời gian chờ lease, số TCP/TLS connection mới và tỉ lệ IOException ở request đầu sau giờ nghỉ.
3. Chạy test proxy đóng idle socket sau 45 giây; so sánh tình trạng trước/sau khi giới hạn idle reuse và validation.
4. Mô phỏng `POST` được upstream nhận nhưng response mất. Đảm bảo retry dùng cùng idempotency key hoặc tra cứu trạng thái, không tạo hai vé.
5. Xác minh đóng `CloseableHttpClient` và eviction worker khi service dừng. Nếu manager được shared, nêu rõ owner và scheduler.
6. Báo cáo trade-off: latency, số handshake, socket trong pool, failure rate và tài nguyên.

**Tiêu chí hoàn thành:** lựa chọn policy dựa trên số liệu/contract của upstream, giảm lỗi stale mà không gây bùng nổ kết nối, kiểm soát pool saturation và retry an toàn cho thao tác có side effect.

## 15. Checklist trước khi triển khai

1. Version HttpClient thực sự là bao nhiêu? `ConnectionConfig.setIdleTimeout(...)` chỉ có từ 5.6; không chép cấu hình này sang 5.2–5.5.
2. Client đang dùng classic pool hay async pool; HTTP/1.1 hay HTTP/2? Có proxy/connection manager shared không?
3. Server có đưa gợi ý `Keep-Alive: timeout` hoặc `Connection: close` không? Proxy có policy idle riêng không?
4. Keep-alive mặc định, TTL và idle timeout có được đặt theo tải và upstream không?
5. `validateAfterInactivity` có ngưỡng dương và đã được test với socket half-closed không?
6. Eviction chạy ở đâu, chu kỳ bao lâu, ai đóng scheduler và manager?
7. Response entity có được consume/close ở mọi nhánh, kể cả lỗi không?
8. Có theo dõi `leased/available/pending/max` và thời gian xin lease không?
9. Connect, response, socket, pool-lease và deadline nghiệp vụ có được phân biệt không?
10. Retry do stale socket/timeout có giữ idempotency và phân biệt lỗi mạng với HTTP/kinh doanh không?
11. Ngưỡng đã được kiểm thử với proxy, server đóng idle, response chậm và tải đồng thời chưa?
12. Log/metrics có loại token, query nhạy cảm và ID cardinality cao không?

## 16. Tài liệu đối chiếu API

- [Apache HttpComponents Client 5.6 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pool, TTL, idle timeout, validate-after-inactivity, eviction.
- [ConnectionConfig.Builder — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html): `setTimeToLive`, `setIdleTimeout`, `setValidateAfterInactivity`.
- [RequestConfig.Builder — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): `setConnectionKeepAlive`, `setConnectionRequestTimeout` và `setResponseTimeout`.
- [HttpClientBuilder — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): `evictExpiredConnections`, ownership và chú ý với shared manager.
- [CloseableHttpClient — Apache HttpClient 5.6 API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/CloseableHttpClient.html): overload nhận response handler giúp quản lý tài nguyên.

## 17. Ghi nhớ

- **Keep-alive** là thời lượng một kết nối HTTP có thể tiếp tục được giữ để dùng lại sau response, phụ thuộc server và chính sách client.
- **TTL** giới hạn tuổi tổng của connection từ lúc tạo, còn **idle timeout** giới hạn thời gian socket có thể nằm nhàn rỗi; hai giá trị không thay thế nhau.
- **Validate after inactivity** là ngưỡng để kiểm tra stale khi lease connection sau một quãng nghỉ. Nó không phải ping định kỳ và không loại bỏ hoàn toàn lỗi race với peer.
- **Eviction** chủ động dọn pool. Với shared manager, owner phải quản lý việc dọn và đóng tài nguyên; không trông chờ builder eviction của client.
- **Giải phóng response đúng cách** quyết định connection có quay về pool hay không. Pool đủ lớn vẫn có thể cạn nếu response bị bỏ quên.
- **Timeout và retry** cần được thiết kế riêng: không lấy TTL hay keep-alive làm deadline của request và không retry mù một `POST` sau lỗi I/O.
- **Đo lường trước khi tối ưu**: theo dõi pool, thời gian kết nối, handshake, tỉ lệ stale failure và tải upstream thay vì chọn thông số chỉ theo kinh nghiệm.

Thiết kế connection reuse tốt giúp Apache HttpClient 5 giảm chi phí TCP/TLS mà vẫn tránh giữ socket quá lâu, phát hiện kết nối cũ có vấn đề và xử lý các tình huống mạng bất thường một cách có kiểm soát trong hệ thống tích hợp dịch vụ.

