# HTTP keep-alive và tái sử dụng kết nối

## 1. HTTP keep-alive là gì?

HTTP keep-alive, còn gọi là *persistent connection*, cho phép client gửi nhiều cặp request–response trên cùng một kết nối TCP. Sau khi server trả lời một request, kết nối vẫn được giữ mở trong một khoảng thời gian để client có thể gửi request tiếp theo mà không phải thiết lập lại kết nối.

Với HTTP/1.1, kết nối mặc định là persistent. Client hoặc server có thể kết thúc kết nối bằng header `Connection: close`. Với HTTP/1.0, hành vi mặc định thường là đóng kết nối sau mỗi response; cơ chế `Connection: keep-alive` được dùng như một phần mở rộng để yêu cầu giữ kết nối.

Ví dụ, trình duyệt tải trang có thể gửi request lấy HTML, sau đó lần lượt yêu cầu CSS, JavaScript và ảnh đến cùng origin. Khi kết nối HTTP/1.1 được tái sử dụng, các request này có thể đi qua cùng một TCP connection thay vì thực hiện lại TCP handshake và, với HTTPS, TLS handshake cho từng tài nguyên.

```text
Client                         Tomcat
  |                               |
  |------ GET /index.html ------->|
  |<----- 200 OK + HTML ----------|
  |                               |  Kết nối vẫn mở
  |------ GET /app.css ---------->|
  |<----- 200 OK + CSS -----------|
  |                               |  Cùng TCP connection
  |------ GET /app.js ----------->|
  |<----- 200 OK + JavaScript ----|
  |                               |
  |------ GET /next ------------->|
  |       Connection: close       |
  |<----- 200 OK -----------------|
  |             TCP đóng          |
```

Keep-alive là chính sách ở tầng HTTP về việc tiếp tục sử dụng kết nối. Nó khác với TCP keepalive (`SO_KEEPALIVE`), vốn là cơ chế ở tầng TCP/operating system gửi probe để phát hiện peer hoặc đường truyền đã mất phản hồi. Bật TCP keepalive không tự động làm cho HTTP request được tái sử dụng; ngược lại, HTTP persistent connection vẫn có thể hoạt động khi TCP keepalive chưa được bật.

## 2. Điều gì xảy ra trong một kết nối persistent?

Trong HTTP/1.1, client và server trao đổi nhiều message nối tiếp trên cùng kết nối. Hai bên phải xác định chính xác điểm kết thúc của từng message để biết byte tiếp theo thuộc request hoặc response nào. Các cách đóng khung body phổ biến gồm:

- `Content-Length`: chỉ rõ số byte của message body. Giá trị là số byte, không phải số ký tự.
- `Transfer-Encoding: chunked`: body được truyền thành các chunk; chunk có độ dài bằng 0 đánh dấu kết thúc body.
- Một số response được phân định bằng việc đóng kết nối. Khi việc đóng kết nối là dấu hiệu kết thúc body, kết nối đó không thể tiếp tục dùng cho response kế tiếp.

Vì vậy, chỉ giữ socket mở là chưa đủ. Message framing phải rõ ràng và không mâu thuẫn. Tomcat thường tự quản lý việc tạo header và framing response dựa trên cách ứng dụng ghi dữ liệu. Ứng dụng Servlet nên dùng API `HttpServletResponse`, không tự đặt `Transfer-Encoding` hoặc tự thao tác socket để ép keep-alive.

Các header thường gặp:

| Header | Ý nghĩa |
|---|---|
| `Connection: close` | Yêu cầu đóng kết nối sau message hiện tại. |
| `Connection: keep-alive` | Cách yêu cầu giữ kết nối thường gặp trong HTTP/1.0; không cần thiết cho HTTP/1.1. |
| `Keep-Alive: timeout=..., max=...` | Gợi ý về thời gian nhàn rỗi hoặc số request; không phải cam kết rằng kết nối sẽ luôn tồn tại đến giới hạn đó. |

Trong HTTP/1.1, client không cần gửi `Connection: keep-alive` cho mỗi request. Kết nối persistent là mặc định trừ khi có chỉ thị đóng kết nối hoặc điều kiện giao thức buộc phải đóng. Các header `Connection` và `Keep-Alive` là hop-by-hop; proxy phải xử lý chúng theo từng chặng kết nối, không chuyển tiếp một cách máy móc như header end-to-end.

## 3. Lợi ích và giới hạn của tái sử dụng kết nối

