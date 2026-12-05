# Token revocation là gì trong OAuth 2.0 và opaque access token?

> **Chương:** Revocation  
> **Bài học:** Token revocation là gì  
> **Phạm vi:** OAuth 2.0, opaque access token, Authorization Server (AS), Resource Server (RS), Token Revocation theo RFC 7009, Token Introspection theo RFC 7662.  
> **Mục tiêu:** Hiểu thu hồi token là gì, vì sao cần thiết, ai có quyền thu hồi, thu hồi access/refresh token ảnh hưởng đến đâu, cách token chuyển sang inactive, sự khác biệt giữa trạng thái AS và RS đang cache, cùng các nguyên tắc triển khai an toàn.

## 1. Token revocation là gì?

**Token revocation (thu hồi token)** là hành động làm cho một credential OAuth **không còn được chấp nhận để sử dụng** trước thời điểm nó tự hết hạn, theo chính sách của Authorization Server.

Một access token có thể được cấp lúc 09:00 và dự kiến hết hạn lúc 10:00. Nếu người dùng phát hiện thiết bị bị mất lúc 09:15, hệ thống có thể cần ngăn access token của phiên đó được sử dụng tiếp, thay vì đợi đến 10:00.

```text
09:00  Authorization Server cấp token T, exp = 10:00.
09:05  Resource Server kiểm T -> có thể active=true.
09:15  Có yêu cầu thu hồi T được phép; AS commit trạng thái revoked.
09:16  RS introspect lại T -> active=false.
10:00  T cũng đã hết hạn tự nhiên theo exp.
```

**Thu hồi không nhất thiết thay đổi chuỗi bearer token**. Trong hệ thống opaque reference token, token vẫn có thể là đúng chuỗi `T` cũ nhưng bản ghi trạng thái hoặc grant tại AS đã bị vô hiệu. Khi RS xác minh dựa trên trạng thái mới, nó phải từ chối sử dụng token.

Có hai góc nhìn phải tách:

- **Trạng thái tại AS:** AS đã xác nhận và ghi sự kiện thu hồi; đối với nguồn trạng thái mới nhất, token không còn hợp lệ.
- **Quyết định tại RS:** RS có thể đang dùng kết quả introspection cũ trong cache, nên cần đo **khi nào nó thực sự ngừng chấp nhận**.

Vì vậy, “đã thu hồi thành công” không tự động đồng nghĩa “mọi request tại mọi RS lập tức bị chặn”, trừ khi hệ thống được thiết kế với bảo đảm nhất quán và xử lý request tương ứng.

## 2. Vì sao cần token revocation khi đã có `exp`?

Access token vốn có thời hạn (`exp`), nhưng thời gian còn sống có thể dài hơn mức chấp nhận rủi ro khi xảy ra biến cố.

| Tình huống | Chờ token hết hạn có đủ không? | Vai trò của revocation |
| --- | --- | --- |
| Người dùng bấm logout và chính sách yêu cầu khóa token | Không nhất thiết | Vô hiệu token/grant liên quan theo phạm vi logout |
| Điện thoại hoặc máy tính bị mất | Thường không | Chặn credential của thiết bị bị rủi ro |
| Phát hiện access token bị lộ | Không | Vô hiệu token bị lộ, hạn chế replay |
| Refresh token bị lộ | Không | Chặn đổi sang access token mới; có thể thu hồi family |
| Ứng dụng đối tác bị khóa | Không | Ngăn token/grant của client tiếp tục hoạt động theo policy |
| Người dùng rút lại consent | Không | Rút grant và xử lý token đã cấp |
| Mật khẩu người dùng thay đổi | Phụ thuộc hệ thống | Có thể thu hồi những grant/session cần xác thực lại |
| Token tự hết hạn | Có thể đủ | Không cần lệnh revoke riêng nếu không còn quyền |
| Token có scope sai do cấp phát lỗi | Không | Thu hồi và cấp token mới đúng quyền |

Revocation là **cơ chế phản ứng với thay đổi niềm tin hoặc quyền cấp token**, không phải cách thay thế việc đặt TTL ngắn, giới hạn audience/scope hay kiểm quyền nghiệp vụ.

Nếu token còn hạn một giờ, hệ thống **không** thể đạt mục tiêu thu hồi trong vài giây chỉ nhờ `exp`. Ngược lại, nếu RS cache `active:true` 10 phút mà không invalidation, có thể vẫn có cửa sổ chấp nhận token sau thu hồi.

## 3. Các vai trò trong quá trình thu hồi

Trong bài toán OAuth 2.0:

- **OAuth client:** ứng dụng được cấp token. Một client được phép có thể yêu cầu AS thu hồi credential thuộc quyền của nó qua revocation endpoint.
- **Authorization Server (AS):** xác thực/phân quyền caller, tìm token/grant, áp dụng revocation policy và cập nhật nguồn trạng thái.
- **Resource Server (RS):** nhận access token từ client, xác minh nó còn dùng được cho API hiện tại không.
- **Resource owner / administrator:** có thể khởi phát logout hoặc quyết định hủy quyền qua một giao diện/app riêng; không nhất thiết gọi trực tiếp OAuth revocation endpoint.
- **Token state store / grant store:** nơi AS lưu dữ liệu làm cơ sở xác minh.
- **Introspection cache:** có thể giữ metadata trước revocation và tạo độ trễ truyền hiệu lực.

```mermaid
flowchart LR
    U[Người dùng / Admin] -->|Logout hoặc yêu cầu thu hồi| C[OAuth Client / App]
    C -->|RFC 7009 revoke token| AS[Authorization Server]
    AS -->|Commit trạng thái revoked| S[(Token / Grant State)]
    C -->|Bearer token khi gọi API| RS[Resource Server]
    RS -->|RFC 7662 introspection| AS
    AS -->|active=false sau revocation| RS
```

Không nhầm:

- Client gửi **access token** cho RS để xin truy cập tài nguyên.
- Client được phép gửi **token cần thu hồi** đến **revocation endpoint** của AS.
- RS dùng **credential riêng của RS** để gọi **introspection endpoint** của AS.

Đó là ba giao tiếp có chức năng và ranh giới tin cậy khác nhau.

## 4. Token revocation khác những khái niệm dễ nhầm

| Khái niệm | Bản chất | Có chắc mọi access token bị vô hiệu không? |
| --- | --- | --- |
| **Revocation** | Chủ động làm token/grant mất hiệu lực | Phụ thuộc token và phạm vi policy được áp dụng |
| **Expiration (`exp`)** | Token tự hết hạn theo thời gian | Không cần lệnh revoke nếu đã qua hạn |
| **Introspection** | Kiểm tra trạng thái/metadata token tại AS | Không thu hồi token; chỉ cung cấp kết quả |
| **Logout ứng dụng** | Kết thúc phiên ứng dụng/cookie | **Không mặc nhiên** thu hồi access token đã cấp |
| **Đăng xuất tại AS** | Kết thúc phiên đăng nhập AS | Không mặc nhiên thu hồi mọi token/grant của mọi client |
| **Refresh token rotation** | Đổi refresh token cũ lấy token mới, vô hiệu thành viên cũ | Không mặc nhiên đồng nghĩa revoke mọi access token |
| **Rút consent/authorization grant** | Rút quyền cấp token cho một client | AS phải quyết định xử lý token liên quan theo policy |
| **Thay scope** | Thay đổi quyền được cấp | Token cũ có thể cần thu hồi và phát hành lại |
| **Khóa client** | AS cấm client hoạt động | Tác động tới các token đã cấp tùy logic xác minh |

Revocation thường được dùng **kết hợp** với logout, incident response hoặc thay đổi grant, nhưng không nên coi các cơ chế là cùng một thao tác.

