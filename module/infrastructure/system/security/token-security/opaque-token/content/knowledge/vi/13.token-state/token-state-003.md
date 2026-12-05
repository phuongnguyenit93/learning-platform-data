# Trạng thái revoked

## 1. Revoked có nghĩa là gì trong hệ thống opaque token?

Trong OAuth 2.0, **access token** là credential mà client trình cho **Resource Server (RS)** để truy cập API. **Authorization Server (AS)** phát hành token và quản lý chính sách cấp quyền. Với kiểu **opaque reference token** thường gặp, chuỗi access token là một giá trị khó đoán; AS duy trì bản ghi mô tả hiệu lực, scope, audience, thời hạn và các liên kết tới grant hoặc client.

Một token ở trạng thái **revoked** là token đã bị **thu hồi hiệu lực trước hoặc không phụ thuộc vào thời điểm hết hạn thông thường**, theo chính sách của AS. Kể từ thời điểm thu hồi có hiệu lực tại nguồn trạng thái, token **không được tiếp tục được AS xem là token đang hoạt động**.

Ví dụ:

~~~text
Token A:
  subject      = user-42
  client       = shop-web
  audience     = https://api.example.com/orders
  scope        = orders.read
  issued_at    = 10:00
  expires_at   = 10:15

10:05: Quản trị viên thu hồi Token A vì phát hiện rò rỉ.
10:06: Token A chưa hết hạn nhưng đã bị revoked.
~~~

Nếu Orders API gọi **introspection** sau khi AS đã ghi nhận thu hồi và trạng thái được đọc nhất quán, AS phải không còn xác nhận token này đang hoạt động. Theo RFC 7662, phản hồi thích hợp là:

~~~json
{"active": false}
~~~

**Lưu ý:** `revoked` thường là **trạng thái hoặc dấu thời gian nội bộ**, không phải trường bắt buộc trong phản hồi OAuth introspection. RS dựa vào kết quả xác minh và các điều kiện chấp nhận token, chứ không giả định AS phải trả `"revoked": true`.

Trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, hiểu trạng thái revoked giúp thiết kế hệ thống xác thực opaque token an toàn khi có scope/audience, token hết hạn, thu hồi thủ công hoặc tự động, introspection, caching và lỗi hạ tầng.

## 2. Phân biệt revoked, expired, inactive và invalid

Những thuật ngữ này liên quan nhưng **không hoàn toàn đồng nghĩa**.

| Thuật ngữ | Ý nghĩa | Ví dụ | Kết quả introspection thường thấy |
| --- | --- | --- | --- |
| **Active** | Token đang được AS chấp nhận theo chính sách và ngữ cảnh xác minh | Token được cấp, chưa hết hạn, chưa bị thu hồi | `active: true` khi caller được phép nhận kết quả |
| **Revoked** | AS đã áp dụng quyết định thu hồi token hoặc grant liên quan | Người dùng đăng xuất và chính sách thu hồi token | `active: false` |
| **Expired** | Token đã qua hạn hiệu lực | `now >= expires_at` | `active: false` |
| **Not yet active** | Token chưa tới thời điểm bắt đầu hiệu lực nếu có ràng buộc `nbf` | Token có `nbf` ở tương lai | `active: false` theo chính sách hiệu lực |
| **Unknown/invalid** | AS không nhận diện token hoặc dữ liệu token không hợp lệ | Chuỗi giả mạo ngẫu nhiên | `active: false` |
| **Inactive** | Khái niệm tổng quát: AS **không xác nhận đang hoạt động** cho caller | Hết hạn, thu hồi, không tồn tại hoặc không được tiết lộ trạng thái | `active: false` |

**Revoked là một nguyên nhân khiến token inactive**, nhưng không phải mọi token inactive đều đã bị thu hồi. Đặc biệt, AS có thể trả `active:false` khi caller không được phép biết trạng thái của token; RS **không thể suy ra lý do thu hồi** chỉ từ Boolean này.

Một token có thể **vừa revoked vừa expired** nếu mô hình dữ liệu lưu cả cờ thu hồi lẫn thời hạn. Trong sơ đồ trạng thái thường đơn giản hóa thành các nhánh kết thúc; đó là **mô hình logic**, không bắt buộc AS phải lưu một enum loại trừ lẫn nhau.

### Sơ đồ vòng đời logic

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS cấp token hợp lệ
    Active --> Revoked: Thu hồi trước hạn
    Active --> Expired: Đạt expires_at
    Active --> Disabled: Grant/client không còn được phép
    Revoked --> [*]
    Expired --> [*]
    Disabled --> [*]
~~~

Khi token đã revoked, thông lệ an toàn là **không kích hoạt lại cùng một bearer token**. Nếu người dùng hoặc client lại được cấp quyền, AS nên phát hành **token mới** theo grant và chính sách hiện hành thay vì bật lại chuỗi token cũ có thể đã bị lộ.

## 3. Revocation là quyết định của AS, không phải tín hiệu từ client

Client không thể tự đánh dấu token là hợp lệ bằng cách gửi:

~~~http
Authorization: Bearer <opaque-token>
X-Token-State: active
~~~

Header `X-Token-State` trong ví dụ là dữ liệu tự khai báo và **không có giá trị xác thực**. Tương tự, một client gửi `status=revoked` lên API không làm cho mọi bản sao trạng thái tại AS bị cập nhật. **AS phải xác minh quyền của bên yêu cầu thu hồi và ghi nhận thay đổi theo cơ chế đáng tin cậy.**

Nguồn ra quyết định thu hồi có thể gồm:

- Người dùng hủy quyền truy cập hoặc thực hiện đăng xuất, **khi hệ thống định nghĩa logout dẫn tới thu hồi token**.
- Client hợp lệ yêu cầu revoke một access token hoặc refresh token.
- Quản trị viên vô hiệu hóa grant, phiên hoặc credential theo quy trình.
- AS phát hiện refresh token replay, token bị rò rỉ, client bị xâm phạm hoặc hành vi bất thường.
- Chính sách an ninh mới yêu cầu vô hiệu hóa token đã cấp.

**Đăng xuất không mặc nhiên đồng nghĩa access token bị thu hồi trong mọi hệ thống OAuth 2.0.** Việc logout, kết thúc phiên Identity Provider, hủy grant và thu hồi access token là các thao tác có liên quan nhưng **phạm vi hiệu lực khác nhau**; phải được thiết kế rõ.

### Ai chịu trách nhiệm ở từng bước?

| Thành phần | Trách nhiệm |
| --- | --- |
| **Client** | Giữ token an toàn; khi cần gửi yêu cầu thu hồi qua endpoint hợp lệ và ngừng sử dụng token đã bỏ |
| **Authorization Server** | Xác thực caller, quyết định phạm vi thu hồi, cập nhật trạng thái/token family, trả introspection nhất quán theo chính sách |
| **Token/Grant Store** | Bảo đảm tính toàn vẹn, khả dụng và nhất quán của bản ghi trạng thái, hạn dùng và quan hệ grant |
| **Resource Server** | Xác minh token qua introspection hoặc cache hợp lệ, từ chối token inactive và kiểm tra scope/audience/quyền dữ liệu |
| **Gateway/Cache** | Không giữ bản sao token/kết quả xác minh lâu hơn chính sách; thực thi invalidation nếu có |

## 4. Thu hồi theo RFC 7009: Token Revocation Endpoint

**RFC 7009 — OAuth 2.0 Token Revocation** định nghĩa cách client yêu cầu AS vô hiệu hóa một token. Endpoint này là **khả năng được AS cung cấp theo đặc tả**, không phải client được phép ghi trực tiếp vào Token Store.

Ví dụ confidential client `shop-backend` muốn thu hồi token:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

Điểm cần chú ý:

1. **HTTPS/TLS** bảo vệ token và credential khi truyền; không đặt token vào query string/URL.
2. AS xác thực client khi thích hợp và xác minh quyền yêu cầu thu hồi token/grant. Public client và confidential client có cơ chế nhận diện/xác thực khác nhau.
3. `token` là tham số chứa token cần thu hồi. `token_type_hint` là **gợi ý tùy chọn** về loại token, không phải bằng chứng token hợp lệ.
4. AS tìm token, áp dụng chính sách thu hồi và ghi thay đổi **trước khi xác nhận hoàn tất theo cam kết của dịch vụ**.
5. Không để caller tùy ý dùng endpoint nhằm dò token của client khác, liệt kê chủ thể hoặc thực hiện thu hồi ngoài quyền.

### Phản hồi thành công và tính idempotent

Theo RFC 7009, nếu yêu cầu hợp lệ và token đã bị thu hồi **hoặc token đã không hợp lệ**, AS thông thường trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Kết quả HTTP 200 ở **revocation endpoint** **không phải** thông báo rằng token trước đó chắc chắn tồn tại hay còn active. Chủ ý không phân biệt token đã thu hồi và token không tồn tại giúp giảm rò rỉ thông tin.

Có thể diễn đạt tính **idempotent về kết quả mong muốn**:

~~~text
revoke(A)  -> 200
revoke(A)  -> 200   # A đã không còn hiệu lực
revoke(X)  -> 200   # X chưa từng tồn tại, nếu request/caller hợp lệ
~~~

Ví dụ không áp dụng cho request chưa được xác thực đúng hoặc vi phạm quy tắc endpoint; những trường hợp đó vẫn có thể nhận lỗi thích hợp. **HTTP 200 không có nghĩa mọi Resource Server đã xóa cache ngay tại cùng thời điểm**.

### Revocation endpoint và introspection endpoint không trả cùng ý nghĩa

| Endpoint | Mục đích | HTTP 200 có thể nghĩa là gì? |
| --- | --- | --- |
| **`POST /revoke`** (RFC 7009) | Yêu cầu vô hiệu hóa token | Yêu cầu hợp lệ được xử lý, kể cả khi token trước đó không hợp lệ |
| **`POST /introspect`** (RFC 7662) | Hỏi trạng thái token cho caller được phép | Phản hồi JSON `active:true` **hoặc** `active:false` |

Không dùng HTTP status riêng lẻ để quyết định token còn dùng được hay không. RS cần kiểm tra **Boolean `active`** cùng các điều kiện chấp nhận token.

## 5. Revocation có thu hồi cả refresh token hay không?

**Access token** và **refresh token** có chức năng khác nhau:

- **Access token** được trình cho RS để gọi API, thường có thời hạn ngắn.
- **Refresh token** được trình cho AS để xin access token mới, có vòng đời và mức bảo vệ riêng.

Khi thu hồi một token, **phạm vi ảnh hưởng** phải được AS định nghĩa. Ví dụ:

| Sự kiện | Mức thu hồi có thể áp dụng | Không nên giả định |
| --- | --- | --- |
| Revoke một access token | Chỉ token đó, hoặc cả grant/token liên quan theo chính sách | Không mặc định tất cả refresh token cùng client đều bị thu hồi |
| Revoke refresh token | Refresh token và, khi hỗ trợ/áp dụng, các access token dựa trên cùng grant | Không mặc định mọi grant khác của cùng người dùng đều bị xóa |
| Thu hồi grant/consent | Toàn bộ token thuộc grant được xác định | Không mặc định ảnh hưởng tất cả session/app của user |
| Phát hiện refresh token bị tái sử dụng | Thu hồi token family/grant theo chính sách chống replay | Không tiếp tục cấp token mới cho kẻ đang replay |
| Khóa confidential client | Ngăn cấp token mới; có thể thu hồi token liên quan | Đổi secret không tự làm mọi access token cũ thành inactive |

