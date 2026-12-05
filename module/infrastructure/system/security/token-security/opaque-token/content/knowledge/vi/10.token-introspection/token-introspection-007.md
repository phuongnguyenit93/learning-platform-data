# Introspection theo resource: xác minh opaque token cho đúng Resource Server

## 1. Vì sao introspection cần xét đến resource?

Trong OAuth 2.0, **Client** có thể gọi nhiều API: API đơn hàng, hóa đơn, hồ sơ, quản trị. Mỗi API là một **Resource Server (RS)**, có dữ liệu và chính sách truy cập riêng. Một opaque access token được **Authorization Server (AS)** phát hành cho API đơn hàng **không mặc nhiên hợp lệ ở API hóa đơn**, dù cùng một người dùng và cùng AS.

**Introspection theo resource** là cách thiết kế việc RS hỏi trạng thái access token sao cho **đối tượng nhận token** và **danh tính RS đang hỏi** được xét đúng trong quyết định. Mục tiêu không chỉ là trả lời “token còn sống không?”, mà còn là:

- Token được phát hành **cho resource/API nào**?
- RS đang yêu cầu introspection **có được biết trạng thái và metadata của token này không**?
- Token có **scope** phù hợp với thao tác của API hiện tại không?
- Token còn hạn, chưa bị thu hồi và có các ràng buộc hợp lệ khác không?
- RS phải xử lý thế nào khi AS trả thiếu thông tin hoặc không liên hệ được?

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, đây là vấn đề quan trọng bởi **opaque access token** thường chỉ là chuỗi tham chiếu khó đoán; RS không tự đọc được `aud`, `scope`, `exp` hay trạng thái thu hồi từ chuỗi. RS có thể dùng **OAuth 2.0 Token Introspection (RFC 7662)** để nhận thông tin được AS xác minh. Việc giới hạn token theo resource có thể sử dụng các cơ chế như **Resource Indicators (RFC 8707)** khi phát hành token.

**Điểm cốt lõi:** `active: true` của introspection **chưa đủ** để một RS cho phép truy cập. RS vẫn phải kiểm tra token dành cho **đúng resource**, có **đủ scope**, còn thời hạn và được phép truy cập **đúng dữ liệu**.

## 2. Phân biệt resource, Resource Server, audience và scope

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Resource** | Tài nguyên/dịch vụ được bảo vệ mà Client muốn truy cập | `https://orders-api.example.test` |
| **Resource Server (RS)** | Vai trò OAuth chịu trách nhiệm bảo vệ resource và xử lý API request | Dịch vụ `orders-api` |
| **Audience (`aud`)** | Định danh bên nhận mà token hướng tới theo hợp đồng phát hành/xác minh | `https://orders-api.example.test` |
| **Scope** | Phạm vi thao tác mà token được cấp | `orders.read`, `orders.write` |
| **Issuer (`iss`)** | Bên phát hành token được tin cậy | `https://auth.example.test` |
| **Introspection caller** | Bên gọi endpoint introspection và được AS xác thực/phân quyền | `orders-api` với credential riêng |

**Resource và audience có liên hệ nhưng không nhất thiết là một chuỗi bằng nhau trong mọi triển khai.** RFC 8707 cho phép Client chỉ định một resource bằng tham số `resource` trong yêu cầu cấp quyền/cấp token; AS xác định cách ánh xạ resource đó thành audience hoặc ràng buộc tương đương mà RS sẽ kiểm tra. Hợp đồng AS–RS phải quy định **định danh chuẩn** để so khớp, không tự đoán bằng tiền tố URL.

Scope trả lời **“được làm loại thao tác nào?”**; audience trả lời **“token dành cho API nào?”**. Token có `orders.read` không đủ điều kiện ở `billing-api` chỉ vì API đó cũng có endpoint `GET`. Ngay trong `orders-api`, token có scope `orders.read` cũng không mặc nhiên cho phép đọc đơn hàng của người dùng khác.

### Ví dụ hai Resource Server

Giả sử có hai API:

| RS | Resource identifier theo hợp đồng | Scope cho thao tác đọc |
| --- | --- | --- |
| Đơn hàng | `https://orders-api.example.test` | `orders.read` |
| Hóa đơn | `https://billing-api.example.test` | `billing.read` |

Client lấy một token `otk_orders_A` được AS ràng buộc với `orders-api`. Nếu Client gửi token đó đến `billing-api`, **billing-api phải từ chối** khi không có audience phù hợp, kể cả khi AS xác nhận token chưa hết hạn và chưa bị thu hồi.

## 3. Resource được xác định ở giai đoạn nào?

