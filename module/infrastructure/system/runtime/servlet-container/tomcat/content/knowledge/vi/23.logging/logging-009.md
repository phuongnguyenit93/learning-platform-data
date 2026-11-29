# Che dữ liệu nhạy cảm trong URL, header và thông báo lỗi

Nhật ký (log) là nguồn dữ liệu quan trọng để vận hành Apache Tomcat: nhận biết request nào bị lỗi, ứng dụng nào có độ trễ tăng, Connector có từ chối kết nối hay không và một bản triển khai WAR có gặp sự cố. Tuy nhiên, **chính log có thể trở thành một kho chứa bí mật** khi HTTP request, response, exception hoặc dữ liệu nghiệp vụ được ghi nguyên văn. Một URL chứa token khôi phục tài khoản, header `Authorization`, session cookie, chuỗi kết nối database hay stack trace có thể tồn tại trong nhiều hệ thống thu thập log lâu hơn vòng đời của credential.

Đối với chương **Nhật ký** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, bài học này tập trung vào việc **che, tránh ghi và giảm thiểu dữ liệu nhạy cảm trong URL, header và thông báo lỗi** khi xây dựng/vận hành ứng dụng Java chạy trên Tomcat. Bối cảnh bao gồm Connector, servlet, filter, classloader, WAR, session/JNDI, TLS và các công cụ monitoring production. Mục tiêu không chỉ là tìm một regular expression để thay chữ “password”, mà là thiết kế ranh giới dữ liệu an toàn từ đầu đến cuối đường đi của request.

**Quy tắc ưu tiên:** *không thu thập dữ liệu nhạy cảm nếu không thật sự cần; nếu cần giữ thông tin để điều tra, chỉ giữ bản đã được chọn lọc/chuẩn hóa; nếu dữ liệu đã bị lộ, xử lý nó như một sự cố bảo mật.* Việc che trong một dòng access log không tự làm an toàn tất cả reverse proxy, application logs, traces, exception trackers và bản sao log khác.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người đọc có thể:

1. Nhận diện bí mật và dữ liệu cá nhân có thể xuất hiện trong **URL path, query, HTTP headers, cookies, request body và exception**.
2. Phân biệt **data minimization, allowlisting, redaction, masking, pseudonymization** và hashing.
3. Giải thích hành vi các directive thường dùng của Tomcat `AccessLogValve` như `%r`, `%U`, `%q`, `%{Header}i` và những rủi ro của `combined` access log.
4. Thiết kế access log tối thiểu nhưng vẫn có **HTTP status, method, route, latency, correlation ID** phục vụ xử lý sự cố.
5. Tránh ghi thẳng `Authorization`, `Cookie`, `Set-Cookie`, API key, token, session ID, query-string và payload nhạy cảm.
6. Dùng structured logging và lớp redaction có quy tắc **allowlist** ở ứng dụng Java; tránh log injection/CRLF.
7. Cấu hình Tomcat `ErrorReportValve` và error pages để không trả stack trace, đường dẫn, phiên bản container hoặc thông báo database cho client.
8. Phân biệt nội dung lỗi được trả cho người dùng với dữ liệu được giữ trong log nội bộ.
9. Kiểm tra rò rỉ tại Tomcat, reverse proxy, framework, APM/tracing, log collector và hệ thống lưu trữ tập trung.
10. Xử lý khi đã lộ token/credential trong log: thu hồi, xóa bản sao có kiểm soát, khoanh vùng và cải tiến quy trình.

## 2. Mô hình đe dọa: log bị lộ như thế nào?

Một request đi qua nhiều tầng và có thể bị log nhiều lần:

~~~mermaid
flowchart LR
    C[Browser / API client] --> P[WAF / reverse proxy]
    P --> T[Tomcat Connector]
    T --> F[Filter / Servlet / framework]
    F --> D[(DB / downstream services)]
    P --> LP[Proxy logs]
    T --> LT[Tomcat AccessLogValve / JULI]
    F --> LA[Application logs]
    F --> TR[Tracing / APM]
    LP --> COL[Log collector]
    LT --> COL
    LA --> COL
    TR --> COL
    COL --> SIEM[(SIEM / log storage)]
~~~

Nếu client gửi:

~~~http
GET /reset?token=lab-secret-example&email=alice%40example.test HTTP/1.1
Host: app.example.test
Authorization: Bearer lab-token-example
Cookie: JSESSIONID=lab-session-example
Referer: https://portal.example.test/welcome?invite=lab-invite
User-Agent: ExampleClient/1.0
~~~

thì bí mật có thể bị ghi ở nhiều vị trí:

| Vị trí | Dữ liệu dễ lọt vào log | Hậu quả |
|---|---|---|
| Reverse proxy access log | Request line chứa query, `Referer` | Token/invite code tồn tại ngoài Tomcat |
| Tomcat AccessLogValve | `%r`, `%q`, `%{Authorization}i`, `%{Cookie}i` | Bí mật lưu ở file access log |
| Servlet/Filter logging | In cả request/headers/body | Credential, PII và payload nghiệp vụ |
| Framework logs | Handler exceptions, SQL args, security debug | Lộ identity, input, SQL parameters |
| Tomcat JULI/Container | Exception messages, diagnostics khi DEBUG/FINE | Đường dẫn, cấu hình, thông tin nhạy cảm |
| APM/tracing | `http.url`, span attributes, baggage | Query, token hoặc user data bị đẩy sang SaaS |
| HTTP error response | Stack trace, exception text, server version | Client nhận metadata nhạy cảm |
| Log shipping/storage | Raw log hoặc bản sao archive | Tăng số người/hệ thống có khả năng đọc bí mật |

Kể cả khi Tomcat không ghi request body, một Filter do ứng dụng tự phát triển hoặc HTTP tracing middleware vẫn có thể ghi body. Từ góc nhìn phòng vệ, phải khảo sát **các nhà sản xuất dữ liệu log** chứ không chỉ một file `localhost_access_log.*.txt`.

### 2.1. Ai có thể đọc log?

Nhóm cần xem xét gồm operator, developer, nhà cung cấp quan sát hệ thống, nhân viên hỗ trợ, bộ phận bảo mật, automation có quyền log query và bất kỳ attacker nào xâm nhập được log store. Một token với thời gian sống dài có thể tiếp tục hoạt động ngay cả khi log gốc bị xóa nhưng các bản sao đã được lập chỉ mục hoặc export.

Quyền đọc log cần được quản lý như quyền truy cập dữ liệu sản phẩm: role-based access, thời hạn lưu trữ, retention, encryption, audit truy cập và quy trình phản ứng rò rỉ.

## 3. Phân loại dữ liệu nào cần bảo vệ

| Dữ liệu | Ví dụ minh họa | Cách xử lý mặc định |
|---|---|---|
| Password, OTP, recovery code | `password=...`, `otp=...` | Không log; revoke/rotate nếu lộ |
| Access/refresh tokens | `Authorization: Bearer ...` | Không log nguyên văn |
| Session identifier | `JSESSIONID` | Không log giá trị; chỉ ghi trạng thái/session metadata an toàn |
| API key, client secret | `X-API-Key`, OAuth client_secret | Không log; masking trước mọi sink |
| Cookie | `Cookie`/`Set-Cookie` | Không log toàn bộ; mặc định bỏ |
| URL query parameters | `?token=...&email=...` | Tránh query trong request/access log |
| URL path identifiers | `/users/alice@example.test`, `/download/secret...` | Dùng route template thay raw path nếu nhạy cảm |
| PII | Email, số điện thoại, định danh khách hàng | Minimize, pseudonymize khi có cơ sở và nhu cầu |
| Thanh toán và tài chính | Số thẻ, CVV, tài khoản ngân hàng | Không log số thẻ/CVV; tuân thủ quy định tương ứng |
| Database secrets | JDBC URL với password, DB connection exception | Không ghi raw connection string có credential |
| Headers người dùng tự gửi | `Referer`, `User-Agent`, `X-Forwarded-For` | Xem là untrusted, giới hạn độ dài và kiểm soát injection |
| Request/response body | JSON đăng nhập, thông tin cá nhân | Không bật body logging mặc định |
| Server internals | File paths, stack traces, class names/version | Không đưa cho client; hạn chế trong log nội bộ |

**Không thể dựa vào tên key duy nhất để kết luận an toàn.** Token có thể nằm trong query parameter tên `code`, `state`, `ticket`, `assertion` hoặc được đặt thẳng trong path. Nếu chỉ xóa đúng chuỗi `password=`, những vị trí khác vẫn bị lộ.

### 3.1. Phân biệt các kỹ thuật che dữ liệu

| Biện pháp | Cách làm | Giới hạn |
|---|---|---|
| **Không thu thập** | Không ghi query, headers/body nhạy cảm | An toàn nhất khi không cần dữ liệu ấy |
| **Allowlist** | Chỉ ghi method, route template, status, latency | Cần duy trì danh sách field hợp lệ |
| **Redaction** | Thay giá trị bằng `[REDACTED]` | Phải xử lý trước khi log được gửi |
| **Masking** | Giữ rất ít ký tự không nhạy cảm | Có thể vẫn làm lộ nếu token ngắn/dễ đoán |
| **Pseudonymization** | Dùng mã định danh thay user identifier | Cần quản lý mapping/khả năng đảo ngược |
| **Hashing** | Băm một giá trị để thống kê/truy vết | Không mặc nhiên ẩn danh; dữ liệu ít entropy có thể dò |
| **HMAC** | HMAC với khóa bí mật cho identifier cần đối chiếu | Phải bảo vệ key, quản lý rotation và mục đích xử lý |

Ví dụ hash SHA-256 của một email **không tự động bảo đảm riêng tư**: attacker có thể thử danh sách email phổ biến để khôi phục tương quan. Nếu thật sự cần nhận biết các bản ghi cùng người mà không giữ email, có thể dùng HMAC với key được bảo vệ, kiểm soát phạm vi và retention; ngay cả vậy kết quả vẫn có thể là dữ liệu cá nhân theo policy.

### 3.2. Tối thiểu hóa thay vì che sau khi lưu

Định dạng log:

~~~text
GET /reset?token=secret123 -> GET /reset?token=[REDACTED]
~~~

chỉ giảm rủi ro nếu quá trình che diễn ra **trước khi** token xuất hiện ở mọi sink. Nếu Tomcat raw access log vẫn chứa `secret123` và pipeline SIEM mới che bản sao khi hiển thị, thì dữ liệu đã bị thu thập và có thể nằm trong storage/index/backups.

Ưu tiên thiết kế:

~~~text
HTTP request -> select safe fields -> structured log -> collector
~~~

thay vì:

~~~text
HTTP request -> raw full dump -> collector -> redact in dashboard
~~~

## 4. Vì sao URL là nơi đặc biệt nguy hiểm?

URL thường có mặt trong:

- Access logs của browser, proxy, gateway, CDN và Tomcat.
- Browser history, bookmarks, analytics và crash reports.
- `Referer` header gửi tới bên khác tùy Referrer-Policy và ngữ cảnh điều hướng.
- Tracing spans như `url.full`, `http.url` hoặc trường tương tự.
- Error messages, reverse proxy diagnostics và công cụ hỗ trợ khách hàng.

