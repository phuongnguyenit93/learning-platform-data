# OAuth 2.0 ở mức khái niệm ủy quyền truy cập giữa các bên

> **Chương:** Danh tính, xác thực và thông tin bí mật  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Hãy tưởng tượng nền tảng bán hàng muốn liên kết với một dịch vụ vận chuyển. Khi nhân viên bấm **“Kết nối tài khoản vận chuyển”**, nền tảng cần được phép đọc và tạo yêu cầu giao hàng trong phạm vi phù hợp, nhưng **không nên yêu cầu nhân viên đưa mật khẩu dịch vụ vận chuyển cho nền tảng bán hàng**. Một hệ thống khác là worker nội bộ đồng bộ trạng thái vận đơn, không có người dùng tương tác, cũng cần được cấp khả năng truy cập API một cách có kiểm soát.

**OAuth 2.0** cung cấp một khuôn khổ ủy quyền để client được cấp một **access token** nhằm truy cập các tài nguyên được bảo vệ theo quyền và chính sách đã xác định. Nó tách vai trò **chủ thể sở hữu/quản lý quyền**, **ứng dụng xin quyền**, **nơi cấp token** và **API bảo vệ dữ liệu**. Nhưng OAuth 2.0 không tự động trả lời mọi câu hỏi về đăng nhập, danh tính người dùng, quyền trên từng đơn hàng hay an toàn khi lưu token; những phần đó phải được thiết kế thêm.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API là **hợp đồng giao tiếp giữa các hệ thống**. Để tích hợp an toàn, cần gắn ủy quyền vào mô hình HTTP request–response, metadata, lỗi, bảo mật, tính tương thích, vận hành và độ tin cậy. Mục tiêu bài là hiểu OAuth 2.0 ở **mức khái niệm và thiết kế hợp đồng**, không phải tự viết một authorization server từ đầu.

Sau bài này, bạn có thể:

1. Phân biệt **authentication** (xác thực danh tính) và **authorization** (quyết định quyền truy cập).
2. Giải thích bốn vai trò trong OAuth 2.0: resource owner, client, authorization server và resource server.
3. Theo dõi luồng **authorization code + PKCE** và **client credentials** theo những bên tham gia.
4. Phân biệt access token, refresh token, authorization code, client credential, scope, audience và quyền tài nguyên.
5. Hiểu vì sao một token hợp lệ **không đồng nghĩa** người gọi có quyền truy cập mọi bản ghi.
6. Mô tả phản hồi `401`, `403`, `WWW-Authenticate` và các lỗi tại token endpoint.
7. Nhận diện các biện pháp cần thiết với redirect URI, state, PKCE, TLS, lưu trữ token, refresh, revocation và ranh giới tin cậy.
8. Viết một hợp đồng API và bộ kiểm thử tối thiểu cho tích hợp giữa người dùng, ứng dụng, API gateway và resource server.

## 1. Vấn đề OAuth 2.0 giúp giải quyết

Trong cách tích hợp thiếu kiểm soát, ứng dụng A có thể yêu cầu người dùng nhập **tên đăng nhập và mật khẩu của dịch vụ B** vào chính A. Khi đó:

- A có thể thấy hoặc lưu mật khẩu, mở rộng rủi ro rò rỉ.
- B khó cấp quyền chỉ để “đọc vận đơn” mà không cho sửa thông tin khác.
- Khi người dùng muốn hủy tích hợp, họ có thể phải đổi mật khẩu.
- Khó tách nhật ký thao tác của ứng dụng A khỏi hành động trực tiếp của người dùng.
- Nhiều client dùng chung credential sẽ khó giới hạn/thu hồi riêng.

OAuth 2.0 thay đổi mô hình: client có thể được cấp **một dạng chứng cứ quyền truy cập** (access token) do authorization server phát hành, theo phạm vi và chính sách của hệ thống cấp quyền. Người dùng — khi có tương tác — xác thực và chấp thuận/chịu quy tắc ủy quyền ở nơi quản lý quyền, thay vì chuyển mật khẩu cho client.

**OAuth không yêu cầu luôn có màn hình người dùng đồng ý.** Authorization server có thể dựa vào chính sách doanh nghiệp, quyền quản trị hoặc loại grant không có resource owner hiện diện để quyết định. Consent là một cách thực hiện, không phải nguyên lý duy nhất.

### 1.1. Cùng là gọi API nhưng nguồn quyền khác nhau

| Tình huống | Ai/cái gì khởi xướng? | Quyền đến từ đâu? |
| --- | --- | --- |
| Nhân viên liên kết phần mềm kho với dịch vụ vận chuyển | Người dùng qua ứng dụng tích hợp | Quy trình ủy quyền gắn với người dùng và chính sách cấp quyền. |
| Worker backend nội bộ gọi API tính cước theo tài khoản ứng dụng | Một dịch vụ không có người dùng trước màn hình | Danh tính client và chính sách truy cập ứng dụng. |
| Ứng dụng di động truy cập hồ sơ của người dùng | Ứng dụng chạy trên thiết bị người dùng | Quy trình authorization code + PKCE phù hợp, cộng quyền tài nguyên. |
| Trang web gọi API sau khi người dùng đăng nhập | Web app/backend | Cần phân biệt session đăng nhập và access token dùng cho API. |

Không được dùng một token “quyền quản trị toàn hệ thống” chỉ để tiết kiệm công tích hợp nếu yêu cầu thực tế chỉ cần đọc vài đơn hàng.

## 2. Bốn vai trò chính trong OAuth 2.0

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Resource owner** | Thực thể có thể cấp hoặc chi phối quyền truy cập tài nguyên được bảo vệ; thường là người dùng trong luồng tương tác. | Nhân viên/chủ tài khoản vận chuyển theo chính sách tổ chức. |
| **Client** | Ứng dụng yêu cầu quyền và dùng access token để gọi API. | Nền tảng bán hàng tích hợp. |
| **Authorization server** | Xử lý việc ủy quyền, xác thực theo cơ chế phù hợp, phát hành token. | Máy chủ định danh/cấp quyền của dịch vụ. |
| **Resource server** | API lưu/cung cấp tài nguyên được bảo vệ và kiểm tra token cùng quyền truy cập. | Shipping API trả danh sách vận đơn. |

Một sản phẩm thực tế có thể triển khai authorization server và resource server trong một tổ chức hoặc một cụm hạ tầng; **vai trò logic vẫn khác nhau**. Resource server không phải nơi client cần gửi mật khẩu người dùng để lấy token.

### 2.1. Sơ đồ quan hệ

```mermaid
flowchart LR
    O[Resource owner] -->|Cho phép theo chính sách| A[Authorization server]
    C[OAuth client] -->|Yêu cầu ủy quyền hoặc token| A
    A -->|Cấp access token| C
    C -->|HTTPS + access token| R[Resource server / API]
    R -->|Kiểm tra token và quyền| R
    R -->|Trả dữ liệu hoặc lỗi| C
```

Sơ đồ đơn giản hóa: trong authorization code flow, **trình duyệt** của resource owner tham gia các lần chuyển hướng; authorization server còn thực hiện authentication người dùng và chính sách consent nếu cần. Với client credentials flow, có thể **không có người dùng** tham gia tại thời điểm cấp token.

### 2.2. Ranh giới tin cậy không được bỏ qua

Client **không** được tự tuyên bố “tôi là admin nên hãy cấp token admin”. Authorization server quyết định các quyền được cấp theo đăng ký client, chính sách tổ chức, resource owner và phương thức cấp token. Resource server xác minh token, rồi **kiểm tra quyền trên tài nguyên đích** bằng dữ liệu có thẩm quyền của mình.

## 3. Authentication không đồng nghĩa authorization

- **Authentication (xác thực):** xác minh một chủ thể là ai hoặc chứng minh một danh tính/khóa theo cơ chế phù hợp.
- **Authorization (phân quyền/ủy quyền):** quyết định chủ thể hoặc ứng dụng được thực hiện hành động nào trên tài nguyên nào.
- **OAuth 2.0:** khuôn khổ **ủy quyền** truy cập tài nguyên, không phải một giao thức xác thực người dùng đầy đủ chỉ nhờ việc có access token.
- **OpenID Connect (OIDC):** một lớp danh tính xây trên OAuth 2.0, định nghĩa **ID token**, thông tin và cơ chế để client xác thực người dùng theo đúng quy trình.

