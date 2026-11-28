# Token claims: từ thông tin trong token đến quyết định phân quyền an toàn

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Giải thích **claim** là gì, claim đến từ đâu và vì sao một claim chỉ đáng tin khi token đã được xác minh đúng cách.
- Phân biệt claim về danh tính, tính hợp lệ của token, phạm vi được ủy quyền và ngữ cảnh nghiệp vụ; phân biệt **access token**, **ID token** và **refresh token**.
- Đọc và kiểm tra các claim phổ biến như `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, `scope` và các claim riêng như `tenant_id`, `roles`.
- Chuyển claim thành dữ liệu đầu vào cho quyết định **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền trên từng đối tượng và ranh giới tenant.
- Thiết kế xử lý khi claim đã cũ, quyền thay đổi, token bị thu hồi hoặc một token hợp lệ được dùng sai mục đích.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, token claims là điểm nối giữa **xác thực** (ai đang gửi yêu cầu, token có đáng tin không) và **phân quyền** (chủ thể này có được thực hiện hành động cụ thể trên tài nguyên cụ thể, trong ngữ cảnh hiện tại hay không). Hai quyết định cần được thực hiện riêng, đặc biệt ở phía server.

## 2. Claim là gì và nằm ở đâu?

**Claim** là một phát biểu có cấu trúc về chủ thể, token hoặc ngữ cảnh, thường có dạng cặp *tên – giá trị*. Ví dụ:

```json
{
  "sub": "user_42",
  "tenant_id": "tenant_A",
  "scope": "documents:read documents:write"
}
```

Những giá trị này có thể cho biết *ai* đang gọi API, token được cấp cho *API nào* và *phạm vi quyền đã được cấp*. Chúng **không tự mình chứng minh** yêu cầu truy cập đã được cho phép. API vẫn phải xác minh nguồn phát hành token và áp dụng chính sách lên tài nguyên thật.

Một định dạng thường gặp của access token là **JWT** (JSON Web Token). JWT dạng được ký, thường là JWS, chứa ba phần được nối bằng dấu chấm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

```mermaid
flowchart LR
    A[JWT nhận từ client] --> B[Kiểm tra chữ ký và ràng buộc token]
    B --> C[Claims đã xác minh]
    C --> D[Đọc tài nguyên và ngữ cảnh đáng tin]
    D --> E{Chính sách cho phép?}
    E -->|Có| F[Thực hiện hành động]
    E -->|Không| G[Từ chối]
