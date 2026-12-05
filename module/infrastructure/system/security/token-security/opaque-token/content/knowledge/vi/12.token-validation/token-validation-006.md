# Kiểm tra issuer khi xác minh opaque access token

Trong chương **Token validation** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này tập trung vào **kiểm tra issuer (bên phát hành token)** khi Resource Server (RS) bảo vệ API bằng **opaque access token** theo OAuth 2.0. Trọng tâm không phải giải mã một chuỗi token, mà là xác lập **Authorization Server (AS) đáng tin cậy**, dùng **introspection** để xác minh token và bảo đảm kết quả xác minh thuộc **đúng miền phát hành đã được phép**.

Một opaque token có thể chứa những ký tự ngẫu nhiên và không cho biết nó được phát hành bởi ai. Vì thế, cách kiểm tra issuer của opaque token khác với kiểm tra claim `iss` trong JWT: **nguồn metadata, danh tính endpoint introspection và hợp đồng tin cậy giữa RS–AS** là phần quan trọng của quá trình xác minh.

Bài học giúp bạn:

1. Hiểu issuer là gì, khác `client_id`, `sub`, audience và Resource Server ra sao.
2. Xác định vì sao **RFC 7662** coi `iss` trong introspection response là trường **tùy chọn**.
3. Xây dựng kiểm tra issuer an toàn khi chỉ có một AS hoặc nhiều AS/tenant.
4. Ngăn **token substitution**, **issuer confusion** và rò rỉ bearer token qua introspection sai đích.
5. Áp dụng issuer context cho cache, revocation, quyền tài nguyên, xử lý lỗi và kiểm thử.

## 1. Issuer là ai?

**Issuer** là thực thể được nhận diện là **bên phát hành token**. Trong OAuth 2.0, issuer thường được gắn với một Authorization Server hoặc một miền phát hành mà AS công bố.

Giả sử:

- Authorization Server A: `https://auth.example.test`.
- Authorization Server B: `https://login.partner.test/tenant-b`.
- Resource Server: Orders API tại `https://orders.example.test`.
- OAuth client: `orders-web`.

Client xin access token từ một AS được phép. Khi Orders API nhận token, nó phải biết **AS nào được tin cậy để xác nhận token này**. Nếu API chỉ chấp nhận token do AS A cấp, kết quả do AS B cung cấp không thể tự động thay thế.

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Issuer / `iss`** | `https://auth.example.test` | Định danh miền phát hành token |
| **Authorization Server** | Hệ thống auth tại `auth.example.test` | Cấp token, quản lý grant/trạng thái, cung cấp introspection |
| **Introspection endpoint** | `https://auth.example.test/oauth2/introspect` | Endpoint RS hỏi về hiệu lực và metadata token |
| **Resource Server / audience** | `orders-api` | API dự kiến sử dụng token |
| **OAuth client / `client_id`** | `orders-web` | Ứng dụng nhận token |
| **Subject / `sub`** | `user-8742` | Chủ thể mà token có liên quan theo hợp đồng danh tính |

**Issuer không phải audience.** Issuer trả lời “token do miền nào phát hành?”, còn audience trả lời “token được phát hành để dùng ở API nào?”. Cả hai đều cần được kiểm soát để tránh token hợp lệ ở nơi này bị chấp nhận sai ở nơi khác.

**Issuer không phải client.** Cùng một AS có thể phát hành token cho hàng nghìn OAuth client; `client_id` không xác minh được miền phát hành.

## 2. Hai câu hỏi phải giải quyết khi kiểm tra issuer

Với opaque token, nên tách rõ hai câu hỏi:

1. **Nguồn xác minh có đáng tin cậy không?** RS đã gọi đến introspection endpoint **được cấu hình sẵn** của AS được phép, dùng TLS, xác thực RS theo hợp đồng và nhận phản hồi hợp lệ hay chưa?
2. **Token có thuộc issuer được phép không?** Metadata được xác minh có khẳng định issuer phù hợp không, hoặc kiến trúc/hợp đồng RS–AS có bảo đảm rằng endpoint này chỉ xác nhận token thuộc issuer đã định không?

Hai câu hỏi có quan hệ nhưng không đồng nhất.

Ví dụ, một hệ thống IAM có thể quản lý nhiều tenant hoặc nhiều miền phát hành ở cùng một hạ tầng. Việc kết nối TLS tới một host hợp lệ **không tự bảo đảm** mọi token mà host đó có thể introspect đều thuộc issuer được RS chấp nhận. Ngược lại, chuỗi `iss` do client tự gửi **không thể chứng minh** token thực sự được một issuer phát hành.

### Nguyên tắc tin cậy

```text
Không tin:
  - URL issuer trong query/header do client tự gửi
  - prefix trong chuỗi opaque token như bằng chứng phát hành
  - JSON/claim do client tự giải mã hoặc tự khai

Tin khi đủ điều kiện:
  - AS/issuer được cấu hình và cho phép trước
  - endpoint introspection được xác thực qua TLS
  - credential và quyền của RS đối với endpoint hợp lệ
  - response hợp lệ và ràng buộc với yêu cầu kiểm tra
  - metadata issuer nhất quán với hợp đồng cấu hình
```

**`active: true` từ một endpoint không nằm trong tập AS đáng tin cậy không có giá trị để RS cấp quyền.**

## 3. Trường `iss` trong introspection response theo RFC 7662

Theo **RFC 7662, mục 2.2**, introspection response có trường:

- **`active` (REQUIRED):** boolean, token có đang hoạt động hay không.
- **`iss` (OPTIONAL):** chuỗi định danh issuer của token, theo khái niệm issuer được dùng trong JWT (`RFC 7519`).
- Các trường tùy chọn khác có thể gồm `scope`, `client_id`, `username`, `sub`, `aud`, `exp`, `iat`, `nbf`, `jti` và `token_type`.

