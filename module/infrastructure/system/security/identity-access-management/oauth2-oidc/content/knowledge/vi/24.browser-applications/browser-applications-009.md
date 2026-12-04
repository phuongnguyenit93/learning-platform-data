# Refresh token trong trình duyệt và chính sách bảo vệ

Ứng dụng trình duyệt thường cần duy trì trải nghiệm đăng nhập khi access token hết hạn. OAuth 2.0 cung cấp refresh token để client yêu cầu access token mới tại token endpoint mà không bắt người dùng thực hiện lại authorization flow mỗi lần. Tuy nhiên, refresh token là credential có giá trị cao: nếu bị đánh cắp, kẻ tấn công có thể tiếp tục xin access token trong phạm vi grant và chính sách của authorization server.

SPA chạy hoàn toàn trong trình duyệt là **public client**. Mã JavaScript, bộ nhớ và dữ liệu cùng origin có thể bị người dùng hoặc mã độc chạy trong trang quan sát. Vì vậy, SPA không thể bảo vệ một client secret dùng chung như bí mật và không có vị trí lưu trữ nào trong trình duyệt hoàn toàn miễn nhiễm với XSS. Khi kiến trúc cho phép, mô hình Backend for Frontend (BFF) giúp giữ access token và refresh token ở backend, còn trình duyệt chỉ giữ session cookie.

Nếu SPA trực tiếp giữ refresh token, ứng dụng phải dựa vào các biện pháp giảm thiểu rủi ro: Authorization Code Flow với PKCE, refresh token rotation hoặc sender constraint theo chính sách OAuth hiện hành, giới hạn vòng đời và quyền, bảo vệ khỏi XSS, kiểm soát nhiều tab và xử lý thu hồi. Bài học này thuộc module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, áp dụng cho ứng dụng web đa nền tảng và không phụ thuộc Java, Spring hoặc Spring Security.

## Refresh token trong browser hoạt động thế nào?

Với Authorization Code Flow, browser app chuyển người dùng đến authorization server, nhận authorization code ở redirect URI rồi đổi code tại token endpoint. PKCE ràng buộc code với giao dịch do client khởi tạo. Nếu authorization server cho phép và client được cấp quyền offline access, token response có thể chứa refresh token.

Khi access token sắp hết hạn:

1. Client gửi refresh token đến token endpoint qua TLS.
2. Authorization server xác minh client, refresh token, grant, trạng thái consent và các ràng buộc bảo mật.
3. Nếu hợp lệ, server cấp access token mới và có thể cấp refresh token thay thế.
4. Client cập nhật token theo chính sách rotation và tiếp tục gọi API bằng access token mới.

Refresh token chỉ được gửi đến token endpoint. Không gửi refresh token đến resource server, UserInfo endpoint, analytics hoặc URL. CORS chỉ điều khiển việc JavaScript có thể đọc phản hồi cross-origin; CORS không biến token thành bí mật và không thay thế bảo vệ token.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant SPA as Browser app
    participant AS as Authorization server
    participant API as Resource server
    U->>SPA: Mở ứng dụng
    SPA->>AS: Authorization Code + PKCE
    AS-->>SPA: Authorization code qua redirect
    SPA->>AS: Đổi code bằng code_verifier
    AS-->>SPA: Access token và refresh token nếu được cấp
    SPA->>API: API request với access token
    API-->>SPA: Response
    Note over SPA: Khi access token gần hết hạn
    SPA->>AS: Refresh request
    AS-->>SPA: Access token mới và refresh token thay thế nếu rotation
    SPA->>API: Request tiếp theo với access token mới
~~~

Không phải mọi provider đều cấp refresh token cho SPA. Việc cấp token phụ thuộc client registration, scope, consent, chính sách và khả năng của authorization server. Client không được giả định rằng chỉ thêm offline_access là chắc chắn nhận được refresh token.

## Hai mô hình: BFF và SPA giữ token trực tiếp

