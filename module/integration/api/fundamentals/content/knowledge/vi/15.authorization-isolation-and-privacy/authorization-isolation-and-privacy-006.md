# Phân biệt quyền của ứng dụng với quyền của người dùng được đại diện

## 1. Một ứng dụng gọi API: đang hành động cho ai?

Một doanh nghiệp có hệ thống quản lý đơn hàng, cổng dành cho nhân viên chăm sóc khách hàng và một tiến trình đồng bộ với đơn vị vận chuyển. Cả hai bên đều gọi `Orders API`, nhưng động cơ và danh tính đứng sau các yêu cầu khác nhau:

- **Tiến trình đồng bộ ban đêm** tự động lấy những đơn được phép gửi cho nhà vận chuyển; không có người dùng đang đăng nhập tại thời điểm chạy.
- **Nhân viên chăm sóc khách hàng** đang đăng nhập vào ứng dụng và nhấn nút xem chi tiết một đơn của khách.
- **Ứng dụng web** gọi backend, backend lại gọi một dịch vụ khác để tra cứu thông tin cần thiết cho tác vụ của nhân viên.

Nếu API chỉ kiểm tra rằng “request có access token hợp lệ do một ứng dụng đã đăng ký gửi đến”, tiến trình đồng bộ có thể được cấp quyền xem dữ liệu cá nhân vượt nhu cầu, còn ứng dụng hỗ trợ có thể thay mặt nhân viên đọc dữ liệu mà chính nhân viên ấy không có quyền.

Vấn đề cốt lõi là **phân biệt quyền của ứng dụng (application permission/application-only access)** với **quyền được ủy quyền khi đại diện người dùng (delegated permission/delegated access)**. Hai trường hợp đều có thể dùng OAuth 2.0, nhưng **chủ thể của quyền, cách cấp phép và điều kiện truy cập tài nguyên không giống nhau**.

Bài thuộc chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng API như một hợp đồng giao tiếp giữa các hệ thống, bao gồm request–response, HTTP, dữ liệu, mã lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Ở đây, hợp đồng phải trả lời chính xác: **ai gọi, thay mặt ai, được làm gì, trên dữ liệu của ai và bằng chứng quyền được kiểm tra ở đâu?**

Sau bài học, bạn có thể:

1. Phân biệt workload/application identity, danh tính người dùng, bên hành động (*actor*) và tài nguyên đích.
2. Chọn luồng OAuth phù hợp giữa **client credentials** và **authorization code với PKCE** ở mức khái niệm.
3. Hiểu token ứng dụng, token ủy quyền, audience, scope/role/claim và giới hạn không thể suy luận từ tên claim.
4. Thiết kế **on-behalf-of/token exchange** giữa các API mà không chuyển token sang sai đối tượng nhận.
5. Áp dụng phân quyền theo **người dùng, ứng dụng, tenant, tài nguyên và thao tác**, kể cả khi token hợp lệ.
6. Kiểm thử hành vi `401`/`403`/`404`, ghi log audit và bảo vệ dữ liệu cá nhân khi làm tích hợp.

## 2. Tách bạch danh tính, xác thực, ủy quyền và phân quyền

Các từ thường bị dùng lẫn nhau:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Application/client identity** | Ứng dụng hoặc workload nào đang gọi? | `shipping-sync` hoặc `customer-support-web`. |
| **End-user identity** | Người dùng cuối nào đang yêu cầu tác vụ? | Nhân viên `user_17`. |
| **Authentication** | Bằng chứng nào xác nhận danh tính? | Token được xác minh, session đã xác thực, client certificate mTLS. |
| **Delegation** | Ứng dụng được hành động thay mặt ai, trong phạm vi gì? | `customer-support-web` thay mặt `user_17` đọc đơn. |
| **Authorization** | Request cụ thể có được phép không? | `user_17` được đọc `order_204` thuộc tenant của mình. |
| **Consent/approval** | Ai chấp thuận ứng dụng truy cập phạm vi được yêu cầu? | Người dùng hoặc quản trị viên chấp thuận tích hợp theo chính sách. |
| **Resource ownership/isolation** | Dữ liệu thuộc tổ chức, khách hoặc đối tượng nào? | `order_204` thuộc `tenant_9` và được gán cho nhóm hỗ trợ A. |

Một token đúng chữ ký không trả lời toàn bộ các câu hỏi. Một chứng thư mTLS hợp lệ xác thực một workload ở ranh giới kết nối, nhưng **không tự chứng minh ai là người dùng cuối** hoặc workload ấy được sửa hóa đơn của tenant nào. Một access token đại diện người dùng có thể cho biết user và phạm vi ủy quyền, nhưng **không tự chứng minh user có quyền trên mọi object có ID hợp lệ**.

Điểm quan trọng trong hợp đồng API: **xác thực một danh tính là điều kiện đầu vào cho quyết định phân quyền, không phải chính quyết định phân quyền**.

## 3. Application-only access: ứng dụng tự hành động

Một ứng dụng có thể chạy theo lịch, xử lý queue hoặc trao đổi với đối tác mà **không có người dùng hiện diện**. Ví dụ dịch vụ `shipping-sync` mỗi đêm lấy danh sách kiện cần giao và gửi đến hãng vận chuyển.

Trong mô hình này:

- Caller được xác thực như một **OAuth client/workload/service principal**.
- Hệ thống cấp quyền cho **ứng dụng** thực hiện một tập thao tác, ví dụ `shipments.read.export` trong phạm vi tenant và đối tác được phê duyệt.
- Không được tự gắn một user thật hoặc “user mặc định” vào request chỉ để qua bước kiểm tra quyền.
- Server phải áp chính sách về tenant, resource, trạng thái nghiệp vụ và phạm vi tích hợp **dù request dùng token ứng dụng hợp lệ**.

Một request sau khi token được cấp có thể như sau:

```http
GET /v1/tenants/tenant_9/shipments?status=READY&limit=50 HTTP/1.1
Host: api.example.test
Authorization: Bearer <application_access_token>
Accept: application/json
```

**Ứng dụng không được chọn tenant tùy ý chỉ bằng cách sửa URL.** API phải xác minh client được cấp quyền trên `tenant_9`; truy vấn chỉ trả những shipment mà ứng dụng được phép chuyển cho nhà vận chuyển theo hợp đồng.

### Khi nào hợp lý?

- Đồng bộ tự động giữa hai hệ thống.
- Xử lý nền và tác vụ theo lịch do tổ chức ủy nhiệm.
- Thu thập thống kê kỹ thuật hoặc vận hành đã được cấp quyền riêng.
- Kết nối một đối tác tới **nhóm tài nguyên xác định**, không phải toàn bộ dữ liệu.

### Khi nào không phù hợp?

Khi một nhân viên đang thao tác và kết quả phải phụ thuộc trực tiếp vào quyền riêng của nhân viên ấy, một token ứng dụng có quyền rộng không được dùng làm đường tắt thay cho kiểm tra người dùng. Nếu dùng application-only ở backend để phục vụ frontend, backend vẫn phải **tự xác thực người dùng và thực thi đầy đủ phân quyền theo người dùng**, hoặc thiết kế cơ chế ủy quyền an toàn và có thể kiểm toán. Token ứng dụng không tự mang quyền của người dùng.

## 4. Delegated access: ứng dụng đại diện người dùng

Một nhân viên `user_17` đăng nhập vào cổng hỗ trợ. Ứng dụng muốn gọi `Orders API` để xem đơn mà người này được phép giải quyết. Ứng dụng không được tự biến thành “quản trị viên toàn bộ đơn”; nó chỉ thực hiện các thao tác **trong phạm vi đã ủy quyền và chính sách API cho phép**.

