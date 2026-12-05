# Issued-at time (`iat`): thời điểm phát hành opaque access token

Trong hệ thống OAuth 2.0 sử dụng **opaque access token**, Authorization Server (AS) cấp token cho client sau khi xác minh authorization grant và chính sách quyền. Resource Server tiếp nhận token ở request API, sau đó thường gọi **token introspection** để biết token có `active` không, dành cho audience nào, có scope gì và còn hạn hay không. Một metadata hỗ trợ hiểu vòng đời token là **issued-at time**, thường biểu diễn bằng trường **`iat`**.

**`iat` cho biết token ban đầu được phát hành vào thời điểm nào.** Theo RFC 7662, đây là một **integer timestamp** tính bằng số giây từ **00:00:00 UTC ngày 01/01/1970** (Unix time). Khi AS phát hành opaque token, giá trị này thường được ghi ở **token store phía server** và có thể được công bố cho Resource Server trong phản hồi introspection. `iat` không cần và không nhất thiết xuất hiện bên trong chuỗi opaque token mà client giữ.

Điểm quan trọng nhất của bài: **`iat` là metadata về thời điểm phát hành, không phải phán quyết token hiện còn hợp lệ.** Token mới phát hành có thể bị thu hồi ngay, không có scope cần thiết hoặc không dành cho API đang gọi. Ngược lại, một token có `iat` cũ vẫn có thể hợp lệ nếu chưa hết hạn và tất cả chính sách liên quan còn cho phép.

## 1. `iat` nằm ở đâu trong OAuth 2.0?

Trong kiến trúc opaque access token, cần phân biệt ba nơi:

1. **Token endpoint:** AS phát hành access token sau khi kiểm tra client, authorization grant, scope, audience và chính sách. Tại đây hệ thống ghi nhận thời điểm phát hành.
2. **Token store / metadata store:** AS có thể lưu `issued_at`, `expires_at`, `client_id`, `grant_id`, `audience`, `scope` và trạng thái thu hồi bên cạnh fingerprint của token.
3. **Introspection endpoint:** Resource Server gửi token đến AS để xác minh. AS có thể trả `iat` cùng `active` và những metadata mà Resource Server được phép xem.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token Metadata Store
    participant R as Resource Server
    C->>A: POST /token (authorization grant hợp lệ)
    A->>A: Kiểm tra grant, client, scope, audience
    A->>S: Lưu opaque AT1 + issued_at + expires_at + trạng thái
    S-->>A: Commit thành công
    A-->>C: access_token=AT1, expires_in=600
    C->>R: Authorization: Bearer AT1
    R->>A: POST /introspect (token=AT1)
    A->>S: Tra cứu trạng thái và metadata
    S-->>A: active, issued_at, expires_at, aud, scope
    A-->>R: active=true, iat=..., exp=..., aud, scope
    R->>R: Kiểm tra active, thời hạn, audience, scope, quyền
    R-->>C: Kết quả API
```

**Chuỗi opaque không nhất thiết chứa `iat`.** Một token ngẫu nhiên 32 byte được mã hóa Base64URL không tự có cấu trúc cho Resource Server đọc. AS có thể lưu `iat` ở database và công bố qua introspection, trong khi client chỉ biết `access_token` cùng `expires_in` nếu được trả về.

## 2. Định nghĩa và định dạng chuẩn

RFC 7662 định nghĩa trường `iat` trong phản hồi introspection là:

- **Tên:** `iat` (*issued at*).
- **Kiểu:** số nguyên (**integer**).
- **Đơn vị:** **giây** kể từ Unix epoch (`1970-01-01T00:00:00Z`).
- **Ý nghĩa:** thời điểm token **ban đầu được phát hành**.
- **Mức độ bắt buộc:** **tùy chọn** trong introspection response; `active` mới là trường bắt buộc của RFC 7662.

Ví dụ thời điểm `2026-12-05T09:00:00Z` có thể được biểu diễn bằng:

```json
{
  "active": true,
  "iat": 1796461200,
  "exp": 1796461800,
  "aud": "orders-api",
  "scope": "orders:read"
}
```

Trong ví dụ, `exp` cách `iat` **600 giây (10 phút)** và giả định Resource Server kiểm tra ở thời điểm nằm trong khoảng hiệu lực; hai giá trị phải được hiểu là **timestamp tuyệt đối**, không phải số giây tính từ lúc Resource Server nhận response.

### 2.1. Vì sao dùng UTC Unix time?

Timestamp giúp các hệ thống ở múi giờ khác nhau trao đổi thời điểm thống nhất. Một API ở Việt Nam (+07:00) và một Authorization Server chạy ở trung tâm dữ liệu UTC phải hiểu cùng một `iat` là cùng một thời điểm.

```text
AS phát hành:     2026-12-05 09:00:00 UTC
Hiển thị tại VN:  2026-12-05 16:00:00 +07:00
Giá trị iat:      1796461200
```

**Không lưu `iat` là chuỗi giờ địa phương không có timezone** rồi tự chuyển đổi tùy server. Khi cần hiển thị cho người dùng hoặc audit, chuyển Unix timestamp sang múi giờ của người xem, nhưng **dữ liệu giao thức vẫn giữ đơn vị giây và mốc UTC**.

### 2.2. Phân biệt giây và mili-giây

Một lỗi phổ biến trong JavaScript hoặc một số SDK là dùng trực tiếp `Date.now()` làm `iat`. Hàm này trả **mili-giây**, trong khi RFC 7662 dùng **giây**.

```javascript
// Minh họa chuyển đổi đúng đơn vị Unix seconds:
const issuedAtSeconds = Math.floor(Date.now() / 1000);