| Tiêu chí | BFF giữ token | SPA giữ token trực tiếp |
|---|---|---|
| Client OAuth | Backend là confidential client; browser chỉ tương tác với ứng dụng | SPA là public client |
| Nơi giữ refresh token | Backend hoặc kho credential server-side | Bộ nhớ hoặc storage của browser |
| Browser nhận gì? | Session cookie chứa định danh phiên opaque | Thường nhận access token và có thể cả refresh token |
| Rủi ro XSS | XSS vẫn có thể thao tác giao diện và gửi request thay người dùng, nhưng JavaScript không đọc được HttpOnly session cookie hoặc token server-side | XSS có thể đọc token trong storage/memory hoặc sử dụng token qua ứng dụng |
| CSRF | Cần bảo vệ endpoint dựa trên cookie session | Cần đánh giá cách gửi token và các endpoint dùng cookie; bearer token không tự loại bỏ mọi CSRF ở ứng dụng |
| Độ phức tạp | Cần backend quản lý session và proxy/API calls | Ít thành phần server hơn nhưng browser phải bảo vệ credential |

Nếu sản phẩm có thể triển khai BFF, đây thường là lựa chọn phù hợp khi refresh token có quyền rộng, dữ liệu nhạy cảm hoặc yêu cầu logout/thu hồi tập trung. Nếu SPA cần gọi API trực tiếp và provider hỗ trợ public-client refresh token, phải áp dụng chính sách bảo vệ riêng cho mô hình này.

## BFF: giữ refresh token ở backend

Trong mô hình BFF, backend thực hiện OAuth/OIDC token exchange và giữ access token, refresh token ở phía server. Trình duyệt không nhận các token này. Browser chỉ nhận cookie session có giá trị opaque, ví dụ một session identifier ngẫu nhiên không chứa access token hoặc refresh token.

Luồng cơ bản:

1. Browser mở ứng dụng và được chuyển đến BFF.
2. BFF khởi tạo Authorization Code Flow với PKCE và chuyển browser đến OP.
3. OP xác thực người dùng, xử lý consent rồi redirect về callback của BFF.
4. BFF xác minh state, đổi code, xác minh ID token và tạo session phía server.
5. BFF gửi session cookie cho browser với thuộc tính bảo mật phù hợp.
6. Browser gọi BFF bằng cookie session; BFF dùng access token gọi resource server.
7. Khi access token gần hết hạn, BFF refresh ở phía server và cập nhật token trong kho credential.

Cookie session nên có các thuộc tính:

| Thuộc tính | Mục đích |
|---|---|
| Secure | Chỉ gửi cookie qua HTTPS |
| HttpOnly | JavaScript không đọc trực tiếp cookie |
| SameSite=Lax hoặc Strict | Giảm request cross-site tự động mang cookie; chọn giá trị phù hợp với luồng điều hướng |
| Path=/ | Giới hạn cookie theo cấu trúc ứng dụng; với cookie tiền tố __Host- cần Path=/ |
| Không đặt Domain khi có thể | Tạo host-only cookie, hạn chế chia sẻ cookie sang subdomain |
| __Host- prefix nếu phù hợp | Yêu cầu Secure, Path=/ và không có Domain trong trình duyệt hỗ trợ |

Cookie chỉ chứa session identifier, không nhúng token hoặc thông tin nhạy cảm. Backend cần hủy session server-side khi logout, hết hạn hoặc có sự kiện thu hồi. Nên đổi session ID sau đăng nhập và khi quyền thay đổi để giảm session fixation.

### BFF vẫn cần chống CSRF

Vì browser tự gửi cookie session theo quy tắc cookie, endpoint BFF thay đổi trạng thái cần chống CSRF. Các biện pháp thường dùng:

- CSRF token gắn với session và kiểm tra ở request thay đổi trạng thái.
- Kiểm tra Origin hoặc Referer theo chính sách cho các request nhạy cảm.
- Cấu hình SameSite phù hợp; không coi SameSite là lớp bảo vệ duy nhất.
- Không cho phép CORS credentials từ origin tùy ý.
- Không dùng GET cho thao tác thay đổi trạng thái.

HttpOnly ngăn JavaScript đọc cookie nhưng không ngăn XSS gửi request cùng origin mà browser tự đính kèm cookie. CSP, Trusted Types, mã hóa đầu ra, kiểm soát dependency và chống CSRF vẫn cần thiết.

## SPA trực tiếp giữ refresh token

