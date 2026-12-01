# Luồng người dùng, trình duyệt, Keycloak và API tài nguyên

Khi người dùng bấm “Đăng nhập”, trình duyệt có thể đổi qua vài địa chỉ trước khi quay về ứng dụng. Khi người dùng bấm “Xem đơn hàng”, trình duyệt hoặc backend lại gửi một lời gọi API. Hai chuỗi tương tác này có mục đích khác nhau: chuỗi đầu thiết lập danh tính và trạng thái đăng nhập; chuỗi sau truy cập tài nguyên theo quyền được cấp.

Bài học xây dựng một mô hình xuyên suốt, độc lập ngôn ngữ lập trình, để đọc được luồng đó. Ví dụ chính dùng OpenID Connect với Authorization Code và PKCE. Đây là mô hình minh họa: chi tiết triển khai cần tuân theo loại client, thư viện giao thức và cấu hình Keycloak của môi trường.

## 1. Nhận diện các tác nhân trước khi đọc luồng

Giả sử hệ thống gồm các địa chỉ minh họa:

```text
Ứng dụng: https://shop.example.test
Keycloak:  https://login.example.test
API:       https://api.example.test
Realm:     commerce
Client:    shop-web
```

Miền `.test` dùng để minh họa; không đại diện cho dịch vụ đang chạy.

| Tác nhân | Trách nhiệm | Không nên nhầm với |
| --- | --- | --- |
| Người dùng | Đưa ra thao tác và hoàn thành các bước xác thực | Một HTTP client máy với máy |
| Trình duyệt | Hiển thị trang, giữ cookie theo chính sách trình duyệt, theo chuyển hướng | Authorization server hoặc điểm quyết định quyền cuối cùng |
| Ứng dụng/client | Bắt đầu đăng nhập, xử lý kết quả giao thức, tạo trải nghiệm người dùng | Chỉ phần giao diện đang hiển thị |
| Keycloak | Xác thực hoặc liên kết xác thực, quản lý phiên, phát hành kết quả giao thức | Nơi tự động thực thi mọi quy tắc nghiệp vụ của API |
| API tài nguyên | Xác minh quyền truy cập và xử lý tài nguyên | Trang đăng nhập hoặc token endpoint |

Trong ứng dụng web có backend, client bao gồm thành phần server. Trong SPA, mã chạy trong trình duyệt có thể đảm nhiệm vai trò client OIDC. Vì vậy phải hỏi **thành phần nào xử lý callback, đổi code và giữ token**, thay vì chỉ nói “frontend đăng nhập”.

## 2. Hai loại kênh giao tiếp

### Kênh đi qua trình duyệt

Các chuyển hướng từ ứng dụng tới Keycloak và từ Keycloak về callback của ứng dụng là giao tiếp đi qua user agent. Người dùng có thể thấy URL và trang chuyển đổi. Các dữ liệu đi qua kênh này có thể xuất hiện trong lịch sử, log hoặc công cụ trình duyệt nếu xử lý không đúng.

Authorization code được thiết kế ngắn hạn và dùng một lần trong giao dịch hợp lệ. Dù vậy, nó vẫn là dữ liệu nhạy cảm của giao dịch đăng nhập: không ghi log tràn lan hoặc coi việc lộ code là vô hại.

### Kênh gọi trực tiếp endpoint

Client gọi token endpoint để đổi code lấy token. Với client có backend, đây thường là lời gọi từ server ứng dụng tới Keycloak qua TLS. Trình duyệt không cần nhận access token nếu kiến trúc backend giữ token và chỉ cấp phiên ứng dụng cho trình duyệt.

Với SPA, chính mã trong trình duyệt có thể gọi token endpoint theo cơ chế được hỗ trợ. Do đó, “gọi token endpoint” không đồng nghĩa luôn là server với server. Việc có backend và việc client giữ được bí mật là các đặc điểm phải xác định rõ.

## 3. Bức tranh toàn luồng với backend ứng dụng

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant A as Backend ứng dụng
    participant K as Keycloak
    participant R as API tài nguyên
    U->>B: Mở trang đơn hàng
    B->>A: GET /orders
    A-->>B: Chuyển hướng tới đăng nhập Keycloak
    B->>K: Authorization request
    K-->>B: Trang hoặc tương tác xác thực
    U->>B: Hoàn thành xác thực
    B->>K: Gửi kết quả tương tác
    K-->>B: Chuyển về callback với code và state
    B->>A: GET /oidc/callback?code=...&state=...
    A->>K: Đổi code, kèm PKCE verifier và xác thực client khi áp dụng
    K-->>A: Token response
    A->>A: Kiểm chứng kết quả và tạo phiên ứng dụng
    A-->>B: Cookie phiên ứng dụng và trang đơn hàng
    B->>A: Yêu cầu dữ liệu bằng phiên ứng dụng
    A->>R: Gọi API bằng access token
    R->>R: Xác minh token và kiểm tra quyền trên đơn hàng
    R-->>A: Dữ liệu được phép
    A-->>B: Kết quả hiển thị
