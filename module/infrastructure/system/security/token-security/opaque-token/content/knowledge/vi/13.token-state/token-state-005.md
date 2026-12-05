# Trạng thái suspended trong vòng đời opaque access token

**Suspended** (tạm đình chỉ) là trạng thái hoặc điều kiện **do hệ thống triển khai tự định nghĩa** để tạm thời ngừng chấp nhận một access token, dù token đó chưa hết hạn. Khác với **revoked** (đã thu hồi, thông thường không khôi phục), trạng thái suspended có thể được **gỡ bỏ có kiểm soát** nếu chính sách an ninh cho phép. Tuy nhiên, việc gỡ đình chỉ không có nghĩa token tự động hợp lệ trở lại: thời hạn, quyền, chủ thể và các điều kiện khác vẫn phải được kiểm tra.

**Điều quan trọng:** OAuth 2.0 **không định nghĩa một trạng thái token chuẩn có tên `suspended`**. Trong **Token Introspection (RFC 7662)**, Resource Server (RS) nhận thuộc tính `active` để biết token có đang được Authorization Server (AS) công nhận hay không. Nếu chính sách AS xác định token đang suspended và **không được sử dụng**, phản hồi thích hợp cho RS thông thường là **`{"active": false}`**, chứ không yêu cầu RS hiểu một trạng thái `suspended` riêng.

Bài thuộc chương **Token state** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: tìm hiểu cách mô hình hóa trạng thái suspended đối với **opaque access token**, phân biệt với hết hạn/thu hồi, liên hệ scope và audience, xử lý introspection, caching, tính nhất quán và khả năng chịu lỗi để không vô tình cấp quyền khi token đang bị đình chỉ.

## 1. Khi nào cần tạm đình chỉ token?

Trạng thái suspended hữu ích khi cần **ngăn truy cập trong một khoảng thời gian hoặc cho đến khi có quyết định khác**, nhưng chưa muốn coi quyết định này là thu hồi vĩnh viễn:

| Tình huống | Đối tượng bị ảnh hưởng | Chính sách có thể áp dụng |
| --- | --- | --- |
| Phát hiện hành vi đăng nhập hoặc gọi API bất thường | Một access token hoặc một phiên | Tạm đình chỉ token/phiên để điều tra |
| Khóa tạm thời một tài khoản sau kiểm tra rủi ro | Tất cả token liên quan đến người dùng | Áp dụng chính sách chủ thể ở AS, không chỉ đổi một token |
| Khách hàng/tổ chức bị tạm dừng dịch vụ | Token thuộc tenant hoặc quyền truy cập tenant đó | Chặn quyền theo tenant tại AS/RS |
| Client OAuth bị nghi lộ credential | Token và quyền xin token mới của client | Tạm khóa client, token endpoint, refresh và access token theo chính sách |
| Chờ phê duyệt bổ sung cho thao tác nhạy cảm | Nhóm token hoặc một tác vụ cụ thể | Có thể cần đình chỉ quyền/token, hoặc chỉ chặn thao tác nghiệp vụ |
| Bảo trì hay sự cố hệ thống xác minh | Không nhất thiết là trạng thái của token | **Không** tự gắn nhãn suspended cho mọi token chỉ vì AS đang lỗi |

Không phải trường hợp nào cũng cần một cột `token.state = suspended`. Nếu muốn vô hiệu hóa mọi token của một user hoặc tenant, mô hình **chính sách cấp tài nguyên/chủ thể** có thể tốt hơn việc cập nhật hàng triệu bản ghi token. Điều quan trọng là AS/RS thống nhất **hiệu lực thực tế** của token tại thời điểm kiểm tra.

### Phân biệt đình chỉ token và đình chỉ quyền nghiệp vụ

Một token có scope `orders.read` được cấp cho `orders-api` vẫn có thể còn hoạt động, nhưng người dùng bị gỡ khỏi tenant. RS phải từ chối truy cập đơn hàng của tenant đó **dù token chưa bị suspended**. Ngược lại, nếu AS đình chỉ toàn bộ token vì sự cố bảo mật, RS phải ngừng chấp nhận token cho **mọi thao tác thuộc phạm vi đình chỉ** ngay khi nhận được trạng thái mới.

Không dùng `scope` hay `audience` để biểu diễn suspended. Hai thuộc tính này trả lời “được làm gì” và “được dùng ở đâu”, còn suspended trả lời “**có được sử dụng trong thời điểm hiện tại không**”.

## 2. So sánh active, suspended, revoked và expired

