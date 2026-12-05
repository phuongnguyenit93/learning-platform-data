# Issuer: xác định nguồn phát hành và ranh giới tin cậy của access token

**Issuer** là định danh của bên phát hành token, thường biểu diễn bằng trường **`iss`** (*issuer*) trong metadata token. Khi xây dựng Resource Server (RS) nhận access token, câu hỏi đầu tiên không chỉ là “token còn hoạt động không?” mà còn là **“token này được xác minh bởi Authorization Server (AS) nào, và AS đó có được quyền cấp token cho API của tôi không?”**.

Đối với **opaque access token**, RS thường không đọc được claims đáng tin cậy từ chính chuỗi token. Issuer vì vậy được nhận biết qua **ngữ cảnh tin cậy đã cấu hình** và, khi có, qua trường `iss` trong kết quả **introspection** theo RFC 7662. Đối với **JWT access token**, `iss` nằm trong payload có cấu trúc, nhưng chỉ được tin **sau khi** chữ ký và toàn bộ chính sách xác minh liên quan đã hợp lệ.

Bài thuộc chương **Token metadata** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung tập trung vào cách sử dụng issuer trong OAuth 2.0, phân biệt issuer với `audience`, `scope`, `client_id` và các endpoint, xử lý hệ thống có nhiều AS/tenant, bảo vệ đường introspection, cache và thu hồi, đồng thời tránh chấp nhận token từ sai miền tin cậy.

> **Thông điệp chính:** **Issuer xác định “ai có thẩm quyền phát hành token”; audience xác định “token dành cho tài nguyên nào”.** Một token `active: true` từ một AS không được RS tin cậy vẫn phải bị từ chối. Ngược lại, biết token đến từ issuer tin cậy **không đủ** để cấp quyền nếu sai audience, thiếu scope hoặc không có quyền trên tài nguyên.

## 1. Issuer là gì?

Trong hệ thống OAuth 2.0, **Authorization Server** thực hiện quy trình cấp token và có thể công bố một **issuer identifier** — định danh chuẩn hóa cho miền phát hành token của nó. Ví dụ:

```text
https://auth.example.com
```

Một tổ chức có thể vận hành nhiều issuer:

```text
https://identity.example.com/tenants/enterprise-a
https://identity.example.com/tenants/enterprise-b
https://login.partner.example
```

Các giá trị chỉ là ví dụ. **Hostname giống nhau không nhất thiết đồng nghĩa issuer giống nhau**: nếu mỗi tenant có issuer identifier riêng, phần path cũng là thành phần của định danh. Ngược lại, hai địa chỉ mạng trỏ tới cùng hạ tầng không tự động là một issuer.

Trong ngữ cảnh OAuth, issuer identifier thường là một **URL HTTPS dùng làm định danh**, theo cấu hình và tiêu chuẩn metadata áp dụng. Tuy nhiên:

- Issuer là **định danh bên phát hành**, không nhất thiết là URL có thể gọi trực tiếp để xin token.
- **Authorization endpoint**, **token endpoint** và **introspection endpoint** là các URL dịch vụ riêng; chúng có thể nằm ở path/host khác với issuer identifier.
- Không tự ghép `/introspect` hoặc `/.well-known/...` vào một chuỗi issuer tùy ý rồi gửi token đến đó.
- Dùng **giá trị issuer chính xác đã đăng ký và xác thực**, không so khớp mơ hồ bằng hostname chung, prefix hoặc tên thương mại.

### Nguồn của thông tin issuer

Một ứng dụng có thể biết issuer từ những nguồn **được thiết lập tin cậy trước**:

| Nguồn | Vai trò | Điều kiện tin cậy |
|---|---|---|
| **Cấu hình RS** | Liệt kê AS được phép cấp token cho API | Do người vận hành quản lý; không nhận trực tiếp từ client |
| **OAuth Authorization Server Metadata** (RFC 8414) | AS công bố `issuer` và các endpoint liên quan | Phải truy xuất an toàn từ nguồn được cấu hình và kiểm tra khớp định danh mong đợi |
| **OpenID Connect Discovery** (khi áp dụng OIDC) | Công bố issuer và endpoint cho các luồng OIDC | Tuân thủ chính sách discovery và ranh giới issuer |
| **Introspection response** (RFC 7662) | Có thể trả trường `iss` của token | Chỉ tin response từ AS đã xác thực qua TLS và với caller được phép |
| **JWT access token** (RFC 9068/RFC 7519) | Có claim `iss` trong payload | Chỉ tin claim sau khi xác minh chữ ký, thuật toán, khóa, issuer, audience và thời gian theo profile |

Không dùng **issuer tự khai bởi người gọi HTTP** như `X-Issuer`, `?issuer=...` hoặc một phần token chưa xác minh làm căn cứ cuối cùng để chọn miền tin cậy.

## 2. Issuer khác những trường metadata nào?

Những định danh hay xuất hiện cùng nhau nhưng trả lời **câu hỏi khác nhau**:

| Trường/khái niệm | Câu hỏi | Ví dụ | Kiểm tra thực tế |
|---|---|---|---|
| **`iss` — issuer** | Ai đã phát hành/đứng sau token? | `https://auth.example.com` | Có thuộc **tập AS tin cậy** được phép cấp token cho RS không? |
| **`aud` — audience** | Token dành cho tài nguyên nào? | `https://api.example.com/orders` | API hiện tại có nằm trong audience được phép không? |
| **`client_id`** | OAuth client nào được cấp token? | `storefront-web` | Client có được phép dùng luồng/tài nguyên này theo chính sách không? |
| **`sub` — subject** | Token liên quan tới chủ thể nào? | `user-123` | Chủ thể có quyền trên dữ liệu hiện tại không? |
| **`scope`** | Những phạm vi thao tác nào đã được cấp? | `orders:read` | Endpoint có yêu cầu scope mà token được cấp không? |
| **`exp`** | Token hết hạn lúc nào? | Unix timestamp giây | Token và metadata cache còn trong giới hạn thời gian không? |
| **`jti`** (nếu có) | Định danh riêng của token là gì? | `tok-456` | Chỉ dùng theo hợp đồng; không thay issuer |
| **Tenant ID** | Principal/token thuộc miền khách hàng nào? | `tenant-a` | Không truy cập chéo dữ liệu tenant |
| **URL introspection** | RS hỏi trạng thái token ở đâu? | `https://auth.example.com/oauth2/introspect` | Có là endpoint tin cậy thuộc cấu hình issuer đó không? |

Ví dụ: một token có thể có cùng `sub=user-123` nhưng được cấp bởi hai issuer khác nhau. Chỉ dựa vào `sub` có thể **đánh đồng hai danh tính không liên quan**.

Một principal nội bộ trong hệ thống nhiều issuer thường phải gắn với **cặp (`issuer`, `subject`)** hoặc một ánh xạ danh tính đã được xác thực, thay vì dùng `sub` đơn lẻ làm khóa toàn cục.

