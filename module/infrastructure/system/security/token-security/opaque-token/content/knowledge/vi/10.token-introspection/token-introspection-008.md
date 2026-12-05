# Introspection theo audience

## 1. Vì sao cần kiểm tra audience khi introspect opaque token?

Trong OAuth 2.0, một **opaque access token** là credential mà Resource Server (RS) không cần hiểu cấu trúc bên trong. Khi nhận token, RS thường hỏi **Authorization Server (AS)** qua **token introspection** theo RFC 7662 để biết token có đang hoạt động và những quyền nào đã được cấp.

Tuy nhiên, một token **đang hoạt động** chưa chắc **được phép sử dụng tại API hiện tại**. Hãy xét ba thành phần:

- **Orders API:** `https://api.example.com/orders`, yêu cầu scope `orders.read` để đọc đơn hàng.
- **Payments API:** `https://api.example.com/payments`, có quyền và dữ liệu thanh toán riêng.
- **Authorization Server:** `https://auth.example.com`, phát hành opaque token cho cả hai API.

Một client nhận token `A` được cấp cho **Orders API**. Client hoặc kẻ lấy được token gửi `A` đến **Payments API**. Nếu Payments API chỉ thấy `active: true` rồi chấp nhận, token dành cho một dịch vụ đã bị **sử dụng sai nơi nhận** (*token substitution*). **Audience** là ràng buộc giúp ngăn điều đó.

**Audience** trả lời câu hỏi: **“Access token này được phát hành cho những Resource Server nào?”** Nó khác với:

- **Scope:** token được cấp nhóm thao tác nào, ví dụ `orders.read`.
- **Issuer:** Authorization Server nào phát hành/được tin cậy để xác minh token.
- **Client:** ứng dụng nào đã được cấp token, ví dụ `shop-web`.
- **Subject:** người dùng hoặc thực thể mà quyền truy cập gắn với, nếu có.

**Introspection theo audience** là cách AS và RS phối hợp để chỉ chấp nhận opaque token **khi token còn hiệu lực và đúng Resource Server đích**. Có thể triển khai bằng cách AS giới hạn câu trả lời introspection theo RS gọi tới, bằng cách RS tự đối chiếu metadata `aud` đáng tin cậy, hoặc kết hợp cả hai.

Bài thuộc chương **Token introspection** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu là hiểu cách xác minh opaque token an toàn với scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi; đồng thời phân biệt đường xác minh online này với JWT access token xác minh offline.

## 2. Năm danh tính và thuộc tính không được đánh đồng

| Thuộc tính | Ý nghĩa | Ví dụ | Ai cần xác minh? |
| --- | --- | --- | --- |
| **`iss` / trusted AS** | Nguồn phát hành hoặc nguồn xác minh được tin cậy | `https://auth.example.com` | RS phải tin đúng AS/tenant |
| **`client_id`** | Client đã nhận token | `shop-web` | AS ghi nhận; RS dùng nếu chính sách cần |
| **`sub`** | Chủ thể liên quan tới token, khi có | `user-42` | RS diễn giải theo grant/hợp đồng |
| **`scope`** | Nhóm quyền thao tác được cấp | `orders.read` | RS so với scope endpoint yêu cầu |
| **`aud`** | Tài nguyên/API đích của token | `https://api.example.com/orders` | RS so với audience được cấu hình |

Ví dụ introspection:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

Trong trường hợp này, `client_id=shop-web` **không có nghĩa** `shop-web` là audience, và `scope=orders.read` **không tự thay thế** việc token được cấp cho Orders API. Cùng tên scope có thể tồn tại ở các API khác nhau.

Với grant `client_credentials`, token có thể đại diện cho một **dịch vụ** chứ không phải người dùng cuối. Đừng buộc `sub` phải là user ID nếu hợp đồng cấp token không như vậy; `aud` vẫn cần đúng API đích.

**Lưu ý quan trọng của RFC 7662:** trong phản hồi introspection, trường bắt buộc là **`active`** (Boolean); `aud`, `iss`, `scope`, `sub` và các metadata khác là **tùy chọn**. Vì vậy nếu RS cần `aud`, việc trả và diễn giải `aud` phải là **hợp đồng tích hợp rõ ràng với AS**, không được mặc định mọi AS đều trả trường này.

## 3. Audience xuất hiện từ lúc phát hành token

Audience không nên được suy đoán khi RS đang xử lý request. Tốt nhất, AS quyết định API đích **ngay khi phát hành** và gắn ràng buộc đó với bản ghi token.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant ST as Token Store
    participant O as Orders API
    C->>AS: Xin token + scope=orders.read + resource=Orders API
    AS->>AS: Kiểm tra grant/client/consent, resource, scope
    AS->>ST: Lưu opaque token -> aud=Orders, scope, exp, status
    AS-->>C: access_token + token_type + expires_in
    C->>O: Authorization: Bearer opaque-token
    O->>AS: Introspection bằng danh tính Orders API
    AS->>ST: Kiểm tra trạng thái và metadata token
    AS-->>O: active, aud, scope, exp ...
    O->>O: Kiểm tra đúng aud + scope + quyền đơn hàng
    O-->>C: Trả kết quả khi đủ điều kiện
~~~

### 3.1. Resource indicator theo RFC 8707

RFC 8707 định nghĩa tham số **`resource`** để client **chỉ định tài nguyên dự định truy cập**, nếu AS hỗ trợ. Ví dụ cho confidential client gọi token endpoint:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

AS phải kiểm tra:

1. Client đã xác thực và được dùng `client_credentials` chưa?
2. Resource indicator có hợp lệ và nằm trong những Resource Server client được phép truy cập không?
3. Scope `orders.read` có được cấp cho **resource đó** không?
4. Thời hạn, ràng buộc bên gửi và các chính sách bổ sung đã đạt chưa?

Với Authorization Code + PKCE, `resource` có thể xuất hiện trong yêu cầu ủy quyền nếu AS hỗ trợ; việc xử lý các resource indicator ở từng bước phải tuân quy tắc của grant và RFC 8707. AS cũng có thể có **resource mặc định** đã đăng ký hoặc chính sách riêng nếu client không gửi `resource`. **Không có quy tắc chung rằng bỏ `resource` thì token được dùng cho mọi API.**

**Cảnh báo:** `resource` là **yêu cầu của client**, không phải sự xác nhận rằng audience đã được cấp. AS phải kiểm tra và quyết định resource/audience thật sự. RS không được chấp nhận token chỉ vì client từng gửi `resource=Orders API`.

### 3.2. Ràng buộc audience trong Token Store

Ví dụ mô hình opaque reference token:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[key] = {
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-88",
    scope: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

Đây là **thiết kế minh họa**, không phải cấu trúc Token Store bắt buộc của chuẩn. AS có thể lưu reference token, dùng HMAC/digest làm chỉ mục hoặc có cơ chế token nội bộ khác. Dù dùng cách nào, token phải khó đoán và ràng buộc audience không thể bị sửa bởi client chỉ bằng cách thay header hoặc tham số.

Nếu một grant tạo token cho nhiều resource khác nhau, AS có thể phát hành **token riêng cho từng audience** thay vì một token dùng cho mọi nơi. Cách này giúp giảm phạm vi ảnh hưởng khi một token bị lộ và làm rõ giới hạn quyền.

## 4. Introspection request thực sự gửi gì?

Theo RFC 7662, Resource Server thường dùng **POST** đến introspection endpoint của AS đã được cấu hình tin cậy:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

- **`token`** là giá trị RS muốn kiểm tra; nó là credential nhạy cảm.
- **`token_type_hint`** là gợi ý tùy chọn, không chứng minh token hợp lệ.
- **Danh tính RS đang hỏi** đến từ cơ chế xác thực/ủy quyền introspection (ví dụ client credential riêng, mTLS hoặc JWT assertion theo hợp đồng AS), **không phải** từ `client_id` của token đang kiểm tra.
- RS dùng **HTTPS/TLS**, không chuyển token tới endpoint được lấy từ một token chưa xác minh hoặc header do client kiểm soát.

**RFC 7662 không định nghĩa một tham số request bắt buộc tên `audience` để RS khai báo audience khi introspect.** Trong cấu hình audience-aware, AS có thể suy ra RS gọi từ credential/mTLS/đăng ký của caller. Một số sản phẩm có tham số mở rộng như `resource` hoặc `audience` tại introspection, nhưng đó là **hợp đồng riêng của sản phẩm** và **không được mặc định là khả năng tiêu chuẩn** của RFC 7662.

Không nên lấy `audience` được client gửi trong HTTP request tới Orders API rồi chuyển nguyên trạng thành điều kiện xác minh. Expected audience của RS phải xuất phát từ **cấu hình đáng tin cậy**, ví dụ định danh API đã đăng ký.

### Ví dụ response khi token hoạt động

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "shop-web",
  "sub": "user-42",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Các timestamp chỉ minh họa; `iat`/`exp` là thời điểm Unix tính bằng giây nếu được trả. `aud` có thể là **chuỗi** hoặc **mảng chuỗi**; `scope` là một chuỗi chứa các scope được ngăn bằng dấu cách. Ngoài `active`, trường nào có trong phản hồi phụ thuộc AS và chính sách tiết lộ metadata cho RS.

### Token không hoạt động hoặc không nên tiết lộ trạng thái

~~~json
{"active": false}
~~~

Theo RFC 7662, khi token không tồn tại, đã hết hạn, bị thu hồi hoặc AS không thể/không được tiết lộ trạng thái cho caller, có thể trả `active:false` trong response HTTP 200. Phản hồi âm nên hạn chế metadata để tránh hỗ trợ việc dò token.

**Đừng hiểu HTTP 200 là token hợp lệ.** Chỉ khi `active` là Boolean `true` **và** các kiểm tra issuer/audience/scope/thời hạn/caller phù hợp đạt mới có thể chấp nhận token.

## 5. Hai mô hình thực thi introspection theo audience

Có hai cách phổ biến, có thể **kết hợp** để bảo vệ nhiều lớp.

### Mô hình A — Authorization Server lọc theo danh tính RS đang hỏi

AS xác thực và phân quyền Orders API khi API gọi introspection. Sau khi tra token, AS xác định token có được phát hành cho Orders API không.

~~~mermaid
flowchart TD
    R[RS đã xác thực gọi introspection] --> C{RS được phép introspect?}
    C -->|Không| ERR[Từ chối caller / Không tiết lộ metadata]
    C -->|Có| T[AS tra token và kiểm tra hiệu lực]
    T --> A{Token có đúng audience của RS?}
    A -->|Không| N[Theo chính sách: active false / Không tiết lộ trạng thái]
    A -->|Có| Y[active true + metadata được phép]
~~~

**Ưu điểm:** AS không tiết lộ trạng thái và quyền của token dành cho một API khác; nhiều RS có thể dùng cùng endpoint mà vẫn có phân vùng quyền truy vấn.

**Giới hạn:** **RFC 7662 không bắt buộc AS phải trả `active:false` chỉ vì audience không khớp.** Đó là một chính sách audience-aware của AS, cần thiết kế và kiểm thử rõ. Một AS khác có thể trả `active:true` cho token đang hoạt động cùng danh sách audience, để RS tự kiểm tra.

Ngay cả khi AS đã lọc theo caller, RS nên giữ một **expected audience policy** rõ ràng. Nếu AS thay đổi cấu hình hoặc gửi metadata không như hợp đồng, RS không nên vô tình mở rộng quyền.

### Mô hình B — Resource Server kiểm tra `aud` trong response tin cậy

AS xác nhận token còn hoạt động và cung cấp `aud`; RS đối chiếu audience với định danh của API đã được cấu hình.

~~~text
expected_audience = "https://api.example.com/orders"
response = trusted_introspection(token)

require response.active is Boolean true
require response.iss == configured_issuer         # nếu hợp đồng trả iss
require expected_audience in normalize_aud(response.aud)
require token_not_expired_or_not_before_policy(response)

# Sau khi token được chấp nhận:
require "orders.read" in parse_scopes(response.scope)
require caller_may_read_this_order(response, order_id)
~~~

**Ưu điểm:** Quy tắc chấp nhận token thể hiện tại chính RS; RS không phụ thuộc vào việc AS tự động che audience khác.

**Giới hạn:** RS cần metadata audience đáng tin cậy. Nếu AS không trả `aud` nhưng RS cần kiểm tra audience, **không được thay bằng dữ liệu client tự khai báo**. Hai đội phải sửa hợp đồng introspection, dùng cơ chế ràng buộc RS-caller khác được thiết kế rõ hoặc từ chối token.

### Nên dùng mô hình nào?

**Kết hợp cả hai** thường tạo ranh giới tốt: AS chỉ cho RS được phép tra cứu token tương ứng và trả metadata tối thiểu; RS kiểm tra `aud` cùng issuer, scope và quyền nghiệp vụ trước khi cấp quyền.

Nếu dùng **chỉ một** trong hai, hợp đồng phải ghi chính xác ý nghĩa của `active:true`. Chẳng hạn, nếu AS cam kết `active:true` **chỉ khi** token được cấp cho RS đã xác thực, RS có thể sử dụng ràng buộc đó khi phản hồi không có `aud`; nhưng đây là **đảm bảo triển khai phải được kiểm thử và quản trị cấu hình**, không phải mặc định của RFC 7662.

## 6. Vì sao `active: true` không phải giấy phép cho mọi API?

Giả sử token `A` có:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

Payments API cũng tin `https://auth.example.com` và có một endpoint cho phép các thao tác đọc. Nếu Payments API chỉ kiểm tra `active:true` hoặc tìm chuỗi `read` trong scope, nó có thể vô tình chấp nhận token dành cho Orders API.

**Quy trình đúng tại Payments API**:

1. Xác minh token qua đúng AS và chính sách của Payments API.
2. Kiểm tra audience từ metadata tin cậy hoặc bảo đảm audience-aware tương đương: `https://api.example.com/payments` **không có** trong token `A`.
3. Từ chối token cho Payments API, bất kể `active:true` hay tên scope trùng nhau.

**Scope và audience là hai điều kiện độc lập.** Một token đúng scope nhưng sai audience vẫn không hợp lệ đối với API hiện tại; token đúng audience nhưng thiếu scope vẫn không đủ quyền thao tác.

Trong mô hình Resource Server, nên phân biệt:

| Điều kiện | Phân loại | Kết quả thường phù hợp |
| --- | --- | --- |
| Token không hoạt động, hết hạn hoặc sai audience | Token **không được chấp nhận** tại API này | HTTP 401, Bearer `invalid_token` khi phù hợp |
| Token được chấp nhận, đúng audience nhưng thiếu scope | Đã xác thực token nhưng **thiếu quyền endpoint** | HTTP 403, `insufficient_scope` khi phù hợp |
| Token đúng audience/scope nhưng user không sở hữu bản ghi | Không đủ quyền nghiệp vụ | HTTP 403 hoặc 404 theo chính sách |
| Không xác minh được token vì AS timeout/5xx | **Lỗi xác minh/hạ tầng** | Fail closed; có thể trả 503 |

Không tiết lộ chi tiết audience nội bộ hoặc metadata token không cần thiết trong error response công khai.

## 7. Chuẩn hóa và so khớp audience đúng cách

Trong RFC 7662, `aud` nếu xuất hiện có thể là **một chuỗi** hoặc **mảng chuỗi**. RS cần chuẩn hóa kiểu dữ liệu được cho phép nhưng **không mở rộng nghĩa của audience tùy ý**.

~~~text
function normalize_aud(value):
    if value is a nonempty string:
        return {value}
    if value is a nonempty array of strings:
        return set(value)
    return INVALID

audiences = normalize_aud(introspection.aud)
if audiences == INVALID:
    reject("audience_missing_or_malformed")

if configured_exact_audience not in audiences:
    reject("wrong_audience")
~~~

Những cách so khớp cần tránh:

- **Substring:** `"/orders" in aud` có thể chấp nhận chuỗi không phải audience đã đăng ký.
- **Prefix của hostname:** `https://api.example.com` là tiền tố của nhiều resource, không mặc định có nghĩa được phép dùng ở mọi API con.
- **Wildcard không kiểm soát:** `https://*.example.com` hoặc `aud=*` không phải audience an toàn chỉ vì trông tiện.
- **Tự sửa URI:** tự bỏ path, đổi scheme, thêm/bớt dấu slash hoặc không phân biệt chữ hoa/thường mà không có quy tắc định danh rõ.
- **Tin resource từ request:** client gửi `X-Audience: Orders API` không biến token dành cho Payments API thành token của Orders API.

AS và RS nên công bố **identifier audience canonical** (URI hoặc định danh khác được thống nhất), cách so khớp chính xác và cách xử lý nhiều audience. Ví dụ nếu audience được cấu hình là `https://api.example.com/orders` thì `https://api.example.com/orders-admin` **không tự tương đương**.

### Token có nhiều audience

Một token có thể mang:

~~~json
{
  "active": true,
  "scope": "orders.read reports.read",
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
~~~

Orders API có thể thấy đúng audience Orders, Reports API có thể thấy đúng audience Reports. Tuy nhiên, **cả hai vẫn phải kiểm tra scope phù hợp với API và quyền nghiệp vụ**. Token nhiều audience tăng diện bị ảnh hưởng khi token bị lộ và có thể tạo tương tác quyền khó lường.

Khi không có nhu cầu bắt buộc, **phát hành token riêng theo audience** giúp giảm lạm dụng token chéo. Nếu phải dùng nhiều audience, AS cần đánh giá phạm vi cấp quyền, mô hình consent, phân phối metadata và chính sách thu hồi cho từng API.

## 8. Xác thực và phân quyền Resource Server tại introspection

Audience-aware introspection hiệu quả hơn khi AS **biết chính xác RS nào đang hỏi**. Nhưng danh tính RS tại introspection khác `client_id` của token.

Ví dụ:

~~~text
token.client_id = "shop-web"                    # OAuth client được cấp token
introspection_caller = "orders-rs"              # RS đang kiểm tra token
token.audience = "https://api.example.com/orders"

allow_introspection only if:
    caller is authenticated
    caller is authorized to introspect relevant token/audience
    response metadata is allowed for caller
~~~

AS có thể yêu cầu RS dùng:

- Client credential riêng cho introspection; các credential của nhiều RS nên tách biệt.
- mTLS, private-key JWT hoặc cơ chế client authentication phù hợp nếu sản phẩm hỗ trợ.
- Mạng nội bộ/TLS, rate limit và chính sách phân quyền caller.

**TLS không thay thế phân quyền:** kết nối được mã hóa vẫn có thể đến từ RS hoặc client không được phép tra cứu token. AS phải ngăn kẻ tấn công dùng introspection làm **oracle kiểm tra token nào tồn tại, thuộc ai hoặc mang scope gì**.

Khi RS không có quyền tra cứu token thuộc audience khác, AS có thể từ chối request theo cơ chế bảo vệ endpoint hoặc trả `active:false` mà không tiết lộ metadata theo chính sách RFC 7662. Cần phân biệt **caller chưa xác thực/không được vào endpoint** với **token không hoạt động hoặc không được phép tiết lộ trạng thái** để vừa an toàn vừa thuận tiện vận hành.

### Trường hợp nhiều tenant hoặc nhiều issuer

Nếu hệ thống tin nhiều AS/tenant, cấu hình RS phải phân biệt:

~~~text
Orders API tenant-A:
  trusted_issuer = https://auth-a.example.com
  audience = https://api.example.com/tenant-a/orders

Orders API tenant-B:
  trusted_issuer = https://auth-b.example.com
  audience = https://api.example.com/tenant-b/orders
~~~

Không chỉ vì một token có audience tương tự là chấp nhận nó từ AS khác. RS cần xác định **AS tin cậy cho request/tenant** qua cấu hình và routing đã được xác thực, không dựa vào một `iss` do token opaque tự mang dưới dạng text chưa xác minh.

## 9. Audience, scope và thời hạn phải đồng thời đạt

Audience quyết định **token dùng ở đâu**, scope quyết định **được làm gì** và trạng thái/expiry quyết định **còn được phép dùng lúc này không**.

~~~mermaid
flowchart TD
    T[Bearer opaque token] --> I{Introspection đáng tin cậy?}
    I -->|Timeout / lỗi| H[Lỗi hạ tầng, fail closed]
    I -->|Có| A{active true?}
    A -->|Không| R401[401 Token không hợp lệ]
    A -->|Có| U{Issuer + audience đúng?}
    U -->|Không| R401
    U -->|Có| E{Chưa hết hạn và ràng buộc token đạt?}
    E -->|Không| R401
    E -->|Có| S{Scope endpoint đủ?}
    S -->|Không| R403[403 Thiếu scope]
    S -->|Có| B{Quyền trên dữ liệu?}
    B -->|Không| R403
    B -->|Có| OK[Cho xử lý request]
~~~

Ví dụ kiểm tra theo request `GET /orders/123`:

~~~text
expected_issuer = "https://auth.example.com"
expected_audience = "https://api.example.com/orders"
required_scope = "orders.read"

result = introspect_or_get_fresh_cached_result(token, trusted_as)

if verification_unavailable(result):
    return 503   # không tạo authentication thành công
if result.active is not true:
    return 401
if not matches_issuer_contract(result, expected_issuer):
    return 401
if not exact_audience_match(result.aud, expected_audience):
    return 401
if not valid_time_and_sender_constraints(result, request):
    return 401

principal = trusted_subject_or_client(result)
if required_scope not in exact_scopes(result.scope):
    return 403
if not owns_order(principal, order_id):
    return 403

return 200
~~~

Đây là **mã giả minh họa**. Nếu AS không trả `iss` hoặc `aud` nhưng cơ chế xác minh đã ràng buộc một RS/issuer cụ thể, hàm kiểm tra phải thực thi **chính hợp đồng đó**, không bỏ qua điều kiện mà không có phương án thay thế được thẩm định.

### Không biến scope thành audience

Một số hệ thống dùng scope theo namespace như `orders.read`. Tên này hữu ích để nhận biết loại thao tác, nhưng **không đủ để chứng minh audience**: mã quyền có thể bị cấp sai hoặc tái sử dụng trong API khác. Nên kiểm tra resource/audience riêng theo chính sách đã thống nhất.

## 10. Nếu introspection không trả `aud` thì xử lý thế nào?

Vì `aud` là metadata tùy chọn của RFC 7662, một RS có thể gặp response:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

RS **không nên suy luận** “token có `orders.read` nên chắc dành cho Orders API”. Cần chọn một cách thiết kế được xác minh:

1. **Ưu tiên:** AS bổ sung `aud` trong introspection và RS đối chiếu expected audience theo định danh đã đăng ký.
2. **Hợp đồng audience-aware introspection:** AS xác thực RS caller và **cam kết chỉ trả `active:true` cho token hướng tới đúng RS đó**. Cam kết phải có test chéo audience, cấu hình phân quyền và tài liệu rõ ràng.
3. **Từ chối token khi thiếu dữ liệu bắt buộc:** nếu không có `aud` và không có cơ chế tương đương tin cậy, RS **fail closed** thay vì tự tạo quyền.

Không chữa thiếu audience bằng cách cho RS tự parse opaque string. Với opaque token, chuỗi không có hợp đồng claim để giải mã. Đồng thời, việc AS trả `active:true` không bảo đảm đúng audience trừ khi đã cấu hình và kiểm thử chính sách tương ứng.

**Thống nhất hợp đồng trước triển khai**:

| Trường/cơ chế | AS cần cam kết | RS cần cam kết |
| --- | --- | --- |
| `active` | Trả Boolean theo RFC 7662 | Chỉ chấp nhận `true` |
| Audience | Trả `aud` **hoặc** thực thi chính sách audience-aware theo caller | So khớp audience hoặc xác minh bảo đảm caller-bound tương đương |
| Scope | Trả granted scope theo contract cho token | So sánh exact scope với required scope |
| Issuer | Đúng AS, tenant và nguồn cấu hình | Chỉ tin endpoint/issuer được phép |
| Thời hạn | Cung cấp `exp` nếu contract cần, xử lý hết hạn trong `active` | Không cache quá hạn và kiểm tra dữ liệu thời gian có |
| Thu hồi | Cập nhật trạng thái theo cam kết | Không chấp nhận cache quá giới hạn |
| Lỗi hạ tầng | Phân biệt lỗi introspection với token invalid | Không fail open khi thiếu xác minh |

## 11. Caching introspection phải phân biệt audience và RS caller

Một RS thường cache introspection để giảm tải và độ trễ. Tuy nhiên, **kết quả có thể phụ thuộc vào RS đang hỏi**. Nếu AS dùng audience-aware filtering, kết quả token `A` cho Orders API không thể tái sử dụng y nguyên tại Payments API.

### Ví dụ lỗi cache chéo

~~~text
# Sai: dùng chung cache global chỉ theo token
global_cache[token] = {"active": true, "scope": "orders.read"}

# Payments API đọc được result của Orders API
payments_check = global_cache[token]
# Nếu Payments không kiểm tra audience, token Orders có thể bị chấp nhận nhầm.
~~~

Thiết kế an toàn:

~~~text
cache_key = (
    trusted_issuer_id,
    introspection_caller_identity,
    expected_audience,
    HMAC_SHA256(local_cache_key, opaque_token)
)
cache_value = validated_introspection_metadata
~~~

Nếu một API dùng nhiều tenant hoặc nhiều audience, cache phải phân biệt các ngữ cảnh liên quan. HMAC cho token trong cache key là **một lựa chọn thiết kế**, không phải bắt buộc của OAuth; mục tiêu là tránh đưa token nguyên bản vào log/metrics và giảm rủi ro lộ credential qua hệ thống cache.

### Giới hạn TTL

Giả sử RS đặt TTL kết quả tích cực tối đa **30 giây**, biên an toàn đồng hồ **2 giây**, token có `exp`:

~~~text
ttl = max(0, min(
    30 seconds,
    token_expiry_unix_seconds - current_unix_seconds - 2 seconds
))
~~~

Nếu token còn 12 giây mới hết hạn thì TTL theo ví dụ chỉ tối đa **10 giây**. Các con số trên **minh họa**, không phải thời hạn bắt buộc của RFC.

Nguyên tắc:

- Chỉ cache `active:true` trong giới hạn TTL và **đúng ngữ cảnh RS/audience/issuer**.
- Khi AS thu hồi token, RS có cache tích cực còn TTL có thể tiếp tục chấp nhận tạm thời; phải thống nhất **độ trễ thu hồi tối đa**.
- Nếu AS không trả `exp`, chỉ cache khi có chính sách AS–RS rõ ràng về TTL và thời hạn; có thể chọn không cache.
- Phản hồi `active:false` có thể cache rất ngắn tùy chính sách, tránh từ chối nhầm do độ trễ đồng bộ; **không cache timeout, 5xx hoặc lỗi xác thực RS như `active:false`**.
- Không phục hồi cache quá hạn khi AS lỗi. Không dùng cache của một RS khác chỉ vì token text giống nhau.
- Bảo vệ cache vì metadata `sub`, `scope`, `aud` có thể nhạy cảm.

Một cache phục vụ **metadata introspection** không tự thay thế kiểm tra quyền sở hữu đơn hàng. Nếu ACL thay đổi, RS vẫn phải áp dụng chính sách truy cập dữ liệu hiện hành.

## 12. Thu hồi token và thay đổi audience

Audience thường được xác định **khi phát hành token**. Không nên sửa audience của một token đã cấp một cách âm thầm chỉ để dùng nó tại API mới, vì:

- Client đã nhận token dưới một ngữ cảnh cấp quyền/consent khác.
- RS đã cache response introspection cũ.
- Scope có thể có nghĩa khác giữa hai API.
- Việc mở rộng audience làm tăng phạm vi ảnh hưởng nếu token bị lộ.

Nếu hệ thống cần đổi API đích, giải pháp an toàn thường là **phát hành token mới đúng audience** theo grant và chính sách mới; nếu cần, thu hồi token cũ có chủ đích.

### Thời hạn, revocation và trạng thái ở AS

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp token cho audience đã phê duyệt
    Active --> Expired: Token hết hạn
    Active --> Revoked: Thu hồi token / grant
    Active --> Disabled: Client hoặc grant bị vô hiệu
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

Với opaque reference token, AS có thể cập nhật trạng thái trong Token Store. Introspection mới trả `active:false` khi token không còn hoạt động; nhưng cache `active:true` tại RS vẫn có thể tạo **cửa sổ chậm thu hồi** cho đến hết TTL.

RFC 7009 mô tả endpoint thu hồi token nếu AS hỗ trợ; chi tiết thu hồi access token, refresh token hoặc toàn grant thuộc chính sách hệ thống. **Audience không thay thế việc kiểm tra thời hạn hay thu hồi.**

### Refresh token và resource mới

Client có refresh token không mặc nhiên được phép xin access token cho một audience mới. AS phải kiểm tra ràng buộc của grant, resource được phép và scope đã được phê duyệt; không dùng refresh để nâng quyền hoặc mở audience ngoài hợp đồng. Nếu cần cấp quyền tới API mới, có thể phải thực hiện luồng ủy quyền mới theo chính sách.

## 13. AS hoặc mạng introspection lỗi: xử lý thế nào?

Audience-aware introspection có thể trở thành phụ thuộc trung tâm: RS cần trả lời từ AS hoặc cache hợp lệ để xác minh token. **Không bao giờ suy ra token hợp lệ từ format chuỗi** khi AS gặp sự cố.

| Tình huống | Ý nghĩa | Hành vi RS |
| --- | --- | --- |
| AS trả 200, `active:true`, aud/issuer/scope hợp lệ | Token được chấp nhận theo chính sách | Tiếp tục kiểm tra quyền nghiệp vụ |
| AS trả 200, `active:true`, aud sai | Token đang hoạt động nhưng không dành cho RS này | Từ chối, thường 401 |
| AS trả 200, `active:false` | Token không được AS chấp nhận/không tiết lộ trạng thái | Từ chối, thường 401 |
| AS trả lỗi 401 do credential introspection sai | Caller RS chưa được xác thực | Không tự kết luận token invalid; báo lỗi cấu hình/hạ tầng |
| AS timeout/5xx, RS có cache hợp lệ chưa hết TTL | Có kết quả trước đó theo chính sách | Có thể dùng cache đúng issuer/audience và còn hạn |
| AS timeout/5xx, không có cache hợp lệ | Chưa đủ căn cứ xác minh | **Fail closed**; có thể trả 503 |
| AS trả response thiếu/malformed `aud` mà policy yêu cầu | Chưa đạt hợp đồng xác minh | Không chấp nhận; ghi lỗi tích hợp được che dữ liệu |
| Token vừa phát hành tại vùng A nhưng replica vùng B chưa thấy | Lỗi đồng bộ/trễ trạng thái | Theo dõi replication lag, không tự cấp quyền đoán |

Một chiến lược vận hành nên có:

- Kết nối HTTPS, timeout rõ ràng, retry **có giới hạn**, connection pooling và circuit breaker.
- HA cho AS, introspection endpoint và Token Store, kèm chiến lược nhất quán dữ liệu/replication.
- Rate limiting và bảo vệ introspection tránh bị lợi dụng để dò token hoặc gây mất dịch vụ.
- Giám sát latency p95/p99, tỷ lệ 200/401/5xx, `active:false`, lỗi `wrong_audience` tại RS, cache hit và độ trễ thu hồi.
- Không ghi nguyên Bearer token, credential RS, refresh token hoặc toàn bộ response chứa dữ liệu cá nhân vào log.

**Fail closed** bảo vệ dữ liệu: khi không thể xác minh và không có cache hợp lệ, RS không cấp quyền. Tuy nhiên, nên **phân biệt lỗi hạ tầng** với token đã được xác định không hợp lệ để vận hành, cảnh báo và retry đúng cách.

## 14. Ví dụ thực hành với Spring Security Resource Server

Spring Security hỗ trợ opaque token bằng cơ chế gọi introspection. Ví dụ cấu hình sơ bộ trong `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Đây là ví dụ Spring Boot/Spring Security mang tính minh họa; tên API chi tiết có thể thay đổi theo phiên bản. Credential introspection thuộc **Resource Server**, cần lấy từ secret manager hoặc cấu hình runtime an toàn; không hardcode vào repository hay nhúng trong browser.

Trong cấu hình thông dụng, framework có thể ánh xạ `scope="orders.read"` thành authority `SCOPE_orders.read`. Ví dụ endpoint:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

**Cấu hình chỉ scope như trên chưa chứng minh đã kiểm tra `aud`.** Cần ràng buộc audience và issuer tại ranh giới xác thực hoặc thành phần validation bắt buộc. Có thể trang bị một `OpaqueTokenIntrospector` có kiểm tra bổ sung:

~~~text
function introspect_and_validate(raw_token):
    principal = trusted_delegate_introspector.introspect(raw_token)
    aud = normalize_aud(principal.attributes["aud"])

    if aud invalid or EXPECTED_ORDERS_AUDIENCE not in aud:
        throw InvalidBearerTokenException("invalid_token")

    if principal attributes do not meet issuer/time/sender contract:
        throw InvalidBearerTokenException("invalid_token")

    return principal  # authorities chỉ ánh xạ từ granted scope tin cậy
~~~

Đoạn trên là **pseudocode**, không phải Java có thể biên dịch trực tiếp. Khi triển khai wrapper:

- Hợp đồng với AS phải xác định `aud` là chuỗi hay mảng và cách ánh xạ thành thuộc tính.
- Validation phải chạy **trước khi authentication được công nhận**, không chỉ ở một controller có thể bị bỏ qua.
- Không dùng giá trị `aud` do client tự thêm trong request thay thế `aud` từ AS.
- Các endpoint khác nhau hoặc tenant khác nhau phải có expected audience phù hợp; không dùng một hằng số sai cho mọi API.
- Tầng nghiệp vụ tiếp tục kiểm tra quyền đối với đơn hàng cụ thể, không chỉ scope.

### Không làm gì?

~~~text
# KHÔNG an toàn:
if introspection.active:
    authentication = authenticated(
        principal=introspection.sub,
        authorities=all_introspection_scopes
    )
    allow_any_api()
~~~

`active:true` không tự đồng nghĩa token được cấp cho mọi RS hoặc mọi thao tác. Với JWT access token, RS có thể xác minh chữ ký và `aud` offline; với opaque token, RS phải dựa vào introspection hoặc cơ chế trạng thái đáng tin cậy, nhưng **ràng buộc audience vẫn là điều kiện cần** trong cả hai thiết kế.

## 15. Case study: Orders API, Payments API và shared introspection

Giả sử cùng một AS phục vụ:

- `orders-rs` — audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- `payments-rs` — audience `https://api.example.com/payments`, scope `payments.read`/`payments.charge`.
- `shop-web` — client tương tác người dùng, dùng Authorization Code + PKCE.
- `settlement-worker` — confidential client dùng Client Credentials cho Payments API.

### Tình huống A — Client dùng đúng token

AS cấp token `T1` cho Orders API, scope `orders.read`, audience Orders, hết hạn sau 15 phút. `shop-web` dùng `T1` gọi `GET /orders/123`; Orders API introspect bằng danh tính `orders-rs` và nhận `active:true`, `aud=Orders`. RS kiểm tra thêm quyền của chủ thể với đơn 123 rồi trả kết quả.

### Tình huống B — Token Orders bị gửi tới Payments

Client gửi `T1` tới Payments API. AS có thể:

- Với **audience-aware filtering**, trả `active:false` hoặc phản hồi không tiết lộ trạng thái cho `payments-rs` theo chính sách.
- Với **introspection cung cấp metadata**, trả `active:true` cùng `aud=Orders`; Payments API **tự từ chối** vì expected audience là Payments.

Hai mô hình đều có thể an toàn **nếu thực hiện đúng hợp đồng**. Không được yêu cầu mọi AS bắt buộc dùng cách thứ nhất.

### Tình huống C — Token Payments bị lộ

Token `T2` do `settlement-worker` nhận cho Payments API có thể đang `active:true`. Nếu bị lộ, kẻ tấn công không thể tự mở rộng nó sang Orders API khi hai RS kiểm tra audience đúng. Nhưng nếu `T2` là Bearer token, kẻ tấn công **vẫn có thể thử dùng nó tại Payments API** trong thời gian hiệu lực. Bảo vệ token, hạn dùng, scope tối thiểu và sender-constraining khi phù hợp vẫn cần thiết.

### Tình huống D — AS mất kết nối

Orders API không nhận phản hồi introspection. Nếu cache `T1` cho Orders API **chưa hết TTL**, RS có thể dùng theo chính sách, vẫn kiểm tra `exp`/scope và quyền nghiệp vụ. Nếu cache hết hạn hoặc không có, **không cho phép request chỉ vì `T1` có tiền tố quen thuộc**.

## 16. Ma trận kiểm thử tích hợp bắt buộc

| Tình huống | Response/điều kiện | Hành vi mong đợi |
| --- | --- | --- |
| Orders token hợp lệ, đúng audience và scope | `active:true`, `aud=Orders`, `orders.read` | Orders API cho qua tầng token/scope, tiếp tục quyền nghiệp vụ |
| Orders token gửi tới Payments, AS trả `active:false` theo caller | `active:false` | Payments API từ chối |
| Orders token gửi tới Payments, AS trả `active:true` và `aud=Orders` | Wrong audience | Payments API từ chối |
| Token có scope phù hợp nhưng wrong audience | `active:true`, sai `aud` | RS từ chối, không dùng scope để bỏ qua audience |
| Token đúng audience nhưng thiếu required scope | `active:true`, thiếu scope | RS từ chối thao tác, thường HTTP 403 |
| Token đúng audience/scope nhưng không sở hữu tài nguyên | Đúng token, ACL sai | RS từ chối theo quyền nghiệp vụ |
| Token hết hạn hoặc đã thu hồi | `active:false` | RS từ chối |
| AS không trả `aud`, contract RS bắt buộc `aud` | Thiếu metadata | RS không chấp nhận; báo lỗi tích hợp |
| AS không trả `aud`, có hợp đồng caller-bound active rõ ràng | `active:true` chỉ dành đúng RS | RS chỉ sử dụng theo bảo đảm đã kiểm thử |
| `aud` dạng chuỗi | `aud="https://api.example.com/orders"` | RS xử lý đúng kiểu đã hỗ trợ |
| `aud` dạng mảng nhiều phần tử | Mảng chứa audience mong đợi | RS kiểm tra membership exact, vẫn kiểm tra scope |
| `aud` là object/null/kiểu không mong đợi | Malformed metadata | RS từ chối, không suy đoán |
| Audience chỉ giống prefix hoặc substring | `.../orders-admin` thay vì `.../orders` | RS từ chối |
| Token issuer tenant A gửi tới tenant B | Sai issuer/context | RS không chấp nhận |
| Introspection caller không có quyền | 401/403 hoặc kết quả che theo policy | AS không tiết lộ metadata; RS không tạo authentication thành công |
| Cache kết quả Orders được Payments đọc | Cache sai RS context | Kiểm thử chứng minh không dùng chéo |
| AS timeout và cache đúng audience còn TTL | Không có phản hồi mới | RS có thể dùng cache theo policy, vẫn kiểm tra expiry |
| AS timeout và cache hết TTL | Không xác minh được | Fail closed, có thể HTTP 503 |
| AS trả HTTP 200 với `active:false` | Kết quả âm | Không tạo authentication thành công |
| Token bị thu hồi khi RS còn cache dương | Cửa sổ cache | Thời gian chấp nhận còn lại không vượt giới hạn cam kết |
| Thay đổi resource/audience khi refresh | Client yêu cầu API ngoài grant | AS kiểm tra và từ chối/nâng cấp grant theo chính sách, không tự mở rộng |

Các test quan trọng nhất là **cross-audience**, **AS trả `active:true` nhưng `aud` sai**, **thiếu `aud`**, **cache của RS khác** và **AS mất kết nối**. Đây là những trường hợp dễ làm hệ thống chấp nhận nhầm token dù việc introspection về mặt kỹ thuật “hoạt động”.

## 17. Checklist thiết kế khi đưa vào production

1. **Định danh audience:** Mỗi Resource Server có identifier canonical rõ ràng, không dựa vào phép so khớp prefix/substring không an toàn?
2. **Phát hành token:** AS có ràng buộc scope với resource/audience ngay lúc cấp token, kiểm tra yêu cầu `resource` theo RFC 8707 nếu hỗ trợ?
3. **Caller introspection:** AS có xác thực và phân quyền RS đang hỏi, không nhầm `client_id` được cấp token với danh tính RS?
4. **Hợp đồng RFC 7662:** Có phân biệt `active` bắt buộc với `aud`/`scope`/`iss` tùy chọn theo chuẩn nhưng có thể bắt buộc theo hợp đồng nội bộ?
5. **Chính sách audience:** Có ghi rõ AS tự lọc theo caller, RS tự kiểm tra `aud` hay kết hợp cả hai?
6. **Không có audience:** Khi metadata thiếu và không có bảo đảm caller-bound tương đương, RS có từ chối thay vì suy đoán?
7. **Kiểu dữ liệu:** Có kiểm tra `aud` dạng chuỗi/mảng, exact match, nhiều audience và dữ liệu sai kiểu?
8. **Issuer/tenant:** RS có giới hạn nguồn introspection và tenant theo cấu hình đáng tin cậy không?
9. **Scope và nghiệp vụ:** RS có kiểm tra required scope và quyền trên tài nguyên **sau khi token được chấp nhận**?
10. **Caching:** Cache key có phân biệt RS/issuer/audience, TTL không vượt hạn token, không chia sẻ kết quả chéo API?
11. **Revocation:** AS/RS có giới hạn và đo độ trễ thu hồi đối với cache `active:true` không?
12. **Khả năng chịu lỗi:** Khi AS timeout/5xx, RS không fail open và phân biệt lỗi hạ tầng với token invalid?
13. **Bảo mật:** Không ghi Bearer token, credential introspection hoặc metadata nhạy cảm vào log; có rate limit và hạn chế quyền tra cứu?
14. **Kiểm thử:** Có test wrong audience dù `active:true`, multiple audiences, missing `aud`, caller không được phép, cache chéo RS, thu hồi và sự cố AS?

**Nguyên tắc cốt lõi:** *Introspection cho biết token có hoạt động và cung cấp metadata theo chính sách AS; audience cho biết token được cấp để dùng tại đâu; scope và quyền nghiệp vụ cho biết request cụ thể có được phép hay không.* Với opaque access token, chỉ khi **nguồn xác minh tin cậy, trạng thái hiệu lực, audience, scope, thời hạn và quyền nghiệp vụ** cùng thỏa mãn, Resource Server mới nên cho phép truy cập.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): các vai trò, token endpoint, phạm vi và cách phát hành access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách truyền Bearer token và phản hồi `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata `aud` và bảo vệ introspection endpoint.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tham số `resource` và ràng buộc access token với API đích.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và ảnh hưởng vòng đời token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật hiện đại, ngăn token bị dùng sai ngữ cảnh.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): cách JWT access token thể hiện và kiểm tra audience khi dùng JWT thay opaque token.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): ví dụ tích hợp introspection tại Resource Server.
