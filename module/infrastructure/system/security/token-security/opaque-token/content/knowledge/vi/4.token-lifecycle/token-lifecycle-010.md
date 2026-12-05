# Theo dõi trạng thái token trong vòng đời OAuth 2.0

## 1. Theo dõi trạng thái token để giải quyết vấn đề gì?

Trong OAuth 2.0, **access token** cho phép Client gọi API được bảo vệ tại **Resource Server (RS)**. Token có thể được phát hành lúc 09:00, hết hạn lúc 09:15, bị thu hồi lúc 09:07 hoặc trở nên không còn phù hợp vì quyền đã cấp thay đổi. RS cần biết **token còn được chấp nhận tại thời điểm request hay không**, chứ không chỉ biết token từng được phát hành.

“Theo dõi trạng thái” gồm hai công việc liên quan nhưng khác nhau:

1. **Quản lý trạng thái có thẩm quyền** tại Authorization Server (AS): biết token nào đã cấp, còn hiệu lực, đã hết hạn, bị thu hồi hoặc liên quan đến grant/Client không còn được phép.
2. **Quan sát và xác minh trạng thái** tại RS: xác minh token trên mỗi lời gọi API; với opaque access token, RS thường dùng **token introspection (RFC 7662)** và có thể cache kết quả trong một khoảng thời gian được kiểm soát.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, trạng thái token là nền tảng để quản lý **scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi**. Thiết kế đúng phải trả lời được: *Token này có hoạt động không? Cho API nào, với quyền gì? RS nhận biết thay đổi trạng thái nhanh đến đâu? Nếu không liên hệ được AS thì hệ thống xử lý thế nào?*

Hãy phân biệt ba khái niệm:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Trạng thái token** | Token có còn được AS thừa nhận theo chính sách hiện tại? | Đang hoạt động, đã thu hồi, hết hạn |
| **Thuộc tính/quyền của token** | Token được cấp cho ai, API nào, quyền nào? | `client_id`, `sub` (nếu có), `aud`, `scope` |
| **Quyết định truy cập** | Request cụ thể có được phép thực hiện? | Token hợp lệ và được phép đọc đơn hàng số 42 |

Token có trạng thái “đang hoạt động” **chưa đủ** để RS chấp nhận mọi request. RS vẫn phải kiểm tra audience, scope và quyền trên tài nguyên cụ thể.

## 2. Trạng thái nội bộ và kết quả introspection không giống nhau

AS có thể dùng một mô hình trạng thái nội bộ để quản trị vòng đời token. Chẳng hạn:

| Trạng thái nội bộ minh họa | Ý nghĩa | RS thường cần làm gì? |
| --- | --- | --- |
| `ISSUED/ACTIVE` | Token đã cấp, chưa hết hạn, chưa bị chặn theo chính sách | Tiếp tục đánh giá metadata và quyền |
| `NOT_YET_VALID` | Chưa đến thời điểm được phép sử dụng, nếu có `nbf` | Từ chối đến khi đủ điều kiện |
| `EXPIRED` | Thời điểm hết hiệu lực đã qua | Từ chối |
| `REVOKED` | AS đã chấm dứt hiệu lực trước hạn | Từ chối khi nhận biết trạng thái mới |
| `DISABLED_BY_GRANT` | Quyền cấp phát hoặc Client liên quan không còn hợp lệ | Từ chối theo chính sách AS |
| `UNKNOWN` | Token không tồn tại hoặc không nhận diện được | Từ chối |

**Các tên trạng thái trên chỉ là mô hình thiết kế, không phải tập giá trị chuẩn hóa bắt buộc của OAuth 2.0.** Một AS có thể không lưu trạng thái `EXPIRED` trong database mà chỉ suy ra bằng phép so sánh `exp` với đồng hồ tin cậy. Một token cũng có thể hết hạn **và** bị thu hồi; việc biểu diễn bằng một trường trạng thái duy nhất sẽ làm mất thông tin nếu không thiết kế cẩn thận.

Với introspection theo RFC 7662, RS thường nhận **`active: true` hoặc `active: false`**, không nhận danh sách trạng thái nội bộ ở trên. AS có thể trả `active: false` khi token không còn hoạt động, không tồn tại, hoặc không được phép tiết lộ là hoạt động cho bên đang introspect. Vì thế **không suy ra nguyên nhân cụ thể từ `active: false`**; thông tin điều tra chi tiết thuộc nhật ký nội bộ được bảo vệ của AS.

## 3. Vòng đời token dưới góc nhìn trạng thái

