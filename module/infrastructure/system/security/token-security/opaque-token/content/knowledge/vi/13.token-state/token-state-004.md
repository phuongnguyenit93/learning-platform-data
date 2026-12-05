# Trạng thái unknown của access token: khi hệ thống chưa thể kết luận hiệu lực

Trong một hệ thống OAuth 2.0, việc kiểm tra access token không phải lúc nào cũng trả được kết quả dứt khoát. Resource Server (RS) có thể nhận opaque access token nhưng **không liên hệ được Authorization Server (AS)** để introspect; AS có thể bị lỗi khi đọc kho trạng thái; response có thể sai schema; hoặc hệ thống chưa biết token thuộc một issuer được phép nào. Trong các tình huống như vậy, trạng thái xác minh tại RS là **unknown** (*chưa xác định được*).

Chủ đề **Trạng thái unknown** thuộc chương **Token state** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Bài giải thích ranh giới giữa *token đã được xác minh là hoạt động*, *token đã được xác minh là không hoạt động* và *không có đủ bằng chứng để kết luận*. Trên nền tảng đó, bài trình bày cách xử lý introspection RFC 7662, `scope`, `audience`, thời hạn, thu hồi, caching và khả năng chịu lỗi để **không biến sự cố xác minh thành lỗ hổng cấp quyền**.

> **Điểm cốt lõi:** `unknown` **không phải một giá trị tiêu chuẩn của trường `active` trong RFC 7662**. Đây là **trạng thái nội bộ của quá trình xác minh** khi RS (hoặc tầng xác minh) chưa có kết luận đáng tin cậy. Với tài nguyên được bảo vệ, `unknown` phải **không cấp quyền**; nhưng cũng **không nên bị ghi nhận nhầm là token đã bị thu hồi**.

## 1. Phân biệt trạng thái token và kết quả xác minh token

Ta cần trả lời **hai câu hỏi khác nhau**:

1. **Trạng thái thực của token tại nguồn có thẩm quyền là gì?** Ví dụ: token đã được phát hành, chưa hết hạn và chưa bị thu hồi; token đã hết hạn; token đã bị thu hồi.
2. **Hệ thống đang xử lý request có đủ bằng chứng để biết trạng thái đó không?** Ví dụ: RS nhận response introspection đáng tin cậy, hay chỉ nhận lỗi timeout?

Nếu AS vừa đánh dấu token bị thu hồi, đó là một trạng thái thực của token. Nhưng nếu RS không kết nối được AS và chưa có cache còn hạn, RS **chưa biết** lệnh thu hồi đã xảy ra hay chưa. `unknown` mô tả **mức độ biết của RS**, không chứng minh token mới được tạo ra với một trạng thái đặc biệt có tên “unknown”.

### Mô hình ba kết quả xác minh

Một hệ thống có thể định nghĩa ba kết quả nội bộ:

| Kết quả nội bộ | Ý nghĩa | Quyền truy cập tài nguyên bảo vệ |
|---|---|---|
| **`VERIFIED_ACTIVE`** | Có bằng chứng đáng tin cậy token đang hoạt động trong ngữ cảnh kiểm tra | **Chưa cấp quyền ngay**; tiếp tục kiểm tra audience, scope, thời hạn, quyền dữ liệu |
| **`VERIFIED_INACTIVE`** | Nguồn có thẩm quyền xác nhận token không hoạt động trong ngữ cảnh kiểm tra, hoặc có điều kiện loại trừ đáng tin cậy | **Từ chối token** |
| **`UNKNOWN` / `INDETERMINATE`** | Không thể đưa ra kết luận do thiếu thông tin hoặc lỗi kiểm tra | **Không cấp quyền**; xử lý là lỗi xác minh/phụ thuộc khi phù hợp |

Tên enum do ứng dụng tự đặt; **OAuth 2.0 không bắt buộc dùng ba nhãn này**. Chúng giúp lập trình tránh nhầm trường hợp mất kết nối AS với kết quả token đã bị thu hồi.

Ví dụ với token `T`:

```text
AS: Token T còn hiệu lực
RS: Gọi introspection -> timeout
RS: Không thể kết luận về T -> UNKNOWN

AS: Token T đã bị thu hồi
RS: Gọi introspection -> {"active": false}
RS: Đã có kết luận đáng tin cậy -> VERIFIED_INACTIVE

AS: Token T còn hiệu lực
RS: Gọi introspection -> {"active": true, ...}
RS: Đã xác minh trạng thái hoạt động -> VERIFIED_ACTIVE
RS: Vẫn phải kiểm tra audience, scope và quyền nghiệp vụ
```

**Không có đáp án “mặc định true” khi không biết.** Đó là điểm khác biệt giữa thiết kế xác minh an toàn và mã nguồn có thể bị bypass bởi sự cố mạng.

## 2. RFC 7662 thực sự định nghĩa những gì?

