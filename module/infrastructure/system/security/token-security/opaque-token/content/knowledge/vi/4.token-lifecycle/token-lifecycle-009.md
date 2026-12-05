# Xóa token trong vòng đời opaque access token

## 1. “Xóa token” thực sự có nghĩa gì?

Trong hệ thống OAuth 2.0, **xóa token** có thể chỉ nhiều hành động rất khác nhau. Một ứng dụng có thể xóa chuỗi access token khỏi bộ nhớ; Authorization Server (AS) có thể thu hồi hiệu lực token; cơ sở dữ liệu có thể xóa bản ghi lưu trữ; còn Resource Server (RS) có thể xóa kết quả introspection trong cache. Các hành động này **không tương đương nhau**.

Ví dụ: người dùng đăng xuất khỏi ứng dụng quản lý công việc. Ứng dụng xóa `access_token` đang lưu. Nếu chuỗi token là **bearer token** và kẻ tấn công đã sao chép được trước đó, việc xóa bản sao ở thiết bị người dùng **không làm bản sao của kẻ tấn công hết hiệu lực**. Muốn chặn token đó, hệ thống phải có cơ chế **thu hồi** tại phía xác minh và bảo đảm RS nhận được thay đổi trong thời gian phù hợp.

Với module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, mục tiêu là thiết kế hành động xóa token có ý nghĩa bảo mật trong OAuth 2.0, đặc biệt khi **opaque access token** được RS xác minh bằng **introspection**. Hệ thống phải phối hợp giữa việc xóa/thu hồi, scope, audience, hạn sử dụng, cache và khả năng chịu lỗi.

### Bảng phân biệt các hành động thường bị gọi chung là “xóa”

| Hành động | Nơi xảy ra | Tác động trực tiếp | Có bảo đảm token lập tức vô hiệu ở mọi RS? |
|---|---|---|---|
| **Xóa bản sao token** | Client: bộ nhớ, cookie, kho lưu trữ | Client không còn dùng được bản sao đó | **Không**; các bản sao khác có thể còn tồn tại. |
| **Thu hồi token (revocation)** | AS hoặc kho trạng thái mà AS kiểm soát | AS không còn xem token là hoạt động theo chính sách | **Không tuyệt đối** nếu RS cache kết quả cũ hoặc tự xác minh offline. |
| **Xóa bản ghi token** | Database/Token Store của AS | Loại bỏ bản ghi tham chiếu, nếu kiến trúc dùng reference token | Chỉ khi mọi đường xác minh đều phụ thuộc trạng thái vừa bị xóa và không còn cache cũ. |
| **Vô hiệu hóa cache** | API Gateway/RS/cache dùng chung | Buộc lần kiểm tra mới không dùng kết quả cũ | Không thay trạng thái tại AS; cần phối hợp với revocation. |
| **Xóa định kỳ token hết hạn** | Kho lưu trữ/worker dọn dữ liệu | Giảm dữ liệu tồn đọng và chi phí lưu trữ | Token lẽ ra đã hết hiệu lực trước khi bị xóa vật lý. |
| **Đăng xuất (logout)** | Client hoặc hệ thống phiên đăng nhập | Kết thúc phiên theo phạm vi logout được thiết kế | Không mặc nhiên thu hồi mọi access token, refresh token hay phiên ở nơi khác. |

**Điểm cốt lõi:** “Không còn lưu chuỗi token ở nơi này” khác với “Mọi RS sẽ từ chối token”. Để xác nhận hành động xóa có hiệu lực, phải hỏi: **ai đang giữ token, ai kiểm tra token, quyết định hiệu lực nằm ở đâu và cache cập nhật khi nào?**

## 2. Các thành phần tham gia và quyền sở hữu trạng thái

Trong hệ thống dùng opaque token, các vai trò thường như sau:

- **Client:** nhận access token khi hoàn thành một luồng OAuth (ví dụ Authorization Code + PKCE hoặc Client Credentials), gửi token tới RS, quản lý bản sao đang sử dụng, có thể yêu cầu AS thu hồi token theo quyền được cấp.
- **Authorization Server (AS):** phát token; quản lý hiệu lực, expiration, revocation, ràng buộc client/grant và endpoint introspection; có thể hỗ trợ revocation endpoint theo RFC 7009.
- **Resource Server (RS):** nhận access token, introspect khi cần, kiểm tra `active`, `scope`, `aud`, thời hạn và chính sách nghiệp vụ; có thể cache kết quả introspection.
- **Token Store:** kho dữ liệu của AS phục vụ quản lý trạng thái token. Với **reference opaque token**, giá trị token được ánh xạ tới metadata ở server. Không phải mọi opaque token đều bắt buộc là khóa database.
- **Cache/Message Bus:** cơ chế hỗ trợ giảm tải introspection hoặc truyền sự kiện vô hiệu hóa cache. Nếu dùng bất đồng bộ, độ trễ và lỗi phân phối phải được tính trong thời gian thu hồi cam kết.

Phân biệt **access token** với **refresh token** và **ID token**: access token dành cho RS, refresh token dùng tại AS để xin access token mới, ID token của OpenID Connect dùng cho Client trong ngữ cảnh xác thực. Xóa một loại token không mặc nhiên xóa hoặc vô hiệu hóa loại khác.

## 3. Các trạng thái trong vòng đời token

Token có thể đi qua các trạng thái logic sau:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Đã có hiệu lực theo chính sách
    Active --> Expired: Qua thời hạn
    Active --> Revoked: AS thu hồi
    Issued --> Revoked: Thu hồi trước khi sử dụng
    Expired --> Cleanup: Dọn lưu trữ
    Revoked --> Cleanup: Qua thời hạn lưu dữ liệu cần thiết
    Cleanup --> [*]: Xóa vật lý theo chính sách
