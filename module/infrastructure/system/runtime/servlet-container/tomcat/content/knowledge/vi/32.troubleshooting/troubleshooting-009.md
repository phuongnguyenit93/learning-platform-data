# 502, 503, 504 tại proxy và cách đối chiếu log Tomcat

Khi người dùng nhận HTTP 502, 503 hoặc 504, điểm đầu tiên cần xác định là **thành phần nào đã tạo ra mã trạng thái đó**. Reverse proxy có thể tự trả lỗi vì không kết nối được tới Tomcat, không tìm thấy upstream khỏe mạnh hoặc chờ quá thời hạn. Ứng dụng chạy trong Tomcat cũng có thể chủ động trả 503. Vì vậy, chỉ nhìn mã lỗi trên trình duyệt chưa đủ để kết luận Tomcat bị lỗi.

Bài học này trình bày cách đọc ý nghĩa ba mã trạng thái, thiết lập log có khóa tương quan, đối chiếu access log của proxy với access log và log ứng dụng trong Tomcat, rồi khoanh vùng nguyên nhân theo bằng chứng. Các ví dụ dùng Nginx và Apache Tomcat; nguyên tắc tương tự áp dụng cho Apache HTTP Server, Envoy, ingress controller và load balancer khác.

## 1. Mục tiêu và phạm vi

Sau bài học, người vận hành có thể:

- Phân biệt lỗi 502, 503 và 504 do proxy tạo ra với lỗi do ứng dụng trả về.
- Đọc các trường upstream trong access log để biết proxy đã kết nối tới máy chủ nào, mất bao lâu và nhận được phản hồi gì.
- Dùng request ID hoặc trace ID để nối một request qua proxy, Tomcat và các dịch vụ phụ thuộc.
- Phân biệt lỗi kết nối, lỗi bắt tay TLS, lỗi không có upstream khỏe mạnh, quá tải thread pool và xử lý request quá chậm.
- Kiểm tra trực tiếp upstream từ đúng mạng hoặc container nơi proxy hoạt động.
- Chọn cách khắc phục phù hợp thay vì tăng timeout hoặc restart Tomcat theo cảm tính.

Bài học tập trung vào HTTP reverse proxy và Tomcat. Một hệ thống thực tế có thể có thêm CDN, WAF, ingress, service mesh, load balancer nội bộ, sidecar, firewall và nhiều tầng mạng. Mỗi tầng có thể thay đổi hoặc tạo phản hồi HTTP; cần ghi nhận rõ đường đi thực tế trước khi chẩn đoán.

## 2. Đường đi của request và vị trí có thể phát sinh lỗi

Một request phổ biến đi qua các thành phần sau:

~~~~mermaid
flowchart LR
    C[Client hoặc trình duyệt] --> E[CDN / WAF / Edge]
    E --> P[Reverse proxy hoặc load balancer]
    P --> T[Tomcat Connector]
    T --> F[Filter chain]
    F --> S[Servlet / Spring MVC]
    S --> D[(Database hoặc dịch vụ phụ thuộc)]
~~~~

Tomcat tiếp nhận kết nối tại Connector, phân tích HTTP và chuyển request qua pipeline của container. Filter và Servlet xử lý request; ứng dụng có thể gọi database, cache hoặc dịch vụ khác. Phản hồi đi ngược qua cùng các tầng.

Có ít nhất bốn vị trí tạo ra triệu chứng mà client nhìn thấy:

1. Proxy không thể tạo kết nối tới Tomcat, hoặc nhận phản hồi không hợp lệ từ upstream.
2. Proxy chủ động từ chối request vì không có upstream đủ điều kiện, đang bảo trì, vượt giới hạn hoặc kích hoạt circuit breaker.
3. Ứng dụng trong Tomcat trả mã trạng thái 502, 503 hoặc 504.
4. Tomcat đã xử lý xong, nhưng proxy hoặc kết nối phía client gặp lỗi trong lúc nhận hay chuyển tiếp phản hồi.

Một lỗi ở database có thể làm request chậm, khiến proxy hết thời gian chờ và trả 504. Khi đó, điểm phát sinh lỗi ban đầu nằm ở database hoặc luồng xử lý ứng dụng, còn 504 chỉ là biểu hiện tại proxy. Ngược lại, Tomcat có thể hoàn toàn khỏe nhưng proxy trỏ nhầm cổng hoặc dùng sai giao thức.

## 3. Ý nghĩa của 502, 503 và 504

Ba mã này thuộc nhóm 5xx, nhưng mô tả các tình huống khác nhau theo ngữ nghĩa HTTP.

| Mã | Ý nghĩa | Tình huống thường gặp | Dấu hiệu cần tìm |
|---|---|---|---|
| 502 Bad Gateway | Gateway hoặc proxy nhận phản hồi không hợp lệ từ upstream khi thực hiện vai trò gateway | Kết nối bị từ chối, upstream reset kết nối, đóng socket trước khi gửi header, phản hồi sai giao thức hoặc header không hợp lệ | Error log của proxy có lỗi connect, reset, premature close, invalid header hoặc TLS handshake |
| 503 Service Unavailable | Máy chủ hiện không thể xử lý request, thường do quá tải hoặc bảo trì tạm thời | Không có upstream khỏe mạnh, instance đang drain, circuit breaker mở, rate limit hoặc ứng dụng chủ động từ chối vì thiếu năng lực | Trạng thái health check, endpoint, bộ đếm từ chối, hàng đợi, thread pool và log ứng dụng |
| 504 Gateway Timeout | Gateway hoặc proxy không nhận được phản hồi kịp thời từ upstream | Kết nối upstream quá chậm hoặc upstream xử lý lâu hơn timeout của proxy | Thời gian connect/header/response gần ngưỡng timeout; request ID và thời gian hoàn tất ở Tomcat |

### 3.1. 502 không đồng nghĩa với lỗi Java

502 thường xuất hiện khi proxy không nhận được một phản hồi HTTP hợp lệ từ upstream. Ví dụ:

- Tomcat chưa khởi động hoặc không lắng nghe tại địa chỉ/cổng mà proxy cấu hình.
- Proxy kết nối tới cổng HTTPS trong khi Tomcat đang phục vụ HTTP, hoặc ngược lại.
- Tomcat khởi động lại, bị kill hoặc mất kết nối trong khi proxy đang đọc response.
- Upstream đóng kết nối trước khi gửi dòng trạng thái và response header.
- Chứng chỉ, SNI, trust chain hoặc phiên bản TLS giữa proxy và upstream không tương thích.
- Phản hồi có header không hợp lệ hoặc vượt giới hạn buffer mà proxy chấp nhận.

Nếu proxy không thiết lập được kết nối TCP, request có thể chưa tới tầng HTTP của Tomcat. Khi đó, Tomcat không thể ghi access log cho request đó.

### 3.2. 503 có thể được tạo ở nhiều tầng

Proxy có thể trả 503 khi không còn backend đủ điều kiện nhận request, chẳng hạn mọi instance đều fail readiness check hoặc bị đưa khỏi pool. Mã proxy chọn để biểu diễn tình trạng này phụ thuộc sản phẩm và cấu hình, vì vậy hãy đọc status thực tế cùng error log và response flag nếu có. Ứng dụng cũng có thể trả 503 để báo đang bảo trì, quá tải hoặc tạm thời không đáp ứng được một chức năng.