Đừng dùng **access token** dành cho API như **bằng chứng đăng nhập người dùng** tại một ứng dụng khác chỉ vì token trông giống JWT. Nếu cần chức năng “Đăng nhập bằng tài khoản X”, cần thiết kế theo giao thức nhận diện như OIDC, xác thực issuer/audience/nonce và các yêu cầu liên quan.

### 3.1. Ba câu hỏi phải tách nhau

Giả sử có request:

```http
GET /v1/shipments/shp_501 HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token-redacted>
```

Resource server phải phân biệt:

1. **Token có đáng tin và còn hợp lệ đối với API này không?**
2. **Token được cấp khả năng gọi hoạt động nào?** Ví dụ `shipments.read`.
3. **Chủ thể hoặc client có quyền xem cụ thể `shp_501` không?** Ví dụ vận đơn thuộc tenant nào, ai được phép xem, có bị thu hồi quyền không?

Một token hợp lệ với scope `shipments.read` **không được mặc định xem mọi shipment của mọi tenant**.

## 4. Từ quyền nghiệp vụ đến scope và audience

Trong OAuth, **scope** là cách biểu diễn phạm vi quyền truy cập mà client yêu cầu và authorization server có thể cấp. Scope là những chuỗi do hệ thống định nghĩa, ví dụ:

```text
shipments.read
shipments.create
shipments.cancel
orders.read
```

Không có danh mục scope chung bắt buộc mọi API dùng các tên này. Hợp đồng phải giải thích cụ thể mỗi scope cho phép loại thao tác nào, và quyền cấp có phụ thuộc tenant/user/role/trạng thái tài nguyên hay không.

### 4.1. Scope yêu cầu khác scope được cấp

Client có thể **yêu cầu** `shipments.read shipments.create`, nhưng authorization server chỉ **cấp** `shipments.read` theo chính sách. Client phải dựa vào **grant thực tế/token response** và kết quả của API, không mặc định mọi quyền đã yêu cầu đều được cấp.

| Khái niệm | Câu hỏi |
| --- | --- |
| **Requested scope** | Client muốn những khả năng nào? |
| **Granted scope** | Authorization server đã cho phép những khả năng nào? |
| **Audience/resource** | Token được dùng cho **API hoặc nhóm tài nguyên đích nào**? |
| **Subject/client identity** | Token đại diện hoặc gắn với chủ thể/client nào? |
| **Object-level authorization** | Với quyền đó, có được tác động lên bản ghi cụ thể không? |

### 4.2. Audience tránh dùng token sai API

Một access token có thể được phát hành để gọi **Shipping API**, không phải **Payment API**. Nếu cả hai API chỉ kiểm chữ ký mà **không kiểm tra audience/đích phù hợp**, token của một dịch vụ có nguy cơ bị chấp nhận tại dịch vụ khác. Resource server cần kiểm tra token được cấp **cho mình** theo cơ chế và profile token đã triển khai.

**Định dạng token không quyết định toàn bộ thông tin phải có:** JWT access token có thể chứa claim `aud`; opaque token có thể được kiểm tra qua introspection hoặc cơ chế backend tương ứng. Điều quan trọng là **API chấp nhận đúng đối tượng nhận token**.

### 4.3. Scope không thay thế kiểm tra tenant và đối tượng

Hai request cùng token có scope `shipments.read`:

```text
GET /v1/shipments/shp_own_tenant    → Có thể được phép.
GET /v1/shipments/shp_other_tenant  → Phải bị từ chối/ẩn theo policy.
```

Authorization server có thể cấp quyền rộng về **loại thao tác**, nhưng resource server cần quyết định quyền dựa trên **định danh, quan hệ sở hữu, tenant và trạng thái**. Đây là điểm quan trọng để tránh BOLA/IDOR trong API.

## 5. Các hiện vật trong OAuth: không nhầm lẫn

| Hiện vật | Mục đích | Lưu ý |
| --- | --- | --- |
| **Authorization code** | Mã ngắn hạn một lần, dùng đổi lấy token tại token endpoint trong authorization code flow. | Không phải access token; cần được ràng buộc với client/redirect URI và PKCE theo luồng. |
| **Access token** | Chứng cứ ủy quyền mà client trình cho resource server. | Có thời hạn/phạm vi/đích sử dụng; cần bảo vệ khỏi lộ. |
| **Refresh token** | Cho phép client yêu cầu access token mới theo chính sách authorization server. | Không phải token để gọi resource API; có thể không được cấp. |
| **Client credential** | Chứng minh danh tính confidential client với authorization server, ví dụ bí mật hoặc khóa riêng. | Không dùng thay access token khi gọi API nếu API yêu cầu OAuth bearer token. |
| **ID token** | Trong OIDC, cung cấp thông tin xác thực danh tính tới đúng client. | Không dùng như access token để gọi resource server trừ khi giao thức khác quy định riêng. |
| **`state`** | Liên kết yêu cầu ủy quyền với phản hồi chuyển hướng, hỗ trợ chống CSRF và nhầm phiên nếu dùng đúng. | Không phải token truy cập; phải tạo và kiểm tra theo phiên. |
| **PKCE `code_verifier`** | Bí mật ngẫu nhiên tạm thời của lần trao đổi authorization code. | Không phải client secret lâu dài; không chuyển cho resource server. |

Một số token là **bearer token**: ai nắm được token có thể sử dụng trong phạm vi token mà không cần chứng minh thêm khóa của bên nhận, trừ khi có ràng buộc khác. Vì thế access token phải được giữ bí mật và truyền qua kênh an toàn.

### 5.1. JWT hay opaque là lựa chọn triển khai

Ví dụ token giả định:

```text
Bearer <opaque-access-token>
Bearer <JWT-access-token>
```

Client thường **không cần parse** access token để biết quyền hoặc thời hạn ngoài những gì token endpoint/contract công bố. JWT có thể cho resource server xác minh chữ ký và claim cục bộ; opaque token có thể cần introspection hoặc cơ chế tra cứu khác. **JWT chỉ là định dạng**, không tự đồng nghĩa với token hợp lệ hay cơ chế cấp quyền an toàn.

## 6. Các luồng cấp quyền cần biết ở mức nền tảng

| Luồng/grant | Kịch bản điển hình | Đặc trưng |
| --- | --- | --- |
| **Authorization Code + PKCE** | Web app, mobile app, desktop app có người dùng đi qua authorization server. | Chuyển hướng người dùng; nhận code rồi đổi token; PKCE giảm nguy cơ code interception. |
| **Client Credentials** | Backend/service-to-service không có user tham gia trực tiếp. | Client xác thực với authorization server và nhận token theo quyền ứng dụng. |
| **Refresh Token** (sử dụng grant refresh token khi được cấp) | Duy trì quyền truy cập mà không bắt user ủy quyền lại ở mỗi lần token hết hạn. | Phụ thuộc chính sách refresh, rotation, revoke và loại client. |
| **Device Authorization Grant** (mở rộng nếu được hỗ trợ) | Thiết bị hạn chế khả năng nhập liệu như TV/CLI. | Người dùng hoàn tất bước tương tác trên thiết bị khác; phải tuân thủ flow tương ứng. |
| **Implicit Grant** | Cách cấp access token trực tiếp qua trình duyệt trong mô hình cũ. | **Không nên chọn cho ứng dụng mới**; thường ưu tiên authorization code + PKCE. |
| **Resource Owner Password Credentials** | Cách cũ đưa mật khẩu người dùng cho client. | **Không dùng cho thiết kế mới**; đi ngược mục tiêu giảm chia sẻ mật khẩu và có rủi ro cao. |

Không chọn flow theo tên framework hoặc vì ví dụ SDK cũ dùng nó. Hãy đánh giá client có giữ được bí mật không, có người dùng không, ai là resource owner, token dùng cho API nào và yêu cầu bảo mật hiện tại.

## 7. Authorization Code + PKCE: tổng quan luồng có người dùng

Giả sử người dùng đang ở ứng dụng quản trị đơn hàng và muốn cho ứng dụng đọc vận đơn từ shipping provider.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt / ứng dụng
    participant C as OAuth client
    participant A as Authorization server
    participant R as Shipping API
    U->>C: Chọn Kết nối dịch vụ vận chuyển
    C->>C: Tạo state, code_verifier, code_challenge
    C->>B: Chuyển đến authorization endpoint
    B->>A: Authorization request + client_id + scope + state + PKCE challenge
    A->>U: Xác thực và áp chính sách/consent nếu cần
    U->>A: Hoàn tất bước được yêu cầu
    A-->>B: Redirect về URI đã đăng ký với code và state
    B->>C: Chuyển code/state đến client
    C->>C: Xác minh state và phiên yêu cầu
    C->>A: Token request + code + code_verifier + client auth nếu cần
    A->>A: Xác minh code, client, redirect và PKCE
    A-->>C: Access token, thời hạn, scope; refresh token nếu cấp
    C->>R: GET /v1/shipments + Authorization Bearer
    R->>R: Xác minh token, scope và quyền trên dữ liệu
    R-->>C: 200 hoặc lỗi 401/403 phù hợp