Trong mô hình này, SPA là public client. Ứng dụng dùng Authorization Code Flow với PKCE S256 và không nhúng client secret. Nếu authorization server cấp refresh token, SPA phải áp dụng các yêu cầu của OAuth 2.0 Security Best Current Practice cho public client: refresh token phải được sender-constrain hoặc dùng rotation để phát hiện replay.

SPA cần đánh giá các lựa chọn lưu trữ:

| Vị trí | Đặc điểm | Rủi ro |
|---|---|---|
| JavaScript memory | Token biến mất khi trang/tài liệu bị hủy hoặc tải lại | XSS đang chạy vẫn có thể đọc hoặc sử dụng token |
| sessionStorage | Tồn tại theo tab/session của tab | JavaScript cùng origin có thể đọc; không bảo vệ khỏi XSS |
| localStorage | Tồn tại qua lần tải lại và đóng/mở trình duyệt | JavaScript cùng origin có thể đọc; token tồn tại lâu hơn và dễ bị lấy khi XSS |
| IndexedDB | Hỗ trợ lưu trữ bất đồng bộ và dữ liệu lớn | Cùng origin JavaScript vẫn có thể truy cập; không phải kho bí mật chống XSS |
| Cookie HttpOnly | JavaScript không đọc trực tiếp giá trị cookie | Nếu chứa refresh token thì cần thiết kế cookie/domain/CSRF rất cẩn thận; mô hình BFF thường phù hợp hơn |

Không có lựa chọn browser storage nào bảo đảm an toàn khi mã độc có thể thực thi cùng origin. Lưu token trong memory giảm thời gian tồn tại sau khi đóng trang nhưng không ngăn mã độc đọc token khi ứng dụng đang hoạt động. sessionStorage và IndexedDB không phải biện pháp chống XSS. localStorage đặc biệt dễ bị lạm dụng vì dữ liệu tồn tại lâu và được JavaScript truy cập trực tiếp.

Không nên tự chuyển refresh token sang cookie HttpOnly rồi coi SPA đã trở thành BFF. Cookie được gửi tự động theo quy tắc trình duyệt, tạo yêu cầu CSRF và có thể vướng chính sách domain/SameSite/CORS của OP. Nếu muốn token không xuất hiện trong JavaScript, nên thiết kế backend thực sự giữ token và cung cấp session cookie cho browser.

## Refresh token rotation và phát hiện replay

Rotation thay refresh token sau mỗi lần sử dụng:

1. SPA gửi refresh token hiện tại R1 đến token endpoint.
2. Authorization server xác minh grant và các ràng buộc.
3. Server vô hiệu hóa R1 và trả access token mới cùng refresh token thay thế R2.
4. SPA cập nhật trạng thái để chỉ dùng R2.
5. Nếu R1 bị sử dụng lại sau khi đã xoay vòng, server có thể nhận diện replay và thu hồi token family hoặc grant liên quan theo chính sách.

~~~mermaid
flowchart TD
    A[SPA giữ refresh token R1] --> B[Gửi R1 đến token endpoint]
    B --> C{R1 hợp lệ và chưa dùng?}
    C -- Có --> D[Vô hiệu hóa R1]
    D --> E[Cấp access token mới và R2]
    E --> F[SPA lưu R2 và bỏ R1]
    C -- Không --> G[Từ chối refresh]
    G --> H{Phát hiện token cũ bị dùng lại?}
    H -- Có --> I[Thu hồi token family theo chính sách]
    H -- Không --> J[Xử lý lỗi grant]
~~~

Rotation yêu cầu client cập nhật token an toàn. Nếu SPA lưu R2 thất bại sau khi server đã vô hiệu hóa R1, ứng dụng có thể mất khả năng refresh và phải yêu cầu đăng nhập lại. Không được tiếp tục dùng R1 hoặc retry vô hạn.

## Đồng bộ refresh giữa nhiều tab

Một browser app có thể mở nhiều tab cùng origin. Nếu tất cả tab dùng chung refresh token R1 và cùng refresh gần một thời điểm, tab đầu có thể đổi R1 thành R2; tab thứ hai gửi lại R1 sẽ bị xem là replay. Với chính sách rotation nghiêm ngặt, điều này có thể khiến cả token family bị thu hồi.