### Ví dụ cùng subject, khác issuer

```json
{
  "iss": "https://login.company-a.example",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read"
}
```

```json
{
  "iss": "https://login.company-b.example",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read"
}
```

Hai bản metadata không mặc nhiên mô tả cùng một con người. RS phải xử lý issuer và tenant độc lập trước khi đối chiếu quyền nghiệp vụ. **Cùng `aud` và `scope` cũng không làm hai issuer tương đương.**

## 3. Issuer xuất hiện ở giai đoạn nào?

Issuer có ý nghĩa ở nhiều giai đoạn của vòng đời access token:

1. **Thiết lập tin cậy:** RS biết AS nào được phép cấp access token cho API của mình.
2. **Phát hành:** AS sinh opaque token, liên kết token với bản ghi trạng thái, client, scope, audience, thời hạn và miền phát hành.
3. **Xác minh:** RS gửi token đến introspection endpoint được cấu hình thuộc **AS tin cậy**; AS đánh giá token và có thể trả `iss`.
4. **Phân quyền:** RS đối chiếu issuer/ngữ cảnh, audience, scope và principal với chính sách API.
5. **Thu hồi và vận hành:** trạng thái token, sự kiện thu hồi, cache và metrics phải được phân tách đúng issuer.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server (issuer A)
    participant R as Orders API (Resource Server)
    participant S as Token State Store
    C->>A: Authorization flow / token request
    A->>S: Lưu opaque token + issuer + aud/scope/exp
    S-->>A: Trạng thái lưu thành công
    A-->>C: Opaque access token
    C->>R: GET /orders/42 + Bearer token
    R->>R: Xác định issuer tin cậy theo cấu hình
    R->>A: POST /introspect + token + xác thực RS
    A->>S: Đánh giá trạng thái token
    S-->>A: active + metadata
    A-->>R: JSON active, iss, aud, scope... nếu được công bố
    R->>R: Đối chiếu nguồn tin cậy, aud, scope, exp, ACL
    R-->>C: Trả dữ liệu hoặc từ chối
```

**RS không nên thử giải mã một opaque handle để tìm issuer.** Ngay cả nếu token có tiền tố do AS quy ước, tiền tố đó chỉ có thể dùng làm *gợi ý định tuyến bên trong một danh sách cố định* nếu hệ thống thiết kế như vậy; **nó không phải chứng cứ xác thực**.

## 4. `iss` trong introspection response: có thể có nhưng không bảo đảm

Một opaque token gửi đến introspection endpoint có thể nhận response:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-orders-api>
Content-Type: application/x-www-form-urlencoded

token=opq_Zf8L4uJ...&token_type_hint=access_token
```

AS trả dữ liệu minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "client_id": "storefront-web",
  "sub": "user-123",
  "exp": 1924992000
}
```

Theo **RFC 7662**, `active` là trường trạng thái bắt buộc của phản hồi introspection. **`iss` là metadata tùy chọn**; không phải mọi AS hoặc mọi loại token đều trả trường này. Các trường `aud`, `scope`, `sub` hay `exp` cũng phụ thuộc hợp đồng và chính sách công bố.

Một AS có thể trả:

```json
{
  "active": true,
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "sub": "user-123"
}
```

Response này có thể hợp lệ về mặt RFC 7662 dù thiếu `iss`. Để dùng an toàn, RS phải có **ngữ cảnh issuer đã được xác minh tương đương**: ví dụ API chỉ tin **một** AS đã cấu hình, introspection gọi chính xác AS đó, và AS bảo đảm chỉ xác minh các token nó có thẩm quyền công bố.

### Nếu `iss` vắng mặt thì có nên từ chối?

**Phụ thuộc hợp đồng và mô hình tin cậy, không có một quy tắc cứng cho mọi hệ thống.**

| Hoàn cảnh | Hành động phù hợp |
|---|---|
| RS chỉ tin một AS, endpoint introspection đã cố định, phản hồi xác thực đúng và hợp đồng bảo đảm nguồn token | Có thể sử dụng **ngữ cảnh AS đã xác minh** làm issuer; không buộc phải đọc `iss` từ JSON |
| RS hỗ trợ nhiều AS, phản hồi có `iss` và hợp đồng yêu cầu trường đó | Đối chiếu `iss` **chính xác** với issuer dự kiến của lần introspection |
| RS hỗ trợ nhiều AS, cần `iss` để phân biệt nguồn nhưng response không có và không có cơ chế thay thế | **Không cấp quyền** vì thiếu bằng chứng xác định issuer |
| Introspection response có `iss` khác issuer cấu hình cho endpoint | **Từ chối**, ghi nhận lỗi tin cậy/hợp đồng; không chọn issuer mới theo response |
| HTTP 200 nhưng `active` là chuỗi `"true"` hoặc thiếu `active` | Không cấp quyền; response không đáp ứng cấu trúc mong đợi |
| AS trả `{"active":false}` | Từ chối token; không cần ép phải có `iss` trong phản hồi âm |

**Chú ý:** Không dùng field `iss` trong một JSON không được xác thực để quyết định sẽ kết nối với server nào. Ngữ cảnh tin cậy phải được xác định **trước** khi coi response là bằng chứng.

### Chỉ xác minh đúng trạng thái chưa đủ

Ngay cả khi `iss` hợp lệ và `active: true`, Orders API vẫn phải kiểm tra:

- `aud` bao gồm Orders API.
- `scope` có quyền `orders:read` đối với `GET /orders/{id}`.
- Token chưa vượt điều kiện thời gian theo hợp đồng.
- Chủ thể/client có quyền trên đơn hàng cụ thể; tenant/ownership không bị vượt.
- Nếu token có cơ chế ràng buộc bên gửi, RS thực thi kiểm tra proof/binding tương ứng.

Đó là các lớp bảo vệ **độc lập** với issuer.

## 5. Issuer trong JWT access token: đọc được không đồng nghĩa đáng tin

Một JWT access token thường chứa payload có claim `iss`. Ví dụ về **payload mang tính minh họa**:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "iat": 1924988400,
  "exp": 1924992000,
  "jti": "jwt-768"
}
```

**JWT được ký không có nghĩa payload được mã hóa**; người có chuỗi JWT thường có thể giải mã phần payload để *đọc*, kể cả trước khi xác minh chữ ký. Nhưng mọi claim đọc được trước xác minh đều là **dữ liệu chưa đáng tin**. Kẻ tấn công có thể tạo một chuỗi JWT trông giống hệt ví dụ và tự điền `iss` của AS hợp pháp.

Một RS xác minh JWT cần:

1. Xác định **tập issuer được chấp nhận** theo cấu hình/route tin cậy.
2. Lấy cấu hình khóa xác minh **thuộc đúng issuer** qua kênh và quy trình tin cậy; không lấy JWKS URL tùy ý từ token chưa xác minh.
3. Kiểm tra chữ ký, thuật toán được phép, tính thích hợp của khóa và các ràng buộc của profile.
4. So khớp `iss` **chính xác** với issuer được cấu hình.
5. Kiểm tra `aud`, `exp`, `nbf` và các điều kiện bắt buộc của token profile.
6. Kiểm tra scope, principal, tenant và quyền nghiệp vụ.
7. Nếu nghiệp vụ yêu cầu thu hồi trước `exp`, áp dụng cơ chế bổ sung được thiết kế riêng.

**RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens** quy định `iss` trong JWT access token theo profile đó. Điều này khác với việc **RFC 7662 không bắt buộc introspection response phải có `iss`**.

### Không tin `iss` chưa xác minh để tải khóa tùy ý

Một cách làm nguy hiểm:

```text
decoded = decode_jwt_without_verifying(token)
jwks_url = decoded["iss"] + "/.well-known/jwks.json"
key = http_get(jwks_url)
if verify_signature_with(key, token):
    allow()
```

Kẻ tấn công có thể đưa `iss` trỏ tới máy chủ họ kiểm soát, ký token bằng khóa của họ, rồi khiến RS tin một issuer chưa từng được cấp quyền. Ngoài việc bypass tin cậy, việc truy cập URL tùy ý còn có thể tạo rủi ro **SSRF**.

Cách đúng: chỉ cho phép issuer trong **allowlist tin cậy** và sử dụng metadata/khóa xác minh liên kết trước với issuer đó. Nếu cần đọc `iss` để tìm một cấu hình trong nhiều cấu hình cố định, kết quả đọc chưa xác minh **chỉ được dùng để lựa chọn một candidate đã tin cậy**, rồi **phải kiểm tra chữ ký và `iss` khớp chính candidate ấy**.

### Không đánh đồng ID token và access token

Trong OpenID Connect, **ID token** có `iss` và được client dùng để xác thực phiên đăng nhập theo OIDC. **Access token** được dùng ở Resource Server để bảo vệ API. Cùng có trường `iss` **không làm hai token hoán đổi được**. RS không chấp nhận ID token làm access token chỉ vì issuer đúng.

## 6. Ranh giới issuer trong hệ thống có nhiều Authorization Server

Một hệ thống đa tenant hoặc tích hợp đối tác có thể tin nhiều issuer, nhưng **không nhất thiết tất cả issuer đều được cấp token cho mọi Resource Server**.

Ví dụ:

| Miền tin cậy | Issuer | Resource Server được phép |
|---|---|---|
| Nhân viên nội bộ | `https://identity.example.com/staff` | Internal Reports API |
| Khách hàng doanh nghiệp | `https://identity.example.com/customers` | Customer Orders API |
| Đối tác vận chuyển | `https://login.partner.example` | Shipment Tracking API, chỉ khi đã thiết lập tin cậy |

Chỉ vì cả ba hệ thống cùng sử dụng OAuth 2.0 không có nghĩa RS được phép tin lẫn nhau. RS phải có cấu hình rõ:

- API hoặc route đang phục vụ **chấp nhận những issuer nào**.
- Từng issuer tương ứng với **introspection endpoint** nào nếu dùng opaque token.
- Với JWT, từng issuer tương ứng **JWKS/trust policy** nào.
- Issuer đó được cấp token cho **audience nào**.
- Principal của issuer đó được ánh xạ sang **tenant và tài nguyên** như thế nào.

```mermaid
flowchart TD
    C["Client gọi API với access token"] --> R["Resource Server"]
    R --> P{"Route/ngữ cảnh tin cậy chọn issuer nào?"}
    P -- "Issuer A được phép" --> A["Introspection endpoint AS-A"]
    P -- "Issuer B được phép" --> B["Introspection endpoint AS-B"]
    P -- "Không có issuer tin cậy" --> X["Từ chối; không gửi token tùy ý"]
    A --> V["Kiểm tra trạng thái và issuer phù hợp"]
    B --> V
    V --> Q["Kiểm tra audience, scope, tenant và ACL"]
    Q --> Z["Cho phép hoặc từ chối theo chính sách"]
```

Sơ đồ giả định có cách chọn issuer dựa trên **ngữ cảnh đáng tin cậy**. Với token opaque hoàn toàn không mang dấu hiệu định tuyến đáng tin, việc chọn issuer có thể cần cấu hình theo API, tenant đã xác thực, gateway đáng tin cậy hoặc một dịch vụ xác minh tập trung đã được ủy quyền. Không mặc định có cách “nhìn token để biết issuer”.

### Vì sao không nên thử tuần tự mọi introspection endpoint?

Một phương án dễ nghĩ tới là gửi bất kỳ opaque token nhận được tới mọi AS, chờ nơi nào trả `active: true`. Cách này có nhiều vấn đề:

- Có thể **lộ bearer token** từ issuer A cho issuer B hoặc bên thứ ba không có quyền nhận.
- Gây chi phí mạng và làm tăng tải khi API nhận token rác.
- Khó kiểm soát chính sách quyền caller, tenant và audience.
- Có thể chấp nhận nhầm token do một AS không được phép cấp cho endpoint hiện tại.
- Khi một AS lỗi, rất khó phân biệt “token không tồn tại” với “chưa xác minh được”.

Nếu nền tảng có **token-routing service** tập trung, dịch vụ đó phải được thiết kế và bảo vệ với ranh giới tin cậy rõ ràng; không biến việc thử token tại các endpoint bên ngoài thành mặc định.

### Token có prefix để định tuyến có đủ không?

Giả sử AS phát hành token `a1_fh3...` và `b2_hk8...`. Prefix `a1`/`b2` có thể là **gợi ý định tuyến** do hệ thống nội bộ quyết định. Nhưng attacker cũng có thể gửi chuỗi bắt đầu bằng `a1`. Do đó:

1. Prefix có thể giúp chọn **endpoint trong allowlist** nếu hợp đồng an toàn.
2. Phải **xác minh token thực sự** tại AS đã chọn và ràng buộc issuer.
3. Không chấp nhận token chỉ dựa trên prefix hoặc cấu trúc chuỗi.
4. Không để prefix được khai báo từ client thay thế cấu hình tin cậy của RS.

## 7. Lỗi authorization-server mix-up và mối liên hệ với issuer

Trong OAuth 2.0 với nhiều AS, **authorization-server mix-up** là một lớp tấn công khiến client nhầm AS được chọn khi xử lý authorization response, có thể gửi authorization code hoặc thông tin bí mật sai nơi.

**RFC 9207** định nghĩa một cơ chế **Authorization Server Issuer Identification** cho authorization response; client có thể dùng thông tin issuer theo quy định giao thức để ràng buộc response với AS đã khởi tạo giao dịch.

Điểm cần phân biệt:

| Ngữ cảnh | Bên kiểm tra issuer | Mục tiêu |
|---|---|---|
| **Client xử lý authorization response** | OAuth Client | Không nhầm AS khi nhận code/đổi token; bảo vệ luồng ủy quyền nhiều AS |
| **RS xác minh opaque access token** | Resource Server | Không tin trạng thái token từ sai AS; không gửi bearer token đến endpoint tùy ý |
| **RS xác minh JWT access token** | Resource Server | Không dùng khóa/claims từ issuer chưa được phép; so khớp `iss` sau xác minh |
| **Ứng dụng xử lý ID token (OIDC)** | OIDC Relying Party/Client | Xác minh issuer của ID token và các ràng buộc OIDC |

Một cơ chế chống mix-up ở **client** không tự thay thế chính sách issuer ở **RS**. Từng thành phần có bề mặt tấn công và dữ liệu tin cậy khác nhau.

## 8. Issuer và authority của introspection endpoint

Với opaque token, một RS được cấu hình:

```yaml
resource_server:
  trusted_issuer: "https://auth.example.com"
  introspection_endpoint: "https://auth.example.com/oauth2/introspect"
  expected_audience: "https://api.example.com/orders"
  introspection_auth:
    method: "client_secret_basic"
    client_id: "orders-rs"
    client_secret_ref: "secret-manager://orders/rs-introspection"
  required_scope:
    read_order: "orders:read"
```

Đây là **cấu hình minh họa**, không phải cú pháp framework chuẩn. Đường dẫn và cấu hình secret phải tương thích nền tảng triển khai; không đưa secret giá trị thật vào tài liệu hoặc source code.

Các quy tắc:

1. **Pin issuer và endpoint theo cấu hình đáng tin cậy.** Không lấy `introspection_endpoint` trực tiếp từ `?url=...`, token, header hoặc body của request.
2. **Bảo vệ TLS** và xác thực bên gọi RS tại introspection; AS phải cấp quyền cho RS được phép hỏi.
3. **Xác minh `active` đúng boolean**, không coi HTTP 200 đơn thuần là token hợp lệ.
4. **Nếu có `iss`**, đối chiếu với issuer tương ứng endpoint. Nếu không có, áp dụng hợp đồng xác nhận nguồn token thay thế đã thiết lập, không tự điền issuer bất kỳ.
5. **Dùng audience và scope riêng** cho request tài nguyên; một AS có thể phát token cho nhiều API.
6. **Tách credential introspection giữa các RS** khi cần giới hạn phạm vi thông tin có thể đọc.

### Metadata discovery cần làm đúng

OAuth Authorization Server Metadata theo **RFC 8414** có thể công bố các URL như authorization endpoint, token endpoint, introspection endpoint và khóa công khai khi hỗ trợ. RS chỉ nên tải metadata từ một **issuer đã được cấu hình cho phép**; kiểm tra trường `issuer` trong metadata **khớp issuer mong đợi** và áp dụng TLS, giới hạn redirect, chính sách mạng phù hợp.

Không dựa vào việc tên host “trông giống” hoặc metadata trả về một `issuer` tự khai để tự mở rộng allowlist. Nếu issuer đổi thật, đó là **thay đổi cấu hình tin cậy cần quy trình triển khai**, không phải một redirect tự động.

## 9. Thuật toán xác minh issuer tại Resource Server

Hãy xét **Orders API** chỉ chấp nhận access token được cấp bởi `https://auth.example.com`.

### Pseudocode cho opaque access token

```text
authorize_order_read(request, order_id):
    token = parse_bearer_token(request)

    if token missing or malformed:
        return HTTP_401

    context = trusted_config_for_route("/orders")
    expected_issuer = context.issuer
    introspection_url = context.introspection_url

    cache_key = safe_cache_key(
        token, expected_issuer, context.rs_identity, context.tenant
    )

    info = read_valid_cache(cache_key)

    if info missing:
        try:
            info = introspect_via_configured_endpoint(
                url=introspection_url,
                token=token,
                authenticated_rs=context.rs_credentials
            )
        except IntrospectionUnavailableOrProtocolError:
            return HTTP_503_WITHOUT_PROTECTED_DATA

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    if info.iss exists and info.iss != expected_issuer:
        return DENY_ISSUER_MISMATCH

    if context.requires_iss_in_response and info.iss missing:
        return DENY_INSUFFICIENT_VERIFICATION_DATA

    if not issuer_is_bound_to_introspection_result(
        expected_issuer, introspection_url, context, info
    ):
        return DENY_UNVERIFIED_ISSUER

    if not audience_contains(info.aud, context.expected_audience):
        return DENY_WRONG_AUDIENCE

    if "orders:read" not in parse_exact_scopes(info.scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    if not token_time_policy_passes(info):
        return HTTP_401_INVALID_TOKEN

    principal = resolve_issuer_scoped_principal(
        expected_issuer, info.sub, info.client_id
    )
    order = get_order(order_id)

    if not principal_can_read_order(principal, order):
        return HTTP_403_OR_404_BY_POLICY

    maybe_cache_validated_info(cache_key, info, context.cache_policy)
    return HTTP_200_WITH_ORDER
```

**Đây là pseudocode kiến trúc**, không phải implementation chạy trực tiếp. Các hàm so khớp audience, time policy, principal mapping và cache cần theo hợp đồng của hệ thống. Mẫu đặc biệt nhấn mạnh: **không thể quyết định issuer tin cậy bằng cách lấy `iss` từ một kết quả chưa được ràng buộc với endpoint AS đáng tin cậy**.

### Tại sao xác minh issuer trước scope?

Giả sử AS lạ trả token có scope `orders:read`. Nếu RS kiểm tra scope trước rồi bỏ qua issuer, một AS không được ủy quyền có thể tự cấp “quyền” cho tài nguyên của RS. Ranh giới issuer phải được thiết lập **trước khi tin các metadata dùng để phân quyền**.

Nếu token từ issuer tin cậy nhưng có scope `orders:read` và audience **Billing API**, RS vẫn phải từ chối. Hai điều kiện là **AND**, không phải OR:

```text
allow_candidate =
    trusted_issuer
    AND active
    AND expected_audience
    AND required_scope
    AND valid_time
    AND business_authorization
```

## 10. So khớp issuer chính xác và tránh chuẩn hóa sai

Trong các tiêu chuẩn metadata dùng issuer identifier, **so khớp chính xác** là một ranh giới quan trọng. Không nên mặc nhiên coi những giá trị sau tương đương:

```text
https://auth.example.com
https://auth.example.com/
https://auth.example.com/tenant-a
https://auth.example.com/tenant-b
https://AUTH.example.com
http://auth.example.com
```

Các hệ thống có thể **chuẩn hóa giá trị lúc đăng ký cấu hình** theo một quy tắc có chủ đích và nhất quán, nhưng khi xác minh cần áp dụng **đúng định danh issuer đã thống nhất**. Không tự bỏ path, tự chuyển từ HTTP sang HTTPS, loại dấu slash, hoặc dùng `startsWith(...)` để mở rộng miền tin cậy.

