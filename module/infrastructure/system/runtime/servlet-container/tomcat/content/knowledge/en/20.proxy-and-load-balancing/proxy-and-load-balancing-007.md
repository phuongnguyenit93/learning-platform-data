# Đồng bộ timeout và giới hạn request giữa các tầng

Một ứng dụng Java triển khai trên Apache Tomcat thường không nhận request trực tiếp từ trình duyệt. Request có thể đi qua CDN, Web Application Firewall (WAF), load balancer, reverse proxy, Tomcat Connector, servlet/filter, thư viện HTTP client rồi tới database hoặc một service khác. **Mỗi tầng có đồng hồ timeout, hàng đợi, bộ đệm và giới hạn kích thước riêng**. Nếu các giới hạn này được đặt độc lập, người dùng có thể thấy 413, 400, 408, 499, 502 hoặc 504 dù ứng dụng cuối cùng vẫn xử lý thành công, hoặc ngược lại, request đã bị proxy đóng trong khi thread Tomcat tiếp tục bận.

Đồng bộ timeout và request limit không có nghĩa đặt cùng một con số ở tất cả các tầng. Connection timeout, read-idle timeout, keep-alive timeout, deadline toàn request, giới hạn header và kích thước payload **đo những thứ khác nhau**. Một thiết kế đúng phải phân biệt rõ ý nghĩa của từng tham số, chọn ngân sách thời gian theo nghiệp vụ và giữ quyền kiểm soát khi quá tải. Sau đó phải kiểm chứng bằng request thật, log ở nhiều tầng và phép đo dưới tải.

Bài học thuộc chương **Proxy và cân bằng tải** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Module học kiến trúc và vận hành Tomcat như servlet container cho ứng dụng Java, từ connector, vòng đời servlet, classloader, WAR, session và JNDI đến TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài này tập trung vào việc làm cho những tầng mạng và ứng dụng cùng hiểu một yêu cầu dịch vụ, tránh timeouts/limits mâu thuẫn và hỗ trợ rollout, rollback có kiểm chứng.

## 1. Bức tranh end-to-end

Một topology thường gặp:

~~~mermaid
flowchart LR
    C[Browser / API client] --> L[Edge LB / CDN / WAF]
    L --> P[Nginx / HAProxy]
    P --> T[Tomcat Connector]
    T --> S[Servlet / framework]
    S --> H[Outbound HTTP client]
    S --> D[(Database)]
    H --> X[Service phụ thuộc]
~~~

Không phải hệ thống nào cũng có đủ các tầng trong sơ đồ. Có cụm dùng cloud load balancer chuyển trực tiếp tới Tomcat, có cụm Nginx terminate TLS và forward HTTP, có hệ thống dùng AJP thay vì HTTP, hoặc proxy sidecar nằm cạnh ứng dụng.

Mỗi tầng có thể chặn request trước khi đến Tomcat:

| Tầng | Timeout thường gặp | Giới hạn thường gặp |
|---|---|---|
| API client | Connect, request deadline, socket read | Upload size, retry budget |
| Edge LB/CDN/WAF | Idle connection, backend response, request timeout tùy sản phẩm | Body/header limit, connection/rate limits |
| Reverse proxy | Client header/body read, upstream connect/send/read, keep-alive | client_max_body_size, header buffers, buffer capacity |
| Tomcat Connector | connectionTimeout, keepAliveTimeout, upload timeout tùy cấu hình | maxConnections, maxThreads, maxHttpRequestHeaderSize, maxParameterCount |
| Servlet/framework | Async timeout, request/deadline/interceptor timeout | Multipart config, validation, per-endpoint quotas |
| HTTP client/DB | Pool wait, connect, response/read, query timeout | Pool size, payload limit, số kết nối |

**Nguyên tắc:** xác định tầng nào phát sinh lỗi trước. Không sửa Tomcat connectionTimeout khi request bị proxy từ chối do client_max_body_size; cũng không chỉ nâng proxy_read_timeout nếu database query mắc kẹt không có timeout.

## 2. Ba loại thời gian phải tách rời

### 2.1. Connect timeout

Connect timeout giới hạn thời gian thiết lập kết nối TCP tới endpoint tiếp theo, có thể bao gồm hoặc không bao gồm các pha khác tùy thư viện. Ví dụ Nginx proxy_connect_timeout giới hạn thời gian chờ kết nối tới upstream Tomcat, **không phải thời gian Servlet được phép chạy**.

Một kết nối đã thiết lập thành công trong 10 ms vẫn có thể đợi 50 giây để đọc response. Tăng connect timeout lên 60 giây không khắc phục một Servlet xử lý chậm sau khi TCP đã kết nối.

### 2.2. Idle/read/write timeout

Read timeout thường giới hạn **khoảng thời gian không nhận thêm dữ liệu** ở một pha đọc. Với Nginx proxy_read_timeout, timeout áp dụng giữa hai lần đọc liên tiếp từ upstream, không phải deadline tổng để nhận toàn bộ response.

Ví dụ Tomcat gửi một byte mỗi 20 giây và proxy_read_timeout là 30 giây: một response kéo dài vài phút có thể không kích hoạt timeout này vì từng khoảng nghỉ đều dưới 30 giây.

Tương tự, timeout ghi dữ liệu xuống upstream hoặc client có thể đo khoảng chờ giữa các thao tác gửi, không phải thời lượng toàn bộ request/response.

### 2.3. Deadline toàn request

**Deadline** là thời điểm cuối cùng một yêu cầu nghiệp vụ phải có kết quả. Ví dụ API đồng bộ cần hoàn tất trong tối đa 50 giây từ lúc được ứng dụng tiếp nhận, bao gồm gọi database, service phụ thuộc và xử lý dữ liệu.

Một deadline có thể được ứng dụng thực thi thông qua cancellation token, context deadline, interceptor hoặc framework-specific timeout. Không thể chỉ dùng Tomcat connectionTimeout để tạo deadline nghiệp vụ, vì thuộc tính này chủ yếu liên quan đến đọc kết nối/request line, không phải giới hạn tổng thời gian xử lý đồng bộ trong Servlet.

### 2.4. Keep-alive timeout

HTTP keep-alive timeout là thời gian socket có thể ở trạng thái chờ **request tiếp theo** trên một kết nối tái sử dụng, không phải thời gian cho request đang xử lý.

Tomcat keepAliveTimeout và Nginx keepalive_timeout nói đến vòng đời kết nối nhàn rỗi ở những phía khác nhau. Hai con số không cần bằng nhau, nhưng phải phù hợp chiến lược connection pooling và tránh socket bị đóng sớm dẫn tới reconnect/reset quá thường xuyên.

### 2.5. Bảng phân biệt nhanh

| Khái niệm | Đồng hồ bắt đầu ở đâu? | Không nên hiểu nhầm thành |
|---|---|---|
| TCP connect | Khi thiết lập kết nối tới peer | Thời gian xử lý nghiệp vụ |
| Header read | Khi chờ request headers | Thời gian đọc toàn bộ upload và response |
| Request body read | Khi chờ body từ client hoặc gửi upstream | Deadline của API |
| Upstream read-idle | Khi chờ dữ liệu response từ upstream | Tổng thời gian response |
| Application deadline | Khi logic đặt hạn hoàn tất nghiệp vụ | Timeout của connection idle |
| Keep-alive idle | Sau request trên kết nối tái sử dụng | Timeout của request đang chạy |
| Queue wait | Khi chưa có tài nguyên để xử lý request | Connect timeout của backend |

## 3. Vẽ timeline trước khi chọn con số

Giả sử request đồng bộ từ client qua Nginx tới Tomcat rồi database:

~~~text
0 ms           8 ms          20 ms          300 ms       1 500 ms
|---------------|--------------|---------------|-------------|
Client -> LB   LB -> Nginx    Nginx -> Tomcat  App -> DB   Response

Các khoảng còn có thể gồm:
- TLS handshake và xác minh chứng chỉ.
- Chờ kết nối hoặc thread rảnh tại proxy/Tomcat.
- Đọc header/body của client.
- Buffering request ở reverse proxy.
- Thực hiện auth, filter, JDBC query, outbound HTTP call.
- Streaming hoặc buffering response về client.
~~~

Thời gian đo tại mỗi tầng có điểm bắt đầu/kết thúc khác nhau. Chẳng hạn ứng dụng báo xử lý 1.2 giây nhưng client thấy 2.5 giây vì còn thời gian upload, queueing, network và tải response.

### 3.1. Công thức ngân sách sơ bộ

Với một API không streaming, có thể dự trù:

~~~text
Tổng latency quan sát tại client
  ≈ TLS/network + ingress queue
    + request transfer/buffering
    + app queue + business processing
    + response transfer + proxy overhead
~~~

Đây là công thức mô tả, **không** dùng để cộng thời gian timeout thành một deadline. Timeout có thể chồng lấn nhau; một số phase diễn ra song song. Tổng client latency nên được đo bằng tracing hoặc benchmark thay vì lấy phép cộng máy móc của các thuộc tính.

### 3.2. Phải chọn mục tiêu nghiệp vụ trước

Ví dụ yêu cầu vận hành của endpoint /api/orders:

- p95 latency dưới 800 ms ở tải bình thường.
- p99 dưới 2 giây khi hệ thống khỏe.
- Sự cố phụ thuộc không làm request treo quá 50 giây.
- Response 5xx có kiểm soát khi vượt deadline.
- Các request quá lớn phải bị chặn trước khi làm cạn heap/disk.

