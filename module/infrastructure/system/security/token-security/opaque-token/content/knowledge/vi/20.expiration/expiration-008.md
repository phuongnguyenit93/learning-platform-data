# Từ chối token hết hạn trong OAuth 2.0: xác minh thời gian và chặn truy cập đúng lúc

Trong OAuth 2.0, access token **chỉ có giá trị trong một khoảng thời gian và điều kiện được Authorization Server (AS) xác định**. Khi hết hiệu lực, client không được tiếp tục dùng token để truy cập tài nguyên bảo vệ. Đối với **opaque access token**, Resource Server (RS) thường không thể đọc thời hạn đáng tin cậy từ chuỗi token; nó phải dựa trên **introspection** theo RFC 7662 hoặc một cơ chế xác minh đã thiết lập tin cậy để biết token còn hoạt động hay không.

Bài **“Từ chối token hết hạn”** thuộc chương **Expiration** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Bài xây dựng cơ chế từ chối token hết hạn từ AS đến RS, giải thích các giá trị `exp` và `expires_in`, ranh giới thời gian, đồng hồ và clock skew, timeout introspection, cache, refresh token, thu hồi token, scope/audience, observability và bộ kiểm thử tại thời điểm hết hạn.

> **Nguyên tắc cốt lõi:** **Token hết hạn không được cấp quyền truy cập mới.** Với opaque token, AS cần đánh giá hạn dùng khi trả introspection và RS cần sử dụng **bằng chứng xác minh còn hiệu lực**. Khi không thể xác minh, RS **không mặc định cho phép**. Khi đã xác minh token hết hạn, RS từ chối bằng phản hồi Bearer thích hợp, thường **HTTP 401 với `invalid_token`**, chứ không cố “gia hạn ngầm” ngay tại API.

## 1. Token hết hạn nghĩa là gì?

Một access token có thể được AS cấp trong một khoảng thời gian nhất định. Sau thời điểm hết hạn đã định nghĩa, **token không còn đủ điều kiện được chấp nhận** dù chuỗi token vẫn tồn tại ở browser, BFF, database hoặc log.

Phân biệt những khái niệm:

| Khái niệm | Ý nghĩa | Ai chịu trách nhiệm chính? |
|---|---|---|
| **Expiration** | Mốc token hết thời gian sử dụng được cấp | AS quyết định, RS thực thi khi xác minh |
| **`exp`** | Giá trị thời điểm hết hạn tuyệt đối, thường là Unix timestamp giây trong metadata/JWT | AS phát hành/công bố; RS kiểm tra nếu dùng |
| **`expires_in`** | Số giây lifetime còn lại ở thời điểm trả token response | AS thông báo cho OAuth client |
| **Issued at (`iat`)** | Thời điểm phát hành khi có | AS; có thể giúp kiểm tra chính sách |
| **Not before (`nbf`)** | Không được chấp nhận token **trước** mốc này nếu áp dụng | AS/RS theo hợp đồng |
| **Revocation** | Token bị chấm dứt hiệu lực **trước hoặc độc lập với mốc hết hạn** | AS và nguồn trạng thái tin cậy |
| **Session expiry** | Phiên của ứng dụng/BFF hết hạn | Ứng dụng/BFF |
| **Refresh token expiry** | Credential dùng để xin access token mới không còn được chấp nhận | AS |
| **Cache TTL** | Thời gian RS được dùng kết quả introspection đã cache | Chính sách RS/AS; không thay `exp` |

Ví dụ một opaque access token được cấp lúc **10:00** với thời hạn 10 phút:

```text
10:00:00  AS cấp token T
10:00:00  Token T đang active theo các điều kiện khác
10:09:59  Token T có thể còn hợp lệ nếu chưa bị thu hồi
10:10:00  T đạt mốc hết hạn; không được cấp quyền mới
10:10:01  Dù client vẫn giữ chuỗi T, RS phải từ chối
```

Đây là ví dụ có đồng hồ AS/RS được đồng bộ và không áp dụng leeway bổ sung. Trong hệ thống thật, cần có chính sách xử lý clock skew **hữu hạn và được phê duyệt**, không dùng nó để tăng lifetime tùy tiện.

### Hết hạn khác bị thu hồi

Token có thể bị thu hồi lúc 10:03 dù hạn là 10:10, hoặc hết hạn tự nhiên lúc 10:10 mà không có một thao tác revocation nào.

```text
effective_token_acceptance =
    issued_and_known
    AND not_before_satisfied
    AND not_expired
    AND not_revoked
    AND trusted_issuer
    AND expected_audience
    AND required_scope
    AND resource_authorization
```

**Đây là mô tả logic**, không phải schema OAuth chuẩn. Mỗi điều kiện cần bằng chứng từ nguồn phù hợp. Trạng thái token hoạt động chưa đủ nếu audience, scope hoặc quyền trên dữ liệu không đáp ứng.

## 2. Vai trò Authorization Server và Resource Server

**Authorization Server** là nơi có thẩm quyền phát hành token và quản lý chính sách lifetime. Khi dùng **opaque reference token**, AS thường lưu record chứa thời điểm phát hành, thời điểm hết hạn, trạng thái và metadata.

**Resource Server** là API nhận Bearer access token. Nó phải từ chối token hết hạn mà không dựa vào lời khai của client. RS có thể:

- Gọi **introspection endpoint** được cấu hình tin cậy.
- Dùng kết quả introspection **đã xác minh và còn trong TTL được phép**.
- Kiểm tra `exp` và các ràng buộc thời gian trong metadata tin cậy nếu được cung cấp và cần thiết.
- Kiểm tra issuer, audience, scope, tenant và quyền nghiệp vụ trước khi cấp quyền.

**Client** có thể biết `expires_in` để chủ động lấy token mới, nhưng **không được quyết định cuối cùng token có còn dùng được với RS hay không**. Một client bị chiếm quyền có thể tự sửa thông tin expiration trong bộ nhớ hoặc cố gửi token đã hết hạn.

### Sơ đồ thành phần

```mermaid
flowchart LR
    C["OAuth Client / BFF"] -->|"Bearer opaque token"| R["Resource Server"]
    R -->|"Introspection (khi cần)"| A["Authorization Server"]
    A -->|"Token state lookup"| D[("Token store")]
    D -->|"expires_at, revoked, scope, audience"| A
    A -->|"active + metadata hoặc lỗi"| R
    R -->|"Kiểm tra lifetime + aud + scope + ACL"| P["Quyết định truy cập"]
    P -->|"Cho phép / 401 / 403 / 503"| C
```

**Điểm cần nhớ:** Mốc hết hạn phải được đánh giá trong **quy trình xác minh**, chứ không dựa vào việc đã tìm thấy token trong database. Token record chưa bị job dọn dẹp xóa **không chứng minh token còn active**.

## 3. AS quyết định expiration và lưu token state như thế nào?

Một record minh họa:

```yaml
opaque_token_record:
  fingerprint: "HMAC-SHA256-of-token"
  issuer: "https://auth.example.com"
  client_id: "orders-web"
  subject_id: "user-123"
  tenant_id: "tenant-a"
  scopes: ["orders:read"]
  audiences: ["https://api.example.com/orders"]
  issued_at: 1924988400
  expires_at: 1924992000
  status: "active"
  revoked_at: null
```

Đây là dữ liệu **minh họa**. AS có thể chỉ lưu **fingerprint một chiều** của opaque token để tra cứu thay vì raw bearer token, giúp giảm nguy cơ bị lấy token trực tiếp từ DB. Metadata vẫn phải được bảo vệ theo chính sách.

Khi introspection, AS có thể áp logic:

```text
introspect(presented_token, authenticated_resource_server):
    validate_introspection_request_and_authorize_caller()

    record = token_store.find_by_fingerprint(presented_token)

    if authoritative_lookup_succeeded and record does_not_exist:
        return {"active": false}

    if authoritative_lookup_failed:
        return DEPENDENCY_ERROR

    now = authoritative_current_time()

    if record.revoked or now >= record.expires_at:
        return {"active": false}

    if record.not_before exists and now < record.not_before:
        return {"active": false}

    if caller_is_not_allowed_to_introspect_token(record):
        return {"active": false}  # Theo chính sách RFC 7662

    return {
        "active": true,
        "scope": granted_scopes_visible_to_caller(record),
        "aud": audience_visible_to_caller(record),
        "exp": record.expires_at,
        ...authorized_metadata
    }
```

**Quan trọng:** Khi token hết hạn, AS có thể trả `active: false` **không cần báo lý do hết hạn**. Đây là cách tránh tiết lộ metadata của token không hoạt động hoặc token mà caller không có quyền kiểm tra.

**Không đồng nhất `lookup thất bại do timeout` với `token không tồn tại`.** Một hệ thống AS nhận lỗi database mà trả `active: true` là nguy hiểm; trả `active: false` như một kết luận chắc chắn có thể gây lỗi tính sẵn sàng và sai số liệu. Hãy phân loại lỗi phụ thuộc riêng.