| Trạng thái hoặc điều kiện | Ý nghĩa | Có thể tự trở lại hoạt động? | Kết quả introspection điển hình |
| --- | --- | --- | --- |
| **Active** | Token được AS công nhận, thỏa điều kiện hiệu lực hiện tại | Đang hoạt động | `active: true` nếu RS được phép introspect |
| **Suspended** | Hệ thống chủ động tạm chặn sử dụng token | **Có thể** sau hành động được ủy quyền, nếu còn hạn và vẫn hợp lệ | `active: false` |
| **Revoked** | Token bị thu hồi theo chính sách, thường mang tính kết thúc | **Không nên** phục hồi cùng token; xin/cấp token mới | `active: false` |
| **Expired** | Thời điểm hiện tại đã đạt hoặc vượt `expires_at` | **Không**; phải xin/cấp token mới | `active: false` |
| **Unknown/invalid** | Không nhận diện token hoặc token không hợp lệ | Không có trạng thái hợp lệ để khôi phục | `active: false` nếu request introspection được phép xử lý |
| **AS unavailable** | Không xác minh được vì lỗi hạ tầng | Không thể kết luận về trạng thái token | **Không có phản hồi introspection đáng tin cậy** |

Trạng thái **expired** có thể là một điều kiện **suy ra từ thời gian**, không nhất thiết là giá trị vật lý trong database. Token cũng có thể **vừa suspended vừa expired**, hoặc đã revoked trước khi hết hạn. Thay vì cố ép mọi khía cạnh vào một enum duy nhất, hệ thống nên định nghĩa thứ tự và quy tắc đánh giá rõ ràng.

Ví dụ: token `T1` hết hạn lúc 14:00 và được suspended lúc 13:30. Tới 14:05, dù người quản trị gỡ đình chỉ, `T1` **vẫn hết hạn**. Hành động resume không được tự gia hạn `expires_at`.

## 3. Mô hình trạng thái và các chuyển tiếp được phép

Một mô hình đơn giản cho **trạng thái quản trị của một token**:

```mermaid
stateDiagram-v2
    [*] --> Active: Phát hành hợp lệ
    Active --> Suspended: Đình chỉ có thẩm quyền
    Suspended --> Active: Gỡ đình chỉ + tái kiểm tra điều kiện
    Active --> Revoked: Thu hồi
    Suspended --> Revoked: Thu hồi
    Active --> Expired: Đến hạn
    Suspended --> Expired: Đến hạn
    Revoked --> [*]
    Expired --> [*]
```

Sơ đồ thể hiện cách **hiểu logic**, không bắt buộc database phải ghi giá trị `Expired` theo sự kiện thời gian. Trong mô hình mạnh hơn, `expires_at` là một ràng buộc luôn được kiểm tra bên ngoài trạng thái quản trị; cả token ở trạng thái `Active` cũng mất hiệu lực khi đã hết hạn.

Một số invariant nên đặt thành yêu cầu triển khai:

1. **Không có đường `revoked → active`** cho cùng bearer secret; sau revocation, nên phát hành token mới khi được phép.
2. **Không có đường `expired → active`** chỉ bằng thay trạng thái; `exp`/thời hạn vẫn có hiệu lực.
3. **`suspended → active` chỉ khi đủ điều kiện**: đúng thẩm quyền phê duyệt, chưa hết hạn, chưa revoked, client/subject/consent/scope/audience vẫn hợp lệ.
4. **Gỡ đình chỉ không nới scope hoặc audience**, không gia hạn TTL và không tự hợp thức hóa refresh token.
5. **Mọi chuyển trạng thái phải được ghi bền vững, chống race condition và có dấu vết audit**, đặc biệt trong hệ thống nhiều instance.

Trên hệ thống rủi ro cao, có thể chọn **không resume cùng token raw** dù nghiệp vụ gọi là “gỡ đình chỉ”: thay vào đó, thu hồi token cũ và yêu cầu client hoàn thành xác thực/ủy quyền để nhận token mới. Đây là lựa chọn bảo mật hợp lý khi token có nguy cơ đã bị đánh cắp.

## 4. Thiết kế dữ liệu: trạng thái lưu trữ và trạng thái hiệu lực

Ví dụ mô hình nội bộ mà AS có thể quản lý cho một opaque access token:

```json
{
  "token_lookup_key": "hmac_lookup_example",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T09:00:00Z",
  "expires_at": "2026-12-05T09:15:00Z",
  "administrative_state": "suspended",
  "suspended_at": "2026-12-05T09:03:00Z",
  "suspension_reason_code": "risk_review",
  "revoked_at": null,
  "state_version": 8
}
```

Các giá trị chỉ minh họa. `token_lookup_key` là định danh tra cứu **không phải raw bearer token**; khóa HMAC phải được bảo vệ. Mã lý do đình chỉ là dữ liệu **nội bộ**, không bắt buộc phải công bố trong introspection response.

