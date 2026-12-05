# Trạng thái expired của opaque access token

**Chương:** Token state  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **expired** là trạng thái một token **đã đi qua thời điểm hết hiệu lực** do Authorization Server (AS) quy định. Nếu token mang quyền truy cập dưới dạng **opaque access token**, chính chuỗi token không thể cho Client hoặc Resource Server (RS) biết khi nào token hết hạn. AS quản lý trạng thái có thẩm quyền; RS thường hỏi AS bằng **OAuth 2.0 Token Introspection (RFC 7662)** và chỉ chấp nhận token còn hoạt động theo chính sách.

Một token **expired không còn được phép dùng để truy cập tài nguyên**, dù Client vẫn giữ chuỗi, người dùng chưa đăng xuất, hay metadata cũ từng cho thấy đủ scope. Việc kiểm tra hết hạn đặc biệt quan trọng với bearer token: người nắm token còn hiệu lực có thể thử sử dụng nó, nên hạn sử dụng giúp giới hạn thời gian một token bị lộ có thể bị lạm dụng.

**Không được đồng nhất `expired` với `revoked`, `inactive` hoặc việc gọi introspection thất bại.** Bài này giải thích chính xác điều kiện expired, cách AS xác định trạng thái, RS kiểm tra qua introspection, các sai lầm về thời gian/cache và cách xử lý khi token đã hết hạn.

## 1. Expired là trạng thái gì?

Giả sử AS phát hành opaque access token lúc 09:00 UTC và đặt thời hạn sử dụng 10 phút. Token có thể hợp lệ vào 09:05 nhưng **không còn hiệu lực từ 09:10**, trừ khi hệ thống có chính sách khác đã được định nghĩa. Thông thường, ranh giới được diễn đạt:

```text
issued_at  = 09:00:00 UTC
expires_at = 09:10:00 UTC

09:09:59  → chưa hết hạn (nếu các điều kiện khác đều đạt)
09:10:00  → expired
09:10:01  → expired

expired = now >= expires_at
```

Trong mô hình metadata mang claim `exp` kiểu Unix timestamp, điều kiện kiểm tra tương ứng là **`now >= exp`**. Tại đúng thời điểm `exp`, token **đã hết hạn**, không phải còn thêm một giây.

### Những tính chất quan trọng

- **Expired là kết quả đánh giá theo thời gian:** AS có thể tính từ `expires_at` mỗi khi cần, không nhất thiết phải chạy một tác vụ nền để đổi cột `status` đúng giây token hết hạn.
- **Hết hạn không có nghĩa bản ghi bị xóa:** AS có thể giữ metadata trong một thời gian phục vụ kiểm toán, phát hiện bất thường hoặc dọn dẹp theo chính sách. Bản ghi còn tồn tại **không làm token sống lại**.
- **Expired không tự động gia hạn:** dù Client yêu cầu tiếp, RS không được kéo dài hiệu lực. Client phải xin token **mới** qua grant hợp lệ nếu còn được phép.
- **Thời hạn là giới hạn độc lập với quyền:** token có đủ scope/audience nhưng expired vẫn không được truy cập.
- **Không nhầm expired với kết nối lỗi:** AS timeout chỉ nói trạng thái **chưa thể xác minh**, không chứng minh token đã hết hạn.

OAuth 2.0 không buộc mọi AS phải lưu một cột có đúng chuỗi `expired`. Một hệ thống có thể có trạng thái lưu `active`/`revoked` và suy ra expired từ `expires_at`. **Điều cần bảo đảm là quyết định xác minh không chấp nhận token đã hết hạn**, bất kể hình thức lưu trạng thái.

## 2. Phân biệt expired, revoked, inactive và not yet valid

Các khái niệm này có thể tạo cùng một kết quả **không cấp quyền** nhưng nguyên nhân và hành vi vận hành khác nhau:

| Khái niệm | Ý nghĩa | Có nhất thiết do `exp`? | Kết quả thường thấy qua introspection |
|---|---|---|---|
| **Expired** | Đã đến/vượt thời điểm kết thúc hiệu lực. | **Có**, nếu AS dùng `expires_at`/`exp` để giới hạn hạn. | `active: false`. |
| **Revoked** | AS/chủ thể có thẩm quyền đã chủ động vô hiệu hóa token trước hoặc bất kể hạn. | Không. | `active: false`. |
| **Not yet valid** | Token chưa tới thời điểm bắt đầu có hiệu lực `nbf` nếu có. | Không, liên quan `nbf`. | `active: false` trong thiết kế đánh giá thời gian. |
| **Unknown token** | AS không nhận ra chuỗi token hoặc không tìm thấy trạng thái. | Không. | `active: false`. |
| **Inactive** | Kết luận token không đang hoạt động theo AS. | Có thể do expired, revoked hoặc nguyên nhân khác. | `active: false`. |
| **Introspection error** | RS không hỏi được AS, bị từ chối quyền hoặc nhận dữ liệu không hợp lệ. | Không thể suy ra. | **Không có kết quả introspection đáng tin**. |

Một token có thể **vừa expired, vừa đã bị revoked** nếu nó từng bị thu hồi rồi tiếp tục đi qua thời điểm hết hạn. AS không buộc phải công khai nguyên nhân chi tiết cho RS; **`active: false` đủ để RS từ chối**.

### Mô hình trạng thái đơn giản

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Usable: Đã tới nbf và chưa hết hạn
    Issued --> Expired: now >= exp
    Issued --> Revoked: AS thu hồi
    Usable --> Expired: now >= exp
    Usable --> Revoked: AS thu hồi
    Revoked --> [*]: Hết thời gian lưu giữ
    Expired --> [*]: Hết thời gian lưu giữ
```

Sơ đồ nhằm minh họa **các điều kiện quyết định**, không phải trạng thái duy nhất mà chuẩn OAuth 2.0 bắt buộc AS phải triển khai. Nếu token không có `nbf`, nó có thể đủ điều kiện hoạt động ngay khi phát hành. Nếu token bị thu hồi sau khi đã expired, kết luận introspection vẫn là inactive; một sơ đồ trạng thái thực tế có thể cho phép nhiều cờ trạng thái đồng thời.

**Điều không được làm:** chỉ kiểm `status == "active"` trong database rồi bỏ qua `expires_at`. Một bản ghi có cờ active nhưng thời hạn đã qua vẫn phải bị từ chối.

## 3. AS lưu thời hạn và xác định expired

Khi tạo opaque access token, AS thường:

1. Xác minh grant, Client và các điều kiện cấp quyền.
2. Quyết định scope, audience, thời hạn theo chính sách.
3. Sinh chuỗi token có entropy cao bằng CSPRNG.
4. Lưu trạng thái có thẩm quyền với thời điểm phát hành/hết hạn và thông tin thu hồi.
5. Chỉ công bố token khi trạng thái cần thiết đã được ghi đủ nhất quán để xác minh.

Ví dụ **bản ghi nội bộ** của AS, không phải nội dung được nhúng trong opaque token:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_DEMO",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2030-01-01T00:00:00Z",
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked_at": null
}
```

Hình thức lưu dữ liệu tùy AS: SQL, key-value, kho trạng thái phân tán hoặc hệ thống khác. Không có yêu cầu của RFC 7662 rằng metadata phải dùng đúng các trường JSON nội bộ như trên.

### Quy tắc ra quyết định ở AS

```text
function token_is_active(record, now):
    if record is absent:
        return false
    if record.revoked_at is set:
        return false
    if record.expires_at is set and now >= record.expires_at:
        return false
    if record.not_before is set and now < record.not_before:
        return false
    if not policy_allows_token(record):
        return false
    return true
```