Với opaque access token, RS thường gọi **OAuth 2.0 Token Introspection** theo RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_H6rWn8A2...&token_type_hint=access_token
```

AS phải xác thực và cấp quyền cho bên hỏi theo hợp đồng. Response thành công chứa `active` kiểu **boolean**, chẳng hạn:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "web-portal",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Hoặc, đối với token không được AS coi là hoạt động trong ngữ cảnh đánh giá:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**RFC 7662 không chuẩn hóa các response sau làm trạng thái token:**

```json
{"active": "unknown"}
```

```json
{"active": null}
```

```json
{"status": "unknown"}
```

Nếu một AS tự định nghĩa extension trả dữ liệu như thế, RS cần một hợp đồng riêng và **không được coi đó là response chuẩn xác nhận token hoạt động**. Trong hợp đồng RFC 7662 thông thường, response thiếu `active` hoặc trả `active` sai kiểu phải được xem là **lỗi giao thức/xác minh**, dẫn đến kết quả nội bộ `UNKNOWN` và **không cấp quyền**.

### `active: false` không giống `unknown`

`active: false` là **kết luận từ AS** sau khi endpoint đã xử lý một yêu cầu hợp lệ. Nó có thể ứng với token không tồn tại, đã hết hạn, bị thu hồi hoặc nằm ngoài quyền kiểm tra của caller. AS không có nghĩa vụ công bố lý do chi tiết.

`unknown` phát sinh khi **không nhận được kết luận đáng tin cậy**, ví dụ timeout, lỗi xác thực introspection, response hỏng hoặc thiếu nguồn trạng thái để AS xác minh. Không thể suy ra một trong các tình huống trên token đang thực sự hoạt động hay không.

| Quan sát tại RS | Kết quả xác minh nội bộ | Lý do |
|---|---|---|
| HTTP 200 + `{"active": true}` hợp lệ | `VERIFIED_ACTIVE` về **trạng thái**, chưa phải quyết định quyền | Có phản hồi đáng tin cậy, phải kiểm tra metadata tiếp |
| HTTP 200 + `{"active": false}` | `VERIFIED_INACTIVE` | AS đã kết luận không hoạt động trong ngữ cảnh kiểm tra |
| HTTP 200 + `{"active": "unknown"}` | `UNKNOWN` | Sai kiểu dữ liệu theo RFC |
| HTTP 200 + body trống hoặc JSON lỗi | `UNKNOWN` | Không có response xác minh hợp lệ |
| HTTP 401 từ introspection | `UNKNOWN` đối với token; lỗi xác thực RS–AS | Token có thể vẫn hoạt động nhưng RS chưa biết |
| HTTP 403 từ introspection | `UNKNOWN` đối với token; lỗi quyền caller | Cần sửa quyền/cấu hình RS |
| HTTP 429 từ introspection (nếu AS dùng) | `UNKNOWN` | Bị giới hạn truy vấn, chưa có trạng thái token |
| HTTP 5xx hoặc timeout | `UNKNOWN` | Lỗi phụ thuộc mạng/AS/kho trạng thái |
| AS trả `active: true` nhưng thiếu `aud` mà API bắt buộc | **Không đủ bằng chứng cấp quyền** | Đừng coi active đồng nghĩa đúng audience |

Trường hợp cuối cần phân biệt **trạng thái token** với **quyết định ủy quyền**: token có thể đã được AS xác nhận hoạt động, nhưng RS vẫn chưa có đủ thông tin để cho phép dùng token trên API cụ thể. Hệ thống có thể báo `INSUFFICIENT_VERIFICATION_DATA` nội bộ, hoặc dùng `UNKNOWN` ở cấp quyết định xác thực theo thiết kế, **nhưng không được chuyển thành được phép truy cập**.

## 3. Unknown xuất hiện ở đâu trong vòng đời opaque token?

Một opaque access token thường là **token tham chiếu**: AS liên kết token handle với metadata và trạng thái trong kho dữ liệu. Khi RS cần xác minh, nó gọi introspection endpoint hoặc dùng cache còn hiệu lực.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant I as AS Introspection
    participant S as Token Store
    C->>R: GET /orders + Bearer opaque token
    R->>R: Tìm cache introspection còn hạn
    alt Có cache hợp lệ
        R->>R: Dùng metadata đã xác minh
    else Cache miss
        R->>I: POST /introspect + xác thực RS
        I->>S: Tra cứu trạng thái token
        alt Kho trả trạng thái hợp lệ
            S-->>I: Metadata/token state
            I-->>R: active true/false
        else Kho timeout hoặc mất kết nối
            S--xI: Không có kết luận
            I-->>R: Lỗi dịch vụ/timeout
            R->>R: UNKNOWN, không cấp quyền
        end
    end
    R->>R: Nếu active hợp lệ, kiểm tra aud, scope, exp, ACL
    R-->>C: 200 / 401 / 403 / 503 theo kết quả
```

Những nguồn gây `UNKNOWN` phổ biến:

| Nhóm nguyên nhân | Ví dụ cụ thể | Hướng xử lý |
|---|---|---|
| **Mạng giữa RS và AS** | Timeout, DNS lỗi, không thiết lập được TLS | Không cấp quyền; giám sát phụ thuộc; retry có giới hạn |
| **AS không khả dụng** | Introspection trả HTTP 503/500 | Không tự coi token active; kích hoạt breaker và phục hồi AS |
| **Kho token lỗi** | Database không trả lời; read replica mất kết nối | AS trả lỗi phụ thuộc, không tự suy đoán `active: false` |
| **Xác thực RS–AS lỗi** | Client secret hết hạn, mTLS cert không hợp lệ | Không cấp quyền; khôi phục credentials hoặc cấu hình |
| **Hợp đồng response lỗi** | `active` sai kiểu, JSON bị cắt, thiếu field bắt buộc theo hợp đồng | Không chấp nhận; cảnh báo lỗi triển khai |
| **Không xác định AS tin cậy** | Token opaque đến nhưng RS không có issuer đáng tin cậy để gửi introspection | Từ chối yêu cầu; kiểm tra cấu hình/routing |
| **Không thể dùng cache** | Cache miss và AS mất kết nối; cache đã hết TTL | Không dùng cache quá hạn theo mặc định |
| **Chênh lệch trạng thái phân tán** | Các nút introspection trả kết quả khác nhau do replication lag | Điều tra tính nhất quán, hạn chế chấp nhận trạng thái cũ |

**Không phải mọi lỗi định tuyến hoặc cấu hình đều cần gắn nhãn unknown.** Ví dụ API **biết chắc** issuer của token không nằm trong allowlist, hoặc token thiếu `Authorization`, thì có căn cứ từ chối ngay mà không cần gọi AS. Unknown hữu ích khi **không thể xác định trạng thái**, không phải để gắn chung cho mọi yêu cầu bị từ chối.

### Không tìm thấy record khác với không truy cập được database

Đây là điểm rất quan trọng tại AS:

```text
lookup(token) -> NOT_FOUND_FROM_AUTHORITATIVE_STORE
    => có thể trả {"active": false}

lookup(token) -> DATABASE_TIMEOUT
    => lỗi dịch vụ; KHÔNG có bằng chứng token inactive

lookup(token) -> REPLICA_LAG_OR_UNCERTAIN_RESULT
    => cần chính sách nhất quán; không được kết luận active
       chỉ vì một replica thiếu dữ liệu
```

Nếu token vừa được phát hành nhưng replica chưa nhận bản ghi, việc trả `active: false` có thể gây **false negative**. Nếu token vừa bị thu hồi nhưng replica còn dữ liệu cũ, việc trả `active: true` có thể gây **false positive**. Kiến trúc phải định nghĩa nguồn đọc, mức nhất quán và SLO thu hồi; không giả định replication luôn tức thời.