| Trường | Công dụng | Lưu ý thiết kế |
| --- | --- | --- |
| `token_lookup_key` | Định danh một token không cần lưu raw secret | Chống lộ credential trong database/log |
| `administrative_state` | Active/suspended/revoked theo trạng thái quản trị | Không thay thế kiểm tra thời hạn |
| `suspended_at`, `suspension_reason_code` | Audit lý do và thời điểm đình chỉ | Phân quyền xem; không lộ lý do nhạy cảm |
| `revoked_at` | Dấu vết thu hồi không thể đảo ngược theo policy | Không reset để hồi sinh token cũ |
| `expires_at` | Thời điểm token hết hiệu lực | Không gia hạn khi resume |
| `state_version` | Chống cập nhật ghi đè khi nhiều lệnh cùng lúc | Dùng optimistic locking/CAS hoặc giao dịch tương đương |
| `client_id`, `subject`, `audiences`, `scopes` | Các ràng buộc cấp quyền ban đầu | Không tăng quyền bằng lệnh resume |

**Phân biệt hai cấp độ trạng thái:**

- **Trạng thái token trực tiếp**: bản ghi T1 có `administrative_state=suspended`.
- **Trạng thái hiệu lực suy ra**: bản ghi T1 vẫn active nhưng **user, client, session hoặc tenant** bị suspended; vì vậy T1 không còn được công nhận để truy cập theo chính sách.

Nếu chỉ kiểm tra cột `administrative_state` mà quên khóa client/user/tenant, AS có thể trả `active: true` cho token của một tài khoản đang bị đình chỉ. Quy tắc tính `effective_active` phải bao gồm **tất cả điều kiện đình chỉ** áp dụng, không chỉ enum trên bản ghi token.

## 5. Tính `active` khi introspect token suspended

RS thường sử dụng **OAuth 2.0 Token Introspection (RFC 7662)** để xác minh opaque token. Request minh họa từ RS tới AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_T1&token_type_hint=access_token
```

`Basic` chỉ minh họa vị trí cơ chế xác thực RS; credential ở ví dụ không sử dụng được. AS phải bảo vệ endpoint bằng TLS, xác thực và phân quyền caller theo chính sách. `token_type_hint` chỉ là gợi ý, không được dùng như bằng chứng token hợp lệ.

Giả sử T1 được AS phát hành cho `orders-api` nhưng đang suspended. Kết quả introspection nên không công nhận hiệu lực:

```json
{
  "active": false
}
```

Khi đã được gỡ đình chỉ hợp lệ **và** token vẫn còn hạn, không bị thu hồi, không vi phạm chính sách nào, AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1924992000
}
```

Các giá trị chỉ minh họa. Theo RFC 7662, **`active` là trường cốt lõi**, còn `aud`, `scope`, `exp` và các trường khác tùy hợp đồng AS–RS. RS phải có đủ thông tin tin cậy để kiểm tra audience, scope và ràng buộc cần thiết; `active: true` một mình **không cho phép đọc tất cả dữ liệu**.

### Có nên trả `suspended: true` trong introspection?

OAuth 2.0 **không định nghĩa trường chuẩn `suspended`**. AS có thể hỗ trợ các trường mở rộng theo hợp đồng riêng với RS, nhưng phải kiểm soát lộ thông tin và không được khiến RS bỏ qua `active: false`.

Thông thường, **`{"active": false}` là đủ** để RS từ chối token mà không tiết lộ token bị thu hồi, hết hạn, bị đình chỉ hay không tồn tại. Lý do nội bộ có thể được ghi vào audit có phân quyền thay vì trả cho caller không cần biết. Một bên introspect không có quyền cũng không được dùng endpoint để dò tình trạng token của người khác.

## 6. Quy tắc đánh giá hiệu lực tại AS

Ví dụ mã giả Python kiểm tra một opaque token sau khi tra bản ghi bằng fingerprint và xác thực quyền caller introspection:

```python
from datetime import datetime, timezone


def effective_active(token, principal_policy, now: datetime) -> bool:
    # token đã được lấy từ kho tin cậy; now là UTC aware datetime.
    if token is None:
        return False
    if token.revoked_at is not None:
        return False
    if now >= token.expires_at:
        return False
    if token.administrative_state != "active":
        return False
    if not principal_policy.client_enabled(token.client_id):
        return False
    if not principal_policy.subject_enabled(token.subject):
        return False
    if not principal_policy.grant_still_allowed(token):
        return False
    return True


def introspection_payload(token, principal_policy):
    now = datetime.now(timezone.utc)
    if not effective_active(token, principal_policy, now):
        return {"active": False}

    return {
        "active": True,
        "client_id": token.client_id,
        "sub": token.subject,
        "aud": token.audiences,
        "scope": " ".join(token.scopes),
        "exp": int(token.expires_at.timestamp()),
    }
```

