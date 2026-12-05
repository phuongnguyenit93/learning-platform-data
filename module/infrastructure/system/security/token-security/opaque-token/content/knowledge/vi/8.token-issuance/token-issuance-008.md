# Thời hạn được cấp cho opaque access token

## 1. Thời hạn được cấp giải quyết vấn đề gì?

Khi **Authorization Server (AS)** phát hành một OAuth 2.0 **access token**, AS phải xác định token có thể được chấp nhận trong khoảng thời gian nào. Quyết định đó gọi là **thời hạn được cấp** (*issued lifetime*, *token lifetime*, thường được cấu hình thành *time to live* — TTL). Token sống quá lâu làm tăng thời gian kẻ tấn công có thể sử dụng một bearer token bị lộ; token sống quá ngắn có thể khiến Client phải xin token thường xuyên, tăng tải AS và làm gián đoạn trải nghiệm.

Ví dụ một ứng dụng quản lý công việc nhận **opaque access token** `opq_a7f_example` với `expires_in=300`. Giá trị `300` là **300 giây** tính theo quy tắc của token response, tương ứng khoảng **5 phút**. API không thể nhìn chuỗi `opq_a7f_example` để biết thời hạn. API thường xác minh hiệu lực qua **token introspection** và chỉ phục vụ request khi token còn hoạt động, được cấp cho đúng audience và đủ scope.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, cần hiểu thời hạn được cấp trong toàn bộ hệ thống:

- **AS quyết định và ghi nhận** thời hạn khi phát hành token theo Client, grant, audience, scope và chính sách rủi ro.
- **Client nhận thông tin hết hạn**, lên lịch xin token mới hoặc thực hiện luồng cấp quyền phù hợp; Client không được tự kéo dài token bằng cách sửa metadata.
- **Resource Server (RS) kiểm tra hiệu lực** qua introspection đối với opaque token và áp dụng scope, audience, thời hạn cùng quyền nghiệp vụ.
- **Cache introspection và cơ chế thu hồi** quyết định RS có thể tiếp tục tin vào trạng thái đã kiểm tra trong bao lâu, kể cả khi AS vừa thu hồi token.

> **Nguyên tắc:** thời hạn được cấp là **giới hạn trên của khoảng token có thể hợp lệ**, không phải cam kết token sẽ luôn được chấp nhận đến hết thời hạn. Token còn có thể bị thu hồi, bị giới hạn bởi chính sách, hoặc bị từ chối vì sai audience, thiếu scope hay thiếu quyền truy cập dữ liệu.

## 2. Các thuật ngữ về thời gian

| Thuật ngữ/trường | Ý nghĩa | Lưu ý |
|---|---|---|
| **Issued lifetime / TTL** | Khoảng thời gian AS dự kiến cấp cho token, ví dụ 300 giây. | Đây là chính sách phát hành, có thể khác nhau theo Client, audience, scope và grant. |
| **`expires_in`** | Trường trong phản hồi token OAuth 2.0 chỉ thời gian hiệu lực access token tính bằng **giây**. | RFC 6749 khuyến nghị trả trường này; nếu không có, AS cần cung cấp thời hạn bằng cách khác hoặc giá trị mặc định được tài liệu hóa. |
| **`exp`** | Thời điểm token hết hiệu lực, thường là **Unix timestamp tính bằng giây** khi xuất hiện trong JWT hoặc introspection. | Không nhầm với mili-giây; phải kiểm tra dữ liệu có đáng tin cậy không. |
| **`iat`** | *Issued at*: thời điểm token được phát hành, thường theo Unix epoch giây. | Không thay cho `exp`; có thể không được cung cấp trong introspection. |
| **`nbf`** | *Not before*: thời điểm trước đó token không được chấp nhận nếu trường này được AS/profile hỗ trợ. | Dùng khi có chủ đích trì hoãn hiệu lực; không giả định token nào cũng có `nbf`. |
| **Activation time** | Thời điểm token bắt đầu hợp lệ theo chính sách. | Có thể trùng lúc phát hành hoặc muộn hơn nếu có `nbf`. |
| **Expiration** | Thời điểm không còn được phép dùng token vì hết hạn. | Token cũng có thể mất hiệu lực **sớm hơn** do revocation. |
| **Revocation** | AS chủ động làm token không còn được chấp nhận trước thời điểm hết hạn tự nhiên. | Với opaque token, introspection mới có thể phản ánh `active=false`. |
| **Clock skew** | Chênh lệch đồng hồ giữa AS, Client, RS và máy chủ cache. | Cần đồng bộ đồng hồ và giới hạn độ dung sai, tránh kéo dài thời hạn ngoài chính sách. |
| **Refresh token lifetime** | Chính sách tuổi thọ của refresh token, nếu AS phát refresh token. | Khác access token; có thể có hạn tuyệt đối, hạn không hoạt động hoặc rotation. |
| **Introspection cache TTL** | Khoảng RS giữ kết quả xác minh đã nhận từ AS. | **Không đồng nghĩa** thời hạn được cấp cho access token. |

### 2.1. Những con số biểu thị các khái niệm khác nhau

Giả sử AS phát token lúc **10:00:00**, thời hạn 300 giây và không có thời điểm bắt đầu trễ:

```text
issued_at      = 10:00:00
issued_lifetime= 300 seconds
expires_at     = 10:05:00
client.expires_in = 300 (được báo tại token response)
rs_cache_ttl   = 10 seconds (theo chính sách RS)
```

- Token có thể được chấp nhận trong khoảng thời gian trước **10:05:00**, nếu chưa bị thu hồi và các điều kiện quyền đều thỏa.
- RS chỉ lưu kết quả `active=true` tối đa 10 giây trong ví dụ, **không phải** 300 giây.
- Nếu AS thu hồi token lúc 10:02:00, trạng thái token tại AS không còn hoạt động dù `expires_at` là 10:05:00.
- Client có thể làm mới token trước 10:05:00 để tránh request hết hạn giữa chừng; **Client không được sửa `expires_in` từ 300 thành 3600 rồi coi token đã sống thêm**.

## 3. Ai quyết định thời hạn được cấp?

**Authorization Server** là nơi quyết định quyền và thời hạn phát hành. **Client có thể nêu nhu cầu**, nhưng một tham số do Client gửi không được tự động trở thành TTL được cấp nếu AS không có hợp đồng và chính sách cho phép. RS không được coi giá trị client tự gửi như `X-Token-TTL: 3600` là bằng chứng token vẫn hiệu lực.

AS thường xét đồng thời:

| Yếu tố | Câu hỏi AS cần trả lời | Ảnh hưởng có thể có đến TTL |
|---|---|---|
| **Loại Client** | Public Client hay confidential Client? Khả năng lưu token an toàn thế nào? | Client lưu trữ kém an toàn có thể cần TTL ngắn hơn và cơ chế refresh an toàn. |
| **Grant type** | Authorization Code + PKCE, Client Credentials, Device Authorization hay grant khác? | Quyền của người dùng/dịch vụ và cách xin lại token ảnh hưởng quyết định. |
| **Audience / tài nguyên đích** | Token dành cho API nào? | API nhạy cảm hoặc có dữ liệu giá trị cao có thể yêu cầu TTL chặt hơn. |
| **Scope được cấp** | Chỉ `tasks:read` hay có `tasks:delete`, `payments:write`? | Scope đặc quyền thường cần hạn ngắn và khả năng thu hồi nhanh. |
| **Rủi ro phiên** | Thiết bị tin cậy, xác thực mạnh, điều kiện rủi ro? | Hạn và yêu cầu xác thực lại có thể khác nhau. |
| **Chính sách tenant/tổ chức** | Có yêu cầu tuân thủ hoặc SLA thu hồi không? | Đặt hạn tối đa và quy tắc refresh/revoke. |
| **Khả năng sẵn sàng của AS** | Client có thể lấy token mới khi hết hạn không? | Phải thiết kế dự phòng và xử lý lỗi, không vì lo outage mà tự cấp TTL quá dài. |
| **Cơ chế token bị đánh cắp** | Bearer hay sender-constrained (mTLS/DPoP)? | Bảo vệ khỏi replay ảnh hưởng mô hình rủi ro nhưng không thay thế TTL phù hợp. |

**Không có một TTL mặc định bắt buộc cho mọi access token theo OAuth 2.0.** Ví dụ 5, 10 hay 15 phút thường thấy trong sản phẩm chỉ là cấu hình, **không phải quy định của tiêu chuẩn**. Quyết định thật phải dựa vào đánh giá rủi ro, yêu cầu nghiệp vụ và kiểm thử tải.

### 3.1. Một chính sách phát hành minh họa

```yaml
# Chỉ là chính sách nội bộ minh họa, không phải schema OAuth 2.0
tokenIssuancePolicy:
  defaultAccessTokenTtlSeconds: 600
  audienceRules:
    https://tasks-api.example.com:
      maxAccessTokenTtlSeconds: 600
    https://payments-api.example.com:
      maxAccessTokenTtlSeconds: 120
  scopeRules:
    tasks:read:
      maxAccessTokenTtlSeconds: 600
    tasks:delete:
      maxAccessTokenTtlSeconds: 120
    payments:write:
      maxAccessTokenTtlSeconds: 120
  maxPublicClientTtlSeconds: 300
  refreshPolicy:
    rotationRequiredForEligiblePublicClients: true
```

Giả sử Client công khai xin `tasks:read` cho Tasks API, chính sách trên có thể chọn `min(600, 600, 600, 300) = 300` giây. Nếu confidential Client xin `tasks:delete`, scope này có trần 120 giây. Cách lấy `min` chỉ minh họa **cơ chế trần TTL**: chính sách thực tế còn có các điều kiện phụ thuộc, chẳng hạn chặn cấp token khi xác thực chưa đủ mạnh.

**Điều quan trọng:** cấu hình trần TTL áp dụng cho **scope đã được cấp** và audience thực tế của token, không chỉ dựa vào requested scope do Client tự khai.

## 4. AS phát hành thời hạn như thế nào?

Ở thời điểm cấp token, AS nên xây dựng một kết quả phát hành nhất quán:

1. **Xác minh grant** và Client, ví dụ authorization code gắn với PKCE hoặc client authentication trong Client Credentials.
2. **Quyết định quyền thực cấp:** scope, audience, chủ thể và các giới hạn chính sách.
3. **Chọn thời gian hiệu lực:** tính `issued_at`, thời điểm bắt đầu nếu có và `expires_at` bằng đồng hồ đáng tin của AS.
4. **Tạo token:** phát opaque string có entropy cao và liên kết với metadata/trạng thái ở phía AS theo thiết kế.
5. **Lưu trạng thái và công bố kết quả:** persist đầy đủ trước khi token có thể được introspect, tránh trả token mà RS không kiểm tra được.
6. **Phản hồi token endpoint:** gửi access token và thông tin lifetime qua HTTPS; đánh dấu không cache phản hồi nhạy cảm.

### 4.1. Ví dụ Authorization Code + PKCE

Client đổi authorization code đã được AS cấp theo Authorization Code flow, kèm `code_verifier`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ac_demo&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=tasks-web&code_verifier=cv_demo
```

Ví dụ Client là public client; confidential client phải xác thực theo cách AS yêu cầu. `ac_demo` và `cv_demo` chỉ là placeholder; PKCE thực tế cần `code_verifier` đủ ngẫu nhiên và ràng buộc với authorization request trước đó.

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_73B_example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "rt_A2_example"
}
```

Trong phản hồi này:

- `expires_in=300` có nghĩa **300 giây**, không phải timestamp.
- `scope=tasks:read` là phạm vi **được cấp thực tế**; có thể nhỏ hơn yêu cầu ban đầu.
- `refresh_token` là tùy chọn, không phải mọi grant/Client đều được cấp.
- `access_token` là giá trị opaque: Client không thể suy ra thời gian/scope bằng cách giải mã chuỗi.

**Thời hạn thực tế không được kéo dài bởi cache hoặc giao diện Client.** Token Store/logic kiểm tra của AS vẫn giữ thời điểm hết hạn và có thể từ chối token trước hạn.

### 4.2. Ví dụ Client Credentials

