# Thời gian server

## 1. Vì sao thời gian server quyết định access token còn hợp lệ?

Trong OAuth 2.0, một **access token** được cấp trong ngữ cảnh client, grant, scope, audience và có thể mang **thời hạn sử dụng**. Với **opaque access token**, Resource Server (RS) không cần đọc cấu trúc token: RS thường gọi **token introspection** tại Authorization Server (AS) theo RFC 7662 để hỏi token còn hoạt động hay không. AS có thể trả metadata `exp`, `iat` và `nbf` nếu hợp đồng hỗ trợ.

Tất cả các quyết định về **hết hạn** đều dựa trên **thời gian do một hay nhiều server đo được**. Nếu các server có đồng hồ lệch nhau, cùng một token có thể:

- Được AS coi là còn hạn nhưng RS coi đã hết hạn.
- Được AS vừa cấp nhưng RS có đồng hồ chạy nhanh nên từ chối.
- Đã hết hạn thực tế nhưng được RS có đồng hồ chạy chậm hoặc cache sai tiếp tục chấp nhận.
- Bị thu hồi ở AS nhưng RS vẫn dùng kết quả introspection `active: true` được cache trước đó.

Một token hợp lệ về cú pháp **không giải quyết được vấn đề đồng hồ**. Vì vậy, hệ thống xác thực token an toàn phải thiết kế **nguồn giờ, cách biểu diễn timestamp, giới hạn clock skew, TTL cache, đồng bộ thời gian và hành vi khi đồng hồ sai**.

Ví dụ tình huống:

~~~text
AS phát hành opaque token lúc 10:00:00 UTC.
Token hết hạn lúc 10:15:00 UTC.

Thời gian thực là 10:14:50 UTC:
  AS clock: 10:14:50 -> token chưa hết hạn.
  RS-A clock: 10:14:52 -> token chưa hết hạn.
  RS-B clock: 10:15:20 -> token có vẻ đã hết hạn.
~~~

RS-B sẽ từ chối sớm nếu kiểm tra `exp` bằng đồng hồ chạy nhanh **30 giây**. Trường hợp ngược lại (đồng hồ chậm) có thể nguy hiểm hơn, vì token hết hạn có thể tiếp tục được dùng khi RS tin vào thời gian cục bộ không chính xác.

**Nguyên tắc:** *Server time là một thành phần của chính sách bảo mật token, không chỉ là chi tiết hiển thị trên log.*

Bài thuộc chương **Expiration** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là thời gian server trong vòng đời opaque access token, liên hệ đến OAuth 2.0, JWT, introspection, scope, audience, thu hồi, caching và tính sẵn sàng của Authorization Server.

## 2. Ba kiểu thời gian cần phân biệt

### 2.1. Wall-clock time — thời gian lịch

**Wall-clock** là thời gian theo lịch, có thể đồng bộ với nguồn thời gian chuẩn, dùng để so sánh mốc tuyệt đối như `exp`. Ví dụ:

~~~text
2026-12-05T10:00:00Z
~~~

Ký hiệu `Z` là UTC. Mốc này mô tả **một thời điểm tuyệt đối**; máy chủ hiển thị theo giờ Việt Nam, Tokyo hay UTC vẫn là cùng một thời điểm.

Wall-clock có thể bị chỉnh khi dịch vụ đồng bộ giờ hiệu chỉnh hệ thống, administrator đổi thời gian hoặc máy ảo/container bị tác động từ host.

### 2.2. Monotonic clock — đồng hồ đo khoảng thời gian

**Monotonic clock** dùng để đo **khoảng thời gian đã trôi qua** trong một tiến trình, chẳng hạn thời gian chờ introspection, retry backoff hoặc TTL cache. Nó không có cùng epoch với Unix time.

Ví dụ mã giả:

~~~text
started_at = monotonic_now()
call_introspection()
elapsed = monotonic_now() - started_at
~~~

Ưu điểm là đồng hồ đo duration không nhảy theo những chỉnh sửa wall-clock thông thường.

**Không** lấy monotonic timestamp ở một máy rồi gửi sang máy khác để so với `exp`. Các giá trị monotonic thường chỉ có nghĩa trong phạm vi clock của hệ thống/tiến trình đang sử dụng.

### 2.3. Unix timestamp — thời điểm tuyệt đối bằng giây

Trong metadata liên quan OAuth và JWT, `exp`/`iat`/`nbf` thường được biểu diễn theo số giây kể từ **1970-01-01T00:00:00Z**, không phải chuỗi giờ địa phương.

Ví dụ:

~~~json
{
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

Mốc trên minh họa token có `exp - iat = 900` giây, tức **15 phút**. Đây là dữ liệu ví dụ, không phải thời hạn mặc định của chuẩn.

| Kiểu | Phù hợp để làm gì? | Không phù hợp để làm gì? |
| --- | --- | --- |
| UTC wall-clock | Cấp và đối chiếu mốc hết hạn tuyệt đối; audit | Đo timeout bằng phép trừ giữa các lần hệ thống chỉnh giờ không kiểm soát |
| Unix time (giây) | Trao đổi `iat`/`nbf`/`exp` qua API, lưu timestamp | Gắn trực tiếp với timezone của người dùng |
| Monotonic duration | Timeout, TTL đếm ngược, đo độ trễ | Gửi như timestamp toàn cầu, so trực tiếp với Unix `exp` |

**Quy tắc thực hành:** dùng **Unix/UTC** cho mốc tuyệt đối liên hệ nhiều server; dùng **monotonic clock** khi đo thời gian trôi qua tại một thành phần.

## 3. Bốn trường thời gian thường gặp trong OAuth 2.0

| Trường | Xuất hiện ở đâu? | Kiểu/đơn vị điển hình | Ý nghĩa |
| --- | --- | --- | --- |
| **`expires_in`** | Token response của AS | Số giây tương đối | Access token sống bao lâu kể từ lúc phát hành/trả response theo hợp đồng |
| **`iat`** | Metadata token hoặc JWT claim | Unix timestamp, giây | Thời điểm token được phát hành |
| **`nbf`** | Metadata hoặc JWT claim | Unix timestamp, giây | Token không được dùng trước thời điểm này |
| **`exp`** | Metadata hoặc JWT claim | Unix timestamp, giây | Token **không được chấp nhận kể từ thời điểm hết hạn** |

Ví dụ token response theo RFC 6749:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_F4m...illustrative-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

`expires_in: 900` có nghĩa **900 giây**, không phải mốc Unix 900 và không phải 900 mili giây.

Ví dụ introspection theo RFC 7662:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

**Chú ý về tiêu chuẩn:**

- Theo **RFC 7662**, trong response introspection thành công, trường **`active`** là Boolean bắt buộc; các trường `iat`, `nbf`, `exp`, `scope`, `aud` và `iss` là **tùy chọn**.
- Nếu AS trả `exp`/`nbf`/`iat` thì metadata phải được diễn giải đúng kiểu/đơn vị theo RFC và hợp đồng.
- RFC 6749 mô tả `expires_in` trong token response; không bắt buộc mọi AS hay mọi grant đều luôn trả `expires_in` với cùng thời hạn.
- **Không được dùng `expires_in` do client tự báo trong request** để quyết định hết hạn token đã phát hành.

### 3.1. Đọc thời gian đúng đơn vị: giây khác mili giây

Một trong những lỗi phổ biến nhất khi dùng JavaScript hoặc JVM là lẫn đơn vị:

~~~javascript
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

const expSeconds = introspection.exp;
const expired = nowSeconds >= expSeconds;
~~~

**Sai:** so `Date.now()` (mili giây) trực tiếp với `exp` (giây). Cách này thường làm token có vẻ hết hạn lập tức.

**Cũng sai:** nhân `exp` thêm 1000 hai lần khiến token có vẻ còn hạn trong tương lai rất xa.

Trong Java:

~~~java
Instant expiresAt = Instant.ofEpochSecond(expSeconds);
boolean expired = !Instant.now().isBefore(expiresAt);
~~~

Ví dụ giả định `expSeconds` đã được parse đúng và validated. Trong production, nên dùng `Clock` được inject để kiểm thử rõ các trường hợp clock skew và ranh giới hết hạn.

## 4. Quy tắc hết hạn: đúng tại thời điểm `exp` là hết hiệu lực

Theo ý nghĩa claim `exp` được RFC 7519 mô tả, token **chỉ có thể được xử lý trước thời điểm hết hạn**. Với chính sách so sánh nghiêm ngặt:

~~~text
valid_if = now_utc_seconds < exp
expired_if = now_utc_seconds >= exp
~~~

| Thời điểm theo đồng hồ đã tin | `exp` | Token đã hết hạn? |
| --- | --- | --- |
| `t = exp - 1 giây` | `exp` | Chưa, nếu tất cả điều kiện khác đạt |
| `t = exp` | `exp` | **Rồi** |
| `t = exp + 1 giây` | `exp` | **Rồi** |

Đây là quy tắc cơ bản, **chưa cộng clock-skew leeway** nếu hệ thống đã có chính sách leeway rõ ràng. Đừng thay điều kiện bằng `now <= exp`, vì điều đó tạo thêm một đơn vị thời gian được chấp nhận ở chính ranh giới hết hạn.

### 4.1. `nbf` và `iat` không thay được `exp`

- **`nbf` (*not before*):** Token chưa được sử dụng trước thời điểm này. Quy tắc cơ bản: `now >= nbf`.
- **`iat` (*issued at*):** Token được phát hành lúc nào. Có thể giúp kiểm tra tuổi token, phát hiện phát hành trong tương lai bất thường, nhưng **không tự ấn định thời hạn**.
- **`exp` (*expiration*):** Mốc kết thúc hiệu lực theo chính sách.

Ví dụ:

~~~text
iat = 10:00:00
nbf = 10:00:05
exp = 10:15:00

10:00:03: chưa đến nbf -> không được chấp nhận.
10:00:05: đạt nbf, chưa đến exp -> có thể được chấp nhận.
10:15:00: đạt exp -> hết hạn.
~~~

**Không** suy token hợp lệ chỉ vì `iat` có vẻ gần hiện tại. Một token đã thu hồi, sai audience hoặc không đủ scope vẫn phải bị từ chối dù thời gian `iat`/`nbf`/`exp` có vẻ đúng.

### 4.2. Nếu token không có `exp`?

Opaque token có thể không trả `exp` trong introspection response. Điều đó **không mặc định là sai RFC 7662**.

Các khả năng:

1. AS đã kiểm tra hết hạn trong `active` và chỉ trả `active:true` nếu token còn hoạt động.
2. AS có chính sách token lifetime nội bộ nhưng không tiết lộ timestamp cho RS.
3. Hợp đồng AS–RS yêu cầu `exp` nhưng cấu hình đang thiếu hoặc có lỗi.

RS không được tự gán token một hạn dùng vô hạn. Khi `exp` vắng mặt, chỉ chấp nhận dựa trên **hợp đồng về trạng thái/TTL còn tin cậy**; nếu cần `exp` để bảo vệ cache hoặc chính sách endpoint mà không có thông tin tương đương, có thể **không cache hoặc từ chối token**.

## 5. Ai là nguồn thời gian đáng tin ở Authorization Server?

Với opaque reference token, AS thường quyết định thời hạn **tại lúc cấp token**, ghi mốc tuyệt đối vào một Token Store và đánh giá trạng thái khi introspect.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant ST as Token Store
    participant RS as Resource Server
    C->>AS: Xin access token theo grant và scope
    AS->>AS: Lấy server time tin cậy; kiểm tra client/grant
    AS->>ST: Lưu token + issued_at + expires_at + status
    AS-->>C: access_token + expires_in
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST introspection (xác thực RS)
    AS->>ST: Kiểm tra revocation, expiry, client/grant
    AS-->>RS: active + exp/scope/aud... theo contract
    RS->>RS: Kiểm tra policy và quyền nghiệp vụ
~~~

Một mô hình Token Store nội bộ:

~~~text
now = authoritative_utc_time()
ttl_seconds = issue_policy_for(client, grant, resource, scopes)

token = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[lookup_key] = {
    issuer: "https://auth.example.com",
    client_id: "shop-web",
    subject_id: "user-42",
    scopes: ["orders.read"],
    audience: ["https://api.example.com/orders"],
    issued_at: now,
    not_before: now,
    expires_at: now + ttl_seconds,
    revoked_at: null
}
~~~

Đây là **pseudocode minh họa**, không phải schema OAuth bắt buộc. Điểm quan trọng là:

- `expires_at` được tính ở **AS theo chính sách**, không để client tự đặt.
- Thời điểm lưu phải nhất quán giữa issuance, introspection và các replica.
- Giá trị `issued_at`/`expires_at` cần lưu theo kiểu dữ liệu có độ chính xác, timezone và đơn vị rõ ràng.
- Thu hồi token và vô hiệu grant/client có thể làm token không hoạt động **trước** `expires_at`.
- Các vai trò RS không có quyền sửa thời hạn trong Token Store chỉ vì muốn bỏ qua lỗi đồng hồ.

### 5.1. Thời gian ứng dụng và thời gian database

AS có thể lấy thời gian từ **đồng hồ hệ điều hành** hoặc sử dụng **database time** trong các transaction quan trọng. Mỗi cách có ưu/nhược điểm:

| Nguồn | Lợi thế | Rủi ro/cần kiểm soát |
| --- | --- | --- |
| Thời gian tại AS process | Dễ dùng, ít round-trip, cùng clock với logic cấp token | Mỗi replica có thể lệch; phụ thuộc đồng bộ host |
| Thời gian tại database | Có thể thống nhất thời gian cho transaction trong một database | Database cũng cần đồng bộ giờ; replica/lag; không nên truy vấn DB chỉ để lấy giờ trong mọi request mà không đo tải |
| Dịch vụ thời gian hạ tầng | Cung cấp đồng bộ/giám sát độ lệch toàn hệ thống | Cần bảo vệ nguồn, phát hiện lệch và xử lý khi nguồn mất |

**Không có yêu cầu mọi hệ thống phải dùng database clock làm nguồn duy nhất.** Điều cần thiết là **quy tắc authoritative time rõ ràng và độ lệch được giới hạn/giám sát**. Dùng `now()` ở DB nhưng xác minh `exp` bằng đồng hồ AS lệch nhiều giây vẫn có lỗi.

## 6. Clock skew là gì và nguy hiểm ở đâu?

**Clock skew** là độ lệch giữa đồng hồ của các thành phần so với cùng một thời điểm thực hoặc nguồn tham chiếu. Trong OAuth 2.0 opaque token, ít nhất ba nơi có thể đo giờ:

- Authorization Server phát hành token và xác định `expires_at`.
- Resource Server kiểm tra `exp` hoặc TTL cache.
- Token Store, cache nodes, gateway hoặc IdP tham gia xác minh trạng thái.

~~~mermaid
flowchart LR
    N[Nguồn giờ UTC được quản lý] -->|đồng bộ| A[AS: cấp token]
    N -->|đồng bộ| R1[RS-A: introspection/cache]
    N -->|đồng bộ| R2[RS-B: introspection/cache]
    N -->|đồng bộ| DB[Token Store / DB]
    A -->|exp/nbf/iat| R1
    A -->|exp/nbf/iat| R2
~~~

### 6.1. RS chạy nhanh — từ chối sớm

AS cấp token có `exp=10:15:00 UTC`. Lúc thực tế `10:14:50`, RS chạy nhanh 20 giây đọc giờ là `10:15:10` và từ chối dù AS còn coi token active.

Hậu quả: client thấy HTTP 401 sớm, refresh nhiều hơn, đột biến tải lên AS.

### 6.2. RS chạy chậm — có thể chấp nhận token đã hết hạn

Lúc thực tế `10:15:10`, RS chạy chậm 20 giây đọc giờ là `10:14:50`. Nếu RS chỉ so `exp` bằng đồng hồ này và không có xác minh trạng thái mới, nó có thể cho token đã qua hạn thực tế sử dụng thêm.

**Rủi ro bảo mật:** đồng hồ chậm tạo cửa sổ sử dụng ngoài thời hạn dự kiến, nhất là với token write scope, token đã lộ hoặc cache dương đã quá hạn.

### 6.3. AS replica lệch giờ

Hai node AS phát hành và introspect có đồng hồ khác nhau:

~~~text
AS-A vừa cấp token, nbf = 10:00:00.
AS-B clock chạy chậm 25 giây.
Request introspection đến AS-B ngay sau đó.

AS-B có thể thấy token chưa đến nbf hoặc replica chưa có bản ghi.
~~~

Cần phân biệt **clock skew** với **replication lag**. Nếu token không có ở replica vì chậm đồng bộ database, chỉnh clock không giải quyết được; phải xử lý consistency/read-after-write và policy introspection.

## 7. Clock-skew leeway: biên dung sai, không phải gia hạn token

Với các claim thời gian JWT như `exp` và `nbf`, RFC 7519 cho phép validator có **một khoảng leeway nhỏ** để bù clock skew giữa các hệ thống, thường chỉ vài phút và phải phù hợp rủi ro. Một số thư viện cũng hỗ trợ cấu hình clock skew.

Giả sử hệ thống dùng `leeway = 5 giây` (chỉ để minh họa):

~~~text
Kiểm tra nghiêm ngặt:
  token valid if now < exp

Nếu validator áp dụng leeway cho exp:
  token may pass local exp check when now < exp + 5 seconds

Kiểm tra nbf với leeway:
  token may pass local nbf check when now + 5 seconds >= nbf
~~~

**Đánh đổi:** leeway cho `exp` **mở rộng cửa sổ chấp nhận token so với mốc danh nghĩa**. Với các quyền nhạy cảm, cần đánh giá kỹ tác động và có thể chọn leeway rất nhỏ hoặc bằng 0 nếu đồng hồ đã được quản lý tốt.

Không nên đặt leeway lớn như 1 giờ để “chữa” hệ thống đồng hồ lệch liên tục. Đó là **che lấp sự cố đồng bộ giờ bằng cách giảm an ninh**.

### 7.1. Với opaque token, không tự đảo quyết định `active:false`

Đối với opaque token:

- AS kiểm tra tuổi token, trạng thái grant và revocation khi tạo kết quả introspection.
- RS có thể kiểm tra `exp` theo hợp đồng và áp dụng chính sách leeway riêng **nếu đã được thẩm định**.
- Nếu AS đã trả `{"active":false}` đáng tin cậy, RS **không được đổi thành true chỉ vì đồng hồ RS nghĩ token chưa hết hạn**.
- Nếu AS trả `active:true` nhưng `exp` đã quá thời gian RS tin cậy, RS có thể từ chối bảo thủ hoặc báo lỗi inconsistency; **không tự cho phép thêm**.

Điều này khác một JWT validator hoàn toàn offline: JWT validator tự đánh giá claims thời gian, còn opaque RS có **quyết định trạng thái từ AS** làm điều kiện đầu tiên.

### 7.2. Đặt leeway ở đâu?

Hợp đồng AS–RS phải nói rõ:

1. AS có cho phép leeway khi quyết định `active` không?
2. RS có kiểm tra `exp`/`nbf` bổ sung không và dùng leeway bao nhiêu?
3. Cùng một leeway có áp dụng trên mọi API/tenant không, hay có chính sách rủi ro riêng?
4. Cache kết quả introspection có được sống qua `exp` không? **Thông thường không nên.**
5. Việc phát hiện đồng hồ drift có tạo cảnh báo hoặc tạm dừng xử lý nhạy cảm không?

**Khuyến nghị:** đồng bộ đồng hồ tốt và đặt leeway tối thiểu. Không dựa vào leeway để tiếp tục dùng kết quả cache introspection đã hết hạn hoặc token đã bị AS thu hồi.

## 8. Introspection và đồng hồ: ai quyết định `active`?

Với opaque token, AS nắm trạng thái token hoặc có cơ chế tra trạng thái đáng tin cậy. Khi RS gọi RFC 7662 introspection, AS quyết định `active` dựa trên chính sách như token tồn tại, chưa bị thu hồi, chưa hết hạn, đã đến thời điểm được phép sử dụng, client/grant còn hiệu lực và quyền caller introspection.

Một mô hình giản lược:

~~~text
function introspect_token(raw_token, authenticated_rs):
    require authorized_introspection_caller(authenticated_rs)
    record = token_store.lookup_securely(raw_token)

    if record absent:
        return {"active": false}

    now = as_authoritative_utc_seconds()
    if record.revoked_at is not null:
        return {"active": false}
    if now < record.not_before:
        return {"active": false}
    if now >= record.expires_at:
        return {"active": false}
    if not client_and_grant_still_eligible(record):
        return {"active": false}

    return {
        "active": true,
        "exp": record.expires_at,
        "iat": record.issued_at,
        "nbf": record.not_before,
        "scope": serialize_scopes(record.scopes),
        "aud": record.audience,
        "iss": record.issuer
    }
~~~

Đây là **mã giả** về một chính sách triển khai; RFC 7662 không bắt buộc mọi AS phải lưu Token Store hay dùng chính thuật toán trên. Đặc biệt, **AS có thể giới hạn response theo danh tính RS caller** và không tiết lộ metadata khi token không dành cho RS đó.

### 8.1. `active` mang nghĩa trạng thái tại thời điểm AS đánh giá

Introspection trả `active:true` có nghĩa AS đã coi token hoạt động **tại lúc đánh giá**. Nó **không đảm bảo**:

- Token sẽ còn active 5 phút sau.
- Token không thể bị thu hồi một mili giây sau khi AS trả response.
- Token dùng được tại mọi RS hoặc đủ quyền mọi endpoint.
- Kết quả được cache có thể được dùng vô thời hạn.

RS phải kiểm tra **audience, issuer, scope, thời hạn và quyền nghiệp vụ** trước khi cho phép request. Nếu AS không trả `exp`, RS cần chính sách TTL/introspection rõ ràng; không tự suy thời điểm hết hạn từ tên token.

### 8.2. Introspection request không truyền thời gian client làm căn cứ

Một request introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Không có tham số chuẩn RFC 7662 bắt buộc `current_time` do RS/client gửi để AS quyết định active. AS dùng **nguồn thời gian đáng tin cậy của chính hệ thống**. Không cho input như `X-Now: 2099-01-01` hoặc `client_time` ảnh hưởng tới quyết định hết hạn.

Nếu hệ thống có extension thời gian riêng, phải bảo vệ nó khỏi người gọi chưa tin cậy và ghi rõ ngữ nghĩa, nhưng không nên dùng giờ client làm nguồn quyền lực của trạng thái token.

## 9. TTL của cache introspection phải tính từ thời gian server

Để giảm tải, RS có thể cache kết quả introspection tích cực trong một thời hạn ngắn. **TTL cache không đồng nhất với lifetime của access token.**

Giả sử:

- RS đặt `max_positive_cache_ttl = 20 giây`.
- Token `exp` còn 12 giây theo đồng hồ RS đã được đồng bộ.
- RS dành `safety_margin = 2 giây` để giảm rủi ro làm tròn, độ trễ và sai lệch nhỏ.

Khi đó:

\[
TTL_{cache}=\max(0,\min(TTL_{policy},exp-now-safetyMargin))
\]

Kết quả:

~~~text
remaining = 12 seconds
max_positive_cache_ttl = 20 seconds
safety_margin = 2 seconds

ttl = max(0, min(20, 12 - 2)) = 10 seconds
~~~

**RS chỉ cache trong tối đa 10 giây**, không phải 20 giây và không phải thời hạn gốc 15 phút.

### 9.1. Mô hình cache an toàn

~~~text
result = trusted_introspection(token)
require result.active is Boolean true
require issuer_audience_scope_contract_valid(result)
require no_expiry_or_time_policy_violation(result)

now_wall = synchronized_utc_seconds()
now_mono = monotonic_now()

if result.exp exists:
    remaining_ttl = result.exp - now_wall - clock_safety_margin
    ttl = max(0, min(configured_max_positive_ttl, remaining_ttl))
else:
    ttl = ttl_per_explicit_as_rs_contract_or_zero

if ttl > 0:
    cache[
        issuer_id,
        rs_identity,
        expected_audience,
        HMAC_SHA256(local_cache_key, token)
    ] = (validated_result, monotonic_deadline = now_mono + ttl)

# Khi đọc cache:
require monotonic_now() < monotonic_deadline
require time_policy_still_valid_for_cached_result()
~~~

Đây là pseudocode, không phải cache library hoàn chỉnh. Mốc **monotonic deadline** giúp đo TTL trong một tiến trình không phụ thuộc những hiệu chỉnh wall-clock thông thường. Nếu cache phân tán/qua restart, không thể đưa giá trị monotonic của máy A sang máy B mà diễn giải như cùng một clock.

**HMAC trong cache key** là lựa chọn thiết kế để tránh đưa Bearer token thô vào key có thể đi vào metrics/logs. Không phải yêu cầu của RFC, và khóa/cache vẫn phải được bảo vệ.

### 9.2. Vì sao margin không sửa được clock skew lớn?

Nếu RS chậm hơn thời gian thực **40 giây**, công thức `exp - now - 2` có thể cho TTL dài hơn thời gian còn thực tế. Safety margin 2 giây **không bù được 40 giây drift**.

Do đó:

1. **Đồng bộ server clock trước**, không chỉ dùng công thức TTL.
2. Giám sát offset/drift và phát hiện node có đồng hồ bất thường.
3. Chọn margin đáp ứng độ sai lệch tối đa được quản lý và rủi ro endpoint.
4. Không sử dụng clock skew leeway để **kéo dài cache** vượt quá `exp` danh nghĩa.
5. Khi nguồn giờ không đủ tin cậy, áp dụng chính sách an toàn hơn, đặc biệt với API ghi dữ liệu.

### 9.3. Cache `active:false` và lỗi hạ tầng

Kết quả `active:false` có thể được cache **rất ngắn** theo hợp đồng để giảm brute-force introspection. Tuy nhiên, hệ thống nhiều replica có thể gặp trễ đồng bộ: token vừa cấp trên AS-A chưa xuất hiện ở AS-B và tạm bị coi inactive.

**Không** cache:

~~~text
AS timeout -> {"active": false}   # Sai: mất mạng không chứng minh token invalid
AS HTTP 500 -> {"active": false}  # Sai: lỗi AS không phải token inactive
~~~

Lỗi kết nối, TLS, DNS, protocol response hoặc credential introspection của RS phải được phân loại là **verification unavailable** hay lỗi tích hợp. Nếu không có cache hợp lệ theo chính sách, RS **fail closed**.

## 10. Thu hồi token và thời điểm hiệu lực

**Expiration** và **revocation** là hai cơ chế khác nhau:

- **Expiration:** Token hết hạn theo mốc thời gian được xác định khi phát hành hoặc theo chính sách token.
- **Revocation:** Token có thể bị vô hiệu **trước hạn**, ví dụ phát hiện rò rỉ token hoặc người dùng rút quyền.
- **Grant/client disable:** AS có thể ngừng chấp nhận token khi grant hoặc client không còn hợp lệ theo chính sách.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát token và xác định exp
    Active --> Expired: server time đạt exp
    Active --> Revoked: AS thu hồi trước exp
    Active --> Disabled: Grant/client bị vô hiệu
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

### 10.1. Thời điểm thu hồi khác thời điểm RS biết thu hồi

Ví dụ:

~~~text
10:00:00 AS cấp token, exp=10:15:00.
10:08:00 RS introspect: active=true, cache tối đa 20 giây.
10:08:07 AS nhận revocation và ghi token revoked.
10:08:20 RS hết TTL cache, introspect lại: active=false.
~~~

Theo policy cache ở ví dụ, token có thể được RS chấp nhận trong khoảng **13 giây sau khi AS ghi revoked**, nếu không có cơ chế đẩy thông báo vô hiệu cache. Đây là **cửa sổ chậm thu hồi**.

Nếu hệ thống cần SLO “token bị lộ phải ngừng được chấp nhận trong 5 giây”, TTL cache 20 giây **không đáp ứng trong trường hợp xấu nhất**. Cần rút TTL, thiết kế push invalidation hoặc dùng xác minh trạng thái mới cho endpoint rủi ro cao.

Không đặt `revoked_at` trong tương lai chỉ vì đồng hồ khác nhau; định nghĩa thời điểm thu hồi từ **nguồn giờ tin cậy**, lưu chính sách idempotent và replication nhất quán.

### 10.2. Khi revoke vừa xảy ra sát `exp`

Nếu token sẽ hết hạn sau 1 giây, revocation vẫn có thể quan trọng với request đang xử lý hoặc hệ thống có cache. RS cần thực thi trạng thái chấp nhận token tại **thời điểm xác thực** theo hợp đồng; với thao tác ghi kéo dài, có thể cần kiểm tra lại quyền trước khi commit.

Việc kiểm tra lại trước commit là **quy tắc nghiệp vụ/kiến trúc bổ sung** cho thao tác rủi ro, không phải yêu cầu mặc định của mọi endpoint OAuth.

## 11. Lỗi thời gian trong hệ thống phân tán

### 11.1. Load balancer chuyển request sang AS replica khác

AS có nhiều node và Token Store replication:

~~~text
Client -> AS-A /token
RS     -> AS-B /introspect
~~~

Nếu AS-B chạy chậm hoặc Token Store replica chưa đồng bộ, token mới có thể trả `active:false` dù vừa được AS-A cấp.

Giải pháp có thể bao gồm:

- Đồng bộ thời gian của **mọi node AS và database**.
- Thiết kế read-after-write consistency hoặc routing/replication phù hợp cho token mới.
- Giám sát time offset và replication lag **riêng**, không gộp hai nguyên nhân.
- Giảm việc RS cache kết quả âm quá lâu khi token vừa phát hành có thể chưa xuất hiện ở một replica.

### 11.2. Container và máy ảo

Container thường sử dụng đồng hồ hệ thống của host; thay đổi/hỏng clock ở host ảnh hưởng nhiều container cùng lúc. Máy ảo có thể lệch sau suspend, snapshot/restore hoặc migrate nếu cấu hình đồng bộ giờ không phù hợp.

**Không giả định** mỗi container có clock độc lập chính xác. Cần quản lý **host/NTP/VM time synchronization** và giám sát từ góc nhìn workload đang chạy.

### 11.3. Serverless và autoscaling

Một instance mới được tạo ngay trước request đầu tiên cần có thời gian tin cậy. Autoscaling tăng số node, cũng tăng số điểm có khả năng bị clock drift. Nên kiểm tra đồng bộ giờ trong readiness/health policy khi hệ thống phụ thuộc nghiêm ngặt vào expiration.

### 11.4. Time jump tiến hoặc lùi

Nếu wall-clock bị **nhảy về tương lai**, một loạt token có thể bị từ chối sớm. Nếu nó **nhảy về quá khứ**, token tưởng hết hạn có thể có vẻ còn hiệu lực.

Giải pháp phòng ngừa:

- Không cho ứng dụng tự chỉnh system time tùy ý.
- Giới hạn quản trị viên/process có quyền thay đồng hồ.
- Giám sát jump/offset, cảnh báo theo ngưỡng.
- Dùng monotonic deadline cho timeout và cache duration.
- Khi phát hiện drift vượt ngưỡng an toàn, **không tiếp tục xác minh token bằng đồng hồ bị nghi sai** như không có chuyện gì xảy ra.

## 12. Đồng bộ giờ bằng dịch vụ thời gian hạ tầng

Một hệ thống production thường dùng cơ chế đồng bộ giờ như **NTP** hoặc dịch vụ thời gian do hạ tầng cung cấp. Trong môi trường Linux, `chrony` là một ví dụ triển khai NTP; môi trường khác có dịch vụ tương đương.

Mục tiêu:

1. Tất cả AS, RS, Token Store, gateway và cache có **đồng hồ được đồng bộ** trong giới hạn được định nghĩa.
2. Mỗi node đo được **offset**, trạng thái đồng bộ và sự thay đổi thời gian bất thường.
3. Nguồn thời gian được **kiểm soát về bảo mật**; không tin vào một máy chủ thời gian tùy ý do input client chỉ tới.
4. Có dự phòng và quy tắc xử lý khi không thể liên lạc với nguồn đồng bộ.
5. Có runbook khi offset vượt ngưỡng và kiểm tra lại trước khi node phục vụ request nhạy cảm.

### 12.1. Cần giám sát những tín hiệu nào?

| Tín hiệu | Ý nghĩa | Phản ứng gợi ý |
| --- | --- | --- |
| **Clock offset so với nguồn tham chiếu** | Đồng hồ node nhanh/chậm bao nhiêu | Cảnh báo khi vượt ngưỡng chính sách |
| **Time sync status** | Node có đang đồng bộ hay mất nguồn giờ | Điều tra, hạn chế node xác minh token nếu rủi ro cao |
| **Step/jump event** | Đồng hồ vừa bị chỉnh đột ngột | Kiểm tra cache/TTL và quyết định authentication |
| **AS–RS observed disagreement** | RS thấy `exp` trái ngược trạng thái AS | Điều tra clock drift, contract, data consistency |
| **Token expired rejection spike** | Số lượng token bị từ chối do hạn tăng bất thường | Kiểm tra giờ, AS policy, thay đổi TTL và clock |
| **Introspection latency p95/p99** | Độ trễ gọi AS ảnh hưởng thời gian còn lại của token/cache | Điều chỉnh timeout, HA và capacity |
| **Revocation propagation lag** | Thời gian từ revoke ở AS đến lúc RS ngừng chấp nhận | Kiểm tra TTL cache, invalidation và replication |

Ví dụ mục tiêu **giả định**:

~~~text
warning_clock_offset = 100 milliseconds
critical_clock_offset = 500 milliseconds
max_introspection_positive_cache_ttl = 15 seconds
~~~

Các số trên chỉ là **SLO ví dụ**, không phải ngưỡng bắt buộc của RFC hoặc phù hợp cho mọi hạ tầng. Ngưỡng thực tế cần xét độ chính xác của nguồn thời gian, độ trễ mạng, threat model, giới hạn latency và yêu cầu nghiệp vụ.

### 12.2. Khi mất đồng bộ nhưng chưa lệch nhiều

Một node có thể mất kết nối với time source trong thời gian ngắn nhưng offset chưa quá lớn. Nên có **chính sách holdover**: giám sát uncertainty tăng theo thời gian, cảnh báo và hạn chế xử lý nếu vượt ngưỡng.

**Không** khẳng định đồng hồ luôn đúng chỉ vì hiện tại trả một timestamp hợp lệ. Khả năng tin cậy phụ thuộc thời gian kể từ lần đồng bộ, độ ổn định clock và nguồn tham chiếu.

### 12.3. Không dùng giờ máy client làm căn cứ bảo mật

Giờ browser/mobile có thể bị chỉnh bởi người dùng hoặc hỏng vì timezone/clock drift. Client có thể dùng giờ local để **dự đoán** khi nào cần refresh token nhằm cải thiện UX, nhưng **không được quyết định token hợp lệ ở RS**.

AS và RS sử dụng giờ server đáng tin cậy. Nếu giờ client sai, refresh có thể diễn ra quá sớm hoặc quá muộn; RS vẫn xác minh trên hệ thống thời gian được quản lý.

## 13. Timezone, daylight saving time và những lỗi biểu diễn timestamp

**Timezone không làm thay đổi thời điểm thực** của token expiration. Vấn đề xuất hiện khi ứng dụng **lưu/parse timestamp như một giờ địa phương không có timezone** hoặc tự chuyển đổi dữ liệu theo cách không nhất quán.

Ví dụ cùng một thời điểm:

~~~text
UTC:               2026-12-05T10:15:00Z
Asia/Ho_Chi_Minh:  2026-12-05T17:15:00+07:00
~~~

Hai chuỗi mô tả **cùng thời điểm**, không phải token đã được gia hạn 7 giờ. Nếu một node lưu `2026-12-05 17:15:00` nhưng node khác đọc như UTC, kết quả có thể sai 7 giờ.

Những quy tắc nên áp dụng:

- Lưu thời điểm tuyệt đối ở định dạng **Unix seconds** hoặc kiểu timestamp có timezone/offset được định nghĩa rõ.
- Chỉ chuyển sang timezone người dùng **khi hiển thị**, không dùng để xác minh token.
- Tránh parse chuỗi `yyyy-MM-dd HH:mm:ss` không kèm timezone làm nguồn bảo mật.
- Cẩn trọng với **daylight saving time (DST)** nếu hạ tầng/ứng dụng chạy ở vùng có đổi giờ mùa hè.
- Tránh tự tính TTL qua phép trừ **ngày lịch** hoặc giờ trên giao diện; TTL là **duration tính bằng giây**.
- Không nhầm kiểu database `timestamp without time zone` với một Unix instant đã chuẩn hóa.

### 13.1. Không nhầm đơn vị hoặc độ chính xác

Những sai lầm có thể xuất hiện đồng thời:

| Lỗi | Ví dụ | Hậu quả |
| --- | --- | --- |
| Giây so với mili giây | `Date.now() >= exp` | Token bị từ chối sớm bất thường |
| Mili giây so với giây | Lưu `exp*1000` vào cột được đọc như giây | Token có vẻ sống rất lâu |
| Múi giờ không rõ | `2026-12-05 17:15:00` nhưng không ghi `+07:00` | Các node diễn giải khác nhau |
| Làm tròn không kiểm soát | Lấy ceil thay floor ở chỗ tính TTL | Có thể mở rộng cửa sổ chấp nhận |
| Tràn số | Cột integer quá nhỏ hoặc epoch vượt giới hạn | Tính sai expiry hoặc exception |
| Đồng hồ âm/cũ | Clock bị chỉnh về quá khứ | Token tưởng còn hạn |

**Đừng dùng timestamp ngoài phạm vi kiểu số được hỗ trợ.** Khi parse `exp`, validator nên kiểm tra số hợp lệ, không âm nếu chính sách yêu cầu, trong miền thời gian có thể xử lý, và từ chối dữ liệu sai kiểu thay vì ép chuỗi thành quyền truy cập.

### 13.2. Leap second không phải lý do bỏ kiểm tra hết hạn

Unix/POSIX time và các hệ điều hành có quy ước quản lý leap second khác nhau. Ứng dụng bảo mật nên dùng các thư viện thời gian chuẩn, nguồn đồng bộ thời gian được quản trị và quy tắc timestamp thống nhất; **không tự viết thuật toán cộng/trừ leap second** vào `exp` trong từng RS.

Nếu hạ tầng áp dụng time smearing, cần biết mọi thành phần quan trọng có đồng bộ chính sách và offset trong ngưỡng không. Bất kể cách xử lý nào, token đã bị AS đánh dấu inactive không được cho phép chỉ vì cách hiển thị giây nhuận khác nhau.

## 14. Client refresh sớm: tối ưu trải nghiệm, không quyết định quyền

Khi AS trả `expires_in`, client có thể **chủ động refresh sớm** một chút để giảm request bị HTTP 401 lúc chuyển trang.

Ví dụ:

~~~text
Token response:
  expires_in = 900 seconds

Client policy:
  refresh_buffer = 60 seconds
  attempt_refresh_after ≈ 840 seconds
~~~

Các giá trị trên minh họa cách chọn **thời điểm thử refresh**, không phải thay đổi `exp` trên AS.

Client cần nhớ:

1. Đồng hồ client **không phải nguồn xác minh token ở RS**.
2. Mạng có độ trễ và thiết bị có thể ngủ/tạm dừng, nên thời điểm refresh thực tế không luôn đúng lịch.
3. Refresh token nếu có là credential **khác access token**, gửi tới AS và có lifetime/rotation/thu hồi riêng.
4. Client **không được xin thêm scope hoặc audience ngoài grant** chỉ nhờ refresh.
5. Nếu AS không cấp refresh token, client cần một luồng authorization phù hợp thay vì tạo giá trị hết hạn mới ở local.

### 14.1. Refresh token và thời gian server

AS có thể đặt thời hạn tuyệt đối, sliding expiration, idle timeout hoặc rotation policy cho refresh token theo thiết kế. Đó là **chính sách riêng**, không đồng nhất với `expires_in` của access token.

Nếu refresh token đã hết hạn, client không được tiếp tục đổi lấy access token chỉ vì đồng hồ client chậm. AS phải kiểm tra thời điểm, trạng thái, client binding, replay/rotation và chính sách grant.

### 14.2. Session timeout khác access token expiration

Một ứng dụng web có thể có:

- Session cookie tồn tại 8 giờ.
- Access token cho Orders API tồn tại 15 phút.
- Refresh token theo chính sách AS có lifecycle dài hơn hoặc ngắn hơn.

Ba thời hạn không nhất thiết bằng nhau. **Session còn sống không có nghĩa Bearer access token cũ còn hiệu lực**. BFF hoặc backend phải tự xin token mới khi được phép; không tái sử dụng token đã hết hạn trong các request resource.

## 15. So sánh quản lý thời gian của opaque token và JWT

Cả hai loại access token đều cần giới hạn thời gian, nhưng **nguồn đánh giá trạng thái** khác nhau:

| Khía cạnh | Opaque reference access token | JWT access token ký số |
| --- | --- | --- |
| Giá trị token trên wire | Handle khó đoán, RS thường không đọc claim | Token có cấu trúc header/payload/signature |
| Kiểm tra thời gian chính | AS dùng trạng thái token; RS tin introspection và policy cache | RS kiểm tra `exp`/`nbf` bằng clock của mình sau khi xác minh chữ ký |
| Metadata `exp` | Tùy chọn trong RFC 7662, có thể bắt buộc theo hợp đồng nội bộ | Claim trong JWT access token profile thường được quy định theo profile áp dụng |
| Clock skew | Quan trọng giữa AS, RS và cache | Quan trọng giữa AS ký token và RS xác minh JWT |
| Thu hồi trước hạn | AS có thể phản ánh trạng thái qua introspection; bị ảnh hưởng bởi TTL cache | Offline validation không tự biết revocation mới nếu không có cơ chế bổ sung |
| Leeway | AS và RS phải thống nhất policy, không đảo `active:false` | Validator JWT có thể dùng leeway nhỏ theo policy |
| Lỗi AS không sẵn sàng | RS có thể phụ thuộc introspection/cache | RS có thể tiếp tục verify offline nếu có khóa và thông tin tin cậy còn hợp lệ |

### 15.1. JWT phải xác minh chữ ký trước khi tin thời gian

Một JWT payload có thể ghi:

~~~json
{
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

**Không được chỉ decode Base64url rồi tin giá trị `exp`.** RS phải xác minh signature, algorithm allowlist, issuer, audience, token profile, các claim thời gian và quyền. Một payload JSON tự khai báo `exp=2099` không làm token hợp lệ.

### 15.2. Opaque token không cho RS tự parse hạn dùng

Với opaque token, RS không được nhìn chuỗi `ot_...` rồi suy rằng ba ký tự cuối là expiry, hay tự đọc JWT nếu token tình cờ có dấu chấm. Hợp đồng xác minh **không phụ thuộc format nội bộ** của AS.

Một opaque token có thể không có `exp` trả ra nhưng AS vẫn biết thời điểm hết hạn. Khi đó **cần hợp đồng TTL hợp lệ** để RS cache đúng và phát hiện lỗi đồng hồ, chứ không tự gán hạn dùng theo độ dài token.

## 16. Tính sẵn sàng và fail closed khi giờ hoặc introspection không tin cậy

Một quyết định authentication cần có **bằng chứng tin cậy** từ AS hoặc một kết quả xác minh được cache **còn đúng TTL**. Hỏng nguồn thời gian cũng có thể làm quyết định đó mất độ tin cậy.

| Tình huống | Có thể suy token hợp lệ không? | Hành vi RS |
| --- | --- | --- |
| AS trả `active:true`, token đúng issuer/audience/scope, thời gian hợp lệ | Có thể, nếu mọi policy đạt | Tiếp tục kiểm tra ACL |
| AS trả `active:false` | **Không** | Từ chối token |
| RS có clock nhanh, local exp đã qua trong khi AS vừa trả active | Không nên bỏ qua bất nhất | Từ chối bảo thủ và ghi cảnh báo drift/policy |
| RS có clock chậm vượt ngưỡng quản trị | Clock local không đủ tin cậy | Hạn chế/xử lý an toàn, không gia hạn cache theo giờ sai |
| AS timeout, cache đúng context chưa hết TTL | Có kết quả đã xác minh theo policy | Có thể dùng nếu clock/cache deadline vẫn tin cậy |
| AS timeout, không có cache hoặc cache quá hạn | **Không** | **Fail closed**; có thể trả HTTP 503 |
| AS credential introspection của RS sai | Chưa xác minh được, lỗi cấu hình | Không coi token client invalid; cảnh báo vận hành |
| AS replica chưa thấy token do lag | Chưa có kết quả active đáng tin | Theo policy, thường từ chối tạm thời; điều tra consistency |
| RS phát hiện `exp` sai kiểu hoặc bất thường theo contract | Không đủ metadata tin cậy | Không tự ép dữ liệu thành token hợp lệ |

**Fail closed** nghĩa là **không cấp quyền nếu không có căn cứ xác minh còn hiệu lực**, nhưng vẫn cần phân biệt:

- **401 `invalid_token`:** token đã được xác định không hợp lệ hoặc không thể được chấp nhận ở RS.
- **403 `insufficient_scope`:** token đã được chấp nhận nhưng không đủ quyền endpoint.
- **503 hoặc lỗi hạ tầng phù hợp:** chưa thể xác minh do AS/TLS/clock/infrastructure và không có cache hợp lệ.

Không thay `active:false` bằng `true` chỉ vì local time nghĩ token còn hạn. Không kéo dài cache hết TTL để giữ tỷ lệ request thành công trong một đợt AS outage.

### 16.1. Circuit breaker và timeout sử dụng monotonic duration

Khi AS chậm, RS cần timeout rõ ràng:

~~~text
deadline = monotonic_now() + 800 milliseconds
response = call_introspection(deadline)

if timeout:
    if valid_cached_result_for_same_issuer_rs_audience:
        proceed_with_cached_authentication_policy()
    else:
        fail_closed_as_unavailable()
~~~

Các tham số trên là **ví dụ vận hành**, không bắt buộc của RFC. Retry phải **có giới hạn** và tránh làm AS quá tải; circuit breaker không được biến thành cơ chế “tắt authentication”.

**Monotonic deadline** cho timeout khác hẳn `exp`; không lấy thời gian monotonic ở một request rồi ghi vào Token Store như absolute expiration.

### 16.2. Long-running requests và ranh giới thời điểm xác thực

Một request ghi dữ liệu có thể bắt đầu trước khi token hết hạn nhưng hoàn thành sau đó.

~~~text
10:14:59 RS xác minh access token còn hạn.
10:15:00 Token đạt exp.
10:15:03 Request hoàn tất update.
~~~

OAuth không mặc định yêu cầu mọi request đang chạy phải bị ngắt đúng mili giây đạt `exp`. Hệ thống cần quyết định **authentication tại thời điểm request bắt đầu** hay **kiểm tra lại trước commit** đối với hành động nhạy cảm.

Nếu cần revalidation, phải cân nhắc hiệu năng, idempotency, transaction, quyền thay đổi giữa request và commit, cũng như trường hợp AS không khả dụng. Dù lựa chọn nào, cần ghi nhận trong threat model và test; không tuyên bố một lựa chọn là quy tắc chuẩn cho mọi API.

## 17. Ví dụ Java và Spring Security: tiêm Clock để kiểm tra hạn dùng

### 17.1. Java `Clock` giúp kiểm thử boundary chính xác

Trong Java, thay vì gọi `Instant.now()` rải rác, một component có thể nhận `Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(long expEpochSeconds) {
        Instant exp = Instant.ofEpochSecond(expEpochSeconds);
        Instant now = clock.instant();
        return !now.isBefore(exp);
    }

    public boolean isNotYetValid(long nbfEpochSeconds) {
        Instant nbf = Instant.ofEpochSecond(nbfEpochSeconds);
        return clock.instant().isBefore(nbf);
    }
}
~~~

Đây là ví dụ **thư viện Java chuẩn** mô tả so sánh nghiêm ngặt, chưa thêm leeway. Với dữ liệu bên ngoài, production code phải kiểm tra kiểu, miền giá trị, lỗi parse và hợp đồng `exp` có thể vắng mặt.

### 17.2. Test tại đúng ranh giới `exp`

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

long exp = 1893456000L;

Clock before = Clock.fixed(Instant.ofEpochSecond(exp - 1), ZoneOffset.UTC);
Clock atExp = Clock.fixed(Instant.ofEpochSecond(exp), ZoneOffset.UTC);
Clock after = Clock.fixed(Instant.ofEpochSecond(exp + 1), ZoneOffset.UTC);

assert !new ExpirationPolicy(before).isExpired(exp);
assert new ExpirationPolicy(atExp).isExpired(exp);
assert new ExpirationPolicy(after).isExpired(exp);
~~~

Đoạn test là snippet Java minh họa, cần đặt trong unit test và bật Java assertions nếu dùng `assert` trực tiếp. Khi dùng JUnit, nên dùng assertions của framework để kiểm thử không phụ thuộc JVM assertion flag.

**Ưu điểm:** không cần đợi thời gian thực hay chỉnh đồng hồ hệ điều hành để test boundary.

### 17.3. Spring Security Opaque Token Introspection

Spring Security Resource Server có thể dùng introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential introspection của RS phải được lưu trong secret manager hoặc cấu hình runtime an toàn, không đưa vào source repository. Ví dụ trên giả định phương thức authentication mà AS hỗ trợ; nếu AS yêu cầu mTLS/private-key JWT, RS phải cấu hình client introspection tương ứng.

Endpoint kiểm tra scope:

~~~java
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Các import, dependency và cấu hình phải khớp phiên bản Spring Security đang sử dụng.

**Quan trọng:** việc framework tạo Authentication từ introspection và ánh xạ scope **không tự bảo đảm** chính sách `aud`/`iss`, TTL cache, clock drift hoặc sender-binding riêng của hệ thống đã được thực thi. Cần cấu hình `OpaqueTokenIntrospector` tùy biến hoặc điểm mở rộng xác minh phù hợp với hợp đồng AS–RS.

### 17.4. Wrapper introspector kiểm tra thời hạn theo hợp đồng

Mã giả:

~~~text
function validating_introspector(raw_token):
    principal = trusted_delegate_introspector.introspect(raw_token)
    attrs = principal.attributes

    require expected_issuer_binding(attrs, trusted_as)
    require expected_audience_binding(attrs, ORDERS_API)
    require scopes_and_sender_constraints_are_trusted(attrs)

    # active đã được delegate xác minh từ AS; không tự làm active:false -> true
    if attrs.exp is present:
        require attrs.exp is a valid Unix timestamp (seconds)
        require synchronized_server_now_seconds() < attrs.exp
    else:
        require explicit_no_exp_metadata_policy_is_satisfied()

    if attrs.nbf is present:
        require synchronized_server_now_seconds() >= attrs.nbf

    return principal
~~~

Đây là **pseudocode**, không phải Java chạy trực tiếp. Nếu AS có hợp đồng audience-aware theo caller thay vì trả `aud`, validator phải kiểm tra bảo đảm tương đương được ghi rõ. Đối với `nbf`/`exp`, nếu hệ thống dùng leeway thì giá trị và tác động phải được review trước và áp dụng thống nhất.

### 17.5. JWT validator khác opaque introspector

Spring Security có cơ chế validator timestamp cho JWT trong các phiên bản/thư viện thích hợp. Nhưng **không được nhầm cấu hình clock skew của JWT decoder với kiểm soát expiry cho opaque token qua introspection**. Hai đường xác minh khác nhau và cần kiểm thử độc lập.

## 18. Case study: Orders API trên nhiều server

### 18.1. Bối cảnh

Hệ thống thương mại sử dụng:

- **AS-A và AS-B:** hai Authorization Server replicas sau load balancer, dùng Token Store nhất quán theo chính sách.
- **Orders RS-1 và RS-2:** cùng phục vụ audience `https://api.example.com/orders`.
- **OAuth client:** `shop-web` dùng Authorization Code + PKCE.
- **Opaque Bearer access token:** scope `orders.read` hoặc `orders.write`, TTL ví dụ **15 phút**.
- **Introspection:** RS hỏi AS qua HTTPS, xác thực danh tính RS riêng.
- **Cache tại RS:** positive cache tối đa **15 giây**, không vượt `exp`, có safety margin.

### 18.2. Trường hợp A — Đồng hồ được đồng bộ

~~~text
10:00:00 AS-A phát token T1:
         iat = 10:00:00, nbf = 10:00:00, exp = 10:15:00.

10:05:00 RS-1 nhận GET /orders/123 với T1.
         Introspection trả active=true, aud=Orders, scope=orders.read.
         RS-1 kiểm tra user-42 được xem đơn 123.
         -> Cho phép đọc.

10:15:00 RS-1 nhận lại T1.
         AS đã coi token hết hạn; introspection mới active=false.
         Cache cũ không được kéo dài qua exp.
         -> Từ chối.
~~~

Token được xử lý nhất quán theo mốc thời gian tuyệt đối, không phụ thuộc timezone của client.

### 18.3. Trường hợp B — RS-2 chạy nhanh 30 giây

~~~text
Thời gian thực: 10:14:40.
RS-2 clock:    10:15:10.
AS clock:      10:14:40.

AS có thể trả active=true.
RS-2 thấy local exp đã qua -> từ chối sớm theo policy.
~~~

Hành động vận hành:

1. Kiểm tra offset/đồng bộ của RS-2.
2. Không tăng leeway vô hạn chỉ để ẩn lỗi.
3. Nếu clock drift vượt ngưỡng, đưa RS-2 ra khỏi pool hoặc hạn chế việc nó xác minh token cho đến khi phục hồi theo runbook.
4. Quan sát tỷ lệ 401 tăng đột biến theo **instance** để phân biệt lỗi giờ với lỗi quyền thật.

### 18.4. Trường hợp C — RS-1 chạy chậm 30 giây

~~~text
Thời gian thực: 10:15:10.
RS-1 clock:    10:14:40.
AS clock:      10:15:10.

Nếu RS chỉ tin local exp, nó có thể nghĩ token vẫn còn hạn.
Nếu RS introspect mới, AS trả active=false.
Nếu RS dùng cache cũ quá hạn vì clock sai, có nguy cơ cho truy cập quá hạn.
~~~

Đây là lý do RS phải có **đồng hồ tin cậy**, kiểm soát TTL cache và dùng `active` từ AS theo chính sách. Không coi synchronized wall-clock là bài toán chỉ thuộc đội hạ tầng.

### 18.5. Trường hợp D — Token bị thu hồi lúc đang cache

~~~text
10:07:00 RS-1 cache T1 là active=true, TTL=15 giây.
10:07:05 AS thu hồi T1.
10:07:15 Cache RS-1 hết TTL; introspection mới trả active=false.
~~~

Trong ví dụ, có thể có **cửa sổ chậm thu hồi tối đa khoảng 10 giây** sau khi AS thu hồi, nếu không có cơ chế invalidation. Nếu đây là token cho thao tác thanh toán rủi ro cao, cần đánh giá lại TTL, cơ chế vô hiệu ngay hoặc yêu cầu introspection mới trước thao tác.

### 18.6. Trường hợp E — AS-B có replica lag

AS-A vừa phát hành T2 lúc `10:10:00`; AS-B chưa đọc được bản ghi T2 trong Token Store. RS introspect qua AS-B nhận `active:false`.

Không kết luận “clock skew” trước khi kiểm tra **độ trễ replication**. Cần phân biệt lỗi trạng thái phân tán với lỗi thời gian: cả hai gây kết quả bất nhất nhưng cách khắc phục không giống nhau.

### 18.7. Trường hợp F — AS không sẵn sàng

RS nhận một request dùng token T3 chưa có cache hợp lệ, nhưng AS timeout. Dù request tới trước `exp` theo RS, việc **chưa thể xác minh token** vẫn khiến RS phải **fail closed**.

Nếu có cache đúng issuer/audience/caller và còn TTL, RS có thể sử dụng theo chính sách, nhưng không tự kéo dài hạn sử dụng token hoặc bỏ qua quyền trên từng đơn hàng.

## 19. Ma trận kiểm thử thời gian server và expiration

| Kiểm thử | Dữ liệu/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Trước `exp` đúng 1 giây | `now=exp-1`, active và policy hợp lệ | Có thể chấp nhận |
| Tại chính `exp` | `now=exp` | Hết hạn, từ chối |
| Sau `exp` 1 giây | `now=exp+1` | Từ chối |
| Trước `nbf` 1 giây | `now=nbf-1` | Không chấp nhận nếu `nbf` được áp dụng |
| Tại `nbf` | `now=nbf` | Qua kiểm tra `nbf` |
| `iat` trong tương lai bất thường | `iat > now` ngoài policy | Cảnh báo/từ chối theo hợp đồng |
| `exp` trong introspection là số giây | JSON number | Parse đúng Unix seconds |
| `exp` là số mili giây | Giá trị vượt miền expected | Không âm thầm chấp nhận sai đơn vị |
| `exp` là string hoặc object | Dữ liệu sai kiểu theo contract | Từ chối metadata lỗi khi trường bắt buộc |
| Không có `exp`, policy cho phép chỉ dựa active | `active:true`, AS bảo đảm expiry | RS chỉ chấp nhận theo bảo đảm AS và cache TTL đã thỏa thuận |
| Không có `exp`, policy cần timestamp | Thiếu trường bắt buộc nội bộ | Không cache tùy tiện; từ chối hoặc lỗi tích hợp |
| `expires_in=900` | Token response | Client hiểu là 900 giây tương đối |
| `expires_in` bị hiểu là milliseconds | Client refresh ngay | Test phát hiện lỗi đơn vị |
| Timezone UTC và UTC+7 | Hai biểu diễn của cùng instant | Kết luận expiry giống nhau |
| DST/local time bị đổi | Giờ hiển thị thay đổi | Không đổi thời điểm hết hạn |
| RS chạy nhanh 30 giây | AS active; RS local exp đã qua | Từ chối bảo thủ, cảnh báo drift |
| RS chạy chậm 30 giây | Exp thực tế đã qua | Không kéo dài hạn dựa vào clock sai |
| AS replica bị clock skew | Node A và B quyết định khác nhau | Phát hiện/khắc phục đồng bộ giờ |
| Token mới gặp replica lag | Không tìm thấy token ngay | Không tự cấp quyền; phân loại replication lag |
| Clock jump tiến | Hàng loạt token bị từ chối sớm | Monitoring phát hiện và xử lý node |
| Clock jump lùi | Local cache/TTL có nguy cơ kéo dài | Monotonic deadline và clock policy ngăn vượt hạn |
| Timeout đo bằng monotonic | Wall-clock đổi giữa request | Timeout không bị kéo dài bất thường |
| Leeway nhỏ đã cấu hình | Sai lệch trong ngưỡng cho phép | Xử lý nhất quán theo contract |
| Leeway lớn không được phê duyệt | `exp` đã qua lâu | Từ chối, không mở rộng quyền |
| AS `active:false` nhưng RS nghĩ chưa hết hạn | Introspection âm đáng tin | RS không tự đổi thành active=true |
| AS `active:true` nhưng aud sai | Đúng thời gian, sai audience | RS từ chối |
| AS `active:true` nhưng scope không đủ | Đúng thời gian, thiếu quyền | RS từ chối thao tác |
| Token revoked trước `exp` | `revoked_at < exp` | Introspection mới trả inactive |
| Cache dương mới tạo, `exp` chỉ còn 8 giây | Max TTL 20s, margin 2s | TTL tối đa 6 giây |
| Cache dương quá `exp` | TTL còn nhưng token đã hết hạn | RS không dùng |
| Cache theo issuer/RS khác | Cùng token text, khác context | Không tái sử dụng kết quả |
| AS timeout, không cache hợp lệ | Không xác minh được | Fail closed, có thể HTTP 503 |
| AS timeout, cache còn tươi | Valid context và expiry | Có thể dùng trong TTL; vẫn kiểm tra ACL |
| Lỗi credential introspection của RS | AS HTTP 401 | Xử lý như lỗi RS–AS, không biến token thành valid |
| Refresh token hết hạn | Client xin refresh | AS từ chối theo policy |
| Client chỉnh giờ lùi | Browser clock không tin cậy | Không làm thay đổi trạng thái token tại AS/RS |
| Node mới autoscale lệch giờ | Readiness báo clock bất thường | Không đưa vào xác minh nhạy cảm trước khi khắc phục |
| Long-running write request đạt exp giữa chừng | Request bắt đầu trước exp, commit sau exp | Theo chính sách revalidation/transaction đã định nghĩa |

**Ưu tiên kiểm thử** các mốc `exp-1`, `exp`, `exp+1`; giờ chạy chậm; `active:false` nhưng local clock còn hạn; cache gần expiry; revocation nằm trong TTL; và mất kết nối AS. Những bài test này tìm được lỗi nghiêm trọng hơn việc chỉ test “token tồn tại hay không”.

## 20. Checklist production cho thời gian server

1. **Nguồn giờ:** AS, RS, Token Store, gateway/cache có dùng nguồn UTC được quản trị và giám sát offset không?
2. **UTC/Unix:** Có lưu mốc `iat`/`nbf`/`exp` dưới dạng thời điểm tuyệt đối, không phụ thuộc timezone hiển thị?
3. **Đơn vị:** Có test rõ giây so với mili giây ở Java, JavaScript, JSON, database và cache?
4. **Ranh giới:** Có dùng `now >= exp` là hết hạn khi áp dụng chính sách nghiêm ngặt?
5. **`nbf` và `iat`:** Có phân biệt “chưa có hiệu lực” và “được phát hành lúc nào”, không suy lifetime từ `iat` đơn lẻ?
6. **AS authority:** AS có kiểm soát `expires_at`/`active` theo trạng thái và chính sách, không tin đồng hồ client?
7. **RFC 7662:** Có biết `active` là bắt buộc, còn `exp`/`iat`/`nbf` tùy chọn theo chuẩn nhưng có thể bắt buộc theo contract?
8. **Issuer/audience:** RS có kiểm tra đúng AS/tenant/RS ngay cả khi token chưa hết hạn?
9. **Clock skew:** Có định nghĩa ngưỡng drift, leeway tối thiểu và runbook khi node vượt ngưỡng?
10. **Time sync:** Có monitoring trạng thái NTP/time source, offset, sudden jumps và lỗi đồng bộ?
11. **Monotonic duration:** Timeout, backoff và cache TTL có đo bằng clock duration phù hợp?
12. **Cache lifetime:** TTL introspection có `min(policy TTL, exp-now-margin)`, không vượt `exp`?
13. **Cache context:** Có phân biệt issuer, RS caller, tenant/audience và dùng key an toàn không lộ token?
14. **Không cache lỗi hạ tầng:** Timeout/TLS/5xx có được phân biệt với `active:false`?
15. **Revocation:** Có đo và giới hạn thời gian AS revoke đến lúc RS hết chấp nhận token?
16. **Consistency:** Có phân biệt clock skew với replication lag và monitor cả hai?
17. **Server availability:** Khi AS outage và cache hết hạn, RS có fail closed thay vì tự gia hạn token?
18. **Refresh:** Client dùng `expires_in` để refresh sớm nhưng AS vẫn kiểm tra refresh grant/trạng thái độc lập?
19. **Sensitive operations:** Endpoint ghi dữ liệu có đánh giá revalidation lúc commit, ACL và trạng thái nghiệp vụ?
20. **Logging:** Có ghi thời gian và mã lỗi có ích, nhưng không log raw Bearer token, refresh token hoặc credential introspection?
21. **Test clocks:** Có unit tests với injected/fixed `Clock` ở `exp-1`, `exp`, `exp+1`, `nbf` và clock offset?
22. **Incident drill:** Có thử tình huống đồng hồ RS chậm/nhanh, AS replica lag, revocation và clock mất đồng bộ?

**Kết luận:** Trong hệ thống opaque access token, **thời gian server** quyết định token được cấp lúc nào, có được dùng từ lúc nào và **hết hạn khi nào**. Authorization Server là nơi gắn thời hạn và trạng thái với token; Resource Server xác minh qua introspection và áp dụng chính sách cache, audience, scope và quyền nghiệp vụ. Đồng hồ UTC đáng tin, timestamp đúng đơn vị, clock-skew leeway có giới hạn, TTL cache không vượt `exp` và **fail closed khi không xác minh được** là những điều kiện cốt lõi để tránh cả từ chối nhầm lẫn lẫn chấp nhận token ngoài hạn.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): phát hành access token, `expires_in`, token response và grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền Bearer token và phản hồi `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `exp`, `iat`, `nbf`, metadata tùy chọn và bảo vệ introspection endpoint.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): ý nghĩa `exp`/`nbf`/`iat`, NumericDate và clock-skew leeway.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và tác động tới vòng đời.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code trong luồng có người dùng.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token với Resource Server đích.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): yêu cầu của profile JWT access token để đối chiếu với opaque.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth 2.0 hiện đại.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection tại Resource Server.
- [Java SE — Clock API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): nguồn giờ có thể tiêm vào ứng dụng để kiểm thử thời gian.
