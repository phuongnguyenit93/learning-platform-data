# Chẩn đoán phản hồi 401 và 403 theo ranh giới chịu trách nhiệm

Trong một hệ thống web Java chạy Apache Tomcat, lỗi **401 Unauthorized** và **403 Forbidden** có thể xuất hiện ở nhiều vị trí: CDN/WAF, reverse proxy, Connector, Valve của Catalina, cơ chế xác thực container, Filter/framework bảo mật hoặc chính Servlet/controller. Người dùng chỉ nhìn thấy một status code, nhưng người vận hành phải tìm ra **thành phần nào tạo ra quyết định từ chối, thành phần nào chỉ chuyển tiếp phản hồi**, và đó là lỗi cấu hình hay chính sách bảo mật đang hoạt động đúng.

Ví dụ, cùng một request GET /admin có thể nhận 401 do BASIC Authenticator yêu cầu đăng nhập, 403 do Realm không cấp role admin, 403 do RemoteAddrValve chặn IP, 403 do CSRF Filter của framework, hoặc 403 từ WAF trước khi request chạm Tomcat. Nếu chỉ sửa web.xml hoặc thêm role mà chưa xác định tầng phát sinh, việc khắc phục dễ sai hướng và có thể mở rộng quyền truy cập ngoài ý muốn.

Bài học thuộc chương **Xác thực và phân quyền** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, hướng đến vận hành và xử lý sự cố production. Trọng tâm là đọc đúng semantics HTTP, khoanh vùng lớp chịu trách nhiệm và thu thập bằng chứng an toàn. Các ví dụ dùng host và ứng dụng giả định, không phải cấu hình sẵn để đưa nguyên xi vào production.

## 1. HTTP 401 và 403 khác nhau thế nào?

| Trạng thái | Ý nghĩa chuẩn ở mức HTTP | Hướng xử lý thường gặp |
|---|---|---|
| **401 Unauthorized** | Request chưa có thông tin xác thực hợp lệ cho tài nguyên đích | Cần xác thực lại, cung cấp credential phù hợp hoặc xử lý phiên/token hết hạn |
| **403 Forbidden** | Server hiểu request nhưng từ chối thực hiện theo chính sách | Xem quyền truy cập, role/scope, IP allowlist, policy hoặc kiểm tra bảo mật khác |

Tên tiếng Anh của 401 là Unauthorized nhưng theo ý nghĩa HTTP thực tế, nó gắn với **authentication** (chứng minh danh tính). 403 thường liên quan đến **authorization** (quyền được làm gì), nhưng không nên suy ra 403 luôn có nghĩa người dùng đã đăng nhập: một WAF hay Valve có thể từ chối khách chưa xác thực chỉ vì địa chỉ IP hoặc mẫu request.

### Header WWW-Authenticate và status 401

Theo HTTP semantics, server sinh 401 phải gửi ít nhất một challenge **WWW-Authenticate** áp dụng cho tài nguyên cần xác thực. Ví dụ BASIC authentication:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Operations"
Cache-Control: no-store
Content-Length: 0
~~~

Ví dụ một API dùng Bearer token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"unauthenticated"}
~~~

Đây là các response minh họa. Không phải mọi hệ thống dùng session/cookie sẽ trả challenge giống API BASIC/Bearer. Với **FORM authentication**, server có thể redirect người dùng đến trang login bằng 302 thay vì lộ ra 401 ở request đầu tiên. Framework cũng có thể chọn JSON 401, redirect hoặc status khác theo cấu hình.

Nếu 401 hoàn toàn không có WWW-Authenticate, cần kiểm tra framework, reverse proxy hoặc application đã sinh một response 401 không tuân theo challenge semantics hay chưa. Tuy nhiên, **có WWW-Authenticate cũng không chứng minh chính Tomcat tạo ra response**: upstream proxy hoặc identity gateway cũng có thể tạo header đó.

### 403 và thông tin yêu cầu bổ sung

403 không bắt buộc có WWW-Authenticate. Một API Bearer có token hợp lệ nhưng thiếu scope có thể trả 403, kèm challenge nêu thiếu scope theo chuẩn Bearer token, ví dụ:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

Nhưng 403 do RemoteAddrValve chặn IP, CSRF Filter từ chối hoặc WAF chặn không nhất thiết có challenge hay cùng định dạng response. Body lỗi có thể được Tomcat, framework, proxy hoặc trang error-page tùy biến tạo; **nội dung HTML của trang lỗi không phải bằng chứng đủ để xác định ai đã từ chối**.

### Khi nào gặp 404, 302 hay TLS failure thay vì 401/403?

- Một ứng dụng có thể cố tình trả **404** để không tiết lộ sự tồn tại của tài nguyên mà client không được phép biết.
- FORM login hoặc OIDC/SAML thường chuyển hướng **302/303** đến login hoặc identity provider trước khi request gốc được cho phép.
- Nếu **mTLS** từ chối client certificate trong TLS handshake, request HTTP có thể chưa tồn tại, nên không có HTTP 401/403 do Servlet tạo.
- CORS bị browser chặn không nhất thiết là HTTP 403; trình duyệt có thể không cho JavaScript đọc response dù network request nhận 200. Ngược lại, preflight OPTIONS cũng có thể thực sự nhận 401 hoặc 403.

Hãy ghi lại **toàn bộ chuỗi redirect và các request phụ**, không chỉ status cuối mà UI hiển thị.

## 2. Bản đồ ranh giới chịu trách nhiệm

~~~mermaid
flowchart TD
    CL["Browser / API client"] --> EDGE["CDN / WAF / API gateway"]
    EDGE --> LB["Ingress / reverse proxy / load balancer"]
    LB --> CON["Tomcat Connector / Coyote"]
    CON --> PIPE["Catalina Engine / Host / Context Pipeline"]
    PIPE --> VALVE["Valve: RemoteAddr / RemoteCIDR / Authenticator"]
    VALVE --> FILTER["Servlet Filter / framework security chain"]
    FILTER --> APP["Servlet / Controller / Application policy"]
    APP --> DEP["Identity provider / database / downstream"]
    EDGE -. "Có thể trả 401/403" .-> CL
    LB -. "Có thể trả 401/403" .-> CL
    VALVE -. "Có thể từ chối" .-> CL
    FILTER -. "Có thể từ chối" .-> CL
    APP -. "Có thể từ chối" .-> CL
~~~

Sơ đồ chỉ ra **các vị trí có thể quyết định từ chối**, không nhất thiết mọi request đều qua tất cả thành phần. Khi có nhiều proxy hoặc service mesh, các tầng xác thực có thể nằm ngoài JVM. Khi ứng dụng gọi downstream, nó cũng có thể chuyển một lỗi 401/403 từ service khác thành response của chính nó; cần phân biệt **nguồn gây lỗi nghiệp vụ** với **thành phần phát HTTP status ra client**.