## 4. RFC 7662: RS phát hiện opaque token hết hạn qua introspection

Khi nhận access token từ client:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_Y2v8K7d...
Accept: application/json
```

Resource Server gọi endpoint AS đã được cấu hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_Y2v8K7d...&token_type_hint=access_token
```

Nếu AS đánh giá token đã hết hạn:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Nếu token còn hoạt động, AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Theo **RFC 7662**, trường `active` là **boolean** bắt buộc trong response introspection thành công. Những trường như `exp`, `scope`, `aud`, `iss` và `sub` là metadata tùy chọn theo hợp đồng và quyền của caller.

### `active: false` có phải luôn là token hết hạn?

**Không.** Nó cũng có thể có nghĩa token không tồn tại, đã bị thu hồi, chưa đủ điều kiện hoạt động hoặc caller không có quyền introspect token theo chính sách. AS không bắt buộc tiết lộ nguyên nhân chính xác.

| Response AS | RS biết gì? | Hành động |
|---|---|---|
| `{"active":false}` | Token không được AS coi là active trong ngữ cảnh caller | Từ chối; có thể trả `invalid_token` tới client |
| `{"active":true,"exp":...}` | AS xác nhận active và cung cấp deadline | Xác minh metadata, thời hạn, audience, scope và policy |
| `{"active":true}` | AS xác nhận active, không cung cấp deadline | Dùng chính sách cache/hợp đồng AS phù hợp; không tự tạo expiration |
| `{"active":"false"}` | Sai kiểu dữ liệu | Không cấp quyền; lỗi response/protocol |
| HTTP 500/503 hoặc timeout | Không có kết luận mới | **Unknown**; fail closed nếu không có bằng chứng cache còn hạn |
| HTTP 401/403 từ AS | RS không xác thực/không được phép introspect | Không coi token client mặc nhiên hết hạn; xử lý lỗi RS–AS |

**Không ép chuỗi `"true"` thành boolean true**, và không coi HTTP 200 đơn thuần là bằng chứng token còn dùng được.

## 5. Thời điểm từ chối chính xác: `now >= exp`

Với một thời điểm expiration tuyệt đối đáng tin cậy, kiểm tra thông thường:

```text
if current_time >= expires_at:
    reject_token_as_expired()
```

Ở mốc `exp`, token đã hết hạn; **không chờ một giây tiếp theo**. Trong JWT, RFC 7519 định nghĩa token **không được chấp nhận ở hoặc sau thời điểm `exp`** (có thể xem xét leeway nhỏ cho clock skew). Trong metadata opaque, AS và RS cần hợp đồng thời gian tương ứng.

### Ví dụ sát ranh giới

Giả sử `expires_at = 1_925_000_000` (Unix seconds) và không áp dụng leeway:

| `now` (giây) | Quan hệ với `exp` | Quyết định riêng về thời hạn |
|---:|---|---|
| 1.924.999.998 | `now < exp` | Còn thời gian |
| 1.924.999.999 | `now < exp` | Còn thời gian |
| 1.925.000.000 | `now = exp` | **Hết hạn, từ chối** |
| 1.925.000.001 | `now > exp` | **Hết hạn, từ chối** |
| 1.925.000.060 | `now > exp` | **Hết hạn, từ chối** |

Nếu token còn hạn theo đồng hồ nhưng đã bị revoke, nó **vẫn phải bị từ chối**. Bảng trên chỉ tách **điều kiện expiration**, không phải kết luận quyền truy cập.

### Dùng loại thời gian đúng

`exp` trong JWT là **NumericDate**; các trường `exp` phổ biến trong introspection cũng được biểu diễn bằng số giây kể từ Unix epoch theo hợp đồng RFC 7662. Cần tránh nhầm **giây** với **mili-giây**.

Sai:

```javascript
// Sai: Date.now() trả milliseconds, exp thường là seconds.
if (Date.now() >= metadata.exp) {
  deny();
}
```

Đúng nếu áp hợp đồng `exp` giây:

```javascript
const nowSeconds = Math.floor(Date.now() / 1000);
if (nowSeconds >= metadata.exp) {
  deny();
}
```

Dùng `Date.now()` hay hàm tương đương chỉ khi runtime có đồng hồ được quản lý; **đồng bộ đồng hồ giữa AS/RS** là trách nhiệm vận hành.

## 6. `expires_in` khác `exp` ra sao?

AS thường trả token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_Y2v8K7d...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in = 600` có nghĩa là **khoảng thời gian tương đối 600 giây** tính từ thời điểm phát hành/response theo quy định giao thức và triển khai. Nó **không phải Unix timestamp 600**.

Client có thể ước lượng deadline để biết khi nào cần refresh:

```text
client_receives_token_at = local_clock_now
estimated_deadline = client_receives_token_at + expires_in - safety_margin
```

Tuy nhiên:

- Client nhận response **sau thời điểm AS đã phát token**; ước lượng bằng thời điểm nhận có sai số mạng/queue.
- Clock client có thể lệch với AS.
- Token có thể bị thu hồi **trước** `expires_in`.
- Một BFF có thể refresh sớm để tránh request đang xử lý đúng lúc token hết hạn.
- **RS không nên tin metadata do client tự gửi như `X-Expires-In` hoặc timestamp trên query** để quyết định hiệu lực.

### Phân biệt nơi xuất hiện

| Trường | Nơi thường thấy | Dạng | Cách dùng |
|---|---|---|---|
| `expires_in` | Token endpoint response | Số giây tương đối | Client dự tính refresh/tránh dùng token gần hết hạn |
| `exp` | JWT claim hoặc introspection metadata | Thời điểm tuyệt đối, thường Unix seconds | RS/AS kiểm tra expiration khi được tin cậy |
| `expires_at` | Token store nội bộ | Timestamp tuyệt đối theo schema | AS quyết định lifetime |
| `Max-Age` | Cookie | Số giây browser giữ cookie | Không chứng minh access token còn active |
| `cache_ttl` | Cache ở RS/BFF | Thời gian cho phép dùng dữ liệu cache | Không tự kéo dài token lifetime |

**Không đổi một giá trị `expires_in` không rõ nguồn thành `exp`** bằng cách cộng với thời gian tùy ý, rồi xem đó là bằng chứng hiệu lực tại RS.

## 7. Clock skew và leeway: xử lý lệch đồng hồ mà không mở quyền quá mức

Trong hệ phân tán, đồng hồ giữa AS, RS, API gateway và BFF có thể lệch vài giây nếu cấu hình đồng bộ chưa tốt. **Clock skew** làm hai service đánh giá deadline khác nhau.

Ví dụ:

```text
Đồng hồ AS: 10:09:58
Đồng hồ RS: 10:10:03
exp của token: 10:10:00

AS có thể chưa coi token hết hạn theo thời gian nó thấy.
RS đã cho rằng exp bị vượt 3 giây.
```

Với JWT, RFC 7519 cho phép một **leeway nhỏ** để xử lý clock skew ở `exp` và `nbf`. Với opaque token, cần **hợp đồng rõ AS/RS** về việc sử dụng mốc `exp` và thời gian, bởi AS đã có thể kết luận `active:false` khi introspection.

### Chính sách khuyến nghị

1. **Ưu tiên sửa đồng hồ:** dùng dịch vụ đồng bộ thời gian đáng tin cậy; giám sát drift.
2. **Leeway nhỏ, hữu hạn và có giới hạn:** không dùng con số lớn để che lỗi hệ thống.
3. **Leeway không vượt lệnh thu hồi:** `active:false` là tín hiệu phải từ chối; không tự “gia hạn” do clock skew.
4. **Không thêm leeway hai lần một cách không chủ ý:** ví dụ AS đã chấp nhận thêm 30 giây và RS lại gia hạn thêm 30 giây.
5. **Cache không vượt deadline an toàn:** thường cắt TTL trước `exp` bằng safety margin thay vì dùng leeway để giữ cache lâu hơn.
6. **Kiểm thử tại ranh giới chính xác**, kể cả khi đồng hồ của AS và RS không cùng tốc độ.

### Hai cách xử lý cần phân biệt

- **Server-side expiration enforcement:** AS là nguồn trạng thái có thẩm quyền, trả `active:false` ngay khi token hết hạn theo chính sách AS.
- **RS sử dụng `exp` tin cậy:** nếu metadata có `exp`, RS có thể từ chối sớm khi theo đồng hồ của nó token đã hết hạn; một số profile JWT hỗ trợ leeway nhỏ có kiểm soát.

**Không nên biến leeway thành khoảng chấp nhận token đã được AS khẳng định inactive.** Nếu hệ thống cần đảm bảo tuyệt đối “từ chối đúng mốc AS”, hãy đồng bộ và thống nhất cách tính chứ không cộng thêm thời gian vô hạn.

### Ví dụ sai

```text
if exp < now:
    if introspection_down:
        allow_token_for_another_hour()
