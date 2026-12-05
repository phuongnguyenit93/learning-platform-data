# Thu hồi token khi logout trong OAuth 2.0

Người dùng nhấn **Đăng xuất (logout)** trên một ứng dụng đang dùng OAuth 2.0 và **opaque access token**. Giao diện chuyển về trang đăng nhập, cookie phiên biến mất, nhưng một access token đã bị sao chép trước đó có còn gọi API được không? Nếu token còn hạn và **Authorization Server (AS)** chưa vô hiệu hóa nó, câu trả lời có thể là **có**. Đây là khác biệt cốt lõi giữa **kết thúc phiên tại ứng dụng** và **thu hồi token tại hệ thống cấp quyền**.

Bài học **“Thu hồi khi logout”** thuộc chương **Revocation** giải thích cách xây dựng logout an toàn trong hệ thống có Client, Authorization Server và Resource Server. Trọng tâm là **OAuth 2.0 Token Revocation (RFC 7009)**, **Token Introspection (RFC 7662)**, access/refresh token, session cookie, các kiến trúc BFF và SPA, các API nhiều audience, cache introspection, lỗi mạng, race condition, thời gian thu hồi và kiểm thử từ đầu đến cuối.

> **Nguyên tắc:** “Người dùng đã logout” không tự động chứng minh “mọi access token đã bị thu hồi”. Hệ thống phải xác định **phạm vi logout**, **những credential cần vô hiệu hóa**, **bên nào ra quyết định** và **bao lâu thì mọi Resource Server ngừng chấp nhận token**.

## 1. Logout và revocation là hai hành động khác nhau

Trong một hệ thống web thông dụng, có ít nhất ba loại trạng thái:

1. **Phiên ứng dụng (application session)**: trình duyệt có thể dùng một cookie/session ID để gọi Backend for Frontend (BFF) hoặc web backend.
2. **Phiên đăng nhập tại Identity Provider/Authorization Server**: có thể hỗ trợ Single Sign-On (SSO), cho phép cấp quyền mà không cần nhập mật khẩu lại.
3. **OAuth token/grant state**: AS quản lý access token, refresh token, phạm vi `scope`, audience `aud`, thời hạn `exp`, tình trạng revoked và quyền cấp token tiếp theo.

Những trạng thái này **không bắt buộc hết hiệu lực cùng thời điểm**.

| Sự kiện | Tác động trực tiếp | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| Xóa token khỏi memory của SPA | SPA không còn chuỗi token tại runtime đó | Bản token bị sao chép ở nơi khác đã revoked |
| Xóa session cookie trong browser | Browser ngừng gửi cookie đó | Session record ở server đã bị vô hiệu hóa |
| Vô hiệu hóa session BFF phía server | Cookie/session cũ không được BFF nhận | Access token cũ đã inactive tại AS |
| Gọi RFC 7009 revoke refresh token | AS xử lý yêu cầu thu hồi RT | Mọi access token liên quan đều bị revoke ngay tại mọi RS |
| Gọi RFC 7009 revoke access token | AS xử lý yêu cầu thu hồi access token | Cache `active: true` tại mọi RS biến mất tức thì |
| Logout SSO tại IdP | Phiên đăng nhập trung tâm có thể kết thúc | Mọi application session và OAuth token trên mọi thiết bị tự hết hiệu lực |
| Hết thời hạn access token | Token không còn hợp lệ theo hạn | Phiên BFF, SSO hay refresh token đều chấm dứt |

Vì vậy, khi thiết kế chức năng logout, cần viết rõ những bảo đảm của sản phẩm, chẳng hạn:

- **Đăng xuất thiết bị hiện tại**: phiên BFF và các token gắn với phiên đó bị vô hiệu hóa theo chính sách.
- **Đăng xuất tất cả thiết bị**: vô hiệu hóa mọi phiên/grant liên quan tới chủ thể trong phạm vi ứng dụng hoặc tổ chức.
- **Đăng xuất khỏi SSO**: chấm dứt phiên ở Identity Provider và điều phối các ứng dụng liên quan khi có giao thức phù hợp.
- **Thu hồi do lộ token**: chặn một token/grant dù người dùng chưa chủ động logout.

Các mức này **không tương đương**, và OAuth 2.0 không định nghĩa một thao tác “logout toàn hệ thống” duy nhất áp dụng cho mọi sản phẩm.

### 1.1. Bối cảnh opaque token

Ví dụ một access token:

```text
opq_u8R2k...random-reference-value...
```

Token này có thể là chuỗi tham chiếu đến dữ liệu do AS quản lý. Resource Server không nên giải mã chuỗi để tìm “cờ logout”. Thay vào đó, nó kiểm tra qua **introspection endpoint** hoặc cơ chế trạng thái có thẩm quyền.

Trước logout:

```json
{
  "active": true,
  "token_type": "Bearer",
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Sau khi AS thực sự vô hiệu hóa token và RS introspect lại, phản hồi có thể là:

```json
{
  "active": false
}
```

**`active: false` là kết quả trạng thái**, không phải bằng chứng rằng AS đã xóa vật lý mọi bản ghi hay mọi cache. Việc thu hồi được thực hiện bằng cơ chế của AS, trong khi RS cần thấy kết quả mới để từ chối request.

## 2. Vai trò và nguồn thẩm quyền trong logout

| Thành phần | Trách nhiệm | Điều không nên tự làm |
| --- | --- | --- |
| **Browser/SPA** | Khởi phát logout, xóa trạng thái local, điều phối UI | Tự kết luận mọi token tại AS đã bị thu hồi |
| **Backend for Frontend (BFF)** | Vô hiệu hóa session server-side, chặn cấp token tiếp, yêu cầu revocation | Chỉ xóa cookie mà giữ session/tokens có thể dùng |
| **Authorization Server (AS)** | Thực thi revocation theo token, grant, client và policy; cấp/thu hồi token | Tin request thu hồi từ caller không có quyền |
| **Resource Server (RS)** | Xác minh `active`, audience/scope và quyền dữ liệu trước khi xử lý request | Cho qua token dựa trên thông báo logout do client tự khai |
| **API gateway** | Có thể introspect và cache token cho nhiều API | Chuyển tiếp context không được bảo vệ đến backend |
| **Session/token store** | Lưu trạng thái session, token handle, khóa refresh rotation và audit | Chứa raw token ở log hoặc bản sao không được phân quyền |
| **Identity Provider/SSO** | Quản lý phiên đăng nhập và các tín hiệu logout theo giao thức đã hỗ trợ | Được giả định tự revoke mọi access token của mọi ứng dụng |

Đối với một request tới Orders API, điều kiện cấp quyền thực tế vẫn là:

```text
ALLOW =
    verifiedTokenStatusActive
    AND correctAudienceForOrders
    AND requiredScopePresent
    AND tokenTimeAndSenderBindingAcceptable
    AND principalAllowedForRequestedOrder
```

Logout liên quan đến bước **token status**, session và grant. Nó không thay thế các kiểm tra audience, scope và quyền tài nguyên.

## 3. Luồng logout có thu hồi trong kiến trúc BFF

Một ứng dụng web sử dụng **BFF** có thể giữ OAuth access token và refresh token hoàn toàn ở server. Browser chỉ nắm một session cookie `HttpOnly`.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF
    participant S as Session/Token Store
    participant AS as Authorization Server
    participant RS as Orders API
    B->>F: POST /logout + session cookie + CSRF proof
    F->>S: Đánh dấu session revoked, chặn refresh mới
    S-->>F: Session không còn được chấp nhận
    F->>AS: Revoke refresh token nếu có
    F->>AS: Revoke access token theo policy
    AS-->>F: Kết quả xử lý revocation
    F-->>B: Xóa cookie phiên, phản hồi logout
    B->>F: Request sau logout với cookie cũ
    F-->>B: 401 - session không hợp lệ
    Note over RS,AS: Nếu token cũ bị trình trực tiếp, RS vẫn phải introspect
```