Một lỗi nghiêm trọng:

```text
if token_issuer.starts_with("https://auth.example.com"):
    issuer_is_trusted = true
```

Nó có thể nhận cả `https://auth.example.com.evil.test`, hoặc path issuer ngoài phạm vi được phép.

Một lỗi khác:

```text
if hostname(token_issuer) == "auth.example.com":
    issuer_is_trusted = true
```

Nó có thể gộp nhầm các tenant có issuer path khác nhau. **Không lấy hostname làm định danh thay thế issuer** nếu mô hình issuer của hệ thống phân biệt cả path.

### Khóa danh tính người dùng theo issuer

Giả sử database lưu user dưới khóa `user-123` nhưng chấp nhận hai issuer. Nếu cùng `sub` xuất hiện ở cả hai nguồn, hệ thống có thể ghép sai đơn hàng/tenant.

Một khóa danh tính an toàn hơn về mặt mô hình:

```text
principal_key = (trusted_issuer_identifier, verified_subject_identifier)
```

Nếu hệ thống dùng một ID người dùng toàn cục, cần một **quy trình liên kết danh tính** có thẩm quyền để ánh xạ hai cặp issuer–subject vào cùng tài khoản. Đừng gộp tự động chỉ vì email, username hoặc `sub` trùng.

## 11. Issuer trong cache introspection và khi thu hồi token

Issuer là một phần quan trọng của **ngữ cảnh cache**. Giả sử hai AS phát token với chuỗi handle tình cờ giống nhau hoặc hệ thống thử dùng chung cache. Nếu cache chỉ có key là token, kết quả từ AS-A có thể bị dùng sai khi xử lý yêu cầu thuộc AS-B.

### Cache key phải có ranh giới tin cậy

Một thiết kế mẫu:

```text
cache_context = {
  issuer: trusted_issuer,
  introspection_caller: resource_server_identity,
  tenant: trusted_tenant,
  resource: expected_audience,
  policy_version: authorization_policy_version
}

cache_key = HMAC(cache_secret, encode_unambiguously(token, cache_context))
```

Đây là phương án minh họa: thực tế cần bảo vệ secret, encode có ranh giới rõ giữa các trường và tránh lưu token gốc vào metric/log. Nếu AS trả metadata khác theo **bên hỏi introspection**, cache của RS-A không được tự chia sẻ cho RS-B như một chứng cứ có cùng quyền.

### TTL và hạn token

Một kết quả `active: true` có thể cache theo chính sách được phép, nhưng **không được kéo dài qua thời điểm hết hạn đã được xác minh**. Ví dụ:

```text
ttl = max(0, min(max_policy_ttl, exp - now - safety_margin))
```

Khi thiếu `exp`, cần chính sách TTL bảo thủ hoặc không cache. Cần tôn trọng các HTTP cache directive và hợp đồng AS–RS; không âm thầm bỏ qua `Cache-Control: no-store`. **Không cache response lỗi 5xx/timeout như `active: false`** và không mặc định dùng cache quá TTL khi AS mất kết nối.

### Thu hồi gắn với issuer

Một AS chỉ có thẩm quyền xác nhận/revoke những token nó quản lý theo hợp đồng. Khi token từ issuer A bị thu hồi, RS cần kiểm tra trạng thái từ **nguồn của A**; không dùng kết quả hoặc lệnh thu hồi từ B thay thế.

```text
10:00:00  RS introspect token của issuer A -> active: true
10:00:00  RS cache trong 30 giây
10:00:08  AS-A thu hồi token
10:00:20  RS có thể vẫn dùng cache còn hạn
10:00:30  Cache hết TTL
10:00:31  RS introspect đúng AS-A -> active: false
```

Trong ví dụ, RS có thể tiếp tục chấp nhận token khoảng **23 giây** sau khi thu hồi, nếu không có invalidation sớm. Độ trễ này còn phụ thuộc trạng thái AS và replication. Issuer đúng **không tự bảo đảm thu hồi tức thời**.

### Đổi issuer khác xoay khóa

| Thay đổi | Điều gì thay đổi? | Hệ quả |
|---|---|---|
| **Xoay khóa ký JWT** | Khóa được issuer dùng để ký, `iss` thường giữ nguyên | RS cập nhật tập khóa tin cậy, hỗ trợ token đang sống theo chính sách |
| **Xoay credential introspection** | Credential RS dùng để hỏi AS | Cần đồng bộ AS–RS; issuer không nhất thiết đổi |
| **Đổi URL endpoint AS** | Vị trí dịch vụ introspection/token | Cập nhật cấu hình endpoint; issuer có thể giữ nguyên nếu vẫn là cùng thực thể phát hành |
| **Thay issuer identifier** | Miền tin cậy/định danh phát hành có thể đổi | Cần migration allowlist, liên kết danh tính, cache, token cũ, policy và kiểm thử end-to-end |

**Không tự đồng nhất issuer mới và issuer cũ chỉ vì chúng cùng công ty.** Quy trình migration có thể cho phép đồng thời hai issuer trong thời gian giới hạn, nhưng phải đánh giá token cũ, audience, khóa, quy trình thu hồi và phạm vi tài nguyên được phép cho từng issuer.

## 12. Khi issuer không xác minh được: fail closed và phân loại lỗi

Một RS có thể **không xác định được issuer đáng tin cậy** cho token opaque, hoặc AS mà RS đã chọn không phản hồi. Hai trường hợp đều **không cấp quyền**, nhưng không có cùng ý nghĩa.

| Tình huống | Có kết luận gì? | Hành động |
|---|---|---|
| Token không có bearer credential | Không có token để kiểm tra | Từ chối trước introspection |
| Issuer xác định rõ nhưng **không nằm trong allowlist** | Miền phát hành không được RS tin | Từ chối; không cố gọi issuer lạ |
| Token opaque không thể định tuyến tới AS hợp lệ theo hợp đồng | Không có đường xác minh đáng tin cậy | Không cấp quyền; báo lỗi cấu hình/request tùy thiết kế |
| Introspection tới AS tin cậy trả `active: false` | AS không xác nhận token đang hoạt động | Từ chối token |
| AS trả `active: true` nhưng `iss` khác issuer đã cấu hình | Mismatch ranh giới tin cậy/hợp đồng | Từ chối; cảnh báo |
| AS trả `active: true` nhưng thiếu `iss` bắt buộc theo hợp đồng RS | Không đủ dữ liệu xác minh | Không cấp quyền |
| Endpoint AS timeout/HTTP 5xx, cache miss | Chưa có trạng thái token tin cậy mới | Fail closed; trả lỗi dịch vụ phù hợp |
| HTTP 401/403 từ introspection | RS thiếu credential/quyền hỏi AS | Không cấp quyền; sửa cấu hình |
| JWT có `iss` đáng tin cậy sau khi chữ ký và các claim cần thiết đã xác minh, aud/scope hợp lệ | Có thể tiếp tục kiểm tra policy | Không bỏ qua quyền nghiệp vụ |
| JWT chứa `iss` hợp lệ về hình thức nhưng chữ ký sai | Claims chưa đáng tin cậy | Từ chối token |