Có hai thời điểm dễ bị trộn lẫn:

1. **Khi phát hành token:** Client và AS xác định resource mà access token sẽ được dùng, scope được cấp, thời hạn và các ràng buộc khác.
2. **Khi introspection:** RS đang xử lý một request đưa token đến AS để xác minh trạng thái và metadata đã được cấp.

RFC 8707 định nghĩa tham số `resource` để chỉ định resource **trong authorization request hoặc token request ở các trường hợp hỗ trợ**. Ví dụ minh họa token request:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders-api.example.test
```

Nếu AS chấp nhận grant và resource theo chính sách, access token nhận được có thể được ràng buộc với `orders-api`. Việc Client gửi tham số `resource` **không buộc AS phải cấp token cho URL tùy ý**. AS phải xác minh resource hợp lệ, quyền của Client và các giới hạn grant.

**Không nhầm tham số `resource` của RFC 8707 với tham số chuẩn của introspection.** Theo RFC 7662, body introspection có `token` (bắt buộc) và `token_type_hint` (tùy chọn). Tham số `resource` **không phải tham số introspection chuẩn được RFC 7662 định nghĩa**. Nếu một AS cung cấp extension để RS gửi thêm resource identifier, đó là **hợp đồng riêng**, cần tài liệu, xác thực và kiểm thử; không dựa vào extension không có trong cấu hình.

Một AS có thể hỗ trợ token cho một hoặc nhiều audience tùy chính sách. Thiết kế nhiều audience hợp lệ đòi hỏi mọi RS liên quan kiểm tra đúng phần audience của mình, scope cần thiết và phân quyền trên dữ liệu. Không dùng token quá rộng chỉ để giảm số lần lấy token.

## 4. Dòng dữ liệu: cùng token, hai Resource Server khác nhau

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api (RS)
    participant B as billing-api (RS)
    participant A as Authorization Server
    Note over C: Có opaque token dành cho orders-api
    C->>O: GET /orders/42 + Bearer token
    O->>A: POST /introspect (token), xác thực là orders-api
    A-->>O: active và metadata theo chính sách
    O->>O: Kiểm tra aud=orders-api, scope=orders.read, quyền bản ghi
    O-->>C: 200 nếu được phép
    C->>B: GET /invoices/7 + cùng token
    B->>A: POST /introspect (token), xác thực là billing-api
    alt AS không công bố token là active cho billing-api
        A-->>B: active: false
    else AS trả trạng thái active kèm audience đã cấp
        A-->>B: active: true, aud=orders-api
    end
    B->>B: Không có bằng chứng token dành cho billing-api
    B-->>C: Từ chối access token
```

Sơ đồ thể hiện **hai cách phản hồi có thể có tùy chính sách AS**, không phải quy tắc rằng mọi AS bắt buộc trả `active: false` cho RS sai audience. Một AS có thể trả `active: true` và trường `aud`; khi đó **RS phải tự chặn audience mismatch**. Một AS khác có thể không công bố token đó là active cho caller không được phép.

Kết quả an ninh cần giống nhau: **billing-api không được phục vụ resource bằng token chỉ dành cho orders-api**. Với opaque token, không thể phân biệt đúng sai bằng tiền tố chuỗi; phải dựa vào AS/cơ chế xác minh tin cậy và chính sách của RS.

## 5. Cách RS gọi introspection an toàn