RFC 7009 yêu cầu Authorization Server hỗ trợ thu hồi **refresh token** và **khuyến nghị hỗ trợ thu hồi access token**; khi thu hồi refresh token, AS hỗ trợ thu hồi access token **nên vô hiệu hóa các access token dựa trên cùng authorization grant** theo điều kiện đặc tả. Trong sản phẩm cụ thể, tác động của việc revoke access token đến refresh token và token khác phải được **công bố theo chính sách**.

### Refresh token rotation và token family

Trong nhiều hệ thống, AS dùng **refresh token rotation**: mỗi lần refresh hợp lệ, một refresh token cũ được thay bằng token mới. Nếu token cũ bị **reuse** ngoài cửa sổ hợp lệ, AS có thể phát hiện replay và thu hồi **token family** hoặc grant để chặn chuỗi phát hành tiếp theo.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant AS as Authorization Server
    participant A as Kẻ giữ refresh token cũ
    C->>AS: Refresh token R1
    AS-->>C: Access token A2 + refresh token R2
    A->>AS: Dùng lại R1
    AS->>AS: Phát hiện reuse theo chính sách rotation
    AS->>AS: Đánh dấu token family/grant bị thu hồi
    AS-->>A: Từ chối refresh
    Note over C,AS: R2/A2 được xử lý theo chính sách thu hồi và khả năng phát hiện
~~~

Đây là **kịch bản minh họa**, không phải mọi lần dùng lại refresh token đều chắc chắn là tấn công; hệ thống phân tán cần thiết kế tránh refresh đồng thời gây báo động giả, đồng thời không tạo cửa sổ replay quá rộng.

## 6. AS lưu trạng thái revoked như thế nào?

OAuth 2.0 không bắt buộc AS dùng một schema dữ liệu. Với opaque reference token, có thể xây Token Store lưu:

~~~text
token_index = HMAC_SHA256(as_lookup_key, opaque_token)

TokenRecord {
    token_index
    client_id           = "shop-web"
    subject_id          = "user-42"
    grant_id            = "grant-42"
    granted_scopes      = ["orders.read"]
    audiences           = ["https://api.example.com/orders"]
    issued_at           = 10:00
    expires_at          = 10:15
    revoked_at          = null
    revocation_reason   = null
    version             = 7
}
~~~

Khi thu hồi ở 10:05, AS có thể thực hiện một **cập nhật trạng thái nguyên tử**:

~~~text
UPDATE TokenRecord
SET revoked_at = now,
    revocation_reason = "credential_exposure",
    version = version + 1
WHERE token_index = HMAC_SHA256(key, supplied_token)
  AND revoked_at IS NULL;
~~~

Đây là **mã giả dạng SQL**; cú pháp, schema và cơ chế lưu token thay đổi theo hệ thống. Dùng HMAC cho chỉ mục token là một lựa chọn bảo vệ, không phải yêu cầu RFC. Cần bảo vệ khóa, giới hạn quyền truy cập Token Store và tránh lưu bearer token nguyên dạng trong log.

**Bất biến quan trọng:**

1. Khi token đã được đánh dấu revoked, đường introspection **không được trả `active:true` từ bản ghi đã cập nhật**.
2. Thu hồi lặp lại không khiến token được kích hoạt lại.
3. Token hết hạn hoặc grant/client bị vô hiệu hóa cũng không được xem là active.
4. Metadata `scope`, `aud` hoặc `sub` không được trả cho caller không có quyền biết.
5. Quyết định thu hồi phải bền vững theo cam kết hệ thống, kể cả khi AS instance khởi động lại.

### Xóa bản ghi hay đánh dấu trạng thái?

AS có thể **xóa token** hoặc **giữ bản ghi với `revoked_at`** trong một khoảng thời gian:

| Cách xử lý | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| **Hard delete** | Introspection không tìm thấy token, giảm dữ liệu lưu lâu | Khó điều tra trạng thái/quan hệ grant; cần bảo đảm không khôi phục token từ replica/sao lưu |
| **Tombstone / revoked_at** | Dễ audit, chống hồi sinh trong replication, giữ chứng cứ trạng thái | Tăng dữ liệu và yêu cầu chính sách hạn lưu/bảo vệ |
| **Grant-level revocation** | Vô hiệu hóa một nhóm token liên quan | Mọi đường xác minh phải kiểm tra trạng thái grant; cache có độ trễ |

Không có một schema duy nhất tốt cho mọi hệ thống. Quan trọng là **mọi đường xác minh token đều tôn trọng quyết định thu hồi**, kể cả khi token record vẫn còn vật lý.

## 7. Introspection phải phản ánh trạng thái revoked như thế nào?

Resource Server gửi opaque access token tới AS qua **introspection endpoint đáng tin cậy**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

AS xác thực và phân quyền RS đang hỏi, tra trạng thái token/grant và trả kết quả.

### Trước khi thu hồi

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

### Sau khi thu hồi được áp dụng tại nguồn

~~~json
{"active": false}
~~~

**RFC 7662 chỉ bắt buộc trường `active` trong response introspection thành công**; các trường `scope`, `aud`, `iss` và `exp` là tùy chọn theo chuẩn. Khi RS cần metadata đó để thực thi quyền, AS và RS phải **thỏa thuận hợp đồng** rõ ràng.