Đây là **mã minh họa ý tưởng**, không phải thư viện xác minh hoàn chỉnh: chưa thể hiện xác thực caller, giới hạn metadata theo RS, token binding, tenant/session suspension, cache, xử lý lỗi database hoặc kiểm tra kiểu dữ liệu. Triển khai thực tế phải định nghĩa các chính sách cần thiết cho từng grant; ví dụ với **Client Credentials**, `subject` có thể không phải một người dùng và không nên mặc định tra trạng thái tài khoản người dùng.

**Không nhầm lỗi truy vấn chính sách với kết quả `False`**: khi database/AS phụ thuộc bị lỗi và không thể đưa ra quyết định, endpoint phải xử lý lỗi hạ tầng an toàn, không tùy tiện giả `active: true`. Việc có nên trả `active: false` khi policy thiếu dữ liệu cũng cần hợp đồng cụ thể; audit phải phân biệt “token bị chặn theo chính sách” với “chưa xác minh được vì outage”.

## 7. Quy trình đình chỉ và gỡ đình chỉ an toàn

Các API quản trị như `POST /admin/tokens/{id}/suspend` và `POST /admin/tokens/{id}/resume` nếu được triển khai **không phải OAuth endpoint chuẩn**. Chúng là API nội bộ phải xác thực mạnh, phân quyền theo vai trò, có lý do nghiệp vụ, kiểm soát audit và hạn chế truy cập.

### Đình chỉ token

1. Xác nhận người hoặc dịch vụ ra lệnh đình chỉ có quyền đối với token/chủ thể tương ứng.
2. Xác định **phạm vi đình chỉ**: một token, cả token family, user/session, client hay tenant; tránh đình chỉ quá hẹp trong khi tác nhân có thể tiếp tục xin token mới.
3. Ghi trạng thái suspended **bền vững và nguyên tử**, kèm lý do mã hóa theo taxonomy, người thực hiện, thời điểm, `state_version`.
4. Phát sự kiện thay đổi trạng thái/cache invalidation qua cơ chế đáng tin cậy, lý tưởng dùng transactional outbox để không mất sự kiện sau commit.
5. Giám sát hiệu lực: AS introspection trả `active: false`, RS ngừng chấp nhận sau độ trễ cache/invalidation được thiết kế.

### Gỡ đình chỉ token

1. Yêu cầu người có quyền phê duyệt và bằng chứng rằng nguyên nhân đình chỉ đã được giải quyết.
2. Đọc trạng thái mới nhất và kiểm tra token **chưa revoked**, **chưa expired**, client/subject/grant/consent còn hợp lệ.
3. Chỉ chuyển `suspended → active` khi các điều kiện được đáp ứng trong **một giao dịch/điều kiện CAS**, không ghi đè lệnh revoke xảy ra đồng thời.
4. Ghi audit lý do gỡ đình chỉ, người phê duyệt và phiên bản trạng thái.
5. Làm mới/invalidate cache cần thiết; nếu rủi ro token bị lộ, **không resume cùng raw token** mà yêu cầu cấp token mới.

Nếu cùng lúc có người gỡ đình chỉ và bộ phận bảo mật thu hồi token, **thu hồi phải thắng** theo policy. Không được cho phép một lệnh resume đến muộn hồi sinh token vừa bị thu hồi.

### Mã giả cập nhật có điều kiện

```sql
-- Chỉ minh họa ý tưởng CAS; kiểm tra quyền ở tầng quản trị trước khi chạy.
UPDATE token_state
SET administrative_state = 'suspended',
    suspended_at = CURRENT_TIMESTAMP,
    state_version = state_version + 1
WHERE token_id = :token_id
  AND administrative_state = 'active'
  AND revoked_at IS NULL
  AND state_version = :expected_version;

-- Thao tác resume chỉ được thực hiện sau khi kiểm tra lại toàn bộ policy.
UPDATE token_state
SET administrative_state = 'active',
    suspended_at = NULL,
    state_version = state_version + 1
WHERE token_id = :token_id
  AND administrative_state = 'suspended'
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND state_version = :expected_version;
```

Ví dụ SQL **không đủ cho production**: còn cần giao dịch chứa audit/outbox, kiểm tra subject/client/tenant/grant, cách xử lý `rows_affected=0`, giới hạn thẩm quyền và cách chống lost update. Đặc biệt, **không chỉ dựa vào điều kiện SQL của `expires_at`** mà bỏ kiểm tra phiên, consent, client hoặc chính sách tổ chức.

## 8. Khi suspended, refresh token và token mới phải được xử lý thế nào?

Đình chỉ access token T1 có thể **không tự làm vô hiệu refresh token R1**. Nếu R1 vẫn được token endpoint chấp nhận, client có thể xin access token T2 rồi tiếp tục truy cập, phá vỡ mục tiêu tạm khóa.