Cần phân biệt hai trường hợp:

- **Proxy tạo 503:** thường không có phản hồi HTTP tương ứng trong access log của Tomcat. Hãy kiểm tra health check, trạng thái upstream, circuit breaker, giới hạn kết nối và log của proxy.
- **Tomcat/ứng dụng tạo 503:** access log Tomcat thường ghi status 503 cho request đã tới container. Log ứng dụng có thể giải thích lý do, ví dụ không lấy được connection từ pool hoặc hệ thống đang ở chế độ bảo trì.

Tomcat hết thread hoặc cạn connection không nhất thiết luôn trả 503. Tùy Connector, executor, hàng đợi và hệ điều hành, hiện tượng có thể là request xếp hàng, kết nối chậm, bị từ chối, reset hoặc timeout. Không được suy ra nguyên nhân chỉ từ mã 503.

### 3.3. 504 cho biết proxy đã hết thời gian chờ

504 thường xuất hiện khi proxy đã chuyển request tới upstream nhưng không nhận được dữ liệu cần thiết trong khoảng thời gian cho phép. Cần xác định proxy đang chờ ở giai đoạn nào:

- **Connect timeout:** proxy không hoàn tất bắt tay TCP với Tomcat.
- **Response header timeout:** kết nối đã thiết lập nhưng Tomcat chưa gửi response header kịp thời.
- **Read timeout giữa các lần đọc:** proxy đang nhận response nhưng khoảng im lặng giữa hai lần đọc vượt giới hạn.
- **Timeout của một tầng trung gian khác:** ingress hoặc load balancer phía trước có thể hết thời gian chờ trước proxy nội bộ.

504 không chứng minh rằng request đã dừng ở Tomcat. Proxy có thể đóng kết nối upstream, trong khi code ứng dụng hoặc truy vấn database vẫn tiếp tục chạy. Vì thế, có thể thấy client nhận 504 lúc 10:00:25 nhưng Tomcat chỉ ghi request hoàn tất lúc 10:00:31.

## 4. Phân biệt status của client và status của upstream

Một access log của proxy thường ghi ít nhất hai khái niệm:

- **Status cuối cùng gửi cho client:** mã HTTP mà client thực sự nhận được sau khi proxy xử lý, retry hoặc thay trang lỗi.
- **Status upstream:** mã HTTP proxy nhận từ backend, nếu backend đã gửi một phản hồi HTTP.

Hai mã có thể giống hoặc khác nhau. Ví dụ:

| Tình huống | Status client | Status upstream | Tomcat access log |
|---|---:|---|---|
| Ứng dụng trả 503 | 503 | 503 | Thường có status 503 |
| Proxy không kết nối được backend | 502 | Có thể không có mã upstream | Thường không có request tương ứng |
| Ứng dụng trả 200 nhưng proxy không chuyển được phản hồi đầy đủ | Có thể là 502/504 tùy lỗi | Có thể ghi nhận 200 hoặc trạng thái từ lần thử | Có thể ghi 200 |
| Proxy chọn không có backend khỏe mạnh | 503 | Có thể không có phản hồi upstream | Thường không có request tương ứng |
| Proxy hết thời gian chờ khi đợi ứng dụng | 504 | Có thể không có status upstream hoàn chỉnh | Có thể ghi 504 nếu ứng dụng tự trả; cũng có thể ghi muộn hoặc không có log hoàn tất |

Cách ghi trường cụ thể phụ thuộc proxy. Với Nginx, **$status** là status cuối cùng, còn **$upstream_status** ghi status của các lần trao đổi với upstream. Khi proxy thử nhiều upstream, một số trường upstream có thể chứa nhiều giá trị theo thứ tự các lần thử. Giá trị rỗng hoặc dấu gạch ngang thường có nghĩa không có giá trị upstream tương ứng; cần đọc cùng error log và cấu hình retry để hiểu chính xác.

Đừng dùng header Server, nội dung trang lỗi HTML hoặc hình thức trang lỗi để kết luận tầng nào tạo mã lỗi. Các header này có thể bị proxy thay thế hoặc ẩn đi. Bằng chứng đáng tin cậy hơn là access log ở từng tầng, request ID, thời gian, upstream address và log ứng dụng.

## 5. Các trường log cần có để đối chiếu

Một bản ghi hữu ích nên cho phép trả lời các câu hỏi:

- Request đến lúc nào, ở host hoặc instance nào?
- Request ID là gì?
- Client yêu cầu method và path nào?
- Proxy gửi request tới upstream nào?
- Kết quả cuối cùng và kết quả upstream là gì?
- Proxy mất bao lâu để kết nối, nhận header và nhận toàn bộ response?
- Tomcat nhận request ở node nào, thread nào, trả status gì và xử lý bao lâu?
- Ứng dụng có gọi database hoặc dịch vụ khác không, và các lần gọi đó mất bao lâu?

Các trường nên có trong log proxy:

| Trường | Mục đích |
|---|---|
| timestamp có timezone | Ghép sự kiện giữa nhiều máy |
| request ID hoặc trace ID | Tìm cùng request ở mọi tầng |
| host, method, URI hoặc route | Xác định endpoint gặp lỗi |
| status | Mã cuối cùng gửi cho client |
| upstream address | Backend đã được chọn |
| upstream status | Mã phản hồi nhận từ backend |
| upstream connect time | Thời gian thiết lập kết nối |
| upstream header time | Thời gian chờ response header |
| upstream response time | Thời gian nhận response từ upstream |
| request time | Tổng thời gian proxy xử lý request |
| instance/pod và tên service | Xác định chính xác tiến trình nhận request |

Trường URI cần được kiểm soát. Nếu ghi query string, không ghi token, mã phiên, dữ liệu cá nhân hoặc bí mật có thể xuất hiện trong URL. Có thể ghi route template thay cho URL đầy đủ để giảm rủi ro và cardinality của hệ thống log.

## 6. Cấu hình access log Nginx để quan sát upstream

Ví dụ sau ghi thời gian và kết quả của từng request. Cần điều chỉnh đường dẫn log, upstream và chính sách lưu trữ theo môi trường.

~~~~nginx
http {
    log_format upstream_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"remote_addr":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":"$status",'
        '"request_time":"$request_time",'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream tomcat_backend {
        server tomcat-a.internal:8080;
        server tomcat-b.internal:8080;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        server_name app.example.internal;

        access_log /var/log/nginx/access_upstream.json upstream_json;

        location / {
            proxy_pass http://tomcat_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 2s;
            proxy_send_timeout 20s;
            proxy_read_timeout 25s;
        }
    }
}
~~~~

Các trường quan trọng:

- **$request_id:** ID do Nginx tạo cho request. Cấu hình trên ghi cùng ID vào access log và chuyển nó tới Tomcat.
- **$upstream_addr:** địa chỉ backend được thử.
- **$upstream_status:** status nhận được từ upstream qua các lần thử, nếu có.
- **$upstream_connect_time:** thời gian thiết lập kết nối tới upstream.
- **$upstream_header_time:** thời gian tới khi nhận response header từ upstream.
- **$upstream_response_time:** thời gian nhận response từ upstream.
- **$request_time:** thời gian tổng thể Nginx xử lý request.

