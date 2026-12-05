# Thu hồi token khi đổi mật khẩu trong OAuth 2.0

## 1. Bài toán: đổi mật khẩu rồi, token cũ còn dùng được không?

Một người dùng nghi ngờ mật khẩu của mình đã bị lộ. Họ đăng nhập, đổi mật khẩu và cho rằng mọi thiết bị hoặc ứng dụng đang giữ phiên cũ sẽ lập tức mất quyền truy cập. Nhưng vài phút sau, một thiết bị chưa đăng xuất vẫn gọi thành công API bằng **access token** được cấp trước khi đổi mật khẩu.

Điều này **có thể xảy ra trong hệ thống OAuth 2.0 nếu chưa thiết kế chính sách thu hồi**. Mật khẩu và access token là những credential khác nhau:

- **Mật khẩu** phục vụ việc chứng minh danh tính tại một bước xác thực.
- **Access token** được Authorization Server (AS) cấp để Client truy cập Resource Server (RS) theo grant, scope, audience và thời hạn.
- **Refresh token**, nếu được cấp, có thể giúp Client xin access token mới mà không yêu cầu người dùng nhập mật khẩu trong mỗi lần làm mới.
- **Phiên đăng nhập** ở AS, Identity Provider (IdP) hoặc ứng dụng có thể tồn tại độc lập với thời hạn access token.

**Đổi mật khẩu không tự động làm những token đã phát hành mất hiệu lực theo một quy tắc bắt buộc chung của OAuth 2.0.** Hệ thống phải quy định rõ: sự kiện nào kích hoạt thu hồi, những token/grant/session nào bị ảnh hưởng, cách AS thực thi, cách RS nhận biết và thời gian chặn tối đa.

Trong chương **Revocation** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học tập trung vào **opaque access token**: RS có thể xác minh trạng thái bằng **OAuth 2.0 Token Introspection (RFC 7662)**. Opaque token tạo điều kiện để AS đánh giá trạng thái có thẩm quyền, nhưng **không bảo đảm thu hồi tức thì** nếu còn replica lag, introspection cache hoặc lỗi mạng.

> **Mục tiêu:** Sau bài này, bạn có thể thiết kế chính sách “đổi hoặc đặt lại mật khẩu → vô hiệu hóa credential thích hợp”, triển khai đúng ở AS/RS, không làm hỏng các Client không liên quan, và kiểm thử thời gian thu hồi từ đầu đến cuối.

## 2. Các thuật ngữ và ranh giới trách nhiệm

| Thành phần | Trách nhiệm chính | Điều không thể mặc định |
| --- | --- | --- |
| **Người dùng / chủ thể** | Xác thực, yêu cầu đổi hoặc đặt lại mật khẩu | Không phải mọi token đều gắn với một người dùng |
| **Identity Provider / dịch vụ danh tính** | Quản lý mật khẩu, sự kiện bảo mật, phiên xác thực | Không mặc định tự quản lý tất cả OAuth grant ở AS khác |
| **Authorization Server (AS)** | Cấp token, quản lý grant/refresh/access state, revocation | Không phải mọi AS tự hủy mọi token sau password change |
| **OAuth Client** | Nhận và giữ token, gọi API, xin refresh theo grant | Không tự quyết định token còn active chỉ vì vẫn giữ chuỗi token |
| **Resource Server (RS)** | Xác minh token và cấp quyền theo scope/audience/chính sách | Không biết mật khẩu đã thay đổi chỉ từ chuỗi opaque token |
| **Token introspection endpoint** | AS trả `active` và metadata được phép cho caller hợp lệ | Không phải thông báo đẩy tức thời tới mọi RS |
| **Cache introspection ở RS** | Giảm độ trễ/số lần hỏi AS | Không tự cập nhật khi mật khẩu thay đổi |

Ba sự kiện cần tách biệt:

1. **Password change:** Người dùng đã được xác thực và tự đổi mật khẩu theo luồng hợp lệ.
2. **Password reset / account recovery:** Người dùng khôi phục tài khoản bằng bằng chứng khác (email, thiết bị, MFA, hỗ trợ...). Mức rủi ro và chính sách phiên có thể khác.
3. **Compromise response:** Có dấu hiệu chiếm đoạt tài khoản, token hoặc Client credential; có thể cần thu hồi rộng hơn thay đổi mật khẩu thông thường.

Các thuật ngữ “đăng xuất mọi thiết bị”, “thu hồi grant”, “xóa cookie”, “thu hồi refresh token” và “thu hồi access token” **không đồng nghĩa**. Cần nêu rõ mỗi hành động bảo vệ credential nào.

## 3. OAuth 2.0 có bắt buộc thu hồi khi đổi mật khẩu không?

**Không có quy tắc phổ quát trong OAuth 2.0 rằng đổi mật khẩu sẽ tự làm mất hiệu lực tất cả access token, refresh token và phiên đăng nhập.**

- **RFC 7009 — Token Revocation** định nghĩa cách một Client yêu cầu AS thu hồi token qua revocation endpoint; nó **không định nghĩa một trigger password change bắt buộc** cho mọi hệ thống.
- **RFC 7662 — Token Introspection** định nghĩa cách bên được phép hỏi trạng thái token, với trường `active` trong phản hồi thành công. Nó không quy định mật khẩu thay đổi thì AS phải đánh dấu token nào inactive.
- **RFC 9700 — OAuth 2.0 Security Best Current Practice** cung cấp các nguyên tắc bảo vệ token và refresh token, bao gồm giảm nguy cơ replay, nhưng không nên bị diễn giải thành “mọi password change bắt buộc xóa tất cả loại credential”.

Vì vậy, **thu hồi khi đổi mật khẩu là một chính sách bảo mật cần được thiết kế**, có thể chịu ràng buộc thêm từ quy định doanh nghiệp, yêu cầu sản phẩm, hợp đồng AS–RS và mức rủi ro.

Ví dụ:

| Tình huống | Chính sách có thể phù hợp |
| --- | --- |
| Người dùng đổi mật khẩu định kỳ trên thiết bị tin cậy | Thu hồi các phiên khác, giữ lại phiên vừa xác thực lại nếu chính sách cho phép |
| Người dùng reset mật khẩu do nghi ngờ bị xâm nhập | Thu hồi các refresh token/grant và session liên quan, vô hiệu hóa access token cũ |
| Quản trị viên cưỡng chế reset mật khẩu | Vô hiệu hóa phiên người dùng theo mức độ rủi ro, yêu cầu xác thực lại |
| Mật khẩu của một **service account** được dùng bởi nhiều ứng dụng | Xem lại danh sách credential/grant gắn với tài khoản đó; không giả định mọi token Client Credentials đều cùng phạm vi |
| OAuth Client chạy `client_credentials` không liên quan người dùng vừa đổi mật khẩu | **Không thu hồi chỉ vì có cùng tổ chức**, trừ khi chính sách/tài khoản/credential thực sự liên quan |

**Không đánh đổi bảo mật lấy một quy tắc mơ hồ** như “đổi mật khẩu xong thì coi như an toàn”. Hệ thống phải xác định rõ “an toàn” nghĩa là token nào ngừng được chấp nhận và trong bao lâu.

## 4. Xác định đúng phạm vi: những credential nào phải được xử lý?

Một người dùng có thể có nhiều OAuth Client và nhiều loại credential:

| Credential/trạng thái | Thường gắn với | Phải xem xét khi đổi mật khẩu? |
| --- | --- | --- |
| **Opaque access token** | Client, user/grant, scope, audience, expiration | **Có**, nếu chính sách yêu cầu chặn token cấp trước password change |
| **Refresh token** | Client và grant, có thể có token family | **Rất quan trọng**, vì nó có thể tạo access token mới |
| **AS login session** | Phiên đăng nhập tại AS/IdP | **Có**, nếu mục tiêu là bắt xác thực lại |
| **Cookie phiên ứng dụng/BFF** | Ứng dụng hoặc backend riêng | **Có**, nhưng có thể cần cơ chế vô hiệu hóa riêng |
| **OIDC ID token** | Thông tin xác thực danh tính cấp cho Client | Không phải access token để gọi API; xử lý session/reauth theo profile |
| **Authorization grant/consent** | Quyền đã cấp cho Client và user | Có thể cần thu hồi grant; không đồng nhất với xóa consent |
| **Client secret / private key** | OAuth Client confidential | **Không tự đổi** khi người dùng thay mật khẩu, trừ trường hợp credential Client cũng bị lộ |
| **Client Credentials access token** | Danh tính dịch vụ/Client | Không tự thu hồi vì user đổi mật khẩu nếu không có quan hệ trực tiếp |
| **API key, signed URL, thiết bị nhớ đăng nhập** | Tùy sản phẩm, có thể ngoài OAuth | Phải đưa vào chính sách riêng nếu mục tiêu là chặn tất cả đường truy cập |

Phạm vi thu hồi có thể được mô tả thành một trong các mức:

1. **Một phiên cụ thể**: chỉ ngắt phiên nghi ngờ bị đánh cắp.
2. **Tất cả phiên khác của cùng user**: giữ phiên vừa xác thực lại, ngắt những nơi còn lại.
3. **Mọi user-bound grant/refresh/access token phát trước một mốc bảo mật**: chặn cả token ở ứng dụng khác khi chính sách yêu cầu.
4. **Toàn bộ credential liên quan tài khoản bị chiếm đoạt**: gồm API key, ứng dụng liên kết, recovery factor hoặc quyền đăng nhập khác theo runbook.

Chọn mức nào phải là **quyết định có chủ đích**, không dựa vào việc một API vô tình lưu token ở bảng nào.

## 5. Kịch bản đe dọa: kẻ tấn công giữ token sau khi mật khẩu đổi

Giả sử kẻ tấn công đã lấy được access token `T1` và refresh token `R1` thuộc cùng một grant. Người dùng đổi mật khẩu lúc 10:00.

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant I as IdP/AS
    participant S as Kho grant và token
    participant X as Bên giữ token bị đánh cắp
    participant R as Resource Server
    U->>I: Đổi mật khẩu bằng luồng xác thực mạnh
    I->>S: Commit password security event + revoke phạm vi đã chọn
    S-->>I: Trạng thái mới đã commit
    I-->>U: Xác nhận đổi mật khẩu thành công
    X->>I: Thử dùng refresh token R1
    I->>S: Kiểm tra grant/family/epoch
    S-->>I: R1 không còn hợp lệ
    I-->>X: invalid_grant
    X->>R: Dùng access token T1
    R->>I: Introspect T1 khi cần
    I-->>R: active=false khi thấy trạng thái mới
    R-->>X: 401 invalid_token
```

Sơ đồ mô tả **mục tiêu thiết kế** sau khi mọi điều kiện kiểm tra đã quan sát được thay đổi. Trong thực tế, nếu RS giữ cache `active:true` hoặc AS đang đọc replica trễ, **T1 có thể được chấp nhận tạm thời**. Kết quả cần được đo bằng SLO thu hồi, không chỉ bằng việc backend đã ghi trạng thái.

**Nếu chỉ chặn đăng nhập bằng mật khẩu cũ nhưng không revoke refresh token**, kẻ tấn công có thể tiếp tục xin access token mới từ `R1`. **Nếu chỉ revoke refresh token mà giữ access token cũ active đến hết hạn**, cửa sổ truy cập vẫn tồn tại. Vì vậy cần phân biệt **ngăn cấp token mới** và **chặn token đã cấp**.

## 6. Luồng từ password change tới việc RS thực thi thu hồi

Một thiết kế hoàn chỉnh có ít nhất bốn giai đoạn:

1. **Xác nhận sự kiện mật khẩu hợp lệ:** Người dùng/IdP đã chứng minh quyền thực hiện thay đổi; không tin một request tự khai `password_changed=true`.
2. **AS ghi trạng thái an ninh có thẩm quyền:** Tăng `security_epoch`, đánh dấu grant/refresh family bị revoke hoặc cập nhật trạng thái token theo chính sách.
3. **Công bố thay đổi an toàn:** Nếu có event bus, gửi invalidation sau commit, xử lý retry/idempotency và khả năng mất sự kiện.
4. **RS thực thi:** Lần introspection mới thấy trạng thái mới và trả `active:false` cho token bị ảnh hưởng; cache được invalidation hoặc hết TTL theo giới hạn đã đặt.

```mermaid
flowchart TD
    A[Người dùng đổi/reset mật khẩu] --> B{Sự kiện được xác thực và ủy quyền?}
    B -- Không --> X[Không thay đổi trạng thái token]
    B -- Có --> C[AS ghi security epoch / revoke grants]
    C --> D{Transaction commit?}
    D -- Không --> Y[Không báo thành công, xử lý lỗi]
    D -- Có --> E[Outbox: sự kiện bảo mật và invalidation]
    E --> F[RS cache invalidation nếu được hỗ trợ]
    C --> G[Introspection đọc trạng thái mới]
    F --> H[RS xác minh lại token]
    G --> H
    H --> I{Token còn active và đủ điều kiện?}
    I -- Không --> J[Từ chối truy cập]
    I -- Có --> K[Tiếp tục kiểm tra audience, scope, quyền dữ liệu]
```

Không nhất thiết phải dùng đúng **một** kiến trúc AS/kho/event bus cho mọi triển khai. Điều bắt buộc về mặt thiết kế là **định nghĩa và chứng minh được chuỗi nguyên nhân–kết quả** từ sự kiện đổi mật khẩu đến quyết định truy cập của RS.

## 7. Hai hướng thu hồi: theo từng token/grant và theo security epoch

### 7.1. Thu hồi các token/grant theo quan hệ

AS tìm các grant liên quan tới user, tenant và issuer, rồi vô hiệu hóa:

```text
user = user-123
related grants:
  grant-1: web-dashboard / authorization_code
  grant-2: mobile-app    / authorization_code
  grant-3: partner-app   / delegated permission

Policy: revoke grant-1, grant-2 và tùy quyết định với grant-3
```

Ưu điểm: biết rõ Client/grant nào bị xử lý. Nhược điểm: khi có nhiều token trong nhiều bảng/kho hoặc nhiều AS instance, thao tác “quét và cập nhật tất cả” có thể tốn kém và dễ bỏ sót token phát sinh đồng thời.

Nếu AS chỉ revoke refresh token theo từng grant, vẫn cần xác định **access token hiện có** có bị vô hiệu hóa ngay không. RFC 7009 không bảo đảm mọi hệ thống tự thu hồi tất cả access token liên quan chỉ vì một refresh token bị revoke.

### 7.2. Security epoch / credential version của người dùng

Một kỹ thuật khác là duy trì **phiên bản bảo mật tăng đơn điệu** theo subject/trust domain:

```text
users_security:
  user_id         = user-123
  security_epoch  = 8

token T1 (cấp trước password change):
  token_epoch = 7

token T2 (cấp sau khi xác thực lại):
  token_epoch = 8

Chính sách:
  user-bound token active chỉ khi token_epoch == current_security_epoch
```

Với opaque token, AS có thể lưu `token_epoch` trong metadata và đối chiếu với bản ghi có thẩm quyền khi introspection. Nếu epoch tăng từ 7 lên 8, token cũ trở thành **không hoạt động theo chính sách** mà không phải cập nhật từng token record.

**Epoch không phải field chuẩn bắt buộc của RFC 7662.** Đây là cơ chế trạng thái **nội bộ AS**, có thể được thể hiện thành `active:false` với RS. Không nhất thiết công bố `security_epoch` cho mọi RS hoặc Client.

### 7.3. Không dùng timestamp thiếu kiểm soát thay version khi có race

Một cách khác là dùng `password_changed_at` và `token.issued_at`:

```text
if token.issued_at < user.password_changed_at:
    inactive