Một browser xóa cookie có thể khiến ứng dụng quên phiên, trong khi một bearer token bị đánh cắp trước đó vẫn còn trong tay attacker. Nếu yêu cầu bảo mật là vô hiệu token, phải có bước tác động lên AS hoặc cơ chế hiệu lực tương đương.

## 5. RFC 7009 quy định điều gì?

[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html) chuẩn hóa cách client gửi yêu cầu đến **revocation endpoint** của AS để thông báo rằng token được chỉ định không còn cần thiết hoặc phải bị thu hồi.

Các ý cốt lõi:

1. AS cung cấp endpoint thu hồi theo cấu hình và bảo vệ giao tiếp bằng **HTTPS/TLS**.
2. Client gửi **HTTP POST** với form URL-encoded có tham số `token` bắt buộc.
3. Tham số `token_type_hint` là tùy chọn, giúp AS biết nên tra loại token nào trước; **không phải bằng chứng quyền**.
4. AS phải xác thực confidential client khi thích hợp và kiểm caller **được phép thu hồi** token liên quan.
5. Nếu token được xử lý như đã thu hồi hoặc vốn không hợp lệ, AS có thể trả **HTTP 200** mà không tiết lộ token đã tồn tại hay chưa.
6. Thu hồi refresh token có thể ảnh hưởng access token cùng authorization grant; quy tắc phạm vi được giải thích rõ trong chuẩn và chính sách AS.
7. Endpoint không phải nơi cấp token mới hoặc kiểm quyền truy cập tài nguyên.

**RFC 7009 không đặt ra một bảo đảm tuyệt đối rằng tất cả RS nhận ngay trạng thái thu hồi trong cùng một mili giây.** Cách RS thấy thay đổi liên quan tới introspection, cache, replication và kiến trúc hệ thống.

## 6. Một yêu cầu revocation HTTP trông như thế nào?

Ví dụ một **confidential client** muốn thu hồi refresh token:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-authentication-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh-token-secret>&token_type_hint=refresh_token
```

Trong một hệ thống khác, client có thể thu hồi access token:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-authentication-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

`token` là **credential muốn thu hồi**, không phải `client_id` hoặc internal token ID. Nó là dữ liệu nhạy cảm: không log request body, không đưa token vào URL/query string, không gửi qua kênh không bảo vệ.

**`token_type_hint` chỉ là gợi ý**. AS không được tin gợi ý như một bằng chứng để bỏ qua xác minh loại token, owner/client hoặc trạng thái thật. Một token type hint không đúng không tự tạo quyền revoke.

### URL endpoint có cố định không?

Không. `/oauth/revoke` là đường dẫn minh họa. Client phải dùng endpoint được AS công bố hoặc cấu hình một cách đáng tin cậy, không tự suy từ endpoint token hoặc từ issuer URL bằng cách ghép chuỗi tùy ý.

## 7. Revocation response: tại sao token không tồn tại vẫn có thể nhận HTTP 200?

Theo RFC 7009, một yêu cầu revocation hợp lệ đối với token đã bị thu hồi hoặc không hợp lệ thường có thể nhận:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Response có thể **không có body**. Điều này là có chủ đích: tránh để attacker dùng endpoint làm công cụ hỏi “token X có tồn tại và còn hợp lệ không?”.

Ví dụ hai tình huống:

```text
A. Token T từng active -> AS xác minh và revoke -> HTTP 200.
B. Token T không tồn tại -> AS không tiết lộ điều đó -> HTTP 200.
```

**HTTP 200 từ revocation không chứng minh token từng tồn tại**, cũng không chứng minh mọi RS đã dừng chấp nhận ngay. Nó thể hiện endpoint đã xử lý yêu cầu theo ngữ nghĩa giao thức.

Đừng dùng HTTP status khác nhau chỉ để trả lời rằng token có tồn tại hay token trước đó đã bị thu hồi. Nếu vận hành cần biết nguyên nhân, dùng **audit nội bộ có phân quyền**, không dùng public response làm kênh tiết lộ trạng thái.

### Các lỗi vẫn có thể xuất hiện

RFC 7009 không có nghĩa mọi request đều trả 200. Các ví dụ:

- **Client authentication thất bại:** AS có thể trả lỗi phù hợp, ví dụ `invalid_client` theo quy tắc OAuth liên quan.
- **Loại token không được endpoint hỗ trợ:** có thể trả `unsupported_token_type` theo RFC 7009.
- **Request không đúng form/thiếu tham số:** xử lý như request không hợp lệ.
- **AS lỗi storage hoặc chưa commit được thu hồi:** không nên tuyên bố thành công nếu không có cơ sở chắc chắn về hiệu lực thu hồi.

RS cũng có HTTP `401 invalid_token` khi kiểm Bearer access token, nhưng **đó là giao thức API khác**, không nên trộn với lỗi xác thực client gọi revocation.

## 8. Ai có quyền thu hồi token?

Revocation endpoint **không phải API cho phép bất kỳ ai biết chuỗi token đều yêu cầu hủy mọi credential trong hệ thống**. AS phải kiểm caller theo client registration, grant, token owner và policy.

Ví dụ client `storefront-web` và `billing-worker` là hai OAuth clients khác nhau:

```text
Token T1 được cấp cho client storefront-web.
Token T2 được cấp cho client billing-worker.

Client storefront-web được phép revoke T1
  -> AS xử lý theo grant/policy.

Client storefront-web cố revoke T2
  -> AS không được tùy tiện thu hồi credential thuộc client khác.
```

Các điểm cần thiết:

- **Confidential client** phải xác thực theo cơ chế AS đã đăng ký (`client_secret_basic`, `private_key_jwt`, mTLS, v.v.).
- **Public client** không thể dùng một secret tĩnh nhúng trong SPA/mobile như bằng chứng xác thực mạnh; AS phải áp dụng chính sách nhận diện/phạm vi phù hợp public client.
- Người dùng yêu cầu “đăng xuất mọi thiết bị” thường thao tác qua **backend hoặc giao diện quản lý phiên** đã xác thực, không gửi raw refresh token của mọi thiết bị cho browser.
- Quản trị viên có thể có API nội bộ hủy grant/token với xác thực và audit riêng; đó không nhất thiết là một lệnh RFC 7009 được public cho mọi client.
- Phải tránh trả thông tin giúp caller dò token của client khác qua nội dung response hoặc timing nếu có thể.

**Biết một bearer token không nhất thiết đồng nghĩa có quyền revoke toàn bộ grant của người khác.** Việc thiết kế quyền thu hồi là phần của bảo mật AS, không chỉ là phép cập nhật database.

## 9. Thu hồi access token và thu hồi refresh token khác nhau thế nào?

Access token thường được trình trực tiếp tới RS. Refresh token được trình đến AS để xin access token mới. Vì vậy hậu quả khi revoke không giống nhau.

| Thu hồi loại nào? | Tác động chính | Có thể ảnh hưởng token khác? |
| --- | --- | --- |
| **Access token** | RS không được chấp nhận access token đó sau khi quan sát revocation | AS **có thể** thu hồi refresh token liên quan theo policy |
| **Refresh token** | Không thể tiếp tục dùng refresh token đó để xin access token | AS có thể và theo RFC 7009 **nên** vô hiệu các access token dựa trên cùng grant nếu AS hỗ trợ thu hồi access token |
| **Refresh family** | Chặn những thành viên/nhánh liên quan theo chính sách rotation và replay | Có thể ảnh hưởng các token phát sinh từ family |
| **Authorization grant** | Rút quyền cấp token liên quan tới client/subject | Có thể khiến nhiều access/refresh token inactive |
| **Một thiết bị/phiên** | Vô hiệu token/grant gắn với thiết bị hoặc phiên đã xác định | Phụ thuộc mapping session–grant–token của AS |
| **Mọi phiên của chủ thể** | Phạm vi lớn, thường dùng khi xử lý chiếm đoạt tài khoản | Cần phân biệt token người dùng với service/client-credentials token |

Theo **RFC 7009**, nếu token gửi đến là **refresh token**, AS **SHOULD** vô hiệu hóa access token dựa trên cùng authorization grant **khi AS hỗ trợ thu hồi access token**. Nếu token gửi là **access token**, AS **MAY** thu hồi refresh token tương ứng. Đây là phân biệt quan trọng: **không phải mọi trường hợp revoke access token đều bắt buộc hủy cả refresh token**.

Ở hệ thống chỉ hỗ trợ access token không có refresh token (ví dụ một số luồng `client_credentials`), không tồn tại refresh family để thu hồi.

### Vì sao cần khai báo phạm vi rõ?

Nếu người dùng chỉ muốn logout **thiết bị A**, không nên âm thầm vô hiệu toàn bộ token của **thiết bị B** trừ khi sản phẩm có chính sách như vậy. Ngược lại, khi nghi bị lộ refresh token family, chỉ thu hồi một access token có thể chưa đủ vì attacker vẫn có thể xin access token mới.

## 10. Opaque token được thu hồi trong storage thế nào?

Với opaque reference token, AS thường có dữ liệu trạng thái:

```text
token_lookup_key = HMAC(K_lookup, raw_token)
token_id         = tok-internal-913
grant_id         = grant-610
client_id        = storefront-web
aud              = Orders API
scope            = orders:read
expires_at       = 11:00
revoked_at       = NULL
```

Khi thu hồi, AS có thể ghi `revoked_at` hoặc đánh dấu grant inactive. Nó không cần sửa chuỗi `raw_token` mà client từng nhận.

Một công thức hiệu lực **minh họa**:

```text
is_active =
   token_exists
   AND token.revoked_at IS NULL
   AND grant_is_usable
   AND client_policy_is_satisfied
   AND (nbf không có OR now >= nbf)
   AND now < exp
   AND other_AS_conditions_are_satisfied