```

Đây không phải leeway cho sai lệch đồng hồ mà là **bỏ qua expiration**.

## 8. Kiểm tra cả `nbf`, `iat` và thời hạn không hợp lý

Expiration là điều kiện bắt buộc trong nhiều hợp đồng, nhưng không phải ràng buộc thời gian duy nhất.

| Trường | Ý nghĩa | Kiểm tra |
|---|---|---|
| `exp` | Thời điểm hết hạn | Không chấp nhận ở/sau deadline theo policy |
| `nbf` | Không có hiệu lực trước thời điểm quy định | Không chấp nhận trước `nbf`, ngoài leeway được cho phép |
| `iat` | Thời điểm phát hành | Có thể dùng đánh giá tuổi token và phát hiện metadata thời gian bất thường |
| `auth_time` (nếu có theo hợp đồng) | Thời điểm xác thực người dùng | Chỉ dùng nếu ứng dụng yêu cầu độ mới xác thực |
| `max_token_lifetime` (policy) | Mức sống tối đa do AS đặt | Không cho token được cấp lifetime quá dài trái chính sách |

Ví dụ metadata bất thường:

```json
{
  "active": true,
  "iat": 1924995000,
  "exp": 1924991000
}
```

`exp` nhỏ hơn `iat`. Nếu những trường đó là một phần hợp đồng bắt buộc và đáng tin cậy, đây là **dấu hiệu lỗi phát hành hoặc metadata**. Không sửa bằng cách đổi chỗ hai số hoặc giả định token active vô hạn.

**Không suy ra `iat` hoặc `nbf` chỉ vì thiếu trường:** RFC 7662 không buộc AS trả tất cả metadata. RS cần hợp đồng để xác định những ràng buộc nào là bắt buộc và nguồn bằng chứng thay thế.

## 9. Pipeline từ chối token hết hạn tại Resource Server

Một đường xử lý an toàn cần **tách việc phân tích Bearer header khỏi xác minh token và kiểm tra quyền**.

```mermaid
flowchart TD
    A["Client gọi API với Bearer token"] --> B{"Có đúng một credential hợp lệ về cú pháp?"}
    B -- "Không" --> X["401 hoặc invalid_request theo tình huống"]
    B -- "Có" --> C{"Có cache introspection còn trong TTL?"}
    C -- "Có" --> D["Đọc metadata đã xác minh"]
    C -- "Không" --> E["Introspect tại AS tin cậy"]
    E --> F{"Kết quả introspection?"}
    F -- "active:false" --> G["401 invalid_token"]
    F -- "timeout/5xx/schema lỗi" --> H["Không cấp quyền; lỗi phụ thuộc"]
    F -- "active:true" --> D
    D --> I{"Token có hết hạn theo bằng chứng hiện có?"}
    I -- "Có" --> G
    I -- "Không" --> J{"Issuer/tenant/audience/scope hợp lệ?"}
    J -- "Không" --> K["Từ chối theo chính sách"]
    J -- "Có" --> L{"ACL/quyền trên tài nguyên?"}
    L -- "Không" --> M["403/404 theo chính sách"]
    L -- "Có" --> N["Thực hiện nghiệp vụ"]
```

Không được thực hiện truy vấn tạo side effect hoặc truy cập dữ liệu bảo vệ **trước khi** middleware xác thực kết luận token chấp nhận được.

### Nếu không có `exp` trong response introspection

Response `{"active":true}` **có thể hợp lệ theo RFC 7662**. Vì vậy không thể mặc định “thiếu `exp` = token vô hạn”, nhưng cũng không thể nói mọi AS buộc trả `exp`.

Có hai lựa chọn theo hợp đồng:

- **AS đảm bảo `active` đã bao gồm đánh giá hết hạn**, RS có thể tin `active:true` tại thời điểm introspection, **không cache quá lâu** khi thiếu deadline.
- **RS bắt buộc biết deadline cụ thể**, nếu không có `exp` hoặc bằng chứng tương đương thì **không đủ dữ liệu**; từ chối hoặc báo lỗi hợp đồng, không cấp quyền.

Không tự lấy lifetime mặc định toàn cục để “thêm `exp`” cho token cụ thể nếu không có cơ sở từ AS.

## 10. HTTP response khi token đã hết hạn

Theo **RFC 6750 — OAuth 2.0 Bearer Token Usage**, lỗi bearer `invalid_token` bao gồm token hết hạn, bị thu hồi, malformed hoặc không thể dùng vì lý do tương đương.

Một response điển hình khi đã xác minh access token hết hạn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_token"}
```

Không cần trả chính xác `expires_at`, `sub`, client secret hay nội dung token trong response. Tránh phân biệt quá chi tiết “token này đã tồn tại, vừa hết hạn phút nào” khi không cần thiết; chi tiết có thể hỗ trợ token probing.

### So sánh các tình huống

| Tình huống | Trạng thái xác minh | HTTP thường phù hợp |
|---|---|---|
| Không có `Authorization` trên endpoint bảo vệ | Không có credential | **401**, Bearer challenge; khi không có auth info, thường không kèm `error` |
| `Bearer` trống/sai cú pháp | Request credential sai | **400 `invalid_request`** hoặc 401 theo parser/framework đã công bố |
| AS trả `active:false` cho token đã hết hạn | Không hoạt động | **401 `invalid_token`** |
| JWT `exp` đã qua và chữ ký/profile đã kiểm tra | Token không còn hợp lệ | **401 `invalid_token`** |
| Token active nhưng thiếu scope | Token không đủ quyền | **403 `insufficient_scope`** khi phù hợp |
| Token active, đúng scope nhưng không có quyền trên bản ghi | Từ chối authorization | **403** hoặc **404** theo chính sách |
| AS timeout/5xx khi cache miss | Chưa xác minh được token | **503** hoặc lỗi phụ thuộc phù hợp, không tự kết luận expired |
| AS trả 401 cho RS introspection credentials sai | Lỗi quyền/xác thực RS–AS | Không cấp quyền; lỗi nội bộ/phụ thuộc thay vì tuyên bố token expired |

**401** là tín hiệu giúp client nhận ra credential không được chấp nhận; **403** cho biết token có thể hợp lệ nhưng thiếu quyền. **503** cho sự cố phụ thuộc giúp tránh client tự động yêu cầu người dùng đăng nhập lại vô hạn trong khi AS đang lỗi.

### Không đưa `invalid_token` vào lỗi AS timeout

Nếu AS mất kết nối, token có thể đang còn hạn. RS phải **fail closed** nếu không có cache còn hiệu lực, nhưng kết quả là **không đủ bằng chứng**, khác với kết luận token hết hạn.

## 11. Caching introspection: cửa sổ nguy hiểm ở ranh giới hết hạn

Caching kết quả `active:true` làm giảm số request RS phải gửi AS. Tuy nhiên, một cache entry nếu không được cắt theo `exp` có thể khiến RS tiếp tục chấp nhận token **sau thời điểm hết hạn**.

### Ví dụ sai

```text
10:09:55  RS introspect T: active:true, exp=10:10:00
10:09:55  RS cache kết quả trong 60 giây
10:10:20  RS vẫn đọc active:true từ cache
10:10:20  RS cho phép request -> SAI, T đã hết hạn 20 giây
```

Sai lầm là dùng **TTL policy cố định 60 giây** mà không xem `exp` của token chỉ còn 5 giây.

### Cắt TTL theo expiration

Một cách tính với `exp` đã được xác minh:

```text
seconds_until_expiry = exp - now

effective_ttl =
    max(0, min(policy_max_positive_ttl,
               seconds_until_expiry - safety_margin))
```

Ví dụ:

```text
policy_max_positive_ttl = 30 giây
exp - now               = 5 giây
safety_margin           = 1 giây

effective_ttl = max(0, min(30, 5 - 1)) = 4 giây
```

Cache có thể hết hạn **trước** token để giảm nguy cơ chấp nhận sau deadline. Ngay cả khi cache entry còn, RS vẫn nên **kiểm tra thời gian ở bước authorize** nếu `exp` được dùng làm ràng buộc, không dựa hoàn toàn vào eviction của cache.

### Khi introspection không có `exp`

Nếu AS không trả `exp`, RS **không biết thời hạn tuyệt đối** và phải dựa trên hợp đồng `active` + chính sách cache rất thận trọng:

- Không mặc định gán token một thời hạn dài.
- Có thể **không cache dương** và introspect mỗi request nếu yêu cầu hết hạn chặt.
- Nếu AS–RS có maximum remaining lifetime được xác minh theo hợp đồng, sử dụng trong giới hạn đã đánh giá.
- Không tự chọn TTL nhiều giờ chỉ vì `active:true`.
- Nếu không thể đáp ứng yêu cầu “không chấp nhận sau hết hạn” bằng dữ liệu sẵn có, cần **sửa hợp đồng introspection** hoặc cơ chế xác minh, không chỉ chỉnh RS.

