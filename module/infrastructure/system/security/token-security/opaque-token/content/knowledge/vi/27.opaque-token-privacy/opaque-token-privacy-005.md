# Ẩn username khi sử dụng opaque access token trong OAuth 2.0

**Chương:** Privacy  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **opaque access token** là giá trị mà Resource Server (RS) thường không thể tự giải mã để đọc thông tin định danh hoặc quyền. Authorization Server (AS) phát hành token và có thể lưu metadata như Client, chủ thể, scope, audience, thời hạn và trạng thái thu hồi. Khi RS cần xác minh token, nó thường gửi credential đến **token introspection endpoint (RFC 7662)**. Cách thiết kế này tạo một cơ hội bảo vệ riêng tư: **không cần đặt username trong chuỗi access token**.

Nhưng **ẩn username trong token không đồng nghĩa với ẩn danh người dùng**. Một RS có quyền introspection vẫn có thể được AS trả `username`, `sub` hoặc các metadata khác; URL, log, analytics, cache và API response cũng có thể tiết lộ danh tính. Ngoài ra, chính **chuỗi opaque token** là một định danh ổn định trong vòng đời của nó, nên có thể bị dùng để liên kết các request nếu bị lộ. Hơn nữa, RS có thể cần biết một **định danh chủ thể ổn định** để thực hiện kiểm quyền, mà không cần biết username thật.

Bài học **“Ẩn username”** giải thích cách áp dụng **data minimization, pseudonymous subject, least-privilege introspection và kiểm soát đường đi metadata**. Mục tiêu là giảm khả năng lộ username/email và liên kết danh tính giữa các dịch vụ, trong khi hệ thống vẫn xác minh đúng `active`, scope, audience, expiration, revocation và quyền trên từng tài nguyên.

## 1. “Ẩn username” có nghĩa gì?

Trước khi thiết kế, cần xác định **ẩn với ai, ở lớp nào, và trong hoàn cảnh nào**. Cùng một người dùng có thể có username dùng đăng nhập, email hiển thị, ID nội bộ và nhiều định danh giả danh khác nhau cho các RS.

| Bên có thể quan sát | Mục tiêu riêng tư thường hợp lý | Giới hạn cần chấp nhận |
|---|---|---|
| **Người nhìn chuỗi access token** | Không suy ra username/email hoặc user ID từ nội dung token. | Nếu có token Bearer còn active, họ có thể thử dùng token; riêng tư không thay bảo mật credential. |
| **Resource Server chỉ cần phân quyền** | Nhận đúng metadata cần thiết, ví dụ `sub` giả danh theo audience, không nhận username thật. | RS vẫn có thể nhận diện cùng pseudonym ở các request của mình nếu cần kiểm quyền. |
| **API Gateway** | Chỉ xử lý metadata cần cho routing, authorization và kiểm trạng thái. | Gateway là thành phần tin cậy có thể nhìn request, token hoặc danh tính nếu được giao quyền. |
| **Bên quan sát log/telemetry** | Không có raw token, username/email, URL chứa danh tính hoặc identifiers không cần. | Một số audit nội bộ vẫn cần dữ liệu truy vết được bảo vệ. |
| **Resource Server khác audience** | Không tự suy ra hai pseudonym thuộc cùng một người từ token metadata. | Việc liên kết có thể xảy ra qua dữ liệu nghiệp vụ, IP, thiết bị hoặc quyền truy cập hệ thống khác. |
| **Authorization Server** | Chỉ lưu và dùng identity mapping trong phạm vi được phép, phân quyền và có retention policy. | AS thường vẫn phải biết hoặc tra ra tài khoản thật để xác thực, quản trị và thu hồi. |

**“Ẩn username” là yêu cầu giảm tiết lộ định danh, không tự động là “ẩn danh hoàn toàn”.** Nếu ứng dụng hiển thị email, địa chỉ giao hàng hoặc hồ sơ cá nhân, RS vẫn có thể biết người dùng qua dữ liệu nghiệp vụ ngay cả khi token không mang `username`.

### Bài toán mẫu

Giả sử người dùng đăng nhập bằng:

```text
username đăng nhập:       linh.nguyen
user ID nội bộ của AS:    usr-internal-00123

orders-api cần:           biết chủ thể được phép đọc đơn hàng
reports-api cần:          biết chủ thể được phép xem báo cáo
gateway cần:              token active, audience, scope, hạn và binding
observability cần:        request ID để điều tra lỗi, không cần username
```

Thiết kế kém riêng tư: mọi thành phần đều nhận cùng `username=linh.nguyen` và ghi nó vào log. Thiết kế tối thiểu hóa: `orders-api` và `reports-api` chỉ nhận **định danh giả danh phù hợp phạm vi**; mapping ngược về tài khoản thật nằm ở nơi được AS hoặc hệ thống identity tin cậy quản lý.

## 2. Phân biệt username, `sub`, `client_id` và opaque token

Các trường thường bị đồng nhất với nhau, nhưng ý nghĩa khác:

| Giá trị | Nó định danh điều gì? | Có thể tiết lộ username không? |
|---|---|---|
| **`username`** | Tên người dùng/human-readable identifier, thường dùng cho đăng nhập hoặc hiển thị. | **Trực tiếp**, nếu trường chứa username thật. |
| **`sub`** | Subject identifier của token. | **Có thể** nếu dùng email/username/internal ID làm `sub`; **ít trực tiếp hơn** nếu dùng pseudonymous ID. |
| **`client_id`** | OAuth Client được cấp token hoặc đang tham gia grant. | Thường không phải username; đôi khi tên Client/tenant vẫn tiết lộ thông tin tổ chức. |
| **`scope`** | Các quyền mà token được cấp, ví dụ `orders:read`. | Không phải username; scope quá cụ thể vẫn có thể tiết lộ vai trò/trạng thái cá nhân. |
| **`aud`** | Audience/Resource Server mà token dành cho. | Không phải username; có thể cho biết dịch vụ người dùng truy cập. |
| **Opaque access token** | Credential bí mật cần AS tra cứu/kiểm trạng thái. | Nếu được sinh ngẫu nhiên phù hợp, **không tự mã hóa username thành chuỗi dễ đọc**. Nhưng token vẫn có thể bị sao chép/liên kết request. |
| **Token ID nội bộ** | Định danh bản ghi token trong Token Store. | Có thể là khóa liên kết dữ liệu nhạy cảm; không nên công bố/log tự do. |
| **Email/phone/display name** | Thông tin liên hệ hoặc hiển thị. | Thường là dữ liệu cá nhân và không cần cho kiểm `active` hay scope. |

### `client_id` không phải tên người dùng

Ví dụ `client_id=orders-mobile` nghĩa là Client ứng dụng `orders-mobile`, **không chứng minh username của người đang cầm thiết bị**. Với grant **client credentials**, token có thể đại diện cho chính Client, **không có resource owner cá nhân**. Đừng tự tạo `username` giả từ `client_id` rồi ghi nhận là người dùng.

### `sub` không tự động bảo vệ riêng tư

`sub="linh.nguyen@example.test"` có thể vẫn lộ thông tin gần như `username`. `sub="usr-internal-00123"` ít trực quan hơn nhưng có thể là **định danh toàn cục dễ liên kết** giữa nhiều dịch vụ. Muốn giảm liên kết xuyên RS, cần thiết kế **pseudonym theo ngữ cảnh** chứ không chỉ đổi tên field.