```

Đây không phải công thức bắt buộc của mọi AS; nó mô tả cách thiết kế để token được kiểm theo **nguồn trạng thái hiện tại**.

### Tại sao không chỉ xóa row token?

Xóa record khiến token không còn tra được, có thể đủ để RS thấy `active:false`. Nhưng giữ một **tombstone/audit event** có thể hữu ích cho idempotency, điều tra và kiểm soát replay, đặc biệt với refresh family. Việc xóa hay giữ phụ thuộc retention/privacy, độ bền của revocation và kiến trúc storage.

Quan trọng hơn cả: **không được khôi phục token cũ chỉ vì record bị xóa rồi được phục hồi từ snapshot**. Phải có chiến lược backup/restore bảo vệ lịch sử thu hồi.

## 11. Một state machine đơn giản cho revocation

```mermaid
stateDiagram-v2
    [*] --> Issued: Token được cấp
    Issued --> Pending: nbf trong tương lai
    Issued --> Active: Có thể dùng ngay
    Pending --> Active: Đạt nbf, các điều kiện khác đạt
    Pending --> Revoked: Thu hồi hợp lệ
    Active --> Revoked: Thu hồi hợp lệ
    Pending --> Expired: Đạt exp
    Active --> Expired: Đạt exp
    Revoked --> Purged: Hết retention
    Expired --> Purged: Hết retention
    Purged --> [*]
```

Sơ đồ là **mô hình logic**, không nhất thiết là enum được lưu. AS có thể tính `pending` và `expired` từ thời gian hiện tại thay vì có job cập nhật `status`.

Một bất biến thiết kế hữu ích:

> **Token đã bị thu hồi không được tự trở lại active** do request lặp lại, cache invalidation, deploy/restart hay restore database cũ.

Điều này thường được thực hiện bằng cập nhật một chiều, ghi audit và đảm bảo trạng thái thu hồi đủ bền vững.

## 12. Revocation và introspection phối hợp ra sao?

Khi RS nhận opaque token, một luồng phổ biến là:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token/Grant Store

    C->>RS: Bearer token T
    RS->>AS: POST /introspect với credential của RS
    AS->>S: Tra trạng thái T
    S-->>AS: T active, scope, aud, exp
    AS-->>RS: {"active":true,...}
    RS-->>C: Response theo quyền

    Note over AS,S: Token T bị thu hồi, AS commit
    C->>RS: Gửi lại Bearer T
    RS->>AS: Introspect lại T (nếu không dùng cache cũ)
    AS->>S: Tra trạng thái T
    S-->>AS: revoked
    AS-->>RS: {"active":false}
    RS-->>C: 401 invalid_token
```

Một response active minh họa:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Sau revocation, AS thường trả:

```json
{"active": false}
```

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), trường `active` là boolean bắt buộc; các metadata khác có thể tùy chọn. **`active:false` không nhất thiết tiết lộ lý do**: token có thể bị revoke, hết hạn, chưa tới `nbf`, không tồn tại hoặc caller không được AS tiết lộ trạng thái.

RS **không được dựa vào HTTP 200 của introspection như bằng chứng token hợp lệ**. HTTP 200 nghĩa lời gọi introspection được xử lý; RS phải đọc `active` và kiểm audience/scope/thời gian/quyền nghiệp vụ.

## 13. Revocation “tức thời” phụ thuộc cache, replica và request đang chạy

Giả sử RS cache introspection `active:true` trong 60 giây:

```text
10:00:00  RS introspect T -> active=true, cache TTL 60 giây.
10:00:10  AS commit revoke T.
10:00:20  RS vẫn giữ cache active=true.
10:01:00  Cache hết TTL; RS introspect -> active=false.
```

Về **trạng thái AS**, token đã bị thu hồi từ 10:00:10. Nhưng RS có thể vẫn chấp nhận nó thêm một khoảng thời gian theo **cache policy**, nếu không có invalidation.

Các lớp làm tăng độ trễ:

| Lớp | Trạng thái cũ có thể tồn tại ở đâu? | Biện pháp |
| --- | --- | --- |
| Token store replica | `revoked_at` chưa replicate | Chính sách consistency/đọc trạng thái đủ mới |
| AS local/distributed cache | AS còn cache token active | Event invalidation, version, TTL |
| RS/gateway introspection cache | RS còn response `active:true` | TTL ngắn, invalidate theo sự kiện, đánh giá rủi ro |
| ACL nghiệp vụ | Owner/tenant/role cache chưa đổi | Revalidation hoặc TTL riêng |
| Request đang chạy | Đã qua authorization trước commit revoke | Quy định chặn/cắt request nhạy cảm ở checkpoint phù hợp |

Nếu mục tiêu là “token bị thu hồi không được dùng sau 5 giây”, cần **định nghĩa SLA và đo từ commit revoke ở AS đến lúc RS thực sự từ chối**. Chỉ đo thời gian câu lệnh SQL update không chứng minh đạt mục tiêu.

### Giới hạn TTL

Một cache active có `exp` nên có TTL bị giới hạn bởi:

```text
cache_ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Ngoài `exp`, chọn `configured_max_ttl` theo **độ trễ revocation được chấp nhận**. Không dùng cache vô hạn chỉ vì AS có lúc chậm.

Nếu có cơ chế push invalidation, vẫn nên giữ TTL hữu hạn để phòng sự kiện bị mất.

## 14. Access token bị đánh cắp: revocation giảm rủi ro thế nào?

Giả sử attacker đánh cắp bearer token T dành cho Orders API.

```text
T:
  aud = Orders API
  scope = orders:read
  exp = 12:00