Đây là luồng **minh họa**. Các bước gọi revocation đến AS có thể bị timeout; ứng dụng cần chọn chính sách xử lý không thành công và cơ chế tiếp tục xử lý bảo mật. Cần **vô hiệu hóa session local trước hoặc ngay khi bắt đầu xử lý logout**, tránh để lỗi mạng khiến cookie cũ vẫn dùng được.

### 3.1. Tại sao xóa cookie chưa đủ?

Nếu client chỉ nhận:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

thì browser có thể xóa cookie, nhưng **session ID bị sao chép** trước đó vẫn có khả năng dùng được nếu BFF chưa vô hiệu hóa bản ghi session ở server.

Logout đúng cần:

1. Đánh dấu **session record** bị thu hồi hoặc xóa có kiểm soát.
2. Chặn các request mới sử dụng session ID cũ.
3. Ngăn **refresh/access token issuance race** cho session đang đóng.
4. Xóa cookie với các thuộc tính Path/Domain phù hợp.
5. Thu hồi token/grant theo chính sách và theo dõi tình trạng thực thi.

`HttpOnly` giúp ngăn JavaScript thông thường đọc cookie; nó **không biến session ID thành token không thể bị lộ** và không loại bỏ nguy cơ XSS thực hiện request bằng phiên còn hoạt động.

### 3.2. Tại sao không revoke trước rồi mới khóa session?

Giả sử:

```text
T0 BFF bắt đầu gọi revocation tới AS.
T1 Một request khác của browser vẫn dùng session active.
T2 Request đó refresh token hoặc lấy access token mới.
T3 BFF hoàn tất revoke token đã biết từ T0.
```

Nếu BFF không có rào chắn session, **token mới được cấp trong cuộc đua này có thể sống tiếp sau logout**. Do đó, trước khi gọi AS, BFF cần thực thi **local session invalidation** và ngăn các luồng token acquisition đang chờ.

Thiết kế đa replica phải dùng trạng thái session **chung có tính nhất quán phù hợp**, không chỉ đổi biến trong memory của một replica.

## 4. OAuth 2.0 Token Revocation theo RFC 7009

**RFC 7009 — OAuth 2.0 Token Revocation** định nghĩa endpoint để client yêu cầu Authorization Server vô hiệu hóa một token và, tùy loại token, **có thể ảnh hưởng tới các token/grant liên quan**.

Ví dụ request thu hồi refresh token:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=RT_EXAMPLE_SECRET&token_type_hint=refresh_token
```

Ví dụ request thu hồi access token:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=opq_u8R2k...opaque-value...&token_type_hint=access_token
```

Các điều kiện quan trọng:

- `token` là tham số **bắt buộc**.
- `token_type_hint` **tùy chọn**, chỉ là gợi ý để AS tìm token; không phải bằng chứng token đúng loại hoặc caller có quyền thu hồi.
- Body dùng `application/x-www-form-urlencoded`, gửi qua **HTTPS/TLS**.
- AS phải xác thực/ủy quyền caller theo loại client và policy của endpoint; confidential client thường dùng client authentication.
- **Public client** không được nhúng client secret vào JavaScript để gọi revocation; AS có quy tắc client authentication phù hợp loại client và cách ràng buộc token/client.
- Không ghi token hay client credentials vào URL, access log, tracing, telemetry hoặc error report.
- Không phát huy tác dụng bằng cách xóa token chỉ ở frontend; AS phải xử lý trạng thái có thẩm quyền.

### 4.1. HTTP 200 của revocation endpoint nghĩa là gì?

Một phản hồi thành công thường là:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Theo RFC 7009, AS trả **HTTP 200** cả khi token đã vô hiệu hóa **hoặc token được gửi không hợp lệ/không tồn tại**. Cách xử lý này giảm nguy cơ dùng endpoint để dò xem một token có tồn tại hay không.

Do đó:

- **200 không chứng minh token từng tồn tại.**
- **200 không chứng minh mọi RS đã hết cache và đang từ chối token.**
- **200 không tự chứng minh mọi refresh/access token của user đã bị vô hiệu hóa.**
- **200 cũng không nên dùng để suy ra nguyên nhân hoặc phạm vi của token revocation.**

Ngược lại, AS có thể trả mã lỗi cho request không hợp lệ, client không được phép hoặc loại token không được hỗ trợ theo hợp đồng. Client cần xử lý những lỗi đó tách biệt với tình trạng “token trước đó tồn tại hay không”.

### 4.2. Có cần revoke cả access token và refresh token?

Câu trả lời phụ thuộc **loại token** và **chính sách AS**.

| Hành động | Mục tiêu trực tiếp | Cần lưu ý |
| --- | --- | --- |
| **Revoke refresh token** | Ngăn dùng RT đó để cấp tiếp access token | Tác động tới access token liên quan phụ thuộc AS và chính sách |
| **Revoke access token** | Ngăn dùng AT đó để gọi Resource Server | Có thể không vô hiệu hóa RT/grant, tùy AS |
| **Revoke cả RT và AT** | Chặn cả lấy token mới lẫn dùng token hiện có | Cần quản lý idempotency/race và trạng thái mọi replica |
| **Revoke toàn grant/session family** | Kết thúc phạm vi quyền ủy nhiệm đã cấp | Khả năng và API quản lý là chi tiết AS; không phải hành vi mặc định của mọi RFC 7009 endpoint |

RFC 7009 cho phép cơ chế thu hồi ảnh hưởng tới token và các quyền liên quan; **không nên giả định mọi Authorization Server đều cascade cùng một cách**. Nếu yêu cầu logout bảo đảm access token cũ bị từ chối, cần **xác nhận khả năng revoke access token** hoặc cơ chế AS làm token/grant inactive theo chính sách, rồi kiểm thử trực tiếp tại RS.

### 4.3. Vì sao cần ưu tiên ngăn cấp token tiếp?

Trong nhiều luồng, **refresh token** có thể tạo ra access token mới. Nếu chỉ revoke access token hiện tại nhưng RT còn hợp lệ, client hoặc attacker giữ RT có thể xin token khác. Khi logout có mục tiêu chấm dứt quyền truy cập của phiên, cần ngăn **token issuance sau logout** trước hoặc đồng thời với thu hồi các AT đã cấp.

Nếu AS hỗ trợ refresh-token family và grant revocation, hãy tận dụng cơ chế tương ứng, nhưng xác minh tác động cụ thể bằng kiểm thử. Nếu không hỗ trợ, BFF ít nhất phải **vô hiệu hóa local session**, chặn tiếp tục refresh và thu hồi những token mà nó quản lý theo chính sách.

## 5. Logout và Token Introspection: RS biết token bị thu hồi bằng cách nào?

