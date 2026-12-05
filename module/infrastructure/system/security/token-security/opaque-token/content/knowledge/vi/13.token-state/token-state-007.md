# Thay đổi trạng thái của opaque access token

> **Chương:** Token state  
> **Bài học:** Thay đổi trạng thái  
> **Phạm vi:** OAuth 2.0 với opaque access token, Authorization Server (AS), Resource Server (RS), RFC 7662 và cơ chế thu hồi theo RFC 7009.  
> **Mục tiêu:** Nắm được các trạng thái logic của token, những sự kiện làm thay đổi hiệu lực, cách lưu và xử lý chuyển trạng thái an toàn, cùng giới hạn nhất quán giữa AS, cache và RS.

## 1. “Trạng thái token thay đổi” nghĩa là gì?

Một **opaque access token** thường là một chuỗi bí mật ngẫu nhiên mà client trình cho RS, ví dụ:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Token có thể giữ **nguyên cùng một chuỗi** từ lúc phát hành đến lúc hết hạn, trong khi **quyết định có được chấp nhận hay không** thay đổi theo thời gian. AS có thể lưu một bản ghi tham chiếu, trạng thái grant, thời điểm hết hạn, dấu mốc thu hồi hoặc quy tắc chính sách. RS hỏi AS qua **Token Introspection** và nhận thông tin phù hợp để quyết định quyền truy cập.

Ví dụ:

```text
09:00  AS cấp token T: còn hiệu lực tới 09:30.
09:03  RS introspect T -> active=true; request có thể được cho phép.
09:12  Quản trị viên thu hồi T ở AS.
09:13  RS introspect lại T -> active=false; request bị từ chối.
09:30  T đã qua hạn sử dụng, ngay cả khi không bị thu hồi trước đó.
```

Chuỗi `T` không bị sửa thành chuỗi khác khi bị thu hồi. **Thứ thay đổi là trạng thái, dữ kiện và chính sách mà các thành phần dùng để kiểm tra T**.

Cần phân biệt:

- **Trạng thái được lưu:** dữ liệu nội bộ như `revoked_at`, `expires_at`, `grant_status`, `client_disabled_at`.
- **Trạng thái hiệu lực tính toán:** AS xem token hiện có dùng được không, xét cả thời gian và các ràng buộc.
- **Trạng thái RS quan sát:** kết quả introspection hoặc bản cache mà RS đang có; có thể chậm hơn trạng thái mới nhất ở AS.

Ba khái niệm có thể khác nhau trong một khoảng thời gian ngắn, nhất là khi có cache, replica hoặc request đang chạy.

## 2. Những trạng thái logic cần mô hình hóa

Không có một enum trạng thái bắt buộc cho mọi OAuth 2.0 implementation. Một mô hình dễ học và dễ kiểm thử là:

| Trạng thái logic | Ý nghĩa | RS có nên chấp nhận? |
| --- | --- | --- |
| **Chưa tồn tại** | Token chưa được AS cấp hoặc chưa ghi thành công | Không |
| **Đã cấp, chưa có hiệu lực (pending)** | Token tồn tại nhưng `nbf` còn ở tương lai hoặc chưa đạt điều kiện kích hoạt | Không |
| **Đang hoạt động (active)** | Token được AS xem là hoạt động tại thời điểm kiểm tra | *Chỉ có thể* chấp nhận nếu còn đúng audience, scope và quyền nghiệp vụ |
| **Bị thu hồi (revoked)** | Đã có quyết định vô hiệu hóa token trước hạn | Không |
| **Hết hạn (expired)** | Đồng hồ đã tới hoặc qua `exp` | Không |
| **Đã dọn khỏi kho (purged)** | Bản ghi cũ được xóa theo chính sách lưu giữ | Không; không được phục hồi bằng cách nhận lại cùng token |

Đây là **mô hình logic**; AS không nhất thiết lưu `status: ACTIVE` hoặc chạy job chuyển bản ghi sang `EXPIRED`. Nó có thể tính `active` từ các timestamp và những cờ trạng thái mỗi khi introspect. `expired` và `revoked` cũng có thể cùng đúng theo nghĩa lịch sử: một token bị thu hồi lúc 09:12 vẫn hết hạn lúc 09:30.

Một sơ đồ đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Issued: Cấp và ghi token thành công
    Issued --> Pending: nbf ở tương lai
    Issued --> Active: Có hiệu lực ngay
    Pending --> Active: Đạt nbf và vẫn đủ điều kiện
    Pending --> Revoked: Thu hồi trước kích hoạt
    Pending --> Expired: Đã tới exp
    Active --> Revoked: Thu hồi hợp lệ
    Active --> Expired: Đã tới exp
    Revoked --> Purged: Hết hạn lưu giữ
    Expired --> Purged: Hết hạn lưu giữ
    Purged --> [*]