// Sai nếu gán thẳng cho iat:
const wrongIat = Date.now(); // milliseconds
```

Nếu lẫn mili-giây và giây, token có thể bị hiểu là “phát hành trong tương lai rất xa”, TTL trở nên sai hoặc cache giữ dữ liệu quá hạn. Khi sử dụng timestamp cho quyết định bảo mật, phải xác nhận **kiểu dữ liệu, đơn vị và khoảng giá trị hợp lệ**.

### 2.3. Tránh giới hạn số nguyên 32-bit

Unix timestamp tính bằng giây sẽ vượt giới hạn của signed 32-bit vào năm 2038. Do đó, backend nên dùng kiểu nguyên đủ rộng, chẳng hạn `long` trong Java hoặc kiểu số nguyên 64-bit phù hợp với kho dữ liệu. Không cần chọn định dạng epoch khác chỉ để né vấn đề khi có thể sử dụng kiểu dữ liệu đúng.

## 3. Phân biệt `iat` với `exp`, `nbf` và `auth_time`

Những trường sau đều liên quan đến thời gian, nhưng **không thể thay thế nhau**:

| Trường / metadata | Ý nghĩa | Có quyết định token đang active một mình không? |
|---|---|---|
| **`iat`** | Token được phát hành ban đầu lúc nào | **Không** |
| **`exp`** | Token hết hạn ở thời điểm nào; sau mốc này không được chấp nhận | Không một mình: token còn có thể bị thu hồi trước hạn |
| **`nbf`** | *Not before*: mốc token chưa được chấp nhận trước thời điểm đó | Không một mình: còn phải kiểm tra `active`, hạn, quyền |
| **`auth_time`** (OIDC) | Lúc người dùng thực sự hoàn tất xác thực | Không; mô tả sự kiện đăng nhập, không phải lúc AT được phát hành |
| `created_at` của grant | Khi authorization grant được tạo | Không; grant có thể sinh nhiều token khác nhau |
| `last_used_at` | Lần cuối token được dùng, nếu hệ thống theo dõi | Không; dữ liệu giám sát/phiên |
| `introspected_at` | Thời điểm API/AS kiểm tra trạng thái token | Không; đây là **thời gian kiểm tra**, không phải lúc token được phát hành |
| `revoked_at` | Khi token/grant bị thu hồi, nếu có | Có thể làm token không còn hiệu lực, nhưng phải đi cùng state policy |

### Ví dụ có `iat`, `nbf` và `exp` khác nhau

```json
{
  "active": true,
  "iat": 1796461200,
  "nbf": 1796461230,
  "exp": 1796461800,
  "aud": "orders-api",
  "scope": "orders:read"
}
```

Trong ví dụ này, AS phát hành token lúc **09:00:00 UTC**, nhưng `nbf` đặt lúc **09:00:30 UTC**. Token **chưa được dùng trước 09:00:30** dù `iat` đã có từ 09:00. Sau **09:10:00 UTC**, token hết hạn theo `exp`, dù không hề bị thu hồi.

Lưu ý: để bảo đảm một ví dụ có `active:true` hợp lý, giả định response được tạo trong khoảng hiệu lực `nbf ≤ now < exp` và không có điều kiện vô hiệu hóa khác.

### Vì sao `iat` không có nghĩa “not before”?

`iat` ghi nhận **thời điểm phát hành**, không trực tiếp ra lệnh “chỉ chấp nhận sau thời điểm này”. Nếu hệ thống cần trì hoãn hiệu lực, nó dùng `nbf` hoặc chính sách tương đương. Resource Server không nên tự thay thế `nbf` bằng `iat` mà không có hợp đồng rõ ràng.

Tuy nhiên, `iat` quá xa trong tương lai so với đồng hồ tin cậy của API có thể là **tín hiệu sai lệch đồng hồ hoặc metadata bất thường**. Việc từ chối giá trị tương lai quá mức là chính sách kiểm tra bổ sung của Resource Server, không phải quy tắc “mọi `iat > now` đều là token chưa có hiệu lực” theo RFC 7662.

## 4. `iat` được tạo khi nào trong token issuance?

Trong một Authorization Server, thời điểm phát hành nên gắn với **sự kiện tạo một access token mới**:

1. Client gửi yêu cầu tới token endpoint bằng một grant được hỗ trợ.
2. AS xác thực/nhận diện client, kiểm tra grant, scope, audience, trạng thái và chính sách.
3. AS sinh opaque access token khó đoán bằng CSPRNG và quyết định TTL.
4. AS ghi `issued_at`, `expires_at` cùng metadata và trạng thái vào token store.
5. AS commit trạng thái cần thiết **trước khi trả token** cho client.
6. Khi introspection, AS đọc dữ liệu đã lưu và có thể trả `iat` dựa trên `issued_at`.

### 4.1. Bản ghi metadata minh họa

```json
{
  "token_fingerprint": "<server-side-HMAC>",
  "token_kind": "access_token",
  "issuer": "https://auth.example.test",
  "client_id": "orders-web",
  "grant_id": "grant-456",
  "subject_id": "user-123",
  "audience": ["orders-api"],
  "scope": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE"
}
```

Đây là **schema minh họa**, không phải cấu trúc bắt buộc của OAuth 2.0. Một AS có thể lưu bằng database quan hệ, key-value store hoặc một mô hình khác. Dù thiết kế nào, `issued_at` phải liên kết với **đúng token**, không được tái sử dụng nhầm mốc từ grant hoặc phiên của người dùng.

### 4.2. Chính sách “thời điểm phát hành” và tính nhất quán

Trong hệ thống phân tán, thời điểm ghi metadata và thời điểm response rời token endpoint có thể lệch vài mili-giây hoặc lâu hơn. Cần chọn một quy tắc nhất quán, chẳng hạn ghi `issued_at` bằng **đồng hồ tin cậy của AS tại thời điểm tạo token**; không tự đặt `iat` theo thời điểm API nhận token hoặc theo thời điểm client bắt đầu request.

Nếu quá trình commit thất bại, AS không được coi token đã phát hành thành công chỉ vì đã sinh một chuỗi ngẫu nhiên và timestamp trong bộ nhớ. **Phát hành token** là hành động có trạng thái và hợp đồng cấp quyền, không chỉ là tạo `iat`.

## 5. `iat` và `expires_in` trong token response

Khi AS trả kết quả từ token endpoint, client thường thấy `expires_in` hơn là `iat`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT1-opaque-example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Phản hồi này không nhất thiết có `iat`. AS có thể lưu `iat` ở backend và trả `iat` qua introspection cho một Resource Server được phép truy cập. **`expires_in=600` trong token response** mô tả **thời hạn access token tính bằng giây** theo contract OAuth, không phải thời điểm tuyệt đối.

Nếu AS phát hành token với thời hạn 600 giây ngay tại `1796461200`:

```text
issued_at (iat):      1796461200      // 09:00:00 UTC
token_lifetime:       600         // 10 phút
expires_at (exp):     1796461800      // 09:10:00 UTC
```

Về mặt **ví dụ nội bộ**, có thể tính `expires_at = issued_at + 600` nếu AS định nghĩa như vậy. Nhưng Resource Server **không được tùy tiện suy ra hạn token từ `iat` bằng một TTL nó tự đoán**. Nếu `exp` thiếu, cần căn cứ vào hợp đồng AS/API đáng tin hoặc từ chối nếu chính sách yêu cầu phải biết hạn.

## 6. `iat` trong phản hồi introspection RFC 7662

Resource Server gửi opaque access token để kiểm tra:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-example&token_type_hint=access_token
```