Opaque token thường không mang claims mà RS có thể kiểm tra offline. RS gửi token tới **introspection endpoint** đáng tin:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_u8R2k...opaque-value...&token_type_hint=access_token
```

Trước khi revocation được áp dụng:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Sau khi token bị vô hiệu hóa và RS **thực sự tra cứu trạng thái mới**:

```json
{
  "active": false
}
```

Theo **RFC 7662**, trường **`active`** bắt buộc có trong introspection response thành công và phải là **JSON boolean**, không phải chuỗi `"false"` hay số `0`.

RS cần phân biệt:

| Kết quả introspection | Diễn giải | Hành động |
| --- | --- | --- |
| HTTP 200, `{"active": true, ...}` | AS đang công nhận token active | Tiếp tục aud, scope, hạn, binding và object authorization |
| HTTP 200, `{"active": false}` | AS coi token không hoạt động | Từ chối token |
| HTTP 200, `active` thiếu/sai kiểu | Response không đáp ứng hợp đồng | Không cấp quyền |
| HTTP 401/403 từ introspection | RS/caller có thể xác thực/phân quyền với AS thất bại | Không cấp quyền; điều tra dependency |
| Timeout/HTTP 5xx/TLS lỗi | Không có bằng chứng xác minh mới | Dùng cache còn hạn nếu policy cho phép; nếu không fail closed |

**Không đồng nhất HTTP 200 với `active: true`**: cả active true và active false đều có thể nằm trong phản hồi introspection HTTP 200.

### 5.1. Audience và scope vẫn cần kiểm tra sau logout

Giả sử token chưa bị thu hồi nên introspection vẫn trả:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Khi token này được trình tới **Orders API**, RS phải từ chối do **audience không khớp**, bất kể `active` và scope. Ngược lại, token đúng audience và scope cũng không cấp quyền đọc đơn hàng của user/tenant khác.

Vì vậy, logout/revocation không nên thay thế những kiểm soát thường trực của RS. Chúng là **một lớp bảo vệ** trong quá trình đánh giá request.

## 6. Tại sao revoke thành công nhưng API vẫn chấp nhận token?

Lý do thường gặp là **introspection cache**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant CACHE as Introspection Cache
    participant AS as Authorization Server
    C->>RS: Bearer token T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CACHE: Cache active=true, TTL 30s
    C->>AS: Revoke T lúc 10:00:01
    AS-->>C: HTTP 200
    C->>RS: Trình lại T lúc 10:00:10
    RS->>CACHE: Đọc metadata còn TTL
    CACHE-->>RS: active=true (stale so với AS)
    Note over RS: Có thể vẫn nhận token theo policy cache
    C->>RS: Trình lại T sau cache expiry
    RS->>AS: Introspect T lại
    AS-->>RS: active=false
    RS-->>C: 401
```

Dù AS đã revoke token, cache `active: true` có thể còn hạn cho đến khi TTL kết thúc. Độ trễ này đặc biệt quan trọng với logout do lộ credential, vô hiệu hóa tài khoản hoặc bảo vệ dữ liệu nhạy cảm.

### 6.1. Bảng thời gian

| Thời điểm | Sự kiện | Hành vi có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | RS introspect `active: true`, cache 30 giây | RS có bằng chứng còn hạn theo cache policy |
| 10:00:01 | AS thu hồi token | Trạng thái có thẩm quyền đổi sang inactive |
| 10:00:10 | Attacker trình token cũ | RS có thể dùng cache cũ, vẫn tiếp tục validation |
| 10:00:30 | Cache hết TTL, RS introspect lại | AS trả `active: false` |
| Sau 10:00:30 | Token bị trình lại | RS từ chối sau khi nhận trạng thái mới |

TTL 30 giây **chỉ là ví dụ**, không phải khuyến nghị mặc định.

### 6.2. Giới hạn cache theo `exp` và mục tiêu revocation

Nếu AS cung cấp `exp` trong introspection, có thể đặt:

```text
remaining = max(0, exp - now - clockSkewMargin)
positiveCacheTtl = min(configuredMaxTtl, remaining)
```

Trong đó:

- `exp` là Unix timestamp tính bằng **giây**.
- `configuredMaxTtl` là hạn tối đa theo chính sách AS–RS.
- `clockSkewMargin` là dự phòng bảo thủ.
- **TTL phải hữu hạn** và không được giữ kết luận active sau hạn token đã biết.

Nhưng công thức này chỉ hạn chế cache quá `exp`. Nó **không tự bảo đảm thu hồi có hiệu lực tức thì**.

Nếu sản phẩm hứa logout chặn token cũ trong **5 giây**, cache 30 giây mà không invalidation hoặc revalidation **không đáp ứng lời hứa**.

### 6.3. Cache invalidation chủ động

Để giảm độ trễ thu hồi, AS hoặc một thành phần có thẩm quyền có thể phát **sự kiện revocation** tới RS/gateway nhằm xóa entry cache.

Thiết kế cần xử lý:

1. **Mọi replica/region** nhận hoặc đồng bộ được tín hiệu vô hiệu hóa.
2. **Sự kiện trùng/lệch thứ tự** không làm token bị revoke “sống lại”.
3. **Mất kết nối/mất sự kiện** phải có TTL hữu hạn và cơ chế khôi phục.
4. **Cache key an toàn**: hạn chế raw token trong event bus/log; dùng định danh dẫn xuất hoặc token handle được bảo vệ.
5. **Xác thực nguồn sự kiện**: không cho attacker tự gửi thông điệp giả gây DoS hoặc thay đổi trạng thái.
6. **Đo thời gian revoke → RS deny** tại mọi API quan trọng, không chỉ thời gian AS trả HTTP 200.

Một cache key tham khảo:

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + trustedIssuerNamespace
         + introspectionCallerOrResourceContext
