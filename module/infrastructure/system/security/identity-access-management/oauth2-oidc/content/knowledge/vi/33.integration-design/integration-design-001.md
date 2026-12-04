# Chọn flow theo loại client và chủ thể truy cập

Không có một OAuth flow phù hợp cho mọi ứng dụng. Việc chọn flow cần dựa trên hai câu hỏi độc lập: **client có giữ được credential bí mật hay không**, và **request đang hành động thay mặt người dùng hay bằng danh tính của workload**. Loại giao diện (web, mobile, CLI, thiết bị không có bàn phím) cũng ảnh hưởng cách người dùng hoàn tất đăng nhập và cách client nhận authorization response.

OAuth 2.0 là framework ủy quyền. OpenID Connect (OIDC) bổ sung lớp xác thực người dùng dựa trên OAuth 2.0. Vì vậy, trước khi chọn flow, cần xác định ứng dụng chỉ cần access token để gọi API, hay còn cần xác minh danh tính người dùng qua ID token. Một flow có thể hỗ trợ cả hai mục đích, nhưng access token và ID token vẫn có vai trò khác nhau.

Các lựa chọn phổ biến gồm Authorization Code Flow với PKCE cho tương tác người dùng; Client Credentials cho workload tự gọi API; Device Authorization Grant cho thiết bị có đầu vào hạn chế; và Token Exchange khi một dịch vụ cần token mới cho resource tiếp theo theo policy delegation. Refresh token là cơ chế duy trì quyền truy cập, không phải một flow đăng nhập độc lập.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này đưa ra cách chọn flow cho ứng dụng web, SPA, mobile, CLI, thiết bị và dịch vụ máy-máy. Phạm vi là OAuth/OIDC tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## Hai trục quyết định: loại client và chủ thể truy cập

### Client có giữ được bí mật không?

OAuth phân biệt public client và confidential client theo khả năng giữ credential bí mật.

| Loại client | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Public client | Không thể bảo vệ một client secret dùng chung trước người sử dụng thiết bị hoặc người có thể phân tích mã client. | SPA chạy trong trình duyệt, ứng dụng native mobile, ứng dụng desktop/CLI được phân phối cho người dùng. |
| Confidential client | Có môi trường thực thi được kiểm soát và có thể bảo vệ credential khỏi người dùng cuối. | Backend web server, API gateway server-side, dịch vụ backend có secret/key được quản lý an toàn. |

Một client không trở thành confidential chỉ vì nó được biên dịch, minify, obfuscate hoặc đặt secret trong file cấu hình đi kèm package. Nếu người dùng có thể tải binary hoặc kiểm soát runtime, secret nhúng trong đó có thể bị trích xuất.

Client type không chỉ phụ thuộc tên nền tảng. Một sản phẩm web có thể có hai thành phần: JavaScript SPA là public client, còn backend-for-frontend (BFF) là confidential client. Hai thành phần có trust boundary và cách lưu token khác nhau.

### Request hành động thay mặt ai?

Trục thứ hai là chủ thể của quyền:

- **User-delegated:** ứng dụng gọi API thay mặt người dùng đã đăng nhập. Quyền phải gắn với subject, consent/membership, resource và scope của người dùng.
- **Workload identity:** một service hoặc job tự gọi API bằng danh tính và quyền riêng của workload. Không cần người dùng tương tác.
- **Delegated service-to-service:** một service gọi service khác thay mặt user, đồng thời cần giữ ngữ cảnh actor là service đang thực hiện request.
- **Device/user-mediated:** thiết bị hiển thị hoặc thu thập một phần thông tin, còn người dùng xác thực/chấp thuận trên thiết bị khác.

Không chọn Client Credentials chỉ vì request đi giữa hai backend. Nếu backend đang thực hiện thao tác thay mặt một user và API đích cần biết user đó, client credentials đơn thuần không thể biểu diễn đầy đủ user delegation. Ngược lại, không cần mang user context vào một scheduled job chỉ thực hiện tác vụ hệ thống; workload identity riêng thường rõ ràng hơn.

## Bảng chọn flow nhanh