Khi `active:false`, RS từ chối token, thường phản hồi 401 theo RFC 6750 nếu đó là request cần Bearer access token. RS **không nên nhận `revoked_at` từ client** hoặc cố giải mã chuỗi opaque để phán đoán token đã thu hồi.

Một token có `active:true` **vẫn có thể không dùng được tại RS hiện tại** nếu `aud` không đúng hoặc scope không đủ. Trạng thái hiệu lực là **một điều kiện trong nhiều điều kiện** quyết định quyền truy cập.

## 8. Từ lúc AS ghi revoked đến lúc RS ngừng chấp nhận: độ trễ thu hồi

**Vấn đề thực tế nhất** không chỉ là “AS đã ghi revoked chưa?” mà là **“mọi RS còn có thể chấp nhận token trong bao lâu?”**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant CACHE as Introspection cache
    participant AS as Authorization Server
    C->>RS: Request lúc 10:04:50 với token A
    RS->>AS: Introspect A
    AS-->>RS: active=true, exp=10:15
    RS->>CACHE: Cache active=true TTL 30 giây
    Note over AS: 10:05:00 AS thu hồi A
    C->>RS: Request lúc 10:05:10 với A
    RS->>CACHE: Tra kết quả còn hạn
    CACHE-->>RS: active=true trước thời điểm thu hồi
    RS-->>C: Có thể chấp nhận theo policy cache
    C->>RS: Request sau khi cache hết hạn
    RS->>AS: Introspect A
    AS-->>RS: active=false
    RS-->>C: Từ chối token
~~~

**Dù AS đổi trạng thái ngay lúc 10:05:00, RS có thể không biết ngay** nếu vẫn dùng cache `active:true` chưa hết TTL. Đây là **cửa sổ thu hồi** (*revocation window*).

Ví dụ minh họa:

~~~text
10:04:50  RS cache active=true với TTL = 30 giây
10:05:00  AS thu hồi token
10:05:10  RS vẫn có thể dùng cache hợp lệ (tùy policy)
10:05:20  Cache hết hạn
10:05:21  RS introspect lại -> active=false
~~~

Giới hạn độ trễ thu hồi thực tế phụ thuộc vào **TTL, replication lag, bộ nhớ đệm trung gian, thời gian xử lý request đang chạy và cơ chế invalidation**. Một SLA “thu hồi trong 5 giây” **không đạt** nếu RS vẫn được phép cache kết quả 30 giây mà không có cơ chế thông báo xóa cache tin cậy.

### Công thức TTL cache minh họa

Giả sử AS/RS thống nhất thời gian cache tích cực tối đa 20 giây và biên đồng hồ 2 giây:

~~~text
if exp is present:
    ttl = max(0, min(
        20 seconds,
        exp - now - 2 seconds
    ))
else:
    ttl = policy_defined_short_ttl_or_zero
~~~

Nếu token còn 9 giây đến hạn, TTL theo chính sách này chỉ tối đa **7 giây**. Đây là thông số minh họa, **không phải yêu cầu cố định của RFC 7662**.

Cache **không bao giờ được dùng để kéo dài hiệu lực sau `exp`**, và không được tự động giữ cache đã hết hạn khi introspection bị lỗi.

## 9. Các chiến lược giảm độ trễ thu hồi

Không có một chiến lược luôn tối ưu. Chọn theo yêu cầu rủi ro, độ trễ và năng lực hệ thống.

| Chiến lược | Cách hoạt động | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Introspect mọi request** | RS hỏi AS với mỗi lần cần xác minh | Phát hiện trạng thái mới nhanh theo độ nhất quán AS | Tải, độ trễ, phụ thuộc AS lớn |
| **TTL cache ngắn** | RS cache kết quả `active:true` một khoảng nhỏ | Giảm request tới AS | Thu hồi không tức thời |
| **Event-driven invalidation** | AS phát sự kiện thu hồi tới RS/gateway để xóa cache | Giảm cửa sổ chấp nhận token cũ | Cần xử lý sự kiện trễ, mất, trùng, sai thứ tự và lỗi mạng |
| **Token sống rất ngắn** | Giới hạn `expires_in`/`exp` | Giảm thời gian credential bị lộ còn có ích | Tăng nhu cầu refresh/cấp token; không thay thế thu hồi khi cần gấp |
| **Đánh dấu revoked theo grant/family** | RS/AS kiểm tra trạng thái grant hoặc family | Thu hồi nhiều token liên quan | Thêm truy vấn/độ nhất quán và bài toán cache |
| **Sender-constrained token** | Chỉ chấp nhận token khi caller chứng minh sở hữu khóa/chứng chỉ | Giảm lợi ích khi token bị sao chép | Cần mTLS/DPoP hoặc cơ chế phù hợp ở AS, client và RS |

**Event invalidation không được là nguồn tin cậy duy nhất** nếu việc mất sự kiện có thể khiến token bị thu hồi vẫn active vô thời hạn ở RS. Có thể kết hợp cache TTL hữu hạn + invalidation best effort, hoặc cơ chế xác nhận áp dụng sự kiện được thiết kế cho SLA chặt.

**Lưu ý về request đang xử lý:** Nếu một request đã được RS chấp nhận **trước khi thu hồi**, AS đổi trạng thái giữa lúc xử lý không tự dừng một giao dịch đang chạy. Với các nghiệp vụ cực kỳ nhạy cảm như thanh toán, có thể cần kiểm tra quyền/trạng thái gần thời điểm commit hoặc thực thi chính sách giao dịch bổ sung. Không thể gọi thu hồi là “hoàn tác tác vụ API đã hoàn thành”.

## 10. Thu hồi trong hệ thống nhiều vùng và nhiều instance

Một AS thực tế có thể gồm nhiều instance và nhiều bản sao Token Store.