```

Nếu AS giới hạn introspection theo caller/audience, cache phải gắn ngữ cảnh thích hợp; không dùng kết quả từ API A để mặc định cho phép API B.

### 6.4. Không cache lỗi AS thành inactive hay active

HTTP 401 do RS credential sai, HTTP 5xx, timeout và lỗi TLS **không phải** response `{"active": false}` đáng tin. Không cache các lỗi này như kết luận trạng thái token, và **không fail open** khi AS gặp sự cố.

## 7. Logout trong SPA: xóa local state và revoke token

Một **Single-Page Application (SPA)** thường là **public OAuth client**, sử dụng **Authorization Code + PKCE** và có thể giữ access token trong memory. Nếu AS cấp refresh token cho SPA, cần bảo vệ refresh token theo OAuth Security BCP (RFC 9700).

Một luồng logout có thể là:

1. Người dùng bấm Đăng xuất.
2. SPA đặt **trạng thái giao diện là logged out** và chặn mọi request/refresh mới.
3. Hủy hoặc vô hiệu hóa các request/refresh in-flight trong phạm vi có thể.
4. Gửi yêu cầu revocation cho token/grant thích hợp qua kênh được AS hỗ trợ.
5. Xóa access/refresh token khỏi bộ nhớ/storage của ứng dụng.
6. Xóa hoặc vô hiệu hóa trạng thái phiên ở backend nếu tồn tại.
7. Hiển thị trạng thái logout và xử lý lỗi revocation theo chính sách.

**Thứ tự kỹ thuật cần được thiết kế cẩn thận**: nếu xóa token trước khi có bản sao an toàn dùng cho request revocation, client có thể không còn token để yêu cầu thu hồi. Nhưng cũng không được để UI tiếp tục sử dụng token trong thời gian logout đang diễn ra.

### 7.1. Public client không giữ được client secret lâu dài

SPA không nên được cấu hình `client_secret` cố định trong JavaScript để gọi endpoint revocation. Authorization Server phải hỗ trợ cách xác thực/ủy quyền public client phù hợp, ví dụ nhận dạng/ràng buộc token với `client_id` hoặc cơ chế khác theo policy.

Client cần xác minh trước:

- AS có hỗ trợ revocation endpoint cho public client không?
- Access token và refresh token nào được phép revoke?
- Endpoint có yêu cầu CORS phù hợp với browser không?
- Khi mạng lỗi, ứng dụng giữ hay xóa local token state thế nào?
- Có cần backend làm bên trung gian an toàn cho revocation không?

**CORS không phải authentication**; việc cho phép origin gọi endpoint không có nghĩa caller được phép thu hồi token của client khác.

### 7.2. Rủi ro XSS và token đã bị đánh cắp

Giả sử access token đã bị script XSS lấy trước logout. Việc SPA chỉ thực hiện:

```javascript
// Chỉ dọn local state; chưa phải revocation tại AS.
accessToken = null;
refreshToken = null;
localStorage.removeItem("access_token");
```

không chặn attacker đang giữ bản sao token. Muốn hạn chế replay, phải dựa vào **AS revocation**, thời hạn token, sender constraint nếu có, và RS áp trạng thái mới qua introspection.

XSS vẫn có thể thực hiện hành động bằng quyền phiên trước khi logout. Cần phòng XSS, CSP, giới hạn third-party scripts, giảm lưu token dài hạn và cân nhắc mô hình BFF.

### 7.3. Multi-tab, background tab và đồng bộ logout

Trong browser có nhiều tab:

```text
Tab A: người dùng nhấn Logout.
Tab B: còn access token trong memory.
Tab C: đang chuẩn bị refresh RT1.
```

Nếu chỉ xóa token tại tab A, B và C có thể tiếp tục dùng token cũ hoặc cố xin token mới. Cần thiết kế **đồng bộ logout giữa các tab** bằng cơ chế browser phù hợp, kèm **nguồn trạng thái có thẩm quyền** ở server/AS.

BroadcastChannel hoặc storage event có thể hỗ trợ thông báo UI, nhưng **không phải cơ chế thu hồi token có thẩm quyền**. Một tab bị pause hoặc script độc hại không nhất thiết xử lý thông báo. AS/RS vẫn phải bảo vệ bằng revocation và validation.

## 8. Refresh token rotation và logout race

Đây là một trong các điểm khó nhất khi logout. Nếu một client sử dụng **refresh token rotation**, mỗi lần refresh thành công có thể cấp RT mới và vô hiệu hóa RT cũ theo chính sách AS.

Giả sử:

```text
T0: Session S sở hữu AT1 + RT1
T1: Request A bắt đầu refresh RT1
T2: User nhấn Logout, BFF đọc RT1 để revoke
T3: AS xử lý refresh, cấp AT2 + RT2
T4: BFF revoke RT1 đã cũ
T5: AT2 hoặc RT2 có thể vẫn tồn tại nếu AS không cascade theo policy
```

Nếu không có điều phối, **logout có thể bỏ sót token mới được phát hành trong lúc refresh đang chạy**.

### 8.1. Giải pháp: session fencing và token versioning

Một quy trình có thể áp dụng:

1. Đánh dấu session `LOGGING_OUT`/`REVOKED` trong kho trạng thái dùng chung.
2. **Không cho bắt đầu token refresh mới** từ session đó.
3. Mọi worker refresh đang chạy phải **kiểm tra lại session version** trước khi ghi token mới.
4. Nếu một refresh đã được AS xử lý, đưa kết quả token mới vào **quy trình thu hồi/incident reconciliation** thay vì gắn vào phiên đã logout.
5. Thu hồi refresh-token family/grant theo khả năng AS, hoặc ít nhất những token đã biết và cả những token sinh trong race.
6. Chỉ xóa dữ liệu token khi không còn cần thiết cho thu hồi; sau đó xóa bản sao credential an toàn.

### 8.2. Pseudocode kiểm soát race

```text
function refreshForSession(sessionId, expectedVersion):
    session = sessionStore.load(sessionId)
    if session.status != ACTIVE:
        return SESSION_CLOSED

    response = AS.refresh(session.refreshToken)

    latest = sessionStore.load(sessionId)
    if latest.status != ACTIVE or latest.version != expectedVersion:
        // AS có thể đã cấp token, nhưng phiên đã logout.
        securelyScheduleRevocationOfIssuedTokens(response)
        return SESSION_CLOSED

    updated = sessionStore.compareAndSwap(
        sessionId,
        expectedVersion,
        tokens = response,
        status = ACTIVE
    )

    if not updated:
        securelyScheduleRevocationOfIssuedTokens(response)
        return CONFLICT

    return response.accessToken

function beginLogout(sessionId):
    sessionStore.atomicallySetStatus(sessionId, REVOKED)
    blockNewRequestsAndRefreshForSession(sessionId)
    reconcileAndRevokeKnownTokenFamily(sessionId)
    invalidateSessionAndClearCookie(sessionId)