### Cache âm và lỗi phụ thuộc

- Cache `active:false` có thể được lưu rất ngắn nếu chính sách cho phép, nhưng phải xét race khi token vừa phát hành và replication lag.
- **Không cache timeout, HTTP 5xx hoặc sai credential RS–AS** thành `active:false`.
- Không cache `active:true` vô hạn và dùng stale khi AS mất kết nối.
- Cache key phải tách issuer/AS, tenant, caller/RS, audience và các tham số ảnh hưởng kết quả.
- Tuân thủ các cache directive, bao gồm `Cache-Control: no-store` khi áp dụng; đừng tự ghi đè chỉ để đạt cache hit cao.

### Hạn dùng token và độ trễ phát hiện thu hồi khác nhau

Expiration là ranh giới thời gian đã biết; revocation có thể xảy ra bất kỳ lúc nào trước hạn. TTL dương còn tạo **độ trễ phát hiện thu hồi**. Ngay cả khi cache bị cắt đúng `exp`, RS vẫn có thể chấp nhận token bị AS thu hồi **trong một cửa sổ TTL còn hạn**; cần invalidation/TTL hợp lý nếu muốn thu hồi nhanh.

## 12. Đường thời gian: expiration, revocation và cache song song

Giả sử token T được phát lúc 10:00, hết hạn 10:10, RS cache kết quả introspection 30 giây.

```text
10:00:00  AS cấp T, exp=10:10:00
10:08:00  RS introspect T -> active:true, cache 30 giây
10:08:20  AS thu hồi T
10:08:25  RS có thể vẫn thấy cached active:true
10:08:30  Cache RS hết hạn
10:08:31  RS introspect lại -> active:false
10:10:00  Expiration tự nhiên của T, dù nó đã bị thu hồi trước đó
```

**Trường hợp không có revocation:**

```text
10:09:57  RS introspect T -> active:true, exp=10:10:00
10:09:57  RS chỉ cache tối đa < 3 giây theo safety margin
10:10:00  RS từ chối request mới, không đọc cache active cũ
```

Cùng một token có thể bị từ chối vì một trong nhiều điều kiện: revoked, expired, sai issuer/audience, thiếu scope hoặc quyền dữ liệu. **Client không cần biết mọi nguyên nhân nội bộ**, nhưng metrics nên giúp hệ thống phân biệt để vận hành.

## 13. Race condition: token hết hạn trong lúc request đang xử lý

Ranh giới hết hạn không chỉ xuất hiện **giữa hai request**. Một request có thể được chấp nhận **ngay trước deadline** rồi xử lý lâu hơn thời hạn token.

Ví dụ:

```text
10:09:59.900  API nhận PATCH /orders/42
10:09:59.950  Middleware xác minh T còn hạn
10:10:00.000  T đạt mốc expiration
10:10:02.000  Handler commit thay đổi đơn hàng
```

Có hai chính sách cần phân biệt:

1. **Kiểm tra tại điểm bắt đầu request:** token phải còn hiệu lực tại thời điểm xác thực. Sau đó request đã được ủy quyền có thể hoàn tất theo transaction policy, kể cả khi token hết hạn trong quá trình xử lý.
2. **Kiểm tra lại tại điểm nhạy cảm/commit:** đối với thao tác nguy cơ cao hoặc quy trình kéo dài, hệ thống có thể yêu cầu xác minh lại trước khi commit/hành động quan trọng.

Không có quy tắc OAuth chung rằng *mọi thao tác đang chạy phải bị hủy ngay đúng nano-giây `exp`*. Quyết định phải dựa trên **threat model và hợp đồng thời điểm xác thực**. Tuy nhiên, **request mới bắt đầu khi token đã hết hạn** thì không được chấp nhận theo chính sách token bình thường.

### Tránh các lỗi TOCTOU

*Time of check to time of use* (TOCTOU) xảy ra khi điều kiện xác minh và sử dụng quyền nằm cách xa nhau. Để giảm nguy cơ:

- Không cache quyết định authorization nghiệp vụ vô hạn theo kết quả auth ban đầu.
- Với job chạy lâu, thiết kế **revalidation checkpoint** hoặc capability riêng có lifetime được kiểm soát.
- Giữ thời điểm xác thực/commit và audit rõ ràng.
- Không truyền token đã hết hạn cho job về sau để “tiếp tục ngữ cảnh” mà không có cơ chế ủy quyền khác.
- Không tùy ý thay `exp` hoặc copy token cũ sang record mới để tránh reauth.

### Ví dụ batch và stream

Một stream/WebSocket đã xác thực khi kết nối mở có thể sống lâu hơn access token. Chính sách hệ thống cần định nghĩa:

- Cắt kết nối khi hết hạn.
- Yêu cầu **reauthentication** bằng token mới.
- Dùng phiên/lease có thời hạn riêng được cấp có kiểm soát.
- Revalidate trước thao tác nhạy cảm.

**Đừng mặc định xác thực lúc bắt đầu kết nối cho phép mọi hành động mãi mãi.**

## 14. Client và BFF nên xử lý token sắp hết hạn như thế nào?

Một client tốt cần **tránh gửi token đã biết hết hạn**, nhưng RS vẫn phải tự kiểm tra.

### Client nhận `expires_in`

```javascript
function createTokenLease(token, expiresInSeconds, nowMs = Date.now()) {
  if (typeof token !== "string" || token.length === 0) {
    throw new Error("No access token");
  }
  if (!Number.isFinite(expiresInSeconds) || expiresInSeconds <= 0) {
    throw new Error("Invalid lifetime");
  }

  const safetyMarginMs = 30_000; // Ví dụ 30 giây
  const estimatedExpiresAtMs = nowMs + expiresInSeconds * 1000;
  const stopUsingAtMs = Math.max(nowMs, estimatedExpiresAtMs - safetyMarginMs);

  return { token, estimatedExpiresAtMs, stopUsingAtMs };
}
```

**Ví dụ chỉ để lập lịch sử dụng token phía client**. AS là nguồn thời hạn có thẩm quyền; client nhận token muộn và đồng hồ có thể lệch. Một biên an toàn thường được đặt **trước deadline ước lượng**, không phải sau deadline.

### Khi BFF lưu token ở server

Trong kiến trúc BFF:

- Browser giữ session cookie; BFF giữ access/refresh token phía server.
- Khi access token gần hạn, BFF có thể lấy token mới theo grant hợp lệ nếu có refresh token.
- BFF không gửi refresh token đến RS; chỉ dùng refresh token tại token endpoint của AS.
- BFF tránh nhiều request đồng thời cùng refresh một token cũ bằng **single-flight/lock** phù hợp.
- Nếu refresh thất bại do token bị thu hồi hoặc grant không hợp lệ, BFF chấm dứt khả năng gọi API và yêu cầu tương tác/ủy quyền mới khi phù hợp.
- Nếu AS tạm không khả dụng, BFF **không tự kéo dài lifetime** và không dùng token đã biết hết hạn.
- BFF phải phân biệt session expiry và access-token expiry; phiên còn hạn không làm access token còn active.

### Browser có token hết hạn thì sao?

Frontend có thể nhận HTTP 401 `invalid_token` và thực hiện luồng lấy token mới hợp lệ (nếu có), tránh gửi lại vô hạn **cùng token đã bị từ chối**. Không ghi raw token trong log, URL hoặc telemetry. Không coi mọi 401 là hết hạn nếu còn có nguyên nhân khác: token malformed, revoked, sai nguồn và chính sách RS.

### Không refresh trong Resource Server như một phép cấp quyền ngầm

RS thường **không dùng refresh token của client để xin access token mới**. RS là nơi bảo vệ resource, không phải bên sở hữu grant/refresh token của client. Nếu token đã hết hạn, RS **từ chối**; client/BFF đảm nhận quy trình cấp mới theo OAuth.

## 15. Refresh token cũng có hạn và ràng buộc riêng

Một access token hết hạn không có nghĩa phiên người dùng phải dừng ngay nếu client có refresh token còn hợp lệ và AS cho phép cấp token mới. Tuy vậy, **refresh token không có quyền vô hạn**.

Quy trình:

```mermaid
sequenceDiagram
    participant C as OAuth Client / BFF
    participant A as Authorization Server
    participant R as Resource Server
    C->>R: API request với access token T1 đã hết hạn
    R->>A: Introspect T1
    A-->>R: active:false
    R-->>C: HTTP 401 invalid_token
    Note over C: Client quyết định refresh theo grant hợp lệ
    C->>A: POST /token grant_type=refresh_token (xác thực client nếu cần)
    alt Refresh token hợp lệ và grant còn hiệu lực
      A-->>C: Access token T2 (có thể refresh token mới theo policy)
      C->>R: API request mới với Bearer T2
      R->>A: Introspect T2 nếu cần
      A-->>R: active:true + metadata
      R-->>C: Kết quả sau kiểm tra scope/audience/ACL
    else Refresh token hết hạn/bị revoke/không hợp lệ
      A-->>C: invalid_grant hoặc lỗi phù hợp
      C->>C: Dừng retry bằng token cũ; xử lý reauth
    end
```