```

Sơ đồ chỉ thể hiện đường thông thường. Trong thực tế, token có thể bị vô hiệu do **grant**, **client** hoặc chính sách tài khoản thay đổi mà bản ghi token chưa hề bị cập nhật trực tiếp.

**Bất biến bảo mật quan trọng:** một token đã bị thu hồi không được trở lại hoạt động chỉ vì cache được xóa, ứng dụng restart hoặc request được gửi lại. Nếu cần cấp quyền mới, AS phải phát hành token mới theo một grant hợp lệ; không “mở khóa” lại bearer token cũ theo mặc định.

## 3. Sự kiện nào có thể thay đổi hiệu lực token?

Một token có thể thay đổi trạng thái do **thời gian**, **hành động chủ động**, hoặc **thay đổi phụ thuộc**.

| Sự kiện | Đối tượng thay đổi | Tác động thường gặp |
| --- | --- | --- |
| Cấp access token | Tạo bản ghi token/handle mới | Token có thể active ngay hoặc pending đến `nbf` |
| Đạt `not_before` (`nbf`) | Thời gian hiện tại thay đổi, không bắt buộc ghi DB | Pending có thể trở thành active nếu các điều kiện khác còn đúng |
| Đạt `expiration` (`exp`) | Thời gian hiện tại thay đổi | Token không được tiếp tục chấp nhận |
| Client yêu cầu revocation | Token hoặc grant được AS đánh dấu thu hồi theo chính sách | Token tương ứng inactive ở lần xác minh mới |
| Logout | Có thể ảnh hưởng session, grant, refresh token và/hoặc access token | Phạm vi phụ thuộc thiết kế; xóa cookie **không tự thu hồi** mọi access token |
| Refresh token bị thu hồi hoặc tái sử dụng trái phép | Refresh family/grant thay đổi | Ngăn cấp access token mới, có thể vô hiệu các access token liên quan theo chính sách |
| Client bị khóa | Trạng thái client hoặc grant thay đổi | Token của client có thể inactive nếu introspection xét tình trạng client |
| Tài khoản/tenant bị khóa | Trạng thái principal hoặc policy thay đổi | Có thể khiến token inactive hoặc bị RS từ chối ở tầng nghiệp vụ |
| Scope/quyền bị giảm | Grant/policy/ACL thay đổi | Token có thể bị thu hồi, metadata bị giới hạn, hoặc quyền đối tượng bị RS từ chối |
| Xóa bản ghi cũ | Storage cleanup | Token cũ không còn tra cứu được; không được coi là mới và hợp lệ |

**Không suy đoán hành vi logout hoặc thu hồi dây chuyền.** OAuth 2.0 có các giao thức riêng cho authorization, introspection và revocation; quan hệ giữa AS login session, refresh family và những access token đã cấp phụ thuộc chính sách AS.

## 4. State transition khác thời điểm hiệu lực

Có hai kiểu thay đổi rất khác nhau.

**Kiểu A – Thay đổi do đồng hồ.** Nếu AS lưu `nbf=10:05` và `exp=10:30`, từ 10:04:59 sang 10:05:00 không nhất thiết có `UPDATE access_tokens`. Một phép so sánh thời gian tại lần introspection kế tiếp đủ để thay đổi kết quả.

**Kiểu B – Thay đổi do lệnh nghiệp vụ.** Một lệnh thu hồi token có thể tạo giao dịch ghi `revoked_at`, tăng `version`, ghi audit và phát sự kiện vô hiệu cache. Bản thân việc ghi này không làm mọi RS lập tức biết kết quả.

```text
Đánh giá logic:
  token tồn tại
  AND chưa bị thu hồi
  AND grant/client còn được phép theo chính sách AS
  AND (nbf vắng mặt OR now >= nbf)
  AND now < exp
  AND các điều kiện AS bổ sung thỏa mãn
```

Công thức này là **mô hình triển khai tham khảo**, không phải yêu cầu bắt buộc của RFC 7662 cho mọi loại token. Quyết định cuối tại RS còn phải xét issuer, audience, scope, sender binding và ACL của tài nguyên.

### Mốc giới hạn thời gian

Nếu `nbf` và `exp` đều có mặt, cách kiểm không có leeway là:

```text
nbf <= now < exp
```

Tức **đúng tại `nbf`** token có thể bắt đầu dùng, còn **đúng tại `exp`** token không còn hợp lệ. Theo RFC 7662, `nbf`, `exp`, `iat` là các timestamp theo **giây Unix** khi được trả; không trộn với `Date.now()` tính bằng mili giây.

Nếu chính sách cho phép một lượng clock-skew leeway nhỏ, phải nêu rõ nó làm rộng cửa sổ được chấp nhận như thế nào. Với mốc kích hoạt nghiêm ngặt, không tùy tiện cho token hoạt động sớm.

## 5. Một bản ghi trạng thái token được thiết kế ra sao?

AS có thể dùng schema logic sau cho opaque reference access token:

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| `token_id` | `tok-913` | Định danh nội bộ, không phải bearer secret |
| `lookup_key` | HMAC của raw token | Tra cứu bí mật mà không cần lưu token thô |
| `client_id` | `storefront-web` | Client OAuth được cấp token |
| `subject_id` | `customer-42` hoặc null | Chủ thể nếu grant có người dùng |
| `grant_id` | `grant-610` | Liên kết đến grant cần kiểm tra khi áp dụng |
| `scope` | `orders:read` | Quyền đã được AS cấp |
| `audiences` | Orders API | Những RS có thể nhận token |
| `issued_at` | 09:00 UTC | Thời điểm phát hành |
| `not_before` | 09:05 UTC hoặc null | Hạn bắt đầu nếu có |
| `expires_at` | 09:30 UTC | Hạn kết thúc |
| `revoked_at` | null hoặc 09:12 UTC | Dấu mốc thu hồi chủ động |
| `revocation_reason` | `user_logout`, `admin_action` | Phục vụ audit nội bộ; không tiết lộ tự do cho RS/client |
| `version` | 2 | Phát hiện cập nhật cạnh tranh hoặc invalidation theo phiên bản |

Không dùng `token_id` tăng tuần tự làm access token có thể đoán được. Bearer token nên được sinh bằng **CSPRNG** đủ entropy và vận chuyển an toàn qua TLS. HMAC lookup giảm hậu quả lộ database, nhưng khóa HMAC và metadata vẫn cần được bảo vệ; các bản sao lưu cũng vậy.

Khi dùng token store đa vùng, chọn **nguồn sự thật** và xác định mức nhất quán cho lệnh phát hành/thu hồi. Không mặc nhiên mọi replica đã thấy bản ghi mới ngay lập tức.

## 6. Phát hành là chuyển trạng thái đầu tiên

Quy trình an toàn khi cấp opaque access token:

1. Xác thực client/grant theo cơ chế OAuth được hỗ trợ và kiểm chính sách scope/audience.
2. Chọn TTL, thời điểm `nbf` nếu cần và các ràng buộc sender.
3. Sinh handle ngẫu nhiên bằng CSPRNG, tính lookup key.
4. **Ghi trạng thái token thành công trước khi trả secret** cho client.
5. Chỉ sau khi commit, trả `access_token`, `token_type`, `expires_in` và metadata phản hồi token endpoint phù hợp.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token State Store
    C->>AS: POST /token, grant hợp lệ
    AS->>AS: Kiểm grant, scope, audience, TTL
    AS->>AS: Sinh secret handle và lookup key
    AS->>DB: INSERT token record (unique lookup key)
    alt Ghi thành công
        DB-->>AS: Commit
        AS-->>C: opaque access token
    else Ghi lỗi hoặc unique conflict
        DB-->>AS: Không commit
        AS->>AS: Thử handle mới khi collision, hoặc trả lỗi
        AS-->>C: Không phát hành secret chưa được lưu
    end
```