```

Đây là **pseudocode mô hình**. Cách triển khai cần transaction/lock hoặc compare-and-swap phù hợp với hệ quản lý session. Với nhiều replica, chỉ dùng `inFlightRefresh = false` trong một process **không đủ** để ngăn instance khác refresh.

### 8.3. Không retry refresh token cũ tùy tiện khi mạng lỗi

Một request refresh có thể đã được AS xử lý nhưng response mất trên đường truyền. Nếu client tự gửi lại RT cũ, nó có thể kích hoạt replay/reuse detection và ảnh hưởng tới cả token family. Khi logout đang diễn ra, càng không nên thực hiện refresh “để lấy token phục vụ logout”.

Cần ưu tiên **ngăn tạo token mới**, sau đó thu hồi những token/grant còn hiệu lực theo năng lực AS. Nếu mất khả năng chắc chắn trạng thái, thực hiện reconciliation bảo mật hoặc yêu cầu authorization lại; không lén phục hồi session đã logout.

## 9. Logout trên một thiết bị và logout toàn bộ thiết bị

Nhiều sản phẩm có các yêu cầu khác nhau:

| Yêu cầu | Phạm vi cần vô hiệu hóa | Thiết kế khả thi |
| --- | --- | --- |
| **Logout tab/browser hiện tại** | Local session và token thuộc phiên đó | Revoke session/token family được gắn với phiên |
| **Logout thiết bị hiện tại** | Các session/credential của thiết bị đó | Device/session identifier tin cậy, revoke theo grant liên quan |
| **Logout mọi thiết bị** | Tất cả session/grant của người dùng trong phạm vi hệ thống | Backend/AS có API quản lý phiên, grant/token family |
| **Logout một client application** | Phiên/grant của một OAuth client | Không tự revoke những ứng dụng không thuộc phạm vi |
| **Quản trị viên vô hiệu hóa user** | Mọi quyền truy cập liên quan theo policy tổ chức | AS + ứng dụng + RS phối hợp, invalidation và audit |

**RFC 7009 revokes một token theo request**, không phải một API chuẩn duy nhất để “tìm và revoke tất cả thiết bị của user”. Logout mọi thiết bị thường cần **quản lý phiên/grant ở AS hoặc IAM product** và định danh phiên rõ ràng.

### 9.1. Tránh nhầm subject với session

Một user `sub=user-42` có thể có:

```text
Browser A session S1 -> grant G1 -> AT1, RT1
Browser B session S2 -> grant G2 -> AT2, RT2
Mobile session M1  -> grant G3 -> AT3, RT3
```

Logout **S1** không nhất thiết phải thu hồi S2 và M1. Ngược lại, chức năng **Logout all devices** phải có khả năng xác định và xử lý G1/G2/G3 hoặc cách policy tương đương.

Không thực hiện “logout tất cả” bằng cách chỉ xóa cookie trên thiết bị hiện tại.

### 9.2. Quyền thay đổi trong khi token vẫn active

Nếu tài khoản bị xóa quyền đọc đơn hàng, RS có thể từ chối tài nguyên ngay theo chính sách dù token vẫn active. Nếu sản phẩm yêu cầu toàn bộ token của user ngừng hoạt động, AS phải được cập nhật trạng thái/grant và RS cần thấy trạng thái mới. **Object authorization vẫn là tuyến bảo vệ độc lập**.

## 10. Logout SSO và OpenID Connect khác gì OAuth revocation?

OAuth 2.0 tập trung vào **ủy quyền và access token**. Khái niệm **SSO login/logout** thường liên quan tới **OpenID Connect (OIDC)** hoặc hệ thống Identity Provider.

Các cơ chế có thể có:

- **RP-Initiated Logout**: ứng dụng (Relying Party) khởi phát luồng logout tại OpenID Provider theo profile hỗ trợ.
- **Front-Channel Logout**: dựa vào browser để thông báo logout cho các RP; có giới hạn về browser policy, third-party cookies và kết nối.
- **Back-Channel Logout**: IdP gửi tín hiệu server-to-server cho RP theo profile, có thể phù hợp hơn cho thông báo phiên.
- **Application-local logout**: ứng dụng tự vô hiệu hóa phiên của mình.
- **OAuth token revocation**: AS vô hiệu hóa token/grant theo yêu cầu được ủy quyền.

**Không được coi chúng là một giao thức duy nhất**. Một RP nhận back-channel logout token có thể cần kết thúc session ứng dụng, trong khi việc revoke OAuth access/refresh token vẫn phụ thuộc AS và thiết kế tích hợp.

### 10.1. Vì sao logout khỏi IdP chưa đủ?

Nếu người dùng đăng xuất ở Identity Provider nhưng ứng dụng có session BFF riêng, session này **có thể vẫn hoạt động** trừ khi ứng dụng nhận và xử lý tín hiệu logout đáng tin.

Tương tự, một access token Bearer đã cấp **có thể vẫn active** theo AS, tùy chính sách quản lý SSO và grant. Nếu yêu cầu phải chặn token ngay sau IdP logout, cần thiết kế **propagation/invalidation** rõ ràng và kiểm tra end-to-end ở RS.

### 10.2. Xác thực logout notification

Một thông điệp logout từ phía IdP chỉ đáng tin nếu được xác minh theo profile và trust configuration:

- Đúng issuer và audience của RP.
- Chữ ký, thời hạn, ID và các thuộc tính bắt buộc hợp lệ khi giao thức yêu cầu.
- Liên kết đúng session ID/subject với phiên cần xóa.
- Không cho client ngoài tự gửi một header `X-Logout-User: user-42` để hủy hoặc chiếm trạng thái tùy ý.

Tách biệt việc **nhận tín hiệu logout** khỏi quyết định thu hồi token và phiên của chính ứng dụng.

## 11. Logout và multi-audience token

Một opaque access token có thể được cấp cho **nhiều Resource Server**:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Khi AS thu hồi **chính token đó**, trạng thái mới thường ảnh hưởng tới khả năng sử dụng nó ở **tất cả audience** mà token được phát hành, khi các RS tra cứu trạng thái mới.

Hệ quả:

1. Nếu logout cần chấm dứt cả Orders và Inventory, phải chắc chắn **cả hai** RS được cập nhật trạng thái (cache TTL/invalidation).
2. Nếu chỉ muốn chấm dứt quyền tại Inventory mà giữ Orders, **không giả định RFC 7009 hỗ trợ revoke riêng một audience của cùng một token**.
3. Nếu cần cô lập quyền và thu hồi độc lập, có thể dùng **access token riêng theo audience**.
4. Với gateway, mỗi route vẫn phải kiểm tra expected audience, scope và quyền tài nguyên; cache của một API không được dùng sai cho API khác.
5. Với service-to-service delegation, một token mới được cấp qua token exchange có thể có **vòng đời khác** token nguồn; logout cần xác định AS có thu hồi token được trao đổi hay không theo policy.

**Một token đa audience vẫn là một credential cụ thể**. Revoke token thường không có nghĩa AS tự tìm và revoke mọi credential khác chỉ vì có cùng subject.

## 12. Logout và token sender-constrained

Bearer token chỉ đòi chuỗi token để trình, nên token bị đánh cắp đặc biệt nguy hiểm. Một số hệ thống dùng **mTLS-bound access token** (RFC 8705) hoặc **DPoP** (RFC 9449) để ràng buộc token với chứng chỉ/khóa.

Khi logout:

- Vẫn cần **vô hiệu hóa session** và **thu hồi token/grant** theo policy.
- DPoP/mTLS có thể giảm khả năng replay token **chỉ bằng chuỗi token bị trích xuất**, nhưng không thay thế revocation.
- Nếu kẻ tấn công cũng kiểm soát khóa/chứng chỉ, hoặc script độc hại có thể sử dụng khóa trong browser, sender constraint **không đảm bảo token không bị lạm dụng**.
- Resource Server phải kiểm tra bằng chứng người trình tại request; không mặc định `active: true` cho phép bỏ qua proof.
- Nếu client rotate khóa khi logout hoặc thiết bị bị xâm phạm, token cũ gắn khóa đó vẫn cần chính sách thu hồi và xử lý khóa riêng.

Không xem việc **xóa private key local** là bằng chứng mọi bản sao token đã mất hiệu lực tại AS.

## 13. Lỗi revocation endpoint và cách ứng dụng phản ứng

Có thể xảy ra nhiều loại lỗi:

| Trường hợp | Ý nghĩa | Phản ứng |
| --- | --- | --- |
| RFC 7009 trả HTTP 200 | Yêu cầu revocation được AS xử lý theo giao thức | Vẫn đo trạng thái RS và phạm vi token liên quan |
| Timeout khi gọi revoke | Chưa biết AS có xử lý hay chưa | Session local phải đóng; retry idempotent khi an toàn |
| HTTP 401 do credential client sai | Caller không xác thực được với AS | Kiểm tra client authentication, không báo thành công toàn bộ |
| HTTP 403 do không có quyền | Caller không được phép thao tác | Báo lỗi tích hợp/ủy quyền, không nới quyền |
| HTTP 5xx từ AS | Sự cố dịch vụ | Retry/backoff có giới hạn, reconciliation |
| `unsupported_token_type` theo RFC 7009 | Loại token AS không hỗ trợ xử lý theo hint/endpoint | Xem lại chính sách, loại token và AS capability |
| Revocation chỉ áp dụng cho RT | AT cũ có thể còn sống tùy AS | Kiểm chứng trực tiếp AT tại RS |
| Revocation đã thành công nhưng RS cache active | RS có thể chấp nhận AT cũ đến khi cập nhật | Cache invalidation/TTL và giám sát |
| Browser đóng tab khi gửi revocation | Request có thể chưa hoàn tất | Với BFF, server xử lý độc lập và lưu trạng thái cần reconcile |

### 13.1. Logout “thành công” nên được định nghĩa thế nào?

Nên tách các mức:

- **Local logout complete**: session ứng dụng đã bị vô hiệu hóa và browser không thể dùng lại session đó.
- **Revocation request accepted**: AS đã xử lý các request thu hồi đã gửi theo giao thức.
- **Effective global deny**: các RS liên quan thực tế đã ngừng chấp nhận token cũ theo SLO.

Một UI có thể chuyển sang trạng thái logged out **ngay sau khi local session đã bị vô hiệu hóa** trong khi backend tiếp tục reconciliation, nhưng sản phẩm **không được tuyên bố mọi token đã bị vô hiệu hóa ngay trên tất cả hệ thống** nếu chưa bảo đảm được điều đó.

Khi revocation tạm thời không thành công, nên ghi nhận trạng thái pending/failed **ở server** và có cơ chế xử lý bền vững có kiểm soát; không bắt browser giữ phiên active để “đợi revoke”.

### 13.2. Retry cần phân biệt lỗi

RFC 7009 trả 200 cả khi token không tồn tại, nên yêu cầu thu hồi cùng token thường có thể được **gửi lại an toàn về mặt mục đích**. Tuy nhiên:

- Bảo vệ credential caller và không retry vô hạn.
- Giới hạn concurrency, backoff và ghi nhận trạng thái để tránh bão AS.
- Không tự suy rằng một HTTP 200 cho RT đã làm mọi AT inactive.
- Khi caller credentials bị revoke, retry nguyên request không giải quyết lỗi cấu hình.
- Không log raw token trong hệ thống hàng đợi/retry; nếu cần lưu token để revoke lại, **mã hóa, giới hạn quyền và TTL** chặt chẽ.

### 13.3. Không fail open tại Resource Server

AS không khả dụng trong lúc logout hoặc introspection **không phải lý do** để RS cho qua token mà không có bằng chứng active. Nếu cache còn hạn, RS có thể dùng theo chính sách; khi cache hết hạn, phải từ chối hoặc trả lỗi dịch vụ.

**Fail closed** nghĩa là không cấp quyền khi thiếu bằng chứng bắt buộc. HTTP trả về có thể là **503** cho lỗi dependency thay vì gán sai mọi sự cố thành **401 invalid_token**.

## 14. Pseudocode logout tại BFF

Ví dụ minh họa ứng dụng có session server-side và access/refresh token được bảo vệ.

```text
function logoutCurrentSession(request):
    sessionId = verifySessionCookie(request)
    if sessionId missing:
        return clearCookieAndReturnSafeLogoutResponse()

    verifyCsrfAndLogoutIntent(request)

    result = sessionStore.atomicTransition(
        sessionId,
        expectedStates = [ACTIVE, LOGGING_OUT],
        newState = REVOKED,
        incrementVersion = true
    )

    if result.status == ALREADY_REVOKED:
        return clearCookieAndReturnSafeLogoutResponse()

    blockNewTokenRefreshAndApiRequests(sessionId)

    knownTokens = tokenStore.snapshotTokensForRevocation(
        sessionId,
        encryptedReferencesOnly = true
    )

    revocationWork = createDurableRevocationWork(
        sessionId,
        grantOrRefreshToken = knownTokens.refreshToken,
        accessTokens = knownTokens.accessTokens,
        includeInFlightRefreshReconciliation = true
    )

    // Chính sách có thể xử lý revoke đồng bộ hoặc qua worker,
    // nhưng không mở lại session nếu AS chưa phản hồi.
    dispatchRevocationWorkWithAudit(revocationWork)

    response = clearProtectedSessionCookie()
    response.cacheControl = "no-store"
    return response
