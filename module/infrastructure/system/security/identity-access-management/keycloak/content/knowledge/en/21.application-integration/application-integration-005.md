# Backend for Frontend cùng quản lý token tại máy chủ

## Mục tiêu và bối cảnh

Một ứng dụng web có thể dùng Backend for Frontend – BFF để xử lý đăng nhập OIDC và các lời gọi API ở phía server. Trình duyệt sử dụng cookie phiên của ứng dụng; BFF giữ access token và refresh token, rồi gắn access token thích hợp khi gọi API downstream.

Mô hình này phù hợp khi đội phát triển muốn tập trung trách nhiệm OAuth/OIDC và quản lý token tại backend. Nó cũng đưa thêm trách nhiệm vận hành vào BFF: bảo vệ phiên, chống CSRF, giữ token an toàn, kiểm soát proxy và đồng bộ trạng thái giữa nhiều node.

Sau bài học, người học có thể:

- Mô tả luồng đăng nhập và gọi API qua BFF với Keycloak.
- Tách phiên trình duyệt, phiên ứng dụng và vòng đời token.
- Thiết kế cookie cùng kho phiên phía server.
- Xử lý refresh, logout, lỗi và khả năng mở rộng mà không đưa token về frontend.
- Nhận ra các lỗi CSRF, proxy tùy ý và dùng token máy thay quyền người dùng.

Các ví dụ độc lập với ngôn ngữ và framework.

## 1. BFF đóng vai client OIDC cho frontend

Trong mô hình đang xét, BFF có ba trách nhiệm chính:

1. Tham gia luồng đăng nhập với Keycloak như một confidential client.
2. Quản lý access token và refresh token gắn với phiên người dùng tại server.
3. Chuyển tiếp các thao tác API đã được cho phép tới resource server, kèm token đúng.