**Token cần kiểm tra** nằm trong tham số form `token`; `token_type_hint` chỉ là gợi ý. Header Basic trong ví dụ là **credential xác thực của Resource Server** với AS. Token của client **không được sử dụng thay credential của Resource Server** để xác thực introspection.

Trong giả định token đang active và caller được phép xem metadata, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "orders-api",
  "sub": "user-123",
  "iat": 1796461200,
  "exp": 1796461800
}
```

**Những điểm cần đọc đúng:**

- `active=true` là kết quả AS đánh giá token đang hoạt động, không phải kết luận tự suy ra từ `iat`.
- `iat=1796461200` nghĩa là token này được phát hành tại 09:00 UTC trong ví dụ.
- `exp=1796461800` nghĩa là token hết hạn tại 09:10 UTC theo chính sách.
- `aud=orders-api` giới hạn Resource Server được nhận; `scope=orders:read` giới hạn quyền.
- Resource Server vẫn cần kiểm tra **quyền truy cập đơn hàng cụ thể** và tenant.

### 6.1. Token không hoạt động không bắt buộc trả `iat`

```json
{"active": false}
```

Đây là phản hồi **hợp lệ theo RFC 7662**. AS không phải cung cấp `iat`, `exp`, subject hoặc chi tiết lý do thu hồi cho token không hoạt động. Việc chỉ trả `active:false` giúp giảm rò rỉ metadata cho một caller không cần biết token từng tồn tại hay không.

Resource Server nên từ chối token theo `active:false`, **không cố suy ra rằng token đã bị thu hồi khi thiếu `iat`**; nó cũng không được dùng `iat` đã cache từ lần trước để ghi đè `active:false` mới.

### 6.2. `iat` là tùy chọn ngay cả với token active

Ví dụ:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Đây vẫn có thể là phản hồi introspection hợp lệ vì RFC 7662 không bắt buộc `iat`. Resource Server nên xác định:

- **Nếu `iat` chỉ dùng để audit:** có thể tiếp tục xét các điều kiện bảo mật khác, đồng thời đánh dấu metadata thời điểm phát hành không sẵn có.
- **Nếu policy API yêu cầu `iat`** (ví dụ giới hạn tuổi token tối đa): phải từ chối hoặc dùng một nguồn thời gian đáng tin khác theo hợp đồng; không tự tạo `iat` từ thời gian nhận response.
- **Nếu AS không cung cấp `exp`:** không tự giả định token chưa hết hạn chỉ dựa trên `iat`. Quyết định phụ thuộc chính sách sử dụng introspection và TTL được bảo đảm.

## 7. Resource Server có thể dùng `iat` vào việc gì?

`iat` hữu ích, nhưng chỉ khi API phân biệt **dữ kiện phụ trợ** với **bằng chứng cấp quyền**.

### 7.1. Kiểm toán và điều tra sự cố

Metadata này giúp đội vận hành trả lời:

- Token được phát hành **trước hay sau** một mốc cấu hình bảo mật mới?
- Token xuất hiện ở request bất thường có thuộc **đợt phát hành** nào?
- Có bao nhiêu token đang active được phát hành trước khi thay đổi policy?
- Khi một client bị disable, các token active cũ có được chặn theo chính sách không?

Để liên kết sự kiện, dùng `token_id` hoặc fingerprint/HMAC an toàn. **Không ghi bearer token thô vào audit log**. Độ chính xác của `iat` chỉ ở mức **giây**, nên không phải định danh duy nhất hay thứ tự tuyệt đối giữa các token được tạo trong cùng một giây.

### 7.2. Giới hạn độ tuổi token khi có yêu cầu

Một Resource Server có thể áp dụng policy bổ sung: với thao tác nhạy cảm, chỉ chấp nhận access token được phát hành trong khoảng thời gian tương đối gần đây, ví dụ tối đa 5 phút, **ngoài** các kiểm tra `active`/`exp`/scope/audience.

```text
if not metadata.active:
    REJECT

