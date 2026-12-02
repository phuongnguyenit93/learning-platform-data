# Reverse proxy hoặc API gateway trước ứng dụng

Đặt reverse proxy hoặc API gateway trước ứng dụng có thể giúp tập trung TLS, định tuyến, xác thực và một phần kiểm soát truy cập. Tuy nhiên, chỉ thêm một proxy vào đường mạng không tự khiến ứng dụng được bảo vệ bằng Keycloak. Cần xác định rõ proxy thực hiện việc gì, danh tính được truyền đến backend như thế nào và backend tin kết quả đó trên cơ sở nào.

Bài học dùng hệ thống có `portal.example.org`, một gateway và ứng dụng nội bộ `learning-app`. Keycloak phục vụ realm `platform-prod` tại `identity.example.org`. Các nguyên tắc áp dụng cho nhiều nền tảng và ngôn ngữ, không phụ thuộc Java hoặc Spring.

## 1. Chọn vai trò của proxy trước khi cấu hình

Có ba mô hình phổ biến cần phân biệt:

| Mô hình | Vai trò của proxy/gateway | Vai trò xác thực của ứng dụng |
|---|---|---|
| Proxy định tuyến | Kết thúc TLS, chuyển request, cân bằng tải | Ứng dụng tự tích hợp OIDC hoặc tự kiểm tra token |
| Gateway đăng nhập OIDC | Là OIDC client, đăng nhập người dùng và quản lý session | Ứng dụng nhận danh tính theo hợp đồng tin cậy hoặc cơ chế token đã thiết kế |
| Gateway bảo vệ API bearer | Xác minh access token, kiểm tra các điều kiện ở lớp gateway | API tiếp tục thực thi kiểm soát được phân công, nhất là quyền cấp đối tượng |

Một sản phẩm có thể hỗ trợ nhiều vai trò, nhưng mỗi route cần có hành vi rõ ràng. Không gọi mọi cấu hình `reverse_proxy` là “đã có SSO”.

Cũng cần tách hai vị trí: proxy trước ứng dụng và proxy trước Keycloak. Chúng có thể cùng hạ tầng, nhưng cấu hình forwarded headers của Keycloak không thay thế tích hợp xác thực cho `learning-app`.

## 2. Mô hình gateway làm OIDC client

Mô hình này hữu ích khi cần đặt một lớp đăng nhập trước ứng dụng web, đặc biệt với ứng dụng có khả năng tin một giao diện danh tính từ proxy được kiểm soát.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant G as Gateway / OIDC client
    participant K as Keycloak
    participant A as learning-app
    B->>G: Mở trang được bảo vệ
    G-->>B: Điều hướng đến Keycloak
    B->>K: Đăng nhập hoặc dùng SSO
    K-->>B: Điều hướng về callback của gateway với code
    B->>G: Callback
    G->>K: Đổi code, xác thực client và kiểm tra giao dịch
    K-->>G: Token theo cấu hình
    G-->>B: Session cookie của gateway
    B->>G: Request tiếp theo kèm cookie
    G->>G: Kiểm tra session và chính sách truy cập
    G->>A: Request kèm ngữ cảnh danh tính đáng tin
    A->>A: Kiểm tra quyền và xử lý nghiệp vụ
    A-->>B: Kết quả qua gateway