Đây là mô hình BFF được mô tả trong [RFC 10017, phần Backend for Frontend](https://www.ietf.org/ietf-ftp/rfc/rfc10017.html#section-6.1).

Một cách triển khai dễ kiểm soát origin là:

```text
https://portal.example.test/              frontend
https://portal.example.test/bff/login    bắt đầu đăng nhập
https://portal.example.test/bff/callback callback OIDC
https://portal.example.test/bff/orders   API của BFF phục vụ frontend
```

BFF gọi tới API nội bộ hoặc API được cấu hình, chẳng hạn `https://orders-api.internal.example.test`. Trình duyệt không cần được phát access token để gọi trực tiếp API đó trong mô hình này.

| Thành phần | Dữ liệu xác thực cần giữ |
|---|---|
| Trình duyệt | Cookie phiên opaque của ứng dụng; dữ liệu chống CSRF theo cơ chế đã chọn |
| BFF | Token, thông tin phiên và credential của confidential client |
| Keycloak | Danh tính, phiên SSO và cấu hình client/realm |
| API downstream | Cấu hình xác thực access token và chính sách phân quyền nghiệp vụ |

Cookie opaque chỉ chứa một mã tham chiếu ngẫu nhiên tới phiên. Việc đóng gói access token và refresh token vào cookie, kể cả cookie mã hóa, không phải mô hình lưu token tại server đang được hướng dẫn trong bài này.

## 2. Luồng đăng nhập từ trình duyệt tới Keycloak

Một luồng Authorization Code với PKCE có thể diễn ra như sau:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Browser as Trình duyệt
    participant BFF as Backend for Frontend
    participant KC as Keycloak
    participant Store as Kho phiên server
    User->>Browser: Chọn đăng nhập
    Browser->>BFF: Bắt đầu giao dịch đăng nhập
    BFF->>Store: Lưu state, nonce, PKCE và tương quan giao dịch
    BFF-->>Browser: Chuyển hướng tới Keycloak
    Browser->>KC: Authorization request
    KC-->>Browser: Xác thực, MFA nếu policy yêu cầu; trả code
    Browser->>BFF: Callback chứa code và state
    BFF->>Store: Kiểm tra tương quan giao dịch
    BFF->>KC: Đổi code bằng PKCE và client authentication
    KC-->>BFF: ID token, access token, refresh token nếu được cấp
    BFF->>Store: Tạo phiên mới và lưu token được bảo vệ
    BFF-->>Browser: Cookie phiên ứng dụng và chuyển về trang
```

Các việc quan trọng ở callback:

- Chỉ chấp nhận response đúng giao dịch đăng nhập của trình duyệt này.
- Sử dụng state, nonce và PKCE theo thư viện/luồng đã chọn.
- Xác thực kết quả OIDC: issuer, chữ ký, audience, thời hạn và các điều kiện liên quan.
- Không tái sử dụng một mã phiên chưa xác thực làm phiên đã đăng nhập nếu điều đó gây session fixation.
- Chỉ cho chuyển hướng sau đăng nhập đến đích nội bộ hoặc đích nằm trong danh sách được phép.

Dùng thư viện OIDC được duy trì để xử lý giao thức. Đoạn “decode ID token rồi đọc sub” không thay thế việc xác thực callback.

Frontend không cần nhận `access_token`, `refresh_token` hoặc `id_token` trong JSON của callback. Callback nên kết thúc bằng việc thiết lập phiên server và điều hướng về giao diện sạch, tránh để code hoặc thông tin lỗi nhạy cảm tồn tại lâu trong URL/log.

## 3. Cấu hình client Keycloak theo vai trò BFF

Một cấu hình khái niệm:

```text
Realm: workforce
OIDC client: portal-bff
Client authentication: bật cho confidential client
Standard Flow: bật cho Authorization Code
Redirect URI: https://portal.example.test/bff/callback
Post-logout redirect URI: đích cụ thể đã đăng ký
PKCE: S256 theo khả năng và chính sách của deployment
Scope: openid và các scope cần thiết
Audience access token: API downstream được phép nhận token
```

Các tên và URL là ví dụ, không phải cấu hình mặc định của Keycloak. Credential của `portal-bff` được giữ tại môi trường server, qua cơ chế quản lý secret phù hợp; không đưa vào frontend hoặc repository công khai.

Có thể bắt đầu từ discovery của realm:

```text
https://id.example.test/realms/workforce/.well-known/openid-configuration
```

Các endpoint OIDC được Keycloak công bố trong [hướng dẫn OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

Không giả định token của client `portal-bff` tự có audience của mọi API. Cần cấu hình và kiểm tra claim thực tế của access token để API đích xác thực đúng. Scope và role cũng phải được giới hạn theo chức năng mà BFF phục vụ.

Không bật `offline_access` chỉ để người dùng “không bị đăng xuất”. Quyền offline và phiên tương tác có mục đích, vòng đời và yêu cầu thu hồi khác nhau; chỉ cấp khi có nhu cầu đã được thiết kế.

## 4. Cookie phiên và kho token phía server

Ví dụ header cookie phiên:

```http
Set-Cookie: __Host-bff-session=<random-opaque-id>; Path=/; Secure; HttpOnly; SameSite=Strict
```

Ý nghĩa:

- `Secure`: trình duyệt gửi cookie qua HTTPS.
- `HttpOnly`: JavaScript không trực tiếp đọc cookie phiên.
- `SameSite`: hạn chế một số tình huống gửi cookie từ ngữ cảnh khác site.
- Tiền tố `__Host-`: yêu cầu Secure, Path=/ và không có Domain, giúp giới hạn cookie vào host thiết lập nó.

Đây là ví dụ về thuộc tính bảo vệ phiên, không phải mọi chi tiết cấu hình của middleware. Giao dịch OIDC chuyển hướng từ Keycloak về ứng dụng có thể cần cookie tương quan tạm thời hoặc cơ chế giao dịch riêng với hành vi SameSite phù hợp. Phải kiểm chứng luồng login/callback trên trình duyệt thực tế; không hạ bảo vệ cookie phiên một cách tùy tiện khi gặp vòng lặp đăng nhập.

OWASP mô tả các thuộc tính cookie và biện pháp chống session fixation trong [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

Bản ghi phiên phía server có thể chứa các nhóm thông tin:

```json
{
  "session_id_hash": "opaque-reference-hash",
  "issuer": "https://id.example.test/realms/workforce",
  "subject": "user-minh",
  "client_id": "portal-bff",
  "identity_session_reference": "issuer-scoped-session-reference",
  "protected_token_bundle": "server-managed-protected-data",
  "access_token_expires_at": "2026-11-30T09:10:00Z",
  "created_at": "2026-11-30T09:00:00Z",
  "last_activity_at": "2026-11-30T09:05:00Z",
  "absolute_expires_at": "2026-11-30T17:00:00Z",
  "version": 7,
  "status": "active"
}
```

Đây là schema minh họa của ứng dụng. Nó không phải payload token hay cấu trúc session mặc định của Keycloak; các thời hạn cũng chỉ là ví dụ.

Kho phiên cần bảo vệ cả truy cập lẫn dữ liệu lưu trữ. Không để một kho cache công khai trở thành nơi có thể đọc toàn bộ refresh token. Hạn chế quyền của service, bảo vệ kết nối, quản lý khóa nếu mã hóa và tránh đưa token vào log hoặc bản dump phục vụ hỗ trợ.

Các response phiên và dữ liệu cá nhân cần chính sách cache phù hợp, chẳng hạn không để CDN dùng chung cache cho `/bff/session` giữa nhiều người dùng.

## 5. Gọi API: cookie ở đầu vào, access token ở đầu ra

Một request trình duyệt có thể là:

```http
GET /bff/orders
Cookie: __Host-bff-session=<opaque-id>
```

Sau khi kiểm tra phiên, BFF gọi API đích:

```http
GET /orders
Host: orders-api.internal.example.test
Authorization: Bearer <access-token-cua-phien-nguoi-dung>
```

BFF không chuyển tiếp nguyên cookie phiên tới API không cần cookie đó. Nó cũng không tin một header `Authorization` do frontend tự thêm để thay token đang gắn với phiên, trừ khi kiến trúc có chủ ý hỗ trợ một cơ chế xác thực khác với ranh giới rõ ràng.

Pseudocode độc lập framework:

```text
function listOrders(request):
    session = requireActiveServerSession(request.cookie)
    requireAllowedFrontendRequest(request)

    token = tokenManager.getUsableUserAccessToken(
        session = session,
        resourceServer = "orders-api"
    )

    response = trustedHttpClient.send(
        destination = configuredOrdersApi,
        method = GET,
        path = "/orders",
        headers = { Authorization: "Bearer " + token }
    )

    return mapAllowedResponse(response)
```

`getUsableUserAccessToken` là một trách nhiệm khái niệm, không phải API Keycloak có sẵn. Nó phải giữ đúng subject, issuer, audience và phiên; không đổi sang token máy có quyền rộng khi token người dùng không sử dụng được.

API downstream vẫn phải xác thực access token và kiểm tra quyền trên đơn hàng, tenant và hành động cụ thể. BFF có thể thêm kiểm tra ở tầng trải nghiệm, nhưng không làm mất trách nhiệm bảo vệ dữ liệu của API.

## 6. BFF cần chống CSRF vì trình duyệt tự gửi cookie

Việc giữ OAuth token ở server giảm sự tiếp xúc của token với JavaScript, nhưng cookie phiên vẫn được trình duyệt tự gửi. Một trang độc hại có thể cố khiến trình duyệt gửi yêu cầu tạo đơn, đổi thông tin hoặc đăng xuất tới BFF.

Một thiết kế cho thao tác thay đổi trạng thái thường phối hợp:

- Cơ chế CSRF của framework hoặc synchronizer token gắn với phiên.
- Kiểm tra Origin và các tín hiệu request theo danh sách nguồn được phép.
- Thuộc tính SameSite phù hợp.
- Chỉ dùng phương thức thay đổi trạng thái cho thao tác tương ứng; không tạo đơn hay xóa dữ liệu bằng GET.
- Cấu hình CORS chặt chẽ nếu frontend và BFF khác origin.

OWASP lưu ý SameSite là một lớp bảo vệ bổ sung và thường không thay thế được phòng vệ CSRF đầy đủ. Xem [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Ví dụ request frontend có CSRF token theo cơ chế đã chọn:

```javascript
await fetch('/bff/orders', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken
  },
  body: JSON.stringify({ productId: 'p-101', quantity: 1 })
});
```

BFF phải xác minh token đó với phiên trước khi gọi API. `csrfToken` không phải OAuth access token và không được dùng làm credential ở downstream.

CORS chủ yếu kiểm soát khả năng script đọc hoặc thực hiện một số request qua trình duyệt; không nên coi riêng nó là toàn bộ bảo vệ CSRF. Cũng cần phân biệt same-site với same-origin: các subdomain khác nhau có thể cùng site, nên một subdomain không đáng tin cậy vẫn ảnh hưởng thiết kế cookie và CSRF.

BFF cũng không loại bỏ XSS. Script độc hại chạy ngay trong origin của ứng dụng có thể yêu cầu BFF thực hiện thao tác và đọc dữ liệu như frontend hợp lệ. Vẫn cần phòng vệ XSS, CSP phù hợp và kiểm soát những thao tác nhạy cảm.

## 7. Refresh token cần được điều phối như trạng thái dùng chung

BFF có thể làm mới token trước khi access token hết hạn theo một ngưỡng nhỏ đã cấu hình. Không dùng một lịch refresh vô hạn để giữ mọi phiên sống mãi, kể cả khi người dùng đã rời ứng dụng.

Một luồng xử lý khái niệm:

```text
Đọc phiên còn active và token hiện tại.
Nếu access token còn đủ thời hạn: dùng token.
Nếu cần refresh:
    Giành quyền refresh cho phiên bằng cơ chế đồng bộ phù hợp.
    Đọc lại trạng thái để tránh refresh trùng.
    Gọi token endpoint bằng refresh token hiện hành.
    Nếu thành công: cập nhật token bundle nguyên tử.
    Nếu phiên đã đóng hoặc version không còn phù hợp: không phục hồi phiên cũ.
    Nếu refresh bị từ chối vĩnh viễn: kết thúc phiên và yêu cầu đăng nhập lại.