**Điều kiện khác nhau:**

| Token | Mục đích | Bên nhận | Khi hết hạn |
|---|---|---|---|
| **Access token** | Gọi RS để yêu cầu resource | RS | RS từ chối access token; client có thể xin token khác |
| **Refresh token** | Xin access token mới | AS/token endpoint | AS từ chối refresh; không dùng refresh token như Bearer tới RS |
| **Session cookie của BFF** | Nhận diện phiên browser với BFF | BFF | BFF từ chối session, dù một số access token còn hạn |
| **Authorization code** | Đổi một lần lấy token trong grant thích hợp | AS/token endpoint | Code hết hạn/đã sử dụng bị AS từ chối |

**Refresh token rotation** và phát hiện phát lại là các cơ chế bổ sung bảo vệ grant; không được thay bằng việc bỏ expiration cho access token.

### Scope và audience sau refresh

AS không được biến refresh token grant thành cách mở rộng quyền vượt grant ban đầu. Theo RFC 6749 mục 6, scope được yêu cầu khi refresh không được chứa quyền chưa được cấp ban đầu; nếu scope bị bỏ qua, nó được coi bằng scope ban đầu của grant. RS vẫn xác minh **scope/audience thực tế** của access token mới.

## 16. Hệ thống nhiều vùng: expiration và độ lệch trạng thái

Trong kiến trúc đa vùng, AS có thể có nhiều instance, replica và cache riêng. Một token vừa được phát hành hoặc thu hồi có thể chưa đồng bộ ngay ở mọi nơi. **Expiration độc lập với replication lag**, nhưng sai lệch đồng hồ hoặc dữ liệu stale có thể gây kết quả khác nhau.

| Vấn đề | Tình huống | Nguy cơ |
|---|---|---|
| **Clock drift** | AS vùng A và RS vùng B lệch vài giây | Chấp nhận/từ chối khác nhau sát `exp` |
| **Replication lag** | Bản ghi `revoked` chưa tới AS vùng B | Introspection ở B vẫn `active:true` trước `exp` |
| **Stale metadata** | RS giữ `exp` cũ sau khi token bị thu hồi | Cache có thể cho phép quá lâu tới TTL |
| **AS failover** | Endpoint introspection đổi vùng | Phải duy trì hợp đồng issuer, caller và trạng thái |
| **Misconfigured lifetime** | AS vùng A cấp 10 phút, AS vùng B áp 30 phút | Lỗi chính sách phát hành, khó giải thích |
| **Database clock vs application clock** | Record `expires_at` theo timezone hoặc epoch khác | Token bị hết hạn sớm/trễ hàng giờ |

### Chuẩn hóa thời gian

- Dùng **UTC và timestamp có timezone** cho dữ liệu nội bộ; `exp` theo Unix seconds khi hợp đồng quy định.
- Không lưu một chuỗi thời gian mơ hồ như `12/05/26 10:00` mà thiếu timezone.
- Đồng bộ NTP/chrony hoặc cơ chế tương ứng; cảnh báo drift.
- Kiểm tra sử dụng **wall clock có kiểm soát** cho expiration và **monotonic clock** cho duration/timeout trong runtime khi phù hợp.
- Không dùng local timezone của container để định nghĩa token lifetime.
- Thử nghiệm chuyển vùng, restart và rollback đồng hồ.

**Monotonic clock** hữu ích để đo thời lượng timeout/TTL trong một tiến trình, nhưng không thay thế timestamp tuyệt đối đáng tin cậy khi so sánh `exp` được cấp từ AS.

## 17. Pseudocode từ chối token hết hạn có kiểm tra thứ tự rõ ràng

Sau đây là mẫu khái niệm ở RS. Nó minh họa cách tách **token absent**, **expired**, **inactive**, **unknown** và **authorization denied**.

```text
authorize_request(request, required_scope, expected_audience):
    presented = parse_bearer_credential(request)

    if presented is missing:
        return HTTP_401_BEARER_CHALLENGE

    if presented is malformed_or_empty:
        return INVALID_REQUEST_RESPONSE

    context = trusted_auth_server_context_for_route(request.route)

    cached = introspection_cache.get_valid(
        token=presented.token,
        trusted_issuer=context.issuer,
        rs_identity=context.resource_server_id,
        expected_audience=expected_audience
    )

    if cached exists:
        info = cached.metadata
    else:
        try:
            info = authenticated_introspection(
                endpoint=context.introspection_endpoint,
                rs_credentials=context.credentials,
                token=presented.token
            )
        except TransportOrProtocolFailure:
            return HTTP_503_FAIL_CLOSED

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    require_trusted_issuer_and_tenant(info, context)
    require_expected_audience(info, expected_audience)

    if info.exp exists:
        if not valid_unix_seconds(info.exp):
            return DENY_PROTOCOL_OR_POLICY_ERROR

        if trusted_now_seconds() >= info.exp:
            return HTTP_401_INVALID_TOKEN

    else:
        if context.requires_exp_claim:
            return DENY_INSUFFICIENT_VERIFICATION_DATA

        # Chỉ cho phép không có exp nếu AS contract đảm bảo active
        # bao gồm expiration và cache policy đáp ứng yêu cầu.

    if info.nbf exists and token_is_not_yet_valid(info.nbf):
        return HTTP_401_INVALID_TOKEN

    if not scope_set_contains(info.scope, required_scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = derive_authorized_principal(info, context)
    if not business_acl_allows(principal, request.resource):
        return HTTP_403_OR_404_BY_POLICY

    return ALLOW
```

**Pseudocode không phải implementation thư viện.** Hệ thống thật còn cần kiểm tra response JSON, token_type, client binding nếu có, TLS, cache TTL và cách chọn issuer; quan trọng nhất là **không để một nhánh thiếu bằng chứng rơi vào `ALLOW`**.

### Vì sao kiểm tra issuer/audience trước scope?

Scope từ một issuer không được RS tin cậy hoặc token dành cho một API khác **không tạo quyền** trên API hiện tại. Thứ tự kiểm tra giúp giới hạn khả năng dùng chéo token, trong khi expiration và `active` có thể được kiểm tra sớm để loại request đã hết hiệu lực.

## 18. Ví dụ TypeScript: kiểm tra `exp` độc lập với đồng hồ thật

Một hàm nhỏ có thể hỗ trợ unit test ranh giới thời gian. Nó chỉ kiểm tra **deadline đã tin cậy**, không thay introspection và phân quyền:

```typescript
type ExpirationResult =
  | { kind: "valid_for_now"; secondsRemaining: number }
  | { kind: "expired" }
  | { kind: "invalid_exp" };

function checkTrustedExpiration(
  expSeconds: unknown,
  nowSeconds: number,
): ExpirationResult {
  if (
    typeof expSeconds !== "number" ||
    !Number.isSafeInteger(expSeconds) ||
    expSeconds < 0
  ) {
    return { kind: "invalid_exp" };
  }

  if (!Number.isFinite(nowSeconds)) {
    return { kind: "invalid_exp" };
  }

  if (nowSeconds >= expSeconds) {
    return { kind: "expired" };
  }

  return {
    kind: "valid_for_now",
    secondsRemaining: expSeconds - nowSeconds,
  };
}

// exp = 1000 seconds, no skew/leeway in this example.
checkTrustedExpiration(1000, 999);  // valid_for_now
checkTrustedExpiration(1000, 1000); // expired
checkTrustedExpiration(1000, 1001); // expired
checkTrustedExpiration("1000", 999); // invalid_exp
```

Một dự án có thể thêm **clock abstraction** để truyền `nowSeconds` và không phụ thuộc thời gian hệ thống trong unit test.

**Không tự áp `Math.abs(now-exp) < 30` để cho phép token**: điều đó có thể chấp nhận token quá hạn tùy ý. Nếu có leeway, định nghĩa cách áp chính xác và chỉ sau khi xem xét nguồn đã xác minh, `active` và chính sách bảo mật.

### Hàm tính TTL cache độc lập