```

Sơ đồ diễn tả **trạng thái logic**, không bắt buộc mỗi trạng thái có một cột database hay mọi triển khai phải dùng mô hình giống nhau. Việc token đã đến `Expired` hoặc `Revoked` không nhất thiết đòi xóa ngay bản ghi: hệ thống có thể cần giữ thông tin tối thiểu để chống replay, đồng bộ cache, kiểm toán hoặc tuân thủ chính sách lưu giữ.

**Hết hạn khác thu hồi:**

- **Expiration:** token hết hiệu lực do đến thời điểm đã đặt, thường qua `exp` hoặc TTL nội bộ.
- **Revocation:** AS chủ động làm token không còn được chấp nhận trước thời hạn tự nhiên.
- **Physical deletion:** xóa bytes/bản ghi khỏi nơi lưu trữ; là tác vụ quản trị dữ liệu, chỉ có thể thay thế revocation nếu cơ chế xác minh thật sự gắn với việc tồn tại bản ghi.
- **Cache eviction:** xóa giá trị `active=true` đã cache tại RS; không tự xóa hay thu hồi token ở AS.

## 4. Khi nào cần xóa hoặc thu hồi token?

| Sự kiện | Hành động cần cân nhắc | Phạm vi cần làm rõ |
|---|---|---|
| Người dùng đăng xuất khỏi một thiết bị | Xóa token và phiên tại Client; yêu cầu thu hồi token/refresh token được gắn với phiên nếu chính sách yêu cầu. | Chỉ phiên hiện tại hay mọi thiết bị? |
| Người dùng chọn “đăng xuất khỏi mọi thiết bị” | Thu hồi toàn bộ grant/refresh token hoặc các phiên thuộc người dùng theo khả năng AS; làm cũ các access token liên quan hết hiệu lực. | Các Client, tenant và phiên nào bị ảnh hưởng? |
| Thiết bị mất hoặc nghi lộ token | Thu hồi token/phiên bị ảnh hưởng, hạn chế truy cập, có thể buộc xác thực lại. | Phát hiện và chặn trong thời gian tối đa bao lâu? |
| Quản trị viên gỡ quyền tài khoản | Thu hồi access token hoặc kiểm tra quyền động; khóa grant nếu thích hợp. | Thay đổi quyền có cần hiệu lực tức thì không? |
| Client bị vô hiệu hóa hoặc credential lộ | Thu hồi các token và grant liên quan, thay credential, ngăn cấp token mới. | Những access token đã cấp còn sống bao lâu? |
| Access token hết hạn bình thường | AS/RS từ chối token hết hạn; xóa bản ghi theo lịch cleanup. | Thời gian giữ metadata phục vụ kiểm toán? |
| Refresh token được rotation | Token cũ bị vô hiệu theo chính sách và token mới được lưu bảo mật. | Phát hiện sử dụng lại refresh token cũ và xử lý token family ra sao? |

Với **Client Credentials**, token đại diện quyền của chính ứng dụng/dịch vụ, không nhất thiết có người dùng cuối. Thu hồi khi service bị vô hiệu hóa phải dựa vào `client_id`/grant và chính sách AS, tránh suy luận rằng mọi `sub` là người dùng.

## 5. Xóa ở Client: việc bắt buộc nhưng chưa đủ

Tại Client, token có thể tồn tại trong RAM, session storage, browser storage, cookie, mobile secure storage hoặc cơ sở dữ liệu của backend. Mỗi nơi cần cách dọn tương ứng. Client phải tránh sao chép token vào nhiều vị trí không kiểm soát.

### 5.1. Ứng dụng web

Nếu ứng dụng giữ token trong bộ nhớ của tab, có thể xóa tham chiếu khi logout và làm mới trạng thái UI. Nếu dùng backend/session cookie với cờ `HttpOnly`, phía server cần hủy phiên tương ứng, còn response xóa cookie phía trình duyệt:

```http
HTTP/1.1 200 OK
Set-Cookie: session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Để xóa đúng cookie, các thuộc tính nhận diện như **name, path, domain** phải khớp với cookie cần xóa theo quy tắc cookie. `Secure`, `HttpOnly` và `SameSite` là biện pháp bảo vệ phù hợp ngữ cảnh, không phải phép xóa token từ AS. Khi cookie chỉ chứa **session ID**, xóa cookie còn phải đi kèm vô hiệu hóa **session server-side** nếu cần.

Không giả định việc gọi `localStorage.removeItem("access_token")` đủ để logout an toàn: token có thể nằm ở tab khác, cache ứng dụng, log, memory dump hoặc đã bị sao chép. Lưu token lâu dài trong JavaScript-accessible storage tăng hậu quả khi có XSS; thiết kế Backend-for-Frontend (BFF) hoặc session an toàn có thể giảm việc token bị lộ trong trình duyệt.

### 5.2. Ứng dụng mobile/desktop và backend

- **Mobile/desktop:** xóa token khỏi kho được bảo vệ mà ứng dụng sử dụng, xóa tham chiếu trong RAM khi có thể, hủy các task/background job không nên tiếp tục gửi token cũ; ứng dụng phải chấp nhận rằng không thể bảo đảm xóa tức thì mọi bản sao vật lý ở bộ nhớ/backup.
- **Backend:** xóa token lưu trong session, credential store hoặc token cache của dịch vụ; không để token đã logout được lấy lại từ queue, retry cache hoặc bản ghi log.
- **Refresh token:** cần bảo vệ và xử lý riêng, vì nếu vẫn còn hiệu lực thì Client có thể dùng nó để xin access token mới sau khi đã xóa access token cũ.

**Trình tự nên dùng khi logout:** dừng phát request mới dùng token → yêu cầu AS thu hồi theo phạm vi chính sách → vô hiệu phiên backend nếu có → xóa token/session ở Client → cập nhật UI. Nếu lệnh revocation lỗi mạng, Client vẫn nên xóa bản sao cục bộ và ghi nhận rằng **chưa xác nhận thu hồi phía AS**, theo chính sách retry/recovery đã thiết kế. Không hiển thị “đã thu hồi trên mọi thiết bị” khi chưa có bằng chứng.

## 6. Thu hồi qua OAuth 2.0 Token Revocation Endpoint

RFC 7009 quy định một **token revocation endpoint** để Client yêu cầu AS làm một token không còn được chấp nhận. Đây là cơ chế chuẩn cần phân biệt với “xóa token khỏi Client”.