```

Gateway là thành phần phía máy chủ nên có thể giữ client credential trong phạm vi được bảo vệ. Khi dùng confidential client, credential vẫn cần được quản lý và luân chuyển; PKCE có thể bổ sung ràng buộc bước đổi code theo tích hợp. Browser chỉ nhận session cookie phù hợp, không cần nhận client secret của gateway.

### 2.1. Client Keycloak của gateway

Một cấu hình mục tiêu có thể gồm:

```text
Client ID: portal-gateway
Issuer: https://identity.example.org/realms/platform-prod
Flow: Authorization Code
Callback: https://portal.example.org/oidc/callback
Client authentication: theo phương thức backend được chọn
PKCE: S256 theo khả năng và chính sách tích hợp
Post logout redirect: đích đã đăng ký của portal
```

Đây là hợp đồng thiết kế, không phải file cấu hình dùng nguyên trạng cho một sản phẩm gateway cụ thể. Đối chiếu phiên bản gateway, thư viện OIDC và Keycloak khi triển khai.

Redirect URI phải là callback gateway thật sự phục vụ. Không đăng ký một wildcard rộng để che lỗi callback. `state`, `nonce`, code và PKCE phải được xử lý bởi tích hợp đúng giao thức; gateway cũng cần xác minh issuer và các điều kiện token phù hợp.

Một số sản phẩm hỗ trợ trực tiếp Keycloak/OIDC; sản phẩm khác cần dịch vụ xác thực phụ trợ. Ví dụ [OAuth2 Proxy](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/) có các cấu hình OIDC và session, còn cơ chế gắn vào proxy phụ thuộc topology triển khai.

### 2.2. Session của gateway khác SSO session Keycloak

Cookie gateway biểu diễn phiên giữa trình duyệt và gateway. Cookie Keycloak phục vụ SSO tại nhà cung cấp danh tính. Xóa một cookie không mặc định kết thúc mọi session còn lại.

Nếu gateway giữ token trong session store phía máy chủ, cần bảo vệ store đó và giới hạn truy cập. Nếu dùng cookie chứa trạng thái đã ký hoặc mã hóa, phải hiểu đúng nội dung cookie, kích thước, thời hạn và cơ chế đổi khóa. Không giả định mọi gateway đều giữ token ở cùng một nơi.

Cookie phiên cần thuộc tính `Secure`, `HttpOnly`, phạm vi domain/path phù hợp và `SameSite` tương thích với luồng đăng nhập. `SameSite` không thay thế toàn bộ phòng vệ CSRF cho chức năng ghi dữ liệu được xác thực bằng cookie.

## 3. Mô hình gateway xác minh bearer token cho API

Với API nhận access token, gateway có thể kiểm tra token mà không khởi tạo đăng nhập trình duyệt cho mỗi request.

```text
Client có access token
    -> Gateway xác minh issuer, audience, chữ ký và thời hạn
    -> Gateway áp dụng kiểm soát truy cập được phân công
    -> API kiểm tra tài nguyên, tenant và nghiệp vụ