## 4. Vì sao unknown phải fail closed?

**Fail closed** nghĩa là **không thực hiện hành động được bảo vệ khi không có bằng chứng xác minh còn hiệu lực**. Đây là nguyên tắc xử lý `UNKNOWN` cho API cần OAuth access token.

Giả sử RS có đoạn mã:

```text
try:
    info = introspect(token)
except Timeout:
    info = {"active": true}
allow_if_active(info)
```

Đây là lỗi bảo mật nghiêm trọng: **chỉ cần làm AS không trả lời**, một token không hợp lệ hoặc đã bị thu hồi có thể được chấp nhận.

Một cách xử lý phù hợp:

```text
try:
    info = introspect(token)
except Timeout:
    record_metric("introspection_timeout")
    return TEMPORARY_AUTHORIZATION_DEPENDENCY_ERROR

if info.active is not boolean true:
    deny_token()

# Chỉ tiếp tục khi info hợp lệ và còn đủ dữ liệu:
check_expected_issuer_and_tenant(info)
check_audience(info)
check_scope(info)
check_time_constraints(info)
check_resource_level_permissions(info)
```

Khi `UNKNOWN`, hệ thống nên **từ chối thực hiện nghiệp vụ**, nhưng không nhất thiết thông báo **“token đã hết hạn”** hay **“người dùng đăng xuất”**. Nếu lỗi chỉ là AS tạm thời không sẵn sàng, yêu cầu client đăng nhập lại liên tục sẽ không giải quyết nguyên nhân.

### Fail closed không đồng nghĩa luôn HTTP 401

| Bối cảnh | Mã API thường phù hợp | Giải thích |
|---|---|---|
| Client không gửi access token | **401 Unauthorized** | Không có credential để xác thực |
| AS trả `active: false` | **401 Unauthorized** với `invalid_token` khi phù hợp | Có kết luận token không hoạt động |
| Token còn hoạt động nhưng thiếu scope | **403 Forbidden** với `insufficient_scope` khi phù hợp | Đã xác minh nhưng không đủ quyền |
| Token còn hoạt động nhưng thiếu quyền trên bản ghi | **403 hoặc 404** tùy chính sách | Phân quyền nghiệp vụ, có thể cần che giấu sự tồn tại đối tượng |
| AS timeout/5xx, RS không có cache còn hạn | **503 Service Unavailable** hoặc lỗi phụ thuộc tương đương | Trạng thái token chưa biết; không phải bằng chứng token sai |
| RS credentials introspection bị lỗi | **503** hoặc lỗi dịch vụ nội bộ phù hợp, kèm cảnh báo | Lỗi cấu hình/tin cậy RS–AS, không kết luận được token |
| Introspection response sai schema | **502/503** hoặc lỗi phụ thuộc tương đương | Không có thông tin xác minh hợp lệ |

Mã HTTP cần phù hợp hợp đồng API và cách hệ thống ghi nhận sự cố. Ví dụ nếu endpoint bảo vệ yêu cầu Bearer token nhưng client không gửi header, phản hồi có thể là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

Nếu token hợp lệ nhưng AS/RS phát hiện thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Nếu AS timeout với cache miss:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_dependency_unavailable"}
```

**Không trả raw bearer token, secret introspection, metadata chủ thể hay thông tin hệ thống nội bộ** trong error body. Không trả `invalid_token` cho lỗi mạng nếu RS chưa có bằng chứng rằng token không hoạt động.

## 5. Unknown ảnh hưởng thế nào đến caching?

Cache introspection giảm số lượt RS phải hỏi AS, nhưng làm tăng nguy cơ dùng trạng thái cũ khi AS thu hồi token. Nó cũng thay đổi cách xử lý `UNKNOWN`.

Có ba tình huống:

1. **Có cache `active: true` còn hạn:** RS có thể dùng metadata đã xác minh theo chính sách cache và tiếp tục kiểm tra audience, scope, thời hạn, quyền nghiệp vụ. Không nhất thiết phải gọi AS lại.
2. **Không có cache hoặc cache đã hết hạn:** RS phải introspect. Nếu AS lỗi, trạng thái xác minh là `UNKNOWN` và **không cấp quyền**.
3. **Có cache đã hết hạn:** metadata stale **không tự trở thành bằng chứng hợp lệ**. Chỉ được sử dụng khi có chính sách *stale-on-error* đặc biệt đã được đánh giá, giới hạn rõ và không vi phạm `exp`.

```mermaid
flowchart TD
    A["RS nhận opaque access token"] --> B{"Cache introspection còn hợp lệ?"}
    B -- Có --> C["Dùng metadata đã xác minh"]
    B -- Không --> D["Gọi AS introspection"]
    D --> E{"Nhận kết quả nào?"}
    E -- "active: true + schema hợp lệ" --> C
    E -- "active: false" --> F["VERIFIED_INACTIVE: từ chối token"]
    E -- "timeout/5xx/schema sai" --> G["UNKNOWN"]
    G --> H["Fail closed; không chạy nghiệp vụ"]
    C --> I["Kiểm tra issuer, audience, scope, exp, ACL"]
    I --> J["Cho phép hoặc từ chối theo chính sách"]