Ví dụ endpoint giả định:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials-hop-le>
Content-Type: application/x-www-form-urlencoded

token=opq_A12_example&token_type_hint=access_token
```

Đây là yêu cầu minh họa của **confidential client** dùng xác thực HTTP Basic. Public client phải theo đúng chính sách xác thực/định danh của AS và không nhúng client secret vào frontend. Luôn gửi qua HTTPS. Giá trị `token_type_hint` chỉ là **gợi ý**, không phải bằng chứng về loại token.

Khi xử lý thành công, AS thường trả:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Theo RFC 7009, AS cũng trả **HTTP 200** khi giá trị token không hợp lệ/không tồn tại theo cách xử lý thông thường, để không tạo kênh dò xem token có tồn tại. Vì vậy **HTTP 200 xác nhận yêu cầu đã được endpoint xử lý, không phải bằng chứng rằng token chắc chắn từng tồn tại hoặc mọi RS đã thấy thay đổi**.

### 6.1. Revocation có tác động tới token nào?

| Token gửi để thu hồi | Kết quả kỳ vọng | Điều cần kiểm tra ở AS |
|---|---|---|
| **Access token** | Token đó bị vô hiệu hóa nếu AS hỗ trợ revocation cho loại token này. | Có thu hồi refresh token tương ứng hoặc cả grant không? Không tự suy đoán. |
| **Refresh token** | Refresh token bị vô hiệu; RFC 7009 khuyến nghị AS cũng làm mất hiệu lực access token liên quan cùng authorization grant khi hỗ trợ cơ chế đó. | Có truy hồi access token liên quan và chặn cấp mới từ grant không? |
| **Token không biết/đã thu hồi** | Xử lý idempotent và trả phản hồi phù hợp, thường `200`. | Không tiết lộ sự tồn tại của token qua response. |

RFC 7009 cho phép endpoint trả lỗi chuẩn, chẳng hạn `unsupported_token_type` khi AS không hỗ trợ thu hồi loại token được yêu cầu. Client phải đọc tài liệu AS và không coi mọi lỗi HTTP đều có cùng ý nghĩa.

### 6.2. Revocation không thay thế kiểm tra authorization

Dù token vẫn `active=true`, RS chỉ chấp nhận request nếu thỏa:

1. Token đến từ AS tin cậy theo cách xác minh đã cấu hình.
2. Token được cấp cho đúng **audience** của API.
3. Token có **scope** và quyền nghiệp vụ cần thiết.
4. Token chưa hết hạn, chưa bị thu hồi theo trạng thái đủ tin cậy.

Ví dụ `scope=tasks:read` không cấp quyền gọi `POST /tasks` yêu cầu `tasks:write`; `aud=https://billing.example.com` không cho phép gọi API công việc chỉ vì token chưa bị thu hồi.

## 7. Xóa token ở Authorization Server: làm gì với reference token?

Một cách triển khai opaque access token phổ biến là **reference token**: AS tạo chuỗi ngẫu nhiên khó đoán, lưu metadata gắn với định danh/token digest và dùng thông tin này để trả introspection.

Ví dụ cấu trúc logic (không yêu cầu khớp với bất kỳ database cụ thể):

| Thuộc tính nội bộ | Ví dụ | Mục đích |
|---|---|---|
| `token_digest` | Giá trị băm có khóa của token | Tra cứu mà không cần lưu nguyên token thô ở dạng dễ đọc, nếu thiết kế hỗ trợ. |
| `client_id` | `tasks-web` | Liên hệ token với Client. |
| `subject_id` | `user-42` | Chủ thể được cấp quyền, khi phù hợp grant. |
| `audience` | `https://tasks-api.example.com` | Giới hạn tài nguyên đích. |
| `scope` | `tasks:read` | Các quyền đã cấp. |
| `expires_at` | Unix timestamp hoặc thời gian UTC | Chặn hết hạn và phục vụ cleanup. |
| `revoked_at` | Timestamp hoặc `null` | Thể hiện trạng thái bị thu hồi. |
| `grant_id` | Định danh grant/family | Hỗ trợ thu hồi nhóm token theo chính sách. |

**Xóa vật lý ngay** bản ghi reference token thường khiến lần introspection mới trả `active=false` vì không tìm thấy bản ghi. Nhưng nó cũng có thể làm mất khả năng xác định token nào thuộc grant nào, phục vụ kiểm toán hoặc hỗ trợ thu hồi cả nhóm. Do đó nhiều hệ thống dùng **thu hồi logic trước, cleanup vật lý sau**.

### 7.1. Thu hồi logic (soft revoke) và tombstone

Thay vì xóa bản ghi ngay, AS có thể cập nhật `revoked_at` hoặc trạng thái `REVOKED`. Token sau đó không được xem là hoạt động trong mọi lần introspection mới.

Một **tombstone** là bản ghi tối thiểu cho biết định danh/token digest đã bị vô hiệu hóa; hữu ích khi cần chống tái sử dụng, đồng bộ cụm máy hoặc giữ bằng chứng thu hồi mà không giữ mọi metadata nhạy cảm. Hình thức lưu, thời hạn giữ và quyền truy cập phụ thuộc yêu cầu hệ thống.

### 7.2. Tránh lưu token thô không cần thiết

Opaque token phải có entropy đủ cao và sinh bằng nguồn ngẫu nhiên bảo mật. Nếu mô hình tra cứu cho phép, AS có thể lưu **HMAC/digest có khóa** của token thay vì token thô, rồi tính digest khi introspect để tìm bản ghi. Cách này làm giảm rủi ro khi đọc nhầm database, nhưng **không thay thế** mã hóa đường truyền, giới hạn quyền DB, quản lý khóa, bảo vệ log hoặc entropy của token.

Phải thiết kế rotation của khóa HMAC và xử lý song song token còn hạn, nếu có. Không cắt ngắn digest tùy tiện đến mức dễ va chạm; không in token/digest nhạy cảm tùy ý vào telemetry.

### 7.3. Pseudocode minh họa revocation