Ví dụ:

```http
GET /v1/orders/order_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <delegated_access_token>
Accept: application/json
```

Để cấp phép, API cần kiểm tra ít nhất:

1. Token do issuer được tin cậy phát hành, dành cho `Orders API` và còn hợp lệ.
2. Token/bối cảnh xác thực phản ánh đúng **người dùng `user_17`** và client được nhận dạng theo quy tắc của hệ thống.
3. Quyền delegated được phép dùng cho thao tác đọc đơn, không bị nhầm với quyền cấp cho ứng dụng chạy nền.
4. Người dùng vẫn có quyền đọc **`order_204`** theo quan hệ, vai trò, tenant, nhóm hỗ trợ và trạng thái.
5. Request không cố đọc hoặc suy đoán dữ liệu của tenant khác.

**Ủy quyền không tạo thêm quyền cho người dùng.** Một user chỉ có quyền đọc đơn của nhóm A thì không được đọc đơn của nhóm B chỉ vì ứng dụng đã được đồng ý sử dụng phạm vi `orders.read`.

### 4.1. Consent không đồng nghĩa mọi tài nguyên đều được mở

Người dùng hoặc quản trị viên có thể chấp thuận ứng dụng truy cập một loại dữ liệu. Sự chấp thuận ấy **không nên vượt quá quyền thực tế của người dùng hoặc chính sách tài nguyên**. Ví dụ `orders.read` mô tả khả năng yêu cầu đọc đơn, nhưng việc có đọc được `order_204` phụ thuộc vào quyền trên chính đơn ấy.

### 4.2. Không có consent trong mỗi request không có nghĩa không có delegation

Một hệ thống có thể ghi nhận sự chấp thuận trước đó, cho phép tổ chức cấp quyền theo chính sách hoặc sử dụng session đăng nhập hiện có. Không được suy rằng chỉ request hiện hộp thoại consent mới là delegated; phân loại phải dựa trên **grant, token và chính sách** của hệ thống danh tính.

## 5. So sánh hai mô hình qua cùng một API

| Tiêu chí | Application-only | Delegated/on-behalf-of user |
|---|---|---|
| **Ai là chủ thể hành động?** | Ứng dụng/workload tự thực hiện theo quyền đã cấp | Ứng dụng hành động nhân danh user đã được xác thực và ủy quyền |
| **Có user tương tác lúc gọi không?** | Không yêu cầu | Thường có user là nguồn ủy quyền, nhưng tác vụ có thể tiếp tục trong giới hạn grant/chính sách |
| **Cơ sở cấp quyền thường gặp** | App role, application scope hoặc policy đối tác | Delegated scope/grant + quyền của user và policy tài nguyên |
| **Luồng OAuth thông dụng** | Client credentials với confidential client | Authorization code với PKCE; backend có thể dùng token exchange/OBO |
| **Dữ liệu thường phù hợp** | Những tài nguyên được phê duyệt cho tích hợp, trong tenant cụ thể | Những tài nguyên user được phép xem/chỉnh |
| **Có thể gọi `/me` không?** | Thường không có “me” là người dùng cuối; phải quy định riêng | Có nếu API xác định `me` theo user subject |
| **Nguy cơ điển hình** | App permission quá rộng; một bí mật lộ ảnh hưởng nhiều dữ liệu | Confused deputy, gửi token sai audience, user bị vượt quyền |
| **Audit cần ghi** | App identity, tenant, operation, resource và job/intent ID | App/actor identity, user subject, tenant, operation, resource |
| **Thu hồi/giới hạn** | Gỡ grant/role/quyền tích hợp, xoay secret/cert | Gỡ consent, scope hoặc quyền user; token/session hết hạn theo policy |

Bảng mô tả **mẫu thiết kế phổ biến**, không phải quy tắc bắt buộc về tên claim của mọi identity provider. Một số nền tảng gọi quyền ứng dụng là *app roles*, nền tảng khác dùng *scopes* hoặc policy riêng. **Tên claim không quyết định loại quyền nếu thiếu hợp đồng issuer/resource server.**

## 6. OAuth 2.0 và OpenID Connect: ai cấp thứ gì?

Để tránh nhầm khi thiết kế, cần phân vai:

- **Resource owner**: bên có quyền kiểm soát quyền truy cập tài nguyên theo mô hình của hệ thống, thường là người dùng trong luồng delegated.
- **Client**: ứng dụng yêu cầu token để dùng API.
- **Authorization server (AS)**: xác thực, quyết định cấp token theo grant/policy và phát hành token.
- **Resource server (RS)**: API kiểm tra token và thực thi phân quyền trên request.
- **Identity Provider/OIDC**: cơ chế dùng để xác thực danh tính người dùng và cấp ID token trong trường hợp OpenID Connect, khi được triển khai.

**OAuth 2.0 chủ yếu là framework ủy quyền, không tự biến mọi access token thành bằng chứng đăng nhập của người dùng.** OpenID Connect bổ sung lớp thông tin danh tính người dùng cho client, gồm ID token theo các quy tắc của OIDC.

### Access token khác ID token

| Thành phần | Mục đích | Không được nhầm thành |
|---|---|---|
| **Access token** | Được client gửi đến API/resource server đã định để xin truy cập | Bằng chứng user đăng nhập dùng cho mọi API bất kỳ |
| **ID token (OIDC)** | Thông tin về sự kiện xác thực và danh tính user dành cho OIDC client theo audience/issuer | Token ủy quyền API; không tự dùng như Bearer access token |
| **Refresh token** | Dùng tại authorization server để xin access token mới theo grant/policy | Token dùng gọi trực tiếp API tài nguyên |
| **Client credential** | Bí mật hoặc khóa/chứng thư để client tự xác thực với AS | Quyền truy cập dữ liệu vô điều kiện |

Nếu backend API chấp nhận **ID token được phát hành cho web client** như access token chỉ vì token có chữ ký hợp lệ, nó có nguy cơ nhận sai audience và thiếu căn cứ phân quyền.

## 7. Client credentials: ví dụ luồng ứng dụng không đại diện user

Trong OAuth 2.0, `client_credentials` là một grant phù hợp với **confidential client** có thể tự xác thực khi xin quyền cho chính mình theo chính sách AS. Không có bước đăng nhập hoặc consent của một người dùng cuối trong mỗi request của luồng này.

```mermaid
sequenceDiagram
    participant A as shipping-sync
    participant AS as Authorization Server
    participant API as Shipping API
    A->>AS: Token request grant_type=client_credentials
    AS->>AS: Xác thực client và kiểm tra app grant
    AS-->>A: Access token cho Shipping API
    A->>API: GET shipments + Bearer access token
    API->>API: Verify token + app identity + tenant/resource policy
    API-->>A: 200 authorized subset hoặc lỗi theo policy
```

Một token request **minh họa** sử dụng client authentication đã được cấu hình với AS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client_authentication_value>

grant_type=client_credentials&scope=shipments.read.export
```

Trong thực tế, client authentication có thể dùng `private_key_jwt`, mTLS hoặc phương thức khác phù hợp; ví dụ Basic không khuyến khích đặt client secret trong tài liệu, script hoặc log. Việc AS chấp nhận tham số `scope` nào phụ thuộc chính sách.

Một phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque_access_token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipments.read.export"
}
```

Token chỉ là chuỗi minh họa. Không thể kết luận mọi client credentials token có `sub` là user, hay mọi token ứng dụng đều có claim `roles`. **Resource server phải biết token profile của issuer** để xác định app identity, grant type hoặc loại quyền một cách đáng tin cậy.

