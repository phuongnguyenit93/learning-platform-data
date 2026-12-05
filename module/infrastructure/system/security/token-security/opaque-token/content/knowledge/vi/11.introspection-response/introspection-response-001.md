# Trường `active` trong OAuth 2.0 Token Introspection Response

Khi một **Resource Server (RS)** nhận **opaque access token**, chuỗi token không tự cho biết nó còn hiệu lực hay đã bị thu hồi. Trong OAuth 2.0, một cơ chế phổ biến để RS hỏi **Authorization Server (AS)** là **Token Introspection**, được mô tả tại **RFC 7662**. Trường quan trọng nhất trong kết quả introspection là **`active`**.

`active` là một **giá trị boolean** cho biết Authorization Server đánh giá token đang hoạt động hay không tại thời điểm kiểm tra, theo chính sách và ngữ cảnh của AS. Hai giá trị hợp lệ là **`true`** và **`false`**. Dù nhận được `active: true`, RS vẫn phải kiểm tra **audience, scope, thời hạn, chủ thể, quyền trên tài nguyên** và những ràng buộc khác trước khi cho phép request.

Bài học này đi sâu vào ngữ nghĩa, cách sử dụng và các giới hạn của **trường `active` trong introspection response**. Đây là phần thiết yếu khi thiết kế hệ thống xác minh opaque token an toàn, có khả năng thu hồi, caching và xử lý lỗi phù hợp.

## 1. Vị trí của `active` trong kiến trúc OAuth 2.0

Trong một luồng điển hình:

1. **Authorization Server** phát hành access token sau khi đánh giá client, quyền ủy nhiệm, scope, audience và các chính sách.
2. **Client** gửi access token đến **Resource Server** qua kết nối được bảo vệ, thường trong header `Authorization: Bearer ...`.
3. **Resource Server** gửi token tới endpoint **introspection** được tin cậy (hoặc dùng cơ chế tra cứu trạng thái tương đương).
4. **Authorization Server** trả về JSON chứa **`active`** và, khi phù hợp, các metadata liên quan.
5. **Resource Server** dùng kết quả để xác minh token, sau đó thực hiện các kiểm tra truy cập cụ thể của request.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/123 + Bearer opaque token
    RS->>AS: POST /introspect (RS được xác thực)
    AS->>AS: Kiểm tra trạng thái token và policy
    AS-->>RS: HTTP 200 + JSON {active, metadata...}
    alt active=false
        RS-->>C: Từ chối token
    else active=true
        RS->>RS: Kiểm tra audience, scope, quyền tài nguyên
        alt Đủ điều kiện
            RS-->>C: 200 OK
        else Không đủ điều kiện
            RS-->>C: 401 / 403 / 404 phù hợp
        end
    end
