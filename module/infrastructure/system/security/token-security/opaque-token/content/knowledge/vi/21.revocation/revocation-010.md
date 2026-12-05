# Kiểm tra sau revocation của opaque access token

**Chương:** Revocation  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Revocation (thu hồi token)** là thao tác yêu cầu **Authorization Server (AS)** vô hiệu hóa một credential đã cấp trước khi hoặc không phụ thuộc vào thời điểm nó tự hết hạn. Đối với **opaque access token**, trạng thái hiện hành nằm phía AS hoặc kho trạng thái mà AS kiểm soát; **Resource Server (RS)** thường hỏi AS bằng **token introspection (RFC 7662)** để biết token còn hoạt động hay không.

Sau khi Client hoặc bên có thẩm quyền gửi yêu cầu thu hồi, câu hỏi quan trọng không chỉ là **“revocation endpoint có trả HTTP 200 không?”**, mà là **“token cũ có còn được chấp nhận ở bất kỳ điểm truy cập nào không, trong khoảng thời gian nào, và chúng ta chứng minh điều đó bằng cách nào?”** Một phản hồi HTTP 200 từ revocation endpoint **không tiết lộ token ban đầu có tồn tại hay đang hoạt động**. Hơn nữa, khi RS có cache kết quả introspection hoặc AS dùng replica bất đồng bộ, có thể tồn tại **độ trễ truyền trạng thái thu hồi** cần được đo và kiểm soát.

Bài này hướng dẫn **kiểm tra sau revocation** từ đầu đến cuối: xác nhận trạng thái tại AS, đọc `active: false` qua introspection, thử lại ở RS/gateway, đo cache và độ trễ thu hồi, kiểm refresh token và các access token liên quan, mô phỏng race condition, lỗi mạng, replication, rồi thiết kế bộ kiểm thử có thể lặp lại. Các nguyên tắc áp dụng cho mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: phân biệt opaque token và JWT, kiểm audience, scope, hạn dùng, thu hồi, caching và **fail closed**.

## 1. Sau revocation, điều gì phải được kiểm chứng?

Hãy tưởng tượng Client `orders-web` có một opaque access token `A` dùng gọi `orders-api`. Token dự kiến hết hạn sau 10 phút, nhưng nhân viên đăng xuất hoặc hệ thống phát hiện token bị lộ ở phút thứ hai và quyết định thu hồi.

Một hành trình kiểm chứng đầy đủ gồm **nhiều lớp**, không chỉ một lời gọi API:

| Lớp | Câu hỏi sau revocation | Dấu hiệu kiểm chứng |
|---|---|---|
| **Revocation endpoint** | AS đã xử lý yêu cầu hợp lệ chưa? | Phản hồi theo **RFC 7009**; phân biệt thành công với lỗi xác thực/giao thức/hạ tầng. |
| **Kho trạng thái AS** | Bản ghi/grant đã được chuyển sang trạng thái không còn hiệu lực chưa? | Trạng thái có thẩm quyền đã commit; kiểm đúng token hoặc nhóm token cần thu hồi. |
| **Introspection** | Bên được phép hỏi AS còn nhận `active: true` không? | Với token đã thu hồi và trạng thái được thấy đầy đủ: **`active: false`**. |
| **Resource Server** | Gửi lại token cũ đến API có còn được cấp dữ liệu không? | Token bị từ chối theo policy, thường **401**; không có dữ liệu hoặc side effect trái phép. |
| **Gateway/cache/replica** | Bao lâu sau thu hồi thì mọi điểm xác minh nhận biết? | Độ trễ tối đa đo được nằm trong **SLA thu hồi** đã định nghĩa. |
| **Credential liên quan** | Thu hồi access token có ảnh hưởng refresh token/grant/token khác không? | Kết quả đúng **chính sách cascade** của AS, không suy đoán. |
| **Audit/giám sát** | Có điều tra được sự cố mà không làm lộ token? | Có mã truy vết, thời điểm và kết luận; **không ghi raw bearer token**. |

**Định nghĩa thành công phải gắn với chính sách kiến trúc.** Nếu hệ thống cho phép RS dùng positive introspection cache trong 15 giây, không thể mặc nhiên hứa mọi RS từ chối token ngay tại mili giây revocation được commit. Với API rất nhạy cảm, cần thiết kế invalidation đáng tin cậy, cache cực ngắn hoặc kiểm trạng thái online.

### Ba trạng thái không được nhầm

- **Token expired:** đã đến/vượt thời hạn `exp` hoặc `expires_at` theo đồng hồ/chính sách AS.
- **Token revoked:** bị AS/chủ thể được ủy quyền chủ động vô hiệu hóa, có thể xảy ra **trước** `exp`.
- **Không thể xác minh:** AS/DB/đường mạng bị lỗi; chưa có bằng chứng mới rằng token active **hoặc** inactive.

Với RS, cả expired và revoked đều dẫn tới **không cấp quyền**, nhưng lỗi mạng cần xử lý là **lỗi phụ thuộc** thay vì tự mô tả nó như token đã bị thu hồi.

## 2. Các thành phần và luồng kiểm tra end-to-end

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / bên được phép thu hồi
    participant AS as Authorization Server
    participant Store as Token Store
    participant RS as Resource Server / Gateway
    C->>AS: POST /revoke, token=A, xác thực Client
    AS->>AS: Xác thực và kiểm quyền thu hồi
    AS->>Store: Commit trạng thái A đã bị thu hồi
    Store-->>AS: Đã ghi có thẩm quyền
    AS-->>C: HTTP 200 theo RFC 7009
    C->>RS: GET /orders với Bearer A (kiểm thử lại)
    alt RS introspect online hoặc cache đã invalidated/hết hạn
        RS->>AS: POST /introspect A, xác thực RS
        AS->>Store: Đọc trạng thái A
        Store-->>AS: Revoked
        AS-->>RS: HTTP 200, active=false
        RS-->>C: 401, không trả dữ liệu
    else RS còn positive cache được chính sách cho phép
        RS->>RS: Đánh giá TTL và các ràng buộc
        RS-->>C: Hành vi theo cửa sổ cache đã cam kết
    end