11:10  T bị lộ qua log.
11:11  Security team phát hiện.
11:12  AS thu hồi T.
11:13  RS bắt đầu từ chối T khi trạng thái mới được nhìn thấy.
```

Thu hồi giúp **giới hạn khoảng thời gian credential bị lạm dụng**. Nhưng nó không:

- Thu hồi lại dữ liệu mà attacker đã đọc trước 11:12.
- Bảo đảm mọi RS dừng nhận token ngay nếu đang cache.
- Ngăn attacker dùng những token khác đã đánh cắp cùng thời điểm.
- Ngăn client tiếp tục xin token mới nếu **client secret** hoặc refresh token vẫn bị lộ.
- Chứng minh ai đã trình token khi đó nếu token là bearer không ràng buộc sender.

Cần kết hợp:

- TTL access token ngắn phù hợp.
- Scope và audience tối thiểu.
- Bảo vệ token trong memory/storage/log.
- Revocation và cache policy đáp ứng SLA.
- Token ràng buộc người trình (mTLS hoặc DPoP) khi phù hợp.
- Audit, phát hiện bất thường và đánh giá token/grant liên quan.

Revocation là **một lớp phòng vệ**, không phải thay thế security-by-design.

## 15. Logout một thiết bị, logout ứng dụng và logout mọi thiết bị

“Đăng xuất” có thể chỉ những hành vi khác nhau:

| Yêu cầu người dùng | Thành phần có thể bị tác động | Điều cần định nghĩa |
| --- | --- | --- |
| **Logout một tab/browser app** | Session cookie hoặc BFF session | Access/refresh token có bị revoke không? |
| **Logout khỏi một thiết bị** | Session, grant, refresh family gắn thiết bị | AS có mapping device–grant đáng tin không? |
| **Logout khỏi mọi thiết bị** | Nhiều session/grant/token của chủ thể | Phạm vi client, tenant và token loại trừ |
| **Logout khỏi AS SSO** | AS login session | Các OAuth grants/access token đã cấp có bị ảnh hưởng không? |
| **Khóa tài khoản vì incident** | Subject/grant/client policy | Các RS kiểm trạng thái mới như thế nào? |

Theo OAuth 2.0, việc xóa cookie hoặc đóng browser **không tự khiến mọi access token bị thu hồi**. AS có thể triển khai các cơ chế logout OIDC bổ sung nếu ứng dụng sử dụng OpenID Connect, nhưng OAuth revocation endpoint và OIDC logout là **hai tập chức năng khác nhau**.

### Cẩn trọng với token của service

“Thu hồi mọi token của người dùng U” không đồng nghĩa vô hiệu token từ `client_credentials` của một service không đại diện cho U. Nếu mô hình chủ thể khác nhau, bulk revocation phải lọc đúng loại token, client, tenant và authorization grant.

Đừng dùng một truy vấn `DELETE all tokens where tenant_id=...` tùy tiện khi chỉ yêu cầu logout một thiết bị.

## 16. Refresh token rotation, replay detection và revocation

Nhiều hệ thống dùng refresh token rotation để tránh một refresh token được sử dụng nhiều lần. Ví dụ:

```text
R1 (active)
  └─ client refresh hợp lệ -> R2 (active)
     R1 được đánh dấu consumed/invalid.

Nếu R1 bị trình lại:
  AS có thể xem là dấu hiệu replay/reuse.
  Policy có thể revoke cả refresh family để bảo vệ grant.
```

Điều quan trọng là **phân biệt hai sự kiện**:

- **Rotation:** một refresh token cũ được thay bằng refresh token mới theo giao thức cấp token, thường là hành động bình thường.
- **Revocation:** chủ động vô hiệu token/family/grant vì logout, rủi ro, policy hoặc yêu cầu hợp lệ.

Reuse detection có thể kích hoạt revocation của cả refresh family nhưng phải được AS thiết kế cụ thể; không tự động suy mọi request refresh bị lỗi là attacker.

### Race giữa hai lần refresh

```text
Request A và B cùng dùng R1 gần như đồng thời.
AS A nhận R1 -> phát R2.
AS B nhận R1 -> phát hiện đã consumed.
```

AS cần transaction atomic hoặc compare-and-swap trên refresh family, có chính sách xử lý retry/hợp lệ khi mạng lỗi. Nếu backend/BFF có nhiều replica, phải điều phối **trước khi gửi** cùng refresh token để giảm false replay alerts; CAS ở DB **sau khi đã gửi** không ngăn được request thứ hai tới AS.

Revocation của family cần được thực thi nhất quán cho các lần đổi token tiếp theo và, nếu chính sách yêu cầu, cho các access token đã phát hành.

## 17. Revocation trong JWT khác opaque token như thế nào?

| Khía cạnh | Opaque reference access token | JWT access token được RS kiểm cục bộ |
| --- | --- | --- |
| Dữ kiện kiểm trạng thái | AS token/grant store qua introspection hoặc lookup | Chữ ký và claim của JWT; trạng thái thu hồi không mặc nhiên có |
| Revoke trước `exp` | AS cập nhật trạng thái để introspection trả inactive | Cần blacklist/denylist, introspection hoặc cơ chế khác nếu muốn revoke trước expiry |
| Độ trễ | Tùy cache/replication/introspection | Tùy cơ chế state bổ sung; JWT offline có thể vẫn được chấp nhận tới `exp` |
| Chi phí mỗi request | Có thể cần gọi AS hoặc cache | Xác minh cục bộ có thể nhanh hơn |
| Bản chất token | Opaque handle | Token chứa claim có chữ ký |
| Sai scope/audience | RS vẫn phải từ chối | RS vẫn phải từ chối |

**Không đúng khi khẳng định JWT “không thể thu hồi”**. JWT có thể bị thu hồi nếu kiến trúc có trạng thái phủ nhận hoặc kiểm tra trạng thái đủ mới. Khác biệt là **JWT được RS xác minh offline không tự biết về một sự kiện revoke tại AS**.

Ngược lại, **opaque token không bảo đảm thu hồi tức thì** nếu RS cache active lâu hoặc AS đọc replica cũ. Tính đúng đắn phụ thuộc kiến trúc xác minh, không chỉ định dạng token.

## 18. Revocation phải idempotent và có transaction an toàn

Client có thể gửi yêu cầu thu hồi lặp lại do mất response hoặc retry. Cập nhật phải **không làm token sống lại**.

Một truy vấn SQL minh họa, sau khi AS đã xác thực/phân quyền caller:

```sql
UPDATE opaque_access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :authorized_internal_token_id
  AND revoked_at IS NULL;
```

Lần đầu cập nhật thành công; các lần sau có thể cập nhật 0 dòng vì token đã revoked hoặc không tồn tại. Không phản ánh khác biệt đó thành public response cho phép dò token.

Nếu muốn ghi audit và invalidation event nhất quán, có thể dùng transaction:

```sql
BEGIN;

UPDATE opaque_access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :authorized_internal_token_id
  AND revoked_at IS NULL;

-- Nếu update thực sự đổi trạng thái,
-- ghi revocation event/outbox tương ứng trong cùng transaction.
INSERT INTO token_revocation_outbox(
  event_id, token_id, event_type, committed_at
) VALUES (
  :unique_event_id, :authorized_internal_token_id,
  'access_token_revoked', :now_utc
);