if iat is required by local_policy:
    if iat missing or invalid:
        REJECT
    if iat > now + allowed_clock_skew:
        REJECT_OR_FLAG_CLOCK_ERROR
    if now - iat > max_token_age + allowed_clock_skew:
        REJECT

check_exp_audience_scope_and_business_rights()
```

Đây là **chính sách riêng**, không phải yêu cầu chung của RFC 7662. Cần hiểu rằng **token mới phát hành không chứng minh người dùng vừa xác thực lại**: access token mới có thể được cấp từ refresh token mà không có tương tác người dùng.

### 7.3. Hỗ trợ lựa chọn chính sách theo thời điểm

Ví dụ AS đổi một chính sách phân quyền lúc 09:05 UTC. Đội bảo mật muốn đánh dấu các token phát hành trước thời điểm này để kiểm tra lại grant hoặc thu hồi. `iat` có thể là tín hiệu thời gian, nhưng **không nên chỉ dựa vào timestamp có độ phân giải giây** để xây một cơ chế thu hồi không thể đảo ngược khi có nhiều sự kiện cùng giây.

Giải pháp đáng tin hơn là **security epoch/version, grant revision hoặc trạng thái revoke** được cập nhật nguyên tử, dùng `iat` như metadata hỗ trợ audit.

### 7.4. Quan sát độ trễ phát hành

So sánh thời gian AS ghi nhận `iat` với thời gian request API bắt đầu có thể cho thấy thời gian trôi qua từ lúc token cấp đến lúc được dùng lần đầu. Tuy nhiên, đồng hồ của các host có thể lệch và response bị cache; nên giám sát **độ trễ AS và introspection** bằng metric riêng thay vì coi `iat` là bộ đếm thời gian chính xác đến mili-giây.

## 8. `iat` không được dùng làm gì?

| Suy diễn sai | Vì sao sai? | Kiểm tra đúng |
|---|---|---|
| `iat` gần hiện tại ⇒ token hợp lệ | Token có thể bị thu hồi, sai audience, thiếu scope | `active` + `exp` + scope/audience/quyền |
| `iat` cũ ⇒ chắc chắn hết hạn | Hạn token do `exp`/policy quyết định, không chỉ do tuổi token | `exp`, trạng thái AS và giới hạn tuổi nếu có |
| `iat` = thời điểm user đăng nhập | Token có thể phát hành sau login rất lâu, chẳng hạn qua refresh grant | OIDC `auth_time` hoặc trạng thái xác thực đáng tin |
| `iat` = lần cuối token được sử dụng | Issued-at không thay đổi theo mỗi request | Metadata last-used riêng nếu cần |
| Cứ lấy `iat + 600` làm `exp` | TTL 600 giây không phải contract chung cho mọi token | `exp` hoặc TTL được AS bảo đảm |
| `iat` lớn hơn `now` một chút ⇒ luôn là gian lận | Đồng hồ AS/API có thể lệch | Chính sách clock skew và kiểm tra nguồn thời gian |
| Dùng `iat` làm cache timestamp | `iat` là thời điểm cấp token, không phải lúc introspect | Cache TTL tính từ kết quả xác minh đáng tin |
| Giữ `iat` không đổi khi cấp AT mới từ refresh grant | AT mới có **sự kiện phát hành mới** | Gán `iat` mới cho mỗi AT mới |
| Dựa trên `iat` để phân biệt hai token phát hành trong cùng giây | Độ phân giải giây không đủ duy nhất | Token fingerprint/ID, version, transaction order |

## 9. `iat` và refresh token: phân biệt các vòng đời

Một client dùng **Authorization Code + PKCE** nhận access token `AT1` và có thể nhận refresh token `RT1`. Sau đó client dùng RT1 xin access token mới `AT2`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    C->>A: Đổi authorization code hợp lệ
    A-->>C: AT1 (iat=t0, exp=t0+600) + RT1 nếu được cấp
    Note over C,A: Sau một khoảng thời gian, AT1 gần hết hạn
    C->>A: grant_type=refresh_token, RT1
    A->>A: Kiểm tra client, RT, grant, scope/resource
    A-->>C: AT2 (iat=t1, exp=t1+600) + RT2 nếu rotation
    Note over C,A: AT1 và AT2 có iat khác nhau
```

**Mỗi access token mới có một thời điểm phát hành riêng.** Đừng sao chép `iat` của `AT1` sang `AT2` chỉ vì hai token thuộc cùng một `grant_id`. `iat` của authorization grant, thời điểm người dùng đăng nhập và `iat` của refresh token (nếu sản phẩm quản lý) là những mốc độc lập.

Một bảng thời gian minh họa:

| Sự kiện | Mốc UTC | Metadata liên quan |
|---|---|---|
| Người dùng xác thực | 08:40 | `auth_time` của OIDC nếu có |
| AS tạo grant | 08:41 | `grant_created_at` nội bộ |
| AS cấp AT1 | 09:00 | `AT1.iat = 1796461200` |
| Client dùng RT1 xin AT2 | 09:08 | `AT2.iat` ghi nhận lúc 09:08, không phải 09:00 |
| AS thu hồi RT family | 09:20 | `revoked_at`/grant state, không viết lại `AT1.iat` |