Các trường upstream có thể chứa nhiều giá trị khi Nginx retry hoặc chuyển qua nhiều upstream group. Hãy giữ nguyên thứ tự và đối chiếu với error log. Đừng chỉ lấy giá trị cuối cùng rồi bỏ qua các lần thử trước.

Cấu hình mẫu chưa bao gồm TLS giữa Nginx và Tomcat. Nếu upstream dùng HTTPS, cần cấu hình đúng giao thức kết nối tới upstream, SNI và xác minh chứng chỉ phù hợp, ví dụ các chỉ thị **proxy_ssl_server_name**, **proxy_ssl_name**, **proxy_ssl_verify** và CA tin cậy. Không tắt xác minh chứng chỉ chỉ để làm cho lỗi biến mất.

Nếu Nginx nằm sau CDN hoặc một proxy khác, **$remote_addr** có thể là địa chỉ của hop trước. Chỉ cấu hình real IP hoặc tin header forwarded từ các proxy có địa chỉ đã được xác thực. Chỉ dùng **$proxy_add_x_forwarded_for** khi header từ hop trước đã được tin cậy; tại edge đầu tiên, hãy xác thực nguồn hoặc ghi đè header theo chính sách mạng. Không tin mọi giá trị X-Forwarded-For do client gửi trực tiếp.

## 7. Cấu hình AccessLogValve trong Tomcat

AccessLogValve ghi lại request mà Tomcat đã tiếp nhận và xử lý ở tầng container. Ví dụ đặt trong Host hoặc Engine phù hợp trong file server.xml:

~~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern='%a %t "%r" %s %b %D "%{X-Request-ID}i" "%{X-Forwarded-For}i" "%I"' />
~~~~

Ý nghĩa các token:

- **%a:** địa chỉ IP remote mà request nhìn thấy tại thời điểm ghi log.
- **%t:** thời gian request được ghi nhận.
- **%r:** request line, gồm method, URI và HTTP version.
- **%s:** status response mà Tomcat ghi nhận.
- **%b:** số byte response body; có thể là dấu gạch ngang nếu không có byte.
- **%D:** thời gian xử lý request tính bằng mili giây.
- **%{X-Request-ID}i:** giá trị request header X-Request-ID.
- **%{X-Forwarded-For}i:** giá trị header X-Forwarded-For nhận được.
- **%I:** tên thread xử lý request.

Đường dẫn **directory="logs"** được tính tương đối theo CATALINA_BASE. Trong triển khai container, hãy xác định volume hoặc stdout/stderr mà nền tảng thu thập. Không giả định mọi bản cài Tomcat đều lưu log ở cùng một vị trí.

AccessLogValve và log ứng dụng có mục đích khác nhau. Access log cho biết request, status và thời gian ở tầng container. Log ứng dụng chứa stack trace, trạng thái nghiệp vụ, lỗi database và thông tin xử lý chi tiết. Catalina/JULI log thường chứa sự kiện container, khởi động, deploy, connector và lỗi nội bộ. Cần kiểm tra cả ba loại khi điều tra sự cố.

Nếu request bị từ chối trước khi Tomcat nhận được HTTP request hoàn chỉnh, AccessLogValve có thể không có dòng tương ứng. Việc không tìm thấy access log không tự chứng minh Tomcat không hoạt động; hãy kiểm tra cổng, connector, log khởi động, kết nối mạng và cấu hình ghi log.

## 8. Xử lý X-Forwarded-For và RemoteIpValve an toàn

Khi Tomcat đứng sau reverse proxy, địa chỉ peer mà Tomcat nhìn thấy thường là IP của proxy. Header X-Forwarded-For có thể mang IP client ban đầu, nhưng chỉ đáng tin khi request đến từ proxy được tin cậy và proxy đã làm sạch hoặc ghi đè header đó.

Ví dụ cấu hình RemoteIpValve với một dải proxy nội bộ cụ thể:

~~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.20\.0\.\d+|127\.\d+\.\d+\.\d+"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto" />
~~~~

Biểu thức trên chỉ là ví dụ; hãy thay bằng địa chỉ hoặc dải địa chỉ proxy thực tế. Không đặt internalProxies thành một biểu thức khớp mọi địa chỉ. Nếu có nhiều tầng proxy, cần xác định chính xác tầng nào được tin cậy và cách Tomcat xử lý danh sách proxy.

RemoteIpValve có thể cập nhật remote address và scheme mà request nhìn thấy. Đặt Valve trong pipeline phù hợp để các Valve và ứng dụng chạy sau nó nhận giá trị đã được xác thực. Kiểm thử cả request hợp lệ đi qua proxy lẫn request gọi trực tiếp vào Tomcat. Nếu cổng Tomcat có thể truy cập từ mạng không tin cậy, cần chặn truy cập trực tiếp hoặc áp dụng chính sách xác thực tương ứng.

Không dùng X-Forwarded-For làm căn cứ xác thực danh tính. Đây là metadata định tuyến, không phải bằng chứng người dùng. Với định danh xuyên dịch vụ, dùng cơ chế xác thực và trace context được thiết kế riêng.

## 9. Gắn request ID vào log ứng dụng

Proxy có thể ghi request ID nhưng ứng dụng vẫn cần đưa ID đó vào log. Nếu dùng SLF4J MDC, một Filter Jakarta Servlet có thể đặt ID vào context trong suốt vòng đời xử lý request.

~~~~java
public final class RequestIdFilter implements Filter {
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,80}");

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest req = (HttpServletRequest) request;
        HttpServletResponse res = (HttpServletResponse) response;

        String requestId = req.getHeader("X-Request-ID");

        // Chỉ chấp nhận ID từ ingress/proxy đã được tin cậy.
        // Nếu ứng dụng có thể được gọi trực tiếp, hãy tạo ID mới
        // hoặc xác minh nguồn request trước khi giữ giá trị header.
        if (requestId == null || !SAFE_ID.matcher(requestId).matches()) {
            requestId = UUID.randomUUID().toString();
        }

        String previous = MDC.get("requestId");
        MDC.put("requestId", requestId);
        res.setHeader("X-Request-ID", requestId);

        try {
            chain.doFilter(req, res);
        } finally {
            if (previous == null) {
                MDC.remove("requestId");
            } else {
                MDC.put("requestId", previous);
            }
        }
    }
}
~~~~

Đây là ví dụ cho ứng dụng có Jakarta Servlet API và SLF4J. Cần đăng ký Filter đúng thứ tự trong ứng dụng. Với Spring Boot có thể dùng OncePerRequestFilter và cấu hình registration tương ứng.

Mẫu log ứng dụng có thể chứa timestamp, level, service, instance, requestId, traceId, thread, route, status, duration và tên dependency. Ví dụ:

~~~~text
2026-11-28T14:05:12.481Z INFO service=orders instance=tomcat-a
requestId=7f2d1c route=/api/orders status=200 durationMs=83 thread=http-nio-8080-exec-14
~~~~