**Không đồng nhất “chưa xác minh được” với “token bị thu hồi”.** Khi AS timeout, RS không nên thông báo chắc chắn token không hợp lệ. Với API bảo vệ, có thể trả **503 Service Unavailable** khi không có cache còn hạn; với token không hợp lệ đã được xác nhận thường trả **401 Unauthorized**, còn token hợp lệ nhưng thiếu scope thường trả **403 Forbidden** theo RFC 6750.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Nhận access token"] --> B{"Có issuer/ngữ cảnh AS tin cậy cho route?"}
    B -- Không --> X["Từ chối; không gọi endpoint tùy ý"]
    B -- Có --> C["Xác minh token tại đúng AS hoặc bằng khóa đúng issuer"]
    C --> D{"Bằng chứng xác minh hợp lệ?"}
    D -- Lỗi/không đủ --> U["UNKNOWN: fail closed"]
    D -- Không hoạt động --> V["Từ chối token"]
    D -- Hoạt động --> E{"Issuer có khớp ranh giới tin cậy?"}
    E -- Không --> W["Từ chối issuer mismatch"]
    E -- Có --> F{"Audience + scope + thời gian hợp lệ?"}
    F -- Không --> Y["Từ chối điều kiện API"]
    F -- Có --> G{"Quyền trên tài nguyên cụ thể?"}
    G -- Không --> Z["Từ chối theo ACL/tenant"]
    G -- Có --> H["Cho phép thao tác"]
```

Với JWT, việc xác minh chữ ký và các claim được thực hiện như một quy trình thống nhất. Sơ đồ không có nghĩa phải **tin `iss` trước khi kiểm tra chữ ký**; issuer candidate chỉ được chọn từ tập cấu hình tin cậy.

## 13. Tình huống thực tế: SaaS tích hợp issuer doanh nghiệp và đối tác

Một nền tảng quản lý đơn hàng có ba miền:

- **AS nội bộ:** `https://identity.example.com/staff` cấp token cho nhân viên chăm sóc khách hàng.
- **AS khách hàng:** `https://identity.example.com/customers` cấp token cho người mua.
- **AS đối tác:** `https://login.logistics.example` cấp token cho dịch vụ vận chuyển.

Các API:

| API | Issuer được phép | Audience | Quyền tiêu biểu |
|---|---|---|---|
| Customer Orders API | AS khách hàng | `https://api.example.com/customer-orders` | `orders:read` đối với đơn của chính khách hàng |
| Staff Support API | AS nội bộ | `https://api.example.com/support` | `support:read` theo role |
| Shipment API | AS đối tác hoặc nguồn đặc biệt đã ký hợp đồng | `https://api.example.com/shipments` | `shipments:update` theo đối tác |

### Trường hợp 1: issuer đúng, audience đúng

Customer Orders API nhận một opaque token. Route được cấu hình duy nhất AS khách hàng. RS introspect bằng credential của mình, nhận `active: true` và metadata tin cậy, audience/customer scope đúng. RS tiếp tục kiểm tra `sub` thuộc tenant và quyền trên đơn hàng. Đây là đường hợp lệ.

### Trường hợp 2: issuer đúng, audience sai

Một token do AS khách hàng cấp cho `Profile API` được gửi đến Customer Orders API. AS vẫn có thể trả `active: true`, nhưng `aud` không chứa Customer Orders API. RS phải từ chối. **Issuer đúng không thay audience.**

### Trường hợp 3: issuer đối tác, scope “giống” scope nội bộ

Token từ AS đối tác có `scope=orders:read`. Nhưng Customer Orders API chỉ chấp nhận issuer khách hàng. RS phải từ chối **trước khi** xem scope như quyền thực sự của API. Cùng tên scope giữa hai issuer **không tự có cùng ý nghĩa hoặc thẩm quyền**.

### Trường hợp 4: trùng subject ở hai issuer

`sub=user-123` từ AS khách hàng không được tự động ánh xạ đến `sub=user-123` từ AS nhân viên. Hai cặp issuer–subject khác nhau; cần identity linking có thẩm quyền nếu doanh nghiệp muốn gộp danh tính.

### Trường hợp 5: introspection trả sai `iss`

RS gọi endpoint AS khách hàng đã cấu hình nhưng JSON trả `iss=https://identity.example.com/staff`. Đây là mismatch phải từ chối và cảnh báo, ngay cả khi `active: true`, `aud` và `scope` có vẻ đúng. Kiểm tra cấu hình AS, token store, tenant routing hoặc lỗi triển khai.

### Trường hợp 6: AS khách hàng tạm thời không khả dụng

RS có token không rỗng, nhưng introspection timeout; cache token đã hết TTL. Không thể biết token còn hoạt động hay không. RS **không chuyển sang AS nhân viên để thử**, không tự chấp nhận token, không tự coi token bị thu hồi; báo lỗi phụ thuộc phù hợp và fail closed.

## 14. Kiểm thử issuer và lỗi tin cậy