Nếu RT được rotation, RT2 cũng có thể có `issued_at` và vòng đời riêng. Với **public client**, OAuth 2.0 Security BCP (RFC 9700) yêu cầu áp dụng rotation hoặc sender constraint cho refresh token để đối phó replay; **`iat` không thay thế các cơ chế này**.

### 9.1. Token mới không có nghĩa phiên xác thực mới

Giả sử ứng dụng ngân hàng yêu cầu “người dùng phải xác thực trong 5 phút gần nhất” trước khi duyệt một giao dịch. Một AT có `iat` cách hiện tại 30 giây **không đủ chứng minh điều này** nếu AT được cấp qua refresh token từ phiên đăng nhập đã tồn tại hàng giờ.

Ứng dụng cần cơ chế **fresh authentication** phù hợp, như `auth_time`/`max_age` trong OpenID Connect hoặc bước xác thực lại, chứ không tự thay `auth_time` bằng `iat`.

## 10. Lệch đồng hồ và thời điểm phát hành trong tương lai

Hệ thống có thể chạy AS ở nhiều region, Resource Server ở nhiều máy chủ. Dù timestamp quy về UTC, **đồng hồ vật lý vẫn có sai số**; token phát hành ở AS có thể mang `iat` lớn hơn `now` mà API đo được vài giây.

### 10.1. Quy tắc kiểm tra phù hợp

Nếu API dùng `iat` cho giới hạn tuổi token, nên:

1. Đồng bộ đồng hồ AS/Resource Server qua cơ chế hạ tầng tin cậy.
2. Xác định **allowed clock skew** có giới hạn, ví dụ vài giây theo độ chính xác vận hành thực tế.
3. Từ chối hoặc báo lỗi nếu `iat` ở tương lai **quá mức cho phép**.
4. Không coi một `iat` hơi tương lai là bảo đảm token chưa có hiệu lực; việc đó thuộc `nbf` và chính sách thời hạn.
5. Không sử dụng clock skew tùy ý quá lớn, vì nó có thể làm kéo dài cửa sổ chấp nhận token cũ.

```text
now = trusted_unix_time_seconds()
future_skew = 5  // ví dụ policy 5 giây

if iat > now + future_skew:
    REJECT_OR_REPORT_CLOCK_INCONSISTENCY
```

Mức 5 giây ở đây là **ví dụ**, không phải ngưỡng bắt buộc của RFC 7662.

### 10.2. Đồng hồ monotonic khác wall-clock

Để đo **thời gian đã trôi qua trong cùng một tiến trình**, đồng hồ monotonic thường phù hợp vì không bị nhảy khi hệ thống hiệu chỉnh giờ. Nhưng `iat` được trao đổi giữa các hệ thống là **wall-clock Unix timestamp**, không thể thay bằng giá trị monotonic cục bộ vốn không có mốc chung giữa các host.

Một hệ thống có thể dùng **wall clock để tạo `iat`/`exp`** và dùng **monotonic clock cho timeout, retry và duration nội bộ**; hai mục đích khác nhau.

## 11. `iat` trong thu hồi token và client disabled

Một use case là **thu hồi các token phát hành trước một sự kiện bảo mật**. Ví dụ client `orders-web` bị lộ credential lúc 09:15, AS cần chặn cả token mới và các token đã cấp trước sự kiện.

Cách thiết kế chỉ so `iat` với một `revoked_after` có thể gặp rủi ro:

```text
09:15:00  AT1 phát hành
09:15:00  Admin disable client
09:15:00  AT2 vô tình được tạo ở node chưa thấy disable

Cả AT1, AT2 và event disable có thể mang timestamp giây giống nhau.
```

Nếu code dùng điều kiện `token.iat < disabled_at`, token phát hành trong **cùng giây** với event disable có thể bị lọt. Nếu dùng `<=`, các token hợp lệ được tạo trước sự kiện nhưng cùng giây có thể bị thu hồi rộng hơn dự tính. Với ứng cứu sự cố, thu hồi rộng hơn có thể phù hợp, nhưng **không nên nhầm timestamp giây với thứ tự giao dịch tuyệt đối**.

### 11.1. Security epoch giúp chặn token cũ hồi sinh

Một phương án nhất quán hơn:

```text
client.security_epoch = 7
AT1.issued_epoch = 7

disable_client():
    atomically_set(client.status=DISABLED,
                   client.security_epoch=8)

introspect(AT1):
    active = token.status == ACTIVE
             AND token.issued_epoch == client.security_epoch
             AND client.status == ENABLED
             AND now < token.exp
```

Sau khi re-enable client (được phê duyệt), `AT1` vẫn mang epoch 7, nên không tự hoạt động lại nếu policy yêu cầu vô hiệu hóa không thể đảo ngược. `iat` tiếp tục giúp audit **khi nào** token được phát hành, còn **epoch** xác định token thuộc phiên bản chính sách nào.

Đây là **mô hình triển khai**, không phải một trường hay yêu cầu bắt buộc của RFC 7662. Cũng cần xử lý tính nhất quán đa instance và invalidation của cache introspection để sự kiện disable phản ánh tới Resource Server trong độ trễ cho phép.

## 12. `iat` và caching kết quả introspection

Khi Resource Server kiểm tra opaque access token, nó có thể cache phản hồi introspection dương trong một TTL giới hạn để giảm round-trip. **Không nên dùng `iat` làm điểm bắt đầu TTL của cache**:

- `iat`: lúc **token được cấp**.
- `cache_inserted_at`: lúc **Resource Server nhận và lưu kết quả xác minh**.
- `exp`: mốc **token hết hạn** theo metadata AS.

Ví dụ:

```text
AT1.iat:          09:00:00
AT1.exp:          09:10:00
Introspected:     09:07:00
Policy cache TTL: 15 giây

Cache hợp lệ tối đa đến: 09:07:15
Không phải: 09:00:15 hoặc 09:10:00 mặc định.
```

Một công thức thực dụng khi response có `exp`:

```text
positive_cache_ttl =
    min(policy_ttl, max(0, token_exp - current_time))
```

Nếu AS không cung cấp `exp`, Resource Server phải có giới hạn cache độc lập, và **có thể phải từ chối** nếu chính sách xác minh bắt buộc biết thời hạn. `iat` không thay `exp` trong công thức này.

### 12.1. Tác động đến revocation

`iat` giữ nguyên sau khi token được thu hồi. AS chuyển token thành inactive theo policy; Resource Server có thể nhận:

```json
{"active": false}
```

Nếu Resource Server vẫn giữ `active:true` cũ trong cache, nó **có thể chấp nhận token trong phần TTL còn lại**. Giá trị `iat` cũ không làm cache nhận biết việc thu hồi. Muốn giới hạn độ trễ thu hồi cần TTL ngắn, cơ chế invalidation đáng tin hoặc kiểm tra trạng thái mới ở thao tác rủi ro cao.

**Không gia hạn TTL cache khi AS mất kết nối** chỉ vì `iat` cho thấy token “còn mới”. Nếu cache hết hạn và introspection không khả dụng, Resource Server cần fail closed theo chính sách, có thể trả lỗi dịch vụ thay vì tự giả định token active.

## 13. So sánh `iat` của opaque token và JWT access token

| Khía cạnh | Opaque access token | JWT access token được ký |
|---|---|---|
| `iat` được lưu ở đâu? | Thường ở **metadata phía AS**, có thể công bố qua introspection | Thường là **claim trong JWT payload** nếu profile có khai báo |
| Resource Server lấy `iat` bằng cách nào? | Gửi token tới introspection/nguồn AS tin cậy | Đọc claim **sau khi xác minh chữ ký, issuer, audience và policy** |
| `iat` có làm token hợp lệ không? | Không | Không |
| Thu hồi khi token còn hạn | AS cập nhật trạng thái; API chịu ảnh hưởng cache | Cần chính sách riêng như TTL ngắn, denylist, epoch hoặc trạng thái tập trung |
| Bảo mật dữ liệu thời điểm phát hành | Opaque token không nhất thiết tiết lộ `iat` cho bên cầm chuỗi | JWT payload được mã hóa Base64URL thường có thể đọc nếu không được mã hóa bằng JWE |

Trong JWT, `iat` cũng có ý nghĩa “Issued At” theo RFC 7519, với định dạng **NumericDate** (số giây từ Unix epoch; đặc tả này cho phép số, không nhất thiết integer). Trong **RFC 7662**, `iat` của introspection response được mô tả là **integer timestamp**. Hợp đồng dữ liệu cần tuân theo chuẩn của ngữ cảnh đang dùng, không tráo quy tắc parser một cách tùy tiện.

**Đừng hiểu `iat` trong JWT là bằng chứng token không bị thu hồi.** JWT vẫn phải được xác minh chữ ký, thuật toán/khóa đáng tin, `iss`, `aud`, `exp`, `nbf` nếu có, và chính sách trạng thái bổ sung khi cần.

## 14. Ví dụ xử lý thời gian phía Authorization Server

Đoạn Java sau chỉ minh họa việc tạo metadata bằng **UTC Unix seconds** từ clock tin cậy. Nó không bao gồm logic grant, token store transaction, scope hoặc audience đầy đủ.

```java
import java.time.Clock;
import java.time.Instant;

public final class AccessTokenTimePolicy {
    private final Clock clock;

    public AccessTokenTimePolicy(Clock clock) {
        this.clock = clock;
    }

    public TokenTimes issueWithTtlSeconds(long lifetimeSeconds) {
        if (lifetimeSeconds <= 0) {
            throw new IllegalArgumentException("TTL must be positive");
        }

        long issuedAt = Instant.now(clock).getEpochSecond();
        long expiresAt = Math.addExact(issuedAt, lifetimeSeconds);
        return new TokenTimes(issuedAt, expiresAt);
    }

    public record TokenTimes(long issuedAt, long expiresAt) {}
}
```

Điểm cần chú ý:

- `getEpochSecond()` trả Unix seconds, không phải milliseconds.
- `long` tránh lỗi signed 32-bit ở những thời điểm sau năm 2038.
- `Clock` được truyền vào để **kiểm thử thời gian** mà không phải sửa đồng hồ hệ thống.
- `Math.addExact` giúp phát hiện tràn số.
- Với token opaque, **các giá trị thời gian phải được lưu nhất quán cùng bản ghi token trước khi trả response thành công**.

Ví dụ logic introspection phía AS:

```text
introspect(request):
    caller = authenticate_and_authorize_resource_server(request)
    if not caller.allowed:
        return endpoint_authentication_error

    record = lookup_token_by_protected_fingerprint(request.token)
    if record missing:
        return {"active": false}

    active = record.status == ACTIVE
             AND now < record.expires_at
             AND record.grant_is_valid
             AND record.client_is_allowed
             AND any_other_policy_conditions

    if not active or not caller_may_view_token(caller, record):
        return {"active": false}

    return {
        "active": true,
        "iat": record.issued_at,
        "exp": record.expires_at,
        "aud": record.audience,
        "scope": record.scope
    }
```