### Token opaque không phải “username đã mã hóa”

Thiết kế thông dụng dùng **CSPRNG** để tạo giá trị có entropy cao:

```text
raw_token = Base64URL(CSPRNG(32 bytes))
AS stores: lookup_tag -> token metadata / state
Client receives: raw_token only
RS sees: raw_token, then asks trusted AS to introspect
```

Đây là mô hình minh họa, không phải cách phát hành bắt buộc của mọi AS. **Không cần bọc username bằng Base64 rồi gọi nó là opaque token**. Encoding có thể đảo ngược, không phải mật mã và có thể làm lộ danh tính.

## 3. Metadata introspection: trường nào thực sự bắt buộc?

**RFC 7662** định nghĩa endpoint để một bên được phép hỏi AS về trạng thái access token. Một phản hồi introspection hợp lệ có trường bắt buộc **`active` dạng Boolean**; các trường như `username`, `sub`, `client_id`, `scope`, `aud` và `exp` là **tùy chọn theo RFC**, dù một hợp đồng AS–RS riêng có thể yêu cầu một số trường để phân quyền an toàn.

Ví dụ phản hồi **làm lộ username**:

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "linh.nguyen@example.test",
  "client_id": "orders-mobile",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Ở đây, chuỗi opaque access token không tiết lộ username, nhưng **introspection response lại tiết lộ** cả username và email.

Ví dụ phản hồi **giảm tiết lộ** cho `orders-api`:

```json
{
  "active": true,
  "sub": "ord_sub_T2eU9k7FhQp6s1",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Định danh `ord_sub_T2eU9k7FhQp6s1` chỉ là **pseudonym minh họa**, không phải hash hoặc token thật. AS **không trả `username`**, và chỉ đưa `client_id` nếu RS thực sự cần để thực thi chính sách.

**Không được kết luận response thứ hai là “ẩn danh”:** RS có thể dùng `sub` để gắn các hoạt động của cùng một người trong phạm vi `orders-api`. Mục tiêu là **hạn chế thông tin định danh trực tiếp và giảm khả năng liên kết xuyên miền**.

### Có thể bỏ hẳn `sub` không?

**Có, trong một số hợp đồng**, nếu RS chỉ cần biết token active và có quyền thao tác chung mà không cần identity. Tuy nhiên, với dữ liệu theo người dùng, RS thường cần một **định danh chủ thể đáng tin** để kiểm ownership hoặc ACL. Bỏ `sub` rồi cho phép mọi người có scope `orders:read` đọc mọi đơn hàng là **lỗi phân quyền**, không phải cải thiện privacy.

### Khi nào không trả `username`?

- RS chỉ kiểm `active`, audience, scope, expiration hoặc sender binding.
- RS cần định danh ổn định để kiểm object authorization nhưng không cần tên đăng nhập thực.
- Gateway chỉ làm token validation/routing; username không phục vụ quyết định đó.
- Token được cấp bằng client credentials và **không có resource owner là người dùng**.
- AS muốn hạn chế tiết lộ danh tính giữa các RS độc lập hoặc bên thứ ba.

Chỉ trả username ở **luồng có mục đích rõ ràng**, như dịch vụ hồ sơ đã được cấp quyền truy cập thông tin hiển thị, và cần kiểm cơ chế đồng ý/quyền phù hợp thay vì mặc định trả trong mọi introspection.

## 4. Threat model: username có thể lộ ở những ranh giới nào?

```mermaid
flowchart LR
    U["Người dùng đăng nhập"] --> AS["Authorization Server"]
    AS -->|"opaque token ngẫu nhiên"| C["OAuth Client"]
    C -->|"Bearer token"| G["Gateway / Resource Server"]
    G -->|"Introspection"| AS
    AS -->|"active, scope, aud, pseudonymous sub"| G
    AS --> M["Identity mapping có phân quyền"]
    G --> O["orders-api"]
    G --> R["reports-api"]
    G -.-> L["Audit / log / telemetry"]
    C -.-> B["URL / browser history / analytics"]
    M -.->|"Chỉ luồng được phép"| P["Profile / account service"]
```

### Ranh giới và câu hỏi

| Ranh giới | Tài sản/metadata có thể lộ | Câu hỏi phải trả lời |
|---|---|---|
| **User → AS** | Username, thông tin xác thực, user/session identifiers. | AS có ngăn username enumeration và không log mật khẩu/PII không? |
| **AS → Client** | Access token, refresh token, ID token nếu có. | Token response có chứa thêm username không cần thiết? Client có đưa token/identity vào URL không? |
| **Client → RS/Gateway** | Raw token, IP/User-Agent, request path. | Token có qua HTTPS, có bị log header hoặc URL/history không? |
| **RS/Gateway → AS** | Token trong introspection request, credential RS, metadata response. | Bên hỏi được xác thực/phân quyền; AS có lọc dữ liệu theo audience không? |
| **AS → Token Store** | ID nội bộ, mapping username ↔ subject, trạng thái grant/token. | Ai có quyền tra ngược pseudonym? Encryption/access controls/retention thế nào? |
| **Gateway → Backend** | Subject, scopes, tenant và headers đã xác minh. | Backend có thể bị gọi tắt hoặc nhận header danh tính do Client tự khai không? |
| **RS → Log/Cache/Analytics** | Pseudonymous sub, raw token, truy cập tài nguyên, lỗi. | Metadata có bị dùng để liên kết xuyên dịch vụ không? Có retention và redaction không? |

**Không có trust boundary nào được bảo vệ chỉ nhờ việc token là opaque.** Một access token random vẫn là bearer credential; metadata sau introspection vẫn cần phân quyền và quản trị riêng tư.

## 5. Thiết kế lớp định danh: ID nội bộ, pseudonym và tên hiển thị

Một thiết kế hữu ích chia thông tin thành các lớp:

```text
AS / Identity service:
    internal_user_id = usr-00123
    login_username   = linh.nguyen
    email            = linh.nguyen@example.test

Alias dành cho orders-api:
    subject_alias    = ord_sub_T2eU9k7FhQp6s1

Alias dành cho reports-api:
    subject_alias    = rpt_sub_V6mX3zQp5e7d2

Resource Server:
    Nhận đúng subject_alias theo audience,
    không cần login_username hoặc email để kiểm quyền.
```

**Pseudonym** cho phép hệ thống có quyền **liên kết ngược** với người dùng qua mapping hoặc khóa bí mật, nên không phải anonymous data. Pseudonym vẫn có thể được xem là thông tin liên quan đến cá nhân khi nó có thể được liên kết với người đó. Bảo vệ mapping và giới hạn sử dụng là quan trọng.

### Hai cách tạo pseudonym

| Phương pháp | Cách làm | Ưu điểm | Rủi ro/chi phí |
|---|---|---|---|
| **Alias ngẫu nhiên được lưu** | AS/Identity Service sinh ID random riêng cho từng cặp `(issuer, tenant, audience, user_internal_id)` rồi lưu mapping. | Không phụ thuộc tên đăng nhập; dễ tách các audience; rotation theo policy. | Cần bảo vệ bảng mapping và duy trì nhất quán, migration và retention. |
| **Pseudonym xác định bằng HMAC** | Dùng khóa bí mật và ngữ cảnh audience để tính alias từ **ID nội bộ bất biến**. | Không cần lưu mapping alias cho mọi audience nếu AS có cách tra user phù hợp. | Phải bảo vệ khóa, xử lý key rotation, domain separation; cùng alias có thể liên kết trong một miền. |

Đối với hệ thống cần quản trị vòng đời và có DB identity sẵn, **alias ngẫu nhiên được lưu** thường dễ lý giải hơn về việc mapping, xóa/đổi và audit. Với kiến trúc lớn, HMAC có thể phù hợp nhưng cần quy trình khóa rõ ràng.

### Đừng dùng SHA-256(username) làm pseudonym công khai

```text
# SAI cho privacy:
sub = SHA256("linh.nguyen")