Ví dụ introspection response có issuer:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "orders-web",
  "sub": "user-8742",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "exp": 1893456900
}
```

Đây là **JSON minh họa**; các timestamp chỉ minh họa Unix time tính bằng giây. `iss` cho phép RS đối chiếu miền phát hành token với issuer đã cấu hình, **nhưng giá trị này chỉ đáng tin khi nó đến từ phản hồi introspection của AS đã xác thực và được phép**.

### `iss` trong introspection không bắt buộc

Một AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Phản hồi **không có `iss` vẫn có thể đúng RFC 7662**. Cách RS xử lý phụ thuộc **hợp đồng RS–AS**, không nên tự đặt quy tắc “RFC 7662 buộc phải có `iss`”.

| Chính sách RS | Phản hồi thiếu `iss` | Hành vi |
| --- | --- | --- |
| Một AS đáng tin cậy, endpoint chỉ xác nhận token của issuer được cấu hình, không yêu cầu `iss` trong response | Có thể chấp nhận | Vẫn kiểm tra `active`, audience, scope, thời hạn và quyền dữ liệu |
| Hợp đồng bắt buộc AS trả `iss` | Vi phạm hợp đồng | Không chấp nhận token; báo lỗi tích hợp |
| Nhiều issuer chung introspection endpoint và không có cách xác định issuer khác | Không đủ thông tin | Từ chối hoặc sửa thiết kế để xác minh miền phát hành rõ ràng |
| Response có `iss` nhưng khác issuer đã cho phép | Xung đột | Từ chối, không bỏ qua trường sai |

**Thiếu trường tùy chọn khác với có trường nhưng sai.** Nếu AS trả `iss`, RS phải kiểm tra nội dung theo cấu hình tin cậy, không bỏ qua sự không nhất quán chỉ vì “RFC cho phép thiếu trường”.

## 4. Quy trình kiểm tra issuer khi chỉ có một Authorization Server

Giả sử Orders API chỉ chấp nhận access token của issuer `https://auth.example.test`. RS được cấu hình sẵn:

```yaml
# Cấu hình minh họa, không phải schema chuẩn OAuth.
oauth:
  trusted_issuers:
    - issuer: https://auth.example.test
      introspection_endpoint: https://auth.example.test/oauth2/introspect
      introspection_auth: client_secret_basic
      issuer_field_policy: if_present_must_match
      accepted_audiences:
        - orders-api
```

Ở đây `if_present_must_match` là tên **chính sách minh họa của ứng dụng**, không phải tham số chuẩn RFC. Có nghĩa:

- RS **chỉ** gọi endpoint AS đã cấu hình.
- Nếu introspection trả `iss`, giá trị đó **phải khớp** issuer `https://auth.example.test`.
- Nếu introspection không trả `iss`, RS chỉ được dựa vào **hợp đồng đã kiểm chứng rằng endpoint này xác nhận đúng miền issuer**. Nếu không có bảo đảm đó, cần yêu cầu `iss` hoặc metadata tương đương.
- Audience `orders-api` vẫn phải được kiểm tra riêng.

### Sơ đồ luồng

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders API
    participant AS as AS đáng tin cậy
    participant Store as Token Store

    C->>RS: GET /v1/orders/123 + Bearer opaque token
    RS->>RS: Xác định cấu hình issuer được phép
    RS->>AS: POST /oauth2/introspect + xác thực RS
    AS->>Store: Tra token, expiry, revocation, grant
    Store-->>AS: Trạng thái và metadata
    AS-->>RS: active, iss (nếu có), aud, scope, sub...
    RS->>RS: Kiểm tra nguồn AS và issuer/iss theo hợp đồng
    RS->>RS: Kiểm tra active + audience + scope + resource policy
    alt Tất cả điều kiện hợp lệ
        RS-->>C: 200 OK + dữ liệu được phép
    else Không hợp lệ / không đủ quyền
        RS-->>C: Từ chối theo mã lỗi tương ứng
    end
```

### Request introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-value&token_type_hint=access_token
```

- RS dùng **TLS với kiểm tra chứng chỉ máy chủ và danh tính endpoint**.
- Credential trong header Basic ở đây thuộc về **RS khi gọi AS**, không phải bearer token của OAuth client.
- Endpoint introspection phải được **cấu hình tin cậy từ trước**; không được quyết định chỉ bằng các tham số client tự gửi.
- AS phải xác thực và phân quyền RS trước khi tiết lộ metadata token.

Nếu introspection trả HTTP 200 cùng `{"active": false}`, token **không hoạt động**. Nếu AS timeout/5xx hoặc RS xác thực sai với AS, RS **không có kết quả xác minh hợp lệ**, không được coi đó là `active: true`.

## 5. Nguồn cấu hình issuer đáng tin cậy đến từ đâu?

Một RS có thể được triển khai với cấu hình tĩnh, thông tin quản trị IAM, hoặc metadata của AS đã được **xác định trước và xác minh**.

### 5.1. Cấu hình cố định

Với một miền phát hành, cách đơn giản là lưu:

- **Issuer identifier** mà RS cho phép.
- URL introspection endpoint và phương thức xác thực RS.
- Các audience API được phép.
- Chính sách có bắt buộc `iss` hay chấp nhận thiếu trường theo hợp đồng.
- Những trường cần cho authorization: scope, subject hoặc service principal, time bounds, sender constraints.

Thông tin nhạy cảm như client secret hoặc private key cho introspection phải lấy từ secret manager hoặc cơ chế lưu trữ bảo mật, không commit vào repository.

### 5.2. Authorization Server Metadata

**RFC 8414** định nghĩa OAuth 2.0 Authorization Server Metadata. Trong metadata, `issuer` là định danh của AS, còn `introspection_endpoint` có thể được công bố nếu AS hỗ trợ.

Ví dụ **minh họa** metadata:

```json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "introspection_endpoint": "https://auth.example.test/oauth2/introspect"
}
```