Đây là mô hình thiết kế, không phải RFC buộc AS phải có cờ `record.client_is_allowed` hay lưu grant theo một schema cố định. Nội dung quan trọng: **`iat` được trả từ metadata đã ghi khi phát hành**, còn `active` được **tính từ trạng thái hiện tại**.

## 15. Tình huống thực tế: audit token sau đổi chính sách

Một công ty có `Orders Portal`, `Orders API` và một Authorization Server cấp opaque access token với TTL 10 phút.

Tình huống:

| Thời điểm UTC | Sự kiện | Vai trò của `iat` |
|---|---|---|
| 09:00:00 | AS cấp `AT1`, `iat=1796461200`, `exp=1796461800` | Ghi thời điểm cấp token |
| 09:03:00 | API introspect `AT1`, nhận `active:true` | `iat` vẫn là 09:00, **không đổi thành 09:03** |
| 09:05:00 | Chính sách scope của `orders-web` bị thu hẹp | `iat` giúp nhận diện token phát hành trước chính sách mới |
| 09:05:10 | AS thu hồi `AT1` theo chính sách | `iat` không đổi; `active` trở thành false trong lần kiểm tra mới |
| 09:05:12 | API có cache `active:true` chưa hết hạn | Có thể tạm chấp nhận `AT1` đến khi TTL cache/invalidation có hiệu lực |
| 09:06:00 | Client dùng RT hợp lệ để xin token mới nếu grant còn cho phép | `AT2` có `iat` mới, scope theo grant và policy hiện hành |
| 09:10:00 | Hạn tuyệt đối của `AT1` đến theo `exp` | Token không còn hiệu lực dù không xét đến event revoke |

Hai bài học:

1. **`iat` hỗ trợ xác định “token thuộc thời kỳ nào”**, hữu ích cho kiểm toán và lựa chọn chính sách.
2. **Trạng thái hiệu lực phụ thuộc dữ liệu hiện tại**, không phụ thuộc riêng việc token được cấp gần đây hay từ lâu.

Nếu cần chặn ngay token phát hành trước thay đổi chính sách, triển khai version/epoch hoặc revoke đáng tin; đừng chỉ so timestamp giây và tưởng đã giải quyết toàn bộ race condition.

## 16. Ma trận lỗi và kiểm thử trường `iat`

### 16.1. Phân biệt lỗi introspection

| Phản hồi / tình huống | Ý nghĩa | Resource Server xử lý |
|---|---|---|
| HTTP 200, `{"active": true, "iat": ...}` | Token active theo AS, `iat` cung cấp thời điểm cấp | Kiểm tra tiếp aud, scope, exp, quyền |
| HTTP 200, `{"active": false}` | Token không hoạt động/không được công bố active | Từ chối token; không cần `iat` |
| HTTP 200, active=true nhưng thiếu `iat` | Có thể hợp lệ theo RFC 7662 | Áp dụng hợp đồng API: chấp nhận nếu `iat` không bắt buộc, ngược lại từ chối |
| HTTP 200, `iat` là string/object/null | Sai kiểu đối với trường `iat` được công bố | Không ép kiểu cho một quyết định phụ thuộc `iat`; từ chối/lỗi hợp đồng |
| HTTP 200, `iat` quá xa trong tương lai | Có thể sai clock/unit hoặc dữ liệu phát hành | Từ chối/cảnh báo theo policy skew, không cấp quyền theo suy đoán |
| HTTP 401 từ introspection | Credential của Resource Server gọi AS có thể sai | Lỗi tích hợp; **không** kết luận access token người dùng đã bị thu hồi |
| HTTP 429/5xx hoặc timeout | Không thể nhận kết quả xác minh mới | Cache dương còn hạn nếu policy cho phép; nếu không fail closed |

### 16.2. Ca test cần chạy

| Ca kiểm thử | Đầu vào hoặc sự kiện | Kỳ vọng |
|---|---|---|
| Phát hành AT mới | AS dùng đồng hồ kiểm thử `t0` | `iat=t0`; `exp` đúng TTL của token |
| Làm mới bằng RT | AT1 rồi AT2 ở `t1 > t0` | AT2 có `iat=t1` riêng; AT1 không bị sửa `iat` |
| Timestamp UTC | Chạy AS ở host múi giờ +07 và UTC | Metadata `iat` là cùng Unix seconds cho cùng thời điểm |
| Milliseconds bị gửi nhầm | `iat=Date.now()` | Parser/policy phát hiện timestamp không hợp lý |
| Sai kiểu JSON | `"iat":"1796461200"` | Không được tự coi chuỗi là integer hợp lệ |
| Thiếu `iat` | `active:true` không có trường | Áp dụng chính sách optional/required rõ ràng |
| `iat` tương lai trong skew | Chênh vài giây | Xử lý theo skew hữu hạn nếu policy sử dụng |
| `iat` vượt skew | Xa hơn ngưỡng cấu hình | Từ chối hoặc báo lỗi bất thường |
| Token chưa có hiệu lực | `nbf > now` dù `iat <= now` | Không chấp nhận trước `nbf` |
| Token hết hạn | `exp <= now` | Từ chối dù `iat` hợp lệ |
| Token bị thu hồi | Record revoked nhưng `iat` không đổi | Introspection `active:false` |
| Re-enable client | Token cũ thuộc epoch trước disable | Không tự hoạt động lại khi policy yêu cầu thu hồi không đảo ngược |
| Cache dương gần hết hạn | `exp` còn 4 giây, policy TTL 15 giây | Cache không vượt thời điểm `exp` |
| AS timeout | Không có cache dương còn hạn | Fail closed, không suy luận từ `iat` |
| Nhiều token trong cùng giây | Hai AT có cùng `iat` | Token ID/fingerprint vẫn duy nhất; audit không dùng `iat` làm khóa |
| Nhiều AS instance | Các host có clock lệch | Giám sát drift, phát hành/introspection theo policy thống nhất |