Tái sử dụng kết nối giúp giảm chi phí thiết lập kết nối. Client tránh nhiều lần TCP handshake; với HTTPS, client còn có thể tránh nhiều lần TLS handshake và xác thực chứng thư. Điều này giảm độ trễ, CPU cho TLS, số kết nối ngắn hạn và lượng gói tin điều khiển. Lợi ích rõ nhất thường xuất hiện khi một client gọi nhiều endpoint trên cùng origin trong khoảng thời gian gần nhau.

Keep-alive cũng có chi phí. Mỗi kết nối nhàn rỗi vẫn chiếm socket, file descriptor, bộ nhớ và một phần giới hạn connection của server. Nếu timeout quá dài hoặc client mở quá nhiều kết nối, Tomcat và hệ điều hành có thể phải giữ nhiều tài nguyên không tạo ra request hữu ích. Nếu timeout quá ngắn, kết nối bị đóng trước khi request tiếp theo đến và client phải kết nối lại thường xuyên.

Tái sử dụng chỉ xảy ra khi các điều kiện cần thiết được đáp ứng:

1. Client và server không yêu cầu đóng kết nối (`Connection: close`).
2. Request và response có ranh giới message rõ ràng; response không dùng cách đóng socket để phân định body.
3. Client đã đọc hết response body hoặc đã xử lý phần body còn lại theo cơ chế của thư viện HTTP. Nếu client bỏ dở việc đọc body, thư viện có thể phải đóng kết nối thay vì trả nó về pool.
4. Kết nối chưa bị Tomcat, client, proxy, load balancer hoặc thiết bị mạng đóng do timeout hay giới hạn khác.
5. Kết nối vẫn phù hợp với route, origin, trạng thái TLS và chính sách pool của client.

Không nên giả định một kết nối sẽ sống mãi. Server có thể đóng kết nối nhàn rỗi để giải phóng tài nguyên; client phải xử lý việc kết nối bị đóng và thiết lập kết nối mới khi cần.

## 4. Tomcat quản lý keep-alive như thế nào?

Đối với HTTP/1.1, Tomcat xử lý keep-alive ở tầng Connector, thường thông qua HTTP/1.1 Connector như `Http11NioProtocol`. Connector nhận socket, phân tích request, chuyển công việc xử lý đến bộ xử lý request/Executor và quyết định có tiếp tục chờ request tiếp theo trên kết nối hay không.

Với NIO, kết nối nhàn rỗi được theo dõi bằng cơ chế I/O không đồng bộ của endpoint. Một kết nối persistent đang chờ request tiếp theo không đồng nghĩa với việc một servlet thread phải bị giữ bận trong toàn bộ thời gian chờ. Khi có dữ liệu và cần xử lý request, Tomcat mới sử dụng luồng xử lý phù hợp. Đây là lý do cần phân biệt giới hạn số kết nối với giới hạn số request đang được xử lý đồng thời.

Các thuộc tính Connector thường liên quan trực tiếp đến keep-alive:

| Thuộc tính | Tác dụng | Cách hiểu khi vận hành |
|---|---|---|
| `keepAliveTimeout` | Thời gian Tomcat chờ request kế tiếp trên một kết nối sau khi response trước đã hoàn tất. | Timeout quá thấp làm giảm cơ hội tái sử dụng; quá cao giữ nhiều socket nhàn rỗi. |
| `maxKeepAliveRequests` | Số request tối đa được xử lý trên một kết nối persistent. | Giới hạn số request trên mỗi connection; đặt `1` sẽ tắt việc tái sử dụng theo HTTP/1.1. |
| `connectionTimeout` | Thời gian chờ dữ liệu request ban đầu sau khi chấp nhận kết nối; phạm vi chi tiết phụ thuộc cấu hình Connector. | Không nhầm với thời gian xử lý servlet hoặc timeout chờ request kế tiếp sau response. |
| `maxConnections` | Số kết nối đồng thời tối đa mà endpoint quản lý. | Giới hạn connection, bao gồm cả một số kết nối đang nhàn rỗi. |
| `acceptCount` | Độ dài hàng đợi chờ khi số kết nối đang xử lý đã chạm giới hạn. | Không phải số request mà Tomcat có thể xử lý đồng thời. |
| `maxThreads` | Số luồng xử lý request tối đa của Connector khi không dùng Executor riêng. | Liên quan đến công việc đang chạy; không phải giới hạn số socket persistent. |

Ví dụ cấu hình minh họa trong `conf/server.xml`:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    acceptCount="100"
    maxThreads="200" />