Không ghi toàn bộ request body, Authorization, Cookie, session ID hoặc dữ liệu nhạy cảm để tiện điều tra. Request ID phải được kiểm tra độ dài và ký tự hợp lệ để tránh log injection. Nếu hệ thống đã dùng OpenTelemetry, ưu tiên truyền trace context theo chuẩn W3C Trace Context và đưa trace ID/span ID vào log thay vì tạo một hệ thống ID độc lập không liên kết được với trace.

## 10. Quy trình đối chiếu log theo một request

Một quy trình thực tế nên bắt đầu từ bản ghi proxy vì đây thường là nơi quan sát được status mà client nhận.

~~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant T as Tomcat
    participant A as Application
    participant D as Database

    C->>P: Request + request ID
    P->>T: Forward request + request ID
    T->>A: Filter / Servlet
    A->>D: Query
    D-->>A: Result
    A-->>T: HTTP response
    T-->>P: Upstream response
    P-->>C: Final response
~~~~

Thực hiện theo thứ tự:

1. Tìm request trong access log của proxy bằng request ID. Nếu client chưa biết ID, dùng timestamp, host, method, path và IP đã xác minh để tìm, sau đó lấy ID từ log.
2. Ghi lại status cuối cùng, upstream address, upstream status và toàn bộ các trường thời gian. Kiểm tra proxy error log cùng thời điểm.
3. Dùng request ID tìm trong access log Tomcat trên tất cả instance có thể nhận request. Kiểm tra status, thời gian xử lý và thread.
4. Tìm tiếp trong log ứng dụng theo request ID hoặc trace ID. Đọc stack trace và các log của dependency trong cùng khoảng thời gian.
5. Nếu Tomcat không có bản ghi, xác minh proxy đã kết nối tới đúng IP/cổng chưa, request có đi tới connector không, và access log có được bật/thu thập đầy đủ không.
6. Đối chiếu metrics, health check, trạng thái deploy và sự kiện restart tại đúng instance.
7. Chỉ kết luận nguyên nhân khi các bằng chứng về đường đi, thời gian và tầng phát sinh phù hợp với nhau.

Không ghép log chỉ dựa trên giây hiển thị. Hãy dùng timestamp có độ chính xác đủ cao, timezone nhất quán và đồng bộ đồng hồ bằng NTP hoặc cơ chế tương đương. Log từ nhiều máy có thể được chuyển tới hệ thống tập trung trễ hoặc sai thứ tự; timestamp sự kiện mới là cơ sở sắp xếp.

## 11. Chẩn đoán 502: kết nối hoặc phản hồi upstream không hợp lệ

### 11.1. Connection refused

Dấu hiệu thường thấy trong error log Nginx là thông báo không thể connect tới upstream vì connection refused. Nguyên nhân thường gặp:

- Tomcat chưa chạy, vừa restart hoặc startup chưa hoàn tất.
- Connector lắng nghe ở cổng khác với cổng proxy cấu hình.
- Tomcat chỉ bind vào loopback trong khi proxy ở container hoặc máy khác.
- Service discovery trả địa chỉ cũ hoặc endpoint đã bị gỡ.
- Firewall hoặc policy mạng chủ động từ chối kết nối.

Cách xác minh:

- Kiểm tra trạng thái tiến trình/service và log khởi động Tomcat.
- Kiểm tra Connector trong server.xml, địa chỉ bind và cổng lắng nghe.
- Chạy kiểm tra TCP từ đúng host/container của proxy.
- Đối chiếu upstream address trong access log với IP thực tế của instance.
- Kiểm tra sự kiện rollout, restart, readiness và thay đổi endpoint.

Trên Linux, có thể dùng ss để kiểm tra socket lắng nghe. Không chỉ kiểm tra từ máy phát triển; kết nối thành công từ laptop không chứng minh proxy trong một subnet hoặc container khác có thể truy cập cùng endpoint.

### 11.2. Connection reset hoặc upstream đóng kết nối sớm

Nếu proxy kết nối thành công nhưng upstream đóng socket trước khi gửi response header, client có thể nhận 502. Các nguyên nhân có thể gồm:

- JVM hoặc container bị kill trong lúc xử lý.
- Tiến trình Tomcat crash, OutOfMemoryError nghiêm trọng hoặc bị kernel OOM killer kết thúc.
- Một thành phần mạng reset kết nối.
- Ứng dụng hoặc connector đóng kết nối bất thường.
- Proxy tái sử dụng keep-alive connection đã hết hiệu lực ở upstream.

Hãy tìm sự kiện restart, exit code, OOMKilled, stack trace cuối cùng, log kernel hoặc event của nền tảng. Đối chiếu thời điểm reset với deploy và health check. Nếu chỉ xảy ra trên một instance, so sánh cấu hình và trạng thái instance đó với các instance khỏe mạnh.

### 11.3. Sai giao thức hoặc lỗi TLS

Một lỗi phổ biến là proxy gửi HTTP tới cổng Tomcat yêu cầu HTTPS hoặc gửi TLS tới cổng HTTP thuần. Cũng có thể proxy không gửi SNI đúng, không tin CA của upstream hoặc kiểm tra hostname thất bại.

Kiểm tra cấu hình theo từng hop:

- Client tới edge: chứng chỉ public và TLS của edge.
- Edge tới reverse proxy: giao thức và chứng chỉ của hop này nếu có.
- Reverse proxy tới Tomcat: HTTP hay HTTPS, cổng, SNI, hostname, truststore và CA.
- Tomcat Connector: SSLHostConfig, certificate chain và cổng thực tế.

Dùng openssl s_client với hostname/SNI chính xác để xem handshake và chain. Không kết luận TLS upstream đúng chỉ vì trình duyệt truy cập hostname public thành công; hai kết nối có thể dùng chứng chỉ, truststore và hostname khác nhau.

### 11.4. Header phản hồi không hợp lệ hoặc quá lớn

Proxy có thể từ chối response nếu upstream gửi header sai định dạng hoặc vượt giới hạn buffer. Kiểm tra error log để phân biệt lỗi cú pháp với giới hạn kích thước. Xem các header do ứng dụng, SSO, cookie hoặc proxy phía trước thêm vào.

Nếu lỗi liên quan header quá lớn, tìm nguồn tạo header và giới hạn cần thiết. Cookie phiên lớn, nhiều Set-Cookie hoặc header lặp có thể làm response vượt giới hạn. Tăng buffer chỉ nên thực hiện sau khi đo kích thước và xác định giới hạn an toàn; không dùng nó để che một response bất thường.

### 11.5. Không tìm thấy request trong access log Tomcat

Nếu proxy báo 502 nhưng không có request ID tương ứng trong Tomcat, kiểm tra theo thứ tự:

1. Proxy có chọn đúng upstream address không?
2. TCP connect có thành công không?
3. TLS handshake có hoàn tất không?
4. Request có tới đúng connector không?
5. Tomcat có nhận request nhưng đóng kết nối trước khi ghi access log không?
6. Access log có bị tắt, chuyển file, rotate hoặc chưa được thu thập không?

Nếu log proxy cho thấy connection refused, request thường chưa tới Tomcat. Nếu log cho thấy upstream reset, cần kiểm tra cả connector, JVM và mạng. Không dùng việc thiếu dòng access log làm bằng chứng duy nhất.