```

Worker thu hồi:

```text
function processRevocationWork(work):
    assert work.originSessionIsRevoked()

    if work.refreshToken available:
        revokeAtConfiguredAS(work.refreshToken, hint="refresh_token")

    for accessToken in work.accessTokens:
        revokeAtConfiguredAS(accessToken, hint="access_token")

    reconcileTokensIssuedBeforeSessionFence(work.sessionId)

    if allRequiredRevocationsVerifiedPerPolicy():
        markRevocationTaskCompleted()
    else:
        scheduleBoundedRetryAndEscalation()
```

**Đây là pseudocode**, không phải cam kết rằng mọi AS hỗ trợ truy vấn tất cả token phát sinh trong race. Nếu AS chỉ expose revocation từng token và không có grant-level revoke, kiến trúc phải thừa nhận giới hạn đó và có kế hoạch tránh phát sinh token mới cũng như xử lý token còn tồn tại.

### 14.1. Ràng buộc an toàn khi triển khai

- Chặn request mới dựa trên **server-side session state** chứ không chỉ xóa cookie.
- Không cho worker refresh ghi AT/RT mới vào session đã REVOKED.
- Giữ credential cần cho revocation trong **kho tạm bảo vệ**; hủy sau khi hoàn tất hoặc hết thời hạn xử lý theo policy.
- Có idempotency và audit với **operation ID**, không lưu raw token trong log.
- Không dùng URL revocation do client cung cấp; endpoint lấy từ cấu hình AS tin cậy.
- Có circuit breaker, retry có giới hạn, alert khi pending revocation vượt SLO.
- Phân biệt **revocation toàn grant** và **revocation từng token**, không tự coi hai thao tác tương đương.
- Nếu thông báo logout đến từ IdP, xác minh nguồn/claims trước khi gắn với session cần vô hiệu hóa.

## 15. Logout CSRF, session fixation và các vấn đề bảo mật khác

Logout cũng có thể bị lạm dụng để **ép người dùng đăng xuất** hoặc tạo trạng thái phiên khó hiểu. Ứng dụng cần phòng **logout CSRF** khi thích hợp.

### 15.1. Vì sao dùng POST /logout thường phù hợp hơn GET?

Một liên kết GET từ website khác có thể kích hoạt khi browser tự tải nội dung hoặc mở trang. Nếu GET có side effect vô hiệu hóa session, attacker có thể cố **ép logout** và tạo cơ hội login confusion.

Nên dùng:

```http
POST /logout HTTP/1.1
Host: app.example
Cookie: __Host-session=...
Content-Type: application/x-www-form-urlencoded