```

Đây là giá trị ví dụ để minh họa cách cấu hình, không phải khuyến nghị áp dụng nguyên trạng cho mọi hệ thống. Hãy đối chiếu tài liệu đúng phiên bản Tomcat và tải thực tế. Nếu Connector tham chiếu một Executor dùng chung, giới hạn luồng được cấu hình ở Executor; `maxThreads` trên Connector có thể không còn là nơi quyết định số luồng. Các giá trị mặc định và hỗ trợ thuộc tính cũng có thể khác theo phiên bản hoặc loại Connector.

### Phân biệt các giới hạn quan trọng

Giả sử Tomcat cho phép 8.000 kết nối nhưng chỉ có 200 request thread. Điều đó không có nghĩa 8.000 request được chạy đồng thời. Nhiều kết nối có thể đang chờ request tiếp theo, trong khi số thread thực sự xử lý servlet bị giới hạn. Ngược lại, nếu số kết nối đạt `maxConnections`, client mới có thể phải chờ trong hàng đợi `acceptCount` hoặc gặp lỗi kết nối, ngay cả khi một số request thread đang rảnh.

Khi điều chỉnh cấu hình, cần xem đồng thời số kết nối đang mở, số request đang xử lý, thời gian xử lý, kích thước hàng đợi, giới hạn file descriptor của hệ điều hành và khả năng của proxy phía trước.

## 5. Client pool và reverse proxy

Tomcat quyết định thời gian giữ kết nối ở phía server, nhưng khả năng tái sử dụng còn phụ thuộc client. Một client HTTP nên dùng connection pool hoặc một HTTP client có vòng đời đủ dài để tái sử dụng pool. Nếu ứng dụng Java tạo mới `HttpClient` cho từng request, nó làm mất phần lớn lợi ích của pool ở cấp ứng dụng.

Ví dụ với Java `HttpClient`, tạo một client dùng chung thay vì khởi tạo lại trong từng lời gọi:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class TomcatApiClient {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    private TomcatApiClient() {}

    public static HttpResponse<String> get(String url)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .GET()
                .build();

        return CLIENT.send(request,
                HttpResponse.BodyHandlers.ofString());
    }
}
```

Thư viện HTTP quản lý pool, chọn kết nối phù hợp và có thể tự thương lượng HTTP/2. Ứng dụng cần đọc hoặc tiêu thụ response body theo API của thư viện để kết nối có cơ hội quay lại pool. Với thư viện khác như Apache HttpClient hoặc OkHttp, hãy cấu hình giới hạn pool, thời gian sống và cơ chế loại bỏ kết nối nhàn rỗi theo tài liệu của thư viện đó.

Trong hệ thống có Nginx, Apache HTTP Server, ingress controller hoặc load balancer, có thể tồn tại nhiều chặng kết nối độc lập: client–proxy và proxy–Tomcat. Mỗi chặng có timeout và pool riêng. Nếu proxy giữ kết nối backend lâu hơn thời gian Tomcat cho phép, proxy có thể thử tái sử dụng một socket mà Tomcat đã đóng; biểu hiện thường gặp là lỗi reset hoặc lỗi kết nối xảy ra không ổn định ở request đầu tiên sau một khoảng nhàn rỗi.

Hãy so sánh timeout nhàn rỗi giữa các chặng và cấu hình proxy ngừng dùng kết nối trước khi phía server đóng nó, hoặc để phía server giữ kết nối lâu hơn timeout nhàn rỗi của pool proxy với một khoảng dự phòng. Đồng thời cấu hình retry phù hợp cho request có thể retry an toàn; không retry mù các request ghi dữ liệu hoặc thao tác không idempotent vì có thể tạo tác dụng phụ trùng lặp.

## 6. HTTP/1.1 khác HTTP/2 ở điểm nào?

Với HTTP/1.1, một kết nối persistent thường xử lý các request theo thứ tự. HTTP/1.1 có cơ chế pipelining nhưng ít được sử dụng rộng rãi; các request/response trên cùng kết nối vẫn chịu ảnh hưởng của head-of-line blocking ở tầng HTTP/1.1.

HTTP/2 vẫn tái sử dụng một kết nối TCP/TLS, nhưng chia trao đổi thành nhiều stream. Nhiều request và response có thể được truyền xen kẽ trên cùng kết nối, giúp giảm nhu cầu mở nhiều kết nối song song cho cùng origin. HTTP/2 có flow control và cơ chế quản lý stream riêng; keep-alive ở đây không còn được điều khiển bằng `Connection: keep-alive`.

