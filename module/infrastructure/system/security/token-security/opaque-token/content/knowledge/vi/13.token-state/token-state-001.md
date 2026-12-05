# Trạng thái active của opaque access token

Một **opaque access token** được phát hành thành công không đồng nghĩa với việc nó sẽ luôn được chấp nhận cho đến khi client tự xóa token. Trong suốt vòng đời, Authorization Server (AS) có thể xác định token còn hoạt động (*active*), đã hết hạn, chưa đến thời điểm dùng, bị thu hồi, hoặc không còn hợp lệ vì grant hay chính sách đã thay đổi.

Điểm quan trọng: **`active` là kết luận về trạng thái hiện hành của token trong một ngữ cảnh xác minh, không nhất thiết là một cột boolean cố định trong cơ sở dữ liệu.** AS có thể tính `active` từ nhiều dữ kiện đáng tin. Resource Server (RS) thường biết kết luận này qua **OAuth 2.0 Token Introspection (RFC 7662)**, rồi mới kiểm tra audience, scope và quyền truy cập tài nguyên.

Bài học trong chương **Token state** giải thích trạng thái `active` từ góc nhìn **vòng đời và nguồn trạng thái tại AS**: token chuyển trạng thái vì sự kiện nào, cách xác định trạng thái nhất quán, cách truyền kết quả sang RS, vì sao cache/thu hồi có thể tạo độ trễ, và cách thiết kế hệ thống không vô tình cho phép token đã mất hiệu lực.

## 1. Thế nào là token đang active?

Theo RFC 7662, phản hồi introspection có trường `active` kiểu **JSON boolean**. Nó cho biết Authorization Server nhận định token được trình có đang hoạt động hay không.

Ví dụ:

```json
{
  "active": true
}
```

hoặc:

```json
{
  "active": false
}
```

Định nghĩa chi tiết của trạng thái *active* **do Authorization Server quyết định**. Một diễn giải phổ biến là token do AS phát hành, chưa bị thu hồi và đang nằm trong khoảng thời gian hiệu lực. Tùy kiến trúc, AS còn có thể đánh giá trạng thái grant, client, phiên, tài khoản hoặc những chính sách liên quan.

Do đó:

- **`active: true`**: AS xác nhận token đang hoạt động theo quy tắc hiện hành của mình và ngữ cảnh caller; RS **được tiếp tục** xác minh các điều kiện sử dụng.
- **`active: false`**: RS **không được sử dụng token**. AS có thể không cho biết lý do cụ thể.
- **Không nhận được phản hồi hợp lệ**: chưa có bằng chứng token đang active. Đây là lỗi xác minh hoặc lỗi phụ thuộc, **không được mặc định `true`**.

**Không đồng nhất active với authorized.** Một token đang active nhưng có audience của Billing API không được dùng tại Orders API; token có scope `orders.read` không có nghĩa được đọc tất cả đơn hàng.

### 1.1. Active là một kết luận, không phải một thao tác phân quyền

| Câu hỏi | Người quyết định điển hình | Ví dụ |
| --- | --- | --- |
| Token có còn hoạt động không? | AS hoặc kho trạng thái token có thẩm quyền | Chưa revoked, chưa expired, grant vẫn phù hợp |
| Token dành cho API nào? | AS khi cấp token; RS khi nhận token | `aud = https://api.orders.example` |
| Token có phạm vi thao tác gì? | AS khi cấp scope; RS khi kiểm tra scope | `orders.read` |
| Subject/client được truy cập bản ghi nào? | RS và hệ thống chính sách nghiệp vụ | Chỉ các đơn trong tenant A mà subject có quyền |
| Khi nào trạng thái active được cập nhật? | AS theo sự kiện và chính sách | Revoke, hết hạn, khóa grant |
| Khi nào RS biết kết quả mới? | Introspection, cache hết hạn hoặc invalidation | Request kế tiếp sau khi cache đã làm mới |

Nếu một RS chỉ kiểm tra `active` rồi trả dữ liệu, nó đã bỏ qua những ranh giới quyền truy cập độc lập với trạng thái token.

## 2. Các điều kiện tạo nên trạng thái active

Giả sử AS quản lý opaque access token bằng một bản ghi nội bộ. Một cách hình dung kết luận trạng thái:

```text
isActive(token, atTime, introspectionCaller) =
    token_is_known_to_authorization_server
    AND token_has_been_issued
    AND not_token_revoked
    AND current_time_is_within_validity_window
    AND governing_grant_is_acceptable
    AND all_other_as_active_policies_are_satisfied
    AND token_information_may_be_disclosed_to_this_caller
```

Đây là **mô hình tham khảo**, **không phải công thức bắt buộc của RFC 7662**. AS có thể tổ chức khác đi, và kết quả `active: false` có thể phản ánh việc caller không được phép introspect token, chứ không nhất thiết token đã bị thu hồi.

### 2.1. Các nhóm dữ liệu có thể ảnh hưởng tới kết luận

| Nhóm | Dữ liệu minh họa | Ý nghĩa |
| --- | --- | --- |
| Định danh token | Token lookup digest, issuer/AS namespace, token ID | AS tìm đúng token đã phát hành |
| Vòng đời | `issued_at`, `not_before`, `expires_at`, `revoked_at` | Quyết định token có trong cửa sổ hiệu lực và có bị revoke |
| Nguồn ủy quyền | `grant_id`, `session_id`, token family | Có thể dùng để áp chính sách thu hồi hàng loạt |
| Chủ thể và client | `subject_id`, `client_id` | Dữ kiện chính sách cấp quyền, không phải bằng chứng thay thế token |
| Phạm vi | `audience`, `scope` | Dùng để RS kiểm tra nơi sử dụng và loại thao tác |
| Chính sách | `grant_status`, `client_status`, policy version | AS có thể vô hiệu hóa token theo chính sách |
| Ngữ cảnh caller | Resource Server/caller được xác thực | Giới hạn việc tiết lộ trạng thái/metadata |