| Client và tình huống | Flow thường phù hợp | Chủ thể trong access token | Lưu ý chính |
| --- | --- | --- | --- |
| Web server có backend, người dùng đăng nhập | Authorization Code + PKCE; confidential client authentication | Người dùng, với quyền đã cấp | Backend giữ token; dùng session cookie an toàn cho trình duyệt. |
| SPA chạy hoàn toàn trong browser | Authorization Code + PKCE | Người dùng | SPA là public client; không nhúng client secret. Cân nhắc BFF để giảm token exposure. |
| Mobile/native app, người dùng đăng nhập | Authorization Code + PKCE qua external user-agent | Người dùng | Dùng system browser, redirect URI đã đăng ký và transaction state riêng. |
| Desktop/CLI có browser | Authorization Code + PKCE, thường dùng loopback redirect khi phù hợp | Người dùng | Không nhúng secret; bảo vệ local callback và transaction. |
| Smart TV/thiết bị nhập liệu hạn chế | Device Authorization Grant | Người dùng đã hoàn tất xác thực trên thiết bị khác | Hiển thị user code/verification URI; xử lý polling, expiry và consent. |
| Backend/service tự gọi API | Client Credentials hoặc workload identity tương đương | Workload/client | Không đại diện cho user; cấp quyền hẹp theo resource. |
| Service gọi API khác thay mặt user | Token Exchange hoặc cơ chế delegation được provider hỗ trợ | User subject và service actor theo policy | Downscope audience/scope; không chuyển tiếp token rộng tùy tiện. |
| Thiết bị/agent chạy nền có identity riêng | Client Credentials với credential workload phù hợp | Workload/device | Ưu tiên credential có thể xoay vòng hoặc workload federation; không dùng password người dùng. |

Bảng là điểm khởi đầu. Authorization server phải hỗ trợ flow, client registration và phương thức xác thực tương ứng; client cần tuân thủ policy của provider và resource server.

## Authorization Code Flow với PKCE: lựa chọn mặc định cho đăng nhập tương tác

Khi người dùng cần đăng nhập và ứng dụng cần gọi API thay mặt họ, Authorization Code Flow với PKCE là lựa chọn phù hợp cho public clients và cũng là best practice cho confidential clients. Người dùng xác thực tại authorization server; client nhận authorization code qua redirect URI rồi đổi code lấy token.

PKCE ràng buộc code với một verifier ngẫu nhiên do client tạo cho mỗi transaction. Authorization request gửi code challenge; token request gửi verifier. Nếu code bị chặn nhưng attacker không có verifier, họ không thể đổi code thành token.

Luồng khái quát:

1. Client tạo state và code verifier; nếu dùng OIDC, tạo nonce.
2. Client tính code challenge bằng S256.
3. Client mở authorization endpoint trong browser/user-agent phù hợp.
4. Người dùng đăng nhập và chấp thuận scope.
5. Authorization server trả code và state đến redirect URI đã đăng ký.
6. Client xác minh state, issuer/response và transaction.
7. Client gửi code cùng verifier đến token endpoint; confidential client xác thực theo phương thức đã đăng ký.
8. Authorization server xác minh code và PKCE rồi trả token.
9. Client xác minh ID token nếu dùng OIDC; access token được gửi đến resource server phù hợp.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as OAuth/OIDC client
    participant B as Browser
    participant AS as Authorization server / OP
    participant API as Resource server
    C->>C: Tạo state, verifier, nonce
    C->>B: Mở authorization request + challenge S256
    B->>AS: Authorization request
    AS->>U: Đăng nhập và consent
    U->>AS: Xác thực / chấp thuận
    AS-->>B: Redirect với code + state
    B-->>C: Callback
    C->>C: Kiểm tra state và transaction
    C->>AS: Token request + code_verifier
    AS->>AS: Xác minh code và PKCE
    AS-->>C: Access token / ID token
    C->>C: Xác minh ID token nếu OIDC
    C->>API: API request + access token
    API->>API: Xác minh token và authorization
    API-->>C: Kết quả
~~~

### Khi nào cần OIDC?

Nếu ứng dụng cần biết người dùng đã xác thực với OP nào và nhận thông tin xác thực theo chuẩn, client yêu cầu OIDC bằng scope openid. ID token là assertion về kết quả xác thực dành cho OIDC client; access token là credential dành cho resource server.

Không dùng ID token để gọi API. Không suy ra API permission chỉ từ việc người dùng có ID token. Resource server cần access token với audience đúng, scope/permission phù hợp và claim được xác minh.