```

Nhưng cách này có lỗi tiềm ẩn:

- Đồng hồ của hai node lệch nhau;
- Timestamp làm tròn giây khiến hai sự kiện cùng giây khó phân biệt;
- Token được tạo trong giao dịch cạnh tranh với password change;
- Đồng hồ bị chỉnh lùi/tiến trong khi phát token.

**Phiên bản tăng đơn điệu và transaction/concurrency control** thường dễ đặc tả ranh giới an toàn hơn. Nếu dùng timestamp, cần nguồn thời gian tin cậy, mức chính xác và quy tắc ranh giới rõ.

## 8. AS phải xử lý cấp token đồng thời với password change

Một race nguy hiểm:

1. Request refresh đọc `security_epoch=7`.
2. Người dùng đổi mật khẩu; AS commit `security_epoch=8`.
3. Request refresh vừa bắt đầu ở bước 1 tiếp tục phát access token mới mang epoch 7 **sau khi password change đã thành công**.

Nếu introspection kiểm tra epoch hiện hành đúng cách, token epoch 7 sẽ không active; nhưng Client có thể vừa nhận một token “mới” không dùng được. Nguy hiểm hơn, nếu refresh grant được phép vượt qua commit bằng snapshot cũ rồi cấp token epoch 8 mà không xác thực lại, **mật khẩu mới có thể bị vượt qua bằng refresh token bị đánh cắp**.

Thiết kế an toàn cần **ràng buộc nguyên tử/nhất quán** giữa:

- Thay đổi credential state của subject;
- Quyết định revoke grant/refresh family;
- Điều kiện chấp nhận refresh token;
- Việc gắn security epoch/grant version khi phát access token mới.

Một cách triển khai là **giao dịch với khóa hoặc optimistic concurrency/version check**, sao cho request refresh đọc trạng thái cũ phải được kiểm tra lại/abort khi epoch đổi trước commit. Không dựa chỉ vào việc event `password.changed` sẽ đến sau để sửa các token đã được cấp sai.

Với hệ thống nhiều vùng, phải chỉ định **nguồn dữ liệu có thẩm quyền** và bảo đảm request phát token không được tiếp tục chỉ dựa vào replica trễ quá giới hạn.

## 9. Ví dụ state machine cho token và grant

Một mô hình nội bộ AS có thể dùng:

```text
ACCESS TOKEN:
  ISSUED --> EXPIRED
         --> REVOKED
         --> INACTIVE_BY_GRANT
         --> INACTIVE_BY_SECURITY_EPOCH

REFRESH TOKEN:
  ACTIVE --> CONSUMED_BY_ROTATION
         --> REVOKED
         --> EXPIRED
         --> INACTIVE_BY_GRANT

GRANT:
  ACTIVE --> REVOKED_BY_USER
         --> REVOKED_BY_SECURITY_EVENT
         --> EXPIRED
```

Đây là **mô hình giải thích**, không phải enum chuẩn OAuth. Thực tế `active` thường được **tính từ nhiều điều kiện**, không chỉ một cột trạng thái:

```text
effective_active(access_token, caller, now):
  token_record_exists
  AND token_not_revoked
  AND token_not_expired
  AND grant_and_client_still_allowed
  AND token_security_epoch_matches_subject_if_user_bound
  AND caller_is_authorized_for_introspection
  AND other_authorization_server_policy_holds
```

**Không gán security epoch của user cho mọi token của hệ thống.** Token `client_credentials` của một service độc lập có thể không có user subject; nó cần cơ chế vô hiệu hóa theo Client/service credential nếu có sự cố tương ứng.

## 10. Quy trình đổi mật khẩu an toàn tại dịch vụ danh tính

Trước khi thu hồi, hệ thống phải biết **việc đổi mật khẩu là thật**:

1. Xác thực session hoặc proof tài khoản đã được thiết lập.
2. Yêu cầu xác thực lại bằng mật khẩu hiện tại hoặc yếu tố mạnh thích hợp theo mức rủi ro; không phụ thuộc một session rất cũ mà không có kiểm soát.
3. Kiểm tra chính sách mật khẩu, chống lạm dụng và rate limit.
4. Lưu password verifier bằng phương pháp password hashing phù hợp, không lưu mật khẩu rõ.
5. Commit thay đổi credential và **security event** theo cơ chế có tính nhất quán cần thiết.
6. Đánh dấu/đẩy tác động lên grant, refresh token và session theo phạm vi chính sách.
7. Thông báo an ninh cho chủ tài khoản qua kênh phù hợp, **không tiết lộ mật khẩu**.

Với **password reset**, bằng chứng xác thực có thể đến từ recovery flow thay vì mật khẩu cũ; đây có thể là sự kiện rủi ro cao hơn và dẫn tới chính sách “thu hồi mọi phiên”. Cần bảo vệ token reset khỏi replay và giới hạn thời hạn, số lần dùng và địa chỉ redirect.

**Không kích hoạt thu hồi trên mỗi lần nhập sai mật khẩu** hoặc request chưa hoàn thành. Nếu không, kẻ tấn công có thể gây DoS bằng cách liên tục gửi thử password change/reset cho người khác.

### Không để “thành công” đồng nghĩa “các RS đã chặn”

HTTP 200 từ endpoint đổi mật khẩu có thể chứng minh credential update đã commit; nó **không tự chứng minh mọi RS đã chặn token cũ**. Nếu giao diện hứa “đăng xuất tất cả thiết bị ngay”, yêu cầu này phải phù hợp với **bảo đảm thực thi** của AS/RS, không chỉ thông điệp UI.

## 11. Giao dịch thu hồi và transactional outbox

Giả sử AS dùng database cho user security state và grant. Cần tránh hai lỗi:

- **Revoke đã commit nhưng event invalidation không được gửi** vì tiến trình crash.
- **Event được gửi nhưng revoke chưa commit**; RS xóa cache, rồi introspection lại thấy trạng thái cũ.

**Transactional outbox** giải quyết liên kết giữa **cập nhật database** và **ý định công bố sự kiện**, bằng cách ghi chúng trong cùng transaction:

```mermaid
flowchart TD
    A[Password change được xác thực] --> B[Transaction ở kho có thẩm quyền]
    B --> C[Update password verifier/security_epoch]
    B --> D[Revoke grants/refresh families theo policy]
    B --> E[Ghi outbox security event]
    C --> F{Commit thành công?}
    D --> F
    E --> F
    F -- Không --> G[Rollback và báo lỗi]
    F -- Có --> H[Publisher gửi event có ID/version]
    H --> I[AS/RS consumers: invalidate cache]
    H --> J[Audit và đo propagation]
    I --> K[Request mới introspect, kiểm tra epoch/grant]
```

Một event nội bộ **minh họa**, không phải schema bắt buộc của OAuth:

```json
{
  "event_id": "evt-security-114",
  "type": "identity.password_changed",
  "issuer": "https://auth.example.test",
  "subject_ref": "user-123",
  "security_epoch": 8,
  "policy": "revoke_user_bound_sessions_and_grants",
  "committed_at": "2030-01-02T10:00:00Z",
  "correlation_id": "req-7a9"
}
```

Không đưa mật khẩu cũ/mới, access token thô, refresh token, client secret hay recovery code vào event bus. Event phải có **xác thực nguồn phát, quyền subscribe, version/order policy, idempotency và giới hạn retention**; `subject_ref` cũng là dữ liệu liên kết danh tính cần bảo vệ.

### Nếu IdP và AS là hai hệ thống khác nhau

Không thể mặc định cập nhật mật khẩu tại IdP và revoke grant ở AS nằm trong **một transaction ACID**. Cần cơ chế truyền sự kiện có bảo đảm phù hợp, retry/reconciliation, xác minh nguồn IdP và **xác định rõ điểm nào hệ thống được phép xác nhận “tất cả token đã bị chặn”**.

Một AS không nên chấp nhận request `password_changed` với user ID do một Client bất kỳ khai báo. Nếu security event bị giả mạo, kẻ tấn công có thể gây từ chối dịch vụ bằng cách vô hiệu hóa phiên của hàng loạt người dùng.

## 12. Thu hồi refresh token quan trọng ở đâu?

Refresh token cho phép Client xin access token mới theo grant. Nếu password change là biện pháp khôi phục quyền kiểm soát tài khoản, việc để **refresh token bị đánh cắp** tiếp tục còn hiệu lực có thể khiến kẻ tấn công **không cần biết mật khẩu mới**.

AS cần kiểm tra refresh token theo **Client, grant, chủ thể, trạng thái token family, hết hạn và security epoch** trước khi cấp access token mới.

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example&scope=orders.read
```