```

**Luồng ở mức khái niệm:** với ứng dụng browser-only/mobile, phần quản lý verifier, cách nhận redirect và lưu token phải phù hợp kiến trúc của **public client**. Với web app có backend, bước đổi token thường được thực hiện từ backend. PKCE có thể được dùng cho cả public và confidential clients; nó **không tự xác thực danh tính public client**.

### 7.1. Chuyển hướng tới authorization endpoint

Request ví dụ, tên miền và định danh đều giả định:

```http
GET /oauth2/authorize?response_type=code&client_id=shipping-console&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=shipments.read%20shipments.create&state=st_Kr8qX5A4Y9&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256 HTTP/1.1
Host: auth.shipping.example.test
```

Những tham số chính:

- `response_type=code`: muốn nhận authorization code.
- `client_id`: định danh đăng ký của client, **không phải bí mật**.
- `redirect_uri`: URI phản hồi đã đăng ký/được cho phép theo chính sách.
- `scope`: những khả năng client yêu cầu.
- `state`: giá trị ngẫu nhiên do client tạo và ràng buộc với phiên ủy quyền.
- `code_challenge` và `code_challenge_method=S256`: challenge từ `code_verifier` để xác minh ở bước đổi code.

Giá trị `state` trong ví dụ chỉ để minh họa; triển khai cần giá trị khó đoán, đủ entropy và cơ chế xác minh/gắn phiên đáng tin. **Không dùng giá trị cố định như `state=123` cho production**.

### 7.2. PKCE bảo vệ điều gì?

Client tạo **`code_verifier` ngẫu nhiên đủ mạnh**, tính `code_challenge` theo `S256` rồi gửi challenge khi xin authorization code. Khi đổi code thành token, client phải trình `code_verifier`. Authorization server kiểm tra verifier khớp challenge đã gắn với authorization code.

Ý nghĩa: nếu kẻ tấn công chặn được **authorization code** nhưng không có `code_verifier`, việc đổi code sang token khó thành công hơn. PKCE **không thay thế** kiểm tra redirect URI, state/chống CSRF, TLS, xác thực confidential client hoặc bảo vệ token sau khi cấp.

### 7.3. Authorization server chuyển mã về redirect URI

Sau khi xử lý quyền, authorization server có thể redirect:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=AUTH_CODE_REDACTED&state=st_Kr8qX5A4Y9
Cache-Control: no-store
```

Client phải:
1. Kiểm tra `state` đúng với phiên ủy quyền đã bắt đầu;
2. Không chấp nhận code gắn với phiên/người dùng khác;
3. Đổi code tại **token endpoint** theo luồng phù hợp;
4. Không ghi code/raw token vào analytics, URL log công khai hoặc ticket;
5. Không sử dụng code làm token gọi API.

Authorization code có thời hạn ngắn và dùng một lần theo các yêu cầu của luồng. Redirect URI cần được kiểm tra chặt chẽ để tránh chuyển code sang địa chỉ của kẻ khác.

### 7.4. Đổi code lấy token

Ví dụ public client (không dùng `client_secret`):

```http
POST /oauth2/token HTTP/1.1
Host: auth.shipping.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=AUTH_CODE_REDACTED&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&client_id=shipping-console&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

Cặp `code_verifier`/`code_challenge` trong ví dụ minh họa một cặp hợp lệ cho PKCE `S256`. Token endpoint còn kiểm tra code đúng client, redirect URI theo quy tắc đã gắn và những điều kiện khác.

Với **confidential client**, authorization server còn yêu cầu cơ chế **client authentication** thích hợp theo cách đăng ký, chẳng hạn client secret qua phương thức được hỗ trợ hoặc chữ ký bằng khóa riêng. Không sao chép mẫu public client rồi bỏ bước xác thực confidential client.

Response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_REDACTED",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipments.read shipments.create",
  "refresh_token": "REFRESH_TOKEN_REDACTED"
}
```

Các trường, phạm vi và thời gian là **minh họa**. `refresh_token` **không bắt buộc luôn được cấp**. Không công khai token thật trong tài liệu, log, bản chụp màn hình hoặc code mẫu. Nếu dùng PKCE trong web frontend, cần thiết kế lưu trữ token và kiểm soát XSS/CSRF phù hợp.

## 8. Gọi Resource Server bằng access token

Sau khi nhận token, client gửi access token trong header:

```http
GET /v1/shipments?limit=20 HTTP/1.1
Host: api.shipping.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

Một response thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "shipmentId": "shp_501",
      "status": "IN_TRANSIT"
    }
  ]
}
```

Ở phía resource server, trước khi trả dữ liệu:
- Kiểm tra token do nguồn đáng tin phát hành và phù hợp với API;
- Kiểm tra thời hạn, trạng thái và chính sách chấp nhận token;
- Kiểm tra scope/quyền tương ứng method/operation;
- Kiểm tra quyền trên từng bản ghi và tenant;
- Áp các giới hạn nghiệp vụ, tốc độ và kiểm soát dữ liệu như mọi request khác.

**Access token không phải vé bỏ qua validation của API.** Khi token hợp lệ, body JSON vẫn có thể sai cú pháp, tài nguyên vẫn có thể không tồn tại và cập nhật vẫn có thể xung đột.

### 8.1. Truy cập đúng method chưa đủ

Ví dụ một access token có scope `shipments.read`:
- `GET /v1/shipments` có thể được phép trong tenant của chủ thể.
- `POST /v1/shipments` có thể trả `403` vì thiếu `shipments.create`.
- `GET /v1/shipments/shp_other_tenant` phải bị chặn/ẩn theo chính sách, dù có `shipments.read`.

Không nên gom cả ba trường hợp thành `401` hoặc trả danh sách tài nguyên sai phạm vi.

## 9. Client Credentials: ủy quyền cho ứng dụng, không phải đăng nhập thay người dùng

Trong tích hợp backend-to-backend, có thể không có người dùng ngồi trước màn hình. Ví dụ một worker đồng bộ trạng thái vận đơn mỗi giờ. Worker là **confidential client** có khả năng xác thực với authorization server và được cấp token theo quyền của ứng dụng.

```mermaid
sequenceDiagram
    autonumber
    participant W as Sync Worker - confidential client
    participant A as Authorization server
    participant R as Shipping API
    W->>A: POST /token grant_type=client_credentials + client authentication
    A->>A: Xác thực client, áp chính sách scope/audience
    A-->>W: Access token + expiry + granted scope
    W->>R: GET /v1/shipments + Bearer access token
    R->>R: Xác thực token, scope, tenant/app authorization
    R-->>W: Dữ liệu trong phạm vi được cấp
```

Ví dụ token request với **confidential client** dùng một cơ chế xác thực client được server hỗ trợ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.shipping.example.test
Authorization: Basic BASE64_CLIENT_CREDENTIALS_REDACTED
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=shipments.read
```

Với HTTP Basic, giá trị thật phải được xây theo quy tắc mã hóa credential của OAuth client authentication, không phải chuỗi ví dụ ở trên. Dữ liệu client credential phải được **lưu trong nơi quản lý bí mật**, chỉ gửi qua TLS, không nằm trong kho mã hoặc log. Có các lựa chọn xác thực client bằng khóa riêng/mTLS khi hạ tầng và authorization server hỗ trợ.

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "APP_ACCESS_TOKEN_REDACTED",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipments.read"
}
```

Client credentials grant **thường không có refresh token**; client có thể xin token mới khi cần theo chính sách. Không giả định token này mang `sub` của một nhân viên hay quyền delegated của người dùng. Tùy profile, subject có thể đại diện client/service principal.

### 9.1. Khi nào không nên dùng client credentials?

Không dùng client credentials chỉ để một SPA hoặc mobile app tự giữ **client_secret**. Secret được nhúng trong mã gửi tới browser hoặc ứng dụng cài trên thiết bị người dùng **không còn là bí mật của một confidential client**. Nếu hoạt động phải theo quyền của người dùng cụ thể, dùng luồng có ngữ cảnh user phù hợp thay vì tráo quyền ứng dụng rộng thành quyền của mọi user.

## 10. Public client, confidential client và bí mật ứng dụng