```

### Tuyệt đối không cache lỗi như một trạng thái token

Các mục **không tương đương**:

```text
{"active": false}   # Kết luận token không hoạt động từ AS
HTTP 503            # AS không trả được trạng thái
NETWORK_TIMEOUT     # Không có response
INVALID_JSON        # Không có response hợp lệ
```

Nếu RS ghi lỗi 503 thành một cache entry kiểu `active:false`, hệ thống có thể **từ chối hàng loạt token đang hợp lệ** sau khi AS đã phục hồi. Đó là lỗi availability và làm sai số liệu thu hồi.

Ngược lại, nếu RS cache một response `active:true` vô hạn và dùng nó khi AS lỗi, hệ thống có thể **cho phép token đã hết hạn hoặc bị thu hồi**. Cả hai cách đều sai.

### TTL và giới hạn thời gian

Một công thức minh họa khi AS trả `exp` đáng tin cậy:

```text
effective_ttl = max(0, min(policy_max_ttl, exp - now - safety_margin))
```

`policy_max_ttl`, `now` và `safety_margin` phải thống nhất đơn vị (giây), có xử lý clock skew và độ trễ truyền tin. Nếu thiếu `exp`, không tự suy ra token vô hạn; dùng TTL bảo thủ hoặc không cache theo hợp đồng.

### Cache key phải biết ngữ cảnh

Khi AS hỗ trợ nhiều issuer, tenant, client introspection và audience, cache entry không thể dùng tùy tiện giữa các RS. Một cache key an toàn có thể mang các thành phần:

```text
key = HMAC(
    cache_key_secret,
    token_bytes || trusted_issuer || tenant || rs_identity || policy_context
)
```

Công thức minh họa cần **mã hóa các thành phần không gây nhập nhằng** (ví dụ có chiều dài/định dạng phân tách rõ). Không dùng raw bearer token làm metric label hoặc log. Việc cấu hình một fingerprint an toàn không tự thay thế phân quyền cache và không có nghĩa metadata được phép chia sẻ cho mọi RS.

### Cache dương và cache âm là hai quyết định

- **Cache dương** (`active:true`): có thể chấp nhận trạng thái đã xác minh trong TTL, nhưng kéo dài cửa sổ phát hiện thu hồi.
- **Cache âm** (`active:false`): đôi khi được cache rất ngắn để giảm tra cứu token rác; phải xem xét khả năng trạng thái phát hành mới chưa đồng bộ hoặc thông tin thay đổi.
- **Lỗi/unknown**: thông thường không được lưu thành kết quả trạng thái token; có thể có circuit breaker riêng để giảm tải AS, nhưng circuit breaker **không cấp quyền** và không biến unknown thành inactive.

## 6. Unknown và độ trễ phát hiện thu hồi

**Thu hồi token** và **nhận biết thu hồi tại RS** là hai sự kiện khác nhau.

Giả sử token `T` đang active:

```text
10:00:00  RS introspect T -> active: true
10:00:00  RS cache kết quả 30 giây
10:00:08  AS ghi T đã bị thu hồi
10:00:12  AS khu vực khác chưa đồng bộ hoàn toàn
10:00:20  RS nhận request, cache còn hạn -> có thể vẫn cho phép
10:00:30  Cache hết TTL
10:00:31  RS gọi AS -> timeout => UNKNOWN => không cấp quyền
10:00:40  RS gọi lại AS -> active: false => VERIFIED_INACTIVE
```

Tại 10:00:31, **trạng thái thực ở AS là revoked**, nhưng RS mới biết **unknown** do timeout. Nó vẫn phải từ chối request; không được tuyên bố đã nhận được bằng chứng `active:false`. Khi AS phục hồi và trả response hợp lệ, trạng thái xác minh mới chuyển sang `VERIFIED_INACTIVE`.

### Các mốc để đo chính xác

| Mốc | Ý nghĩa |
|---|---|
| `t_revoke_requested` | Nhận yêu cầu thu hồi |
| `t_revoke_committed` | Ghi quyết định thu hồi tại nguồn AS có thẩm quyền |
| `t_visible_to_introspection` | Các endpoint AS cần thiết nhìn thấy trạng thái mới |
| `t_cache_invalidated_or_expired` | Các RS ngừng tin trạng thái dương cũ |
| `t_rs_denies_access` | RS không còn cho phép request từ token |
| `t_rs_knows_inactive` | RS đã có bằng chứng mới `active:false`, khác với chỉ fail closed do unknown |

Nếu một RS từ chối request do timeout, `t_rs_denies_access` có thể đến sớm hơn `t_rs_knows_inactive`. Hai chỉ số khác nhau về ý nghĩa. Để công bố SLO thu hồi, cần định nghĩa đo **khả năng sử dụng token tại API** hoặc **tính lan truyền trạng thái** chứ không trộn cả hai.

### Độ trễ do replication và cache

Một ước lượng tư duy:

```text
delay_to_observe_revocation
  ~= AS_write_and_replication_delay
   + remaining_positive_cache_TTL_at_RS
   + next_revalidation_delay
```

Đây không phải cam kết cứng vì còn race, lỗi mạng, nhiều instance RS, biến động tải và invalidation. TTL 10 giây **không đảm bảo** mọi RS ngừng chấp nhận token trong 10 giây nếu AS đồng bộ chậm hoặc RS dùng stale.

## 7. Unknown không tự nói được điều gì về scope, audience và principal

Một token có thể được AS xác nhận hoạt động nhưng **thiếu các thuộc tính để cấp quyền** cho API hiện tại. Đây không giống một sự cố timeout, nhưng kết quả **vẫn là không đủ bằng chứng để cho phép**.

Giả sử Orders API yêu cầu:

- Issuer tin cậy: `https://auth.example.com`.
- Audience: `https://api.example.com/orders`.
- Scope: `orders:read`.
- Chủ thể/client được phép xem đơn hàng `ord-42` và thuộc đúng tenant.

AS trả:

```json
{"active": true}
```

Response này có thể hợp lệ theo RFC 7662, nhưng **không đủ thông tin** nếu không có hợp đồng bổ sung bảo đảm audience, scope và principal. RS không được tự tạo giá trị mặc định như `scope="*"` hoặc giả định một token active có thể dùng tại mọi RS.

### Phân loại theo từng tầng

| Tầng | Kết quả có thể có | Quyết định |
|---|---|---|
| **Transport/giao thức introspection** | Có response tin cậy / Không có response hợp lệ | Nếu không có: `UNKNOWN`, không cấp quyền |
| **Token state** | `active: true` / `active: false` | Nếu false: từ chối; nếu true: xét điều kiện tiếp |
| **Token applicability** | Issuer, audience, scope, thời gian đúng / sai / thiếu dữ liệu | Sai: từ chối; thiếu dữ liệu cần thiết: không cấp quyền |
| **Resource authorization** | Principal có quyền / không có quyền | Chỉ cấp quyền nếu chính sách tài nguyên cho phép |

Các tầng này tách biệt để tránh mã dạng:

```text
if introspection_response.active:
    allow_everything()
```

### Pseudocode quyết định an toàn