Đây là **mã giả chính sách**. Một AS có thể thêm kiểm tra grant bị thu hồi, tình trạng tài khoản, loại token, ràng buộc người gửi hoặc quyền introspection của RS. Nếu hệ thống cho phép token không có hạn tuyệt đối, phải có chính sách xác minh và giới hạn sử dụng rõ ràng; **không vì `exp` tùy chọn theo RFC 7662 mà mặc định mọi token không bao giờ hết hạn**.

### Hết hạn không đòi tác vụ cập nhật trạng thái tức thì

Giả sử tác vụ dọn bản ghi hết hạn chỉ chạy mỗi giờ. Token hết hạn lúc 09:10 và bản ghi đến 10:00 vẫn còn trong kho. **Nếu AS luôn so `now >= expires_at` khi introspect, kết quả vẫn đúng là `active: false` từ 09:10**.

Ngược lại, nếu AS chỉ dựa vào việc bản ghi có còn trong kho không, mà quy trình xóa bản ghi chạy trễ, token có thể tiếp tục bị coi là hợp lệ quá hạn. Dọn rác là hoạt động lưu trữ; **xác minh thời gian là logic bảo mật**.

## 4. Expired thể hiện thế nào trong introspection response?

RFC 7662 định nghĩa endpoint để RS kiểm tra trạng thái token. Với opaque token, RS thường gửi POST form qua HTTPS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_VALUE&token_type_hint=access_token
```

AS phải xác thực/phân quyền bên introspect. `token_type_hint` là gợi ý tùy chọn, không phải bằng chứng token hợp lệ. AS và RS cần dùng endpoint đã cấu hình tin cậy; không lấy URL introspection từ Client.

### Token đang hoạt động

Nếu tại thời điểm AS đánh giá, token còn hạn và các điều kiện khác đạt, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1893456000,
  "exp": 1893456600
}
```

Hai mốc số trên biểu thị token có thời gian 600 giây giữa `iat` và `exp`. Chúng là **số giây Unix epoch minh họa**, không phải token đang hoạt động tại thời điểm người đọc truy cập bài.

### Token đã expired

Khi AS xác định token không còn hoạt động vì thời hạn đã qua, phản hồi điển hình:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 không có nghĩa token hợp lệ.** Nó chỉ nói yêu cầu introspection đã được AS xử lý. RS phải kiểm **`active` là Boolean**, và từ chối token nếu là `false`. AS thường không tiết lộ thời gian hết hạn/định danh cho token không hoạt động để tránh dò thông tin.

### AS có bắt buộc trả một trường `status: "expired"`?

**Không.** RFC 7662 không định nghĩa trường trạng thái tiêu chuẩn có tên `status` với giá trị `expired`. Cơ chế chuẩn mà RS dựa vào là **`active`**. Một AS có thể có trường mở rộng riêng cho vận hành, nhưng không được lấy trường mở rộng không có hợp đồng tin cậy để thay thế kiểm tra `active`.

Một token expired, revoked hoặc không tồn tại đều có thể được biểu diễn bằng `{"active":false}`. Cách này vừa đơn giản cho RS vừa giảm tiết lộ lý do từ chối.

### Nếu AS trả `active: true` nhưng `exp` đã qua?

Đây là một dấu hiệu **bất nhất giữa kết luận trạng thái và metadata thời gian**. RS không nên cho phép token chỉ vì thấy `active: true` trong khi `exp`, nếu có và đáng tin, đã hết hiệu lực theo chính sách kiểm tra.

Nếu `exp` **vắng mặt**, phản hồi không tự động sai chuẩn: RFC 7662 xem `exp` là tùy chọn. Hợp đồng AS–RS phải quyết định API có bắt buộc nhận `exp` hay có thể tin đánh giá `active` online mà không biết hạn tuyệt đối. **Không tự điền một hạn vô hạn hoặc cache vô hạn** cho token thiếu `exp`.

## 5. Client nhìn thấy hết hạn khác với RS