Trong chính sách “thu hồi tất cả refresh token gắn với người dùng trước password change”, AS phải từ chối token cũ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

**Refresh token rotation** làm token cũ được tiêu thụ và thay bằng token mới theo chính sách. Rotation giúp phát hiện reuse/replay, nhưng **không tự thay thế việc vô hiệu hóa một token family sau sự kiện password compromise**.

Đặc biệt, nếu nhiều request refresh đang chạy đồng thời với password change, phải có **kiểm tra nguyên tử** để một refresh token cũ không vô tình thành công sau khi grant đã bị vô hiệu hóa.

## 13. Thu hồi access token đã phát và giới hạn của refresh-only revocation

Một chính sách chỉ thu hồi refresh token chặn khả năng **xin token mới**, nhưng **không nhất thiết chặn access token đã cấp**. Ví dụ:

```text
10:00  User đổi mật khẩu, AS revoke refresh R1
10:01  Kẻ tấn công dùng access T1 (exp=10:15)
10:01  Nếu AS/RS vẫn coi T1 active -> request có thể thành công
10:15  T1 hết hạn theo expiration policy
```

Với **opaque access token**, AS có thể:

- Đánh dấu trực tiếp T1 `revoked_at` và trả `active:false` khi introspect;
- Vô hiệu hóa grant chứa T1 rồi cho mọi introspection kiểm tra grant;
- Tăng **security epoch** khiến các token user-bound phát trước thay đổi không còn active.

Cách làm cụ thể phụ thuộc mô hình dữ liệu và chính sách. **Không được chỉ cập nhật trạng thái refresh token nhưng bỏ qua điều kiện đó trong hàm đánh giá access token** rồi gọi chung là “đã thu hồi toàn bộ token”.

Nếu token còn hạn 15 phút nhưng yêu cầu an ninh chặn sau 10 giây, phải có **đường đồng bộ và cache policy thực sự đạt 10 giây**, không thể chờ `exp`.

## 14. RFC 7009: token revocation endpoint có vai trò gì?

RFC 7009 định nghĩa endpoint cho **Client yêu cầu AS thu hồi token**. Ví dụ request chuẩn có tham số `token`; `token_type_hint` là gợi ý tùy chọn:

```http
POST /revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=rt_example&token_type_hint=refresh_token
```

AS cần kiểm tra **Client authentication** khi áp dụng và **quyền của Client đối với token/grant**. Không để một Client revoke tùy ý token của Client khác dựa trên một chuỗi token biết được.

Một request revoke hợp lệ thường có **HTTP 200** dù token đã không hợp lệ/không còn tồn tại, theo nguyên tắc không tiết lộ trạng thái token cho caller không cần biết. Trạng thái này **không tự chứng minh mọi RS đã bỏ cache hoặc token đã ngừng sử dụng trên tất cả cụm**.

Những điều cần phân biệt:

| Hoạt động | Bên chủ động | Ý nghĩa |
| --- | --- | --- |
| **Client gọi `/revoke`** | OAuth Client | Xin AS thu hồi một token theo quyền của Client |
| **Người dùng đổi mật khẩu** | Người dùng/IdP | Sự kiện credential security; cần policy nội bộ để thu hồi |
| **AS thu hồi theo security event** | AS hoặc hệ thống danh tính được ủy quyền | Vô hiệu hóa grant/session/token theo phạm vi đã chọn |
| **RS gọi `/introspect`** | Resource Server | Hỏi token có active tại thời điểm đó không |

**Không yêu cầu người dùng hoặc frontend vòng qua từng Client để gọi `/revoke` từng token** nếu AS đã có cơ chế thu hồi tập trung theo user/grant/epoch. Nên dùng administrative security workflow đã xác thực, kiểm toán và được thiết kế có thẩm quyền.

## 15. RFC 7662: RS phát hiện token bị thu hồi bằng introspection

Với opaque access token, RS thường không biết người dùng đã đổi mật khẩu nếu chưa liên hệ AS. Một request điển hình:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example&token_type_hint=access_token
```

Trước password change, một token hợp lệ có thể nhận:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Sau sự kiện thu hồi đã được AS quan sát, chính token đó có thể nhận:

```json
{
  "active": false
}
```

Theo RFC 7662, **`active` là trường bắt buộc trong response introspection thành công**; `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` là **metadata tùy chọn theo chuẩn**, dù RS có thể bắt buộc một số trường theo hợp đồng của mình.

**`active:false` không phải bằng chứng riêng rằng “mật khẩu đã đổi”.** Token cũng có thể hết hạn, không tồn tại, không được tiết lộ cho caller hoặc bị vô hiệu hóa vì lý do khác. RS nên **từ chối**, không cố đoán nguyên nhân để cho qua.

**HTTP 200 từ introspection không đồng nghĩa token active.** Nếu response là `{"active":false}`, RS không được kiểm tra scope cũ từ cache rồi cho phép.

## 16. Scope, audience, issuer và quyền dữ liệu vẫn phải được kiểm tra

Với mỗi request còn được AS xác nhận `active:true`, RS phải kiểm tra các điều kiện riêng:

| Kiểm tra | Ví dụ | Điều kiện cho phép |
| --- | --- | --- |
| **AS/issuer tin cậy** | `https://auth.example.test` | Metadata từ nguồn được cấu hình tin cậy |
| **Audience** | `https://orders-api.example.test` | Token thực sự được cấp cho RS hiện tại |
| **Scope** | `orders.read` | Token có phạm vi hành động route yêu cầu |
| **Expiration** | `exp` theo hợp đồng | Token còn hạn và không bị nới một cách tùy tiện |
| **User/grant security state** | Epoch/grant chưa bị revoke | AS xác minh trạng thái mới |
| **Quyền trên bản ghi** | `GET /orders/42` | Principal được đọc đơn hàng 42 |
| **Sender constraint** (nếu có) | mTLS/DPoP | Bên gửi chứng minh ràng buộc theo profile |

Sau password change, không chấp nhận token cũ chỉ vì `scope=orders.read` và `exp` vẫn ở tương lai nếu **chính sách đã đặt token đó inactive**.

Ngược lại, một token `active:true` đúng issuer, audience và scope **không mặc nhiên được đọc dữ liệu của người dùng khác**. RS vẫn kiểm tra tenant, ownership và quyền nghiệp vụ.

**Đừng đưa mật khẩu hoặc password hash vào introspection response** để RS tự so sánh. RS không cần biết mật khẩu người dùng; AS có trách nhiệm đánh giá trạng thái có thẩm quyền và chỉ công bố metadata phù hợp.

## 17. Cache introspection: vì sao đổi mật khẩu chưa làm RS chặn ngay?

RS có thể cache phản hồi introspection dương để giảm độ trễ. Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant A as AS
    participant R as Resource Server
    participant K as RS cache
    U->>A: Đổi mật khẩu lúc 10:00:05
    Note over R,K: Cache T1 active=true từ 10:00:00, TTL 30s
    A->>A: Commit revoke T1/grant
    U->>A: Xác nhận thay đổi
    Note over R: 10:00:12 - yêu cầu với T1
    R->>K: Cache hit
    K-->>R: Snapshot active=true trước revoke
    R->>R: Có thể tiếp tục nếu cache policy cho phép
    Note over K: Hết TTL hoặc nhận invalidation
    R->>A: Introspect T1
    A-->>R: active=false nếu AS đã thấy revoke
    R-->>U: 401 invalid_token
```

**Hash token tại AS, đổi mật khẩu hoặc revoke refresh token không tự xóa mọi cache RS.**

Một chính sách cache dương an toàn phải ràng buộc:

```text
ttl = min(
    configured_positive_cache_ttl,
    remaining_token_lifetime_if_known,
    revocation_staleness_budget,
    other_security_limits
)