## 17. Những hiểu lầm thường gặp

**“`iat` là lúc Resource Server vừa kiểm tra token.”** Sai. Đó là lúc **token được phát hành ban đầu**, không phải lúc introspection chạy.

**“`iat` bằng giờ đăng nhập của người dùng.”** Sai. Token có thể được phát hành mới qua refresh grant; cần `auth_time` hoặc nguồn xác thực tương ứng nếu yêu cầu đăng nhập gần đây.

**“Token có `iat` rất mới thì chắc chắn đang active.”** Sai. Token mới vẫn có thể bị revoke, sai scope/audience hoặc không được phép dùng.

**“Có `iat` thì tự tính `exp` bằng cách cộng một TTL cố định.”** Chỉ đúng nếu đó là **hợp đồng AS/API đã được xác thực**; không phải suy diễn chung từ RFC 7662.

**“AS phải luôn trả `iat` cho opaque access token.”** Sai. `iat` tùy chọn trong introspection response.

**“`iat` là milliseconds vì JavaScript dùng `Date.now()`.”** Sai. RFC 7662 yêu cầu **integer Unix seconds**.

**“Mỗi lần refresh token thì giữ nguyên `iat` của access token cũ.”** Sai. Access token được cấp mới có sự kiện phát hành mới; grant hoặc phiên có thể vẫn là cái cũ.

**“Chỉ so `iat` với thời điểm disable client là đủ để thu hồi chính xác mọi token.”** Chưa chắc. Độ phân giải giây và race condition cần version/epoch hoặc trạng thái thu hồi nguyên tử.

**“Khi AS ngừng hoạt động, chỉ cần `iat` gần hiện tại là API được phép cho qua.”** Sai. Nếu không có kết quả xác minh đáng tin hoặc cache còn hạn theo chính sách, phải fail closed.

**“Opaque token chắc chắn chứa `iat` bên trong chuỗi.”** Sai. AS thường lưu thời điểm phát hành ở metadata phía server; client và Resource Server không thể tự giải mã chuỗi opaque để suy ra nó.

## 18. Checklist thiết kế issued-at time

1. **Ghi `issued_at` khi cấp access token mới** và lưu nhất quán cùng token/grant metadata.
2. **Định dạng đúng RFC 7662** nếu công bố introspection `iat`: JSON integer, Unix seconds UTC.
3. **Không nhầm đơn vị** giây/mili-giây; dùng kiểu nguyên đủ rộng trong API, database và log.
4. **Không thay đổi `iat` mỗi lần introspection hoặc mỗi lần sử dụng token**.
5. **Cấp AT mới từ refresh token ⇒ `iat` mới**; phân biệt thời gian grant, user auth và RT rotation.
6. **Phân biệt `iat`, `exp`, `nbf` và `auth_time`** trong code và tài liệu API.
7. **Không suy ra token active từ `iat`**; kiểm tra `active`, audience, scope, hạn dùng, sender constraint và quyền nghiệp vụ.
8. **Nếu API cần `iat` bắt buộc**, quy định rõ trong hợp đồng; nếu trường thiếu hoặc sai kiểu thì từ chối theo policy, không tự gán `now`.
9. **Xử lý clock skew hữu hạn**, giám sát NTP/đồng hồ và không biến `iat` tương lai thành token hợp lệ.
10. **Không dùng timestamp giây làm khóa duy nhất hoặc thứ tự giao dịch tuyệt đối**; dùng token ID/version/epoch để tránh race condition thu hồi.
11. **Cache introspection theo TTL xác minh và `exp`**, không dùng `iat` làm mốc bắt đầu TTL.
12. **Đo độ trễ thu hồi** qua nhiều AS instance, Resource Server, gateway và cache.
13. **Chỉ công bố metadata cần thiết** cho Resource Server được ủy quyền; tránh log raw bearer token.
14. **Phân biệt lỗi AS** (401 introspection, timeout/5xx) với `active:false`; fail closed khi không có kết quả còn hiệu lực.
15. **Viết test tự động với clock injection** cho mốc biên, refresh, revoke, re-enable, epoch và timezone.

## 19. Kết luận

**Issued-at time (`iat`)** là metadata ghi lại **thời điểm opaque access token được phát hành**. Trong RFC 7662, `iat` là **integer Unix timestamp tính theo giây UTC**, có thể được Authorization Server lưu tại token store và công bố qua introspection cho Resource Server; đây là trường **tùy chọn**, không phải bằng chứng token đang `active`.

Muốn sử dụng `iat` an toàn, cần phân biệt nó với **`exp`, `nbf`, `auth_time` và thời điểm refresh/introspection**, xử lý đúng đồng hồ và đơn vị thời gian, không suy diễn TTL hoặc quyền truy cập chỉ từ thời điểm phát hành. Khi kết hợp với **trạng thái token hiện tại, scope, audience, thu hồi, caching và khả năng chịu lỗi**, `iat` trở thành dữ kiện hữu ích cho kiểm toán và chính sách vòng đời mà không làm suy yếu cơ chế xác thực/ủy quyền của OAuth 2.0.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), **RFC 7662 (OAuth 2.0 Token Introspection, mục 2.2: `iat`)**, RFC 7519 (JSON Web Token, `iat`/`exp`/`nbf`), RFC 8414 (Authorization Server Metadata), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9700 (OAuth 2.0 Security Best Current Practice), OpenID Connect Core (`auth_time`).