~~~mermaid
flowchart LR
    REV[Revocation request] --> A1[AS region A]
    A1 --> PRIMARY[(Token Store primary)]
    PRIMARY -->|Replication| REPLICA[(Region B replica)]
    RS[Resource Server region B] --> A2[AS region B]
    A2 --> REPLICA
    A2 -->|Introspection result| RS
~~~

Giả sử region A ghi `revoked_at=10:05:00` vào primary. Region B chưa nhận cập nhật vì **replication lag**. Nếu introspection ở B đọc replica cũ, nó có thể trả `active:true` ngay cả khi AS region A đã xác nhận thu hồi.

Các giải pháp thiết kế có thể gồm:

- **Đọc trạng thái theo mức nhất quán phù hợp:** đọc từ nguồn có bảo đảm read-after-write hoặc hệ thống quorum/linearizable cho các quyết định nhạy cảm, nếu khả thi.
- **Phát sự kiện thu hồi và vô hiệu hóa cache:** chuyển thông tin trạng thái tới vùng khác, theo dõi lag và xử lý event mất/trễ.
- **Chính sách fail closed khi không đủ độ tươi:** nếu instance biết dữ liệu replica chậm hơn giới hạn cho phép, không xác nhận token active theo dữ liệu cũ.
- **Version/tombstone đơn điệu:** dùng dấu thời gian, version hoặc trạng thái để ngăn bản sao cũ làm token “hồi sinh” sau thu hồi.
- **Giới hạn độ trễ/đo lường:** định nghĩa SLO thu hồi *từ lúc yêu cầu được xác nhận* đến lúc các RS ngừng chấp nhận theo chính sách; thực hiện test lỗi vùng.

**Tăng số instance AS không tự giải quyết vấn đề trạng thái.** Các đường ghi, đọc, cache và replication phải có cùng hợp đồng về tính nhất quán và thời hạn.

## 11. Tránh race condition giữa revoke, refresh và introspection

Ba hoạt động có thể xảy ra gần đồng thời:

1. Client gửi refresh token xin access token mới.
2. AS nhận yêu cầu thu hồi grant.
3. RS hỏi introspection cho một access token đã được phát hành.

Một implementation yếu có thể:

~~~text
T1: Refresh kiểm tra grant active = true
T2: Revoke đánh dấu grant revoked = true
T3: Refresh phát hành access token mới vì dùng kết quả kiểm tra cũ
T4: Introspection thấy token mới và không kiểm tra trạng thái grant
=> Token mới bị chấp nhận dù grant đã thu hồi
~~~

**Yêu cầu bảo mật:** các thao tác **kiểm tra grant → phát hành token → ghi trạng thái** cần ràng buộc concurrency thích hợp (transaction, version check hoặc cơ chế tương đương). Introspection cũng phải kiểm tra trạng thái grant hoặc một cơ chế đã thống nhất để không chấp nhận token thuộc grant đã thu hồi.

Mô hình minh họa với version:

~~~text
function refresh(grant_id, refresh_token):
    transaction:
        grant = read_grant_for_update(grant_id)
        require grant.status == ACTIVE
        require refresh_token_is_valid_and_bound_to_client(refresh_token)
        rotate_refresh_token_if_policy_requires()
        create_new_opaque_access_token(bound_to=grant_id)
    commit

function revoke_grant(grant_id):
    transaction:
        grant = read_grant_for_update(grant_id)
        if grant.status != REVOKED:
            grant.status = REVOKED
            grant.version += 1
            invalidate_tokens_and_refresh_family_by_policy(grant_id)
    commit
~~~

Đây là **pseudocode**, không phải mọi kho dữ liệu đều hỗ trợ `SELECT FOR UPDATE` hoặc transaction đa thực thể. Cần chọn cách bảo đảm theo công nghệ: transactional write, conditional update/CAS, version check hoặc serialization tại nguồn quyết định.

Tuy nhiên, concurrency đúng tại một node **không thay thế** giải quyết replica lag, cache và đường introspection tại các vùng khác.

## 12. Revoked không thay thế kiểm tra scope, audience và issuer

Một token **chưa bị revoked** cũng không mặc nhiên được chấp nhận ở mọi Resource Server:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Payments API **phải từ chối** token này vì audience không đúng, dù AS trả `active:true`. Orders API có thể kiểm tra `orders.read` để cho gọi endpoint đọc, nhưng vẫn phải kiểm tra chủ thể có được đọc **đơn hàng cụ thể** không.

| Kiểm tra tại RS | Nếu thất bại |
| --- | --- |
| Token đang active theo AS hoặc cache hợp lệ | Không tạo authentication thành công |
| Issuer/nguồn introspection đáng tin cậy | Từ chối token hoặc xử lý lỗi nguồn xác minh |
| Audience dành đúng RS hiện tại | Từ chối token |
| Thời hạn và sender constraint nếu có | Từ chối token |
| Scope đủ cho endpoint | Từ chối thao tác, thường HTTP 403 |
| Quyền nghiệp vụ với đối tượng dữ liệu | Từ chối theo chính sách API |

Trong RFC 7662, `aud` và `iss` là **trường tùy chọn theo chuẩn**; nếu cần chúng cho chính sách RS, AS–RS phải ghi rõ là **bắt buộc theo hợp đồng tích hợp**, hoặc có bảo đảm ràng buộc audience/issuer tương đương đã được thẩm định.

Thay đổi scope hoặc audience trong lúc token còn sống có thể yêu cầu **phát hành token mới** và thu hồi token cũ theo chính sách. Không âm thầm mở rộng scope của cùng một access token đã cấp chỉ vì AS có thể sửa bản ghi trạng thái.

## 13. Lỗi introspection và quy tắc fail closed