Khi triển khai, cần kiểm thử **issuer kết hợp token state và quyền tài nguyên**, không chỉ kiểm tra một trường JSON. Một bộ test điển hình:

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Opaque token, introspection từ AS tin cậy, `active: true`, `iss` đúng | Tiếp tục kiểm tra aud/scope/ACL |
| 2 | Opaque token, `active: false` | Từ chối; không đòi hỏi `iss` ở response âm |
| 3 | Introspection `active: true`, `iss` khác issuer cấu hình | Từ chối issuer mismatch |
| 4 | Introspection không có `iss`, RS chỉ tin một AS và hợp đồng cho phép | Có thể sử dụng issuer theo ngữ cảnh tin cậy; vẫn kiểm tra aud/scope/ACL |
| 5 | Introspection không có `iss`, hợp đồng RS bắt buộc trường này | Không cấp quyền vì thiếu dữ liệu |
| 6 | Introspection trả `"active": "true"` | Không cấp quyền; schema sai |
| 7 | Token của AS nội bộ gửi đến route chỉ tin AS khách hàng | Từ chối, không tự đổi AS để thử |
| 8 | Token có prefix giả mạo issuer hợp lệ | Không tin prefix nếu chưa được AS xác minh |
| 9 | `iss` là URL ngoài allowlist | Không gửi token tới URL đó; từ chối |
| 10 | `iss` chỉ khác dấu slash cuối | Không tự coi tương đương nếu hợp đồng yêu cầu exact match |
| 11 | `iss` chỉ chung hostname nhưng khác tenant path | Không nhầm hai issuer |
| 12 | `iss` có hostname prefix trông giống issuer tin cậy | Không dùng `startsWith` để chấp nhận |
| 13 | AS metadata trả `issuer` không khớp issuer cấu hình | Không tin metadata và không chuyển endpoint |
| 14 | JWT chứa `iss` hợp lệ nhưng chữ ký sai | Từ chối, không tin claims |
| 15 | JWT tự khai JWKS URL bên ngoài trong header/claim | Không fetch khóa tùy ý |
| 16 | JWT đúng chữ ký nhưng `iss` sai | Từ chối |
| 17 | JWT đúng issuer, sai `aud` | Từ chối |
| 18 | Token đúng issuer/audience nhưng thiếu scope | Từ chối theo chính sách scope |
| 19 | Token đúng issuer/audience/scope nhưng khác tenant/owner | Từ chối theo ACL |
| 20 | Hai issuer trả cùng `sub=user-123` | Không tự nhập hai danh tính thành một |
| 21 | AS timeout, RS cache miss | Fail closed, lỗi dịch vụ phù hợp |
| 22 | Cache dương còn hạn thuộc issuer A, request ở issuer B | Không tái sử dụng cache sai ngữ cảnh |
| 23 | Token bị thu hồi tại AS-A nhưng RS còn cache | Kiểm tra cửa sổ trạng thái cũ và TTL |
| 24 | AS-A và AS-B cùng có token handle tình cờ giống nhau | Cache và policy vẫn tách biệt issuer |
| 25 | Xoay credential introspection nhưng issuer giữ nguyên | RS tiếp tục xác minh sau chuyển đổi an toàn |
| 26 | Chuyển issuer cũ sang mới | Token đang sống xử lý theo migration/allowlist rõ ràng |
| 27 | HTTP 401 từ introspection do RS secret sai | Không nhầm với token bị thu hồi |
| 28 | Response `active:true` nhưng thiếu metadata cần để biết audience | Không tự cho phép |
| 29 | `iss` đúng nhưng scope trùng tên giữa hai hệ thống có ngữ nghĩa khác | Áp dụng chính sách scope của đúng issuer/RS |
| 30 | Gateway truyền issuer header do client tự gửi | Backend không tin header giả mạo |

Một integration test nên xác nhận **không có truy cập ra endpoint không được phép** khi client gửi token, issuer string hoặc metadata giả mạo. Test này giúp phát hiện SSRF và rò bearer token.

### Kịch bản kiểm thử mẫu

```text
Given:
  Orders API trusts issuer https://identity.example.com/customers
  Orders API expects audience https://api.example.com/customer-orders

When:
  API receives an opaque token that claims or resembles a staff token
  and no trusted route authorizes staff issuer for this API

Then:
  API does not forward bearer token to arbitrary introspection endpoints
  API does not grant access
  API records a safe issuer/routing policy event
  API response contains no raw bearer token
```

## 15. Vận hành issuer an toàn

Các lỗi issuer thường xảy ra lúc **cấu hình nhiều môi trường**, thêm đối tác, thay domain, di chuyển tenant hoặc xoay khóa. Đội vận hành cần biết rõ ai sở hữu cấu hình trust của RS.

### Cấu hình theo môi trường

| Môi trường | Ví dụ issuer | Rủi ro nếu cấu hình sai |
|---|---|---|
| Development | `https://auth.dev.example.com` | Token test được dùng ở production nếu allowlist quá rộng |
| Staging | `https://auth.staging.example.com` | Dữ liệu staging không bị tách khỏi hệ thống thật |
| Production | `https://auth.example.com` | API production chấp nhận issuer không được ủy quyền |

Không dùng whitelist kiểu “mọi subdomain của example.com” để thay việc đăng ký issuer cụ thể. Domain là **vùng DNS**, còn issuer là **ranh giới bảo mật** được hệ thống công nhận.

### Các metric và sự kiện hữu ích

- **`token_issuer_mismatch_total`**: introspection/JWT trả issuer khác cấu hình.
- **`untrusted_issuer_rejected_total`**: request bị chặn vì miền issuer không được phép.
- **`introspection_error_by_trusted_issuer`**: timeout, 401/403, 429, 5xx theo AS được cấu hình.
- **`introspection_latency_by_issuer`**: p50/p95/p99 để tìm AS chậm.
- **`cache_hit_ratio_by_issuer`**: đánh giá phân vùng cache và phụ thuộc AS.
- **`revocation_detection_delay_by_issuer`**: thời gian RS ngừng chấp nhận token thu hồi.
- **`jwt_verification_error_by_issuer`**: lỗi chữ ký, `kid` không khớp, issuer/audience.
- **`principal_mapping_errors`**: sự cố ánh xạ danh tính giữa issuer và tenant.

**Không ghi raw bearer token**, secret introspection, JWT payload chứa PII hoặc thông tin nhạy cảm khác vào metric label/log. Có thể log **issuer đã được cấu hình tin cậy**, mã loại lỗi và correlation ID; nếu cần fingerprint token phải được tạo và bảo vệ an toàn.

### Quy trình thay đổi issuer

1. Phê duyệt issuer mới và ranh giới tài nguyên được phép.
2. Kiểm tra TLS, metadata issuer, endpoint và phương thức xác minh.
3. Xác định đường đi của token cũ, thời gian hết hạn, chính sách thu hồi.
4. Cập nhật allowlist theo RS/route, không mở quyền chung cho mọi API.
5. Kiểm tra cache partition, principal mapping và tenant.
6. Rollout dần, đo mismatch, 401/403/503 và latency.
7. Thu hẹp hoặc loại issuer cũ theo kế hoạch; tránh giữ allowlist cũ vô hạn.

## 16. Các hiểu lầm thường gặp về issuer

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Issuer là endpoint `/token`.” | Issuer là **định danh bên phát hành**; token endpoint là URL dịch vụ |
| “Cùng hostname thì cùng issuer.” | Issuer có thể khác path/tenant; cần exact match theo cấu hình |
| “Opaque token không có `iss` nên không thể xác minh issuer.” | Có thể ràng buộc issuer bằng **AS/introspection context** tin cậy; `iss` response là tùy chọn |
| “AS trả HTTP 200 nên issuer chắc chắn hợp lệ.” | HTTP 200 có thể chứa `active:false`; RS vẫn phải xác minh nguồn tin cậy |
| “`active:true` có nghĩa token dùng ở mọi RS do AS phát hành.” | Issuer đúng chưa đủ: còn audience, scope, thời gian, ACL |
| “Đọc `iss` trong JWT trước xác minh đủ để tin token.” | Claim chưa xác minh là input không đáng tin; phải kiểm tra chữ ký và policy |
| “Một issuer trong JWT có thể tự cung cấp JWKS URL cho RS.” | Chỉ dùng khóa/metadata gắn với issuer allowlist đã tin cậy |
| “Có thể introspect opaque token ở mọi AS rồi lấy câu trả lời true.” | Gây rò token và vượt ranh giới tin cậy; phải chọn endpoint theo ngữ cảnh tin cậy |
| “`sub=user-123` là danh tính toàn cục bất kể issuer.” | Cần cặp issuer–subject hoặc liên kết danh tính có thẩm quyền |
| “Đổi tên miền issuer cũng giống xoay khóa.” | Thay issuer có thể đổi ranh giới trust và ảnh hưởng token/principal/cache |
| “Cache theo token string là đủ trong hệ thống multi-issuer.” | Phải tách ngữ cảnh issuer/tenant/RS và chính sách |
| “Issuer đúng là token chắc chắn chưa bị thu hồi.” | Trạng thái token còn phụ thuộc `active`, `exp`, revocation và độ mới cache |
| “Sai issuer thì thử AS khác để giữ uptime.” | Không tự gửi bearer token tới AS khác ngoài route/hợp đồng tin cậy |

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Orders API chỉ chấp nhận `https://auth.example.com`. Một token có `aud` và `scope` đúng nhưng issuer từ `https://login.partner.example`. Có được cho phép không?