```

Khi có refresh token rotation hoặc chính sách thu hồi/reuse tương ứng, dùng lại refresh token cũ có thể gây lỗi hoặc phản ứng bảo vệ từ máy chủ danh tính. RFC 9700 mô tả các yêu cầu bảo vệ và giới hạn sử dụng refresh token trong [Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14).

Trong nhiều node, khóa trong bộ nhớ của từng tiến trình không đủ nếu hai node cùng refresh một phiên. Cần cơ chế điều phối hoặc cập nhật có kiểm tra version trong kho dùng chung. Khi token endpoint trả token mới, lưu cùng trạng thái liên quan một cách nhất quán; tránh để node chậm ghi lại token cũ.

Phân biệt lỗi:

| Tình huống | Hướng xử lý |
|---|---|
| Refresh bị từ chối vì token không còn hợp lệ | Đóng phiên tương ứng, yêu cầu đăng nhập lại theo luồng rõ ràng |
| Timeout hoặc lỗi mạng tạm thời | Xử lý tạm thời có giới hạn; không mặc định người dùng bị thu hồi quyền |
| Access token vẫn dùng được theo chính sách | Có thể tiếp tục trong phạm vi thời hạn đã thiết kế |
| Không có token đủ điều kiện để gọi API | Không thực hiện thao tác được bảo vệ |

Không tự retry mọi lệnh nghiệp vụ sau một lỗi token. Với tạo đơn hoặc thanh toán, retry có thể lặp tác dụng phụ; cần biết request đã tới API chưa và dùng cơ chế idempotency phù hợp.

## 8. Tách thời hạn phiên BFF, token và phiên SSO Keycloak

Ít nhất có ba vòng đời:

| Vòng đời | Ai quản lý | Ý nghĩa |
|---|---|---|
| Phiên BFF | Ứng dụng | Cookie có còn trỏ đến phiên active không; idle và absolute timeout |
| Access/refresh token | Keycloak và client theo giao thức | Token còn dùng được, còn được làm mới hay không |
| Phiên SSO và client session | Keycloak | Quan hệ đăng nhập tập trung và giới hạn phiên của realm/client |

Cookie còn tồn tại không chứng minh refresh token còn hợp lệ. Access token chưa hết hạn cũng không tự chứng minh phiên BFF vẫn được phép sử dụng. BFF phải kiểm tra trạng thái phiên của mình trước khi gọi API.

Keycloak cho phép quản trị session và token timeout; một thao tác logout không mặc định làm mọi JWT access token đã phát hành biến mất ngay tại các API chỉ xác minh offline. Xem [quản lý phiên trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_user-sessions).

Vì vậy, cần công bố hành vi sau logout/thu hồi và giới hạn độ trễ tương ứng. Với thao tác nhạy cảm, có thể cần kiểm tra lại ngữ cảnh hoặc yêu cầu người dùng xác thực lại theo chính sách, thay vì chỉ kéo dài phiên cục bộ.

### Logout cục bộ và logout SSO

Một thao tác logout ứng dụng nên:

1. Được bảo vệ chống yêu cầu giả mạo theo cách phù hợp.
2. Đánh dấu phiên server đã đóng và gỡ token khỏi phạm vi có thể sử dụng.
3. Xóa cookie với thuộc tính tương ứng.
4. Thực hiện RP-Initiated Logout tại Keycloak nếu yêu cầu sản phẩm là kết thúc cả phiên SSO.
5. Chỉ chuyển hướng về URL đã cho phép.

Nếu hỗ trợ back-channel logout, BFF phải xác minh Logout Token và tìm đúng phiên bằng ngữ cảnh issuer cùng định danh session/subject theo giao thức. Không tin một POST chỉ mang `user_id` rồi xóa phiên. Cơ chế được mô tả trong [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Việc nhận logout và refresh đồng thời cần được xử lý sao cho refresh không tạo lại một phiên đã bị đóng.

## 9. Không xây BFF thành proxy tùy ý

Một endpoint như sau rất nguy hiểm nếu tự gắn token người dùng vào URL do caller chọn:

```text
/bff/proxy?url=https://caller-chosen.example/resource
```

Caller có thể khiến BFF gửi token hoặc dữ liệu tới đích ngoài dự kiến. Một thiết kế tốt hơn định nghĩa tuyến cụ thể:

| Tuyến BFF | Đích được cấu hình | Phương thức cho phép |
|---|---|---|
| `/bff/orders` | Orders API, path `/orders` | GET, POST theo hợp đồng |
| `/bff/orders/{id}` | Orders API, tài nguyên ID đã kiểm tra | GET theo hợp đồng |
| `/bff/profile` | Profile API, path được định nghĩa | GET, PATCH theo quyền |

Giới hạn scheme, host, port, path và method theo kiến trúc. Kiểm soát redirect của HTTP client để không vô tình chuyển token sang host khác; không chuyển tiếp tùy ý cookie, Authorization hoặc header nội bộ do caller cung cấp.

Nếu có nhiều API, chọn token phù hợp với audience của từng API. Không dùng một access token đặc quyền rộng cho mọi upstream chỉ vì cùng BFF gọi.

Với đa tenant, tenant trong route chỉ là tài nguyên caller muốn truy cập. BFF và API phải đối chiếu quyền của subject trên tenant đó, không đổi cấu hình issuer/client chỉ dựa trên chuỗi tenant tùy ý từ request.

## 10. Vận hành BFF trên nhiều node

BFF giữ trạng thái nhạy cảm nên cần thiết kế khả năng sẵn sàng và khả năng khôi phục:

- Kho phiên dùng chung hoặc cơ chế phân phối có chủ đích, với thời hạn và quyền truy cập rõ ràng.
- State, nonce và PKCE transaction còn truy cập được khi callback tới node khác.
- Cơ chế điều phối refresh và logout không chỉ tồn tại trong một process.
- Khóa bảo vệ dữ liệu/cookie và credential client có kế hoạch phân phối, xoay vòng và thu hồi.
- Reverse proxy tạo đúng URL public và chỉ tin forwarding headers từ nguồn đã cấu hình.
- Health check, timeout và giới hạn request không biến lỗi thành hành vi mở quyền.

Sticky session có thể giảm một số tình huống chuyển node nhưng không thay thế mô hình kho phiên và xử lý mất node.

Theo dõi các chỉ số như lỗi callback, phiên không tìm thấy, lỗi refresh, xung đột refresh, latency upstream và tỷ lệ từ chối. Log dùng mã tương quan và định danh nội bộ đủ để điều tra; không ghi bearer token, refresh token, secret hoặc toàn bộ cookie phiên.

BFF trở thành một tầng đi qua của nhiều request nên cần tính toán tài nguyên, giới hạn kích thước upload/download, streaming và thời gian chờ. Nếu có cache, không để kết quả riêng của một subject/tenant được trả cho người khác.

## 11. Các tình huống cần kiểm chứng trước khi triển khai

Bảng này là tiêu chí kiểm chứng thiết kế, không phải kết quả chạy thử một deployment trong phạm vi bài học.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Đăng nhập thành công | Browser có cookie phiên; OAuth token không được trả cho JavaScript |
| Callback sai state hoặc không đúng giao dịch | Không tạo phiên authenticated |
| Cookie bị sửa hoặc phiên đã hết hạn | Không gọi downstream bằng token của phiên đó |
| POST thiếu/sai CSRF token | Bị chặn trước thao tác API |
| Request từ origin không được phép | Không sử dụng phiên để thực hiện thao tác trái phép |
| Nhiều request cần refresh cùng lúc | Token được cập nhật nhất quán, không phát sinh chuỗi refresh trùng ngoài thiết kế |
| Refresh bị từ chối | Phiên được xử lý rõ ràng, không fallback sang service account |
| Callback hoặc request tới node khác | Không mất kiểm tra tương quan hoặc dùng nhầm token |
| Caller cố đổi host proxy | Không gửi token đến đích ngoài danh sách được phép |
| User tenant A yêu cầu tài nguyên tenant B | Bị từ chối theo phân quyền tài nguyên |
| Logout trong lúc refresh | Phiên đã đóng không bị hồi sinh |
| Keycloak hoặc kho phiên tạm lỗi | Không bỏ qua xác thực và phân quyền |

BFF giúp đưa quản lý OAuth token vào server và cung cấp một biên tích hợp rõ cho frontend. Hiệu quả của mô hình phụ thuộc vào việc bảo vệ phiên cookie, dựng các lời gọi downstream có giới hạn, giữ đúng danh tính người dùng và vận hành nhất quán trong toàn bộ vòng đời phiên.