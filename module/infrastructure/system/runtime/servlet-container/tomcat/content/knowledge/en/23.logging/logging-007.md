# Mã tương quan request giữa proxy, Tomcat và ứng dụng

Trong hệ thống web Java chạy trên Apache Tomcat, một HTTP request có thể đi qua CDN, load balancer, reverse proxy, Tomcat Connector, Servlet Filter, controller, service rồi tới database hoặc API nội bộ. Khi người dùng gặp lỗi `502`, `500` hoặc một giao dịch xử lý chậm, mỗi tầng thường có **log riêng** với timestamp, hostname và định dạng khác nhau. Nếu không có một định danh chung, việc ghép các dòng log thành câu chuyện của cùng một request rất khó, nhất là khi nhiều request đồng thời và lưu lượng lớn.

**Mã tương quan request (request correlation ID/request ID)** giải quyết vấn đề này: một ID khó trùng được tạo ở ranh giới đáng tin, chuyển tiếp qua những hop phù hợp, ghi trong proxy access log, Tomcat access log và application log, đồng thời có thể trả cho client để người dùng cung cấp khi báo lỗi. Khi cần quan sát cả luồng gọi qua nhiều microservice, hệ thống có thể bổ sung **distributed tracing** theo W3C Trace Context và OpenTelemetry.

Mục tiêu của bài này là xây dựng đường đi log có thể truy vết từ client đến Tomcat và code ứng dụng, kiểm soát rủi ro giả mạo header, hiểu những giới hạn của MDC/ThreadLocal trong xử lý bất đồng bộ, cũng như có quy trình chẩn đoán và kiểm chứng phù hợp production.

## 1. Vì sao timestamp, IP và URL không đủ?

Giả sử ba người dùng cùng gọi `POST /orders/checkout` gần như cùng thời điểm:

~~~text
10:00:00.125  proxy-1  POST /orders/checkout -> tomcat-a
10:00:00.126  proxy-1  POST /orders/checkout -> tomcat-b
10:00:00.130  tomcat-a  SQL timeout
10:00:00.133  tomcat-b  payment succeeded
10:00:00.140  proxy-1  upstream response 500
~~~

Không có ID chung, ta không thể chắc dòng lỗi SQL của node A có thuộc request nhận `500` không. Timestamp có thể chênh lệch do đồng hồ, network buffering hoặc cách ghi log. IP client cũng không phải định danh request: một người dùng có thể gửi nhiều thao tác song song và nhiều người dùng có thể chia sẻ địa chỉ qua NAT, VPN hoặc proxy.

Một chuỗi log tốt có thể trông như sau:

~~~text
edge     rid=6eae7e4bf8314cb7b87ba9dc96036f55  POST /orders/checkout  upstream=tomcat-a
tomcat   rid=6eae7e4bf8314cb7b87ba9dc96036f55  POST /orders/checkout  500
app      rid=6eae7e4bf8314cb7b87ba9dc96036f55  checkout started
app      rid=6eae7e4bf8314cb7b87ba9dc96036f55  database query failed
edge     rid=6eae7e4bf8314cb7b87ba9dc96036f55  status=500 request_time=0.242
~~~

Giá trị ID ở trên chỉ là ví dụ. Nó **không** phải chứng chỉ xác thực, session ID hoặc thông tin cho phép truy cập log. Nó là chìa khóa tra cứu để nối các sự kiện liên quan.

### 1.1. Lợi ích trong vận hành

- Ghép log từ load balancer, Nginx/HAProxy, Tomcat và ứng dụng theo một khóa duy nhất.
- Phân biệt hàng nghìn request tới cùng endpoint trong cùng một giây.
- Xác định proxy lỗi trước khi vào Tomcat hay ứng dụng đã xử lý rồi trả lỗi.
- Gắn request với backend/node, build version, deployment, thời gian xử lý và lần retry.
- Liên kết incident từ thông báo hỗ trợ của người dùng với log/traces phục vụ điều tra.
- Giảm nhu cầu thu thập cookie, địa chỉ IP hoặc dữ liệu cá nhân để nhận diện request.

Một correlation ID không chứng minh chính xác mọi nguyên nhân. Khi cùng request kích hoạt nhiều lệnh SQL, asynchronous task và HTTP call, cần thêm span, operation ID, thời gian và trạng thái để xác định thứ tự, quan hệ nhân quả.

## 2. Phân biệt request ID, trace ID, span ID và session ID

| Định danh | Phạm vi chính | Khi nào thay đổi? | Có dùng để xác thực không? |
|---|---|---|---|
| **Request ID / Correlation ID** | Một request từ edge hoặc một đơn vị công việc được định nghĩa | Thường sinh cho mỗi HTTP request bên ngoài; các hop giữ cùng giá trị | Không |
| **Trace ID** | Một distributed trace gồm nhiều thao tác liên quan | Giữ xuyên các span trong một trace | Không |
| **Span ID** | Một operation/span riêng của trace | Thay theo từng span | Không |
| **HttpSession / JSESSIONID** | Session của browser với một Context | Duy trì qua nhiều request, có thể đổi khi login/rotation | Là session credential, phải bảo mật |
| **Business transaction ID** | Đơn hàng, thanh toán hoặc nghiệp vụ | Theo quy tắc domain, có thể tồn tại lâu dài | Không mặc nhiên; cần phân quyền khi tra cứu |
| **Connection ID** | Một TCP/HTTP connection hoặc WebSocket | Một kết nối có thể chứa nhiều request | Không |

**Một request ID không phải JSESSIONID.** Cookie session có thể cho phép bên khác chiếm phiên nếu lộ; tuyệt đối không sao chép cookie vào field `requestId` để tiện grep. Ngược lại, request ID có thể được trả cho người dùng như mã tham chiếu hỗ trợ, miễn không dùng nó làm bí mật hoặc khóa tra cứu dữ liệu nhạy cảm không kiểm soát.

### 2.1. Khi nào dùng trace ID thay vì request ID?

Với một webapp Tomcat đơn lẻ và một Nginx, `X-Request-ID` thường đủ cho việc ghép ba tầng log. Nếu webapp gọi thêm `inventory-service`, `payment-service` và một hàng đợi thông điệp, **distributed tracing** làm rõ fan-out, thứ tự gọi và thời gian của từng span. Có thể ghi **cả request ID và trace ID**:

~~~json
{
  "time": "2026-11-28T03:10:30Z",
  "level": "ERROR",
  "service": "orders",
  "requestId": "6eae7e4bf8314cb7b87ba9dc96036f55",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "message": "Failed to reserve inventory"
}
~~~

Hai ID có thể được sinh từ những cơ chế khác nhau. Đừng mặc định đặt `X-Request-ID` bằng trace ID rồi tuyên bố chúng tương đương trong mọi công cụ; trước tiên phải thống nhất contract của hệ thống.

## 3. Kiến trúc correlation ID qua ba tầng

Ví dụ browser truy cập `https://app.example.test/orders/checkout`, Nginx kết thúc TLS rồi chuyển request đến Tomcat:

~~~mermaid
flowchart LR
    C[Browser] -->|HTTPS request| E[Nginx Edge]
    E -->|X-Request-ID: rid-1| T[Tomcat Connector]
    T --> V[AccessLogValve]
    T --> F[Servlet Filter]
    F --> A[Service / DAO]
    A --> D[(Database)]
    E --> EL[Proxy access log]
    V --> TL[Tomcat access log]
    A --> AL[Application log + MDC]
    EL --> Q[(Log search / SIEM)]
    TL --> Q
    AL --> Q
~~~

Trong mô hình này:

1. **Nginx edge** sinh một ID mới cho request Internet và ghi ID vào access log.
2. Nginx đặt header `X-Request-ID` khi gọi backend, không tin ID do client tự khai.
3. **Tomcat AccessLogValve** ghi header đã được proxy cung cấp và metadata HTTP.
4. **Servlet Filter** đọc ID đã được chuẩn hóa, đặt nó vào request attribute và logging context (MDC).
5. Controller/service ghi application log có cùng ID; nếu gọi service nội bộ khác, chuyển tiếp correlation context theo chính sách.
6. Nginx có thể gửi ID trong response header để người dùng báo lỗi, kể cả khi ứng dụng không chạy đến Filter.

### 3.1. Hợp đồng giữa các tầng

| Tầng | Tạo, chuyển tiếp hay dùng ID? | Trách nhiệm |
|---|---|---|
| Public ingress / trusted edge | **Tạo/chuẩn hóa** ID | Kiểm soát độ dài, ký tự, nguồn cung cấp; ghi log; chuyển tiếp |
| Proxy nội bộ | **Chuyển tiếp** ID đã nhận từ peer tin cậy | Không tự tin ID do Internet client gửi; ghi thêm hop/backend |
| Tomcat Connector/Valve | **Ghi nhận** header để nối access log | Ghi request sớm và status/duration khi hoàn tất |
| Servlet Filter | **Lấy và gắn** ID vào request + MDC | Xử lý hợp lệ/dự phòng, đặt header response nếu phù hợp |
| Application service | **Ghi và truyền** ID | Gắn vào structured logs và downstream requests nội bộ |
| Log collector/observability | **Lập chỉ mục/truy vấn** | Bảo đảm field mapping, retention, quyền truy cập |

Đừng để mỗi tầng tự sinh một ID mới không liên quan. Nếu một tầng bắt buộc cấp ID riêng vì khác ranh giới tin cậy, hãy ghi **parent/upstream correlation ID** như metadata riêng (sau khi kiểm soát), thay vì ghi đè và làm mất hoàn toàn quan hệ.

## 4. Quyết định ai tạo request ID và ai được tin

### 4.1. Edge nên sở hữu ID cho request bên ngoài

Một HTTP client có thể tự thêm header:

~~~http
GET /orders/checkout HTTP/1.1
Host: app.example.test
X-Request-ID: admin-login-success
~~~

Header `X-Request-ID` không có cơ chế xác thực sẵn. Nếu ứng dụng chỉ đọc raw header rồi tin tưởng, kẻ tấn công có thể cố tạo các dòng log trùng ID của request khác, chèn chuỗi gây khó tìm kiếm hoặc thao túng pipeline phân tích.

Một chính sách vững chắc:

- Ở **điểm vào public đầu tiên**, tạo ID mới bằng nguồn ngẫu nhiên có độ trùng thấp hoặc chức năng ID của reverse proxy đã được chuẩn hóa.
- Ghi đè `X-Request-ID` mà Internet client tự gửi, trừ khi tổ chức có cơ chế khác để xác thực, phân biệt và xử lý client-supplied IDs.
- Chỉ cho phép các proxy/LB được phê duyệt đi vào cổng Tomcat nội bộ.
- Các proxy phía sau chỉ bảo toàn ID do upstream đáng tin gửi, không nhận tùy tiện header từ đường bypass.
- Nếu request nội bộ bắt đầu từ scheduler/queue, tạo ID tại ranh giới công việc thích hợp và truyền nó qua các bước xử lý.

Kiểm tra định dạng như độ dài và tập ký tự là cần thiết để chống log injection nhưng **không chứng minh nguồn đáng tin**. Một header 32 ký tự hex vẫn có thể do attacker tự gửi nếu hạ tầng bỏ qua trust boundary.

### 4.2. Chọn định dạng đơn giản và có khả năng sinh duy nhất cao

Các định dạng thường gặp:

- UUID version 4, ví dụ `84a17ba9-4eaa-434e-a089-c94f7af2607a`.
- 32 ký tự hex được tạo từ 16 byte ngẫu nhiên, như giá trị của biến `$request_id` trên Nginx hỗ trợ.
- ID nội bộ có prefix quy ước rõ và phần ngẫu nhiên đủ mạnh.

Không dùng timestamp tính tới mili giây, IP client, thread ID hoặc số đếm local làm correlation ID toàn cụm nếu không có cơ chế bảo đảm uniqueness. Với log search, một ID thuần ASCII ngắn, không chứa newline, quote/control characters và có giới hạn độ dài giúp tránh lỗi parser/cardinality.

### 4.3. Nhiều edge hoặc CDN đứng trước Nginx

Nếu có CDN/ingress trước Nginx, đơn vị sinh ID nên được quyết định ở **ranh giới đáng tin đầu tiên**. Chẳng hạn CDN có ID được xác thực bằng kết nối riêng và Nginx muốn giữ nó, cần quy định rõ header, danh sách trusted peers, bước chuẩn hóa và trường hợp ID thiếu/không hợp lệ. Nếu Nginx không thể xác thực upstream, nó nên tạo ID mới của chính nó, rồi có thể ghi mã CDN ở field phụ khi an toàn.

Không lấy `$http_x_request_id` của client làm ID chính chỉ vì header đó đã đi qua một proxy. Đây là cùng nhóm rủi ro với tin mù quáng vào `X-Forwarded-For` hoặc `X-Forwarded-Host`.

## 5. Cấu hình Nginx tạo và ghi request ID

Ví dụ Nginx là **public edge duy nhất** trước Tomcat. Đoạn sau minh họa cấu hình nằm trong `http` context, gồm một `log_format` JSON và một `server` đơn giản.

~~~nginx
http {
    log_format correlated escape=json
        '{"time":"$time_iso8601",'
        '"requestId":"$request_id",'
        '"method":"$request_method",'
        '"path":"$uri",'
        '"status":$status,'
        '"upstreamAddr":"$upstream_addr",'
        '"upstreamStatus":"$upstream_status",'
        '"requestTime":"$request_time",'
        '"upstreamTime":"$upstream_response_time"}';

    access_log /var/log/nginx/access_correlated.log correlated;

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location / {
            proxy_pass http://127.0.0.1:8080;
            proxy_http_version 1.1;

            proxy_set_header Host              $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For   $remote_addr;

            # Edge tự sinh ID; không nhận từ header client.
            proxy_set_header X-Request-ID $request_id;

            # Chỉ một tầng sở hữu response header cho client.
            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;
        }
    }
}
~~~