RS gọi endpoint introspection của AS bằng HTTPS, sử dụng phương thức xác thực mà AS đã đăng ký cho RS (ví dụ client authentication, mTLS hoặc phương thức phù hợp khác). Ví dụ:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_orders_A&token_type_hint=access_token
```

Điểm cần nhớ:

- **`token`** là access token được Client gửi tới RS và RS cần xác minh.
- **`Authorization: Basic ...`** trong ví dụ là credential **của RS đối với AS**, không phải Client access token. Cách xác thực thực tế có thể khác.
- **`token_type_hint=access_token`** chỉ là gợi ý để AS tra cứu; không xác nhận token thuộc loại access token hay phù hợp với RS.
- RS chỉ gọi URL introspection **đã cấu hình tin cậy**, không lấy URL từ token hoặc request của Client. Cần kiểm tra chứng chỉ TLS và tránh chuyển tiếp credential qua redirect tới host lạ.
- Header và body chứa credential/token phải được loại bỏ hoặc che khỏi log, trace và các hệ thống giám sát.

### Vì sao RS cần danh tính riêng tại AS?

AS có thể xác định **RS nào đang introspect** dựa vào credential đáng tin cậy, rồi hạn chế việc truy vấn/tiết lộ metadata theo resource được RS bảo vệ. Nếu một RS có quyền introspect mọi token thuộc mọi API, thông tin cấp quyền và danh tính người dùng có thể bị lộ rộng hơn mức cần thiết.

Một thiết kế tốt xem **quyền gọi introspection** như một quyền riêng cần đăng ký/kiểm soát. Không nên coi việc “biết một opaque token” tự động cấp quyền tra cứu tất cả metadata của token đó.

## 6. Phản hồi introspection cho từng resource

Ví dụ AS cho phép `orders-api` introspect token và trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "dashboard-client",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

`exp` ở trên là Unix timestamp **minh họa**, không phải giá trị cần dùng trong cấu hình thật. RFC 7662 yêu cầu phản hồi introspection thành công phải có `active`; các trường khác **tùy loại token và chính sách AS**, có thể thiếu. RS phải xác định **tập metadata bắt buộc theo hợp đồng**, không mặc định trường thiếu tương đương “không bị giới hạn”.

Nếu AS không công bố token là active cho caller:

```json
{
  "active": false
}
```

`active: false` **không khẳng định một nguyên nhân duy nhất**. Nó có thể biểu thị token không tồn tại, hết hạn, bị thu hồi hoặc không được coi là active trong ngữ cảnh bên đang hỏi. Không hiển thị nguyên nhân nhạy cảm cho Client chỉ dựa vào giá trị này.

### Hai điểm thường bị hiểu nhầm

**HTTP 200 từ introspection không đồng nghĩa token hợp lệ.** AS có thể trả `HTTP 200` cùng `{"active": false}`: request introspection được xử lý thành công, nhưng token không thể dùng.

**HTTP 401 tại endpoint introspection không đồng nghĩa Client access token sai.** AS có thể trả lỗi do **chính credential của RS** không hợp lệ; RS phải xử lý như sự cố xác minh/hạ tầng, không tự ghi đè thành `active: false` hoặc cho qua.

## 7. Hai lớp kiểm tra: quyền introspect và quyền sử dụng API

Để không nhầm lẫn, chia quyết định thành hai lớp:

| Lớp | Bên kiểm tra | Câu hỏi | Kết quả không đạt |
| --- | --- | --- | --- |
| **Quyền introspect** | AS | RS/caller có được phép kiểm tra token và xem metadata không? | AS không tiết lộ metadata; lỗi xác thực hoặc `active: false` theo hợp đồng |
| **Token còn hoạt động** | AS | Token tồn tại, chưa hết hạn, chưa bị thu hồi và thỏa các điều kiện AS định nghĩa? | `active: false` |
| **Đúng resource/audience** | RS, dựa trên dữ liệu tin cậy | Token này có dành cho API hiện tại không? | Từ chối token |
| **Đủ scope** | RS | Token có quyền cho route/phương thức HTTP hiện tại không? | Từ chối thao tác |
| **Đúng chủ thể và tài nguyên** | RS | Chủ thể/Client có được xem bản ghi cụ thể không? | Từ chối thao tác |

AS có thể chủ động giới hạn token theo resource ở **cả giai đoạn phát hành và introspection**. Nhưng RS vẫn phải xác minh audience và quyền theo hợp đồng. Một thiết kế chỉ dựa vào `active: true` mà không xét audience là thiếu ranh giới tin cậy.

Ví dụ cùng scope `read` dùng cho hai API: `orders-api` và `billing-api`. Nếu RS chỉ kiểm tra `read`, một token của API khác có thể bị sử dụng nhầm. Scope **không thay thế audience**, nhất là khi tên scope dùng chung giữa các dịch vụ.

## 8. Phân tích audience theo cách không mở quyền ngoài ý muốn

Một phản hồi introspection có thể biểu diễn `aud` dạng chuỗi hoặc danh sách, tùy AS và hợp đồng. RS nên chuẩn hóa cú pháp được cho phép và đối chiếu **định danh chính xác**, không tìm chuỗi con:

```text
resource_server_expected_audience = "https://orders-api.example.test"

function audience_matches(aud):
    if aud is an allowed string:
        return aud == resource_server_expected_audience
    if aud is an allowed list of strings:
        return resource_server_expected_audience in aud
    return false
```

Những kiểu kiểm tra sai:

```text
SAI:  aud.includes("orders-api")
SAI:  aud.startsWith("https://orders-api.example.test")
SAI:  active == true -> bỏ qua aud
SAI:  aud thiếu -> cho phép tất cả các API
```

Một URL như `https://orders-api.example.test.evil.invalid` chứa chuỗi `orders-api` nhưng không phải đối tượng nhận token. Định danh audience cần được định nghĩa rõ và so khớp theo hợp đồng; không tùy tiện chuẩn hóa hay bỏ phần path/port khi hệ thống dùng các phần đó làm định danh.