```

Sơ đồ giản lược các bước tương tác và không biểu diễn mọi cơ chế chống giả mạo yêu cầu, lưu phiên hoặc xử lý lỗi. Điểm cần giữ là **callback nhận code**, **token endpoint cấp token** và **API tiếp nhận access token phù hợp**.

## 4. Bước 1 — Ứng dụng bắt đầu một giao dịch đăng nhập

Ứng dụng phát hiện chưa có phiên hợp lệ, tạo dữ liệu cho giao dịch rồi chuyển trình duyệt tới authorization endpoint. Một yêu cầu minh họa sau khi ngắt dòng cho dễ đọc:

```http
GET /realms/commerce/protocol/openid-connect/auth?
    client_id=shop-web&
    response_type=code&
    scope=openid%20profile&
    redirect_uri=https%3A%2F%2Fshop.example.test%2Foidc%2Fcallback&
    state=RANDOM_TRANSACTION_STATE&
    nonce=RANDOM_NONCE&
    code_challenge=BASE64URL_SHA256_OF_VERIFIER&
    code_challenge_method=S256
Host: login.example.test
```

Đây là biểu diễn giải thích các tham số, chưa phải một request hoàn chỉnh để gửi trực tiếp. Giá trị ngẫu nhiên phải được sinh bằng nguồn ngẫu nhiên mật mã, gắn với giao dịch hiện tại và kiểm tra theo giao thức.

| Tham số | Ý nghĩa trong ví dụ |
| --- | --- |
| `client_id` | Xác định đăng ký client tại Keycloak |
| `response_type=code` | Yêu cầu Authorization Code Flow |
| `scope=openid` | Thể hiện yêu cầu OIDC |
| `redirect_uri` | Địa chỉ callback được đăng ký và cho phép |
| `state` | Liên kết phản hồi với giao dịch ứng dụng đã khởi tạo |
| `nonce` | Giá trị gắn yêu cầu xác thực với ID token; cần kiểm tra khi được sử dụng |
| `code_challenge` | Giá trị dẫn xuất từ PKCE verifier, để ràng buộc bước đổi code |

Client cần giữ trạng thái giao dịch theo cách an toàn phù hợp kiến trúc. Không đưa `client_secret` vào URL đăng nhập. Không đặt PKCE verifier vào authorization request; bước này chỉ gửi challenge.

Các endpoint của Keycloak có thể được lấy từ tài liệu discovery tại `/realms/{realm}/.well-known/openid-configuration`. Tài liệu công bố authorization endpoint, token endpoint và thông tin giao thức liên quan. Xem [các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

## 5. Bước 2 — Trình duyệt tương tác với Keycloak

Keycloak xử lý yêu cầu cho client đã đăng ký. Nếu chưa có phiên thích hợp, server yêu cầu xác thực theo luồng cấu hình: mật khẩu, MFA, phương thức không mật khẩu hoặc chuyển sang IdP liên kết.

Trong luồng chuyển hướng này, ứng dụng không cần thu mật khẩu Keycloak. Người dùng nhập credential tại điểm xác thực được thiết kế. Trình duyệt vẫn phải bảo đảm đang kết nối tới đúng origin tin cậy; trang có giao diện giống trang đăng nhập không phải bằng chứng về tính xác thực của server.

Nếu phiên SSO đã tồn tại và đáp ứng yêu cầu, Keycloak có thể hoàn tất bước này mà không cần nhập lại credential. Tuy nhiên, chính sách, yêu cầu xác thực lại hoặc required action có thể làm phát sinh tương tác bổ sung.

Trong trường hợp liên kết IdP, luồng có thể trở thành:

```text
Ứng dụng → Keycloak → IdP ngoài → Keycloak → callback ứng dụng
```

Ứng dụng vẫn cần kiểm chứng kết quả do Keycloak phát hành theo hợp đồng tích hợp của nó. Không tự tin cậy một phản hồi từ IdP ngoài chưa được gắn vào quan hệ tin cậy được cấu hình.

## 6. Bước 3 — Callback nhận kết quả qua trình duyệt

Khi yêu cầu thành công, trình duyệt được chuyển về callback đã cho phép:

```http
GET /oidc/callback?code=ONE_TIME_CODE&state=RANDOM_TRANSACTION_STATE
Host: shop.example.test
```

Client phải xử lý callback như một điểm nhận dữ liệu không tin cậy cho tới khi các kiểm tra giao thức hoàn tất. Cần đối chiếu giao dịch, trạng thái và lỗi theo thư viện OIDC đang dùng; không mở phiên đăng nhập chỉ vì query string có `code`.

Client cũng phải xử lý phản hồi thất bại, chẳng hạn người dùng hủy hoặc server trả lỗi. Không cố đổi một giá trị `error` thành code và không lặp chuyển hướng vô hạn.

Authorization code là kết quả trung gian, không phải access token. Nó không cho API biết người gọi được quyền đọc đơn hàng. Trình duyệt chỉ đang vận chuyển code về nơi client đã đăng ký nhận phản hồi.

## 7. Bước 4 — Client đổi code tại token endpoint

Client gửi code tới Keycloak qua kết nối TLS. Ví dụ phần thân request, ở dạng dễ đọc:

```http
POST /realms/commerce/protocol/openid-connect/token
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=shop-web&
code=ONE_TIME_CODE&
redirect_uri=https%3A%2F%2Fshop.example.test%2Foidc%2Fcallback&
code_verifier=ORIGINAL_RANDOM_VERIFIER
```

Một confidential client còn phải xác thực bằng phương thức đã đăng ký; ví dụ trên cố ý không giả định phương thức cụ thể. Public client không được cấp khả năng giữ secret chỉ bằng cách nhúng một chuỗi vào mã giao diện.

PKCE giúp ràng buộc việc đổi code với bên có verifier tương ứng challenge trong giao dịch. Nó không thay thế việc kiểm tra redirect URI, xử lý giao dịch an toàn hoặc bảo vệ trình duyệt khỏi mã độc.

Token response thành công có thể gồm:

| Giá trị | Bên sử dụng chính | Mục đích |
| --- | --- | --- |
| `id_token` | Client OIDC | Kết quả xác thực người dùng và các claim liên quan |
| `access_token` | Client gửi tới API/resource server | Truy cập tài nguyên theo phạm vi được cấp |
| `refresh_token`, khi được cấp | Client tại token endpoint | Xin token mới theo chính sách |
| `expires_in` | Client | Thông tin về thời hạn access token trong phản hồi |

Client phải kiểm chứng ID token và kết quả giao thức theo hồ sơ áp dụng, gồm các ràng buộc như issuer, audience, thời hạn và nonce khi đã gửi. Cấu trúc và các bước xử lý Authorization Code Flow được định nghĩa trong [OpenID Connect Core, mục 3.1](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth).

## 8. Bước 5 — Ứng dụng tạo phiên của chính nó

Trong mô hình backend, ứng dụng thường giữ token ở phía server và trả cookie phiên ứng dụng cho trình duyệt. Cookie cần được thiết kế với các thuộc tính bảo vệ, thời hạn và cơ chế phòng chống giả mạo yêu cầu phù hợp. Cấu hình `SameSite` phải tương thích luồng đăng nhập thực tế; không chọn giá trị máy móc rồi bỏ qua callback bị lỗi.

Ba dữ liệu có phạm vi khác nhau:

```text
Cookie phiên Keycloak → được trình duyệt gửi theo origin/domain/path của Keycloak
Cookie phiên ứng dụng → được dùng theo phạm vi của ứng dụng
Access token          → được client gửi có chủ đích tới API phù hợp
```

Cookie của Keycloak không phải cookie để mọi API nghiệp vụ đọc. Nếu backend gọi API bằng access token, API xác minh token đó; nó không cần nhận cookie SSO trong trình duyệt.

Một phiên ứng dụng tồn tại cũng không tự chứng minh rằng token backend đang giữ còn hợp lệ. Ứng dụng phải quản lý thời hạn, lỗi refresh và các trạng thái kết thúc phiên.

## 9. Bước 6 — API xác minh và xử lý tài nguyên

Một yêu cầu nghiệp vụ điển hình:

```http
GET /orders/123
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN
```

API cần hoàn tất hai lớp kiểm tra trước khi trả dữ liệu:

1. **Chấp nhận bằng chứng truy cập**: token đúng loại, đúng issuer, phù hợp audience, còn hiệu lực và được xác minh bằng cơ chế được thiết kế.
2. **Cho phép hành động cụ thể**: người gọi có quyền đọc đơn hàng này, đúng tenant hoặc chủ sở hữu và không vi phạm điều kiện nghiệp vụ.

Nếu access token là JWT và API được cấu hình xác minh cục bộ, API có thể dùng khóa công khai tin cậy đã cache từ JWKS. Không nhất thiết gọi Keycloak trong mọi request. Nếu hệ thống dùng introspection hoặc cơ chế đánh giá từ xa, cần tính tới độ trễ, khả dụng và contract riêng của cơ chế đó.

Một token có chữ ký đúng vẫn phải bị từ chối nếu dành cho một API khác. Một token hoàn toàn hợp lệ vẫn có thể không được đọc `/orders/123` khi đơn hàng thuộc người dùng hoặc tenant khác.

Không gửi refresh token thay access token tới API. Không ghi toàn bộ header `Authorization` vào log để chẩn đoán lỗi.

## 10. Luồng thay đổi theo kiến trúc client

| Mô hình | Ai nhận callback và đổi code? | Token thường ở đâu? | Đường tới API |
| --- | --- | --- | --- |
| Web có backend/BFF | Backend ứng dụng | Phía server theo thiết kế phiên | Trình duyệt gọi backend; backend gọi API |
| SPA trực tiếp dùng OIDC | Mã client trong trình duyệt | Trong môi trường trình duyệt theo cơ chế của thư viện | Trình duyệt gửi access token tới API |
| Ứng dụng di động | Client trên thiết bị, dùng user agent theo mô hình giao thức | Kho lưu trữ phù hợp của thiết bị | Ứng dụng gọi API |
| Dịch vụ tự động | Không có callback đăng nhập người dùng trong Client Credentials | Tiến trình dịch vụ | Dịch vụ gửi token tới API |

Với SPA, CORS là chính sách của trình duyệt kiểm soát việc JavaScript đọc phản hồi giữa các origin. CORS không thay thế xác thực hoặc phân quyền tại API; công cụ ngoài trình duyệt vẫn có thể gửi request.

Với backend/BFF, giảm việc để token xuất hiện trong trình duyệt không tự xóa mọi rủi ro. Cookie phiên, CSRF, XSS và việc bảo vệ backend vẫn phải được xử lý.

Với Client Credentials, không có người dùng đang bấm đăng nhập. API phải phân biệt danh tính workload với danh tính con người và không giả định token dịch vụ đại diện cho một nhân viên cụ thể.

## 11. Các điểm lỗi và nơi cần quan sát

| Hiện tượng | Khu vực cần kiểm tra đầu tiên | Dữ liệu quan sát phù hợp |
| --- | --- | --- |
| Không tới được trang đăng nhập | DNS, TLS, URL Keycloak hoặc proxy | Hostname, mã lỗi kết nối, correlation ID |
| Keycloak từ chối yêu cầu đăng nhập | Client, redirect URI, tham số giao thức | Mã lỗi và cấu hình được phép, không sao chép credential |
| Callback không khớp giao dịch | State, cookie giao dịch, mở nhiều tab, session | ID giao dịch nội bộ và thời điểm |
| Đổi code thất bại | Code đã dùng/hết hạn, PKCE, redirect URI, xác thực client | Mã lỗi token endpoint và dấu vết giao dịch đã che dữ liệu nhạy cảm |
| API trả 401 | Token thiếu/sai/hết hạn, issuer, audience, khóa | Lý do xác minh được kiểm soát, không ghi token thô |
| API trả 403 | Quyền, tenant, sở hữu tài nguyên, chính sách | Chủ thể nội bộ, thao tác, tài nguyên và kết quả quyết định |
| Logout xong nhưng API còn truy cập được | Vòng đời token, phiên ứng dụng, cách API xác minh | Thời hạn token và trạng thái các phiên liên quan |

Không sửa bằng cách tắt xác minh chữ ký, bỏ kiểm tra audience hoặc cho phép mọi redirect URI. Các điều chỉnh đó có thể che triệu chứng nhưng làm mất ranh giới tin cậy của luồng.

## 12. Bài tập đọc luồng từ bằng chứng

Vẽ một sơ đồ gồm trình duyệt, ứng dụng, Keycloak và API, rồi đánh dấu:

1. Request nào do trình duyệt gửi và request nào do backend gửi?
2. Tại đâu credential người dùng được nhập?
3. Ai tạo và ai kiểm tra `state`, `nonce` và PKCE verifier?
4. Code đi qua đâu; token được giữ ở đâu?
5. Cookie nào gửi tới ứng dụng, cookie nào gửi tới Keycloak?
6. API xác minh token bằng khóa cục bộ hay cơ chế từ xa?
7. Điều kiện nào khiến một người đã đăng nhập vẫn bị từ chối đọc tài nguyên?
8. Khi Keycloak tạm gián đoạn, request nào vẫn có thể xử lý và request nào cần kết nối lại?

Thử thay Authorization Code bằng ID token trong lời gọi API trên sơ đồ: nếu mô hình vẫn coi đó là các dữ liệu có thể đổi chỗ tùy ý thì cần xem lại hợp đồng giữa client và resource server. Một luồng đúng phải làm rõ mục đích, nơi nhận và điểm kiểm chứng của từng bằng chứng từ đầu đến cuối.