Nếu ứng dụng chỉ cần cấp quyền truy cập API mà không cần OIDC authentication result, OAuth access token có thể đủ. Không thêm OIDC chỉ vì mọi hệ thống đều có màn hình đăng nhập; hãy xác định rõ ai thực hiện xác thực và client cần nhận thông tin gì.

## Chọn mô hình web: server-side hay SPA/BFF

### Web server có backend

Với ứng dụng web truyền thống, backend có thể hoạt động như confidential client:

- Browser được chuyển đến OP qua Authorization Code Flow.
- Backend nhận callback tại redirect URI đã đăng ký.
- Backend đổi code tại token endpoint và xác thực client.
- Backend giữ access/refresh token ở server-side storage.
- Browser nhận session cookie có thuộc tính bảo mật phù hợp; token không cần được đưa vào JavaScript.

Đây là mô hình phù hợp khi backend kiểm soát session, có thể bảo vệ client credential và cần tránh để access/refresh token xuất hiện trong browser runtime.

### SPA chạy trong browser

SPA là public client vì mã JavaScript và runtime nằm trên thiết bị/ngữ cảnh người dùng. SPA nên dùng Authorization Code + PKCE và không chứa client secret.

Các rủi ro cần xem xét:

- Token có thể bị mã độc chạy trong origin hoặc XSS đọc nếu lưu ở nơi JavaScript truy cập.
- Token trong local storage tồn tại qua nhiều lần mở trang và có thể bị lấy nếu origin bị xâm nhập.
- Browser tab, extension hoặc dependency bị xâm nhập có thể ảnh hưởng dữ liệu phiên.
- CORS không phải cơ chế xác thực OAuth và không thay thế authorization.

Nếu ứng dụng có backend, có thể dùng BFF: browser chỉ giữ cookie session; BFF giữ token và gọi API. Cookie cần thiết lập Secure, HttpOnly, SameSite phù hợp và có biện pháp CSRF cho các request dựa trên cookie. BFF làm giảm token exposure trong JavaScript nhưng không loại bỏ nhu cầu bảo vệ session, CSRF và XSS.

~~~mermaid
flowchart LR
    subgraph SPA["SPA thuần"]
      JS[Browser JavaScript] -->|Access token| API1[Resource API]
    end
    subgraph BFF["Mô hình BFF"]
      Browser[Browser + session cookie] --> BFFNode[BFF backend]
      BFFNode -->|Access token server-side| API2[Resource API]
    end
~~~

Chọn SPA thuần khi kiến trúc chấp nhận token trong browser và có biện pháp bảo vệ phù hợp. Chọn BFF khi muốn giữ credential OAuth ở backend, có thể vận hành session server-side và kiểm soát request browser qua cookie.

## Ứng dụng mobile và native

Ứng dụng mobile/desktop native được phân phối đến thiết bị người dùng nên là public client. Dùng Authorization Code Flow với PKCE, mở external user-agent (thường là browser hệ thống) để người dùng xác thực tại OP.

Các nguyên tắc:

- Không nhúng client secret dùng chung trong package.
- Tạo verifier, state và nonce mới cho từng transaction.
- Dùng S256.
- Dùng claimed HTTPS redirect như Universal Links/App Links khi nền tảng và provider hỗ trợ; nếu dùng private-use URI scheme, chọn scheme duy nhất theo quy tắc nền tảng.
- Kiểm tra callback URI, state và issuer trước khi đổi code.
- Giữ transaction đủ an toàn để khôi phục khi app bị hệ điều hành kết thúc.
- Lưu refresh token trong secure storage phù hợp của hệ điều hành; không ghi token vào log hoặc backup không cần thiết.
- Dùng refresh token rotation hoặc sender-constrained token nếu provider hỗ trợ và policy yêu cầu.

External user-agent giúp ứng dụng không trực tiếp thu thập mật khẩu của người dùng và cho phép OP sử dụng session/MFA của browser. Không dùng embedded web view do ứng dụng tự kiểm soát để giả lập trang đăng nhập.

## Desktop và CLI

CLI có thể cần đăng nhập user để truy cập tài nguyên cá nhân, hoặc chạy như workload không có user. Chọn flow theo chủ thể:

- **CLI chạy trên máy người dùng, có browser:** Authorization Code + PKCE với loopback redirect khi phù hợp. Client khởi động local listener trên loopback với port động theo hướng dẫn native apps, nhận callback một lần và đóng listener sau transaction.
- **CLI trên thiết bị không tiện mở browser:** Device Authorization Grant có thể phù hợp; người dùng hoàn tất xác thực trên thiết bị khác.
- **CLI chạy tự động trong pipeline/job:** Client Credentials hoặc workload identity; không yêu cầu người dùng nhập mật khẩu hoặc xác thực tương tác mỗi lần.

Không dùng client secret trong binary CLI phân phối rộng. Với automation, dùng identity của workload, secret/key được quản lý an toàn hoặc federation với nền tảng chạy job thay vì credential cá nhân của nhân viên.

## Thiết bị có đầu vào hạn chế: Device Authorization Grant

Device Authorization Grant (RFC 8628) phù hợp với TV, console, thiết bị IoT hoặc thiết bị khó nhập mật khẩu/URL dài. Thiết bị yêu cầu device code và user code, sau đó hiển thị verification URI. Người dùng mở URI trên điện thoại/máy tính khác, nhập user code, đăng nhập và chấp thuận. Thiết bị polling token endpoint theo interval để biết khi nào authorization hoàn tất.

Luồng:

1. Thiết bị gửi device authorization request.
2. Authorization server trả device_code, user_code, verification_uri, expires_in và interval.
3. Thiết bị hiển thị URI/code cho người dùng.
4. Người dùng xác thực và consent trên thiết bị khác.
5. Thiết bị polling token endpoint theo interval.
6. Server trả authorization_pending cho đến khi người dùng hoàn tất; có thể trả slow_down nếu polling quá nhanh.
7. Khi được chấp thuận, server trả token; nếu code hết hạn hoặc bị từ chối, thiết bị kết thúc transaction.

~~~mermaid
sequenceDiagram
    participant D as Thiết bị hạn chế
    participant AS as Authorization server
    actor U as Người dùng
    participant P as Điện thoại / PC
    D->>AS: Device authorization request
    AS-->>D: device_code + user_code + verification_uri
    D-->>U: Hiển thị URI và user code
    U->>P: Mở verification URI
    P->>AS: Nhập user code và đăng nhập
    AS->>U: Consent
    U->>AS: Chấp thuận
    loop Poll theo interval
      D->>AS: Token request với device_code
      AS-->>D: authorization_pending / token / lỗi
    end
~~~

Device code và user code có thời hạn. Thiết bị phải giới hạn polling, tôn trọng interval/slow_down, hiển thị đúng thiết bị/tài khoản đang yêu cầu quyền và không cho người dùng bị lừa nhập user code vào một trang không tin cậy. Người dùng cần kiểm tra nội dung consent để tránh phishing hoặc xác nhận nhầm thiết bị.

## Workload và service-to-service: Client Credentials

Client Credentials Grant phù hợp khi workload tự gọi API bằng quyền riêng của nó, không cần đại diện người dùng. Client xác thực với authorization server bằng phương thức đã đăng ký và nhận access token cho resource.

Ví dụ:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic WORKLOAD_CLIENT_AUTH

grant_type=client_credentials&
scope=reports.generate
~~~

Ví dụ minh họa. Confidential client nên dùng phương thức client authentication mạnh được provider hỗ trợ, chẳng hạn private_key_jwt hoặc mTLS; tránh secret tĩnh dùng chung khi có lựa chọn tốt hơn. Với môi trường cloud/CI/CD, workload identity federation có thể đổi danh tính môi trường chạy thành credential được authorization server chấp nhận, giảm nhu cầu lưu secret dài hạn.

Access token thường đại diện client/workload, không phải người dùng đã đăng nhập. API nên áp dụng scope và policy riêng cho workload, bao gồm resource, tenant, environment và giới hạn hành động. Không dùng client credentials để giả lập user delegation hoặc bỏ qua kiểm tra quyền người dùng.

### Khi nào không dùng Client Credentials?

Không dùng grant này nếu resource server cần biết hành động được thực hiện thay mặt user nào và cần kiểm tra consent, membership hoặc quyền của user. Client credentials chứng minh workload, không tự mang quyền của user.

Nếu một tác vụ có cả user context và service actor, xem xét Token Exchange hoặc cơ chế delegation được authorization server hỗ trợ. Token đầu ra phải giữ subject/actor đúng, audience của resource tiếp theo và scope được downscope theo policy.

## Service gọi service thay mặt người dùng: Token Exchange