```typescript
function safePositiveCacheTtlSeconds(
  expSeconds: number,
  nowSeconds: number,
  policyMaxSeconds: number,
  safetyMarginSeconds = 1,
): number {
  if (
    !Number.isFinite(expSeconds) ||
    !Number.isFinite(nowSeconds) ||
    !Number.isFinite(policyMaxSeconds) ||
    policyMaxSeconds <= 0
  ) {
    return 0;
  }

  return Math.max(
    0,
    Math.min(
      policyMaxSeconds,
      expSeconds - nowSeconds - safetyMarginSeconds,
    ),
  );
}

safePositiveCacheTtlSeconds(1000, 995, 60, 1); // 4
safePositiveCacheTtlSeconds(1000, 999, 60, 1); // 0
safePositiveCacheTtlSeconds(1000, 1000, 60, 1); // 0
```

**Giới hạn:** Đây là hàm tính TTL khi có `exp` đáng tin cậy; hệ thống còn phải tuân thủ các cache directives/AS policy, kiểm tra issuer/RS caller, đồng hồ, expiry và invalidation. Hàm không tự chứng minh token `active:true`.

## 19. Những sai lầm bảo mật khi xử lý token hết hạn

### 19.1. Chỉ kiểm tra token tồn tại trong database

```text
if token_store.has(token):
    allow()
```

Sai: record vẫn có thể tồn tại để audit/cleanup sau expiration, hoặc bị đánh dấu revoked. Phải kiểm tra trạng thái, thời gian và toàn bộ policy.

### 19.2. Cache `active:true` dài hơn lifetime còn lại

```text
cache.set(token, introspection_info, ttl=1_hour)
```

Nếu token chỉ còn 20 giây, cache có thể chấp nhận nó thêm gần một giờ. Phải cắt TTL theo `exp` nếu có, hoặc dùng hợp đồng AS xác minh thường xuyên phù hợp.

### 19.3. Tin `expires_in` do client khai báo

```text
if request.header["X-Expires-In"] > 0:
    allow()
```

Đây là input do caller kiểm soát, không phải metadata AS đáng tin cậy. Không được dùng để cấp quyền.

### 19.4. Tự đổi token đã hết hạn thành active khi AS lỗi

```text
if introspection_timeout:
    return {"active": true}
```

Đây là fail-open: mất kết nối AS biến thành bypass auth. Không cấp quyền nếu thiếu bằng chứng cache hợp lệ.

### 19.5. Phân loại mọi lỗi xác minh thành “token expired”

```text
except AnyException:
    return HTTP_401_INVALID_TOKEN
```

Có thể tạo vòng lặp login/refresh khi AS thật sự lỗi. Phân loại token inactive/expired khác với lỗi network, credential RS–AS và lỗi response schema. **Không cấp quyền** ở cả hai, nhưng thông tin vận hành và mã HTTP cần phù hợp.

### 19.6. Coi token đã giải mã/kiểm tra chữ ký là luôn còn hạn

JWT có chữ ký đúng nhưng `exp` đã qua vẫn không được chấp nhận. Opaque token được BFF giải mã thành công từ kho lưu trữ **không chứng minh nó còn active ở AS**.

### 19.7. Phụ thuộc vào cron job xóa token hết hạn

```text
if cleanup_job_removed_record:
    deny()
else:
    allow()
```

Cleanup chạy trễ vì tải hoặc database failover không được mở rộng lifetime. Expiration phải được kiểm tra ở **đường xác minh**, không chỉ tại job dọn dẹp.

### 19.8. Làm tròn và timezone sai

Nếu `exp` được lưu bằng Unix seconds, client/RS không được lấy milliseconds hoặc parse timezone cục bộ khiến lifetime bị kéo dài hàng giờ. Nên có **schema và validation** cho mọi timestamp.

## 20. So sánh expiration của opaque token và JWT

| Tiêu chí | Opaque access token | JWT access token |
|---|---|---|
| RS đọc trực tiếp deadline tin cậy từ token? | **Thông thường không**, token không tự mô tả với RS | Có thể đọc claim `exp`, nhưng chỉ tin sau khi xác minh chữ ký/profile |
| Nguồn hiệu lực | AS/introspection và metadata tin cậy | Chữ ký/claims cục bộ, đôi khi kèm kiểm tra trạng thái |
| AS trả token hết hạn như thế nào? | `active:false` theo RFC 7662 | Không nhất thiết có introspection; RS so sánh `exp` |
| Cần đồng hồ đồng bộ? | Có, đặc biệt khi RS dùng `exp`/cache deadline | Có, để đánh giá `exp`/`nbf` |
| Thu hồi trước `exp` | AS có thể trả `active:false` khi RS hỏi lại | Chữ ký hợp lệ không tự biết revocation; cần cơ chế bổ sung |
| Cache kết quả | Cache introspection cần TTL phù hợp với `exp` và revocation | Cache JWKS/chính sách cần phù hợp; không cache quyền vượt `exp` |
| Khi xác minh không khả dụng | Timeout AS có thể tạo outcome **unknown** | Thiếu khóa tin cậy hoặc cấu hình hợp lệ cũng có thể khiến RS không thể xác minh |
| Kiểm tra scope/audience | Bắt buộc theo policy | Bắt buộc theo policy |

**Không chấp nhận JWT vì có `exp` trong payload chưa xác minh.** Kẻ tấn công có thể tự đặt `exp` ở tương lai trong một chuỗi JWT giả.

**Không chấp nhận opaque token vì nó có tên tiền tố `opq_` hoặc độ dài trông đúng.** Chỉ kết quả xác minh đáng tin cậy mới tạo bằng chứng trạng thái.

## 21. Monitoring: đo đúng số token hết hạn bị từ chối

Các số liệu hữu ích:

| Metric hoặc log event | Cách hiểu |
|---|---|
| `auth_invalid_token_total` | Token không được RS chấp nhận |
| `auth_expired_token_total` | Trường hợp có bằng chứng tin cậy token hết hạn |
| `auth_revoked_token_total` | Trường hợp có bằng chứng riêng token đã bị thu hồi; không tự suy từ `active:false` |
| `introspection_active_false_total` | AS trả inactive; **không mặc định đồng nghĩa expired** |
| `introspection_unknown_total` | RS không có kết luận vì timeout/5xx/schema/credential |
| `introspection_cache_hit_ratio` | Đo mức sử dụng cache |
| `introspection_cache_expired_entry_total` | Entry bị loại do TTL hoặc token deadline |
| `as_rs_clock_skew_seconds` | Chênh lệch đồng hồ/nguồn thời gian trong hệ thống |
| `token_refresh_success_total` | Refresh token grant thành công |
| `token_refresh_invalid_grant_total` | Refresh token/grant bị từ chối |
| `authorization_dependency_error_total` | Lỗi AS/KMS/DB làm không xác minh được |
| `revocation_detection_delay` | Thời gian phát hiện thu hồi tại RS |
| `token_post_exp_acceptance_total` | Bất kỳ request nào được cho phép **sau thời hạn được xác minh** — cảnh báo nghiêm trọng |

Một AS trả `active:false` thường **không công bố lý do**; RS không nên tự gán mọi case vào `auth_expired_token_total`. Nếu cần số liệu nguyên nhân expiration, AS có thể đo nội bộ tại nơi có trạng thái thật, không nhất thiết tiết lộ ra bên ngoài.

### Không log token để điều tra

**Không ghi raw bearer token**, refresh token, toàn bộ `Authorization` header, `Cookie`, client secret hoặc token introspection response chứa PII quá mức vào log. Có thể dùng request ID, client ID/issuer đã xác thực, error category, token fingerprint có kiểm soát và timestamp.

Ví dụ log sự kiện an toàn:

```json
{
  "event": "api_token_rejected",
  "route": "GET /orders/{id}",
  "reason": "verified_inactive",
  "issuer": "https://auth.example.com",
  "request_id": "req-m82ax",
  "timestamp": "2026-12-05T03:10:00Z"
}
```

Không ghi `reason="expired"` nếu chỉ có `active:false` mà không có bằng chứng nguyên nhân. Sự khác biệt này giúp kiểm toán chính xác.

## 22. Tình huống tổng hợp: Orders API và mốc hết hạn

Giả sử:

- AS: `https://auth.example.com`.
- RS: `https://api.example.com/orders`.
- Token T có `orders:read`, audience Orders API.
- AS phát T lúc 10:00, hết hạn lúc 10:10.
- RS cache introspection dương tối đa 30 giây nhưng cắt theo `exp`.
- BFF giữ access token phía server và có refresh token nếu được cấp.

### Tình huống A: request trước hạn

**10:09:30** — BFF gửi T. RS introspect, nhận `active:true` và metadata đầy đủ. RS kiểm tra `exp`, audience, scope, quyền trên order và cho phép nếu tất cả đều đạt. Cache còn tối đa 30 giây nhưng không vượt deadline được xác minh.

### Tình huống B: request sát hạn

**10:09:59** — BFF gửi T. Kết quả introspection `active:true` có `exp=10:10:00`. RS chỉ còn khoảng 1 giây để chấp nhận, có thể chọn **không cache** vì safety margin. Nếu request mới đến sau mốc, RS phải từ chối.

### Tình huống C: request đúng hạn