```

**Lưu ý hai loại xác thực độc lập:**

1. **Client → revocation endpoint:** Client/bên gọi được AS cho phép thu hồi credential theo RFC 7009 và chính sách.
2. **RS → introspection endpoint:** RS/gateway dùng credential và quyền riêng để kiểm trạng thái token qua RFC 7662.

Không lấy credential của RS dùng cho introspection để mặc định thu hồi token của Client khác; cũng không lấy một phản hồi `active: false` do Client tự gửi làm bằng chứng chính thức.

### Kiểm tra ba điểm theo thứ tự

1. **Revocation request được xử lý theo giao thức.** Đây là điều kiện đầu, nhưng chưa chứng minh trạng thái đã đến mọi cache và replica.
2. **AS/introspection không còn công nhận token.** Một truy vấn tin cậy, không bị cache ngoài ý muốn, phải thấy token inactive sau khi trạng thái thu hồi đã có hiệu lực tại nguồn có thẩm quyền.
3. **Các RS/gateway được bảo vệ không cấp tài nguyên với token cũ.** Đo thời gian cho tới khi kết quả này đồng nhất theo chính sách.

Test chỉ gọi `POST /revoke` rồi assert HTTP 200 **chưa phải bài kiểm tra sau revocation hoàn chỉnh**.

## 3. Thiết lập dữ liệu kiểm thử và tiêu chí thành công

Để kết quả không phụ thuộc vào token thật đang dùng hoặc thời gian hệ thống, hãy tạo **fixture dành riêng cho môi trường test**:

```text
Issuer:             https://auth.example.test
Client:             orders-web
Resource Server:    orders-api
Expected audience:  api://orders
Granted scope:      orders:read
Token A:            opa_TEST_RANDOM_A        # Giá trị giả minh họa
Token B:            opa_TEST_RANDOM_B        # Token độc lập, không bị thu hồi
Issued at:          T0 = 2_000_000_000 (Unix epoch seconds)
Expires at:         T0 + 600
Revoked at:         T0 + 120 (trong bài kiểm thử)
RS positive TTL:    20 giây, nếu AS cho phép
SLA thu hồi:        Giá trị do hệ thống đặt, ví dụ <= 20 giây
```

Mọi thông số là **dữ liệu minh họa**, không tự trở thành cam kết cho một hệ thống production. Giá trị SLA 20 giây chỉ hợp lý nếu toàn bộ cache, replica, invalidation và network path đáp ứng được.

### Điều kiện tiên quyết

- AS phát hành token `A` qua một **grant hợp lệ**, token đã commit metadata và tra cứu được bằng introspection.
- Trước khi thu hồi, `A` là **`active: true`**, chưa tới `exp`, có đúng audience/scope và quyền nghiệp vụ ở endpoint được chọn.
- Token `B` có cùng hoặc khác chủ thể tùy kịch bản nhưng **được kiểm soát riêng**, dùng để phát hiện thao tác thu hồi nhầm.
- Test harness có thể kiểm soát **đồng hồ, Token Store, cấu hình cache** và phản hồi introspection; môi trường test không phát ra credential thật.
- Hệ thống định nghĩa rõ revocation là **thu hồi token cụ thể**, **toàn bộ grant**, hay **token family** để test không đặt kỳ vọng tùy tiện.

**Đặc biệt:** xác minh **trước khi thu hồi** là quan trọng. Nếu `A` đã expired hoặc sai audience ngay từ đầu, test chỉ thấy 401 sau khi revoke mà không chứng minh được revocation đã có tác dụng.

## 4. Kiểm tra phản hồi từ revocation endpoint theo RFC 7009

RFC 7009 mô tả **OAuth 2.0 Token Revocation Endpoint**, thường được Client gọi bằng HTTP POST với body `application/x-www-form-urlencoded`.

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_TEST_RANDOM_A&token_type_hint=access_token
```

Trong ví dụ:

- `token` là tham số chứa **credential cần thu hồi**; phải gửi bí mật qua HTTPS.
- `token_type_hint` là **gợi ý loại token**, không phải bằng chứng token đúng loại hoặc đang tồn tại.
- Cách xác thực/phân quyền Client phải theo đăng ký và chính sách AS; **public Client** có thể có cơ chế nhận diện khác confidential Client, nhưng không được dùng `client_id` như một mật khẩu.
- Không đưa token vào URL, query string, access log hoặc header tùy ý chỉ vì dễ debug.

### Phản hồi thành công có ý nghĩa gì?

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Theo RFC 7009, server trả **HTTP 200** khi yêu cầu thu hồi được xử lý thành công; **token không hợp lệ hoặc không nhận biết cũng có thể nhận HTTP 200**. Phản hồi thành công không cần body thông tin trạng thái token. Điều này giúp tránh biến revocation endpoint thành công cụ dò xem token nào tồn tại.

Do đó, **HTTP 200 không chứng minh rằng token từng active**, cũng **không chứng minh mọi RS đã quên trạng thái cache**. Kết luận thu hồi cần được xác minh ở AS/introspection và từ request API sau đó.

### Lỗi cần phân biệt

| Trường hợp | Kết quả cần kiểm | Không được suy ra |
|---|---|---|
| Revoke token đang hoạt động, caller hợp lệ. | HTTP 200 và trạng thái token được vô hiệu hóa theo chính sách. | Tất cả cache RS lập tức đã xóa. |
| Revoke token không tồn tại/đã revoked. | HTTP 200 theo nguyên tắc không tiết lộ sự tồn tại. | Token đã tồn tại và vừa bị thu hồi lần đầu. |
| Thiếu tham số `token` hoặc request sai. | Lỗi giao thức như `invalid_request`. | Token có hoặc không tồn tại. |
| `token_type_hint` không nhận biết hoặc không khớp loại token. | AS không xem hint là bằng chứng loại token; có thể bỏ qua hint và tra các loại được hỗ trợ. Lỗi `unsupported_token_type` áp dụng khi **loại token thực sự không được AS hỗ trợ thu hồi**. | Token chắc chắn không hợp lệ chỉ vì hint. |
| Client authentication sai hoặc caller thiếu quyền. | Từ chối theo chính sách xác thực/phân quyền AS. | Token đã bị thu hồi. |
| AS trả HTTP 5xx, timeout, connection reset. | **Không biết kết quả** nếu response bị mất/ghi chưa hoàn tất. | Thu hồi chắc chắn thành công hoặc thất bại. |

**Không thiết kế API trả lý do chi tiết cho một token lạ** như “token ID có tồn tại nhưng thuộc Client X”. Cần phân quyền đối với thao tác thu hồi và hạn chế thông tin công bố trong cả lỗi và audit.

## 5. Kiểm trạng thái có thẩm quyền tại Authorization Server