```

- **Header** mô tả cách token được bảo vệ, ví dụ `alg` và `kid`; các giá trị này là dữ liệu đầu vào chưa đáng tin cho đến khi được kiểm tra theo cấu hình của server.
- **Payload** chứa claims. Base64URL chỉ là cách mã hóa biểu diễn; bất kỳ ai cầm JWT thông thường đều có thể đọc payload. **JWT được ký không mặc nhiên được mã hóa bí mật**.
- **Signature** cho phép bên nhận kiểm tra tính toàn vẹn và nguồn ký theo thuật toán, khóa và quan hệ tin cậy đã cấu hình. Việc tách payload hoặc giải mã Base64URL **không phải** là xác minh token.

Không phải access token nào cũng là JWT. **Opaque token** thường là chuỗi không tự mang claims có thể đọc được; API tra cứu hoặc introspect token tại dịch vụ phát hành để lấy thông tin và trạng thái hợp lệ. Dù dùng định dạng nào, kết quả xác minh phải trở thành dữ liệu đầu vào đã được kiểm soát trước khi phân quyền.

## 3. Ví dụ một access token đã xác minh

Payload minh họa bên dưới giả định access token được phát hành cho API quản lý tài liệu. Các mốc thời gian Unix chỉ dùng để minh họa cấu trúc, không dùng làm token thực tế.

```json
{
  "iss": "https://identity.example.com",
  "sub": "user_42",
  "aud": "https://documents-api.example.com",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "token_7b29c0",
  "client_id": "portal-web",
  "scope": "documents:read documents:write",
  "tenant_id": "tenant_A",
  "roles": ["editor"]
}
```

Server chỉ được sử dụng payload này sau khi đã xác minh chữ ký và các điều kiện liên quan. Các claim riêng như `tenant_id` và `roles` có ý nghĩa **theo hợp đồng do hệ thống phát hành token và API thống nhất**; chúng không phải claim phân quyền chuẩn áp dụng cho mọi nhà cung cấp danh tính.

### 3.1. Nhóm claim xác định token có hợp lệ cho API không

| Claim | Ý nghĩa | Kiểm tra ở API |
| --- | --- | --- |
| `iss` (issuer) | Bên phát hành token | So khớp chính xác với issuer tin cậy đã cấu hình. |
| `aud` (audience) | Bên nhận mà token hướng đến; có thể là chuỗi hoặc mảng | Phải chứa định danh audience của API hiện tại theo quy tắc thư viện và cấu hình; không dùng token dành cho API khác. |
| `exp` (expiration) | Thời điểm token hết hạn | Từ chối token đã hết hạn; chỉ cho phép độ lệch đồng hồ nhỏ có kiểm soát. |
| `nbf` (not before) | Thời điểm sớm nhất token được chấp nhận | Từ chối token chưa đến thời điểm hiệu lực. |
| `iat` (issued at) | Thời điểm phát hành | Kiểm tra tính hợp lý, giới hạn tuổi token nếu chính sách yêu cầu; `iat` không thay cho `exp`. |
| `jti` (JWT ID) | Định danh của một token | Dùng hỗ trợ theo dõi, phát hiện phát lại hoặc danh sách thu hồi **nếu** server thực sự duy trì trạng thái tương ứng. |

`iss`, `aud`, `exp`, `nbf` và `iat` là các tên claim đăng ký trong JWT; không phải claim nào cũng bắt buộc ở mọi JWT theo định dạng gốc. **API phải quy định tập claim bắt buộc cho loại token mình chấp nhận**, thay vì mặc định token thiếu `aud` hoặc `exp` vẫn dùng được. Với OAuth 2.0 JWT access token theo profile tương ứng, các yêu cầu cụ thể còn phụ thuộc profile và nhà phát hành.

### 3.2. Nhóm claim mô tả chủ thể và phạm vi quyền

| Claim | Công dụng thường gặp | Giới hạn cần nhớ |
| --- | --- | --- |
| `sub` (subject) | Định danh chủ thể mà token nói đến | Có thể là người dùng hoặc service tùy loại token; không suy diễn luôn là người dùng. Giá trị phải được hiểu trong phạm vi issuer. |
| `client_id`, `azp` | Định danh ứng dụng/client được ủy quyền theo từng profile | Không đồng nghĩa người dùng, không chứng minh client có mọi quyền của `sub`. |
| `scope` hoặc `scp` | Các phạm vi được cấp, ví dụ `documents:read` | Quy ước cách biểu diễn tùy issuer; scope là giới hạn được cấp cho token, **không phải** bằng chứng có quyền với mọi tài liệu. |
| `roles`, `permissions` | Vai trò hoặc quyền do hệ thống tự định nghĩa | Phải biết role áp dụng ở tenant/tài nguyên nào, phiên bản chính sách nào; không nhận chuỗi `admin` chung chung cho mọi nơi. |
| `tenant_id`, `org_id` | Tenant hoặc tổ chức mà token được cấp để hoạt động | Cần kiểm tra với tenant thực của tài nguyên và tư cách thành viên còn hiệu lực. |
| `auth_time`, `acr`, `amr` | Thời điểm và mức/phương thức xác thực, tùy profile | Hữu ích cho chính sách yêu cầu xác thực gần đây hoặc xác thực mạnh; không thay cho kiểm tra quyền tài nguyên. |
| `cnf` | Thông tin ràng buộc token với khóa hoặc bên gửi trong một số profile | Chỉ có tác dụng chống lạm dụng token bị sao chép khi API thực thi cơ chế xác minh bên gửi tương ứng. |

Tên `scope`, `scp`, `roles`, `permissions` và `tenant_id` không có cùng ngữ nghĩa ở mọi hệ thống. Trước khi lập trình, đội phát hành token và đội API cần thống nhất **schema, kiểu dữ liệu, nguồn cấp quyền, phạm vi tenant, thời hạn và quy tắc cập nhật**. Nếu cần tên claim tùy biến có khả năng tránh xung đột, có thể dùng tên theo namespace đã được quy ước.

### 3.3. Ba loại token thường dễ bị nhầm

| Loại token | Mục đích chính | Bên nên sử dụng | Sai lầm cần tránh |
| --- | --- | --- | --- |
| **Access token** | Gọi tài nguyên/API trong phạm vi được cấp | Resource server/API phù hợp `aud` | Coi scope là quyền truy cập tất cả object. |
| **ID token** | Truyền thông tin về phiên xác thực cho OAuth/OIDC client | Ứng dụng client được chỉ định trong `aud` | Gửi ID token đến API thay cho access token. |
| **Refresh token** | Xin access token mới từ authorization server | Client và token endpoint theo luồng được cấp phép | Dùng refresh token để gọi resource API hoặc đưa vào log. |

Một API cần phân biệt **token type**, issuer, audience và mục đích sử dụng theo profile/cấu hình. Việc một ID token cũng là JWT có `sub`, chữ ký hợp lệ và `exp` chưa hết hạn không biến nó thành access token hợp lệ đối với API đó.

## 4. Từ claim đến quyết định authorization

Trong hệ thống phân quyền, một yêu cầu thường có bốn thành phần:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Giả sử `user_42` gọi `GET /documents/doc_91` với access token của `tenant_A`:

| Thành phần | Lấy từ đâu? | Ví dụ |
| --- | --- | --- |
| **Subject** | Principal được tạo từ token **đã xác minh**, kết hợp dữ liệu tài khoản cần thiết | `issuer=https://identity.example.com`, `sub=user_42` |
| **Action** | Route và thao tác do server định nghĩa | `documents:read` |
| **Resource** | Bản ghi server tra từ `doc_91` và quan hệ sở hữu | `doc_91`, `tenant_id=tenant_A`, `owner_id=user_88` |
| **Context** | Thành viên tenant hiện tại, trạng thái tài nguyên, thời gian, chính sách | Thành viên đang hoạt động; tài liệu chưa bị khóa |