```text
function revokeToken(token, authenticatedClient):
    validateClientAndRevocationAuthorization(authenticatedClient)
    record = findTokenBySecureDigest(token)

    if record does not exist:
        return 200  // Không tiết lộ token có tồn tại hay không

    if not clientMayRevoke(authenticatedClient, record):
        followAuthorizationServerPolicyWithoutDisclosingTokenExistence()

    transaction:
        markTokenRevoked(record.id, now)
        revokeRelatedTokensIfPolicyRequires(record.grantId)
        enqueueCacheInvalidationEvent(record.id, record.grantId)

    return 200
```

Pseudocode diễn tả mục tiêu; implementation cần transaction/outbox phù hợp để tránh trạng thái “AS đã commit revoked nhưng sự kiện invalidation bị mất”. Các thông tin trạng thái nhạy cảm cần bảo vệ. **Không** dùng callback trong Client làm nơi duy nhất quyết định token có hiệu lực hay không.

## 8. Resource Server biết token đã bị xóa/thu hồi như thế nào?

Với opaque token, RS thường gọi **introspection endpoint** của AS (RFC 7662). Request chứa token cần kiểm tra; RS phải tự xác thực với endpoint nếu AS yêu cầu và dùng HTTPS.

Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_A12_example&token_type_hint=access_token
```

Trước revocation, AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Sau revocation được AS ghi nhận, ở lần introspection mới AS thường trả:

```json
{
  "active": false
}
```

AS có thể không tiết lộ lý do trả `active=false`; RS không nên hiển thị thông tin suy đoán như “tài khoản đã bị xóa” hoặc “token thuộc người dùng X”. Các metadata ngoài `active` tùy vào AS và chính sách, không phải tất cả đều bắt buộc.

### 8.1. Cache có thể giữ trạng thái cũ

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Đăng xuất
    C->>AS: POST /oauth2/revoke
    AS->>AS: Ghi token đã thu hồi
    AS-->>C: HTTP 200
    C->>C: Xóa bản sao token và phiên
    Note over RS: Có thể vẫn cache active=true
    RS->>AS: Introspection khi cache hết hạn/bị vô hiệu
    AS-->>RS: active=false
    RS->>RS: Từ chối token
```

Nếu RS cache `active=true` trong hai phút, một token bị thu hồi lúc 10:00 vẫn có thể được RS chấp nhận ở các request còn dùng bản cache đến khoảng 10:02. **Đây là cửa sổ thu hồi có độ trễ**, phải được xem là một phần yêu cầu bảo mật chứ không phải chi tiết hiệu năng vô hại.

**Ví dụ công thức chọn thời gian cache khi AS có `exp` hợp lệ:**

```text
positive_cache_ttl = max(0, min(policy_max_ttl, exp - now))
```

Công thức chỉ là giới hạn trên cho cache `active=true`, chưa tính độ trễ sự kiện hay vấn đề đồng bộ đồng hồ. Nếu chính sách đòi phản ánh thu hồi trong tối đa 10 giây, không được cache 60 giây rồi cam kết thu hồi trong 10 giây chỉ vì AS đã cập nhật `revoked_at`. Hệ thống có thể cần TTL ngắn hơn và/hoặc invalidation đáng tin cậy.

### 8.2. Chủ động vô hiệu hóa cache

Có thể phát sự kiện nội bộ sau khi AS commit revocation để các RS xóa entry cache tương ứng. Đây là **cơ chế bổ sung**, cần xử lý:

- Giao sự kiện lặp: thao tác xóa cache phải idempotent.
- Sự kiện đến chậm, mất hoặc RS offline: cần retry/outbox/durable delivery theo mức cam kết và TTL chặn lỗi.
- Sự kiện đến trước khi một lần introspection cũ ghi lại `active=true`: cần version/epoch, generation hoặc chiến lược chống race để dữ liệu cũ không xuất hiện lại.
- Cache phân tán nhiều node/region: cần xác định phạm vi vô hiệu và đo thời gian hội tụ.
- Token cache key: dùng digest/định danh đã thiết kế an toàn, tránh phát nguyên bearer token lên message bus hoặc vào log.

**Không dùng invalidation như bằng chứng duy nhất của revocation:** trạng thái tại AS phải là nguồn quyết định, còn RS có TTL/vòng kiểm tra để phục hồi nếu sự kiện bị bỏ lỡ.

### 8.3. Lỗi introspection không phải token không hợp lệ

Ba tình huống cần phân biệt ở RS:

| Phản hồi AS | Diễn giải | Hành vi phù hợp |
|---|---|---|
| `active=true` và metadata đủ | AS xác nhận trạng thái hoạt động tại thời điểm kiểm tra. | Tiếp tục kiểm tra issuer/audience/scope/thời hạn và quyền trên tài nguyên. |
| `active=false` | Token không được chấp nhận theo đánh giá AS. | Từ chối token, thường `401` với Bearer challenge phù hợp. |
| Timeout, TLS lỗi, `5xx`, lỗi xác thực RS tại AS | **Chưa xác minh được** do lỗi hạ tầng/cấu hình. | Fail closed; dùng cache còn hợp lệ **nếu chính sách cho phép**, nếu không trả lỗi dịch vụ thích hợp (ví dụ `503`). |

Không chuyển timeout thành `active=true` để tăng availability. Cũng không nên ghi timeout là “token đã thu hồi”: cách này che giấu sự cố AS và làm sai telemetry.

## 9. Xóa token có khác biệt gì giữa opaque và JWT?

Với **opaque reference token**, AS có thể thu hồi hoặc xóa bản ghi trạng thái để lần introspection mới đánh giá không hoạt động. Với **JWT access token được RS kiểm tra offline**, xóa một bản ghi ở AS **không thay đổi chữ ký và `exp` của JWT đã phát**.