Trong token response của OAuth 2.0, AS thường trả `expires_in`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in` là **khoảng thời gian tính bằng giây** trong phản hồi cấp token; nó không phải Unix timestamp. Trong khi đó, `exp` nếu được cung cấp ở introspection response là **thời điểm tuyệt đối** theo giây Unix epoch.

| Thông tin | Ai thường dùng? | Cách dùng đúng |
|---|---|---|
| `expires_in = 600` | OAuth Client. | Ước lượng thời điểm nên làm mới hoặc xin access token mới. |
| `exp = 1893456600` | AS/RS qua introspection; cũng thường là claim JWT. | Kiểm mốc thời gian tuyệt đối. |
| `active = false` | RS nhận từ AS. | Từ chối token; không cần biết nguyên nhân cụ thể. |
| `revoked_at` | Trạng thái nội bộ AS nếu có. | Thu hồi trước hạn hoặc quản lý kiểm toán; RS thường không nhận trực tiếp. |

Client có thể nghĩ token còn hạn theo `expires_in` nhưng RS vẫn từ chối do token đã bị thu hồi. Điều ngược lại cũng quan trọng: **Client không được tự gia hạn token bằng cách tăng bộ đếm TTL cục bộ**. AS mới là nguồn quyết định hiệu lực.

### Access token expired rồi có thể refresh không?

**Có thể xin access token mới** nếu Client đang có **refresh token hợp lệ** và AS cho phép grant đó. Nhưng **refresh token là credential khác**, có hạn và chính sách thu hồi/rotation riêng; nó không làm access token cũ hết hạn trở nên active lại.

Nếu Client không có refresh token hoặc refresh token không còn hợp lệ, có thể cần thực hiện một grant mới, ví dụ Authorization Code + PKCE qua trình duyệt theo chính sách. Với Client Credentials, Client có thể yêu cầu token mới bằng credential của ứng dụng. **Không gửi refresh token tới RS** để thay access token đã expired.

## 6. Thời gian: `exp`, `nbf`, `iat` và lỗi clock skew

Các trường thời gian có ngữ nghĩa riêng:

| Trường | Ý nghĩa | Kiểm tra điển hình |
|---|---|---|
| **`exp`** | Thời điểm kết thúc hiệu lực. | `now >= exp` ⇒ expired. |
| **`nbf`** | Thời điểm bắt đầu có hiệu lực, nếu AS dùng. | `now < nbf` ⇒ not yet valid. |
| **`iat`** | Thời điểm token được phát hành. | Tham chiếu kiểm toán/logic theo chính sách; **không thay `exp`**. |
| **`expires_in`** | Khoảng thời gian hiệu lực trả cho Client. | Tính lịch sử dụng/refresh ở Client, không tự chứng minh token active với RS. |

Introspection response theo RFC 7662 chỉ bắt buộc `active`; các trường thời gian là tùy chọn. Nếu AS/RS đòi `exp` như điều kiện bảo mật API, **sai kiểu hoặc thiếu `exp` phải dẫn tới từ chối**, không được tự giả định token vĩnh viễn.

### Chú ý đơn vị thời gian

`exp` của RFC 7662 tính bằng **Unix epoch giây**. Một số nền tảng trả thời gian tính bằng **milliseconds**:

```typescript
// JavaScript Date.now() dùng milliseconds.
const nowMillis = Date.now();
const nowSeconds = Math.floor(nowMillis / 1000);

// ĐÚNG: so giây với giây.
const expired = nowSeconds >= introspection.exp;