# Vẫn không đủ bảo đảm privacy nếu username dễ đoán:
sub = SHA256("linh.nguyen@example.test")
```

Username/email thường có **entropy thấp và có thể nằm trong từ điển**. Người quan sát có thể thử hash hàng loạt username phổ biến rồi so kết quả. Hash không có khóa **không bảo đảm chống suy đoán danh tính**. Với pseudonym cần bảo vệ, hãy dùng **alias ngẫu nhiên** hoặc **HMAC có khóa bí mật** với cách quản lý phù hợp; tốt hơn nữa, đầu vào là **ID nội bộ ổn định**, không phải username có thể đổi.

## 6. Pseudonym theo audience để giảm khả năng liên kết xuyên RS

Một người dùng gọi `orders-api` và `reports-api` có thể nhận **hai subject identifiers khác nhau**. Như vậy, nếu hai RS trao đổi bảng log một cách không phù hợp, **chúng không thể liên kết chỉ bằng việc so `sub`** khi alias được thiết kế độc lập.

### Ví dụ minh họa

```text
Issuer: https://auth.example.test
Tenant: enterprise-A
Internal user ID: 1c6d6b8a-... (ổn định bên AS)

Audience: api://orders
    sub = "ord_sub_T2eU9k7FhQp6s1"

Audience: api://reports
    sub = "rpt_sub_V6mX3zQp5e7d2"
```

**Không có quy định RFC 7662 buộc AS phải trả pseudonym theo audience.** Đây là **chính sách privacy của hệ thống**. Nếu một token có **nhiều audience**, AS cần làm rõ:

1. Introspection caller nào đại diện cho RS nào?
2. AS có hỗ trợ **filtered response theo RS đã xác thực** không?
3. Nếu `sub` theo audience, AS chọn alias nào khi token dành cho nhiều RS?
4. Gateway là một RS độc lập hay chỉ xác minh thay backend? Có truyền alias đúng miền không?
5. Nếu các RS thật sự cần chia sẻ một định danh, phải có **mục đích/quyền rõ ràng** thay vì mặc định tái dùng user ID toàn cục.

Một cách giảm phức tạp là **phát token audience hẹp cho từng RS**. Khi AS cung cấp response theo RS đã xác thực, nó có thể chọn pseudonym đúng audience. Nhưng **không lấy tham số `audience` do bên gọi tự khai** rồi trả mapping của mọi RS; phải kiểm quyền và ràng buộc nguồn ngữ cảnh.

### Pseudonym theo audience vẫn có thể bị liên kết

Alias khác nhau **không ngăn** việc liên kết qua các thông tin khác: số điện thoại, email trong API payload, đặc điểm giao dịch, device fingerprint, IP, timestamp, correlation ID chung hoặc nội bộ một người có quyền mapping. Kết luận chính xác là **giảm một đường liên kết trực tiếp**, không phải bảo đảm người dùng không thể bị nhận diện.

## 7. Tạo pseudonym có khóa: nguyên tắc và giới hạn

Một thiết kế HMAC minh họa:

```text
key = privacy_pseudonym_key_version_3
input = length_prefixed_encode(
    "oauth-rs-subject-v1",
    trusted_issuer_id,
    trusted_tenant_id,
    trusted_resource_audience,
    immutable_internal_user_id
)
sub = "psub_" + base64url(HMAC_SHA256(key, input))
```

Đây là **mã giả mô tả nguyên tắc**, không phải thuật toán do OAuth/RFC 7662 bắt buộc. Các điều kiện tối thiểu:

- **Domain separation:** phân biệt pseudonym cho RS với lookup tag của token, refresh token và các mục đích HMAC khác; không tái dùng cùng khóa/ngữ cảnh tùy tiện.
- **Serialization không mơ hồ:** dùng length-prefix hoặc encoding có schema cố định, tránh `issuer|tenant|audience|user` bị va chạm do dấu phân cách.
- **Đầu vào ổn định:** dùng user ID bất biến thuộc nguồn có thẩm quyền; username/email có thể thay đổi hoặc được tái sử dụng.
- **Khóa bảo vệ tốt:** hạn chế quyền tính HMAC; KMS/HSM/secret manager theo threat model, không log khóa hoặc giá trị nội bộ.
- **Không công bố mapping ngược:** RS có thể dùng pseudonym, nhưng không tự có API tra username chỉ bằng `sub`.
- **Có key rotation và migration plan:** khi đổi khóa, alias có thể đổi; ACL, dữ liệu nghiệp vụ và liên kết tài khoản cần chuyển đổi có kiểm soát.
- **Không nhận input audience/tenant từ header không tin cậy** để khiến AS tạo pseudonym sai miền.

### HMAC không biến dữ liệu thành vô danh

Một alias xác định có thể vẫn liên kết **tất cả request của một người ở cùng audience**. Người sở hữu khóa hoặc mapping có thể xác định chủ thể. Nếu alias được phát trong log/URL và API response, rủi ro liên kết vẫn tồn tại. Ngoài ra, nếu khóa HMAC bị lộ và tập user ID có thể liệt kê, attacker có thể thử suy mapping ngoại tuyến.

**Tránh trộn “không đọc ra username ngay” với “không thể liên kết dữ liệu đến người dùng”.**

## 8. Kho dữ liệu: tách username và mapping khỏi Token Store

Không bắt buộc phải tạo nhiều database vật lý, nhưng cần **tách mục đích và quyền**:

| Nhóm dữ liệu | Trường điển hình | Ai thực sự cần? |
|---|---|---|
| **Identity records** | `internal_user_id`, `username`, email, trạng thái tài khoản. | Dịch vụ identity/AS được ủy quyền, quy trình hỗ trợ xác thực có phân quyền. |
| **Subject aliases** | `issuer`, `tenant`, `audience`, `subject_alias`, `internal_user_id`. | Thành phần quản lý identity mapping; RS thường chỉ biết alias của mình. |
| **Opaque token state** | `lookup_tag`, `client_id`, internal subject ID, scope, aud, exp, revoked, binding. | AS/token services cần phát hành, introspect, thu hồi. |
| **RS authorization state** | `subject_alias` theo audience, object ownership/ACL. | RS cụ thể theo quyền nghiệp vụ. |
| **Audit metadata** | Request ID, quyết định authorization, timestamp, reference nội bộ an toàn. | Nhân sự/phần mềm được cấp quyền điều tra. |

### Schema minh họa với alias ngẫu nhiên

```sql
-- Schema minh họa PostgreSQL, không phải schema OAuth tiêu chuẩn.
CREATE TABLE user_subject_aliases (
    issuer_id        TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    resource_audience TEXT NOT NULL,
    internal_user_id UUID NOT NULL,
    alias_id         UUID NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (
        issuer_id, tenant_id, resource_audience, internal_user_id
    ),
    UNIQUE (
        issuer_id, tenant_id, resource_audience, alias_id
    )
);