Nếu hợp đồng bắt buộc `aud` nhưng phản hồi introspection không có `aud`, RS **phải từ chối** vì không có bằng chứng token được cấp cho mình. Nếu một AS không cung cấp trường `aud`, chỉ dùng cơ chế khác để chứng minh resource binding khi **đã được thiết kế và thỏa thuận rõ ràng**; không suy đoán từ token string hoặc tên Client.

## 9. Scope theo resource và phân quyền trên từng bản ghi

Ngay cả khi audience đúng, RS cần kiểm tra scope và quyền dữ liệu:

| Request | Audience bắt buộc | Scope bắt buộc | Quyết định thêm của RS |
| --- | --- | --- | --- |
| `GET /orders/42` | `orders-api` | `orders.read` | Người gọi được đọc đơn hàng 42 |
| `POST /orders` | `orders-api` | `orders.write` | Người gọi có quyền tạo đơn trong tổ chức đó |
| `GET /invoices/7` | `billing-api` | `billing.read` | Người gọi được xem hóa đơn 7 |
| `POST /refunds` | `billing-api` | `billing.refund` | Phạm vi hoàn tiền, vai trò, giới hạn nghiệp vụ |

Trong RFC 7662, `scope` thường là chuỗi có các scope được ngăn bằng dấu cách. RS phải so khớp **chính xác từng scope**, không dùng tìm chuỗi con. Ví dụ `orders.readonly` **không bằng** `orders.read`.

Ví dụ:

```text
token_scope = "orders.read orders.list"
allowed = split_on_spaces(token_scope)

assert "orders.read" in allowed
assert "orders.write" not in allowed
```

Nếu người dùng có `orders.read` nhưng không phải chủ sở hữu đơn hàng số 42, RS vẫn từ chối. **Introspection không thay thế authorization nghiệp vụ**; nó chỉ cung cấp trạng thái và thuộc tính token đã được AS xác minh.

## 10. Cache introspection phải xét ngữ cảnh Resource Server

Lời gọi introspection qua mạng có thể tốn latency, nên RS thường cache phản hồi `active: true` trong thời gian ngắn. Tuy nhiên, khi AS cho phép **phản hồi khác nhau tùy caller hoặc resource**, cache không thể chỉ dùng token làm khóa toàn cục mà bỏ qua ngữ cảnh.

Ví dụ hai RS dùng chung một tầng cache:

- `orders-api` introspect `otk_orders_A`, nhận `active: true` và metadata.
- `billing-api` dùng cùng chuỗi token, nhưng **không được phép dùng token đó**.
- Nếu tầng cache chỉ có key `hash(token)` và trả nguyên bản metadata của orders cho billing, nó có thể **làm rò metadata** và khiến lập trình viên bỏ sót audience check.

**Cache key** nên phân biệt tối thiểu các chiều ảnh hưởng tới kết quả xác minh: issuer/AS, token, danh tính RS hoặc ngữ cảnh quyền introspection, tenant khi áp dụng, và phiên bản chính sách nếu thay đổi chính sách làm kết quả khác nhau. Một khóa HMAC/fingerprint được bảo vệ có thể giúp tránh lưu raw token trong log hoặc giao diện quan sát; cache vẫn phải bảo vệ dữ liệu metadata.

### Ví dụ TTL cho kết quả dương

```text
if response.active is not exactly boolean true:
    do_not_authorize()

remaining_lifetime = response.exp - current_time   # nếu exp có sẵn
ttl = min(
    configured_positive_cache_ttl,
    remaining_lifetime,
    other_security_limits
)

if ttl <= 0:
    reject_or_skip_cache()
else:
    cache_for_correct_issuer_and_resource_context(ttl)
```

Nếu `exp` không có, RS phải tuân thủ hợp đồng với AS để chọn giới hạn bảo thủ hoặc không cache; nếu `exp` là bắt buộc theo chính sách RS thì phản hồi thiếu `exp` cần bị từ chối. **Không cache một token vượt thời điểm hết hiệu lực**.

Cache `active: false` có thể được thiết kế với TTL ngắn nếu cần, nhưng đừng nhầm nó với lỗi mạng/`5xx`. Một phản hồi lỗi hoặc không rõ trạng thái **không phải** bằng chứng token còn hoạt động hay không hoạt động. Cũng không được lấy kết quả introspection của **token cũ** rồi gán cho **token mới** sau khi Client refresh.