// SAI: so milliseconds với exp tính bằng giây.
// const expiredWrong = Date.now() >= introspection.exp;
```

Tại thời điểm `now === exp`, kết quả đúng là **expired**. Không tự dùng `now > exp` làm điều kiện hết hạn vì điều đó mở một khoảng thời gian lỏng ở đúng mốc kết thúc.

### AS và RS có thể lệch đồng hồ

Trong hệ thống phân tán, đồng hồ AS và RS có thể lệch vài giây. Đồng hồ RS chạy nhanh có thể làm từ chối sớm; chạy chậm có thể tạo nguy cơ chấp nhận token đã hết hạn nếu chỉ dùng kiểm tra cục bộ.

Nên **đồng bộ đồng hồ**, giám sát drift và thống nhất chính sách dung sai có giới hạn. Dung sai (clock skew/leeway) nếu được dùng phải là một quyết định bảo mật rõ ràng; **không thêm leeway lớn chỉ để giảm lỗi người dùng**. Với API rủi ro cao, có thể chọn kiểm tra bảo thủ hoặc trừ một biên an toàn khỏi thời gian sử dụng.

Để so `exp`, RS cần đồng hồ thực UTC. Để đo TTL cache, timeout và khoảng thời gian đã trôi, có thể dùng đồng hồ **monotonic**. Hai loại đồng hồ có mốc gốc khác nhau, không so trực tiếp một giá trị monotonic với Unix epoch.

## 7. Cache introspection và nguy cơ cho phép token quá hạn

RS thường cache kết quả introspection nhằm giảm số lần gọi AS và độ trễ. Nhưng **kết quả `active: true` là ảnh chụp trạng thái tại một thời điểm**, không phải giấy phép cho phép token hoạt động mãi.

Giả sử:

1. Lúc 09:09:50, RS introspect token và nhận `active: true`, `exp=09:10:00`.
2. RS có cấu hình cache mặc định 60 giây.
3. Lúc 09:10:05, Client gửi lại token.

Nếu RS dùng cache dương đủ 60 giây mà không quan tâm `exp`, token đã expired vẫn có thể được chấp nhận. **Đây là lỗi bảo mật.**

### Công thức giới hạn TTL

Khi AS **cho phép** cache kết quả introspection và có `exp` hợp lệ:

```text
remaining_lifetime = max(0, exp - now)

effective_cache_ttl = min(
    local_policy_ttl,
    AS_permitted_cache_ttl,
    remaining_lifetime
)

if response_has_cache_control_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` trong mã giả là giới hạn từ header/hợp đồng nếu có, **không phải field bắt buộc của RFC 7662**. RS phải tuân thủ `Cache-Control: no-store`; không tự cache phản hồi mà AS cấm lưu. Nếu `exp` vắng mặt, cần một chính sách TTL hữu hạn có thẩm quyền hoặc introspect mỗi request, không cache vô hạn.

### Ví dụ TTL tính theo giây

Giả sử hiện tại `now=1893456590` và `exp=1893456600`: token chỉ còn **10 giây**. Nếu chính sách RS cho cache 30 giây, AS cho phép, thời gian cache dương **không được vượt 10 giây**. Có thể trừ thêm biên an toàn để tránh trễ mạng hoặc đồng hồ lệch, nhưng không cộng thêm phút để “tránh hết hạn giữa request”.

Khi cache hết TTL, RS phải tra cứu lại hoặc không cấp quyền nếu không thể xác minh. Ngay cả khi cache entry chưa bị xóa đúng lúc, RS nên **kiểm lại `exp` khi sử dụng** để tránh cho phép quá hạn do lỗi eviction.

### Thu hồi xảy ra trước hạn

Nếu AS thu hồi token trước `exp` nhưng RS đang cache `active: true`, RS có thể chưa thấy trạng thái mới tới khi TTL hết hoặc nhận sự kiện vô hiệu hóa cache. Vì vậy có **hai giới hạn phải tôn trọng**:

- **Thời gian còn lại của token**: không cache quá `exp`.
- **Độ trễ thu hồi chấp nhận được**: TTL cache có thể phải *ngắn hơn nhiều* thời gian còn lại của token.

Với API đặc biệt nhạy cảm, có thể introspect trên từng request, giảm TTL hoặc dùng cơ chế invalidation đáng tin cậy. Độ trễ thu hồi là một **chỉ tiêu kiến trúc có thể đo**, không phải lời hứa tự động có khi sử dụng opaque token.

## 8. Resource Server nên xử lý expired như thế nào?

Một RS có thể xác minh theo trình tự:

1. Nhận **một** bearer token trong header `Authorization`; không lấy token từ vị trí dễ rò rỉ hoặc mơ hồ.
2. Lấy phản hồi introspection từ AS đã cấu hình, hoặc cache **còn hợp lệ và được phép sử dụng**.
3. Nếu introspection lỗi mạng/HTTP hoặc JSON không đáng tin, **không cấp quyền**; không tự giả định token active.
4. Kiểm `active` đúng kiểu Boolean. Nếu là `false`, từ chối token.
5. Nếu `exp` xuất hiện, kiểm kiểu dữ liệu và ranh giới `now >= exp`. Nếu hợp đồng yêu cầu `exp` mà thiếu, từ chối.
6. Kiểm `nbf` nếu có, audience, scope, issuer/tenant, ràng buộc người gửi theo chính sách.
7. Cuối cùng kiểm phân quyền trên tài nguyên cụ thể trước khi trả dữ liệu.

### Mã giả quyết định

```text
function authorize_read_order(request, order_id):
    token = extract_single_bearer_token(request)
    if token absent_or_malformed:
        return 401

    lookup = trusted_introspection_or_permitted_valid_cache(token)
    if lookup.network_error or lookup.protocol_error:
        return 503                   # Không có bằng chứng mới đáng tin

    result = lookup.json
    if result.active is not boolean_true:
        return 401

    now = trusted_utc_epoch_seconds()
    if result.exp is present:
        if not valid_numeric_epoch_seconds(result.exp):
            return 401
        if now >= result.exp:
            return 401              # Token đã expired
    else if API_policy_requires_exp:
        return 401

    if result.nbf is present and now < result.nbf:
        return 401
    if not expected_audience(result.aud, "orders-api"):
        return 401
    if not has_exact_scope(result.scope, "orders:read"):
        return 403
    if not sender_binding_valid_if_required(request, result):
        return 401
    if not can_read_order(result.sub, order_id):
        return 403

    return order_data(order_id)