Quyết định có thể yêu cầu đồng thời:

1. Token hợp lệ cho API hiện tại và có scope `documents:read`.
2. Chủ thể có tư cách thành viên còn hiệu lực trong tenant chứa tài liệu.
3. Tenant trong token phù hợp với tenant của tài nguyên (nếu access token được cấp theo tenant).
4. Chính sách RBAC/ABAC hiện tại cho phép hành động; có thể có thêm kiểm tra quyền trên từng object hoặc quyền của chủ sở hữu.

**Có `roles: ["editor"]` chưa đủ để kết luận `ALLOW`.** Một `editor` của `tenant_A` không tự động được đọc tài liệu của `tenant_B`; một editor cũng có thể bị giới hạn chỉ đọc tài liệu thuộc dự án mình tham gia. Cấp quyền toàn cục và quyền theo tenant hoặc object phải được định nghĩa rõ.

### 4.1. Ví dụ pseudocode ở phía server

Ví dụ sau minh họa cách tổ chức kiểm tra. Hàm `verifyAccessToken` đại diện cho thư viện xác minh có cấu hình cố định; các thao tác cơ sở dữ liệu và phép kiểm tra quyền là pseudocode, không phải mã chạy độc lập.

```ts
async function readDocument(bearerToken: string, documentId: string) {
  // 1. Authentication: xác minh token, loại token và audience của API.
  const claims = await verifyAccessToken(bearerToken, {
    issuer: "https://identity.example.com",
    audience: "https://documents-api.example.com",
    allowedAlgorithms: ["RS256"],
    requiredClaims: ["sub", "iss", "aud", "exp", "tenant_id"]
  });

  if (!claims.sub || !claims.tenant_id) throw unauthorized();

  // 2. Resource: lấy đối tượng thực từ server, không tin tenant_id từ URL/body.
  const document = await db.documents.findById(documentId);
  if (!document) throw notFound();

  // 3. Ranh giới tenant và tư cách thành viên còn hiệu lực.
  if (claims.tenant_id !== document.tenantId) throw forbidden();
  const member = await db.memberships.findActive({
    subjectId: claims.sub,
    issuer: claims.iss,
    tenantId: document.tenantId
  });
  if (!member) throw forbidden();

  // 4. Scope của token giới hạn quyền; policy kiểm tra quyền thực tế.
  if (!hasExactScope(claims.scope, "documents:read")) throw forbidden();
  const allowed = await policy.can({
    subject: member,
    action: "documents:read",
    resource: document,
    context: { tenantId: document.tenantId }
  });
  if (!allowed) throw forbidden();

  return document;
}
```