```

**Điểm cần nhớ:** `active` là **câu trả lời từ AS về trạng thái token**, không phải quyết định phân quyền cuối cùng của RS. Nơi kiểm tra một token có được dùng cho đơn hàng số 123 hay không vẫn là RS hoặc bộ máy chính sách mà RS tin cậy.

## 2. Định nghĩa chuẩn của trường `active`

RFC 7662 định nghĩa `active` là chỉ dấu boolean cho biết token được trình đang hoạt động hay không. **Một phản hồi introspection thành công bắt buộc có trường `active`**.

Ví dụ tối giản khi token không hoạt động:

```json
{
  "active": false
}
```

Ví dụ khi token hoạt động:

```json
{
  "active": true
}
```

Một phản hồi có `active: true` có thể kèm các metadata khác; ví dụ chỉ có `active` là hợp lệ về mặt cấu trúc, nhưng **có thể không cung cấp đủ dữ liệu để Resource Server quyết định cho phép API request**.

### 2.1. `active` có kiểu dữ liệu gì?

Trong JSON, `active` phải là **boolean thực sự**:

| Giá trị JSON | Hợp lệ cho `active`? | Cách RS xử lý |
| --- | --- | --- |
| `true` | Có | Tiếp tục các kiểm tra bắt buộc khác |
| `false` | Có | Không cho token đi qua bước validation |
| `"true"` | Không: đây là chuỗi | Từ chối, ghi nhận lỗi hợp đồng |
| `"false"` | Không: đây là chuỗi | Từ chối, không ép kiểu |
| `1` / `0` | Không: đây là số | Từ chối |
| `null` | Không | Từ chối |
| Không có trường `active` | Không đúng phản hồi introspection thành công | Không cấp quyền |

Một lỗi thường gặp trong ngôn ngữ có quy tắc ép kiểu linh hoạt là:

```javascript
// Pseudocode: không sử dụng truthiness làm căn cứ cho phép.
if (introspection.active) {
  allowRequest(); // NGUY HIỂM nếu active là chuỗi "false".
}
```

Cách tiếp cận đúng là kiểm tra **đúng kiểu và đúng giá trị**:

```javascript
// Minh họa điều kiện cốt lõi trong JavaScript.
if (introspection.active !== true) {
  denyRequest();
} else {
  continueWithAudienceScopeAndResourceChecks();
}
```

Không được coi một JSON bất kỳ có thuộc tính `active` là đã được tin cậy: bản thân **phản hồi phải đến từ endpoint AS được cấu hình, được bảo vệ bằng TLS, với cơ chế xác thực và kiểm tra HTTP/JSON thích hợp**.

### 2.2. `active: true` khẳng định điều gì?

Theo cách diễn giải điển hình, AS có thể đặt `active: true` khi đồng thời xác định rằng:

- Token thực sự do AS phát hành hoặc thuộc tập token AS chịu trách nhiệm xác minh.
- Token chưa bị thu hồi hoặc vô hiệu hóa theo chính sách AS.
- Token vẫn nằm trong khoảng thời gian hiệu lực, không quá hạn.
- Những điều kiện khác mà AS áp dụng để coi token đang hoạt động đã thỏa mãn.
- RS đang introspect có đủ quyền nhận thông tin về token theo chính sách của AS.

**Định nghĩa chính xác của “active” có thể khác giữa các AS**. Chẳng hạn, AS có thể đánh giá trạng thái của tài khoản, phiên hoặc grant khi trả lời. Không nên tự giả định mọi AS đều kiểm tra tất cả những điều kiện này nếu chưa được mô tả trong hợp đồng tích hợp.

`active: true` **không** có nghĩa:

- Token được phép dùng tại mọi Resource Server.
- Token có tất cả các scope có thể có.
- Token có quyền trên mọi đối tượng dữ liệu của người dùng.
- Quyền sẽ không thay đổi hoặc token sẽ còn active ở request tiếp theo.
- Caller đã được xác thực như người dùng theo giao thức OpenID Connect.
- Token là JWT, hay có thể phân tích từ chuỗi opaque để lấy claim.

### 2.3. `active: false` có thể phản ánh nhiều trường hợp

AS có thể trả `active: false` khi token:

- Không tồn tại trong hệ thống hoặc không được nhận diện.
- Không còn trong thời hạn hiệu lực.
- Đã bị thu hồi.
- Bị vô hiệu hóa theo trạng thái grant, phiên hoặc chính sách khác.
- Không hợp lệ hoặc không được phép tiết lộ cho RS đang gọi introspection theo chính sách AS.

**RS không thể phân biệt chính xác lý do chỉ từ `active: false`**. RFC 7662 khuyến nghị không tiết lộ thêm thông tin về token không hoạt động, nhằm tránh biến introspection thành công cụ dò token.

Nếu cần điều tra lý do thu hồi hoặc hết hạn, hệ thống nên dùng **audit và observability được phân quyền tại AS**. Không bổ sung chi tiết nhạy cảm vào phản hồi introspection cho mọi caller.

## 3. Request và response introspection hoàn chỉnh

Giả sử ứng dụng báo cáo `reporting-app` được cấp một opaque token để đọc đơn hàng từ `https://api.orders.example`.

Client gọi API:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_N7d3v8Qr...example...
```

RS dùng một kênh đã được xác thực để gửi introspection:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_N7d3v8Qr...example...&token_type_hint=access_token
```

Trong đó:

- `token` là tham số **bắt buộc** theo RFC 7662.
- `token_type_hint` là gợi ý **tùy chọn** để AS tối ưu tra cứu. Giá trị `access_token` không phải bằng chứng cho loại hoặc hiệu lực của token.
- Phần thân phải được mã hóa theo chuẩn `application/x-www-form-urlencoded`.
- Header Basic là **ví dụ** cho một RS được cấu hình như confidential client; AS có thể hỗ trợ các cơ chế khác như mTLS hoặc private-key JWT.
- Endpoint phải được cấu hình sẵn và bảo vệ bằng HTTPS. RS không được lấy URL introspection từ dữ liệu do client/token tự khai.