```text
verify_and_authorize(token, request):
    if token is missing or malformed:
        return DENY_MISSING_CREDENTIAL

    result = get_valid_cached_introspection(token, trusted_context)

    if result is missing:
        try:
            result = call_authenticated_introspection(token, trusted_context)
        except TransportOrProtocolFailure:
            return UNKNOWN_DEPENDENCY_FAILURE

    if result.active is not boolean true:
        return DENY_INACTIVE_TOKEN

    if not metadata_has_required_fields(result):
        return DENY_INSUFFICIENT_VERIFICATION_DATA

    if issuer_or_tenant_mismatch(result, request):
        return DENY_WRONG_TRUST_DOMAIN

    if audience_mismatch(result, expected_resource):
        return DENY_WRONG_AUDIENCE

    if token_time_constraints_fail(result):
        return DENY_TIME_CONSTRAINT

    if required_scope_not_granted(result, request):
        return DENY_INSUFFICIENT_SCOPE

    principal = derive_principal_from_trusted_metadata(result)
    if not business_policy_allows(principal, request.resource):
        return DENY_RESOURCE_POLICY

    return ALLOW
```

Mẫu này mang tính khái niệm. Trong implementation thật, cần **phân biệt `active:false` với response lỗi/thiếu `active`**, đối chiếu issuer và audience bằng dữ liệu đã được xác minh, xử lý thời gian/clock skew đúng và không làm lộ dữ liệu qua thông báo lỗi.

## 8. Unknown khi kiểm tra JWT khác opaque thế nào?

Opaque token và JWT access token có mô hình xác minh thường gặp khác nhau:

- **Opaque + introspection:** RS hỏi AS khi chưa có cache còn hiệu lực. Unknown thường xuất hiện khi introspection không khả dụng, response lỗi hoặc RS không đủ ngữ cảnh tin cậy.
- **JWT + xác minh cục bộ:** RS kiểm tra chữ ký, issuer, audience, thời gian và token profile. Nếu không có khóa xác minh phù hợp, dữ liệu JWKS không sẵn sàng hoặc cấu hình sai, RS cũng có thể **không đủ bằng chứng** để chấp nhận token; không được mặc định cho phép.

Không kết luận một JWT hợp lệ chỉ bằng cách giải mã payload. Không chấp nhận thuật toán không được phép, `kid` tùy ý hoặc JWKS URI do client tự cung cấp. Nếu đã có bằng chứng chắc chắn JWT sai chữ ký hoặc hết hạn, đó là **kết luận token không hợp lệ**, không phải unknown.

| Tình huống | Opaque + introspection | JWT xác minh cục bộ |
|---|---|---|
| Nguồn kiểm tra tạm thời không sẵn sàng | AS timeout có thể gây `UNKNOWN` | Không lấy được khóa/chính sách bắt buộc có thể gây `UNKNOWN` ở tầng xác minh |
| Token có bằng chứng hết hạn | AS trả `active:false`; hoặc ràng buộc thời gian đáng tin cậy | RS có thể từ chối trực tiếp bằng `exp` đã xác minh |
| Thu hồi trước hạn | AS có thể trả `active:false` khi RS kiểm tra lại | Xác minh chữ ký không tự biết thu hồi; cần trạng thái bổ sung |
| Hành vi khi chưa xác minh được | Không cấp quyền | Không cấp quyền |
| Scope/audience/ACL | RS vẫn kiểm tra | RS vẫn kiểm tra |

Introspection **không chỉ dành cho opaque token**: JWT access token cũng có thể introspect nếu hệ thống thiết kế vậy. Khi thêm kiểm tra thu hồi trực tuyến cho JWT, đường xác minh có thể mang các rủi ro unavailable/unknown tương tự opaque.

## 9. Thiết kế khả năng chịu lỗi mà không biến unknown thành allow

Để giảm số request rơi vào `UNKNOWN`, không nên chỉ sửa một dòng `if error then allow`. Cần cải thiện **phụ thuộc xác minh** và khả năng vận hành.

### Giải pháp tại Resource Server

1. **Timeout có ngân sách:** không chờ introspection lâu vô hạn; đặt timeout phù hợp với p95/p99 API.
2. **Retry có giới hạn và backoff:** chỉ retry lỗi có khả năng tạm thời, không retry bão hoặc lặp vô hạn.
3. **Circuit breaker:** khi AS suy giảm, chặn bớt yêu cầu kết nối mới và trả lỗi nhanh; breaker **không xác nhận token**.
4. **Connection pooling:** giảm overhead thiết lập TLS/kết nối cho mỗi introspection.
5. **Cache còn hạn:** giảm phụ thuộc AS với token được dùng lặp lại; TTL theo yêu cầu thu hồi.
6. **Single-flight với cache key theo ngữ cảnh:** gộp các introspection đồng thời cho cùng token nếu đảm bảo không lẫn issuer/tenant/RS.
7. **Rate limiting:** chặn token rác làm bão introspection, bảo vệ AS và RS.
8. **Giám sát:** phân loại timeout, lỗi DNS/TLS, 401/403 từ AS, 5xx, schema mismatch, cache miss và tần suất unknown.

### Giải pháp tại Authorization Server

1. **Nhiều instance introspection** và cân bằng tải/health check có quy trình failover.
2. **Kho trạng thái có độ bền và consistency phù hợp** cho cấp, thu hồi và đọc token.
3. **Phân tách lỗi token và lỗi storage:** không trả `active:false` trên một lần lookup bị timeout.
4. **Quản lý client credentials và mTLS certificate** để tránh hàng loạt RS bị khóa ngoài khi credential hết hạn.
5. **Tối thiểu hóa metadata trong response** và kiểm tra quyền của từng caller introspection.
6. **Kiểm soát tải database**, cache nóng phía AS nếu có, giám sát replication lag và thời gian phát hiện thu hồi.
7. **Diễn tập sự cố** cho mất vùng, rollback schema, rotation khóa, hết kết nối, token vừa cấp chưa đồng bộ.

### Giới hạn của “stale-while-error”

Đôi khi đội vận hành muốn trả dữ liệu dựa trên cache cũ khi AS bị lỗi. Điều này không thể được xem là một tối ưu vô hại. Token có thể bị thu hồi trong lúc cache còn stale; request nhạy cảm có thể bị thực hiện trái phép.