```

Đây là **mã giả**, không phải triển khai production. RS còn phải kiểm kiểu dữ liệu mọi trường cần dùng, `nbf`, issuer/tenant, bảo vệ cache key, clock skew, giới hạn request và các lỗi kết nối. Không dùng một giá trị `exp` do chính Client tự khai để quyết định thời hạn token opaque.

### Mã HTTP thường thấy

| Trường hợp | Phản hồi API thường phù hợp |
|---|---|
| Access token đã expired hoặc AS trả `active: false`. | **401 Unauthorized**, với `WWW-Authenticate: Bearer` theo RFC 6750 khi phù hợp. |
| Token active nhưng thiếu scope hoặc quyền trên tài nguyên. | **403 Forbidden**, có thể kèm `insufficient_scope` theo RFC 6750. |
| AS introspection timeout, lỗi HTTP/JSON, không có cache hợp lệ. | **503 Service Unavailable** hoặc mã lỗi phụ thuộc theo hợp đồng, không biến timeout thành `active: true`. |

Ví dụ token expired bị từ chối:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Đừng trả `error_description` chứa timestamp, `sub` hoặc lý do thu hồi chi tiết cho một bên không có quyền. Log chỉ nên chứa mã lỗi/ID truy vết **không bí mật**, không chứa bearer token thô.

## 9. Client cần làm gì khi access token expired?

Client có hai việc khác nhau: **hạn chế request sẽ thất bại** và **tôn trọng kết luận của RS/AS**.

### Chủ động trước khi hết hạn

Client thường đọc `expires_in` khi nhận token, ghi nhận thời điểm nhận phản hồi và có thể xin token mới **trước hạn một khoảng ngắn**. Biên làm mới giúp tránh request bắt đầu lúc token còn hạn nhưng xử lý đến khi token đã expired.

Ví dụ, token sống 10 phút, Client có thể chủ động làm mới trước khoảng 30 giây theo chính sách. **Việc làm mới sớm không đổi `exp` của token cũ**, và AS vẫn có thể thu hồi token trước thời hạn đó.

### Xử lý HTTP 401 sau khi token bị từ chối

Nếu RS trả 401 do `invalid_token`, Client có thể:

1. Ngừng dùng token đã bị từ chối.
2. Nếu có refresh token còn hợp lệ và AS cho phép, thực hiện refresh qua token endpoint; lưu token mới an toàn.
3. Nếu không thể refresh, bắt đầu grant thích hợp (chẳng hạn Authorization Code + PKCE cho ứng dụng có người dùng).
4. Chỉ thử lại request có giới hạn và theo tính chất **idempotency của thao tác nghiệp vụ**; không tự động gửi lại thao tác có tác dụng phụ mà chưa đánh giá.

**Không retry vô hạn khi nhận 401**. Nếu token mới tiếp tục bị từ chối vì audience/scope/cấu hình sai, vòng lặp refresh không giải quyết vấn đề.

### Refresh token cũng có vòng đời riêng

Refresh token không phải access token; nó có thể hết hạn hoặc bị thu hồi/rotation theo chính sách AS. Nếu refresh token không còn hợp lệ, token endpoint thường trả `invalid_grant`. Client không được gửi refresh token tới RS.

Với refresh token rotation, nên dùng **single-flight refresh** để tránh các request đồng thời cùng sử dụng refresh token cũ. Việc mất kết nối sau khi AS đã xoay token có thể khiến kết quả refresh không chắc chắn; không retry mù quáng token cũ nếu AS không có cơ chế khôi phục an toàn.

## 10. Các lỗi triển khai expired thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ kiểm bản ghi token còn tồn tại, không so thời hạn. | Token còn trong kho sau hạn vẫn được coi active. | Tính `now >= expires_at` khi xác minh; dọn rác độc lập. |
| Dùng `now > exp` thay vì `now >= exp`. | Mở khe hở ngay tại mốc hết hạn. | Áp dụng ranh giới tuyệt đối đúng. |
| So Unix epoch giây với `Date.now()` milliseconds. | Token bị coi expired gần như ngay lập tức. | Quy đổi về cùng đơn vị. |
| Coi `expires_in` là timestamp. | Tính sai hạn token, refresh không đúng. | `expires_in` là thời lượng; `exp` là mốc tuyệt đối. |
| Đọc opaque token như JWT để tìm `exp`. | Tin vào cấu trúc không có bảo đảm. | Dùng AS/introspection theo hợp đồng. |
| Coi `active: true` đủ để vượt mọi kiểm tra. | Token sai audience/scope hoặc expired theo `exp` vẫn qua API. | Kiểm độc lập các ràng buộc bắt buộc. |
| Cache `active: true` vượt `exp`. | Cho phép token đã expired. | TTL cache không vượt thời gian còn lại; kiểm `exp` khi dùng cache. |
| Bỏ qua `Cache-Control: no-store`. | Lưu trạng thái dù AS cấm cache. | Tôn trọng cache directive và hợp đồng AS. |
| Coi hết hạn access token là hết hạn toàn bộ phiên SSO. | Bắt người dùng đăng nhập lại không cần thiết. | Phân biệt access, refresh và session. |
| Coi introspection timeout là token expired. | Xử lý sai loại lỗi và có thể làm Client lặp đăng nhập. | Phân biệt trạng thái token và lỗi phụ thuộc. |
| Thêm clock skew quá lớn để tránh 401. | Chấp nhận token sau hạn không kiểm soát. | Đồng bộ thời gian, giới hạn dung sai và kiểm thử ranh giới. |

## 11. Kiểm thử ranh giới expired

Khi kiểm thử RS dùng introspection, không nên chỉ thử một token “đúng” và một token “sai”. Hãy kiểm các ranh giới thời gian và trạng thái:

| Trường hợp | Kỳ vọng |
|---|---|
| `now = exp - 1`, `active: true`, audience/scope đúng. | Vượt kiểm thời hạn; tiếp tục kiểm quyền. |
| `now = exp`, dù `active: true`. | **Từ chối** do expired theo `exp`. |
| `now = exp + 1`. | Từ chối. |
| `active: false` nhưng `exp` còn tương lai. | Từ chối; có thể bị thu hồi trước hạn. |
| `active: true`, `nbf > now`. | Từ chối vì chưa tới thời điểm có hiệu lực. |
| `exp` là chuỗi hoặc `null` khi hợp đồng đòi số. | Không cấp quyền vì metadata sai kiểu. |
| Không có `exp`, RS yêu cầu trường này. | Không cấp quyền, cảnh báo lỗi hợp đồng. |
| Không có `exp`, RS chỉ yêu cầu `active` online theo hợp đồng tin cậy. | Có thể quyết định cho request hiện tại; không suy ra cache vô hạn. |
| Token còn 5 giây nhưng cấu hình cache 60 giây. | Cache dương tối đa 5 giây (hoặc ngắn hơn). |
| Token expired nhưng bản ghi chưa được tác vụ dọn xóa. | AS vẫn trả `active: false`. |
| AS thu hồi token trước `exp`, RS giữ cache dương 20 giây. | Đo độ trễ thu hồi theo TTL/invalidation; không hứa thu hồi tức thì. |
| Introspection timeout, cache đã hết hạn. | Fail closed; không trả tài nguyên. |
| Client có refresh token hợp lệ và access token expired. | Có thể xin access token mới theo chính sách; token cũ không sống lại. |

### Bài tập tình huống

**Tình huống A — Tác vụ xóa token chạy chậm.** Kho token ghi `expires_at=09:10` nhưng bản ghi chỉ bị xóa lúc 10:00. Vào 09:30, RS introspect token. **Kết quả đúng:** `active: false`, vì expired phải được xác minh theo thời gian, không theo lịch dọn dữ liệu.

**Tình huống B — Cache làm quá hạn.** AS trả `active: true` lúc token còn 8 giây. RS cache 60 giây. Sau 30 giây, RS vẫn cho phép. **Lỗi:** cache quá thời gian còn lại của token; phải chặn từ `exp` và không dùng cache quá TTL.

**Tình huống C — Đăng xuất và token.** Người dùng đăng xuất ứng dụng nhưng access token còn hạn 5 phút. Có thể kết luận token expired không? **Không.** Đăng xuất/thu hồi phải được thiết kế riêng; expired gắn với mốc thời gian.

**Tình huống D — AS lỗi mạng.** RS không nhận phản hồi introspection, Client nói token còn hạn. Có được trả dữ liệu không? **Không theo mặc định.** RS chỉ được dựa vào bằng chứng AS đáng tin hoặc cache còn hạn được phép; nếu không có, fail closed.

## 12. Ghi nhớ

- **Expired** là token đã đến/vượt thời điểm kết thúc hiệu lực: với `exp` đáng tin, **`now >= exp`**.
- Với **opaque access token**, thông tin thời hạn nằm ở AS; RS thường xác minh bằng **introspection RFC 7662**, không đọc từ chuỗi token.
- **Expired, revoked, inactive và lỗi introspection khác nhau**. Introspection có thể trả `active: false` cho nhiều nguyên nhân, nhưng lỗi mạng không phải bằng chứng token inactive.
- **`active: true` chưa đủ để cấp quyền**; RS vẫn kiểm thời hạn khi có metadata, audience, scope và quyền trên dữ liệu.
- **`expires_in` là thời lượng** trong token response, **`exp` là thời điểm tuyệt đối**. Không nhầm đơn vị milliseconds/seconds.
- **Cache introspection không được vượt hạn token** và phải tôn trọng `no-store`, độ trễ thu hồi và hợp đồng AS.
- **Token expired không được “hồi sinh”**; Client phải xin token mới qua grant hợp lệ và bảo vệ refresh token nếu được cấp.

### Tài liệu tiêu chuẩn

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