Những mục tiêu này là **ví dụ giả định**, không phải SLO mặc định cho mọi ứng dụng. Với upload 2 GiB, long polling hay báo cáo chạy vài phút, cần thiết kế đường xử lý riêng, không dùng nguyên timeout của API truy vấn nhỏ.

## 4. Đồng bộ ngân sách thời gian theo cùng một operation

Thay vì đặt mọi timeout bằng 60 giây, hãy mô tả các operation:

| Operation | Tầng điều khiển | Mục tiêu ví dụ |
|---|---|---|
| Mở TCP từ proxy tới Tomcat | Nginx proxy_connect_timeout | 3 giây |
| Chờ database connection | JDBC pool acquisition timeout | 2 giây |
| Chạy query thường | Driver/query timeout phù hợp | 15 giây |
| Gọi HTTP dependency | HTTP client connect/read/deadline | 20–25 giây |
| Hoàn tất nghiệp vụ đồng bộ | Application deadline | 50 giây |
| Chờ bytes response từ Tomcat | Nginx proxy_read_timeout | 65 giây idle |
| Chờ kết nối nhàn rỗi ở edge | LB idle timeout | Ví dụ 75 giây nếu backend response không phát dữ liệu trong khoảng ngắn hơn |

Số liệu trong bảng chỉ minh họa cách chọn **operation-specific budgets**. Cần đo và điều chỉnh theo workload thực tế. Không có quy tắc tuyệt đối rằng outer timeout phải lớn hơn inner timeout ở tất cả loại timeout, vì chúng đo những pha và điểm bắt đầu khác nhau.

### 4.1. Vì sao inner deadline thường phải được xử lý trước outer idle timeout?

Với API trả một response cuối cùng, không streaming, nếu ứng dụng có deadline 50 giây và proxy đóng kết nối khi không nhận byte nào từ upstream sau 30 giây, client sẽ thấy 504 dù ứng dụng còn đang xử lý đến giây 50.

Khi muốn ứng dụng tự trả lỗi có cấu trúc (ví dụ 503 kèm mã nghiệp vụ), proxy phải **không bỏ cuộc trước khi ứng dụng có cơ hội hoàn tất** trong cùng pha chờ response. Một proxy_read_timeout 65 giây có thể hợp lý hơn application deadline 50 giây cho tình huống này, cùng khoảng dự phòng nhỏ để ghi response và truyền qua mạng.

Nhưng proxy_read_timeout không tạo deadline toàn request: ứng dụng streaming gửi từng chunk có thể tồn tại lâu hơn 65 giây. Nếu cần tổng thời gian tối đa cho streaming, phải có deadline/limit khác thích hợp.

### 4.2. Tránh quá nhiều timeout chồng lấn không có chủ sở hữu

Nếu client có deadline 30 giây, edge có timeout 45 giây, proxy có read-idle 65 giây và app có deadline 50 giây, client có thể rời đi trước khi app dừng. Cần có cơ chế phát hiện client disconnect, hủy công việc downstream khi phù hợp và giới hạn lượng request đang xử lý.

Điều phối deadline cần bảo đảm:

- Không gửi request mới tới service phụ thuộc nếu ngân sách còn lại quá ít.
- Không retry vô hạn vì mỗi retry có timeout riêng.
- Hủy query/outbound request nếu công việc không còn giá trị và driver hỗ trợ cancellation.
- Ghi log request timeout ở **tầng thực sự phát hiện** và liên kết trace ID giữa các tầng.

### 4.3. Đồng hồ khác nhau giữa các hop

Một HTTP client timeout 5 giây có thể bắt đầu ngay khi người dùng bấm nút, trong khi proxy_read_timeout chỉ bắt đầu khi Nginx chờ dữ liệu từ Tomcat. So sánh hai giá trị số mà không hiểu thời điểm bắt đầu sẽ đưa ra kết luận sai.

Nếu sử dụng deadline tuyệt đối truyền giữa các service, cần giải quyết clock skew và trust boundary. Trường hợp chỉ dùng relative budget, mỗi hop nên trừ thời gian đã tiêu và chặn thời lượng tối đa do hệ thống sở hữu, tránh để client tự đặt deadline dài vô hạn.

## 5. Nginx: các timeout cần phân biệt

Nginx được dùng làm reverse proxy trong ví dụ, nhưng nội dung áp dụng được về mặt nguyên lý cho HAProxy, Envoy hoặc cloud load balancer khi ánh xạ sang thuộc tính **cùng ý nghĩa**.

| Nginx directive | Mục đích chính | Nhầm lẫn thường gặp |
|---|---|---|
| proxy_connect_timeout | Thiết lập kết nối tới upstream | Không giới hạn thời gian Servlet chạy |
| proxy_send_timeout | Timeout giữa các thao tác ghi request tới upstream | Không là tổng deadline upload |
| proxy_read_timeout | Timeout giữa các lần đọc response từ upstream | Không là tổng thời gian response |
| client_header_timeout | Chờ client gửi request header | Không giới hạn thời gian xử lý nghiệp vụ |
| client_body_timeout | Chờ dữ liệu body từ client giữa các lần đọc | Không là tổng thời gian upload |
| send_timeout | Chờ ghi response về client giữa các lần gửi | Không là SLA latency |
| keepalive_timeout | Đợi request khác từ client trên kết nối nhàn rỗi | Không áp cho request đang chạy |
| proxy_next_upstream_timeout | Giới hạn thời gian retry/chuyển upstream nếu cấu hình | Không thay thế deadline ứng dụng |

Các timeout được tính theo cách riêng của Nginx, không phải một con số điều khiển mọi giai đoạn end-to-end.

### 5.1. Ví dụ Nginx trước Tomcat

Ví dụ cấu hình mô phỏng cho một API thông thường:

~~~nginx
upstream inventory_tomcat {
    server 10.0.10.21:8080;
    server 10.0.10.22:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name inventory.example.test;

    ssl_certificate     /etc/nginx/tls/inventory.crt;
    ssl_certificate_key /etc/nginx/tls/inventory.key;

    client_header_timeout 15s;
    client_body_timeout 30s;
    keepalive_timeout 20s;
    client_max_body_size 25m;

    location / {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 65s;
        proxy_pass http://inventory_tomcat;
    }
}
~~~

Đây là **mẫu minh họa**, không phải cấu hình production hoàn chỉnh. File TLS, firewall, DNS, trusted proxies, location rules, buffering, retry policy, health checks và giới hạn body theo từng endpoint phải được bổ sung theo hệ thống thực tế. Không dùng ngay các giá trị vì chúng “trông cân bằng”; phải so sánh với ứng dụng và client.

### 5.2. proxy_read_timeout không phải total request timeout

Nếu backend gửi một chunk mỗi 30 giây và proxy_read_timeout là 65 giây, response có thể tồn tại lâu hơn 65 giây. Ngược lại, nếu backend không gửi byte nào trong 66 giây, Nginx có thể đóng upstream và trả 504 nếu chưa gửi response header; nếu response đã bắt đầu, client có thể thấy stream bị ngắt thay vì một response 504 sạch.

Muốn chặn request tổng quá dài, cần áp deadline ở tầng application, edge hoặc framework; chỉ tăng read timeout để né 504 dễ che một dependency bị treo.

### 5.3. proxy_request_buffering thay đổi thời điểm Tomcat thấy upload

Nginx có thể đệm request body trước khi gửi upstream:

~~~nginx
location /upload/ {
    client_max_body_size 25m;
    proxy_request_buffering on;
    proxy_pass http://inventory_tomcat;
}
~~~

Khi buffering bật, upload từ client chậm có thể bị chặn bởi client_body_timeout hoặc Nginx temporary storage **trước khi Tomcat nhận phần lớn body**. Với buffering off, body có thể được streaming đến Tomcat; khi đó timeout đọc upload của Connector, giới hạn network và ứng dụng có ảnh hưởng trực tiếp hơn.

Đổi buffering cũng ảnh hưởng retry: khi proxy đã gửi một phần request body tới upstream, khả năng gửi lại request tới backend khác bị hạn chế và có thể không an toàn về nghiệp vụ. Không tắt buffering chỉ để giảm disk usage mà không thử slow clients, upload lớn và backend failover.

## 6. Tomcat HTTP Connector: timeout và concurrency

Tomcat nhận các HTTP connection từ proxy hoặc client qua Connector. Đối với HTTP/1.1 NIO, những thuộc tính sau cần được hiểu theo ý nghĩa của Tomcat chứ không ánh xạ một-một với Nginx.

| Thuộc tính Tomcat | Ý nghĩa vận hành | Điều cần tránh |
|---|---|---|
| connectionTimeout | Thời gian chờ dữ liệu ban đầu của request theo quy tắc Connector | Không dùng như deadline Servlet |
| keepAliveTimeout | Thời gian chờ request tiếp theo trên keep-alive connection | Không xem là thời lượng request hiện tại |
| maxKeepAliveRequests | Số request tối đa trên một connection HTTP keep-alive | Không phải max request concurrency của instance |
| connectionUploadTimeout | Thời gian chờ upload khi cơ chế upload timeout riêng được bật | Không có nghĩa mọi request body bị giới hạn tổng thời gian |
| disableUploadTimeout | Điều khiển có dùng timeout riêng lúc upload hay không | Bật/tắt khi chưa hiểu buffering tại proxy |
| maxConnections | Số connection có thể được xử lý/được chấp nhận theo giới hạn của protocol | Không đồng nghĩa số thread ứng dụng |
| maxThreads | Số thread Connector xử lý request nếu dùng internal executor | Không phải giới hạn DB pool |
| acceptCount | Backlog của socket khi không thể nhận thêm kết nối theo cấu hình | Không là queue vô hạn, không thay backpressure |
| asyncTimeout | Timeout mặc định của quá trình xử lý Servlet asynchronous | Không tự giới hạn Servlet đồng bộ |