Nếu một tổ chức **có chủ đích** chấp nhận stale cache, cần xác định rõ loại endpoint, giới hạn stale, không bao giờ vượt `exp` đáng tin cậy, auditing, phương án giảm thiểu và người phê duyệt rủi ro. Với API thay đổi dữ liệu nhạy cảm, **fail closed** thường là lựa chọn an toàn hơn. Cần tuân thủ HTTP caching directives và hợp đồng introspection thực tế; không âm thầm bỏ qua `Cache-Control: no-store`.

## 10. Ví dụ thiết kế cho Orders API

Giả sử hệ thống có:

- AS: `https://auth.example.com`.
- Orders API: `https://api.example.com/orders`.
- Scope cần cho `GET /orders/{id}`: `orders:read`.
- Opaque access token sống tối đa 10 phút.
- Cache introspection dương tại RS tối đa 15 giây, không vượt `exp`.
- Khi AS lỗi và cache miss: không cấp quyền, trả lỗi dịch vụ tạm thời.

### Tình huống A: token hợp lệ

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_v9F1Qm6...
```

AS trả:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "web-app",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

RS kiểm tra issuer, audience, scope, thời hạn và quyền của `user-123` trên `ord-42`. Chỉ khi các điều kiện đều đạt mới cấp quyền.

### Tình huống B: AS đã xác nhận token không hoạt động

AS trả:

```json
{"active": false}
```

RS từ chối token. Đây là `VERIFIED_INACTIVE`, không phải unknown.

### Tình huống C: AS timeout

RS gọi introspection, nhận lỗi timeout; không có cache còn hạn. **Kết luận nội bộ: `UNKNOWN`.** RS không được truy xuất đơn hàng và có thể trả `503 Service Unavailable`. Ghi metric lỗi introspection, không tuyên bố token bị thu hồi.

### Tình huống D: cache còn hạn khi AS lỗi

RS có kết quả `active:true` vẫn còn trong TTL và token chưa vượt `exp`. Theo chính sách đã xác lập, RS có thể dùng kết quả cache **trong thời gian còn hiệu lực**, nhưng vẫn kiểm tra quyền nghiệp vụ. Nếu cache đã hết TTL, không tự gia hạn chỉ vì request trước đó từng thành công.

### Tình huống E: metadata không đủ

AS trả `{"active": true}`, không có `aud` hoặc `scope`, trong khi Orders API bắt buộc cả hai. Trạng thái token được AS đánh giá là hoạt động nhưng **RS không có bằng chứng đủ để cấp quyền**. RS phải từ chối/ghi lỗi hợp đồng; không tự mặc định `orders:read`.

### Tình huống F: trạng thái không nhất quán giữa vùng

AS khu vực A vừa thu hồi token, AS khu vực B chưa đồng bộ và vẫn trả `active:true`. RS có thể sai nếu tin kết quả cũ; vấn đề là **freshness/consistency** của AS, không phải một phản hồi `unknown` chuẩn. Cần giám sát replication và thiết kế cách xác minh thu hồi phù hợp SLO.

## 11. Tách trạng thái unknown khỏi lỗi quyền và lỗi client

Một hệ thống có thể tạo enum tổng hợp:

```text
REQUEST_OUTCOME:
  ALLOW
  DENY_MISSING_TOKEN
  DENY_MALFORMED_TOKEN
  DENY_VERIFIED_INACTIVE_TOKEN
  DENY_WRONG_AUDIENCE
  DENY_INSUFFICIENT_SCOPE
  DENY_RESOURCE_POLICY
  INDETERMINATE_INTROSPECTION_UNAVAILABLE
  INDETERMINATE_PROTOCOL_ERROR
  INDETERMINATE_INSUFFICIENT_METADATA