Nếu AS hoặc mạng gặp sự cố, RS có thể không biết token đã revoked hay chưa. **Không biết** không đồng nghĩa với **còn hiệu lực**.

| Tình huống | Ý nghĩa | Xử lý RS |
| --- | --- | --- |
| Introspection HTTP 200 và `active:true`, metadata đúng | Token được AS chấp nhận theo chính sách | Tiếp tục scope/audience/quyền nghiệp vụ |
| Introspection HTTP 200 và `active:false` | Token không hoạt động/không được tiết lộ trạng thái | Từ chối, thường HTTP 401 |
| AS trả 401 vì RS dùng credential introspection sai | Lỗi xác thực caller RS với AS | Không coi token hợp lệ; ghi nhận lỗi cấu hình/hạ tầng |
| Introspection HTTP 5xx, TLS lỗi hoặc timeout | Chưa có quyết định xác minh mới | Không cấp quyền nếu không có cache hợp lệ |
| AS tạm lỗi, RS có cache `active:true` chưa hết TTL | Có kết quả tin cậy trước đó | Có thể dùng theo chính sách TTL và kiểm tra hạn |
| AS lỗi, cache hết TTL hoặc dữ liệu sai ngữ cảnh issuer/RS | Không còn kết quả hợp lệ | **Fail closed**, có thể HTTP 503 |
| AS trả JSON sai kiểu hoặc thiếu `active` | Response không hợp lệ | Không tạo authentication |

**Fail closed** không bắt buộc mọi lỗi hạ tầng phải được biểu diễn thành 401 `invalid_token`. Có thể dùng **503 Service Unavailable** khi không thể xác minh vì AS lỗi để phân biệt với token thật sự bị từ chối; việc ánh xạ mã lỗi cần theo API framework/hợp đồng vận hành.

### Retry, circuit breaker và timeout

- Thiết lập timeout có giới hạn và retry ngắn cho lỗi tạm thời; không gửi retry vô hạn làm AS càng quá tải.
- Có circuit breaker để bảo vệ RS và AS, nhưng **không chuyển circuit breaker open thành quyết định cho phép truy cập**.
- Dùng connection pooling, HA, health check và giám sát Token Store.
- Tách thông số `active:false` khỏi timeout/5xx để không đánh đồng sự kiện bảo mật với sự cố hạ tầng.
- Không cache phản hồi lỗi xác thực introspection hoặc timeout như `active:false`; caching âm chỉ áp dụng với kết quả âm đáng tin theo chính sách.

## 14. Resource Server kiểm tra trạng thái revoked trong ứng dụng

Trong Spring Security, có thể cấu hình Resource Server nhận opaque access token và gọi introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
~~~

Đây là cấu hình minh họa cho AS hỗ trợ xác thực RS bằng credential kiểu Basic. Nếu AS yêu cầu mTLS hoặc phương thức khác, cần cấu hình introspector/HTTP client phù hợp. Credential phải lưu ở backend/secret manager, không nhúng vào browser hoặc repository.

Một cấu hình endpoint:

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

Spring Security thường dùng `OpaqueTokenIntrospector` để lấy principal từ AS, tạo Authentication và ánh xạ scope thành authority có tiền tố `SCOPE_`. **Một token đã revoked phải bị từ chối qua `active:false` khi introspection được thực hiện**. Nếu ứng dụng tự bổ sung cache introspection, phải bảo đảm nó không tiếp tục dùng dữ liệu quá TTL.

Lưu ý: Cấu hình scope ở trên **chưa đảm bảo đã kiểm tra mọi audience/issuer hoặc quyền sở hữu đơn hàng**. Cần validation bổ sung theo hợp đồng AS–RS và kiểm tra quyền nghiệp vụ. Không đặt logic “nếu introspection timeout thì tạo Authentication với tất cả scope đã từng thấy”.

### Ví dụ xử lý lỗi và cache theo chính sách

~~~text
function verify_opaque_token_for_orders(token):
    cached = fresh_cache_entry(
        issuer=TRUSTED_ISSUER,
        audience=ORDERS_AUDIENCE,
        rs_id="orders-rs",
        token_fingerprint=HMAC_SHA256(local_key, token)
    )

    if cached is valid and within exp and policy_ttl:
        result = cached.metadata
    else:
        result = introspect_via_trusted_as(token)
        if result is timeout_or_5xx_or_untrusted:
            return VERIFICATION_UNAVAILABLE  # fail closed

    if result.active is not true:
        return INVALID_TOKEN
    if issuer_audience_exp_or_sender_binding_invalid(result):
        return INVALID_TOKEN

    return AUTHENTICATED_WITH_GRANTED_SCOPES
~~~

Đoạn trên là **mã giả**. Cache key phải phân biệt issuer, RS và audience khi kết quả introspection có thể phụ thuộc caller. TTL và invalidation phải đủ để đạt mục tiêu độ trễ thu hồi đã công bố.

## 15. Khác biệt khi revoked một JWT access token

Opaque reference token và JWT access token đều có thể bị thu hồi, nhưng **cách RS biết việc thu hồi khác nhau**:

| Khía cạnh | Opaque reference access token | JWT access token có chữ ký |
| --- | --- | --- |
| Metadata trong chuỗi | RS thường không tự đọc được | RS đọc claim sau khi xác minh chữ ký và policy |
| Kiểm tra trạng thái lúc request | Thường introspection/tra trạng thái tại AS hoặc cache hợp lệ | Thường kiểm tra chữ ký, `iss`, `aud`, `exp` offline |
| Thu hồi trước hạn | AS cập nhật trạng thái; RS thấy qua đường introspection/cache | Chữ ký JWT vẫn có thể hợp lệ sau thu hồi; RS offline cần cơ chế khác để biết |
| Độ trễ thu hồi | Cache TTL, replication và đường xác minh AS | Token TTL hoặc cơ chế blocklist/introspection/revocation-state bổ sung |
| Phụ thuộc vận hành | AS/Token Store và mạng | Khóa xác minh và cơ chế phân phối thông tin thu hồi nếu cần |