### 7.1. Token ứng dụng không có user thật

Nếu endpoint được định nghĩa là:

```text
GET /v1/me/orders
```

và `me` có nghĩa “người dùng cuối hiện tại”, token ứng dụng không có user identity để giải thích hợp lệ `me`. Có thể từ chối với lỗi thích hợp hoặc xây endpoint riêng cho thao tác ứng dụng:

```text
GET /v1/tenants/tenant_9/shipments
```

Ngay cả với URI tenant cụ thể, server **phải kiểm tra quyền của ứng dụng trên tenant đó**, không tin rằng client được quyền vì biết hoặc đoán được `tenant_9`.

## 8. Authorization code + PKCE: ví dụ luồng người dùng ủy quyền

Với ứng dụng cần quyền dưới danh tính người dùng, luồng **authorization code với PKCE** là một lựa chọn phổ biến. User được đưa đến authorization server để xác thực và đi qua quy trình cấp quyền phù hợp. Client nhận authorization code rồi trao đổi để lấy access token được dùng với resource server.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Ứng dụng hỗ trợ
    participant AS as Authorization Server
    participant API as Orders API
    U->>C: Chọn xem đơn hàng
    C->>AS: Authorization request + PKCE challenge
    AS->>U: Xác thực và xử lý consent/policy
    AS-->>C: Authorization code về redirect URI đã đăng ký
    C->>AS: Đổi code + PKCE verifier (+ client authentication nếu yêu cầu)
    AS-->>C: Access token dành cho Orders API
    C->>API: GET /orders/order_204 + access token
    API->>API: Verify token, app context, user, scope, object/tenant policy
    API-->>C: Trả đơn nếu được phép; ngược lại từ chối
```

**PKCE** ràng buộc bước nhận authorization code với client đã khởi tạo flow, giảm rủi ro khi code bị chặn. PKCE **không phải cơ chế quyết định người dùng được đọc đơn nào**; đó vẫn là công việc authorization của API.

Trong request tới API:

```http
GET /v1/orders/order_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <delegated_access_token>
Accept: application/json
```

API không chỉ nhìn `userId` trong URL do client gửi; nó phải liên kết user subject từ token hoặc session đã xác minh với chính sách tài nguyên.

### 8.1. Public client, confidential client và backend

Một ứng dụng SPA/native không thể bảo vệ client secret như một backend. Không dùng **client secret cứng trong frontend/mobile** để giả vờ là confidential client. Với backend-for-frontend, backend có thể quản lý session/cookie, token và callback theo thiết kế bảo mật; không suy ra tất cả OAuth token phải được lưu trong browser.

Hợp đồng của AS, client và API phải nêu rõ redirect URI, PKCE, state/CSRF protection, token audience và cách bảo vệ token phù hợp với loại client.

## 9. Claim, scope, role và audience: đọc đúng token theo hợp đồng

Một số hệ thống cấp **JWT access token**, nhưng không phải mọi OAuth access token đều là JWT; có thể dùng **opaque token** cùng introspection hoặc xác thực qua hạ tầng được chỉ định.

Một JWT payload **giả lập để giải thích trường**, không phải token thật, không có chữ ký:

```json
{
  "iss": "https://auth.example.test",
  "aud": "https://api.example.test/orders",
  "sub": "user_17",
  "client_id": "customer-support-web",
  "scope": "orders.read",
  "exp": 1795770000,
  "iat": 1795769100,
  "tenant_id": "tenant_9"
}
```

Đây là **một profile minh họa do issuer/resource server thống nhất**. Không được kết luận một provider bất kỳ luôn có `client_id` hoặc `tenant_id` với cùng tên, hay `sub` luôn là một user trong cả token application-only. Các claim như `scp`, `roles`, `azp`, `act` có thể xuất hiện theo sản phẩm/profile khác nhau, cần tài liệu issuer và chính sách xác minh cụ thể.

| Thông tin | Ý nghĩa nên kiểm tra | Bẫy thường gặp |
|---|---|---|
| `iss` | Issuer thuộc tập được tin cậy | Chấp nhận token từ tenant/issuer bất kỳ. |
| `aud` | Token dành cho API đang nhận | Chấp nhận token của API A tại API B. |
| `exp`/`nbf` | Thời hạn hợp lệ | Chỉ giải mã payload mà không xác minh thời gian. |
| `sub` | Subject theo profile token/issuer | Tự suy ra là user thật trong mọi grant. |
| `client_id` hoặc client identity tương đương | Ứng dụng được nhận dạng theo quy tắc issuer | Coi client ID là bí mật hoặc quyền truy cập. |
| `scope`/`roles` | Quyền đã được cấp theo ngữ nghĩa của API/issuer | Suy ra app-only/delegated từ tên claim duy nhất. |
| Tenant claim hoặc tenant context | Phạm vi tổ chức theo nguồn tin cậy | Tin path/query tenant do client tự đặt. |
| `act`/actor metadata nếu được hỗ trợ | Bên thực hiện thay mặt subject theo mô hình token exchange | Coi mọi token có actor là được phép mạo danh user. |

### 9.1. Quy trình xác minh token cần đúng profile

Một resource server nhận JWT cần xác minh đúng **chữ ký, thuật toán cho phép, issuer, audience, hạn sử dụng, key, loại token và các ràng buộc áp dụng**; tránh algorithm confusion, token substitution và chấp nhận claim chưa xác thực. Với opaque token, cần dùng cơ chế introspection/ủy quyền được thiết kế, không cố giải mã như JWT.

**Một access token được phát hành cho Orders API không mặc nhiên hợp lệ với Inventory API** chỉ vì hai API cùng dùng một identity provider. Không bỏ qua `aud` để “dễ tích hợp”.

### 9.2. Scope thường là một điều kiện, không phải toàn bộ quyền

Ví dụ `orders.read` có thể có nghĩa client được yêu cầu đọc đơn, **không có nghĩa được đọc mọi đơn**. Quyết định cuối còn phụ thuộc tổ chức, vai trò user, quan hệ với đơn và policy của từng tài nguyên.

### 9.3. App role và delegated scope cần tách bằng chính sách

Có thể dùng hai quyền minh họa:

```text
Delegated scope: orders.read.own
Application role: orders.sync.export
```

API cần từ chối token application-only khi endpoint đòi `orders.read.own` gắn user, và từ chối token user không đủ quyền ở endpoint tích hợp ứng dụng. Hai loại quyền phải được **phân biệt từ token/grant và policy đáng tin**, không chỉ dựa vào việc chuỗi tên permission trông khác nhau.

## 10. Quyền hiệu lực là kết quả của nhiều điều kiện, không phải một claim

Một mô hình tư duy hữu ích:

```text
ALLOW(request)
  = identity/token hợp lệ
  AND đúng loại quyền (app-only hoặc delegated)
  AND quyền thực hiện operation
  AND client/workload được cho phép
  AND subject/tenant được cho phép
  AND tài nguyên cụ thể được phép
  AND điều kiện nghiệp vụ và chính sách hiện tại hợp lệ