Phản hồi khi token đang hoạt động có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "reporting-app",
  "sub": "user-42",
  "token_type": "Bearer",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000,
  "iat": 1893455700
}
```

Đây là JSON và giá trị **minh họa**, không đại diện cho một token hay người dùng thực tế. Các metadata ngoài `active` không bắt buộc xuất hiện trong mọi phản hồi introspection.

### 3.1. Những trường đi kèm thường được RS sử dụng

| Trường | Ý nghĩa | Lưu ý khi xử lý |
| --- | --- | --- |
| `active` | Token đang hoạt động theo AS hay không | Bắt buộc; kiểm tra **boolean** |
| `scope` | Phạm vi quyền được cấp | Dùng cho thao tác cụ thể, so khớp token scope chính xác |
| `client_id` | Ứng dụng được cấp token | Không đồng nhất với chủ thể người dùng |
| `sub` | Chủ thể token mô tả | Có thể là người dùng hoặc client tùy grant/profile |
| `aud` | Resource Server/token audience được dự định sử dụng | RS phải kiểm tra đúng đích API |
| `iss` | Bên phát hành | Kết hợp trust configuration với metadata theo hợp đồng |
| `exp` | Mốc hết hạn dạng Unix seconds | Không cache lâu hơn hạn token |
| `iat` | Mốc token được phát hành | Áp dụng nếu policy/profile cần |
| `nbf` | Thời điểm trước đó token chưa có hiệu lực | Áp dụng nếu AS cung cấp và hợp đồng yêu cầu |
| `token_type` | Loại token như Bearer | Không thay thế kiểm tra sender constraint nếu có |

RFC 7662 còn cho phép metadata mở rộng. Nếu AS và RS cần `tenant_id`, `authorization_details` hoặc những thuộc tính riêng, phải **định nghĩa rõ tên, kiểu dữ liệu, cách xác thực và tác động phân quyền**, không suy từ `active`.

### 3.2. Token không hoạt động: response tối giản

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

Đây là một **introspection request xử lý thành công**, với kết luận **token không hoạt động**. Không được hiểu HTTP 200 là “cho phép API”.

AS nên hạn chế trả metadata kèm token inactive, nhằm ngăn tiết lộ sự tồn tại, chủ thể, scope hoặc nguyên nhân vô hiệu hóa.

### 3.3. Lỗi endpoint khác với token inactive

Giả sử credential của Resource Server dùng introspection đã hết hiệu lực:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "invalid_client"
}
```

Đây chỉ là **phản hồi lỗi minh họa** cho trường hợp RS không xác thực được với AS. Nó **không phải** đối tượng JSON introspection thành công và **không phải** bằng chứng token client inactive.

Phân biệt:

| Kết quả từ introspection | Ý nghĩa | Hành động RS |
| --- | --- | --- |
| HTTP 200, JSON `{"active": true, ...}` | AS công nhận token đang hoạt động | Tiếp tục kiểm tra audience/scope/quyền |
| HTTP 200, JSON `{"active": false}` | AS báo token không hoạt động | Từ chối token |
| HTTP 200 nhưng `active` thiếu hoặc sai kiểu | Phản hồi không phù hợp hợp đồng | Không cấp quyền; ghi nhận lỗi tích hợp |
| HTTP 401/403 từ AS | Lỗi xác thực/phân quyền caller introspection | Không cấp quyền; kiểm tra AS credential/policy |
| HTTP 5xx từ AS | AS gặp sự cố | Không tự xác nhận token; xử lý dependency failure |
| Timeout, lỗi TLS, JSON lỗi | Không thu được bằng chứng xác minh hợp lệ | Chỉ sử dụng cache còn hạn nếu chính sách cho phép; nếu không fail closed |

Một API có thể trả **503 Service Unavailable** cho client khi hệ thống introspection gặp lỗi tạm thời. Không buộc phải gán mọi sự cố AS thành **401 invalid_token**; phân biệt nguyên nhân giúp vận hành và xử lý retry đúng.

## 4. Từ `active` đến quyết định ALLOW thực sự

Cách diễn đạt hợp lý là:

```text
allowRequest =
    verifiedIntrospectionResponse
    AND active_is_boolean_true
    AND correctAudience
    AND requiredScopesPresent
    AND tokenTimeAndSenderBindingAcceptable
    AND principalMayAccessRequestedResource
    AND currentBusinessPolicyAllowsAction
```

Thứ tự giúp tránh xử lý dữ liệu khi token không được phép.

### 4.1. Kiểm tra audience

Token `active: true` nhưng có:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Khi trình token này đến **Orders API**, RS phải từ chối vì audience không khớp. Scope mang tên `orders.read` **không bù được** việc token được cấp cho **Billing API**.

Audience là định danh logic do AS và RS thống nhất; không kiểm tra bằng phép `startsWith` dễ bị qua mặt bởi chuỗi như `https://api.orders.example.attacker.test`. Nếu AS hỗ trợ nhiều audience, phải so khớp thành viên chính xác của tập định danh được cấp.

### 4.2. Kiểm tra scope

Token `active: true`, audience Orders đúng, nhưng chỉ có scope `orders.read`:

- `GET /orders/{id}` có thể thỏa **bước scope** nếu API yêu cầu `orders.read`.
- `DELETE /orders/{id}` phải bị từ chối nếu API yêu cầu `orders.delete`.