Với backend chạy công việc định kỳ, không có người dùng trực tiếp:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-id-va-secret-demo>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=system-jobs%3Aread
```

Phản hồi có thể là:

```json
{
  "access_token": "opq_svc_7T_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "system-jobs:read"
}
```

Trong Client Credentials, AS xét quyền của **dịch vụ/Client**; không mặc định `sub` phải là một người dùng. RFC 6749 khuyến nghị **không phát refresh token** cho grant này: Client có thể xác thực tại token endpoint để xin access token mới khi cần. TTL của Client Credentials không tự động dài hơn hoặc ngắn hơn Authorization Code: phải dựa vào chính sách AS và rủi ro dịch vụ.

## 5. Phân biệt `expires_in`, `exp`, `iat` và `nbf`

Đây là lỗi rất dễ gặp khi tích hợp nhiều ngôn ngữ, framework hoặc cơ chế xác minh.

### 5.1. `expires_in` là khoảng thời gian

Trong OAuth token response, `expires_in` mang **số giây thời hạn access token** theo AS thông báo:

```json
{
  "access_token": "opq_demo",
  "token_type": "Bearer",
  "expires_in": 900
}
```

`900` giây tương đương **15 phút**. Client không được coi `900` là Unix timestamp hoặc 900 mili-giây. Khi lập kế hoạch refresh, Client nên dùng đồng hồ monotonic hoặc thời gian nhận phản hồi kèm biên an toàn; nếu có thể, lấy mốc từ lúc gửi request để tránh **ước lượng thời hạn còn lại quá dài** vì latency mạng.

Nếu AS không trả `expires_in`, Client phải dùng cơ chế thời hạn được AS tài liệu hóa, không tự giả định token sống vô hạn.

### 5.2. `exp` là thời điểm tuyệt đối

Trong JWT và metadata introspection theo RFC 7662, `exp` thường là **NumericDate/Unix epoch seconds**. Với các metadata được AS cung cấp tin cậy:

```json
{
  "active": true,
  "iat": 1893455700,
  "exp": 1893456000,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com"
}
```

Hiệu giữa hai giá trị trong ví dụ là:

```text
1893456000 - 1893455700 = 300 giây
```

Đây là dữ liệu minh họa; **không nên tự tính TTL là `exp - iat` trong mọi hệ thống**. AS có thể đặt `nbf` muộn hơn, rút ngắn hiệu lực, áp dụng chính sách linh hoạt hoặc không cung cấp `iat` trong introspection.

Quy tắc quan trọng ở RS là **không chấp nhận sau thời điểm hết hạn** theo hợp đồng xác minh. Đối với opaque token, `active` từ AS là điều kiện cần; nếu RS cũng nhận `exp` thì phải tôn trọng deadline này.

### 5.3. `nbf` và thời gian bắt đầu

Nếu token có `nbf`, RS không được chấp nhận token **trước** thời điểm đó, trừ độ dung sai đồng hồ nhỏ được cấu hình theo profile. Đối với opaque token, AS thường bao gồm điều kiện chưa đến `nbf` khi tính `active`; RS có thể kiểm thêm nếu nhận trường đó theo hợp đồng.

Không cần đưa `nbf` vào mọi token. Nếu AS phát token cho việc sử dụng ngay, thời điểm bắt đầu có thể là lúc phát hành.

### 5.4. Bảng đơn vị và nguồn dữ liệu

| Trường | Nơi thường gặp | Loại giá trị | Nguồn đáng tin |
|---|---|---|---|
| `expires_in` | Token response | Số giây (duration) | AS trả trực tiếp cho Client qua token endpoint tin cậy. |
| `exp` | Introspection/JWT | Unix timestamp tính bằng giây | Metadata từ AS hoặc JWT đã xác minh chữ ký và profile. |
| `iat` | Introspection/JWT | Unix timestamp tính bằng giây | AS/claims đã xác minh. |
| `nbf` | Introspection/JWT | Unix timestamp tính bằng giây | AS/claims đã xác minh. |
| `Date` HTTP | Response HTTP khi được cung cấp | Thời gian HTTP-date | Có thể hỗ trợ ước lượng độ trễ/chênh đồng hồ nhưng không thay hạn token. |

**Không** chuyển `exp` sang JavaScript milliseconds rồi lại so trực tiếp với `Date.now()` (mili-giây). Ví dụ:

```javascript
// Ví dụ kiểm tra đơn vị, không thay cho validator của Resource Server.
const expSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);
const remainingSeconds = Math.max(0, expSeconds - nowSeconds);
```

RS thực tế nên dùng thư viện OAuth/JWT đã được kiểm định; không tự tin một payload JWT chỉ vì mã JavaScript đọc ra được `exp`.

## 6. Token Store với thời hạn của opaque reference token

Một triển khai thường gặp là **reference opaque token**: AS tạo chuỗi bí mật ngẫu nhiên và liên kết với bản ghi trạng thái ở server. Ví dụ schema logic:

| Trường nội bộ | Giá trị minh họa | Vai trò |
|---|---|---|
| `token_digest` | HMAC/digest của token | Cho phép tra cứu mà không lưu token thô ở nơi dễ đọc khi kiến trúc hỗ trợ. |
| `client_id` | `tasks-web` | Client đã nhận token. |
| `subject_id` | `user-42` | Chủ thể của token trong grant có người dùng. |
| `scope` | `tasks:read` | Tập quyền thực cấp. |
| `audience` | `https://tasks-api.example.com` | Tài nguyên token được phép dùng. |
| `issued_at` | Thời điểm UTC | Thời gian phát hành. |
| `not_before` | Thời điểm UTC hoặc `null` | Điều kiện bắt đầu có hiệu lực. |
| `expires_at` | Thời điểm UTC | Deadline hết hạn. |
| `revoked_at` | `null` hoặc timestamp | Vô hiệu hóa trước hạn khi cần. |
| `grant_id` | `grant-42` | Liên kết authorization/refresh grant theo thiết kế. |

Đây **không phải** schema được RFC bắt buộc. Opaque token không nhất thiết là reference token trong database; AS có thể triển khai bằng storage/định dạng khác. Yêu cầu an toàn là AS có khả năng đánh giá token còn hoạt động không và cung cấp metadata nhất quán cho RS được phép introspect.

### 6.1. Đánh giá trạng thái ở AS

Pseudocode minh họa:

```text
function isActiveToken(record, now, currentPolicy):
    if record does not exist:
        return false
    if record.revokedAt is not null:
        return false
    if now >= record.expiresAt:
        return false
    if record.notBefore is not null and now < record.notBefore:
        return false
    if record.grantOrClientIsDisabledUnderPolicy(currentPolicy):
        return false
    return true
```

Pseudocode chỉ mô tả ý tưởng. AS có thể áp dụng thêm chính sách tenant, subject status hoặc giới hạn authorization grant. Việc AS trả `active=true` không tự động cấp quyền cho **mọi RS**; RS vẫn kiểm tra audience, scope và quyền nghiệp vụ.

### 6.2. Ghi token trước khi trả cho Client

Hệ thống phân tán cần tránh tình trạng AS trả token rồi RS introspect ngay nhưng replica/token store chưa nhìn thấy bản ghi. Có thể dùng ghi bền vững trước response, thiết kế consistency hoặc routing phù hợp. Nếu token được phát cùng response HTTP 200 nhưng AS nội bộ chưa ghi trạng thái thành công, đây là lỗi phát hành token, không nên “cho token tạm hợp lệ” tại RS.

### 6.3. Dọn record sau expiration

Token có thể bị từ chối **trước khi** job cleanup xóa vật lý record đã hết hạn. Không xóa ngay nếu audit, revocation tombstone hay liên kết grant còn cần. Đồng thời không được coi bản ghi còn tồn tại là token còn hoạt động: **`expires_at` vẫn là điều kiện hiệu lực**.

## 7. Resource Server xác minh thời hạn qua introspection

RS nhận opaque token qua header Bearer:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_73B_example
```

RS gửi introspection request tới AS tin cậy, với credential riêng của RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_73B_example&token_type_hint=access_token
```

Khi token còn hoạt động, AS có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Khi token hết hạn, bị thu hồi hoặc không được chấp nhận, phản hồi thông thường:

```json
{
  "active": false
}
```

Theo **RFC 7662**, `active` là trường bắt buộc; `exp`, `iat`, `scope`, `aud` và các metadata khác có thể không xuất hiện hoặc được AS giới hạn vì chính sách thông tin. Vì vậy:

- RS **không giả định `exp` luôn có** trong mọi introspection response.
- Nếu hợp đồng tích hợp yêu cầu `exp` mà AS không trả, RS phải **từ chối theo chính sách/đánh dấu lỗi tích hợp**, không tự tạo hạn tùy ý.
- Nếu AS không cung cấp `exp` nhưng policy RS vẫn được phép dựa trên `active`, cache introspection phải có TTL ngắn, giới hạn rõ ràng và phù hợp rủi ro; không cache `active=true` vô hạn.
- RS phải so khớp **đúng issuer tin cậy, audience, scope và quyền nghiệp vụ**. `active=true` chưa đủ để gọi API.

Không cho Client tự truyền `X-Expires-At` hoặc `X-Token-TTL` để RS nới hạn. Metadata chỉ đáng tin khi nhận từ AS đã xác thực/ủy quyền hoặc nguồn xác minh được phê duyệt.

### 7.1. Thời hạn ở AS và thời hạn RS quan sát được

Với opaque token, AS có thể thay đổi trạng thái ngay khi revoke, nhưng RS dùng **cache introspection** có thể tiếp tục tin `active=true` đến khi cache hết hạn hoặc được invalidated. Do đó:

- **Token lifetime** quyết định hạn cuối.
- **Revocation** có thể kết thúc quyền sớm.
- **Cache TTL** giới hạn độ tươi của kết quả xác minh tại RS.
- **Propagation delay** (khi dùng sự kiện invalidation/replication) có thể ảnh hưởng tới lúc các RS cùng nhìn thấy token không còn hoạt động.

Cần kiểm thử độ trễ từ lúc AS xác nhận revocation đến khi RS ngừng chấp nhận token theo SLA sản phẩm.

## 8. TTL cache introspection: không bao giờ kéo dài hạn token

Một RS gọi introspection cho mỗi request có thể tăng latency và phụ thuộc vào AS. Cache kết quả có kiểm soát giúp giảm tải nhưng phải giới hạn đúng hạn hiệu lực.

Nếu AS cung cấp `exp` đáng tin:

```text
now                    = current_time_at_RS
remaining_lifetime     = exp - now
positive_cache_ttl     = max(0, min(policy_cache_ttl, remaining_lifetime - safety_margin))
```

Trong đó `safety_margin` là biên bảo vệ ngắn theo yêu cầu đồng hồ/latency, không phải quyền kéo dài token. Nếu kết quả âm `active=false` được cache, phải có **negative cache policy riêng**, có thể ngắn hơn theo rủi ro và cách AS xử lý token không hoạt động.

**Ví dụ:**

| Bối cảnh | Hạn còn lại của token | TTL policy RS | TTL cache dương phù hợp |
|---|---:|---:|---:|
| Token còn 5 phút | 300 giây | 20 giây | Tối đa 20 giây, trừ biên an toàn nếu có. |
| Token sắp hết hạn | 8 giây | 20 giây | Tối đa 8 giây, thường ngắn hơn nhờ safety margin. |
| Token hết hạn | 0 giây | 20 giây | 0 giây; không cache trạng thái dương. |
| Không có `exp` | Không xác định từ response | 20 giây | Theo policy riêng đủ thận trọng và hợp đồng AS. |

**Không dùng `expires_in` mà Client tự gửi để quyết định cache RS.** RS dựa trên metadata đáng tin AS hoặc hợp đồng xác minh riêng.

### 8.1. Cache key, ngữ cảnh và tính nhất quán

Cache key không nên chỉ là `token → allowed=true` dùng chung cho mọi API. Cần phân biệt nguồn AS/tenant và quyền introspection client, đồng thời kiểm tra audience/scope **ở mỗi request**:

```text
cache key (khái niệm):
  secure_token_digest + trusted_AS_partition + introspection_visibility_context

cache value:
  active, aud, scope, iss, exp, verified_at, cache_deadline

on API request:
  get verified metadata
  require cache not expired
  require current API audience
  require required scope and resource permission
```

Nếu RS cache kết luận `allowed=true` cho Tasks API rồi dùng lại cho Billing API, token có thể bị dùng sai audience. Nếu scope/quyền thay đổi, cache phải có TTL hoặc invalidation phù hợp.

### 8.2. Race giữa expiration/revocation và cache

Giả sử RS gửi introspection lúc 10:01:59, AS trả `active=true` ngay trước khi token bị thu hồi lúc 10:02:00; response về RS sau sự kiện invalidation. Nếu RS ghi cache cũ không có kiểm soát, token có thể tiếp tục được chấp nhận. Thiết kế có thể dùng version/epoch, cache generation, invalidation bền vững hoặc TTL ngắn để giới hạn trường hợp này.

Sự kiện invalidation bị mất cũng phải được tính: **cache TTL** là hàng rào cuối nếu các cơ chế cập nhật chủ động không hoạt động, trừ khi có truy vấn trạng thái online bắt buộc.

## 9. Refresh token và thời hạn phiên đăng nhập

**Access token** là chứng cứ để gọi RS trong thời hạn ngắn. **Refresh token**, nếu AS cấp, giúp Client xin access token mới mà không phải luôn yêu cầu người dùng đi lại toàn bộ luồng ủy quyền. Hai token có **thời hạn và rủi ro khác nhau**.

### 9.1. Refresh token không có TTL chuẩn chung

OAuth 2.0 không ấn định mọi refresh token phải sống bao lâu. AS có thể áp dụng:

- **Absolute lifetime:** không dùng được sau một thời điểm cố định, dù Client vẫn hoạt động.
- **Idle timeout / inactivity lifetime:** hết hạn nếu không được sử dụng trong khoảng thời gian cho phép.
- **Refresh token rotation:** mỗi lần refresh, AS cấp token mới và làm token trước không còn hợp lệ theo chính sách.
- **Sender constraint:** gắn token với khóa/chứng chỉ Client để giảm nguy cơ reuse bởi người lấy trộm.
- **Grant/session validity:** ngừng chấp nhận khi authorization grant, user session hay Client bị vô hiệu theo chính sách.

Các cơ chế này có thể kết hợp nhưng phải được định nghĩa rõ. Theo **RFC 9700**, refresh token cho public client cần được bảo vệ trước replay bằng cơ chế sender-constrained hoặc rotation theo yêu cầu áp dụng; cách triển khai cụ thể phụ thuộc kiến trúc và profile bảo mật.

### 9.2. Yêu cầu refresh và scope