Không phải AS nào cũng lưu các trường nêu trên hay định nghĩa mọi trường hợp giống nhau. Điều cần xác nhận trong hợp đồng AS–RS là **chính sách nào ảnh hưởng `active`** và những điều kiện nào RS còn phải tự kiểm tra.

### 2.2. Không nên lưu chỉ mỗi `active = true` rồi quên cập nhật

Một thiết kế đơn giản chỉ lưu:

```text
token_id | active
---------+-------
abc123   | true
```

rất dễ khiến token còn được công nhận sau `expires_at` nếu tiến trình cập nhật định kỳ không chạy. Thiết kế tốt hơn là **đánh giá thời gian hiệu lực tại thời điểm introspection** và lưu riêng dữ kiện thu hồi.

Ví dụ điều kiện:

```text
notRevoked = token.revokedAt == null
inTimeWindow = (token.notBefore == null OR now >= token.notBefore)
               AND now < token.expiresAt

active = token.exists AND notRevoked AND inTimeWindow
         AND evaluateGrantPolicy(token.grantId)
```

Đây mới là **tập con phổ biến** của policy. Hệ thống có thể có logic khác với token không mang hạn cụ thể; nếu cho phép token không có expiry, phải có chính sách rõ ràng, không mặc định token sống vô hạn.

## 3. Các trạng thái trong vòng đời token

Một sơ đồ trạng thái giúp hiểu vì sao token đang active có thể chuyển thành inactive:

```mermaid
stateDiagram-v2
    [*] --> ChuaPhatHanh
    ChuaPhatHanh --> ChoHieuLuc: Phát hành với not_before tương lai
    ChuaPhatHanh --> DangHoatDong: Phát hành và có hiệu lực ngay
    ChoHieuLuc --> DangHoatDong: Đến thời điểm cho phép
    ChoHieuLuc --> BiThuHoi: Bị thu hồi sớm
    DangHoatDong --> HetHan: Đến expires_at
    DangHoatDong --> BiThuHoi: Revoke token/grant
    DangHoatDong --> VoHieuTheoChinhSach: AS policy không còn thỏa
    HetHan --> [*]
    BiThuHoi --> [*]
    VoHieuTheoChinhSach --> [*]
```

Sơ đồ mô tả **tư duy thiết kế**, không phải state machine bắt buộc trong RFC. Nhiều trạng thái ở trên có thể chỉ là **kết quả suy ra** từ thời gian, grant và policy thay vì giá trị được lưu cố định.

### 3.1. Chưa được phát hành

Một chuỗi token ngẫu nhiên do client gửi đến RS không nhất thiết tồn tại tại AS. Với opaque token, **hình dạng chuỗi không chứng minh tính hợp lệ**. AS có thể trả `active: false` cho token không nhận diện được.

### 3.2. Chưa đến thời điểm hiệu lực

Một hệ thống có ràng buộc `not_before` có thể phát hành token từ trước nhưng chỉ chấp nhận sau mốc nhất định. Trước thời điểm đó, AS có thể coi token **inactive**.

Điều này cũng giải thích tại sao negative cache `active: false` nếu quá dài có thể gây lỗi: token được đánh giá false lúc 10:00 nhưng sẽ đủ điều kiện lúc 10:05 mà RS vẫn dùng cache false cũ.

### 3.3. Đang hoạt động

Token đã được AS phát hành, đang trong khoảng hiệu lực, chưa bị thu hồi và đáp ứng các quy tắc active. Lúc này RS có thể nhận `active: true` và metadata để tiếp tục phân quyền.

**Đang hoạt động không đồng nghĩa luôn tiếp tục hoạt động cho đến `exp`**. Chủ thể có thể rút quyền, admin khóa grant hoặc AS thay đổi chính sách.

### 3.4. Hết hạn

`expires_at` hoặc claim `exp` (nếu được phản ánh trong response) là mốc thời gian hết hiệu lực. Dù không có lệnh revoke, token đã hết hạn phải không được chấp nhận.

Ví dụ:

```text
issued_at  = 10:00:00
expires_at = 10:05:00
now        = 10:05:00

now >= expires_at  =>  token không còn hiệu lực
```

Không nên đợi cron job xóa token khỏi database để mới chuyển sang inactive. **Thời hạn phải được đánh giá tại thời điểm quyết định**.

### 3.5. Bị thu hồi

Token có thể bị revoke trước hạn do người dùng rút quyền, client ngắt kết nối, admin vô hiệu hóa phiên, thiết bị bị mất hoặc sự kiện bảo mật. AS cần ghi nhận trạng thái thu hồi một cách đáng tin cậy, khiến lần đánh giá mới trả inactive.

Một lệnh revoke **của một access token** không mặc nhiên có cùng phạm vi với thu hồi **refresh token, grant hoặc toàn bộ session**; AS phải công bố và thực thi chính sách liên kết các token.

### 3.6. Không còn thỏa chính sách

Một số hệ thống coi token không còn active nếu:

- Grant cấp quyền đã bị chấm dứt.
- Client đã bị vô hiệu hóa.
- Subject/tài khoản bị khóa và chính sách AS yêu cầu vô hiệu hóa access token hiện hữu.
- Phiên hoặc token family bị đánh dấu không còn đáng tin.
- Có điều kiện bảo mật mới khiến token không còn được chấp nhận.