Nếu AS phản hồi token cho client **trước** khi transaction ghi trạng thái hoàn tất, client có thể nhận một token mà RS không bao giờ introspect được. Ngược lại, nếu trạng thái đã commit nhưng response tới client bị mất, có thể có một **token không đến được client**; hệ thống cần cơ chế dọn dữ liệu khi hết hạn, idempotency hoặc một chiến lược xử lý retry phù hợp theo token endpoint/grant.

Không dùng retry ngây thơ để phát hành hai token từ cùng một authorization code đã được sử dụng: token endpoint phải bảo đảm quy tắc một lần sử dụng của code và tính nhất quán của grant.

## 7. Thu hồi token là chuyển trạng thái một chiều

Thu hồi (*revocation*) làm token không còn được chấp nhận trước `exp`. Theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html), client được phép có thể gọi revocation endpoint:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <oauth-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>&token_type_hint=access_token
```

AS kiểm tra và phân quyền client theo cấu hình, xác định token/grant liên quan và đánh dấu thu hồi phù hợp. **Token không tồn tại hoặc đã bị thu hồi không phải lý do để một caller hợp lệ được phép dò trạng thái bằng lỗi khác biệt**; RFC 7009 có ngữ nghĩa phản hồi thành công không tiết lộ token vốn hợp lệ hay không.

### Vì sao thu hồi cần idempotent?

Client có thể gửi cùng yêu cầu hai lần do timeout hoặc retry. Sau lần đầu token đã bị thu hồi, lần sau không được làm token **trở lại hoạt động** hoặc tạo grant mới.

```text
Trước thu hồi:
  revoked_at = null

Yêu cầu thứ nhất:
  revoked_at = 09:12:04

Yêu cầu thứ hai:
  revoked_at vẫn = 09:12:04 (không hồi sinh, không cấp token mới)
```

Một bản ghi `revoked_at` giúp tính bất biến; có thể kèm `version` phục vụ cache invalidation và audit. Không cần trả `revocation_reason`, ID người dùng hay timestamp nội bộ ra response public.

### Phạm vi thu hồi

| Phạm vi | Mục tiêu | Điều cần làm rõ |
| --- | --- | --- |
| **Một access token** | Chặn chính handle token được chỉ định | Những token khác trong grant còn hoạt động không? |
| **Refresh token** | Ngăn client tiếp tục đổi lấy access token | Access token đã cấp có bị vô hiệu theo chính sách hay không? |
| **Refresh token family** | Chặn toàn bộ vòng rotation của một client/thiết bị | Tái sử dụng refresh token cũ được phát hiện/giải quyết thế nào? |
| **Authorization grant** | Rút quyền cấp token của client cho resource owner | Các access token liên kết có được AS đánh giá inactive không? |
| **Một phiên hoặc thiết bị** | Logout trên phạm vi có mục tiêu | Mapping từ session sang grant/token có đầy đủ không? |
| **Tất cả phiên của người dùng** | Xử lý rủi ro tài khoản hoặc logout mọi thiết bị | Có loại trừ service token không đại diện người dùng cuối không? |

Cách thu hồi refresh token ảnh hưởng access token phụ thuộc chính sách AS và loại token. Không mặc định “xóa cookie đăng nhập” hoặc “xóa một refresh token” đồng nghĩa thu hồi **mọi** access token.

## 8. Thay đổi trạng thái grant, client và tài khoản

Không phải mọi thay đổi hiệu lực cần `UPDATE` trực tiếp từng token.

Ví dụ khách hàng khóa một ứng dụng:

```text
Token T:
  client_id = storefront-web
  revoked_at = null
  exp = 09:30

Client storefront-web:
  disabled_at = 09:12

Nếu policy introspection kiểm client.disabled_at:
  từ 09:12, T có thể được đánh giá inactive
  dù token.revoked_at vẫn là null.