-- Một user có thể có một alias riêng cho mỗi audience.
-- alias_id phải được sinh bằng CSPRNG/UUID v4 đáng tin, không suy từ username.
```

**Cảnh báo:** bảng này vẫn chứa mapping có thể tái định danh và phải được bảo vệ. Đừng cấp quyền `SELECT internal_user_id` từ bảng này cho mọi RS rồi tuyên bố đã ẩn username. RS nên nhận chỉ alias đã được phê duyệt; AS/Identity Service giữ quyền mapping.

### Chuyển alias thành `sub`

```text
function get_subject_for_resource(internal_user_id, trusted_context):
    audience = trusted_context.authorized_resource_audience
    alias = lookup_alias(
        issuer_id,
        tenant_id,
        audience,
        internal_user_id
    )
    if alias not found:
        alias = atomically_create_random_alias_for_namespace()
    return encode_public_alias(alias)
```

Đường tạo alias cần **unique constraint/upsert nguyên tử** để hai request đồng thời không phát hai định danh khác nhau cho cùng một người và audience. Nếu tạo alias thất bại, **không fallback sang username thật** để “giữ API chạy”.

## 9. Resource Server phân quyền khi không biết username

Ẩn username **không có nghĩa RS bỏ kiểm quyền theo người dùng**. RS vẫn cần kiểm:

1. Token `active:true` từ AS tin cậy (hoặc kết quả cache còn hạn được phép).
2. Issuer/tenant được chấp nhận, audience **đúng RS đích**.
3. Scope được cấp đáp ứng thao tác, ví dụ `orders:read`.
4. Thời hạn, thu hồi và ràng buộc DPoP/mTLS nếu token được sender-constrained.
5. **Quyền đối với object cụ thể**, ví dụ một đơn hàng có thuộc chủ thể pseudonymous này không.

### Ví dụ authorization với pseudonym

```text
Introspection -> {
  active: true,
  sub: "ord_sub_T2eU9k7FhQp6s1",
  scope: "orders:read",
  aud: ["api://orders"]
}

orders-api:
  order_42.owner_subject_alias = "ord_sub_T2eU9k7FhQp6s1"
  => subject alias matches AND scope/audience valid -> allow

  order_99.owner_subject_alias = "ord_sub_OTHER"
  => object ownership mismatches -> deny
```

**Scope `orders:read` không cho phép tự động đọc mọi đơn hàng**. Nếu RS không cần username thật, có thể lưu owner alias thuộc audience của mình hoặc tra một dịch vụ kiểm quyền được ủy quyền. Dữ liệu nghiệp vụ vẫn phải ràng buộc **tenant** và bảo vệ khỏi **Broken Object Level Authorization (BOLA)**.

### Khi cần hiển thị tên người dùng

RS có thể cần trả `display_name` trên màn hình hồ sơ hoặc bản xuất báo cáo. Đây là **mục đích khác với token validation**. Có thể giải quyết bằng **Profile API có authorization và data minimization riêng**, thay vì AS tự đính kèm username trong mọi introspection response.

**Không mặc định phải dùng UserInfo (OpenID Connect) để introspect access token.** UserInfo phục vụ một giao thức và hợp đồng riêng; truy cập thông tin hồ sơ cần các scope/authorization phù hợp, không lấy token có `orders:read` rồi suy ra quyền đọc email của người dùng.

## 10. Trả introspection theo quyền của bên hỏi

Không phải mọi RS phải nhận cùng một response. Một AS có thể thiết kế **least-disclosure introspection**:

- Xác thực bên hỏi bằng credential đã đăng ký (`client_secret`, mTLS, private key assertion hoặc cơ chế được chấp nhận).
- **Phân quyền RS/gateway được introspect loại token và audience nào**.
- Lọc metadata theo **mục đích**: `orders-api` cần pseudonymous `sub` và scope, gateway chỉ cần những trường phục vụ routing/validation.
- Không trả `username`/email nếu bên hỏi không cần và không có quyền.
- Với token không hoạt động, không nhận biết hoặc bên hỏi không được phép biết thông tin, **không tiết lộ metadata nhạy cảm**; xử lý theo RFC 7662 và chính sách AS.
- Log mỗi quyết định metadata release bằng **audit reference an toàn**, không copy raw token hay response chứa PII vào log thông thường.

### Mô hình response theo bên hỏi

```mermaid
sequenceDiagram
    autonumber
    participant RS as orders-api (authenticated)
    participant AS as Authorization Server
    participant DB as Token + alias store
    RS->>AS: POST /introspect với opaque token
    AS->>AS: Authenticate + authorize introspection caller
    AS->>DB: Lookup token, active/exp/revoked/aud
    DB-->>AS: Metadata nội bộ + internal_user_id
    AS->>DB: Resolve alias cho api://orders
    DB-->>AS: orders-scoped subject alias
    AS-->>RS: active=true, sub=pseudonym, scope, aud, exp
    Note over AS,RS: Không trả username/email nếu không cần
```

### Ví dụ request và response

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_EXAMPLE_RANDOM_TOKEN&token_type_hint=access_token
```

Response rút gọn:

```json
{
  "active": true,
  "sub": "ord_sub_T2eU9k7FhQp6s1",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

`token_type_hint` là **gợi ý**, không phải chứng minh token thuộc loại được chỉ định. `scope` trong introspection theo RFC 7662 là **chuỗi các scope cách nhau bằng dấu cách**, không phải mảng JSON; `aud` có thể ở dạng chuỗi hoặc mảng tùy thông số chuẩn/hợp đồng.

### RS không được phép hỏi về token của audience khác

Nếu `reports-api` dùng credential introspection của mình để hỏi một token chỉ dành cho `orders-api`, AS không nên lộ username hoặc alias của `orders-api`. Tùy chính sách AS và RFC, kết quả có thể là **`active:false`** cho bên không được phép biết token đang active. RS vẫn phải **tự kiểm `aud`** khi metadata được trả.

**Không dùng một introspection endpoint không xác thực hoặc một credential dùng chung cho tất cả bên thứ ba** nếu nó trả thông tin cá nhân của mọi token.

## 11. Pseudonym theo audience qua API Gateway: tránh nhầm ranh giới

Một API Gateway có thể là **điểm introspection chung** cho nhiều RS:

```text
Browser / Mobile Client
  -> Gateway
     -> orders-api (audience api://orders)
     -> reports-api (audience api://reports)
```

Vấn đề: nếu AS chỉ thấy gateway là caller, làm sao chọn đúng pseudonym cho từng audience?

### Các kiến trúc khả thi

| Mô hình | Cách xử lý | Rủi ro cần kiểm |
|---|---|---|
| **Mỗi RS tự introspect** | AS nhận credential riêng và biết audience RS. | Nhiều kết nối tới AS; cần phân quyền credential tốt và cache riêng. |
| **Gateway được ủy quyền introspect cho RS** | Gateway biết route đã xác thực và chỉ yêu cầu/truyền metadata cần cho audience đích theo hợp đồng AS. | Không để Client tự chọn audience để xem alias của RS khác; không gửi metadata của mọi audience cho mọi backend. |
| **Gateway chỉ xác minh, RS dùng alias từ identity/authorization service** | Gateway forward identity assertion nội bộ có integrity; RS lấy alias theo quyền nếu cần. | Chống spoof header, bảo vệ service-to-service và kết quả mapping. |
| **Token audience hẹp theo từng RS** | AS có thể phát token riêng cho `orders-api`, `reports-api`. | Tăng số token/flow nhưng giảm nhầm audience và liên kết ID rộng. |

**Cấm tin header tự khai** như `X-Username`, `X-User-Id`, `X-Verified-Subject` từ Internet. Nếu gateway chuyển metadata đã xác minh cho backend, nó phải **strip/overwrite header bên ngoài** và dùng kết nối nội bộ được xác thực hoặc cơ chế integrity phù hợp.

### Đừng dùng pseudonym toàn cục chỉ vì tiện cache

Một cache dễ triển khai có thể lưu:

```text
opaque_token_A -> {
   active: true,
   sub: "internal-user-00123",
   username: "linh.nguyen",
   aud: ["api://orders", "api://reports"]
}
```

Sau đó gateway gửi object này cho tất cả backend. Điều đó **tăng tiết lộ username và định danh toàn cục**. Một cache privacy-aware phải phân biệt:

- Metadata tối thiểu chung cho **token validation**, được bảo vệ và hạn chế quyền đọc.
- Metadata **theo RS/audience** dùng để phân quyền, với pseudonym phù hợp.
- Chính sách TTL/`Cache-Control` và revocation; cache không được giữ trạng thái `active:true` quá hạn được phép.

## 12. Log, trace, token index và audit: không biến username thành khóa liên kết công khai

Một nguồn lộ phổ biến là **log và observability**, ngay cả khi AS đã loại bỏ `username` khỏi introspection.

### Những gì không nên ghi mặc định

- Raw `Authorization: Bearer ...`, refresh token, DPoP proof hoặc credential introspection.
- URL chứa `username`, `email`, `access_token`, `code` hoặc `state` nhạy cảm.
- Full introspection response nếu có `sub`/`username`/`client_id` và metadata không cần.
- Email/username trong exception message, SQL trace, analytics payload, session replay hoặc APM tag.
- Internal user ID, alias mapping, lookup tag HMAC dưới dạng **ID truy vết công khai không giới hạn**.

### Nên ghi gì?

| Trường log | Mục đích | Lưu ý |
|---|---|---|
| **`request_id` ngẫu nhiên** | Liên kết các log của **một request**. | Không dùng lại lâu dài để theo dõi người dùng xuyên hệ thống. |
| **`route_id` / audience được phép** | Biết API nào xử lý request. | Không cần kèm username. |
| **Kết quả authorization** | Allowed/denied với mã nguyên nhân phân loại. | Tránh tiết lộ token hoặc PII trong thông báo. |
| **AS/introspection latency và lỗi** | Vận hành, capacity, fault diagnosis. | Không log request body chứa token. |
| **Audit subject reference có phân quyền** | Điều tra hành động nhạy cảm khi được phép. | Tách khỏi log ứng dụng công khai, retention và access controls riêng. |

### Không dùng `SHA256(username)` làm correlation ID

Một hash ổn định của username/email tạo **định danh liên kết được xuyên tất cả dịch vụ**, có thể bị đoán bằng dictionary. Thay vì vậy, dùng **request ID** cho observability; nếu audit thật sự cần liên kết theo user, dùng **reference nội bộ có phân quyền, pseudonym theo miền hoặc HMAC có khóa** với retention phù hợp.

### Token lookup tag không phải privacy alias

AS có thể lưu **HMAC(raw token)** trong Token Store để tra cứu mà không lưu raw token. Lookup tag **khác** pseudonymous `sub`:

```text
token lookup tag    -> một credential/token cụ thể
subject alias       -> một chủ thể trong audience / miền được phép
request correlation -> một request/trace cụ thể
```

Trộn ba loại ID làm một sẽ tạo khả năng liên kết ngoài mục đích. Lookup tag có thể còn là metadata nhạy cảm, không nên log/trả qua API chỉ vì “nó không phải token thô”.

## 13. Browser history, URL và metadata hiển thị

Opaque token không chứa username dễ đọc **không làm URL chứa token trở nên an toàn**. Nếu ứng dụng điều hướng:

```text
https://app.example.test/dashboard?access_token=opa_RANDOM_TOKEN
```

thì chuỗi token vẫn là credential có thể bị copy, log, analytics hoặc lưu trong lịch sử trình duyệt. Nếu bên nhận URL dùng token được, **privacy của người dùng cũng có thể bị xâm phạm thông qua API** dù không đọc được username từ token.

### Những URL nên tránh

```text
# Không đưa username thật vào URL của API nội bộ chỉ để định danh:
/orders?username=linh.nguyen

# Không đưa email vào query dùng như access-control selector:
/profile?email=linh.nguyen@example.test

# Không đưa token vào URL:
/callback#access_token=opa_RANDOM_TOKEN
/orders?access_token=opa_RANDOM_TOKEN

# Ưu tiên route dùng ID đối tượng không mang PII và kiểm quyền:
/orders/42
```

**ID đối tượng không mang username vẫn có thể bị đoán hoặc lộ**, nên RS phải kiểm object-level authorization. URL sạch là biện pháp giảm lộ dữ liệu, **không phải điều kiện đủ để cấp quyền**.

### Flow browser nên áp dụng

Với browser-based OAuth Client, ưu tiên **Authorization Code + PKCE** thay vì trả access token trực tiếp ở authorization response. Với BFF, OAuth token có thể được giữ phía server và browser dùng session cookie được bảo vệ. Tuy nhiên **authorization code** vẫn có thể xuất hiện tạm thời trong callback query, nên phải xử lý single-use, state/PKCE, log redaction và clean redirect.

Header `Authorization` giúp token không nằm trong browser history URL, nhưng token vẫn có thể bị lộ nếu frontend bị XSS, proxy log header hoặc backend forward sai. Cần phòng vệ toàn đường đi.

## 14. Opaque token, JWT và giới hạn privacy

Một JWT access token thường có **payload được Base64URL-encode, không mặc định mã hóa**, nên bên giữ JWT có thể giải mã để đọc các claims như `sub`, email hoặc username nếu AS đặt chúng trong payload. Opaque token thường không cho RS đọc claims từ chuỗi, **nhưng AS có thể cung cấp lại metadata qua introspection**.

| Khía cạnh | Opaque access token | JWT access token tự chứa |
|---|---|---|
| Chuỗi token hiển thị cho bên giữ | Thường là giá trị không tự mô tả, không chứa username dễ nhận biết. | Claims trong payload có thể đọc được nếu không mã hóa, kể cả khi có chữ ký. |
| RS biết subject bằng cách nào? | Qua introspection hoặc kênh metadata có thẩm quyền. | Qua claims đã được xác minh chữ ký và các ràng buộc. |
| Có thể tối thiểu hóa username không? | **Có**, bằng cách không đặt username trong token và lọc introspection response. | **Có**, bằng cách không đưa username/email vào JWT, sử dụng pseudonymous `sub`. |
| Thu hồi trước hạn | AS thay trạng thái; RS cần introspect hoặc kiểm nguồn trạng thái đáng tin. | Có thể cần danh sách thu hồi, introspection hoặc chiến lược tương đương; không mặc định cập nhật mọi RS tức thì. |
| Privacy tuyệt đối? | **Không.** Token, introspection và logs vẫn có thể liên kết. | **Không.** Claims, IDs, logs và người sử dụng vẫn có thể liên kết. |

**Mục tiêu privacy không đơn giản là “chọn opaque thay JWT”.** Chọn opaque giúp kiểm soát nơi claims được tiết lộ, nhưng thiết kế đúng còn đòi hỏi **giảm dữ liệu ngay từ nguồn, lọc theo audience/RS và kiểm soát cache/log**.

### JWT mã hóa có giải quyết mọi vấn đề không?

Ngay cả khi dùng JWE hoặc một cơ chế mã hóa claims, **bên có khóa giải mã** vẫn thấy metadata. Các thông tin phát sinh từ request, user profile, URL, token replay và log vẫn tồn tại. Hệ thống cần quyết định **ai thực sự được biết username**, chứ không chỉ mã hóa nó rồi phát cho tất cả các bên.

## 15. Caching, expiration và revocation dưới góc nhìn privacy

Introspection cache thường nhằm giảm độ trễ RS↔AS. Nhưng nó cũng tạo thêm **bản sao metadata**.

### Quy tắc cache tối thiểu hóa

1. **Chỉ cache field cần dùng**, không lưu `username`/email nếu RS không được phép nhận chúng.
2. Gắn cache key với issuer, tenant, token type, RS/audience và ngữ cảnh authorization phù hợp; không để pseudonym của audience A xuất hiện ở B.
3. Nếu AS gửi **`Cache-Control: no-store`**, không cache phản hồi đó; các cache khác phải tuân thủ hợp đồng AS.
4. TTL positive cache **không vượt `exp`** nếu được biết, không vượt ngân sách thu hồi và các giới hạn AS.
5. Khi token bị revoked, cache metadata active có thể stale; phải có invalidation hoặc TTL đáp ứng SLA.
6. Khi token expired/revoked, không tiếp tục giữ metadata PII ngoài retention đã được chấp thuận chỉ vì cache chưa dọn.
7. Cache read/write có kiểm quyền; không đưa raw token hoặc full introspection response vào shared metrics/log.

### Ví dụ vòng đời

```text
T0: AS cấp token A, exp=T0+600
T1: orders-api introspect A -> active=true, sub=orders_alias
T2: orders-api cache metadata tối thiểu trong TTL được phép
T3: AS revoke A
T4: RS nhận invalidation hoặc cache hết TTL
T5: RS introspect lại -> active=false

Privacy:
  - Không copy username thật vào cache.
  - Khi inactive, không trả username/alias thừa.
  - Có thời hạn dọn cache/audit riêng, phù hợp chính sách.
```

**Expiration của token và thời hạn giữ dữ liệu audit không giống nhau.** Một token hết hạn lúc 09:10 phải bị từ chối dù bản ghi vẫn còn phục vụ audit; ngược lại audit không có lý do tự động lưu username/email vô thời hạn.

### Cache hit không phải bằng chứng “người dùng hiện tại”

Một kết quả `active:true` từ cache xác nhận trạng thái token trong cửa sổ được phép. Với bearer token, **người giữ token đánh cắp cũng có thể sử dụng**. Nếu sender-constraining (DPoP/mTLS) được áp dụng, RS vẫn phải kiểm proof/chứng chỉ hiện tại, không dùng cache active để bỏ qua binding.

## 16. Thông báo lỗi, user enumeration và metadata phụ trợ

Username có thể lộ **không qua token**, mà qua cách AS/RS trả lỗi:

```text
# Không nên tiết lộ thông tin tài khoản không cần thiết:
"Username linh.nguyen tồn tại nhưng tài khoản đã bị khóa."
"Token thuộc tài khoản linh.nguyen@example.test đã bị revoke."

# Thông báo tổng quát hơn ở ranh giới công khai:
"Thông tin xác thực không hợp lệ."
"Không có quyền truy cập tài nguyên này."
```

### Phân biệt quyền từ chối với nội dung lỗi

- **HTTP 401**: token thiếu/không hợp lệ/hết hạn/thu hồi theo cách RS xử lý credential; không cần công bố username của chủ thể.
- **HTTP 403**: token hợp lệ nhưng thiếu scope/quyền với tài nguyên; tránh rò quyền/username của người khác qua body.
- **HTTP 503**: introspection AS/DB không sẵn sàng khiến RS không xác minh được, khi không có cache hợp lệ được phép; **không giả là token của username X đã bị revoke**.
- **Introspection HTTP 200 + `active:false`**: theo RFC 7662, không dùng trường hợp này để tiết lộ vì sao một token lạ/inactive không được phép.

Các thông báo quá cụ thể ở **đăng nhập, quên mật khẩu hoặc tra username** còn có thể tạo **user enumeration**. Đây là mục tiêu riêng tư liên quan nhưng khác với việc token có `username` hay không; phải kiểm khác biệt **response body, status, timing và rate limiting** phù hợp threat model.

### Những field có thể tiết lộ gián tiếp

`scope="admin:superuser"`, `aud="api://medical-records"`, `client_id="sensitive-tenant-app"` hoặc mã lỗi chi tiết có thể bộc lộ **vai trò, ứng dụng hoặc hành vi truy cập** dù username đã bị bỏ. Data minimization phải xét toàn bộ metadata chứ không chỉ một trường.

## 17. Ví dụ TypeScript: lọc introspection theo quyền của RS

Đoạn code minh họa **tầng tạo response sau khi AS đã xác thực/phân quyền caller và kiểm trạng thái**. Nó không phải endpoint production hoàn chỉnh; phần token lookup, caller authentication, TLS, key management và audit cần triển khai riêng.

```typescript
type ResourceContext = {
  issuer: string;
  tenant: string;
  audience: string;
  canReadSubjectAlias: boolean;
};

type ActiveTokenState = {
  active: boolean;
  issuer: string;
  tenant: string;
  audiences: string[];
  scopes: string[];
  exp?: number;
  internalUserId?: string;
};

type MinimalIntrospection = {
  active: boolean;
  sub?: string;
  scope?: string;
  aud?: string[];
  exp?: number;
};

// resolveAlias phải dùng nguồn identity đáng tin + namespace issuer,
// tenant, audience, user và kiểm quyền. Không nhận alias từ Client.
function buildIntrospectionResponse(
  token: ActiveTokenState,
  rs: ResourceContext,
  resolveAlias: (
    internalId: string,
    context: ResourceContext
  ) => string | undefined
): MinimalIntrospection {
  if (
    token.active !== true ||
    token.issuer !== rs.issuer ||
    token.tenant !== rs.tenant ||
    !token.audiences.includes(rs.audience)
  ) {
    return { active: false };
  }

  const result: MinimalIntrospection = {
    active: true,
    scope: token.scopes.join(" "),
    aud: [rs.audience]
  };

  if (token.exp !== undefined) result.exp = token.exp;
  if (rs.canReadSubjectAlias && token.internalUserId !== undefined) {
    const alias = resolveAlias(token.internalUserId, rs);
    if (alias !== undefined) result.sub = alias;
  }

  return result;
}
```

**Không có field `username` trong kiểu response**. Tuy nhiên, một implementation production phải bổ sung:

1. **Xác thực và phân quyền RS trước khi gọi hàm**; `ResourceContext` phải đến từ cấu hình/credential đáng tin, không từ body Client.
2. **Kiểm `expires_at`, `not_before`, revocation, token kind, grant/account policy**, rồi mới đặt `active=true`; ví dụ giả định `ActiveTokenState` đã được AS đánh giá an toàn.
3. **Validate dữ liệu** và phân biệt token unknown/inactive với lỗi DB/AS; không trả `active:true` khi metadata thiếu hoặc lỗi phụ thuộc.
4. **Chỉ trả scope/exp/aud khi hợp đồng cho phép**, và chọn contract đủ dữ liệu cho RS kiểm authorization.
5. **Không fallback sang username/email** nếu alias không tìm thấy; nếu RS bắt buộc subject để kiểm quyền, việc thiếu alias phải dẫn đến **không cấp quyền** ở RS hoặc lỗi hợp đồng thích hợp.
6. **Không công khai hàm lookup alias**, key HMAC hoặc internal ID trong API/analytics.

### Kiểm thử lọc metadata

```typescript
// Pseudocode test fixture — không thay thế kiểm endpoint AS thật.
const rsOrders: ResourceContext = {
  issuer: "https://auth.example.test",
  tenant: "enterprise-A",
  audience: "api://orders",
  canReadSubjectAlias: true
};

const state: ActiveTokenState = {
  active: true,
  issuer: "https://auth.example.test",
  tenant: "enterprise-A",
  audiences: ["api://orders"],
  scopes: ["orders:read"],
  exp: 2000000600,
  internalUserId: "usr-internal-00123"
};

const reply = buildIntrospectionResponse(
  state,
  rsOrders,
  () => "ord_sub_T2eU9k7FhQp6s1"
);

if (reply.active !== true || reply.sub !== "ord_sub_T2eU9k7FhQp6s1") {
  throw new Error("Incorrect authorized pseudonym mapping");
}
if ("username" in reply || "email" in reply) {
  throw new Error("Unnecessary direct identifier exposure");
}

const wrongRs: ResourceContext = {
  ...rsOrders,
  audience: "api://reports"
};
const denied = buildIntrospectionResponse(
  state,
  wrongRs,
  () => "should-not-be-returned"
);
if (denied.active !== false || denied.sub !== undefined) {
  throw new Error("Cross-resource identity disclosure");
}
```

**Giới hạn của test:** đây là unit-level assertion của response filtering, không kiểm được caller authentication, transport, profile mapping, cache hay dữ liệu trong log. Cần test tích hợp thực sự với AS/RS được cấu hình đúng.

## 18. Ma trận kiểm thử privacy cho opaque token

| Nhóm | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Token value** | Sinh opaque access token cho hai username khác nhau. | Không suy ra username từ token; CSPRNG/entropy đạt policy. |
| **Token response** | Client nhận access token qua token endpoint. | Không có trường username/email thừa; response no-store theo OAuth. |
| **Introspection tối thiểu** | RS chỉ cần active, scope, aud, exp. | Không nhận `username` hoặc `sub` không cần. |
| **Introspection user-bound** | `orders-api` cần kiểm quyền theo người dùng. | Nhận `sub` pseudonymous được phép, không phải username thật. |
| **Introspection không được phép** | Credential RS khác audience cố hỏi token orders. | Không tiết lộ username hoặc alias của orders; AS/RS xử lý deny an toàn. |
| **Cross-audience** | Cùng user truy cập orders và reports. | Hai alias khác nhau theo chính sách; không so khớp được chỉ từ `sub`. |
| **Within-audience** | Cùng user gọi orders nhiều lần. | Alias đủ ổn định cho quyền nghiệp vụ nếu hợp đồng yêu cầu. |
| **Thay username** | User đổi tên đăng nhập/email. | Alias nội bộ có thể giữ ổn định; không làm mất ACL do dùng username làm khóa. |
| **Client credentials** | Token không có resource owner cá nhân. | Không tạo username giả từ `client_id`. |
| **Object authorization** | Có scope `orders:read` nhưng order thuộc alias khác. | Từ chối; privacy không làm yếu authorization. |
| **Gateway** | Gateway forward identity header đến backend. | Không nhận `X-Username` tự khai; metadata gửi đúng audience. |
| **Cache** | RS cache response introspection. | Cache chỉ field cần, tôn trọng `no-store`/`exp`/TTL và ranh giới tenant. |
| **Expired/revoked** | Token hết hạn hoặc AS đã thu hồi. | `active:false`; không trả username/alias thừa. |
| **Logging** | Raw token hoặc username xuất hiện trong request/response. | Headers, URL, audit/trace redaction; không lưu PII quá mức. |
| **Browser history** | Token/username được đưa vào query/fragment. | Luồng thiết kế ngăn credential/PII trong URL; không dựa vào xóa history làm biện pháp duy nhất. |
| **Pseudonym inference** | Hash SHA-256(username) được công bố. | Test/thiết kế phát hiện dictionary risk; thay bằng random alias/HMAC phù hợp. |
| **Key rotation** | Đổi khóa pseudonym HMAC. | Có migration, ACL không vỡ và không lộ mapping cũ. |
| **Identity deletion** | Tài khoản bị xóa/ẩn danh hóa theo chính sách. | Retention, alias mapping, audit và backup được xử lý theo policy, không giữ vô hạn vô lý. |
| **Client data leak** | UI/API response trả tên/email vì mục đích khác. | Phân quyền hồ sơ và purpose limitation; không nhầm đã ẩn trong token với đã ẩn mọi nơi. |
| **AS outage** | Introspection timeout, không có cache hợp lệ. | Fail closed, không cấp quyền hoặc tiết lộ metadata từ lỗi. |
| **DPoP/mTLS** | Token sender-bound nhưng lộ raw token. | RS vẫn kiểm proof/chứng chỉ; không cho dùng Bearer downgrade. |

### Cách kiểm không tạo thêm rò rỉ

- Dùng **tài khoản và token giả trong môi trường kiểm thử**, không đưa username/token thật vào báo cáo.
- Kiểm **serialized JSON** response, logs, SQL/query trace, cache record và analytics; không chỉ kiểm TypeScript object nội bộ.
- Test **nhiều RS và tenant**, cả trường hợp token có nhiều audience hoặc gateway thực hiện introspection thay backend.
- Dùng **test principal** có hai username khác nhau nhưng cùng chính sách để xem field nào thay đổi; không tự rút kết luận “không liên kết được” chỉ vì format alias trông ngẫu nhiên.
- Đo latency/độ trễ thu hồi mà không tạo raw token trong telemetry.

## 19. Những anti-pattern làm hỏng mục tiêu ẩn username

| Anti-pattern | Hậu quả | Hướng sửa |
|---|---|---|
| Dùng Base64(username) làm opaque token. | Có thể đảo ngược, trực tiếp lộ danh tính; token có thể dễ đoán. | Sinh token bằng CSPRNG, metadata lưu ở AS. |
| Bỏ `username` nhưng đặt email vào `sub`. | Vẫn lộ định danh trực tiếp. | Dùng pseudonym phù hợp mục đích/audience. |
| Đổi `username` thành `SHA256(username)`. | Username entropy thấp có thể bị thử đoán offline. | Random alias hoặc HMAC có khóa và scope ngữ cảnh. |
| Dùng cùng `sub` toàn cục cho mọi RS không cần chia sẻ identity. | Các RS dễ liên kết người dùng xuyên dịch vụ. | Alias riêng theo audience/RS khi policy phù hợp. |
| Trả tất cả metadata của token cho mọi introspection caller. | RS không cần cũng nhận username/email/roles. | Authenticate/authorize caller và lọc response theo nhu cầu. |
| Lọc username nhưng log full introspection JSON. | Dữ liệu cá nhân vẫn lộ qua observability. | Redact, giảm field và tách audit access. |
| Gateway introspect đúng rồi gửi `X-Username` cho mọi backend. | Phát tán username rộng hơn mục đích. | Chỉ gửi alias/context có integrity cần thiết theo route. |
| Tin `X-Verified-Subject` do Client tự đưa. | Spoof identity/ủy quyền, không chỉ vi phạm privacy. | Strip header, bảo vệ service-to-service trust. |
| Bỏ `sub` để “ẩn tên” nhưng không kiểm object ownership. | Lộ dữ liệu người dùng khác dù token active/scope đúng. | Pseudonymous authorization hoặc authorization service đáng tin. |
| Dùng raw token hoặc token HMAC lookup tag làm public correlation ID. | Linkable credential, mở rộng bề mặt lộ. | Request ID riêng, audit reference có phân quyền. |
| AS trả lỗi “token của linh.nguyen đã revoked”. | Tiết lộ danh tính và trạng thái tài khoản. | Thông báo generic ở biên ngoài, audit nội bộ có phân quyền. |
| Cache `active:true`/PII vô hạn. | Metadata còn lâu sau expiry/revoke, tăng rủi ro tiết lộ. | TTL, `no-store`, retention và deletion policy. |
| Pseudonym rotation không có migration. | ACL và dữ liệu nghiệp vụ mất liên kết hoặc người dùng bị gán nhầm. | Versioning/migration kiểm soát, test xuyên hệ thống. |
| Giả định opaque token là ẩn danh tuyệt đối. | Bỏ qua API payload, IP, device fingerprint và linkability. | Threat model toàn đường dữ liệu, disclosure theo mục đích. |
| Client credentials bị AS trả `username=client_id`. | Sai mô hình chủ thể, dữ liệu audit dễ gây hiểu nhầm. | Phân biệt principal ứng dụng với resource owner. |

## 20. Checklist triển khai và ghi nhớ

Trước khi đưa giải pháp **ẩn username** vào production:

1. **Xác định ẩn với ai, tại ranh giới nào, và mức pseudonymization mong muốn.** Không hứa ẩn danh tuyệt đối chỉ nhờ opaque token.
2. **Sinh access token có entropy cao**, không mã hóa username/email vào token, URL hoặc token prefix.
3. **Introspection tuân thủ RFC 7662**: `active` Boolean bắt buộc, `username`/`sub` là optional; hợp đồng RS chỉ yêu cầu trường thật sự cần.
4. **Phân biệt `client_id`, `sub` và username**; grant client credentials không có resource owner là người dùng.
5. **Có chính sách pseudonym theo audience** nếu cần giảm liên kết xuyên RS; dùng random alias được lưu hoặc HMAC có khóa, không hash username thấp entropy.
6. **Bảo vệ mapping ngược**, tách quyền identity service, Token Store, RS authorization và audit; không phát nội bộ user ID toàn cục tùy tiện.
7. **RS vẫn kiểm quyền đầy đủ**: active, audience, scope, hạn, thu hồi, sender binding khi áp dụng và object ownership/tenant.
8. **Xác thực và phân quyền introspection caller**, không để RS khác xem alias/metadata ngoài phạm vi, không trả username qua endpoint mở.
9. **Gateway lọc/forward metadata theo route đáng tin**, không tin header danh tính từ Internet hoặc dùng cache chung làm lộ alias xuyên RS.
10. **Log/analytics/browser URL không chứa raw token hay PII thừa**; dùng request ID và audit reference có phân quyền, không lấy username hash làm public trace ID.
11. **Cache có TTL/retention rõ ràng**, tuân thủ `Cache-Control`, expiration/revocation và giới hạn bản sao dữ liệu.
12. **Xử lý user profile ở kênh riêng**, khi có mục đích/quyền phù hợp; không biến introspection thành API trả hồ sơ.
13. **Có test cross-audience/cross-tenant**, thay username, account deletion, key rotation, API access control, log redaction và lỗi AS.
14. **Đánh giá linkability còn lại** qua IP, hành vi, payload, thời gian truy cập hoặc dữ liệu ở các hệ thống liên kết.

### Câu hỏi tự kiểm tra

**1. Vì sao opaque access token thường giúp ẩn username hơn một JWT có claim email?**  
Vì chuỗi opaque không tự chứa claims dễ đọc đối với RS/bên giữ token; AS quyết định metadata nào được tiết lộ qua introspection. Nhưng nếu AS trả `username`/`sub=email`, quyền riêng tư vẫn có thể bị phá vỡ ở tầng introspection.

**2. Có thể loại bỏ `username` khỏi introspection response không?**  
Có. Theo RFC 7662, `username` là trường tùy chọn. Phải giữ những field đủ cho quyền của RS; với API per-user, có thể dùng pseudonymous `sub` thay username thật.

**3. Vì sao `SHA256(username)` không đủ bảo vệ?**  
Vì username/email dễ đoán hoặc liệt kê, attacker có thể hash các ứng viên rồi so sánh. Random alias hoặc HMAC có khóa cùng domain separation giảm rủi ro.

**4. Tại sao cùng một người dùng có thể có `sub` khác nhau giữa orders-api và reports-api?**  
Để giảm khả năng hai RS liên kết user chỉ bằng `sub`. Đây là chính sách thiết kế, không phải yêu cầu bắt buộc của OAuth. Các kênh dữ liệu khác vẫn có thể cho phép liên kết.

**5. Nếu RS không nhận username hay `sub`, token active có đủ cho phép đọc đơn hàng của bất kỳ ai không?**  
Không. RS phải kiểm object-level authorization. Nếu cần một principal, hãy cung cấp alias được tin cậy hoặc dùng dịch vụ phân quyền; không bỏ kiểm ownership để đạt mục tiêu ẩn tên.

**6. Pseudonymization có thay thế mã hóa đường truyền hoặc thu hồi token bị lộ không?**  
Không. Bearer token bị lộ vẫn có thể bị dùng lại. TLS, token binding khi cần, expiration, revocation, cache policy và response filtering là các lớp độc lập.

**Ghi nhớ cốt lõi:** **Ẩn username không chỉ là xóa trường `username`**. Opaque access token giảm khả năng lộ danh tính **ngay trong chuỗi credential**, nhưng RS có thể nhận metadata từ introspection và hệ thống phụ trợ có thể ghi lại dấu vết. Bảo vệ riêng tư tốt cần **minimize dữ liệu, pseudonymous subject theo mục đích/audience, phân quyền metadata release, bảo vệ mapping/log/cache**, đồng thời **không làm yếu kiểm token, scope, audience, hạn, thu hồi hoặc quyền nghiệp vụ**.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