AS phải quy định rõ việc suspend ở phạm vi nào:

| Phạm vi đình chỉ | Điều phải bảo vệ | Ví dụ quyết định |
| --- | --- | --- |
| **Một access token T1** | RS không chấp nhận T1 | Introspection T1 trả `active: false` |
| **Token family / session** | Cả token hiện có và khả năng refresh trong cùng phiên | R1 bị chặn hoặc bị thu hồi theo chính sách |
| **User** | Các token của user và khả năng xin/cấp token mới | Token endpoint và introspection kiểm tra trạng thái subject |
| **Client** | Token đã cấp, refresh và grant mới tùy mức rủi ro | Chặn client credentials/refresh và cập nhật hiệu lực token |
| **Tenant** | Quyền truy cập trong một tenant, kể cả token đa tenant | AS/RS áp dụng policy tenant tương ứng |

Không phải lúc nào suspend một token cũng cần thu hồi toàn bộ refresh token. Tuy nhiên, khi mục đích là **khóa tài khoản hoặc ngăn kẻ tấn công sử dụng phiên**, thiết kế phải khóa cả **đường phát hành token mới**. Việc đình chỉ và cấp token mới phải được kiểm tra trong cùng chính sách; không cho client dùng refresh để tự “vượt” suspended.

Đối với token exchange để gọi service khác, AS cũng phải xét trạng thái token nguồn và grant/subject/client. Một token suspended **không được làm đầu vào để cấp quyền mới** trong khi chính sách cấm sử dụng nó.

## 9. Caching introspection và độ trễ áp dụng suspended

Điểm khó nhất không phải ghi `state=suspended` vào AS, mà là bảo đảm **RS ngừng chấp nhận token trong giới hạn đã cam kết**. Khi RS cache introspection `active: true`, trạng thái suspended mới có thể chưa tới RS ngay.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T1
    RS->>AS: Introspection T1
    AS-->>RS: active=true, aud, scope, exp
    Note over RS: Cache active=true trong TTL đã phê duyệt
    AS->>AS: Admin suspend T1
    Note over AS: T1 không còn được công nhận
    C->>RS: Bearer T1 lần nữa
    Note over RS: Có thể dùng cache cũ còn TTL
    RS-->>C: Quyết định theo cache và quyền tài nguyên
    Note over RS: Cache hết hạn / bị invalidate
    C->>RS: Bearer T1
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Ví dụ timeline với TTL 20 giây:

| Mốc | AS biết gì? | RS có thể biết gì? |
| --- | --- | --- |
| 09:00:00 | T1 đang active | Introspection `active: true`, cache đến 09:00:20 |
| 09:00:05 | T1 chuyển sang suspended | RS có thể chưa nhận biết nếu cache cũ còn hạn |
| 09:00:10 | T1 suspended | RS có thể còn chấp nhận nếu dùng cache và quyền khác thỏa mãn |
| 09:00:20 trở đi | T1 suspended | RS phải introspect lại hoặc dùng thông tin invalidation tin cậy và từ chối |

TTL chỉ là ví dụ, không phải thời hạn khuyến nghị cho mọi API. Nếu nghiệp vụ yêu cầu đình chỉ gần tức thời, cần giảm TTL, **invalidation chủ động**, hoặc một phép kiểm tra trực tuyến bổ sung. Điều này đánh đổi với latency và khả năng chịu lỗi.

### Cache kết quả `active: false` khi resume

Không chỉ **positive cache** tạo rủi ro. Nếu RS cache `active: false` quá lâu, sau khi AS gỡ đình chỉ, client có thể vẫn nhận `401` dù T1 đã hợp lệ theo chính sách. Vì vậy cần thiết kế:

- TTL riêng cho kết quả dương và âm; cân nhắc **không cache** hoặc cache âm rất ngắn nếu hệ thống cho phép resume cùng token.
- Sự kiện invalidation khi suspend, revoke hoặc resume (nếu RS có cache trạng thái).
- Cache key gắn token fingerprint cùng issuer/AS và ngữ cảnh RS; không dùng raw bearer token ở nơi dễ ghi log.
- Không cache lâu hơn thời hạn sống của token; quản lý sai lệch đồng hồ và phiên bản chính sách.
- Tránh tin payload cache bị lẫn giữa các môi trường/issuer/audience, kể cả khi cùng chuỗi scope.

Khi một access token có nguy cơ bị đánh cắp, **phát hành token mới** thay vì gỡ đình chỉ T1 giúp tránh việc một bản sao T1 cũ cũng lấy lại quyền sử dụng.

## 10. Lỗi AS và nguyên tắc fail-closed

Một timeout introspection **không tương đương** `active: false`. AS có thể đang bảo trì hoặc kết nối mạng lỗi trong khi token thực tế active, suspended hoặc revoked. RS **không có đủ căn cứ** để khẳng định trạng thái mới khi không nhận được phản hồi đáng tin cậy.