```

Gateway có thể xác minh JWT qua JWKS hoặc dùng introspection theo cơ chế được hỗ trợ. Cần biết rõ cache, giới hạn độ mới và hành vi khi không tải được khóa hoặc không gọi được phụ thuộc.

Đăng nhập thành công tại gateway không tự bảo đảm token phù hợp với mọi API phía sau. Nếu chuyển access token đến `learning-api`, token phải có audience và quyền đúng cho API đó. Không lấy ID Token dùng cho gateway làm access token của API chỉ vì nó có thông tin người dùng.

Với request API, thiếu hoặc sai token thường cần một phản hồi lỗi có cấu trúc, chẳng hạn `401`, để client xử lý. Không mặc định chuyển mọi request API sang trang đăng nhập HTML. Request đã xác thực nhưng không đủ quyền cần được phân biệt với lỗi xác thực, thường bằng `403` theo hợp đồng.

Nếu cùng một domain phục vụ cả trang web và API, hãy định nghĩa rõ route nào dùng browser session và route nào dùng bearer token. Đặc biệt, không để một cookie tình cờ thay thế yêu cầu bearer trên endpoint mà kiến trúc dự kiến bảo vệ bằng token.

## 4. Hợp đồng danh tính giữa gateway và backend

Có hai hướng chính để ứng dụng nhận danh tính.

### 4.1. Chuyển token và để backend xác minh

Gateway chuyển access token phù hợp đến backend. Backend xác minh token và phân quyền theo hợp đồng API.

Cách này giữ bằng chứng mật mã tại backend, nhưng cần kiểm soát nơi token được chuyển tiếp. Không forward một bearer token đến mọi upstream tùy theo URL do caller chọn. Nếu gateway gọi nhiều dịch vụ, cần xác định token nào phù hợp với từng audience và mô hình ủy quyền.

Gateway và API cần thống nhất issuer, thuật toán, audience và cách xử lý key rotation. Khi hai lớp trả kết quả khác nhau, phải điều tra khác biệt cấu hình thay vì bỏ kiểm tra ở một lớp một cách tùy tiện.

### 4.2. Backend tin một assertion hoặc bộ header do gateway tạo

Với ứng dụng được thiết kế cho trusted proxy, gateway có thể chuyển danh tính qua một giao diện quy ước. Ví dụ minh họa:

```http
GET /courses HTTP/1.1
Host: learning-app.internal
X-Authenticated-Issuer: https://identity.example.org/realms/platform-prod
X-Authenticated-Subject: user-id-7c12
X-Authenticated-Client: portal-gateway
```

Các tên header trên do bài học quy ước, không phải chuẩn OIDC hoặc header mặc định của mọi gateway.

Một header thông thường không có chữ ký chỉ đáng tin trong ranh giới vận chuyển và nguồn gửi đã được bảo vệ. Backend phải biết request đến từ gateway được phép; chỉ thấy header có tên “Authenticated” chưa chứng minh điều gì.

Điều kiện tối thiểu của hợp đồng này gồm:

- Client bên ngoài không được giữ nguyên hoặc tự đặt những header danh tính mà backend sử dụng.
- Gateway loại hoặc ghi đè các giá trị đầu vào tương ứng rồi tạo lại từ ngữ cảnh đã xác thực.
- Backend chỉ nhận đường kết nối được phép từ gateway hoặc thành phần trung gian có cùng ràng buộc.
- Kênh gateway–backend có bảo vệ phù hợp; dùng xác thực giữa workload khi kiến trúc yêu cầu.
- Backend từ chối request thiếu hoặc mâu thuẫn danh tính, thay vì tự chuyển thành một người dùng mặc định.

RFC 9700 yêu cầu reverse proxy làm sạch những header liên quan đến bảo mật và bảo vệ đường giao tiếp đến ứng dụng; xem [TLS Terminating Reverse Proxies](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.13).

Nếu dùng assertion có chữ ký thay cho header trần, backend vẫn phải xác minh issuer nội bộ, audience, thời hạn, ràng buộc request hoặc các điều kiện cần thiết theo thiết kế. Việc tự tạo một JWT không tự làm hợp đồng giữa hai bên đầy đủ.

### 4.3. Chọn định danh ổn định

Ưu tiên cặp issuer và subject để nhận diện danh tính theo mô hình OIDC. Email hoặc display name có thể thay đổi và có thể không phù hợp làm khóa tài khoản duy nhất.

Nếu chuyển group hoặc role, cần schema, giới hạn kích thước và quy tắc phân quyền rõ ràng. Không để caller thêm một header `X-Roles: admin` rồi được backend ghép với role đáng tin.

Cũng cần quy tắc cho trường hợp request đồng thời có bearer token và header identity nhưng chúng chỉ hai chủ thể khác nhau. Mỗi route nên có một nguồn danh tính có thẩm quyền đã xác định, không tùy tiện chọn giá trị thuận tiện nhất.

## 5. Chặn đường đi vòng là một phần của xác thực

Giả sử gateway yêu cầu đăng nhập nhưng `learning-app` còn được public qua một load balancer khác. Nếu backend chỉ tin identity header, caller có thể gọi thẳng endpoint còn lại và tự tạo header.

Những đường đi cần rà gồm:

| Đường truy cập | Điều cần xác định |
|---|---|
| Domain công khai khác | Có cùng kiểm soát xác thực hay bị bỏ sót? |
| IP hoặc port trực tiếp của backend | Có được phép truy cập ngoài gateway không? |
| Ingress, NodePort hoặc service nội bộ | Workload khác có thể giả gateway không? |
| Admin/debug endpoint | Có bị route công khai hoặc dùng kiểm soát yếu hơn? |
| WebSocket, gRPC hoặc endpoint cũ | Có đi qua kiểm tra tương đương? |

“Chỉ ở mạng nội bộ” không tự đồng nghĩa mọi caller đều đáng tin. Một workload bị xâm nhập hoặc tenant khác trong cùng hạ tầng có thể trở thành nguồn request giả. Thiết kế có thể kết hợp ràng buộc mạng, danh tính workload và việc backend tự xác minh token tùy yêu cầu.

Nếu ứng dụng bắt buộc phải có đường gọi trực tiếp cho tác vụ nền, đường đó cần một cơ chế xác thực riêng, được phân quyền và audit. Không biến nó thành một ngoại lệ bỏ xác thực không giới hạn.

## 6. Xác thực ở gateway không thay quyền nghiệp vụ tại ứng dụng

Gateway thường biết method, path, danh tính và một phần claim. Nó có thể chặn một nhóm route hoặc yêu cầu một permission mức thô.

Ứng dụng mới có thể biết đầy đủ tài liệu thuộc tenant nào, hóa đơn còn được sửa không hoặc bản ghi có thuộc người dùng không. Vì vậy cần phân công rõ:

| Kiểm soát | Nơi thường có đủ thông tin |
|---|---|
| Token có issuer và audience phù hợp | Gateway/API theo thiết kế |
| Người dùng được vào khu vực quản trị | Gateway hoặc lớp ứng dụng đã được giao trách nhiệm |
| Được xem đúng khóa học của tenant này | Ứng dụng hoặc điểm thực thi có dữ liệu cấp đối tượng |
| Được duyệt một hóa đơn ở trạng thái hiện tại | Lớp nghiệp vụ gắn với dữ liệu hiện hành |

Nếu dùng Keycloak Authorization Services làm PDP, gateway hoặc API có thể đóng vai trò PEP. Điểm thực thi phải hỏi đúng resource/scope và chặn trước tác động. Chỉ xác thực OIDC ở gateway không đồng nghĩa mọi request đã được đánh giá bởi Authorization Services.

Không kiểm tra quyền dựa trên một path rồi rewrite sang một route có ý nghĩa khác mà không đánh giá tác động. Method, đường dẫn cuối, resource và scope cần thống nhất giữa thành phần quyết định và thành phần thực hiện.

## 7. Dịch vụ xác thực phụ trợ và subrequest

Một proxy có thể gửi subrequest đến dịch vụ xác thực để quyết định cho request chính đi tiếp. Dịch vụ này quản lý việc tích hợp với Keycloak và trả kết quả theo hợp đồng của proxy.

Ví dụ NGINX `auth_request` cho phép khi subrequest trả `2xx`, từ chối tương ứng khi trả `401` hoặc `403`, và coi mã khác là lỗi. Cơ chế được mô tả trong [tài liệu NGINX auth_request](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html).

Điều đó không có nghĩa có thể trỏ subrequest thẳng vào trang đăng nhập Keycloak rồi hoàn thành OIDC. Authorization endpoint thường phục vụ điều hướng và giao dịch trình duyệt; một chuỗi callback, token exchange và session cần thành phần xử lý đúng giao thức.

Luồng khái niệm của gateway:

```text
handleProtectedRequest(request):
    route = resolveFinalProtectedRoute(request)
    context = normalizeAndSanitizeTrustedInputs(request)

    result = authenticationService.check(context, route)

    if result is an authentication/authorization denial:
        return responseForThisRoute(result)

    if result is unavailable, malformed or inconsistent:
        stopWithoutCallingProtectedUpstream()

    identity = requireValidatedIdentity(result)
    upstreamRequest = buildRequestFromAllowedFields(request, identity)
    forwardToConfiguredUpstream(upstreamRequest)