## 11. Thu hồi token và độ trễ cập nhật theo resource

AS có thể thu hồi một token hoặc grant trước thời điểm hết hạn. Nhưng nếu `orders-api` đang cache `active: true`, nó có thể chưa phát hiện thu hồi ngay lập tức. `billing-api` có thể có trạng thái cache khác. Sự khác biệt này đặc biệt quan trọng nếu chính sách thu hồi áp dụng cho **nhiều RS**.

```mermaid
sequenceDiagram
    autonumber
    participant O as orders-api
    participant B as billing-api
    participant A as Authorization Server
    O->>A: Introspect token X
    A-->>O: active true, aud=orders-api
    Note over O: Cache dương TTL 20 giây
    Note over A: Token X bị thu hồi
    O->>O: Cache có thể vẫn còn hạn
    B->>A: Introspect token X
    A-->>B: active false hoặc metadata không cho phép sử dụng
    Note over O: TTL hết, hoặc nhận invalidation
    O->>A: Introspect lại token X
    A-->>O: active false
```

**TTL 20 giây chỉ minh họa.** Với nhiều tầng cache, replication lag và hàng đợi sự kiện, thời gian RS ngừng chấp nhận token phải được **đo end-to-end**: từ khi AS ghi nhận thu hồi đến lần cuối RS còn cho phép request. Không chỉ đo thời điểm một database row thay đổi.

Nếu có yêu cầu “mọi RS ngừng chấp nhận trong tối đa 10 giây”, TTL, đồng bộ trạng thái và khả năng nhận sự kiện invalidation đều phải được thiết kế để thỏa ngân sách tổng. Không thể đặt TTL 10 giây rồi bỏ qua thời gian truyền tin và độ lệch giữa các instance.

Với một token nhiều audience, AS cũng cần xác định thu hồi là **toàn token/grant** hay có chính sách ràng buộc khác; một thay đổi quyền trên resource cần được phản ánh bằng cơ chế cấp token và xác minh rõ ràng. **Không suy ra một trường `active` chung có thể diễn đạt mọi trạng thái quyền chi tiết** khi kiến trúc phức tạp.

## 12. Tính riêng tư: mỗi resource chỉ nên biết điều cần thiết

Introspection có thể trả metadata như `sub`, `client_id`, `scope`, `aud` và thời hạn. Ngay cả khi opaque token không nhúng thông tin cá nhân, **phản hồi introspection vẫn có thể làm lộ dữ liệu** nếu AS công bố quá rộng.

| Nhu cầu của RS | Dữ liệu tối thiểu có thể cần | Dữ liệu không nên mặc định công bố |
| --- | --- | --- |
| Kiểm tra còn hoạt động | `active` và hạn sử dụng theo hợp đồng | Lý do thu hồi nội bộ, nhật ký bảo mật |
| Chứng minh token dành cho mình | `aud`, thông tin issuer tin cậy | Danh sách chi tiết về các API khác không cần thiết |
| Kiểm tra loại thao tác | Scope phù hợp với resource của RS | Toàn bộ các role/policy của tổ chức |
| Kiểm tra chủ thể khi truy cập dữ liệu | `sub` hoặc định danh pseudonymous phù hợp | Email, số điện thoại, hồ sơ người dùng đầy đủ |

AS cần **xác thực và phân quyền RS đang introspect**, chỉ tiết lộ những trường và trạng thái cần thiết. Nếu một RS không được phép biết token thuộc người dùng nào hoặc có thuộc tài nguyên khác không, không gửi metadata đó chỉ vì nó có quyền gọi endpoint.

Một thiết kế có thể sử dụng `sub` riêng theo audience/resource nếu cần tránh liên kết người dùng giữa các API, nhưng đó là **quyết định kiến trúc định danh**, không phải tính năng tự động được RFC 7662 bảo đảm. Mỗi RS phải có cách ánh xạ và phân quyền nghiệp vụ hợp lệ theo hợp đồng.

Không đưa token, credential introspection hoặc JSON phản hồi đầy đủ vào log/tracing. Nếu cần liên kết sự kiện, dùng request ID hoặc fingerprint/HMAC nội bộ được bảo vệ và giới hạn thời gian lưu.

## 13. Khi một Resource Server không liên hệ được Authorization Server

Một ưu điểm của introspection là AS có thể phản ánh trạng thái thu hồi khi được hỏi lại; đánh đổi là những cache miss của RS có thể phụ thuộc vào AS và mạng.