`scope` thường gồm các chuỗi phân tách bằng dấu cách. Cần kiểm tra **phần tử chính xác**, không dùng phép tìm chuỗi con:

```text
scopes = parseSpaceDelimitedTokens("orders.read orders.export")
assert "orders.read" in scopes
assert "orders.delete" not in scopes
```

Scope là giới hạn quyền ủy nhiệm; nó **không tự nói chủ thể được truy cập mọi đơn hàng**.

### 4.3. Kiểm tra chủ thể và quyền đối tượng

Giả sử metadata tin cậy cho biết `sub: user-42` và scope `orders.read`. Nếu request muốn đọc đơn `ord-999` thuộc `user-99`, RS vẫn cần từ chối nếu không có quyền chia sẻ, ủy quyền quản trị hoặc chính sách phù hợp.

```text
allowReadOrder =
    tokenValidatedForOrdersAPI
    AND hasExactScope("orders.read")
    AND order.tenantId in verifiedPrincipal.allowedTenants
    AND (
        order.ownerId == verifiedPrincipal.subject
        OR sharingPolicy.grantsRead(verifiedPrincipal, order)
    )
```

Chủ thể, client và tenant phải được xác định từ nguồn đáng tin. Không sử dụng `X-User-Id` hoặc `X-Tenant-Id` tự khai của client để bỏ qua kiểm tra quyền.

### 4.4. Những trường hợp RS thiếu metadata cần thiết

AS có thể chỉ trả `{"active": true}`. Phản hồi này đáp ứng yêu cầu tối thiểu của RFC 7662, nhưng nếu RS bắt buộc kiểm tra audience và scope mà không được cung cấp chúng, **RS không đủ căn cứ để ALLOW**.

Cách xử lý:

1. Thống nhất **metadata tối thiểu** trong hợp đồng AS–RS cho từng API.
2. Có thể áp dụng cơ chế **ràng buộc tin cậy tương đương** nếu kiến trúc đã thiết kế rõ.
3. Khi thiếu bằng chứng về điều kiện bắt buộc, **từ chối hoặc trả lỗi tích hợp**, không mặc định token có mọi quyền.

Nguyên tắc này không mâu thuẫn với `active: true`: AS đang xác nhận trạng thái token; RS vẫn cần xác minh **quyền sử dụng token trong ngữ cảnh của mình**.

## 5. `active` liên hệ thế nào với hết hạn và thu hồi?

Một access token có thể thay đổi trạng thái khi thời gian hoặc chính sách thay đổi. Với nhiều AS, trạng thái hoạt động được đánh giá từ nguồn dữ liệu server.

```mermaid
stateDiagram-v2
    [*] --> ChuaPhatHanh: Chưa tồn tại / chưa được cấp
    ChuaPhatHanh --> DangHoatDong: AS cấp token hợp lệ
    DangHoatDong --> HetHan: Đến thời hạn
    DangHoatDong --> BiThuHoi: Revoke token / grant
    DangHoatDong --> KhongHopLeTheoChinhSach: Policy / session không còn cho phép
    HetHan --> [*]
    BiThuHoi --> [*]
    KhongHopLeTheoChinhSach --> [*]
    note right of DangHoatDong: Thường active = true theo ngữ cảnh AS
    note right of BiThuHoi: active = false nếu AS đánh giá token đã thu hồi
```

Sơ đồ này là **mô hình tư duy**, không phải state machine mà RFC 7662 bắt buộc mọi AS phải triển khai. Một token cũng có thể **chưa đến thời điểm có hiệu lực** hoặc không được tiết lộ cho caller, và AS có thể trả `active: false` tùy chính sách. Không suy ra khả năng “kích hoạt lại” một token đã thu hồi từ ví dụ trạng thái.

### 5.1. Token hết hạn

Nếu AS xác định token đã hết hạn, introspection thường báo `active: false`. Nếu response có `exp`, giá trị này là **thời điểm Unix seconds**, ví dụ:

```json
{
  "active": true,
  "exp": 1893456000
}
```

Ngay cả khi AS trả trạng thái active, RS có thể dùng `exp` để giới hạn cache và áp dụng những điều kiện thời gian mà hợp đồng RS yêu cầu.

**Không nhầm `exp` với `expires_in`**: `exp` là mốc thời gian tuyệt đối; `expires_in` trong phản hồi token endpoint biểu thị số giây hiệu lực tính từ thời điểm liên quan đến phát hành token.

### 5.2. Token bị thu hồi

Theo RFC 7009 hoặc cơ chế quản trị của AS, token có thể bị vô hiệu hóa trước `exp`. Introspection mới sẽ có thể thấy trạng thái này và trả `active: false`.