```

Tương tự:

- Thu hồi **grant** có thể làm nhiều access token liên quan inactive.
- Khóa **tài khoản** có thể vô hiệu token của người dùng theo chính sách; với `client_credentials`, không thể mặc nhiên suy có user cuối.
- Thay đổi **tenant membership/ACL** có thể khiến RS từ chối tài nguyên dù AS vẫn trả `active: true`; đây là thay đổi **quyền nghiệp vụ**, không nhất thiết là thay đổi trạng thái token.
- Thay đổi **scope được cấp trong tương lai** không được tùy tiện nâng quyền của các token cũ. Để tăng scope, cần một quyết định cấp quyền phù hợp và thường phát hành token mới.

Một mô hình tính hiệu lực có thể kiểm trạng thái token **và** grant/client trong mỗi introspection. Nếu hạ tầng không đọc được một trạng thái bắt buộc, không thể suy rằng nó “đang tốt”; phải xử lý như lỗi xác minh và **fail closed**.

## 9. RFC 7662 phản ánh chuyển trạng thái như thế nào?

Khi RS nhận opaque token, nó gửi token đến AS để introspect bằng một credential riêng và một endpoint đáng tin cậy:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Khi token còn hoạt động, AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

Sau khi token bị thu hồi, hết hạn hoặc chưa đạt điều kiện bắt đầu, AS thường trả:

```json
{"active": false}
```

**HTTP 200 từ introspection không đồng nghĩa `active: true`.** HTTP 200 chỉ nói request introspection được xử lý. Theo RFC 7662, trường `active` là bắt buộc, còn những metadata như `client_id`, `sub`, `aud`, `exp` là tùy chọn theo chuẩn. Nếu RS cần một trường để kiểm quyền, AS và RS phải có hợp đồng quy định trường đó được cung cấp; thiếu trường cần thiết thì RS không tự cho phép.

Với token inactive, AS không nên tiết lộ metadata chi tiết hoặc lý do thu hồi; token có thể không tồn tại hoặc caller không được biết trạng thái. Vì thế, RS **không thể suy** từ `active: false` rằng token bị thu hồi hay chỉ chưa tới `nbf`.

### RS phải kiểm nhiều hơn trạng thái

`active: true` không tự cho phép đọc mọi đơn hàng. RS vẫn phải kiểm:

1. Issuer đáng tin cậy, đúng audience của RS.
2. Scope phù hợp endpoint; thời điểm `exp`, `nbf` và ràng buộc sender nếu có.
3. Principal và quyền trên **đối tượng cụ thể** (owner/tenant/ACL).
4. Bất kỳ policy bổ sung nào được hệ thống quy định, ví dụ trạng thái client nếu AS không quản lý ở tầng introspection.

Các quyết định từ chối cũng khác nhau: token inactive thường dẫn đến `401 invalid_token`; token hợp lệ nhưng thiếu scope thường `403 insufficient_scope`; sai quyền đối tượng có thể `403` hoặc `404` theo chính sách che giấu; không xác minh được do AS lỗi thì thường là `503`.

## 10. Giao dịch chuyển trạng thái phải nguyên tử

Các sự kiện có thể xảy ra **đồng thời**: hai yêu cầu thu hồi, refresh token rotation cùng lúc, token sắp hết hạn, hoặc một tiến trình đang phát hành trong khi quản trị viên khóa client. Nếu không xử lý atomic, hệ thống có thể ghi trạng thái mâu thuẫn hoặc vô tình hồi sinh credential.

### Ví dụ SQL cập nhật một chiều

Pseudocode SQL sau giả định caller đã được **xác thực và phân quyền** thu hồi token; ở production cần transaction, phân tách tenant và kiểm quyền đúng mô hình:

```sql
-- Ví dụ: đánh dấu thu hồi chỉ nếu chưa bị thu hồi.
UPDATE access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :token_id
  AND revoked_at IS NULL;
```

Yêu cầu thứ hai sẽ cập nhật 0 dòng; đó có thể là trạng thái đã thu hồi, token không tồn tại hoặc không được caller biết. **Không phản ánh trực tiếp số dòng cập nhật ra public revocation response**, tránh dò token. Việc xác định quyền revocation phải được thực hiện trước và cùng phạm vi giao dịch thích hợp.

Nếu kho dữ liệu hỗ trợ compare-and-swap hoặc optimistic locking:

```sql
UPDATE access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :token_id
  AND version = :expected_version
  AND revoked_at IS NULL;