| Yêu cầu | Opaque + introspection | JWT xác minh cục bộ |
|---|---|---|
| Thu hồi một token đang sống | AS cập nhật trạng thái; lần introspection mới có thể trả `active=false`. | Cần denylist, kiểm tra trạng thái online, version/epoch hoặc chờ JWT hết hạn theo chính sách. |
| Xóa token ở Client | Chỉ xóa bản sao Client. | Cũng chỉ xóa bản sao Client. |
| Xóa bản ghi khỏi AS | Có thể làm reference token không thể introspect như active nếu thiết kế phụ thuộc token store. | Thường **không** đủ làm RS từ chối JWT đã ký còn hạn. |
| Tác động cache | Kết quả introspection cache có thể làm trễ thu hồi. | Cache JWKS phục vụ kiểm chữ ký; thay đổi trạng thái token cần cơ chế riêng nếu muốn thu hồi sớm. |
| Khả năng chịu lỗi | RS phụ thuộc introspection hoặc cache hợp lệ. | Có thể xác minh offline bằng khóa đã biết, nhưng khó áp dụng thu hồi tức thời nếu không có trạng thái bổ sung. |

Một JWT có claim `jti` chỉ cung cấp định danh token khi được phát hành phù hợp; `jti` **không tự trở thành denylist**. RS phải được cấu hình kiểm tra một nguồn tin cậy có chứa token bị thu hồi, và chính sách cập nhật/caching của nguồn này phải đáp ứng yêu cầu.

Nếu hệ thống chuyển opaque ↔ JWT, cần duy trì cách từ chối token bị thu hồi ở **cả hai nhánh xác minh** trong thời gian token cũ còn hạn. Không được coi việc thay định dạng cấp phát là “xóa sạch” các token đã phát.

## 10. Xóa access token có xóa refresh token không?

Không thể trả lời “luôn có” hoặc “luôn không”: quan hệ giữa access token, refresh token và authorization grant phụ thuộc vào **chính sách và khả năng AS**.

Ví dụ người dùng có một refresh token còn hoạt động:

1. Client xóa access token hiện tại.
2. Refresh token vẫn tồn tại tại Client hoặc đã bị lộ.
3. Client/người giữ refresh token có thể xin access token mới nếu AS vẫn chấp nhận refresh token.
4. RS lại nhận được access token mới hợp lệ.

Do đó với nghiệp vụ “đăng xuất” hoặc “thu hồi phiên”, thường phải xác định **có cần thu hồi refresh token hoặc cả grant không**, ngoài việc thu hồi access token.

### Các phạm vi thu hồi thường gặp

- **Một access token:** vô hiệu hóa chính token đó.
- **Một refresh token:** không cho sử dụng refresh token đó tiếp; AS có thể xử lý các access token liên quan theo chính sách.
- **Một phiên/authorization grant:** vô hiệu hóa những token/grant liên quan đến một lần cấp quyền.
- **Mọi phiên của người dùng:** một thao tác quản trị rộng hơn, chỉ thực hiện khi AS hỗ trợ truy tìm và thu hồi đúng phạm vi; cần bảo vệ endpoint quản trị nghiêm ngặt.
- **Toàn bộ Client:** khi client bị khóa/lộ credential, ngăn cấp token mới và xử lý token/grant đã cấp theo chính sách sự cố.

**Refresh token rotation** có thêm một điểm cần chú ý: AS cấp refresh token mới và làm token cũ không còn dùng được theo chính sách. Việc phát hiện reuse token cũ có thể dẫn đến thu hồi cả token family để giảm tác hại của token bị đánh cắp. Chính sách phải được định nghĩa và kiểm tra thực tế; không tự giả định mọi AS đều có token family hoặc reuse detection.

## 11. Xóa định kỳ bản ghi token đã hết hạn

Với reference token có trạng thái lưu ở server, kho dữ liệu có thể tăng nhanh. Cần **cleanup job** để loại bỏ các bản ghi không còn cần thiết.

### 11.1. Trình tự dọn dữ liệu an toàn

1. Xác định rõ điều kiện đã hết hiệu lực hoặc đã thu hồi và đã qua **thời gian giữ lại** theo chính sách.
2. Không xóa record trước khi các liên kết grant/refresh token và cơ chế chống replay vẫn cần nó được xử lý.
3. Xóa theo batch nhỏ, giới hạn tải database, chạy lặp idempotent.
4. Ghi chỉ số số bản ghi được xóa và lỗi job, **không ghi raw token**.
5. Xử lý replication, backup, event log và data retention riêng; không tuyên bố dữ liệu biến mất khỏi mọi bản sao ngay khi row trong database chính được xóa.

Ví dụ SQL **minh họa** cho một schema giả định:

```sql
DELETE FROM oauth_access_tokens
WHERE expires_at < :cleanup_cutoff
  AND eligible_for_physical_deletion = TRUE;
```

`:cleanup_cutoff` cần được tính từ expiration, yêu cầu giữ lại và điều kiện an toàn đã phê duyệt. SQL này **không** phải khuyến nghị xóa mọi record hết hạn tức thì trên production. Với bảng lớn, nên có paging/batch, index phù hợp và tránh transaction kéo dài.

### 11.2. Vòng đời của audit log và backup

Khi một token bị thu hồi, có thể cần chứng minh “ai yêu cầu, qua Client nào, lúc nào, thành công hay thất bại” phục vụ vận hành. Audit nên lưu **metadata tối thiểu**, không lưu token thô hay bí mật. Thời hạn giữ audit có thể khác thời hạn giữ token store.

Backup/replica có thể còn dữ liệu theo chu kỳ sao lưu. Cần chính sách lưu giữ và xóa theo vòng đời backup, đồng thời đảm bảo **phục hồi backup không khiến token bị thu hồi trở nên hoạt động lại**. Khi restore, AS cần khôi phục trạng thái revocation/denylist và kiểm tra consistency trước khi phục vụ token.

## 12. Thiết kế API xóa token cho ứng dụng

Trong API nghiệp vụ có nút “Đăng xuất”, backend có thể cung cấp endpoint như `POST /session/logout`. Đây là **API ứng dụng**, không phải một endpoint OAuth chuẩn bắt buộc.

Một thiết kế hợp lý:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant B as Backend/BFF
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Chọn Đăng xuất
    C->>B: POST /session/logout
    B->>AS: POST /oauth2/revoke (token/grant phù hợp)
    AS->>AS: Vô hiệu hóa token theo chính sách
    AS-->>B: Kết quả revocation
    B->>B: Hủy session và xóa token lưu cục bộ
    B-->>C: Phản hồi xóa session cookie
    C->>C: Xóa trạng thái phiên ở UI
    Note over RS: Cache có thể trễ đến TTL/invalidation
    RS->>AS: Introspection sau khi cache được cập nhật
    AS-->>RS: active=false