**Đáp án:** Không. Token phải được xác minh bởi miền phát hành có thẩm quyền và được Orders API tin cậy. Audience/scope không bù cho issuer sai.

**Câu 2.** RS introspect opaque token tại endpoint AS đã cấu hình, nhận `active:true` nhưng response không có `iss`. Có bắt buộc từ chối không?

**Đáp án:** Không bắt buộc trong mọi kiến trúc: `iss` là metadata tùy chọn của RFC 7662. Nếu nguồn issuer đã được xác minh bằng endpoint/credential/ngữ cảnh và hợp đồng bảo đảm, có thể sử dụng ngữ cảnh đó. Nếu RS **cần `iss` hoặc chứng cứ tương đương** mà không có, phải từ chối.

**Câu 3.** Một JWT có payload `"iss":"https://auth.example.com"` nhưng không có chữ ký hợp lệ. RS được tin issuer không?

**Đáp án:** Không. Payload chưa xác minh có thể bị người gửi sửa tùy ý; issuer chỉ đáng tin sau khi xác minh chữ ký và chính sách liên quan.

**Câu 4.** Hai AS khác nhau cùng cấp `sub=user-123`. RS có thể dùng cùng ID người dùng nội bộ không?

**Đáp án:** Không tự động. Cần khóa theo cặp issuer–subject hoặc một cơ chế liên kết danh tính đã được xác thực và phê duyệt.

**Câu 5.** Token có issuer tin cậy và `active:true` nhưng audience dành cho Billing API. Orders API làm gì?

**Đáp án:** Từ chối do sai audience. Issuer trả lời “ai cấp”; audience trả lời “cấp để dùng ở đâu”.

**Câu 6.** Client gửi query `issuer=https://evil.example` cùng opaque token. RS có nên introspect token ở URL đó?

**Đáp án:** Không. RS chỉ dùng issuer/endpoint trong cấu hình hoặc định tuyến tin cậy, không gửi bearer token tới URL do client cung cấp.

**Câu 7.** AS xoay khóa ký JWT nhưng vẫn dùng issuer cũ. Có cần coi mọi token là từ issuer mới không?

**Đáp án:** Không. Xoay khóa và đổi issuer là hai thay đổi khác nhau. RS quản lý khóa theo issuer tin cậy và kiểm tra token theo chính sách chuyển đổi.

**Câu 8.** Token issuer A bị thu hồi, nhưng RS dùng cache `active:true` còn hạn 20 giây. Đúng issuer có đảm bảo RS biết thu hồi ngay không?

**Đáp án:** Không. Cửa sổ cache và đồng bộ trạng thái AS có thể trì hoãn việc RS thấy thu hồi; cần TTL/invalidation phù hợp SLO.

## 18. Checklist triển khai issuer

- [ ] Mỗi RS/route xác định **tập issuer được phép** bằng cấu hình tin cậy.
- [ ] Phân biệt issuer identifier với authorization/token/introspection endpoint và với audience.
- [ ] Không tin `iss`, prefix token, URL hoặc header do client cung cấp khi chưa xác minh.
- [ ] Với opaque token, introspection được gọi tại **endpoint AS đã cấu hình**, qua TLS và xác thực RS.
- [ ] Nếu introspection có `iss`, đối chiếu **chính xác** với issuer dự kiến; nếu thiếu, có chính sách/hợp đồng tin cậy rõ ràng.
- [ ] Với JWT, xác minh chữ ký, thuật toán, khóa, `iss`, `aud`, `exp` và các ràng buộc profile trước khi tin claim.
- [ ] Không tải JWKS hoặc metadata từ issuer tùy ý do token/request chỉ định.
- [ ] Chỉ hỗ trợ nhiều issuer khi có định tuyến tin cậy và policy theo issuer/RS.
- [ ] Không gộp `sub` của hai issuer thành cùng principal nếu chưa có identity linking an toàn.
- [ ] Scope, audience, tenant và quyền trên tài nguyên vẫn được kiểm tra riêng.
- [ ] Cache introspection được phân vùng theo issuer/tenant/RS và TTL không vượt giới hạn hiệu lực.
- [ ] Revocation được xử lý tại AS đúng nguồn, đo độ trễ phát hiện tại RS.
- [ ] Khi AS không khả dụng, cache miss không dẫn đến tự cho phép; fail closed và phân loại lỗi đúng.
- [ ] Metadata discovery kiểm tra issuer chính xác và chỉ dùng cấu hình/URL tin cậy.
- [ ] Có test issuer mismatch, sai tenant path, token substitution, SSRF, JWT key confusion, cache cross-issuer.
- [ ] Khi migration/đổi issuer, cập nhật allowlist theo lộ trình, kiểm tra token cũ, cache và ánh xạ principal.
- [ ] Audit/metrics theo issuer nhưng không log raw bearer token hoặc credential.

## Ghi nhớ

**Issuer là ranh giới của sự tin cậy vào bên phát hành access token.** Với **opaque token**, RS xác định issuer chủ yếu qua ngữ cảnh Authorization Server và introspection endpoint **đã được cấu hình tin cậy**, rồi đối chiếu `iss` nếu AS công bố và hợp đồng yêu cầu. Với **JWT access token**, `iss` nằm trong payload nhưng không được tin trước khi xác minh chữ ký và toàn bộ chính sách token.

**Issuer đúng chỉ là điều kiện cần của nhiều quyết định bảo mật**: còn phải kiểm tra `active`, audience, scope, thời hạn, principal/tenant và quyền nghiệp vụ. Hệ thống nhiều AS cần tránh route token tùy ý, so khớp issuer mơ hồ, gộp danh tính trùng `sub` và dùng cache chéo issuer. Thu hồi và khả năng chịu lỗi vẫn cần TTL hợp lý, introspection tin cậy và nguyên tắc **không cấp quyền khi thiếu bằng chứng hợp lệ**.

**Tài liệu tham khảo:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414); [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