```

Khi cập nhật 0 dòng, hệ thống có thể đọc lại và phân biệt xung đột nội bộ để retry có giới hạn hoặc xác nhận token đã bị thu hồi. Không chạy một lệnh `UPDATE ... revoked_at = NULL` để “khôi phục” token cũ khi gặp xung đột.

### Race giữa cấp token và khóa grant

Tình huống:

```text
T1  Token endpoint kiểm grant còn active.
T2  Quản trị viên thu hồi grant.
T3  Token endpoint ghi token mới dựa trên kết quả kiểm cũ.
```

Nếu quy trình chỉ kiểm grant một lần trước khi ghi, token mới có thể xuất hiện sau lệnh thu hồi. Biện pháp có thể gồm **transactional check/lock**, grant version, compare-and-swap hoặc mọi introspection luôn kiểm trạng thái grant hiện tại. Cần xác định **linearization point** cho quyết định thu hồi và bảo đảm không có đường cấp quyền sau điểm đó mà không kiểm lại policy.

Không có một cơ chế đồng bộ duy nhất phù hợp mọi database; bất biến cần đạt là **grant đã bị thu hồi không thể tiếp tục cấp một access token sử dụng được** theo giới hạn nhất quán đã cam kết.

## 11. Ví dụ pseudocode quyết định trạng thái tại AS

Ví dụ sau giả định AS dùng opaque reference token, tra cứu qua HMAC và có grant store. Đây là mã mô tả **luồng logic**, không bao gồm HTTP endpoint, TLS, credential, secret manager, audit hoặc đầy đủ điều kiện OAuth.

```javascript
async function introspectOpaqueToken(rawToken, authenticatedRs) {
  // Caller introspection đã được xác thực và phân quyền.
  const lookupKey = hmacTokenLookup(rawToken);
  const token = await tokenStore.findByLookupKey(lookupKey);

  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);

  // Timestamp là integer Unix seconds trong dữ liệu nội bộ.
  if (
    token.revokedAt != null ||
    now >= token.expiresAt ||
    (token.notBefore != null && now < token.notBefore)
  ) {
    return { active: false };
  }

  // Phải lấy trạng thái grant đủ mới theo chính sách thu hồi.
  const grant = await grantStore.findById(token.grantId);
  if (!grant || grant.revokedAt != null) {
    return { active: false };
  }

  const client = await clientStore.findById(token.clientId);
  if (!client || client.disabledAt != null) {
    return { active: false };
  }

  if (!mayDiscloseTokenToRs(authenticatedRs, token)) {
    return { active: false };
  }

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: "https://auth.example.com",
    iat: token.issuedAt,
    nbf: token.notBefore ?? undefined,
    exp: token.expiresAt
  };
}
```

**Điều kiện tối quan trọng:** nếu `tokenStore`, `grantStore` hoặc `clientStore` timeout, lỗi kết nối hoặc trả dữ liệu không đáng tin, không được tùy tiện trả `active: true`. Nên để lỗi hạ tầng được phân biệt với `active: false` đã được xác minh. `active: false` không tiết lộ chi tiết lịch sử thu hồi cho caller.

Pseudocode giả định scope/audience đã được AS phê duyệt tại lúc phát hành. Nó không cho phép RS bỏ qua kiểm audience/scope/exp hoặc quyền nghiệp vụ của request.

## 12. Một lệnh thu hồi đi tới RS qua những lớp nào?

Cập nhật database **không đảm bảo** ngay lập tức mọi RS đã từ chối token. Có thể có nhiều bản sao:

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin/Client hợp lệ
    participant AS as Authorization Server
    participant S as Token State Store
    participant E as Event/Cache invalidation
    participant R as Resource Server
    participant X as RS Introspection Cache

    A->>AS: Thu hồi token T
    AS->>S: Ghi revoked_at / commit
    S-->>AS: Đã ghi thành công
    AS->>E: Phát sự kiện invalidation nếu có
    AS-->>A: Kết quả thu hồi
    E-->>X: Xóa cache T (có thể đến trễ)
    R->>X: Tra trạng thái T
    alt Cache đã bị xóa/hết TTL
        R->>AS: POST /introspect
        AS->>S: Tra cứu trạng thái mới
        S-->>AS: revoked
        AS-->>R: active=false
    else Cache active=true vẫn còn hiệu lực
        X-->>R: Metadata cũ
        Note over R: Có thể chấp nhận theo chính sách cache
    end
```

Nếu không có invalidation hoặc sự kiện bị trễ, RS có thể tiếp tục dùng bản `active: true` đã cache. Khi đó **trạng thái AS đã thay đổi** nhưng **quyết định RS chưa đổi**. Đây là sự đánh đổi giữa khả năng thu hồi nhanh và chi phí introspection.

### Hai thời điểm cần đo

- **Thời điểm commit thu hồi tại AS:** token/grant đã được lưu thành revoked trong nguồn sự thật.
- **Thời điểm tất cả RS liên quan ngừng chấp nhận:** kết quả thực tế ở biên API sau cache, replication và các request đang chạy.

Một mục tiêu “thu hồi trong 5 giây” phải nói rõ đo từ mốc nào tới mốc nào. Chỉ đo latency của truy vấn `UPDATE` không đại diện cho thời gian token thực sự hết quyền ở tất cả RS.

## 13. Caching làm trạng thái quan sát bị trễ

Có ít nhất bốn nơi có thể lưu trạng thái cũ:

| Lớp | Dữ liệu có thể cũ | Cần kiểm soát |
| --- | --- | --- |
| **Replica token/grant store** | `revoked_at` hoặc grant version | Replication lag, nhất quán đọc trên đường introspection |
| **Cache nội bộ AS** | Metadata/hiệu lực token | TTL, invalidation và version |
| **RS/Gateway introspection cache** | Kết quả `active: true` | TTL không vượt `exp`, chính sách thu hồi |
| **Cache ACL nghiệp vụ** | Owner, role, tenant membership | Chính sách độ mới quyền tài nguyên độc lập với token |

Ví dụ:

```text
10:00:00  RS hỏi AS: T active=true, exp=10:30.
10:00:05  AS commit revoked_at cho T.
10:00:10  RS cache cũ vẫn còn TTL 30 giây:
          T có thể tiếp tục được chấp nhận.
10:00:30  RS cache hết hạn, hỏi AS mới:
          active=false, request bị từ chối.
```

Một TTL tham khảo khi có `exp`:

```text
remaining = exp - now - safety_margin
cache_ttl = max(0, min(configured_max_ttl, remaining))
```

RS **vẫn phải kiểm `exp` khi cache hit**. Cache token có thể chứa `sub`, scope và audience nên phải được bảo vệ; không log raw token hoặc dùng token thô làm nhãn metric. Khóa tra cứu cache có thể dùng HMAC(token) và ngữ cảnh issuer/RS phù hợp.

**Negative caching cũng có đánh đổi.** Nếu token đang pending trước `nbf` và AS trả `active: false`, RS cache inactive quá lâu có thể từ chối token sau khi đã tới thời điểm kích hoạt. Không cache `active: false` lâu như mặc định cho mọi trường hợp; AS thường không tiết lộ lý do inactive nên RS không thể biết chính xác lúc token sẽ chuyển active.

## 14. Nhất quán đa vùng và tình huống cạnh tranh

Hệ thống phân tán có thể gặp:

**Trường hợp A – Replica AS cũ.** Một AS replica đã biết token revoked, replica khác còn đọc trạng thái active. Hai RS truy vấn hai replica gần nhau có thể nhận kết quả khác nhau. Nếu SLA thu hồi nghiêm ngặt, cần consistency/route đọc trạng thái phù hợp hoặc cơ chế invalidation tin cậy; không thể chỉ tăng replica rồi xem là an toàn.

**Trường hợp B – Introspection và thu hồi đồng thời.**