```

Các bước revocation và hủy phiên có thể cần cơ chế xử lý lỗi/khôi phục phù hợp; không giả định một transaction xuyên qua Client, BFF và AS. Nếu giao diện thông báo “đã đăng xuất”, cần xác định rõ nghĩa là **Client không còn phiên đang hoạt động** hay **mọi token/thiết bị đã được thu hồi**, và chỉ tuyên bố mức đã có bằng chứng.

### 12.1. Cần truyền token thô ở đâu?

- Client có thể gửi yêu cầu revocation trực tiếp tới AS nếu được cấu hình và cho phép; với BFF, backend có thể giữ token server-side và gọi AS mà trình duyệt không cần đọc token.
- Không đặt token trong URL query parameter, analytics event hoặc hệ thống log.
- Dùng TLS và cơ chế xác thực/ủy quyền phù hợp cho revocation endpoint; không xây endpoint “xóa token bất kỳ” chỉ cần biết chuỗi token mà không có chính sách xác thực client.

### 12.2. Chống lạm dụng endpoint logout/revocation

Hành động thu hồi có tác động tới trải nghiệm người dùng và có thể bị lợi dụng để gây gián đoạn. Cần xác thực/ủy quyền, kiểm tra phạm vi token có thể thu hồi, rate limiting và bảo vệ CSRF nếu endpoint dùng cookie/session trình duyệt. Tránh phản hồi tiết lộ token có tồn tại hoặc thuộc người dùng nào.

## 13. Những tình huống nhất quán phân tán phải tính đến

### 13.1. Request đang chạy đúng lúc revoke

Tại 10:00:00, RS đã kiểm tra token là hợp lệ và đang xử lý một giao dịch. Tại 10:00:01, AS thu hồi token. Giao dịch ở RS có tự dừng không?

**Không mặc nhiên.** Revocation tác động đến các quyết định xác minh tiếp theo; nó không tự hủy một request đã được cho phép trước đó. Với thao tác nhạy cảm kéo dài, hệ thống có thể cần kiểm tra quyền gần thời điểm **commit** hoặc dùng cơ chế kiểm soát transaction nghiệp vụ khác.

### 13.2. Xóa rồi request introspection cũ ghi lại cache

Một RS nhận `active=true` từ introspection trước lúc revoke nhưng response đến sau sự kiện invalidation. Nếu RS cache dữ liệu này không có cơ chế chống race, token có thể tiếp tục được chấp nhận. Giải pháp có thể gồm version/epoch, kiểm tra generation của cache hoặc hạn chế cache TTL ngắn; lựa chọn tùy hệ thống.

### 13.3. Tái phát hành token sau khi xóa grant

Nếu chỉ xóa một access token nhưng để Client còn refresh token/grant hợp lệ, hệ thống có thể tiếp tục phát access token mới. Muốn kết thúc quyền truy cập dài hạn, phải thu hồi đúng **grant/refresh token/client session** và không để một luồng refresh đang chạy cấp lại token không phù hợp.

### 13.4. Nhiều region và partition mạng

Mỗi region có thể có cache hoặc replica token store riêng. Nếu AS ghi revocation ở một region nhưng replica chậm đồng bộ, introspection tới region khác có thể vẫn trả kết quả cũ. Cần xác định nguồn sự thật, mức nhất quán và chiến lược đọc/truyền trạng thái phù hợp với cam kết thu hồi. Đây là bài toán **thiết kế hệ phân tán**, không giải quyết chỉ bằng cách đổi tên trạng thái thành `DELETED`.

## 14. Chọn chính sách TTL và khả năng chịu lỗi

Giả sử sản phẩm cam kết token bị thu hồi sẽ không được RS chấp nhận sau tối đa **30 giây** kể từ khi AS xác nhận revocation. Khi dùng cache introspection, TTL cache, độ trễ đồng bộ và các request đang xử lý đều ảnh hưởng tới việc đo cam kết này.

Một cách mô hình hóa đơn giản:

```text
revocation_visibility_delay
    ≈ max(remaining_positive_cache_ttl, propagation_delay)
      + processing_and_clock_uncertainty