Khả năng giữ bí mật phụ thuộc **môi trường triển khai client**, không phải tên “ứng dụng web”.

| Loại client | Khả năng giữ client secret? | Lựa chọn thiết kế thường gặp |
| --- | --- | --- |
| **Backend server** vận hành trong hạ tầng kiểm soát | Có thể, nếu cấu hình/secret management đúng. | Confidential client + authorization code/PKCE hoặc client credentials tùy kịch bản. |
| **Single-page app chạy trong browser** | Không đáng tin để giữ bí mật lâu dài. | Public client với authorization code + PKCE; hoặc mô hình BFF giữ token ở server khi phù hợp. |
| **Native mobile/desktop app được phân phối cho người dùng** | Không thể coi secret được nhúng là bí mật riêng của client. | Public client + authorization code + PKCE và redirect handling an toàn. |
| **CLI/thiết bị hạn chế nhập liệu** | Phụ thuộc nơi chạy và cách quản lý khóa. | Authorization code + PKCE hoặc device flow nếu phù hợp và được hỗ trợ. |

### 10.1. Client ID không phải mật khẩu

`client_id` là định danh của OAuth client, thường được công khai trong authorization request. **Không dùng việc biết client ID làm bằng chứng client đã xác thực**. Confidential client cần cơ chế authentication riêng; public client dựa vào quy trình/PKCE và các biện pháp bảo vệ phù hợp, nhưng không thể bảo đảm rằng chỉ một bản cài đặt ứng dụng hợp lệ biết client ID.

### 10.2. Secret và access token là hai lớp khác

- **Client secret** chứng minh confidential client với authorization server.
- **Access token** là chứng cứ quyền được trình tới resource server.
- **Refresh token** dùng xin access token mới theo policy.
- **Mật khẩu người dùng** thuộc hệ thống xác thực của authorization server, không được chuyển cho client tùy ý.
- **Khóa ký token** của authorization server không được chia sẻ cho client chỉ để client tự phát token.

Một rò rỉ client secret, access token hoặc refresh token có tác động và cách xử lý khác nhau. Cần có quy trình thu hồi/rotate đúng loại.

## 11. Resource Server kiểm tra token theo hợp đồng tin cậy

Access token không có giá trị chỉ vì header bắt đầu bằng `Bearer`. Resource server cần một **trust model** với authorization server, định dạng token và cơ chế kiểm tra phù hợp.

### 11.1. Trường hợp token dạng JWT được resource server xác minh

Nếu kiến trúc dùng **JWT access token** theo một profile đã thống nhất, resource server cần kiểm tra các điều kiện liên quan, thường gồm:

1. **Chữ ký** hợp lệ với khóa và thuật toán được tin cậy, không nhận thuật toán do dữ liệu không tin cậy tự áp đặt.
2. **Issuer (`iss`)** đúng authorization server đã cấu hình tin cậy.
3. **Audience (`aud`)** bao gồm API/resource phù hợp.
4. **Thời gian** như `exp`, `nbf` và dung sai đồng hồ được quản lý.
5. **Loại token/profile** nếu cần, tránh nhận nhầm ID token hoặc token cho mục đích khác.
6. **Scopes/permissions** phù hợp với operation.
7. **Client/subject/tenant** và quyền trên đối tượng theo dữ liệu có thẩm quyền.

JWT có chữ ký đúng **vẫn có thể không đủ quyền**. Ngược lại, token do đúng issuer nhưng `aud` là API khác cũng **không hợp lệ cho resource server hiện tại**.

### 11.2. Trường hợp token opaque

Nếu token là chuỗi opaque, resource server có thể hỏi authorization server hoặc thành phần tin cậy qua **token introspection** khi được hỗ trợ, để biết token có active không, phạm vi quyền, chủ thể, audience và thời hạn. Resource server cần **bảo vệ kênh và quyền truy cập** introspection, không công khai endpoint để ai cũng hỏi thông tin token.

Cache kết quả introspection giúp giảm latency nhưng làm phát sinh câu hỏi: **thu hồi token bao lâu mới có hiệu lực** với cache? Đây là đánh đổi bảo mật/hiệu năng cần thiết kế rõ, không có thời gian mặc định chung cho mọi API.

### 11.3. Không suy ra quyền chỉ từ trường tự khai ở request

Client có thể gửi `tenantId`, `role` hoặc `X-User-Id` trong body/header. Những giá trị đó không phải nguồn xác thực quyền trừ khi đã qua một cơ chế tin cậy được thiết kế riêng. API cần dựa vào token/identity context đã xác minh và dữ liệu authorization của resource server.

## 12. Phân biệt HTTP 401 và 403 khi dùng bearer token

Hai mã này thường gây nhầm lẫn:

| Tình huống | Phản hồi thường phù hợp | Ý nghĩa |
| --- | --- | --- |
| Không có credential cần thiết | **`401 Unauthorized`** kèm `WWW-Authenticate` challenge phù hợp. | Cần chứng minh/đưa credential hợp lệ. |
| Token đã hết hạn, giả mạo, bị từ chối, sai audience | **`401 Unauthorized`**; có thể báo `invalid_token` theo Bearer challenge. | Credential không được chấp nhận cho API này. |
| Token hợp lệ nhưng thiếu scope cho operation | **`403 Forbidden`**; có thể báo `insufficient_scope`. | Credential được nhận biết nhưng thiếu khả năng yêu cầu. |
| Token đủ scope nhưng caller không được xem một shipment khác tenant | **`403` hoặc `404`** theo policy tránh lộ sự tồn tại tài nguyên. | Quyền trên đối tượng cụ thể không hợp lệ. |
| Body sai kiểu, field validation lỗi với token hợp lệ | **`400` hoặc `422`** theo taxonomy API. | Lỗi dữ liệu, không phải lỗi xác thực. |
| Hệ thống cấp token không khả dụng | Lỗi hạ tầng có thể là **5xx** theo vị trí phát lỗi. | Không đổi thành `401` để che sự cố phụ thuộc. |

### 12.1. Ví dụ không có access token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="shipping-api"
Content-Type: application/problem+json