Khi AS lưu opaque token trong Token Store, việc thu hồi có thể được hiện thực bằng `revoked_at`, một cờ trạng thái, một bản ghi grant bị thu hồi hoặc xóa credential theo chính sách. OAuth không bắt buộc schema nội bộ duy nhất.

### Ví dụ bản ghi trước và sau khi revoke

Trước:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_TAG_DEMO",
  "token_id": "token-A-internal-id",
  "client_id": "orders-web",
  "audiences": ["api://orders"],
  "scopes": ["orders:read"],
  "expires_at": "2033-05-18T03:33:20Z",
  "revoked_at": null
}
```

Sau:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_TAG_DEMO",
  "token_id": "token-A-internal-id",
  "client_id": "orders-web",
  "audiences": ["api://orders"],
  "scopes": ["orders:read"],
  "expires_at": "2033-05-18T03:33:20Z",
  "revoked_at": "2033-05-18T03:25:20Z"
}
```

Hai bản ghi là **schema nội bộ minh họa**, không phải JSON chuẩn của RFC 7009/7662. Dấu HMAC cũng không phải token thô; AS vẫn cần bảo vệ khóa tra cứu và phân quyền kho dữ liệu.

### Bất biến sau khi commit

```text
function is_active(record, now):
    if record missing:
        return false
    if record.revoked_at is not null:
        return false
    if record.expires_at is present and now >= record.expires_at:
        return false
    if record.not_before is present and now < record.not_before:
        return false
    if grant_or_policy_denies(record):
        return false
    return true
```

Sau khi trạng thái `revoked_at` đã được commit, **một lần đánh giá mới tại nguồn có thẩm quyền không được trả `active: true`** cho cùng token `A` vì `exp` còn tương lai.

### Những kiểm tra storage/transaction nên có

1. **Tra đúng token** bằng index/tag tra cứu đáng tin; không thu hồi token khác có cùng prefix hoặc cùng subject.
2. **Kiểm quyền caller** thu hồi trước khi thay đổi bản ghi; không chỉ kiểm caller biết `token_id` nội bộ.
3. **Ghi trạng thái nguyên tử** và không để transaction nửa chừng tạo kết quả mâu thuẫn với grant/refresh token family.
4. **Đọc lại từ nguồn có thẩm quyền** sau commit trong test; nếu đọc replica, phải xét replication lag.
5. **Không tái kích hoạt khi dọn dữ liệu hoặc chạy lại job**; token đã revoked không trở lại active vì một đồng bộ trạng thái cũ.
6. **Audit có kiểm soát:** lưu thời điểm, actor được xác thực, đối tượng nội bộ và lý do phân loại, không ghi raw access token.

**Xóa record** là một cách khiến token không còn tìm thấy; tuy nhiên, nếu hệ thống cần audit, phát hiện replay hoặc thu hồi theo grant, có thể ưu tiên giữ cờ trạng thái tới hết retention. **Record còn tồn tại không có nghĩa token còn active**.

## 6. Kiểm chứng bằng introspection: `active: false`

Với opaque access token, **RS không tự giải mã được trạng thái thu hồi từ chuỗi token**. Cách kiểm chứng thông dụng là gọi AS qua **RFC 7662** với credential của chính RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_TEST_RANDOM_A&token_type_hint=access_token
```

Sau khi token `A` bị thu hồi và nguồn AS đã nhìn thấy trạng thái mới, phản hồi điển hình:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Đừng nhầm hai HTTP 200:**

- **HTTP 200 của revocation endpoint:** yêu cầu thu hồi được xử lý theo RFC 7009; không tiết lộ token có tồn tại.
- **HTTP 200 của introspection endpoint + `active: false`:** AS không công nhận token đang hoạt động cho bên hỏi tại thời điểm đánh giá.

`active` là **Boolean bắt buộc trong phản hồi introspection hợp lệ**. Giá trị `"active": "false"` dạng chuỗi không tương đương `false`; RS phải kiểm schema nghiêm ngặt. AS có thể không trả metadata khác cho token inactive để tránh tiết lộ định danh và quyền.

### Chưa chắc inactive chỉ do thu hồi

Một kết quả `active: false` có thể xuất phát từ:

- token đã **expired**;
- token đã **revoked**;
- token **không tồn tại**;
- token chưa có hiệu lực hoặc không đáp ứng chính sách AS;
- AS **không được phép công bố** token là active cho bên introspect.

Vì vậy, để **chứng minh revocation có tác dụng**, test nên tạo token **đang active và còn hạn**, xác nhận `active: true` trước đó, thu hồi, rồi kiểm `active: false` sau khi trạng thái có hiệu lực. Nếu token đã hết hạn từ đầu, `active: false` **không chứng minh được** thao tác thu hồi là nguyên nhân.

### Introspection error không phải kết quả âm

Nếu AS trả HTTP 401 do credential RS sai, HTTP 5xx, timeout hoặc JSON không hợp lệ, đó là **lỗi xác minh**; không được suy ra token đã revoked hoặc ngược lại đang active. RS phải **không cấp quyền** khi không có bằng chứng mới hoặc cache hợp lệ được phép.

## 7. Gửi lại token cũ tới Resource Server

Đây là bước quan trọng vì mục tiêu thu hồi là **ngăn token bị dùng để truy cập API**, không chỉ cập nhật cột database.

Trước khi thu hồi:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_TEST_RANDOM_A
```

Nếu token active, đúng audience `api://orders`, có `orders:read` và quyền trên đơn hàng 42, RS có thể trả HTTP 200 với dữ liệu.

Sau khi thu hồi đã được nhận biết theo hợp đồng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

RS phải **không trả dữ liệu được bảo vệ**, không thực hiện thay đổi nghiệp vụ trái phép và không dựa vào scope cũ để tiếp tục cho phép.

### Không chỉ assert mã HTTP

Một bộ kiểm thử nên khẳng định:

- API trả lỗi phù hợp khi trình lại token `A` sau thời điểm thu hồi có hiệu lực.
- **Không có payload dữ liệu nhạy cảm** trong body hoặc các header.
- **Không phát sinh side effect trái phép**; ví dụ không ghi thêm đơn hàng, hoàn tiền hoặc gửi sự kiện nghiệp vụ sau khi quyết định từ chối.
- Header `WWW-Authenticate` không tiết lộ raw token, subject hoặc nguyên nhân thu hồi nhạy cảm.
- Một token `B` hợp lệ, không thuộc nhóm bị thu hồi, **vẫn được chấp nhận nếu đủ các điều kiện khác**.

### Audience và scope vẫn phải được kiểm