| Tình huống | Hành vi an toàn của RS | Ghi chú |
| --- | --- | --- |
| Introspection HTTP `200`, `active: true`, đúng audience/scope | Tiếp tục kiểm tra quyền trên dữ liệu | Có thể cache hợp lệ theo TTL |
| HTTP `200`, `active: false` | Từ chối token | Không suy đoán nguyên nhân cụ thể |
| `active: true` nhưng sai `aud` | Từ chối token | Không chấp nhận token dành cho RS khác |
| Metadata thiếu audience/claim bắt buộc | Từ chối token | Không mở rộng quyền do thiếu dữ liệu |
| AS từ chối credential introspection của RS | Báo sự cố xác minh, không cho qua | Phân biệt lỗi RS–AS và lỗi access token của Client |
| Timeout/`5xx` và không có cache còn hạn | **Fail closed**, có thể trả `503` theo hợp đồng | Không trả `active: true` giả |
| Có cache dương còn hạn và chính sách cho phép | Có thể dùng bản cache hợp lệ, kiểm tra quyền tiếp | Phải bảo đảm cache đúng ngữ cảnh resource |
| Cache dương đã hết TTL, AS vẫn lỗi | Không gia hạn TTL ngầm | Có thể giảm khả dụng nhưng tránh cấp quyền không có bằng chứng |

RS nên cấu hình timeout hữu hạn, connection pooling, giới hạn retry kèm backoff/jitter, giới hạn concurrency và cơ chế **single-flight** khi nhiều request cùng token gặp cache miss. Điều này giúp tránh làm AS quá tải hoặc tạo **retry storm** khi AS đang gián đoạn.

### Mã HTTP trả cho Client khác mã HTTP của introspection endpoint

- RS thường trả **401 Unauthorized** cho access token không hợp lệ, có thể kèm `WWW-Authenticate: Bearer error="invalid_token"` theo RFC 6750.
- Với token hợp lệ nhưng thiếu scope, RS thường trả **403 Forbidden**, có thể kèm `error="insufficient_scope"`.
- Khi RS không thể xác minh token vì AS gián đoạn và không có cache hợp lệ, **503 Service Unavailable** hoặc lỗi hạ tầng phù hợp giúp tránh hiểu nhầm thành phiên người dùng không hợp lệ.

Nếu AS trả `401` tại introspection vì credential của RS sai, **đừng sao chép `401` đó như bằng chứng token Client không hợp lệ**. Hãy phân loại và xử lý lỗi hạ tầng đúng.

## 14. Giả mã triển khai xác minh theo resource

Mã sau minh họa luồng quyết định, **không phải thư viện hoàn chỉnh**. Những hàm giao tiếp, cache, xác thực và xử lý lỗi là giao diện giả định.

```javascript
async function authorizeRequest(request, resourceId, requiredScope) {
  const token = parseBearerAuthorization(request.headers.authorization);
  if (!token) return unauthorizedBearer();

  // Audience phải lấy từ cấu hình của RS, không lấy từ Client.
  const trustedIssuer = "https://auth.example.test";
  const expectedAudience = "https://orders-api.example.test";
  const rsIdentity = "orders-api";
  const tenantContext = resolveTrustedTenantContext(request);

  // Phân biệt kết quả theo token, issuer, RS và tenant khi cần.
  const key = protectedCacheKey({
    token, trustedIssuer, expectedAudience, rsIdentity, tenantContext
  });

  let metadata = verifiedIntrospectionCache.getIfUnexpired(key);
  if (!metadata) {
    try {
      // POST form-urlencoded tới AS tin cậy, dùng credential RS.
      metadata = await introspectWithConfiguredAS(token, rsIdentity);
      if (typeof metadata?.active !== "boolean") {
        throw new Error("invalid_introspection_response");
      }
    } catch (error) {
      reportFailureWithoutCredentials(error);
      return serviceUnavailable();  // Không cấp quyền
    }
    if (metadata.active === true) {
      verifiedIntrospectionCache.putWithBoundedTTL(key, metadata);
    }
  }

  if (metadata.active !== true) return invalidToken();
  if (!issuerAndTimeValid(metadata, trustedIssuer)) return invalidToken();
  if (!exactAudienceMatch(metadata.aud, expectedAudience)) return invalidToken();
  if (!parseScopeSet(metadata.scope).has(requiredScope)) {
    return insufficientScope(requiredScope);
  }
  if (!(await canAccessBusinessResource(metadata, resourceId))) {
    return forbiddenByBusinessPolicy();
  }
  return executeProtectedOperation(request, resourceId);
}
```