`hasExactScope` phải kiểm tra một **phần tử scope hoàn chỉnh** sau khi parse theo định dạng issuer công bố. Không được dùng phép tìm chuỗi con như `scope.includes("read")`: `documents:read:anything` hoặc `not-documents:read` có thể bị nhận nhầm. Nếu schema sai, claim thiếu hoặc kiểu dữ liệu bất thường, hệ thống phải từ chối.

Luồng này cũng cho thấy **xác minh token ở middleware không thay thế phân quyền ở handler/service**. Khi API liệt kê nhiều bản ghi, cần áp chính sách vào truy vấn hoặc lọc kết quả ở tầng dữ liệu; không tải mọi tài liệu rồi trả về dựa trên một kiểm tra scope tổng quát. Khi cập nhật/xóa, kiểm tra quyền ngay trước hành động và xử lý đồng thời phù hợp để hạn chế TOCTOU.

### 4.2. RBAC, ABAC và object-level authorization

- **RBAC:** `roles` có thể làm đầu vào để tra quyền của `editor`, `viewer` hoặc `tenant_admin`. Server phải biết role gắn với tenant nào và còn hiệu lực hay không.
- **ABAC:** chính sách còn xét thuộc tính của tài liệu như `classification`, `status`, `owner_id` và thuộc tính môi trường như phiên xác thực mạnh còn mới. Thuộc tính chỉ nên lấy từ nguồn đáng tin phù hợp.
- **Object-level:** dù token có `documents:write`, thao tác `PATCH /documents/{id}` vẫn cần kiểm tra `id` đó thuộc phạm vi được quản lý. Thiếu kiểm tra này dễ dẫn đến BOLA/IDOR.
- **Tenant isolation:** cả API đọc một object, truy vấn danh sách, báo cáo, export và tác vụ nền đều phải giới hạn tenant từ phía server. Claim tenant chỉ là một ràng buộc; không làm chứng cứ duy nhất cho quyền truy cập dữ liệu tenant.

## 5. Quy tắc xác minh trước khi tin claims

Trình tự xử lý đề xuất cho API nhận access token:

1. **Nhận token qua kênh bảo vệ:** dùng HTTPS; với bearer token, ai sở hữu token có thể sử dụng nó trong thời gian hiệu lực nếu không có ràng buộc bổ sung. Hạn chế lưu token vào URL, log và nơi không kiểm soát.
2. **Chọn cấu hình tin cậy của API:** biết trước issuer chấp nhận, audience, loại token, thuật toán cho phép và cách lấy khóa tin cậy. Không lấy `iss`/`jku`/địa chỉ JWKS do token tự khai rồi tải tùy ý để tin ngay.
3. **Xác minh bảo vệ mật mã:** kiểm tra chữ ký với khóa phù hợp, thuật toán theo allowlist và quy tắc chọn khóa được kiểm soát. Không chấp nhận `alg: none`, nhầm lẫn khóa đối xứng/bất đối xứng hoặc thay thuật toán theo giá trị header mà không kiểm tra.
4. **Kiểm tra registered claims:** `iss`, `aud`, hạn `exp`, điều kiện `nbf` và các field bắt buộc khác; xử lý clock skew nhỏ, có giới hạn. Cần hỗ trợ khóa quay vòng và cache JWKS an toàn.
5. **Kiểm tra mục đích và schema:** token phải đúng loại (ví dụ access token), claim có kiểu dữ liệu đúng, giới hạn độ dài và giá trị; từ chối token sai cấu trúc hoặc có các giá trị trái hợp đồng.
6. **Kiểm tra trạng thái bổ sung khi cần:** thu hồi phiên, trạng thái tài khoản, tenant membership và quyền nhạy cảm có thể cần truy vấn nguồn hiện tại hoặc introspection.
7. **Chạy policy authorization:** dùng claims đã xác minh, thông tin tài nguyên và ngữ cảnh do server kiểm soát; mặc định `DENY` nếu không khẳng định được đủ điều kiện.

Đối với token theo tiêu chuẩn hoặc nhà cung cấp cụ thể, nên dùng thư viện JWT/OAuth/OIDC được duy trì và tuân thủ profile áp dụng. Không tự viết thuật toán kiểm tra chữ ký hay parser mật mã. Nếu dùng opaque token, thay bước xác minh chữ ký cục bộ bằng introspection hoặc cơ chế xác minh đã được thỏa thuận, đồng thời kiểm tra token đang `active` và các ràng buộc audience/scope tương ứng.