Ví dụ: client nhận token hiệu lực 10 phút. Sau 2 phút, người dùng thu hồi quyền. Nếu RS **introspect trực tiếp**, request kế tiếp có thể bị từ chối theo trạng thái mới. Nếu RS **cache kết quả active**, token có thể vẫn được chấp nhận đến khi cache hết hạn hoặc bị invalidation.

Vì thế **`active: true` chỉ là ảnh chụp trạng thái tại thời điểm introspection hoặc thời điểm cache được ghi**, không phải cam kết bất biến suốt thời hạn token.

### 5.3. Phân biệt revoke, logout và đổi quyền

- **Thu hồi token**: khiến token hoặc grant liên quan không còn được AS chấp nhận theo chính sách.
- **Đăng xuất client**: có thể chỉ xóa token cục bộ hoặc kết thúc phiên; không tự bảo đảm mọi token bị thu hồi.
- **Đổi quyền trên tài nguyên**: RS có thể từ chối một bản ghi dù token vẫn `active: true`, bởi quyền trên bản ghi đã thay đổi.

Thiết kế cần quy định sự kiện nào làm `active` chuyển false tại AS và sự kiện nào được RS đánh giá trực tiếp ở lớp quyền nghiệp vụ.

## 6. Caching `active: true` và độ trễ thu hồi

Gọi introspection cho mỗi API request làm tăng round trip và phụ thuộc vào AS. RS/gateway có thể cache phản hồi, nhưng **cache là dữ liệu trạng thái theo thời điểm**, nên phải đặt hạn dùng cẩn thận.

### 6.1. Ví dụ 30 giây

| Thời điểm | Sự kiện | Hành vi có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | RS hỏi AS; nhận `active: true`; cache 30 giây | Token được xem là active |
| 10:00:01 | Người dùng thu hồi token tại AS | AS coi token inactive |
| 10:00:10 | RS nhận lại token cũ | Có thể vẫn dùng cache `active: true` |
| 10:00:30 | Cache hết hạn, RS introspect lại | AS trả `active: false`, RS từ chối |

Nếu hệ thống yêu cầu thu hồi có hiệu lực dưới **5 giây**, chỉ sử dụng cache **30 giây** mà không invalidation chủ động sẽ không đáp ứng được. TTL phải xuất phát từ mục tiêu bảo mật, độ nhạy cảm dữ liệu và khả năng vận hành của AS.

### 6.2. Quy tắc TTL

Khi có `exp`, một công thức giới hạn đơn giản:

```text
timeRemaining = max(0, exp - now - allowedClockSkewMargin)
cacheTtl = min(configuredPositiveCacheTtl, timeRemaining)
```

Trong đó:

- `exp` và `now` đều là Unix seconds.
- `configuredPositiveCacheTtl` là giới hạn do chính sách nội bộ quy định.
- `allowedClockSkewMargin` là biên an toàn để tránh cache vượt thời hạn do lệch đồng hồ.
- Khi không có `exp`, phải dùng **TTL tối đa hữu hạn** theo hợp đồng hoặc bỏ cache cho API nhạy cảm.

Nếu token sẽ hết hạn sau 12 giây nhưng cache được cấu hình 60 giây, **không thể giữ kết luận active thêm 60 giây**.

### 6.3. Cache key và phạm vi sử dụng

Một cache key tham khảo:

```text
cacheKey = HMAC(cacheSecret, rawToken)
           + issuerNamespace
           + resourceServerOrCallerContext
```

Điều này giúp hạn chế lộ token thô qua log/cache key và tránh dùng một kết quả introspection cho sai Resource Server. Cần bảo vệ cả metadata trong cache, không chỉ khóa. **Mỗi request vẫn phải kiểm tra audience, scope và quyền tài nguyên**, kể cả khi kết quả `active` lấy từ cache.

RS không được lấy kết quả `active: true` của API A để mặc nhiên cấp quyền tại API B. Với AS giới hạn thông tin theo caller/audience, ngữ cảnh cache càng quan trọng.

### 6.4. Cache `active: false` có nên hay không?

Có thể dùng **negative caching** ngắn hạn để giảm tải AS khi cùng một token không hợp lệ bị gửi lặp lại. Nhưng phải thận trọng:

- Một AS có thể đánh giá token **chưa tới thời điểm hiệu lực** là inactive; cache false quá lâu có thể làm token bị từ chối sau khi bắt đầu có hiệu lực.
- Token giả ngẫu nhiên có thể làm đầy cache với vô số khóa khác nhau.
- Không dùng negative cache cho **timeout, lỗi TLS, HTTP 5xx hoặc lỗi xác thực RS**: đó không phải phản hồi `active: false` hợp lệ.
- Nếu triển khai, giới hạn TTL, dung lượng và phạm vi theo hợp đồng; không coi kết quả false là lời giải thích chính xác cho nguyên nhân.

### 6.5. Invalidation chủ động