| RS quan sát | Diễn giải | Hành vi bảo vệ |
| --- | --- | --- |
| AS trả `active: false` | Token không được công nhận; có thể suspended, expired, revoked hoặc không tồn tại | Từ chối, thường `401 invalid_token` |
| AS trả `active: true` và metadata đầy đủ | Token hoạt động trong ngữ cảnh AS công bố | Kiểm tra audience, scope, tenant, quyền đối tượng |
| AS timeout, không có cache hợp lệ | Không biết trạng thái token | **Không cho phép truy cập**; có thể trả `503` |
| AS timeout, cache còn TTL đã phê duyệt | Có kết quả xác minh trước đó còn hợp lệ theo policy cache | Có thể dùng đúng giới hạn TTL; không kéo dài vô hạn |
| Cache đã hết hạn, AS tiếp tục lỗi | Không còn kết quả tin cậy theo policy | Từ chối xử lý theo lỗi phụ thuộc, không tự cho qua |
| AS trả `active: true` nhưng user/tenant đang suspended tại RS | Token hợp lệ theo AS nhưng chính sách nghiệp vụ vẫn chặn | RS từ chối quyền tài nguyên |

**Không “sửa” tình trạng outage bằng cách bỏ qua kiểm tra suspended**. Sử dụng timeout, retry có giới hạn, backoff/jitter, circuit breaker, cảnh báo latency/error rate và hạ tầng AS đủ sẵn sàng. Nếu hệ thống chủ động chọn chấp nhận cache cũ vượt TTL vì yêu cầu availability, đó là **một ngoại lệ rủi ro phải được phê duyệt và giới hạn rõ ràng**, không phải hành vi mặc định.

## 11. Mã HTTP và trải nghiệm client khi token suspended

Với opaque bearer access token bị suspended, RS thông thường chỉ biết **token không hoạt động** qua introspection. Theo **RFC 6750**, phản hồi phù hợp thường là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Không cần tiết lộ lý do `suspended` trong phản hồi công khai. Client thường không thể tự gỡ đình chỉ bằng cách gửi lại cùng token hoặc thay ký tự trong chuỗi opaque token.

Phân biệt:

| Tình huống | HTTP thường gặp | Hành động phù hợp |
| --- | --- | --- |
| Token suspended → introspection `active: false` | `401 invalid_token` | Không retry vô hạn; tùy chính sách có thể yêu cầu xác thực lại hoặc thông báo chặn tạm |
| Token active, audience đúng nhưng thiếu scope | `403 insufficient_scope` | Không hiểu nhầm là suspended; có thể cần luồng xin thêm quyền |
| Token active, scope đúng nhưng tài nguyên không được phép | `403` hoặc `404` | Từ chối theo quy tắc nghiệp vụ |
| Introspection outage, không có cache hợp lệ | Có thể `503 Service Unavailable` | Thử lại có giới hạn theo HTTP/API policy |
| Client cố refresh khi account/client đang suspended | Token endpoint từ chối cấp theo lỗi grant/client/chính sách phù hợp | Không coi refresh là cách vượt khóa |

Nếu hệ thống muốn hiển thị thông báo “tài khoản tạm khóa” cho chính chủ thể đã xác thực, phải có **kênh và chính sách disclosure riêng**; không sử dụng lý do introspection chi tiết như một oracle để người bất kỳ đoán trạng thái tài khoản.

## 12. Suspended với JWT access token khác gì opaque token?

Với **opaque token**, AS có kho trạng thái; RS thường introspect token để nhận `active: false` sau khi đình chỉ. Với **JWT access token**, RS có thể xác minh chữ ký và `exp` cục bộ; chữ ký hợp lệ **không chứa thông tin về một sự kiện suspend xảy ra sau khi JWT đã cấp**.

| Đặc điểm | Opaque token + introspection | JWT chỉ xác minh cục bộ |
| --- | --- | --- |
| Suspend sau phát hành | AS có thể thay trạng thái và trả `active: false` | RS không tự biết sự kiện suspend mới |
| Độ trễ nhận biết | Phụ thuộc introspection, TTL cache, invalidation | Thường đến khi hết hạn nếu không có kiểm tra trực tuyến bổ sung |
| Resume cùng token | Có thể theo chính sách nếu token còn hạn/đủ điều kiện | Không có trạng thái suspend/resume chuẩn chỉ từ chữ ký |
| Phụ thuộc AS trên đường request | Có khi cache miss | Ít phụ thuộc hơn nếu đã có khóa ký tin cậy |
| Chi phí bổ sung để suspend gần tức thời | Invalidation/kiểm tra trạng thái gần thời gian thực | Denylist, session version, trạng thái trực tuyến hoặc cơ chế tương đương |