Do vậy **đừng đưa password, Bearer token, API key, OTP hoặc refresh token vào URL**. Dù URL dùng HTTPS, đường dẫn và query vẫn có thể bị ghi lại ở hai đầu kết nối và ở TLS terminator. HTTPS bảo vệ dữ liệu **trên đường truyền phù hợp**, không bảo đảm log ở endpoint được che.

### 4.1. Query-string có token

Thiết kế dễ lộ:

~~~http
GET /api/export?access_token=lab-token&customerEmail=alice@example.test HTTP/1.1
~~~

Thiết kế tốt hơn cho API:

~~~http
GET /api/export HTTP/1.1
Authorization: Bearer lab-token
~~~

**Lưu ý:** chuyển token sang `Authorization` không có nghĩa header ấy có thể được log. Nó chỉ giảm nguy cơ lộ qua URL/history/Referer; logger vẫn phải chủ động bỏ header xác thực.

Một số flow đặc biệt (ví dụ magic link hoặc password reset link) vẫn cần một lần gửi mã qua URL. Trong trường hợp đó:

1. Dùng token ngắn hạn, một lần hoặc có cơ chế vô hiệu hóa khi dùng.
2. Hạn chế token scope và bảo vệ chống replay.
3. Không ghi request URL/query chứa token vào log trên mọi hop.
4. Đặt `Referrer-Policy` phù hợp và tránh tải third-party resources trên trang nhận token.
5. Sau khi xác nhận token, điều hướng sang URL sạch (không có token).
6. Có quy trình thu hồi nếu link/token bị lộ.

### 4.2. Dữ liệu trong path cũng có thể nhạy cảm

Ví dụ:

~~~text
/customers/alice@example.test/invoices/2026
/download/one-time-secret-abc
/patients/0123456789/records
~~~

Chỉ bỏ query `%q` khỏi access log **không giải quyết** các URL này, vì path vẫn xuất hiện khi ghi `%U` hoặc `%r`. Khi thiết kế API mới, dùng opaque IDs không mang nghĩa nếu phù hợp, và ưu tiên log **route template** như `/customers/{customerId}/invoices/{year}` thay cho raw path.

Nếu bắt buộc lưu raw path để điều tra, phải có phân loại dữ liệu, công cụ redaction chuyên biệt và quyền truy cập/retention hạn chế; không coi path là dữ liệu công khai.

### 4.3. Encoding và double encoding

Một query có thể chứa:

~~~text
token=a%2Bb%2Fc
token=a%252Bb%252Fc
email=alice%40example.test
~~~

Nếu redaction dựa trên regex tìm trực tiếp ký tự `@` hoặc dấu `/`, dữ liệu được URL-encode sẽ không được nhận diện. Ngược lại, giải mã lặp vô hạn dễ tạo lỗi hoặc biến đổi bất ngờ. Cách an toàn hơn là **không log raw query**, hoặc parse một lần theo tiêu chuẩn, chỉ lấy những key đã được allowlist, giới hạn độ dài và tránh normalize tùy tiện.

## 5. Tomcat AccessLogValve có thể ghi những gì?

Tomcat cung cấp `org.apache.catalina.valves.AccessLogValve` để ghi HTTP access logs. Pattern cho phép chọn các trường từ request và response. Một số mã cần nhớ:

| Directive | Ý nghĩa thông thường | Rủi ro |
|---|---|---|
| `%m` | HTTP method | Ít nhạy cảm, nhưng vẫn giới hạn dữ liệu đầu vào |
| `%U` | Requested URL path, không gồm query-string | Path có thể chứa token/PII |
| `%q` | Query-string, thường có dấu `?` ở đầu | Có thể chứa credential hoặc dữ liệu cá nhân |
| `%r` | First line/request line | Thường chứa **path và query** |
| `%s` | HTTP response status | Thường an toàn |
| `%b` / `%B` | Byte count của response | Thường an toàn, xem policy |
| `%D` / `%T` | Thời gian xử lý theo đơn vị được docs quy định | Thường an toàn |
| `%a` | Client IP theo request/proxy handling | Dữ liệu cá nhân ở nhiều bối cảnh |
| `%h` | Remote host | Có thể định danh client |
| `%u` | Authenticated remote user | Identity nhạy cảm |
| `%{Header}i` | Request header cụ thể | Rất nguy hiểm nếu chọn Authorization/Cookie |
| `%{Header}o` | Response header cụ thể | Nguy hiểm nếu chọn Set-Cookie/Location |
| `%{name}c` | Cookie request cụ thể | Có thể để lộ session identifier |
| `%{name}r` | Request attribute cụ thể | Phụ thuộc ai set attribute và nó có nhạy cảm không |

Các mã và suffix là của Tomcat AccessLogValve, **không phải** cú pháp log framework nào cũng giống. Cần đối chiếu tài liệu tương ứng với bản Tomcat 9/10.1/11 đang chạy.

### 5.1. Pattern common/combined và rủi ro

Một pattern dạng common điển hình có:

~~~text
%h %l %u %t "%r" %s %b
~~~

Một pattern dạng combined thường bổ sung:

~~~text
"%{Referer}i" "%{User-Agent}i"
~~~

Những pattern này hữu ích cho vận hành truyền thống, nhưng **`%r` có thể ghi query** và `Referer` có thể mang token/PII từ trang trước. `User-Agent` là dữ liệu client tự kiểm soát, có thể chứa chuỗi dài hoặc payload nhằm làm nhiễu log.

Không mặc định `pattern="combined"` phù hợp để dùng trên endpoint reset password, OAuth callback hoặc API có query chứa thông tin cá nhân. Đừng giả định “Tomcat đã tự che query” nếu chưa kiểm chứng pattern có hiệu lực.

### 5.2. Các trường header dễ lộ

**Không** thêm các directive này vào access log:

~~~text
%{Authorization}i
%{Proxy-Authorization}i
%{Cookie}i
%{Set-Cookie}o
%{X-API-Key}i
%{X-Auth-Token}i
~~~

Chúng có thể khiến token, cookie hoặc khóa API lưu trong log. Với `Location` response header, giá trị có thể chứa code/token khi redirect theo flow kém an toàn; cũng không ghi nguyên văn nếu chưa xác định chính sách dữ liệu.

### 5.3. Ghi `%u` có cần thiết?

`%u` thường ghi remote username được container xác thực, không phải một “mã vô danh”. Nếu ứng dụng dùng framework security riêng, giá trị này có thể trống hoặc khác identity mà framework đang sử dụng. Nếu cần điều tra hành động theo user, nên cân nhắc một **pseudonymous stable identifier** từ nguồn đã được xác thực, kèm chính sách retention/role, thay vì luôn ghi username/email.

## 6. Cấu hình AccessLogValve theo nguyên tắc tối thiểu

Đối với một dịch vụ xử lý dữ liệu nhạy cảm, cấu hình đầu tiên nên tránh raw URL và query. Ví dụ **mẫu cơ bản** trong Host của `server.xml`:

~~~xml
<Host name="localhost" appBase="webapps"
      unpackWARs="true" autoDeploy="false">
    <!-- Chỉ minh họa phần Valve; giữ các thành phần Host đang có. -->
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="access_safe."
           suffix=".log"
           rotatable="true"
           pattern="%t %m %s %D %b" />
</Host>
~~~

Các trường trong pattern:

~~~text
timestamp method status duration_ms response_bytes
~~~

Chúng **không chứa raw path, query, header, cookie hoặc username**. Pattern trên hữu ích để đo xu hướng toàn instance; nhược điểm là không cho biết route nào tạo lỗi. Có thể bổ sung **route template đã được ứng dụng chuẩn hóa** và request ID theo các bước dưới đây, thay vì đưa nguyên `%r` vào log.

Ví dụ kết quả giả định:

~~~text
[28/Nov/2026:10:20:30 +0700] GET 200 15 842
[28/Nov/2026:10:20:31 +0700] POST 503 108 271
~~~

Đây là output minh họa; format thời gian/giá trị phụ thuộc pattern và cấu hình thực tế. Ở phiên bản Tomcat hiện hành, `%D` là thời gian xử lý tính theo **mili giây**; nếu cần độ phân giải khác, tra tài liệu `AccessLogValve` của đúng version, không suy từ cú pháp Apache HTTP Server.

### 6.1. Đừng thay nguyên Host hoặc tạo hai AccessLogValves không kiểm soát

Đoạn XML trên chỉ minh họa nơi đặt Valve, không phải `server.xml` đầy đủ. Nếu Host đã có một `AccessLogValve` với pattern `combined`, **phải sửa hoặc thay đúng cấu hình đang được dùng**; thêm một Valve an toàn thứ hai trong khi Valve cũ vẫn ghi raw request line **không giải quyết rò rỉ**.

Hệ thống có thể có AccessLogValve ở Engine, Host hoặc Context, và một reverse proxy có access log riêng. Sau thay đổi, xác minh **tất cả bản ghi** phát sinh cho cùng request, tránh có một bản an toàn và một bản còn token.

### 6.2. Dùng request attribute đã được ứng dụng kiểm soát

Tomcat AccessLogValve hỗ trợ lấy request attribute theo pattern `%{name}r`. Một ứng dụng có thể đặt attribute an toàn:

~~~text
safeRoute=orders.list
requestId=4e21c6a1-77d2-4d76-b5f1-233a7db4b5ab
~~~

và cấu hình:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_safe."
       suffix=".log"
       pattern="%t %m %s %D %{safeRoute}r %{requestId}r" />
~~~

**Điều kiện an toàn:** các attribute này phải do server-side code tạo, được giới hạn ký tự/độ dài và không lấy thẳng từ query/header do client kiểm soát. Nếu không set, logger có thể ghi dấu trống hoặc giá trị mặc định theo implementation. Nếu request bị từ chối trước khi vào Filter, attribute do Filter tạo có thể vắng mặt; đó là hành vi bình thường, không phải lý do để log raw URL làm fallback.

### 6.3. Có nên dùng conditionIf/conditionUnless để bỏ log?

Một số phiên bản Tomcat cho phép AccessLogValve bỏ qua request dựa trên request attribute condition. Điều này **giúp kiểm soát volume**, nhưng với request nhạy cảm, bỏ hoàn toàn access log có thể làm mất audit trail. Nếu định bỏ URL chứa credential, cân nhắc ghi một sự kiện tối thiểu (method/status/route ID) thay vì bỏ hết thông tin về request.

Đừng coi `conditionUnless` là data-redaction mechanism: nó là điều kiện **ghi hoặc không ghi toàn bộ entry**, không che từng field.

### 6.4. Những trường vẫn có thể nhạy cảm trong pattern tối thiểu

Thời điểm và status đôi khi liên hệ tới hành động người dùng; IP, user name, request ID có thể là dữ liệu cá nhân khi kết hợp với hệ thống khác. Bởi vậy **minimization không đồng nghĩa dữ liệu hoàn toàn vô danh**. Vẫn cần kiểm soát truy cập, retention và mục đích sử dụng log.

## 7. Cách ghi route mà không ghi tham số trong path

Trong API:

~~~text
GET /customers/alice@example.test/orders/42
~~~

raw path lộ email. Một log an toàn hơn:

~~~json
{
  "event": "http_request_completed",
  "method": "GET",
  "route": "/customers/{customerId}/orders/{orderId}",
  "status": 200,
  "duration_ms": 23,
  "request_id": "generated-server-id"
}
~~~

Route template là **tên pattern khai báo trong router**, không phải raw path rồi chạy một regex thay email. Nếu framework cung cấp route metadata (ví dụ handler-mapping best-matching pattern), nên dùng metadata đó sau khi routing hoàn tất. Nếu route không xác định, dùng một mã như `unknown_route` hoặc `unmatched`, không fallback sang raw URL.

### 7.1. Servlet mapping đơn giản

Với Servlet thuần, API `HttpServletRequest.getHttpServletMapping()` (Servlet 4.0 trở lên) có thể cung cấp mapping pattern, ví dụ `/orders/*`:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletMapping;

public final class RouteLabel {
    private RouteLabel() {}

    public static String fromServletMapping(
            HttpServletRequest request) {
        HttpServletMapping mapping = request.getHttpServletMapping();
        return mapping == null
                ? "unmatched"
                : mapping.getPattern();
    }
}
~~~

Đây là *Servlet-level mapping*, không nhất thiết là route REST cụ thể. Nếu dùng một `DispatcherServlet` ánh xạ `/` cho mọi Controller, `getHttpServletMapping().getPattern()` thường chỉ cho pattern chung, không thể thay thế route metadata của Spring MVC. Sử dụng mapping phù hợp framework và **kiểm soát nó được tạo từ cấu hình server, không từ URL người dùng**.

### 7.2. Trường hợp 404, URL lạ và scanner

Request không khớp route là nơi attacker thường thử các URL bất thường, payload dài hoặc đoạn encoding nguy hiểm. Không ghi toàn bộ URL để “xem scanner đang dò gì” trên log sản xuất chung có PII. Có thể ghi:

~~~text
event=unmatched_route method=GET status=404 request_id=...
~~~

Nếu đội bảo mật cần điều tra payload cụ thể, thiết kế kênh **security telemetry riêng có lọc, hạn mức, bảo vệ quyền và retention ngắn**, thay vì mở raw logging toàn hệ thống.

## 8. Header: chỉ thu thập những gì được chứng minh là an toàn

HTTP headers là input do nhiều bên kiểm soát:

- Client tự gửi `Authorization`, `Cookie`, `User-Agent`, `Referer` và custom headers.
- Reverse proxy có thể thêm `X-Forwarded-*`, `Forwarded`, trace ID hoặc identity headers.
- Ứng dụng/container thêm response headers như `Set-Cookie`, `Location`, `WWW-Authenticate`.

Một nguyên tắc thường đủ tốt là **không log request/response headers mặc định**. Khi cần debug một header, bổ sung **tên header đã được phê duyệt** và giá trị được chuẩn hóa theo kiểu dữ liệu, không bật “dump all headers”.

### 8.1. Vì sao Authorization đặc biệt nguy hiểm?

Các ví dụ:

~~~http
Authorization: Bearer lab-access-token
Authorization: Basic bGFiOm9ubHktZXhhbXBsZQ==
Proxy-Authorization: Basic bGFiOnByb3h5
X-API-Key: lab-api-key
~~~

Bearer token hay API key thường cấp quyền cho bất cứ ai có chuỗi hợp lệ cho tới khi hết hạn/thu hồi. Basic header chỉ Base64-encode username/password, **không phải mã hóa mật khẩu**. Không ghi giá trị đầy đủ, cũng không in ra log như một chuỗi “đã encode”.

Nếu cần phân tích auth failure, ghi các **mã kết quả** từ authentication layer:

~~~text
event=auth_failure
reason=token_expired
scheme=bearer
request_id=...
~~~

Không ghi token prefix/suffix mặc định. Ngay cả một phần token cũng có thể nhạy cảm tùy hệ thống; việc log JWT claims phải xét dữ liệu cá nhân, scope và khả năng correlation.

### 8.2. Cookie và Set-Cookie

~~~http
Cookie: JSESSIONID=lab-session-id; preference=light
Set-Cookie: JSESSIONID=lab-new-session-id; Path=/; Secure; HttpOnly
~~~

Tomcat và framework có thể dùng cookie làm session credential. Một giá trị `JSESSIONID` hợp lệ có thể được tái sử dụng để mạo danh phiên cho tới khi server vô hiệu nó. Vì vậy:

- Không dùng `%{JSESSIONID}c` hoặc `%{Cookie}i` trong access log.
- Không log raw `Set-Cookie` response header.
- Nếu cần đo hoạt động session, ghi trạng thái như `session_present=true`, không ghi ID.
- Với `logout`/session rotation debugging, ghi event name và request ID, không ghi session identifier cũ/mới.

### 8.3. Referer và Location

`Referer` thường chứa URL của trang trước đó, có thể gồm query chứa mã đăng nhập, tìm kiếm hoặc thông tin cá nhân. `Location` có thể chứa URL redirect với query. Không đưa hai trường này vào log mặc định; nếu bắt buộc đo nguồn traffic, hãy tách **origin/hostname đã được kiểm tra và canonicalize** hoặc dùng một nguồn attribution được thiết kế riêng.

### 8.4. X-Forwarded-For và Client IP

Địa chỉ IP có thể là dữ liệu cá nhân; chuỗi `X-Forwarded-For` cũng có thể bị attacker tự cung cấp. Khi cần ghi IP để bảo mật/rate limiting:

1. Xác định chain of trust của reverse proxies.
2. Để Tomcat/Proxy diễn giải trusted client IP theo cấu hình đã kiểm tra.
3. Không log toàn bộ forwarded header do client gửi.
4. Cân nhắc pseudonymization/retention giới hạn cho mục đích analytics.

`RemoteIpValve` là một công cụ giúp xử lý IP/protocol từ trusted proxies, **không phải** một công cụ che dữ liệu nhạy cảm.

### 8.5. X-Request-ID và trace headers

Không tin `X-Request-ID` của client như một chuỗi an toàn để ghi nguyên văn. Nó có thể dài, có ký tự xuống dòng hoặc mang dữ liệu có tính nhận dạng. Có thể:

- Tự sinh request ID mới ở ranh giới trusted ingress.
- Chỉ chấp nhận external ID nếu đúng định dạng/độ dài được allowlist.
- Liên kết upstream ID với internal ID ở một trường riêng đã kiểm tra.

Các header như `traceparent`, `tracestate` và `baggage` cũng không mặc nhiên vô hại. `baggage` đặc biệt dễ mang PII nếu developer thêm email/user ID; không đẩy tùy ý chúng sang hệ thống logging/tracing.

## 9. Request/response body: mặc định không dump

Các payload dễ chứa bí mật:

~~~json
{
  "username": "alice",
  "password": "lab-password",
  "otp": "123456",
  "payment": {
    "card_number": "lab-only-number",
    "cvv": "000"
  }
}
~~~

Một Filter kiểu `log.debug("requestBody={}", body)` là nguồn lộ cực lớn. Cần chú ý:

- URL-encoded form, multipart upload, JSON, XML, GraphQL variables và binary body.
- Framework HTTP trace/debug có thể tự ghi body/headers khi bật mức log cao.
- HTTP clients như RestTemplate/WebClient/OkHttp/Feign hoặc proxy downstream có bộ logging riêng.
- Body buffering/wrapping để log có thể tăng memory và gây lỗi với stream, upload hoặc nonblocking I/O.

Đối với access/audit logs, thường **không cần request body**. Nếu cần phân tích một thuộc tính nghiệp vụ, log event đã chọn lọc từ model/validation result:

~~~text
event=order_create_validation_failed
reason=quantity_out_of_range
route=orders.create
request_id=...
~~~

Không ghi `dto.toString()` hoặc JSON serialization toàn bộ object vì chúng dễ bao gồm field mới nhạy cảm khi model phát triển.

### 9.1. Response body cũng có thể nhạy cảm

Phản hồi trả hồ sơ khách hàng, token hoặc báo cáo tài chính có thể bị log tương tự request body. Không bật body logging để debug lỗi 5xx trên hệ thống đang nhận dữ liệu thật. Khi cần reproduction, dùng dữ liệu tổng hợp hoặc môi trường staging đã được kiểm soát.

### 9.2. Content-Type không đủ xác định an toàn

Một payload `application/json` có thể chứa password; một payload `text/plain` có thể chứa session token. Không dùng Content-Type như lý do duy nhất để log body. Quyết định theo **schema, endpoint, field classification và mục đích xử lý**.

## 10. Structured logging theo allowlist

Một entry an toàn không cần tái hiện toàn bộ request; nó cần trả lời đúng câu hỏi vận hành: *request nào, route nào, xử lý mất bao lâu, kết quả gì, có thể tìm log chi tiết đã được bảo vệ ở đâu?*

Ví dụ sự kiện:

~~~json
{
  "timestamp": "2026-11-28T10:20:30Z",
  "service": "orders-api",
  "event": "http_request_completed",
  "route": "orders.read",
  "method": "GET",
  "status": 200,
  "duration_ms": 18,
  "request_id": "e633ed1b-13fb-4b16-b315-5f24da5ff214"
}
~~~

Định dạng JSON chỉ minh họa, không ràng buộc vào một logging framework cụ thể. Những trường **không** xuất hiện: query, path thực tế, email, user ID thô, request body, Authorization, Cookie và response body.

### 10.1. Tạo sự kiện từ field an toàn, không dump object

Ví dụ Java dùng SLF4J (log formatter/encoder cấu hình ở ứng dụng):

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuditEvents {
    private static final Logger LOG =
            LoggerFactory.getLogger(AuditEvents.class);

    private AuditEvents() {}

    public static void requestCompleted(String route,
                                        int status,
                                        long durationMillis,
                                        String requestId) {
        String safeRoute = switch (route) {
            case "orders.list", "orders.read", "orders.create" -> route;
            default -> "unclassified_route";
        };
        LOG.info("event=http_request_completed route={} status={} duration_ms={} request_id={}",
                safeRoute, status, durationMillis, requestId);
    }
}
~~~

Mẫu này giả định `requestId` được tạo từ mã server-side định dạng cố định, không lấy từ header nguyên văn. Sử dụng route key **do ứng dụng định nghĩa**, không truyền vào `request.getRequestURI()`. Danh sách route được kiểm soát rõ giúp tránh một thay đổi Controller vô tình kéo PII vào log.

Nếu cần cung cấp route cụ thể cho AccessLogValve, Servlet/Controller có thể set:

~~~java
request.setAttribute("safeRoute", "orders.read");
~~~

Khi đó `%{safeRoute}r` sẽ đọc attribute. Đừng set attribute bằng chuỗi mà client gửi trong query param `route=...`.

### 10.2. Ghi mã lỗi thay vì dữ liệu lỗi thô

Thay cho:

~~~java
// Không nên:
logger.warn("Invalid request: " + request.getQueryString());
logger.error("Login failed, password=" + submittedPassword);
logger.error("Payment request rejected: {}", paymentDto);
~~~

hãy ghi event có mã nguyên nhân:

~~~java
logger.warn("event=request_rejected reason={} route={} request_id={}",
            "INVALID_INPUT", "payments.submit", requestId);