**Discovery không có nghĩa RS tin bất kỳ issuer URL nào do client đưa vào.** Chỉ discovery từ issuer đã được quản trị viên/tổ chức cho phép mới có thể nằm trong quá trình thiết lập quan hệ tin cậy. Metadata cũng phải được tải qua HTTPS và kiểm tra `issuer` trong tài liệu trùng với issuer dự kiến theo quy tắc của profile áp dụng.

Với issuer URI theo metadata chuẩn, **định danh phải được so sánh chính xác theo hợp đồng**, không chỉ so host hoặc suffix. Không tự thay `http` bằng `https`, bỏ path, thêm dấu gạch chéo, lower-case toàn bộ URL hay tùy ý viết lại URI trước khi so khớp. Nếu cần canonicalization, nó phải được quy định trước trong hợp đồng phát hành và áp dụng nhất quán, không được nhận dạng rộng tùy tiện.

### 5.3. TLS và endpoint identity

TLS giúp RS kết nối với server được xác thực theo tên miền/cấu hình endpoint, nhưng **chứng chỉ TLS hợp lệ không đủ chứng minh token có đúng issuer**. Một AS hợp pháp có thể phục vụ nhiều tenant; một gateway hợp pháp có thể chuyển yêu cầu đến nhiều issuer. Do đó cần kết hợp kiểm tra endpoint tin cậy với ràng buộc issuer và chính sách cụ thể.

### 5.4. Các cơ chế không được xem là nguồn tin cậy

Không lấy issuer từ:

```http
GET /v1/orders/123?issuer=https://attacker.example/introspect HTTP/1.1
X-Token-Issuer: https://attacker.example
Authorization: Bearer opaque-random-value
```

Hai trường `issuer` và `X-Token-Issuer` trong request hoàn toàn do client điều khiển. Nếu RS dùng chúng làm URL gửi bearer token để introspect, RS có thể **rò rỉ credential cho kẻ tấn công**, đồng thời phát sinh **SSRF** hoặc token substitution.

Thông tin định tuyến xác thực có thể được mang trong ngữ cảnh nội bộ đáng tin **nếu hệ thống thực sự bảo vệ nguồn phát**, nhưng không được coi mọi header mang tên “issuer” là đáng tin.

## 6. Xử lý `iss`: đủ, thiếu, sai hoặc mâu thuẫn

Một thuật toán xác minh cần xác định rõ từng trường hợp.

| Kết quả introspection | Trạng thái issuer | Quyết định về issuer |
| --- | --- | --- |
| HTTP 200, `active=true`, `iss` khớp issuer được phép | Xác nhận phù hợp | Tiếp tục kiểm tra audience/scope/policy |
| HTTP 200, `active=true`, `iss` khác issuer được phép | Mâu thuẫn | Từ chối |
| HTTP 200, `active=true`, thiếu `iss`, hợp đồng cho phép thiếu và endpoint chỉ trả token thuộc issuer đã định | Có căn cứ theo hợp đồng | Có thể tiếp tục; không coi đây là bằng chứng AS nào cũng được |
| HTTP 200, `active=true`, thiếu `iss` khi hợp đồng bắt buộc | Không đủ bằng chứng | Từ chối |
| HTTP 200, `active=false` | Không cần thêm metadata | Từ chối token |
| HTTP 200, thiếu `active` hoặc `active` không phải boolean | Phản hồi sai giao thức | Không xác minh thành công |
| Introspection HTTP 401 do RS credential sai | Không có phản hồi đáng tin | Xử lý lỗi cấu hình/xác thực, không cấp quyền |
| Introspection timeout/HTTP 5xx | Không có kết quả mới | Dùng cache còn hạn hoặc fail closed |
| Phản hồi từ endpoint ngoài allowlist | Nguồn không tin | Không dùng để cấp quyền |
| Có `iss` nhưng sai kiểu dữ liệu (object, array, number) | Metadata không hợp lệ | Không cấp quyền dựa trên response đó |

Không nên coi **mọi lỗi** là “token invalid” theo cùng một nghĩa nội bộ. Phân biệt:

- **Token inactive:** bằng chứng âm tính hợp lệ từ AS.
- **Issuer mismatch:** response hợp lệ về giao thức nhưng token không nằm trong phạm vi issuer RS chấp nhận.
- **Verification unavailable:** không có bằng chứng xác minh mới do lỗi kết nối, cấu hình hoặc response.
- **Authorization denied:** issuer/token có thể hợp lệ nhưng thiếu audience, scope hoặc quyền tài nguyên.

Phân loại rõ hỗ trợ trả mã HTTP phù hợp, giám sát và khắc phục đúng nguyên nhân.

## 7. Nhiều Authorization Server: xác định đúng nguồn introspection

Một RS phục vụ nhiều tổ chức có thể chấp nhận token từ nhiều issuer:

```text
Tenant A -> https://login.example.test/tenant-a
Tenant B -> https://login.example.test/tenant-b
Partner C -> https://id.partner.test
                       |
                       v
                   Orders API
```

Đây là nơi dễ phát sinh nhầm issuer nhất. Vì **opaque token không cho phép RS đọc một claim issuer tin cậy từ chính chuỗi**, RS cần một mô hình **ràng buộc token tới miền phát hành được phép**.

### 7.1. Các phương án hợp lệ theo kiến trúc

**Phương án A — Một issuer tin cậy cho mỗi API route hoặc tenant đã biết trước.**

Ví dụ mỗi hostname/service của tenant ánh xạ đến một issuer được cấu hình và bảo vệ. RS xác minh issuer theo cấu hình **không phụ thuộc vào giá trị do caller tùy ý tự nhận**, đồng thời bảo đảm người gọi không thể tráo ngữ cảnh tenant để ép RS tin token khác.

**Phương án B — Một introspection gateway được ủy quyền và có hợp đồng rõ.**