Một request có thể bắt đầu từ người dùng, đi qua Order service rồi đến Billing service. Billing cần biết user là subject nhưng Order service là actor trực tiếp. Token Exchange theo RFC 8693 có thể cho authorization server đổi subject token đầu vào thành token mới dành cho Billing API theo policy.

Một token đầu vào có audience Order không nên được chuyển tiếp tùy tiện đến Billing. Order service xác thực với authorization server, gửi subject token và yêu cầu token có audience Billing cùng scope tối thiểu. Authorization server kiểm tra subject, actor, resource, tenant và delegation policy trước khi phát hành token.

~~~mermaid
sequenceDiagram
    participant U as User client
    participant O as Order service
    participant AS as Authorization server
    participant B as Billing API
    U->>O: Request + token aud=Order
    O->>O: Validate subject token
    O->>AS: Token Exchange + client authentication
    AS->>AS: Check subject, actor, audience, scope
    AS-->>O: Token aud=Billing, scope=payment.initiate
    O->>B: Request + exchanged token
    B->>B: Validate token and business policy
    B-->>O: Result
    O-->>U: Response
~~~

Token Exchange không tự động downscope. Authorization server phải áp dụng policy; resource server vẫn xác minh issuer, audience, thời hạn, scope và quyền trên đối tượng dữ liệu. Nếu service không cần user context, Client Credentials riêng có thể đơn giản và đúng hơn.

## Refresh token: duy trì phiên, không phải flow đăng nhập mới

Refresh token cho phép client xin access token mới khi access token cũ hết hạn mà không yêu cầu người dùng đăng nhập lại ngay. Nó thường được cấp khi policy/provider cho phép và client thực sự cần phiên dài hơn.

Quyết định cấp refresh token cần xem xét:

- Client có thể bảo vệ refresh token không?
- Ứng dụng có cần truy cập offline hoặc duy trì session dài không?
- Provider hỗ trợ rotation hoặc sender constraint không?
- Có cơ chế phát hiện reuse và thu hồi token family không?
- Người dùng/admin có thể xem và thu hồi session/device/grant không?
- Client có thể lưu token trong secure storage phù hợp không?

Public clients cần biện pháp bảo vệ refresh token như rotation hoặc sender-constraining theo best practice và khả năng provider. Confidential clients phải giữ token server-side, bảo vệ kho credential và giới hạn quyền. Không xin offline access hoặc refresh token chỉ vì tiện; thời hạn và phạm vi cần tương xứng nhu cầu.

## Chọn client authentication cho confidential clients

Confidential client cần xác thực với token endpoint theo phương thức đăng ký. Một số lựa chọn:

| Phương thức | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| Client secret | Shared secret giữa client và authorization server. | Hệ thống nhỏ hoặc provider yêu cầu; cần lưu, xoay vòng và bảo vệ secret tốt. |
| private_key_jwt | Client ký assertion bằng private key; server xác minh bằng public key đã đăng ký. | Muốn tránh gửi shared secret và có hệ thống quản lý khóa. |
| Mutual TLS (mTLS) | Client chứng minh danh tính bằng certificate ở tầng TLS. | Hạ tầng kiểm soát được certificate lifecycle và mTLS end-to-end. |
| Workload identity federation | Provider tin cậy identity assertion từ môi trường chạy đã được cấu hình. | Cloud, CI/CD hoặc workload có identity nền tảng. |

Không phải mọi provider hỗ trợ mọi phương thức. Client phải dùng phương thức đã đăng ký và chỉ gửi credential đến token endpoint đã được xác minh từ issuer tin cậy. Không nhúng private key hoặc secret vào public client.

## Flow không nên chọn cho ứng dụng mới

### Implicit Grant

Implicit Grant trả access token trực tiếp trong authorization response thay vì đổi authorization code tại token endpoint. Mô hình này có rủi ro token lộ qua browser history, URL fragment, redirect và các bề mặt phía trình duyệt. Best Current Practice hiện đại ưu tiên Authorization Code Flow với PKCE cho public clients; không chọn implicit cho triển khai mới.

### Resource Owner Password Credentials Grant

Resource Owner Password Credentials (ROPC) yêu cầu client thu thập username/password của người dùng rồi gửi đến authorization server. Cách này làm client xử lý mật khẩu, khó hỗ trợ MFA, passkey, federation và các chính sách xác thực hiện đại; nó cũng mở rộng bề mặt phishing/credential exposure. RFC 9700 khuyến nghị không sử dụng ROPC. Ứng dụng mới không nên thu thập mật khẩu OP để đổi token.