## 12. Chẩn đoán 503: không có năng lực phục vụ hoặc ứng dụng từ chối

### 12.1. Không có upstream khỏe mạnh

Ở tầng load balancer hoặc ingress, 503 có thể xuất hiện khi không có endpoint nào pass health check. Kiểm tra:

- Số upstream healthy/unhealthy và lý do fail.
- Readiness probe, startup probe và trạng thái rollout.
- Service selector, EndpointSlice hoặc danh sách backend.
- Chính sách drain khi deploy và thời gian graceful shutdown.
- Circuit breaker, outlier detection hoặc giới hạn concurrency.

Một Pod đang Running không đồng nghĩa ứng dụng đã sẵn sàng nhận traffic. Readiness fail có thể loại instance khỏi endpoint trong khi tiến trình vẫn chạy. Ngược lại, liveness probe không phù hợp có thể restart ứng dụng đang xử lý chậm, làm tăng lỗi trên toàn cụm.

### 12.2. Ứng dụng chủ động trả 503

Nếu Tomcat access log ghi status 503, tìm lý do trong log ứng dụng. Một số ví dụ:

- Chế độ bảo trì hoặc feature flag.
- Circuit breaker mở do dependency lỗi.
- Rate limiter từ chối request.
- Hàng đợi công việc đạt giới hạn.
- Không lấy được connection từ database pool.
- Dịch vụ phụ thuộc đang quá tải và ứng dụng chủ động từ chối sớm.

Ứng dụng nên trả thông tin lỗi vừa đủ, có thể dùng Retry-After nếu phù hợp, và ghi lý do nội bộ cùng request ID. Không đưa stack trace, hostname nội bộ hoặc thông tin cấu hình vào response gửi client.

### 12.3. Tomcat hoặc ứng dụng quá tải

Các thành phần cần kiểm tra gồm:

- **maxThreads hoặc Executor:** số thread xử lý request có thể đã được sử dụng hết. Nếu Connector dùng shared Executor, cần xem cấu hình Executor thực tế vì giới hạn thread ở Connector có thể không phải giới hạn đang có hiệu lực.
- **maxConnections:** giới hạn số kết nối mà Connector quản lý đồng thời.
- **acceptCount:** số kết nối có thể chờ khi năng lực xử lý đạt giới hạn; hành vi cuối cùng còn phụ thuộc connector và backlog của hệ điều hành.
- **Database connection pool:** request có thể chiếm thread Tomcat trong khi chờ connection.
- **CPU và GC:** CPU throttling, GC pause hoặc allocation pressure có thể làm throughput giảm mạnh.
- **Dependency:** một API chậm hoặc mất kết nối có thể giữ thread trong thời gian dài.
- **Giới hạn container/host:** giới hạn file descriptor, thread/process, memory hoặc network connection.

Khi quá tải, biểu hiện có thể là latency tăng, backlog tăng, timeout, reset hoặc từ chối request. Hãy xem metrics thread pool, connection, queue, CPU, heap, GC và pool database cùng thời điểm. Chỉ tăng maxThreads có thể làm nhiều request đồng thời tranh chấp database và khiến hệ thống suy giảm nặng hơn.

### 12.4. Phân biệt 503 do proxy và 503 do Tomcat

Dùng ba bằng chứng:

1. Status cuối cùng trong proxy access log.
2. Status upstream mà proxy ghi nhận.
3. Status của cùng request trong Tomcat AccessLogValve.

Nếu proxy trả 503 nhưng không có upstream response và Tomcat không nhận request, kiểm tra trạng thái backend, health check và circuit breaker. Nếu Tomcat ghi 503 cùng request ID, tìm logic từ chối trong ứng dụng và dependency. Nếu các mã không khớp, kiểm tra retry, error interception và tầng proxy phía trước.

## 13. Chẩn đoán 504: xác định proxy đã chờ ở giai đoạn nào

### 13.1. Connect timeout

Nếu thời gian kết nối upstream gần ngưỡng connect timeout, nguyên nhân thường nằm ở đường mạng hoặc khả năng mở kết nối:

- Upstream không phản hồi SYN hoặc packet bị drop.
- Route, firewall, network policy hoặc service mesh có vấn đề.
- DNS phân giải tới IP không truy cập được.
- Upstream đang quá tải hoặc hết năng lực nhận kết nối.
- Proxy đang kết nối nhầm địa chỉ hoặc cổng.

Kiểm tra connect time, upstream address, DNS từ môi trường proxy, TCP reachability và metrics kết nối. Nếu không có request trong Tomcat, điều đó phù hợp với khả năng request chưa tới tầng HTTP.

### 13.2. Chờ response header quá lâu

Nếu connect time thấp nhưng header time cao hoặc không có giá trị hoàn chỉnh, proxy có thể đã kết nối tới Tomcat nhưng chưa nhận được response header. Các nguyên nhân phổ biến:

- Request đang chờ thread xử lý.
- Thread bị giữ bởi database, HTTP client hoặc filesystem.
- Lock contention hoặc deadlock.
- CPU throttling, GC pause hoặc host quá tải.
- Code đồng bộ thực hiện tác vụ lâu trước khi gửi response.

Tìm request ID trong Tomcat access log. Nếu Tomcat ghi thời gian xử lý gần hoặc lớn hơn timeout proxy, lấy thread dump trong lúc sự cố, kiểm tra JFR/GC log và thời gian gọi dependency. Một thread dump sau khi sự cố kết thúc có thể bỏ lỡ trạng thái đang bị kẹt.

### 13.3. Response đang truyền nhưng bị gián đoạn

Nginx proxy_read_timeout là khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream; nó không phải lúc nào cũng là tổng thời gian tối đa cho toàn bộ response. Một response streaming có thể kéo dài lâu nếu vẫn gửi dữ liệu đều đặn, trong khi response không phát byte trong một khoảng quá dài có thể timeout.

Tương tự, proxy_send_timeout kiểm soát khoảng thời gian giữa các lần ghi dữ liệu tới upstream. Cần đọc đúng ngữ nghĩa timeout của sản phẩm proxy đang dùng, không áp dụng máy móc một con số cho mọi tầng.

### 13.4. Tomcat hoàn tất sau khi client đã nhận 504

Đây là tình huống thường gây nhầm lẫn. Ví dụ:

- 14:05:00.000 proxy gửi request tới Tomcat.
- 14:05:25.000 proxy hết thời gian chờ và trả 504.
- 14:05:31.200 Tomcat hoàn tất xử lý và ghi access log 200.

Bản ghi Tomcat 200 không phủ nhận 504 của client. Nó cho thấy Tomcat hoàn tất sau khi proxy đã từ bỏ việc chờ. Hãy kiểm tra proxy có đóng kết nối upstream không, ứng dụng có hủy tác vụ khi client disconnect không, và dependency có tiếp tục chạy hay không. Nếu request có side effect, cần thiết kế idempotency để client retry không tạo giao dịch trùng.

## 14. Đọc log theo từng loại proxy

### Nginx