```text
T1: RS introspect -> active=true
T2: AS nhận và commit revocation
T3: RS bắt đầu thực thi request nghiệp vụ
```

RS có thể đã đưa ra quyết định từ dữ kiện trước thu hồi. Hệ thống phải định nghĩa liệu request **đang chạy** có được hoàn tất hay bị kiểm lại ở các hành động nhạy cảm. Không có một lời hứa “thu hồi tức thì tuyệt đối” chỉ bằng việc dùng opaque token.

**Trường hợp C – Refresh rotation song song.** Hai request dùng cùng refresh token cũ có thể tranh nhau phát hành token mới. AS cần giao dịch atomic hoặc compare-and-swap trên refresh family; phát lại token đã sử dụng có thể kích hoạt chính sách thu hồi family. Không cho phép hai nhánh refresh hợp lệ chỉ vì hai server chạy song song.

**Trường hợp D – Đồng hồ lệch.** Một replica cho rằng `exp` đã tới, replica khác chưa; hoặc `nbf` chưa đạt. Đồng bộ thời gian là yêu cầu vận hành quan trọng. Leeway nếu dùng phải nhỏ, có mục tiêu rõ và không phá yêu cầu thời gian nghiêm ngặt.

**Trường hợp E – Event invalidation bị mất.** Cache RS giữ `active: true` đến hết TTL. Vì vậy cache invalidation qua message broker nên được xem như **giảm độ trễ**, còn TTL hữu hạn bảo vệ tình huống event không đến.

## 15. Thay đổi trạng thái không đồng nghĩa thay đổi scope

Một lỗi dễ mắc phải là dùng một trạng thái `active` duy nhất để biểu diễn mọi khía cạnh quyền truy cập.

Ví dụ:

```text
Token T:
  active = true
  scope = orders:read
  aud = Orders API

Thao tác 1: GET /orders/123
  -> cần orders:read và quyền chủ đơn

Thao tác 2: POST /orders
  -> cần orders:write, token không có

Thao tác 3: GET /payments/123
  -> token sai audience
```

Trong cùng thời điểm, T **có thể active** nhưng chỉ một số request được phép. Khi quyền bị giảm, hệ thống có thể chọn:

- Thu hồi token/grant và yêu cầu cấp token mới với phạm vi quyền hiện tại.
- Đánh giá chính sách quyền nghiệp vụ tại RS mỗi request, dù token chưa đổi.
- Nếu AS triển khai metadata động qua introspection, bảo đảm thay đổi scope không tạo cơ chế **tăng quyền âm thầm** và hợp đồng với RS rõ ràng.

Tăng scope trên một bearer token đã cấp không nên diễn ra chỉ bằng sửa một field trong database vì ứng dụng yêu cầu. Quyền mới cần được phê duyệt qua quy trình cấp quyền thích hợp.

## 16. Xử lý sự cố: khi không xác định được trạng thái

RS có thể nhận kết quả sau từ AS:

| Kết quả introspection | Kết luận | Hành động của RS |
| --- | --- | --- |
| HTTP `200`, `{"active": true, ...}` | AS xem token active | Tiếp tục kiểm metadata, scope, audience và ACL |
| HTTP `200`, `{"active": false}` | AS xem token inactive hoặc không được tiết lộ trạng thái | Từ chối, thường `401 invalid_token` |
| HTTP `401` ở endpoint introspection | Credential của **RS** không hợp lệ | Fail closed; xử lý lỗi cấu hình/hạ tầng, không khẳng định token client sai |
| HTTP `5xx`, timeout, lỗi TLS | Chưa có quyết định tin cậy | Fail closed; thường phản hồi lỗi tạm thời cho client |
| HTTP `200` nhưng thiếu `active` hoặc sai schema | Phản hồi không hợp đồng | Không cho phép, báo lỗi tích hợp |
| Dữ liệu cache vẫn còn TTL và chưa quá `exp` | Có dữ kiện cũ theo chính sách đã định | Chỉ sử dụng nếu mức rủi ro/endpoints cho phép |
| Cache đã quá TTL hoặc token qua `exp` | Dữ kiện không còn dùng được | Không dùng để tiếp tục cấp quyền |

**Fail closed** nghĩa không thực hiện hành động được bảo vệ khi thiếu bằng chứng xác minh cần thiết. Nó không bắt buộc mọi lỗi phải là `401`. Một AS timeout là lỗi **không xác minh được**, khác với `active: false` đã được xác minh; RS thường trả `503` hoặc mã lỗi hạ tầng phù hợp.

Tại AS, nếu token store không sẵn sàng, không trả `active: true` từ một suy luận không có căn cứ. Đồng thời không biến mọi lỗi database thành một `active: false` yên lặng nếu việc này che khuất sự cố và khiến RS/client xử lý sai nguyên nhân.

## 17. Audit sự kiện trạng thái mà không rò credential

Các chuyển trạng thái chủ động như phát hành, thu hồi, vô hiệu grant hoặc khóa client cần được giám sát để truy vết sự cố.

Ví dụ sự kiện audit nội bộ:

```json
{
  "event": "access_token_revoked",
  "token_ref": "internal-token-913",
  "grant_ref": "internal-grant-610",
  "reason_code": "user_logout",
  "actor_ref": "authenticated-client-or-admin",
  "state_version": 3,
  "occurred_at": "2030-01-01T09:12:04Z",
  "correlation_id": "req-b7c2"
}
```

`token_ref` ở đây là **định danh nội bộ không phải bearer token**. Không log `access_token`, `refresh_token`, session cookie, client secret hoặc header `Authorization` thô. Nếu cần liên kết event với các request introspection, có thể dùng HMAC fingerprint được bảo vệ và retention giới hạn.

Các chỉ số hữu ích:

- Số token mới phát hành, pending, active theo thống kê và bị thu hồi (không đếm bằng cách log raw token).
- Tỷ lệ lỗi cấp phát do lưu DB, lỗi cập nhật revocation, xung đột transaction.
- Thời gian từ yêu cầu thu hồi đến commit ở AS.
- Thời gian từ commit thu hồi tới khi RS **thực tế** từ chối token (p95/p99 và giới hạn cam kết).
- Độ trễ replication, cache hit/miss, tỷ lệ introspection timeout/`5xx`.
- Sự kiện refresh-token reuse, grant bị vô hiệu và thay đổi client policy.

Không phải mọi trạng thái logic đều cần một event “token_expired” vật lý: nếu expiry được suy từ timestamp, việc đếm token hết hạn có thể dựa vào truy vấn/metric thích hợp mà không có job UPDATE mỗi giây.

## 18. Ví dụ hoàn chỉnh: trạng thái token trong Orders API

Giả sử:

```text
AS:         https://auth.example.com
RS:         https://api.example.com/orders
Client:     storefront-web
Scope:      orders:read
Audience:   https://api.example.com/orders
Issued:     10:00
Not-before: 10:05
Expires:    10:30
```

**Giai đoạn 1 – Đã cấp, chưa được dùng**

Lúc 10:02, token đã được phát hành nhưng `nbf=10:05`. AS nên trả `active: false`; RS từ chối. Việc client có được chuỗi token không đồng nghĩa nó có quyền dùng trước 10:05.

**Giai đoạn 2 – Đạt cửa sổ hiệu lực**

Lúc 10:06, AS trả `active: true` nếu grant/client và các điều kiện khác vẫn hợp lệ. RS kiểm đúng `aud` và `scope`, sau đó xác minh `customer-42` có quyền đọc đơn `123`.

**Giai đoạn 3 – Thu hồi chủ động**

Lúc 10:12, người dùng yêu cầu logout và sản phẩm có chính sách thu hồi token liên quan. AS đánh dấu token/grant inactive. Các RS cần thấy trạng thái mới, nhưng có thể còn độ trễ do cache.

**Giai đoạn 4 – Qua expiry**

Lúc 10:30, token đã quá `exp` bất kể chuỗi vẫn tồn tại trong máy client hoặc bản ghi vẫn lưu để audit. RS phải từ chối; không dùng cache active quá hạn.

| Thời điểm | Trạng thái logic | Kết quả RS mong đợi |
| --- | --- | --- |
| 10:02 | Pending do chưa tới `nbf` | Từ chối, thường `401` |
| 10:06 | Active nếu các điều kiện khác đúng | Có thể cho phép request đúng quyền |
| 10:11 | Active trước revocation | Có thể cho phép nếu đúng audience/scope/owner |
| 10:12 | Revoked tại AS | RS phải từ chối khi quan sát được trạng thái mới |
| 10:12:05 | RS có thể còn cache active | Theo TTL/invalidation đã cam kết; nguy cơ trạng thái cũ |
| 10:30 | Expired | Từ chối dù cache hoặc client vẫn giữ token |

Bài học của ví dụ là **thời gian**, **lệnh thu hồi** và **độ mới quan sát** là những yếu tố độc lập. Muốn đạt một yêu cầu bảo mật có thể kiểm chứng, phải mô tả chính xác cả ba.

## 19. Kiểm thử chuyển trạng thái và các bất biến

| Ca kiểm thử | Điều cần xác nhận |
| --- | --- |
| Sinh token và lưu DB thành công | Chỉ trả token sau khi ghi thành công |
| DB insert lỗi, unique conflict | Không trả secret không tra cứu được hoặc ghi đè token khác |
| Token chưa đến `nbf` | AS không coi active; RS từ chối |
| Đúng tại `nbf` | Có thể chuyển sang active nếu điều kiện khác hợp lệ |
| Đúng tại `exp` | Token hết hạn, không cho dùng |
| Thu hồi khi token active | Introspection mới phản ánh inactive |
| Thu hồi khi token pending | Không chuyển thành active khi `nbf` đến |
| Thu hồi lặp lại | Kết quả không hồi sinh token, không tiết lộ token tồn tại |
| Thu hồi trong khi phát hành/refresh | Giao dịch hoặc version không để grant đã revoke cấp quyền trở lại |
| Thu hồi grant nhưng token.revoked_at còn null | AS không bỏ qua kiểm grant nếu policy yêu cầu |
| RS đang cache active | Đo độ trễ từ revocation đến lần từ chối thực tế |
| RS cache inactive trước `nbf` | Không bị chặn vượt negative-cache TTL khi token có thể active |
| AS replica đọc trạng thái cũ | Phát hiện/giới hạn replication lag theo SLA |
| Token active nhưng thiếu scope | `403 insufficient_scope` hoặc chính sách API tương đương |
| Token active nhưng sai audience | Từ chối dù grant/client hợp lệ |
| Token đúng scope nhưng sai tenant | RS từ chối quyền nghiệp vụ |
| Introspection timeout, trả HTTP `401` hoặc schema lỗi | Không fail open; phân biệt với `active: false` |
| Token đã purged nhưng client vẫn gửi lại | Không tự coi là active hoặc tái sử dụng handle cũ |

Với bài toán ranh giới thời gian và chuyển trạng thái đồng thời, dùng **đồng hồ giả lập**, transaction/concurrency test và cách điều khiển replica/cache trong môi trường thử nghiệm. Đừng chỉ dựa vào test một request thành công và một request `401`.

## 20. Checklist thiết kế trước production

### Trạng thái và chính sách