| Ranh giới | Tác nhân điển hình | Dấu hiệu điều tra ưu tiên |
|---|---|---|
| Client/browser | Cookie, Authorization header, CORS preflight, redirect | Network timeline, request method, cookie/path, challenge |
| CDN/WAF/gateway | Rule IP, bot score, access policy, token validation | Edge request ID, rule/action logs, upstream được gọi hay không |
| Reverse proxy/ingress | Basic auth, allow/deny IP, auth_request, route/Host | Proxy access/error log, upstream_status, upstream_addr |
| Connector/Coyote | Parsing HTTP, header size, TLS/port, protocol limits | Connector log, response code, packet/TLS diagnostics |
| Catalina Valve | RemoteAddrValve, RemoteCIDRValve, Authenticator | Valve/Authenticator config, client IP thực, Realm, logs |
| Container security | web.xml security-constraint, Servlet security annotation, role mapping | URL/method constraint, principal và role, Realm |
| Filter/framework | Spring Security, CSRF/CORS, token/session checks | Filter chain match, AuthenticationEntryPoint, AccessDeniedHandler |
| Controller/ứng dụng | Quyền nghiệp vụ, tenant, resource owner | Application audit event, request ID, business policy |
| Downstream | Identity provider, API khác, database policy | Trace span, upstream/downstream status mapping |

**Nguyên tắc quan trọng:** request phải đi qua tầng trên thì mới đến được tầng dưới. Nếu WAF trả 403 và không forward request, Tomcat sẽ không có access log tương ứng. Nếu Tomcat access log có request, đó là bằng chứng nó đã đến Tomcat, nhưng **không tự chứng minh Filter/controller đã được gọi**.

## 3. Quy trình chẩn đoán từ ngoài vào trong

Đầu tiên thu thập một request **có thể tái hiện** mà không làm lộ credential:

1. Ghi timestamp UTC, host, path, method, query và môi trường.
2. Ghi status, WWW-Authenticate, Location (nếu redirect), content type, request/trace ID và header cache.
3. Xác nhận có bị redirect nhiều bước không; đặc biệt phân biệt request GET/POST gốc với callback login.
4. Xác định request đến đúng domain, đúng virtual Host, đúng context path và đúng backend chưa.
5. Tìm entry tương ứng trong access log của edge/proxy rồi Tomcat, bằng cùng request ID hoặc timestamp/method/URI.
6. Nếu thấy 401/403 tại một tầng, kiểm tra tầng đó có tạo phản hồi hay chỉ chuyển status từ upstream.
7. Chỉ sau khi xác định nguồn mới phân tích cấu hình quyền, Realm, Filter hoặc controller tương ứng.

### Lệnh quan sát response không cần gửi secret

~~~bash
curl --silent --show-error --dump-header - \
  --output /dev/null \
  https://app.example.com/orders/admin
~~~

Lệnh dùng GET và bỏ body để xem header. Đừng mặc định dùng curl -I thay GET: HEAD có thể đi qua mapping hoặc chính sách khác GET, và một endpoint không hỗ trợ HEAD có thể cho kết quả khác.

Để thấy status theo chuỗi redirect trong môi trường test được phép truy cập:

~~~bash
curl --silent --show-error --location \
  --max-redirs 5 --dump-header - \
  --output /dev/null \
  https://app.example.com/orders/admin
~~~

Đừng gửi Authorization hoặc cookie thật vào output công khai. Chỉ dùng follow-redirect với host đáng tin; hãy kiểm tra có redirect ra identity provider nào trước khi thử tự động hóa. Nên có một test harness quản lý credential an toàn để so sánh anonymous, authenticated và authorized request.

### Chụp bộ bằng chứng tối thiểu

| Trường | Cần ghi | Mục đích |
|---|---|---|
| Client request | method, path, Host, TLS scheme, thời gian | Phân biệt đúng route và HTTP method |
| Client response | status, WWW-Authenticate, Location, response ID | Xác định hình thái lỗi và redirect |
| Proxy | status gửi client, upstream status, upstream address | Biết lỗi phát tại proxy hay upstream |
| Tomcat | request có xuất hiện trong access log không; status nào | Xác định request đã đến container |
| Security component | rule/Valve/Filter/Authenticator nào deny | Đưa ra nguyên nhân có thể kiểm chứng |
| Principal/role | Đã authenticated chưa, có role/scope cần thiết không | Phân biệt thiếu danh tính với thiếu quyền |
| Deploy/config | phiên bản WAR, Host/Context, proxy config, policy | Tránh nhầm cấu hình cũ và mới |

Không dùng giá trị Session ID/JSESSIONID, password, token hoặc toàn bộ Authorization header như trường bằng chứng trong ticket. Có thể lưu presence/absence của header, scheme và correlation ID đã được thiết kế không chứa secret.

## 4. Ranh giới CDN, WAF và reverse proxy

Ở các hệ thống production, một phần lớn 401/403 xuất hiện **trước khi request đến Tomcat**:

- CDN/WAF từ chối theo IP, geolocation, bot policy, rate limit, phương thức, URI, rule managed hoặc dấu hiệu request bất thường.
- API gateway xác thực JWT/API key hoặc quyết định scope.
- Nginx/Apache HTTP Server có Basic authentication, allow/deny, auth_request hoặc kiểm soát mạng.
- Ingress/service mesh thực hiện external authorization thông qua một service chính sách.

Một 403 của WAF không chứng minh Realm Tomcat đã xác nhận user rồi từ chối role. Một 401 của gateway không chứng minh HTTP session của ứng dụng đã hết hạn.

### Bằng chứng từ proxy và upstream

Khi proxy chuyển tiếp request, nên phân biệt **status gửi đến client** với **status nhận từ upstream**. Trong Nginx, các biến như status, upstream_status và upstream_addr có thể được đưa vào access log bằng cấu hình được quản trị phê duyệt.

Ví dụ hai tình huống minh họa:

~~~text
time=2026-11-28T09:10:00Z request_id=req-a status=403 upstream_status=- upstream_addr=-
time=2026-11-28T09:11:00Z request_id=req-b status=403 upstream_status=403 upstream_addr=10.0.1.12:8080
~~~

Trong dòng thứ nhất, proxy không ghi nhận upstream response cho request này; đó là dấu hiệu request có thể đã bị xử lý ở edge/proxy, nhưng vẫn cần đối chiếu rule và log thực tế. Trong dòng thứ hai, upstream đã trả 403 và proxy chuyển status đó ra client. Cần điều tra tiếp Tomcat/ứng dụng thay vì kết luận proxy tự chặn. Log format, retry, nhiều upstream và cách dùng upstream_status khác nhau theo cấu hình; đừng suy ra nguyên nhân chỉ từ một trường log.