Một thành phần nội bộ tin cậy có thể biết token thuộc issuer nào và cung cấp phản hồi đã được xác minh, bao gồm issuer hoặc một định danh tương đương, cho RS. Gateway phải được xác thực, phải được phép phục vụ những issuer đó và phải có quy tắc chống token confusion. RS vẫn kiểm tra issuer kết quả nằm trong allowlist của API.

**Phương án C — Token có định tuyến được thiết kế trước.**

Một số AS sử dụng tiền tố hoặc một phần định tuyến trong giá trị token opaque. RS có thể dùng hint đó **chỉ để chọn một endpoint từ allowlist cố định**, nhưng hint không phải bằng chứng. Sau khi introspect, kết quả phải được ràng buộc với đúng issuer được chấp nhận.

### 7.2. Những cách không nên dùng

Không:

1. Giải mã token opaque rồi tin `iss` như claim JWT.
2. Cho phép client truyền `issuer_url` bất kỳ để RS gửi token tới đó.
3. Thử gửi **mọi bearer token** đến tất cả AS một cách mù quáng; điều này có thể làm rò rỉ token cho những miền không cần nhận, tăng tải và tạo oracle.
4. Tin câu trả lời `active=true` của bất kỳ hệ thống nào mà không ràng buộc audience và issuer.
5. Dùng host của API request, header `X-Tenant-ID` hoặc email domain do caller tự nhập làm bằng chứng issuer.
6. Coi hai issuer có cùng tên host nhưng khác path là một issuer nếu hợp đồng định danh phân biệt chúng.
7. Dùng một cache chung theo mỗi raw token mà bỏ qua issuer/RS context.

### 7.3. Multi-tenant khác multi-issuer

Một AS có thể phục vụ nhiều tenant nhưng chỉ có **một issuer identifier** theo hợp đồng. Ngược lại, một nền tảng IAM có thể có **issuer URI riêng cho từng tenant**.

Không suy trực tiếp “tenant ID = issuer” hoặc “issuer = tenant”. Cần định nghĩa quan hệ:

```text
issuer_id        -> miền phát hành được tin cậy
tenant_id        -> miền nghiệp vụ/cơ sở dữ liệu
audience         -> API đích
subject_id       -> principal trong namespace định danh
resource_policy  -> quyền trên từng đối tượng
```

Một token có issuer phù hợp nhưng tenant sai vẫn phải bị từ chối theo chính sách tài nguyên.

## 8. Issuer confusion và token substitution hoạt động như thế nào?

### 8.1. Lỗi chấp nhận nhầm token từ AS khác

Giả sử RS có thể nhận token từ AS A và AS B. AS A được phép cấp `orders:read` cho tenant A; AS B chỉ được phép cấp cho tenant B.

Nếu RS không gắn quyết định quyền với issuer:

1. Attacker có token hoạt động của AS B.
2. RS hỏi nhầm AS B hoặc một gateway và nhận `active=true`, `scope=orders:read`.
3. RS bỏ qua issuer/tenant, lấy `sub=user-123` như thể đó là user của AS A.
4. RS truy cập dữ liệu tenant A dù token chỉ đại diện cho chủ thể trong miền B.

Đây là **lỗi ranh giới tin cậy**: token có thể hợp lệ với issuer B nhưng không hợp lệ cho hành động/tenant A. Phải ràng buộc issuer, audience, principal namespace và quyền nghiệp vụ.

### 8.2. Trùng `sub` giữa các issuer

Issuer A và B đều có thể cấp `sub="user-123"` nhưng đó là **hai tài khoản khác nhau**.

Sai:

```text
principal_key = sub
# "user-123" từ issuer A và B bị gộp làm một
```

Đúng hơn theo hợp đồng:

```text
principal_key = (trusted_issuer_id, sub)
# Ví dụ:
# ("https://login.example.test/tenant-a", "user-123")
# ("https://login.example.test/tenant-b", "user-123")
```

Cặp issuer/subject giúp ngăn gộp nhầm danh tính giữa các miền phát hành. Với client credentials, định danh principal có thể cần dạng `(issuer, client_id)` hoặc định danh workload tin cậy khác, **không tự giả định có user `sub`**.

### 8.3. Không dùng một trường `iss` do client tự khai

Nếu RS chấp nhận:

```http
Authorization: Bearer opaque-token-from-as-b
X-Issuer: https://login.example.test/tenant-a
```

và cho phép request chỉ vì `X-Issuer` khớp issuer tenant A, attacker có thể giả mạo issuer. Header này không có chữ ký/bằng chứng và không liên quan tới xác minh token thực sự. Ngay cả khi metadata `iss` xuất hiện trong introspection, RS phải kiểm tra **nguồn phản hồi** và **hợp đồng tin cậy** trước khi dùng nó.

## 9. Cách kiểm tra issuer trong mã ứng dụng

Dưới đây là một lớp quyết định **sau khi đã gọi introspection đến endpoint đáng tin**, không phải thư viện OAuth hoàn chỉnh.

### 9.1. Mô hình cấu hình

```typescript
type TrustedIssuer = {
  issuer: string;
  introspectionEndpoint: string;
  audience: string;
  requireIssuerField: boolean;
};

// Registry này phải đến từ cấu hình quản trị đáng tin,
// không được xây từ query/header do caller tự gửi.
const issuerRegistry: Record<string, TrustedIssuer> = {
  ordersPrimary: {
    issuer: "https://auth.example.test",
    introspectionEndpoint: "https://auth.example.test/oauth2/introspect",
    audience: "orders-api",
    requireIssuerField: false, // Chỉ được phép nếu hợp đồng AS bảo đảm issuer
  },
};
```

### 9.2. Quy tắc đánh giá