Ví dụ refresh token đã cấp hợp lệ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_A2_example&client_id=tasks-web&scope=tasks%3Aread
```

Ví dụ giả định public client; confidential client phải tự xác thực theo phương thức AS yêu cầu. AS kiểm tra refresh token/grant, trạng thái Client, quyền hiện hành và giới hạn scope; **refresh không cho phép mở rộng scope vượt authorization grant ban đầu**. Nếu AS cho phép, token mới có `expires_in` mới và có thể đi kèm refresh token mới theo rotation.

### 9.3. Thời hạn của session khác token

Người dùng có thể đã đăng nhập ở AS nhưng access token hiện tại hết hạn; Client có thể xin token mới nếu còn grant/refresh hợp lệ. Ngược lại, logout phía Client không mặc nhiên làm mọi access token/refresh token ở bản sao khác bị thu hồi. Hệ thống cần định nghĩa riêng thời hạn:

| Thứ được quản lý | Ai kiểm soát chính | Tác dụng |
|---|---|---|
| Access token | AS; RS thực thi xác minh | Quyền gọi API trong thời gian giới hạn. |
| Refresh token | AS; Client phải lưu an toàn | Khả năng xin access token mới theo grant. |
| User session | Hệ thống xác thực/ứng dụng | Trạng thái đăng nhập của người dùng. |
| Consent/grant | AS và chính sách cấp quyền | Phạm vi ủy quyền có thể tiếp tục được sử dụng. |
| Introspection cache | RS/Gateway | Bản sao tạm thời của đánh giá token. |

Không dùng một tham số `sessionTimeout` để suy ra mọi loại token và cache có chung thời hạn.

## 10. Client làm mới access token khi nào?

Client không nên đợi tới thời điểm chính xác token hết hạn rồi mới xin token mới: request có thể đang truyền trên mạng hoặc có nhiều request đồng thời. Nhưng cũng không nên refresh **trước mỗi API call** khiến AS chịu tải không cần thiết.

Một cách lập lịch:

```text
remaining = expires_in_at_response - elapsed_time_since_request_start
refresh_ahead = min(configured_refresh_margin, fraction_of_original_ttl)
refresh_when_remaining <= refresh_ahead
```

Đây chỉ là nguyên tắc minh họa; trong thực tế cần dùng **monotonic elapsed time** cho thời lượng, giới hạn giá trị âm và tránh gọi đồng thời quá nhiều lần. Bảo đảm Client không vượt lifetime của AS khi ước lượng thời điểm hết hạn. Nếu token response không có `expires_in`, phải dùng cơ chế chính thức AS cung cấp.

### 10.1. Tránh “refresh storm”

Nếu một trăm worker dùng cùng credential và access token hết hạn cùng lúc, AS có thể nhận đồng thời hàng trăm request xin token. Có thể:

1. Dùng **single-flight** cho mỗi cache key/Client: một tiến trình làm mới, các tiến trình khác dùng kết quả.
2. Thêm **jitter có giới hạn** cho thời điểm refresh trước hạn, nhất là nhiều Client Credentials worker độc lập.
3. Giới hạn retry và dùng backoff với lỗi tạm thời.
4. Đặt timeout và circuit breaker để không khuếch đại sự cố AS.
5. Khi refresh thất bại, **không tự thay đổi TTL**; nếu token cũ đã hết hạn thì ngừng gửi token đó.

Lỗi `invalid_grant` có thể nghĩa refresh token/grant không còn hợp lệ; Client cần xử lý theo giao thức và chính sách đăng nhập, không retry vô hạn với cùng credential.

### 10.2. Khi API trả `401 invalid_token`

Token có thể bị revoke trước `expires_in`, vì vậy Client phải xử lý 401 phù hợp. Nếu được phép refresh, Client có thể thử lấy token mới theo giới hạn rõ ràng rồi **thực hiện lại request một cách an toàn**, tránh lặp vô hạn và tránh tự gửi lại các thao tác không idempotent gây tác động kép.

**403 insufficient_scope** khác 401: nếu token hiện tại thiếu quyền, refresh với cùng grant thường không tự cấp thêm scope; có thể cần luồng cấp quyền mới theo chính sách.

## 11. Thời hạn, revocation và giới hạn chấp nhận token

Thời hạn ngắn giảm cửa sổ tác hại của bearer token bị lộ, nhưng **không thay cho revocation** khi sản phẩm cần chặn nhanh hơn `exp`.

Ví dụ:

```text
10:00:00  AS phát opaque access token; exp = 10:05:00
10:00:01  RS introspect -> active=true; cache kết quả 30 giây
10:01:59  Sau khi cache cũ hết hạn, RS introspect lại -> active=true; cache 30 giây
10:02:00  Người dùng logout; AS thu hồi token
10:02:02  Request mới tới RS
10:02:02  Nếu RS còn cache active=true hợp lệ, có thể vẫn cho qua
10:02:29  Cache mới hết hạn / bị invalidated; RS introspect -> active=false
10:05:00  Dù không revoke, token cũng đã hết hạn tự nhiên
```

Mốc thời gian chỉ để minh họa tình huống cache: cache đầu tiên hết hạn từ 10:00:31, còn cache mới tạo lúc 10:01:59 sống đến khoảng 10:02:29 nếu không bị invalidated sớm. Trong một hệ thống thật, deadline của entry cache phụ thuộc thời điểm kiểm tra gần nhất, TTL và chính sách vô hiệu hóa.

Để tránh nhầm, xét hai trường hợp:

- **Token hết hạn:** RS không được chấp nhận sau `exp`, kể cả cache `active=true` chưa được chủ động vô hiệu.
- **Token bị thu hồi:** AS có thể biết ngay, nhưng RS chỉ biết khi introspection mới hoặc cập nhật cache đủ tin cậy. Nếu SLA đòi chặn trong tối đa 10 giây, cache dương 60 giây không có invalidation đáng tin cậy sẽ không đạt yêu cầu.

Đối với **JWT access token xác minh offline**, RS không cần introspection cho mọi request nhưng không biết revocation của AS nếu không có denylist/truy vấn trạng thái khác. Một JWT sống 15 phút có thể tiếp tục được chấp nhận đến `exp` khi chỉ kiểm chữ ký và thời hạn. Với opaque token, lợi ích của introspection phụ thuộc **tần suất kiểm tra** và tính đúng đắn của cache.

## 12. Cân bằng TTL và khả năng chịu lỗi

Thời hạn là tham số an ninh và vận hành. Nếu AS tạm thời ngừng phát token, Client có thể vẫn có access token chưa hết hạn và RS có thể phục vụ request theo chính sách; nhưng khi token hết hạn, việc xin mới sẽ thất bại nếu không có phương án phục hồi.

| Chiến lược | Lợi ích | Đánh đổi cần quản lý |
|---|---|---|
| TTL ngắn | Giới hạn khoảng token bị lộ có thể còn hoạt động. | Tăng tần suất xin token/refresh, phụ thuộc AS nhiều hơn. |
| TTL dài | Giảm token endpoint traffic, ít refresh hơn. | Tăng cửa sổ token bị đánh cắp/cấp quyền cũ tiếp tục hiệu lực nếu không có revocation mạnh. |
| Introspection mỗi request | Nhận trạng thái AS mới nhất ở mỗi lần kiểm tra thành công. | Tăng latency và phụ thuộc AS khi xử lý request. |
| Introspection cache ngắn | Giảm tải AS, vẫn kiểm tra lại thường xuyên. | Có độ trễ revocation tối đa theo TTL và sự cố cache. |
| Cache dài + invalidation | Có thể có hiệu năng tốt nếu sự kiện được phát đầy đủ. | Mất/race sự kiện có thể tạo cửa sổ dài; cần TTL dự phòng và kiểm thử. |
| JWT offline + TTL ngắn | RS ít phụ thuộc AS khi xử lý request. | Revocation nhanh cần cơ chế trạng thái bổ sung; RS phải quản lý khóa/claims. |

**Fail closed:** nếu RS chưa có kết quả introspection còn hiệu lực và AS không đáp ứng, RS phải từ chối request được bảo vệ và trả lỗi dịch vụ phù hợp, ví dụ `503`. Không coi timeout là `active=true`; không gọi `active=false` khi thực ra AS bị lỗi và chưa xác minh được token.

**Không kéo dài token để “chữa” outage** bằng cách gán expiration mới ở RS. Nếu chính sách cần tăng thời hạn trong tương lai, AS phải phát token mới theo quyết định đã phê duyệt và hệ thống kiểm thử hệ quả bảo mật.

### 12.1. Đồng hồ và sai lệch thời gian

- Đồng bộ đồng hồ máy chủ AS/RS bằng cơ chế vận hành tin cậy; quan sát độ lệch, điều chỉnh sai lệch kéo dài.
- Dùng cùng đơn vị khi so `exp` (giây) với timestamp hệ thống; nếu hệ thống dùng mili-giây thì chuyển đổi **một lần có chủ đích**.
- Với JWT, một dung sai nhỏ (leeway) có thể được cấu hình cho `nbf`/`exp` để xử lý sai lệch, nhưng **không nên tạo khoảng sống thêm dài** làm hỏng yêu cầu TTL.
- Với opaque token, AS là nguồn đánh giá `active`; RS không nên dùng clock skew làm lý do bỏ qua `active=false`.
- Đừng suy đoán expiration dựa trên thứ tự sự kiện log giữa các máy có đồng hồ lệch nếu chưa quy về cùng chuẩn thời gian.

## 13. Quy trình quyết định TTL ở Authorization Server

Khi thiết kế thực tế, có thể tách TTL policy khỏi luồng token endpoint để mọi grant đều tuân thủ giới hạn thống nhất.

### 13.1. Đầu vào và kết quả mong muốn

```text
IssuanceContext {
    authenticated_client
    grant_type
    subject_or_service
    granted_scope_set
    approved_audience_set
    assurance_or_risk_context
    tenant_policy
}