Các header hop-by-hop như `Connection` và `Keep-Alive` không được phép xuất hiện trong HTTP/2. Nếu cần kiểm tra liveness của kết nối HTTP/2, giao thức có frame `PING`; cơ chế này khác với HTTP/1.1 persistent connection và khác TCP keepalive của hệ điều hành.

Tomcat có thể hỗ trợ HTTP/2 qua cấu hình `Http2Protocol` trên Connector phù hợp. Cấu hình cụ thể phụ thuộc phiên bản Tomcat, TLS, ALPN và cách triển khai phía trước. Cần kiểm tra protocol thực tế được thương lượng giữa client và server; không suy ra HTTP/2 chỉ từ việc website dùng HTTPS.

## 7. Keep-alive không phải HTTP session

HTTP keep-alive quản lý vòng đời của kết nối mạng. `HttpSession` quản lý trạng thái phiên người dùng ở tầng ứng dụng. Hai khái niệm này độc lập:

- Một `HttpSession` có thể tiếp tục tồn tại qua nhiều TCP connection khác nhau, miễn là client gửi định danh phiên hợp lệ, thường là cookie `JSESSIONID`.
- Một TCP connection persistent có thể mang nhiều request; mỗi request vẫn phải được xác định người dùng và session theo cookie hoặc cơ chế xác thực tương ứng.
- Đóng kết nối không đồng nghĩa với việc xóa `HttpSession`. Session hết hạn theo chính sách session timeout hoặc bị ứng dụng kết thúc.

Vì vậy, không nên dùng việc đóng keep-alive để đăng xuất người dùng, cũng không nên giả định một người dùng luôn gắn với một TCP connection duy nhất.

## 8. Cách lựa chọn và điều chỉnh timeout

Khi chọn `keepAliveTimeout`, hãy bắt đầu từ mẫu lưu lượng thực tế: khoảng thời gian giữa các request liên tiếp của cùng client, số kết nối nhàn rỗi, chi phí TLS handshake và giới hạn tài nguyên. Timeout ngắn phù hợp với hệ thống có lượng kết nối lớn và ít request tiếp theo; timeout dài có ích khi client thường gửi nhiều request gần nhau. Không có một giá trị tối ưu chung cho mọi ứng dụng.

Một quy trình điều chỉnh thực tế:

1. Đo tỷ lệ request có thể dùng lại kết nối và số lần thiết lập TCP/TLS mới trước khi đổi cấu hình.
2. Kiểm tra timeout ở client, proxy, load balancer và Tomcat; xác định chặng nào đóng kết nối trước.
3. Thay đổi từng tham số trong môi trường thử nghiệm hoặc theo từng đợt triển khai nhỏ.
4. Theo dõi độ trễ p50/p95/p99, throughput, CPU, số kết nối mở, số request đang xử lý, file descriptor và lỗi reset/timeout.
5. Chạy thử tải có cả trường hợp nhiều request trên cùng kết nối và trường hợp kết nối mới, với cùng nội dung và mức tải để so sánh công bằng.

`maxKeepAliveRequests` giúp giới hạn số request trên một kết nối. Giới hạn này có thể hữu ích để luân chuyển kết nối định kỳ và giảm thời gian sống của một socket, nhưng giá trị quá thấp làm tăng handshake và chi phí tạo kết nối. Đặt bằng `1` sẽ vô hiệu hóa việc tái sử dụng HTTP/1.1; chỉ nên dùng để chẩn đoán hoặc khi có lý do vận hành rõ ràng.

## 9. Giám sát và xử lý sự cố

Khi keep-alive hoạt động không như mong đợi, hãy tìm nguyên nhân ở cả client, Tomcat và proxy:

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| TCP/TLS handshake xuất hiện quá thường xuyên | Client không dùng pool; server hoặc proxy gửi `Connection: close`; `maxKeepAliveRequests` quá thấp; timeout quá ngắn. | Kiểm tra log client, header response, cấu hình pool và số lần kết nối mới. |
| Request đầu tiên sau thời gian nhàn rỗi bị reset | Client hoặc proxy giữ socket lâu hơn server; thiết bị mạng đã loại bỏ kết nối nhàn rỗi. | Đối chiếu timeout từng chặng, log Connector và cơ chế loại bỏ kết nối cũ trong pool. |
| Số kết nối mở cao nhưng CPU thấp | Nhiều kết nối persistent đang nhàn rỗi hoặc pool mở quá rộng. | Theo dõi connection count, file descriptor, timeout và số kết nối theo client. |
| Client mới bị từ chối hoặc chờ lâu | Đạt `maxConnections`, hàng đợi accept đầy hoặc giới hạn tài nguyên hệ điều hành. | Kiểm tra Connector, `acceptCount`, giới hạn file descriptor, backlog và log hệ thống. |
| Thread pool bận dù số kết nối không cao | Request xử lý lâu, I/O đồng bộ hoặc tác vụ ứng dụng chiếm thread. | Xem `currentThreadsBusy`, thread dump, thời gian xử lý và các lời gọi phụ thuộc. |