Token `A` có thể bị từ chối tại `payments-api` **ngay cả trước revocation** vì sai audience. Test chỉ gọi endpoint sai audience sau thu hồi sẽ tạo **false positive**: tưởng đã xác nhận revoke có hiệu lực, nhưng thật ra request vốn đã bị từ chối.

Để kiểm đúng, hãy dùng một route mà `A` **được phép gọi trước revocation**, đồng thời giữ riêng các test sai audience, thiếu scope, `exp` và quyền nghiệp vụ.

### Gateway cũng là điểm xác minh

Nếu có API Gateway, phải xác định:

- Gateway tự introspect và kiểm token thay backend?
- Gateway chỉ forward `Authorization` để backend RS tự kiểm?
- Cả hai đều có cache/xác minh riêng?

Test phải kiểm **từng điểm chấp nhận token thực tế**, kể cả route khác, backend gọi trực tiếp (nếu tồn tại) và cache gateway. Không cho bypass gateway bằng header danh tính do Client tự khai.

## 8. Cache introspection và độ trễ thu hồi

Khi RS hoặc gateway cache `active: true`, việc AS đã commit revocation **không mặc nhiên xóa mọi cache entry ở các RS**. Ví dụ:

```text
T0+100: RS introspect A -> active=true; cache 20 giây
T0+105: AS commit revocation A
T0+106: RS nhận GET /orders với A
T0+120: Cache RS hết TTL (nếu tính từ T0+100)
T0+121: RS introspect lại -> active=false
```

Nếu chính sách **cho phép positive cache 20 giây**, việc RS còn dựa vào dữ liệu cache tại `T0+106` là một **cửa sổ rủi ro đã chọn**, không nên mô tả là bảo đảm thu hồi tức thời. Nếu mục tiêu hệ thống là “thu hồi hiệu lực trong 2 giây”, TTL 20 giây **không đáp ứng** trừ khi có invalidation đáng tin cậy đủ nhanh.

### TTL cache được giới hạn bởi nhiều yếu tố

Khi AS cho phép cache:

```text
remaining = max(0, exp - now)
effective_positive_ttl = min(
    local_max_cache_ttl,
    AS_permitted_cache_ttl,
    remaining,
    revocation_freshness_budget
)

if response_has_cache_control_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` và `revocation_freshness_budget` là **giới hạn chính sách/hợp đồng**, **không phải field bắt buộc của RFC 7662**. Nếu AS không trả `exp`, RS phải dựa vào TTL hữu hạn được quy định rõ hoặc introspect online; **không cache vô hạn**.

**Quan trọng:** token có thể bị thu hồi **sớm hơn `exp`**, nên dù TTL không vượt thời gian còn hạn, vẫn cần xét **độ trễ thu hồi tối đa**. Một cache dương sống 30 phút cho token còn hạn 60 phút là không phù hợp nếu SLA thu hồi chỉ 10 giây.

### Test invalidation khi có push event

Nếu AS gửi sự kiện token revoked tới gateway/RS:

1. Đã cache `active: true` cho token `A`.
2. AS commit revocation và phát event đáng tin có ID/correlation.
3. RS nhận event và xóa/đánh dấu không hợp lệ entry liên quan.
4. Request kế tiếp với `A` bị từ chối; kiểm không dùng lại stale entry.
5. Thử event **trễ, trùng lặp, mất thứ tự hoặc mất kết nối**.

Một sự kiện không được xác thực hoặc chỉ gồm `token_id` do Client đưa vào **không thể mặc nhiên được tin**. Với hệ thống nhiều tenant/issuer, cache key và event phải ràng buộc miền tin cậy; không xóa nhầm token của tenant khác.

### Không dùng stale-while-error vô hạn

Khi introspection AS timeout, RS có thể tiếp tục dùng một kết quả cache **còn trong TTL và được phép dùng khi lỗi** theo chính sách. Nhưng nếu cache đã quá TTL, không được **fail open** và kéo dài `active: true` chỉ để giữ API sẵn sàng.

## 9. Thu hồi access token khác thu hồi refresh token hoặc grant

Để kiểm chứng đúng, phải biết **đối tượng được thu hồi** và **chính sách liên kết credential**.

| Thao tác | Kỳ vọng bắt buộc/cần kiểm | Điều không nên mặc định |
|---|---|---|
| **Revoke access token A** | A không còn được AS công nhận; RS ngừng chấp nhận sau cửa sổ đồng bộ/cache. | Refresh token của cùng grant tự động bị thu hồi. |
| **Revoke refresh token R** | R không thể tiếp tục xin access token mới. | Mọi access token đã phát hành lập tức inactive ở mọi RS, nếu AS không thiết kế cascade. |
| **Revoke toàn bộ grant** | Những credential thuộc grant bị ảnh hưởng đúng chính sách; không có token mới từ grant đó. | Chỉ một token cụ thể bị tác động. |
| **Revoke token family khi phát hiện refresh reuse** | Theo dõi/thu hồi nhóm token đã được định nghĩa để chống chiếm quyền. | Mọi Client khác hoặc grant độc lập đều bị thu hồi. |
| **Client logout** | Xóa phiên/credential theo luồng của ứng dụng và chính sách AS. | Logout ở trình duyệt luôn đồng nghĩa AS đã revoke mọi access token. |

RFC 7009 có quy định về sự liên kết giữa refresh token và access token; cách áp dụng thực tế phụ thuộc loại token, khả năng AS và chính sách. **Viết rõ hợp đồng cascade, thay vì đoán chỉ từ HTTP 200**.

### Ma trận kiểm thử liên kết

Giả sử `A1` và `A2` là hai access token thuộc grant `G1`, `R1` là refresh token của `G1`, còn `B1` thuộc grant `G2` độc lập:

| Kịch bản | Điều cần kiểm |
|---|---|
| Revoke `A1` theo policy chỉ thu hồi access token cụ thể. | `A1` inactive; `A2`, `R1` và `B1` theo trạng thái/chính sách riêng. |
| Revoke `R1`, policy cascade xuống access token của grant. | `R1` không refresh được; `A1`, `A2` inactive đúng hợp đồng, `B1` không bị ảnh hưởng. |
| Revoke `G1` theo chức năng quản trị. | Token/refresh của `G1` ngừng hoạt động hoặc bị đánh giá inactive theo policy; `G2` độc lập. |
| Bên khác cố revoke token không thuộc Client/grant được phép. | AS không để caller đổi trạng thái ngoài quyền; phản hồi không tiết lộ token của bên khác. |