Đừng cho rằng JWT tự “biết” nó bị revoked. Nếu RS chỉ kiểm tra chữ ký và `exp`, việc AS đánh dấu một JWT revoked trong database **không làm chữ ký hết hợp lệ**. Muốn thu hồi trước `exp`, hệ thống cần giải pháp như blocklist, token version/grant state, introspection, sự kiện thu hồi hoặc thời hạn sống rất ngắn theo yêu cầu an toàn.

Mặt khác, với opaque token, chỉ vì AS có trạng thái trung tâm **không đảm bảo RS biết tức thì** nếu cache/replication có độ trễ.

## 16. Quyền riêng tư và bảo vệ thông tin thu hồi

Revocation endpoint và introspection đều xử lý thông tin nhạy cảm:

- **Không log raw access token hoặc refresh token.** Với Bearer token, chuỗi bị lộ có thể bị tái sử dụng khi còn hiệu lực.
- Không cho caller không được phép xem `sub`, `scope`, `aud` hoặc lý do thu hồi; hạn chế **token enumeration**.
- Nếu cần ghép sự kiện thu hồi với yêu cầu API, dùng event ID hoặc fingerprint được thiết kế an toàn, chẳng hạn HMAC riêng theo mục đích, và giới hạn thời hạn lưu.
- Bảo vệ `revocation_reason` và audit logs vì chúng có thể tiết lộ sự cố bảo mật, tình trạng tài khoản hoặc quy trình nội bộ.
- AS phải xác thực/ủy quyền caller revocation và introspection, áp dụng rate limiting, TLS, kiểm soát truy cập và giám sát bất thường.
- Dọn dữ liệu token hết hạn theo chính sách giữ dữ liệu; tombstone có thể cần sống đủ lâu để không làm token “hồi sinh” trong hệ thống replication hoặc khôi phục.

Revoked là trạng thái **an ninh**, nhưng log về việc thu hồi cũng là **dữ liệu cần được bảo vệ**.

## 17. Case study: một token Orders bị lộ

Giả sử:

- Client `shop-web` có opaque token `T1`, scope `orders.read`, audience Orders API, hết hạn sau 15 phút.
- AS phát hành token lúc **10:00:00**.
- Orders API cache introspection với TTL tối đa **20 giây**.
- Nhóm bảo mật phát hiện credential bị lộ lúc **10:04:58**, quyết định thu hồi lúc **10:05:00**.

### Giai đoạn 1 — Token đang hoạt động

Lúc 10:04:50, Orders API introspect `T1`, nhận `active:true` và cache tới 10:05:10 theo giả định TTL đúng 20 giây.

### Giai đoạn 2 — AS thu hồi

AS xác nhận yêu cầu thu hồi sau khi ghi bản ghi `revoked_at=10:05:00`. Introspection mới qua nguồn trạng thái nhất quán phải phản ánh `active:false`.

### Giai đoạn 3 — RS có cache còn hạn

Nếu Orders API nhận request lúc 10:05:05 và cache vẫn chưa hết hạn, RS **có thể** sử dụng kết quả cũ theo chính sách. Điều này không có nghĩa AS thu hồi thất bại; nó chứng tỏ hệ thống có **cửa sổ chậm thu hồi** cần tính vào SLA.

### Giai đoạn 4 — Cache hết hạn

Sau 10:05:10, RS không được dùng cache cũ. Nó introspect lại và nhận `active:false`, từ chối token. Nếu AS lỗi và không có cache còn hạn, RS **fail closed**.

### Bài học thiết kế

Một yêu cầu “đăng xuất/thu hồi có hiệu lực ở toàn hệ thống trong 5 giây” đòi hỏi **TTL ngắn hơn, invalidation đáng tin cậy hoặc giải pháp nhất quán mạnh hơn**. Không thể chứng minh SLA từ việc Token Store đổi cờ `revoked_at` mà bỏ qua thời gian RS còn chấp nhận.

Nếu `T1` bị lộ, việc thu hồi cũng **không hoàn tác dữ liệu mà kẻ tấn công đã lấy trước 10:05:00**. Hệ thống phải có điều tra, audit và biện pháp phản ứng sự cố phù hợp.

## 18. Ma trận kiểm thử trạng thái revoked