Một access token có thể đi qua các trạng thái khái quát sau:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Tới thời điểm có hiệu lực
    Issued --> Revoked: Bị thu hồi sớm
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi/khóa grant
    Issued --> Expired: Hết hạn khi chưa sử dụng
    Expired --> [*]
    Revoked --> [*]
```

Biểu đồ đơn giản hóa; AS có thể phát hành token có hiệu lực ngay, nên `Issued` và `Active` không nhất thiết là hai trạng thái lưu trữ riêng. Sự kiện thu hồi là **chuyển trạng thái theo chính sách**, còn hết hạn thường là **điều kiện theo thời gian**. Khi thời gian đã vượt `exp`, token không được “sống lại” chỉ bằng cách xóa cờ thu hồi.

**Vòng đời refresh token cần được theo dõi riêng.** Refresh token dùng tại token endpoint để xin access token mới; nó không được gửi tới RS. Khi bật **refresh token rotation**, refresh token cũ có thể chuyển sang trạng thái “đã sử dụng” và bị vô hiệu hóa sau một lần đổi thành công. Phát hiện sử dụng lại token cũ có thể khiến AS thu hồi cả *token family* hoặc grant theo chính sách.

### Ví dụ một dòng thời gian

Giả sử AS phát hành opaque access token `otk_A` lúc 09:00, hạn 09:15:

| Thời điểm | Sự kiện tại AS | RS có thể quan sát gì? |
| --- | --- | --- |
| 09:00 | Phát hành `otk_A` với `orders.read`, audience là `orders-api` | Introspection có thể trả `active: true` |
| 09:04 | RS introspect thành công, cache metadata trong 20 giây | Những request sau có thể dùng cache còn hạn |
| 09:07 | Quản trị viên thu hồi token tại AS | Introspection mới sẽ phản ánh trạng thái theo hợp đồng AS |
| 09:07:05 | RS có một bản cache `active: true` còn hạn | Có thể vẫn chấp nhận nếu chính sách cho phép cache dương đến hết TTL |
| Sau khi cache hết hạn | RS introspect lại | Nhận `active: false`, từ chối token |
| 09:15 | Vượt hạn ban đầu | Token không hợp lệ do hết hạn ngay cả nếu trạng thái lưu trữ chưa được dọn dẹp |

Đây là **kịch bản giả định** để thấy việc quản lý trạng thái tại AS và **độ trễ nhận biết trạng thái** tại RS là hai bài toán khác nhau. Để đo chính xác thời điểm bị chặn sau thu hồi, cần biết lúc RS nạp cache và thời điểm cache hết hạn; không được xem toàn bộ dòng thời gian trên là một bảo đảm tuyệt đối.

## 4. Authorization Server nên quản lý những dữ liệu nào?

Với opaque token dạng tham chiếu, AS thường cần một nguồn dữ liệu đáng tin cậy để ánh xạ token sang grant và metadata. Một bản ghi **nội bộ minh họa**:

```json
{
  "token_fingerprint": "digest-or-keyed-identifier",
  "token_type": "access_token",
  "issuer": "https://auth.example.test",
  "client_id": "orders-dashboard",
  "subject": "user-123",
  "audiences": ["https://orders-api.example.test"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T02:00:00Z",
  "not_before": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:15:00Z",
  "revoked_at": null,
  "grant_id": "grant-789",
  "state_version": 7
}
```

Trường và hình thức lưu ở trên **không phải schema của RFC 7662**. AS khác nhau có thể dùng database, kho trạng thái phân tán hoặc cơ chế khác. Chúng minh họa các câu hỏi quan trọng:

- **Định danh và bí mật:** tìm đúng token bằng một khóa tra cứu an toàn, tránh lưu hoặc ghi log bearer token thô khi không cần. Token cần được sinh bằng bộ sinh ngẫu nhiên mật mã với độ khó đoán đủ cao; một tiền tố dễ nhận biết không làm token an toàn.
- **Giới hạn thời gian:** `issued_at`, `not_before` và `expires_at` giúp tính trạng thái theo thời gian. Có thể có thời hạn tuyệt đối hoặc không hoạt động đối với refresh token/grant.
- **Ràng buộc cấp quyền:** `client_id`, chủ thể (`sub` nếu có), `audience`, `scope`, grant liên quan, tenant và những điều kiện phù hợp.
- **Sự kiện thay đổi:** thời điểm thu hồi, nguyên nhân thu hồi nội bộ, nguồn tác động, phiên bản trạng thái; cần đủ để điều tra và chống ghi đè lẫn nhau.
- **Liên kết vòng đời:** các access token và refresh token thuộc một grant hay một nhóm refresh-token rotation có thể cần bị vô hiệu hóa cùng nhau khi chính sách yêu cầu.

AS không nên làm lộ `token_fingerprint`, nguyên nhân thu hồi nhạy cảm hay toàn bộ dữ liệu nội bộ trong phản hồi introspection mặc định. Dữ liệu định danh người dùng, grant hoặc tenant vẫn là thông tin cần bảo vệ; chỉ lưu phần thật sự cần cho vận hành và kiểm toán.

## 5. Introspection: cách RS hỏi trạng thái của opaque access token

Với opaque access token, RS **không thể đọc token để tự khẳng định** hạn sử dụng, scope hoặc trạng thái. Một mô hình phổ biến là gọi **token introspection endpoint** của AS qua HTTPS, trong đó RS được xác thực và được AS cho phép truy vấn.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: GET /orders/42 + Bearer opaque token
    R->>A: POST /introspect (token)
    A->>A: Kiểm tra token, thời gian, thu hồi, grant và chính sách
    A-->>R: active và metadata được phép công bố
    R->>R: Kiểm tra audience, scope và quyền trên đơn hàng 42
    alt Hợp lệ và có quyền
        R-->>C: 200 và dữ liệu được phép
    else Không hợp lệ hoặc thiếu quyền
        R-->>C: 401 hoặc 403 theo nguyên nhân
    end
```

Yêu cầu **minh họa** với RS xác thực tại AS:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-example-token&token_type_hint=access_token
```

AS có thể trả metadata cho token đang hoạt động, ví dụ:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "iat": 1893455400,
  "exp": 1893456000
}
```

Hoặc:

```json
{
  "active": false
}
```

Ở ví dụ trên, các mốc thời gian số nguyên là **Unix timestamp minh họa** và không liên quan tới thời điểm trong ví dụ `2026-12-05` ở phần trước. Theo RFC 7662, `active` là trường quan trọng nhất; các trường khác có thể **không có** tùy loại token và cấu hình AS. `token_type_hint` chỉ là gợi ý cho AS; không được xem là chứng cứ token thuộc đúng loại.

**Lưu ý phân biệt:** HTTP `200` từ endpoint introspection chỉ có nghĩa là RS đã nhận phản hồi xử lý introspection đúng giao thức; nếu JSON chứa `active: false` thì token vẫn không được sử dụng. HTTP `401` tại introspection endpoint có thể báo **thông tin xác thực của chính RS** không hợp lệ, khác hoàn toàn với việc token của Client không hoạt động.

### Quyền truy cập introspection

Endpoint introspection là bề mặt nhạy cảm vì phản hồi có thể chứa metadata về người dùng, Client và phạm vi quyền. AS phải bảo vệ bằng TLS, xác thực RS, phân quyền thông tin có thể truy vấn và hạn chế dữ liệu trả về. RS không nên gửi token sang một introspection URL do Client cung cấp; URL AS phải đến từ cấu hình tin cậy.

## 6. Cách AS tính trạng thái có hiệu lực

Không nên triển khai `active` đơn giản như phép tra cứu `status == "ACTIVE"`. Token phải thỏa các điều kiện hiệu lực tại thời điểm introspect. Pseudocode minh họa:

```text
function introspect(token, authenticated_resource_server, now):
    require authenticated_resource_server được phép dùng endpoint

    record = lookup_token_securely(token)
    if record không tồn tại:
        return { active: false }

    if record.revoked_at != null:
        return { active: false }

    if record.not_before != null and now < record.not_before:
        return { active: false }

    if now >= record.expires_at:
        return { active: false }

    if grant/client/subject liên quan không còn hợp lệ theo chính sách:
        return { active: false }

    if resource_server không được phép truy vấn trạng thái token này:
        return { active: false }  # hoặc lỗi/giảm dữ liệu theo chính sách

    return {
        active: true,
        ...chỉ các metadata được phép trả cho resource_server
    }
```

Pseudocode mô tả logic, **không quy định cách một AS phải triển khai**. Trong một hệ thống thực, việc kiểm tra audience, bên giữ token, trạng thái phiên và ràng buộc an toàn có thể đặt ở AS, RS hoặc cả hai. Quan trọng là **hợp đồng giữa AS và RS phải nói rõ các điều kiện mà `active` bao hàm**. RS phải tự kiểm tra những ràng buộc do nó chịu trách nhiệm, không giả định `active: true` đã xác minh tất cả quyền nghiệp vụ.

Nếu AS sử dụng các bảng trạng thái token và grant riêng, việc thu hồi grant phải được tính đến khi introspect token liên quan. Một access token từng có cờ ACTIVE không được tiếp tục hoạt động nếu chính sách yêu cầu grant đã bị thu hồi làm vô hiệu hóa các access token đó.

## 7. Resource Server phải đánh giá điều gì?

Ở phía RS, quy trình cần tách **xác thực hiệu lực token** khỏi **phân quyền request**.

| Kiểm tra | Ví dụ | Nếu không đạt |
| --- | --- | --- |
| Kết quả xác minh đáng tin | Introspection từ AS tin cậy, phản hồi `active: true` | Từ chối token |
| Thời hạn | `exp` chưa qua; cache không vượt thời hạn | Từ chối token |
| Issuer/tin cậy | `iss`, nếu dùng, khớp AS cấu hình | Từ chối token |
| Audience | `aud` chứa định danh `orders-api` theo hợp đồng | Từ chối token |
| Scope | `scope` có `orders.read` cho GET | Từ chối thao tác |
| Chủ thể và Client | Thông tin gắn với ngữ cảnh được cho phép | Từ chối theo chính sách |
| Quyền trên dữ liệu | `user-123` được đọc đơn hàng 42 | Từ chối thao tác |

Ví dụ RS yêu cầu audience là `https://orders-api.example.test`. Nếu token hợp lệ nhưng `aud` chỉ chứa `https://billing-api.example.test`, RS **phải từ chối**. Nếu hợp đồng AS/RS bắt buộc có `aud`, phản hồi introspection **thiếu `aud`** cũng không đủ bằng chứng để chấp nhận. Tương tự, token có `orders.read` không mặc nhiên cho phép đọc mọi đơn hàng của các tài khoản khác.

Những kiểm tra như `iss`, `exp` và `aud` phụ thuộc dữ liệu mà AS cung cấp và hợp đồng bảo mật; RS phải quy định rõ xử lý thuộc tính bị thiếu. Không tự suy ra rằng metadata không có nghĩa là “không bị giới hạn”.

## 8. Caching làm trạng thái RS quan sát bị trễ

Gọi introspection cho mọi request có thể tạo độ trễ và tải mạng lớn. RS thường cache kết quả introspection, nhưng **cache là bản chụp trạng thái đã xác minh trong quá khứ**, không phải trạng thái thực thời tại AS.

Ví dụ:

```text
t0       AS: token đang active
t0       RS: introspect -> active: true; cache TTL = 30 giây
t0+5s    AS: quản trị viên thu hồi token
t0+10s   RS: vẫn có thể dùng cache active: true còn hạn
t0+30s   Cache hết hạn; RS introspect -> active: false
```

Nếu không có invalidation chủ động, độ trễ quan sát thu hồi phụ thuộc vào thời điểm cache được ghi và TTL thực tế. **TTL 30 giây chỉ là ví dụ**, không phải yêu cầu của OAuth 2.0 hoặc bảo đảm rằng mọi RS nhận biết thu hồi đúng sau 30 giây.

Một chính sách TTL cơ bản:

```text
if introspection.active != true:
    reject

remaining_lifetime = exp - now      # khi AS cung cấp exp
cache_ttl = min(
    max_positive_cache_ttl,
    remaining_lifetime,
    other_policy_limits
)

if cache_ttl <= 0:
    reject

cache_positive_introspection(cache_ttl)
```

Khi `exp` không có, RS cần chính sách rõ với AS: giới hạn TTL bảo thủ hoặc không cache nếu không đủ bằng chứng hiệu lực. Trên request sau, RS phải đánh giá lại mọi điều kiện không được “đóng băng” trong cache, đặc biệt là chính sách truy cập tài nguyên thay đổi theo thời gian.

### Cache key và phạm vi tin cậy

- Cache key phải phân biệt token, **issuer/AS**, tenant, và phạm vi RS hoặc chính sách nếu các ngữ cảnh đó làm thay đổi quyết định. Có thể dùng fingerprint/HMAC nội bộ phù hợp để tránh lưu token thô trong log hoặc khóa hiển thị.
- Cache dương (`active: true`) chỉ được ghi từ phản hồi introspection đã xác thực. Không cache một phản hồi lỗi mạng như thể đó là `active: true`.
- **Cache âm** (`active: false`) nếu dùng nên có TTL ngắn, rõ chính sách. Đừng biến kết quả tạm thời hoặc việc phát hành token đang lan truyền giữa các vùng thành từ chối kéo dài ngoài ý muốn.
- Cache chia sẻ cần bảo vệ dữ liệu và quyền truy cập; cache theo từng RS instance có thể có độ trễ thu hồi khác nhau.
- Khi có sự kiện thu hồi đáng tin cậy, có thể chủ động invalidation hoặc giảm TTL, nhưng cần bảo đảm cơ chế đó chịu lỗi; không tự nhận rằng cache đã cập nhật đồng bộ mọi nơi.

## 9. Theo dõi hết hạn, thu hồi và gia hạn là ba việc khác nhau

| Hoạt động | Điểm khởi phát | Tác động thường gặp đến access token | Điều cần theo dõi |
| --- | --- | --- | --- |
| **Hết hạn** | `now >= exp` | Token không còn được chấp nhận | Tỷ lệ từ chối do hết hạn, chênh lệch đồng hồ, lỗi Client gia hạn muộn |
| **Thu hồi token** | Người dùng, Client hoặc quản trị viên yêu cầu; quy tắc an ninh | AS làm token không còn hoạt động theo chính sách | Dấu mốc thu hồi tại AS và lúc RS từ chối |
| **Thu hồi grant/phiên** | Hủy ủy quyền, tài khoản bị khóa, quyền thay đổi | Có thể làm nhiều token liên quan không còn hợp lệ | Phạm vi token/Client/phiên chịu ảnh hưởng |
| **Gia hạn token** | Client dùng refresh token hoặc xin token mới qua grant tương ứng | AS phát hành **token mới** | Token cũ có còn hợp lệ không, refresh token có rotation không |
| **Refresh token rotation** | Refresh token cũ được tiêu thụ và thay bằng token mới | Có thể ảnh hưởng refresh token family; không mặc nhiên thu hồi mọi access token | Sử dụng lại token cũ, race và sự kiện revoke family |

RFC 7009 mô tả token revocation endpoint để Client yêu cầu AS thu hồi token. AS có thể áp dụng chính sách thu hồi các token liên quan; cần kiểm tra khả năng thực tế của sản phẩm đang dùng. Không được coi “Client xóa token khỏi bộ nhớ” là đã vô hiệu hóa các bản token bị sao chép.

**Gia hạn không kéo dài tuổi thọ của chính access token cũ.** Với opaque access token, access token mới là một giá trị cần được RS xác minh độc lập; không tái sử dụng kết quả introspection của token cũ cho token mới. Với JWT, kiểm tra chữ ký và `exp` cục bộ cũng không tự phản ánh thu hồi trước hạn nếu không bổ sung cơ chế trạng thái.

## 10. Đồng bộ thay đổi trạng thái trong hệ thống phân tán

Một AS có thể chạy nhiều instance và nhiều vùng mạng. RS cũng có thể có nhiều cache độc lập. Các trạng thái phải được cập nhật và quan sát nhất quán ở mức đáp ứng yêu cầu an ninh.

Các tình huống cần thiết kế:

1. **Thu hồi đồng thời với introspection:** có request đọc trạng thái cũ ngay trước khi giao dịch thu hồi hoàn tất. Hợp đồng hệ thống cần xác định mốc hiệu lực và giới hạn trễ cho phép.
2. **Thu hồi grant khi có nhiều access token:** cần liên kết hoặc kiểm tra quan hệ với grant để không bỏ sót token đã cấp.
3. **Thao tác rotation đồng thời:** hai yêu cầu refresh dùng cùng refresh token không được cùng tiêu thụ hợp lệ nếu chính sách yêu cầu single-use. Cần cập nhật trạng thái **nguyên tử**.
4. **Replication lag:** trạng thái thu hồi ở vùng A có thể chưa lan tới vùng B. Cần cân nhắc cơ chế đọc tin cậy, độ trễ đồng bộ và giới hạn chấp nhận stale.
5. **RS bỏ lỡ sự kiện invalidation:** khi nhận sự kiện qua hàng đợi/pub-sub, cần cơ chế phục hồi hoặc TTL trần để cache không vô thời hạn.
6. **Lệch đồng hồ:** quyết định hết hạn dựa trên thời gian cần đồng bộ đồng hồ và chính sách độ lệch hợp lý, không được tự cho phép dùng token đã hết hạn tùy tiện.

Một mô hình phối hợp minh họa:

```mermaid
flowchart TD
    A[Quản trị viên thu hồi quyền] --> B[AS cập nhật trạng thái có thẩm quyền]
    B --> C[Kho trạng thái token/grant]
    B --> D[Sự kiện thu hồi có xác thực]
    D --> E[RS xóa cache liên quan]
    C --> F[Introspection đọc trạng thái mới]
    F --> G[RS nhận active false]
    E --> F
    G --> H[Từ chối token]
```

Biểu đồ thể hiện **một lựa chọn kiến trúc**, không phải yêu cầu bắt buộc của OAuth. Sự kiện đẩy giúp rút ngắn thời gian quan sát nhưng cần bảo vệ tính xác thực và độ tin cậy; **introspection còn hạn và quy tắc TTL** vẫn là các cơ chế dự phòng.

## 11. Theo dõi vận hành: đo trạng thái mà không làm lộ token

Theo dõi trạng thái không đồng nghĩa ghi lại nguyên bearer token vào log. Access token và refresh token đều có giá trị như credential: ai lấy được có thể sử dụng trong giới hạn quyền và điều kiện áp dụng. Nhật ký nên ghi **sự kiện và mã tương quan được bảo vệ**.

### Một bản ghi sự kiện nội bộ minh họa

```json
{
  "event": "oauth.token.revoked",
  "occurred_at": "2026-12-05T02:07:00Z",
  "issuer": "https://auth.example.test",
  "token_ref": "hmac-fingerprint-redacted",
  "client_id": "orders-dashboard",
  "grant_ref": "grant-pseudonym",
  "reason_code": "USER_REVOKED",
  "state_version": 8,
  "correlation_id": "request-7f52"
}
```

Giá trị `token_ref` chỉ là **ví dụ ký hiệu**, không phải thuật toán hay dữ liệu thật. Với dữ liệu telemetry, có thể dùng HMAC của token bằng khóa bảo vệ riêng để liên kết các sự kiện mà không công khai token; phải thiết kế quyền truy cập, thời gian lưu và vòng đời khóa. Không dùng bản ghi này làm endpoint cho Client truy vấn tùy ý.

Những nhóm sự kiện có ích:

- **Phát hành token:** thành công, bị chặn bởi chính sách, grant/Client liên quan; không ghi giá trị token.
- **Thu hồi:** ai hoặc hệ thống nào ra yêu cầu, thời điểm có hiệu lực, loại đối tượng bị thu hồi, kết quả đồng bộ.
- **Introspection:** số lượt `active: true/false`, tỷ lệ lỗi xác thực của RS, lỗi AS, timeout và độ trễ.
- **Cache:** hit/miss, TTL thực, các lần invalidation thành công/thất bại, số lần cache đã quá hạn bị từ chối.
- **Quyết định RS:** từ chối vì invalid token, scope, audience hay chính sách nghiệp vụ; thông tin trả cho Client nên đủ dùng mà không tiết lộ lý do nhạy cảm.
- **Refresh token:** vòng quay token, phát hiện reuse, các yêu cầu đồng thời và sự kiện khóa grant/token family.

### Các chỉ số nên có trên dashboard

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `introspection_requests_total` | Lưu lượng xác minh tại AS | Tăng đột ngột sau cache miss hoặc triển khai RS mới |
| `introspection_latency_ms` theo p50/p95/p99 | Độ trễ khi RS hỏi AS | p99 tăng có thể làm chậm hàng loạt API |
| `introspection_error_rate` | Lỗi kết nối, `5xx`, xác thực RS | RS không xác minh được dù token có thể còn hạn |
| `token_validation_denied_total` theo nhóm nguyên nhân | Tỷ lệ request bị từ chối | Tăng sau khi đổi audience/scope, cấu hình hoặc revoke |
| `introspection_cache_hit_ratio` | Khả năng giảm tải AS | Giảm khi lượng token mới hoặc số instance RS tăng |
| `revocation_propagation_delay_ms` | Từ lúc AS thu hồi đến lúc RS dừng chấp nhận | Vượt SLO an ninh đã định |
| `refresh_reuse_detected_total` | Phát hiện token cũ bị dùng lại | Có thể là replay hoặc race/lỗi cập nhật Client |

Tên metric trên **mang tính ví dụ**. Tránh dùng token, `sub`, địa chỉ email hoặc fingerprint làm nhãn metric có cardinality cao và nguy cơ rò rỉ; nếu cần điều tra từng trường hợp, dùng hệ thống audit bảo vệ riêng thay vì dashboard công khai.

## 12. Phân biệt “token không hoạt động” với “không xác minh được”

Hai trường hợp rất khác nhau:

- **Introspection có phản hồi đáng tin `active: false`:** token không được phép sử dụng trong ngữ cảnh đó.
- **Không gọi được introspection, timeout hoặc phản hồi sai:** RS **không biết** token có còn hoạt động không. Không được tự chuyển trạng thái “unknown” thành “active”.

Bảng xử lý gợi ý:

| Tình huống tại RS | Xử lý an toàn thường gặp | Ý nghĩa vận hành |
| --- | --- | --- |
| `active: true` và metadata/quyền đủ | Cho phép request phù hợp | Lưu cache có giới hạn nếu chính sách cho phép |
| `active: false` | Từ chối access token, thường `401 Unauthorized` | Không tiết lộ lý do nội bộ cho người dùng |
| Token hoạt động nhưng thiếu scope/quyền bản ghi | `403 Forbidden` khi phù hợp | Phân biệt lỗi quyền với lỗi phiên |
| `aud` sai, hết hạn hoặc thiếu dữ liệu bắt buộc | Từ chối token | Kiểm tra cấu hình AS/Client và RS |
| Introspection timeout/`5xx`; không có cache hợp lệ | **Không cấp quyền**; có thể báo `503 Service Unavailable` theo hợp đồng | Sự cố hạ tầng xác minh, cần cảnh báo |
| Có cache dương còn hạn và policy cho phép | Có thể dùng cache hợp lệ | Chấp nhận giới hạn stale đã cam kết |
| Cache dương đã hết TTL, AS vẫn lỗi | Không tự gia hạn TTL | Bảo đảm quy tắc bảo mật khi outage |

Xử lý lỗi cần timeout có giới hạn, connection pooling, giới hạn retry kèm backoff/jitter, giới hạn concurrency và cơ chế tránh nhiều request cùng introspect một token khi cache miss. Retry không kiểm soát có thể khiến AS đang quá tải chịu thêm áp lực.

**Fail closed** là nguyên tắc bắt buộc khi không đủ bằng chứng hợp lệ. Tuy nhiên, trả lỗi dịch vụ thay vì coi mọi timeout là token sai giúp Client và vận hành không nhầm sự cố hệ thống với người dùng mất phiên.

## 13. Một trường hợp điều tra sự cố: đã thu hồi nhưng API vẫn trả 200

Một tổ chức yêu cầu sau khi thu hồi quyền truy cập của nhân viên, mọi RS phải ngừng chấp nhận token trong tối đa **10 giây**. Đội vận hành quan sát:

| Thời điểm minh họa | Sự kiện |
| --- | --- |
| 14:00:00 | RS-1 introspect token, nhận `active: true`, cache TTL 30 giây |
| 14:00:05 | AS ghi nhận thu hồi grant thành công |
| 14:00:12 | RS-1 vẫn trả `200` cho một request sử dụng token đã thu hồi |
| 14:00:30 | Cache cũ hết hạn, RS-1 introspect và nhận `active: false` |

Với thiết kế không có invalidation, hành vi này **phù hợp với TTL cache 30 giây** nhưng **vi phạm yêu cầu thu hồi 10 giây**. Vấn đề không nhất thiết nằm ở AS: trạng thái có thẩm quyền đã được cập nhật, còn RS vẫn sử dụng snapshot cũ.

Quy trình điều tra hợp lý:

1. Kiểm tra **mốc thu hồi có hiệu lực tại AS** và quan hệ token/grant; xác nhận thu hồi đã commit thành công.
2. Xem RS introspect lần cuối lúc nào, phản hồi nào được cache, TTL thực và thời gian hết hạn cache.
3. Kiểm tra từng instance RS, gateway và các tầng cache; một instance có thể khác instance khác.
4. Xác minh chính sách issuer, audience, scope và việc invalidation có được gửi/nhận thành công.
5. Điều chỉnh giới hạn TTL xuống **không vượt ngân sách trễ thu hồi phù hợp**, hoặc thêm invalidation đáng tin cậy; đo lại trong điều kiện tải và lỗi.
6. Ghi nhận kết quả bằng một kiểm thử end-to-end, bắt đầu từ thu hồi tại AS đến lần cuối RS còn chấp nhận token.

Nếu ngân sách 10 giây áp dụng cả độ trễ mạng, đồng bộ trạng thái, clock skew và cache đa tầng thì **TTL phải chừa phần thời gian cho các thành phần đó**. Không nên đặt TTL đúng 10 giây rồi mặc định toàn bộ hệ thống đạt SLA 10 giây.

## 14. Quy trình kiểm thử theo trạng thái

Các thử nghiệm dưới đây xác minh **đường đi nghiệp vụ và khả năng chịu lỗi**, không chỉ kiểm tra JSON trả về:

| Kịch bản | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Token mới hợp lệ | Token còn hạn, đúng scope/audience | RS cho phép khi quyền trên tài nguyên cũng hợp lệ |
| Token không tồn tại | Dùng chuỗi ngẫu nhiên chưa phát hành | Introspection `active: false`, RS từ chối |
| Token hết hạn | Đồng hồ kiểm thử vượt `exp` | RS từ chối kể cả cache nội bộ trước đó còn bản ghi |
| Token bị thu hồi | AS cập nhật trạng thái trước `exp` | Introspection mới trả không hoạt động; RS từ chối sau giới hạn propagation được cam kết |
| Sai audience | Token cấp cho API khác | RS từ chối dù `active: true` |
| Thiếu scope | Token không có quyền `orders.write` | RS từ chối thao tác ghi |
| Không có quyền trên bản ghi | Token có `orders.read`, nhưng khác chủ sở hữu | RS từ chối truy cập bản ghi |
| AS introspection tạm lỗi | Mất mạng, timeout, `5xx` | Không chấp nhận cache đã hết hạn; báo lỗi phù hợp |
| Thu hồi khi RS đang cache | Thực hiện request liên tục sau revoke | Đo **thời điểm cuối cùng token còn được chấp nhận** |
| Cache nhiều instance | RS-1 và RS-2 có metadata khác thời điểm | Cả hai đạt giới hạn trễ thu hồi |
| Refresh token rotation | Dùng lại refresh token cũ sau khi quay vòng | AS phát hiện và áp dụng chính sách xử lý replay |
| AS thay đổi scope/grant | Rút bớt quyền trong phiên còn sống | Không tiếp tục chấp nhận quyền đã mất vượt giới hạn an ninh |

Nên kiểm thử với thời gian **có thể điều khiển**, thay vì dùng `sleep` dài và phụ thuộc đồng hồ máy thực; đồng thời kiểm tra quyết định ở RS và trạng thái tại AS. Sự khác biệt giữa **token inactive** và **AS unreachable** cần xuất hiện cả trong kiểm thử lẫn metric.

## 15. Những nhầm lẫn thường gặp

1. **“AS trả `active: true` nghĩa là Client được đọc mọi API.”** Không. RS còn phải đánh giá audience, scope và quyền trên bản ghi.
2. **“Có cờ ACTIVE trong database là token luôn hợp lệ.”** Không. Hạn sử dụng, thu hồi grant và chính sách khác vẫn ảnh hưởng.
3. **“`active: false` chắc chắn là token đã bị thu hồi.”** Không. Có thể token hết hạn, không tồn tại hoặc không thể công bố trạng thái cho bên hỏi.
4. **“Thu hồi tại AS đồng nghĩa mọi RS từ chối tức thì.”** Không khi đang có cache hoặc chậm đồng bộ; phải đo thời gian lan truyền.
5. **“HTTP 200 từ introspection là token hợp lệ.”** Không. Phải kiểm tra nội dung `active` của phản hồi.
6. **“AS timeout thì tạm cho qua để tăng availability.”** Cách đó cấp quyền khi không có bằng chứng hợp lệ và có thể mở lỗ hổng nghiêm trọng.
7. **“Gia hạn token sẽ tự xóa mọi access token cũ.”** Không bắt buộc; các token cũ có thể còn hạn tùy chính sách AS.
8. **“Muốn theo dõi trạng thái thì phải log nguyên token.”** Không. Có thể giám sát bằng sự kiện, mã tương quan được bảo vệ và số liệu tổng hợp.
9. **“JWT có `exp` nên giải quyết xong thu hồi.”** Không. JWT xác minh chữ ký cục bộ thường không biết thay đổi trước hạn nếu không có cơ chế bổ sung.

## 16. Câu hỏi tự kiểm tra

1. Tại sao phải phân biệt **trạng thái nội bộ tại AS**, **`active` của introspection** và **quyết định truy cập tại RS**?
2. Token bị thu hồi tại AS lúc 10:00:05; RS có cache dương TTL 30 giây vừa ghi lúc 10:00:00. Vì sao request lúc 10:00:12 có thể vẫn được chấp nhận?
3. Trong phản hồi `active: true`, RS nên làm gì nếu thiếu trường `aud` nhưng hợp đồng an ninh yêu cầu audience bắt buộc?
4. Phản hồi `HTTP 200` và `{"active": false}` tại introspection endpoint có nghĩa là gì?
5. Nếu AS introspection timeout, RS có được xem token là hợp lệ vì trước đó từng có phản hồi `active: true` đã **hết TTL** không?
6. Khác biệt nào giữa việc **Client refresh access token**, **AS revoke token** và **RS introspect token**?
7. Nên theo dõi những metric nào để chứng minh giới hạn “thu hồi có hiệu lực tại mọi RS trong tối đa 10 giây”?
8. Vì sao một token có scope `orders.read` vẫn có thể bị từ chối khi gọi `GET /orders/42`?

**Ghi nhớ:** Theo dõi trạng thái token là việc **duy trì sự thật có thẩm quyền tại Authorization Server** và bảo đảm **Resource Server quan sát, xác minh và thực thi sự thật đó đủ kịp thời**. Với opaque access token, introspection cung cấp trạng thái `active` và metadata được phép công bố, còn RS phải kiểm tra scope, audience, thời hạn và quyền trên dữ liệu. Cache, thu hồi, gia hạn và sự cố mạng tạo ra độ trễ và trạng thái bất định cần được thiết kế, đo lường và kiểm thử — không được biến việc “không xác minh được” thành “được phép truy cập”.