IssuanceDecision {
    allow_or_deny
    access_token_lifetime_seconds
    refresh_token_policy_if_eligible
    reason_code_for_audit
}
```

### 13.2. Pseudocode lựa chọn thời hạn

```text
function decideAccessTokenLifetime(context, policy):
    assert context.grantIsValid
    assert context.clientIsAllowed
    assert context.audienceIsApproved
    assert context.grantedScopesAreApproved

    lifetime = policy.baseLifetimeForGrant(context.grantType)

    lifetime = min(lifetime, policy.maxForClient(context.client))
    lifetime = min(lifetime, policy.maxForAudience(context.audience))
    lifetime = min(lifetime, policy.maxForScopes(context.scopes))
    lifetime = min(lifetime, policy.maxForTenant(context.tenant))
    lifetime = min(lifetime, policy.maxForRisk(context.risk))

    if lifetime <= 0 or context.riskRequiresReauthorization:
        return DENY_OR_REQUIRE_ADDITIONAL_AUTHORIZATION

    issuedAt = trustedNow()
    expiresAt = addSecondsSafely(issuedAt, lifetime)

    return {
        allowed: true,
        issuedAt: issuedAt,
        expiresAt: expiresAt,
        accessTokenLifetimeSeconds: lifetime
    }
```

Tính `min` minh họa các trần TTL độc lập. Thực tế một số chính sách không kết hợp được theo `min` đơn giản, ví dụ grant cụ thể không cho scope nhạy cảm hoặc quy định xác thực mạnh; khi đó phải **từ chối** thay vì chỉ giảm TTL.

**Điều kiện phát hành:** khi đã commit trạng thái token, AS trả `expires_in` nhất quán với deadline thực. Một bug khiến Token Store giữ 5 phút nhưng response báo 60 phút sẽ làm Client liên tục dùng token đã hết hạn, gây nhiều 401. Ngược lại, response báo ngắn hơn deadline không cấp thêm quyền nhưng có thể gây refresh thừa.

### 13.3. Quyết định riêng cho nhiều audience

Nếu token được cấp cho nhiều API, AS phải xét rủi ro của **tất cả** audience/scope. Ví dụ token có thể gọi cả Tasks API và Payments API: nếu một API yêu cầu TTL ngắn, chính sách kết hợp nên tuân thủ giới hạn nghiêm ngặt hoặc tách token riêng theo audience.

Không chấp nhận một `resource` từ Client chỉ vì URL có vẻ hợp lệ. AS phải kiểm tra Client được yêu cầu audience đó, còn RS cần đối chiếu chính xác audience nhận được.

## 14. Mã lỗi và phản ứng của từng bên

| Tình huống | Tín hiệu | Hành vi phù hợp |
|---|---|---|
| Access token chưa hết hạn, đúng audience/scope, đủ quyền | `active=true` và metadata hợp lệ | RS có thể phục vụ request. |
| Access token hết hạn | `active=false` ở introspection mới, hoặc `exp` quá hạn | RS từ chối, thường `401 invalid_token`. |
| Token bị thu hồi trước hạn | `active=false` khi AS đã ghi nhận | RS từ chối ở lần kiểm tra mới; tính cả cache. |
| Token chưa tới `nbf` | AS đánh giá chưa active hoặc JWT validator từ chối | Không chấp nhận trước thời gian bắt đầu. |
| Token còn hạn nhưng sai audience | `aud` không khớp RS | Từ chối như token không dùng được ở API này, thường `401`. |
| Token còn hạn nhưng thiếu scope | `scope` không có quyền thao tác | Thường `403 insufficient_scope`. |
| Token hợp lệ nhưng user không có quyền trên bản ghi | Policy nghiệp vụ từ chối | Thường `403` hoặc `404` theo chính sách tiết lộ tài nguyên. |
| AS introspection timeout/5xx, cache miss | Chưa có kết quả xác minh | Fail closed; lỗi dịch vụ tạm thời phù hợp. |
| Client refresh token hết hạn/không còn hợp lệ | Token endpoint trả `invalid_grant` theo giao thức | Dừng retry vô hạn, xử lý đăng nhập/cấp quyền lại khi phù hợp. |

Ví dụ Bearer challenge cho access token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Lỗi thiếu scope khác với hết hạn:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Không tiết lộ metadata nhạy cảm như nội dung token, chủ thể nội bộ, lý do khóa tài khoản hoặc chính sách AS chi tiết trong response cho Client không được phép.

## 15. Ma trận kiểm thử thời hạn được cấp

Kiểm thử phải đo ở **AS, Client và RS**, không chỉ so chuỗi `expires_in` trong response.

| Nhóm | Bài kiểm thử | Kết quả mong đợi |
|---|---|---|
| Policy mặc định | Client/grant đủ điều kiện, không có giới hạn đặc biệt. | AS cấp TTL theo chính sách mặc định, không vượt trần. |
| Scope nhạy cảm | Token có `tasks:delete`, trần TTL thấp hơn đọc. | AS chọn lifetime chặt hơn hoặc từ chối nếu chưa đủ điều kiện. |
| Audience nhạy cảm | Token dành cho API thanh toán có lifetime tối đa 120 giây. | Không cấp token vượt giới hạn audience đó. |
| Public/Confidential | Hai Client có khả năng bảo vệ khác nhau. | TTL và refresh policy tương ứng cấu hình, không suy đoán chỉ từ loại Client. |
| `expires_in` | Token endpoint trả số giây, không phải timestamp. | Client tính thời điểm refresh đúng đơn vị. |
| `exp` và `iat` | Metadata có chênh lệch 300 giây theo ví dụ. | RS hiểu epoch seconds và không chấp nhận sau deadline. |
| `nbf` | Token có thời gian bắt đầu trong tương lai. | RS/AS từ chối trước mốc cho phép. |
| Expiry boundary | Request ngay trước, đúng tại và sau `exp`. | Không chấp nhận token hết hạn theo chính sách thời gian. |
| Clock skew | AS/RS lệch một lượng nhỏ. | Leeway giới hạn theo cấu hình; không kéo dài token tùy ý. |
| Introspection `active=false` | AS đã hết hạn/thu hồi token. | RS từ chối token, không kiểm thêm để cho qua. |
| Metadata thiếu `exp` | AS không trả `exp`, hợp đồng RS yêu cầu. | RS fail closed và báo lỗi tích hợp. |
| Caching gần expiry | RS cache kết quả positive khi token còn 5 giây. | Cache không sống quá hạn token. |
| Revocation trước hạn | AS revoke token giữa lifetime. | RS chặn sau lần kiểm tra mới hoặc invalidation, trong SLA đã cam kết. |
| Cache invalidation lỗi | Event bị mất hoặc đến muộn. | TTL và cơ chế dự phòng giới hạn trạng thái cũ. |
| Refresh trước hạn | Client refresh hợp lệ khi access token gần hết hạn. | AS cấp token mới với scope/lifetime đúng policy. |
| Refresh tăng scope | Grant chỉ có read nhưng Client xin write khi refresh. | Không được tăng scope ngoài grant. |
| Refresh token hết hạn | Client dùng refresh token không còn hợp lệ. | AS từ chối, Client xử lý `invalid_grant` hợp lý. |
| Client Credentials load | Nhiều service cùng lấy token lúc hết hạn. | Không tạo refresh storm làm hỏng AS. |
| AS outage | RS cache miss khi introspection lỗi. | Fail closed, không coi token active. |
| JWT so sánh | JWT đã hết `exp` dù chữ ký vẫn hợp lệ. | JWT verifier từ chối; không chỉ kiểm chữ ký. |
| Multi-tenant | Token đúng TTL nhưng sai tenant/audience. | RS từ chối theo issuer/audience/permission. |

**Điều cần đo:** độ lệch giữa TTL AS cấu hình và `expires_in` trả cho Client; tỷ lệ 401 do hết hạn; số refresh request/giây; p95/p99 token endpoint; tỷ lệ introspection cache hit; thời gian thực tế AS revoke → RS chặn; lỗi do đồng hồ lệch và policy mismatch.

Trong kiểm thử tải, dùng token giả/test đã được AS cấp trong môi trường kiểm soát. Không đưa bearer token thật, refresh token hay client secret vào log/fixture công khai.

## 16. Case study: định thời hạn cho ứng dụng công việc

**Giả định sản phẩm:**

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Payments RS: `https://payments-api.example.com`.
- Client web `tasks-web` sử dụng Authorization Code + PKCE.
- Backend `batch-jobs` dùng Client Credentials.
- Opaque access token được kiểm qua introspection; RS có cache dương với TTL tối đa theo chính sách.