Đọc access log cùng error log. Access log cho biết status, upstream address và timing; error log thường chỉ ra lỗi connect, reset, timeout hoặc header. Khi retry, kiểm tra tất cả upstream address/status/time theo thứ tự.

### Apache HTTP Server với mod_proxy

Access log nên ghi status cuối cùng, thời gian xử lý và request ID. Có thể dùng các trường như **%>s** cho status cuối cùng và **%D** cho thời gian phục vụ tính bằng micro giây trong mod_log_config. Error log của mod_proxy/mod_proxy_http cung cấp chi tiết về kết nối và đọc phản hồi upstream. Mức log debug có thể rất nhiều dữ liệu; chỉ bật có kiểm soát trong khoảng thời gian điều tra và bảo vệ log.

### Envoy

Ngoài status HTTP, Envoy có thể ghi response flags để mô tả nguyên nhân ở tầng proxy. Một số flag thường gặp gồm:

| Flag | Ý nghĩa khái quát |
|---|---|
| UH | Không có upstream host khỏe mạnh |
| UF | Upstream connection failure |
| UC | Upstream connection termination |
| UT | Upstream request timeout |
| UO | Upstream overflow |
| NR | Không tìm được route phù hợp |

Tên và cách biểu diễn chi tiết phụ thuộc phiên bản/cấu hình. Hãy đọc response flag cùng cluster, upstream host, duration và log của Envoy; đừng ánh xạ một flag thành một nguyên nhân ứng dụng duy nhất.

## 15. Timeout và retry phải theo một ngân sách thống nhất

Mỗi tầng có thể có timeout riêng: client, CDN, ingress, reverse proxy, HTTP client trong ứng dụng, database driver và chính logic nghiệp vụ. Nếu các giá trị không được thiết kế theo một ngân sách chung, request có thể tiếp tục chạy sau khi tầng gọi đã bỏ cuộc.

Một ví dụ minh họa cho API đồng bộ:

| Tầng | Ngân sách minh họa |
|---|---:|
| Database query deadline | 15 giây |
| Application deadline | 20 giây |
| Proxy upstream read timeout | 25 giây |
| Edge/load balancer timeout | 30 giây |
| Client timeout | 35 giây |

Các con số này không phải giá trị mặc định. Hãy chọn dựa trên SLO, phân bố latency, loại request và khả năng hủy tác vụ. Timeout của dependency thường phải ngắn hơn deadline ứng dụng để ứng dụng còn thời gian xử lý lỗi và trả phản hồi có kiểm soát.

Retry có thể giúp vượt qua lỗi tạm thời, nhưng cũng có thể nhân tải lên hệ thống đang quá tải. Đặc biệt, không retry mù quáng các request không idempotent như tạo đơn hàng, trừ khi API có idempotency key và cơ chế chống thực hiện trùng. Kiểm tra:

- Retry tối đa bao nhiêu lần và có exponential backoff/jitter không?
- Retry áp dụng cho method và status nào?
- Tổng thời gian của tất cả lần thử có vượt deadline của client không?
- Mỗi lần retry có được ghi trong log và trace không?
- Khi backend quá tải, retry có làm tăng số request đồng thời không?

Không tăng timeout chỉ để giảm số 504 trên dashboard. Nếu nguyên nhân là deadlock, pool cạn hoặc dependency treo, timeout dài hơn sẽ giữ thread và connection lâu hơn, làm hệ thống khó phục hồi hơn.

## 16. Lệnh kiểm tra từ đúng môi trường mạng

Các lệnh dưới đây là ví dụ cho Linux. Chạy chúng từ host, container hoặc network namespace gần proxy nhất có thể; kiểm tra từ laptop chỉ hữu ích nếu đường mạng giống với proxy.

### 16.1. Kiểm tra HTTP tới Tomcat

~~~~bash
curl -sv --connect-timeout 2 --max-time 10 \
  http://tomcat-a.internal:8080/health
~~~~

Để xem thời gian từng giai đoạn khi gọi endpoint qua proxy:

~~~~bash
curl -sS -D - -o /dev/null \
  -w 'status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://app.example.internal/api/health
~~~~

**time_starttransfer** gần với thời điểm nhận byte đầu tiên từ góc nhìn curl; **time_total** là tổng thời gian của request. Đây là dữ liệu phía client, cần đối chiếu với timing của proxy để xác định tầng tạo độ trễ.

### 16.2. Kiểm tra DNS và cổng

~~~~bash
getent hosts tomcat-a.internal
nc -vz -w 2 tomcat-a.internal 8080
ss -lntp
~~~~

Nếu dùng Windows để kiểm tra kết nối từ một máy Windows, có thể dùng:

~~~~powershell
Test-NetConnection tomcat-a.internal -Port 8080
~~~~

Kết quả từ máy Windows chỉ phản ánh đường mạng của máy đó. Nếu proxy nằm trong Kubernetes hoặc subnet riêng, cần chạy kiểm tra từ một pod/host cùng mạng với proxy.

### 16.3. Kiểm tra TLS tới upstream

~~~~bash
openssl s_client \
  -connect tomcat-a.internal:8443 \
  -servername tomcat-a.internal \
  -showcerts
~~~~

Xác minh hostname, SNI, thời hạn chứng chỉ, chain và CA tin cậy. Dùng đúng hostname mà proxy được cấu hình để xác minh; kết nối bằng IP có thể tạo ra kết quả khác nếu server chọn certificate theo SNI.

### 16.4. Kiểm tra log service Tomcat

~~~~bash
journalctl -u tomcat --since "2026-11-28 14:00:00" --until "2026-11-28 14:10:00"
~~~~

Tên service và timezone cần thay theo hệ thống. Với Tomcat chạy trong container, xem log container và trạng thái restart của workload. Kiểm tra cả log hiện tại lẫn log của lần chạy trước nếu nền tảng hỗ trợ.

### 16.5. Kiểm tra Kubernetes

~~~~bash
kubectl get pods -o wide
kubectl get endpointslice -l kubernetes.io/service-name=tomcat-service
kubectl describe pod tomcat-pod-name
kubectl logs tomcat-pod-name --since=10m
kubectl logs tomcat-pod-name --previous
~~~~

Kiểm tra Pod Ready, restart count, termination reason, probe events, EndpointSlice và log container trước đó. Nếu không có endpoint, tìm selector/service và readiness. Nếu Pod bị OOMKilled hoặc restart liên tục, kiểm tra memory limit, heap/native memory và sự kiện node.

## 17. Ba tình huống điều tra mẫu

### Tình huống A: 502 ngay sau khi deploy

**Triệu chứng:** client nhận 502 trong một khoảng ngắn sau rollout.

**Bằng chứng:**

- Proxy access log ghi status 502.
- Error log ghi connection refused tới một địa chỉ upstream.
- Không tìm thấy request ID trong Tomcat access log.
- Instance tương ứng vừa restart hoặc connector chưa bind cổng.

**Kết luận hợp lý:** proxy đã chọn một backend chưa sẵn sàng hoặc không thể kết nối tới cổng Tomcat. Đây là lỗi sẵn sàng/định tuyến trong quá trình rollout, chưa có bằng chứng code nghiệp vụ tạo 502.