| Tình huống | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Token vừa phát hành hợp lệ | Chưa hết hạn, chưa revoked, đúng context | Introspection có thể trả `active:true` |
| Revoke access token hợp lệ | Caller được phép thu hồi | AS ghi trạng thái, introspection mới trả `active:false` |
| Revoke token lần thứ hai | Token đã inactive | Yêu cầu hợp lệ vẫn được xử lý idempotent, thường HTTP 200 |
| Revoke token ngẫu nhiên không tồn tại | Caller hợp lệ | Không tiết lộ token tồn tại hay không; thường HTTP 200 |
| Revoke khi caller chưa xác thực | Thiếu/sai credential theo contract | AS từ chối, không cho phép thu hồi tùy ý |
| Revoke token của client khác | Caller không được phép theo chính sách | Không cho thu hồi trái phép hoặc rò rỉ metadata |
| Token expired trước khi revoke | `now >= exp` | `active:false`, không nhầm với token còn hạn |
| Token revoked trước exp | `revoked_at` có giá trị, `exp` tương lai | `active:false` ở đường trạng thái nhất quán |
| Token inactive gửi đúng audience/scope | `active:false` | RS từ chối, thường 401 |
| Token active nhưng audience sai | `active:true`, sai `aud` | RS từ chối vì wrong audience |
| Token active nhưng thiếu required scope | `active:true`, thiếu quyền | RS từ chối thao tác, thường 403 |
| Revoke refresh token theo policy thu hồi cả grant | Có access token liên quan | Access token liên quan bị vô hiệu theo chính sách |
| Refresh và revoke xảy ra đồng thời | Race giữa grant kiểm tra và ghi trạng thái | Không phát hành token còn active từ grant đã revoked |
| Reuse refresh token cũ sau rotation | Dấu hiệu replay | AS thực thi chính sách phát hiện và thu hồi token family/grant |
| AS thu hồi ở vùng A, vùng B đọc replica cũ | Có replication lag | Đo độ trễ và đáp ứng cam kết nhất quán; không để token hồi sinh |
| RS có cache `active:true` còn TTL | Token mới bị thu hồi | Chỉ chấp nhận trong cửa sổ TTL/SLO đã công bố |
| RS cache hết TTL, AS vẫn lỗi | Không có dữ liệu hợp lệ mới | Fail closed, không kéo dài cache |
| Introspection HTTP 200 với `active:false` | Kết quả âm đáng tin | Không tạo Authentication thành công |
| Introspection HTTP 401 do RS credential sai | Lỗi xác thực RS | Không cho phép token, báo lỗi cấu hình/hạ tầng |
| Introspection HTTP 5xx hoặc timeout | Không thể xác minh | Fail closed hoặc dùng cache chưa hết hạn theo policy |
| Cache của Orders API được Payments API đọc | Khác audience/RS | Không được tái sử dụng chéo context |
| Revoke hoàn tất nhưng request đang chạy | Request được chấp nhận trước revoke | Kiểm thử chính sách kiểm tra ở thời điểm commit nếu nghiệp vụ cần |
| Client secret bị đổi | Token cũ chưa chắc bị thu hồi | Xử lý riêng chính sách revocation token/grant |
| Không thể ghi thay đổi revoked bền vững | Token Store ghi lỗi | AS không thông báo hoàn tất sai; ghi nhận lỗi hạ tầng |

**Test đáng ưu tiên nhất:** revoke trước `exp`, kiểm tra `active:false`, cache còn hạn/hết hạn, request đồng thời refresh, replication lag, token family và AS outage. Những tình huống này phân biệt một implementation **có endpoint thu hồi** với hệ thống **thực sự thực thi thu hồi trong khoảng thời gian cam kết**.

## 19. Checklist triển khai production

1. **Định nghĩa revoked:** Có mô tả trạng thái thu hồi, phạm vi token/grant và cách so với hết hạn không?
2. **Endpoint revocation:** Có hỗ trợ RFC 7009 phù hợp, xác thực/ủy quyền caller và tránh token enumeration không?
3. **Kết quả idempotent:** Có xử lý token đã revoked hoặc không tồn tại mà không tiết lộ thông tin không?
4. **Token Store:** Có cập nhật trạng thái bền vững, nguyên tử và không hồi sinh sau retry/replication không?
5. **Refresh token family:** Có phân biệt revoke access/refresh/grant và chính sách rotation/reuse không?
6. **Introspection:** Token revoked có trả `active:false` theo RFC 7662; RS có thực sự đọc Boolean không?
7. **Issuer/audience/scope:** RS có kiểm tra đúng nguồn, đúng API, đúng quyền và quyền trên dữ liệu ngoài trạng thái token không?
8. **Cache:** TTL có giới hạn bởi `exp`/policy, phân tách issuer/RS/audience và không dùng cache hết hạn khi AS lỗi không?
9. **SLO thu hồi:** Có đo thời gian từ quyết định thu hồi được xác nhận đến khi mọi RS ngừng chấp nhận không?
10. **HA/replication:** Có kiểm soát replication lag, consistency và tình huống token hồi sinh ở vùng khác không?
11. **Concurrency:** Có chống race giữa refresh, revoke, token issuance và introspection không?
12. **Fail closed:** Introspection timeout, 5xx, TLS lỗi hoặc sai credential RS không bị biến thành cho phép truy cập không?
13. **Audit và riêng tư:** Có log sự kiện đủ để điều tra nhưng không ghi raw token, secret hoặc metadata không cần thiết không?
14. **Kiểm thử:** Có test idempotency, thu hồi ngay trước expiry, cache staleness, request đang xử lý, token family và sự cố vùng không?

**Kết luận:** *Revoked* là quyết định **vô hiệu hóa token hoặc grant tại nguồn sự thật**, còn RFC 7662 cung cấp cách RS quan sát trạng thái qua `active:false`. Với opaque token, trạng thái trung tâm giúp thu hồi trước hạn dễ quản lý hơn xác minh JWT thuần offline, nhưng **không tự bảo đảm tác dụng tức thì**. Cache, replication, concurrency, thời hạn và lỗi introspection quyết định **khi nào RS thật sự ngừng chấp nhận token**. Thiết kế an toàn phải đo và giới hạn cửa sổ này, đồng thời tiếp tục kiểm tra scope, audience và quyền nghiệp vụ.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): yêu cầu thu hồi access/refresh token, cách trả kết quả và bảo vệ endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): trạng thái `active`, metadata và cách Resource Server xác minh.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, refresh token, client và grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách trình Bearer token và xử lý lỗi `invalid_token`/`insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn access token theo Resource Server đích.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): token ràng buộc chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constraining tại lớp ứng dụng.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo mật OAuth 2.0, chống refresh token replay và giảm tác hại token bị lộ.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): ứng dụng introspection và mapping authentication.