csrf_token=PROTECTED_CSRF_TOKEN
```

**CSRF token**, kiểm tra Origin/Referer phù hợp và thuộc tính cookie `SameSite` có thể phối hợp bảo vệ thao tác. SameSite **không thay thế hoàn toàn CSRF defense**. Tùy ứng dụng, logout có thể được coi là thao tác ít rủi ro về dữ liệu nhưng vẫn cần tránh bị lạm dụng làm gián đoạn phiên.

### 15.2. Session fixation và tái sử dụng cookie

- Session ID phải **ngẫu nhiên, khó đoán**, tạo mới khi login/đổi mức quyền.
- Session đã logout không được dùng lại dù cookie cũ bị trình lại.
- Các token/cookie chưa được xác thực không thể tự gán danh tính mới.
- Không cho login mới kế thừa session/token revoked trước đó.
- Khi xóa cookie, dùng đúng `Path`/`Domain` đã đặt; với `__Host-` không dùng `Domain` và cần `Secure; Path=/`.
- Nếu có nhiều session thuộc user, chỉ vô hiệu hóa phạm vi đã được yêu cầu và có quyền xử lý.

### 15.3. Quyền gọi revocation phải được hạn chế

Một attacker có thể cố gửi token của client khác tới endpoint revocation để gây gián đoạn. AS phải xác định caller có quyền thu hồi token được trình theo chính sách. Endpoint RFC 7009 **không nên là giao diện điều khiển tùy ý** cho bất kỳ user nào biết một chuỗi token, ngoài những ràng buộc giao thức cho phép.

### 15.4. Log và telemetry không được làm lộ Bearer token

Token bị thu hồi là credential nhạy cảm cho đến khi hết khả năng bị lạm dụng. Không ghi raw access/refresh token trong:

- Reverse proxy access logs.
- Headers `Authorization`.
- Request/response body debug traces.
- Message queue, audit log hoặc incident ticket.
- Browser console, analytics và crash reports.

Có thể dùng **fingerprint dẫn xuất an toàn**, client ID, issuer, subject ID được bảo vệ, revocation operation ID và timestamp để quan sát mà không tiết lộ credential thô.

## 16. Khi logout do nghi ngờ tài khoản hoặc token bị xâm phạm

**Người dùng chủ động logout thông thường** có thể khác **emergency logout** khi phát hiện session/token theft.

Với sự cố, cần:

1. Xác định phạm vi: một phiên, một thiết bị, một OAuth client hay toàn bộ grant của user.
2. Vô hiệu hóa session và ngăn phát hành token mới trong phạm vi rủi ro.
3. Thu hồi refresh token/grant và những access token liên quan theo khả năng AS.
4. Nếu client credential cũng lộ, **rotate/revoke client credential riêng**; chỉ revoke access token không chặn kẻ tấn công xin token mới bằng credential đó.
5. Giảm cửa sổ cache active tại RS bằng invalidation hoặc revalidation khi kiến trúc hỗ trợ.
6. Cân nhắc chính sách password reset, step-up authentication, khóa thiết bị hoặc vô hiệu hóa user theo quy trình bảo mật của hệ thống.
7. Kiểm tra dấu hiệu sử dụng token trước và sau revocation, bao gồm các API với audience khác nhau.
8. Không coi “AS trả 200” là hoàn tất toàn bộ incident; phải đo **effective deny** tại các RS.
9. Tạo audit và thông báo phù hợp, tránh công khai thông tin nhạy cảm của sự cố.

Với opaque token, nếu AS có kho trạng thái tập trung và introspection trực tiếp, revocation có thể được phản ánh nhanh hơn một JWT được RS tự verify offline. Nhưng **cache, phân tán nhiều vùng và sự cố AS vẫn có thể tạo độ trễ**.

## 17. So sánh logout với opaque token và JWT access token

| Khía cạnh | Opaque access token | JWT access token ký số |
| --- | --- | --- |
| Token chứa claims RS có thể tự đọc/verify? | Thông thường không; RS tra metadata từ AS | Có thể đọc/verify chữ ký và claims |
| Phát hiện revoke trước `exp` | Introspection mới có thể trả `active: false` | Verify chữ ký + `exp` offline không tự biết revoke |
| Tác động cache | Cache `active: true` có thể stale | RS cần denylist/state lookup hoặc token TTL ngắn để phản ánh revoke sớm |
| Logout tại client | Xóa local/session chưa đủ | Xóa local/session cũng chưa đủ |
| Thu hồi refresh token | Tùy AS/grant policy | Tùy AS/grant policy |
| Audience và scope | Kiểm tra metadata đáng tin | Kiểm tra claims đã được verify |
| Thời hạn | Theo AS và `exp` nếu được trả | Theo `exp` đã được verify |
| Khả năng “revoke tức thì” | Phụ thuộc thời gian RS nhận trạng thái mới | Phụ thuộc stateful revocation/denylist hoặc TTL và policy |

**Không khẳng định opaque token luôn được revoke “ngay lập tức”**. Lợi thế của introspection là RS có **đường truy vấn trạng thái AS**, nhưng lợi thế đó bị giới hạn nếu RS cache quá lâu hoặc AS không khả dụng.

### 17.1. Một JWT cũng có thể được introspect

JWT không loại trừ introspection. Một hệ thống có thể dùng JWT access token nhưng vẫn có endpoint kiểm tra trạng thái hoặc denylist. Ngược lại, opaque token có thể được RS kiểm tra qua một nguồn trạng thái tin cậy khác HTTP introspection khi kiến trúc cho phép.

Khác biệt chính là **cách nhận bằng chứng** về hiệu lực, không phải tên định dạng token bảo đảm một mô hình logout duy nhất.

## 18. Những lỗi triển khai thường gặp

**Lỗi 1 — Logout chỉ xóa cookie/token phía browser.** Bản sao token đã bị đánh cắp có thể tiếp tục dùng. Cần thu hồi tại AS nếu mục tiêu là chặn access token.

**Lỗi 2 — Chỉ revoke access token, bỏ refresh token.** Client có thể xin AT mới bằng RT còn hợp lệ, tùy policy.

**Lỗi 3 — Chỉ revoke refresh token rồi giả định mọi AT cũ đã inactive.** Hiệu ứng cascade phải được xác nhận trên AS cụ thể.

**Lỗi 4 — Revoke token trước khi khóa session.** Refresh request đồng thời có thể cấp token mới trong race.

**Lỗi 5 — Xóa token store trước khi gửi revocation.** Ứng dụng không còn token/handle để thu hồi; cần quản lý snapshot an toàn.

**Lỗi 6 — HTTP 200 từ revoke được hiểu là mọi RS đã từ chối.** Cache introspection có thể vẫn active.

**Lỗi 7 — Logout mọi thiết bị bằng cách chỉ xóa một browser cookie.** Phải quản lý session/grant theo đúng phạm vi.

**Lỗi 8 — Tin thông báo logout từ header không xác thực.** Phải verify IdP/gateway và mối liên kết tới session.

**Lỗi 9 — Cho RS bỏ introspection khi AS gặp lỗi.** Timeout không phải `active: true`; fail closed.

**Lỗi 10 — Introspection cache không có TTL hoặc không giới hạn `exp`.** Token có thể được chấp nhận sau revoke hoặc hết hạn.

**Lỗi 11 — Nhầm revoke và expire.** Revoke là vô hiệu hóa theo quyết định AS, có thể trước thời hạn; expiry là hết hạn theo thời gian.

**Lỗi 12 — Dùng client secret ở SPA để revoke.** Secret nằm trong JS không phải bí mật đáng tin; public client phải dùng phương thức phù hợp.

**Lỗi 13 — Bỏ qua multi-tab hoặc multi-replica.** Một tab/worker khác có thể tiếp tục refresh token đã logout.

**Lỗi 14 — Dùng token của API A để kết luận API B logout đúng.** Kiểm tra từng audience/RS và cache context.

**Lỗi 15 — Ghi raw token vào audit/retry queue.** Hệ thống điều phối logout trở thành nơi làm lộ credential.

**Lỗi 16 — Retry vô hạn khi AS trả invalid client hoặc không hỗ trợ token type.** Cần phân loại lỗi, cảnh báo và reconciliation.

**Lỗi 17 — Đọc `active: "false"` như truthy.** Kiểm tra boolean đúng kiểu; response sai hợp đồng phải bị từ chối.

**Lỗi 18 — Ngừng kiểm tra object authorization sau khi đã có revocation.** Token active/đúng audience vẫn phải có quyền trên đối tượng cụ thể.

## 19. Bảng kiểm thử thu hồi khi logout

| Test case | Kết quả mong đợi |
| --- | --- |
| User logout BFF session hợp lệ | Session server-side bị vô hiệu hóa, cookie được xóa |
| Cookie/session ID cũ bị trình lại sau logout | BFF từ chối, không khôi phục session |
| BFF chỉ xóa cookie nhưng session store vẫn active | Test phát hiện lỗi |
| Logout request thiếu CSRF proof khi policy yêu cầu | BFF từ chối |
| Logout không có session hợp lệ | Xử lý an toàn, không làm lộ trạng thái token người khác |
| RFC 7009 revoke AT hợp lệ | AS xử lý revocation; introspection mới xác nhận trạng thái theo policy |
| RFC 7009 revoke token đã bị thu hồi | Endpoint xử lý idempotent theo giao thức, không tiết lộ tồn tại token |
| Revoke token ngẫu nhiên không tồn tại | Không dùng endpoint để dò token |
| Revoke RT, AS cascade sang AT theo chính sách | Kiểm tra AT inactive qua RS khi cache hết/được invalidated |
| Revoke RT, AS **không** cascade sang AT | Hệ thống không giả định AT đã inactive |
| Revoke AT nhưng RT vẫn hợp lệ | Phát hiện khả năng xin AT mới; logout policy xử lý RT |
| AS revoke một token, user có token khác trên thiết bị khác | Không tự chấm dứt token khác ngoài phạm vi |
| User yêu cầu logout tất cả thiết bị | Tất cả session/grant liên quan trong phạm vi đã định bị vô hiệu hóa |
| Token bị thu hồi, RS introspection trả `active: false` | RS từ chối |
| Introspection HTTP 200, `active: false` | RS không coi 200 là cho phép |
| Introspection HTTP 200, thiếu `active` | RS không cấp quyền |
| Token active nhưng audience sai | RS từ chối |
| Token active và đúng audience nhưng scope thiếu | RS từ chối thao tác |
| Token active, aud/scope đúng nhưng sai tenant/owner | RS từ chối dữ liệu |
| RS cache active 30 giây sau revoke | Đo độ trễ revoke → RS deny |
| AS gửi invalidation, RS có nhiều replica/region | Mỗi replica xóa đúng entry, không phục hồi stale entry |
| AS introspection timeout, cache hết hạn | RS fail closed |
| AS introspection timeout, cache còn hạn đúng context | Chỉ sử dụng theo chính sách; vẫn kiểm tra quyền |
| Token hết hạn nhưng cache active sai TTL | RS từ chối, phát hiện bug |
| SPA xóa token local nhưng AS chưa revoke | Test chứng minh bản sao token vẫn có thể được trình, cảnh báo policy |
| SPA logout với nhiều tab | Các tab đồng bộ UI; AS/RS vẫn thực thi revocation |
| BFF refresh và logout đồng thời | Session fencing chặn ghi token mới sau logout |
| AS cấp RT2 đúng lúc revoke RT1 | Reconciliation/AS grant policy không bỏ sót RT2 |
| Hai replica BFF cùng xử lý logout | Idempotent; session đóng duy nhất và revoke work không mất |
| AS revoke timeout sau khi đã xử lý | Retry có giới hạn, session local vẫn revoked |
| Revocation HTTP 401 do client credential sai | Hệ thống báo lỗi tích hợp, không claim toàn bộ token đã bị thu hồi |
| Revocation HTTP 5xx | Công việc retry/reconcile, không mở lại session |
| Browser đóng tab ngay sau logout request | BFF lưu trạng thái logout/revocation bền vững nếu được thiết kế |
| SSO logout nhưng BFF chưa nhận tín hiệu | Kiểm thử phát hiện session vẫn active, bổ sung propagation |
| Back-channel logout notification sai issuer/audience/chữ ký | RP từ chối thông báo không đáng tin |
| Token đa audience Orders + Inventory bị revoke | Cả hai RS từ chối theo mục tiêu độ trễ |
| Logout một ứng dụng không được phép làm logout tất cả | Chỉ vô hiệu hóa phạm vi đã yêu cầu |
| Token DPoP/mTLS-bound bị trình thiếu proof | RS từ chối, độc lập với logout |
| Token raw xuất hiện trong log/retry queue | Kiểm tra bảo mật phát hiện và loại bỏ |

Bộ test phải có **đồng hồ kiểm thử**, **cache phân tán**, **nhiều instance**, **AS timeout**, **token endpoint response race** và các lệnh revoke lặp. Mỗi test thành công cần xác nhận cả **local session** lẫn **hành vi từ chối thực tế của Resource Server** khi mục tiêu bảo mật yêu cầu.

### 19.1. Metrics cần giám sát

- **Logout completion latency**: từ lúc nhận request tới khi session local không còn hợp lệ.
- **Revocation request success/error rate** theo token type và client.
- **Pending revocation tasks** và thời gian xử lý quá SLO.
- **Revoke-to-deny latency**: từ lúc AS vô hiệu hóa token đến lúc RS từ chối.
- **Số session refresh sau logout** hoặc token issuance race.
- **Introspection cache hit/miss**, TTL và số invalidation thất bại.
- **Số lần token cũ bị trình sau revoke**, theo fingerprint an toàn.
- **Lỗi AS 401/403/5xx**, tách caller auth khỏi token inactive.
- **Tỷ lệ retry, dead-letter và job reconciliation cần can thiệp**.
- **Số trường hợp còn phiên trên thiết bị khác sau “logout all”**.

Không dùng raw access/refresh token làm nhãn metric hay log chi tiết.

## 20. Checklist thiết kế logout/revocation an toàn

1. **Định nghĩa logout scope:** phiên hiện tại, thiết bị, ứng dụng, SSO hay tất cả thiết bị?
2. **Kiểm kê credential:** access token, refresh token, session cookie, client credential, token exchange và token đa audience.
3. **Vô hiệu hóa session server-side:** không dựa vào xóa cookie browser; bảo vệ chống session fixation.
4. **Ngăn refresh race:** session fencing, token versioning, distributed coordination và reconciliation.
5. **Revoke RT/grant đúng chính sách:** không cho cấp token mới sau logout.
6. **Revoke AT khi yêu cầu:** kiểm tra AS có hỗ trợ và cascade behavior; không tự đoán.
7. **Dùng RFC 7009 đúng giao thức:** `token`, `token_type_hint` tùy chọn, caller auth, HTTPS, không log credential.
8. **Phân biệt HTTP 200 với trạng thái RS:** thành công tại revocation endpoint không đồng nghĩa mọi cache đã invalidated.
9. **Xác minh opaque token tại RS:** introspection `active` boolean, audience, scope, hạn và quyền tài nguyên.
10. **Thiết kế cache/invalidation:** TTL hữu hạn, không vượt `exp`, xử lý multi-replica và đo SLO revoke → deny.
11. **Fail closed khi AS lỗi:** cache còn hạn chỉ theo policy, không cho qua dựa trên timeout hoặc JSON sai.
12. **SPA/BFF đúng threat model:** public client không giữ secret; BFF giữ token ở server; chống XSS/CSRF.
13. **Đồng bộ nhiều tab/thiết bị:** UI notification không thay thế revocation có thẩm quyền.
14. **SSO/OIDC logout riêng:** hỗ trợ tín hiệu logout theo giao thức, xác thực issuer/subject/session và xử lý phiên của RP.
15. **Xử lý lỗi bền vững:** bounded retry, idempotency, phân loại lỗi, không mở lại session đã revoked.
16. **Bảo vệ token trong vận hành:** vault/secret store, encryption, log redaction, audit phân quyền và giới hạn dữ liệu.
17. **Kiểm thử end-to-end:** gọi API bằng token cũ sau logout tại từng RS, kể cả khi cache còn sống.
18. **Đưa lời hứa sản phẩm khớp thực tế:** công bố độ trễ revoke được bảo đảm và những giới hạn của AS/RS.

**Kết luận:** **Thu hồi khi logout** là một quy trình nhiều lớp: đóng **phiên ứng dụng**, ngăn tiếp tục **cấp access token** từ refresh token/grant, yêu cầu **Authorization Server thu hồi credential phù hợp**, và bảo đảm **Resource Server quan sát trạng thái inactive** trong thời gian được chính sách cho phép. Với opaque token, **introspection** giúp RS truy vấn trạng thái mới, nhưng cache và hệ thống phân tán có thể tạo độ trễ. **Chỉ xóa token trong browser hoặc nhận HTTP 200 từ revocation endpoint chưa đủ để khẳng định mọi API đã chặn token cũ**. Một thiết kế đúng cần giới hạn phạm vi logout, xử lý race, theo dõi thu hồi có hiệu lực và luôn **fail closed** khi không xác minh được token.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access token, refresh token, grant, client và Authorization Server.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token, `invalid_token`, `insufficient_scope` và HTTP error ở Resource Server.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, tham số `token`, `token_type_hint` và phản hồi thành công.
- **RFC 7662 — OAuth 2.0 Token Introspection:** trạng thái `active` và metadata cho opaque access token.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** bảo vệ authorization code flow của public client.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** token ràng buộc chứng chỉ.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource của access token.
- **RFC 8693 — OAuth 2.0 Token Exchange:** cấp token ủy nhiệm với audience/actor phù hợp.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** ràng buộc người trình access token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** bảo vệ refresh token, replay detection và khuyến nghị vòng đời token.
- **OpenID Connect RP-Initiated Logout 1.0:** đăng xuất từ Relying Party tại OpenID Provider khi được hỗ trợ.
- **OpenID Connect Back-Channel Logout 1.0:** thông báo logout đáng tin qua kênh server-to-server.
- **OWASP Session Management Cheat Sheet:** bảo vệ session ID, logout và session invalidation.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** bảo vệ request logout có session cookie.