**10:10:00** — Token T đã đạt `exp`. Nếu không có leeway theo hợp đồng, AS trả `active:false` hoặc RS phát hiện `now >= exp` từ metadata tin cậy. RS trả **401 `invalid_token`** và không xử lý nghiệp vụ.

### Tình huống D: BFF refresh hợp lệ

BFF có refresh token còn hạn và ràng buộc đúng client/grant. Nó gọi token endpoint, nhận T2 và dùng T2 ở request mới. RS tiếp tục xác minh T2; việc T2 được cấp **không kéo dài T cũ**.

### Tình huống E: AS mất kết nối đúng lúc hết hạn

RS cache còn metadata của T nhưng deadline đã qua. **Không dùng entry đó**. RS không có bằng chứng xác minh mới: từ chối và phân loại lỗi phụ thuộc khi cần. Không dùng cookie/session còn hạn để cho phép T.

### Tình huống F: token bị thu hồi sớm

AS thu hồi T lúc **10:07**. Dù deadline 10:10, RS phải từ chối từ thời điểm phát hiện revocation qua introspection/invalidation, có thể có độ trễ do cache. Đây là chính sách **revocation**, không phải expiration tự nhiên.

### Tình huống G: token còn hạn nhưng sai audience

BFF gửi một token còn hạn dành cho Billing API đến Orders API. RS từ chối dù `exp` chưa qua. Thời hạn còn hiệu lực **không chứng minh token được dùng đúng tài nguyên**.

## 23. Bộ kiểm thử ranh giới expiration

Bộ kiểm thử nên sử dụng **fake clock** hoặc clock abstraction, không phụ thuộc `sleep` lâu và đồng hồ của máy test. Cần kiểm thử response và **không có side effect nghiệp vụ**.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Opaque token chưa hết hạn, AS trả `active:true` | RS kiểm tra tiếp aud/scope/ACL |
| 2 | Opaque token đúng mốc hết hạn, AS trả `active:false` | Từ chối 401 |
| 3 | Token hết hạn 1 giây, AS trả `active:false` | Từ chối |
| 4 | Token hết hạn nhiều giờ, record vẫn tồn tại DB | Không chấp nhận |
| 5 | Token không tồn tại, AS lookup thành công | `active:false`, RS từ chối |
| 6 | Token revoked trước `exp` | Từ chối sau khi trạng thái thu hồi được xác minh |
| 7 | `now = exp - 1`, không leeway | Điều kiện thời gian còn đạt |
| 8 | `now = exp`, không leeway | **Expired** |
| 9 | `now = exp + 1`, không leeway | **Expired** |
| 10 | `exp` dạng giây, RS dùng Date.now milliseconds trực tiếp | Test bắt lỗi đơn vị |
| 11 | `exp` là chuỗi `"1924992000"` trong hợp đồng yêu cầu number | Từ chối schema sai, không tự ép kiểu |
| 12 | `exp` là `null`/không hợp lệ | Không dùng làm bằng chứng thời hạn |
| 13 | AS trả `active:true` không có `exp`, hợp đồng cho phép | Dùng `active` theo hợp đồng và cache bảo thủ |
| 14 | AS trả `active:true` không có `exp`, hợp đồng bắt buộc deadline | Không cấp quyền |
| 15 | AS trả `active:"true"` | Không cấp quyền do sai kiểu |
| 16 | AS trả `active:false` với một `exp` ở tương lai | Từ chối do inactive; không dùng exp để vượt |
| 17 | Cache `active:true` TTL 60 giây nhưng token chỉ còn 5 giây | TTL bị cắt theo expiration |
| 18 | Cache dương còn key sau `exp` do eviction trễ | RS vẫn kiểm tra deadline và từ chối |
| 19 | Cache dương hết hạn, AS timeout | Fail closed, không dùng stale mặc định |
| 20 | Cache dương còn hạn, AS hiện lỗi | Chỉ dùng trong TTL/chính sách và kiểm tra policy |
| 21 | Cache âm `active:false` có TTL giới hạn | Không giữ âm vô hạn nếu hệ thống có race phát hành |
| 22 | AS 5xx nhưng RS ghi negative cache như expired | Test phát hiện phân loại sai |
| 23 | AS introspection trả 401 do credential RS sai | Không kết luận token client hết hạn |
| 24 | AS DB timeout trong lookup | Không trả `active:true` hoặc `active:false` như đã xác minh |
| 25 | AS/RS lệch đồng hồ vài giây | Tuân thủ leeway nhỏ/hợp đồng, có cảnh báo drift |
| 26 | Leeway lớn bất thường | Cấu hình bị chặn hoặc cảnh báo |
| 27 | AS đã trả `active:false`, RS cố dùng leeway | **Không** cho phép |
| 28 | `nbf` ở tương lai và `exp` chưa qua | Từ chối token chưa có hiệu lực |
| 29 | `iat > exp` trong metadata bắt buộc | Không chấp nhận dữ liệu thời gian mâu thuẫn |
| 30 | Token active, còn hạn, sai issuer | RS từ chối |
| 31 | Token active, còn hạn, sai audience | RS từ chối |
| 32 | Token active, còn hạn, thiếu scope | RS từ chối theo scope |
| 33 | Token active, đủ scope, không có quyền trên order | RS từ chối ACL |
| 34 | Browser/BFF session còn hạn nhưng access token đã expired | BFF refresh hợp lệ hoặc dừng; RS không chấp nhận T cũ |
| 35 | Refresh token còn hạn, grant hợp lệ | AS có thể cấp T2; token T1 không được gia hạn |
| 36 | Refresh token hết hạn/bị revoke | AS từ chối; không tự tái sử dụng T1 |
| 37 | Client lặp vô hạn cùng token sau 401 | Client có retry/reauth policy giới hạn |
| 38 | Request bắt đầu trước exp, commit sau exp | Xử lý theo chính sách transaction đã định nghĩa |
| 39 | Request mới bắt đầu sau exp | Từ chối |
| 40 | WebSocket/stream sống qua expiration | Reauth/cắt kết nối theo policy đã định nghĩa |
| 41 | AS replication lag làm vùng B trả active cũ | Phát hiện/đo consistency và revocation SLO |
| 42 | Cache introspection dùng nhầm issuer/tenant | Không dùng kết quả chéo ngữ cảnh |
| 43 | Token hết hạn bị gửi trong `Authorization`, log verbose | Redaction, không lộ raw token |
| 44 | BFF dùng `expires_in` client-side để gắn quyền RS | RS không chấp nhận quyền từ metadata client chưa xác minh |
| 45 | Token có `exp` bằng 0 | Đã hết hạn, không bao giờ cấp quyền |
| 46 | Timestamp chứa timezone mơ hồ | Parser/schema từ chối hoặc chuyển đổi có quy tắc |
| 47 | AS outage và cache stale nhưng token đã quá `exp` | Không cấp quyền |
| 48 | Một access token có sender constraint nhưng thiếu proof | Từ chối dù token chưa hết hạn |

**Kiểm tra âm tính bắt buộc:** Với các case token expired, xác minh handler nghiệp vụ **không được gọi**, không đọc dữ liệu nhạy cảm và không commit thay đổi dù hệ thống trả 401 thành công.

### Given–When–Then mẫu

```text
Given:
  Orders API requires orders:read
  Token T was issued by the trusted AS
  Trusted exp for T is 1924992000
  RS uses a fake clock with now=1924992000
  No positive cache entry may bypass the expiration check

When:
  Client calls GET /orders/42 using Bearer T

Then:
  Resource Server rejects T as expired
  HTTP response is 401 with Bearer invalid_token challenge
  Business handler is not invoked
  Order data is not returned
  Raw T is not written to logs
```

## 24. Quy trình xử lý sự cố: “Tại sao token vẫn được chấp nhận sau hạn?”

Khi phát hiện token bị dùng sau deadline, ưu tiên xác định **bằng chứng thời gian và nguồn chấp nhận**:

1. **Kiểm tra loại token:** Opaque hay JWT? AS có trả `exp` trong introspection không?
2. **Xác định mốc thực tế:** `expires_at`/`exp` theo AS là giây UTC hay mili-giây?
3. **Đối chiếu đồng hồ:** AS, RS, gateway, DB có drift, sai timezone hoặc NTP lỗi?
4. **Kiểm tra code RS:** `now >= exp` đã được thực hiện tại từng request chưa?
5. **Kiểm tra cache:** TTL có bị cắt theo `exp` không? Có stale-on-error hoặc cache key nhầm ngữ cảnh không?
6. **Kiểm tra nhiều vùng:** AS nào trả `active:true`, có replica stale hoặc policy lifetime khác?
7. **Kiểm tra job dài/stream:** Quyền đã được chấp nhận trước mốc và công việc tiếp tục theo policy hay request mới thực sự vượt hạn?
8. **Kiểm tra fallback:** Có nhánh khi introspection timeout mà tự return active/allow không?
9. **Kiểm tra BFF:** Session/access token có bị nhầm? Có gửi token cũ sau refresh không?
10. **Kiểm tra bằng chứng kiểm toán:** request ID, AS/RS timestamp, token fingerprint và log redacted; tránh tải token raw vào công cụ điều tra chung.