Không phải mọi thay đổi nghiệp vụ đều khiến `active: false`. Ví dụ quyền đọc **một đơn hàng** bị rút có thể dẫn đến RS từ chối đơn đó, trong khi token vẫn active cho các đơn khác. **Token state và object authorization là hai tầng khác nhau.**

## 4. Ví dụ mô hình lưu trạng thái opaque token tại AS

Opaque access token thường là một giá trị không thể dự đoán do AS phát hành. Client chỉ có chuỗi secret; AS giữ dữ liệu trạng thái.

Một bản ghi minh họa:

```json
{
  "token_lookup_digest": "digest-for-indexing-not-raw-token",
  "issuer": "https://auth.example",
  "token_id": "at-001",
  "client_id": "inventory-ui",
  "subject_id": "user-42",
  "grant_id": "grant-128",
  "audience": ["https://api.inventory.example"],
  "scope": ["inventory.read"],
  "issued_at": 1893455700,
  "not_before": 1893455700,
  "expires_at": 1893456000,
  "revoked_at": null,
  "state_version": 4
}
```

Các tên trường trên là **schema tự thiết kế để minh họa**, không phải định dạng JSON của introspection hay mẫu database bắt buộc theo OAuth.

### 4.1. Vì sao nên lưu lookup digest thay vì raw token?

Nếu token là Bearer secret, bên có được chuỗi token có thể dùng nó để truy cập API trong phạm vi còn hiệu lực. Lưu nguyên văn token trong database, cache key hoặc log làm tăng hậu quả của một sự cố rò rỉ.

Một thiết kế tham khảo:

1. AS dùng **nguồn ngẫu nhiên mật mã an toàn (CSPRNG)** tạo token khó đoán, có entropy phù hợp mô hình đe dọa.
2. Từ raw token, AS tính giá trị **digest/HMAC thích hợp** để làm khóa tra cứu.
3. Token state store lưu digest, metadata, hạn và trạng thái thu hồi; hạn chế hoặc tránh lưu raw Bearer secret.
4. Khi introspection, AS tính lại lookup digest từ token được trình và tra bản ghi tương ứng.
5. Bảo vệ database, cache và khóa HMAC; không đưa raw token vào audit/log.

Không được chỉ vì một token bắt đầu bằng `opq_` mà tin rằng nó mạnh về mật mã. Độ khó đoán đến từ **quá trình phát hành**, không phải prefix.

### 4.2. Phân biệt state lưu trữ và state phản ánh ra bên ngoài

AS có thể dùng nhiều dữ liệu để tính `active` mà **không tiết lộ tất cả** cho RS.

Ví dụ nội bộ:

```text
stored:
  revoked_at = null
  expires_at = 1893456000
  grant_status = "ENABLED"
  client_status = "ENABLED"

evaluated:
  active = true

introspection response to authorized RS:
  {"active":true,"scope":"inventory.read",
   "aud":"https://api.inventory.example","exp":1893456000}
```

Nếu caller không được phép introspect token, AS có thể trả kết quả không hoạt động để **không tiết lộ token có tồn tại hay không**, dù bản ghi nội bộ vẫn hợp lệ với Resource Server khác.

Điều này có nghĩa `active` là **kết luận đối với caller/ngữ cảnh**, không phải một phép đọc trực tiếp cột `revoked_at`.

## 5. AS đánh giá trạng thái active thế nào?

Một thuật toán nội bộ có thể được thiết kế theo thứ tự:

```text
function evaluateTokenState(rawToken, introspectionCaller, now):
    authenticateAndAuthorizeIntrospectionCaller(introspectionCaller)

    if rawToken missing or malformed:
        return inactiveResponse()

    token = stateStore.findByDigest(secureLookupDigest(rawToken))
    if token not found:
        return inactiveResponse()

    if !callerMayIntrospectToken(introspectionCaller, token):
        return inactiveResponse()

    if token.revokedAt != null:
        return inactiveResponse()

    if token.notBefore != null and now < token.notBefore:
        return inactiveResponse()

    if token.expiresAt != null and now >= token.expiresAt:
        return inactiveResponse()

    if !grantAndClientStatePermitToken(token, now):
        return inactiveResponse()

    return {
        active: true,
        client_id: token.clientId,
        sub: token.subjectIfApplicable,
        aud: token.allowedAudiences,
        scope: token.scopes,
        exp: token.expiresAt
    }
```

**Đây là pseudocode chính sách**, không phải implementation RFC đầy đủ:

- Xác thực caller và các lỗi giao thức phải được phân loại riêng; **caller không xác thực được** không nhất thiết nhận JSON `{"active": false}` như một kết quả introspection bình thường.
- Phản hồi đối với token không hoạt động nên tối giản, tránh rò rỉ metadata.
- Metadata `aud`, `scope`, `sub`, `exp` là **tùy chọn theo RFC 7662**, nhưng có thể bắt buộc trong **hợp đồng AS–RS cụ thể**.
- `now` phải dựa trên đồng hồ đồng bộ; thời gian trong JSON được biểu diễn bằng **Unix timestamp tính bằng giây** khi dùng các trường chuẩn như `exp`.
- Kiểm tra grant, client, subject và session phụ thuộc chính sách thực tế của AS; không tự coi mọi trạng thái bên ngoài đều được AS phản ánh vào `active`.

## 6. Introspection: cách RS biết token đang active

Client gửi token tới Resource Server:

```http
GET /v1/inventory/items/sku-123 HTTP/1.1
Host: api.inventory.example
Authorization: Bearer opq_X7j3c...example...
```

RS không tự giải mã opaque token để tìm `sub` hoặc `scope`. Thay vào đó, RS gọi endpoint introspection của AS đã cấu hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_X7j3c...example...&token_type_hint=access_token
```

Theo RFC 7662, `token` là tham số bắt buộc và `token_type_hint` là gợi ý tùy chọn. Endpoint phải được bảo vệ bằng **HTTPS/TLS** và xác thực/phân quyền Resource Server. Basic chỉ là ví dụ cho một cơ chế client authentication; một hệ thống có thể dùng mTLS hoặc cách khác.

### 6.1. Introspection response khi token active

```json
{
  "active": true,
  "client_id": "inventory-ui",
  "sub": "user-42",
  "token_type": "Bearer",
  "aud": "https://api.inventory.example",
  "scope": "inventory.read",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

RS phải hiểu:

- **`active: true`**: AS công nhận token đang hoạt động theo ngữ cảnh được phép introspect.
- **`aud`**: token được cấp cho Inventory API, không mặc nhiên dùng được tại API khác.
- **`scope`**: quyền thao tác, ví dụ `inventory.read`.
- **`sub` / `client_id`**: chủ thể/client theo luồng OAuth và chính sách AS.
- **`exp`**: thời điểm hết hạn nếu AS cung cấp; hữu ích để giới hạn TTL cache và kiểm tra thời gian.

**RFC 7662 bắt buộc phản hồi introspection thành công chứa `active`.** Các trường khác không mặc nhiên luôn xuất hiện. Nếu RS cần metadata để phân quyền mà AS không trả và không có nguồn đáng tin tương đương, **RS không được ALLOW**.

### 6.2. Introspection response khi token inactive

```json
{
  "active": false
}
```

RS không nên đoán token “bị thu hồi” chỉ vì thấy false. Token có thể **chưa được phát hành, không tồn tại, đã hết hạn, bị thu hồi, chưa có hiệu lực hoặc không hợp lệ đối với caller**.

Điều đặc biệt quan trọng: **HTTP 200 cùng `active: false` không phải thành công của API request gốc**. Nó chỉ là một introspection request đã được AS xử lý thành công.

### 6.3. Phân biệt `active: false` với lỗi AS

| Phản hồi / tình huống | Cách hiểu | Hành vi RS |
| --- | --- | --- |
| HTTP 200, JSON `{"active":true,...}` | Token active theo AS | Tiếp tục kiểm tra audience/scope/quyền tài nguyên |
| HTTP 200, JSON `{"active":false}` | Token không được chấp nhận | Từ chối |
| HTTP 200 nhưng thiếu `active` | Phản hồi không hợp lệ theo RFC 7662 | Không cấp quyền, cảnh báo lỗi tích hợp |
| `active: "false"` hoặc `active: 1` | Sai kiểu JSON boolean | Không cấp quyền |
| HTTP 401/403 từ AS | Có thể RS không xác thực/ủy quyền introspection | Không cấp quyền; sửa cấu hình/quyền |
| HTTP 5xx, timeout, TLS lỗi | Không có kết quả trạng thái mới đáng tin | Cache còn hạn nếu chính sách cho phép; nếu không fail closed |
| Cache cũ quá hạn, AS không phản hồi | Không có bằng chứng active còn hiệu lực | Không cấp quyền |

RS phải kiểm tra `active` **đúng JSON boolean**. Đừng dùng ép kiểu hoặc truthiness:

```javascript
// SAI: chuỗi "false" là truthy trong JavaScript.
if (response.active) allowRequest();

// ĐÚNG ở riêng bước active:
if (response.active !== true) denyRequest();
else continueValidatingAudienceScopeAndObjectPolicy();
```

Câu lệnh cuối vẫn cần **xác minh phản hồi từ nguồn tin cậy** và các điều kiện còn lại.

## 7. Trạng thái active không thay thế audience, scope và quyền dữ liệu

Giả sử Inventory API yêu cầu audience `https://api.inventory.example` và scope `inventory.read`.

| Token có | Kết quả tại Inventory API | Vì sao |
| --- | --- | --- |
| `active: false` | Từ chối | AS không xác nhận trạng thái |
| `active: true`, audience là Billing | Từ chối | Sai API đích |
| `active: true`, audience đúng, chỉ có `inventory.write` | Từ chối khi đọc nếu chính sách yêu cầu `inventory.read` | Thiếu scope |
| `active: true`, audience/scope đúng, user không có quyền xem SKU | Từ chối | Quyền bản ghi không đủ |
| `active: true`, audience/scope đúng, user được xem SKU | Có thể cho phép sau các kiểm tra khác | Các điều kiện liên quan thỏa mãn |

Audience và scope là hai trục khác nhau:

- `audience` trả lời **token dành cho API nào?**
- `scope` trả lời **token cấp phạm vi thao tác nào?**

Không kiểm tra audience bằng prefix URL; phải đối chiếu đúng Resource Server ID đã thống nhất với AS. Không kiểm tra scope bằng substring như `"read" in "inventory.read.private"`; phải phân tích danh sách scope và so khớp **phần tử chính xác**.

Đối với quyền dữ liệu, RS phải xác định subject/client có được tác động lên **đối tượng cụ thể** không. Một token `inventory.read` không có nghĩa được xem mọi sản phẩm hoặc mọi tenant. Thay đổi ACL có thể khiến request bị từ chối **dù token vẫn active**.

## 8. Thu hồi: từ một sự kiện đến `active: false`

Một ví dụ vòng đời:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant AS as Authorization Server
    participant Store as Token/Grant Store
    participant RS as Inventory Resource Server
    U->>AS: Ngắt kết nối inventory-ui
    AS->>Store: Ghi thu hồi grant/token theo chính sách
    Store-->>AS: Commit thành công
    AS-->>U: Xác nhận yêu cầu đã xử lý
    Note over RS: RS có thể còn cache active cũ
    RS->>AS: Introspect token trong request tiếp theo
    AS->>Store: Đánh giá trạng thái mới
    Store-->>AS: Revoked / inactive
    AS-->>RS: {"active":false}
    RS-->>U: Không cho dùng token cũ
```

Tùy cách tổ chức, người dùng có thể thao tác ở trang quản lý quyền thay vì gọi revocation endpoint trực tiếp. Client có thể yêu cầu thu hồi token theo **RFC 7009**. Đây là hai kênh sự kiện khác nhau, nhưng cả hai đều cần dẫn đến **cập nhật trạng thái có thẩm quyền** khi chính sách yêu cầu.

### 8.1. Thu hồi access token khác thu hồi refresh token

| Đối tượng thu hồi | Kết quả mong đợi | Điểm cần làm rõ |
| --- | --- | --- |
| Một access token | Token đó không còn được sử dụng theo trạng thái mới | Có ảnh hưởng refresh token hoặc token cùng grant không? |
| Một refresh token | Không thể dùng token đó để lấy access token mới | Access token đã phát hành có bị thu hồi cùng không? |
| Một grant/session | Những token liên quan chịu tác động theo chính sách | Phạm vi của grant, client, thiết bị, token family |
| Toàn bộ phiên người dùng | Chấm dứt những phiên nằm trong phạm vi được xác định | Không tự suy ra mọi dịch vụ đều được bao phủ |

Không mặc định thu hồi một access token sẽ thu hồi tất cả token cùng subject. **Phạm vi cascade phải được AS xác định và kiểm thử**.

### 8.2. Đồng thời thu hồi và cấp token: tránh race condition

Một trường hợp nguy hiểm:

1. Request A đang dùng refresh token để xin access token mới.
2. Request B yêu cầu thu hồi toàn bộ grant.
3. AS ghi grant revoked nhưng request A vẫn phát hành token mới từ dữ liệu đã đọc trước đó.

Nếu không có kiểm soát đồng thời, người dùng tưởng đã ngắt kết nối nhưng token mới vẫn xuất hiện.

Một thiết kế có thể dùng:

- **Transaction** với kiểm tra grant state tại thời điểm commit.
- **Version/epoch của grant**; token được cấp với version cũ sẽ không còn active khi policy đã tăng version.
- **Atomic rotation** cho refresh token để không cấp nhiều token mới từ cùng refresh token cũ.
- **Idempotent revoke**: gửi lại lệnh không được làm token hoạt động trở lại.
- Kiểm tra tính nhất quán khi có nhiều node AS và kho trạng thái phân tán.

Không nhất thiết phải dùng cùng một kỹ thuật ở mọi hệ thống, nhưng phải bảo đảm **revocation và issuance có thứ tự hiệu lực rõ ràng**.

## 9. Caching: active tại AS và active mà RS đang nhìn thấy

Giả sử RS introspect một token và cache kết quả `active: true` trong 30 giây. Trong thời gian đó, AS có thể thu hồi token. Khi RS nhận request mới, nó có thể vẫn dựa vào **ảnh chụp trạng thái cũ**.

| Thời điểm | AS biết | RS có thể biết |
| --- | --- | --- |
| 10:00:00 | Token active | RS introspect, cache true 30 giây |
| 10:00:01 | Token được thu hồi | RS chưa cập nhật |
| 10:00:15 | Token inactive | RS có thể vẫn dùng cache true |
| 10:00:30 | Token inactive | Cache hết TTL, RS introspect lại và nhận false |

Cửa sổ này không phải lỗi ngữ nghĩa của `active`. Nó là **đánh đổi về độ mới của dữ liệu**, cần được quản lý rõ.

### 9.1. TTL phải ràng buộc thời hạn và mục tiêu thu hồi

Với metadata `exp`, một công thức tham khảo:

```text
remaining_seconds = max(0, exp - now - clock_skew_margin)
cache_ttl = min(max_positive_cache_ttl, remaining_seconds)
```

Ở đây:

- `exp` là Unix timestamp dạng giây, nếu AS cung cấp.
- `max_positive_cache_ttl` phản ánh mức trễ thu hồi mà API chấp nhận.
- `clock_skew_margin` là biên an toàn cho sai khác đồng hồ.

Nếu token chỉ còn 10 giây hiệu lực và cache cấu hình 60 giây, cache active **không được tiếp tục cho phép quá thời điểm token hết hạn**. Khi không có `exp`, phải có TTL tối đa hữu hạn hoặc không cache tích cực cho API nhạy cảm.

Nếu mục tiêu thu hồi có hiệu lực trong 5 giây, **cache 30 giây không có invalidation không thể bảo đảm mục tiêu đó**.

### 9.2. Cache key phải đúng ngữ cảnh

Mô hình tham khảo:

```text
cache_key = HMAC(cache_secret, raw_opaque_token)
            + issuer_namespace
            + introspection_caller_or_resource_context
```

Tại sao cần ngữ cảnh:

- Hai Authorization Server có thể có kho token/namespace khác nhau.
- Một AS có thể giới hạn metadata introspection theo caller.
- Token dành cho Orders API không được mặc định dùng tại Billing API.
- Dù cache có hit, RS vẫn phải **kiểm tra audience/scope trên từng request**.

Hạn chế đưa raw Bearer token vào cache key vì nó có thể bị ghi vào log, metric hoặc debug output. Bảo vệ cả **giá trị cache** vì metadata có thể chứa thông tin nhạy cảm.

### 9.3. Negative cache và trạng thái chưa có hiệu lực

Cache `active: false` trong TTL ngắn có thể giảm tải khi cùng token giả bị gửi lặp lại. Tuy nhiên:

- Một token **chưa đến `not_before`** có thể thành active sau đó.
- AS có thể thay đổi chính sách làm một trạng thái được đánh giá khác đi.
- Token ngẫu nhiên vô hạn có thể làm phình negative cache.
- **HTTP 5xx, timeout, lỗi TLS hoặc credential sai không phải kết quả `active: false`** và không được đưa vào negative cache như thể token đã bị AS đánh giá inactive.

Nếu triển khai negative cache, phải định nghĩa TTL, giới hạn dung lượng và quy tắc phân biệt lỗi rõ ràng.

### 9.4. Invalidation chủ động khi revoke

Nếu cần thu hồi nhanh hơn TTL, AS có thể phát sự kiện để RS/gateway xóa cache:

1. Sự kiện phát sau khi trạng thái thu hồi đã được **commit**.
2. Có cơ chế bảo vệ và xác thực nguồn sự kiện.
3. Tránh sự kiện tới sai thứ tự làm cache cũ xuất hiện trở lại.
4. Xử lý sự kiện gửi trùng theo cách idempotent.
5. Có phương án khi một replica/region bỏ lỡ sự kiện: TTL hữu hạn và reconciliation.
6. Đo **thời gian từ AS commit revoke đến khi mọi RS liên quan từ chối token**.

Không dùng cơ chế event thiếu bảo đảm như một lời hứa thu hồi tức thời nếu không có đo lường và xử lý lỗi.

## 10. Khả năng chịu lỗi: không có trạng thái mới thì làm gì?

Trường hợp AS đang gặp sự cố mạng, token state store không khả dụng hoặc endpoint introspection trả lỗi:

| Tình huống | Hành vi an toàn tại RS |
| --- | --- |
| AS trả `active: false` | Từ chối |
| AS trả `active: true` với metadata đủ | Tiếp tục kiểm tra audience, scope và quyền tài nguyên |
| AS timeout, không có cache còn hạn | **Không cấp quyền** |
| AS timeout, có cache còn hạn và đúng ngữ cảnh | Có thể dùng theo chính sách có giới hạn trễ thu hồi |
| AS 5xx hoặc token store không khả dụng | Không suy ra token active; cảnh báo dependency |
| RS không xác thực được với introspection endpoint | Không cấp quyền, xử lý lỗi cấu hình/credential |
| Phản hồi thiếu `active` hoặc sai kiểu | Không cấp quyền |
| Cache quá hạn | Không dùng kết quả cũ để cho phép |
| Policy/permission store không khả dụng | Không bỏ qua kiểm tra quyền dữ liệu |

**Fail closed** là **không cho phép truy cập khi không chứng minh được điều kiện bắt buộc**. Điều đó không buộc mọi lỗi mạng đều có HTTP 401: một API có thể trả `503 Service Unavailable` cho lỗi AS, trong khi token không hợp lệ thật sự thường là `401 Unauthorized`.

### 10.1. Điều gì xảy ra nếu AS active nhưng RS thiếu metadata?

Một phản hồi introspection tối giản như:

```json
{"active": true}
```

là hợp lệ về mặt cấu trúc RFC 7662, nhưng có thể không đủ để Orders API kiểm tra `aud` và `scope`. Nếu không có ràng buộc đáng tin khác, **RS không được ALLOW**. AS và RS cần thỏa thuận trước các metadata mà mỗi loại API yêu cầu.

### 10.2. Chống bão introspection

Một attacker có thể gửi hàng nghìn token ngẫu nhiên để ép RS hỏi AS liên tục. Biện pháp:

- Rate limit và giới hạn kích thước token/header trước introspection.
- Timeout, connection pool, giới hạn đồng thời và retry có giới hạn.
- Cache có TTL/đúng ngữ cảnh, single-flight cho nhiều request mang cùng token.
- Giới hạn negative cache và bảo vệ token state store khỏi bị thăm dò.
- Metrics p95/p99 latency, tỷ lệ cache hit, `active: false`, lỗi AS và tỷ lệ revoke propagation.
- Không log token/credential nguyên văn.

Tối ưu hiệu năng phải duy trì điều kiện **thiếu kết quả xác minh thì không cấp quyền**.

## 11. Opaque token và JWT: nguồn trạng thái có gì khác?

Một JWT access token dạng **JWS** có thể tự chứa claims `iss`, `aud`, `scope`, `exp` và chữ ký số. RS có thể xác minh chữ ký bằng khóa đáng tin và kiểm tra claims **offline**, không nhất thiết gọi AS mỗi request.

| Khía cạnh | Opaque access token | JWT access token ký số |
| --- | --- | --- |
| Nguồn validation điển hình | Introspection/tra cứu trạng thái tại AS | Verify chữ ký + claims tại RS |
| Trạng thái thu hồi trước `exp` | Có thể thấy ở lần introspection mới | Chỉ verify chữ ký không tự biết revoke |
| `active` RFC 7662 | Thường là kết quả trực tiếp từ AS | Có thể có nếu JWT được introspect, không tự có vì là JWT |
| Metadata | Do AS trả hoặc nguồn có thẩm quyền khác | Claims sau khi verify chữ ký |
| Caching | Cache phản hồi trạng thái theo TTL | Cache public key/JWKS; có thể thêm denylist |
| Audience/scope | RS vẫn kiểm tra | RS vẫn kiểm tra |
| Quyền trên đối tượng | RS vẫn kiểm tra | RS vẫn kiểm tra |

JWT có thể hỗ trợ thu hồi sớm bằng **denylist, introspection, token/session version hoặc sự kiện trạng thái**. Ngược lại, opaque token không bắt buộc phải gọi introspection qua HTTP nếu RS có một cơ chế tra cứu trạng thái nội bộ đáng tin. **Token format không quyết định duy nhất quy trình thu hồi**, nhưng nó ảnh hưởng đến nơi RS lấy bằng chứng active.

## 12. Pseudocode kết hợp trạng thái AS và quyết định RS

Hai lớp pseudocode dưới đây làm rõ **AS xác định active** và **RS cho phép request** là hai bước khác nhau.

### 12.1. AS: phản ánh trạng thái token

```text
function introspect(rawToken, authenticatedResourceServer, now):
    requireAuthorizedCaller(authenticatedResourceServer)

    tokenRecord = findTokenBySecureLookup(rawToken)
    if tokenRecord missing:
        return { active: false }

    if !mayDiscloseToCaller(tokenRecord, authenticatedResourceServer):
        return { active: false }

    if isRevoked(tokenRecord):
        return { active: false }
    if isOutsideValidityWindow(tokenRecord, now):
        return { active: false }
    if !currentGrantAndClientPolicyAllows(tokenRecord):
        return { active: false }

    return {
        active: true,
        aud: tokenRecord.audience,
        scope: tokenRecord.scope,
        sub: tokenRecord.subjectIfApplicable,
        client_id: tokenRecord.clientId,
        exp: tokenRecord.expiresAt
    }
```

Pseudocode có mục đích mô tả **trạng thái vòng đời**. Cần xử lý xác thực caller, lỗi truy cập state store và lỗi HTTP **riêng**; không biến sự cố database thành `{"active": false}` một cách mù quáng rồi bỏ qua cảnh báo.

### 12.2. RS: từ `active: true` tới ALLOW

```text
function handleGetInventoryItem(request):
    token = parseExactlyOneBearerToken(request)
    if token missing or malformed:
        return 401

    info = introspectFromTrustedAsOrValidCache(
        token, expectedIssuer, inventoryResourceContext
    )

    if info unavailable:
        return 503  // không cấp quyền

    if info.active is not exactly boolean true:
        return 401

    if !audienceConfirmed(info, "https://api.inventory.example"):
        return 401
    if !tokenTimeAndSenderBindingAllowed(info, request):
        return 401
    if !hasExactScope(info.scope, "inventory.read"):
        return 403

    principal = verifiedSubjectOrClient(info)
    item = findItemWithinAuthorizedTenant(request.itemId, principal)
    if item not found:
        return 404

    if !permissionPolicy.canRead(principal, item):
        return 403 or 404 according to API policy

    return 200 with permitted item fields
```

Một response có `active: true` và HTTP 200 chỉ cho phép **bắt đầu kiểm tra các điều kiện còn lại**. Nó không chứng minh request được phép truy cập `item`. Client Credentials flow có thể không đại diện cho người dùng cuối; `sub` phải được diễn giải theo loại grant và policy.

## 13. Những sai lầm thường gặp khi quản lý trạng thái active

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Lưu cờ active nhưng không kiểm tra expiry hiện tại | Token hết hạn vẫn active | Tính lại cửa sổ thời gian khi introspect |
| Xóa token khỏi client và coi như đã revoke ở AS | Token bị sao chép vẫn dùng được | Thu hồi tại nguồn có thẩm quyền |
| Coi `active: true` là đủ để ALLOW | Bỏ qua audience, scope, ACL | RS kiểm tra đầy đủ policy |
| Coi `active: false` là bằng chứng token bị revoke | Báo sai nguyên nhân và có thể rò rỉ thông tin | Không suy nguyên nhân từ false |
| Coi HTTP 200 introspection là active | Token inactive được chấp nhận | Kiểm tra JSON boolean |
| Coi lỗi AS là `active: true` | Mở quyền khi dependency lỗi | Fail closed |
| Coi lỗi AS là `active: false` mà không phân loại | Khó xử lý outage và retry, mất tín hiệu sự cố | Tách trạng thái token khỏi lỗi hệ thống |
| Cache true không giới hạn | Thu hồi có hiệu lực trễ/vô hạn | TTL, `exp`, invalidation |
| Cache false quá lâu | Token hợp lệ về sau vẫn bị từ chối | Negative cache ngắn, kiểm tra `not_before` |
| Phát token đồng thời khi grant bị revoke | Token mới xuất hiện sau ngắt quyền | Transaction/version và ràng buộc commit |
| Dùng cache của Resource Server A cho B | Token sai audience được dùng chéo | Cache theo ngữ cảnh và check `aud` |
| Chỉ kiểm tra quyền lúc token được cấp | Quyền dữ liệu đã thay đổi vẫn được sử dụng | RS kiểm tra quyền đối tượng hiện hành |
| Log raw Bearer token | Tăng nguy cơ credential bị đánh cắp | Log request ID/digest phù hợp, che bí mật |

## 14. Các trường hợp kiểm thử vòng đời và trạng thái

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Token chưa được phát hành | AS trả inactive; RS từ chối |
| Token được phát hành và đang trong cửa sổ hiệu lực | AS có thể trả active theo policy |
| Token có `not_before` ở tương lai | AS/RS không chấp nhận trước thời điểm được phép |
| Token đúng thời điểm `expires_at` | Token không còn hiệu lực |
| Token bị revoke trước hạn | AS không tiếp tục công nhận token; RS phát hiện theo cơ chế kiểm tra |
| Grant bị revoke khi access token vẫn còn hạn | Tác động theo policy đã xác định; kiểm thử RS |
| Refresh token bị dùng lại sau rotation | AS áp dụng chính sách reuse/family, không cấp token ngoài quyền |
| Concurrent refresh và revoke cùng grant | Không phát token active trái chính sách sau mốc revoke |
| Caller introspection không có quyền thấy token | Không tiết lộ metadata trái phép |
| Token active nhưng audience sai | RS từ chối |
| Token active nhưng thiếu scope thao tác | RS từ chối |
| Token active nhưng subject không có quyền trên item | RS từ chối |
| Introspection HTTP 200 + `active: false` | RS từ chối |
| Introspection thiếu `active` hoặc sai kiểu | RS từ chối |
| AS timeout, cache chưa từng có token | RS không cấp quyền |
| AS timeout, cache còn hạn/đúng ngữ cảnh | Theo chính sách, tiếp tục kiểm tra các điều kiện khác |
| AS timeout, cache hết hạn | RS không dùng cache stale |
| Token bị thu hồi ngay sau cache active | Đo cửa sổ trễ thu hồi thực tế |
| Cache invalidation gửi trùng hoặc mất sự kiện | Không phục hồi token đã revoke; TTL giới hạn fallback |
| Hai AS dùng cùng định danh token nội bộ | Namespace/lookup không lẫn nguồn phát hành |
| User đổi quyền một bản ghi nhưng token vẫn active | RS áp object authorization mới, từ chối nếu thiếu quyền |
| Nhiều RS instance ở nhiều vùng | Trạng thái thu hồi được đồng bộ theo SLA đã cam kết |

Các bài kiểm thử cần đo **thời điểm AS commit thu hồi**, **thời điểm RS nhận trạng thái mới**, và **thời điểm request thực sự bị từ chối**. Không chỉ unit test điều kiện `active` mà bỏ qua cache, race và đường gọi thực tế.

## 15. Checklist thiết kế và vận hành

1. **Định nghĩa active bằng hợp đồng:** trạng thái token, thời hạn, grant/client/session nào ảnh hưởng và chính sách AS.
2. **Phân biệt stored state với derived state:** dữ kiện như `revoked_at` và `expires_at` cần được đánh giá đúng thời điểm.
3. **Phát hành opaque token an toàn:** chuỗi khó đoán từ CSPRNG, bảo vệ raw token và lookup digest.
4. **Xác thực caller introspection:** URL AS tin cậy, TLS, client authentication/mTLS và giới hạn metadata.
5. **Trả `active` đúng JSON boolean:** không bỏ trường, không trả chuỗi `"true"`/`"false"`.
6. **Giữ phản hồi inactive tối giản:** không tiết lộ sự tồn tại hoặc lý do token không hợp lệ ngoài phạm vi.
7. **Tách lỗi AS khỏi trạng thái token:** timeout, 5xx, credential sai không tạo quyền.
8. **RS kiểm tra audience và scope:** không dùng kết luận active thay mọi policy.
9. **RS kiểm tra quyền tài nguyên:** owner, tenant, quan hệ chia sẻ và trạng thái nghiệp vụ.
10. **Ghi trạng thái thu hồi nhất quán:** atomic commit, grant version/transaction phù hợp khi refresh/issue đồng thời.
11. **Giới hạn cache:** TTL hữu hạn không vượt `exp`, đúng issuer/caller context; invalidation khi cần.
12. **Định nghĩa khả năng chịu lỗi:** timeout, bounded retry, circuit breaker, fail closed và lỗi HTTP phù hợp.
13. **Giám sát vòng đời:** active/inactive, lỗi introspection, cache hit/miss, latency, revocation lag, race và sự cố.
14. **Kiểm thử xuyên suốt:** từ yêu cầu revoke và cập nhật state đến lúc mọi RS từ chối token, kể cả nhiều replica và outage.

**Kết luận:** Trạng thái **active** của opaque access token là **kết quả đánh giá hiện hành do Authorization Server có thẩm quyền đưa ra**, thường dựa vào quá trình phát hành, thời hạn, thu hồi và chính sách grant. Resource Server nhận được kết quả này qua introspection hoặc cơ chế đáng tin tương đương; nó chỉ được chấp nhận token cho request khi `active === true` **và** các điều kiện audience, scope, thời gian, ràng buộc người trình và quyền trên dữ liệu đều thỏa mãn. Quản lý active an toàn đòi hỏi đồng thời **tính nhất quán của trạng thái ở AS, cache có giới hạn và fail closed tại RS**.

### Tài liệu chuẩn để học tiếp

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token, authorization grant và vai trò AS/RS.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token, `invalid_token`, `insufficient_scope` và yêu cầu HTTPS.
- **RFC 7662 — OAuth 2.0 Token Introspection:** định nghĩa `active`, metadata và bảo vệ endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** yêu cầu thu hồi và chính sách ảnh hưởng token liên quan.
- **RFC 7519 — JSON Web Token (JWT):** các claims thời gian, issuer, audience khi so sánh với opaque.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** ràng buộc access token với Resource Server dự kiến.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** kiểm tra JWT access token và audience.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** thực hành bảo mật token/refresh token hiện hành.