**Không cố dùng refresh token tại RS** để kiểm trạng thái thu hồi. Refresh token là credential gửi tới **token endpoint AS**; RS chỉ nhận access token dành cho mình.

## 10. Kiểm thử race condition và thứ tự sự kiện

Revocation là một thay đổi trạng thái giữa lúc những request có thể đang được xử lý. Cần kiểm **thời điểm quyết định cấp quyền**, không chỉ nhìn lúc request bắt đầu/kết thúc.

### Request đã được xác minh trước khi revoke

```text
T1: RS introspect A -> active=true
T2: RS cho phép bắt đầu tác vụ tạo báo cáo
T3: AS commit revoke A
T4: tác vụ báo cáo từ T2 kết thúc
```

**Revocation không tự hoàn tác một tác vụ đã được cho phép trước đó.** Nếu nghiệp vụ yêu cầu dừng ngay công việc dài sau thu hồi, phải thiết kế **cancellation/re-authorization tại các bước quan trọng**. Không thể chỉ dùng RFC 7009 để bảo đảm mọi side effect đã bắt đầu sẽ biến mất.

### Request bắt đầu trước nhưng được xác minh sau revoke

```text
T1: Client gửi request với A
T2: AS commit revoke A
T3: RS kiểm A lần đầu qua trạng thái mới -> inactive
T4: RS từ chối, không xử lý nghiệp vụ
```

Nếu RS được yêu cầu xác minh **online/trạng thái mới**, request tại `T3` phải bị từ chối. Nếu RS được phép dùng cache cũ, phải kiểm đúng **SLA và thời gian cache**; không coi đó là bằng chứng AS chưa revoke.

### Concurrent revoke

Thử hai hoặc nhiều request cùng thu hồi `A`:

- Không tạo trạng thái mâu thuẫn hoặc “thu hồi lần hai làm token active lại”.
- Phản hồi tuân thủ nguyên tắc không tiết lộ sự tồn tại theo RFC 7009.
- Ghi audit/counter có phân biệt “yêu cầu” và “thay đổi trạng thái thực” nếu cần.
- Token `B` độc lập không bị ảnh hưởng.

### Race giữa refresh và revoke

Ví dụ một tiến trình dùng `R1` để refresh, trong khi tiến trình khác đang revoke `R1` hoặc toàn bộ grant. AS phải định nghĩa **thứ tự commit và bất biến trạng thái** để không phát hành token hợp lệ từ grant đã bị thu hồi.

Test cần đặt barrier giữa “kiểm refresh/grant”, “commit revoke” và “commit access token mới” để phát hiện transaction/check-then-act không nguyên tử. Nếu token mới đã được commit **trước** revocation, nó có thể cần bị cascade theo policy; nếu commit **sau** revocation toàn grant, AS không nên cấp token mới từ grant đã không còn hợp lệ.

## 11. Replication, restart và sự cố hạ tầng

Đối với AS phân tán, **nguồn có thẩm quyền** có thể đã ghi revoked nhưng node introspection vẫn thấy replica cũ hoặc cache cục bộ.

| Tình huống | Điều phải quan sát | Mục tiêu test |
|---|---|---|
| **Commit revoke ở primary, đọc replica chậm** | Replica còn `revoked_at=null`. | Đo trễ và kiểm SLA; route read/invalidation phù hợp. |
| **AS restart sau commit** | Bản ghi thu hồi có được phục hồi? | Token `A` vẫn inactive; không mất trạng thái do cache/RAM. |
| **Phân vùng mạng giữa AS node và Token Store** | Node không biết trạng thái hiện tại. | Không trả `active: true` theo phỏng đoán. |
| **DB write timeout khi revoke** | Không chắc transaction đã commit hay chưa. | Client xử lý kết quả không chắc chắn; không báo “chắc chắn thu hồi” khi thiếu bằng chứng. |
| **Introspection nhận HTTP 5xx** | Không có phản hồi `active` đáng tin. | RS fail closed khi không có cache hợp lệ. |
| **Cache invalidation message mất** | RS giữ cache `active: true` đến TTL. | TTL bảo đảm không vượt độ trễ thu hồi cam kết. |
| **Thứ tự event đảo** | Event active cũ đến sau revoke. | Không hồi sinh token do xử lý event sai phiên bản/trật tự. |
| **Mất khóa HMAC tra cứu token** | AS không thể index lookup. | Không giả định token active; xử lý sự cố và phục hồi khóa an toàn. |

### Điểm kiểm thử persistence

1. Tạo token `A` còn hạn, introspect xác nhận active.
2. Thu hồi `A`, xác nhận trạng thái đã commit.
3. Khởi động lại node AS hoặc tiến trình cache trong môi trường test.
4. Introspect `A` qua một node khác đã được đồng bộ.
5. Assert **`active: false`** và RS không cấp quyền ngoài cửa sổ cache đã định nghĩa.

Nếu bước 4 trả `active: true`, cần phân biệt **dữ liệu cũ ở replica/cache** với lỗi persistence. Không xóa test chỉ vì hệ thống có eventual consistency; hãy biến thời gian hội tụ thành một yêu cầu đo được.

## 12. Kiến trúc test harness có thể tái lập

Đừng dùng `sleep(30)` rồi hy vọng trạng thái cache đã hết. Test tốt nên điều khiển được **thời gian và điểm đọc/ghi**.

```text
RevocationTestHarness
  |- FakeASClock            # Unix epoch seconds
  |- FakeRSClock            # Kiểm exp/nbf nếu có
  |- MonotonicCacheClock    # Đo TTL cache
  |- InMemoryTokenStore     # Bản ghi token và grant state
  |- FakeIntrospection      # Success / active=false / timeout / 5xx
  |- FakeRevocationEndpoint # Kết quả HTTP và commit hook
  |- FakeReplica            # Replication lag có điều khiển
  |- EventBusStub           # Invalidation trễ, trùng hoặc mất
  |- MockAPI                # Ghi nhận status và side effects
  |- AuditRecorder          # Không lưu credential thô
```

### Ví dụ TypeScript: kiểm bất biến trạng thái

Đoạn code sau là **mô phỏng thuần**, dùng để minh họa unit test. Nó **không phải implementation** RFC 7009/7662 hoàn chỉnh; không chứa xác thực Client, TLS, phân quyền grant, network hay Token Store production.