```

Đây là **mô hình khái niệm**, không phải thuật toán bắt buộc của OAuth. Mỗi tổ chức có thể dùng RBAC, ABAC, ReBAC hoặc policy engine theo kiến trúc, nhưng cần bảo đảm mọi điều kiện liên quan được xét.

Ví dụ một nhân viên được giao nhóm hỗ trợ `team_A`:

```text
Token delegated hợp lệ, scope orders.read
User thuộc team_A
order_204 thuộc team_B
→ DENY, dù scope orders.read tồn tại
```

Một app `shipping-sync`:

```text
Token application-only hợp lệ, role shipments.export
Ứng dụng chỉ được kết nối tenant_9
Request tới tenant_10
→ DENY, dù role shipments.export tồn tại
```

Một hệ thống có thể còn yêu cầu đối tượng đang ở trạng thái `READY` trước khi được xuất cho hãng vận chuyển. **Phân quyền và điều kiện nghiệp vụ có thể cùng cần kiểm tra**.

## 11. On-behalf-of giữa nhiều dịch vụ: không chuyển tiếp token tùy tiện

Một request có thể đi qua:

```text
Người dùng → Support Web → Support Backend → Orders API → Billing API
```

Support Backend nhận một access token dành cho chính backend, nhưng muốn gọi Orders API và tiếp tục giữ ngữ cảnh người dùng `user_17`. Nếu nó đơn giản chuyển token cũ cho Orders, có thể sai **audience**, sai phạm vi quyền hoặc vô tình đưa một credential quá rộng cho dịch vụ khác.

Một phương án tiêu chuẩn hóa là **OAuth 2.0 Token Exchange (RFC 8693)**, hoặc một mô hình **on-behalf-of (OBO)** tương đương do nền tảng danh tính hỗ trợ:

1. Backend xác minh request và user context từ nguồn được tin.
2. Backend xác thực chính **workload** của mình với authorization server theo policy.
3. Backend yêu cầu một token mới **dành cho Orders API**, mang thông tin delegated subject/actor cần thiết và quyền không vượt mức được cho phép.
4. Authorization server kiểm tra grant, client, subject, audience và policy.
5. Orders API xác minh token mới, kiểm tra quyền trên từng tài nguyên.
6. Nếu Orders cần gọi Billing, phải có một bước cấp token/ủy quyền phù hợp cho **Billing audience**, không tự tái sử dụng token Orders.

### Sơ đồ khái niệm

```mermaid
sequenceDiagram
    participant U as user_17
    participant B as Support Backend
    participant AS as Authorization Server
    participant O as Orders API
    U->>B: Yêu cầu xem order_204 qua session/token hợp lệ
    B->>B: Xác thực user và client context
    B->>AS: Token exchange/OBO, subject token + client authentication
    AS->>AS: Kiểm tra grant, actor, audience, policy
    AS-->>B: Token mới dành cho Orders API
    B->>O: GET /orders/order_204 + token mới
    O->>O: Xác minh token + user/app/tenant/object policy
    O-->>B: 200 nếu được phép; ngược lại 403/404 theo policy
    B-->>U: Chỉ trả dữ liệu được phép hiển thị
```

**Không phải mọi OAuth provider đều hỗ trợ RFC 8693 hoặc cùng cách gọi là “on-behalf-of”.** Phải đọc và công bố hợp đồng provider đang dùng. Việc đổi token không tự tạo ra quyền mới; nó phải được ràng buộc bởi các cấp quyền, issuer và đối tượng nhận cụ thể.

### 11.1. Subject và actor là hai vai trò khác nhau

Trong mô hình delegation, **subject** có thể là user được đại diện; **actor** là ứng dụng hoặc dịch vụ đang thực hiện. Các hệ thống hỗ trợ token exchange có thể dùng claim như `act` theo profile thích hợp để thể hiện vai trò đó.

Ví dụ minh họa:

```json
{
  "iss": "https://auth.example.test",
  "aud": "https://api.example.test/orders",
  "sub": "user_17",
  "scope": "orders.read",
  "act": {
    "sub": "support-backend"
  },
  "tenant_id": "tenant_9"
}
```

Đây **không phải token được ký hoặc một schema bắt buộc cho mọi AS**. Việc có `act`, ý nghĩa từng trường và cách Orders kiểm tra đều phải được xác định theo profile token được chấp nhận. **Không chấp nhận actor tự khai trong JSON body hoặc HTTP header như bằng chứng đã ủy quyền**.

### 11.2. Phân biệt delegation với impersonation

**Delegation** cho phép ứng dụng thực hiện những thao tác được cấp quyền **thay mặt** user trong ranh giới xác định. **Impersonation** thường được dùng để mô tả một hệ thống hoạt động như thể chính user đang thực hiện, có nguy cơ che mất actor thật nếu không được kiểm soát.

Khi thiết kế, nên ghi nhận **cả user và ứng dụng đang hành động**, mục đích nghiệp vụ và quyền đã sử dụng. Không cho admin hoặc support “chọn bất kỳ userId” trong header để giả lập quyền user mà không có quy trình ủy quyền/audit có kiểm soát.

## 12. Confused deputy: ứng dụng có quyền rộng bị lợi dụng

Một **confused deputy** xảy ra khi một thành phần có quyền mạnh bị một bên khác dẫn dắt sử dụng quyền đó không đúng thẩm quyền. Đây là rủi ro đặc biệt lớn nếu backend dùng token application-only có quyền đọc mọi đơn để phục vụ mọi request từ người dùng.

Ví dụ sai:

```text
user_17 gọi GET /support/orders/order_999
Support Backend không kiểm tra quyền của user_17 trên order_999
Support Backend dùng app token có quyền orders.read.all
Orders API trả order_999
Support Backend gửi dữ liệu cho user_17
```

Về kỹ thuật, mỗi hop có thể có token hợp lệ. Nhưng **quyết định phân quyền tổng thể bị sai**.

Giải pháp:

- Đừng dùng app-wide token chỉ để thay user permission khi tác vụ yêu cầu user context.
- Nếu bắt buộc dùng backend credential có quyền rộng, backend phải thực thi **object-level authorization đầy đủ và có thể kiểm toán**, không chỉ tin UI/URL.
- Ưu tiên token dành đúng API, đúng audience, đúng quyền và đúng user/actor context khi có khả năng.
- Phân tách endpoint application-only với endpoint delegated khi quyền khác nhau căn bản.
- Giới hạn dữ liệu trả về, truy vấn theo tenant, tránh lộ trường không cần cho tác vụ.
- Audit cả user và actor, để biết ứng dụng nào dùng quyền nào.

**Không có “xác thực thành công ở một hop” nào tự thay thế phân quyền cuối cùng trên tài nguyên.**

## 13. Cô lập tenant và object-level authorization

Hai tenant `tenant_9` và `tenant_10` có thể cùng sử dụng một API và cùng một identity provider. Một token hợp lệ của user thuộc `tenant_9` không có nghĩa user được truy cập dữ liệu `tenant_10`.

Ví dụ:

```http
GET /v1/tenants/tenant_10/orders/order_999 HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_token_for_tenant_9>
```

API phải kiểm tra:

1. Token/grant có hợp lệ cho API và loại thao tác không?
2. Caller có quyền truy cập `tenant_10` theo nguồn tin cậy không?
3. `order_999` có thực sự thuộc phạm vi tenant được phép không?
4. User/ứng dụng có quyền trên **chính object** đó không?
5. Các quan hệ owner/team/role có còn hiệu lực không?

### Sai lầm thường gặp: chỉ kiểm tra token rồi truy vấn ID

```text
SELECT * FROM orders WHERE id = :orderId
```

Nếu application layer chỉ kiểm tra access token mà không ràng buộc tenant và object permission, đây là dạng **Broken Object Level Authorization (BOLA)**. Một ID khó đoán chỉ làm tấn công khó thử ngẫu nhiên hơn; **nó không phải quyền truy cập**.

Mô hình tốt hơn là ràng buộc ngay truy vấn/decision với phạm vi đã xác thực:

```sql
-- Pseudocode: chỉ minh họa tư duy, không tự đủ chính sách quyền
SELECT id, status, customer_id
FROM orders
WHERE id = :orderId
  AND tenant_id = :authorizedTenant;