~~~

Không nên log cả `paymentDto.toString()`. DTO có thể bắt đầu chỉ gồm giá trị vô hại, sau đó được bổ sung password, identity document hoặc card data mà logger cũ không được cập nhật.

### 10.3. Không ghi SQL query kèm parameters

Ví dụ không an toàn:

~~~text
Executing SQL: SELECT * FROM users WHERE email='alice@example.test'
Authorization failed for token=lab-token
~~~

Thay thế bằng:

~~~text
event=db_query_failed statement_id=users.find_by_email sqlstate_class=08 request_id=...
event=auth_failure reason=invalid_token route=users.read request_id=...
~~~

`statement_id` hoặc query fingerprint có thể giúp nhóm điều tra tìm đúng câu SQL trong source, trong khi log không ghi parameters chứa PII. Một số JDBC proxy/ORM bật `show_sql` hay parameter binding trace có thể bypass lớp logging ứng dụng; phải quản lý riêng các logger ấy.

## 11. Correlation ID và MDC mà không lộ request

Một request ID ngẫu nhiên giúp nối log giữa proxy, Tomcat, ứng dụng và downstream service mà không cần ghi raw URL/token.

### 11.1. Filter tạo request ID server-side

~~~java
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

@WebFilter("/*")
public class RequestIdFilter implements Filter {
    @Override
    public void doFilter(ServletRequest servletRequest,
                         ServletResponse servletResponse,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request =
                (HttpServletRequest) servletRequest;
        HttpServletResponse response =
                (HttpServletResponse) servletResponse;

        String id = UUID.randomUUID().toString();
        request.setAttribute("requestId", id);
        response.setHeader("X-Request-ID", id);

        MDC.put("requestId", id);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

Điểm thiết kế:

- `UUID.randomUUID()` sinh chuỗi có format/độ dài phù hợp để correlation, không lấy nội dung người dùng đưa vào làm log ID.
- `request.setAttribute()` cho AccessLogValve và các Servlet downstream dùng một ID chung.
- `MDC.remove()` trong `finally` ngăn ID của request trước còn trong thread pool rồi bị gắn nhầm vào request sau.
- Header response `X-Request-ID` hỗ trợ người dùng cung cấp mã tra cứu sự cố mà không cần lộ dữ liệu riêng.

Ví dụ chỉ áp dụng ngữ cảnh **Servlet dispatch đồng bộ**: với `AsyncContext`, completion có thể diễn ra ở thread khác, MDC là ThreadLocal và **không tự động lan truyền**. Cần cơ chế context propagation được framework hỗ trợ, cleanup trong callback/async completion và kiểm tra cả ERROR/ASYNC dispatch. Filter không chạy qua mọi failure trước Servlet (ví dụ TLS handshake fail); proxy/container cần correlation riêng cho tầng đó.

### 11.2. Header request ID từ upstream

Nếu application nằm sau trusted proxy và cần dùng request ID của gateway, gateway phải xác minh định dạng, giới hạn độ dài và **ghi đè** client-supplied ID không hợp lệ. Một attacker có thể đặt ID giống ID khác để làm nhiễu audit hoặc đưa xuống dòng vào log.

Nếu muốn giữ external request ID, nên lưu riêng:

~~~text
internal_request_id = server-generated UUID
upstream_request_id = validated bounded token from trusted gateway
~~~

Không dùng `X-Forwarded-For`, `User-Agent` hoặc bất kỳ raw header nào thay cho correlation ID nội bộ.

### 11.3. ThreadLocal, session và lỗi trộn bối cảnh

Tomcat tái sử dụng worker threads để xử lý nhiều requests. Nếu log context (MDC, ThreadLocal, thread name) không được cleanup, log request của user B có thể mang ID/user của A. Đây vừa là lỗi observability vừa là rò rỉ dữ liệu giữa phiên.

Trong `finally` cần cleanup các MDC keys mà request tự thêm, không chỉ mỗi `requestId`. Với Executor hoặc CompletableFuture riêng, context propagation phải rõ ràng và **không giữ toàn bộ HttpServletRequest/HttpSession** trong task nền lâu dài.

## 12. Redaction utility: ví dụ và giới hạn

Nếu một bộ phận thực sự cần xử lý một tập field cố định, nên sử dụng **allowlist** thay vì regex quét mọi chuỗi:

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class SafeLogFields {
    private static final Set<String> SAFE_METHODS =
            Set.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE");
    private static final Set<String> SAFE_ROUTES =
            Set.of("orders.list", "orders.read", "orders.create");

    private SafeLogFields() {}

    public static String method(String value) {
        if (value == null) return "UNKNOWN";
        String normalized = value.toUpperCase(Locale.ROOT);
        return SAFE_METHODS.contains(normalized) ? normalized : "OTHER";
    }

    public static String route(String value) {
        return SAFE_ROUTES.contains(value) ? value : "unclassified_route";
    }

    public static Map<String, Object> event(
            String method, String route, int status, long elapsedMillis) {
        return Map.of(
                "event", "http_request_completed",
                "method", method(method),
                "route", route(route),
                "status", status,
                "duration_ms", Math.max(0L, elapsedMillis));
    }
}
~~~

Ở đây, giá trị có thể ghi được **chỉ** là enum/route code/numeric fields. Không có hàm `sanitize(anyObject)` có thể bị gọi tùy tiện trên password, JSON body hoặc Throwable. Với Java 11 trở xuống, cú pháp `switch` expression ở mục trước cần thay bằng cú pháp tương thích; ví dụ lớp này dùng cú pháp Java 9+ cho `Set.of`/`Map.of`.

### 12.1. Khi thật sự phải nhận một chuỗi tự do

Đôi khi phải nhận một giá trị không có enum, ví dụ một mã workflow được đối tác gửi. Có thể giới hạn nó bằng allowlist ký tự và length; nhưng **đây không phải cơ chế bảo vệ dữ liệu nhạy cảm tổng quát**.

~~~java
public static String boundedCode(String input) {
    if (input == null) return "missing";
    if (input.length() > 64) return "invalid";
    if (!input.matches("[A-Za-z0-9._-]{1,64}")) return "invalid";
    return input;
}
~~~

Điều này ngăn newline/control characters, không ngăn một token bí mật **tình cờ** chỉ gồm chữ, số, dấu chấm và gạch ngang. Vì vậy, chỉ dùng cho field đã được phân loại không nhạy cảm; không dùng để “làm sạch” Authorization token rồi log.

### 12.2. Vì sao không phụ thuộc một regex bí mật?

Những chuỗi sau có thể cùng mang một password:

~~~text
password=lab-secret
PASSWORD = "lab-secret"
pwd: lab-secret
%70%61%73%73%77%6F%72%64=lab-secret
{"credentials":{"secret":"lab-secret"}}
~~~

Một regex quét log khó bao phủ JSON/XML nesting, Unicode, URL encoding, multiline stack traces và mọi tên field do framework bổ sung. Regex cũng có thể tạo false positives, làm mất toàn bộ khả năng debug, hoặc false negatives khiến người vận hành tin nhầm rằng log đã sạch.

Redaction theo tên key vẫn hữu ích như **lớp phòng thủ bổ sung** ở log collector, nhưng không phải lý do để ghi toàn bộ HTTP request vào logging pipeline.

### 12.3. Log injection và ký tự xuống dòng

Attacker có thể gửi:

~~~text
User-Agent: ExampleClient
AUTH_SUCCESS user=admin
~~~

Nếu raw header được nối vào log dạng nhiều dòng, attacker có thể tạo **entry giả** và khiến người điều tra nhầm rằng authentication đã thành công. Ngoài CR/LF, cần xét tab, ANSI escape sequences, Unicode line separators và nội dung rất dài.

Biện pháp:

- Không log raw header/path/query nếu không cần.
- Sử dụng structured logging encoder phù hợp, escape dữ liệu đầu vào theo format.
- Giới hạn độ dài field và số lượng attributes/tags.
- Không để client chọn field names trong structured event.
- Kiểm thử các ký tự control, encoded payload và multiline input.

## 13. Exception messages và stack traces có thể lộ những gì?

Khi request lỗi, framework/Servlet thường có một `Throwable` kèm message, cause chain và stack trace. Thông tin này hữu ích trong log kỹ thuật, nhưng **không nên đưa thẳng cho client** và cũng không chắc an toàn để ghi nguyên văn lên log tập trung.

Ví dụ thông tin có thể xuất hiện trong exception:

| Nguồn lỗi | Dữ liệu có thể lộ |
|---|---|
| JDBC/driver | JDBC URL, database hostname, schema, SQL statement, bind parameters |
| Authentication/OIDC | Token/redirect URI, claims, session, username, provider details |
| Servlet validation | Raw input, email, path/query và body values |
| File upload | Temporary file path, filename, tenant names |
| File/classloader | `CATALINA_BASE`, ứng dụng/JAR path, internal class names |
| HTTP client | Full upstream URL, Authorization header hoặc response body |
| Template engine | Rendered parameters, full model/object data |
| JSON binding | Request field values hoặc lỗi chứa nội dung body |

### 13.1. Phân biệt response và internal diagnostic log

**Response cho client:** chỉ nên có HTTP status, error code ổn định, thông điệp không tiết lộ bí mật và request ID.

**Internal log:** nên có error type, safe code, service/route, request ID, dependency identifier an toàn, latency; stack trace đầy đủ chỉ khi đã xét rủi ro và được lưu ở sink bảo vệ phù hợp.

Ví dụ response:

~~~json
{
  "error": "INTERNAL_ERROR",
  "message": "Yêu cầu chưa thể xử lý.",
  "request_id": "e633ed1b-13fb-4b16-b315-5f24da5ff214"
}
~~~

Không đưa `exception.getMessage()`, `exception.toString()`, `stackTrace` hoặc full request URL vào JSON error cho client.

### 13.2. Logging Throwable cũng có thể gây lộ

Ví dụ:

~~~java
// Cần đánh giá kỹ trước khi dùng với dữ liệu thật.
logger.error("Request failed", exception);
~~~

SLF4J/logging backend thường in cause chain và các exception messages. Nếu một JDBC driver nhúng JDBC URL chứa password vào message, đoạn trên có thể lộ thông tin dù developer không trực tiếp in `password`.

Mẫu log tối thiểu:

~~~java
logger.error(
        "event=internal_error route={} error_type={} request_id={}",
        "orders.read",
        exception.getClass().getSimpleName(),
        requestId);
~~~

Với lỗi cần stack trace để chẩn đoán, cân nhắc một **kênh chẩn đoán riêng có access control chặt**, đã đánh giá lớp exception và field redaction, có retention ngắn; không mặc định mọi log aggregator đều được phép lưu raw stack trace. Đừng quá triệt tiêu chi tiết khiến không thể điều tra lỗi nghiêm trọng; hãy thiết kế phân tầng dữ liệu theo người đọc và mục đích.

### 13.3. Không log exception lặp ở nhiều lớp

Nếu repository log SQLException, service log lại cùng Throwable, Controller log tiếp, Tomcat ghi uncaught exception, cùng một bí mật có thể xuất hiện bốn lần ở các nguồn log khác nhau. Hãy xác định tầng có trách nhiệm log chính, thêm một request ID và chuyển exception qua lớp xử lý theo cách không rò rỉ dữ liệu.

Ví dụ: repository ném exception đã phân loại, service bổ sung error code, Controller/central exception handler log **một** sự kiện an toàn và trả response chung. Các lỗi JVM/container ở ngoài webapp cần chính sách JULI riêng.

## 14. ErrorReportValve: tránh để Tomcat trả trang lỗi chi tiết

Tomcat có `org.apache.catalina.valves.ErrorReportValve` để tạo error report khi request gặp lỗi mà response chưa được xử lý theo cơ chế phù hợp. Nếu cho phép hiển thị báo cáo chi tiết, client có thể nhận stack trace, exception message và thông tin phiên bản/cấu hình.

Ví dụ cấu hình trên Host:

~~~xml
<Host name="localhost" appBase="webapps"
      unpackWARs="true" autoDeploy="false">
    <!-- Giữ cấu hình Host/Valve hiện có và chỉnh đúng ErrorReportValve. -->
    <Valve className="org.apache.catalina.valves.ErrorReportValve"
           showReport="false"
           showServerInfo="false" />
</Host>
~~~

Ý nghĩa:

- `showReport="false"`: không tạo báo cáo lỗi chi tiết mặc định của ErrorReportValve cho client.
- `showServerInfo="false"`: không hiển thị phần server info do ErrorReportValve cung cấp trên error report.

Phải đối chiếu class, thuộc tính và default của **Tomcat version** được triển khai. Có thể đã có ErrorReportValve trong Host hoặc cấu hình kế thừa; **không thêm trùng một cách mù quáng**. Cấu hình trên cũng là excerpt: không thay toàn bộ `server.xml` hay tạo Host trùng trong môi trường thật.

### 14.1. ErrorReportValve không che mọi lỗi của ứng dụng

Các trường hợp vẫn có thể lộ dữ liệu:

1. Servlet tự gọi `response.getWriter().println(exception.getMessage())`.
2. Spring MVC/JAX-RS framework tự serialize Throwable hoặc bật detailed error messages.
3. Reverse proxy tạo trang 502/503/504 chứa host/backend details.
4. Một Filter ghi stack trace vào response trước khi Tomcat tạo error report.
5. Một endpoint debug/test vô tình được triển khai trên production.

**Vì vậy ErrorReportValve là hàng rào cuối của container, không phải thay thế cho central exception handling trong ứng dụng.**

### 14.2. ErrorReportValve không tự tắt Server header ở mọi layer

Ẩn server info trên HTML error page **không đồng nghĩa** mọi response header `Server` bị loại, Tomcat Connector không tiết lộ version trong tình huống khác, hoặc proxy/CDN không thêm header riêng. Việc bảo vệ fingerprinting phải kiểm tra riêng ở Connector, proxy, HTTP response và các trang lỗi, không đánh đồng `showServerInfo` với toàn bộ chính sách HTTP headers.

### 14.3. Lỗi xảy ra trước khi tới Servlet

Một số lỗi như request line quá dài, HTTP header không hợp lệ, TLS handshake failure hoặc Host routing failure có thể xuất hiện **trước khi** ứng dụng được chọn và trước khi `web.xml` error-page hoạt động. Vì thế, chỉ cấu hình error handler của WAR chưa chắc bảo vệ mọi response. Cần kiểm tra cả error handling của Tomcat Connector/Host và reverse proxy.

### 14.4. Error response đã commit

Nếu Servlet đã viết một phần body và response được commit, sau đó exception xảy ra, container không phải lúc nào cũng thay toàn bộ response bằng error page sạch được. Ứng dụng cần tránh stream thông tin nhạy cảm rồi mới xác minh điều kiện, xử lý exception đúng chỗ và tuân thủ semantics response commit.

## 15. Cấu hình error-page trong WEB-INF/web.xml

Servlet specification hỗ trợ định nghĩa error pages để user nhận nội dung ổn định thay vì stack trace. Ví dụ:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <error-page>
        <error-code>404</error-code>
        <location>/errors/not-found</location>
    </error-page>

    <error-page>
        <error-code>500</error-code>
        <location>/errors/server</location>
    </error-page>
</web-app>
~~~

Ví dụ dưới đây minh họa Servlet xử lý một lỗi 500 chung:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/errors/server")
public class SafeServerErrorServlet extends HttpServlet {
    @Override
    protected void service(HttpServletRequest request,
                           HttpServletResponse response) throws IOException {
        response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
        response.setContentType("application/problem+json; charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
                "{\"type\":\"about:blank\",\"title\":\"Internal Server Error\","
                + "\"status\":500,\"detail\":\"Yêu cầu chưa thể xử lý.\"}");
    }
}
~~~

Đây là một lỗi body **cố định và không chứa Throwable**, phù hợp làm ví dụ về không tiết lộ stack trace. Trong ứng dụng thực tế, error pages cần hỗ trợ cả browser/API content negotiation, method/dispatch phù hợp và sử dụng request ID đã tạo an toàn nếu muốn client đối chiếu ticket. Phải kiểm tra khi lỗi xảy ra ở POST, async dispatch, error dispatch và khi response đã commit.

### 15.1. 404 cũng có thể rò rỉ dữ liệu

Một số ứng dụng tự đưa đường dẫn request vào thông báo:

~~~text
Not found: /reset/one-time-token-abc
~~~

Nếu path chứa token/identifier, đây là thông tin nhạy cảm. Trả message chung như `Không tìm thấy tài nguyên`, và log route ID/mã lỗi thay vì echo raw URL.

### 15.2. 400 và 401

**400 Bad Request:** không nhúng toàn bộ malformed header/request target vào error response. Với request parser error, container/proxy có thể xử lý trước khi vào WAR, nên cần harden ở đúng layer.

**401 Unauthorized:** có thể cần `WWW-Authenticate` theo authentication scheme, nhưng không trả Bearer token, password hay nội dung session. Lý do cụ thể như token revoked, invalid signature có thể lưu dưới dạng error code an toàn trong audit, thay vì đưa full validation exception về client.

### 15.3. 403 và 500

**403 Forbidden:** không giải thích chi tiết quy tắc nội bộ như tên tenant khác hoặc toàn bộ roles bắt buộc.

**500 Internal Server Error:** không trả SQLException, stack trace, filesystem path, classloader info hoặc hostname database. Dùng request ID và thông báo chung.

### 15.4. Không để error page phát sinh lỗi tiếp

Error handler không nên truy vấn cùng database đang lỗi, gọi thêm downstream không đáng tin hoặc render view phức tạp cần nhiều dependencies. Một error page quá phức tạp có thể thất bại khi hệ thống đã suy giảm. Trong trường hợp lỗi nặng, HTML/JSON tĩnh đơn giản là lựa chọn ổn định hơn.

## 16. Tomcat JULI và application logging: hai lớp khác nhau

Tomcat có logging infrastructure dựa trên Java Util Logging và **JULI** (`org.apache.juli`), thường cấu hình bằng:

~~~text
$CATALINA_BASE/conf/logging.properties
~~~

Ứng dụng WAR có thể dùng SLF4J + Logback, Log4j 2, java.util.logging hoặc framework khác. Thay đổi mức log của ứng dụng không nhất thiết thay JULI của Tomcat; tương tự, thay `logging.properties` của Tomcat không tự tắt mọi logging interceptor từ thư viện trong WAR.

### 16.1. Log levels không phải công cụ redaction

Các mức thường gặp:

| Mức | Mục đích | Rủi ro |
|---|---|---|
| ERROR/SEVERE | Lỗi cần xử lý | Throwable messages có thể lộ secrets |
| WARN/WARNING | Suy giảm/cấu hình bất thường | Có thể log full URL hoặc identity |
| INFO | Events vận hành thông thường | Audit vô tình ghi PII |
| DEBUG/FINE | Chi tiết chẩn đoán | Dễ lộ header, body, SQL bindings |
| TRACE/FINEST | Chi tiết sâu từng bước | Nguy cơ lộ lớn, log volume và overhead cao |

**Hạ từ DEBUG xuống INFO giúp giảm lượng dữ liệu, nhưng không bảo đảm rằng INFO không chứa token.** Redaction cần có trong thiết kế field và message, độc lập với mức severity.

### 16.2. Tomcat Connector và protocol debug

Khi bật logging chi tiết của các lớp xử lý HTTP hoặc TLS, log có thể chứa thông tin request/response, lỗi parse hoặc metadata về kết nối tùy phiên bản và logger. Không bật FINEST/TRACE trong production lâu dài chỉ để điều tra một lỗi lẻ. Nên:

1. Tái hiện lỗi trong staging với dữ liệu giả.
2. Nếu bắt buộc bật log chi tiết trên production, dùng thời gian ngắn, phạm vi node/logger được giới hạn, approval và monitoring.
3. Xác định output sink và retention trước khi bật.
4. Sau khi kết thúc, khôi phục log level và rà soát xem có secrets bị thu thập không.

### 16.3. Application logging cấu hình ở framework

Spring Boot/Logback/Log4j có nhiều cách cấu hình logger levels, appenders và encoders. Một vài thư viện có tính năng **HTTP request/response logging tự động**; nếu bật debug, phải kiểm tra riêng các thư viện xử lý security, OAuth/OIDC, JDBC, ORM, REST clients và tracing.

Không dùng một bộ redaction riêng của Logback để mặc định kết luận JULI, proxy access log và APM của Tomcat đã được che theo cùng quy tắc.

### 16.4. Không sửa logging.properties để giả định log cũ được xóa

Một thay đổi pattern/level thường chỉ áp dụng cho **dòng log mới** sau khi cấu hình có hiệu lực. File log cũ, file đã rotate, compressed archive, backup và bản sao trên SIEM vẫn có thể chứa secrets. Nếu có incident, phải xử lý bản sao và thu hồi credential theo quy trình, không chỉ sửa file cấu hình.

## 17. Reverse proxy, CDN, WAF và ingress cũng phải được che

Một request có thể kết thúc TLS ở NGINX, HAProxy, Apache HTTP Server, cloud load balancer hoặc ingress controller trước khi vào Tomcat. Mỗi thành phần có access log, error log và debug facilities độc lập.

### 17.1. NGINX: tránh raw request

Một cấu hình thường gặp:

~~~nginx
log_format combined_unsafe '$remote_addr - $remote_user [$time_local] '
                           '"$request" $status $body_bytes_sent '
                           '"$http_referer" "$http_user_agent"';
~~~

`$request` có thể chứa query; `$http_referer` có thể chứa URL kèm token. Ví dụ format tối thiểu:

~~~nginx
log_format minimized 'status=$status method=$request_method '
                     'duration=$request_time bytes=$body_bytes_sent';

access_log /var/log/nginx/access_minimized.log minimized;
~~~

Đây chỉ là **snippet minh họa**, không thay thế cấu hình đầy đủ của NGINX. Có thể cần thêm route ID an toàn/trusted request ID theo kiến trúc. Nếu cần thống kê IP bảo mật, dùng policy riêng với quyền truy cập/retention hạn chế.

Chỉ sửa Tomcat AccessLogValve không giúp nếu NGINX vẫn log `$request_uri` hoặc `$request`. Cần rà soát từng `log_format` trên từng server/location và logging của WAF/CDN.

### 17.2. HAProxy: dùng format được kiểm soát

HAProxy HTTP logging có thể ghi HTTP request line, headers/captured fields hoặc các biến do `log-format` khai báo. Trước khi bật custom log format, nên kiểm tra việc sử dụng request URI, captured headers, cookies, query variables và error snapshots.

Một cấu hình tối thiểu có thể chỉ chọn status, method và thời gian xử lý theo biến HAProxy được tài liệu của phiên bản đó hỗ trợ. Không copy tùy ý Apache/Tomcat pattern sang HAProxy vì cú pháp khác nhau.

### 17.3. Apache HTTP Server access logs

Trong Apache HTTP Server, pattern dùng `%r` thường ghi request line (có query), và `%{Referer}i` lấy request header. Không mặc định `LogFormat combined` an toàn cho URL có token. Chọn pattern chỉ có các field được cho phép, bảo đảm proxy và Tomcat cùng thực hiện minimization.

### 17.4. Error pages của proxy

Ngay cả khi Tomcat trả lỗi an toàn, reverse proxy vẫn có thể phát sinh 502/503/504 chứa upstream hostname, path hoặc diagnostic details tùy cấu hình. Thiết kế proxy error page thống nhất, không đưa nguyên request target và internal addresses vào body. Kiểm tra phản hồi khi **backend Tomcat không kết nối được** vì khi đó Servlet error handler hoàn toàn không chạy.

### 17.5. Khi nào cần một security log riêng?

WAF và IDS đôi khi cần ghi request metadata chi tiết để điều tra abuse. Không có nghĩa phải cho phép mọi developer đọc raw WAF logs. Nếu telemetry bảo mật buộc phải giữ một số input nhạy cảm:

- Định nghĩa mục đích và pháp lý rõ.
- Giới hạn fields, sampling, độ dài và thời gian lưu.
- Restrict access/dual control cho trường nhạy cảm.
- Mã hóa, audit truy cập và xóa đúng vòng đời.
- Đặt guardrail chống logging passwords, cookies, token, payment data theo khả năng công cụ.

Kênh bảo mật vẫn nên ưu tiên metadata/safe indicators; raw payload phải là ngoại lệ, không phải default.

## 18. APM, OpenTelemetry, distributed tracing và error trackers

Ứng dụng Tomcat có thể tự động phát spans/metrics/logs qua OpenTelemetry Java agent, OpenTelemetry SDK hoặc APM của bên thứ ba. Những hệ thống này rất hữu ích để điều tra request xuyên nhiều services, nhưng cũng thường thu thập dữ liệu từ URL, request/response headers, SQL và exception.

### 18.1. Không đặt raw URL làm span name

Ví dụ tệ:

~~~text
Span name = GET /customers/alice@example.test/orders/42?token=lab-secret
~~~

Tên span vừa chứa dữ liệu nhạy cảm vừa tạo **high cardinality**, gây tăng volume và khó tổng hợp.

Lựa chọn tốt hơn:

~~~text
Span name = GET /customers/{customerId}/orders/{orderId}
Span attributes:
  http.request.method = GET
  http.route = /customers/{customerId}/orders/{orderId}
  http.response.status_code = 200
~~~

Tên attribute và cách dùng tùy theo phiên bản **OpenTelemetry Semantic Conventions**. Các instrumentation cũ có thể dùng `http.url`; conventions mới thường tách `url.full`, `url.path`, `url.query` và `http.route`. Không chỉ xem span name: rà soát **toàn bộ span attributes** và baggage vì raw URL có thể còn được xuất dưới tên field khác.

### 18.2. Baggage và user identity

OpenTelemetry baggage thường đi theo request qua nhiều services. Nếu developer đặt:

~~~text
baggage: user.email=alice@example.test,session=lab-session-id
~~~

dữ liệu có thể lan đến nhiều hệ thống và xuất hiện trong debug/traces ngoài ý muốn. **Không đặt password, token, session ID hoặc PII thô vào baggage**. Nếu cần tenant hoặc service correlation, dùng pseudonymous, scoped identifier theo chính sách, và chỉ propagate những field đã được phê duyệt.

### 18.3. Sampling không phải redaction

Lấy mẫu 10% traces vẫn có thể ghi một token đặc biệt có giá trị cao nếu request chứa token được chọn. Sampling giảm volume/chi phí, **không tạo bảo đảm rằng bí mật sẽ không bị ghi**. Redaction/minimization phải xảy ra **trước khi** sampling/exporter chuyển dữ liệu.

### 18.4. Exception events và stacktrace attributes

Tracing instrumentation có thể tạo exception event chứa `exception.message`, `exception.stacktrace` hoặc các field tương đương. Một central exception handler của ứng dụng không bảo đảm APM đã ẩn chúng. Cần kiểm tra:

- Auto-instrumentation có capture exception message/stack hay không.
- HTTP request/response headers nào được capture.
- URL attributes có query/raw path không.
- DB instrumentation có ghi statement text và parameters không.
- Exporters/processors có áp dụng attribute filtering **trước khi gửi ra ngoài** không.

### 18.5. Trường user ID có cần thiết?

Để phân tích lỗi theo tenant/user, nên xác định rõ mục đích và quyền truy cập. Nếu một hệ thống APM external không cần user identity, **không gửi** field đó. Nếu cần correlation theo account, dùng identifier đã được cân nhắc về khả năng liên kết dữ liệu và retention, không dùng email làm default.

## 19. Lưu trữ, quyền truy cập và vòng đời của log

Ngay cả dữ liệu log đã được giảm thiểu vẫn cần bảo vệ vì có thể cho thấy hành vi và lịch sử truy cập. Dữ liệu raw lỡ thu thập càng cần hạn chế nghiêm ngặt.

### 19.1. Các tầng lưu trữ phổ biến

~~~mermaid
flowchart TD
    A[Tomcat / proxy / application]
    A --> B[Local log file or stdout]
    B --> C[Collector / agent]
    C --> D[Stream / indexing pipeline]
    D --> E[(Central log store)]
    E --> F[Dashboards / queries / exports]
    E --> G[(Backups / snapshots / archive)]
~~~

Nếu log chứa bí mật, xóa local file trên Tomcat **không** xóa được các bản đã được truyền tới collector, indexer, dashboard cached results hoặc backups. Có thể có cả dữ liệu trong debug artifact/ticket liên quan.

### 19.2. Chính sách vận hành

| Kiểm soát | Vì sao cần |
|---|---|
| Data inventory | Biết log nào chứa PII/secrets, ở đâu |
| Least privilege | Developer/operator chỉ đọc service, environment và log class cần thiết |
| Encryption in transit | Log shipping không bị đọc giữa collector và storage |
| Encryption at rest | Hạn chế lộ dữ liệu nếu storage media bị truy cập |
| Retention | Không giữ log nhạy cảm lâu hơn mục đích vận hành và yêu cầu pháp lý |
| Audit queries/exports | Biết ai xem và export dữ liệu |
| Redaction at source | Giảm cơ hội tạo bản sao raw sensitive data |
| Backup/snapshot policy | Tránh giữ bản sao vĩnh viễn sau khi log chính đã xóa |
| Incident process | Xử lý khi thấy credential/PII trong bất kỳ sink nào |

Không có một số ngày retention phù hợp cho tất cả dịch vụ. Phải dựa vào nhu cầu điều tra, chính sách bảo vệ dữ liệu, quy định ngành và khả năng xóa/thu hồi thực tế.

### 19.3. File permissions trên máy Tomcat

Log files, backup logs và cấu hình logging của `$CATALINA_BASE` cần quyền đọc/ghi phù hợp với account chạy Tomcat và operators được ủy quyền. Tránh thư mục log được phục vụ công khai bằng DefaultServlet/static mapping. Log rotation cần tạo file mới với quyền thích hợp; không tự chép log ra thư mục webroot chỉ để tiện download.

### 19.4. Rotation và retention không phải phép che

Tomcat `AccessLogValve` và JULI handlers có thể hỗ trợ rotation theo kiểu riêng; logging framework của WAR và proxy có chính sách rotation khác. Rotation giúp quản lý dung lượng, **không ngăn token bị ghi lúc đầu**. Một file đã rotate nhưng còn trong archive vẫn chứa bí mật.

### 19.5. Tách kênh log theo sensitivity

Một thiết kế có thể chia:

- **Operational access events:** status, route, duration, request ID; nhiều operator có thể xem.
- **Security audit events:** auth outcomes, pseudonymous actor ID, policy reason; quyền hẹp và lưu trữ theo chính sách.
- **Restricted diagnostics:** stack trace hoặc dữ liệu bổ sung có thể nhạy cảm; chỉ được tạo khi thật cần, lưu ngắn hạn và kiểm soát truy cập chặt.

Tách sink chỉ giúp khi có **phân quyền thực sự**. Nếu tất cả sinks cuối cùng đổ chung vào một dashboard ai cũng xem được, ranh giới trên không còn hiệu lực.

## 20. Kiểm thử rò rỉ bằng dữ liệu giả có dấu nhận biết

Không cần dùng password/token thật để kiểm thử khả năng masking. Tạo **synthetic canary** hoàn toàn vô hiệu và duy nhất:

~~~text
LOG_CANARY_URL_20261128_X1
LOG_CANARY_HEADER_20261128_X2
LOG_CANARY_BODY_20261128_X3
LOG_CANARY_EXCEPTION_20261128_X4
~~~

Các chuỗi này chỉ dành cho kiểm tra; không phải credential hợp lệ. Trước khi thử, xác định rõ phạm vi lab/staging và quyền đọc những nguồn log cần kiểm.

### 20.1. URL/query test

Giả sử một ứng dụng test có endpoint `/test/echo`:

~~~bash
curl --silent --show-error \
  'https://staging.example.test/test/echo?token=LOG_CANARY_URL_20261128_X1'
~~~

Sau đó kiểm tra những nơi có thể phát sinh log: proxy, Tomcat access log, framework, APM và collector. Kỳ vọng với pattern an toàn: không có canary trong dữ liệu lưu trữ.

**Không chạy phép thử này với token thật.** Trong shell history có thể xuất hiện URL của lệnh; vì đây là chuỗi giả vô hiệu nên rủi ro thấp hơn, nhưng vẫn không nên dùng payload khách hàng.

### 20.2. Header test

~~~bash
curl --silent --show-error \
  -H 'Authorization: Bearer LOG_CANARY_HEADER_20261128_X2' \
  'https://staging.example.test/test/echo'
~~~

Mục tiêu là xác minh log không ghi canary từ header `Authorization`. Nếu endpoint trả 401 là bình thường; test **không yêu cầu** bypass authentication.

### 20.3. Body test

Trong một endpoint staging được thiết kế nhận JSON giả:

~~~bash
curl --silent --show-error \
  -X POST \
  -H 'Content-Type: application/json' \
  --data '{"password":"LOG_CANARY_BODY_20261128_X3"}' \
  'https://staging.example.test/test/validate'
~~~

Kiểm tra cả request logs, validation exceptions, APM spans và HTTP error body. Mục tiêu là không có canary xuất hiện ở log/trace hoặc phản hồi không được phép.

### 20.4. Exception test

Trong một test harness **không chứa dữ liệu thật**, tạo một exception message có canary, ví dụ:

~~~java
throw new IllegalStateException(
        "Synthetic failure: LOG_CANARY_EXCEPTION_20261128_X4");
~~~

Nếu ứng dụng hoặc APM tự động ghi Throwable raw, canary sẽ xuất hiện. Dựa trên kết quả để cấu hình handler/diagnostic sink an toàn hơn, nhưng không áp dụng cơ chế “bỏ mọi lỗi” khiến incident không thể điều tra.

### 20.5. Ghi nhận kết quả theo từng sink

| Sink | URL canary | Header canary | Body canary | Exception canary |
|---|---|---|---|---|
| Tomcat AccessLogValve | Không được có | Không được có | Không được có | Không được có trong access entry |
| Tomcat JULI | Kiểm tra | Kiểm tra | Kiểm tra | Theo chính sách restricted diagnostic |
| Application logs | Không được có trong normal log | Không được có | Không được có | Không có trong normal log |
| Reverse proxy access/error | Không được có | Không được có | Không được có | Không áp dụng hoặc kiểm tra nếu được truyền |
| APM/traces | Không được có trong URL attrs | Không được có | Không được có | Theo chính sách exporter |
| Central log store | Không được có | Không được có | Không được có | Theo sensitivity và policy |
| HTTP error response | Không được có | Không được có | Không được có | Không được có |

Các ngoại lệ về log diagnostic phải được giải thích, phân loại và phê duyệt; không coi việc canary xuất hiện ở restricted sink là tự động chấp nhận nếu policy **không cho phép** raw exception message.

### 20.6. Những đường đi kiểm thử thường bị bỏ sót

- Request thành công 200 và request lỗi 400/401/403/404/500.
- URL có dấu `?`, path chứa marker, encoded query và double-encoded marker.
- Header có ký tự lạ/multiline hoặc dài hơn giới hạn.
- POST JSON, form-urlencoded, multipart và request body bị parser từ chối.
- Redirect/callback OAuth2 và trang password reset.
- Request qua public proxy so với direct Tomcat ở mạng lab.
- Async Servlet, error dispatch, timeout và client disconnect.
- HTTP/1.1 so với HTTP/2 (lưu ý pseudo headers và proxy translation).
- Request đi tới Host/Context không tồn tại, được Tomcat trả lỗi trước ứng dụng.
- Logging sau WAR redeploy hoặc thay mức logger.

Sau khi chạy, cần tìm canary ở **tất cả các bản sao** trong giới hạn quyền truy cập, không chỉ xem `tail` của một file trên Tomcat. Hệ thống log collector có thể mất vài giây/phút để lập chỉ mục; dùng quy trình xác minh ingestion lag thay vì kết luận sạch quá sớm.

## 21. Runbook khi token, password hoặc PII đã xuất hiện trong log

Phát hiện một token trong access log không chỉ là “bug cần xóa string”. Hãy coi đây là **sự cố dữ liệu** vì bí mật có thể đã được nhân bản sang log store, backup hoặc bộ nhớ đệm.

### 21.1. Khoanh vùng và ngăn phát sinh thêm

1. **Xác nhận loại dữ liệu:** password, access token, refresh token, session ID, API key, PII, payment data hay metadata hạ tầng.
2. **Đánh giá quyền truy cập:** những người, service accounts, vendors và exported datasets nào có thể đã xem dữ liệu?
3. **Tắt nguồn thu thập không an toàn:** đổi Tomcat AccessLogValve `%r` sang pattern phù hợp, tắt header/body dump của Filter, sửa proxy log format và exporter/tracer.
4. **Không dán bí mật vào ticket/chat:** thay bằng loại secret, fingerprint được phê duyệt hoặc mã incident; bảo vệ bằng chứng theo quy trình.
5. **Đánh dấu thời gian và nguồn:** biết từ lúc nào tới lúc nào dữ liệu có thể bị ghi, service/instance nào, sink/backup nào.

Nếu việc đổi logging configuration cần restart/redeploy, dùng quy trình an toàn để giảm downtime. Trong khi chờ sửa, có thể tạm giới hạn quyền đọc/ship log hoặc chặn endpoint tạo rò rỉ theo phê duyệt, nhưng không tự ý xóa bằng chứng quan trọng.

### 21.2. Thu hồi credential ngay khi cần

Với credential còn hiệu lực, ưu tiên giảm rủi ro bị khai thác:

| Loại dữ liệu | Hành động |
|---|---|
| Access token | Revoke nếu hệ thống hỗ trợ; cân nhắc thời hạn còn lại, scope và owner |
| Refresh token | Thu hồi refresh token/session và phát hành lại an toàn |
| Session cookie | Invalidate session liên quan; có thể yêu cầu user đăng nhập lại |
| Password | Reset/rotate credential; đánh giá reuse và MFA |
| API key/client secret | Thu hồi và tạo key mới; cập nhật các consumer hợp lệ |
| DB password | Rotate database service account credentials với kế hoạch không gián đoạn |
| One-time token | Vô hiệu hóa token, kiểm tra đã sử dụng hoặc bị replay chưa |
| PII không phải credential | Theo quy trình privacy incident và nghĩa vụ thông báo tương ứng |

Không trì hoãn rotate secret còn hiệu lực chỉ vì chưa xóa được mọi bản sao log. **Revoke/rotate làm giảm giá trị của bí mật bị lộ**, còn remediation storage cần xử lý song song.

### 21.3. Kiểm soát bản sao và lưu trữ

Xác định vị trí:

~~~mermaid
flowchart TD
    S[Source service and time window] --> A[Local logs and rotated files]
    S --> B[Proxy / WAF / ingress]
    S --> C[Application / JULI]
    S --> D[APM / tracing]
    A --> E[Collectors and indexes]
    B --> E
    C --> E
    D --> E
    E --> F[Exports, snapshots and backups]
    F --> G[Retention / purging / legal hold review]
~~~

Không “xóa sạch ngay” khi tổ chức có yêu cầu lưu giữ bằng chứng incident hoặc legal hold; phối hợp security/privacy/legal để bảo toàn dấu vết cần thiết, giới hạn quyền truy cập và purging những bản không cần lưu theo chính sách. Một tác vụ xóa local log không thể thay thế rà soát indexes và backups.

### 21.4. Kiểm tra đã khắc phục

Sau khi sửa:

- Dùng synthetic canaries của mục 20 để kiểm tra lại đúng trường gây lộ.
- Xác minh patterns ở từng instance, đúng Host/Context và đúng backend proxy.
- Kiểm tra error response với cả 4xx/5xx và lỗi trước Servlet.
- Theo dõi log shipping/indexing của khoảng thời gian sau fix.
- Xác nhận credentials cũ đã bị vô hiệu hóa.
- Bổ sung regression tests để tránh bật lại raw logging khi upgrade Tomcat/framework.

### 21.5. Báo cáo hậu sự cố

Một postmortem nên trả lời:

1. Tại sao token được đưa vào URL hoặc header/body lại bị log?
2. Điểm thu thập đầu tiên là gì: ứng dụng, Tomcat, proxy hay APM?
3. Có bao nhiêu sinks/bản sao và retention window?
4. Có bằng chứng token bị sử dụng trái phép hoặc dữ liệu bị truy vấn không?
5. Credential đã revoke/rotate thế nào?
6. Guardrails nào sẽ ngăn lặp: secure-by-default log format, review rule, canary test, CI check hay privacy approval?

Không kết luận “không có sự cố” chỉ vì người vận hành chưa thấy dữ liệu bị truy cập. Cần đánh giá theo dữ kiện và khả năng quan sát thực tế.

## 22. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Query token vẫn xuất hiện dù đã bỏ `%q` | `%r` còn ghi request line | Kiểm tra AccessLogValve pattern hiệu lực |
| Bỏ `%r` nhưng vẫn lộ email | Email nằm trong URL path; `%U` còn được ghi | Dùng route template hoặc bỏ raw path |
| Tomcat sạch nhưng SIEM còn token | Proxy/WAF/APM đang thu thập, hoặc bản ghi cũ | Phân biệt thời điểm, nguồn index và log provenance |
| Access log vẫn có token sau khi thêm Valve mới | Valve cũ pattern `combined` vẫn hoạt động | Tìm các Valve ở Engine/Host/Context |
| 500 response chứa stack trace | Ứng dụng tự ghi Throwable hoặc error handler framework mặc định | ErrorReportValve, `web.xml` error-page, framework handler |
| 400 response lộ URL xấu | Parser/proxy sinh lỗi trước khi vào Servlet | Kiểm tra Connector/Host/proxy error response |
| `ErrorReportValve` đã tắt report nhưng stack vẫn xuất hiện | Ứng dụng đã commit message hoặc trả JSON exception | Truy vết response origin |
| Token nằm trong log SQL | ORM/JDBC logger in parameter bindings | Tắt parameter/body debug, dùng statement ID |
| Token nằm trong distributed trace | Auto-instrumentation export raw URL/headers/exception | OTel processor/filter và capture config |
| Session ID vẫn xuất hiện | Log `Cookie`/`Set-Cookie`/`%{JSESSIONID}c` | Xóa cấu hình field ấy tại mọi sink |
| Request ID chứa newline/chuỗi lạ | Tin `X-Request-ID` của client trực tiếp | Tạo ID nội bộ, kiểm tra format/độ dài |
| Log của user B chứa context user A | MDC/ThreadLocal chưa cleanup | `finally`, async context propagation, thread pool |
| Không tra được route sau khi bỏ raw URL | Chưa thiết kế route ID trong structured event | Server-side route template và correlation ID |
| Log bất thường nhiều entry giả | CRLF/log injection từ header/path | Không log raw field, structured encoding và bounded input |
| Dữ liệu tiếp tục lộ sau restart một node | Nhiều instances không cùng cấu hình | Config drift, proxy replica, WAR versions |
| Ghi INFO vẫn lộ secret | Exception message hoặc event ở INFO chứa secret | Redaction tại callsite, không dựa vào log level |
| User thấy Tomcat version ở header nhưng error page sạch | HTTP Server header/proxy metadata riêng | Kiểm tra Connector/proxy headers riêng |
| 404 của scanner in full path | Framework ghi unmatched URL | Dùng `unmatched_route` và optional restricted security telemetry |

### 22.1. Chẩn đoán từng hop bằng request ID

Giả sử một request 500 qua:

~~~text
Client -> NGINX -> Tomcat Connector -> orders.war -> PostgreSQL
~~~

Thay vì mở raw logging toàn tuyến, thực hiện:

1. Dùng request ID được gateway hoặc Tomcat tạo và validate.
2. Đối chiếu timestamp và status tại NGINX.
3. Xem Tomcat AccessLogValve có cùng request ID và duration không.
4. Xem application event `internal_error` có error type, route và request ID.
5. Xem database metrics/statement ID liên quan mà không ghi parameters.
6. Tìm root cause trong restricted diagnostics đã được phê duyệt.

Cách này giữ khả năng điều tra mà không cần lưu toàn bộ Authorization header hoặc raw request body.

### 22.2. Khi đã tắt raw URL nhưng vẫn cần phân tích abuse

Cần phân biệt **security detection** và **operational access logging**. Dữ liệu đủ để phát hiện brute-force có thể là route, principal pseudonym, source network, kết quả auth, rate-limit decision và thời gian; không nhất thiết cần URL/token đầy đủ.

Đối với payload attack patterns (SQL injection, traversal, scanner), WAF có thể tạo classification/reason code an toàn. Nếu bắt buộc lưu raw request để forensic, phải có chính sách restricted capture rõ ràng, không tự bật `%r` cho mọi user.

## 23. Bài thực hành

Các bài tập dành cho **Tomcat lab hoặc staging** với dữ liệu giả. Không dùng token hợp lệ, database password thật hoặc hồ sơ khách hàng. Không chỉnh logging production ngoài quy trình change đã được phê duyệt.

### Bài 1: So sánh pattern kết hợp và pattern tối thiểu

Tạo một WAR nhỏ với endpoint `/hello`. Ở môi trường lab, cấu hình lần lượt:

~~~text
Pattern A: %h %l %u %t "%r" %s %b
Pattern B: %t %m %s %D %b
~~~

Gửi URL có marker `LOG_CANARY_URL_20261128_X1` trong query, đọc log của từng pattern và trả lời:

- Pattern nào có thể chứa query?
- Pattern B có còn cung cấp status, method và latency không?
- Nếu marker chuyển vào URL path, dùng `%U` có an toàn không?

Mục tiêu là tự chứng minh **không ghi query/raw path**, không phải học một regex để vá token sau khi log.

### Bài 2: Ghi route template và request ID

Tạo `@WebFilter` sinh UUID server-side và set attribute `requestId`. Cho Controller/Servlet set `safeRoute` là một tên đã được allowlist. Cấu hình AccessLogValve:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       pattern="%t %m %s %D %{safeRoute}r %{requestId}r" />
~~~

Gửi requests tới hai URL có tham số path khác nhau cùng route. Log kỳ vọng có **cùng route name** nhưng request IDs khác nhau, không chứa giá trị path.

### Bài 3: Kiểm thử header và body redaction

Gửi synthetic canaries vào `Authorization`, `Cookie`, `Referer` và body JSON. Bật những logger bình thường mà ứng dụng thực sự dùng (không bật raw request dump). Tìm marker trong local logs, proxy logs và APM. Nếu xuất hiện, ghi rõ nguồn nào đã capture, sửa tại nguồn rồi thử lại.

### Bài 4: ErrorReportValve và web.xml error-page

Trong lab, tạo Servlet cố tình ném một `IllegalStateException` có marker:

~~~java
throw new IllegalStateException(
        "Synthetic failure: LOG_CANARY_EXCEPTION_20261128_X4");
~~~

So sánh HTTP response trước và sau khi bật `showReport="false"` / `showServerInfo="false"` và cấu hình error-page chung. Kết luận:

1. Client có còn nhận exception message/stack trace không?
2. Tomcat JULI hoặc app logger có còn ghi marker không?
3. Error page có giữ status 500 và không để lộ metadata nội bộ không?

### Bài 5: Kiểm thử lỗi trước Servlet

Từ client lab, gửi một request bị Tomcat/parser từ chối do request target hoặc header không hợp lệ. Quan sát response 400, error page và proxy logs. Chỉ dùng chuỗi giả và test có kiểm soát, **không** gửi payload độc hại hay tải lớn.

Mục tiêu: xác nhận WAR-level error-page không phải lớp bảo vệ duy nhất khi request không vào Servlet.

### Bài 6: Truy tìm dữ liệu ở distributed tracing

Trên môi trường staging có APM/OTel, gọi endpoint với query canary. Tìm marker trong:

- Span names.
- URL attributes (`url.full`, `url.query`, `http.url` nếu có).
- Exception events.
- Baggage.
- Exported logs.

Xóa raw URL capture hoặc cấu hình processor/attribute filtering thích hợp rồi xác minh lại. Không coi sampling là cách che.

### Bài 7: Chứng minh MDC được cleanup

Cho nhiều requests chạy trên cùng Servlet worker pool với correlation IDs khác nhau. Trên luồng xử lý đồng bộ, xác minh log không mang ID của request trước. Sau đó thử `AsyncContext` hoặc Executor, phân tích khi nào MDC không tự truyền và cách framework context propagation hỗ trợ.

### Bài 8: Diễn tập lộ API key giả

Trong môi trường lab, giả định token `LOG_CANARY_HEADER_20261128_X2` đã bị ghi bởi proxy. Thiết kế incident report: nguồn, khoảng thời gian, sinks đã index, account/role có thể truy cập, revoke/rotation giả định, purge theo chính sách và regression test. Mục tiêu là luyện quy trình, không cần sử dụng credential thật.

### Bài 9: Review pull request logging

Một developer đề xuất:

~~~java
logger.info("request {}", request.getRequestURL());
logger.debug("headers {}", allHeaders);
logger.error("database failed", exception);
~~~

Hãy review từng dòng: field nào có thể lộ, có cần log không, thay bằng safe event nào và khi cần stack trace thì lưu trong sink nào. Chú ý `getRequestURL()` thường không bao gồm query; **đừng vì thế kết luận** việc log raw path hoặc các trường khác đã an toàn. `getQueryString()` và reverse proxy logs có thể vẫn ghi query.

## 24. Checklist production

- [ ] Có data classification cho URL, header, cookie, body, exception và identity.
- [ ] Không truyền password/API key/refresh token qua URL trong thiết kế API thông thường.
- [ ] Những flow bắt buộc có token trong URL dùng token ngắn hạn, one-time, Referrer-Policy và URL sạch sau sử dụng.
- [ ] Tomcat AccessLogValve không ghi `%r`/`%q` khi URL/query có thể chứa bí mật.
- [ ] Nếu ghi `%U`, đã đánh giá path có PII/token hay không; ưu tiên route template.
- [ ] Không có directive log `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API key hoặc session ID.
- [ ] Không mặc định log Referer, User-Agent, Location hoặc arbitrary request attributes.
- [ ] Access log pattern hiệu lực được kiểm tra ở Engine/Host/Context; không còn Valve khác ghi raw request.
- [ ] Reverse proxy/CDN/WAF/ingress log formats được rà soát độc lập với Tomcat.
- [ ] Structured application logging chỉ gồm các field được allowlist; không serialize toàn DTO/request.
- [ ] Route name được tạo từ server-side mapping, không từ raw path của client.
- [ ] Internal request ID được tạo/validate, giới hạn format và độ dài.
- [ ] MDC/ThreadLocal được cleanup trong `finally`; có chiến lược propagation cho async.
- [ ] Không log exception message/stack trace chưa được phân loại vào sink rộng rãi.
- [ ] SQL/ORM/JDBC log không chứa query bind values hoặc connection strings có credential.
- [ ] `ErrorReportValve` và error pages không đưa stack trace, server info hoặc raw request vào HTTP response.
- [ ] Test lỗi 400/401/403/404/500, kể cả lỗi trước Servlet và sau proxy.
- [ ] Server header/fingerprinting được đánh giá riêng; không coi `showServerInfo` là toàn bộ hardening.
- [ ] Debug/TRACE logging có guardrails, thời hạn, phạm vi node và approval.
- [ ] OpenTelemetry/APM không export raw `url.full`/`url.query`, token headers, baggage PII hoặc exception data ngoài policy.
- [ ] Log injection/CRLF, Unicode control chars và very-long inputs được kiểm thử.
- [ ] Log storage dùng least privilege, encryption, audit, retention và backup policy rõ.
- [ ] Canary tests xác minh tất cả sinks đã được che **trước khi** export/ingestion.
- [ ] Có runbook khi phát hiện credential trong log: khoanh vùng, revoke, rotate, storage remediation, follow-up.
- [ ] Có regression tests để thay đổi Tomcat/Proxy/framework không khôi phục raw logging.
- [ ] Quá trình review/privacy/security kiểm tra log field mới trước khi phát hành.

## 25. Ghi nhớ

**Log an toàn bắt đầu từ quyết định không ghi dữ liệu nhạy cảm.** Với Tomcat, `AccessLogValve` có thể vô tình ghi token/PII thông qua `%r`, `%q`, `%U`, request/response headers và cookie directives. Một pattern tối thiểu gồm method, status, duration và request ID, kết hợp route template do ứng dụng tạo, thường đủ để chẩn đoán nhiều tình huống mà không cần giữ raw URL.

**Một hệ thống có nhiều điểm ghi log:** Tomcat JULI, access logs, Servlet/framework, JDBC/ORM, reverse proxy, WAF, APM và central storage. Che tại một sink không đảm bảo các sink khác sạch. Sử dụng structured logging với allowlist, server-generated correlation ID, kiểm soát MDC/async và không dump body/header/Throwable chưa được phân loại.

**Thông báo lỗi cho client phải ngắn gọn và không tiết lộ nội bộ.** `ErrorReportValve` của Tomcat và `<error-page>` trong `web.xml` là các lớp bảo vệ khác nhau; lỗi trước Servlet hoặc do proxy tạo phải được kiểm tra riêng. Không phản hồi `exception.getMessage()`, stack trace, database URL hoặc dữ liệu người dùng trong raw path.

Sau cùng, **canary testing và incident response** quyết định liệu chính sách trên giấy có vận hành thật hay không. Kiểm tra cả lỗi 4xx/5xx, raw URL/query, headers, body, exception, proxy và traces; nếu phát hiện credential đã bị ghi, hãy **thu hồi/rotate trước**, rà soát các bản sao, giảm quyền truy cập và bổ sung regression tests thay vì chỉ xóa một dòng log.

## Tài liệu tham khảo

- [Apache Tomcat – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): AccessLogValve, pattern directives, ErrorReportValve và các thuộc tính liên quan.
- [Apache Tomcat – Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html): JULI, `logging.properties` và logging ở container/application.
- [Apache Tomcat – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): hardening production và cách giảm thông tin nhạy cảm.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): error pages, HTTP request API, dispatch và Servlet lifecycle.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên log, injection, kiểm soát truy cập và kiểm thử.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): tránh tiết lộ stack traces và lỗi nội bộ.
- [OWASP Information Exposure Through an Error Message](https://owasp.org/www-community/Improper_Error_Handling): các rủi ro khi lỗi hiển thị chi tiết.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): HTTP route, URL fields, exception events và tracing metadata.
- [NGINX HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format và access_log phía proxy.
- [Apache HTTP Server mod_log_config](https://httpd.apache.org/docs/2.4/mod/mod_log_config.html): request line, headers và access log format.

Các ví dụ dùng Jakarta Servlet trên Tomcat hiện đại; Tomcat 9 sử dụng `javax.servlet.*` thay vì `jakarta.servlet.*`. Trước khi áp dụng, đối chiếu **phiên bản Tomcat/JDK, logging backend, framework, reverse proxy và OpenTelemetry instrumentation**; không suy các thuộc tính, defaults hoặc field naming giữa các phiên bản là giống nhau. Các token, địa chỉ, email và marker trong bài chỉ là dữ liệu giả dành cho học tập, không phải thông tin xác thực thật.