if ttl <= 0:
    do_not_cache_positive_response()
```

Nếu `exp` không có trong response, RS phải dựa vào hợp đồng AS–RS để đặt TTL bảo thủ hoặc không cache; nếu `exp` bắt buộc theo hợp đồng, thiếu `exp` phải từ chối. Cache key cần gồm **token cụ thể cùng issuer/RS/tenant/policy context** khi chúng làm thay đổi kết quả.

**Không gia hạn một cache dương đã hết TTL khi AS timeout**. Nếu AS chưa xác minh được và không có cache hợp lệ theo chính sách, RS **không cấp quyền**, có thể báo lỗi dịch vụ phù hợp.

## 18. Event invalidation: đẩy trạng thái nhanh hơn nhưng không phải phép màu

Để phát hiện password change nhanh hơn TTL, AS có thể gửi sự kiện đến các RS/gateway hoặc một cơ chế invalidation tập trung:

```text
AS commit:
  user-123 security_epoch: 7 -> 8

Authenticated event:
  subject_ref: user-123
  issuer: auth.example.test
  security_epoch: 8

RS:
  invalidate matching positive introspection caches
  next request -> introspect again
```

Cần tránh những sai lầm:

- **Mất sự kiện:** RS offline hoặc event bus lỗi, vì vậy TTL trần và introspection lại vẫn cần thiết.
- **Event trùng/sai thứ tự:** Consumer phải idempotent và không ghi đè epoch mới bằng epoch cũ.
- **Không xác thực event:** Kẻ tấn công có thể giả event để ngắt phiên hàng loạt.
- **Bộ nhớ cache không có index theo subject:** Nếu RS chỉ có token hash và metadata giới hạn, cần cơ chế invalidation có khóa tham chiếu/namespace phù hợp.
- **Rò thông tin:** Không publish raw bearer token, refresh token hoặc danh sách user–token ra topic không được bảo vệ.

**Event chỉ là tín hiệu trạng thái/invalidation**, không được phép trực tiếp ghi `active:true` vào cache để cấp quyền. Quyền truy cập tiếp theo vẫn phải dựa trên introspection hợp lệ hoặc cơ chế đã được thiết kế tương đương.

## 19. Nhất quán phân tán và ngân sách chặn truy cập

Cần xác định ba thời điểm:

- **`t_commit`:** Thay đổi mật khẩu và trạng thái an ninh liên quan được commit tại nguồn có thẩm quyền.
- **`t_visible`:** Mọi điểm AS phục vụ introspection theo yêu cầu đã quan sát được trạng thái mới.
- **`t_enforced`:** Các RS ngừng chấp nhận token bị ảnh hưởng theo chính sách.

Không đồng nhất `t_commit` và `t_enforced`, nhất là khi RS cache response và AS có nhiều replica.

Ví dụ ngân sách **minh họa** cho mục tiêu chặn token trong 10 giây:

| Thành phần | Ngưỡng mục tiêu |
| --- | ---: |
| Độ trễ AS replicas đọc được sự kiện revoke | 1 giây |
| TTL dương RS tối đa | 5 giây |
| Xử lý, mạng, invalidation và độ không chắc chắn đo lường | 2 giây |
| Dự phòng | 2 giây |
| **Tổng** | **10 giây** |

Một ước lượng bảo thủ **chỉ có ý nghĩa nếu mọi thành phần có giới hạn kiểm chứng được**:

```text
max_visibility_lag
  ≈ bounded_AS_state_read_lag
   + maximum_RS_positive_cache_ttl
   + propagation_and_processing_margin
```

Nếu replica có thể stale vô hạn, RS được phép tiếp tục dùng cache hết hạn khi outage hoặc event không bao giờ tới, **không thể bảo đảm SLO hữu hạn** bằng phép cộng này. Invalidation push có thể giúp giảm thời gian trung bình, nhưng không thay thế kiểm thử tình huống bỏ lỡ event.

Đối với API nhạy cảm, có thể cân nhắc **không cache dương**, dùng nguồn introspection nhất quán hơn hoặc giới hạn TTL rất ngắn. Đó là đánh đổi giữa latency, tải AS và khả dụng khi AS có sự cố.

## 20. Opaque token khác JWT thế nào khi đổi mật khẩu?

| Tiêu chí | Opaque access token + introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| RS kiểm tra token | Hỏi AS/trạng thái tin cậy, có thể dùng cache | Xác minh chữ ký và claim bằng khóa tin cậy |
| Thu hồi khi password change | AS có thể đổi trạng thái grant/epoch rồi trả `active:false` | Chỉ sửa trạng thái AS **không tự thay đổi JWT đã ký** |
| Hiệu lực của token đã cấp | Phụ thuộc trạng thái AS nhìn thấy và cache RS | Có thể tiếp tục đến `exp` nếu RS không kiểm tra trạng thái bổ sung |
| Chặn nhanh trước `exp` | Có thể qua introspection + invalidation + TTL | Cần denylist, token version/session lookup, introspection hoặc cơ chế tương đương |
| AS outage | RS có thể không introspect được khi cache miss | RS có thể tiếp tục verify cục bộ nếu khóa, issuer và policy còn hợp lệ |
| Phạm vi kiểm tra | Vẫn phải kiểm issuer/audience/scope/quyền | Cũng phải kiểm các thuộc tính tương ứng |

**JWT không đồng nghĩa không thể thu hồi; opaque cũng không đồng nghĩa thu hồi tức thì.** Sự khác biệt chủ yếu nằm ở **đường kiểm tra trạng thái** và nơi RS nhận dữ liệu cần thiết.

Nếu JWT có claim phiên bản như `security_epoch` nhưng RS chỉ kiểm chữ ký và không so với nguồn phiên bản hiện hành, claim đó **không tự làm token cũ bị vô hiệu hóa** khi người dùng đổi mật khẩu. Muốn chặn trước hạn phải có cơ chế tra cứu/cập nhật trạng thái.

## 21. Phiên đăng nhập, cookie, OIDC logout và OAuth grant

Một sản phẩm thường muốn “đổi mật khẩu → đăng xuất mọi thiết bị”. Nhưng:

- **AS login session** có thể nằm trong cookie của IdP.
- **Client session** có thể là cookie của ứng dụng hoặc BFF.
- **Access token** có thể vẫn được Client hoặc một attacker giữ ở nơi khác.
- **Refresh token** có thể cấp access token mới nếu chưa bị vô hiệu hóa.
- **OIDC ID token** là artifact nhận dạng cho Client, không phải credential thay thế access token khi gọi RS.

Các cơ chế **OIDC logout** như RP-Initiated Logout, Front-Channel hoặc Back-Channel Logout có thể hỗ trợ phối hợp ngắt phiên ở Client khi hệ thống hỗ trợ, nhưng **không được nhầm với RFC 7009 revocation hoặc RFC 7662 introspection**. Không phải Client nào cũng hỗ trợ mọi cơ chế logout, và một callback logout được gửi không đồng nghĩa access token cũ đã bị AS đánh dấu inactive.

Ví dụ một BFF có cookie session riêng. AS revoke grant và access token, nhưng cookie BFF vẫn còn: BFF phải xử lý trạng thái session và không cho Client tiếp tục mượn một credential khác chưa bị quản lý. Ngược lại, chỉ xóa cookie BFF nhưng giữ refresh token trong kho khác cũng có thể chưa đạt mục tiêu bảo mật.

**Cần một ma trận “credential nào bị ngắt ở tầng nào”**, không dùng một thao tác `logout()` như lời bảo đảm toàn hệ thống.

## 22. Giữ phiên hiện tại hay buộc đăng nhập lại tất cả?

Hai chính sách phổ biến:

### Chính sách A — giữ phiên hiện tại sau khi đổi mật khẩu

Người dùng đã xác thực lại mạnh ở phiên hiện tại và đổi mật khẩu thành công. Hệ thống có thể cấp một **phiên/token mới gắn security epoch mới** cho thiết bị hiện tại, đồng thời vô hiệu hóa các phiên khác.

Điều kiện: phải **phân biệt đúng session ID/device ID và chứng cứ xác thực lại**, ngăn refresh token cũ mạo danh “phiên hiện tại”; token mới chỉ được cấp **sau commit** trạng thái bảo mật và kiểm tra các ràng buộc mới.

### Chính sách B — kết thúc mọi phiên, kể cả phiên đang đổi mật khẩu

Sau thay đổi, tất cả session/grant user-bound cũ bị vô hiệu hóa và người dùng buộc đăng nhập lại bằng credential mới. Cách này có thể phù hợp khi **password reset do nghi ngờ chiếm đoạt**, nhưng ảnh hưởng trải nghiệm và các tích hợp đang hoạt động.

**Không có một hành vi bắt buộc chung** cho mọi ứng dụng OAuth. Cần quyết định dựa trên risk policy, thông báo rõ với người dùng và kiểm thử mọi Client liên quan.

Một lựa chọn nguy hiểm là giữ phiên hiện tại **chỉ dựa trên cookie ID** mà không kiểm tra phiên đó có thể đã bị đánh cắp. Đối với sự kiện rủi ro cao, có thể cần xác thực lại bằng yếu tố mạnh và vô hiệu hóa mọi session.

## 23. Multi-tenant, nhiều issuer và ứng dụng bên thứ ba

Trong hệ thống nhiều tenant hoặc nhiều AS/IdP:

1. **User ID không đủ làm định danh toàn cục.** `sub=user-123` từ issuer A có thể là người khác với `sub=user-123` từ issuer B.
2. Security event phải mang **issuer/trust domain và tenant đáng tin cậy**; AS phải ánh xạ subject đúng.
3. Không gửi raw token tới mọi introspection endpoint để tìm nơi sở hữu token.
4. Khi mật khẩu đổi ở **IdP A**, không tự giả định AS B có quan hệ federated và đã thu hồi token của mình.
5. Nếu một ứng dụng bên thứ ba giữ **delegated grant** lâu dài, chính sách phải nói rõ sự kiện credential change có ảnh hưởng grant đó không; không thể suy ra từ tên Client.
6. **MFA factor, passkey, API key hoặc token của service principal** có vòng đời khác mật khẩu; cần chính sách compromise response riêng khi mục tiêu là chặn toàn bộ tài khoản.

Một hệ thống có liên kết tài khoản với các đối tác có thể phải **gửi sự kiện bảo mật đáng tin cậy** hoặc yêu cầu revoke ở AS tương ứng. Cần contract, identity mapping và xác nhận kết quả; **không được phát một message không xác thực mang `sub` rồi coi như mọi nơi đã ngắt phiên**.

## 24. Ví dụ mô hình SQL cho security epoch và grant

Ví dụ **schema nội bộ minh họa**, không phải cấu trúc chuẩn OAuth. Opaque token có thể được lưu dưới **digest/HMAC**, không cần lưu raw bearer token:

```sql
CREATE TABLE subject_security (
  issuer_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  security_epoch BIGINT NOT NULL,
  credential_changed_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (issuer_id, subject_id)
);