```

Nếu permission còn phụ thuộc nhóm hỗ trợ, người sở hữu hoặc mức nhạy cảm, phải kiểm tra thêm các quan hệ đó. **Không tin `authorizedTenant` do client tự đặt**; nó phải được xác lập từ token/context đã xác minh và policy nguồn.

### 13.1. Collection cũng phải cô lập trước phân trang

Một query danh sách không được chọn 20 bản ghi toàn hệ thống rồi lọc quyền còn 3 bản ghi. Điều kiện tenant/quyền phải áp dụng **trước khi sort, paginate, count và trả response**, nếu không metadata/trật tự cũng có thể rò thông tin tenant khác.

### 13.2. Mọi access path đều cần quyền

Không chỉ `GET /orders/{id}`, mà cả:

- `GET /orders?customerId=...` hoặc search theo email.
- `GET /orders/{id}/attachments/{attachmentId}` và tải file.
- `PATCH /orders/{id}`, `POST /orders/{id}/cancel`.
- Endpoint export, webhook subscription, batch query và operation status.
- Cache/CDN, signed download URL và read model/index.
- Các tài nguyên con được tham chiếu từ một đơn.

Quyền trên một tài nguyên cha không tự suy ra quyền trên mọi tài nguyên liên quan nếu hợp đồng chưa cho phép.

## 14. Endpoint /me chỉ có nghĩa khi có người dùng được đại diện

Một API có thể cung cấp:

```text
GET /v1/me/profile
GET /v1/me/orders
```

Với delegated token, `me` được server giải quyết từ **user subject đã xác minh**, không lấy từ tham số `userId` do client truyền. Với application-only token, nếu không có user, endpoint này phải có chính sách rõ (thường từ chối hoặc không hỗ trợ).

Một endpoint tích hợp khác có thể là:

```text
GET /v1/tenants/{tenantId}/orders
```

Nhưng application-only token cũng không đương nhiên được đọc tenant bất kỳ. Authorization cần xác minh **grant của ứng dụng** và phạm vi liên kết tenant.

**Không âm thầm dùng “user đầu tiên”, tài khoản admin hoặc service account giả làm user** để biến application-only call thành delegated call. Cách làm đó làm sai audit và tăng nguy cơ vượt quyền.

## 15. Quyền theo chức năng khác quyền theo đối tượng

Hai lỗi phổ biến trong API security:

- **Broken Function Level Authorization (BFLA):** caller không có quyền dùng một operation như `POST /v1/admin/refunds` nhưng API chỉ kiểm tra đã đăng nhập.
- **Broken Object Level Authorization (BOLA):** caller được phép dùng `GET /v1/orders/{id}` nhưng không được đọc **một orderId cụ thể**.

Ví dụ:

| Request | Điều phải kiểm tra |
|---|---|
| `GET /v1/orders/order_204` | Có quyền đọc đơn và quyền trên `order_204`. |
| `POST /v1/orders/order_204/refund-requests` | Có quyền đề nghị hoàn tiền theo vai trò, trạng thái và đơn cụ thể. |
| `PATCH /v1/customers/c_17` | Có quyền cập nhật khách `c_17` và **những field được phép sửa**. |
| `GET /v1/reports/export` | Có quyền chạy export và quyền đối với **toàn tập dữ liệu** được xuất. |
| `GET /v1/admin/audit` | Có quyền admin/auditor, không chỉ app token hợp lệ. |

Không nên chỉ cho phép POST/PATCH dựa vào `scope=write`: vẫn cần kiểm tra quyền theo tài nguyên, field, ngữ cảnh và ràng buộc nghiệp vụ.

### Dữ liệu nhạy cảm cần field-level authorization

Một user được xem tình trạng đơn có thể không có quyền xem địa chỉ giao hàng hoặc thông tin thanh toán đầy đủ. **Projection/filter** của API cũng phải được kiểm soát; ẩn một field khỏi UI không có nghĩa client khác không yêu cầu lại bằng `fields=paymentDetails`.

## 16. Consent, admin approval và nguyên tắc quyền tối thiểu

Consent/approval là một phần của quy trình cấp quyền cho client, nhưng không phải lời bảo đảm rằng mọi thao tác về sau đều hợp pháp, phù hợp hoặc vẫn được cho phép.

Một quy trình cấp quyền đúng cần:

- Giải thích rõ **ứng dụng nào** xin quyền, **loại quyền gì** và **nguồn dữ liệu nào**.
- Phân biệt **application-wide permission** với **delegated user permission** trong UI/tài liệu và audit.
- Không xin các quyền quá rộng như “đọc toàn bộ dữ liệu mọi tenant” chỉ để phục vụ một màn hình xem đơn.
- Xác định ai được quyền approve: user, quản trị viên tenant hoặc bên kiểm soát hệ thống.
- Cho phép thu hẹp hoặc thu hồi khi tích hợp không còn cần quyền.
- Giám sát ứng dụng nào còn sử dụng các quyền rộng và có kế hoạch giảm quyền.

Một user đồng ý cho ứng dụng đọc đơn của mình **không** đồng nghĩa ứng dụng có quyền đọc dữ liệu mọi khách trong tenant; và một admin cấp quyền cho app **không** đồng nghĩa app nên hiển thị tất cả dữ liệu đó tới mọi người dùng cuối.

### 16.1. Scope tối thiểu, theo tác vụ

Thay vì một permission `all.write` cho mọi tích hợp, có thể phân tách:

```text
orders.read.assigned
orders.export.for-shipping
orders.refund.request
orders.refund.approve
```

Đây là **tên quyền minh họa**, không phải danh mục chuẩn OAuth. Quyền cần gắn với nhiệm vụ có ý nghĩa và được đánh giá kết hợp với role, tenant và resource.

### 16.2. Quyền có thể thay đổi sau khi token được phát

Người dùng có thể bị chuyển nhóm, bị khóa, mất quyền hoặc rút consent; ứng dụng cũng có thể bị gỡ quyền tích hợp. **Access token còn hạn không bảo đảm mọi policy trước đây vẫn đúng**.

Hệ thống cần cân nhắc token lifetime, revalidation cho thao tác nhạy cảm, introspection/revocation, policy cache TTL, sự kiện thu hồi và hành vi khi identity provider tạm gián đoạn. Mức kiểm tra phù hợp phụ thuộc rủi ro và khả năng vận hành.

## 17. Tác vụ nền bắt đầu từ người dùng: dùng quyền nào khi chạy sau?

Một user nhấn “Xuất báo cáo khách hàng” và API trả `202 Accepted`. Worker chạy nhiều phút sau khi user đã rời trình duyệt.

Có hai thiết kế rất khác nhau:

**A. Tác vụ delegated kéo dài:** Việc chạy tiếp dựa vào một grant/context được phép duy trì theo chính sách. Worker phải xử lý expiry, revoke, thời gian lưu/đường làm mới token và quyền dữ liệu tại thời điểm thực hiện theo cam kết. Không đơn giản lưu access token mãi mãi trong queue.

**B. Tác vụ đã được phê duyệt thành một công việc ứng dụng:** Sau khi xác minh người dùng được phép khởi tạo export, hệ thống tạo **operation resource** chứa mục đích, phạm vi dữ liệu, tenant, chủ thể khởi tạo và policy. Worker thực thi dưới app identity theo **quyền riêng của job đã được cấp**, không được tự mở rộng tập dữ liệu.

Không thể nói chung một lựa chọn luôn đúng. Với báo cáo nhạy cảm, cần định nghĩa rõ: **quyền được kiểm tra khi khởi tạo, khi đọc dữ liệu, khi tải file hay ở cả các thời điểm đó?** Nếu user bị thu hồi quyền giữa quá trình, job có phải dừng hoặc hạn chế kết quả không?

Ví dụ operation resource:

```json
{
  "operationId": "op_901",
  "initiatedByUserId": "user_17",
  "executedByApplication": "report-worker",
  "tenantId": "tenant_9",
  "purpose": "CUSTOMER_SUPPORT_EXPORT",
  "requestedScope": {
    "teamId": "team_A",
    "createdBefore": "2026-12-01T00:00:00Z"
  },
  "status": "PENDING"
}
```

Các trường là **minh họa**. Client không được tự đặt `executedByApplication` hoặc `tenantId` làm bằng chứng quyền; server phải xác lập chúng từ ngữ cảnh đáng tin và lưu lại quyết định kiểm soát truy cập.

## 18. Phân quyền khi cache, export và chia sẻ dữ liệu

Một token delegated có thể khiến `GET /v1/orders` trả tập dữ liệu khác nhau theo user/tenant. Nếu shared cache dùng một khóa không phân biệt quyền, dữ liệu của user A có thể bị trả cho user B.

Cần:

1. Áp dụng phân quyền **trước khi tạo response** và trước khi tính `totalCount`/pagination.
2. Công bố `Cache-Control` thích hợp, ví dụ `private` hoặc `no-store` cho dữ liệu nhạy cảm.
3. Kiểm soát cache key/`Vary` và cách xử lý response có `Authorization` theo RFC 9111; không tự coi mọi CDN tuân thủ đúng policy nếu cấu hình sai.
4. Hạn chế ghi token/PII trong URL và log.
5. Với file export, **phân quyền cả endpoint trạng thái job lẫn endpoint download**, không chỉ kiểm tra lúc tạo export.
6. Với URL ký có hạn, coi URL như capability có thể bị lộ; ràng buộc TTL, phương thức, tài nguyên và điều kiện theo chính sách.
7. Khi quyền user/app bị gỡ, xác định cách vô hiệu hóa liên kết, cache và quyền truy xuất còn hiệu lực.

Một application-only integration được phép xuất danh sách shipment không đồng nghĩa nó được xem mọi bản ghi khách hàng gốc hoặc download toàn bộ attachment của order. **Data minimization** giúp bảo vệ dữ liệu lẫn giảm băng thông.

## 19. Quyền riêng tư: quyền đọc hợp lệ vẫn cần giới hạn mục đích

Một service có thể được cấp quyền hợp lệ để xử lý đơn, nhưng việc **sao chép dữ liệu sang hệ thống khác** vẫn phải phù hợp mục đích và chính sách dữ liệu.

Các câu hỏi cần đặt:

- Bên nhận thực sự cần những trường nào để hoàn thành tác vụ?
- Có thể gửi `shippingAddress` nhưng bỏ email/số điện thoại không cần thiết không?
- Dữ liệu có thể được giữ bao lâu, ai có thể đọc và được xóa theo quy trình nào?
- Khi user thu hồi quyền hoặc công ty chấm dứt hợp đồng tích hợp, có cơ chế ngừng đồng bộ và xử lý dữ liệu đã sao chép không?
- Có cần audit user/ứng dụng nào đã xem hoặc xuất dữ liệu không?
- Khi ghi log, có cần mã hóa, che hoặc loại bỏ dữ liệu cá nhân không?
- Nếu dữ liệu liên quan nhiều tenant hoặc vùng pháp lý, chính sách chuyển vùng và lưu trữ cụ thể là gì?

Đây là câu hỏi thiết kế, không thay thế tư vấn pháp lý cho quy định quyền riêng tư tại từng khu vực. **Có token hợp lệ không phải giấy phép sử dụng dữ liệu cho mọi mục đích.**

### Ví dụ đối tác vận chuyển

Đối tác vận chuyển có thể cần `recipientName`, địa chỉ, cách liên hệ phục vụ giao hàng, mã kiện và trạng thái. Nó thường **không cần** ghi chú chăm sóc khách hàng nội bộ, dữ liệu chống gian lận hoặc lịch sử thanh toán. Thiết kế representation dành cho đối tác theo yêu cầu tối thiểu, thay vì trả nguyên JSON đơn hàng nội bộ.

## 20. HTTP error contract: xác thực khác phân quyền

### 20.1. Phân biệt 401 và 403

- **`401 Unauthorized`** được dùng khi request thiếu thông tin xác thực hợp lệ cho tài nguyên. Dù tên là “Unauthorized”, ý nghĩa thường liên quan **authentication challenge** và response cần có `WWW-Authenticate` phù hợp.
- **`403 Forbidden`** là server hiểu request nhưng từ chối thực hiện, ví dụ caller đã xác thực nhưng không có quyền trên operation/resource.
- **`404 Not Found`** có thể được dùng theo chính sách để **không tiết lộ sự tồn tại** của một tài nguyên bị cấm, miễn hành vi nhất quán và không gây lộ dữ liệu qua response khác.

Một response từ chối do access token không hợp lệ (minh họa Bearer):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Một request đã xác thực nhưng không có quyền đọc order:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-access",
  "title": "Access denied",
  "status": 403,
  "detail": "The caller is not permitted to access this resource."
}
```