AS có thể phát sự kiện thu hồi để RS/gateway xóa cache token hoặc grant liên quan. Khi có nhiều replica/region, cần xử lý:

1. Sự kiện đến trùng hoặc sai thứ tự mà không làm “sống lại” token đã thu hồi.
2. Replica bị ngắt kết nối hoặc bỏ lỡ sự kiện; cache vẫn cần TTL hữu hạn và cơ chế đồng bộ lại.
3. Cache key/hash phù hợp, không phát tán raw Bearer token trong bus/log.
4. Theo dõi thời gian từ lúc AS ghi trạng thái thu hồi đến lúc các RS thực sự từ chối token.

**Thu hồi ở AS thành công không tự chứng minh tất cả RS đã thấy `active: false`.** Cần đo độ trễ và kiểm thử hành vi cuối cùng tại API.

## 7. Xử lý lỗi introspection với nguyên tắc fail closed

Một Resource Server nhận `active` từ AS qua mạng phải chuẩn bị cho lỗi DNS, TLS, timeout, credential sai, AS quá tải, JSON sai định dạng hoặc metadata thiếu.

**Fail closed** nghĩa là **không cấp quyền khi thiếu bằng chứng xác minh bắt buộc**. Nó không bắt buộc mọi lỗi hệ thống đều trả HTTP 401: lỗi dependency có thể trả 503 để client và hệ thống vận hành phân biệt.

| Tình huống | Có thể cho phép truy cập? | Hành vi phù hợp |
| --- | --- | --- |
| `active: true` từ AS tin cậy, đủ metadata | Có thể, sau khi kiểm tra toàn bộ policy | Tiếp tục authorization |
| `active: false` | Không | Từ chối token |
| HTTP 200 nhưng thiếu `active` | Không | Báo lỗi hợp đồng/phản hồi không hợp lệ |
| `active: "false"` hoặc `active: 1` | Không | Từ chối vì sai kiểu |
| HTTP 401 từ introspection endpoint | Không | Kiểm tra credential của RS với AS |
| AS timeout, không có cache hợp lệ | Không | Trả lỗi dịch vụ và báo động |
| AS timeout, có cache còn hạn đúng ngữ cảnh | Theo chính sách | Có thể dùng cache, chấp nhận độ trễ thu hồi |
| AS timeout, chỉ có cache quá hạn | Không | Không dùng lại trạng thái cũ |
| Gateway cung cấp metadata không có bảo đảm nguồn gốc | Không | Xác thực gateway hoặc kiểm tra token lại |
| `active: true` nhưng audience sai | Không | Từ chối tại API hiện tại |

Không dùng phương án “**khi AS gặp lỗi thì mặc định active=true**”. Đó là một sự cố bảo mật, không phải cơ chế bảo đảm tính sẵn sàng.

### 7.1. Giảm chi phí và chống quá tải AS

Đối với API lưu lượng cao, cần kết hợp:

- **Timeout rõ ràng** và giới hạn retry; không retry vô hạn trong đường request.
- **Connection pooling**, giới hạn số introspection đồng thời và circuit breaker có điều kiện.
- **Rate limit** trước khi introspection để token ngẫu nhiên không gây bão request tới AS.
- **Request coalescing** khi có nhiều request đồng thời cùng một token/cache key.
- **Cache TTL ngắn** phù hợp mục tiêu thu hồi và hạn token.
- **Metrics và alert** cho tỉ lệ timeout, 5xx, xác thực RS thất bại, cache hit/miss, p95/p99 latency.
- **Không ghi log raw token**, credential introspection hoặc phản hồi đầy đủ chứa dữ liệu nhạy cảm.

Tối ưu hiệu năng không được làm mất điều kiện `active` và những kiểm tra phân quyền độc lập.

## 8. Pseudocode xử lý `active` đúng cách

Giả sử Orders API cần audience `https://api.orders.example` và scope `orders.read`. Mô tả đường xử lý:

```text
function authorizeGetOrder(request):
    route = strictRoutePolicy("GET", "/orders/{id}")
    if route missing:
        return denyByDefault()

    token = parseExactlyOneBearerToken(request.headers)
    if token missing or malformed or tooLarge:
        return 401 with Bearer challenge

    introspection = trustedIntrospectionOrUnexpiredCache(
        token,
        configuredAs,
        ordersResourceContext
    )

    if introspection unavailable:
        return 503              # không cấp quyền
    if introspection.active is not boolean true:
        return 401              # inactive hoặc phản hồi không hợp lệ

    if !confirmedAudience(introspection, "https://api.orders.example"):
        return 401
    if !requiredMetadataAndTimeConstraintsValid(introspection):
        return 401
    if !senderConstraintSatisfiedIfRequired(introspection, request):
        return 401

    grantedScopes = parseSpaceDelimitedScopes(introspection.scope)
    if "orders.read" not in grantedScopes:
        return 403 with insufficient_scope

    principal = trustedPrincipal(introspection)
    order = ordersRepository.findForAuthorizedTenant(
        principal, request.path.orderId
    )

    if order missing:
        return 404
    if !businessPolicy.canRead(principal, order):
        return 403 or 404 according to API resource policy

    return 200 with permitted order fields
```