Thiết kế cần có một cơ chế điều phối:

- Dùng single-flight để chỉ một tab hoặc một thành phần thực hiện refresh cho một phiên tại một thời điểm.
- Dùng Web Locks API, SharedWorker hoặc cơ chế phối hợp phù hợp nếu nền tảng hỗ trợ.
- Dùng BroadcastChannel để thông báo trạng thái refresh hoặc yêu cầu tab khác đọc lại trạng thái mới; không phát tán token thô qua channel nếu không cần.
- Nếu dùng storage event để báo thay đổi, chỉ truyền tín hiệu và version/state tối thiểu; không xem localStorage là kho bảo mật.
- Đặt timeout cho khóa và có cách phục hồi nếu tab giữ khóa bị đóng đột ngột.
- Xử lý trường hợp tab bị treo hoặc browser sleep khiến refresh request đến muộn.

Với BFF, backend có thể điều phối refresh theo session/user token record và tránh để từng tab tự refresh. Browser chỉ gửi session cookie; backend chịu trách nhiệm đảm bảo một refresh operation cho một token family.

## Sender-constrained refresh token trong browser

Sender constraint ràng buộc refresh token với một khóa mà client phải chứng minh đang sở hữu. DPoP là cơ chế có thể dùng để tạo proof ký bằng private key cho request token endpoint nếu authorization server hỗ trợ và đã cấp token theo binding đó.

Trong browser, Web Crypto API có thể tạo khóa không xuất được (non-extractable) trong một số môi trường. Điều này làm khó việc trích xuất private key thô, nhưng không giải quyết toàn bộ rủi ro XSS: mã độc chạy cùng origin có thể tìm cách yêu cầu ứng dụng dùng khóa để ký proof hoặc gửi request thay người dùng. Khả năng lưu khóa bền vững và tương thích giữa các trình duyệt cũng cần được kiểm tra.

DPoP chỉ có tác dụng sender constraint khi authorization server ràng buộc refresh token với khóa và xác minh proof trong các request refresh. Thêm header DPoP vào request không tự biến một refresh token bearer đã cấp thành token ràng buộc khóa. Với ứng dụng trình duyệt, cần cân nhắc khả năng hỗ trợ của OP, browser và chính sách khóa; BFF có thể đơn giản hóa việc giữ khóa ở backend.

## Giới hạn vòng đời và quyền của refresh token

Refresh token không nên tồn tại vô thời hạn. Authorization server và client cần áp dụng giới hạn phù hợp:

- **Absolute lifetime**: thời hạn tối đa kể từ lúc token/grant được cấp.
- **Idle lifetime**: thời gian tối đa token không được sử dụng.
- **Rotation**: thay token sau mỗi lần refresh và vô hiệu hóa token cũ.
- **Replay detection**: phát hiện token đã dùng bị sử dụng lại.
- **Scope/resource restriction**: chỉ cho phép refresh trong phạm vi quyền và resource đã cấp.
- **Reauthentication**: yêu cầu người dùng xác thực lại sau khoảng thời gian hoặc trước thao tác nhạy cảm.
- **Revocation**: cho phép người dùng hoặc quản trị viên thu hồi grant/token khi không còn nhu cầu.

Client chỉ yêu cầu scope và resource cần thiết. Refresh token không được dùng để mở rộng scope tùy ý. Nếu người dùng cần quyền mới, ứng dụng phải khởi tạo authorization request mới và xin consent theo chính sách.

Không nhầm thời hạn refresh token với thời hạn session của ứng dụng hoặc phiên SSO tại OP. Browser session có thể hết hạn trước refresh token; refresh token có thể bị thu hồi trong khi session UI vẫn còn cookie. Mỗi lớp cần có timeout và hành vi logout riêng.

## Xử lý lỗi refresh