COMMIT;
```

Đây là **minh họa giao dịch**, không phải SQL hoàn chỉnh an toàn cho mọi DB: phần `INSERT` phải được **điều kiện hóa theo kết quả UPDATE** nếu chỉ phát event cho thay đổi thật và phải có cơ chế chống trùng `event_id`. Nếu cùng transaction cần revoke cả grant/family, mọi cập nhật liên quan phải tuân thủ mô hình atomic phù hợp.

### Vì sao không phản hồi “đã revoke 0 row”?

Công khai số row hoặc trạng thái trước thu hồi có thể cho attacker phân biệt token hợp lệ, token đã revoked và token không tồn tại. RFC 7009 hướng tới kết quả công khai không tiết lộ tình trạng tồn tại token.

## 19. Pseudocode luồng revocation ở Authorization Server

Ví dụ JavaScript thể hiện logic chính, không bao gồm toàn bộ HTTP/OAuth middleware:

```javascript
async function revokeTokenRequest({
  rawToken,
  tokenTypeHint,
  authenticatedClient,
  deps
}) {
  // authenticatedClient đã được xác thực đúng phương thức đăng ký,
  // hoặc xác định/giới hạn theo policy public client phù hợp.
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    throw new OAuthRequestError("invalid_request");
  }

  if (
    tokenTypeHint !== undefined &&
    !["access_token", "refresh_token"].includes(tokenTypeHint)
  ) {
    // Đây là lựa chọn khi AS không hỗ trợ loại được chỉ định.
    // Không lấy hint làm bằng chứng type của token.
    throw new OAuthRequestError("unsupported_token_type");
  }

  const reference = deps.hmacLookup(rawToken);
  const record = await deps.findTokenByReference(reference, tokenTypeHint);

  // Tránh tiết lộ token tồn tại hay chưa. Nếu có token thuộc client khác,
  // không tùy tiện thu hồi nó; policy xử lý caller không được phép.
  if (!record || !deps.clientMayRevoke(authenticatedClient, record)) {
    return { httpStatus: 200, body: null };
  }

  await deps.transaction(async tx => {
    if (record.type === "refresh_token") {
      await tx.revokeRefreshToken(record.id);
      await tx.applyGrantAndAccessRevocationPolicy(record.grantId);
    } else {
      await tx.revokeAccessToken(record.id);
      await tx.applyRelatedRefreshPolicy(record.grantId);
    }

    // Transactional outbox cho invalidation/audit khi đổi state.
    await tx.enqueueRevocationEventIfChanged(record.id);
  });

  // Chỉ phản hồi sau khi trạng thái bắt buộc đã commit.
  return { httpStatus: 200, body: null };
}
```

**Cần hiểu các giới hạn:**

- `OAuthRequestError`, `findTokenByReference`, `transaction`, `clientMayRevoke` và các hàm `revoke*` là API giả định, không phải thư viện OAuth có sẵn.
- Chính sách đối với token của client khác phải tránh cả **lạm dụng thu hồi** lẫn **rò thông tin qua response**; các nhánh lỗi phải tuân thủ contract bảo mật.
- `token_type_hint` chỉ giúp ưu tiên lookup; một token hợp lệ có loại khác với hint vẫn cần được tìm theo quy tắc của AS.
- Việc thu hồi refresh/access token liên quan cần theo RFC 7009 và policy; không phải mã mẫu mặc định revoke cả hệ thống.
- Khi database/transaction lỗi, **không trả success giả** nếu không có bằng chứng thu hồi đã được ghi; lỗi hạ tầng cần được phân loại riêng.
- Request/reply/log phải tránh lưu raw token hoặc client secret.
- Replay/race và idempotency của outbox/consumer phải được thiết kế riêng.

## 20. Resource Server phải phản ứng thế nào khi token đã revoked?

RS có trách nhiệm bảo vệ API, chứ không phải trực tiếp “xóa token” khỏi máy client.

Một quy trình bảo vệ:

1. Nhận Bearer token theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) qua HTTPS.
2. Lấy kết quả introspection **đáng tin** hoặc cache còn được chính sách cho phép.
3. Nếu `active !== true`, từ chối request.
4. Nếu active, kiểm issuer, audience, `exp`, `nbf` và sender binding khi có.
5. Kiểm scope phù hợp endpoint.
6. Kiểm chủ thể/tenant/owner/ACL đối với tài nguyên cụ thể.
7. Chỉ sau đó mới thực hiện nghiệp vụ.

Nếu AS xác nhận token inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

RS không cần tiết lộ “token đã bị thu hồi lúc 10:05 bởi admin X” cho client. Thông tin đó thuộc kênh audit/management được phân quyền.

**Một token còn active nhưng thiếu scope** có thể được xử lý bằng `403 insufficient_scope`, không nhất thiết bị revoke. Token cũng có thể active nhưng không có quyền đọc một đơn hàng cụ thể; RS phải từ chối theo ACL mà không tự động thu hồi token toàn hệ thống.

## 21. Lỗi introspection và lỗi revocation: đừng nhầm với token inactive

| Tình huống | Điều đã được xác nhận | Ứng xử an toàn |
| --- | --- | --- |
| Introspection `200 {"active":false}` | AS xác định token inactive/không tiết lộ trạng thái | RS từ chối, thường `401 invalid_token` |
| Introspection `200 {"active":true}` | AS thấy token active theo policy | RS tiếp tục kiểm metadata và quyền nghiệp vụ |
| Introspection HTTP `401` do credential RS sai | RS không được AS xác thực | RS fail closed; báo lỗi cấu hình/hạ tầng, không kết luận token user sai |
| Introspection timeout/`5xx` | Không có quyết định mới đáng tin | Fail closed; có thể dùng cache **còn hạn** nếu policy cho phép |
| Revocation `200` | Endpoint xử lý request phù hợp | Không tiết lộ token tồn tại; không cam kết RS đã biết ngay |
| Revocation client authentication thất bại | Caller chưa được xác thực | Không thu hồi theo yêu cầu chưa được phép |
| Revocation storage commit thất bại | Trạng thái mới chưa được bảo đảm | Báo lỗi hạ tầng/retry theo policy, không tự báo success |
| Revocation nhận lại token vốn đã revoked | Không có quyền cần phục hồi | Xử lý idempotent; không hồi sinh token |

**Fail closed** là không cho request được bảo vệ đi qua khi thiếu bằng chứng xác minh cần thiết. Nó **không** buộc mọi lỗi hạ tầng trả HTTP `401`. Ví dụ AS mất kết nối dẫn tới RS `503` là cách phân biệt phù hợp với token đã xác minh là inactive.

Khi revocation request bị timeout **sau khi AS có thể đã commit**, client không biết chắc kết quả. Thiết kế retry idempotent giúp client có thể thử lại an toàn bằng cùng token nếu còn giữ được giá trị, thay vì tạo nhiều thao tác trái ngược.

## 22. Đồng bộ revocation qua nhiều Resource Server

Nếu một token có nhiều audience hoặc nhiều RS cùng nhận token, trạng thái có thể truyền tới các RS không cùng lúc.

```mermaid
sequenceDiagram
    autonumber
    participant App as Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant Bus as Invalidation Bus
    participant R1 as RS Orders
    participant R2 as RS Reports

    App->>AS: Revoke T
    AS->>DB: Commit revoked_at
    DB-->>AS: OK
    AS->>Bus: Revocation event/version nếu có
    AS-->>App: HTTP 200
    Bus-->>R1: Invalidate cache T
    Note over R2: Event có thể đến trễ hoặc bị mất
    R1->>AS: Introspect lại
    AS-->>R1: active=false
    R2->>R2: Cache T có thể vẫn còn active
    Note over R1,R2: TTL hữu hạn bảo vệ khi event mất