CREATE TABLE oauth_grants (
  grant_id TEXT PRIMARY KEY,
  issuer_id TEXT NOT NULL,
  subject_id TEXT,
  client_id TEXT NOT NULL,
  grant_security_epoch BIGINT,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE opaque_access_tokens (
  token_digest BYTEA PRIMARY KEY,
  grant_id TEXT NOT NULL,
  token_security_epoch BIGINT,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE oauth_security_outbox (
  event_id TEXT PRIMARY KEY,
  issuer_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  security_epoch BIGINT NOT NULL,
  published_at TIMESTAMPTZ
);
```

Mô hình thật cần giải quyết **tenant, indexes, khóa ngoại, refresh token families, grant/client relationships, transaction và retention**. Không dùng `token_digest` giống nhau cho nhiều issuer hoặc loại token nếu không có domain separation và uniqueness bảo đảm.

Một transaction minh họa cho chính sách **vô hiệu hóa mọi grant user-bound trước epoch mới**:

```sql
BEGIN;

-- Chỉ chạy sau khi security event đã được xác thực/ủy quyền.
UPDATE subject_security
SET security_epoch = security_epoch + 1,
    credential_changed_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer_id
  AND subject_id = :subject_id
RETURNING security_epoch;

-- Lấy đúng epoch mới từ câu UPDATE ở trên bằng ứng dụng/transaction.
UPDATE oauth_grants
SET revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer_id
  AND subject_id = :subject_id
  AND revoked_at IS NULL;

INSERT INTO oauth_security_outbox (
  event_id, issuer_id, subject_id, event_type, security_epoch
) VALUES (
  :event_id, :issuer_id, :subject_id,
  'identity.password_changed', :new_epoch
);

COMMIT;
```

**Đây là mã minh họa**, chưa có password verifier update và xử lý mọi failure. Trong triển khai thật, thay đổi password verifier, security epoch và tác động grant cần liên kết bằng **transaction hoặc cơ chế phân tán có bảo đảm được thiết kế**. Nếu password verifier nằm tại IdP khác AS, không thể sao chép nguyên khối transaction trên để tuyên bố đã có tính nguyên tử xuyên hệ thống.

**Quan trọng:** Không cấp quyền chỉ vì transaction đã ghi outbox. Introspection phải kiểm tra grant/epoch **trên nguồn trạng thái mới** và RS phải tuân thủ cache policy.

## 25. Mã giả AS: quyết định `active` với epoch mới

Đây là giả mã JavaScript mô tả việc AS dùng dữ liệu tin cậy để xác định một opaque token user-bound có còn active không:

```javascript
async function introspectUserBoundAccessToken(rawToken, caller, ctx) {
  if (!ctx.isAuthorizedIntrospectionCaller(caller)) {
    throw new Error("introspection_caller_unauthorized");
  }

  // Đọc bằng digest/HMAC; không cần lưu bearer token thô.
  const token = await ctx.lookupOpaqueAccessToken(rawToken);
  if (!token) return { active: false };
  if (token.revokedAt || ctx.now() >= token.expiresAt) {
    return { active: false };
  }

  const grant = await ctx.readAuthoritativeGrant(token.grantId);
  if (!grant || grant.revokedAt || !grant.clientEnabled) {
    return { active: false };
  }

  if (grant.subjectId !== null) {
    const security = await ctx.readAuthoritativeSubjectSecurity({
      issuerId: grant.issuerId,
      subjectId: grant.subjectId
    });
    if (!security ||
        token.securityEpoch !== security.securityEpoch) {
      return { active: false };
    }
  }

  // Ngoài epoch, AS còn kiểm tra grant, type, expiry,
  // caller policy, sender constraints và metadata được phép lộ.
  return ctx.buildAllowedIntrospectionResponse(token, grant, caller);
}
```

**Không để `readAuthoritativeSubjectSecurity` trả state cũ vô hạn** từ replica rồi kết luận `active:true`. Với giao dịch đồng thời, việc kiểm tra token, grant và epoch cần **hợp đồng nhất quán** đủ để không tiếp tục cấp quyền sau điểm thu hồi đã cam kết.

**Không coi `subjectId === null` tự động là token dịch vụ hợp lệ**. Ví dụ này chỉ bỏ qua epoch user trong nhánh đó; các điều kiện Client Credentials, grant, audience, scope, thời hạn và chính sách AS vẫn phải được kiểm tra.

Đối với RS, **không cần nhận epoch thô** nếu AS đã đánh giá và trả `active:false`. RS tập trung vào xác thực nguồn introspection, audience, scope, hạn dùng, quyền trên tài nguyên và quản lý cache.

## 26. Lỗi và khả năng chịu lỗi sau đổi mật khẩu

| Tình huống | Rủi ro | Xử lý phù hợp |
| --- | --- | --- |
| Update mật khẩu thành công, revoke grant thất bại | Người dùng nghĩ đã ngắt phiên nhưng token vẫn còn | Không hứa đã chặn; retry/reconcile có kiểm soát, giám sát sự cố |
| Event publish lỗi sau commit | RS không nhận invalidation | Transactional outbox + retry; TTL trần vẫn áp dụng |
| AS replica chậm | Introspection có thể thấy epoch/grant cũ | Consistency/read policy phù hợp, cảnh báo lag |
| RS cache còn `active:true` | Token cũ vẫn được sử dụng trong TTL | TTL ngắn/invalidation theo ngân sách thu hồi |
| AS introspection timeout | Không xác minh được token | Không cấp quyền nếu cache không hợp lệ; lỗi dịch vụ phù hợp |
| Secret manager/DB AS lỗi | AS không đọc được dữ liệu có thẩm quyền | Không tự trả `active:true` |
| Hai password changes đồng thời | Epoch hoặc grant state bị ghi đè | Transaction/optimistic locking, version monotonic |
| Refresh request chạy cùng password change | Token mới được cấp từ refresh grant cũ | Kiểm tra epoch và grant nguyên tử trước commit |
| Client không nhận được logout event | Session phía Client còn giao diện đăng nhập | RS/AS vẫn chặn token theo policy; Client xử lý session khi biết trạng thái mới |
| User đổi mật khẩu nhưng vẫn còn API key | Đường truy cập khác tồn tại | Policy/runbook cho API key và credential ngoài OAuth |

**Fail closed** nghĩa là không xử lý một yêu cầu được bảo vệ khi không thể chứng minh credential đủ điều kiện. Nhưng fail closed **không đồng nghĩa mọi lỗi hạ tầng đều phải trả `401 invalid_token`**: RS có thể trả `503 Service Unavailable` để Client không tưởng rằng người dùng chắc chắn cần đăng nhập lại.

Ví dụ lỗi RS khi token bị AS xác nhận inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Không gửi thông báo “token bị thu hồi vì người dùng X đổi mật khẩu lúc Y” cho người gọi không được phép: việc này có thể làm lộ thông tin tài khoản hoặc sự kiện an ninh.

## 27. Quan sát và đo lường mức độ thực thi thu hồi

Một dashboard đếm `password_change_success_total` chưa đủ chứng minh chính sách an toàn. Cần đo tới **điểm RS ngừng chấp nhận token**:

| Metric / audit gợi ý | Mục tiêu |
| --- | --- |
| `password_change_commits_total` | Số sự kiện đổi mật khẩu thành công |
| `password_reset_commits_total` | Số lần reset/khôi phục credential đã được xác thực |
| `security_epoch_updates_total` | Số thay đổi phiên bản bảo mật có thẩm quyền |
| `grant_revocations_by_security_event_total` | Phạm vi grant bị thu hồi theo policy |
| `refresh_token_reuse_detected_total` | Phát hiện refresh token đã consumed/revoked được thử lại |
| `outbox_backlog` và `event_delivery_lag_ms` | Sự kiện bảo mật/invalidation bị trễ |
| `as_revocation_visibility_lag_ms` | Trễ AS replica quan sát epoch/grant mới |
| `rs_cache_positive_ttl_seconds` | Giới hạn và phân bố TTL cache dương |
| `revocation_commit_to_enforced_ms` | Trễ từ commit tới lúc RS thực sự từ chối |
| `introspection_error_rate` | Lỗi mạng, AS/credential/schema thay vì token inactive |
| `post_password_change_access_accepts_total` (test/monitor bảo vệ) | Phát hiện token cũ được nhận sau security event ngoài ngân sách |

Các tên metric chỉ là **ví dụ**, không phải chuẩn OAuth. Không đưa mật khẩu, reset code, bearer token, refresh token, token digest hoặc `sub` làm nhãn metric cardinality cao. Dùng request ID và các định danh nội bộ được bảo vệ theo quy trình audit.

### Đo thời gian từ commit tới enforcement

Trong kiểm thử:

1. Cấp token `T1` từ trước password change và xác minh nó dùng được ở các RS được chọn.
2. Ghi thời điểm AS/IdP đã **commit** security event theo hợp đồng.
3. Liên tục thử token T1 ở **mọi RS instance/zone**, ghi thời điểm cuối cùng còn được chấp nhận và khi từ chối ổn định.
4. Kiểm tra đồng thời AS introspection, cache hit, event delivery, replica lag và clock offset.
5. Báo cáo worst case/p95/p99 phù hợp và các giả định vận hành.

**Không lấy HTTP 200 của endpoint đổi mật khẩu làm thời điểm RS chắc chắn chặn**. Nếu đồng hồ AS/RS lệch nhau, khi tính độ trễ cần đồng bộ thời gian hoặc dùng tác nhân kiểm thử có thời gian đo đủ tin cậy.

## 28. Checklist kiểm thử chức năng và bảo mật

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Đổi mật khẩu thành công theo chính sách revoke all | Grant/refresh/session liên quan và access token cũ bị vô hiệu hóa theo hợp đồng |
| Đổi mật khẩu thất bại do sai mật khẩu cũ | Không tự kích hoạt thu hồi hàng loạt |
| Password reset qua recovery đã xác minh | Áp dụng chính sách rủi ro cao được định nghĩa |
| Kẻ tấn công giả sự kiện `password.changed` | AS không tin event không được xác thực/ủy quyền |
| Chỉ revoke refresh token | Test xác nhận access token cũ có bị chặn theo policy hay chưa |
| Refresh token cũ dùng sau password change | AS trả `invalid_grant` nếu grant/family/epoch đã vô hiệu |
| Hai request refresh đồng thời với password change | Không cấp token vượt qua security epoch mới bằng trạng thái cũ |
| Token cấp sau xác thực lại | Có epoch mới, đúng grant/scope/audience và hoạt động theo policy |
| Access token cũ introspect sau commit | Trả `active:false` khi AS nhìn thấy trạng thái mới |
| RS có cache `active:true` trước revoke | Không cho phép vượt ngân sách stale đã phê duyệt |
| RS offline lúc event invalidation | Hết TTL thì không tiếp tục dùng snapshot cũ |
| Event gửi hai lần hoặc sai thứ tự | Consumer idempotent, không đưa epoch quay về giá trị cũ |
| Event publish lỗi sau commit | Outbox/retry hoặc reconciliation không làm mất revocation |
| AS read replica bị trễ | Giới hạn stale được thực thi; vượt ngưỡng phải cảnh báo/xử lý |
| Introspection AS timeout, cache đã hết hạn | RS fail closed, không trả `active:true` giả |
| Đổi mật khẩu user A, token user B | Không vô tình revoke người không liên quan |
| Hai issuer có cùng `sub` | Không trộn epoch/subject giữa issuer và tenant |
| Token `client_credentials` độc lập | Không bị revoke vì password change không liên quan |
| API key hoặc session BFF còn sống | Chính sách riêng chặn đường truy cập nếu yêu cầu “log out all” |
| Đúng scope nhưng sai audience | RS từ chối token, kể cả khi chưa bị revoke |
| Token đúng audience/scope nhưng không có quyền bản ghi | RS từ chối theo chính sách đối tượng |
| Token user-bound trước epoch mới, `exp` còn tương lai | AS vẫn trả inactive nếu policy epoch áp dụng |
| Password change lặp hoặc retry request | Không tăng epoch bất thường hoặc mất trạng thái; idempotency có kiểm soát |
| Bị từ chối vì token inactive | Client không nhận thông tin mật khẩu/sự kiện nội bộ không cần thiết |
| Log, audit và tracing | Không chứa password, recovery code, raw access/refresh token |

Nên kết hợp **unit test** cho security epoch và scope policy, **integration test** với AS/token store thật, **test phân tán** cho cache/replication/outbox, và **end-to-end test** từ Client → RS → AS sau password change.

**Một test “đổi mật khẩu xong rồi login lại thành công” chưa chứng minh token cũ đã bị chặn.** Bằng chứng quan trọng nằm ở request còn dùng **token từ trước sự kiện** trên các RS khác nhau.

## 29. Tình huống thực tế: nền tảng đơn hàng có ứng dụng web và mobile

Giả sử người dùng `user-123` có:

- Client **`orders-web`** với access token `A1` và refresh token `R1`;
- Client **`orders-mobile`** với access token `A2` và refresh token `R2`;
- Một **background report-worker** dùng `client_credentials` riêng;
- **orders-api** với introspection cache dương 8 giây;
- AS có hai replica, độ trễ đọc trạng thái revocation tối đa được thiết kế 1 giây.

Người dùng nhấn **“Đổi mật khẩu và đăng xuất các thiết bị khác”**.

### Chính sách được chọn cho ví dụ

1. Yêu cầu xác thực lại bằng bằng chứng phù hợp trước khi đổi mật khẩu.
2. Commit credential mới, tăng `security_epoch` của `user-123` và revoke các grant user-bound cũ.
3. Cho phép tạo **phiên web mới** sau xác thực lại; session/token mới mang epoch mới.
4. `A1`, `A2`, `R1`, `R2` cũ đều bị vô hiệu theo trạng thái AS.
5. **Report-worker** không bị thu hồi chỉ vì người dùng đổi mật khẩu, vì nó không thuộc grant user-bound đó.
6. AS đẩy event invalidation; RS vẫn có TTL trần và cách xử lý cache miss.
7. Mục tiêu chặn token cũ ở mọi RS được xác định và đo; không hứa “ngay lập tức” nếu kiến trúc vẫn cho phép 8 giây cache.

### Đối chiếu yêu cầu

| Request sau password change | Kết quả mong đợi |
| --- | --- |
| Web dùng `R1` để refresh | Bị từ chối nếu grant đã revoke |
| Mobile dùng `R2` để refresh | Bị từ chối |
| Mobile dùng `A2` còn `exp` ở tương lai | Bị RS từ chối sau khi AS/RS quan sát trạng thái mới, trong SLO |
| Web dùng access token mới `A3` sau reauthentication | Được tiếp tục nếu đúng audience/scope/quyền |
| Report-worker dùng token service của chính nó | Không bị ảnh hưởng, trừ chính sách an ninh riêng |
| Token cũ của user khác cùng tenant | Không bị ảnh hưởng |

### Nếu thiết bị mobile còn dùng được `A2` sau 30 giây

Không chỉ hỏi “AS có revoke chưa?” mà cần kiểm tra:

- RS có cache TTL thực sự 8 giây không, hay tự gia hạn khi AS timeout?
- AS-2 có đọc replica cũ hoặc quên so `security_epoch`?
- Event invalidation có bị mất không?
- Metadata cache có bị trộn giữa issuer, RS hoặc token khác không?
- Mobile có **một credential khác** vẫn còn active (API key, session, token được cấp lại)?
- Timestamps và clock health có đáng tin để kết luận 30 giây không?

**Khắc phục đúng tầng** quan trọng hơn việc tăng mật khẩu phức tạp hoặc đơn giản rút ngắn `expires_in` khi logic AS/RS còn sai.

## 30. Những hiểu lầm thường gặp

1. **“Đổi mật khẩu thì OAuth tự thu hồi mọi access token.”** Không có quy tắc chung; phải có policy và thực thi.
2. **“Revoke refresh token là đủ để chặn mọi request đang dùng access token.”** Không, access token cũ có thể còn active.
3. **“Opaque token luôn bị chặn tức thì khi AS đổi trạng thái.”** Không nếu RS cache/AS replica còn stale.
4. **“Token có `exp` ở tương lai thì dù user đổi mật khẩu vẫn phải active.”** Không: AS có thể vô hiệu token trước hạn theo policy.
5. **“RFC 7009 revocation endpoint là notification tự động cho RS.”** Không; nó định nghĩa yêu cầu thu hồi token tới AS.
6. **“`active:false` luôn nghĩa mật khẩu đổi.”** Không; có nhiều lý do và AS có thể cố ý không tiết lộ.
7. **“Chỉ cần xóa cookie browser là đăng xuất mọi thiết bị.”** Không; refresh token và session ở Client khác có thể tồn tại.
8. **“OIDC logout luôn thu hồi mọi OAuth access token.”** Không mặc nhiên; cần cơ chế liên kết rõ.
9. **“Security epoch từ JWT claim tự thu hồi JWT cũ.”** Không nếu RS không kiểm tra state hiện hành.
10. **“Mọi token `client_credentials` đều thuộc user vừa đổi mật khẩu.”** Không; phải xác định đúng principal và grant.
11. **“Một event `password_changed` chưa xác thực vẫn nên xử lý cho an toàn.”** Sai: có thể tạo DoS và lộ dữ liệu.
12. **“Có event invalidation thì có thể cache `active:true` vô hạn.”** Không; event có thể mất hoặc chậm.
13. **“Sau đổi mật khẩu, chỉ cần kiểm tra `scope` và `aud`.”** Không: trạng thái active/epoch/grant vẫn quan trọng.
14. **“Đổi password tại IdP đồng nghĩa mọi AS liên kết đã cập nhật.”** Không khi hệ thống federated không có bảo đảm propagation.
15. **“HTTP 200 của password change chứng minh mọi RS đã ngừng truy cập.”** Không; cần đo enforcement end-to-end.

## 31. Câu hỏi tự kiểm tra

1. Vì sao đổi mật khẩu không tự động làm OAuth access token mất hiệu lực theo một quy tắc chuẩn chung?
2. Nêu sự khác nhau giữa password change, password reset và xử lý account compromise.
3. Phân biệt access token, refresh token, OAuth grant và session cookie khi thực hiện “đăng xuất tất cả thiết bị”.
4. Nếu chỉ thu hồi refresh token, access token đã cấp có thể còn được dùng đến khi nào?
5. Security epoch giúp vô hiệu hóa token cũ như thế nào mà không cập nhật từng token record?
6. Tại sao timestamp `password_changed_at` có thể kém an toàn hơn version nếu có concurrency/clock skew?
7. Làm sao ngăn refresh request đang chạy cấp token mới từ grant cũ sau khi password change commit?
8. Transactional outbox giải quyết những lỗi gì khi phát event thu hồi?
9. RFC 7009 và RFC 7662 phục vụ hai công việc khác nhau thế nào?
10. Nếu introspection trả `active:false`, RS có được dùng scope/exp cũ từ cache để cho phép không?
11. Vì sao RS cache dương có thể khiến token cũ còn được chấp nhận sau password change?
12. Khi AS và IdP ở hai hệ thống độc lập, cần thêm cơ chế gì để đảm bảo propagation đáng tin?
13. Token `client_credentials` nào nên/không nên chịu tác động khi người dùng đổi mật khẩu?
14. Thế nào là SLO thu hồi end-to-end, và cần đo những thời điểm nào?
15. Vì sao OIDC logout, xóa cookie và OAuth token revocation không thể dùng thay nhau?
16. Trong mô hình multi-issuer, vì sao không thể chỉ dùng `sub` làm khóa revoke toàn hệ thống?
17. Nếu AS timeout và RS cache đã hết hạn, tại sao không nên “tạm cho qua”?
18. Với tình huống web/mobile/report-worker, hãy thiết kế ma trận token nào bị chặn và token nào được giữ.

**Ghi nhớ:** **Thu hồi khi đổi mật khẩu là chính sách an ninh được thiết kế trên OAuth 2.0, không phải tác dụng tự động bắt buộc của thao tác cập nhật mật khẩu.** Hãy phân biệt **access token, refresh token, grant, session và credential của Client**; chặn các token user-bound cũ theo **security epoch hoặc trạng thái grant/token có thẩm quyền**, xử lý race với refresh bằng transaction/consistency và lan truyền invalidation an toàn. Với **opaque access token**, RS thường dùng **introspection RFC 7662** để nhận `active`, nhưng vẫn phải kiểm tra issuer, audience, scope, expiration và quyền dữ liệu, đồng thời quản lý **cache TTL, replica lag, outage và độ trễ thu hồi end-to-end**. **Mục tiêu không phải “đã đổi mật khẩu”, mà là “mọi đường truy cập phải bị chặn đúng phạm vi và đúng thời hạn đã cam kết”.**