Giá trị mặc định của từng thuộc tính có thể khác theo phiên bản/protocol/executor. Đọc cấu hình Tomcat 10.1 HTTP Connector và xác định chính xác Connector đang nhận traffic trước khi điều chỉnh.

### 6.1. Ví dụ Connector nội bộ

~~~xml
<Connector
    address="10.0.10.21"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="8192"
    maxThreads="200"
    acceptCount="100"
    maxHttpRequestHeaderSize="16384"
    maxParameterCount="1000"
    maxPostSize="2097152" />
~~~

Các con số là **ví dụ để minh họa đơn vị và phạm vi**, không phải baseline production được khuyến nghị cho mọi ứng dụng. Timeout tại Connector dùng millisecond (ms), còn Nginx thường dùng 3s, 30s. Nếu nhầm 20000 thành giây, cấu hình sẽ lệch nghiêm trọng.

Trong thực tế, Connector chỉ cần bind địa chỉ private nếu Nginx nằm ở máy khác trong cùng mạng được bảo vệ. Thay bằng 127.0.0.1 nếu proxy cùng máy; đừng bind 0.0.0.0 rồi tin rằng service chắc chắn không có đường public.

### 6.2. Vì sao connectionTimeout=20000 không chặn Servlet xử lý 20 giây?

Giả sử Tomcat đã nhận đủ request header và Servlet bắt đầu gọi database kéo dài 90 giây. connectionTimeout không phải watchdog đặt trên invocation của Servlet, nên ứng dụng có thể tiếp tục chạy dù giá trị là 20000 ms.

Đối với xử lý đồng bộ, cần timeout/deadline do application/framework và dependency clients thực thi. Với Servlet async, có thể dùng AsyncContext.setTimeout và listener cho timeout, nhưng cần hiểu rằng container callback timeout không tự động hủy mọi công việc trong executor hoặc câu SQL đang chạy.

### 6.3. AsyncContext timeout và công việc nền

Ví dụ minh họa khi servlet đã hỗ trợ asynchronous mode:

~~~java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(urlPatterns = "/async-report", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        AsyncContext async = request.startAsync();
        async.setTimeout(50_000);  // 50 seconds

        // Chỉ minh họa cách đặt timeout; ở hệ thống thực:
        // chạy nghiệp vụ qua executor được quản lý, có giới hạn,
        // đăng ký AsyncListener và bảo đảm complete/cleanup.
        async.start(() -> {
            try {
                async.getResponse().setContentType("text/plain;charset=UTF-8");
                async.getResponse().getWriter().write("done");
            } catch (IOException error) {
                // Ghi log có kiểm soát, không in dữ liệu nhạy cảm.
            } finally {
                async.complete();
            }
        });
    }
}
~~~

Ví dụ trên chỉ đặt một ngưỡng async và mô phỏng công việc tức thời, **không phải mẫu xử lý report dài hạn dùng trực tiếp trong production**. Một ứng dụng thực cần xử lý trường hợp timeout xảy ra trước khi callback trả kết quả, không viết response sau khi nó đã bị đóng, dừng công việc nếu phù hợp và quản lý thread pool có giới hạn. Nếu async task thực sự chạy lâu, AsyncListener.onTimeout cần phối hợp cancellation/cleanup.

### 6.4. Thread pool, queueing và MaxConnections

Trong Servlet đồng bộ, thread có thể bị giữ trong khi chờ HTTP dependency hoặc JDBC. maxThreads lớn không bảo đảm throughput cao nếu database pool nhỏ hoặc downstream đã bão hòa.

~~~text
Client connections
    -> Tomcat maxConnections / socket accept
    -> Executor/maxThreads
    -> Servlet
    -> JDBC pool (max connections)
    -> Database
~~~

Khi tài nguyên phía trong bão hòa, tăng maxThreads quá cao có thể khiến nhiều request xếp hàng hơn, p99 latency tăng và sử dụng memory cao. Hãy thiết kế concurrency budgets cùng thread pool, DB pool, bulkhead, queue timeout và rate limiting, không chỉ nâng acceptCount.

Tomcat cũng có thể dùng một Executor dùng chung. Khi Connector tham chiếu Executor, cấu hình maxThreads trên Connector có thể không còn là nguồn quyết định số worker thread; phải xem Executor thực sự. Đây là một ví dụ vì sao chỉ đọc một attribute trong server.xml chưa đủ để giải thích runtime.

### 6.5. Connection upload timeout

Nếu một ứng dụng phải nhận upload streaming trực tiếp, có thể đánh giá connectionUploadTimeout cùng disableUploadTimeout, nhưng cần đọc hành vi đúng phiên bản. Khi Nginx buffering toàn bộ body trước khi forward, Tomcat thường không trực tiếp nhìn thấy sự chậm chạp của đường truyền client từ Internet.

Với upload dài, cần phân biệt:

- Client gửi chậm làm Nginx client_body_timeout.
- Nginx gửi body tới Tomcat chậm làm proxy_send_timeout.
- Tomcat đợi dữ liệu body trên Connector.
- Ứng dụng parse multipart, ghi temp file hoặc tải lên object storage.
- Client nhận response chậm sau khi upload hoàn tất.

Không giải quyết tất cả bằng một timeout lớn như 10 phút; tách endpoint upload và chọn hành vi bảo vệ tài nguyên phù hợp.

## 7. Giới hạn request phải được phân lớp đúng

Request có nhiều kích thước khác nhau:

~~~text
HTTP request line:
  POST /api/items?filter=... HTTP/1.1
Headers:
  Host, Cookie, Authorization, tracing, custom headers...
Body:
  application/json
  application/x-www-form-urlencoded
  multipart/form-data
  binary stream
~~~

Một giới hạn header không chặn JSON body quá lớn; một giới hạn form parameter không mặc nhiên chặn raw binary upload. Vì vậy, cần phân biệt:

| Loại | Ví dụ giới hạn | Mục đích |
|---|---|---|
| URI/request line | Proxy request-line buffers, Tomcat request-header parsing limits | Ngăn URI cực dài tiêu tốn bộ nhớ hoặc gây parser error |
| Một header field | Nginx header buffer limit | Chặn một Cookie/Authorization field quá lớn |
| Tổng header | Tomcat maxHttpRequestHeaderSize và proxy-specific limit | Chặn nhiều header cộng dồn quá lớn |
| Toàn request body | Nginx client_max_body_size, API gateway body limit | Chặn upload/request ngoài chính sách trước backend |
| Form decoding | Tomcat maxPostSize, maxParameterCount | Giới hạn chi phí parse form parameters |
| Multipart | @MultipartConfig hoặc cấu hình multipart framework | Giới hạn tổng multipart, từng file và vùng temp |
| JSON/query semantic | Framework validation, max collection depth/items | Chặn payload hợp lệ về bytes nhưng quá lớn về nghiệp vụ |
| Response | Proxy buffers, app serialization, client body limits | Bảo vệ memory, disk và network khi trả dữ liệu |

### 7.1. Quy tắc “giới hạn ngoài không nhỏ hơn giới hạn trong” có ngoại lệ

Nếu ứng dụng cho phép upload file tối đa 20 MiB và multipart tổng tối đa 24 MiB, proxy có thể đặt body limit 25 MiB để có overhead phù hợp, sau đó application xác minh file type, auth và từng phần.

Tuy nhiên, nếu proxy cố ý đặt body limit 10 MiB để bảo vệ toàn hệ thống, còn một ứng dụng nội bộ hỗ trợ 24 MiB, đó có thể là chính sách không tương thích cần được giải quyết bằng route riêng hoặc luồng upload qua object storage. Không có một công thức “càng lớn phía ngoài càng tốt”; điều quan trọng là **giới hạn hiệu lực phù hợp với hợp đồng API và thông báo lỗi dự kiến**.

### 7.2. Nginx client_max_body_size

Ví dụ một location API upload có giới hạn riêng:

~~~nginx
location /api/upload/ {
    client_max_body_size 25m;
    proxy_request_buffering on;
    proxy_pass http://inventory_tomcat;
}
~~~

Nginx có thể trả HTTP 413 khi request body vượt giới hạn đã cấu hình. Tùy request và Content-Length/streaming, lỗi có thể xuất hiện trước hoặc trong quá trình nhận body. Nếu 413 do Nginx trả, tăng limit của Tomcat không sửa được.

Body limit của Nginx thường có thể đặt tại các context http/server/location. Với nhiều location, hãy xác định **rule thực sự được chọn** cho URI; một location upload riêng có thể override giới hạn chung.

### 7.3. Header limit giữa Nginx và Tomcat

Nginx có thể dùng client_header_buffer_size và large_client_header_buffers cho HTTP/1.x request line/header; các quy tắc này không hoàn toàn tương đương với tổng giới hạn maxHttpRequestHeaderSize của Tomcat.

Ví dụ:

~~~nginx
server {
    listen 443 ssl;
    server_name inventory.example.test;
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    # ...
}
~~~

Với cấu hình đó, Nginx có thể chấp nhận tập header mà khi cộng dồn vẫn vượt tổng giới hạn header của Tomcat. Vì thế, **chỉ đặt cùng 16 KiB tại cả hai tầng không đảm bảo khả năng chấp nhận tương đương**. Ngoài ra, Tomcat có giới hạn request header theo tổng bytes, còn proxy có giới hạn từng dòng và số buffer riêng.