```typescript
type IntrospectionResponse = {
  active: unknown;
  iss?: unknown;
  aud?: unknown;
  scope?: unknown;
  sub?: unknown;
  client_id?: unknown;
  exp?: unknown;
};

type Decision =
  | { ok: true; issuer: string; subject?: string; clientId?: string }
  | { ok: false; reason: string };

function checkTokenMetadata(
  response: IntrospectionResponse,
  trusted: TrustedIssuer,
  requiredScope: string,
  nowSeconds: number
): Decision {
  if (response.active !== true) {
    return { ok: false, reason: "inactive_or_invalid_response" };
  }

  if (response.iss === undefined) {
    if (trusted.requireIssuerField) {
      return { ok: false, reason: "missing_required_issuer" };
    }
    // Chỉ chấp nhận khi token được xác minh qua endpoint
    // có hợp đồng giới hạn đúng issuer này.
  } else if (
    typeof response.iss !== "string" ||
    response.iss !== trusted.issuer
  ) {
    return { ok: false, reason: "issuer_mismatch" };
  }

  const audience = Array.isArray(response.aud)
    ? response.aud
    : typeof response.aud === "string" ? [response.aud] : [];

  if (
    !audience.every((v): v is string => typeof v === "string") ||
    !audience.includes(trusted.audience)
  ) {
    return { ok: false, reason: "audience_mismatch" };
  }

  if (typeof response.scope !== "string") {
    return { ok: false, reason: "missing_scope" };
  }

  const grantedScopes = new Set(
    response.scope.trim().split(/\s+/).filter(Boolean)
  );
  if (!grantedScopes.has(requiredScope)) {
    return { ok: false, reason: "insufficient_scope" };
  }

  if (response.exp !== undefined) {
    if (
      typeof response.exp !== "number" ||
      !Number.isFinite(response.exp) ||
      nowSeconds >= response.exp
    ) {
      return { ok: false, reason: "expired_or_invalid_exp" };
    }
  }
  // Nếu policy yêu cầu exp, hãy từ chối cả trường hợp exp bị thiếu.

  const subject =
    typeof response.sub === "string" ? response.sub : undefined;
  const clientId =
    typeof response.client_id === "string" ? response.client_id : undefined;

  return {
    ok: true,
    issuer: trusted.issuer,
    subject,
    clientId,
  };
}
```

**Giới hạn của ví dụ:** Hàm trên **không** thực hiện network request, không xác thực TLS/AS, không parse toàn bộ schema RFC 7662, không kiểm tra sender-constrained token và không quyết định quyền trên bản ghi. Caller phải bảo đảm `response` đã được lấy **từ đúng endpoint tin cậy đã cấu hình**, yêu cầu introspection được xác thực và response phù hợp với token đang kiểm tra. Hàm chỉ mô tả một phần logic issuer/audience/scope/expiry.

**Đặc biệt:** `requireIssuerField: false` chỉ hợp lệ khi **hợp đồng với AS bảo đảm** endpoint không xác nhận token của miền phát hành ngoài dự kiến. Nếu không có bảo đảm này, hãy yêu cầu `iss` hoặc cơ chế tương đương.

### 9.3. Chọn issuer không dựa vào dữ liệu không tin cậy

Một kiến trúc đơn giản có một AS:

```typescript
// Chọn cấu hình tin cậy, không nhận issuer URL từ client.
const trusted = issuerRegistry.ordersPrimary;

// introspect(trusted.introspectionEndpoint, token, rsCredential)
// ... kiểm tra phản hồi và authorization
```

Nếu API hỗ trợ nhiều issuer, một bước chọn miền xác minh có thể tồn tại, nhưng phải chọn **từ allowlist và theo ngữ cảnh đã được thiết kế**, có bảo đảm issuer tương ứng, không tự ghép endpoint từ request.

## 10. Token của issuer đúng vẫn phải kiểm tra audience và scope