### 16.1. Chọn TTL cho từng trường hợp

| Tình huống giả định | Audience | Scope | TTL mẫu |
|---|---|---|---:|
| Người dùng xem task | Tasks API | `tasks:read` | 300 giây |
| Người dùng xóa task | Tasks API | `tasks:delete` | 120 giây |
| Batch job đọc task | Tasks API | `tasks:read` | 600 giây |
| Tạo lệnh thanh toán | Payments API | `payments:write` | 120 giây |

**Đây là các số để minh họa cách phân tầng rủi ro**, không phải cấu hình mặc định hoặc SLA khuyến nghị cho mọi hệ thống. Đối với thao tác thanh toán, có thể cần kiểm soát phiên, step-up authentication, bằng chứng giao dịch và quyền nghiệp vụ ngoài scope, chứ không chỉ rút ngắn TTL.

### 16.2. Luồng phát token và sử dụng

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Yêu cầu đọc công việc
    C->>AS: Grant hợp lệ, xin tasks:read
    AS->>AS: Xét Client, audience, scope, TTL=300s
    AS-->>C: Opaque access token + expires_in=300
    C->>RS: GET /tasks + Bearer token
    RS->>AS: Introspection qua kết nối bảo vệ
    AS-->>RS: active=true, aud, scope, exp
    RS->>RS: Kiểm tra audience/scope/thời hạn/quyền
    RS-->>C: 200 OK nếu mọi điều kiện đạt
    Note over C,AS: Gần hết hạn, Client có thể xin token mới theo grant
    C->>AS: Refresh token nếu được cấp và còn hiệu lực
    AS-->>C: Access token mới với TTL theo policy hiện hành