`application/problem+json` theo RFC 9457 giúp mô tả lỗi có cấu trúc. **Không trả lý do quá chi tiết như “đơn thuộc tenant bí mật X”** cho caller không có quyền biết.

### 20.2. Không phải lỗi OAuth nào cũng có HTTP response từ API

Nếu hai service dùng mTLS và TLS handshake thất bại vì certificate sai/hết hạn, request có thể **chưa tới tầng HTTP** để trả `401` hoặc `403`. Gateway có thể trả lỗi upstream khác theo topology. Cần phân biệt lỗi kết nối, lỗi token, lỗi phân quyền và lỗi nghiệp vụ.

### 20.3. Khi quyền có thể thay đổi

Một client nhận `403` không nên retry hàng nghìn lần chỉ vì vẫn còn token hợp lệ. Cần xem liệu user thiếu role, ứng dụng thiếu grant, object không thuộc phạm vi hay policy đã thay đổi. Với `401` do token hết hạn, client có thể xin token mới theo flow được hỗ trợ, nhưng **không** biến việc refresh token thành cách bỏ qua `403`.

## 21. Mô hình quyết định cho một request

```mermaid
flowchart TD
    A[API nhận request] --> B{Kênh và token hợp lệ cho API?}
    B -- Không --> C[Chặn: lỗi TLS hoặc 401 theo tầng]
    B -- Có --> D[Phân loại credential và principal đáng tin]
    D --> E{Application-only hay delegated?}
    E -- Application-only --> F[Kiểm tra app role/grant và policy ứng dụng]
    E -- Delegated --> G[Kiểm tra client, user subject và delegated permission]
    F --> H[Kiểm tra tenant/resource/operation]
    G --> H
    H --> I{Object, field, trạng thái và mục đích hợp lệ?}
    I -- Không --> J[403/404 hoặc lỗi nghiệp vụ phù hợp]
    I -- Có --> K[Áp dụng data minimization và thao tác]
    K --> L[Audit actor, subject, tenant, resource, result]
    L --> M[Trả response theo contract HTTP]
```

Sơ đồ không thay thế policy engine hay một sản phẩm IAM cụ thể. Mục đích là giúp người triển khai **không bỏ sót một ranh giới** khi token được chuyển qua nhiều dịch vụ.

## 22. Audit: ai thực hiện, thay mặt ai và đã làm gì?