### Client secret trong public client

Không dùng client secret nhúng trong SPA, mobile app hoặc CLI phân phối cho người dùng. Obfuscation, mã hóa trong package hoặc đổi tên biến không biến secret thành credential bí mật. Public client dùng PKCE và các cơ chế ràng buộc phù hợp.

## Cây quyết định chọn flow

~~~mermaid
flowchart TD
    A[Ứng dụng cần gọi resource?] --> B{Có user tương tác không?}
    B -- Không --> C{Workload tự gọi bằng quyền riêng?}
    C -- Có --> D[Client Credentials / workload identity]
    C -- Không --> E[Định nghĩa delegation hoặc workload context]
    B -- Có --> F{Thiết bị có thể mở browser?}
    F -- Không / đầu vào hạn chế --> G[Device Authorization Grant]
    F -- Có --> H{Client là public hay confidential?}
    H -- Public --> I[Authorization Code + PKCE]
    H -- Confidential --> J[Authorization Code + PKCE + client authentication]
    I --> K{Service tiếp theo cần user context?}
    J --> K
    K -- Có --> L[Token Exchange / delegation theo policy]
    K -- Không --> M[Dùng access token đúng audience]
~~~

Cây quyết định là hướng dẫn ban đầu. Cần xem thêm yêu cầu SSO, client registration, resource indicator, sender-constrained token, consent và khả năng của authorization server.

## Các ví dụ chọn flow theo sản phẩm

| Sản phẩm/tình huống | Lựa chọn đề xuất | Lý do |
| --- | --- | --- |
| Cổng quản trị doanh nghiệp có backend | Authorization Code + PKCE; backend là confidential client | Backend giữ token và client authentication; browser chỉ giữ session cookie. |
| SPA quản lý công việc gọi API | Authorization Code + PKCE hoặc BFF | SPA không giữ secret; BFF phù hợp khi muốn token ở server-side. |
| Ứng dụng mobile xem lịch cá nhân | Authorization Code + PKCE | User tương tác trên browser hệ thống; app nhận callback an toàn. |
| TV đăng nhập dịch vụ streaming | Device Authorization Grant | Người dùng nhập code trên điện thoại/PC thay vì nhập mật khẩu bằng remote. |
| CLI truy cập tài khoản cá nhân | Authorization Code + PKCE qua loopback hoặc Device Authorization | Người dùng xác thực tương tác, CLI không cần secret nhúng. |
| Job tổng hợp báo cáo hàng đêm | Client Credentials/workload identity | Job là chủ thể workload, không có user tương tác. |
| Order service gọi Billing thay mặt user | Token Exchange nếu provider hỗ trợ | Billing cần subject user và actor service, với audience/scope hẹp. |
| Agent triển khai lên cloud | Workload identity federation hoặc credential workload | Tránh lưu credential người dùng dài hạn trong pipeline. |

## Kiểm tra token và authorization sau khi chọn flow

Flow thành công không có nghĩa request tự động được phép. Client và resource server có trách nhiệm khác nhau:

- OIDC client xác minh ID token theo issuer, chữ ký, audience, thời hạn, nonce và các claim bắt buộc.
- Resource server xác minh access token theo issuer, audience/resource, chữ ký hoặc introspection, thời hạn và policy.
- Scope/role chỉ là một phần authorization; API cần kiểm tra tenant, ownership, trạng thái đối tượng và quy tắc nghiệp vụ.
- Token không được dùng cho resource khác audience.
- Không dùng ID token làm access token.
- Khi token bị thu hồi, resource server cần cơ chế nhận biết thay đổi theo SLA: TTL ngắn, introspection, denylist hoặc revocation event.

Đặc biệt, không để gateway xác minh token rồi chuyển một header danh tính không được bảo vệ cho backend. Backend cần xác minh token hoặc nhận identity context qua một kênh nội bộ được xác thực, có integrity và được thiết kế rõ.

## Các câu hỏi cần trả lời trước khi triển khai