Khi request bị từ chối:

- 400 có thể do Tomcat không parse được request/header.
- 414 thường liên quan request URI quá dài do proxy xử lý.
- 431 có thể liên quan header quá lớn tùy server/proxy.
- 502 có thể xuất hiện tại proxy nếu backend đóng connection khi parse không thành công, nhưng phải đối chiếu log.

Đừng tự động tăng giới hạn header lên vài trăm KiB chỉ để “sửa” cookie quá lớn. Hãy kiểm tra ứng dụng có gửi token/cookie quá dài hoặc tạo quá nhiều tracing headers không.

### 7.4. maxPostSize không phải tổng upload limit

Tomcat maxPostSize liên quan lượng dữ liệu POST được container xử lý khi **phân tích form parameters**; nó không phải công tắc chung để giới hạn mọi body JSON, binary stream hoặc mọi cách ứng dụng tự đọc ServletInputStream.

Với application/json, nên có body size limit ở proxy/API gateway và/hoặc tầng ứng dụng phù hợp. Với multipart, dùng giới hạn file/request của MultipartConfig hoặc framework. Không đổi maxPostSize thành 100 MiB rồi tưởng rằng mọi endpoint đều đã được phép nhận file 100 MiB an toàn.

### 7.5. maxParameterCount

Tomcat có maxParameterCount để giới hạn số parameter được parse từ query string và form body theo cơ chế container. Đây là biện pháp giảm rủi ro parameter explosion, nhưng không thay thế validation cho cấu trúc JSON hoặc query nghiệp vụ.

Khi đạt giới hạn, hành vi ứng dụng có thể phụ thuộc cấu hình/filter và cách container xử lý; không giả định luôn nhận một mã HTTP duy nhất. Nếu ứng dụng cần **từ chối request** thay vì tiếp tục với parameters bị bỏ qua hoặc parse thất bại, cần sử dụng cơ chế rejection phù hợp và kiểm thử.

## 8. Multipart: tách kích thước file và tổng request

Ví dụ một Servlet nhận file, với giới hạn:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/api/upload")
@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 24L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Tại doPost cần xác thực, kiểm tra loại file,
    // tên file, storage quota và xử lý lỗi upload.
}
~~~

Ý nghĩa:

- maxFileSize là kích thước tối đa của **một file**.
- maxRequestSize là kích thước tối đa của **toàn multipart request**, gồm các part và overhead.
- fileSizeThreshold xác định ngưỡng dữ liệu part có thể lưu trên disk theo cơ chế multipart, không phải giới hạn an toàn cho toàn request.

Nếu chỉ đặt maxFileSize 20 MiB nhưng không có maxRequestSize phù hợp, nhiều file trong một request có thể vượt ngân sách memory/disk dự kiến. Nếu Nginx giới hạn 15 MiB toàn body, client không bao giờ gửi được file 20 MiB qua route đó.

Đối với upload thật, phải chọn maxRequestSize có dự phòng metadata và boundary. Giới hạn ở proxy có thể lớn hơn chút so với application limit, cho phép application trả lỗi miền nghiệp vụ phù hợp. Nhưng nếu mục tiêu là chặn sớm abuse, proxy có thể trả 413 trước khi backend xử lý.

### 8.1. Lưu ý sử dụng temporary files

Với multipart parser, file có thể được ghi vào temp directory. Cần kiểm soát:

- Dung lượng và quota của temp volume.
- Permissions của thư mục tạm.
- Cleanup cả khi client disconnect hoặc upload lỗi.
- Số upload đồng thời và bandwidth.
- Không cho upload path ghi vào CATALINA_BASE/webapps hoặc WEB-INF/lib.

Một request dưới giới hạn bytes có thể vẫn gây áp lực nếu hàng ngàn client upload đồng thời. Vì vậy, body limit phải đi cùng concurrency/rate limit và capacity plan.

### 8.2. Upload rất lớn: cân nhắc thay đổi kiến trúc

Nếu file có kích thước hàng GB, đẩy toàn bộ qua LB/proxy/Tomcat sẽ giữ connection dài, tốn băng thông nội bộ và storage tạm. Một thiết kế phổ biến là client upload trực tiếp lên object storage qua URL/token có thời hạn, backend chỉ cấp quyền, ghi metadata và nhận thông báo hoàn tất.

Mô hình này vẫn cần auth, validation, checksum, antivirus policy và xử lý lỗi, nhưng tách luồng dữ liệu lớn ra khỏi thread/connection budget của API thông thường.

## 9. HAProxy và cloud load balancer: ánh xạ theo ngữ nghĩa, không theo tên

Không phải mọi reverse proxy đều dùng các chỉ thị giống Nginx. Ví dụ HAProxy có những nhóm timeout:

| HAProxy setting | Thường kiểm soát | Gần với vấn đề nào ở Nginx? |
|---|---|---|
| timeout connect | Thời gian chờ kết nối server/backend | proxy_connect_timeout |
| timeout client | Không hoạt động phía client theo trạng thái/protocol | client-side read/write inactivity, không đồng nhất một directive |
| timeout server | Không hoạt động phía backend khi chờ/gửi dữ liệu | proxy_read_timeout/proxy_send_timeout tùy chiều |
| timeout http-request | Thời gian chờ nhận một HTTP request hợp lệ hoàn chỉnh theo cơ chế HAProxy | client_header_timeout ở mức mục đích, không tương đương hoàn toàn |
| timeout http-keep-alive | Thời gian chờ HTTP request tiếp theo | keepalive_timeout |
| timeout queue | Thời gian tối đa chờ slot backend | Queue budget |
| timeout tunnel | Connection sau khi chuyển sang tunnel/upgrade | WebSocket/tunnel idle budget |

Ví dụ:

~~~haproxy
defaults
    mode http
    timeout connect       3s
    timeout client        70s
    timeout server        65s
    timeout http-request  15s
    timeout http-keep-alive 15s
    timeout queue         2s

frontend https_in
    bind :443 ssl crt /etc/haproxy/certs/inventory.pem
    default_backend tomcat_nodes

backend tomcat_nodes
    balance roundrobin
    option httpchk GET /health/ready
    server node1 10.0.10.21:8080 check
    server node2 10.0.10.22:8080 check
~~~

Đây là ví dụ cấu trúc để đối chiếu timeout; file certificate phải được bảo vệ, health endpoint phải phù hợp ứng dụng/Host, và mối quan hệ trust giữa proxy–Tomcat cần được cấu hình riêng. Các version HAProxy có syntax và chức năng bổ sung, nên kiểm tra manual đúng bản đang chạy.

Đừng chuyển máy móc “proxy_read_timeout 65s” thành “timeout server 65s” rồi kết luận hai hệ thống có hành vi hoàn toàn giống nhau. HAProxy còn có trạng thái khác nhau cho HTTP request, tunnel, client/server activity và queue.

### 9.1. Cloud load balancer: idle và request timeout có thể khác

Một cloud load balancer có thể có:

- Idle timeout cho connection không gửi dữ liệu.
- Backend connection timeout.
- Response timeout theo request hoặc theo stream.
- Giới hạn kích thước header, body hoặc tổng thời gian upload.
- Health-check threshold và thời gian loại một node khỏi pool.
- Connection draining/deregistration delay khi deploy.

Không thể đặt một giá trị chuẩn cho mọi nhà cung cấp. Phải đọc cấu hình **đúng sản phẩm, đúng loại LB (L4/L7), đúng giao thức HTTP/1.1/HTTP/2, đúng tuyến frontend–backend**.

Ví dụ LB idle timeout 60 giây không nhất thiết đồng nghĩa tổng request chỉ được 60 giây. Streaming gửi dữ liệu liên tục có thể tồn tại lâu hơn; ngược lại, một request không gửi được response chunk trước ngưỡng có thể bị đóng dù app đang hoạt động.

### 9.2. Health check và timeout

Health-check timeout cần nhỏ, ổn định và đo một năng lực có ý nghĩa. Nếu một endpoint /health/ready phải chạy query phức tạp hoặc chờ service phụ thuộc lâu, LB có thể liên tục đưa node ra/vào pool do timeout, tạo tải dồn lên các node còn lại.

Phân biệt:

- Liveness: process có khả năng tự tiến triển, có nên restart không?
- Readiness: node có sẵn sàng nhận traffic mới không?
- Dependency health: database/service có đang hoạt động phù hợp không?

Không dùng một health check tổng hợp quá nặng và deadline dài làm điều kiện cho mọi node. Cần kiểm tra khả năng quá tải từng node, lịch draining và kết nối đang chạy khi triển khai.

## 10. Client timeout, retry và nguy cơ nhân đôi tác vụ

Một phản hồi timeout từ proxy **không chứng minh Tomcat đã dừng thực thi**. Ví dụ:

~~~text
T=0s   Client POST /payments
T=1s   Tomcat nhận request
T=25s  Client timeout, đóng kết nối
T=30s  Database commit thành công
T=35s  Tomcat ghi response nhưng client không còn
T=36s  Client retry POST /payments
~~~

Nếu /payments không có idempotency, retry có thể tạo giao dịch trùng. Đây là lỗi về hợp đồng nghiệp vụ và cơ chế timeout, không giải quyết bằng cách tăng maxThreads.

### 10.1. Phân loại request có thể retry