**Hướng xử lý:** sửa readiness để chỉ báo Ready sau khi connector và ứng dụng thực sự sẵn sàng; kiểm tra startup probe; giữ instance cũ trong pool tới khi instance mới pass readiness; xác minh port và endpoint được cập nhật đúng.

### Tình huống B: 503 tăng khi database chậm

**Triệu chứng:** một endpoint trả 503, một số request khác tăng latency.

**Bằng chứng:**

- Proxy đã kết nối thành công tới Tomcat.
- Tomcat access log ghi 503 cùng request ID.
- Log ứng dụng ghi không lấy được connection từ database pool trong thời hạn.
- Metrics cho thấy active connection đạt giới hạn và pending acquisition tăng.

**Kết luận hợp lý:** ứng dụng chủ động trả 503 khi không thể lấy connection, còn nguyên nhân gốc nằm ở database hoặc cách ứng dụng sử dụng pool.

**Hướng xử lý:** kiểm tra truy vấn chậm, transaction giữ connection quá lâu, pool sizing, giới hạn connection của database và concurrency của endpoint. Giữ cơ chế từ chối sớm có kiểm soát để tránh giữ toàn bộ thread Tomcat trong lúc database suy giảm.

### Tình huống C: 504 nhưng Tomcat cuối cùng ghi 200

**Triệu chứng:** client nhận 504 sau khoảng 25 giây; access log Tomcat ghi 200 sau khoảng 31 giây.

**Bằng chứng:**

- Proxy connect time thấp.
- Proxy chờ response header gần 25 giây rồi trả 504.
- Tomcat ghi request hoàn tất sau 31 giây.
- Trace cho thấy một truy vấn database mất phần lớn thời gian.

**Kết luận hợp lý:** request đã vào ứng dụng nhưng xử lý lâu hơn ngân sách proxy. Tomcat hoàn tất sau khi client đã nhận timeout.

**Hướng xử lý:** tối ưu truy vấn, thêm deadline cho dependency, kiểm tra lock và pool; quyết định endpoint có phù hợp với xử lý đồng bộ không. Nếu nghiệp vụ có thể kéo dài, cân nhắc mô hình job bất đồng bộ với trạng thái và polling/callback. Không chỉ tăng proxy timeout mà bỏ qua giới hạn của client và database.

## 18. Runbook điều tra sự cố 5xx

Khi nhận cảnh báo 502/503/504 tăng đột biến, thực hiện các bước theo thứ tự sau:

1. **Xác định phạm vi:** một route, một tenant, một vùng, một proxy hay toàn bộ dịch vụ? Xem tỷ lệ lỗi và latency theo instance.
2. **Lấy mẫu request:** chọn vài request ID có timestamp, status và route đại diện. Không điều tra dựa trên một request bất thường duy nhất.
3. **Đọc log proxy:** xác định status client, upstream status, upstream address, connect/header/response time và retry.
4. **Kiểm tra health:** xem số backend healthy, readiness, rollout, drain, restart và trạng thái service discovery.
5. **Đối chiếu Tomcat:** tìm request ID trên mọi instance, xem status, duration, thread và exception.
6. **Kiểm tra dependency:** database pool, HTTP client pool, cache, queue, DNS và dịch vụ ngoài.
7. **Kiểm tra tài nguyên:** CPU, memory, GC pause, thread, file descriptor, socket, network error và giới hạn container.
8. **Thử lại có kiểm soát:** kiểm tra endpoint health và một request đại diện từ đúng network của proxy. Tránh tạo tải lớn trong lúc dịch vụ đang quá tải.
9. **Áp dụng giảm thiểu:** loại instance lỗi khỏi pool, rollback deploy, giảm concurrency, bật circuit breaker hoặc chuyển traffic theo runbook đã được kiểm chứng.
10. **Xác nhận phục hồi:** theo dõi error rate, latency, queue, pool và health trong một khoảng đủ dài; xác minh request mới đi qua đủ các tầng.
11. **Ghi lại nguyên nhân:** phân biệt nguyên nhân gốc, yếu tố góp phần và triệu chứng. Lưu request ID mẫu và mốc thời gian để phục vụ hậu kiểm.

Không restart toàn bộ cụm ngay khi thấy 5xx. Restart có thể xóa trạng thái chẩn đoán, làm mất thread dump hoặc khiến toàn bộ instance cùng khởi động lại, gây thêm áp lực lên database và cache. Nếu cần restart một instance để phục hồi, hãy thu thập log, metrics và trạng thái tiến trình trước khi thực hiện nếu tình huống cho phép.

## 19. Metrics giúp phát hiện nguyên nhân trước khi thành sự cố lớn

Theo dõi các nhóm metrics ở cả proxy và Tomcat:

| Nhóm | Metrics gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Proxy | Request count theo status, upstream error, connect/header/response latency, retry count | Lỗi phát sinh ở route hay backend nào? |
| Tomcat Connector | Current connections, max connections, busy threads, request count, processing time | Connector có đạt giới hạn hoặc tăng hàng đợi không? |
| JVM | Heap used, old generation, GC pause, allocation rate, thread count | JVM có bị GC hoặc thiếu tài nguyên không? |
| Ứng dụng | Request latency theo route, exception, queue depth, rejection | Endpoint nào chậm hoặc từ chối request? |
| Database | Active/idle/pending pool, acquisition time, query latency, connection error | Request có đang chờ database không? |
| Hệ điều hành/container | CPU usage/throttling, memory, OOM, file descriptors, socket state | Có giới hạn tài nguyên hoặc lỗi mạng không? |
| Health/deploy | Ready endpoints, restart count, rollout duration, probe failure | Backend có bị loại khỏi pool hoặc restart không? |

Đặt alert theo tỷ lệ lỗi và độ trễ, có phân nhóm theo route và instance. Một lượng nhỏ 502 trên một instance có thể bị che khuất trong tỷ lệ tổng thể. Ngược lại, cảnh báo chỉ dựa trên số lượng tuyệt đối có thể báo động quá mức khi traffic tăng. Dùng tỷ lệ, số mẫu tối thiểu và cửa sổ thời gian phù hợp với lưu lượng thực tế.

## 20. Những nhầm lẫn cần tránh

- **“502 nghĩa là Tomcat crash.”** 502 cũng có thể do sai port, sai giao thức, TLS, upstream reset hoặc phản hồi không hợp lệ.
- **“503 nghĩa là Tomcat hết maxThreads.”** 503 có thể do proxy không có backend khỏe mạnh hoặc ứng dụng chủ động từ chối; thread saturation có nhiều biểu hiện khác nhau.
- **“504 nghĩa là request không chạy.”** Ứng dụng có thể tiếp tục xử lý sau khi proxy đã timeout.
- **“Tomcat ghi 200 thì proxy không thể trả 504.”** Hai tầng đo thời gian và trạng thái ở hai điểm khác nhau; Tomcat có thể hoàn tất sau deadline của proxy.
- **“Không có access log Tomcat nghĩa là proxy chưa gửi request.”** Request có thể bị ngắt trước khi ghi log, hoặc log bị thiếu do cấu hình/thu thập.
- **“Tăng timeout sẽ chữa được 504.”** Timeout dài hơn có thể làm thread và connection bị giữ lâu hơn, tăng nguy cơ quá tải.
- **“Retry càng nhiều càng tăng độ sẵn sàng.”** Retry có thể khuếch đại tải và tạo giao dịch trùng nếu request không idempotent.
- **“X-Forwarded-For luôn là IP client.”** Header này chỉ đáng tin khi được proxy tin cậy làm sạch và truyền đúng.
- **“Một status trong dashboard đủ để tìm nguyên nhân.”** Cần request ID, log theo từng tầng, timing và metrics cùng thời điểm.