1. Ai là chủ thể của request: người dùng, workload hay service đang delegation thay user?
2. Client có giữ được secret/private key an toàn trong môi trường thực thi không?
3. Người dùng có cần đăng nhập tương tác hoặc consent không?
4. Thiết bị có browser và redirect URI đáng tin cậy không?
5. Resource server nào sẽ nhận access token, audience cụ thể là gì?
6. Scope tối thiểu cần cấp là gì?
7. Ứng dụng có cần ID token để xác minh đăng nhập OIDC không?
8. Có cần refresh token/offline access không; nếu có, lưu và rotation thế nào?
9. Service downstream có cần giữ subject và actor context không?
10. Provider có hỗ trợ PKCE, Device Authorization, Token Exchange, mTLS/DPoP hoặc workload federation không?
11. Cần thu hồi quyền nhanh đến mức nào và resource server biết revoke bằng cách nào?
12. Có tenant, issuer hoặc account context nào cần cô lập không?

## Bảng kiểm bảo mật theo flow

| Nhóm | Kiểm soát cần có |
| --- | --- |
| Authorization Code | Redirect URI chính xác, code dùng một lần, token endpoint gắn với issuer. |
| PKCE | Verifier ngẫu nhiên theo transaction, challenge S256, không gửi verifier qua redirect. |
| State | Sinh ngẫu nhiên, so khớp callback và consume một lần. |
| OIDC nonce | Tạo theo transaction và kiểm tra trong ID token. |
| Public client | Không nhúng client secret; bảo vệ token và callback trên thiết bị/browser. |
| Confidential client | Client authentication theo registration; bảo vệ và xoay vòng key/secret. |
| Device flow | User code có hạn, polling đúng interval, kiểm tra consent và thiết bị. |
| Client Credentials | Quyền workload hẹp, không giả làm user; credential được quản lý an toàn. |
| Token Exchange | Xác minh subject/actor, audience/resource, downscope và delegation policy. |
| Refresh token | Chỉ cấp khi cần; rotation/sender constraint; phát hiện reuse và revoke family. |
| Resource server | Kiểm tra issuer, audience, expiry, scope, tenant và quyền trên đối tượng. |
| Logging | Không ghi authorization code, access token, refresh token, ID token, verifier hoặc client secret. |

## Những lỗi lựa chọn flow thường gặp

- **Chọn flow chỉ theo nền tảng.** Cần xét public/confidential client và subject/workload context.
- **Coi mobile/SPA là confidential vì có client secret trong package.** Đây vẫn là public client; dùng PKCE.
- **Dùng Client Credentials cho thao tác thay mặt user.** Token không tự thể hiện user subject hoặc consent.
- **Dùng Authorization Code khi không có user tương tác mà job chỉ cần quyền workload.** Client Credentials/workload identity thường phù hợp hơn.
- **Dùng Device Authorization cho ứng dụng có browser thuận tiện mà không có lý do.** Chọn flow đơn giản và đúng UX/security của thiết bị.
- **Dùng implicit hoặc ROPC cho ứng dụng mới.** Ưu tiên Authorization Code + PKCE hoặc flow phù hợp với workload/device.
- **Coi refresh token là bắt buộc.** Chỉ yêu cầu khi có nhu cầu phiên dài/offline access và có bảo vệ tương ứng.
- **Chuyển tiếp nguyên bearer token qua mọi service.** Dùng audience đúng hoặc token exchange/downscoping theo policy.
- **Dùng ID token gọi API.** API chỉ nhận access token phù hợp với audience/resource.
- **Cho rằng scope thay thế authorization nghiệp vụ.** Kiểm tra tenant, ownership và trạng thái dữ liệu tại resource server.
- **Bỏ qua client authentication ở confidential client.** Dùng phương thức đã đăng ký và endpoint tin cậy.
- **Không có kế hoạch thu hồi.** Xác định TTL, introspection/event/denylist và SLA trước khi phát hành token.

Chọn OAuth/OIDC flow cần bắt đầu từ loại client và chủ thể của request. Public clients như SPA, mobile và CLI phân phối cho người dùng thường dùng Authorization Code với PKCE; confidential web backend bổ sung client authentication; thiết bị hạn chế đầu vào có thể dùng Device Authorization; workload tự gọi API dùng Client Credentials hoặc workload identity; service cần giữ ngữ cảnh user khi gọi tiếp có thể dùng Token Exchange theo policy. Sau khi chọn flow, tiếp tục xác định audience, scope, token lifetime, lưu trữ, refresh và revocation để bảo đảm token chỉ trao đúng quyền cho đúng chủ thể và resource.