Có thể gặp token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "scope": "billing:read",
  "aud": ["billing-api"],
  "client_id": "billing-web"
}
```

Issuer khớp AS đáng tin cậy, nhưng Orders API **không được** chấp nhận vì token dành cho Billing API. Đây là lý do issuer, audience và scope có các trách nhiệm khác nhau.

| Kiểm tra | Vai trò | Điều không chứng minh |
| --- | --- | --- |
| **Issuer** | Bên phát hành thuộc miền đã được phép | Token có dành cho API này không |
| **Active** | AS coi token hoạt động | Client được quyền thực hiện mọi hành động |
| **Audience** | API/RS đích được phép dùng token | Đủ scope hoặc quyền trên bản ghi |
| **Scope** | Hành động đã được cấp | Người gọi có quyền với object/tenant cụ thể |
| **Subject/client identity** | Danh tính đã xác minh theo hợp đồng | Dữ liệu đích thuộc quyền sở hữu của họ |
| **Object/tenant policy** | Quyền truy cập đối tượng cụ thể | Thay thế xác minh token hoặc issuer |

Ví dụ token của issuer đúng, audience `orders-api`, scope `orders:read` vẫn phải bị từ chối khi user A yêu cầu xem đơn hàng của user B nếu chính sách không cho phép.

### Issuer và thời hạn/thu hồi

Với opaque token, AS có thể thay đổi trạng thái token hoặc grant; introspection mới có thể trả `active: false` khi token đã hết hạn hoặc bị thu hồi. Kiểm tra issuer **không thay thế** kiểm tra `active` và thời hạn.

Cũng không được mặc định “issuer hợp lệ ⇒ mọi access token đã cấp vẫn hoạt động”. Credential đã bị revoke phải bị từ chối, kể cả issuer vẫn tồn tại và trusted.

## 11. So sánh kiểm tra issuer của opaque token với JWT

**JWT access token** theo profile phù hợp có `iss` trong phần claims có chữ ký. Resource Server phải xác minh chữ ký bằng khóa tin cậy đúng issuer, kiểm tra thuật toán được phép, issuer, audience và thời hạn.

**Opaque access token** không có hợp đồng phải chứa claims đọc được. RS hỏi AS qua introspection hoặc cơ chế xác minh tin cậy đã thỏa thuận. `iss` trong response RFC 7662 là **tùy chọn**.

| Khía cạnh | Opaque token + introspection | JWT access token |
| --- | --- | --- |
| Nơi RS lấy issuer | Từ cấu hình endpoint tin cậy và `iss` nếu AS trả | Claim `iss` trong JWT sau khi kiểm chứng chữ ký/khóa |
| Có thể tự đọc issuer từ chuỗi token không? | Không nên/không có bảo đảm | Có thể đọc claim, nhưng **không được tin trước khi xác minh** |
| Điều kiện xác minh | TLS + RS authentication + response introspection + issuer binding | Chữ ký, khóa/thuật toán, issuer, audience, thời hạn, token profile |
| Thiếu `iss` | Có thể hợp lệ theo RFC 7662; quyết định theo hợp đồng | Thường không hợp lệ theo profile JWT access token khi `iss` bắt buộc |
| Thu hồi trước hạn | AS thay đổi trạng thái; RS chịu tác động TTL cache | Cần TTL ngắn, denylist hoặc kiểm tra trạng thái bổ sung nếu cần thu hồi nhanh |
| Phụ thuộc mạng khi cache miss | Thường có | Thường ít hơn nếu RS có khóa xác minh hợp lệ |
| Nguy cơ nhầm nguồn | Hỏi sai AS/nhận nhầm response/cross-issuer cache | Tin khóa không gắn issuer, chấp nhận issuer/audience sai |

**Một JWT có claim `iss="https://auth.example.test"` tự viết bởi attacker không đáng tin** nếu chữ ký không hợp lệ hoặc issuer/khóa không khớp. Tương tự, một trường `iss` trong HTTP header do client tự gửi không đáng tin đối với opaque token.

### Cẩn thận với issuer trong Authorization Response

**RFC 9207** định nghĩa một tham số `iss` trong **authorization response** của OAuth Authorization Code Flow để giúp client phát hiện **authorization-server mix-up**. Đó là **ngữ cảnh khác** với `iss` trong introspection response RFC 7662.

Không dùng `iss` từ callback của OAuth client làm bằng chứng thay cho việc RS xác minh opaque access token với AS. Hai kiểm tra nhằm bảo vệ những bước và những thành phần khác nhau.

## 12. Cache introspection phải ràng buộc issuer

Caching kết quả introspection giúp giảm độ trễ và tải AS, nhưng cache sai namespace có thể dẫn đến chấp nhận token từ issuer không phù hợp.

### 12.1. Khóa cache đúng ngữ cảnh

Không chỉ dùng:

```text
cache_key = raw_access_token
```

Vì:

- Dễ làm lộ bearer token khi cache key xuất hiện trong log hoặc công cụ giám sát.
- Không ghi nhận kết quả đến từ issuer/AS nào.
- Có thể lẫn kết quả giữa Resource Server hoặc tenant có chính sách khác nhau.

Một mô hình minh họa:

```text
cache_key =
  trusted_issuer_id + ":"
  + resource_server_id + ":"
  + policy_version + ":"
  + hex(HMAC_SHA256(cache_secret, raw_access_token))
```

`trusted_issuer_id` phải đến từ **cấu hình/định tuyến tin cậy**, không từ header issuer do client tự điền. Cache key secret được bảo vệ và có kế hoạch luân chuyển. Nếu AS phân quyền introspection theo RS, không chia sẻ kết quả giữa các RS không được phép mà không có hợp đồng tin cậy.

### 12.2. TTL và yêu cầu thu hồi

Giả sử response introspection active có `exp`:

```text
time_left = exp - trusted_now - safety_margin
effective_ttl = max(0, min(configured_ttl, time_left))
```

- Nếu token chỉ còn 8 giây và TTL cấu hình 30 giây, RS không được cache kết quả active quá thời hạn có hiệu lực.
- Nếu `exp` bị thiếu, phải dùng TTL chặt theo hợp đồng AS; không coi token vô hạn.
- Nếu issuer không khớp, **không cache như một kết quả active có thể tái sử dụng** tại RS hiện tại.
- Không biến timeout/5xx thành kết quả `active=true`.

Nếu AS thu hồi token sau khi RS cache kết quả `active=true`, RS có thể tiếp tục chấp nhận token cho tới khi cache hết TTL hoặc được invalidate. **Độ trễ thu hồi phải được xác định và đo**; issuer đúng không làm loại bỏ sự cũ của cache.

### 12.3. Invalidation theo issuer

Nếu một issuer bị rút khỏi allowlist do sự cố bảo mật, chỉ đợi token hết hạn là chưa đủ. RS cần cập nhật policy và **vô hiệu hóa cache/đường kiểm tra** liên quan đến issuer đó theo yêu cầu. Cấu hình và policy version nên tham gia quyết định cache để tránh dùng kết quả theo chính sách cũ.

Việc khóa **một issuer** khác với thu hồi **một token**. Kịch bản issuer compromise có thể cần từ chối tất cả token của issuer dù trước đó từng `active=true`.

## 13. Khả năng chịu lỗi và các mã phản hồi

Trong hệ thống opaque token, introspection có thể nằm trên đường đi quan trọng của API request. Nên phân loại rõ:

| Tình huống | Phân loại | Hành vi RS điển hình |
| --- | --- | --- |
| Bearer token thiếu/sai cú pháp | Request thiếu credential phù hợp | `401 Unauthorized`, challenge Bearer |
| AS trả HTTP 200 + `active=false` | Token không hoạt động | `401 Unauthorized` |
| Token `active=true` nhưng `iss` khác issuer cho phép | Token không được chấp nhận tại RS | Từ chối, thường `401 invalid_token` theo policy |
| Token `active=true`, issuer đúng nhưng sai audience | Token sai ngữ cảnh API | Từ chối, thường `401 invalid_token` |
| Token hợp lệ nhưng thiếu scope cần thiết | Thiếu quyền thao tác | `403 Forbidden`, `insufficient_scope` |
| Token hợp lệ nhưng không có quyền trên tài nguyên | Thiếu quyền nghiệp vụ | `403` hoặc `404` theo chính sách |
| AS timeout/HTTP 5xx | Xác minh không khả dụng | Cache còn hạn theo policy hoặc lỗi tạm thời, thường `503` |
| RS credential introspection sai | Lỗi hệ thống/tích hợp | Không cấp quyền; sửa cấu hình |
| `active` sai kiểu hoặc JSON không hợp lệ | Lỗi protocol response | Không cấp quyền |
| Response thiếu `iss` trong hợp đồng bắt buộc | Lỗi xác minh issuer | Không cấp quyền và báo lỗi tích hợp |

**Fail closed** là nguyên tắc mặc định: khi không đủ bằng chứng issuer/token còn hiệu lực và không có cache phù hợp, RS không cho phép request vào tài nguyên được bảo vệ.

Ví dụ token bị từ chối:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

Introspection có thể trả HTTP 200 cùng `active:false`; mã HTTP mà RS trả cho OAuth client là **một giao tiếp riêng**, không nên sao chép máy móc HTTP 200 từ AS.

### Giới hạn retry

Khi AS không sẵn sàng, RS nên dùng timeout hữu hạn, connection pooling, retry có backoff và jitter khi phù hợp, circuit breaker, single-flight cho cùng token và giới hạn số request đồng thời. Nếu không có kết quả cache còn hạn, **không tự cho qua** với lý do AS đang lỗi.

Nếu có nhiều issuer, lỗi của AS A không được biến thành cơ hội tự gửi bearer token của A sang AS B để “thử xem có valid không”.

## 14. Tình huống thực hành: Orders API nhận token từ hai issuer

Giả sử Orders API phục vụ tenant A và tenant B:

| Tenant | Issuer tin cậy | Audience |
| --- | --- | --- |
| Tenant A | `https://login.example.test/tenant-a` | `orders-api` |
| Tenant B | `https://login.example.test/tenant-b` | `orders-api` |