Với thực tế sản xuất, cần bổ sung xác minh ràng buộc bên gửi nếu có (ví dụ mTLS/DPoP theo hợp đồng), giới hạn kích thước token/response, xử lý response sai kiểu, kiểm tra cấu hình TLS, tenant isolation, expiry và lỗi cache. **Không tin `active` nếu phản hồi không đến từ AS được xác thực.**

Pseudocode cũng không thay thế việc kiểm tra rằng **AS cho phép chính RS này introspect token**. Đó là phần kiểm soát ở phía AS, phải được cấu hình/kiểm thử độc lập.

## 15. Kịch bản kiểm thử ba resource

Giả sử hệ thống có `orders-api`, `billing-api` và `profile-api`. AS cấp `token_O` chỉ cho `orders-api` và `token_B` chỉ cho `billing-api`.

| Kịch bản | Caller introspection | Token | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| Đơn hàng hợp lệ | `orders-api` | `token_O` | Metadata cho đúng audience; RS tiếp tục kiểm tra scope/quyền |
| Dùng nhầm token đơn hàng ở hóa đơn | `billing-api` | `token_O` | Dù `active:true` hay `active:false`, billing **không được cho phép** |
| Dùng nhầm token hóa đơn ở hồ sơ | `profile-api` | `token_B` | Không cho phép; không rò metadata không cần thiết |
| Caller không xác thực | RS không có credential hợp lệ | `token_O` | AS từ chối introspection/không lộ metadata |
| Token đã hết hạn | `orders-api` | `token_O` | AS phản ánh trạng thái không hoạt động; RS chặn |
| Token bị thu hồi | `orders-api` | `token_O` | Đo thời gian RS ngừng chấp nhận, kể cả cache |
| Token đúng audience nhưng thiếu scope | `orders-api` | `token_O` | Route yêu cầu `orders.write` bị từ chối |
| Đúng audience, đủ scope nhưng sai chủ sở hữu | `orders-api` | `token_O` | Kiểm tra bản ghi vẫn từ chối |
| Introspection thiếu `aud` bắt buộc | `orders-api` | `token_O` | RS fail closed theo hợp đồng |
| Cache chia sẻ giữa hai RS | Cả `orders-api` và `billing-api` | `token_O` | Cache không trả nhầm quyền hoặc metadata giữa caller |
| AS timeout/`5xx` | Bất kỳ RS nào | Token bất kỳ | Không cho phép khi không có cache còn hạn |
| Client xin `resource` ngoài danh sách cho phép | Client tại token endpoint | Grant hợp lệ | AS không cấp token cho resource tùy ý |
| Token nhiều audience được cấp có chủ đích | Hai RS được cấp quyền | Token đa audience | Mỗi RS xác minh audience, scope và quyền riêng |
| Đổi chính sách/tenant | RS nhiều tenant | Token tenant A | Không dùng metadata cache của tenant A cho tenant B |

Đặc biệt, test nên dùng **credential introspection khác nhau cho từng RS** để chứng minh rằng AS có thể giới hạn quyền hỏi token và trả metadata theo đúng ngữ cảnh. Nếu cùng một token được dùng sai RS, **tổng thể hệ thống phải chặn** dù nội dung `active` riêng lẻ không giống nhau giữa các AS.

## 16. Tình huống thiết kế: Client gọi cả đơn hàng và hóa đơn

Một ứng dụng thương mại có hai chức năng: xem đơn hàng và xem hóa đơn. Client được phép yêu cầu token cho cả hai API, nhưng **hai loại dữ liệu có rủi ro khác nhau**.

Một thiết kế có thể là:

1. Client yêu cầu AS cấp **token O** cho resource `orders-api` với scope `orders.read`.
2. Client yêu cầu AS cấp **token B** cho resource `billing-api` với scope `billing.read`, theo grant và chính sách phù hợp.
3. Khi gọi `orders-api`, Client dùng token O; khi gọi `billing-api`, Client dùng token B.
4. Mỗi RS xác thực với introspection endpoint bằng credential của chính mình; AS chỉ trả metadata được phép.
5. Mỗi RS kiểm tra audience và scope chính xác, đồng thời kiểm tra quyền trên dữ liệu nghiệp vụ.
6. Token O bị thu hồi hoặc hết hạn không phải lý do tự động chấp nhận token B; hiệu lực từng token và grant liên quan phải được AS quản lý theo chính sách.

Cách này tạo ranh giới rõ giữa hai API nhưng làm tăng nhu cầu quản lý token ở Client. Một token nhiều audience cũng có thể được AS cấp nếu kiến trúc cho phép, nhưng phạm vi lộ khi token bị đánh cắp có thể rộng hơn và từng RS phải hiểu đúng các quyền tương ứng. **Không có quy tắc rằng mọi hệ thống phải phát chính xác một token trên một RS**; lựa chọn phải dựa trên threat model, trải nghiệm và chính sách cấp quyền.