Một log hữu ích cho operation nhạy cảm cần phân biệt:

| Thuộc tính audit | Vai trò |
|---|---|
| `requestId` / trace ID | Nối các hop phục vụ điều tra. |
| `applicationId` / verified actor | Dịch vụ hoặc client trực tiếp thực thi. |
| `userSubject` nếu delegated | Người dùng được đại diện. |
| `grantType` / permission kind | Application-only hay delegated theo nguồn đáng tin. |
| `tenantId` | Phạm vi tổ chức được phép. |
| `resourceType`/`resourceId` | Đối tượng đã được đọc/sửa. |
| `action`/`method` | Thao tác nghiệp vụ hoặc HTTP. |
| `authorizationDecision` | Cho phép/từ chối và policy/version liên quan nếu phù hợp. |
| `eventTime` và `result` | Thời điểm và kết quả đã xác định. |

Ví dụ một bản ghi **minh họa**, không phải schema chuẩn:

```json
{
  "requestId": "req_501",
  "applicationId": "customer-support-web",
  "userSubject": "user_17",
  "permissionKind": "DELEGATED",
  "tenantId": "tenant_9",
  "action": "orders.read",
  "resourceId": "order_204",
  "authorizationDecision": "ALLOW",
  "policyVersion": "policy-v12"
}
```

**Không ghi raw bearer token, refresh token, client secret, chứng thư khóa riêng hoặc toàn bộ nội dung dữ liệu cá nhân** vào log audit. Độ tin cậy của log còn phụ thuộc chính sách chống sửa/xóa, quyền xem, thời hạn lưu và quy trình truy xuất phù hợp.

Với một request application-only không có user, dùng `userSubject: null` hoặc không có trường theo schema đã định, **không bịa userId**. Với OBO, giữ được cả **actor** và **subject** giúp phát hiện dịch vụ sử dụng quyền sai mục đích.

## 23. Khả năng tương thích khi thay đổi loại quyền

Các thay đổi bảo mật có thể **phá vỡ hợp đồng** ngay cả khi URI, JSON và HTTP method vẫn giữ nguyên.

Một số ví dụ:

- Endpoint trước chấp nhận application-only, nay chỉ cho delegated: tác vụ nền cũ sẽ thất bại.
- Scope `orders.read` trước bao gồm mọi nhóm, nay chỉ đơn được gán: các client có thể nhận ít kết quả hoặc `403`.
- Một API đổi token audience hoặc issuer: các token cũ không được chấp nhận.
- User subject từ định danh nội bộ chuyển sang external subject khác namespace: mapping user cần được bảo toàn.
- Tenant trước lấy từ path, nay lấy từ grant và kiểm tra chéo: client gửi tenant sai có thể bị từ chối.
- Một application role mới được yêu cầu cho export: cần cập nhật phê duyệt/grant và triển khai có kế hoạch.

**Không giải quyết vấn đề tương thích bằng cách tạm tắt kiểm tra quyền**. Thay vào đó, công bố migration, quyền mới, thời gian chuyển đổi, cảnh báo và kiểm thử cả client cũ–server mới lẫn client mới–server cũ.

Khi muốn giữ tương thích, chỉ cho phép khả năng cũ theo một policy rõ có giới hạn và thời hạn; tránh “bật mọi scope cho mọi app” để giảm ticket hỗ trợ.

## 24. Ma trận kiểm thử hợp đồng phân quyền

Không chỉ test “token hợp lệ trả 200”; cần test **đúng loại token, đúng chủ thể, tenant, operation và dữ liệu trả về**.

| Kịch bản | Kỳ vọng |
|---|---|
| Token application-only đúng grant cho tenant_9 | Chỉ truy cập tài nguyên được grant trong tenant_9. |
| Token application-only gọi endpoint chỉ dành delegated `/me` | Bị từ chối theo contract; không tự gán user mặc định. |
| Token delegated user_17 đọc order được giao | Thành công nếu scope, app và policy object đúng. |
| Token delegated user_17 đọc order user_18 không được phép | `403`/`404` theo chính sách, không rò dữ liệu. |
| Token delegated có scope đọc nhưng gọi POST sửa | Từ chối thiếu quyền thao tác. |
| Token app có role export nhưng cố PATCH thông tin nhạy cảm | Từ chối theo operation/field policy. |
| Token đúng chữ ký nhưng sai `aud` | Từ chối; không chấp nhận token của API khác. |
| Token sai issuer, hết hạn, chưa có hiệu lực hoặc bị sửa | Từ chối xác thực. |
| ID token thay cho access token | Từ chối theo token profile; không dùng đăng nhập làm quyền API. |
| Token có scope nhưng tenant path khác grant | Từ chối; không mở rộng dữ liệu bằng sửa URI. |
| App có grant rộng, user không có quyền trên object | Delegated request bị từ chối; không chuyển sang app token để bypass. |
| Backend chuyển token API A sang API B | B từ chối audience sai; dùng OBO/token exchange đúng contract. |
| Header tự khai `X-User-Id` hoặc `X-Actor` | Không thay được user/actor đã xác minh. |
| User mất quyền sau khi được cấp token | Hành vi theo policy revalidation/revocation đã công bố. |
| Token thiếu delegated grant nhưng user có role admin | Không vượt qua yêu cầu grant nếu API đòi cả hai. |
| Collection list nhiều tenant | Chỉ trả items và count trong phạm vi quyền, trước phân trang. |
| Fields/projection chứa dữ liệu bí mật | Không trả trường không được quyền đọc. |
| Batch/export chứa nhiều tài nguyên | Thực thi quyền với toàn tập và báo kết quả theo hợp đồng. |
| GET operation status hoặc tải file export của user khác | Không tiết lộ trạng thái/URL/dữ liệu trái quyền. |
| Cùng một URI với app token và user token | Tập dữ liệu và quyết định đúng từng loại quyền. |
| 401 không có credential hợp lệ | Có challenge phù hợp; không bị nhầm thành 403. |
| 403 với token hợp lệ nhưng thiếu quyền | Không tự retry nóng hoặc lộ sự tồn tại object bí mật. |
| Audit của OBO | Ghi được user subject và actor đã xác thực, không log raw token. |

### Thử trên môi trường test

Dùng hai bộ credential **do môi trường test cấp**:

```bash
# Request do ứng dụng tích hợp chạy nền
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_app_access_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/tenants/tenant_9/shipments?limit=10'

# Request delegated của một user test
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_delegated_access_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/me/orders?limit=10'
```

`example.test` là miền minh họa. Không dùng token production trong tài liệu, shell history hoặc màn hình chia sẻ. Kết quả kiểm thử phải đối chiếu **ID/tenant và những trường được trả**, chứ không chỉ kiểm tra mã `200`.

Đặc biệt, hãy hoán đổi token: app token vào endpoint `/me`, delegated token vào endpoint chỉ dành ứng dụng; xác nhận **không có đường nâng quyền hoặc chuyển ngữ cảnh âm thầm**.

## 25. Bài tập tình huống: cổng hỗ trợ và dịch vụ đồng bộ vận chuyển

Một doanh nghiệp có ba thành phần:

- `Support Portal`: nhân viên đăng nhập và tra cứu đơn của nhóm mình.
- `Shipping Sync`: tiến trình nền chuyển thông tin kiện hàng cho đối tác mỗi 5 phút.
- `Orders API`: nguồn có thẩm quyền cho đơn và dữ liệu khách.

Chính sách dự kiến:

- Nhân viên `user_17` thuộc `tenant_9`, nhóm `team_A`, chỉ được đọc các đơn được gán cho nhóm.
- `Shipping Sync` có app grant `shipments.export` cho `tenant_9`, chỉ được nhận thông tin cần để giao hàng.
- Đối tác vận chuyển không được xem tổng tiền thanh toán, ghi chú hỗ trợ hoặc lịch sử hoàn tiền.
- Một backend khác dùng token application-only có quyền rất rộng để gọi Orders thay mặt người dùng, nhưng chưa kiểm tra quyền của user trên order cụ thể.
- Ứng dụng đang chuyển token của Support Backend sang Orders API dù token đó có audience dành cho Support Backend.
- Khi user xuất báo cáo rồi đăng xuất, worker chạy tiếp 10 phút sau.
- Nhóm đề xuất ghi userId/actor qua `X-User-Id` và `X-Actor` do client tự gửi.

**Câu hỏi:**

1. `Shipping Sync` dùng application-only hay delegated? Vì sao?
2. `Support Portal` nên dùng mô hình nào để bảo toàn quyền theo từng nhân viên?
3. Vì sao app grant `shipments.export` không đủ để xuất mọi shipment của `tenant_10`?
4. Vì sao một request có scope `orders.read` vẫn có thể bị từ chối khi đọc đơn nhóm B?
5. Token có audience Support Backend cần được xử lý thế nào trước khi gọi Orders API?
6. Rủi ro confused deputy ở backend dùng app-wide token là gì và cần thêm bước nào?
7. Những trường nào có thể gửi cho đối tác vận chuyển? Những trường nào cần loại bỏ theo data minimization?
8. Tác vụ export sau khi user đăng xuất có thể được tiếp tục theo những mô hình nào, và cần kiểm tra quyền lúc nào?
9. Có được dùng `X-User-Id` do client gửi để chứng minh user không? Cần thiết kế gì?
10. Đề xuất một bộ contract tests kiểm tra ứng dụng, user, tenant, object, field, audience và audit.

### Gợi ý giải quyết

- **(1)** `Shipping Sync` phù hợp application-only vì chạy tự động không có user đang đại diện; grant phải giới hạn đúng tenant, loại shipment và dữ liệu chia sẻ.
- **(2)** `Support Portal` dùng delegated access hoặc backend kiểm tra quyền user đầy đủ, không coi token app-wide là bằng chứng nhân viên được xem mọi đơn.
- **(3)** Role/scope không tự xác lập tenant; server kiểm tra app-to-tenant grant và tài nguyên đích.
- **(4)** Scope thể hiện khả năng yêu cầu đọc, còn object permission và team assignment có thể từ chối.
- **(5)** Không chuyển token sai `aud`; dùng OBO/token exchange hoặc cơ chế cấp token cho Orders theo policy của issuer.
- **(6)** Backend bị dùng quyền rộng để lấy đơn của người khác. Cần xác thực user, kiểm tra object/tenant authorization và có thể dùng delegated token đúng audience.
- **(7)** Chỉ gửi những trường phục vụ giao hàng, chẳng hạn địa chỉ nhận, mã kiện, trạng thái cần giao; không gửi lịch sử thanh toán, ghi chú nội bộ không cần và dữ liệu chống gian lận.
- **(8)** Có thể duy trì delegated grant trong phạm vi được cho phép hoặc tạo job được phê duyệt rồi chạy bằng quyền riêng của job; cần quy tắc thu hồi, thời điểm revalidation và quyền tải kết quả.
- **(9)** Không. Header tự khai không thay thế bằng chứng user/actor; chỉ tin metadata danh tính được thiết lập từ thành phần đáng tin sau xác minh.
- **(10)** Test các token app/delegated hợp lệ/sai, sai tenant, sai audience, đọc object ngoài quyền, field bị cấm, export trái phép, revoke giữa job và audit subject–actor.

**Bài tập mở rộng:** Vẽ ma trận quyền gồm các hàng `Support Portal (delegated user_17)`, `Shipping Sync (application-only)` và `Report Worker (job context)`; các cột là `GET /me/orders`, `GET /tenant_9/shipments`, `GET /tenant_10/shipments`, `POST /orders/{id}/refund` và `GET /reports/{id}/download`. Giải thích từng quyết định ALLOW/DENY bằng subject, actor, scope, tenant, object và mục đích nghiệp vụ.

## 26. Checklist trước khi triển khai API có hai loại quyền

- [ ] Phân biệt rõ **application-only** và **delegated** trên từng endpoint và tác vụ.
- [ ] Có danh tính được xác thực cho client/workload và user subject khi có delegation.
- [ ] Resource server xác minh issuer, audience, token type/profile, expiry và quyền theo cấu hình tin cậy.
- [ ] Không chấp nhận **ID token** như access token cho API.
- [ ] Không suy ra loại quyền chỉ từ tên `roles` hoặc `scope` mà thiếu profile issuer.
- [ ] Grant được thiết kế theo quyền tối thiểu, phân biệt app permission với delegated permission.
- [ ] Có authorization theo **tenant, object, function, field và trạng thái nghiệp vụ**.
- [ ] Không cho app token được ngầm coi là user token hoặc gọi `/me` như một user giả.
- [ ] OBO/token exchange phát token mới đúng audience; không chuyển token cũ vô điều kiện.
- [ ] Không tin `X-User-Id`, `X-Actor` hoặc metadata proxy do bên ngoài tự khai.
- [ ] Có thiết kế tránh confused deputy và không lấy app-wide privilege để bypass user checks.
- [ ] Consent/admin approval, revoke và token lifetime có đường xử lý rõ ràng.
- [ ] Quyền của các background jobs được xác định ở thời điểm khởi tạo, chạy và tải kết quả theo policy.
- [ ] Collection, pagination, export, URL ký và CDN/cache không rò dữ liệu giữa tenant/user.
- [ ] Response chỉ chứa các field cần cho mục đích đã cấp quyền.
- [ ] Audit có subject, actor, app identity, tenant, resource và kết quả nhưng không lộ raw token.
- [ ] Lỗi `401`/`403`/`404` được phân biệt, không bật bypass để giải quyết tương thích.
- [ ] Contract tests gồm token sai audience, cross-tenant, BOLA/BFLA, delegated/app-only và thu hồi quyền.

## 27. Ghi nhớ

**Quyền của ứng dụng và quyền của người dùng được đại diện là hai loại ủy quyền khác nhau.** Application-only cho phép một workload thực hiện tác vụ bằng quyền được cấp cho **chính ứng dụng**, thích hợp với đồng bộ/tác vụ nền. Delegated access cho phép client hành động **nhân danh người dùng**, nhưng hành động chỉ hợp lệ khi grant và quyền thực tế của user, tenant, object và operation đều thỏa.

OAuth có thể cung cấp các grant, token, scope và cơ chế token exchange/OBO để truyền ngữ cảnh, nhưng **không có access token nào tự thay thế quyết định phân quyền trên dữ liệu**. Khi thiết kế hợp đồng API, phải xác định rõ *ứng dụng nào đang gọi, người dùng nào được đại diện nếu có, token dành cho API nào, quyền được cấp thuộc loại nào, tài nguyên của ai và mục đích sử dụng là gì*. Phân quyền đúng còn cần data minimization, audit, quản lý thu hồi và kiểm thử qua nhiều hop; tránh biến application privilege thành đường tắt để đọc dữ liệu của người khác.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) (grant, client credentials, authorization code); [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636); [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693) (subject/actor và trao đổi token); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) (đối tượng API đích); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) (`WWW-Authenticate` và lỗi Bearer); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) (JWT access token profile); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) (ID token); [OWASP API Security Top 10](https://owasp.org/API-Security/) (BOLA/BFLA); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