JWT không mặc nhiên kém an toàn; thiết kế cần lựa chọn giữa **xác minh cục bộ** và **yêu cầu vô hiệu hóa nhanh**. Khi rủi ro cao, token sống ngắn, sender-constrained access token (DPoP/mTLS khi hỗ trợ), kiểm tra trạng thái online hoặc bắt buộc xin token mới là các biện pháp cần cân nhắc.

## 13. Audit và phát hiện sai lệch trạng thái

Hệ thống cần ghi dấu vết **chuyển trạng thái quản trị**, nhưng tuyệt đối không ghi raw access token vào log/audit.

Ví dụ audit event nội bộ:

```json
{
  "event_type": "token.state_changed",
  "event_id": "evt_demo_0027",
  "timestamp": "2026-12-05T09:03:00Z",
  "token_ref": "tokref_demo_91",
  "actor_id": "security-operator",
  "previous_state": "active",
  "new_state": "suspended",
  "reason_code": "risk_review",
  "state_version": 8,
  "correlation_id": "req_demo_118"
}
```

Đây là dữ liệu giả. `token_ref` cần là ID nội bộ hoặc fingerprint có kiểm soát, **không phải bearer credential**. Quyền đọc audit phải được giới hạn vì có thể chứa dữ liệu nhạy cảm về chủ thể và sự kiện bảo mật.

Các chỉ số/kiểm tra vận hành hữu ích:

- Số token bị suspend/resume/revoke theo nguyên nhân được chuẩn hóa và loại chủ thể (không gắn token raw làm metric label).
- Độ trễ từ lúc AS commit suspended đến lúc **RS cuối cùng ngừng chấp nhận** token, phân biệt AS response và cache hit.
- Tỷ lệ introspection `active: false`, phân biệt các nguyên nhân trong **audit nội bộ** khi có quyền; không tiết lộ chi tiết này công khai.
- Tỷ lệ request bị từ chối do suspended ở lớp policy nghiệp vụ so với token không hoạt động tại AS.
- Trường hợp resume không thành công vì token đã hết hạn, revoked hoặc principal vẫn bị khóa.
- Event invalidation bị chậm/mất, cache còn dùng kết quả `active: true` quá TTL chính sách.

Audit cũng phải lưu được ai đã cho phép resume, bằng chứng phê duyệt và trạng thái phiên bản nào được cập nhật. Với rủi ro cao, dùng quy trình **hai người phê duyệt** hoặc kiểm soát quyền riêng cho chức năng resume.

## 14. Tình huống thực tế: khóa tạm thời tài khoản rồi mở lại

Giả sử AS phát hành access token `T1` lúc 10:00 cho `sales-portal`, audience `orders-api`, scope `orders.read`, TTL 15 phút. RS đang cache introspection tối đa 15 giây theo chính sách được phê duyệt.

1. **10:00** — T1 còn hoạt động; `GET /orders/42` có thể thành công nếu user có quyền trên đơn `42`.
2. **10:03** — AS phát hiện dấu hiệu rủi ro và đình chỉ T1. AS ghi `state=suspended`, tăng `state_version`, audit sự kiện, đồng thời ngăn token mới được cấp nếu đây là đình chỉ toàn phiên/tài khoản.
3. **10:03:05** — Nếu RS đang có cache `active: true` chưa hết TTL, RS có thể chưa biết sự kiện suspended. Cần so sánh với SLO đình chỉ và hiệu lực cơ chế invalidation.
4. **Sau khi cache hết hạn/bị vô hiệu** — RS introspect lại T1, AS trả `active: false`, RS từ chối `401 invalid_token`.
5. **10:10** — Bộ phận bảo mật kết luận đã an toàn và muốn gỡ đình chỉ. AS kiểm tra T1 còn hạn, chưa revoked, principal/consent/scope/audience vẫn hợp lệ và có phê duyệt đúng. Nếu chính sách cho phép, T1 có thể quay lại active; nếu nghi token đã lộ, phải **phát hành token mới thay vì resume T1**.
6. **10:15** — Dù đã resume ở 10:10, T1 hết hạn và không còn được chấp nhận; resume **không dời hạn sử dụng**.

Nếu trong thời gian đình chỉ client giữ refresh token R1, đội thiết kế phải xác định R1 có bị chặn hay không. Bỏ sót R1 có thể khiến client xin được T2 và làm cho “khóa tài khoản” không còn hiệu quả.

## 15. Kiểm thử chuyển trạng thái suspended