| Lỗi/tình huống | Hành động của SPA hoặc BFF |
|---|---|
| invalid_grant | Dừng refresh, xóa token/session credential liên quan và yêu cầu người dùng đăng nhập/cấp quyền lại |
| invalid_client | Kiểm tra client registration hoặc cấu hình backend; không retry vô hạn |
| invalid_scope | Kiểm tra scope đã được cấp; không tự yêu cầu quyền rộng hơn |
| Token endpoint timeout/5xx | Retry có giới hạn với backoff và jitter nếu request có thể retry an toàn; tránh gửi đồng thời cùng refresh token |
| Refresh token rotation phát hiện replay | Coi là sự cố credential; dừng tác vụ, yêu cầu xác thực lại và kiểm tra các phiên/tab liên quan |
| API trả 401 invalid_token | Có thể refresh một lần rồi retry request nếu an toàn |
| API trả 403 insufficient_scope | Không refresh liên tục; xử lý thiếu quyền hoặc xin consent mới theo luồng phù hợp |

Không tự động refresh với mọi lỗi API. Token mới không sửa được sai audience, tenant hoặc thiếu scope. Với request thay đổi dữ liệu, chỉ retry sau refresh khi có idempotency key hoặc cơ chế xác định request chưa được thực hiện để tránh thao tác lặp.

## Bảo vệ browser app khỏi XSS

XSS là một trong các rủi ro lớn nhất khi browser app trực tiếp giữ token. Nếu attacker chạy JavaScript cùng origin, họ có thể đọc token trong storage hoặc sử dụng token qua các API mà ứng dụng có quyền gọi. Các biện pháp giảm thiểu:

- Dùng Content Security Policy (CSP) chặt, tránh unsafe-inline và unsafe-eval khi có thể; ưu tiên nonce/hash cho script cần thiết.
- Dùng Trusted Types ở nơi trình duyệt hỗ trợ để giảm DOM XSS.
- Escape và sanitize dữ liệu theo ngữ cảnh khi hiển thị nội dung không tin cậy.
- Tránh API DOM nguy hiểm khi xử lý HTML từ người dùng.
- Kiểm soát dependency, script bên thứ ba, tag manager và thư viện được tải từ CDN.
- Không đưa token vào DOM, URL, query string, fragment, log, analytics hoặc error reporting.
- Giảm quyền và scope của access token; dùng access token thời hạn phù hợp.
- Không lưu refresh token dài hạn trong localStorage nếu có thể chọn BFF hoặc phương án an toàn hơn.
- Có quy trình cập nhật khẩn cấp khi phát hiện XSS hoặc dependency bị xâm phạm.

HttpOnly cookie trong BFF giảm khả năng JavaScript trích xuất session identifier, nhưng XSS vẫn có thể gửi request đến BFF bằng session của người dùng. Do đó CSP, kiểm soát nội dung và chống CSRF vẫn cần thiết.

## Không phụ thuộc silent iframe để refresh phiên

Một số ứng dụng cũ dùng hidden iframe với prompt=none để thử lấy authorization response khi phiên OP còn tồn tại. Cách này phụ thuộc cookie của OP trong ngữ cảnh bên thứ ba. Các trình duyệt hiện đại có thể chặn hoặc phân vùng third-party cookies, khiến silent authentication thất bại dù người dùng vẫn đăng nhập ở OP.

Không nên coi silent iframe là cơ chế refresh token chính hoặc giả định nó luôn hoạt động. Với SPA, dùng refresh token nếu provider hỗ trợ và chính sách cho phép, hoặc yêu cầu người dùng tương tác lại khi cần. Với kiến trúc phù hợp, BFF giữ phiên server-side và thực hiện token refresh ở backend.

## Logout, thu hồi và xóa token trong browser

Khi người dùng logout:

1. Ngăn ứng dụng gửi request mới bằng session/token hiện tại.
2. Nếu có refresh token và provider hỗ trợ, gửi token đến revocation endpoint theo chính sách.
3. Xóa token khỏi memory/storage/cache và dừng các tác vụ nền.
4. Với BFF, hủy session server-side rồi xóa cookie session ở browser.
5. Nếu người dùng chọn logout SSO, khởi tạo RP-Initiated Logout tại OP theo khả năng provider.
6. Hiển thị kết quả chính xác; không tuyên bố access token đã bị chặn tức thời nếu API không có introspection, denylist hoặc cơ chế trạng thái phù hợp.

Xóa refresh token khỏi localStorage hoặc memory chỉ xóa bản sao của browser. Nếu token đã bị sao chép, nó vẫn có thể được dùng cho đến khi provider thu hồi hoặc token hết hiệu lực. Thu hồi refresh token cũng không bảo đảm JWT access token đã phát hành lập tức bị resource server từ chối.