| Kiểu request | Retry tự động an toàn? | Điều kiện |
|---|---|---|
| GET chỉ đọc | Thường có thể cân nhắc | Không có side effect, giới hạn số lần/total budget |
| HEAD | Tương tự GET khi dùng đúng chuẩn | Không làm thay đổi trạng thái |
| PUT idempotent đúng thiết kế | Có thể với điều kiện | Đối chiếu version/ETag và thứ tự xử lý |
| POST tạo đơn hàng/thanh toán | Không tự ý retry | Cần idempotency key và deduplication |
| Upload file multipart | Phụ thuộc khả năng phát lại body | Kiểm tra checksum, resumability và temp cleanup |
| Streaming/SSE/WebSocket | Không retry như request thông thường | Reconnect protocol, sequence/cursor riêng |

HTTP method không đảm bảo 100% tính an toàn thực tế nếu ứng dụng vi phạm semantics. Cần kiểm tra endpoint cùng trạng thái database/downstream.

### 10.2. Giới hạn retry theo ngân sách chung

Giả sử mỗi lần gọi downstream có timeout 25 giây và proxy/client có 3 retries, tổng thời gian có thể vượt budget nghiệp vụ rất nhiều, đặc biệt khi có exponential backoff.

Thay vào đó:

1. Đặt deadline hoặc total retry budget cho toàn operation.
2. Mỗi attempt chỉ dùng phần thời gian còn lại.
3. Giới hạn số attempts và khoảng backoff có jitter.
4. Không retry đồng thời ở cả client, proxy, SDK và service mà không có phối hợp.
5. Chỉ retry lỗi transient phù hợp và endpoint idempotent/deduplicated.
6. Ghi attempt count vào tracing để phân biệt lỗi thật và retry amplification.

Khi nhiều tầng cùng tự retry, một request người dùng có thể biến thành hàng chục request backend. Tác động xấu nhất thường xuất hiện chính lúc database hoặc service phụ thuộc đang quá tải.

### 10.3. Nginx proxy_next_upstream

Nginx có cơ chế chuyển sang upstream khác khi gặp các loại lỗi theo policy, với những giới hạn và điều kiện riêng. Ví dụ một cấu hình có chủ đích:

~~~nginx
location /api/ {
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 8s;
    proxy_pass http://inventory_tomcat;
}
~~~

Ví dụ chỉ minh họa nhóm tùy chọn cần được xem xét, **không** có nghĩa mọi request POST có side effect đều có thể gửi lại sau một upstream timeout. Khả năng retry còn phụ thuộc việc request đã được gửi tới upstream hay chưa, body có phát lại được không và quy tắc của Nginx. Không bật retry non-idempotent nếu không có hợp đồng nghiệp vụ rõ.

### 10.4. Client disconnect phải được quan sát

Khi client timeout hoặc hủy request, proxy có thể ghi 499 (log code riêng của Nginx), nhưng application thread chưa chắc bị interrupt. Cần đo số công việc tiếp tục sau client disconnect và thiết kế cancellation khi thư viện/downstream hỗ trợ.

Không catch InterruptedException rồi bỏ qua tín hiệu dừng ở code xử lý nền. Với công việc phải hoàn thành bất kể client disconnect, nên chuyển thành job async có ID/trạng thái và endpoint tra cứu kết quả thay vì để HTTP connection mở vô hạn.

## 11. Long polling, Server-Sent Events và WebSocket

API thông thường trả một response hoàn chỉnh; streaming và kết nối nâng cấp giao thức có mô hình timeout khác.

### 11.1. Long polling

Long polling giữ request mở tới khi có sự kiện hoặc hết một timeout có chủ đích. Nếu application long-poll 55 giây mà proxy_read_timeout là 30 giây và không gửi dữ liệu, proxy có thể timeout trước khi app trả kết quả.

Một thiết kế thường dùng:

- Application long-poll timeout ngắn hơn giới hạn upstream read-idle.
- Client tự tạo request tiếp theo nếu nhận response hết hạn hợp lệ.
- Giới hạn số connection/request đồng thời và resource trên Tomcat.
- Tránh dùng Servlet synchronous thread cho hàng ngàn long-poll chờ vô ích; cân nhắc async I/O phù hợp.

### 11.2. Server-Sent Events (SSE)

SSE giữ một HTTP response stream mở và gửi các event hoặc heartbeat. proxy_read_timeout là khoảng chờ giữa các lần nhận dữ liệu upstream; heartbeat có thể ngăn idle timeout nhưng **không thay thế** tổng giới hạn số connection hay backpressure.

Khi dùng Nginx, có thể cần cân nhắc proxy_buffering off tại SSE route để client nhận event ngay thay vì chờ buffer. Tuy nhiên, tắt buffering thay đổi memory/network behavior và cần được thử với client chậm.

Ví dụ riêng cho SSE (phải kết hợp các header và routing phù hợp):

~~~nginx
location /events/ {
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_read_timeout 90s;
    proxy_pass http://inventory_tomcat;
}
~~~

Nếu ứng dụng gửi heartbeat 20–30 giây một lần, read-idle 90 giây có khoảng dự phòng cho jitter/nghẽn mạng. Con số heartbeat/read-idle phải được đo theo client và LB thực tế; không dùng heartbeat như cách lách một deadline bắt buộc bởi nghiệp vụ.

### 11.3. WebSocket

WebSocket nâng cấp HTTP rồi sử dụng kết nối lâu dài, thường có ping/pong và idle timeout riêng. Nginx phải chuyển đúng Upgrade và Connection headers cho WebSocket HTTP/1.1:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name realtime.example.test;
    # ssl_certificate và ssl_certificate_key ...

    location /ws/ {
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 120s;
        proxy_pass http://inventory_tomcat;
    }
}
~~~

Đoạn map phải nằm trong HTTP context phù hợp, không đặt bên trong location. Ví dụ giả định nginx đã có các thiết lập TLS khác, DNS, auth và routing. Trong production, phải thử WebSocket handshake, ping/pong, idle disconnect, network failover và draining khi node bị đưa khỏi pool.

Nếu LB dùng idle timeout ngắn hơn heartbeat interval, kết nối có thể vẫn bị đóng dù Tomcat và Nginx cho phép dài hơn. WebSocket cần chính sách timeout riêng, **không nên kế thừa mù quáng timeout của API request ngắn**.

### 11.4. Large response và client chậm

Với endpoint trả file/report lớn, một client đọc chậm có thể giữ proxy connection và buffer lâu. Nginx proxy_buffering, proxy_buffers, proxy_max_temp_file_size và send_timeout ảnh hưởng việc đọc upstream, ghi tạm trên disk và gửi xuống client. Những giá trị này không tương đương response size limit.

Để bảo vệ hệ thống:

- Phân trang kết quả thay vì trả JSON khổng lồ khi có thể.
- Dùng streaming/download từ object storage cho file lớn.
- Giới hạn tốc độ/connection theo nhu cầu.
- Theo dõi temp disk và số client chậm.
- Không tăng response buffering vô hạn để “sửa” một download chậm.

## 12. Phân loại lỗi 400, 408, 413, 431, 499, 502, 503 và 504

Mỗi mã trạng thái phản ánh một tình huống ở **tầng trả response**, không nhất thiết ở Tomcat:

| Mã hoặc triệu chứng | Ý nghĩa thường gặp | Vị trí cần kiểm tra trước |
|---|---|---|
| 400 Bad Request | Request line/header hoặc cú pháp không hợp lệ | Access/error log của tầng đầu tiên nhận request và Tomcat parser |
| 408 Request Timeout | Tầng HTTP không nhận đủ request đúng hạn | Client header/body timeout, slow uploads |
| 413 Content Too Large | Body vượt giới hạn cho phép | WAF/LB, Nginx client_max_body_size, framework upload limit |
| 414 URI Too Long | URI/request target quá dài | Proxy URI buffers, ứng dụng tạo query |
| 431 Request Header Fields Too Large | Header quá lớn theo server | Cookie/token/header limits và parser của proxy |
| 499 (Nginx log) | Client đóng connection trước khi Nginx hoàn tất response | Client deadline/disconnect, upstream slow response |
| 502 Bad Gateway | Proxy nhận lỗi khi giao tiếp upstream, response không hợp lệ hoặc connection reset | Nginx/HAProxy error log, Tomcat socket/startup |
| 503 Service Unavailable | Không đủ năng lực/không có upstream khỏe hoặc ứng dụng chủ động từ chối | Health checks, pool exhaustion, readiness, app throttling |
| 504 Gateway Timeout | Proxy/gateway chờ upstream vượt ngưỡng | Upstream read/response/connect phase, app/dependency latency |
| Connection reset/truncated body | Peer đóng connection giữa chừng | Proxy read/write, Tomcat keep-alive, streaming, client disconnect |

499 là mã **log nội bộ của Nginx**, không phải mã chuẩn mà browser nhất thiết nhìn thấy. Tùy thời điểm response đã được gửi hay chưa, một proxy timeout không luôn hiện ra như trang HTML 504. Nếu proxy đã gửi header và một phần body, nó không thể quay lại đổi thành status 504 hợp lệ.

### 12.1. Vì sao không thấy request trong access log Tomcat?

Một request 413 có thể bị Nginx chặn ngay sau khi đọc Content-Length hoặc trong khi nhận body, **chưa từng được gửi tới Tomcat**. Nếu chỉ tìm trong access log ứng dụng sẽ tưởng client chưa gửi request.

Do đó:

1. Bắt đầu từ request ID, timestamp và status ở edge/proxy.
2. Kiểm tra upstream address, upstream status và timing có xuất hiện không.
3. Nếu chưa có upstream request, xử lý ở tầng chặn trước đó.
4. Nếu đã gửi upstream, tiếp tục đối chiếu access/application log Tomcat.