### Kiểm tra sai Host hoặc route

Tomcat Engine có thể chọn virtual Host dựa trên tên host mà request mang đến, còn reverse proxy có thể rewrite path hoặc chọn sai upstream. Vì thế một request tưởng đang đến /orders/admin có thể thực sự vào ứng dụng/Context khác với chính sách khác.

Trong mạng quản trị cho phép, có thể thử trực tiếp backend HTTP và giữ đúng Host:

~~~bash
curl --silent --show-error --dump-header - \
  --output /dev/null \
  -H 'Host: app.example.com' \
  http://10.0.1.12:8080/orders/admin
~~~

Địa chỉ và host chỉ là ví dụ. Nếu backend dùng TLS, phải dùng tên host/SNI và chứng chỉ hợp lệ; không dùng thao tác bỏ xác minh TLS làm cách khắc phục. Nếu public bị 403 mà backend trực tiếp không bị, điều đó giúp thu hẹp tầng khác biệt nhưng **không tự kết luận proxy lỗi**: khi bypass proxy, request cũng có thể đổi IP, header, scheme hoặc authentication context.

### Remote IP và forwarded headers

Khi Tomcat sau proxy, địa chỉ TCP peer thường là IP của proxy. Nếu Valve giới hạn IP dựa vào remote address, phải hiểu có RemoteIpValve hay không, nó được đặt ở đâu và chỉ tin những proxy nào. Cấu hình Forwarded/X-Forwarded-For sai có thể khiến RemoteAddrValve từ chối tất cả user hoặc, tệ hơn, tin địa chỉ IP do client tự giả mạo.

Không thử “sửa” 403 bằng cách chấp nhận mọi X-Forwarded-For. Chỉ cấu hình internalProxies/trustedProxies theo topology thực tế, yêu cầu proxy làm sạch header do client gửi và hạn chế kết nối trực tiếp tới Tomcat backend.

## 5. Ranh giới Connector, Valve và Tomcat container security

### Connector không phải toàn bộ lớp xác thực

Connector/Coyote tiếp nhận HTTP/TLS và chuyển request vào Catalina. Các lỗi giao thức như HTTP request malformed, header quá lớn hoặc TLS handshake failure thường dẫn đến status khác (ví dụ 400/431), đóng kết nối hoặc lỗi transport; chúng **không mặc nhiên là 401/403 do application authorization**.

Các biện pháp client certificate tại Connector có thể từ chối trong TLS handshake trước khi có request HTTP. Nếu client nhận thông báo lỗi TLS thay vì status HTTP, cần chẩn đoán handshake, truststore, certificate chain, TLS termination trước, không đi tìm lỗi trong Servlet Filter.

### Valve có thể short-circuit trước Servlet

Một số Valve kiểm soát truy cập theo địa chỉ:

- RemoteAddrValve: biểu thức cho phép/từ chối địa chỉ IP.
- RemoteCIDRValve: quy tắc theo mạng CIDR.
- RemoteHostValve: quyết định theo tên remote host, nếu được cấu hình.
- Authenticator Valve: phối hợp cơ chế xác thực của Catalina với Realm và security constraints.

Valve có thể từ chối request mà **không gọi Valve tiếp theo**. Lúc đó Servlet Filter, controller hoặc logger ở tầng ứng dụng sẽ không được thực thi. Nếu Application log không có gì nhưng Tomcat access log có request 403, một Valve là một giả thuyết quan trọng, song vẫn cần kiểm tra các thành phần khác có thể dừng trước controller.

Ví dụ minh họa một allowlist đặt tại Host:

~~~xml
<Host name="app.example.com" appBase="webapps">
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="10.20.0.0/16,192.0.2.0/24" />
</Host>
~~~

Các mạng trên chỉ là placeholder. Đây là một **chính sách ở cấp Host**; nếu triển khai nguyên mẫu trong hệ thống public, phần lớn client có thể nhận 403. Phải chọn đúng phạm vi Engine/Host/Context, topology reverse proxy và danh sách địa chỉ được tin cậy.

Một số Valve hỗ trợ cấu hình status và logic từ chối riêng theo phiên bản. Đừng dựa vào giả định mọi custom Valve luôn trả 403: mã do Valve custom tạo có thể khác. Hãy đọc chính xác className, thuộc tính allow/deny, thứ tự trong Pipeline và log liên quan.

### Tomcat Authenticator, Realm và quyết định vai trò

Tomcat có thể thực hiện container-managed security dựa trên web.xml, các annotation Servlet Security, Authenticator Valve và Realm. Vai trò của từng phần:

| Thành phần | Trách nhiệm |
|---|---|
| Security constraint | Xác định URL và HTTP method nào cần xác thực hoặc role nào được phép |
| Login config | Chọn BASIC, DIGEST, FORM hoặc CLIENT-CERT theo phương án hỗ trợ |
| Authenticator | Xử lý challenge, login, session/principal theo cơ chế container |
| Realm | Kiểm tra danh tính và thông tin role/credential theo nguồn đã cấu hình |
| Authorization check | Xác định user có role mà constraint yêu cầu hay không |