```typescript
import { describe, expect, it } from "vitest";

type TokenState = {
  expiresAt: number;
  revoked: boolean;
  clientId: string;
};

class FakeAuthorizationServer {
  private tokens = new Map<string, TokenState>();
  constructor(public nowSeconds: number) {}

  seed(token: string, state: TokenState): void {
    this.tokens.set(token, { ...state });
  }

  // Chỉ mô phỏng khi caller đã được xác thực và phân quyền.
  revoke(token: string): 200 {
    const found = this.tokens.get(token);
    if (found) found.revoked = true;
    return 200; // Không công bố token có tồn tại hay không.
  }

  introspect(token: string): { active: boolean } {
    const state = this.tokens.get(token);
    if (!state) return { active: false };
    return {
      active: !state.revoked && this.nowSeconds < state.expiresAt
    };
  }
}

const T0 = 2_000_000_000;

describe("verify after revocation", () => {
  it("active trước revoke, inactive sau revoke dù chưa expired", () => {
    const server = new FakeAuthorizationServer(T0 + 10);
    server.seed("token-A", {
      expiresAt: T0 + 600, revoked: false, clientId: "orders-web"
    });

    expect(server.introspect("token-A").active).toBe(true);
    expect(server.revoke("token-A")).toBe(200);
    expect(server.introspect("token-A")).toEqual({ active: false });
  });

  it("revoke nhiều lần và revoke token lạ đều 200", () => {
    const server = new FakeAuthorizationServer(T0 + 10);
    server.seed("token-A", {
      expiresAt: T0 + 600, revoked: false, clientId: "orders-web"
    });

    expect(server.revoke("token-A")).toBe(200);
    expect(server.revoke("token-A")).toBe(200);
    expect(server.revoke("unknown-token")).toBe(200);
    expect(server.introspect("token-A").active).toBe(false);
  });

  it("không thu hồi nhầm token B độc lập", () => {
    const server = new FakeAuthorizationServer(T0 + 10);
    const state = {
      expiresAt: T0 + 600, revoked: false, clientId: "orders-web"
    };
    server.seed("token-A", state);
    server.seed("token-B", state);

    server.revoke("token-A");
    expect(server.introspect("token-A").active).toBe(false);
    expect(server.introspect("token-B").active).toBe(true);
  });
});
```

**Giới hạn quan trọng:** test ở trên chỉ chứng minh logic map nội bộ. Nó **không đủ** để kết luận hệ thống production xử lý revocation an toàn. Cần integration/end-to-end tests với endpoint thật, credential thật trong môi trường test, kho trạng thái có transaction, cache, replica và authorization middleware.

### Test đồng hồ: revoked và expired phải độc lập

```text
Token A: issued=T0, exp=T0+600

T0+1:  active=true
T0+2:  revoke(A) commit
T0+3:  active=false       # Do revoke, chưa đến exp
T0+601: active=false      # Cũng đã expired
```

Nếu chỉ thử ở `T0+601`, không thể biết logic revoke có hoạt động hay không vì token đã hết hạn. Hãy **giữ `exp` đủ xa** trong test chính để cô lập nguyên nhân.

## 13. Kiểm thử HTTP xuyên suốt sau thu hồi

Một bài kiểm thử tích hợp có thể áp dụng các bước:

1. Tạo Client test có grant/quyền hợp lệ và xin token `A` cho `orders-api`.
2. Gọi `GET /orders/42` với `A`; **trước revoke phải được phép** theo fixture.
3. Nếu cần, tạo một **positive cache hit** ở RS/gateway bằng một lần introspection trước đó.
4. Gửi `POST /revoke` từ đúng Client, bằng một credential xác thực riêng, qua HTTPS.
5. Assert revocation response theo RFC 7009; **không suy kết quả khác từ HTTP 200**.
6. Đọc trạng thái AS từ nguồn có thẩm quyền trong test; hoặc introspect qua đường xác minh có bảo đảm tính mới.
7. Assert introspection **`active: false`** sau khi commit/replica hội tụ theo cam kết.
8. Gửi lại `A` tới RS **sau hạn cache/SLA**, assert không có dữ liệu hay side effect.
9. Kiểm token `B` độc lập vẫn hoạt động; kiểm refresh/grant theo chính sách cascade.
10. Xác nhận log/trace/error không chứa raw token, secret Client hoặc credential introspection.

### Thử trên nhiều Resource Server

Nếu token `A` được AS cho phép dùng tại nhiều audience, cần kiểm **tất cả nơi token được chấp nhận trước revoke**, chẳng hạn gateway `orders` và `reports`. Việc token bị từ chối ở một RS **không tự chứng minh** RS khác đã cập nhật cache.

Ngược lại, nếu `A` chỉ có `aud=api://orders`, việc gọi `payments-api` nhận 401/403 không chứng minh revoke vì sai audience đã đủ để từ chối từ trước.

### Phản hồi HTTP cần phân loại

| Nguồn/điều kiện | Mã thường phù hợp | Ý nghĩa |
|---|---|---|
| Revocation endpoint xử lý request hợp lệ, kể cả token lạ. | **200 OK**. | Không tiết lộ token có tồn tại; không bảo đảm cache RS đã hết. |
| Introspection hợp lệ, token inactive. | **200 OK** với `active: false`. | AS không công nhận token đang hoạt động cho bên hỏi. |
| RS nhận token đã revoked/expired. | **401 Unauthorized**, có thể `invalid_token`. | Không chấp nhận Bearer credential. |
| RS nhận token active nhưng thiếu scope/quyền. | **403 Forbidden**, có thể `insufficient_scope`. | Token không có quyền thực hiện thao tác. |
| AS/introspection hỏng và không có cache hợp lệ. | **503 Service Unavailable** hoặc mã lỗi phụ thuộc theo API. | Không thể xác minh; **không cấp quyền**. |

Không copy HTTP 401 từ **AS introspection credential failure** thành `invalid_token` của Client: đó là hai ranh giới xác thực khác nhau.

## 14. Ma trận kiểm thử sau revocation

### A. Giao thức và trạng thái AS

| Test case | Kỳ vọng |
|---|---|
| Token `A` active và còn hạn trước revoke. | Có thể introspect `active: true`; API được phép theo policy. |
| Revoke `A` với Client hợp lệ. | Endpoint xử lý HTTP 200; trạng thái A bị vô hiệu. |
| Revoke `A` lần hai. | HTTP 200 theo nguyên tắc không tiết lộ sự tồn tại. |
| Revoke token không tồn tại. | HTTP 200 theo RFC 7009. |
| Revoke không có tham số `token`. | Lỗi request thích hợp, không thay đổi token khác. |
| Client không có quyền revoke token của bên khác. | Không thay đổi token ngoài quyền; không tiết lộ metadata của token đó. |
| `token_type_hint` không nhận biết hoặc sai so với loại token. | Không dựa riêng vào hint để kết luận token sai; `unsupported_token_type` dành cho loại token mà AS không hỗ trợ thu hồi. |
| Sau commit, introspect `A` ở nguồn có thẩm quyền. | `active: false`. |
| Token `B` độc lập và còn hạn. | Tiếp tục `active: true` nếu policy khác đạt. |
| AS restart sau commit revoke. | `A` vẫn inactive. |