Cấu hình và chính sách nghiệp vụ xác định cách RS chọn miền xác minh. Giả sử API route của tenant đã được xác lập qua ngữ cảnh tin cậy.

### Yêu cầu của tenant A

Client gọi:

```http
GET /tenants/tenant-a/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-token-issued-for-tenant-a
```

RS chọn **issuer A** từ cấu hình route/tenant (được xác lập và bảo vệ), introspect với AS A và nhận:

```json
{
  "active": true,
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

RS:

1. Kiểm tra response từ endpoint AS A đáng tin cậy, trong ngữ cảnh issuer A.
2. Xác nhận `active=true`.
3. So sánh `iss` **chính xác** với issuer đã cấu hình của tenant A.
4. Kiểm tra `aud=orders-api` và scope `orders:read`.
5. Lấy principal `(issuer A, user-123)`, kiểm tra quyền trên tenant A và đơn hàng 123.
6. Chỉ khi tất cả đạt, trả dữ liệu được phép.

### Attacker thử dùng token tenant B tại tenant A

Attacker gửi token do AS B phát hành tới đường dẫn tenant A. Với thiết kế tin cậy:

- RS vẫn chọn miền xác minh tenant A theo policy của tài nguyên.
- AS A có thể trả `active:false` đối với token B.
- Nếu AS A dùng chung cơ sở dữ liệu và trả `active:true` cho token B kèm `iss=issuer B`, RS phát hiện mismatch và từ chối.
- Nếu AS A không trả `iss` nhưng có khả năng xác nhận token thuộc nhiều issuer, hợp đồng thiếu bằng chứng phù hợp: **phải sửa hợp đồng/thiết kế**, không coi token active của B là token A.
- RS không tự chuyển sang introspect tại AS B để làm token của attacker thành hợp lệ cho tài nguyên tenant A.

**Một chi tiết quan trọng:** đường dẫn `tenant-a` trong request chỉ là tài nguyên được yêu cầu. Việc RS chọn cấu hình issuer A có thể dựa vào route, nhưng **quyền của chủ thể đối với tenant A vẫn phải được xác minh riêng**. Client không thể đạt quyền tenant A chỉ bằng cách sửa URL.

## 15. Các lỗi thường gặp và cách sửa

| Sai lầm | Nguy cơ | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra `active=true` ở endpoint bất kỳ | Chấp nhận token từ AS không được tin cậy | Cố định allowlist AS/issuer và bảo vệ kết nối |
| Dùng `X-Issuer` hoặc query `issuer` làm URL introspection | Rò rỉ bearer token, SSRF | Chỉ dùng cấu hình endpoint tin cậy |
| Đọc chuỗi opaque để tìm `iss` | Tin dữ liệu không được xác minh | Introspect theo hợp đồng với AS |
| Bỏ qua `iss` khác issuer expected | Cross-issuer token substitution | Từ chối mismatch |
| Bắt buộc `iss` dù AS chưa từng cam kết trả | Integration fail không cần thiết | Định nghĩa hợp đồng; có thể dùng endpoint độc quyền issuer nếu được bảo đảm |
| Chấp nhận thiếu `iss` ở shared multi-issuer introspection không có bảo đảm | Lẫn miền phát hành | Yêu cầu issuer metadata hoặc giải pháp định tuyến/xác minh khác |
| So issuer chỉ bằng tên host | Nhầm tenant issuer theo path | So khớp issuer identifier chính xác |
| Đồng nhất `sub` giữa các issuer | Gộp danh tính khác nhau | Dùng namespace issuer + subject |
| Cache token metadata không gắn issuer | Cross-issuer cache poisoning/confusion | Khóa cache theo issuer/RS/policy |
| Token issuer đúng nhưng audience sai vẫn được phép | Cross-resource token replay | Kiểm tra `aud` độc lập |
| AS timeout thì tự cho phép | Fail-open authentication | Chỉ dùng cache hợp lệ hoặc trả lỗi |
| Log raw token để debug issuer | Lộ bearer credential | Ghi request ID / fingerprint/HMAC an toàn |
| Tự động introspect cùng token ở mọi AS | Phát tán bearer token, tăng tải | Định tuyến dựa trên trust context và allowlist |
| Nhầm `iss` authorization response RFC 9207 với introspection `iss` | Dùng bằng chứng sai luồng | Phân biệt OAuth client flow và RS validation |

## 16. Checklist triển khai và kiểm thử

### Checklist cấu hình

- [ ] Mỗi RS có **danh sách issuer được phép** và audience tương ứng.
- [ ] Mọi introspection endpoint đều được xác định trước, dùng HTTPS và xác thực RS.
- [ ] Chính sách xử lý `iss` hiện diện/vắng mặt được ghi rõ theo hợp đồng AS.
- [ ] Không dùng issuer URL do caller tự khai làm nơi gửi bearer token.
- [ ] Khi có nhiều issuer, có phương pháp ràng buộc token–issuer phù hợp, chống token substitution.
- [ ] Principal/subject được namespace theo issuer, không nhầm user giữa tenant/AS.
- [ ] Cache introspection có khóa chứa issuer/RS/policy, TTL chặt và khả năng invalidation.
- [ ] Token active vẫn cần audience, scope và quyền trên từng tài nguyên.
- [ ] Lỗi introspection không được chuyển thành `active=true`.
- [ ] Log/tracing không để lộ token hoặc credential RS.

### Ma trận kiểm thử

| Case | Kỳ vọng |
| --- | --- |
| Token issuer A, introspect AS A, `iss=A`, `aud=orders-api`, scope đủ | Có thể tiếp tục đánh giá quyền tài nguyên |
| Token issuer A, response `iss=B` | Từ chối issuer mismatch |
| Token active, thiếu `iss` nhưng hợp đồng bắt buộc | Từ chối |
| Token active, thiếu `iss` nhưng endpoint chỉ xác nhận A theo hợp đồng | Có thể tiếp tục |
| Token active, `iss` là array/object | Từ chối metadata sai kiểu |
| Response `active="true"` thay vì boolean | Từ chối response sai giao thức |
| Response `active=false`, HTTP 200 | Token bị từ chối |
| Token A bị gửi đến AS B theo ngữ cảnh không hợp lệ | Không được cấp quyền cho tài nguyên A |
| Client tự đặt `X-Issuer: A` | Không tự tin header |
| Client đưa `issuer_url` tới domain attacker | Không phát request introspection tới attacker |
| Hai issuer có cùng `sub=user-123` | Không gộp danh tính |
| Issuer A và B cùng host nhưng khác path | Được phân biệt theo cấu hình issuer |
| Token issuer đúng nhưng audience Billing API | Orders API từ chối |
| Token issuer đúng, scope sai | Từ chối |
| Token issuer đúng, scope đủ nhưng sai owner/tenant | Từ chối |
| AS timeout, cache đã hết TTL | Không cấp quyền |
| Token bị thu hồi sau khi cache active | Từ chối sau giới hạn TTL/invalidation đã thiết kế |
| Issuer bị gỡ khỏi allowlist | Cache liên quan không tiếp tục làm token được chấp nhận |
| Introspection endpoint của AS bị thay đổi | Chỉ dùng endpoint mới sau cập nhật cấu hình tin cậy |
| Có metadata issuer của AS trong RFC 8414 nhưng issuer không khớp dự kiến | Không chấp nhận metadata |
| Client Credentials Grant không có user `sub` | Áp dụng principal của workload theo hợp đồng |

### Câu hỏi tự kiểm tra

1. Vì sao không thể lấy issuer đáng tin cậy bằng cách “decode” chuỗi opaque token?
2. Trong RFC 7662, `iss` có bắt buộc khi `active=true` không?
3. Nếu RS chỉ chấp nhận issuer A nhưng introspection trả `iss=B`, phải làm gì?
4. Nếu introspection thiếu `iss`, khi nào RS vẫn có thể xác minh an toàn?
5. Hai người dùng có cùng `sub` ở hai issuer khác nhau có thể bị nhầm ra sao?
6. Vì sao việc nhận `issuer_url` từ request rồi gọi introspection là rủi ro SSRF/rò rỉ token?
7. Issuer đúng có thay thế được kiểm tra audience và scope không?
8. Cache introspection phải mang những ngữ cảnh nào để tránh nhầm issuer?
9. Khi AS mất kết nối và cache hết hạn, RS nên xử lý ra sao?
10. Khác biệt giữa `iss` của RFC 9207 và `iss` trong introspection response RFC 7662 là gì?

## 17. Ghi nhớ

**Kiểm tra issuer với opaque access token là kiểm tra ranh giới tin cậy của bên xác minh và miền phát hành**, không phải thao tác giải mã chuỗi token. Resource Server phải kết nối tới **Authorization Server/introspection endpoint đã được phép**, kiểm tra `active` và nếu có `iss` thì xác minh theo hợp đồng issuer; **`iss` trong RFC 7662 là tùy chọn**, nên xử lý thiếu trường phụ thuộc kiến trúc được bảo đảm, không phải giả định mặc định.

Khi có nhiều issuer, cần một cách chọn miền xác minh an toàn, ràng buộc principal với namespace issuer, bảo vệ token khỏi bị gửi sai AS và tránh cache lẫn giữa issuer. **Issuer đúng vẫn không thay thế audience, scope, thời hạn, thu hồi hay quyền trên từng tài nguyên**. Nếu không thể xác minh token do AS lỗi hoặc metadata mâu thuẫn, RS không được tự mở quyền truy cập.

### Tài liệu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` bắt buộc, `iss` và metadata khác tùy chọn.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): các vai trò AS, RS, client, grant và access token.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): định danh `issuer` và metadata introspection endpoint.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): định nghĩa claim `iss` trong JWT.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): `iss` của authorization response nhằm chống AS mix-up.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token và lỗi tại Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): định danh resource/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): kiểm chứng issuer và các claims trong JWT access token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth, ràng buộc token và các luồng.