**Phân biệt lỗi:** token thiếu, sai chữ ký, sai issuer/audience, chưa có hiệu lực hoặc hết hạn thường dẫn đến `401 Unauthorized` (đúng tên HTTP nhưng biểu đạt vấn đề xác thực); token hợp lệ nhưng bị policy từ chối thường dẫn đến `403 Forbidden`. Có thể dùng `404 Not Found` có chủ đích để tránh tiết lộ sự tồn tại của tài nguyên, nhưng phải giữ kiểm tra quyền nhất quán.

## 6. Khi claims thay đổi hoặc trở nên lỗi thời

Claims trong JWT tự chứa là một **ảnh chụp tại thời điểm phát hành**. Ví dụ, lúc 09:00 token có `roles: ["tenant_admin"]`; đến 09:05 người dùng bị thu hồi vai trò nhưng token chỉ hết hạn lúc 09:15. Nếu API chỉ dựa vào role trong JWT, người dùng có thể giữ quyền trong khoảng đó.

Các cách xử lý cần lựa chọn theo mức rủi ro:

| Cách làm | Tác dụng | Đánh đổi |
| --- | --- | --- |
| Access token sống ngắn | Rút ngắn cửa sổ quyền cũ | Không thu hồi tức thì; cần luồng làm mới phù hợp. |
| Tra thành viên và quyền hiện tại | Phản ánh việc khóa tài khoản, đổi role/tenant nhanh hơn | Tốn truy vấn; cache phải có hạn, phiên bản và cơ chế vô hiệu phù hợp. |
| Introspection hoặc token trạng thái tại server | Có thể kiểm tra token còn hiệu lực khi xử lý | Phụ thuộc vào dịch vụ phát hành và độ sẵn sàng của nó. |
| Danh sách thu hồi theo `jti` / phiên | Có thể từ chối token cụ thể trước `exp` | Phải lưu, đồng bộ và tra trạng thái; `jti` một mình không tự thu hồi. |
| `permissions_version` hoặc mốc đổi quyền tùy biến | Phát hiện token mang phiên bản quyền cũ | API phải đối chiếu với phiên bản hiện tại tại nguồn tin cậy. |

Việc refresh access token có thể tạo claims mới, nhưng **không đảm bảo** phiên đã được hủy hoặc quyền vừa bị thu hồi được phản ánh tức thì. Refresh token phải được bảo vệ và quản lý vòng đời riêng, gồm thu hồi/rotation nếu thiết kế yêu cầu. Với thao tác nhạy cảm (ví dụ xuất dữ liệu, thay đổi vai trò, xóa hàng loạt), ưu tiên kiểm tra quyền hiện tại ngay tại server; nếu cần xác thực lại, kiểm tra `auth_time`/`acr` theo hợp đồng issuer và chính sách step-up.

### Bảo mật dữ liệu trong claims

- Không nhét mật khẩu, bí mật API, khóa, token khác hoặc dữ liệu cá nhân nhạy cảm vào JWT thường; payload có thể bị đọc bởi bên cầm token.
- Chỉ đưa dữ liệu thật sự cần cho bên nhận, giới hạn kích thước; không dùng JWT làm hồ sơ đầy đủ của người dùng.
- Không ghi nguyên access token/refresh token vào log. Khi kiểm toán, ưu tiên `sub`, issuer, action, resource/tenant, kết quả policy, mã yêu cầu; `jti` hoặc dấu vết token chỉ khi cần và được xử lý an toàn.
- Không tự lấy quyền từ nội dung client có thể chỉnh sửa (`user.role` trong request body, thông số tenant trong URL, hoặc payload JWT chưa xác minh).

## 7. Các tình huống sai sót thường gặp

**Tình huống A – sửa claim vai trò.** Người dùng thay `roles: ["viewer"]` thành `roles: ["admin"]` trong payload JWT rồi gửi lên API. Chữ ký không còn hợp lệ: API phải từ chối token trước khi đọc role. Nếu hệ thống chỉ Base64URL-decode payload, đây là lỗi nghiêm trọng.

**Tình huống B – token đúng chữ ký nhưng sai audience.** Token do cùng issuer ký cho API thanh toán được gửi sang API tài liệu. Nếu API tài liệu không kiểm tra `aud`, nó có thể tiếp nhận một token không dành cho mình. Kiểm tra issuer và chữ ký riêng lẻ chưa đủ.