```

Ba lựa chọn thường thấy:

| Cơ chế | Độ mới revocation | Đánh đổi |
| --- | --- | --- |
| **Introspect mỗi request** | Có thể mới hơn nếu AS đọc nguồn đúng | Chi phí latency/QPS, phụ thuộc AS |
| **Cache với TTL ngắn** | Bị trễ tối đa theo TTL/replication giả định | Cần cân bằng availability và SLA |
| **Push invalidation + TTL** | Giảm độ trễ khi event đến | Phức tạp event/consumer/ack, phải xử lý event mất |
| **Grant/token version hoặc epoch** | Có thể vô hiệu một nhóm token khi được RS/AS kiểm | Phải có nguồn version đáng tin, không rollback |

Không phải chỉ cần publish event là đủ. Consumer có thể crash, event có thể đến trễ hoặc được giao nhiều lần. Invalidation cần idempotent, retry và có fallback TTL hữu hạn; không để một cache active từ chối cập nhật vì event thứ tự cũ.

### Cần đo gì?

Một SLO cụ thể có thể là “95% yêu cầu với token đã revoke bị từ chối trong X giây từ commit; 99.9% trong Y giây” — **X và Y phải được hệ thống tự lựa chọn, đo và cam kết**, không có giá trị chung áp dụng cho mọi OAuth deployment.

## 23. Race condition: request đang chạy khi revoke

Một tình huống khó:

```text
T1  RS introspect token T -> active=true.
T2  AS commit revoke T.
T3  RS tiếp tục thực hiện thanh toán đã qua authorization.
```

Việc token bị thu hồi ở T2 **không tự quay ngược transaction nghiệp vụ đã bắt đầu** ở T1.

Cần xác định đối với từng endpoint:

- Quyết định truy cập có giá trị tại **thời điểm kiểm** hay phải kiểm lại ngay trước khi commit hành động đặc biệt nhạy cảm?
- Một request dài (download/export, job batch) có cần kiểm lại token/grant định kỳ không?
- Hành động bất khả đảo ngược như chuyển tiền, đổi mật khẩu, xóa dữ liệu có cần thêm xác thực/gate nghiệp vụ không?
- Nếu một tác vụ được xếp hàng trước revoke, worker có phải kiểm lại quyền khi chạy không?

Đây là **chính sách authorization của nghiệp vụ**, không được RFC 7009 giải quyết tự động.

Một thiết kế an toàn có thể dùng version/epoch của grant để kiểm lại tại các checkpoint nhạy cảm, nhưng phải hiểu chi phí và sự nhất quán. Cũng không được cho rằng “một lần introspection tại API Gateway là bằng chứng vĩnh viễn cho mọi job downstream”.

## 24. Thu hồi hàng loạt: grant, subject, device và client

Khi có sự cố, AS có thể cần thu hồi nhiều credential. Có hai cách quản lý trạng thái điển hình:

**A. Đánh dấu từng token:** cập nhật mọi access/refresh token phù hợp. Dễ kiểm audit theo token nhưng có thể tốn thời gian nếu số lượng lớn.

**B. Thu hồi một đối tượng cha:** đánh dấu `grant.revoked_at`, `refresh_family.revoked_at`, `subject.auth_version` hoặc `client.disabled_at`; lần introspection/refresh tiếp theo kiểm điều kiện đó để vô hiệu nhiều token.

```text
access_token T1 -> grant G
access_token T2 -> grant G
refresh_token R1 -> grant G

AS marks G.revoked_at = 10:05

Nếu introspection luôn kiểm G:
  T1, T2 inactive theo chính sách.
  R1 không tiếp tục refresh.