### B. RS, gateway và cache

| Test case | Kỳ vọng |
|---|---|
| Gọi lại API với `A` trước khi cache cũ hết, cache được phép. | Hành vi đúng thời gian cache đã định nghĩa; **không tuyên bố thu hồi tức thì**. |
| Gọi lại sau TTL/SLA đã cam kết. | Không cấp quyền; thường 401. |
| Có sự kiện invalidation đã được áp dụng thành công. | Cache entry A bị vô hiệu; request tiếp theo từ chối. |
| Sự kiện invalidation trùng lặp, đảo thứ tự hoặc bị mất. | Không hồi sinh token; cơ chế TTL bảo đảm độ mới tối đa theo chính sách. |
| AS trả `Cache-Control: no-store` cho introspection. | RS không cache kết quả đó. |
| Cache active còn TTL nhưng `exp` đã qua. | RS vẫn từ chối token hết hạn; không dùng cache để vượt `exp`. |
| Gateway đã từ chối, backend có đường gọi trực tiếp. | Backend tự xác minh hoặc từ chối direct traffic chưa được bảo vệ. |
| Token sai audience/scope từ trước revoke. | Test riêng đúng lý do, không tính là bằng chứng revocation thành công. |
| RS không có cache hợp lệ và AS timeout. | Fail closed; không cho phép chỉ vì token từng active. |

### C. Credential liên quan và hệ thống phân tán

| Test case | Kỳ vọng |
|---|---|
| Revoke access token A, policy không cascade tới refresh token. | A inactive; refresh token được đánh giá riêng. |
| Revoke refresh token R, policy cascade grant. | R không dùng refresh; các access token liên quan bị ảnh hưởng đúng hợp đồng. |
| Revoke grant G1 nhưng G2 độc lập. | Không ảnh hưởng nhầm G2. |
| Refresh đang chạy đồng thời với revoke grant. | Không phát token active từ grant đã bị thu hồi sau điểm commit được quy định. |
| Replica đọc trễ sau commit. | Đo thời gian hội tụ và tuân thủ SLA; không che hiện tượng bằng test sleep mơ hồ. |
| Cùng token A bị revoke đồng thời từ nhiều request. | Trạng thái cuối inactive, không race làm active trở lại. |
| Revocation HTTP response bị mất sau commit. | Client/test báo trạng thái không chắc chắn cho đến khi có bước xác minh đáng tin. |
| Token đã expired từ trước revocation. | Không dùng kết quả inactive đơn thuần để “chứng minh” hiệu lực revocation. |

## 15. Observability và cách kiểm tra thực tế mà không lộ token

Khi điều tra một sự kiện thu hồi, thường cần biết **yêu cầu thu hồi xảy ra khi nào**, **AS commit khi nào** và **RS từ chối từ khi nào**. Nhưng credential Bearer không được xuất hiện trong log.

### Metric và dấu vết hữu ích

| Dữ liệu nên ghi | Mục tiêu |
|---|---|
| `revocation_request_id` hoặc trace ID độc lập. | Liên kết sự kiện trên Client/AS/RS. |
| `client_id`/principal có kiểm soát và kết quả kiểm quyền. | Xác định ai yêu cầu thu hồi mà không công bố secret. |
| `token_id` nội bộ hoặc tham chiếu audit đã được bảo vệ. | Đối chiếu trạng thái token trong kênh có phân quyền. |
| `revoke_committed_at`. | Định thời điểm nguồn có thẩm quyền đã ghi trạng thái mới. |
| `introspection_active_false_seen_at` theo RS. | Đo thời gian lan truyền trạng thái. |
| `last_positive_cache_expiry_at` và invalidation latency. | Phân tích cửa sổ chấp nhận token cũ. |
| Tỷ lệ 401 `invalid_token` và lỗi 5xx/timeout introspection. | Phân biệt từ chối credential với sự cố hạ tầng. |
| `issuer`/`tenant`/`audience` đã kiểm soát. | Phát hiện nhầm ranh giới tin cậy ở hệ thống nhiều miền. |

**Không log** raw bearer token, raw refresh token, header `Authorization`, credential introspection, client secret hoặc JWT assertion còn hiệu lực. Nếu dùng HMAC/digest làm index tra cứu, cũng cần bảo vệ **lookup tag** khỏi các kênh log/telemetry công khai vì nó có thể liên kết dữ liệu token.

### Đo độ trễ hiệu lực thu hồi

```text
revocation_propagation_delay =
    first_time_RS_consistently_denies_A
    - revoke_committed_at
```

Phép đo cần cẩn trọng: request mẫu có thể đến giữa hai mốc và bị ảnh hưởng bởi lịch thăm dò. Nên ghi **cửa sổ đo và độ phân giải thăm dò**, không công bố độ trễ “0 ms” chỉ từ một request thất bại tình cờ.