Khi thiết kế, hãy ghi rõ trong hợp đồng:

- Resource identifier của từng RS là gì và đối chiếu audience như thế nào.
- AS có phân biệt caller introspection và lọc metadata không.
- RS cần những trường nào (`aud`, `scope`, `exp`, `iss`...) để ra quyết định.
- Cache introspection có được chia sẻ giữa RS không; key và quyền truy cập cache ra sao.
- Giới hạn trễ thu hồi, timeout introspection và cách thông báo lỗi khi AS gián đoạn.

## 17. Những nhầm lẫn cần tránh

1. **“`active: true` có nghĩa token sử dụng được ở mọi API.”** Sai: cần audience/resource binding và quyền phù hợp.
2. **“Có scope `orders.read` là đủ để gọi `billing-api`.”** Sai: scope và audience là hai ràng buộc khác nhau.
3. **“Tham số `resource` là tham số bắt buộc của RFC 7662 introspection.”** Sai: `resource` là tham số của RFC 8707 ở bước xin/cấp token; introspection có `token` và hint tùy chọn.
4. **“AS bắt buộc trả `active:false` nếu RS sai audience.”** Không bắt buộc trong mọi thiết kế: AS có thể trả `active:true` với `aud` và RS phải tự từ chối.
5. **“RS cứ biết opaque token là được introspect mọi thứ.”** Sai: AS phải kiểm soát bên được phép hỏi và metadata được công bố.
6. **“Scope chung `read` áp dụng giống nhau ở mọi resource.”** Không mặc nhiên: phải xem audience và chính sách từng RS.
7. **“Cache theo token là đủ cho mọi RS.”** Sai khi kết quả phụ thuộc caller, issuer, tenant hoặc chính sách.
8. **“Không có `aud` nghĩa token dùng được ở mọi nơi.”** Sai nếu hợp đồng bảo mật yêu cầu audience.
9. **“Thu hồi ở AS được mọi RS nhận ngay lập tức.”** Không khi còn cache và độ trễ đồng bộ.
10. **“AS timeout thì cứ trả 200 cho Client.”** Sai: không có bằng chứng token hợp lệ phải từ chối an toàn.

## 18. Câu hỏi tự kiểm tra

1. Vì sao introspection theo resource phải quan tâm cả **danh tính RS đang hỏi** lẫn **audience của token**?
2. Khi AS trả `active:true` cho token có `aud=orders-api`, `billing-api` được dùng token đó không? Vì sao?
3. `resource` của RFC 8707 xuất hiện ở bước nào? Nó có phải tham số bắt buộc trong RFC 7662 không?
4. Vì sao tên scope `read` dùng chung ở nhiều API làm kiểm tra audience càng quan trọng?
5. Nếu AS chỉ trả `active:false` cho billing-api, RS có suy ra chính xác token đã hết hạn hay bị thu hồi không?
6. Khi RS không được xác thực tại introspection endpoint, AS phải bảo vệ điều gì?
7. Cache introspection chia sẻ giữa các RS cần phân biệt những ngữ cảnh nào?
8. Nếu `exp` không được AS trả, RS nên quyết định cache thế nào?
9. Token còn active và đúng audience, nhưng thiếu scope cho `POST /orders`: RS nên làm gì?
10. Token đủ scope `orders.read`, nhưng người dùng không có quyền với đơn hàng 42: ai chịu trách nhiệm chặn?
11. Vì sao phải đo trễ thu hồi **end-to-end ở từng RS**, thay vì chỉ xác nhận AS đã ghi trạng thái revoke?
12. Khi AS bị lỗi mạng và cache đã hết hạn, RS cần hành động thế nào?

**Ghi nhớ:** **Introspection theo resource** là việc dùng phản hồi introspection trong đúng ngữ cảnh **Resource Server đang hỏi và resource mà token được phát hành cho**. AS có thể giới hạn quyền introspect, metadata công bố và ràng buộc resource khi cấp token; RS phải tự xác minh **`active`, issuer, audience, scope, thời hạn và quyền trên dữ liệu**. Đừng nhầm tham số `resource` của **RFC 8707** với tham số chuẩn của **RFC 7662**. Cache phải phân biệt ngữ cảnh RS/issuer/tenant và có TTL phù hợp với thu hồi; khi không xác minh được, hệ thống phải **không cấp quyền**.