Một HTTP 400 từ Tomcat có thể liên quan parsing header trước khi Servlet bắt đầu; log trong Servlet filter có thể không ghi nhận request này.

### 12.2. Đọc log Nginx khi gặp 504

Ví dụ error log có thể chứa thông báo ý nghĩa tương đương:

~~~text
upstream timed out (110: Connection timed out)
while reading response header from upstream
~~~

Điều này cho biết proxy đang đợi response header từ upstream và hết ngưỡng tương ứng. Cần hỏi:

- Có request nào được dispatch đến Tomcat không?
- Thread Tomcat đang chờ DB, lock, outbound service hay bị thiếu worker?
- Application đã phát response header trước timeout chưa?
- Có retry sang backend khác không?
- Cùng request ở app có kết thúc sau khi proxy đã trả 504 không?

Tăng proxy_read_timeout chỉ hợp lý nếu request dài là **hành vi hợp đồng được chấp nhận** và các tầng khác cho phép. Nếu latency đến từ deadlock hoặc query không giới hạn, tăng timeout chỉ kéo dài thời gian treo và dùng thêm connection.

### 12.3. 502 do keep-alive connection không còn hợp lệ

Trong hệ thống proxy tái sử dụng upstream connections, peer có thể chủ động đóng socket nhàn rỗi đúng lúc proxy định dùng lại. Proxy thông thường có cơ chế thử kết nối khác, nhưng vẫn có thể thấy 502 hoặc reset tùy timing, retry policy và request type.

Kiểm tra:

- Keep-alive idle timeout hai đầu và connection pooling.
- Số lần request tối đa trên mỗi HTTP/1.1 connection.
- Connection draining khi rollout.
- Log connection reset/closed từ Tomcat và proxy.
- Kết nối thực sự bị đóng ở đâu: proxy, LB, Tomcat hay firewall.

Không đặt tất cả keep-alive timeout bằng nhau với độ chính xác mili-giây rồi kỳ vọng không còn race. Thay vào đó, quản lý stale connection/retry an toàn, đo reset rate và chọn các giá trị có khoảng dự phòng phù hợp.

## 13. Observability: liên kết log và đo thời gian giữa các tầng

Một request có thể có ba status khác nhau: client thấy 504, Nginx log 504, trong khi Servlet kết thúc với 200 nhưng quá muộn. Không có correlation ID và thời gian từng hop thì khó tìm nguyên nhân.

### 13.1. Gắn request ID từ biên tin cậy

Ví dụ Nginx gán ID do proxy kiểm soát:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://inventory_tomcat;
}
~~~

Ứng dụng ghi X-Request-ID vào structured logging qua MDC hoặc cơ chế tương ứng. Không coi bất kỳ ID client tự gửi là duy nhất hoặc đáng tin cậy nếu chưa chuẩn hóa/giới hạn. Với hệ thống đã dùng W3C Trace Context, hãy duy trì traceparent theo chính sách trust của tracing pipeline; không để user-controlled tracing metadata chứa secret hoặc vô tình trở thành authorization signal.

### 13.2. Các timing variables của Nginx

Nginx có những biến hữu ích:

| Biến | Ý nghĩa thường dùng |
|---|---|
| $request_time | Thời gian xử lý request quan sát bởi Nginx |
| $upstream_connect_time | Thời gian thiết lập kết nối tới upstream |
| $upstream_header_time | Thời gian tới response header upstream |
| $upstream_response_time | Thời gian nhận response từ upstream |
| $upstream_status | Status trả từ upstream hoặc chuỗi status nếu có nhiều attempt |
| $status | Status cuối mà Nginx ghi cho request |
| $request_length | Kích thước request nhận được, gồm request line/header/body theo định nghĩa Nginx |
| $body_bytes_sent | Bytes body gửi về client, không gồm response header |

Ví dụ log format chỉ để minh họa timing:

~~~nginx
log_format timing
    'id=$request_id status=$status '
    'request_time=$request_time '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_connect=$upstream_connect_time '
    'upstream_header=$upstream_header_time '
    'upstream_response=$upstream_response_time '
    'request_length=$request_length';

access_log /var/log/nginx/inventory_timing.log timing;
~~~

Log format nên được đặt trong context hợp lệ của Nginx; vị trí access_log phải theo cấu hình server/location. Đây chưa phải log schema production hoàn chỉnh. Nếu có nhiều upstream attempt do retry, các biến upstream timing/status có thể gồm nhiều giá trị phân tách; không parse chúng như một số thập phân duy nhất.

Không log raw request body, Authorization header, Cookie hoặc query chứa secret để đạt “quan sát đầy đủ”. Hãy ẩn/mask những trường nhạy cảm và gắn trace ID qua cấu hình có kiểm soát.

### 13.3. Access log của Tomcat

Tomcat AccessLogValve có thể ghi thời gian xử lý request ở phía container. Ví dụ cấu trúc:

~~~xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="inventory_access"
    suffix=".log"
    pattern="%h %t &quot;%m %U&quot; %s %D" />
~~~

Trong AccessLogValve, %D biểu diễn thời gian xử lý theo millisecond trên phiên bản Tomcat được tham khảo. Nếu dùng Servlet async, proxy buffering hoặc log ở một vị trí khác lifecycle, thời gian được đo không nhất thiết trùng với thời gian client quan sát.

Để kết nối log proxy và app đáng tin cậy, cần một request ID chung ở log application. Có thể mở rộng AccessLogValve pattern hoặc filter log theo thiết kế; nếu muốn ghi header do proxy gán, xác minh cách Tomcat lấy header và đảm bảo nó đến từ proxy được tin cậy.

### 13.4. Metrics và tracing nên theo dõi

Một dashboard có ý nghĩa nên phân tách:

- Client latency p50/p95/p99 theo route và method.
- Proxy upstream connect/header/response time.
- Status 4xx/5xx ở proxy và upstream; riêng 413, 499, 502, 504.
- Request body bytes, upload rate và rejected bytes.
- Tomcat active connections, busy threads, Executor queue nếu có.
- JVM heap/GC, socket errors, open file descriptors.
- JDBC pool active/waiting/timeout và query latency.
- Outbound HTTP client timeout/retry attempt count.
- Số request bị hủy, tiếp tục chạy sau client disconnect và request vượt deadline.

Khi chỉ số p99 tăng nhưng throughput giảm, cần xem queue/DB contention thay vì chỉ chỉnh network timeout. Khi 413 tăng sau release, cần đối chiếu body size distribution và router/location được chọn.

## 14. Bộ kiểm thử lỗi có chủ đích

Hãy tạo các kịch bản trong **staging được cấp phép**, với account test và dữ liệu giả. Tránh cố tình gửi request cực lớn hoặc tạo hàng nghìn slow connections tới production để kiểm chứng giới hạn.

### 14.1. Ma trận test

| Kịch bản | Điều cần xác minh | Dấu hiệu dự kiến |
|---|---|---|
| Request API bình thường | Đi hết các hop, đúng trace ID | HTTP thành công và timing phù hợp |
| Backend chậm dưới deadline | Proxy đủ thời gian chờ | App trả response, không bị 504 |
| Backend vượt app deadline | App tự giới hạn công việc | Lỗi có cấu trúc, cleanup đúng |
| Backend treo quá proxy read-idle | Proxy đóng upstream theo policy | 504 hoặc connection close tùy thời điểm |
| Body vượt Nginx limit | Không cần tới Tomcat | 413 ở proxy; không có Servlet log |
| Body dưới Nginx nhưng vượt multipart app limit | Tomcat/app từ chối có kiểm soát | Exception/status ứng dụng phù hợp |
| Cookie/header lớn | Xác định tầng từ chối | 400/431 tùy parser/proxy |
| Query có quá nhiều tham số | Giới hạn parameter parsing | Từ chối hoặc hành vi được quy định/test |
| Client upload chậm | Timeout client body và resource budget | Không giữ vô hạn socket/temp |
| Client ngắt khi app xử lý | App phát hiện/cancel khi thích hợp | Không tạo công việc tồn đọng |
| Backend node bị loại khỏi pool | Failover/connection draining | Không lặp tác vụ có side effect |
| SSE/WebSocket idle | Heartbeat/idle theo thiết kế | Không ngắt ngoài ý muốn |

### 14.2. Đo từng pha với curl

Trong môi trường test:

~~~bash
curl -sS \
  --connect-timeout 5 \
  --max-time 80 \
  -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://inventory.example.test/api/orders
~~~

Các biến timing của curl có ý nghĩa theo điểm đo của **client**, không tách chính xác thời gian queueing trong Tomcat hay DB; chúng giúp biết có vấn đề trước connect, TLS, trước byte đầu tiên hoặc khi download body. Nếu dùng HTTP proxy, DNS cache hoặc connection reuse, cần đọc kết quả trong đúng bối cảnh.

### 14.3. Thử giới hạn upload

Để thử 413, chuẩn bị file giả đã được phê duyệt trong staging và dùng:

~~~bash
curl --fail-with-body \
  --max-time 90 \
  -F "file=@sample-test.bin" \
  https://inventory-staging.example.test/api/upload
~~~

Tạo các file dưới/ngay trên ngưỡng đã cấu hình để xác nhận boundary và overhead multipart. Không dùng file dữ liệu thật chứa PII. Test cả Content-Length đã biết và body streaming/chunked nếu client thực tế sử dụng.

### 14.4. Thử backend delay có kiểm soát