Một SLA ví dụ “mọi RS đích ngừng chấp nhận token trong tối đa 10 giây sau commit” cần được kiểm **trên từng region, gateway, route và tình huống AS lỗi**. Nếu hệ thống hiện có cache 30 giây không invalidation, cần sửa thiết kế hoặc đặt SLA thực tế; không làm giả kết quả kiểm thử.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ assert `POST /revoke` trả 200. | Không chứng minh token bị RS từ chối. | Kiểm AS state, introspection và API sau revoke. |
| Dùng token đã expired làm test revoke. | `active: false` dù revocation hỏng. | Dùng token còn hạn, active trước revoke. |
| Cho rằng `active: false` xác nhận đúng lý do “revoked”. | Nhầm expired, unknown, policy-denied với revoked. | Có fixture và bằng chứng commit trong môi trường test. |
| Bỏ qua cache introspection. | RS có thể nhận token cũ sau khi AS đã revoke. | Định nghĩa và đo TTL/SLA, invalidation khi cần. |
| Cache `active: true` quá `exp` hoặc `no-store`. | Token dùng sau hạn hoặc vi phạm chỉ thị AS. | TTL hữu hạn và kiểm lại hạn mỗi request. |
| Khi AS timeout, coi token trước đó active nên tiếp tục cho qua. | Fail open, không có xác minh đáng tin. | Chỉ dùng cache còn hạn được phép; ngoài ra fail closed. |
| Coi revoking access token tự động revoke refresh token. | Kiểm sai policy, bỏ sót credential có thể cấp token mới. | Xác định cascade và kiểm từng loại credential. |
| Cho rằng logout UI là bằng chứng đã revoke tại AS. | Token còn sống dù Client đã xóa local session. | Thực hiện luồng thu hồi và xác minh hiệu lực theo thiết kế. |
| Kiểm RS qua endpoint sai audience hoặc thiếu scope. | Test 401/403 “pass” từ trước khi revoke. | Dùng endpoint được phép trước revoke, thêm negative test riêng. |
| Chỉ đọc replica cũ rồi kết luận revoke thất bại vĩnh viễn. | Không phân biệt lag và bug. | Đọc nguồn authoritative, đo convergence và SLA. |
| Không kiểm request đang xử lý trước revoke. | Mong revocation hoàn tác side effect đã xảy ra. | Định nghĩa điểm kiểm quyền/cancellation cho tác vụ dài. |
| Ghi raw token vào log để đối chiếu. | Token bị lộ lần nữa qua hệ thống quan sát. | Dùng correlation ID/audit reference được bảo vệ. |
| Trả lỗi credential RS↔AS như lỗi Client token. | Client refresh/re-login không cần thiết, khó chẩn đoán. | Phân biệt HTTP 401/403/503 theo ranh giới. |

## 17. Câu hỏi tự kiểm tra

**1. Client gửi `POST /revoke` nhận HTTP 200. Có thể khẳng định token vừa bị thu hồi và tất cả RS đã từ chối ngay không?**  
Không. RFC 7009 trả 200 cả với token không tồn tại/không hợp lệ. Nếu AS có positive cache ở RS, trạng thái mới còn có thể cần thời gian lan truyền. Cần kiểm trạng thái và thời gian hội tụ riêng.

**2. Introspection trả `HTTP 200 + {"active": false}` sau revoke nghĩa là gì?**  
AS không công nhận token đang hoạt động cho bên introspect. Kết quả này **không tự nói rõ nguyên nhân là revoke**, trừ khi test có bằng chứng token trước đó active/còn hạn và trạng thái thu hồi được commit.

**3. Token A còn hạn 5 phút, RS cache `active: true` 30 giây. Có bảo đảm revoke A hiệu lực ở RS ngay không?**  
Không, trừ khi có invalidation/thiết kế khác đáp ứng cam kết. TTL của cache dương quyết định một phần cửa sổ RS còn dùng trạng thái cũ.

**4. Nếu revocation endpoint timeout, Client có chắc token vẫn active không?**  
Không. AS có thể đã commit revoke nhưng response bị mất. Cần xử lý kết quả không chắc chắn và xác minh lại qua kênh được phép, không suy luận từ timeout.

**5. Revoke access token có làm refresh token cùng grant bị từ chối không?**  
Không được mặc định. Phải dựa vào hợp đồng và chính sách cascade của AS; kiểm từng credential cần được vô hiệu hóa.

**6. AS introspection 5xx, RS không có cache còn hạn. RS có thể cho qua để giữ SLA uptime không?**  
Không. **Fail closed** không cấp tài nguyên khi thiếu bằng chứng hợp lệ; có thể trả 503 để phân biệt lỗi phụ thuộc với token bị từ chối.

**7. Một request được RS xác minh trước revoke, nhưng phản hồi trả sau khi revoke. Có phải lỗi bảo mật mặc định không?**  
Không mặc định. Việc có cần kiểm lại giữa tác vụ hay hủy tác vụ sau revoke là **chính sách riêng cho công việc dài hoặc nghiệp vụ nhạy cảm**.

## 18. Checklist triển khai và ghi nhớ

Trước khi tuyên bố hệ thống đã kiểm tra đầy đủ sau revocation:

1. **Tạo token active và còn hạn trước revoke**, xác minh route/audience/scope và quyền nghiệp vụ đúng.
2. **Gửi yêu cầu RFC 7009 từ caller có quyền**; không nhầm HTTP 200 với bằng chứng token từng tồn tại hoặc mọi RS đã cập nhật.
3. **Xác minh trạng thái có thẩm quyền ở AS** sau commit và kiểm introspection mới trả Boolean `active: false`.
4. **Gửi lại token cũ đến đúng API được phép trước revoke**; assert không có dữ liệu hay side effect sau thời điểm hiệu lực đã cam kết.
5. **Kiểm tất cả gateway/RS/region áp dụng**, bao gồm route khác mà token từng được phép dùng và đường bypass backend.
6. **Đo cache TTL và propagation delay**, tôn trọng `Cache-Control: no-store`, `exp` và chính sách độ trễ thu hồi.
7. **Kiểm các token liên quan** theo policy: access, refresh, grant/token family; không thu hồi nhầm credential độc lập.
8. **Thử race condition:** nhiều revoke, revoke đồng thời refresh, request được xác minh trước/sau điểm commit và event invalidation đến trễ.
9. **Thử replication/restart/partition:** không hồi sinh token do stale state, nhận biết kết quả không chắc chắn và fail closed khi AS không sẵn sàng.
10. **Phân biệt giao thức và HTTP semantics:** `revoke 200`, `introspection active:false`, RS `401`, thiếu quyền `403`, lỗi phụ thuộc thường `503`.
11. **Giữ audit/telemetry an toàn**, không ghi raw Bearer/refresh token và credential nội bộ.
12. **Công bố SLA thu hồi thực tế**, dựa trên kết quả đo và giới hạn cache/invalidation, thay vì hứa “thu hồi ngay” khi kiến trúc không bảo đảm.

**Ghi nhớ cốt lõi:** **Kiểm tra sau revocation là kiểm tra sự chuyển đổi trạng thái và khả năng thực thi trên toàn đường đi**, không chỉ kiểm HTTP 200 của revocation endpoint. Với opaque access token, AS nắm trạng thái có thẩm quyền, RS thường xác minh bằng RFC 7662 và phải từ chối token không còn active. Mức độ “ngay lập tức” phụ thuộc cache, replica, mạng và chính sách của hệ thống; khi không thể xác minh, nguyên tắc vẫn là **không cấp quyền nếu thiếu bằng chứng hợp lệ**.

### Tài liệu tiêu chuẩn

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