Ví dụ cấu hình BASIC authentication cho đường dẫn /admin/* trong web.xml:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Operations area</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>operator</role-name>
    </auth-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Operations</realm-name>
</login-config>

<security-role>
    <role-name>operator</role-name>
</security-role>
~~~

Trong mô hình này:

1. Không gửi credentials hợp lệ cho /admin/* thường dẫn đến **401** kèm WWW-Authenticate: Basic.
2. User xác thực hợp lệ nhưng Realm không ánh xạ user vào role operator thường bị **403** khi truy cập tài nguyên yêu cầu role.
3. User có role operator được cho phép đi tiếp, nhưng Filter/controller vẫn có thể từ chối theo chính sách riêng.

Đây là ví dụ về **một cơ chế auth cụ thể**, không phải cam kết mọi ứng dụng Tomcat trả đúng cặp status này. Với FORM auth, request có thể được redirect đến login; với client certificate, có thể xuất hiện lỗi TLS; với framework auth, cơ chế ứng dụng có thể xử lý thay.

### Lỗi rất dễ gặp trong web.xml

- URL pattern không đúng Context path mong muốn: pattern trong web.xml tương đối với Context, không bao gồm context path.
- Giới hạn chỉ một HTTP method nhưng quên method khác: ràng buộc GET không tự động bảo vệ mọi POST/PUT/DELETE nếu không có constraint thích hợp.
- Tên role trong auth-constraint khác role mà Realm thực sự cấp, kể cả quy tắc case-sensitivity.
- Security constraint có **auth-constraint rỗng**: theo Servlet semantics đây là deny-all cho các request khớp, không phải “không cần role”.
- Thiếu auth-constraint là trạng thái khác: việc chỉ có web-resource-collection không nhất thiết yêu cầu một role cụ thể.
- Annotation và web.xml có thể tương tác theo quy tắc Servlet spec; không nên đoán dựa trên một phần cấu hình.

Khi ứng dụng dùng container-managed security, request.getUserPrincipal() và request.isUserInRole(...) giúp quan sát trạng thái container đã xác thực và role được ánh xạ. Nếu ứng dụng dùng bộ xác thực riêng chỉ đặt dữ liệu trong SecurityContext/framework, các API Servlet này có thể không phản ánh toàn bộ trạng thái đăng nhập của framework; cần kiểm tra đúng cơ chế auth hiện hữu.

## 6. Ranh giới Servlet Filter và security framework

Sau khi request vượt qua các Valve và được định tuyến vào Context/Wrapper, chuỗi Servlet Filter có thể thực hiện xác thực và phân quyền trước controller. Với framework như Spring Security, các thành phần tương đương có thể gồm:

- Authentication filter: đọc session/token, xác minh hoặc dựng security context.
- AuthenticationEntryPoint: quyết định response khi cần xác thực (thường 401 cho API hoặc redirect login cho browser).
- AccessDeniedHandler: xử lý yêu cầu đã có danh tính nhưng không đủ quyền (thường 403).
- CSRF filter: từ chối request thay đổi state với token không có/không hợp lệ; thường 403 theo mặc định của một số framework.
- CORS filter: xử lý Origin và OPTIONS preflight; request CORS không hợp lệ có thể bị chặn.

Các tên lớp và cơ chế chính xác khác theo phiên bản framework. **Không giả định cứ có Spring Security là HTTP 401 chỉ do JWT lỗi và 403 chỉ do thiếu role**: một Filter tùy chỉnh có thể trả status khác, endpoint có thể match chain khác, exception handler có thể biến đổi response.

### Một số tình huống minh họa

| Tình huống | Kết quả có thể thấy | Điểm cần điều tra |
|---|---|---|
| Không có Bearer token cho API protected | 401 với Bearer challenge | Token extraction, endpoint matcher, entry point |
| Bearer token hết hạn hoặc chữ ký không hợp lệ | 401 | Issuer, audience, clock skew, key rotation, validation log |
| Token hợp lệ nhưng thiếu scope | 403 | Scope/authority mapping, policy |
| Browser có session nhưng thiếu CSRF token khi POST | 403 | CSRF filter và flow token, không vội thêm role |
| GET thành công, OPTIONS nhận 401 | 401 trước khi request thật được gửi | Preflight có đi qua authentication chain, proxy có cho OPTIONS không |
| API gọi bằng browser báo CORS nhưng curl trả 200 | Browser chặn đọc response | Access-Control-Allow-Origin, credentials và preflight; không nhầm với server 403 |
| User đăng nhập nhưng endpoint admin bị từ chối | 403 hoặc status custom | Role/tenant/resource ownership |

Để phân tích Filter, nên có log/audit nội bộ chứa **filter chain đã match**, tên policy/decision và request ID. Không bật logging tiết lộ credentials/claims nhạy cảm. Đặc biệt không đưa JWT nguyên vẹn, Cookie hoặc CSRF token vào log chỉ để điều tra.

## 7. Session, cookie và SSO: vì sao user nói đã đăng nhập mà vẫn 401?

Một request được người dùng cảm nhận là “đã đăng nhập” vẫn có thể đến Tomcat **không mang session hợp lệ**. Các khả năng:

- Cookie JSESSIONID đã hết hạn hoặc session bị invalidate do timeout/logout/redeploy.
- Cookie mang thuộc tính Secure nhưng request đang đi qua HTTP ở phía browser; browser sẽ không gửi cookie qua HTTP.
- Cookie Path/Domain không khớp đường dẫn/host API; browser gửi cookie đến trang giao diện nhưng không gửi cho URL backend khác.
- SameSite không phù hợp với callback hoặc request cross-site trong luồng SSO.
- Có nhiều cookie trùng tên JSESSIONID nhưng khác Path/Domain; server nhìn thấy giá trị ngoài dự kiến.
- Load balancer đưa request sang node không có session, trong khi hệ thống chưa bật replication/shared store và không giữ sticky session phù hợp.
- Authentication token đã hết hạn, sai audience/issuer, hoặc IdP đã thu hồi; điều này khác với role bị thiếu.

Với Tomcat FORM authentication, triệu chứng thiếu session có thể là **302 trở lại trang login** chứ không phải 401. Với API dùng cookie/session và một Filter custom, triệu chứng có thể là JSON 401. Vì vậy không chẩn đoán chỉ bằng lời kể “đăng nhập rồi” hoặc chỉ nhìn status.

### Cách kiểm tra session mà không lộ giá trị

1. Trong DevTools, xem browser **có gửi Cookie** cho request gặp lỗi không (không chép nguyên ID).
2. Kiểm tra tên, Path, Domain, Secure, SameSite và thời hạn cookie.
3. Xác định đúng Context, virtual Host và instance nhận request.
4. Đối chiếu session timeout, logout/invalidation event và việc đổi session ID khi login.
5. Nếu cluster, kiểm tra sticky routing hoặc session replication trên các node.
6. Nếu SSO/OIDC, xem login redirect/callback, trạng thái xác thực của IdP và cách ứng dụng tạo phiên nội bộ.

**Đặc biệt:** một trang HTML hoặc frontend shell có thể được cache và vẫn hiển thị giao diện đã đăng nhập, dù API request phía sau hiện không còn session hợp lệ. Kiểm tra response của chính API gặp lỗi, không suy ra từ UI.

## 8. Role, scope và quyền trên từng tài nguyên: vì sao user hợp lệ vẫn 403?

Sau khi xác thực, authorization có thể kiểm tra nhiều tầng:

| Loại quyền | Ví dụ | Thành phần chịu trách nhiệm |
|---|---|---|
| Role của container | operator, admin | Realm và security-constraint |
| Authority/scope của framework | orders:read, orders:write | Security filter/method interceptor |
| Quyền theo object | Người dùng chỉ xem đơn hàng thuộc mình | Service/controller và lớp nghiệp vụ |
| Quyền theo tenant | User thuộc tenant A không xem dữ liệu tenant B | Policy ứng dụng/authorization service |
| Quyền theo mạng | Chỉ subnet quản trị gọi /admin | WAF/proxy/Valve |
| Quyền theo thiết bị/bối cảnh | Mọi thao tác nhạy cảm cần MFA mới | Identity gateway, framework hoặc ứng dụng |

Sửa 403 bằng cách thêm tất cả role cho user hoặc tắt constraint là nguy hiểm. Cần kiểm tra **quyền kỳ vọng**, quyền thực tế, policy cụ thể đã match và khả năng thay đổi cấu hình gần đây.

### Ví dụ phân biệt quyền container và quyền nghiệp vụ

Giả sử một Servlet yêu cầu role operator, nhưng bên trong còn kiểm tra ownership:

~~~java
if (!request.isUserInRole("operator")) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}

if (!orderService.canAccess(request.getUserPrincipal(), orderId)) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}

orderService.renderOrder(orderId, response);
~~~

Đây là ví dụ rút gọn, không phải mã hoàn chỉnh để sử dụng trực tiếp. Một request có thể vượt qua role operator nhưng vẫn bị 403 vì orderId thuộc tài khoản/tenant khác. Ngược lại, lỗi 403 xảy ra **trước** khi controller chạy không thể do dòng kiểm tra canAccess ở controller đó.

Nếu framework không đồng bộ principal vào HttpServletRequest, phải dùng API lấy danh tính của framework thay vì mặc định getUserPrincipal() luôn hợp lệ. Khi truy cập tài nguyên đa tenant, tuyệt đối không dựa vào ID trong URL là bằng chứng sở hữu; quyền cần được kiểm tra bằng dữ liệu phía server.

## 9. HTTP method, CSRF và CORS: cùng URL nhưng không cùng lỗi

Một lỗi phổ biến là GET /orders/123 hoạt động nhưng POST /orders/123 trả 403. Đây không nhất thiết là lỗi role:

- CSRF Filter thường áp dụng kiểm tra token cho phương thức có thể thay đổi trạng thái; GET có thể không cần token nhưng POST bị từ chối.
- Security constraint được cấu hình theo HTTP method có thể bảo vệ các method khác nhau.
- API gateway có allowlist method và trả status trước khi vào Tomcat.
- Controller/service chỉ cho phép một số hành động theo resource state, ví dụ order đã khóa không được sửa.

### Phân biệt CORS và 403 thật

Browser gửi **preflight OPTIONS** trước request cross-origin trong một số trường hợp. Nếu OPTIONS bị yêu cầu đăng nhập hoặc bị proxy/Filter từ chối, browser có thể báo lỗi CORS và không gửi POST/PUT thực tế.

Khi điều tra:

1. Xem Network có OPTIONS trước request thật không.
2. Xem status **của OPTIONS riêng** và các header Access-Control-Allow-Origin, Access-Control-Allow-Methods, Access-Control-Allow-Headers.
3. Kiểm tra preflight có được xử lý bởi proxy/CorsFilter trước các chính sách authentication không.
4. Đối với cross-origin có credentials, không dùng Access-Control-Allow-Origin: * cùng Access-Control-Allow-Credentials: true.
5. Nếu request thật đã được gửi và trả 403, tiếp tục điều tra authorization/CSRF theo request thật.

CORS là một cơ chế kiểm soát khả năng đọc response của browser; nó **không phải cơ chế xác thực**. Cho phép mọi Origin nhằm “sửa 403” có thể tạo lỗ hổng rò rỉ dữ liệu, nhất là khi kết hợp credentials.

### HTTP transport guarantee

Security constraint có thể yêu cầu CONFIDENTIAL để bắt buộc HTTPS. Nếu request đến Connector HTTP, Tomcat có thể redirect sang cổng HTTPS qua redirectPort khi cấu hình hợp lệ; nếu không thể thực hiện yêu cầu bảo mật, nó có thể từ chối bằng 403 theo trường hợp và phiên bản. Trong trường hợp này, nguyên nhân không phải user thiếu role mà là **transport không đáp ứng chính sách**.

Khi TLS kết thúc tại reverse proxy, cần xác định Tomcat có nhận biết request gốc là HTTPS thông qua proxy configuration/trusted forwarded headers hay không. Không tự động tin X-Forwarded-Proto từ client ngoài mạng proxy.

## 10. Error page và exception handler có thể che dấu nguồn sinh status

Tomcat có thể dispatch đến một error page được cấu hình khi thành phần trước đó gọi sendError hoặc xảy ra lỗi. Ví dụ:

~~~xml
<error-page>
    <error-code>403</error-code>
    <location>/errors/forbidden</location>
</error-page>
~~~

Trong trường hợp này, response body có thể là HTML mang giao diện ứng dụng ngay cả khi 403 do Authenticator Valve hoặc constraint gây ra trước controller nghiệp vụ. Một exception handler của framework cũng có thể biến AccessDeniedException thành JSON 403.

Các điểm cần xác minh:

- Thành phần nào **đặt status đầu tiên** và vì sao?
- Có error dispatch sau khi status được tạo hay không?
- Body lỗi được Tomcat, error-page, framework hay reverse proxy thay thế?
- Trên Filter, dispatcher type của request có là REQUEST hay ERROR? Filter mapping nào được áp dụng?
- Proxy có intercept error, rewrite status hoặc thay body không?

**Không dùng hình thức trang 403 làm bằng chứng kết luận.** Một error page với logo ứng dụng không chứng minh controller đã chạy; một trang lỗi mặc định Tomcat cũng không chứng minh authorization nằm tại Container, bởi ứng dụng có thể gọi response.sendError(403).

## 11. Thiết lập khả năng quan sát ở đúng ranh giới

Nên có correlation ID duy nhất cho một request và đưa nó qua các lớp:

~~~text
Client
  -> Edge request ID
  -> Proxy request ID / upstream node
  -> Tomcat access log
  -> Authenticator/Filter security event
  -> Application audit event
  -> Downstream trace (nếu có)
~~~

Nếu client tự gửi X-Request-ID, proxy cần validate/ghi đè hoặc phân biệt nguồn để tránh giả mạo/đè log correlation. Correlation ID cũng không được trở thành bearer token hoặc tiết lộ thông tin người dùng.

### AccessLogValve của Tomcat

Ví dụ khai báo tại Host để ghi các thông tin vừa đủ cho điều tra:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%t %a &quot;%r&quot; %s %D %{X-Request-ID}i" />
~~~

Một số trường trong pattern:

- %a: địa chỉ remote theo request/Valve đang được áp dụng (cần chú ý RemoteIpValve).
- %r: request line gồm method và URL; query string có thể chứa dữ liệu nhạy cảm.
- %s: HTTP status cuối cùng được ghi bởi Valve.
- %D: thời gian xử lý request theo millisecond trong Tomcat AccessLogValve.
- %{X-Request-ID}i: header correlation ID do proxy/ứng dụng truyền.

Nếu URL chứa token trong query string, cần loại bỏ/mask khi thiết kế log; cấu hình minh họa trên không tự lọc secret. Không ghi nguyên Cookie, Authorization, password hay access token. Cũng cần xem request có đến được điểm gắn AccessLogValve hay không: nếu một Valve **trước** AccessLogValve short-circuit, AccessLogValve ở phía sau có thể không quan sát request đó.

### Security audit event an toàn

Một audit event hữu ích cho lỗi có quyền thường gồm:

~~~text
timestamp=2026-11-28T09:12:00Z
request_id=req-47f62c
component=application-authz
decision=DENY
reason=missing_scope
required_scope=orders:write
principal_ref=user-opaque-id
http_status=403
~~~

Không ghi token nguyên bản, JSESSIONID, mật khẩu, bí mật chính sách hay thông tin nhạy cảm của user. Chỉ log dữ liệu đủ để xác định policy và trace. Không nên gửi thông điệp chi tiết như toàn bộ role/scope nội bộ ra response public, vì có thể làm lộ mô hình phân quyền.

### Mức độ tin cậy của từng nguồn

| Bằng chứng | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Browser thấy 403 | Request/response liên quan đã bị từ chối ở đường client | Tomcat hay proxy là nguồn |
| Proxy log status=403, upstream trống | Proxy chưa ghi nhận upstream response | Rule nào đã deny, hoặc mọi backend đều không liên quan |
| Proxy log upstream_status=403 | Upstream trả status 403 cho proxy | Authenticator, Filter hay controller đã deny |
| Tomcat access log status=403 | Tomcat quan sát request và phản hồi 403 | Controller đã được gọi |
| Authenticator log từ chối | Container auth là ứng viên trực tiếp cho quyết định | Mọi request 403 đều do Authenticator |
| Filter security event DENY | Security filter đã đánh giá và deny | Lý do phía framework nếu thiếu reason |
| Controller audit event DENY | Quyền nghiệp vụ của controller/service đã deny | Có policy khác từ proxy hay không |

**Đừng chỉ nhìn Server header**, vì proxy có thể thay đổi hoặc cố tình xóa nó. Tương tự, thời gian xử lý thấp, body JSON/HTML hay một header do tổ chức đặt không phải bằng chứng pháp lý cho nguồn response.

## 12. Cây quyết định khoanh vùng 401/403

~~~mermaid
flowchart TD
    A["Client báo lỗi"] --> B{"Có HTTP response thực không?"}
    B -->|Không| TLS["Kiểm tra TLS, mTLS, DNS, network"]
    B -->|Có| C["Lưu status, method, Host, path, request ID"]
    C --> D{"Proxy log có upstream response?"}
    D -->|Không| E["Điều tra CDN/WAF/ingress policy"]
    D -->|Có| F{"Tomcat có log request tương ứng?"}
    F -->|Không| G["Kiểm tra upstream khác, route, log gap"]
    F -->|Có| H{"Security Filter/controller có chạy?"}
    H -->|Không| I["Kiểm tra Valve, Authenticator, constraint"]
    H -->|Có| J["Kiểm tra AuthenticationEntryPoint, CSRF, role, policy"]
    I --> K["Xác định rule và đối chiếu principal/role"]
    J --> K
    K --> L["Sửa đúng tầng; kiểm thử mọi trạng thái"]
~~~

Cây này là **quy trình chẩn đoán thực hành**, không phải chứng minh toán học. Có thể thiếu log do sampling, sai thời gian, retention hoặc access logging tắt; vì vậy không đồng nhất “không có log” với “request chắc chắn không đến”. Khi không đủ bằng chứng, cần bổ sung tracing/metrics có kiểm soát trước khi thay chính sách.

### Đặt câu hỏi theo loại status

**Nếu 401:**

1. Thành phần nào đưa ra challenge và dùng scheme nào?
2. Request có credentials hoặc session phù hợp không?
3. Credential không có, hết hạn, sai chữ ký, sai audience/issuer hay chưa đến đúng backend?
4. Có redirect/callback/response từ IdP bị thất bại trước khi đến tài nguyên đích không?
5. Nếu lẽ ra 403, có lỗi mapping authentication/authorization tại framework không?

**Nếu 403:**

1. Có phải WAF/Valve/IP allowlist từ chối trước xác thực?
2. User đã authenticated trong hệ thống đang ra quyết định chưa?
3. Quyền yêu cầu là role container, scope token, tenant hay quyền từng object?
4. Request có phải POST/PUT/DELETE bị CSRF Filter chặn, hay OPTIONS preflight bị từ chối?
5. Security constraint có empty auth-constraint, sai method hoặc transport-guarantee không?
6. Đây là quyết định DENY đúng chính sách hay do deployment/config mới tạo ra sai lệch?

## 13. Ma trận kiểm thử tối thiểu

Thay vì chỉ thử bằng tài khoản admin, hãy xây một ma trận trên môi trường thử nghiệm có quyền:

| Người gọi | GET tài nguyên công khai | GET tài nguyên đăng nhập | GET tài nguyên yêu cầu role | POST thay đổi dữ liệu |
|---|---|---|---|---|
| Anonymous | Thành công nếu public | Challenge hoặc redirect login | Challenge hoặc redirect tùy auth | Không được tạo thay đổi trái phép |
| Authenticated nhưng không đủ role | Thành công | Thành công trong phạm vi cho phép | 403 hoặc policy từ chối tương đương | Đúng quyền + CSRF |
| Authenticated có role phù hợp | Thành công | Thành công | Thành công nếu object policy cho phép | Đúng quyền, CSRF và validation |
| Token/cookie hết hạn hoặc giả mạo | Không ảnh hưởng tài nguyên public trừ policy khác | 401/redirect/deny theo stack | Không được coi đã authenticated | Không được thay đổi dữ liệu |
| User đúng role nhưng khác tenant | Thành công | Theo quyền | 403/404 nếu tài nguyên sai tenant theo policy | Không được thao tác dữ liệu tenant khác |

Kết quả cụ thể phải được **định nghĩa theo hợp đồng của API**, không dựa trên bảng như status bắt buộc cho mọi framework. Điều không thể thay đổi là các ca thiếu quyền không được truy cập tài nguyên bảo vệ.

Nên chạy ma trận qua hai đường:

- **Public path**: browser/API client → proxy/WAF → Tomcat; xác minh policy tổng thể.
- **Backend path**: từ mạng quản trị đến đúng Tomcat instance/Host; cô lập phần proxy/WAF.

Với cluster, lặp lại trên từng node đang nhận traffic. Chú ý cùng user nhưng session hết hạn/sticky routing khác nhau có thể cho kết quả khác. Không dùng bypass proxy như một cách công khai endpoint quản trị; thử trực tiếp backend chỉ ở môi trường quản trị được phép.

## 14. Tình huống 1: chưa đăng nhập nhận 401, đăng nhập xong lại nhận 403

Một API quản trị sử dụng Tomcat BASIC authentication. Người vận hành ghi nhận:

~~~text
GET /orders/admin/report, anonymous
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Operations"

GET /orders/admin/report, valid operator-less user
HTTP/1.1 403 Forbidden
~~~

**Diễn giải đúng:** 401 đầu tiên là challenge yêu cầu xác thực. 403 thứ hai cho thấy thông tin đăng nhập được chấp nhận nhưng quyền theo constraint có thể không đủ. Cần kiểm tra:

1. Security constraint cho đường dẫn và HTTP method nào?
2. Realm có xác thực đúng user và trả về role nào?
3. auth-constraint yêu cầu role operator hay role khác?
4. Có role mapping từ ứng dụng hoặc framework làm thay đổi quyết định không?
5. Có 403 bổ sung từ controller/Filter sau khi container cho qua không?

Khắc phục đúng có thể là sửa **mapping user–role** theo chính sách được phê duyệt hoặc điều chỉnh constraint sai, không phải chuyển mọi user thành admin. Nếu role đang thiếu do đồng bộ identity provider, hãy sửa nguồn quyền/claim mapping, không gán quyền tùy tiện ở Tomcat để qua bài test.

## 15. Tình huống 2: 403 xuất hiện ngay sau khi đưa ứng dụng sau reverse proxy

Trước thay đổi, người dùng nội bộ truy cập trực tiếp Tomcat thành công. Sau khi thêm reverse proxy, mọi request đến /admin đều nhận 403; controller không ghi log.

### Giả thuyết cần kiểm chứng

- RemoteAddrValve ở Host/Context chỉ cho phép một dải IP mà Tomcat không còn nhìn thấy.
- Proxy/WAF mới có allowlist khác và trả 403 trước khi forward.
- RemoteIpValve được cấu hình sai, khiến địa chỉ client bị nhận diện không đúng.
- Reverse proxy đổi Host/path, khiến request vào một Context có policy khác.

### Thứ tự điều tra

1. Từ proxy access log, kiểm tra có upstream status và upstream address không.
2. Nếu proxy có upstream, đối chiếu Tomcat access log và IP remote được Tomcat nhìn thấy.
3. Kiểm tra thứ tự RemoteIpValve và RemoteAddrValve/RemoteCIDRValve trong Pipeline.
4. Xem proxy có làm sạch forwarded headers và chỉ những proxy nào được Tomcat tin.
5. Kiểm tra Host header mà proxy truyền đến Tomcat, cùng context mapping thực tế.
6. Chỉnh đúng allowlist, proxy trust và topology; kiểm thử request từ cả mạng cho phép và mạng bị cấm.

**Không dùng allow=".*" hoặc tắt Valve ở production** chỉ để thấy 200: điều này có thể xóa lớp hạn chế truy cập quan trọng. Nếu cần xác minh giả thuyết, dùng môi trường test hoặc thay đổi phạm vi nhỏ được kiểm soát cùng phương án rollback.

## 16. Tình huống 3: POST trả 403 nhưng GET cùng đường dẫn thành công

Một client gọi GET /orders/profile thành công nhưng POST /orders/profile luôn 403 khi gửi bằng AJAX từ browser.

Các khả năng theo mức ưu tiên:

- CSRF token không được gửi hoặc sai sau khi session ID được thay ở login.
- Preflight OPTIONS thất bại; POST thực tế **chưa từng được gửi**.
- Token/session cookie không đi theo request cross-site do SameSite/Secure/CORS credentials.
- POST bị chặn bởi proxy hoặc security constraint/method security.
- Ứng dụng cho xem profile nhưng không cho sửa hoặc user không còn quyền write.

Quan sát bằng Network timeline: nếu chỉ có OPTIONS 401/403, hãy điều tra preflight và routing trước. Nếu POST đã đến Tomcat và Filter log cho thấy MissingCsrfToken/InvalidCsrfToken, hãy khôi phục đúng luồng cấp/truyền token. Nếu controller chạy và service từ chối theo quyền update, tập trung vào policy nghiệp vụ.

Không “giải quyết” bằng cách tắt CSRF trên toàn hệ thống hoặc cho phép tất cả origins. API thuần Bearer token không dựa cookie có thể có mô hình CSRF khác ứng dụng dùng session cookie, nhưng quyết định phải dựa trên threat model và cơ chế authentication thật.

## 17. Tình huống 4: 401 ngẫu nhiên sau rolling deployment

Hai node Tomcat đang nhận traffic. Node A vừa được deploy mới, node B còn phiên bản cũ. Browser đăng nhập thành công qua A, sau đó request API được gửi sang B và nhận 401.

Các khả năng cần loại trừ:

- Session được lưu local và không có sticky routing/replication; B không biết session tạo tại A.
- Cookie Path/Domain khác giữa hai phiên bản ứng dụng.
- Key dùng xác thực token khác nhau giữa các node; token hợp lệ ở A nhưng bị B từ chối.
- Node B chạy cấu hình Realm hoặc security filter khác so với A.
- Parallel deployment có Context version cũ còn giữ session; proxy route khác với kỳ vọng.

Để chẩn đoán, so sánh instance ID, build ID, context version, kết quả xác thực cùng một test account (không ghi raw ID/token) và request tracing theo từng upstream. Nếu dùng shared session store, kiểm tra quyền truy cập, serialization và tính nhất quán key. Đừng tăng session timeout hoặc bỏ kiểm tra token signature như cách khắc phục mặc định.

Khi rollout, kiểm tra đúng build/config trên tất cả backend và thực hiện canary với cả login, logout, session renewal, POST có CSRF và chuyển node. “Health endpoint 200” không chứng minh authentication behavior của từng node giống nhau.

## 18. Tình huống 5: WAF trả 403, backend không nhận request

Sau khi bật một rule WAF mới, một số request API hợp lệ bị trả 403. Proxy/Tomcat access log không thấy request ID tương ứng, còn log của WAF có rule action=block.

Đây là bằng chứng mạnh rằng WAF đã ra quyết định trước backend. Quy trình xử lý:

1. Kiểm tra rule ID, loại request, lý do rule match và ngưỡng/bối cảnh kích hoạt.
2. Đối chiếu vài request hợp lệ bị chặn và request độc hại mà rule có mục đích chặn.
3. Nếu false positive, chỉnh rule có phạm vi hẹp hoặc áp dụng exception cụ thể theo đường dẫn/method với phê duyệt của bộ phận bảo mật.
4. Kiểm tra lại cả traffic hợp lệ lẫn thử nghiệm negative để tránh mở lỗ hổng.
5. Ghi nhận thay đổi chính sách cùng request IDs và kết quả sau điều chỉnh.

Không loại trừ hoàn toàn khả năng backend gặp vấn đề khác chỉ vì thấy WAF 403 ở một request; hãy phân biệt từng request theo ID. Một endpoint có thể đồng thời bị WAF block và bị application authorization deny trong những hoàn cảnh khác nhau.

## 19. Nguyên tắc khắc phục an toàn trong production

Điều tra lỗi quyền không chỉ nhằm đưa request trở lại 200; cần đưa hệ thống về **đúng hành vi bảo mật được thiết kế**.

| Sai lầm khi chữa cháy | Vì sao nguy hiểm | Cách tiếp cận đúng |
|---|---|---|
| Xóa auth-constraint để hết 403 | Có thể cho phép anonymous vào tài nguyên nhạy cảm | Xác minh role/constraint và sửa mapping được phê duyệt |
| Cấp role admin cho mọi user gặp lỗi | Tăng quyền quá mức | Sửa claim/role mapping, dữ liệu quyền hoặc policy cần thiết |
| Cho phép tất cả địa chỉ IP trong Valve/WAF | Bỏ mạng bảo vệ admin endpoint | Sửa allowlist đúng topology và trusted proxy |
| Tắt CSRF toàn bộ ứng dụng | Mở rủi ro request giả mạo trong ứng dụng dùng cookie | Sửa token lifecycle, form/AJAX integration |
| Bỏ qua xác thực TLS hoặc token signature | Có thể chấp nhận danh tính giả mạo | Sửa certificate chain, key rotation, issuer/audience/clock |
| Tắt log để tránh thấy 401/403 | Mất khả năng điều tra và giám sát tấn công | Giữ audit đủ dùng, mask dữ liệu nhạy cảm |
| Trả 200 với body báo lỗi thay 401/403 | Làm sai contract HTTP, client/proxy khó hiểu | Giữ status đúng, thống nhất error schema |
| Dùng cùng một cache policy cho mọi response | Có thể cache dữ liệu riêng tư hoặc lỗi auth | Đặt no-store phù hợp cho response nhạy cảm, kiểm tra CDN |

### Trong một incident

1. Xác định mức độ ảnh hưởng: chỉ một user, nhóm role, tenant, subnet hay tất cả traffic.
2. Phân loại deny là **đúng chính sách** hay lỗi sau một thay đổi.
3. Đóng băng bằng chứng tối thiểu: request IDs, phiên bản config, log deny, thời điểm deploy, upstream mapping.
4. Thực hiện rollback cấu hình/phiên bản nếu thay đổi vừa triển khai là nguyên nhân và rollback đáp ứng yêu cầu bảo mật.
5. Nếu cần hotfix, giới hạn phạm vi và có người phê duyệt chính sách truy cập.
6. Kiểm thử các tình huống hợp lệ và bất hợp lệ ở mỗi tầng; không chỉ một ca happy path.
7. Theo dõi tỷ lệ 401/403 theo route, rule, node, role và client type sau sửa; giữ quyền riêng tư trong metrics.
8. Ghi nguyên nhân gốc và tạo regression test để ngăn lặp lại.

### Các câu hỏi bắt buộc trước khi kết luận

- Có chắc request thực sự vào Tomcat đang được chẩn đoán không?
- Status là phản hồi gốc hay đã bị proxy/framework chuyển đổi?
- Đó là thiếu **identity**, thiếu **permission** hay một policy ngoài danh tính (IP, CSRF, TLS, WAF)?
- Có bằng chứng xác định rule/security component nào ra quyết định không?
- Cách sửa đã chứng minh user hợp lệ được phép, user thiếu quyền vẫn bị chặn chưa?

## 20. Checklist chẩn đoán 401/403

1. Lấy request tái hiện kèm timestamp UTC, method, Host, URL và request ID.
2. Ghi status, WWW-Authenticate, Location, response headers và redirect chain.
3. Kiểm tra browser có gửi cookie/token hay không nhưng không lưu credential thật.
4. Đối chiếu access log và rule/action log của CDN/WAF.
5. Đối chiếu status/upstream_status/upstream_addr của reverse proxy.
6. Xác nhận Tomcat nào nhận request, Connector/Host/Context path nào được chọn.
7. Kiểm tra các Valve có thể từ chối trước ứng dụng và việc cấu hình trusted proxies.
8. Nếu dùng container-managed auth, xác minh Authenticator, Realm, security-constraint và role mapping.
9. Nếu dùng framework, xác minh Filter chain, authentication entry point, access denied handler và CSRF/CORS.
10. Phân biệt HTTP method, preflight OPTIONS và transport-guarantee HTTPS.
11. Với user đã đăng nhập, kiểm tra session validity, cookie Path/Domain/SameSite/Secure, sticky session và token claims.
12. Nếu controller được gọi, kiểm tra policy nghiệp vụ như quyền sở hữu tài nguyên hoặc tenant.
13. Nếu có downstream, trace status và quyết định mapping của ứng dụng.
14. Xác minh error page không che nguồn lỗi; kiểm tra status gốc trong log.
15. Kiểm thử cả anonymous, authenticated insufficient-role và authenticated authorized request qua public path và backend path.
16. Chỉ thay cấu hình theo nguyên nhân đã xác định, đánh giá ảnh hưởng bảo mật rồi đo lại.

## 21. Tài liệu tham khảo

- HTTP Semantics — RFC 9110, 401 Unauthorized và 403 Forbidden: https://www.rfc-editor.org/rfc/rfc9110
- OAuth 2.0 Bearer Token Usage — RFC 6750 (invalid_token và insufficient_scope): https://www.rfc-editor.org/rfc/rfc6750
- Apache Tomcat 10.1 — Realm Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html
- Apache Tomcat 10.1 — Valve Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat 10.1 — Access Log Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP Authentication Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html

Khi làm việc với Tomcat 9, 10.1 hoặc 11, cần kiểm tra đúng tài liệu nhánh/phiên bản và các cấu hình thực tế. Tomcat 9 sử dụng namespace javax.servlet; Tomcat 10+ dùng jakarta.servlet. Chính sách của một framework Spring Security, một WAF hoặc một API gateway cần được đối chiếu với tài liệu và phiên bản riêng của thành phần đó, không suy ra từ tài liệu Tomcat.

## Kết luận

**401** thường cho biết request chưa xác thực hợp lệ; **403** cho biết request bị từ chối theo chính sách, nhưng không nhất thiết người dùng đã được xác thực. Điều khó nhất trong vận hành Tomcat không phải nhận diện hai mã HTTP mà là xác định **ai thực sự ra quyết định** trên đường đi từ browser, CDN/WAF và proxy đến Connector, Valve, Authenticator/Realm, Filter và Servlet/controller. Hãy thu thập request ID, challenge, proxy upstream status, Tomcat access log và security audit event để khoanh vùng, sau đó sửa đúng ranh giới chịu trách nhiệm. Một bản sửa chỉ được xem là hoàn tất khi request hợp lệ hoạt động như mong đợi **và các request thiếu quyền vẫn bị chặn**.