## 21. Bảo mật và chất lượng dữ liệu log

Log là dữ liệu vận hành quan trọng và cũng có thể chứa thông tin nhạy cảm. Áp dụng các nguyên tắc sau:

- Không ghi Authorization, Cookie, access token, session ID, mật khẩu hoặc body có dữ liệu cá nhân.
- Giới hạn độ dài request ID và chỉ cho phép tập ký tự an toàn để tránh log injection.
- Không tin forwarded header từ nguồn không xác thực; chỉ chấp nhận từ proxy có địa chỉ đã cấu hình.
- Phân quyền truy cập log, mã hóa đường truyền và lưu trữ, đặt thời hạn retention.
- Đồng bộ thời gian giữa proxy, Tomcat, database và node.
- Giữ lại log của lần chạy trước khi container restart nếu nền tảng hỗ trợ.
- Không bật debug log diện rộng trong production nếu chưa đánh giá dung lượng, dữ liệu nhạy cảm và tác động hiệu năng.
- Che hoặc chuẩn hóa URI có query parameter nhạy cảm trước khi ghi log.

Một request ID không phải bí mật và không thay thế authentication. Không cho phép người gọi dùng request ID để truy cập log hoặc dữ liệu của request khác.

## 22. Bài thực hành trong môi trường staging

Thực hiện trong môi trường thử nghiệm có thể kiểm soát, không gây lỗi có chủ ý trên production.

### Bài 1: Tạo 502 do upstream không lắng nghe

1. Dùng một instance Tomcat thử nghiệm với port đã biết.
2. Xác minh proxy đang trỏ tới đúng địa chỉ.
3. Dừng instance hoặc chuyển upstream sang một port không có listener.
4. Gửi một request có request ID và lưu access/error log của proxy.
5. Xác minh status client, upstream address và lỗi connect.
6. Kiểm tra Tomcat không có request tương ứng, sau đó khôi phục instance và xác minh health check.

Mục tiêu là nhận biết lỗi kết nối trước tầng HTTP, không nhầm với exception trong Servlet.

### Bài 2: Tạo 503 từ ứng dụng

1. Tạo endpoint staging trả 503 có kiểm soát và ghi request ID.
2. Gửi request qua proxy.
3. Đối chiếu status client, upstream status và Tomcat AccessLogValve.
4. Tìm request ID trong log ứng dụng.
5. Thử thêm Retry-After nếu phù hợp và quan sát cách client xử lý.

Mục tiêu là xác nhận 503 có thể xuất phát từ ứng dụng và phải có bằng chứng ở Tomcat.

### Bài 3: Tạo 504 do xử lý chậm

1. Tạo endpoint staging có thời gian chờ cố định dài hơn timeout proxy.
2. Đặt timeout proxy thấp để tái hiện lỗi.
3. Ghi timestamp và request ID ở client, proxy và Tomcat.
4. Quan sát thời điểm client nhận 504 và thời điểm Tomcat ghi access log.
5. Kiểm tra tác vụ có tiếp tục chạy sau khi client disconnect hay không.
6. Khôi phục timeout và xóa endpoint thử nghiệm sau khi hoàn tất.

Mục tiêu là hiểu sự khác nhau giữa thời điểm proxy từ bỏ request và thời điểm ứng dụng hoàn tất xử lý.

### Bài 4: Quan sát retry và tính idempotent

1. Cấu hình staging có hai upstream, một upstream cố ý không khỏe mạnh.
2. Gửi request idempotent và quan sát các lần upstream được thử.
3. Kiểm tra log có ghi đủ địa chỉ, status và timing của từng lần thử không.
4. Với endpoint tạo dữ liệu, dùng idempotency key và xác minh retry không tạo bản ghi trùng.
5. Đánh giá tổng thời gian retry có nằm trong deadline client không.

Mục tiêu là hiểu retry ảnh hưởng đến tải, thời gian và tính đúng đắn nghiệp vụ.

## 23. Checklist vận hành production

Trước khi đưa cấu hình vào production, xác minh các điểm sau:

- [ ] Biết đầy đủ đường đi từ client qua CDN/WAF/proxy tới Tomcat.
- [ ] Access log proxy ghi status cuối cùng, upstream address/status và timing.
- [ ] Tomcat AccessLogValve ghi status, duration, request ID và instance.
- [ ] Log ứng dụng có request ID hoặc trace ID, không ghi dữ liệu nhạy cảm.
- [ ] Proxy tạo hoặc xác thực request ID; header forwarded chỉ được tin từ proxy tin cậy.
- [ ] Health check và readiness phản ánh khả năng nhận request thực tế.
- [ ] Timeout của client, proxy, ứng dụng và dependency nằm trong một ngân sách thống nhất.
- [ ] Retry có giới hạn, backoff và quy tắc idempotency.
- [ ] Metrics bao phủ proxy, Connector, JVM, application pool và dependency.
- [ ] Có runbook phân biệt connection failure, no healthy upstream và upstream timeout.
- [ ] Log, trace và metrics có timestamp đồng bộ và retention phù hợp.
- [ ] Có bài kiểm tra staging cho 502, 503, 504 và xác minh log sau mỗi bài.

## 24. Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): định nghĩa ngữ nghĩa các status code HTTP, gồm 502, 503 và 504.
- [Nginx ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, timeout, retry và các chỉ thị proxy liên quan.
- [Nginx ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format, access_log và các biến upstream.
- [Apache Tomcat 10.1 — Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html#Access_Log_Valve): cấu hình AccessLogValve và pattern token.
- [Apache Tomcat 10.1 — Remote IP Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html#Remote_IP_Valve): xử lý thông tin địa chỉ và giao thức từ reverse proxy tin cậy.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): cấu hình Connector và giới hạn kết nối/thread.
- [Apache HTTP Server — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html): cấu hình reverse proxy và worker.
- [Envoy — Access log response flags](https://www.envoyproxy.io/docs/envoy/latest/configuration/observability/access_log/usage): ý nghĩa các response flag trong log Envoy.
- [Kubernetes — Liveness, Readiness và Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): cách probe ảnh hưởng trạng thái và vòng đời workload.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): truyền trace context giữa các dịch vụ.

Khi điều tra 502, 503 hoặc 504, hãy nối ba bằng chứng: mã trạng thái client nhận, phản hồi mà proxy quan sát ở upstream và kết quả Tomcat ghi nhận cho cùng request. Request ID giúp nối các bản ghi; timing giúp xác định tầng bắt đầu chậm hoặc mất kết nối. Khi ba góc nhìn này khớp nhau, việc chọn hành động khắc phục sẽ dựa trên nguyên nhân có thể kiểm chứng thay vì phỏng đoán từ một mã lỗi.