```

### 16.3. Ba tình huống phát sinh

**Tình huống A — token hết hạn ở giữa chuỗi request.** AS cấp token 300 giây; Client gửi một request khi chỉ còn 1 giây. RS nhận token sau `exp` và từ chối. **Cách xử lý:** Client làm mới sớm với margin hợp lý; nếu request bị 401, Client áp dụng refresh/re-authentication theo chính sách và retry có kiểm soát.

**Tình huống B — token bị thu hồi trước hạn.** AS phát token 300 giây lúc 10:00 và thu hồi lúc 10:02. RS có cache introspection 15 giây. **Cách xử lý:** đo thời gian RS ngừng chấp nhận token; nếu SLA chặn dưới 5 giây, cache 15 giây không có cơ chế invalidation được bảo đảm là không đủ.

**Tình huống C — token đúng hạn nhưng dành cho API khác.** Client cầm access token sống 300 giây dành cho Tasks API và gửi tới Payments API. **Cách xử lý:** Payments RS kiểm audience và từ chối, dù token còn hạn và cùng AS cấp. **Lifetime không thay audience hoặc scope.**

### 16.4. Tiêu chí đánh giá thiết kế

Một chính sách TTL phù hợp cần trả lời được: thời hạn trần do ai duyệt; scope/audience nào có trần riêng; Token Store và token response có nhất quán không; Client refresh thế nào; RS có chặn ở mốc `exp` không; cache có làm chậm revoke vượt SLA không; AS outage ảnh hưởng gì; token/credential có được bảo vệ khỏi lộ không.

## 17. Các lỗi hiểu và triển khai thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`expires_in=300` là timestamp 300.” | Đây là **khoảng 300 giây**; `exp` mới là mốc epoch giây khi có. |
| “`exp` luôn có trong opaque token.” | Opaque token không được RS tự đọc; `exp` có thể xuất hiện trong introspection tùy AS và hợp đồng. |
| “Token còn `exp` thì chắc chắn dùng được.” | Có thể bị revoke, sai audience, thiếu scope hoặc vi phạm policy tài nguyên. |
| “RS cache `active=true` 1 giờ thì token sống 1 giờ.” | Cache không được kéo dài hạn token; phải giới hạn theo expiration và chính sách TTL. |
| “Logout ở Client xóa token khỏi mọi RS.” | Chỉ xóa bản sao; cần thu hồi phía AS và xử lý cache RS để token bị từ chối. |
| “Chọn TTL dài sẽ giải quyết hoàn toàn AS outage.” | Có thể giảm số lần xin token nhưng làm tăng rủi ro; RS vẫn phải fail closed nếu không có xác minh hợp lệ. |
| “Public Client có thể đặt client secret để được token dài hơn.” | Public Client không có khả năng giữ secret lâu dài như confidential client; AS quyết định TTL theo chính sách thật. |
| “Scope được yêu cầu quyết định TTL.” | Phải dựa vào scope **được cấp thực sự** cùng audience/grant/rủi ro. |
| “JWT có chữ ký đúng thì không cần xét `exp`.” | JWT verifier phải kiểm `exp`, issuer, audience, token profile và các ràng buộc khác. |
| “Refresh token có cùng TTL với access token.” | Hai loại có chính sách, giới hạn và vai trò khác nhau. |
| “Client tự tăng `expires_in` làm token kéo dài.” | AS là nơi quyết định hiệu lực; Client không thể tự thay đổi trạng thái AS. |
| “AS mất kết nối nghĩa token có thể được chấp nhận để tránh lỗi.” | Khi không xác minh được và không có cache còn hợp lệ, RS phải fail closed. |

## 18. Câu hỏi tự kiểm tra

**1.** AS trả `expires_in=600`. Client nên hiểu thế nào?  
**Trả lời:** Access token được báo có thời hạn **600 giây** (10 phút), không phải một timestamp. Client cần ước lượng deadline với margin phù hợp và không tự kéo dài token.

**2.** Introspection trả `active=true` và `exp` còn 2 giây. RS muốn cache 30 giây. Có được không?  
**Trả lời:** Không được giữ kết quả dương quá thời hạn token. TTL cache phải bị chặn bởi `exp - now`, thường trừ biên an toàn.

**3.** Token chưa hết hạn nhưng AS đã thu hồi do phát hiện lộ Bearer token. RS nên làm gì?  
**Trả lời:** Khi introspection mới trả `active=false` hoặc có sự kiện invalidation đáng tin, RS từ chối token. Chính sách cache phải đáp ứng ngưỡng thu hồi đã cam kết.

**4.** Client Credentials token hết hạn, service có bắt buộc phải có refresh token không?  
**Trả lời:** Không. RFC 6749 khuyến nghị không cấp refresh token cho Client Credentials; confidential client có thể xác thực tại token endpoint để xin token mới.

**5.** Token `scope=tasks:read` và `aud=tasks-api` còn hạn nhưng người dùng yêu cầu đọc task không thuộc dự án mình. Có được cho qua không?  
**Trả lời:** Không. RS phải kiểm tra quyền trên task/dự án; lifetime, scope và audience không tự cấp quyền trên mọi object.

**6.** AS introspection không phản hồi và RS chưa cache token. Có thể mặc định token active vì `expires_in` từ Client nói còn 5 phút không?  
**Trả lời:** Không. Giá trị Client gửi không phải nguồn xác minh; RS phải fail closed và xử lý lỗi dịch vụ.

**7.** Khi AS đổi chính sách TTL từ 15 phút xuống 5 phút, token đã phát trước đó có tự hết hạn sớm không?  
**Trả lời:** Không nhất thiết. Phụ thuộc AS có thu hồi/rút ngắn trạng thái token cũ hoặc chỉ áp dụng cấu hình mới cho lần phát hành tiếp theo. Cần kế hoạch rollout và kiểm thử bảo đảm theo chính sách.

## 19. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, `expires_in`, access token, refresh token và các grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bảo vệ Bearer token, mã lỗi `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `exp`, `iat`, `nbf` và metadata xác minh opaque token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước thời hạn hết hạn tự nhiên.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): so sánh xác minh lifetime của JWT access token với opaque token.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): định nghĩa các claims thời gian `exp`, `iat`, `nbf` theo NumericDate.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo tài nguyên/audience.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ access/refresh token, hạn chế replay và quản lý grant an toàn.

**Điểm cần nhớ:** “Thời hạn được cấp” là quyết định của **Authorization Server tại lúc phát hành token** dựa trên Client, grant, scope, audience và chính sách rủi ro. `expires_in` báo thời lượng tính bằng giây cho Client; `exp` là thời điểm tuyệt đối khi metadata/profile hỗ trợ. Với opaque access token, Resource Server phải dựa vào **introspection đáng tin**, kiểm tra scope/audience/quyền nghiệp vụ và không dùng cache để kéo dài thời hạn hoặc bỏ qua revocation. Một thiết kế an toàn phải cân bằng **TTL ngắn, khả năng làm mới token, độ trễ thu hồi, đồng hồ và khả năng chịu lỗi**.