## Ví dụ: SPA quản lý lịch

Một SPA cần đọc lịch của người dùng và có provider hỗ trợ refresh token rotation:

1. SPA đăng ký như public client, dùng Authorization Code Flow với PKCE S256 và chỉ yêu cầu scope đọc lịch cần thiết.
2. OP xác thực người dùng và xử lý consent. Nếu policy cho phép offline access, OP có thể cấp refresh token.
3. SPA giữ access token trong memory và refresh token theo cơ chế storage đã đánh giá; không nhúng client secret.
4. Khi access token gần hết hạn, một tab giành quyền refresh. Các tab khác chờ trạng thái hoàn tất thay vì gửi cùng refresh token.
5. SPA gửi refresh token hiện tại đến token endpoint. OP xoay token R1 thành R2; SPA cập nhật R2 trước khi cho phép refresh tiếp.
6. Nếu tab khác gửi lại R1, OP có thể phát hiện replay và thu hồi token family. Ứng dụng dừng các request phụ thuộc token và yêu cầu đăng nhập lại.
7. Khi người dùng logout, SPA dừng tác vụ, gọi revocation nếu được hỗ trợ, xóa credential cục bộ và thực hiện OP logout nếu người dùng chọn.

Nếu ứng dụng chuyển sang BFF, refresh token được giữ ở backend; browser chỉ giữ session cookie. Backend thực hiện refresh có điều phối và kiểm soát quyền API. Đây thường là phương án dễ quản lý hơn khi cần bảo vệ refresh token dài hạn.

## Checklist triển khai

- [ ] Đăng ký SPA là public client; không nhúng client secret.
- [ ] Dùng Authorization Code Flow với PKCE S256.
- [ ] Đánh giá BFF trước khi đưa refresh token dài hạn vào browser.
- [ ] Nếu public browser client nhận refresh token, dùng rotation hoặc sender constraint theo yêu cầu bảo mật hiện hành.
- [ ] Đặt absolute lifetime, idle lifetime và scope/resource giới hạn.
- [ ] Không coi localStorage, sessionStorage hoặc IndexedDB là kho bí mật chống XSS.
- [ ] Điều phối refresh giữa nhiều tab để tránh dùng lại token đã xoay vòng.
- [ ] Không phát tán token thô qua BroadcastChannel hoặc storage event.
- [ ] Bảo vệ browser app bằng CSP, Trusted Types, output encoding và quản lý dependency.
- [ ] Với BFF, giữ token server-side, cookie Secure/HttpOnly/SameSite và chống CSRF.
- [ ] Không dựa vào silent iframe/third-party cookies như cơ chế refresh duy nhất.
- [ ] Chỉ gửi refresh token đến token endpoint qua TLS.
- [ ] Xử lý invalid_grant/replay bằng cách dừng refresh và yêu cầu xác thực lại.
- [ ] Logout phải phân biệt xóa session, revoke token và logout SSO.
- [ ] Không ghi token vào URL, console, log, analytics hoặc crash report.

## Tự kiểm tra

1. Vì sao SPA là public client và không thể bảo vệ client secret?
2. BFF giữ refresh token ở đâu và browser giữ loại credential nào?
3. Vì sao localStorage, sessionStorage và IndexedDB không chống được XSS?
4. Refresh token rotation phát hiện việc dùng lại token cũ như thế nào?
5. Vì sao nhiều tab cùng refresh một token có thể bị xem là replay?
6. DPoP sender constraint trong browser có giới hạn gì khi XSS có thể điều khiển ứng dụng?
7. Vì sao HttpOnly cookie không tự giải quyết XSS và CSRF?
8. Vì sao không nên phụ thuộc hidden iframe và third-party cookies để duy trì phiên?
9. Thu hồi refresh token và xóa token trong browser khác nhau như thế nào?

Người học nắm vững bài này khi có thể chọn giữa BFF và SPA giữ token trực tiếp, giải thích rủi ro lưu refresh token trong browser, thiết kế rotation/đồng bộ nhiều tab, đặt giới hạn vòng đời và triển khai logout/thu hồi đúng phạm vi.