Đây là **pseudocode** nhằm minh họa trách nhiệm, không phải mã triển khai đầy đủ. Cần xác định rõ trong chương trình thực tế:

- **Nguồn tin cậy**: URL AS cố định, HTTPS, client authentication/mTLS và hợp đồng phản hồi.
- **Kiểm tra JSON**: phản hồi thành công phải là object hợp lệ có `active` đúng kiểu boolean; các trường bắt buộc khác phải hợp lệ theo policy.
- **Cache**: không dùng entry quá hạn; ràng buộc issuer và context; không kéo dài quá `exp`.
- **Audience**: so khớp đúng định danh API, không dùng prefix của URL.
- **Scope**: so khớp từng scope chính xác, không dùng substring.
- **Subject và tenant**: xác định đúng theo luồng OAuth và metadata đáng tin.
- **Quyền trên bản ghi**: tra cứu/kiểm tra ở lớp dữ liệu hoặc policy engine, có biện pháp tránh truy cập chéo tenant.

### 8.1. Cách trả HTTP status đúng nghĩa

Ở phía **Resource Server nhận Bearer token** (RFC 6750):

- **401 Unauthorized** thường dùng khi thiếu token hợp lệ, token bị từ chối, đã hết hạn hoặc thu hồi.
- **403 Forbidden** thường dùng khi token hợp lệ nhưng không đủ scope; có thể kèm `insufficient_scope`.
- **403 hoặc 404** tùy chính sách khi chủ thể không có quyền trên một tài nguyên cụ thể.
- **503 Service Unavailable** có thể dùng khi AS tạm thời không thể cung cấp kết quả xác minh, đồng thời **không cấp quyền**.

Ví dụ token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ token hợp lệ nhưng thiếu quyền thao tác:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Không nhầm 401 từ AS introspection với 401 từ RS gửi client**: một bên có thể là lỗi xác thực của chính RS khi gọi AS, bên kia là thông báo rằng API request của client không được xác thực thành công.

## 9. Những sai lầm thường gặp với trường `active`

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ nhìn HTTP 200 từ introspection | Token inactive vẫn có thể được chấp nhận | Đọc và kiểm tra `active` boolean |
| Dùng truthiness của `active` | Chuỗi `"false"` có thể bị coi là true | So khớp **`=== true`** hoặc tương đương |
| Cho phép khi thiếu `active` | Bỏ qua hợp đồng RFC 7662 | Từ chối response không hợp lệ |
| `active: true` là đủ để ALLOW | Bỏ qua audience, scope, quyền trên tài nguyên | Kiểm tra tất cả điều kiện độc lập |
| Suy đoán lý do từ `active: false` | Tiết lộ hoặc báo sai trạng thái token | Xem false là kết quả không hợp lệ, dùng audit riêng |
| Dùng cache active quá hạn | Tiếp tục dùng token đã thu hồi/hết hạn | TTL ngắn, theo `exp`, invalidation |
| Coi timeout là `active: false` | Mất phân biệt lỗi AS và trạng thái token | Trả lỗi dependency riêng, fail closed |
| Coi timeout là `active: true` | Mở quyền khi AS lỗi | Chặn request nếu thiếu cache hợp lệ |
| Tin `active` từ header/client tự khai | Dễ bị giả mạo metadata | Tin endpoint AS và kênh xác thực |
| Cache introspection của API A cho API B | Token được dùng sai audience | Cache theo ngữ cảnh, kiểm tra aud mỗi request |
| Đọc token opaque như JWT | Tin claim không đáng tin | Tra trạng thái tại AS hoặc cơ chế tương đương |
| Không kiểm tra quyền bản ghi | Lỗ hổng truy cập chéo user/tenant | Authorization theo đối tượng tại RS |

## 10. Bảng kiểm thử `active` và các nhánh xử lý