### Hướng khắc phục theo lớp

| Lỗi xác định | Khắc phục |
|---|---|
| Dùng milliseconds so với seconds | Chuẩn hóa NumericDate/epoch seconds, thêm unit test |
| Cache dương vượt `exp` | Sửa tính TTL và kiểm tra `exp` ở authorize |
| Không kiểm tra `exp` ở RS khi hợp đồng yêu cầu | Bổ sung validation sau introspection tin cậy |
| AS không kiểm tra expiration trước `active:true` | Sửa logic introspection tại nguồn |
| Clock drift lớn | Sửa đồng bộ thời gian, cảnh báo drift |
| Stale AS replica hoặc token store không nhất quán | Cải thiện consistency/replication và failover policy |
| Leeway quá lớn | Thu hẹp policy và review threat model |
| BFF refresh race sử dụng token cũ | Single-flight, cập nhật token atomically, retry có giới hạn |
| Fail-open khi AS timeout | Fail closed, phân loại dependency error |
| Quy trình stream không có lifetime policy | Thiết kế reauth/lease/cắt stream định kỳ |

## 25. Checklist triển khai từ chối token hết hạn

- [ ] AS định nghĩa lifetime access token theo grant, client, resource, độ nhạy cảm và chính sách.
- [ ] AS đánh giá expiration khi introspect; record còn trong DB sau hạn **không được coi active**.
- [ ] RS chỉ tin token state từ AS/nguồn đã xác minh, không suy từ chuỗi opaque token.
- [ ] RS chặn Bearer thiếu/rỗng/sai cú pháp trước khi introspection hoặc handler nghiệp vụ.
- [ ] `active` được đọc đúng boolean; `active:false` làm từ chối token.
- [ ] Khi hợp đồng có `exp`, RS dùng **đúng đơn vị Unix seconds** và từ chối ở/sau deadline.
- [ ] `expires_in` phía client không bị dùng làm bằng chứng cuối cùng tại RS.
- [ ] Có chính sách rõ cho response `active:true` thiếu `exp`; không tự gán hiệu lực vô hạn.
- [ ] Đồng hồ AS/RS được đồng bộ và đo drift; leeway nếu có là **nhỏ, hữu hạn**.
- [ ] Leeway không ghi đè kết quả AS đã xác minh inactive/revoked.
- [ ] Cache introspection dương có TTL ngắn theo policy, không vượt `exp` tin cậy.
- [ ] RS không phụ thuộc riêng vào eviction cache để kiểm tra token expiration.
- [ ] Cache key tách issuer/AS, tenant, RS identity và audience/context.
- [ ] Lỗi AS 5xx/timeout/401 từ introspection không bị ghi như kết luận token hết hạn.
- [ ] Khi không có cache còn hạn và AS không xác minh được, RS **không cấp quyền**.
- [ ] Token hết hạn thường trả **401 `invalid_token`** theo RFC 6750; token active thiếu scope có thể trả 403.
- [ ] Response không tiết lộ raw token, `sub` không cần thiết hoặc credential introspection.
- [ ] RS vẫn kiểm tra issuer, tenant, audience, scope và ACL dù token chưa hết hạn.
- [ ] BFF/client refresh token **trước khi** gửi API request nếu cần, theo grant hợp lệ.
- [ ] RS không tự dùng refresh token của client để gia hạn access token.
- [ ] Refresh token có lifetime, client binding, rotation/revocation policy riêng.
- [ ] Session/cookie lifetime và token lifetime được quản lý riêng.
- [ ] Có chính sách request dài/WebSocket/stream vượt expiration.
- [ ] Có fake-clock tests tại `exp-1`, `exp` và `exp+1`, clock drift và conversion giây/ms.
- [ ] Có test cache gần hết hạn, AS outage, multi-region replica lag và fail-closed.
- [ ] Metrics phân biệt verified inactive, verified expired, revoked, unknown, insufficient_scope và AS lỗi.

## 26. Câu hỏi tự kiểm tra

**1. Khi nào một token có `exp=1000` phải bị từ chối nếu không áp dụng leeway?**

**Đáp án:** Ở `now=1000` hoặc bất kỳ lúc nào sau đó. So sánh đúng là `now >= exp`.

**2. Opaque token có `active:false` trong introspection có chắc chắn là đã hết hạn không?**

**Đáp án:** Không. Token có thể bị thu hồi, không tồn tại hoặc không được phép introspect. RS phải từ chối nhưng không tự khẳng định nguyên nhân nếu AS không cung cấp bằng chứng đó.

**3. Client nhận `expires_in=600`. Có được gửi trường `X-Expires-In: 600` tới RS để chứng minh token còn hạn không?**

**Đáp án:** Không. Đây không phải bằng chứng do RS xác minh; client có thể sửa trường. RS cần trạng thái từ AS hoặc metadata/chữ ký tin cậy.

**4. AS trả `active:true` nhưng không có `exp`. RS có bắt buộc từ chối mọi token như vậy không?**

**Đáp án:** Không trong mọi kiến trúc, vì `exp` là trường tùy chọn trong RFC 7662. Nhưng RS phải có hợp đồng AS bảo đảm `active` đã đánh giá expiration và cache phù hợp; nếu yêu cầu deadline cụ thể mà thiếu dữ liệu, phải không cấp quyền.

**5. RS cache token T 30 giây, nhưng T chỉ còn 3 giây trước deadline. Cache có thể sống đủ 30 giây không?**

**Đáp án:** Không nếu cache đó dùng để cấp quyền sau expiration. Cắt TTL theo `exp` đáng tin cậy và safety margin, kiểm tra deadline cả khi lấy từ cache.

**6. AS không kết nối được, RS không có cache còn hạn. Có nên trả 401 `invalid_token` và bảo người dùng đăng nhập lại không?**

**Đáp án:** Không mặc định. RS chưa biết token có hết hạn hay không. Phải không cấp quyền nhưng phân loại lỗi xác minh/phụ thuộc, có thể trả 503.

**7. Access token đã hết hạn nhưng refresh token vẫn còn hợp lệ. Ai chịu trách nhiệm xin access token mới?**

**Đáp án:** OAuth client/BFF theo grant và phương thức xác thực phù hợp. RS không tự gia hạn access token từ refresh token của client.

**8. Một JWT đã xác minh chữ ký đúng nhưng `exp` ở quá khứ. Có được chấp nhận không?**

**Đáp án:** Không. Chữ ký đúng không làm một JWT hết hạn còn hợp lệ. RS phải kiểm tra `exp` theo profile và chính sách thời gian.

**9. Token được xác minh lúc 10:09:59.9, thao tác hoàn tất lúc 10:10:02, `exp=10:10:00`. Đây có luôn là lỗi OAuth không?**

**Đáp án:** Không thể kết luận máy móc. Cần chính sách về thời điểm authorization được xem là hợp lệ, loại thao tác, checkpoint/revalidation với job dài. Nhưng **request mới được nhận khi token đã hết hạn** phải bị từ chối.

**10. Tại sao có thể từ chối một token trước `exp`?**

**Đáp án:** Vì token có thể bị AS thu hồi, sai audience/issuer, thiếu scope, chưa đến `nbf` hoặc principal không có quyền tài nguyên. Expiration là một điều kiện trong nhiều điều kiện xác minh và ủy quyền.

## Ghi nhớ

**Từ chối token hết hạn là một quyết định bảo mật bắt buộc, độc lập với việc client còn giữ chuỗi token hay bản ghi còn nằm trong database.** Với opaque access token, **Authorization Server** đánh giá hiệu lực khi introspection; **Resource Server** chỉ dùng kết quả đã xác minh, kiểm tra `exp` nếu có theo hợp đồng, cùng issuer, audience, scope và quyền nghiệp vụ. Một token đến đúng hoặc sau deadline **không được dùng để cấp quyền truy cập mới**, trừ xử lý clock skew nhỏ có quy tắc rõ và không vượt kết luận inactive từ nguồn có thẩm quyền.

**Cache không được kéo dài lifetime**, `expires_in` chỉ hỗ trợ client lập lịch sử dụng, refresh token phải đi qua AS và không làm token cũ sống lại. Khi introspection lỗi, **không tự gọi token expired hoặc tự chấp nhận**: fail closed, phân biệt lỗi phụ thuộc với `active:false` và HTTP 401 `invalid_token`. Thiết kế tốt cần đồng hồ đồng bộ, TTL đúng `exp`, kiểm thử tại ranh giới, xử lý request dài và giám sát expiration/revocation riêng biệt.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