{
  "type": "https://api.shipping.example.test/problems/auth-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
```

Bearer challenge theo quy tắc giao thức là thông tin cho biết API yêu cầu cơ chế xác thực phù hợp; trường mở rộng `code` trong body là quy ước ứng dụng.

### 12.2. Token không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="shipping-api", error="invalid_token"
Content-Type: application/problem+json

{
  "type": "https://api.shipping.example.test/problems/invalid-token",
  "title": "Access token was not accepted",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN"
}
```

Client có thể thử xin token mới theo cơ chế hợp lệ nếu token đã hết hạn và chính sách cho phép. Không nên tự retry vô hạn một token bị từ chối vì sai issuer/audience hoặc thu hồi quyền.

### 12.3. Scope chưa đủ

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="shipping-api", error="insufficient_scope", scope="shipments.create"
Content-Type: application/problem+json

{
  "type": "https://api.shipping.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
```

`scope` ở challenge có thể giúp client biết phạm vi cần cho operation, nhưng không có nghĩa client **được quyền tự xin bất kỳ scope nào**. Authorization server vẫn quyết định theo chính sách. Khi lỗi phân quyền đối tượng, không nên tiết lộ ID/đối tượng của tenant khác trong thông báo.

## 13. Lỗi tại authorization endpoint và token endpoint

Cần phân biệt **lỗi khi xin quyền/đổi token** với **lỗi lúc gọi protected API**.

### 13.1. Token endpoint báo code không hợp lệ

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

`invalid_grant` có thể liên quan authorization code hết hạn, đã dùng, không khớp redirect/client hoặc các điều kiện grant không thỏa; cần tra log server theo phạm vi an toàn để xác định nguyên nhân cụ thể. Token endpoint cũng có các loại lỗi như `invalid_client`, `invalid_request`, `unsupported_grant_type`, `invalid_scope` tùy trường hợp. **Không đưa code/verifier hoặc client secret thật vào log lỗi công khai**.

### 13.2. Người dùng từ chối ủy quyền

Trong luồng chuyển hướng, authorization server có thể trả lỗi như `access_denied` về redirect URI hợp lệ cùng `state` khi thích hợp. Client cần kiểm tra state và hiển thị thông điệp phù hợp. Đây không phải bằng chứng API resource server gặp lỗi kỹ thuật.

### 13.3. Trường hợp mất phản hồi

Nếu token endpoint hoặc API mất kết nối trước khi client nhận response, client **không tự biết** authorization code đã được đổi token thành công hay chưa. Authorization code là một lần; không retry mù quáng dựa trên giả định code chưa sử dụng. SDK/client cần tuân theo quy tắc lỗi/khôi phục của authorization server, có thể bắt đầu quy trình ủy quyền mới khi cần.

## 14. Thời hạn token, refresh và thu hồi quyền

Access token thường có **thời hạn**, nhưng ngắn hay dài tùy chính sách rủi ro, chi phí vận hành và khả năng làm mới.

- `expires_in` trong token response chỉ thời hạn hiệu lực được công bố theo đơn vị giây theo định nghĩa token endpoint.
- `exp` trong JWT (nếu có) giúp kiểm tra thời điểm hết hạn, không thay thế mọi điều kiện hợp lệ khác.
- **Refresh token** có thể được dùng ở token endpoint để xin access token mới; không phải mọi flow/client đều nhận refresh token.
- Khi người dùng ngắt liên kết ứng dụng, credential bị lộ hoặc role thay đổi, hệ thống cần chính sách **revocation và thời điểm thu hồi hiệu lực**.

### 14.1. Refresh token là bí mật nhạy cảm

Refresh token có thể sống lâu hơn access token, nên cần:
- Lưu trong vùng bảo vệ phù hợp với loại client;
- Chỉ truyền tới token endpoint qua TLS theo giao thức;
- Giới hạn phạm vi/phiên và kiểm tra bất thường;
- Sử dụng **rotation và phát hiện reuse** hoặc cơ chế sender-constraining phù hợp, đặc biệt cho public clients theo chính sách bảo mật hiện đại;
- Thu hồi khi logout/ngắt tích hợp hoặc phát hiện rủi ro theo chính sách.

### 14.2. Ví dụ refresh request

```http
POST /oauth2/token HTTP/1.1
Host: auth.shipping.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_REDACTED&client_id=shipping-console
```

Đây là **ví dụ public client** khi authorization server hỗ trợ và đã cấp refresh token cho client đó. Confidential client phải thực hiện client authentication theo đăng ký; các cơ chế bảo vệ refresh token có thể yêu cầu ràng buộc thiết bị/khóa hoặc rotation.

Nếu token endpoint trả refresh token mới, client cần áp quy tắc **thay thế, lưu trữ và không tái sử dụng token cũ** theo contract. Không coi refresh token giống “mật khẩu dùng vĩnh viễn”.

### 14.3. Token JWT tự xác minh và vấn đề thu hồi tức thời

Một JWT access token được resource server xác minh offline có thể vẫn hợp lệ theo chữ ký/thời gian dù quyền mới bị thu hồi, nếu hệ thống không có cơ chế kiểm tra trạng thái hoặc giới hạn vòng đời phù hợp. Đó là lý do cần cân nhắc **token lifetime ngắn, introspection/revocation-aware validation, hoặc policy kiểm quyền động** tùy mức rủi ro.

Không hứa “thu hồi access token lập tức ở mọi API” nếu thực tế các service còn cache quyền/token hoặc chỉ xác minh offline.

## 15. Những lớp bảo mật không thể bỏ qua

OAuth 2.0 là framework ủy quyền; dùng an toàn cần bảo vệ các thành phần xung quanh.

| Rủi ro | Hệ quả | Thiết kế phòng vệ |
| --- | --- | --- |
| **Chặn authorization code** | Kẻ khác tìm cách đổi code lấy token. | Authorization code + **PKCE S256**, redirect URI đúng, code ngắn hạn, một lần. |
| **Login CSRF/nhầm phiên ủy quyền** | Gắn kết quả ủy quyền với phiên sai. | `state` ngẫu nhiên, ràng buộc phiên, kiểm tra khi callback; cơ chế OIDC nếu có yêu cầu thêm. |
| **Redirect URI không kiểm soát** | Code bị chuyển sang host do kẻ tấn công điều khiển. | Đăng ký và so khớp URI chính xác theo policy, tránh open redirect. |
| **Lộ access token** | Token bị dùng trái phép như bearer. | TLS, lưu trữ an toàn, không gửi qua query string/log, scope tối thiểu, expiry phù hợp. |
| **Lộ refresh token** | Kẻ khác xin access token mới. | Bảo vệ lưu trữ, rotation/reuse detection hoặc sender-constraining, revocation. |
| **Client secret đặt trong SPA/mobile** | Secret có thể bị trích xuất. | Xem đó là public client, không dựa vào secret nhúng. |
| **Không kiểm audience** | Token của API này được dùng tại API khác. | Kiểm issuer/audience/token profile ở resource server. |
| **Scope quá rộng** | Client có khả năng ngoài nhu cầu. | Least privilege, scope cụ thể, cấp quyền có kiểm soát. |
| **BOLA/IDOR** | Token hợp lệ truy cập tài nguyên của tenant khác. | Authorization theo từng tài nguyên và tenant tại API. |
| **XSS/CSRF trong ứng dụng web** | Đánh cắp token hoặc lạm dụng session/cookie. | Kiến trúc web phù hợp, CSP/giảm XSS, CSRF protection, cookie an toàn và kiểm quyền. |
| **Token replay** | Access token bị dùng lại từ nơi khác. | Thời hạn ngắn, giám sát, cân nhắc sender-constrained token như mTLS/DPoP khi phù hợp. |
| **Ghi bí mật vào log** | Token, code, verifier xuất hiện trong monitoring/ticket. | Redaction, secret management, retention và phân quyền log. |

### 15.1. Không gửi access token qua URL query

Tránh:

```text
GET /v1/shipments?access_token=SECRET_VALUE
```

URL có thể vào log máy chủ, browser history, referrer hoặc analytics. Với bearer token, thường dùng `Authorization: Bearer ...` qua TLS theo chuẩn áp dụng. Không đặt token vào code mẫu, Git, ticket hay thông điệp lỗi.

### 15.2. CORS không phải OAuth authorization

CORS do **trình duyệt** thực thi để kiểm soát truy cập cross-origin của JavaScript. Nó không cấp scope, không xác thực token và không ngăn mọi client backend gọi API. Một origin được CORS cho phép vẫn phải có token hợp lệ và quyền tài nguyên. Ngược lại, API backend-to-backend có thể cần OAuth mà không cần CORS.

### 15.3. TLS và reverse proxy

Các thành phần trung gian phải bảo vệ token trên đường truyền; nếu gateway terminate TLS và chuyển tiếp request nội bộ, cần kênh tin cậy, header forwarding đúng và tránh log Authorization. Không cho request ngoài tự chèn identity header mà service tin như thể được gateway xác thực; cần chính sách trust boundary và signed/authenticated context khi cần.

## 16. Chọn kiến trúc ứng dụng để lưu token an toàn

### 16.1. Web app có backend/BFF

Một mô hình có thể là **backend-for-frontend (BFF)**:
- Browser chỉ giữ session cookie an toàn theo chính sách ứng dụng;
- Backend làm OAuth client và giữ access/refresh token phía server;
- Backend gọi resource API thay browser;
- Session cookie cần các kiểm soát `Secure`, `HttpOnly`, `SameSite` thích hợp, cùng **bảo vệ CSRF** theo cách dùng.

BFF giúp giảm mức độ tiếp xúc trực tiếp của token với JavaScript trên browser, nhưng **không tự loại bỏ mọi rủi ro**: XSS vẫn có thể lạm dụng session nếu chính sách giao diện và CSRF không được thiết kế.

### 16.2. SPA chạy hoàn toàn trong trình duyệt

Nếu dùng public client trong browser, ưu tiên authorization code + PKCE và cơ chế bảo vệ theo kiến trúc hiện đại. Không nhúng client secret, không sử dụng implicit grant cho thiết kế mới. Quyết định nơi lưu token và refresh token cần xem xét nguy cơ XSS, reload, multi-tab, session lifetime và chính sách authorization server. Không mặc định localStorage là nơi lưu an toàn cho credential nhạy cảm.

### 16.3. Mobile/native client

Có thể dùng system browser/authorization agent theo hướng dẫn nền tảng, redirect đã đăng ký/an toàn, PKCE và lưu token trong khu vực bảo vệ của thiết bị. Không nhúng confidential client secret trong gói ứng dụng. Nếu ứng dụng nhận redirect qua custom URI scheme, cần xét nguy cơ ứng dụng khác chiếm callback theo nền tảng; app/universal links hoặc cơ chế phù hợp có thể giảm rủi ro.

### 16.4. Service-to-service

Worker/backend dùng confidential client, secret store hoặc client authentication dựa trên khóa, scope hẹp, token caching có giới hạn và rotate credential. Không lưu token qua log; không để mỗi request API tự gọi token endpoint nếu có thể quản lý cache/expiry phù hợp, tránh tăng tải và latency.

## 17. Tương tác giữa API Gateway và Resource Server

Kiến trúc thực tế có thể đặt API gateway phía trước service:

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer token qua HTTPS| G[API Gateway]
    G -->|Kiểm tra chính sách ở edge| G
    G -->|Chuyển identity context đáng tin| S[Shipping Resource Server]
    S -->|Kiểm tra scope và quyền đối tượng| S
    S --> D[(Business data)]
    A[Authorization Server] -->|Metadata / keys / introspection qua kênh tin cậy| G
    A -->|Metadata / keys / introspection nếu cần| S
```

Có nhiều cách phân chia trách nhiệm:

1. Gateway xác minh chữ ký/audience và chặn token không hợp lệ, resource server tiếp tục kiểm quyền từng shipment.
2. Gateway thực hiện token introspection rồi chuyển **identity context đáng tin** cho service theo giao thức nội bộ an toàn.
3. Resource server trực tiếp kiểm tra token trong mỗi request, gateway chỉ route/rate-limit.

**Không được để service tin một header như `X-User-Id` từ Internet** mà không bảo đảm header được gắn bởi một thành phần đã xác thực và được bảo vệ trên đường truyền. Dù gateway đã kiểm token, resource server vẫn phải biết **quyền nào do gateway bảo đảm và quyền nào nó phải tự kiểm**, tránh lỗ hổng do nhầm trách nhiệm.

### 17.1. Lỗi gateway không đồng nghĩa lỗi token

Nếu gateway không kết nối được authorization server để introspect token, nó có thể gặp lỗi hạ tầng. Đừng vô điều kiện trả `401 invalid_token`, vì như vậy consumer hiểu nhầm cần đăng nhập lại. Có thể cần `503` hoặc 5xx phù hợp theo hợp đồng và cấu hình, đồng thời bảo đảm thất bại theo hướng **không cấp quyền nhầm**. Thông điệp công khai không được lộ secret hoặc topology nội bộ.

## 18. OAuth trong OpenAPI và tài liệu hợp đồng

OpenAPI có thể mô tả security scheme OAuth 2.0 để consumer hiểu flow và scope mà operation yêu cầu.

Ví dụ mô tả **authorization code** và **client credentials** cùng bộ scope giả định:

```yaml
openapi: 3.1.0
info:
  title: Shipping API
  version: 1.0.0
servers:
  - url: https://api.shipping.example.test
components:
  securitySchemes:
    shippingOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.shipping.example.test/oauth2/authorize
          tokenUrl: https://auth.shipping.example.test/oauth2/token
          scopes:
            shipments.read: Đọc vận đơn được phép
            shipments.create: Tạo yêu cầu vận đơn
        clientCredentials:
          tokenUrl: https://auth.shipping.example.test/oauth2/token
          scopes:
            shipments.read: Đọc vận đơn theo quyền ứng dụng
paths:
  /v1/shipments:
    get:
      summary: Liệt kê vận đơn trong phạm vi quyền
      security:
        - shippingOAuth:
            - shipments.read
      responses:
        "200":
          description: Danh sách vận đơn
        "401":
          description: Thiếu hoặc token không hợp lệ
        "403":
          description: Không đủ quyền đối với request
```

Đây là **đặc tả rút gọn**: chưa định nghĩa body response, pagination, error schema, tenant access, security response headers hoặc OAuth client registration. Quan trọng là một scope trong OpenAPI **không thay việc resource server thực thi kiểm tra scope và object-level authorization**. Các trường `authorizationUrl`/`tokenUrl` dùng cho flow tương ứng; OIDC discovery là cơ chế khác nếu sản phẩm hỗ trợ.

### 18.1. Trách nhiệm của hợp đồng API

Một tài liệu tích hợp đáng dùng phải công bố:
- Authorization server và các endpoint theo môi trường;
- Client registration, redirect URI và loại client được hỗ trợ;
- Flow được phép và yêu cầu PKCE/client authentication;
- Scopes, audience/resource indicators nếu triển khai;
- Mã HTTP và error schema cho token lỗi/scope thiếu;
- Cách thay token hết hạn và thời hạn/thu hồi;
- Quy định rate limit, tenant isolation, quyền từng resource;
- Quy tắc bảo vệ credential và những gì **không gửi** trong log/support ticket;
- Thay đổi version của security scheme và chính sách chuyển tiếp.

Một consumer không nên phải dò bằng cách thử token ở nhiều endpoint để đoán scope.

## 19. OAuth và mô hình ủy quyền qua chuỗi dịch vụ

Một chuỗi tích hợp có thể là:

```text
Browser user → Sales frontend → Sales backend → Shipping API → Carrier API
```

Câu hỏi: **Shipping API có nên chuyển nguyên access token của Sales frontend sang Carrier API?**

Không mặc định. Access token thường có **audience** và scope dành cho một resource server nhất định. Đem token của Shipping API đi gọi Carrier API có thể sai audience, vượt ranh giới tin cậy và gây lộ quyền. Cần thiết kế một trong những phương án phù hợp:

- Shipping service dùng **client credentials riêng** để gọi Carrier API theo quyền ứng dụng.
- Khi thực sự cần quyền delegated qua nhiều bên, dùng **cơ chế token exchange/on-behalf-of** được các authorization server/API hỗ trợ, có ràng buộc audience, scope, subject và consent/policy phù hợp.
- Đối với dữ liệu nghiệp vụ, dùng một **operation ID** để liên kết giữa các lời gọi mà không cần sao chép token của user.

**Không ghi token người dùng trực tiếp vào queue để worker bất đồng bộ dùng nhiều giờ sau** nếu chưa có cơ chế bảo vệ, hết hạn, refresh và phân quyền được thiết kế. Token ngắn hạn có thể hết hạn trước khi worker xử lý.

### 19.1. Ủy quyền user-delegated khác app-only

| Khía cạnh | User-delegated access | App-only access |
| --- | --- | --- |
| Ngữ cảnh quyền | Có liên hệ đến người dùng/resource owner và policy đã cấp. | Gắn với danh tính/quyền ứng dụng hoặc service principal. |
| Điển hình | Authorization code + PKCE. | Client credentials. |
| Audit | Cần phân biệt ai là user và client thao tác thay mặt. | Cần ghi rõ ứng dụng/service nào thực hiện. |
| Bảo mật | Không trộn danh tính user với quyền ứng dụng rộng hơn. | Không tự suy ra có user đã đăng nhập. |
| Resource-level checks | Vẫn bắt buộc theo tài nguyên/tenant. | Vẫn bắt buộc theo quyền ứng dụng và tenant. |

App-only không có nghĩa “tự động toàn quyền”. Authorization server và resource API vẫn phải giới hạn quyền của service.

## 20. Vận hành, khả năng tương thích và độ tin cậy

OAuth ảnh hưởng trực tiếp tới độ trễ, tính sẵn sàng và cách xử lý lỗi:

- **Token issuance latency:** thời gian cấp token ảnh hưởng luồng đăng nhập/kết nối tích hợp.
- **Token cache:** giảm tần suất gọi token endpoint nhưng phải xử lý expiry, clock skew và thu hồi.
- **Key rotation:** resource server phải cập nhật khóa xác minh token theo cơ chế tin cậy mà không gây downtime kéo dài.
- **Secret rotation:** client credentials cần được rotate, có giai đoạn chuyển tiếp theo chính sách; không hardcode secret trong mã nguồn.
- **Authorization service outage:** introspection/metadata service lỗi có thể ảnh hưởng nhiều API; cần failure policy không vô tình cho phép token không hợp lệ.
- **Rate limiting:** token endpoint và resource API cần giới hạn phù hợp, tránh client refresh ồ ạt hoặc retry đồng thời.
- **Observability:** log auth result, issuer/audience mismatch, thiếu scope, redirect mismatch theo mã lỗi và request ID, nhưng **không log raw access/refresh token, verifier hoặc secret**.
- **Compatibility:** thay tên scope, audience, token format hoặc grant types có thể làm hỏng client dù HTTP endpoint nghiệp vụ không đổi.

### 20.1. Không giả định JWT luôn tự xác minh mãi mãi

Nếu authorization server đổi signing key, resource server cần kênh cập nhật khóa theo cơ chế phù hợp (ví dụ JWKS được bảo vệ/trusted) và xử lý cache/rotation. Một token có chữ ký hợp lệ với khóa bị thu hồi cần chính sách phù hợp. Đổi format JWT ↔ opaque cũng có thể ảnh hưởng client/service **nếu chúng đang phụ thuộc chi tiết không được hợp đồng cam kết**.

### 20.2. Bảo mật và trải nghiệm khi token hết hạn

Một UI có thể nhận `401 invalid_token` vì access token hết hạn. Client cần thử khôi phục theo cơ chế hợp lệ (refresh nếu được cấp và còn sử dụng được), tránh gửi cùng request vô hạn. Nếu refresh thất bại vì quyền bị rút, client nên yêu cầu ủy quyền lại hoặc thông báo ngắt liên kết theo trải nghiệm ứng dụng. Không “khắc phục” bằng cách kéo dài token vô hạn.

## 21. Kiểm thử API tích hợp với OAuth 2.0

Một bài kiểm thử hiệu quả phải nhìn cả **authorization server** và **resource server**:

| Tình huống | Điều cần kiểm chứng |
| --- | --- |
| Client xin scope được phép | Token response nêu phạm vi đã cấp theo contract. |
| Public client dùng authorization code + PKCE | Code verifier đúng mới đổi được code; verifier sai bị từ chối. |
| `state` callback không khớp | Client không gắn token/kết quả vào phiên sai. |
| Redirect URI không được đăng ký | Authorization server từ chối theo policy, không chuyển code sang URI trái phép. |
| Client credentials hợp lệ | Token được cấp trong phạm vi app, không cần user tương tác. |
| Thiếu access token khi gọi API | `401` kèm Bearer challenge phù hợp. |
| Access token hết hạn/sai audience | `401 invalid_token` hoặc lỗi tương ứng, không trả dữ liệu. |
| Token hợp lệ nhưng thiếu scope | `403 insufficient_scope` khi đúng ngữ nghĩa. |
| Token đủ scope nhưng sai tenant | API từ chối/ẩn đối tượng, không rò dữ liệu. |
| ID token bị dùng như API access token | Resource server từ chối token không đúng loại/audience/profile. |
| Refresh token bị thu hồi/reuse | Authorization server áp chính sách thu hồi/bảo vệ và không cấp quyền trái phép. |
| Client secret bị rotate | Client và authorization server chuyển đổi theo quy trình mà không lộ secret. |
| Authorization server tạm lỗi | API/gateway xử lý lỗi hạ tầng an toàn, không vô điều kiện coi là token hợp lệ. |
| Token lộ trong log hoặc URL | Kiểm soát redaction và static/runtime tests phát hiện. |

### 21.1. Test không cần sử dụng credential thật

Ở môi trường test:
- Dùng client đăng ký dành riêng cho test và resource test.
- Tạo token giả lập có chữ ký/issuer/audience **được test server tin cậy** để kiểm tra validate; không nhúng production secret.
- Bài kiểm thử token hết hạn dùng clock/mock hoặc token test theo cách có kiểm soát.
- Không ghi toàn bộ token trong báo cáo CI, ảnh lỗi và artifact.

**Không dùng token production để kiểm thử một API có khả năng tạo/thanh toán thật** trừ khi có quy trình vận hành được cho phép và kiểm soát tác dụng phụ.

## 22. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Authorization code gắn với state của phiên

```gherkin
Given client khởi tạo một OAuth authorization request với state S
And trình duyệt được chuyển tới authorization server
When callback trả về authorization code cùng state khác S
Then client từ chối hoàn tất đăng nhập/liên kết phiên đó
And không đổi code thành token cho phiên không khớp
```

### AC-02 — PKCE verifier sai không được đổi code

```gherkin
Given authorization code được cấp với PKCE challenge theo S256
When token endpoint nhận code với code_verifier không khớp challenge
Then authorization server từ chối token request
And không trả access token cho yêu cầu sai
```

### AC-03 — Không đưa client secret vào public client

```gherkin
Given một SPA được đăng ký là public OAuth client
When ứng dụng bắt đầu authorization code flow
Then không cần hoặc dựa vào client_secret nhúng trong bundle JavaScript
And client sử dụng PKCE và quy tắc redirect/state phù hợp
```

### AC-04 — Client Credentials chỉ được quyền ứng dụng

```gherkin
Given worker được đăng ký làm confidential client với quyền shipments.read
When worker xác thực với token endpoint bằng client credentials
Then token được cấp trong phạm vi quyền của ứng dụng theo chính sách
And resource server không tự gán quyền người dùng không tồn tại
```

### AC-05 — Không có Bearer token

```gherkin
Given Shipping API yêu cầu access token hợp lệ
When client gọi GET /v1/shipments mà không có Authorization
Then API trả 401 theo hợp đồng
And phản hồi có WWW-Authenticate Bearer challenge phù hợp
And không trả dữ liệu được bảo vệ
```

### AC-06 — Sai audience bị từ chối

```gherkin
Given một access token hợp lệ theo chữ ký nhưng được cấp cho Payment API
When client dùng token đó để gọi Shipping API
Then Shipping API từ chối token không đúng audience/đích
And không truy cập dữ liệu vận đơn
```

### AC-07 — Scope thiếu được phân biệt với token hỏng

```gherkin
Given client có access token hợp lệ với scope shipments.read
When client gọi POST /v1/shipments yêu cầu shipments.create
Then API từ chối theo phân quyền, thường bằng 403
And phản hồi không coi token là giả mạo chỉ vì thiếu scope
```

### AC-08 — Quyền đối tượng vẫn cần kiểm tra

```gherkin
Given caller có access token hợp lệ và scope shipments.read
And shipment X thuộc tenant khác mà caller không được phép truy cập
When caller gọi GET /v1/shipments/X
Then resource server từ chối hoặc ẩn X theo policy
And không lộ dữ liệu tenant khác
```

### AC-09 — Refresh token không được gửi tới resource API

```gherkin
Given client có refresh token và access token hết hạn
When client cần tiếp tục gọi Shipping API
Then client dùng refresh token ở token endpoint theo policy nếu được phép
And không đưa refresh token vào Authorization Bearer khi gọi Shipping API
```

### AC-10 — Thu hồi quyền có cơ chế hiệu lực

```gherkin
Given người quản trị thu hồi quyền của client tại authorization server
When client tiếp tục dùng token hoặc xin token mới
Then hệ thống tuân theo chính sách revocation và cache đã công bố
And không hứa thu hồi tức thì nếu cấu hình vẫn có khoảng hiệu lực
And mọi request vẫn chịu kiểm tra quyền tài nguyên phù hợp
```

### AC-11 — Lỗi hạ tầng không tự được biến thành quyền cho phép

```gherkin
Given resource server cần kiểm tra token với một thành phần tin cậy
And thành phần đó tạm không khả dụng
When client gọi API cần xác minh token
Then hệ thống không bỏ qua kiểm tra và cấp quyền mặc định
And phản hồi và log phản ánh sự cố hạ tầng theo contract
```

### AC-12 — Token không lộ trong log

```gherkin
Given client gọi API với access token và một request có lỗi
When gateway/service ghi log và xuất error response
Then log, trace và response công khai không chứa access token hoặc refresh token nguyên văn
And request ID và mã lỗi đủ cho điều tra theo quyền
```

## 23. Bài thực hành: kết nối nền tảng học với dịch vụ chứng chỉ

**Bối cảnh:** Nền tảng học tập có ba thành phần:

- Ứng dụng web cho giảng viên kết nối tài khoản tại một dịch vụ chứng chỉ.
- Worker backend đồng bộ danh sách chứng chỉ theo lịch.
- Certificate API trả danh sách chứng chỉ và cho tạo yêu cầu cấp chứng chỉ theo phạm vi quyền.

Các operation được hỗ trợ:

```text
GET  /v1/certificates                 → certificates.read
POST /v1/certificate-requests        → certificates.issue
GET  /v1/certificate-requests/{id}   → certificates.read
```

Cả hai scope chỉ mô tả loại khả năng; API phải kiểm tra **tenant, khóa học, tài khoản và quyền học viên**. Một certificate request có thể xử lý bất đồng bộ và trả `202 Accepted`, nên kết quả cấp chứng chỉ cuối phải được tra cứu riêng.

### 23.1. Nhiệm vụ thiết kế

1. Gán **bốn vai trò OAuth** cho bài toán. Người dùng/giảng viên ở đâu, client là ứng dụng nào, nơi cấp token và resource API nào?
2. Chọn flow có người dùng cho ứng dụng web, mô tả state, redirect URI, PKCE và việc giữ access token an toàn.
3. Cho worker backend, xác định khi nào dùng **client credentials**, và vì sao không được giả định worker có quyền của giảng viên.
4. Chốt scope tối thiểu cho đọc danh sách và tạo yêu cầu cấp chứng chỉ.
5. Mô tả kiểm tra resource-level authorization cho certificate của tenant khác.
6. Viết request `GET /v1/certificates` có bearer token và hai response lỗi tương ứng **token sai** và **scope thiếu**.
7. Giải thích cách refresh/thu hồi token khi giảng viên ngắt kết nối và khi service credential bị rotate.
8. Viết OpenAPI security scheme rút gọn, nêu rõ những gì OpenAPI không thể tự thực thi.
9. Đặt logging/trace không lộ token và mô tả tác động khi authorization server không hoạt động.
10. Viết ba tiêu chí Given–When–Then: sai redirect URI, token đúng scope nhưng sai tenant, worker chỉ có read scope cố gọi issue.

### 23.2. Ví dụ yêu cầu và kết quả

Giảng viên ủy quyền và client nhận access token được cấp `certificates.read`; API call:

```http
GET /v1/certificates?limit=20 HTTP/1.1
Host: certs.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

API trả danh sách được phép:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "certificateId": "cert_123", "status": "ISSUED" }
  ],
  "pageInfo": {
    "nextCursor": null
  }
}
```

Nếu client cố `POST` mà token chỉ có `certificates.read`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="certificate-api", error="insufficient_scope", scope="certificates.issue"
Content-Type: application/problem+json

{
  "type": "https://certs.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
```

Nếu giảng viên có scope `certificates.issue`, client **vẫn không mặc định được cấp chứng chỉ cho mọi học viên**. API phải kiểm tra quyền cấp chứng chỉ trong khóa học/tenant đúng và điều kiện học viên đã hoàn thành.

## 24. Những hiểu nhầm thường gặp

| Hiểu nhầm | Hệ quả | Cách hiểu đúng |
| --- | --- | --- |
| “OAuth 2.0 chính là đăng nhập.” | Dùng access token như ID token, xác thực user sai ngữ cảnh. | OAuth để ủy quyền; OIDC bổ sung cơ chế danh tính. |
| “Có access token là xem được mọi tài nguyên.” | BOLA/IDOR, lộ dữ liệu tenant. | Kiểm scope **và** resource-level authorization. |
| “Scope client yêu cầu chắc chắn được cấp.” | Client gọi operation chưa được phép. | Kiểm granted scope/chính sách thực tế. |
| “Client ID là client secret.” | Nhầm cơ chế nhận diện và xác thực client. | Client ID thường công khai; confidential client có authentication riêng. |
| “SPA/mobile giữ được client secret.” | Secret bị trích xuất. | Dùng public client và PKCE/kiến trúc phù hợp. |
| “PKCE thay thế state, redirect check và TLS.” | CSRF/redirect/token leak vẫn còn. | Phối hợp nhiều biện pháp bảo vệ theo flow. |
| “Implicit hoặc password grant là giải pháp nhanh cho app mới.” | Rủi ro bảo mật và tương thích. | Ưu tiên authorization code + PKCE hoặc flow hiện đại phù hợp. |
| “Bearer token gửi qua query string cũng được.” | Token lọt log/history/referrer. | Dùng header Authorization qua TLS. |
| “JWT là token tốt nên không cần kiểm issuer/audience.” | Dùng token sai đích hoặc nhận nhầm ID token. | Validate chữ ký, claims, profile và quyền. |
| “Refresh token dùng gọi API như access token.” | Sai chức năng, lộ bí mật lâu dài. | Refresh chỉ dùng với token endpoint. |
| “Client credentials có nghĩa một admin user đang đăng nhập.” | Quyền app-only bị nhầm user-delegated. | Ghi đúng client/service principal và phạm vi ứng dụng. |
| “CORS đã chặn origin khác nên không cần auth.” | Backend không bị CORS trình duyệt chi phối. | OAuth/authz độc lập với CORS. |
| “Gateway đã kiểm token thì service không cần kiểm quyền trên từng đơn.” | Vượt quyền tài nguyên. | Chốt trách nhiệm mỗi tầng, bảo vệ object-level. |
| “Thu hồi JWT luôn có hiệu lực tức thì.” | Quyền có thể còn đến hết TTL/cache. | Chính sách revocation, expiry và kiểm tra động đúng thực tế. |
| “Đổi scope không phải breaking change vì JSON không đổi.” | Client cũ mất quyền/hỏng tích hợp. | Quản trị thay đổi OAuth contract và migration. |
| “Chuyển nguyên user token qua mọi downstream.” | Sai audience, mở rộng phạm vi lộ credential. | Dùng credential/token phù hợp từng resource và trust boundary. |
| “Log token để dễ debug.” | Rò credential trong hệ thống giám sát/ticket. | Log request ID, lỗi và metadata đã che bí mật. |

## 25. Checklist trước khi công bố tích hợp OAuth 2.0

- [ ] Đã xác định resource owner, client, authorization server và resource server cho từng hành trình.
- [ ] Phân biệt **ủy quyền truy cập API** với **xác thực danh tính người dùng/OIDC**.
- [ ] Chọn flow theo môi trường client và có/không có user, không dùng giải pháp cũ rủi ro cho dự án mới.
- [ ] Ứng dụng có user dùng authorization code + PKCE khi phù hợp; client xử lý state, redirect URI và callback an toàn.
- [ ] Public client không dựa vào client secret được nhúng trong bundle/app để xác thực.
- [ ] Confidential client xác thực với token endpoint qua cơ chế đăng ký, bí mật/khóa được quản lý phù hợp.
- [ ] Scope được đặt theo **khả năng tối thiểu** và nêu rõ required scope của mỗi operation.
- [ ] Client phân biệt requested scope với granted scope.
- [ ] Access token có audience/resource phù hợp; resource server từ chối token sai issuer/audience/type/expiry.
- [ ] JWT được xác minh đúng profile và thuật toán; opaque token có kênh introspection tin cậy nếu cần.
- [ ] Mỗi request vẫn kiểm tra quyền từng object/tenant, không chỉ scope chung.
- [ ] Có response `401` và `403` cùng Bearer challenge/error code theo ngữ nghĩa phù hợp.
- [ ] Các lỗi token endpoint được phân biệt với lỗi protected API và lỗi hạ tầng.
- [ ] Access/refresh token, authorization code, verifier, client credential không xuất hiện trong URL/log/ticket.
- [ ] Refresh, expiration, rotation và revocation được quản lý theo loại client và mức rủi ro.
- [ ] Có chính sách XSS/CSRF, browser cookie, redirect URI và CORS độc lập với OAuth authorization.
- [ ] Có policy dùng token khi gọi downstream: không chuyển sai audience hoặc dùng user token ngoài phạm vi.
- [ ] API gateway và service thống nhất ranh giới xác minh token, identity context và resource-level auth.
- [ ] Có thiết kế fail-closed khi không thể xác minh token và thông báo lỗi hạ tầng phù hợp.
- [ ] Log/trace dùng request ID, client ID/subject ở mức được phép, audit và redaction thay vì raw credential.
- [ ] Token expiry, cache, key/secret rotation, token service outage và rate limit đã được kiểm thử.
- [ ] OpenAPI mô tả security scheme, scope và response; implementation thực thi các quy tắc đã công bố.
- [ ] Thay đổi scope, audience, policy, token format hoặc grant được quản trị như thay đổi hợp đồng tích hợp.
- [ ] Có test token hợp lệ, thiếu token, token sai audience, thiếu scope, sai tenant, PKCE/state lỗi và quyền bị thu hồi.
- [ ] Consumer có hướng dẫn ngắt kết nối, cấp lại quyền và xử lý lỗi mà không phải chia sẻ mật khẩu cho bên thứ ba.

**Ghi nhớ:** OAuth 2.0 không phải “một loại token đăng nhập”, mà là **khuôn khổ ủy quyền giữa client, authorization server và resource server**, có thể có hoặc không có người dùng tham gia trực tiếp. Client nhận access token đúng phạm vi, nhưng **API vẫn phải kiểm tra token hợp lệ, đúng đích, đủ scope và đủ quyền trên tài nguyên cụ thể**. Chọn đúng luồng cấp token, bảo vệ credential, hiểu rõ lỗi HTTP và quản lý vòng đời quyền sẽ giúp các hệ thống tích hợp an toàn, đáng tin cậy, vận hành hiệu quả và giữ được khả năng tương thích.