Tomcat cung cấp JMX MBeans cho Connector/ThreadPool và bộ thống kê request. Tên MBean và thuộc tính quan sát được phụ thuộc loại Connector, Executor và phiên bản. Nên theo dõi ít nhất số kết nối, số thread đang bận, giới hạn thread/kết nối, thời gian xử lý request, lỗi và lưu lượng byte. Kết hợp với access log, log proxy và metric của hệ điều hành để xác định chặng thực sự đóng kết nối.

Có thể dùng một tiến trình `curl` để quan sát hành vi HTTP/1.1 và thông tin tái sử dụng kết nối:

```bash
curl -v --http1.1 https://example.com/one https://example.com/two
```

Thay `example.com` bằng endpoint thử nghiệm của hệ thống. Trong verbose output, quan sát việc client tạo kết nối mới hay tái sử dụng kết nối có sẵn. Có thể so sánh với request chủ động đóng kết nối:

```bash
curl -v --http1.1 -H "Connection: close" https://example.com/one
```

Không dùng một lần chạy `curl` làm bằng chứng duy nhất cho hiệu năng production. Hãy kết hợp kiểm tra header, log, metric và bài thử tải đại diện.

## 10. Lưu ý khi triển khai ứng dụng Servlet

Ứng dụng Servlet không cần tự bật keep-alive cho từng response. Connector của Tomcat chịu trách nhiệm quản lý kết nối HTTP. Ứng dụng nên tập trung vào việc tạo response hợp lệ, ghi body đúng API, không tự đóng socket và không thêm `Connection: keep-alive` một cách tùy tiện.

Một số kiểu response có vòng đời dài như Server-Sent Events hoặc streaming giữ kết nối bận trong thời gian dài. Với HTTP/1.1, response đang mở chưa kết thúc nên connection đó không thể đồng thời xử lý một response thông thường khác. Với HTTP/2, các stream có thể cùng tồn tại trên một connection, nhưng vẫn phải tính đến giới hạn stream và tài nguyên. WebSocket là một giao thức được nâng cấp từ HTTP handshake; sau khi upgrade, vòng đời kết nối do giao thức WebSocket quản lý, không còn là chuỗi HTTP request–response thông thường.

Khi triển khai production, hãy kiểm tra cả đường đi thực tế qua TLS terminator và reverse proxy. Một ứng dụng có thể dùng HTTP/2 ở phía client nhưng proxy lại dùng HTTP/1.1 đến Tomcat; khi đó mỗi chặng có đặc tính keep-alive riêng. Cấu hình đúng là cấu hình phù hợp với toàn bộ đường đi, mức tải và giới hạn tài nguyên của hệ thống.

## 11. Checklist vận hành

- Xác định giao thức đang dùng trên từng chặng: HTTP/1.1 hay HTTP/2.
- Xác nhận client tái sử dụng một HTTP client/connection pool có vòng đời phù hợp.
- Kiểm tra response framing và các chỉ thị `Connection: close`.
- Đặt `keepAliveTimeout` và `maxKeepAliveRequests` theo lưu lượng đo được.
- Phân biệt `maxConnections`, `acceptCount` và `maxThreads` khi xử lý giới hạn tải.
- Đồng bộ timeout nhàn rỗi giữa Tomcat, proxy, load balancer và client pool.
- Theo dõi connection count, thread bận, độ trễ, lỗi reset và file descriptor.
- Kiểm tra hành vi khi peer đóng socket và bảo đảm client có thể kết nối lại an toàn.

Keep-alive giúp giảm chi phí mạng khi nhiều request có thể chia sẻ cùng một kết nối. Hiệu quả thực tế phụ thuộc vào framing HTTP chính xác, client pool, timeout ở từng chặng và cách Tomcat phân bổ tài nguyên cho kết nối cũng như request đang chạy.