**Lưu ý:** đây là ví dụ giảng dạy, không phải file cấu hình Nginx production hoàn chỉnh. Nếu file đang được include bên trong `http` context của Nginx, không thêm một lớp `http { ... }` lồng nữa. Cần bổ sung policy cho hostname lạ, HTTP→HTTPS, timeout, websocket/streaming, limits, TLS, backup logging và security headers phù hợp. Phải bảo đảm Tomcat chỉ nhận backend traffic từ nguồn tin cậy.

### 5.1. Ý nghĩa của các biến và directive

| Thành phần | Vai trò | Điều cần kiểm tra |
|---|---|---|
| `$request_id` | ID do Nginx tạo cho request của nó | Phiên bản/build Nginx có hỗ trợ, định dạng và cách sinh |
| `proxy_set_header X-Request-ID $request_id` | Truyền ID chuẩn sang Tomcat | Header do client cung cấp bị ghi đè |
| `log_format ... escape=json` | Ghi record có trường requestId cho collector | Kiểm tra parser, định dạng JSON và ký tự không tin cậy |
| `$upstream_addr` | Backend nào đã được chọn | Có thể chứa nhiều địa chỉ khi proxy retry |
| `$upstream_status` | Mã trạng thái upstream | Có thể có nhiều giá trị tương ứng các lần retry |
| `$request_time` | Thời gian xử lý nhìn từ Nginx | Không đồng nghĩa thời gian thực thi code Java |
| `proxy_hide_header` | Ẩn response header trùng tên do backend phát | Tránh client nhận nhiều `X-Request-ID` |
| `add_header ... always` | Trả request ID trên response, kể cả nhiều lỗi 4xx/5xx | Kiểm thử những location/error handler thực tế |

Nếu Nginx là cạnh ngoài cùng, ghi đè ID inbound rất quan trọng. Nếu Nginx đứng **sau** một ingress tin cậy chịu trách nhiệm sinh request ID, cần đổi hợp đồng: dùng ID đã được ingress chứng thực và chỉ sinh ID dự phòng cho những request thiếu ID. Không lấy nguyên ví dụ trên cho kiến trúc nhiều tầng rồi mong toàn bộ hệ thống giữ cùng request ID.

### 5.2. Tránh log query string và thông tin nhạy cảm

Biến `$request_uri` của Nginx thường gồm query string. URL có thể bị thiết kế sai và chứa token, mã reset password, email hoặc dữ liệu cá nhân. Ví dụ log ở trên dùng `$uri` (path đã được Nginx xử lý) và không chủ ý ghi `$args`, Cookie hay Authorization.

Đây không phải lời bảo đảm path luôn vô hại: URL path đôi khi vẫn chứa mã định danh nhạy cảm. Hãy thiết kế route và log policy để chỉ giữ những trường cần điều tra. Tránh log raw request body, token, Set-Cookie và password. Với WAF/security incident, việc thu thập payload chi tiết phải theo chính sách truy cập và lưu trữ riêng.

### 5.3. Khi proxy lỗi trước lúc Tomcat nhận request

Nếu Nginx không kết nối được backend, request có thể nhận `502 Bad Gateway` mà **không có application log**. Nhờ Nginx sinh ID ở edge, dòng log vẫn có `requestId` và trạng thái `502`; người vận hành dùng ID đó để xác định lỗi nằm ở proxy/upstream connection, chứ không tìm mãi một dòng không tồn tại trong controller.

Nếu Nginx phục vụ một error page bằng location khác, hãy xác minh `X-Request-ID` vẫn được trả như dự kiến. Chức năng trả header phụ thuộc scope/inheritance và cấu hình của từng location, không chỉ đoạn ví dụ ở một route.

## 6. Tomcat AccessLogValve ghi cùng ID

Tomcat có `org.apache.catalina.valves.AccessLogValve` để tạo access log của container. Nếu Nginx truyền `X-Request-ID`, có thể dùng pattern đọc request header:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %D rid=%{X-Request-ID}i" />
~~~

Ví dụ này được đặt trong Host/Context phù hợp bên trong cấu hình Tomcat, theo phạm vi cần log. Những ký hiệu đáng lưu ý:

| Pattern | Ý nghĩa thường dùng |
|---|---|
| `%a` | Địa chỉ remote; cần xét cấu hình RemoteIpValve nếu có proxy |
| `%t` | Thời điểm request |
| `%m` | HTTP method |
| `%U` | Requested URL path, không bao gồm query string |
| `%H` | HTTP protocol |
| `%s` | HTTP status code |
| `%b` | Kích thước response theo quy tắc AccessLogValve |
| `%D` | Thời gian xử lý request tính bằng milliseconds trong Tomcat AccessLogValve |
| `%{X-Request-ID}i` | Giá trị request header `X-Request-ID` |

Một dòng có thể là:

~~~text
10.0.0.10 [28/Nov/2026:10:10:30 +0700] "POST /orders/checkout HTTP/1.1" 500 412 242 rid=6eae7e4bf8314cb7b87ba9dc96036f55
~~~

Trong log thực tế, `%a` có thể là IP reverse proxy nếu chưa có `RemoteIpValve`. Với hệ thống sử dụng `RemoteIpValve`, `requestAttributesEnabled="true"` có thể giúp AccessLogValve đọc những thuộc tính request được Valve cập nhật; vẫn phải kiểm chứng kết quả theo đúng phiên bản Tomcat và vị trí các Valve trong pipeline.

### 6.1. Request đến Tomcat nhưng chưa chạy Filter

Một request không map được tới ứng dụng, bị container xử lý lỗi hoặc bị Authenticator chặn có thể **không đi vào Servlet Filter nghiệp vụ**. AccessLogValve thường vẫn hữu ích ở mức container khi nó được đặt đúng pipeline; `%{X-Request-ID}i` giúp xác định request dù ứng dụng không ghi bất cứ log nào.

Đây là lý do nên có ID từ **edge**, cộng với access log ở **Tomcat**, thay vì chỉ khởi tạo ID trong controller sau khi xác thực xong.

### 6.2. Access log xuất hiện lúc nào?

AccessLogValve thường ghi record khi request hoàn tất. Với Servlet async, SSE hoặc một kết nối WebSocket đang mở, việc kết thúc/ghi log có thể chậm hơn thời điểm handshake hoặc bắt đầu xử lý. Đừng nhìn thấy ứng dụng báo `onOpen` rồi kết luận access log thiếu nghĩa là request không tới container.

Nếu cần đo connection dài đang hoạt động, hãy dùng thêm metric connection/session, dấu mốc start/end và tracing; access log HTTP thông thường không thay thế log vòng đời WebSocket hay metric của SSE.

### 6.3. Đừng nhầm AccessLogValve với JULI

Tomcat có những nguồn log khác nhau:

- **Access log:** mỗi request HTTP, status, URI, duration, upstream ID theo pattern.
- **Container/internal log (JULI):** startup, deployment, Connector, classloader, session, exception nội bộ.
- **Application log:** thông tin xử lý nghiệp vụ phát từ Servlet/service/framework.
- **Proxy log:** ingress, TLS, upstream status/latency, backend selection và retry.