```

Công thức chỉ dùng để **lập ngân sách độ trễ**; không phải đảm bảo toán học cho mọi topology, đặc biệt khi có race hay mất sự kiện. Cần kiểm thử ở mức hệ thống.

Ví dụ:

| Tình huống | Thiết lập | Kết luận |
|---|---|---|
| Cache tối đa 5 giây, AS/RS đồng bộ tốt | Thu hồi được phát hiện sau cache miss gần nhất | Có cơ sở đạt mục tiêu 30 giây, nhưng vẫn phải test sự cố/race. |
| Cache 2 phút, không có invalidation | AS thu hồi ngay nhưng RS còn `active=true` | **Không đạt** mục tiêu 30 giây. |
| Cache 2 phút, có sự kiện invalidation | Bình thường có thể nhanh | Phải tính trường hợp sự kiện mất và TTL dự phòng 2 phút. |
| JWT offline sống 15 phút, không denylist | AS ghi revoke nhưng RS chỉ kiểm chữ ký và hạn | Không đạt mục tiêu 30 giây. |

**Khi AS không khả dụng:** nếu RS không có cache còn hợp lệ theo chính sách, RS phải **fail closed** với tài nguyên được bảo vệ. Trả lỗi dịch vụ tạm thời (ví dụ `503`) có thể phù hợp hơn việc tạo ra một `401 invalid_token` sai nghĩa từ timeout. Retry phải có giới hạn để không làm AS quá tải thêm.

## 15. Quy tắc trạng thái và mã HTTP

Ba nhóm mã thường cần hiểu:

| Mã/điều kiện | Khi nào dùng | Chú ý |
|---|---|---|
| **`200` tại revocation endpoint** | AS xử lý yêu cầu revocation thành công, kể cả khi token không tồn tại theo RFC 7009. | Không chứng minh token đã bị thu hồi ở mọi RS tức thì. |
| **`401 Unauthorized` tại RS** | Thiếu access token hoặc token không được chấp nhận sau xác minh; thường có Bearer challenge phù hợp. | Không phơi bày lý do nội bộ nhạy cảm. |
| **`403 Forbidden` tại RS** | Token hợp lệ nhưng thiếu scope/quyền nghiệp vụ. | Ví dụ thiếu `tasks:write` để sửa task. |
| **`503 Service Unavailable` tại RS** | Tạm thời không xác minh được do AS/introspection lỗi và không có cache hợp lệ. | Không đồng nghĩa token bị xóa hay bị thu hồi. |

Ví dụ phản hồi Bearer khi token đã bị thu hồi và không còn hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Nội dung thông báo cho Client nên đủ rõ để Client xin lại token hoặc yêu cầu đăng nhập, nhưng tránh tiết lộ token tồn tại, thông tin người dùng hay chính sách thu hồi nội bộ.

## 16. Cách kiểm thử hành động xóa token

Chỉ nhìn màn hình “Đã đăng xuất” là chưa đủ. Cần kiểm tra **kết quả xác minh tại RS** và thời gian hội tụ.

| Kiểm thử | Các bước chính | Kết quả mong đợi |
|---|---|---|
| Xóa Client cục bộ | Client xóa access token nhưng AS chưa revoke; introspect bản sao đã giữ trong test. | Chứng minh sự khác nhau giữa xóa bản sao và revocation; không coi bản sao đã bị vô hiệu. |
| Revocation hợp lệ | Phát token test, gọi revoke, introspect token sau revocation. | AS trả `active=false` ở lần kiểm tra mới theo chính sách. |
| Revocation lặp | Gửi cùng yêu cầu revoke nhiều lần. | Hành vi idempotent, không rò thông tin token tồn tại. |
| Revocation token không biết | Gửi giá trị token không tồn tại. | Theo RFC 7009, thông thường vẫn `200`. |
| Client không được phép thu hồi token người khác | Gửi token của client/grant khác. | AS thực thi authorization phù hợp; không lộ metadata. |
| Token cũ đã cache `active=true` | Gọi API trước/sau revoke trong thời gian cache. | Độ trễ từ revoke đến từ chối nằm trong SLO đã cam kết. |
| Event invalidation bị mất | Mô phỏng RS không nhận sự kiện. | TTL giới hạn rủi ro; eventual recheck không chấp nhận vô thời hạn. |
| Introspection lỗi | Timeout/`5xx`/mất TLS với token chưa cache. | Fail closed, không cho request đi qua. |
| Refresh sau logout | Client thử dùng refresh token liên quan sau thu hồi grant. | Không cấp token mới nếu chính sách logout yêu cầu hủy grant/refresh. |
| Race introspection–revoke | Response introspection cũ về sau sự kiện invalidate. | Không giữ trạng thái `active=true` vượt cửa sổ chính sách. |
| Multi-device | Logout một thiết bị, rồi “logout mọi thiết bị”. | Phạm vi thu hồi đúng theo chức năng công bố. |
| Cleanup | Chạy job trên token đã hết hạn, có bản ghi cần giữ và backup/replica. | Chỉ dọn đúng đối tượng đủ điều kiện; không phục hồi token đã revoke thành active. |

Đặc biệt kiểm tra **sai audience/scope** trong quá trình thu hồi: token `active=true` nhưng `aud` dành cho API khác vẫn phải bị từ chối, và token thiếu `tasks:write` vẫn không được phép sửa task. Bài test này xác nhận luồng xóa/thu hồi không vô tình làm lỏng phân quyền.

## 17. Quan sát vận hành và dấu hiệu lỗi

Những chỉ số hữu ích:

- Số lần revocation theo loại token/Client, tỷ lệ thành công, lỗi xác thực client và lỗi dịch vụ.
- Độ trễ từ thời điểm AS xác nhận revocation tới khi RS từ chối token test, báo cáo p50/p95/p99.
- Tỷ lệ introspection `active=true`/`active=false`, timeout, 5xx, cache hit/miss và TTL thực tế.
- Số sự kiện invalidation gửi/nhận/retry, độ trễ đồng bộ, số cache entry cũ tồn tại.
- Số refresh token bị reuse sau khi thu hồi/rotation, theo policy chống lộ thông tin.
- Tuổi và số lượng bản ghi token đã hết hạn, tiến độ cleanup và lỗi restore/backup liên quan.

Log nên ghi **request ID, thời điểm, loại hành động, Client ID theo chính sách, kết quả đã chuẩn hóa**; tránh raw token, refresh token, Authorization header, client secret và các claims nhạy cảm. Nếu cần ID liên kết nội bộ, dùng định danh/tập băm có khóa với phạm vi truy cập được kiểm soát, không xuất token ra hệ thống quan sát bên thứ ba một cách tùy tiện.

Một yêu cầu logout có thể trải qua nhiều dịch vụ. Cần trace đủ để phân biệt: đã xóa phiên Client, AS đã đánh dấu revoke, cache RS đã invalidated hay chưa, và có lỗi phân phối nào đang chờ xử lý. Không gộp mọi tình trạng này thành một cờ “delete successful” thiếu định nghĩa.

## 18. Ví dụ thiết kế hoàn chỉnh: xóa opaque token của ứng dụng công việc

**Bối cảnh minh họa:**

- AS: `https://auth.example.com`.
- RS: `https://tasks-api.example.com`.
- Client: `tasks-web`.
- Access token: chuỗi opaque bearer token, scope `tasks:read tasks:write`, audience `https://tasks-api.example.com`.
- RS dùng introspection và cache `active=true` tối đa 10 giây.
- Chính sách sản phẩm: logout ở thiết bị hiện tại ngăn Client dùng phiên đó; token access/refresh của phiên được thu hồi, và RS phải phát hiện trong thời gian được cam kết riêng.

**Khi người dùng chọn “Đăng xuất”:**