```

Tên cụ thể tùy sản phẩm. Điều quan trọng là **không gộp `INDETERMINATE` vào `ALLOW` hoặc `INVALID_TOKEN` một cách tùy tiện**. Phân loại giúp:

- **Client biết việc cần làm:** token hết hạn có thể dẫn đến refresh/reauth; AS lỗi thì cần retry theo chính sách, không làm người dùng đăng nhập lại vô hạn.
- **Ops thấy nguyên nhân:** tăng timeout khác tăng token bị thu hồi hoặc tăng request thiếu token.
- **Security audit có ý nghĩa:** unknown là lỗi xác minh; nó không chứng minh kẻ tấn công đã dùng token revoked hay người dùng có quyền.
- **SLO thu hồi chính xác:** phân biệt request bị chặn vì không xác minh được với việc RS đã nhận biết token inactive.

### Quan sát và metric tối thiểu

| Metric | Ý nghĩa |
|---|---|
| `introspection_request_total` | Số request RS gửi AS |
| `introspection_active_true_total` | Số phản hồi được xác minh active |
| `introspection_active_false_total` | Số phản hồi được xác minh inactive |
| `introspection_unknown_total` | Số lần không có kết luận đáng tin cậy |
| `introspection_unknown_by_reason` | Phân loại timeout, TLS, 5xx, 401/403 AS, schema, cache miss |
| `introspection_latency_p50_p95_p99` | Độ trễ ảnh hưởng tới API |
| `introspection_cache_hit_ratio` | Tỷ lệ dùng metadata cache còn hạn |
| `as_token_store_error_rate` | Lỗi nguồn trạng thái AS |
| `as_replication_lag` | Độ trễ đồng bộ giữa vùng/nút |
| `revocation_detection_delay` | Độ trễ RS ngừng chấp nhận token bị thu hồi |
| `authorization_denied_by_scope_audience` | Phân biệt sai phạm vi với lỗi xác minh |

Metric label không được chứa **raw bearer token**, client secret hoặc thông tin cá nhân không cần thiết. Nếu cần liên kết sự kiện across RS/AS, dùng correlation ID hay fingerprint/HMAC bảo mật, với kiểm soát truy cập và thời hạn lưu phù hợp.

## 12. Bộ kiểm thử cho trạng thái unknown

Bài kiểm thử cần tập trung vào **quyết định từ chối quyền** và **phân loại đúng lỗi**, không chỉ kiểm tra body trả về.

| # | Đầu vào / tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Token opaque hợp lệ; AS trả `active:true` và metadata đầy đủ | RS kiểm tra policy, cho phép nếu quyền phù hợp |
| 2 | Token bị thu hồi; AS trả `active:false` | Từ chối token với kết luận verified inactive |
| 3 | Token không tồn tại, AS tra cứu thành công | `active:false`; không gắn nhãn unknown |
| 4 | AS trả HTTP 500 | `UNKNOWN`, không cấp quyền |
| 5 | AS trả HTTP 503 | `UNKNOWN`, không cấp quyền |
| 6 | Introspection timeout | `UNKNOWN`, không cấp quyền |
| 7 | TLS handshake/kiểm tra chứng thư AS thất bại | `UNKNOWN`, không bỏ qua TLS |
| 8 | DNS hoặc kết nối AS không hoạt động | `UNKNOWN`, không cấp quyền |
| 9 | AS trả HTTP 401 do secret RS sai | `UNKNOWN` cho token, lỗi credential RS–AS riêng |
| 10 | AS trả HTTP 403 do caller thiếu quyền | `UNKNOWN` cho token, sửa quyền RS |
| 11 | AS trả HTTP 429 | `UNKNOWN`, retry/backoff có giới hạn |
| 12 | AS trả HTTP 200 với JSON lỗi | `UNKNOWN`, không chấp nhận |
| 13 | AS trả `{"active":"unknown"}` | `UNKNOWN` do schema sai, không xem là trạng thái OAuth chuẩn |
| 14 | AS trả `{"active":"true"}` | Không chấp nhận do `active` sai kiểu |
| 15 | AS trả `{"active":true}` thiếu audience bắt buộc | Không cấp quyền do thiếu bằng chứng |
| 16 | AS trả `active:true`, sai audience | Từ chối, không nhầm thành lỗi AS |
| 17 | AS trả `active:true`, thiếu scope | Từ chối vì scope không đủ |
| 18 | AS trả `active:true`, user không sở hữu tài nguyên | Từ chối theo ACL |
| 19 | Cache dương còn hạn, AS hiện lỗi | Theo cache policy, vẫn kiểm tra aud/scope/ACL |
| 20 | Cache dương đã hết hạn, AS timeout | Unknown; không dùng stale mặc định |
| 21 | Cache dương vượt `exp` | Không chấp nhận token |
| 22 | AS trả `active:false` sau khi từng cache dương, cache đã hết TTL | Từ chối token, không tự kéo dài cache |
| 23 | Kho AS timeout nhưng mã AS tự trả `active:false` | Phát hiện lỗi phân loại, không coi hạ tầng lỗi là kết luận thật |
| 24 | Hai AS instance có kết quả khác nhau sau thu hồi | Phát hiện replication/freshness và SLO không đạt |
| 25 | RS A introspect, RS B ở tenant khác dùng cache sai context | Không dùng chéo metadata hoặc quyền |
| 26 | AS phục hồi sau timeout | Request mới có thể xác minh lại; lỗi unknown không bị cache thành inactive |
| 27 | Nhiều request cùng cache miss | Single-flight/giới hạn tải, không bị bão introspection |
| 28 | Token rỗng hoặc thiếu | Từ chối trước introspection; không gắn nhãn unknown của AS |
| 29 | JWT sai chữ ký rõ ràng | Từ chối token, không hợp thức hóa vì fallback |
| 30 | JWT cần khóa xác minh nhưng nguồn khóa lỗi và không có khóa tin cậy sẵn có | Không cấp quyền; phân loại lỗi xác minh phù hợp |

Cần assertion rằng **handler nghiệp vụ không chạy**, không thay đổi dữ liệu và không xuất thông tin được bảo vệ khi kết quả cuối cùng là `UNKNOWN`.

### Kiểm thử sự cố theo chuỗi thời gian

Một test tích hợp có thể chạy:

```text
1. AS phát hành token T cho Orders API.
2. RS introspect T -> active:true, cache 10 giây.
3. AS thu hồi T.
4. Ngắt mạng RS-AS khi cache đã hết hạn.
5. Gọi Orders API với T:
     expected: không cấp quyền; outcome=UNKNOWN.
6. Khôi phục mạng.
7. Gọi lại Orders API với T:
     expected: AS trả active:false; outcome=VERIFIED_INACTIVE.
8. Đối chiếu metrics:
     unknown không bị tính thành invalid_token hoặc successful_access.