**Tình huống C – vượt ranh giới tenant.** Token `tenant_A`, role `editor`, scope `documents:read` được dùng để gọi `GET /documents/doc_B` trong `tenant_B`. Tài nguyên phải được nạp/tra cứu theo tenant được phép, hoặc kiểm tra tenant của bản ghi và membership có hiệu lực; yêu cầu phải bị từ chối.

**Tình huống D – quyền đã bị thu hồi.** Token chưa hết hạn vẫn có `roles: ["tenant_admin"]` dù vai trò bị gỡ. Với hành động quản trị, cần xác minh quyền hiện tại hoặc sử dụng cơ chế vô hiệu hóa đã thiết kế; `exp` không giải quyết việc thu hồi ngay lập tức.

**Tình huống E – nhầm ID token với access token.** Client gửi ID token cho API, và API chỉ xem `sub`, `exp` rồi cho truy cập. API phải kiểm tra mục đích và audience của loại token chấp nhận, không suy luận từ việc có một claim danh tính.

**Tình huống F – scope quá rộng.** Token `documents:read` không có nghĩa chủ thể đọc được toàn bộ cơ sở dữ liệu. Danh sách, truy vấn theo ID, export, file đính kèm và đường dẫn tải xuống đều cần quy tắc quyền trên dữ liệu thực tế.

## 8. Bài tập thực hành và kiểm thử

Hệ thống quản lý tài liệu có `tenant_A` và `tenant_B`. `user_42` là editor còn hiệu lực trong `tenant_A`, không phải thành viên `tenant_B`. Access token đã xác minh có `sub=user_42`, `tenant_id=tenant_A`, `scope="documents:read documents:write"` và `exp` chưa qua. `doc_A` thuộc `tenant_A`, `doc_B` thuộc `tenant_B`; policy cho phép editor đọc và sửa tài liệu chưa bị khóa trong tenant mình.

Hãy dự đoán kết quả và chỉ ra lớp kiểm tra chịu trách nhiệm:

| Yêu cầu / điều kiện | Kết quả mong đợi | Nơi kiểm tra |
| --- | --- | --- |
| `GET /documents/doc_A`, tài liệu chưa khóa | `ALLOW` nếu mọi ràng buộc đã thỏa | Token validation + scope + tenant + policy |
| `PATCH /documents/doc_A`, tài liệu đã khóa | `DENY` | Thuộc tính `status` của object trong ABAC/policy |
| `GET /documents/doc_B` | `DENY` | Ranh giới tenant và membership/object access |
| `GET /documents/doc_A` nhưng token sai `aud` | `401` | Xác minh access token |
| `GET /documents/doc_A` nhưng token hết hạn | `401` | Kiểm tra `exp` |
| `GET /documents/doc_A` nhưng scope chỉ có `documents:write` | `403` | Kiểm tra scope theo hành động |
| `GET /documents/doc_A` nhưng tài khoản bị gỡ khỏi tenant | `403` (hoặc chính sách che tồn tại trả `404`) | Membership hiện tại |
| Client sửa `tenant_id` trong JWT ký | `401` | Kiểm tra chữ ký |

Khi triển khai kiểm thử, bổ sung trường hợp thiếu `iss`/`aud`/`exp`, `roles` có kiểu sai, token của issuer khác, ID token bị dùng nhầm, token thay khóa, `nbf` ở tương lai, scope có tên gần giống và đường dẫn truy cập tài liệu qua list/search/export. Quan sát log xác nhận yêu cầu bị từ chối theo đúng lớp xử lý nhưng **không làm lộ token hoặc dữ liệu tenant khác**.

## 9. Nguyên tắc cần mang sang các bài tiếp theo

Token claims cung cấp **bằng chứng và dữ liệu đầu vào có giới hạn**, không phải quyết định cho phép cuối cùng. Chỉ sử dụng claims sau khi xác minh đúng **nguồn phát hành – bên nhận – loại token – hiệu lực – chữ ký/trạng thái**. Quyền được quyết định bằng cách kết hợp `sub`, scope và các claim phù hợp với **action**, **resource**, **tenant**, quan hệ thành viên và chính sách tại thời điểm xử lý. Hãy đặt kiểm tra ở server, mặc định từ chối, bảo vệ vòng đời token và kiểm toán kết quả của quyết định quyền truy cập.

### Tài liệu tham khảo

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