```

Mô hình B chỉ an toàn khi **mọi đường kiểm hiệu lực bắt buộc** nhìn thấy trạng thái cha đủ mới. Nếu RS/AS dùng cache metadata token mà không kiểm grant version, bulk revocation có thể bị chậm.

### Hạn chế tăng phạm vi

- Thu hồi một device/session không nên xóa grant thiết bị khác ngoài ý định.
- Client lock có thể ảnh hưởng token của nhiều subject; cần giao diện quản trị có phê duyệt/audit.
- Scope/resource thay đổi thường nên thu hồi và **phát hành token mới** theo policy thay vì nâng quyền token cũ âm thầm.
- Với BFF, xóa session nội bộ và revoke token/grant là các thao tác riêng phải điều phối; một thao tác có thể thành công khi thao tác kia thất bại.

## 25. Cache negative và token chưa tới `nbf`

Không chỉ `active:true` mới gây rắc rối trong cache. Nếu AS trả `active:false` vì token **chưa tới not-before**, RS cache kết quả inactive quá lâu có thể tiếp tục từ chối sau thời điểm token đáng lẽ được phép sử dụng.

```text
10:04:55  Token chưa tới nbf=10:05, introspection active=false.
10:05:00  Token đạt nbf, grant còn hợp lệ.
10:05:20  RS vẫn cache active=false từ trước -> từ chối.
```

Do `active:false` theo RFC 7662 không tiết lộ lý do, RS có thể **không biết** lúc nào token sẽ chuyển active. Nếu tính năng cần kích hoạt đúng lịch, có thể không cache inactive hoặc cache rất ngắn.

Nhưng token đã **revoked** không được tự active lại chỉ vì negative cache hết TTL. AS phải giữ trạng thái thu hồi một chiều và đánh giá toàn bộ điều kiện khi trả introspection mới.

Vì vậy cần thiết kế **positive cache** và **negative cache** với mục tiêu khác nhau: positive cache ảnh hưởng cửa sổ revocation trễ; negative cache ảnh hưởng thời gian token pending trở thành usable.

## 26. Sao lưu/restore có thể làm “hồi sinh” token đã revoke

Một nguy cơ nghiêm trọng:

```text
10:00  Snapshot DB: token T active, revoked_at = NULL.
10:05  AS commit revocation T.
10:10  Database gặp sự cố.
10:20  Restore từ snapshot 10:00, KHÔNG replay revocation.
10:21  AS có thể thấy T active trở lại.
```

Đây là lỗi **rollback trạng thái bảo mật**. AS không được mở lại phục vụ dựa trên một snapshot cũ nếu không có cơ chế bảo vệ.

Biện pháp:

1. Snapshot nhất quán + **transaction log/PITR** để phục hồi những revocation đã commit.
2. **Revocation ledger/journal** đủ bền, có replay và kiểm sequence.
3. **Grant/token epoch** được bảo vệ khỏi rollback; vô hiệu cohort token có thể bị ảnh hưởng nếu thiếu lịch sử.
4. **Restore gate** kiểm mốc revocation/refresh rotation, keyring và policy trước khi nhận traffic.
5. **Fencing** primary cũ, làm sạch cache introspection stale và ngăn split-brain.

Một hệ thống không thể chứng minh lịch sử revocation đã khôi phục đầy đủ nên **fail closed hoặc buộc cấp lại token liên quan** thay vì tin vào cờ active cũ.

### Cẩn trọng với refresh family

Snapshot cũ có thể quên rằng refresh token R1 đã được đổi thành R2. Sau restore, R1 có nguy cơ được sử dụng lại. Điều này có thể phá reuse detection. Backup/restore phải bảo vệ cả trạng thái **consumed/reused/family revoked**, không chỉ `revoked_at` của access token.

## 27. Bảo vệ revocation endpoint

Để tránh lạm dụng, endpoint cần các lớp bảo vệ:

| Rủi ro | Biện pháp |
| --- | --- |
| Nghe lén token hoặc client secret khi gọi revoke | Bắt buộc HTTPS/TLS, xác minh chứng chỉ/hostname |
| Client khác thu hồi token không thuộc quyền | Kiểm caller–token ownership/grant, tenant scoping |
| Token enumeration qua error response | Không tiết lộ token tồn tại/đã revoked; áp ngữ nghĩa HTTP 200 |
| Request body được log | Redact `token`, `Authorization`, cookie, client secret |
| Brute-force hoặc request flood | Rate limit, quotas, monitoring, bảo vệ hạ tầng |
| CSRF khi dùng cookie tại giao diện quản trị | CSRF/session protection phù hợp, không chỉ dựa vào HTTP POST |
| Gọi endpoint do attacker chỉ định | Client cấu hình endpoint AS tin cậy, không nhận arbitrary URL |
| Hạ tầng storage lỗi | Không báo thành công khi revocation chưa commit/được bảo đảm |
| Event invalidation bị mất | Transactional outbox, retry, cache TTL và monitoring |
| Replay revocation request | Idempotent update, không tạo tác dụng ngược |
| Lộ metadata/audit qua endpoint | Response tối thiểu, audit nội bộ có quyền |

Bảo vệ endpoint không chỉ là client authentication. AS còn cần **authorization để thu hồi đúng token**, tách tenant, chống abuse và đảm bảo dữ liệu nhạy cảm không xuất hiện trong logs.

Nếu ứng dụng có một nút “logout all sessions” dùng cookie phiên, đó là **API quản lý riêng** và phải có xác thực người dùng/CSRF và các policy phù hợp; không nên phơi bày một admin revoke endpoint vô điều kiện cho browser.

## 28. Audit và monitoring revocation

Ghi log có ý nghĩa mà **không giữ raw bearer token**.

Ví dụ audit nội bộ:

```json
{
  "event": "oauth_access_token_revoked",
  "token_ref": "internal-token-913",
  "grant_ref": "internal-grant-610",
  "oauth_client_ref": "storefront-web",
  "actor_type": "authenticated_client",
  "reason_code": "user_logout",
  "state_version": 7,
  "committed_at": "2030-01-01T10:05:00Z",
  "correlation_id": "req-e31a"
}
```

`token_ref` ở đây là ID nội bộ **không phải bearer secret**. Không log `access_token`, `refresh_token`, `client_secret` hoặc header `Authorization`; không đưa raw token làm nhãn Prometheus/APM.

Các chỉ số hữu ích:

- Số yêu cầu revocation theo loại token/client và kết quả xử lý hạ tầng.
- Số lỗi xác thực caller và yêu cầu vượt phạm vi quyền.
- Độ trễ từ **revocation accepted → storage commit**.
- Độ trễ từ **commit → RS cuối cùng từ chối** theo cohort/test có kiểm soát.
- Tỷ lệ introspection `active:false`; không tự gán mọi inactive là revoked.
- Cache TTL/hit-rate/invalidation lag ở AS, RS, gateway.
- Replication lag của revocation và grant/client policy.
- Refresh-token reuse detection và family revocation.
- Các trường hợp cùng token bị chấp nhận sau mốc revoke do cache/stale replica.
- Cảnh báo restore rollback hoặc revocation ledger không liên tục.

Nếu phát hiện `active:true` sau một revocation đã commit theo đường đọc đáng tin, cần coi đó là tín hiệu sự cố quan trọng. Đo bằng **token tham chiếu có quyền kiểm thử** và correlation ID, không bằng cách đưa raw production token vào metric.

## 29. Ví dụ hoàn chỉnh: thu hồi token của một thiết bị

Một hệ thống Orders API có:

```text
Authorization Server:  https://auth.example.com
Resource Server:       https://api.example.com/orders
Client:                storefront-web
Subject:               customer-42
Audience:              Orders API
Access Token T1:       exp=11:00, scope=orders:read
Refresh Family F1:     Gắn với thiết bị laptop
Refresh Family F2:     Gắn với thiết bị điện thoại
```

**Tình huống:** lúc 10:05 người dùng mất laptop và muốn đăng xuất thiết bị đó, nhưng vẫn dùng điện thoại.

### Bước 1 – Người dùng xác thực yêu cầu

Giao diện quản lý phiên phải xác minh người dùng và quyền thao tác trên đúng thiết bị/phiên. Không cho người dùng đoán một `session_id` rồi revoke thiết bị người khác.

### Bước 2 – AS xác định phạm vi

AS tìm grant/refresh family **F1** và access token liên quan theo policy. Không tự thu hồi **F2** nếu chức năng là “logout laptop”.

### Bước 3 – Ghi trạng thái và invalidation

AS commit thay đổi F1/grant/token đủ để token laptop không còn được chấp nhận. Nếu có outbox, phát event invalidation tới AS/RS cache.

### Bước 4 – RS xử lý lại token laptop

Sau khi trạng thái mới tới RS hoặc cache hết TTL, token T1 cho laptop bị xem inactive. Bearer token còn tồn tại ở laptop bị mất **không làm nó hợp lệ lại**.

### Bước 5 – Điện thoại tiếp tục hoạt động

Nếu F2 thuộc grant/session riêng và không nằm trong phạm vi thu hồi, điện thoại có thể tiếp tục dùng token của nó. Đây là lý do cần **mô hình hóa mapping thiết bị–phiên–grant–token** ngay từ đầu.

| Yêu cầu sau hành động | Token | Kỳ vọng |
| --- | --- | --- |
| Laptop gửi T1 đã revoked | T1 | `401 invalid_token` khi RS thấy trạng thái mới |
| Laptop dùng refresh token F1 | R thuộc F1 | AS không cấp token mới |
| Điện thoại đọc Orders bằng T2 đúng audience/scope | T2 thuộc F2 | Có thể thành công nếu còn đủ quyền |
| Người dùng yêu cầu “logout mọi thiết bị” sau đó | F1, F2 và grants tương ứng | Mở rộng phạm vi có chủ đích |
| AS tạm lỗi, RS không có cache hợp lệ | Bất kỳ token nào cần xác minh | Fail closed; không “cho qua tạm” |

## 30. Ma trận kiểm thử revocation

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Revoke access token còn active của đúng client | AS cập nhật inactive theo policy |
| Revoke cùng token hai lần | Idempotent, không hồi sinh token |
| Revoke token không tồn tại | Không làm lộ token tồn tại; response phù hợp RFC 7009 |
| Revoke token đã hết hạn | Không làm token active lại |
| Client cố revoke token của client khác | Không có tác động trái phép, không rò trạng thái |
| Confidential client gửi secret sai | AS từ chối xác thực |
| Public client giả có shared secret cứng | Không xem đó là bằng chứng mạnh |
| Gửi `token_type_hint` sai loại | AS xử lý theo contract, không tin hint là sự thật |
| Loại token không được endpoint hỗ trợ | Lỗi `unsupported_token_type` khi phù hợp |
| Revocation transaction thất bại | Không trả success giả |
| Hai revocation đồng thời | Không có trạng thái mâu thuẫn hoặc token sống lại |
| Refresh token bị revoke | Không thể dùng lại để xin token theo policy |
| Access token bị revoke | Không được chấp nhận sau khi trạng thái mới tới RS |
| Refresh token rotation/reuse | Xử lý family đúng atomic/replay policy |
| Revoke grant khi nhiều access token liên quan | Tất cả token thuộc phạm vi policy trở inactive |
| Token active đúng audience nhưng thiếu scope | RS từ chối quyền, không cần revoke tự động |
| Token revoke nhưng RS có cache active | Đo thời gian còn chấp nhận theo TTL/invalidation |
| Event invalidation bị mất | TTL hữu hạn giới hạn cửa sổ stale |
| AS replica cũ chưa thấy revoke | Hệ thống phát hiện hoặc giới hạn lag |
| Introspection `200 {"active":false}` | RS `401 invalid_token` |
| Introspection HTTP `401` do RS credential sai | Phân loại lỗi xác thực RS–AS, không kết luận token user |
| Introspection timeout, cache đã hết hạn | Fail closed |
| Logout một thiết bị | Token/grant thiết bị khác không bị ảnh hưởng ngoài policy |
| Logout mọi thiết bị | Tất cả phiên/grant mục tiêu bị chặn theo chính sách |
| Restore snapshot trước revocation | Không được hồi sinh revoked token |
| Callback/long-running job đã bắt đầu trước revoke | Hành vi tuân thủ checkpoint authorization đã thiết kế |
| Token bị lộ trong log request revoke | Redaction/incident response phát hiện và xử lý |
| JWT access token được RS kiểm offline | Cơ chế thu hồi bổ sung mới có hiệu lực trước `exp` |
| Phân tích audit của revocation | Không chứa raw credential hoặc metadata trái quyền |

Nên dùng **đồng hồ giả lập**, fixture introspection, transaction concurrency tests và kịch bản nhiều RS/cache/replica. Chỉ kiểm một lệnh SQL update thành công không chứng minh revocation đã có hiệu lực trên toàn hệ thống.

## 31. Checklist thiết kế và triển khai

### Authorization Server

- [ ] Có endpoint revocation theo RFC 7009 hoặc chính sách hỗ trợ tương đương cho các loại token phù hợp.
- [ ] Endpoint dùng HTTPS, kiểm caller và phạm vi quyền thu hồi.
- [ ] `token_type_hint` chỉ là gợi ý lookup, không phải bằng chứng.
- [ ] Response không cho phép dò token có tồn tại/đã bị thu hồi hay chưa.
- [ ] Có quy tắc riêng cho thu hồi access token, refresh token, family và grant.
- [ ] Revocation idempotent, commit atomic và không hồi sinh token.
- [ ] Nguồn trạng thái revocation đủ bền, có audit và giới hạn quyền đọc.
- [ ] Có chính sách bảo vệ khi DB, cache hoặc event bus gặp sự cố.

### Resource Server

- [ ] Xác minh opaque token qua AS đáng tin hoặc cache còn hợp lệ.
- [ ] Kiểm `active`, issuer, audience, `exp`, `nbf`, scope, binding và quyền đối tượng.
- [ ] Cache active TTL hữu hạn, không vượt `exp` và mục tiêu revocation.
- [ ] Cơ chế cache invalidation xử lý mất/nhận trùng event an toàn.
- [ ] Introspection lỗi không làm RS fail open.
- [ ] Không tiết lộ lý do token inactive nhạy cảm cho client tùy ý.
- [ ] Có test token revoked ở nhiều RS/region và endpoint nghiệp vụ.

### Client/BFF và sản phẩm

- [ ] Logout chỉ xóa local session khi policy không yêu cầu revoke; nếu cần revoke, phải gọi AS/management API phù hợp.
- [ ] Không log raw access/refresh token trong request revocation.
- [ ] Chỉ lưu token tại nơi cần sử dụng, bảo vệ secret và session cookie.
- [ ] Refresh rotation được đồng bộ khi nhiều backend replicas.
- [ ] Nút logout một thiết bị/mọi thiết bị có phạm vi được mô tả rõ và kiểm quyền.
- [ ] Có đường incident response cho token leak, client credential compromise và mất thiết bị.
- [ ] Có chỉ số từ revocation commit đến RS thực sự từ chối.

## 32. Câu hỏi tự kiểm tra

**1. Token revocation là gì?**

Là hành động chủ động làm credential OAuth không còn được chấp nhận trước khi nó tự hết hạn, theo chính sách AS.

**2. Access token chưa hết hạn có thể bị từ chối không?**

Có. Nó có thể bị revoke, sai audience, thiếu scope, grant bị hủy hoặc vi phạm chính sách khác.

**3. HTTP 200 từ revocation có chứng minh token trước đó đã tồn tại không?**

Không. RFC 7009 thiết kế phản hồi giúp tránh dò trạng thái token.

**4. `token_type_hint` có buộc AS tin token đúng loại đó không?**

Không. Hint chỉ hỗ trợ lookup; AS phải xác minh loại token và quyền của caller.

**5. Revoke access token có bắt buộc revoke luôn refresh token không?**

Không. Theo RFC 7009, AS **MAY** thu hồi refresh token tương ứng khi access token bị revoke; chính sách thực tế cần được công bố.

**6. Revoke refresh token có liên quan tới access token đã cấp không?**

Có thể. RFC 7009 khuyến nghị AS hỗ trợ access-token revocation nên vô hiệu các access token dựa trên cùng grant; cơ chế cụ thể cần triển khai.

**7. Vì sao xóa cookie browser chưa chắc revoke access token?**

Vì cookie phiên và access token/grant ở AS là hai loại trạng thái khác nhau. Browser quên cookie không làm AS tự đổi `revoked_at`.

**8. AS đã commit revoke T, RS vẫn có thể nhận T không?**

Có thể trong khoảng TTL cache/replication lag hoặc đối với request đã được cho phép trước revocation. Cần thiết kế và đo giới hạn đó.

**9. Opaque access token có thu hồi tức thời hơn JWT trong mọi trường hợp không?**

Không. Opaque token thường hỗ trợ kiểm trạng thái tại AS, nhưng cache/replica vẫn tạo trễ. JWT có thể revoke trước `exp` nếu có cơ chế trạng thái bổ sung.

**10. Revocation khác introspection thế nào?**

Revocation **thay đổi hiệu lực**; introspection **hỏi về hiệu lực/metadata** của token. Một lời gọi introspection không tự revoke token.

**11. Vì sao thu hồi cần idempotent?**

Để retry hoặc request lặp lại không hồi sinh token, tạo trạng thái mâu thuẫn hay tiết lộ token tồn tại.

**12. Nếu restore database cũ làm mất revocation, giải pháp an toàn là gì?**

Replay sự kiện revoke từ nguồn tin cậy hoặc vô hiệu cohort/grant bị ảnh hưởng, áp dụng restore gate và fail closed; không mở traffic khi token đã revoke có thể sống lại.

**13. Token active có scope `orders:read` nhưng user không sở hữu đơn hàng, RS có được cho phép không?**

Không. Scope và trạng thái token không thay thế quyền owner/tenant/ACL.

**14. Client secret bị lộ nhưng chỉ revoke một access token có đủ không?**

Không nhất thiết. Attacker có thể xin token mới nếu vẫn có quyền dùng client secret; cần rotate credential và đánh giá grant/token khác.

## 33. Tài liệu tham khảo

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): endpoint, `token`, `token_type_hint`, ngữ nghĩa response và phạm vi tác động.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata và xác minh trạng thái opaque token tại RS.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò AS/RS/client, grant, access/refresh token và client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token, `invalid_token`, `insufficient_scope` và yêu cầu bảo vệ token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): giảm rủi ro access/refresh token, rotation và phát lại.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): claim thời gian `exp` và cách JWT tự mang dữ liệu.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): access token giới hạn theo protected resource/audience.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): xác thực client và giảm nguy cơ sử dụng token bị lộ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained token và rủi ro replay.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): chuyển token có kiểm soát giữa ngữ cảnh/downstream.
- [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): ví dụ cơ chế logout OIDC riêng, không đồng nhất với OAuth token revocation.

> **Ghi nhớ:** **Token revocation là cơ chế chủ động chấm dứt hiệu lực OAuth credential trước khi hết hạn**. RFC 7009 chuẩn hóa cách client được phép yêu cầu AS thu hồi, còn RFC 7662 giúp RS quan sát kết quả qua `active`. Thu hồi access token, refresh token, grant và logout có **phạm vi khác nhau**; phải thiết kế rõ quyền caller, update một chiều, concurrency, cache/replication, fail-closed và backup/restore. Với opaque access token, điều quan trọng nhất không chỉ là **AS đã commit revoke**, mà là **RS thực sự ngừng chấp nhận token trong giới hạn đã cam kết**.