```

Test này chỉ chứng minh hành vi cho các điều kiện đã mô phỏng. Muốn SLO thu hồi thực tế cần đo thêm độ trễ AS replication, lỗi đồng thời, cache phân tán và mọi instance RS.

## 13. Các sai lầm dễ gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`unknown` là giá trị thứ ba của `active` theo RFC 7662.” | `active` là boolean; unknown là **trạng thái nội bộ** khi chưa có kết luận |
| “Không có kết quả thì token chắc chắn bị thu hồi.” | Timeout và 5xx không nói token thực sự hoạt động hay không |
| “Không có kết quả thì ưu tiên uptime và cho phép.” | Vi phạm fail closed, có thể mở bypass phân quyền |
| “Khi AS trả 401 thì access token người dùng invalid.” | HTTP 401 từ AS có thể do **credential introspection của RS** sai |
| “Cache cũ luôn tốt hơn trả lỗi.” | Stale cache có thể chứa trạng thái của token đã thu hồi hoặc hết hạn |
| “Có `active:true` thì đủ quyền.” | RS còn kiểm tra issuer, audience, scope, thời gian và quyền trên tài nguyên |
| “Không tìm thấy record nghĩa là database lỗi.” | Not-found có thẩm quyền khác timeout/truy vấn thất bại |
| “Không có dữ liệu audience thì token được dùng mọi nơi.” | Thiếu bằng chứng không được mặc định cấp quyền |
| “JWT sẽ không bao giờ gặp trạng thái không xác minh được.” | Khóa/chính sách xác minh có thể không sẵn; không được tin JWT chưa kiểm tra |
| “Unknown phải luôn trả HTTP 401 cho client.” | Lỗi phụ thuộc thường phù hợp hơn với 503; không gán nhầm `invalid_token` |
| “Một lần fail closed chứng minh AS đã thấy thu hồi.” | RS có thể từ chối chỉ vì unknown, chưa biết trạng thái token |
| “Opaque token tự động thu hồi tức thời.” | Cache, đồng bộ trạng thái và lỗi introspection tạo những giới hạn thực tế |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** AS trả HTTP 200 với `{"active": false}`. RS nên ghi nhận `UNKNOWN` hay `VERIFIED_INACTIVE`?

**Đáp án:** `VERIFIED_INACTIVE` trong ngữ cảnh introspection đáng tin cậy. Đây là response trạng thái hợp lệ theo RFC 7662, không phải lỗi xác minh.

**Câu 2.** RS gọi introspection và timeout, trong khi AS thực tế đã thu hồi token. RS có được tuyên bố đã xác minh token revoked không?

**Đáp án:** Không. RS **không biết** trạng thái thực, nên outcome là `UNKNOWN` và phải không cấp quyền. Nó chỉ có thể xác minh inactive khi có bằng chứng tin cậy hoặc ràng buộc loại trừ khác.

**Câu 3.** Nếu `active: true` nhưng AS không trả `aud` mà API bắt buộc audience, RS làm gì?

**Đáp án:** Không tự cho phép. Kết quả active là bước đầu, nhưng RS thiếu dữ liệu cần thiết để khẳng định token dành cho API đó. Phải có hợp đồng xác minh tương đương hoặc từ chối.

**Câu 4.** Khi AS 503, RS có cache `active:true` còn hạn thêm 8 giây. Có bắt buộc trả 503 cho request này không?

**Đáp án:** Không nhất thiết. Nếu chính sách cho phép sử dụng metadata cache **còn hiệu lực** và token chưa hết hạn, RS có thể dùng cache đó, tiếp tục kiểm tra scope/audience/ACL. Không tự kéo dài TTL.

**Câu 5.** RS từng cache `active:true` nhưng cache đã quá hạn 10 phút. AS hiện timeout. Có được dùng lại kết quả để bảo đảm uptime không?

**Đáp án:** Mặc định không. Dùng stale cần chính sách đặc biệt có giới hạn và đánh giá rủi ro rõ; không thể dùng vô hạn, nhất là trên endpoint nhạy cảm.

**Câu 6.** AS tra cứu kho chính trả not-found hợp lệ. Có được coi kết quả là unknown chỉ vì trước đây token từng tồn tại không?

**Đáp án:** Nếu đó là kết quả có thẩm quyền và nhất quán theo hợp đồng, AS có thể xác nhận token không hoạt động. Nếu kho đang lỗi hoặc có khả năng replica chưa đồng bộ, cần phân biệt trường hợp chưa có kết luận đáng tin cậy.

**Câu 7.** RS trả 503 khi AS timeout. Đây có phải quyết định “không cấp quyền” đúng fail closed không?

**Đáp án:** Có, nếu RS thực sự chặn truy cập vào tài nguyên. Mã 503 giúp phân biệt lỗi dịch vụ xác minh với token không hợp lệ, không tự chứng minh token revoked.

**Câu 8.** Một API chấp nhận JWT mà không có khóa public phù hợp để kiểm tra chữ ký. Có thể giải mã payload và chấp nhận `scope` không?

**Đáp án:** Không. Claim chưa xác minh không được tin; phải có khóa, thuật toán và chính sách xác minh hợp lệ. Nếu không thể kiểm tra, không cấp quyền.

## 15. Checklist thiết kế và vận hành

- [ ] Có phân biệt rõ **token state tại AS** với **verification outcome tại RS**.
- [ ] `UNKNOWN` được định nghĩa là tình huống thiếu bằng chứng tin cậy; không phải một giá trị `active` chuẩn RFC 7662.
- [ ] `active` được kiểm tra kiểu boolean; không ép `"true"` hoặc `"unknown"` thành quyết định cho phép.
- [ ] Tách HTTP 200 `active:false` khỏi timeout/5xx/401/403 do gọi introspection thất bại.
- [ ] Endpoint yêu cầu Bearer token chặn token thiếu/rỗng trước khi truy vấn AS và cache.
- [ ] Khi `UNKNOWN` và không có bằng chứng cache còn hạn, RS **không cấp quyền**.
- [ ] Phân biệt mã lỗi API cho token invalid/thiếu scope/lỗi phụ thuộc; không ép người dùng re-login do AS lỗi.
- [ ] Response `active:true` vẫn phải được đối chiếu issuer/tenant, audience, scope, thời hạn và quyền nghiệp vụ.
- [ ] Metadata bắt buộc được xác định qua hợp đồng AS–RS; thiếu bằng chứng không mặc định đủ quyền.
- [ ] Cache dương có TTL giới hạn, không vượt `exp` đáng tin cậy; không âm thầm sử dụng stale.
- [ ] Không cache timeout/5xx như kết quả `active:false`; circuit breaker không tạo kết luận token.
- [ ] Cache key phân biệt issuer, tenant, RS/caller và chính sách introspection; bảo vệ token và metadata.
- [ ] AS có kế hoạch xử lý database timeout, replication lag, consistency và thu hồi token.
- [ ] Đo riêng `UNKNOWN`, `active:false`, cache hit, latency, 5xx và thời gian phát hiện thu hồi.
- [ ] Có kiểm thử lỗi mạng, token hết hạn, token bị thu hồi, response sai schema và sai audience.
- [ ] Không log raw bearer token, credential introspection hoặc metadata nhạy cảm không cần thiết.
- [ ] Nếu dùng JWT cục bộ hoặc sender-constrained token, các chứng cứ chữ ký/khóa/proof vẫn phải được xác minh đầy đủ.

## Ghi nhớ

**Trạng thái unknown là giới hạn về khả năng biết của hệ thống, không phải một giá trị hiệu lực access token được OAuth 2.0 chuẩn hóa.** Với opaque access token, timeout, lỗi AS, phản hồi introspection sai, kho trạng thái không khả dụng hoặc cache hết hạn có thể khiến RS **không thể kết luận** token đang hoạt động hay không. Trong trường hợp này, **không cấp quyền** là quyết định an toàn; đồng thời phải phân loại đúng để không nhầm unknown với token đã bị thu hồi.

Mục tiêu thiết kế tốt không phải làm `UNKNOWN` biến mất bằng cách bỏ kiểm tra, mà là **giảm tần suất thiếu bằng chứng** thông qua hạ tầng AS tin cậy, hợp đồng introspection rõ ràng, cache có TTL, kiểm soát replication, timeout/retry phù hợp và quan sát đầy đủ. Ngay cả khi đã xác minh token `active:true`, Resource Server vẫn phải kiểm tra scope, audience, thời hạn và quyền trên từng tài nguyên.

**Tài liệu tham khảo:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