| Test case | Kết quả mong đợi |
| --- | --- |
| Token tồn tại, còn hạn và AS trả `active: true` | Tiếp tục kiểm tra audience/scope/authorization |
| AS trả `active: false` | Từ chối token |
| AS trả HTTP 200 nhưng JSON không có `active` | Từ chối, báo lỗi phản hồi |
| AS trả `"active": "false"` | Từ chối vì chuỗi khác boolean |
| AS trả `"active": 1` | Từ chối vì sai kiểu |
| AS trả `"active": null` | Từ chối |
| AS trả JSON hỏng hoặc Content-Type không phù hợp | Không cấp quyền; xử lý lỗi hợp đồng |
| AS trả HTTP 401 do RS dùng credential sai | Không cấp quyền; cảnh báo lỗi tích hợp |
| AS timeout, RS không có cache hợp lệ | Không cấp quyền, lỗi dependency |
| AS timeout, RS có cache active còn hạn | Xử lý theo chính sách cache; vẫn kiểm tra các điều kiện khác |
| Token bị thu hồi, RS đã xóa cache | AS trả inactive; RS từ chối |
| Token bị thu hồi ngay sau lần cache active | Đo độ trễ thu hồi thực tế theo TTL/invalidation |
| Token `active: true`, `aud` thuộc Billing, request Orders | Từ chối vì audience mismatch |
| Token `active: true`, đúng aud, thiếu scope | Từ chối vì thiếu quyền thao tác |
| Token `active: true`, đúng aud và scope nhưng sai tenant | Từ chối vì quyền tài nguyên |
| Token `active: true` và đầy đủ các chính sách đều đúng | Cho phép request trong giới hạn dữ liệu được cấp |
| Client gửi `X-Token-Active: true` | Bỏ qua metadata giả mạo; vẫn introspect |
| RS sử dụng kết quả introspection từ issuer không được tin | Từ chối |
| Hai API dùng chung AS nhưng khác audience | Không dùng chéo kết quả để bỏ kiểm tra aud |
| Token gần `exp`, cache TTL được cấu hình dài | Cache không được vượt thời hạn token |
| AS bị tấn công bằng nhiều token ngẫu nhiên | Rate limit, giới hạn đồng thời, không fail open |

Test nên chạy ở nhiều replica và trong tình huống AS có độ trễ cao, lỗi một phần, cache mất kết nối và đồng bộ thu hồi bị chậm. Ngoài pass/fail, đo **p95/p99 latency introspection, cache hit/miss, số phản hồi false/invalid, số lỗi dependency** và **thời gian thu hồi thực sự có hiệu lực tại RS**.

## 11. Checklist tích hợp AS–RS cho trường `active`

1. **Thống nhất nguồn introspection**: URL AS đáng tin, HTTPS, client authentication và phân quyền RS.
2. **Kiểm tra boolean chuẩn**: chỉ `active === true` cho phép đi đến các bước tiếp theo.
3. **Tách lỗi giao thức khỏi token inactive**: HTTP 401/5xx/timeout không phải `{"active": false}`.
4. **Định nghĩa metadata bắt buộc**: audience, scope, subject/client, hạn và sender binding tùy loại API/token.
5. **Kiểm tra quyền trên request**: không cho phép toàn bộ chỉ vì token active.
6. **Thiết kế TTL và invalidation**: cache tích cực không vượt `exp` hoặc SLA thu hồi; không dùng cache quá hạn.
7. **Xây dựng chính sách khi AS lỗi**: cache fallback đúng điều kiện, timeout/retry hạn chế, fail closed.
8. **Bảo vệ trạng thái nhạy cảm**: không log token, credential introspection, phản hồi metadata đầy đủ hoặc đưa token vào URL.
9. **Giám sát bảo mật và vận hành**: đo thời gian thu hồi, nguyên nhân deny ở mức an toàn và sức khỏe endpoint.
10. **Kiểm thử cả false, true và lỗi hạ tầng**: bao gồm response malformed, token sai audience, thiếu scope và quyền tài nguyên.

**Kết luận:** `active` là cột mốc đầu tiên trong **introspection response**: nó cho biết **AS đang công nhận token là hoạt động hay không**. Chỉ khi `active` là **boolean `true` từ nguồn tin cậy**, RS mới nên chuyển sang kiểm tra **audience, scope, thời hạn, sender constraint và quyền trên tài nguyên**. Khi `active: false`, thiếu bằng chứng hợp lệ hoặc AS gặp lỗi, hệ thống phải **từ chối truy cập theo chính sách fail closed**, đồng thời thiết kế caching để không kéo dài thời gian sử dụng token đã thu hồi.

### Tài liệu chuẩn liên quan

- **[RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662):** định nghĩa `active`, request/response introspection và bảo vệ endpoint.
- **[RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749):** các vai trò, access token, scope và authorization grant.
- **[RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750):** Bearer token, `invalid_token`, `insufficient_scope` và `WWW-Authenticate`.
- **[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009):** cơ chế thu hồi token và vòng đời hiệu lực.
- **[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707):** giới hạn token theo Resource Server đích.
- **[RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519):** định dạng/claims JWT để đối chiếu với opaque token.
- **[RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700):** hướng dẫn bảo mật và vòng đời token.