Nếu ứng dụng có endpoint test **chỉ ở staging**, có thể cho nó trả response sau các độ trễ 5, 45, 55, 70 giây. Cần ghi trace ID và thời điểm start/end của handler để xác định tầng nào cắt request trước.

Không tạo public endpoint nhận tham số delay tùy ý: nó có thể trở thành công cụ DoS. Hãy giới hạn độ trễ, xác thực và không đưa endpoint thử tải lên production.

### 14.5. Load test có giới hạn

Chạy thử với ramp-up và mức tải đã được thống nhất:

1. Baseline tại tải bình thường.
2. Tăng dần concurrent requests.
3. Quan sát latency p95/p99, busy threads, DB pool wait, queue và error rate.
4. Ghi lại ngưỡng bắt đầu có timeout/drop.
5. Giảm tải, kiểm tra hệ thống phục hồi và không còn request tồn đọng.

Kết quả load test phải được lưu cùng artifact checksum, phiên bản Tomcat/Nginx, JVM flags, tài nguyên CPU/memory, topology và cấu hình timeouts. Không so sánh hai lần test khác điều kiện rồi quy kết một tham số là nguyên nhân.

## 15. Case study: đồng bộ timeout và upload limit cho Inventory API

Giả sử Inventory là WAR triển khai tại Context root của Tomcat 10.1; có hai node sau Nginx và một edge load balancer. Ứng dụng cung cấp:

- GET /api/orders: API đồng bộ, muốn hoàn tất nhanh và có deadline tối đa 50 giây khi dependency gặp sự cố.
- POST /api/upload: cho phép file tối đa 20 MiB và multipart request tổng tối đa 24 MiB.
- GET /events: SSE với heartbeat khoảng 25 giây.
- /health/ready: readiness ngắn, không gọi các truy vấn nặng.

Yêu cầu giả định của edge LB: có thể chỉnh idle timeout 75 giây cho tuyến API thông thường. Nếu sản phẩm LB không hỗ trợ thay đổi timeout theo route hoặc chặng khác đã có giới hạn nhỏ hơn, cần thiết kế lại thay vì giả định giá trị 75 giây sẽ có hiệu lực.

### 15.1. Ngân sách đề xuất để thử nghiệm

| Thành phần | Giá trị thử nghiệm | Câu hỏi cần test |
|---|---|---|
| Application business deadline | 50 giây | App có thực sự hủy/giới hạn công việc không? |
| JDBC query timeout | 15 giây cho loại query phù hợp | Query quá lâu có được hủy hay chỉ trả lỗi sau thời gian dài? |
| Outbound HTTP call budget | Tối đa 25 giây trong deadline chung | Retry có vượt 50 giây không? |
| Nginx proxy_connect_timeout | 3 giây | Backend chết có fail nhanh không? |
| Nginx proxy_read_timeout | 65 giây idle | App có thể trả lỗi của mình trước proxy timeout không? |
| Edge LB idle timeout | 75 giây (nếu sản phẩm cho phép) | Có connection nào bị đóng trước app không? |
| Tomcat connectionTimeout | 20.000 ms | Header/request connection chậm có bị xử lý theo policy? |
| Tomcat keepAliveTimeout | 15.000 ms | Upstream pool có reset thường xuyên không? |
| Nginx client_max_body_size | 25 MiB gần đúng, bằng 25m | Multipart tổng 24 MiB có đi qua không? |
| Multipart maxFileSize | 20 MiB | Mỗi file có bị kiểm soát đúng không? |
| Multipart maxRequestSize | 24 MiB | Nhiều parts/overhead có bị giới hạn không? |

Một lưu ý quan trọng: **deadline 50 giây phải thực sự được triển khai ở ứng dụng**, không chỉ được ghi trong tài liệu thiết kế. Nếu Servlet đồng bộ gọi JDBC không có query timeout, dòng application deadline trong bảng không có tác dụng thực tế.

### 15.2. Cấu hình ví dụ ở Nginx

~~~nginx
upstream inventory_tomcat {
    server 10.0.10.21:8080;
    server 10.0.10.22:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name inventory.example.test;

    ssl_certificate     /etc/nginx/tls/inventory.crt;
    ssl_certificate_key /etc/nginx/tls/inventory.key;

    client_header_timeout 15s;
    client_body_timeout 30s;
    client_max_body_size 2m;

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 65s;
        proxy_pass http://inventory_tomcat;
    }

    location /api/upload {
        client_max_body_size 25m;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_request_buffering on;
        proxy_connect_timeout 3s;
        proxy_send_timeout 45s;
        proxy_read_timeout 65s;
        proxy_pass http://inventory_tomcat;
    }

    location /events {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_buffering off;
        proxy_read_timeout 90s;
        proxy_pass http://inventory_tomcat;
    }
}
~~~

Ví dụ đặt body limit mặc định 2m cho nhánh API, sau đó có location upload riêng 25m. Lưu ý **quy tắc chọn location của Nginx**: khi các prefix và regex location cùng tồn tại, phải xác minh route nào thực sự được chọn. Mẫu rút gọn ở đây không có regex location, rewrite hoặc ingress annotations; không dùng nó để thay toàn bộ cấu hình production.

Đồng thời cần xem giới hạn body của **edge LB/WAF**. Nếu edge LB đã chặn request 10 MiB, location Nginx 25m không giúp client upload 20 MiB.

Nếu hệ thống cần đường upload /api/upload/abc, phải bổ sung location/mapping phù hợp hoặc dùng prefix rõ ràng; không mặc định location /api/upload khớp đúng duy nhất một endpoint. Test định tuyến các URL gần giống nhau để tránh nới limit cho endpoint ngoài ý muốn.

### 15.3. Cấu hình Tomcat tương ứng

~~~xml
<Connector
    address="10.0.10.21"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxConnections="8192"
    maxThreads="200"
    maxHttpRequestHeaderSize="16384"
    maxParameterCount="1000"
    maxPostSize="2097152" />
~~~

Node thứ hai phải dùng địa chỉ của node đó hoặc cơ chế bind phù hợp. Giới hạn maxPostSize 2 MiB ở đây phục vụ cơ chế parameter parsing, **không** đồng nghĩa upload multipart được phép tối đa 2 MiB hay 25 MiB. Multipart controller/servlet phải có MultipartConfig với maxFileSize và maxRequestSize như phần trước.

Nginx có thể gửi forwarded headers, nhưng Tomcat chỉ nên tin chúng nếu request đến từ proxy hợp lệ và đã cấu hình RemoteIpValve hoặc cơ chế tương đương an toàn. Không để backend Connector này public.

### 15.4. Điều kiện chấp nhận

Thay đổi chỉ đạt khi:

1. GET /api/orders nhanh vẫn đạt latency mục tiêu.
2. Khi phụ thuộc bị treo, ứng dụng thoát theo deadline/cancellation chứ không để thread tồn tại vô hạn.
3. Không xuất hiện 504 trước deadline cho request API không streaming trong điều kiện network bình thường.
4. Upload file nhỏ hơn 20 MiB và tổng multipart dưới 24 MiB thành công.
5. File trên 20 MiB hoặc tổng multipart trên 24 MiB bị từ chối có kiểm soát.
6. Request body vượt 25 MiB bị chặn ở Nginx (trừ khi edge chặn trước).
7. SSE heartbeat và LB idle timeout tương thích.
8. Client disconnect không sinh quá nhiều công việc mồ côi.
9. Node bị drain không gây duplicate POST hay mất quá nhiều request.
10. Log Nginx–Tomcat–application có cùng correlation ID và thời gian đo đáng tin cậy.

Không kết luận từ một request thành công. Cần chạy nhiều lần, tăng tải có kiểm soát, kiểm tra p95/p99 và thử cả failure scenario.

## 16. Rollout thay đổi timeout và limit an toàn

Thay đổi timeout dễ gây lỗi âm thầm: kết nối cũ vẫn dùng policy trước đó, hệ thống ít traffic có vẻ khỏe nhưng khi tải tăng mới lộ queueing, hoặc chỉ endpoint upload bắt đầu thất bại.

Một quy trình:

1. **Kiểm kê:** lưu toàn bộ cấu hình LB, Nginx/HAProxy, Tomcat, framework, DB/HTTP clients và version artifact.
2. **Baseline:** ghi hiện trạng p50/p95/p99, số lượng 408/413/499/502/504, thread busy, DB pool wait, upload size distribution.
3. **Hợp đồng API:** xác định deadline, kích thước tối đa và hành vi từ chối cho từng nhóm endpoint.
4. **Thiết kế:** mapping từng constraint tới đúng operation và tầng sở hữu, chỉ rõ điểm khác nhau giữa idle timeout và total deadline.
5. **Review:** kiểm tra security, data integrity, retry/idempotency và trải nghiệm client.
6. **Staging:** áp cùng artifact/topology gần production, chạy ma trận tình huống tốt và lỗi.
7. **Canary:** thay một node/route, quan sát load balancer, proxy và application logs theo request ID.
8. **Progressive rollout:** tăng tỷ lệ traffic khi error rate và latency đạt ngưỡng đã chấp nhận.
9. **Draining:** bảo đảm request dài/WebSocket được xử lý theo policy khi thay node.
10. **Rollback:** phục hồi cấu hình/phiên bản trước nếu tăng lỗi, mất chức năng hoặc request sai dữ liệu.

### 16.1. Cấu hình hiệu lực có thể nằm ở nhiều nơi

Một tham số có thể đến từ:

- File Nginx/HAProxy trên host.
- Ingress Controller annotations hoặc ConfigMap của Kubernetes.
- Cloud load balancer listener/target group/route settings.
- Tomcat server.xml, Executor, Context XML và JVM system properties.
- Application framework configuration và environment variables.
- HTTP client SDK, JDBC connection pool hoặc database settings.

Không chỉ sửa một file rồi tuyên bố đã “đồng bộ”. Với Ingress Controller, cấu hình thực tế có thể được template/generate từ nhiều lớp; khi thay bản deployment, một giá trị đặt tay có thể bị ghi đè.

### 16.2. Cần restart hay có thể reload?

Tomcat Connector/Executor trong server.xml thường cần restart instance để cấu hình mới có hiệu lực. Nginx có cơ chế reload cấu hình, nhưng vẫn cần kiểm tra syntax và cơ chế graceful worker shutdown, bảo đảm không làm ngắt các kết nối dài ngoài chủ đích.

Với cloud load balancer, cập nhật có thể có độ trễ propagation hoặc điều kiện rolling theo sản phẩm. Không mặc định mọi connection hiện hữu nhận cùng timeout mới ngay lập tức.

Sau rollout, xác nhận:

- Process thực tế dùng cấu hình mới.
- Những connection/request **mới** chịu giá trị mới theo mong đợi.
- Không có node cũ với policy khác kéo dài thời gian drift.
- Các default/route overrides không đang ghi đè thay đổi.

### 16.3. Điều kiện rollback

Rollback nếu phát hiện:

- 504 tăng đáng kể trên request hợp lệ.
- 413/400 tăng cho payload vốn được hỗ trợ.
- 499 tăng vì latency hoặc retry bất thường.
- WebSocket/SSE bị cắt liên tục.
- Active threads/connections hoặc temp disk tăng bất thường.
- Các POST non-idempotent bị xử lý hai lần.
- Application đạt deadline nhưng không hủy tài nguyên downstream.

Không rollback bằng cách nâng mọi giới hạn lên vô hạn. Trước tiên phục hồi cấu hình đã biết an toàn và giữ bằng chứng để phân tích nguyên nhân.

## 17. Những sai lầm thường gặp

**Đặt 60 giây ở mọi tầng.** Các con số này có ý nghĩa khác nhau; connect timeout 60 giây có thể che backend down, trong khi read-idle 60 giây không chặn streaming kéo dài nhiều phút.

**Coi Tomcat connectionTimeout là thời gian Servlet được xử lý.** Nó không giới hạn tổng thời gian gọi database hoặc HTTP dependency trong handler đồng bộ.

**Tăng proxy_read_timeout để sửa mọi 504.** Nếu backend đang mắc deadlock hoặc DB pool cạn, chỉ kéo dài thời gian giữ connection và làm hệ thống dễ bão hòa hơn.

**Coi maxPostSize là giới hạn toàn bộ JSON/multipart.** Phải tách form parameter parsing, raw body và multipart config.

**Đặt proxy body limit thấp hơn API contract mà không có endpoint riêng.** File hợp lệ không thể đi qua proxy, dù ứng dụng cho phép.

**Chỉ test một header đơn lẻ.** Proxy và Tomcat có giới hạn per-field, request-line và tổng header khác nhau; nhiều cookie nhỏ cộng lại vẫn có thể vượt tổng.

**Bỏ qua slow client và proxy buffering.** Khi buffering off, Tomcat trực tiếp chịu network upload; khi on, Nginx/temp storage chịu tải trước.

**Tăng maxThreads trước khi xem DB pool.** Nhiều thread có thể chỉ tạo thêm hàng đợi, tăng latency và memory.

**Retry mọi lỗi timeout, kể cả POST có side effect.** Backend có thể đã commit dù proxy/client không nhận response. Cần idempotency và deduplication.

**Dựa vào mã 499 để kết luận server không có lỗi.** 499 có thể là hệ quả client bỏ cuộc vì backend quá chậm; phải điều tra end-to-end.

**Tối ưu SSE/WebSocket bằng timeout của REST API.** Kết nối dài cần heartbeat, idle và draining policy riêng.

**Chỉ nhìn application log.** Request bị WAF/edge/Nginx chặn có thể không xuất hiện ở Tomcat.

**Không phân biệt request deadline với LB idle timeout.** Không có dữ liệu truyền trong một khoảng thời gian không đồng nghĩa đã vượt tổng deadline nghiệp vụ.

**Không giới hạn retry ở các lớp.** Một request có thể nhân lên rất nhiều attempts qua SDK, service mesh, proxy và application.

## 18. Checklist trước khi đưa production

### 18.1. Kiến trúc và time budgets

- [ ] Biết đúng chuỗi Client → Edge/LB → Reverse proxy → Tomcat → framework → dependency.
- [ ] Xác định tầng terminate TLS và cách chuyển scheme/Host an toàn.
- [ ] Phân loại endpoint: API đồng bộ, upload, streaming/SSE, WebSocket, batch/report.
- [ ] Ghi rõ SLO latency và deadline nghiệp vụ cho từng nhóm.
- [ ] Mỗi timeout có đơn vị, owner, phase bắt đầu và hành vi khi hết hạn.
- [ ] Connect, idle/read, keep-alive và toàn request deadline không bị nhầm.
- [ ] Application deadline có cơ chế hủy/cleanup thực tế, không chỉ là cấu hình giấy.
- [ ] Retry policy có tổng budget, giới hạn attempts và idempotency rule.

### 18.2. Proxy, LB và Tomcat

- [ ] Edge/LB timeout được xác minh theo đúng loại sản phẩm, listener và route.
- [ ] Nginx/HAProxy timeout đã được đối chiếu theo ngữ nghĩa, không copy số máy móc.
- [ ] Proxy buffering được chọn có chủ đích theo loại request.
- [ ] Tomcat connectionTimeout/keepAliveTimeout/asyncTimeout được hiểu đúng phạm vi.
- [ ] maxConnections, maxThreads, Executor, acceptCount và DB pool được capacity test.
- [ ] Cấu hình timeout cho SSE/WebSocket/long polling được kiểm thử riêng.
- [ ] Connection draining và rollout không tạo duplicate side effects.

### 18.3. Request limits và bảo mật

- [ ] Edge và proxy không chặn payload nằm trong hợp đồng API ngoài chủ đích.
- [ ] Body limit, header limit, request line và query/form count được phân biệt.
- [ ] maxPostSize không bị dùng nhầm làm giới hạn mọi body.
- [ ] Multipart maxFileSize, maxRequestSize và temp disk quota được đặt có cơ sở.
- [ ] JSON depth/item counts và resource ownership được validate ở ứng dụng.
- [ ] Không mở limit vô hạn để chữa lỗi mà chưa có load test.
- [ ] Forwarded headers và request ID chỉ được tin theo trust boundary.
- [ ] Log không chứa credential, token, PII hoặc raw body.

### 18.4. Kiểm thử và vận hành

- [ ] Có test request bình thường và request chậm ở các khoảng trước/sau deadline.
- [ ] Có test 413, 400/431, client disconnect, 502/504 và upload streaming.
- [ ] Có test HTTP method có side effect và failover/retry.
- [ ] Có correlation ID giữa edge/proxy/Tomcat/application.
- [ ] Có dashboard proxy timings, status, Tomcat thread/connection, DB pool và retries.
- [ ] Đã thử canary/rollout trên nhiều node, không chỉ một request local.
- [ ] Có rollback về cấu hình đã biết tốt và quy trình kiểm tra hiệu lực sau restart/reload.

## 19. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): connectionTimeout, keepAliveTimeout, maxConnections, maxThreads, maxHttpRequestHeaderSize, maxPostSize, maxParameterCount và upload timeout.
- [Apache Tomcat 10.1 - Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): thread pools dùng chung và concurrency.
- [Apache Tomcat 10.1 - Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): thời gian xử lý và log theo request.
- [Nginx - ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_connect_timeout, proxy_read_timeout, buffering và upstream retries.
- [Nginx - ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): client_max_body_size, client_header_timeout, client_body_timeout, keepalive_timeout và header buffers.
- [Nginx - ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream peers và keepalive.
- [Nginx - ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format và access_log.
- [HAProxy Official Documentation](https://docs.haproxy.org/): timeout connect/client/server/http-request, queue, tunnel và health checking (chọn manual đúng phiên bản đang chạy).
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): AsyncContext, MultipartConfig, request processing.
- [RFC 9110 - HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, request methods và các nguyên tắc HTTP.
- [RFC 6585 - Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 431 Request Header Fields Too Large.

Ví dụ lấy Tomcat 10.1, Nginx và HAProxy làm mốc, không phải một cấu hình chuẩn duy nhất. Các default, option semantics và hành vi lỗi có thể thay đổi theo version/protocol, vendor load balancer và topology. Trước khi sửa production, đối chiếu tài liệu của **đúng phiên bản đang vận hành** và đo thời gian thực tại mỗi hop.

**Kết luận:** Đồng bộ timeout và request limits giữa client, LB, proxy, Tomcat và dependency không phải thao tác đặt mọi giá trị bằng nhau. Cần thiết kế **deadline nghiệp vụ riêng**, phân biệt connect/idle/keep-alive/queue timeout, kiểm soát header/body/form/multipart ở đúng tầng, giới hạn retry theo tính idempotent và theo dõi request ID end-to-end. Một thay đổi chỉ thành công khi giữ đúng hợp đồng API, giảm timeout bất thường dưới tải và có thể kiểm chứng qua log/metrics, smoke tests, canary và rollback.