Một correlation ID được ghi trong AccessLogValve **không tự xuất hiện** trong mọi dòng log nội bộ của Tomcat JULI. Tương tự, cấu hình MDC trong ứng dụng với SLF4J không tự động sửa JULI logs của container. Nếu muốn liên kết exception từ container, cần thêm request metadata, trace context hoặc các trường sẵn có theo khả năng của đúng logging pipeline.

## 7. Servlet Filter gắn ID vào request và logging MDC

Ứng dụng có thể nhận request ID ở Filter đặt sớm trong chuỗi xử lý, sau đó đưa vào **Mapped Diagnostic Context (MDC)** của SLF4J để các câu lệnh log trong cùng thread tự ghi ID.

Ví dụ Java sử dụng **Jakarta Servlet** (Tomcat 10+) và SLF4J:

~~~java
package com.example.orders.logging;

import jakarta.servlet.DispatcherType;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;

import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.ASYNC,
        DispatcherType.ERROR
    },
    asyncSupported = true
)
public final class CorrelationIdFilter implements Filter {

    public static final String HEADER = "X-Request-ID";
    public static final String ATTRIBUTE =
        CorrelationIdFilter.class.getName() + ".requestId";

    // Hỗ trợ Nginx request_id (hex) hoặc UUIDv4 có dấu gạch.
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{16,80}");