- [ ] Có định nghĩa rõ `pending`, `active`, `revoked`, `expired` là logic hay giá trị được lưu.
- [ ] Phân biệt `active` introspection với quyền sử dụng endpoint và tài nguyên.
- [ ] Quy định quan hệ giữa access token, grant, refresh family, AS session, client và subject.
- [ ] Biết những sự kiện nào thu hồi **một token**, **một grant**, **một thiết bị** hoặc **mọi phiên**.
- [ ] Không có đường chuyển revoked/expired thành active bằng cách replay request hoặc restart.
- [ ] Không tăng quyền token cũ bằng cách sửa scope tùy ý.

### Giao dịch và nhất quán

- [ ] Cấp token chỉ sau khi commit trạng thái.
- [ ] Cập nhật thu hồi atomic, idempotent và có kiểm soát concurrency.
- [ ] Có quy tắc giải quyết race issuance/refresh/revocation.
- [ ] Đặt rõ yêu cầu consistency và replica lag khi introspect.
- [ ] Tính được TTL cache và thời gian thu hồi tới RS; có cơ chế invalidation khi cần.
- [ ] Không tái dùng cache đã hết TTL hoặc qua `exp`.

### Bảo mật và vận hành

- [ ] Sinh token bằng CSPRNG; lưu lookup hash/HMAC nếu phù hợp và bảo vệ secret.
- [ ] Introspection yêu cầu xác thực/phân quyền RS, dùng TLS và response tối thiểu.
- [ ] AS trả `active: false` cho token inactive nhưng không rò lý do; lỗi backend không biến thành `active: true`.
- [ ] RS kiểm issuer, audience, scope, expiry, binding và quyền nghiệp vụ độc lập.
- [ ] Có audit trạng thái với internal ID, không log raw bearer token.
- [ ] Đo revocation propagation, cache lag, lỗi transaction và hành vi fail closed.

## 21. Tự kiểm tra kiến thức

**Câu 1.** Token đã được AS cấp lúc 09:00, `nbf=09:05`. Lúc 09:03 client có chuỗi token, nó đã active chưa?

**Trả lời:** Chưa theo chính sách not-before. Việc cầm secret không đủ; AS/RS phải kiểm thời gian hiệu lực.

**Câu 2.** Token bị thu hồi lúc 09:12, nhưng chuỗi bearer trong client không thay đổi. Vì sao RS có thể từ chối?

**Trả lời:** AS đổi trạng thái/điều kiện hiệu lực; introspection mới phản ánh `active: false`. Cần tính tới cache/replica.

**Câu 3.** Phải có job cập nhật cột `status=EXPIRED` đúng `exp` không?

**Trả lời:** Không bắt buộc. AS có thể tính hết hạn trực tiếp từ timestamp trong mỗi lần introspect.

**Câu 4.** Một lệnh revocation bị gửi lại ba lần. Lần thứ ba có được kích hoạt lại token không?

**Trả lời:** Không. Thu hồi là chuyển trạng thái một chiều theo mặc định và phải idempotent.

**Câu 5.** AS vừa thu hồi grant nhưng bản ghi token chưa có `revoked_at`. RS có thể vẫn nhận `active: true` không?

**Trả lời:** Có thể nếu AS không kiểm trạng thái grant hoặc đọc trạng thái cũ. Thiết kế phải bảo đảm kiểm phụ thuộc phù hợp và giới hạn độ trễ theo SLA.

**Câu 6.** Introspection HTTP 200 và JSON `{"active": false}` nghĩa gì?

**Trả lời:** Lời gọi introspection thành công, token không được AS coi là active; không được suy ra nguyên nhân riêng.

**Câu 7.** Vì sao lệnh `UPDATE revoked_at` ở AS thành công chưa bảo đảm mọi RS từ chối ngay?

**Trả lời:** RS/cache/AS replica có thể vẫn giữ trạng thái trước thu hồi. Cần TTL, invalidation và nhất quán đủ mới.

**Câu 8.** Token active nhưng thiếu scope `orders:write` khi gọi `POST /orders`. Có phải AS phải chuyển trạng thái token thành revoked?

**Trả lời:** Không nhất thiết. Token có thể vẫn active cho các thao tác khác; RS từ chối request vì thiếu scope.

**Câu 9.** AS mất kết nối database và không biết token đã bị thu hồi chưa. Có thể trả `active: true` để tránh gián đoạn không?

**Trả lời:** Không khi dữ kiện trạng thái bắt buộc chưa xác minh được. Phải fail closed và xử lý lỗi hạ tầng đúng nghĩa.

**Câu 10.** Thu hồi token có thể tác động gì đến refresh token hoặc grant?

**Trả lời:** Phụ thuộc loại token và chính sách AS. Phải xác định rõ phạm vi thu hồi, không mặc định mọi token liên quan đều tự bị chặn ngay.

## 22. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò client, Authorization Server, Resource Server, grant, access token và scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, các điều kiện trạng thái, quyền introspection và cảnh báo về cache.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): endpoint và ngữ nghĩa thu hồi token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình Bearer token, `invalid_token`, `insufficient_scope` và yêu cầu bảo vệ credential.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): định nghĩa thời gian `nbf`, `iat`, `exp` khi dùng JWT; giúp đối chiếu ngữ nghĩa thời gian.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): ràng buộc token với tài nguyên/audience dự kiến.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): khuyến nghị bảo mật hiện đại, bao gồm xử lý refresh token và chống phát lại.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): ràng buộc access token với bên trình khi cần.

> **Kết luận:** Với opaque access token, **chuỗi token có thể không đổi nhưng hiệu lực thay đổi** do `nbf`, `exp`, revocation, grant/client hoặc chính sách. AS quản lý nguồn trạng thái và phản ánh kết quả qua introspection; RS chỉ cho phép request sau khi kiểm đủ token, audience, scope và quyền nghiệp vụ. Chuyển trạng thái an toàn đòi hỏi **thu hồi một chiều, cập nhật nguyên tử, kiểm soát race condition, cache có TTL và độ trễ nhất quán được đo**.