| Trường hợp | Kỳ vọng |
| --- | --- |
| Active → suspended theo lệnh hợp lệ | Bản ghi cập nhật atomically; introspection sau cập nhật trả `active: false` |
| Client dùng T1 suspended để gọi API | RS từ chối sau khi thấy trạng thái mới; không cần biết lý do chi tiết |
| Client cố refresh trong khi toàn phiên đang suspended | AS từ chối phát token mới theo chính sách |
| Suspended → resume khi token còn hạn, policy cho phép | Chuyển trạng thái có thẩm quyền, audit đầy đủ, không tăng scope/audience |
| Suspended → resume khi đã expired | Không khôi phục hiệu lực T1 |
| Suspended → resume khi đã revoked | Không khôi phục hiệu lực T1 |
| Revoke và resume đồng thời | Revoke thắng; không có lost update làm token sống lại |
| Suspend toàn user nhưng chỉ kiểm tra từng token trực tiếp | Test phải phát hiện token khác của user vẫn lọt nếu thiếu policy principal |
| RS cache active trước lúc suspend | Chấp nhận tối đa trong giới hạn TTL/invalidation đã phê duyệt, không vô hạn |
| RS cache inactive sau lúc resume | Kiểm tra TTL âm/invalidation để tránh từ chối quá lâu |
| AS introspection timeout, không có cache hợp lệ | Không cấp quyền; phân loại là lỗi phụ thuộc thay vì `active: false` giả |
| Token sai audience hoặc thiếu scope dù đã resume | Vẫn từ chối theo audience/scope/quyền tài nguyên |
| Audit/telemetry về suspend và resume | Có event, correlation ID, state_version; không chứa raw bearer token |

## 16. Checklist triển khai

- `suspended` được tài liệu hóa như **trạng thái/chính sách nội bộ**, không được giả định là một trường trạng thái chuẩn OAuth.
- AS và RS thống nhất token bị suspended **không còn `active` trong phạm vi chính sách**; introspection thường trả `active: false`.
- Mô hình phân biệt rõ **suspended, revoked, expired, unknown và AS unavailable**.
- Lệnh suspend/resume được bảo vệ bằng xác thực mạnh, phân quyền, audit và cập nhật có điều kiện để chống race condition.
- Resume **không hồi sinh revoked/expired**, không tăng scope/audience/TTL và phải xét client, subject, grant, consent, tenant.
- Nếu đình chỉ ở phạm vi account/client/session, **đường refresh và phát token mới** không được bỏ qua chính sách này.
- RS có TTL/introspection cache phù hợp **SLO đình chỉ và thu hồi**, cùng cơ chế invalidation và kiểm soát cache âm nếu có resume.
- RS vẫn kiểm tra **audience, scope, quyền đối tượng và tenant** khi token đã active trở lại.
- AS/RS có hành vi fail-closed khi không có đủ căn cứ xác minh, timeout/retry/circuit breaker và lỗi `401/403/503` được phân biệt.
- Không log raw token, refresh token, thông tin xác thực introspection hay lý do đình chỉ nhạy cảm ra kênh công khai.
- Có negative tests cho suspend đồng thời resume/revoke, hết hạn, mất sự kiện cache, token đa audience và refresh token bypass.

### Câu hỏi tự kiểm tra

1. Vì sao `suspended` không nên được coi là trạng thái tiêu chuẩn mà mọi OAuth Resource Server đều hiểu?
2. Introspection nên trả gì khi token bị suspended nhưng còn 10 phút trước khi hết hạn?
3. Sự khác biệt bảo mật giữa suspended và revoked là gì, và vì sao resume không được hồi sinh token revoked?
4. Nếu đình chỉ T1 nhưng client vẫn có refresh token R1, điều gì có thể khiến chính sách “khóa phiên” bị vượt qua?
5. Khi AS chuyển token thành suspended nhưng RS vẫn có cache `active: true`, khả năng truy cập còn phụ thuộc vào yếu tố nào?
6. Vì sao thao tác resume phải kiểm tra lại scope, audience, thời hạn, client và quyền của chủ thể?
7. Làm thế nào để một lệnh resume đến muộn không ghi đè lệnh revoke vừa commit?

**Ghi nhớ:** `suspended` là một **cơ chế kiểm soát trạng thái do hệ thống định nghĩa**, không phải định dạng mới của opaque token hay trường bắt buộc của OAuth 2.0. Giá trị bearer token không thay đổi khi tạm đình chỉ; thứ thay đổi là **quyết định công nhận hiệu lực tại AS**. Để đình chỉ có hiệu quả, cần xử lý đầy đủ introspection, cache/invalidation, refresh, quyền chủ thể, tính nhất quán chuyển trạng thái và phản ứng khi hạ tầng lỗi. Khi gỡ đình chỉ, luôn cân nhắc liệu nên resume token cũ hay **phát hành token mới** để giảm rủi ro token đã bị lộ.

**Tài liệu chuẩn tham khảo:** RFC 6749 (The OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7662 (OAuth 2.0 Token Introspection); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