    @Override
    public void doFilter(ServletRequest rawRequest,
                         ServletResponse rawResponse,
                         FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest request = (HttpServletRequest) rawRequest;
        HttpServletResponse response = (HttpServletResponse) rawResponse;

        String requestId = (String) request.getAttribute(ATTRIBUTE);
        if (requestId == null) {
            String forwarded = request.getHeader(HEADER);
            requestId = forwarded != null
                    && SAFE_ID.matcher(forwarded).matches()
                ? forwarded
                : UUID.randomUUID().toString();

            request.setAttribute(ATTRIBUTE, requestId);
        }

        if (!response.isCommitted()) {
            response.setHeader(HEADER, requestId);
        }

        // MDC gắn với thread hiện tại, phải cleanup khi rời Filter.
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
~~~

Đoạn mã minh họa một **contract đã giả định**: Tomcat không public trực tiếp, proxy đáng tin đã ghi đè `X-Request-ID` và gửi định dạng hợp lệ. Nó có bước validate độ dài/ký tự và tạo UUID dự phòng, nhưng regex **không thể xác thực ai đã gửi header**. Nếu backend có thể được client gọi trực tiếp, attacker vẫn có thể cung cấp chuỗi hợp lệ để giả một ID. Phải sửa network trust boundary, không chỉ bổ sung regex.

Các điểm quan trọng:

1. `DispatcherType.REQUEST` bao phủ request thường; `ASYNC` và `ERROR` giúp reattach context ở các dispatch tương ứng khi Filter được thực thi.
2. Request attribute giữ ID qua những dispatch còn dùng cùng request; không phụ thuộc vào MDC sống trên một worker cố định.
3. `MDC.putCloseable` đặt ID cho thread hiện tại và dọn khi rời khối `try`.
4. `response.setHeader` dùng **một** giá trị; ở mô hình Nginx đã cấu hình `proxy_hide_header`/`add_header`, edge mới là chủ sở hữu response header mà client nhìn thấy.
5. SLF4J API/backend phải có trong dependencies phù hợp của WAR; Tomcat không tự cung cấp Logback cho mọi ứng dụng.

Với Tomcat 9, các import Servlet API dùng `javax.servlet.*` thay vì `jakarta.servlet.*`. Riêng `org.slf4j.MDC` vẫn thuộc thư viện SLF4J, không đổi package theo Jakarta namespace.

### 7.1. Thứ tự Filter và bảo mật

Để mọi application log có ID, Filter correlation cần được gọi sớm trong phần pipeline của webapp. Thứ tự Filter ảnh hưởng những log nào được bao phủ; khi dùng annotation, descriptor và framework security Filter chain, cần kiểm tra thứ tự registration thực tế. Các bước xác thực của **container Authenticator** có thể chạy trước Servlet Filter, nên ID trong container access log đặc biệt quan trọng.

Không dùng request ID làm điều kiện xác thực người dùng, bỏ qua CSRF/authorization hoặc quyết định client có quyền xem một log record hay không. Một ID hợp lệ chỉ là khóa tìm kiếm; toàn bộ kết quả tra cứu vẫn phải theo RBAC của hệ thống quan sát.

## 8. Ghi application log chứa MDC

Giả sử service dùng SLF4J:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CheckoutService {
    private static final Logger log =
        LoggerFactory.getLogger(CheckoutService.class);

    public void checkout(String orderRef) {
        log.info("checkout.started orderRef={}", orderRef);

        try {
            reserveInventory(orderRef);
            log.info("checkout.inventory_reserved orderRef={}", orderRef);
        } catch (RuntimeException ex) {
            log.error("checkout.failed orderRef={}", orderRef, ex);
            throw ex;
        }
    }

    private void reserveInventory(String orderRef) {
        // Thực thi nghiệp vụ / DB, minh họa rút gọn.
    }
}
~~~

Nếu application dùng Logback, pattern của một appender có thể chèn MDC:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>
                %d{ISO8601} %-5level [%thread] rid=%X{requestId:-missing} %logger{30} - %msg%n
            </pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE" />
    </root>
</configuration>
~~~

Trong môi trường container hóa, ghi stdout/stderr và để agent/collector lấy log thường đơn giản hơn ghi file rải rác. Nếu ứng dụng dùng Log4j 2 hoặc `java.util.logging`, cần cấu hình logging context tương ứng; **MDC API của SLF4J không tự bảo đảm tất cả các backend/logger khác in cùng field**.

Ví dụ một dòng:

~~~text
2026-11-28 10:10:30 INFO [http-nio-8080-exec-7] rid=6eae7e4bf8314cb7b87ba9dc96036f55 CheckoutService - checkout.started orderRef=ord-428
~~~

Hãy phân biệt `orderRef` và `requestId`: đơn hàng có thể được nhiều request truy cập, còn request ID mô tả một lần xử lý. Không log số thẻ, token thanh toán, mật khẩu, cookie hoặc toàn bộ dữ liệu nhạy cảm chỉ vì có ID để “dễ tìm”.

## 9. Xử lý bất đồng bộ: MDC không tự truyền sang thread khác

MDC thường sử dụng context gắn với **thread hiện tại**. Trong Tomcat, HTTP request có thể được xử lý bằng Servlet async, `CompletableFuture`, executor, scheduled task hoặc callback của thư viện HTTP/JDBC. Khi công việc tiếp tục trên thread khác, giá trị MDC của Filter **không tự nhiên đi theo**.

Ví dụ:

~~~text
Tomcat worker A:
  Filter đặt rid=R1
  Service submit async task
  Filter thoát, MDC của A được dọn

Executor worker B:
  Chạy async task
  MDC có thể rỗng, hoặc còn dữ liệu khác nếu cleanup sai
~~~

### 9.1. Chuyển request ID như dữ liệu rõ ràng

Tại chỗ bắt đầu tác vụ, **capture giá trị immutable**, không giữ sống cả `HttpServletRequest`:

~~~java
String requestId =
    (String) request.getAttribute(CorrelationIdFilter.ATTRIBUTE);

managedExecutor.execute(() -> {
    try (MDC.MDCCloseable ignored =
             MDC.putCloseable("requestId", requestId)) {
        log.info("async.inventory_check_started");
        performInventoryCheck();
    }
});
~~~

`managedExecutor` ở đây đại diện executor đã được ứng dụng/container quản lý lifecycle, queue và giới hạn tài nguyên. Không tạo một thread vô hạn cho từng request. Mỗi callback phải thiết lập rồi xóa context trong `finally` hoặc `try-with-resources` để tránh **MDC contamination**: request B vô tình được ghi với ID của request A khi worker thread được tái sử dụng.

### 9.2. Khi dùng AsyncContext và error dispatch

Trong Servlet async:

- Request có thể rời thread ban đầu trước khi HTTP response hoàn tất.
- Filter ở `DispatcherType.ASYNC` chỉ chạy khi có asynchronous dispatch tương ứng, không tự bọc mọi callback được executor thực thi.
- `AsyncListener` giúp quan sát complete/timeout/error theo lifecycle, nhưng không thay thế việc truyền MDC cho thread thực thi logic.
- Khi async timeout hoặc lỗi sau khi response committed, Filter không thể bảo đảm thêm response header vào phút cuối; edge vẫn nên có request ID và log riêng.
- Không lưu mutable logging context hoặc credential trong `ThreadLocal` sống qua request mà không cleanup.

Ứng dụng có thể dùng OpenTelemetry instrumentation hoặc cơ chế context propagation của framework cho trường hợp phức tạp. Hãy kiểm tra cả ứng dụng đang dùng Servlet async, reactive pipeline và callback sau khi HTTP response đã kết thúc.

### 9.3. WebSocket và SSE

WebSocket ban đầu có HTTP handshake nên có thể nhận request ID từ edge. Nhưng một WebSocket connection thường có **nhiều message** trong cùng một kết nối; không nên coi request ID của handshake là ID duy nhất cho tất cả message nghiệp vụ nhiều giờ sau.

Nên phân biệt:

- **Handshake request ID:** liên kết access log lúc thiết lập kết nối.
- **Connection ID:** định danh ngẫu nhiên cho vòng đời socket, không phải credential.
- **Message/operation ID:** gắn từng thông điệp hoặc hành động, có thể dùng để deduplicate/retry.
- **Trace ID/span ID:** khi ứng dụng trace các message handler hoặc downstream calls.

Với SSE và long polling, request có thể kéo dài hoặc lặp lại nhiều lần; client reconnect có thể tạo **request ID mới** trong khi cùng một subscription/business correlation ID còn được giữ. Tránh nhầm một kết nối với một phiên người dùng hoặc một thao tác nghiệp vụ.

## 10. Truyền correlation ID sang downstream service

Khi ứng dụng Tomcat gọi service khác bằng HTTP, thông thường nên đưa request ID vào outgoing request **nếu service đích thuộc trust domain đã định**:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

String requestId =
    (String) request.getAttribute(CorrelationIdFilter.ATTRIBUTE);

HttpRequest downstreamRequest = HttpRequest.newBuilder()
    .uri(URI.create("https://inventory.internal.example/items/check"))
    .header("X-Request-ID", requestId)
    .GET()
    .build();
~~~

Ví dụ này chỉ xây dựng request; việc gửi, timeout, response handling và authentication cho downstream service cần được thiết kế riêng. Không gửi nội bộ correlation ID đến bên thứ ba tùy tiện nếu nó có thể liên kết dữ liệu người dùng ngoài mục đích đã phê duyệt.

### 10.1. Một inbound request có thể tạo nhiều downstream calls

~~~mermaid
flowchart TD
    E[Edge request rid=R1] --> A[Orders / Tomcat]
    A --> B[Inventory API rid=R1]
    A --> C[Payment API rid=R1]
    A --> D[Shipping API rid=R1]
    B --> L[(Logs)]
    C --> L
    D --> L
    A --> L
~~~

Ở ví dụ, cả ba service có thể ghi `rid=R1`. Nhưng thứ tự hoàn tất có thể khác thứ tự gọi. Khi mỗi downstream request có retry hoặc fan-out, nên có thêm các trường:

| Trường | Công dụng |
|---|---|
| `requestId` | Nối request gốc với các thao tác thuộc cùng công việc |
| `service` và `instance` | Xác định nơi phát log |
| `operation` | Phân biệt kiểm tồn kho, thanh toán, vận chuyển |
| `attempt` | Phân biệt lần gọi đầu và lần retry |
| `traceId`/`spanId` | Nối quan hệ cha–con bằng distributed tracing |
| `eventId`/`businessId` | Phân biệt thông điệp hoặc thao tác nghiệp vụ có thể được xử lý lại |

Request ID **không tự cung cấp thứ tự nhân quả**: một câu lệnh log tới collector trước có thể là một span bắt đầu sau do network delay, buffering hoặc clock skew.

### 10.2. Request mới, retry và redirect

- Browser gửi hai HTTP requests khác nhau tới cùng URL → edge thường sinh **hai request IDs khác nhau**.
- Proxy thử lại cùng inbound request trên backend A rồi B → các lần upstream attempt thường mang **cùng edge request ID**; log cần thêm `upstream_addr`/attempt.
- Ứng dụng retry một HTTP call nội bộ → có thể giữ ID gốc để liên kết và ghi `attempt=2` cho lần gọi thứ hai.
- Browser theo `302`/`307` và gửi request mới → thường có ID mới ở edge; muốn biết quan hệ qua redirect cần trace/business flow bổ sung.
- Request được đưa vào message queue → cần truyền metadata bằng envelope đã định, có giới hạn, không vô tình đưa credential hoặc raw HTTP headers vào message.

Không tạo correlation ID mới cho mỗi lần ghi log; nếu làm vậy, khái niệm “tương quan” mất tác dụng.

## 11. W3C Trace Context và OpenTelemetry

Khi hệ thống đã dùng distributed tracing, header `traceparent` chuẩn hóa cách liên kết các span qua HTTP. Dạng tổng quát của W3C Trace Context:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Cấu trúc gồm version, **trace ID 16 byte** (32 ký tự hex), **parent span ID 8 byte** (16 ký tự hex) và trace flags. Header `tracestate` có thể chứa thông tin tracing bổ sung theo quy tắc chuẩn. Hệ thống cũng có thể dùng W3C Baggage để truyền một số context đã được cho phép.

| Header/trường | Vai trò | Không nên dùng làm |
|---|---|---|
| `X-Request-ID` | Correlation ID cho request/log theo contract riêng | Session token hoặc bằng chứng auth |
| `traceparent` | Truyền trace/span context chuẩn giữa các service | Payload nghiệp vụ, credential |
| `tracestate` | Thông tin vendor-specific tracing theo chuẩn | Nơi chèn dữ liệu tùy ý không kiểm soát |
| `baggage` | Context key/value được phép qua các hop | Kênh truyền PII, token hoặc secret |
| `traceId` trong log | Tìm log liên quan cùng distributed trace | Bằng chứng rằng trace được thu thập đủ mọi span |

OpenTelemetry có thể tự tạo root/span context, propagate `traceparent` và enrich log với trace/span IDs tùy SDK/agent và logging integration. Không cần tự viết parser `traceparent` ở mỗi Servlet nếu hệ thống đã có instrumentation phù hợp.

### 11.1. Trust boundary cũng áp dụng cho tracing

HTTP client bên ngoài cũng có thể gửi `traceparent` hoặc `baggage`. Việc giữ remote parent, tạo root trace mới, sampling và chấp nhận baggage phải là **chính sách rõ ràng ở edge/tracer**. Đừng để một client ép hệ thống dùng trace ID tùy ý để gây nhiễu log, hoặc đưa các giá trị baggage không kiểm soát vào log/metric.

Để tương quan log, có thể lưu `requestId` riêng và dùng `traceId` khi tracing hoạt động; không cần biến mỗi ID thành một bản sao của header khác.

### 11.2. Sampling không có nghĩa mọi log đều biến mất

Distributed tracing có thể được **sample**, nên không phải request nào cũng có bộ span được lưu. Tuy nhiên, edge access log và application error log theo chính sách vẫn có thể ghi request ID. Khi điều tra sự cố không có trace, request ID giúp tìm log nếu dữ liệu chưa hết hạn lưu trữ.

Đừng kỳ vọng `traceId` có giá trị là chắc chắn có trace trong backend: có thể SDK chưa export, bị sampling, collector lỗi hoặc trace data đã hết retention.

## 12. Thiết kế cấu trúc log để tìm kiếm hiệu quả

Truyền được ID là bước đầu; còn phải đảm bảo **các log collector parse cùng một field**. Một record JSON minh họa:

~~~json
{
  "@timestamp": "2026-11-28T03:10:30.242Z",
  "service.name": "orders",
  "service.instance.id": "tomcat-a",
  "deployment.version": "build-2026-11-28-a",
  "environment": "production",
  "requestId": "6eae7e4bf8314cb7b87ba9dc96036f55",
  "method": "POST",
  "route": "/orders/checkout",
  "status": 500,
  "durationMs": 242,
  "level": "ERROR",
  "event": "checkout.failed",
  "message": "Database operation exceeded timeout"
}
~~~

Những nguyên tắc:

- Cùng tên field `requestId` hoặc mapping rõ ràng giữa `request_id`/`requestId`/`rid` ở từng nguồn.
- Gắn `service`, `instance`, `environment` và `deployment.version` để biết request đi qua phiên bản nào.
- Timestamp dùng chuẩn có timezone rõ, ưu tiên UTC cho search nhiều nơi; đồng bộ đồng hồ bằng cơ chế hệ thống đáng tin.
- Ghi elapsed duration riêng, không suy latency bằng cách trừ hai timestamp từ máy chưa đồng bộ.
- Structured logging tránh phải parse text tự do bằng regex phức tạp.
- Không biến request ID thành **metric label**: mỗi request một ID làm cardinality tăng không giới hạn.
- Cân nhắc sampling access log theo traffic, nhưng phải giữ error coverage phù hợp và ghi rõ giới hạn khi thiếu dữ liệu.
- Access logs có thể bị buffer/trễ mới chuyển tới collector; search theo ID cần tính đến ingestion delay.

### 12.1. Đừng ghép các dòng chỉ bằng thứ tự timestamp

Một request qua Nginx/Servlet/DB có thể tạo log với thứ tự nhìn thấy như sau:

~~~text
03:10:30.100Z app: checkout started
03:10:30.130Z app: inventory call started
03:10:30.180Z app: inventory call finished
03:10:30.242Z nginx: request finished, status=500
03:10:30.250Z collector: app logs arrive
03:10:30.300Z collector: nginx logs arrive
~~~

Thời điểm **ghi event** và thời điểm **được collector nhận** là hai thứ khác nhau. Cần search trong khoảng thời gian đủ rộng, ưu tiên event timestamp có timezone rõ và dùng request ID/tracing span để nối, không xem thứ tự ingestion là thứ tự xảy ra.

### 12.2. Lỗi cardinality và retention

Correlation ID thường rất đa dạng; nên lưu trong log/trace với chỉ mục và retention được kiểm soát theo chi phí/nhu cầu. Nếu gắn request ID vào Prometheus labels như `http_requests_total{request_id="..."}`, số time series có thể tăng theo từng request, gây tốn bộ nhớ và chi phí quan sát.

Dùng metric với labels có cardinality thấp như service, route template, status class và environment; dùng request ID trong log hoặc exemplars/traces khi pipeline hỗ trợ theo thiết kế. Với GDPR/quy định riêng tư, retention và quyền tra cứu log phải được xem xét vì request có thể liên kết gián tiếp tới người dùng.

## 13. Bảo mật và quyền riêng tư của correlation ID

### 13.1. Log injection và giả mạo nguồn

Đối thủ có thể gửi:

~~~http
X-Request-ID: fake
~~~

hoặc giá trị cực dài, chứa ký tự control/newline nếu edge không kiểm soát. Hậu quả có thể là log bị nhiễu, parser thất bại hoặc alert trùng định danh. Biện pháp:

1. Edge tạo ID mới cho Internet requests hoặc xác thực nguồn của ID upstream.
2. Filter kiểm tra **độ dài và tập ký tự** trước khi đưa vào MDC/header.
3. Collector dùng JSON escaping và giới hạn kích thước field.
4. Không dùng request ID để quyết định RBAC, tenant, quyền admin hoặc trạng thái thanh toán.
5. Không cho phép client xem toàn bộ log chỉ vì họ biết một ID.

### 13.2. Dữ liệu nhạy cảm và PII

Không dùng `JSESSIONID`, access token, Authorization header, email hoặc số điện thoại làm request ID. Không chứa thông tin người dùng trong ID nếu chỉ cần giá trị ngẫu nhiên. Bảo vệ các trường business ID có thể lộ danh tính bằng chính sách logging/retention thích hợp.

Nếu trả ID qua HTTP response, nó nên là giá trị opaque không cấp quyền truy cập. Một ID hỗ trợ không được trở thành token đoán được để xem lịch sử giao dịch của người khác.

### 13.3. Tác động của proxy không đáng tin

Nếu attacker có thể gọi Tomcat backend trực tiếp, cấu hình Filter đã kiểm tra định dạng **vẫn có thể nhận ID do attacker chọn**. Chặn backend bằng firewall, security group, network policy hoặc bind address phù hợp và chỉ cho phép proxy tin cậy. Nếu ứng dụng có đường vào nội bộ không qua proxy, cần phân loại rõ rồi sinh ID tại điểm vào khác thay vì mặc nhiên tin header.

### 13.4. Logging không thay thế tracing hay audit nghiệp vụ

Một correlation ID giúp điều tra request, nhưng không tự bảo đảm integrity của audit log, thứ tự nghiệp vụ hay chính sách non-repudiation. Với hành động quan trọng (thay quyền, xóa tài khoản, thanh toán), audit log cần đối tượng thực hiện, hành động, kết quả, thời điểm, dữ liệu tối thiểu và bảo vệ khỏi sửa đổi trái phép. Request ID chỉ là một trường **liên kết** bổ sung.

## 14. Thực hành kiểm chứng xuyên proxy → Tomcat → ứng dụng

Giả sử có môi trường staging được phép với URL `https://app.example.test/health/ready` và ứng dụng đã bật Filter. Các bước:

### 14.1. Kiểm tra response có request ID

~~~bash
curl -sS -D - -o /dev/null \
  https://app.example.test/health/ready \
  | grep -i '^X-Request-ID:'
~~~

Kỳ vọng nhận một giá trị không rỗng. Gọi lại endpoint hai lần và xác nhận ID khác nhau theo hợp đồng “mỗi external HTTP request một ID”. Nếu response thiếu header, xem cấu hình `add_header` và inheritance/location của proxy hoặc Filter; đừng mặc định Tomcat chưa chạy.

### 14.2. Kiểm tra edge ghi đè ID client tự khai

~~~bash
curl -sS -D - -o /dev/null \
  -H 'X-Request-ID: attacker-controlled-id-123' \
  https://app.example.test/health/ready \
  | grep -i '^X-Request-ID:'
~~~

Trong kiến trúc **Nginx public edge tạo ID mới** đã mô tả, header trả về phải khác chuỗi attacker gửi. Sau đó kiểm tra bằng log rằng Tomcat/app cũng ghi ID do Nginx tạo, không phải header giả. Không kết luận chỉ từ `200 OK` hay chỉ xem một dòng của proxy.

### 14.3. Tìm đúng request trong từng log

1. Ghi lại `X-Request-ID` từ response test và một khoảng thời gian nhỏ.
2. Tìm trong Nginx JSON log theo `requestId` và xác nhận `upstreamAddr`/`status`.
3. Tìm trong Tomcat access log bằng `rid=...`, kiểm tra method/path/status/duration.
4. Tìm trong application log, xác nhận các event nghiệp vụ chứa cùng ID.
5. Nếu ứng dụng gọi service khác, tìm tiếp theo request ID và trace ID, đối chiếu service/attempt.
6. Kiểm tra build ID/backend; lỗi trên một node có thể do cấu hình hoặc WAR khác revision.

Một chuỗi ví dụ:

~~~text
Nginx:  requestId=R2 status=500 upstreamAddr=10.0.0.21:8080
Tomcat: rid=R2 method=POST uri=/orders/checkout status=500
App:    requestId=R2 event=checkout.started
App:    requestId=R2 event=inventory.failed
~~~

Đây là cách xác nhận **correlation xuyên tầng**, không chỉ xác nhận header có tồn tại.

### 14.4. Kiểm tra lỗi không đi tới Servlet

Cần thử an toàn trong staging:

- URL không tồn tại để xác nhận Tomcat hoặc proxy trả `404` vẫn có ID.
- Một endpoint bị chặn authorization để kiểm tra `401`/`403` và coverage của Filter/AccessLogValve.
- Backend tạm tách khỏi pool để kiểm tra proxy `502` có ID dù app không ghi log.
- Một request dẫn tới exception được kiểm soát để kiểm tra application error log chứa ID và error response không lộ stack trace.
- Một endpoint Servlet async để xác minh MDC trong callback khi được truyền rõ ràng.
- Truy cập qua nhiều backend để chắc mỗi node ghi cùng field và collector thu đủ log.

Không tạo lỗi có tác dụng phụ trên database production chỉ để thử logging. Dùng fault-injection được phê duyệt và endpoint test an toàn.

### 14.5. Test request song song

Gửi nhiều request cùng lúc, mỗi request nhận một ID, rồi kiểm tra không có **MDC leak** giữa các worker. Sau khi request hoàn tất, một request mới không được thừa hưởng ID của request trước. Với Java Executor/async, kiểm tra cả callback sau khi thread được tái sử dụng.

Nếu có retry proxy, một ID có thể xuất hiện ở nhiều backend access logs **cho cùng inbound request**; đó không nhất thiết là duplicate log bug. Xem thêm upstream attempt, backend và timestamp để hiểu đúng.

## 15. Những sai lầm phổ biến

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra/khắc phục |
|---|---|---|
| Proxy có request ID nhưng Tomcat log thiếu | Nginx chưa `proxy_set_header` hoặc AccessLogValve pattern sai | Kiểm tra header ở upstream, `%{X-Request-ID}i` và log scope |
| Tomcat có ID nhưng app log thiếu | Filter không chạy, MDC chưa được thêm vào logger pattern | Kiểm tra Filter mapping/order và Logback/SLF4J integration |
| Một app log có ID của request trước | Quên dọn MDC khi thread được tái sử dụng | Dùng `try/finally`/`MDC.putCloseable`; kiểm tra async propagation |
| Cùng một request có hai ID không liên quan | Proxy hoặc framework sinh ID lại | Quy định owner của ID; chỉ sinh lại ở trust boundary phù hợp |
| Người dùng gửi ID giả và log chấp nhận nguyên dạng | Edge giữ header do client gửi | Sinh ID mới ở public ingress, khóa backend |
| Client nhận hai `X-Request-ID` response headers | Proxy và app đều thêm header | Quy định một response owner; hide header upstream nếu edge trả |
| Có proxy `502` nhưng không có app log | Lỗi xảy ra trước Tomcat/Servlet | Dựa vào ingress ID và upstream error log |
| Một ID xuất hiện trên hai backend | Proxy retry/failover cùng một inbound request | Xem `upstream_addr`, attempt, idempotency và trace |
| Access log sai IP client | Proxy TCP peer chưa được xử lý theo trust chain | Kiểm tra RemoteIpValve, peer allowlist, AccessLogValve request attributes |
| Trace ID có nhưng không tìm được spans | Sampling, exporter/collector lỗi hoặc hết retention | Kiểm tra OpenTelemetry pipeline và policy sampling |
| Log search không ghép được dù header đúng | Field names khác nhau, parser/escaping hoặc thời gian lệch | Chuẩn hóa mapping, timezone, kiểm tra ingestion delay |
| ID có trong đồng bộ nhưng thiếu trong callback | MDC không tự truyền qua thread | Capture ID và reattach trong async executor/callback |
| Lỗi login trước Servlet Filter không có app ID | Authenticator xử lý trước Filter | Duy trì correlation tại edge và container access log |
| Dashboard metrics tăng cardinality bất thường | Đặt request ID làm label | Bỏ high-cardinality label, tra cứu ID qua logs/traces |

## 16. Quan sát incident thực tế: checkout lỗi ngẫu nhiên

Giả sử người dùng báo checkout lỗi lúc 10:10, giao diện hiển thị:

~~~text
Không thể hoàn tất giao dịch.
Mã hỗ trợ: 6eae7e4bf8314cb7b87ba9dc96036f55
~~~

Người trực vận hành thực hiện:

1. Tìm request ID trong proxy log. Xác định request tới `tomcat-b`, status `500`, thời gian upstream 2,4 giây.
2. Tìm cùng ID trong Tomcat AccessLogValve, xác nhận method/path và request thực sự vào Context `/orders`.
3. Tìm application log cùng ID, thấy `checkout.started` rồi `inventory.timeout`.
4. Tìm downstream inventory trace/log; thấy một retry tới backend khác với cùng request ID nhưng span/attempt riêng.
5. Kiểm tra DB/network/latency theo khoảng thời gian và version deployment của các node.
6. Xác định root cause phù hợp dữ liệu, ví dụ pool acquisition timeout hoặc API inventory chậm. **Correlation ID chỉ giúp tìm bằng chứng; nó không tự kết luận nguyên nhân.**
7. Khi sửa, phát hành canary và kiểm tra lại luồng log/trace cùng với business metrics, không chỉ thấy request trả `200`.

Sơ đồ chẩn đoán:

~~~mermaid
flowchart TD
    U[Người dùng cung cấp request ID] --> E{Tìm được ở edge log?}
    E -->|Không| A[Kiểm tra thời gian, endpoint, retention, ID nguồn]
    E -->|Có| P{Có upstream Tomcat?}
    P -->|Không| X[Điều tra DNS/TLS/proxy/LB/502]
    P -->|Có| T{Tomcat access log cùng ID?}
    T -->|Không| N[Kiểm tra request forwarding và log scope]
    T -->|Có| L{Application log cùng ID?}
    L -->|Không| F[Filter mapping, auth, MDC, early failure]
    L -->|Có| D[Truy downstream trace, DB, retries và lỗi nghiệp vụ]
    D --> R[Root cause + mitigation + verify]
~~~

Ở đây, quy trình đi từ **đầu vào công khai** sang **container** rồi **business service**, tránh tìm lỗi SQL chỉ dựa trên một timestamp và hostname không chắc chắn.

## 17. Khi nào nên dùng một request ID và khi nào cần tracing đầy đủ?

| Kiến trúc | Khuyến nghị tối thiểu | Khi cần nâng cấp |
|---|---|---|
| Một Tomcat sau Nginx | `X-Request-ID` thống nhất + AccessLogValve + MDC | Khi async fan-out hoặc latency khó phân tích |
| Nhiều Tomcat instances sau LB | Cùng ID từ edge, backend/version trong log | Khi proxy retries, failover và session routing phức tạp |
| Ứng dụng gọi nhiều service HTTP | Propagate request ID đến trusted downstream | Thêm W3C traceparent, span hierarchy và instrumentation |
| Async worker/message queue | Correlation context trong message envelope có kiểm soát | Span links, message IDs, idempotency, context propagation |
| WebSocket/SSE | Handshake request ID + connection/message IDs | Trace per message/operation và đo message latency |
| Incident có dữ liệu nhạy cảm | Opaque ID + log access RBAC/retention | Audit bảo vệ tính toàn vẹn, privacy review |

Không nhất thiết triển khai một nền tảng tracing lớn mới có thể giải quyết bài toán ba tầng proxy–Tomcat–application. Nhưng cũng không nên cố dùng một correlation ID làm công cụ thay thế span relationship, latency breakdown hoặc transaction audit cho hệ thống phân tán phức tạp.

## 18. Checklist production

### A. Tạo và truyền ID

- [ ] Đã xác định **một tầng đáng tin** tạo correlation ID cho inbound Internet requests.
- [ ] Public edge ghi đè hoặc xác thực ID từ client; backend chỉ nhận request từ proxy được phép.
- [ ] ID đủ khó trùng, giới hạn độ dài, tập ký tự và không chứa thông tin nhạy cảm.
- [ ] Header name và contract `X-Request-ID` được thống nhất giữa edge, proxy nội bộ và Tomcat.
- [ ] Nhiều proxy/retry vẫn giữ được ID gốc hoặc ghi quan hệ parent ID được kiểm soát.
- [ ] Response trả một ID hợp lệ ở những trường hợp muốn hỗ trợ người dùng tra cứu; không có duplicate headers.

### B. Logging ở proxy, Tomcat và ứng dụng

- [ ] Nginx/HAProxy ghi request ID cùng upstream node, status và latency cần thiết.
- [ ] Tomcat AccessLogValve ghi `%{X-Request-ID}i` và đủ method/path/status/duration.
- [ ] Servlet Filter đặt request attribute/MDC; app logger pattern/structured logging thực sự in field.
- [ ] Container JULI, access log và app log được phân biệt; không giả định chung một MDC.
- [ ] Log parser/collector chuẩn hóa `requestId` trên từng nguồn và có thời gian/instance/version.
- [ ] Không log raw cookie, token, password, request body nhạy cảm hoặc query string không cần thiết.

### C. Concurrency và kết nối dài

- [ ] MDC được dọn sau request và mỗi callback; không có ID rò giữa các thread được tái sử dụng.
- [ ] Async dispatch/executor có context propagation rõ ràng; không dựa vào ThreadLocal tự chuyển.
- [ ] WebSocket/SSE/long polling có connection/message IDs theo yêu cầu, không dùng handshake ID cho mọi thao tác.
- [ ] Downstream HTTP/messaging nhận context theo trust policy; retry/attempt/span được phân biệt.

### D. An toàn và khả năng chẩn đoán

- [ ] Không dùng request ID làm session credential, quyền truy cập log hay business authorization.
- [ ] Đã kiểm tra các case `404`, `401/403`, `500`, `502` và xử lý lỗi trước Filter.
- [ ] Đã thử client giả mạo header, nhiều request song song, nhiều backend và deploy version khác nhau.
- [ ] Đã kiểm tra ID tìm được xuyên edge → Tomcat → app → downstream bằng incident drill.
- [ ] Metric không dùng request ID làm label cardinality cao; retention/PII/RBAC phù hợp.
- [ ] Khi trace bị sampling hoặc collector gián đoạn, quy trình vẫn biết cách tìm log tối thiểu.

## Kết luận

Mã tương quan request chỉ phát huy tác dụng khi **mọi tầng cùng hiểu một hợp đồng**: edge đáng tin sinh hoặc chuẩn hóa ID, reverse proxy chuyển tiếp, Tomcat AccessLogValve ghi vào HTTP access log, Servlet Filter đưa vào MDC và ứng dụng tiếp tục truyền đến những service thuộc phạm vi được phép. Cần đặc biệt kiểm soát giả mạo `X-Request-ID`, cleanup ThreadLocal khi xử lý đồng thời/async, phân biệt request ID với session ID và W3C trace/span IDs, cũng như giữ cấu trúc log nhất quán để tìm kiếm.

Trong production, hãy xác minh bằng một request thật rằng **proxy log, Tomcat log và application log chứa cùng ID**, kể cả khi gặp lỗi hoặc proxy retry. Request ID không thay thế tracing, metric, audit và kiểm tra quyền truy cập, nhưng là nền tảng đơn giản và hiệu quả để đi từ một mã lỗi người dùng cung cấp đến những bằng chứng kỹ thuật đúng request trong Apache Tomcat.