```

Đây là mã giả trách nhiệm, không phải cấu hình có thể dán trực tiếp vào NGINX hay một gateway cụ thể.

Dịch vụ xác thực cần nhận đúng method và URI theo hợp đồng, không nhận một `X-Original-URI` do caller tự đặt làm nguồn quyết định. Gateway phải tạo các trường này từ request đã được phân tích và chuẩn hóa.

Nếu bộ lọc khác thay đổi route sau khi kiểm tra, cần xem xét nguy cơ bỏ qua quyền. Tài liệu [Envoy external authorization](https://www.envoyproxy.io/docs/envoy/v1.36.11/configuration/http/http_filters/ext_authz_filter) nêu cụ thể rủi ro thay đổi route cache sau bước authorization.

## 8. Forwarded headers, hostname và TLS

Proxy có thể kết thúc TLS rồi mở một kết nối khác đến backend. Khi đó ứng dụng cần biết scheme và hostname công khai để tạo redirect, callback và cookie đúng.

Những header như `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host` và `X-Forwarded-For` chỉ được tin theo chuỗi proxy có kiểm soát. Một edge proxy nhận traffic trực tiếp từ Internet phải làm sạch hoặc ghi lại các giá trị theo chính sách; trong chuỗi nhiều proxy đáng tin, cần quy tắc xác định phần chuỗi được chấp nhận.

Không chọn tùy ý địa chỉ đầu tiên của `X-Forwarded-For` làm IP người dùng nếu caller có thể tự thêm phần tử. Cũng không dùng `Host` chưa kiểm tra để tạo đích đăng nhập/logout hoặc cookie domain.

Nếu Keycloak cũng đặt sau proxy, nó cần cấu hình hostname và forwarded headers riêng phù hợp topology. Keycloak có `proxy-headers` và các cơ chế giới hạn proxy đáng tin theo phiên bản. Với TLS passthrough, proxy không thể tự sửa header trong HTTP đã mã hóa như khi kết thúc TLS. Xem [hướng dẫn reverse proxy của Keycloak](https://www.keycloak.org/server/reverseproxy).

Thiết kế cần mô tả cả hai chặng TLS: client–gateway và gateway–backend. Mã hóa chặng ngoài không tự bảo vệ traffic nội bộ trước nghe lén hoặc chèn request. Nếu dùng mTLS, phải kiểm tra danh tính chứng chỉ theo vai trò workload, không chỉ kiểm tra “có chứng chỉ”.

## 9. Route công khai, cookie, CSRF và cache

### 9.1. Ngoại lệ route phải hẹp

Callback, login start, tài nguyên tĩnh hoặc health check có thể cần chính sách khác với trang được bảo vệ. Hãy liệt kê ngoại lệ chính xác và xem chúng có khả năng trả dữ liệu hoặc thực hiện thay đổi hay không.

Không dùng một regex rộng khiến `/public/../admin` hoặc route có encoding khác vượt qua điều kiện theo cách proxy và backend hiểu không giống nhau. Không mặc định một endpoint tên `/health` luôn không có dữ liệu nhạy cảm.

### 9.2. Cookie session cần phòng vệ CSRF

Khi browser tự gửi session cookie của gateway, thao tác ghi tại backend có thể bị CSRF nếu ứng dụng không có phòng vệ phù hợp. `HttpOnly` giúp ngăn đọc cookie bằng JavaScript, không ngăn browser tự gửi cookie cùng một request do trang khác kích hoạt.

Cần phối hợp token CSRF, kiểm tra origin và thuộc tính cookie theo mô hình ứng dụng. Một lớp OIDC đăng nhập phía ngoài không tự sửa CSRF của ứng dụng bên trong.

### 9.3. Không cache lẫn dữ liệu người dùng

Reverse proxy/CDN có thể cache response. Với nội dung đã xác thực, cần chính sách cache tránh trả trang hoặc dữ liệu của người này cho người khác.

Không chỉ thêm subject vào một cache key rồi mặc định mọi response đều an toàn để cache. Dữ liệu còn có thể phụ thuộc tenant, quyền, trạng thái session và các tham số khác. Response có token, `Set-Cookie` hoặc dữ liệu riêng cần quy tắc lưu trữ phù hợp, không đi theo cache public mặc định.

Cache quyết định xác thực/phân quyền cũng cần thời hạn và cơ chế thay đổi quyền rõ ràng. Session gateway còn sống không chứng minh role hoặc permission chưa bị thu hồi.

## 10. Tính sẵn sàng và xử lý lỗi

Nhiều replica gateway cần dùng session store hoặc khóa cookie theo mô hình nhất quán. Nếu mỗi replica không đọc được session do replica khác tạo, người dùng có thể bị đăng nhập lại ngẫu nhiên hoặc rơi vào vòng lặp redirect.

Khi xoay khóa session, cần thiết kế chuyển tiếp phù hợp; không chia sẻ khóa bằng cách đưa vào image hoặc repository. Client credential OIDC cũng cần được bảo vệ trên mọi replica được phép sử dụng.

Phân biệt lỗi giao thức và lỗi phụ thuộc:

| Tình huống | Hành vi cần thiết kế |
|---|---|
| Chưa có session ở trang web | Bắt đầu đăng nhập theo luồng hợp lệ |
| Không đủ quyền | Từ chối rõ ràng, không login loop |
| Keycloak tạm lỗi khi bắt đầu đăng nhập | Báo trạng thái có kiểm soát, không cho qua như đã xác thực |
| Không thể kiểm tra quyền bắt buộc | Dừng thao tác bảo vệ và phân loại lỗi phụ thuộc |
| Session đã xác minh còn được dùng theo hợp đồng | Chỉ tiếp tục trong phạm vi hiệu lực và độ mới đã thống nhất |

Một tùy chọn “cho qua khi dịch vụ auth lỗi” thay đổi trực tiếp chính sách bảo mật. Không bật để che lỗi triển khai. Nếu hệ thống có chế độ khẩn cấp, nó cần điều kiện kích hoạt, phạm vi, thời hạn và audit như một thiết kế riêng.

WebSocket hoặc stream kéo dài cần xác định quyền được kiểm tra lúc nào và có được đánh giá lại hay không. Cho phép handshake không tự là một quyết định vô thời hạn cho mọi thao tác về sau.

## 11. Quan sát được cả gateway và ứng dụng

Gateway nên ghi kết quả xác thực, route cuối, upstream, mã phản hồi, thời gian xử lý và request/trace ID phù hợp. Ứng dụng ghi danh tính đã chấp nhận, tài nguyên, hành động, kết quả phân quyền và kết quả nghiệp vụ.

Giữ khả năng liên kết hai lớp mà không ghi bearer token, refresh token, client secret hoặc session cookie nguyên vẹn. Trường nhận từ caller cần được kiểm tra trước khi đưa vào log hoặc dùng làm mã tương quan đáng tin.

Nếu gateway đã xác thực Alice nhưng backend ghi hành động của Bob, đó là dấu hiệu hợp đồng danh tính hoặc đường đi request có vấn đề. Log đăng nhập thành công tại Keycloak không đủ giải thích mọi request phía ứng dụng.

Cần phân biệt `401/403` do gateway tạo với lỗi cùng mã do upstream trả. Nếu không, một lỗi audience tại gateway có thể bị nhầm thành thiếu quyền dữ liệu ở ứng dụng.

## 12. Kế hoạch kiểm chứng ranh giới

Các tình huống quan trọng khi triển khai gồm:

1. Truy cập trang chưa đăng nhập, hoàn thành callback và trở lại đúng đích được phép.
2. Gửi identity header giả từ bên ngoài; gateway loại giá trị đó và backend không nhận danh tính giả.
3. Gọi thẳng IP/port/backend route ngoài gateway; request không được vượt qua cơ chế dự kiến.
4. Gửi token issuer, audience, thuật toán hoặc thời hạn sai; kiểm tra nơi từ chối và log tương ứng.
5. Gọi API bằng client không có trình duyệt; lỗi không trở thành một chuỗi redirect HTML ngoài hợp đồng.
6. Đổi tenant hoặc đối tượng trong request; ứng dụng vẫn kiểm tra quyền cấp đối tượng.
7. Làm dịch vụ xác thực hoặc Keycloak mất kết nối; không có hành vi tự cho phép ngoài chính sách.
8. Chuyển request giữa nhiều replica gateway; session và cookie hoạt động nhất quán.
9. Kiểm tra rewrite, alias, method, encoding, WebSocket và các route ngoại lệ.
10. Đăng xuất hoặc thu hồi quyền; đo thời gian các lớp session/token/cache thực sự phản ánh thay đổi.

Một gateway được tích hợp đúng tạo ra một ranh giới xác thực có thể giải thích và kiểm chứng. Ranh giới đó cần bao phủ mọi đường vào, truyền danh tính bằng hợp đồng đáng tin và phối hợp với phân quyền nghiệp vụ tại ứng dụng. Khi ba yếu tố này rõ ràng, Keycloak có thể cung cấp danh tính tập trung mà không làm các dịch vụ đánh mất trách nhiệm bảo vệ dữ liệu của mình.