1. Client ngừng gửi request sử dụng token và gọi backend logout qua kênh đã xác thực.
2. Backend yêu cầu AS thu hồi **refresh token/grant của phiên hiện tại** và access token liên quan theo chính sách được hỗ trợ, với credential/ủy quyền thích hợp.
3. AS cập nhật trạng thái revocation trong token store; nếu có invalidation event, công bố sự kiện sau commit theo cơ chế đáng tin cậy.
4. Backend vô hiệu hóa session server-side, xóa token cục bộ, trả cookie hết hạn cho trình duyệt.
5. RS không chấp nhận token sau khi cache hết hạn hoặc bị invalidated và lần introspection mới trả `active=false`.
6. Hệ thống ghi nhận độ trễ thu hồi, phát cảnh báo nếu vượt mục tiêu; nếu revocation lỗi, cần trạng thái rõ ràng để retry/điều tra thay vì tuyên bố thu hồi toàn bộ.

**Hai trường hợp không nên bỏ qua:**

- Nếu người dùng chỉ xóa cookie mà chưa thu hồi refresh token, Client hoặc người giữ bản sao refresh token còn hợp lệ có thể xin access token mới.
- Nếu AS đã thu hồi token nhưng RS cache `active=true` 10 giây, vẫn tồn tại **cửa sổ trễ tối đa theo thiết kế**, chưa kể lỗi phân phối hay request đang xử lý. Không được tuyên bố “xóa token có hiệu lực tức thì” nếu chưa có cơ chế đáp ứng thực tế.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Xóa token trong localStorage là xong.” | Chỉ xóa một bản sao; token ở nơi khác vẫn có thể dùng nếu còn hiệu lực. |
| “Gọi logout đồng nghĩa đã revoke mọi token.” | Phụ thuộc thiết kế logout, phạm vi phiên/grant và chính sách AS. |
| “Xóa record DB luôn tốt hơn đánh dấu revoked.” | Xóa ngay có thể làm mất audit, liên kết grant hoặc thông tin chống replay cần giữ. |
| “Opaque token bị revoke thì mọi RS biết ngay.” | Cache introspection và replication có thể tạo độ trễ. |
| “JWT bị xóa ở AS sẽ tự bị từ chối khi RS kiểm chữ ký.” | Nếu RS chỉ kiểm JWT offline, cần thêm trạng thái thu hồi/denylist hoặc đợi hết hạn. |
| “`HTTP 200` ở revoke chứng minh token đã tồn tại.” | RFC 7009 chủ ý không phân biệt token đã tồn tại hay không trong phản hồi thành công thông thường. |
| “`active=false` cho biết chắc token bị người dùng xóa.” | AS có thể trả false cho token hết hạn, không biết hoặc không được tiết lộ trạng thái. |
| “AS timeout thì có thể coi token hợp lệ vì trước đó dùng được.” | Chỉ dùng cache còn hợp lệ theo chính sách; cache miss phải fail closed. |
| “Xóa access token là không thể cấp mới.” | Nếu refresh token/grant còn hiệu lực, Client vẫn có thể xin token mới. |
| “Xóa vật lý trong DB đồng nghĩa dữ liệu đã biến mất trên mọi bản sao.” | Replica, backup và audit có vòng đời/retention riêng; cần quy trình đồng bộ và restore an toàn. |

## 20. Câu hỏi tự kiểm tra

**1.** Người dùng xóa access token trong trình duyệt nhưng kẻ tấn công có bản sao bearer token còn hạn. API có tự từ chối bản sao đó không?  
**Trả lời:** Không. Cần thu hồi hiệu lực token tại AS/nguồn xác minh, cộng với cơ chế RS nhận trạng thái trong thời gian đủ nhanh.

**2.** Sau lệnh revoke thành công, RS cache `active=true` thêm một phút. Cam kết thu hồi trong 10 giây có hợp lý không?  
**Trả lời:** Không nếu thiếu invalidation đáng tin cậy hoặc biện pháp khác bảo đảm giới hạn 10 giây khi có lỗi. TTL một phút tạo cửa sổ chấp nhận token cũ.

**3.** RS gọi introspection và nhận timeout. Có được suy ra `active=false` vì token đã bị xóa không?  
**Trả lời:** Không. Timeout là **không xác minh được**, khác phản hồi `active=false` từ AS. Áp dụng fail closed và xử lý lỗi dịch vụ thích hợp.

**4.** Logout đã xóa access token, nhưng refresh token vẫn còn được AS chấp nhận. Điều gì có thể xảy ra?  
**Trả lời:** Access token mới có thể được phát hành qua refresh flow. Cần xác định và thu hồi refresh token/grant theo phạm vi logout yêu cầu.

**5.** Tại sao có thể cần giữ tombstone sau khi token bị thu hồi?  
**Trả lời:** Để ghi nhận trạng thái từ chối, xử lý trùng lặp, đồng bộ hoặc audit trong thời gian cần thiết; sau đó mới cleanup vật lý theo chính sách.

**6.** Một JWT access token đã ký còn hạn vẫn được RS xác minh offline. AS xóa bản ghi phiên trong DB có làm JWT tự vô hiệu không?  
**Trả lời:** Không nhất thiết. RS cần kiểm tra denylist/phiên/trạng thái bổ sung hoặc chờ expiration, theo yêu cầu hệ thống.

## 21. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò Client, AS, RS, access token và refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi bearer access token, điều kiện báo lỗi và bảo vệ token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection endpoint và dữ liệu trạng thái.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, tham số và đặc điểm phản hồi.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0, refresh token và giới hạn nguy cơ lộ token.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): kiểm tra JWT access token khi so sánh với opaque token.

**Điểm cần nhớ:** Trong vòng đời opaque token, **xóa bản sao**, **thu hồi hiệu lực**, **vô hiệu hóa cache** và **dọn bản ghi lưu trữ** là những trách nhiệm khác nhau. Một thiết kế an toàn phải nêu rõ phạm vi token/grant bị thu hồi, cách RS phát hiện `active=false`, giới hạn độ trễ do cache và cách xử lý khi introspection lỗi, đồng thời luôn kiểm tra **scope, audience, thời hạn và quyền nghiệp vụ** trước khi cho phép truy cập.
