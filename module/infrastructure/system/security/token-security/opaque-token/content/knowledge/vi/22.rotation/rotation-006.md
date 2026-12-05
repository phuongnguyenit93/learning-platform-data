# Grace period trong refresh token rotation của OAuth 2.0

## 1. Bài toán: vì sao cần bàn về grace period?

Trong OAuth 2.0, **refresh token** cho phép Client xin access token mới từ **Authorization Server (AS)** mà không cần khởi động lại toàn bộ luồng ủy quyền ở mỗi lần access token hết hạn. Để hạn chế việc một refresh token bị đánh cắp có thể được sử dụng nhiều lần, AS có thể triển khai **refresh token rotation**: mỗi lần đổi refresh token thành công, AS phát refresh token kế nhiệm và làm refresh token trước đó không còn được dùng bình thường.

Cơ chế này tạo một vấn đề vận hành rất thực tế:

1. Client gửi refresh token `RT-A` đến token endpoint.
2. AS xác minh và **đã ghi nhận việc tiêu thụ RT-A**, phát `RT-B` cùng access token mới.
3. Mạng bị gián đoạn đúng lúc phản hồi đi về.
4. Client không nhận hoặc chưa lưu được `RT-B`; nó chỉ còn `RT-A`.
5. Client thử gửi lại `RT-A`. Theo mô hình rotation nghiêm ngặt, `RT-A` **đã bị sử dụng** và lần xuất hiện thứ hai có thể bị xem là **reuse/replay**.

Một số hệ thống đưa ra khái niệm **grace period**: khoảng rất ngắn sau rotation được xử lý đặc biệt để giảm lỗi do request lặp, response thất lạc hoặc nhiều tiến trình Client cùng refresh. Nhưng nếu đơn giản cho phép `RT-A` tiếp tục đổi token trong cửa sổ đó, kẻ đánh cắp `RT-A` cũng có thể tận dụng khoảng thời gian này.

**Bài học này tập trung vào quyết định thiết kế và thực thi grace period cho refresh token rotation**, không phải TTL cache hoặc độ trễ thu hồi chung. Đây là một phần của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque access token trong OAuth 2.0, sự khác biệt với JWT, cách Resource Server (RS) xác minh token qua introspection, và quản lý scope, audience, expiration, revocation, caching, khả năng chịu lỗi.

> **Kết luận nền tảng:** Grace period là **đánh đổi giữa khả năng khôi phục request và khả năng phát hiện token replay**. Nó không phải một “quyền dùng lại refresh token miễn phí”, không phải đặc tả bắt buộc của OAuth 2.0 và không được kéo dài lifetime, tăng scope hoặc bỏ kiểm Client/sender binding.

## 2. Mục tiêu học tập

Sau bài này, người học cần có thể:

- Giải thích được các trạng thái **current**, **consumed**, **replaced**, **expired**, **revoked** của refresh token và token family.
- Phân biệt **network retry**, **concurrent refresh**, **lost response** với **malicious replay** — đồng thời hiểu AS không luôn phân biệt được chúng.
- Đọc một timeline rotation để xác định thời điểm `RT-A` không còn được chấp nhận.
- Phân tích được ba hướng: **strict rotation**, **idempotent retry có ràng buộc mạnh** và **overlap grace cho token cũ**.
- Nêu rõ tại sao grace vô điều kiện làm yếu replay detection theo tinh thần RFC 9700.
- Thiết kế giới hạn thời gian, transaction atomic, lưu trạng thái, idempotency, cache invalidation, revocation và quan sát vận hành.
- Triển khai cơ chế **single-flight refresh** ở Client để giảm nhu cầu grace ngay từ gốc.
- Kiểm thử các race giữa retry, rotation, attacker, revoke, expiration và failover ở nhiều AS node.

## 3. Thuật ngữ và ranh giới trách nhiệm

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Access token** | Credential trình cho RS để gọi API; có thể là opaque hoặc JWT. |
| **Refresh token** | Credential trình cho AS token endpoint để xin access token mới; **không** dùng thay access token tại RS. |
| **Rotation** | Phát refresh token kế nhiệm sau lần refresh hợp lệ và vô hiệu token trước theo policy. |
| **Token family** | Quan hệ giữa các refresh token trong cùng một chuỗi rotation/grant/thiết bị theo mô hình AS. |
| **Consumed token** | Refresh token đã được dùng thành công và không còn là token hiện hành. |
| **Replay/reuse** | Gửi lại token đã consumed hoặc token cũ trái với quy tắc sử dụng một lần. |
| **Grace period** | Một cửa sổ thời gian ngắn sau rotation có chính sách đặc biệt dành cho duplicate/retry. |
| **Idempotent retry** | Xử lý retry sao cho **không sinh thêm transition/nhánh successor** ngoài lần đã commit. |
| **Sender constraint** | Token được ràng buộc với chứng cứ sở hữu khóa/chứng chỉ, ví dụ DPoP/mTLS theo profile. |
| **Absolute expiry** | Mốc hết hạn tối đa của refresh token/family, không tự được gia hạn bằng rotation. |
| **Idle expiry** | Mốc hết hạn do không có hoạt động được chính sách công nhận. |
| **Revocation** | AS chủ động vô hiệu hóa token/family/grant trước hạn tự nhiên. |

**AS** là nơi quyết định refresh token có hợp lệ, còn hạn, bị revoke/consumed hay không. **RS** chỉ nhận access token phù hợp resource/audience của API, kiểm tra qua introspection đối với opaque access token. RS **không áp dụng grace period refresh token** khi chấp nhận bearer token gọi API.

### 3.1. Grace period không phải clock skew leeway

- **Clock skew leeway** là dung sai hữu hạn cho khác biệt đồng hồ khi kiểm timestamp/claims trong những hoàn cảnh được phép.
- **Refresh rotation grace** là xử lý việc **cùng một refresh token đã consumed xuất hiện lại** trong một cửa sổ.

Cho phép `RT-A` xuất hiện sau khi đã đổi thành `RT-B` không chỉ là “lệch đồng hồ”. Đó là thay đổi chính sách **one-time use/replay detection**, cần threat model riêng.

### 3.2. Grace không phải access-token expiration

Một access token hết hạn sau `300` giây không có nghĩa `RT-A` được phép dùng lại trong 300 giây. TTL access token, lifetime refresh family và rotation grace là **ba thời hạn độc lập**.

## 4. Nhắc lại luồng rotation chuẩn

Ví dụ Client đã có `RT-A`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-confidential-client>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT-A
```

Nếu mọi điều kiện đạt, AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_access_v2_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "RT-B",
  "scope": "tasks:read"
}
```

**Các chuỗi token trong ví dụ đều là ký hiệu**, không phải token hợp lệ được sử dụng trong production.

Sau khi AS **commit rotation**:

```text
Family F:
  generation=1, RT-A -> CONSUMED
  generation=2, RT-B -> CURRENT
  absolute_expires_at -> giữ theo policy của family
```

Client cần **thay thế RT-A bằng RT-B một cách an toàn** trong token storage. Các lần refresh tiếp theo chỉ nên gửi `RT-B`. Từ thời điểm RT-A bị consumed, một lần trình lại RT-A có thể là lỗi Client hoặc dấu hiệu token bị chiếm.

### 4.1. Sơ đồ cơ sở

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authoritative Token Store
    C->>AS: Refresh grant với RT-A
    AS->>DB: Kiểm RT-A current, client/grant/deadlines
    DB-->>AS: Cho phép transition
    AS->>DB: Atomic consume RT-A + tạo RT-B
    DB-->>AS: Commit thành công
    AS-->>C: Access token mới + RT-B
    Note over C,AS: Từ đây RT-A đã consumed
    C->>C: Atomic replace RT-A bằng RT-B
    C->>AS: Lần sau gửi RT-B
```

Rotation chỉ làm giảm nguy cơ replay khi **hai lần trình RT-A không cùng được coi là những lần refresh bình thường**. Nếu AS cứ chấp nhận lại RT-A mà không giới hạn, rotation mất một phần đáng kể tác dụng.

## 5. Vì sao duplicate request xảy ra dù Client hợp lệ?

### 5.1. Mất response sau khi commit

AS đã commit RT-A → RT-B, nhưng TLS connection đóng hoặc response bị mất. Client không biết request thành công hay chưa. Đây là **ambiguous commit**: phía Client không thể suy kết quả chỉ từ lỗi mạng.

### 5.2. Hai API call cùng yêu cầu refresh

Một ứng dụng gọi `GET /tasks` và `GET /projects` đồng thời. Cả hai phát hiện access token sắp hết hạn và đều gửi `RT-A`. AS có thể nhận hai request gần nhau trên hai instance khác nhau.

### 5.3. Nhiều tab hoặc tiến trình

Một SPA mở hai browser tab; mỗi tab có bản RT-A trong storage. Hoặc backend BFF chạy nhiều replica cùng lấy RT-A từ shared store. Một lock ở phạm vi tab/tiến trình **không** giải quyết cạnh tranh giữa tất cả actor.

### 5.4. Timeout và retry của HTTP client

HTTP library, reverse proxy hoặc job queue có thể retry POST khi timeout. Nếu Client ứng dụng không nhận biết refresh token là **one-time credential**, một cơ chế retry chung có thể gửi lại RT-A ngoài dự kiến.

### 5.5. Response đến không đúng thứ tự

Request 1 và 2 gửi gần nhau; response của lần refresh cũ đến chậm hơn response mới. Nếu Client lưu “response đến sau cùng thắng” mà không kiểm generation, nó có thể **ghi đè RT mới bằng RT cũ**.

### 5.6. Kẻ tấn công có bản sao refresh token

Một attacker lấy RT-A từ thiết bị, log, browser storage hoặc backup. Nó cũng gửi RT-A trong khoảng vài giây sau khi Client hợp lệ đã refresh. Dưới góc nhìn AS, nhiều dấu hiệu có thể **rất giống retry hợp lệ**.

**Điểm mấu chốt:** Các nguyên nhân là khác nhau nhưng tín hiệu đầu vào có thể trùng nhau: “một refresh token đã consumed lại xuất hiện”. Không thể chứng minh mọi lần retry trong grace là vô hại chỉ từ giá trị token và timestamp.

## 6. Ba mô hình chính sách grace period cần phân biệt

| Mô hình | Khi RT-A xuất hiện lần 2 | Lợi ích | Rủi ro / đánh đổi |
|---|---|---|---|
| **A. Strict rotation, không grace** | Từ chối và kích hoạt reuse policy. | Đơn giản về ranh giới, phát hiện replay mạnh, phù hợp one-time semantics. | Lỗi mạng và request trùng có thể buộc người dùng đăng nhập lại. |
| **B. Idempotent retry có chứng cứ ràng buộc** | Có thể xác nhận một **giao dịch đã commit** với cùng ngữ cảnh tin cậy; không tạo successor mới. | Giảm lỗi duplicate mà vẫn giữ một state transition. | Rất khó an toàn với bearer RT đơn thuần; việc trả lại RT-B có thể làm lộ credential mới. |
| **C. Overlap grace cho token cũ** | Chấp nhận RT-A trong W giây sau rotation, theo policy. | Triển khai đơn giản hơn, Client lỗi ít hơn. | Giảm năng lực phát hiện replay trong W; attacker có RT-A có thể lợi dụng. |

**Mô hình B và C không phải tính năng mà RFC 9700 bắt buộc hoặc mặc định cho phép như một ngoại lệ an toàn.** Khi sử dụng rotation để đạt yêu cầu phát hiện replay của public clients, một grace cho phép dùng lại consumed token **có thể làm yếu đặc tính phát hiện**. Kiến trúc cần review bảo mật xem cơ chế thực tế còn đáp ứng profile/BCP áp dụng không.

### 6.1. Mô hình A: strict rotation

Một refresh token chỉ có thể hoàn thành **một transition thành công**. Khi `RT-A` đã consumed:

```text
refresh(RT-A) lần 1 -> thành công, RT-B là current
refresh(RT-A) lần 2 -> từ chối, đánh giá reuse/replay
```

Theo threat model rotation, AS có thể thu hồi **active token trong family** khi thấy reused RT-A, vì AS không thể biết Client hay attacker đã gửi lần nào.

Mô hình này bảo mật mạnh, nhưng đòi Client có single-flight, bảo đảm lưu RT mới an toàn và UX cho trường hợp mất response.

### 6.2. Mô hình B: xử lý retry idempotent

Mục tiêu không phải “RT-A còn sống W giây”, mà là “request này có đủ chứng cứ là **cùng một giao dịch đã được chấp nhận**, nên không thực hiện lần rotation thứ hai”.

Một retry record có thể liên kết:

```text
family_id
consumed_token_generation
client_id
verified_sender_binding
opaque_request_id
committed_operation_id
result_generation
committed_at
retry_deadline
```

Tuy nhiên, **Idempotency-Key do Client tự gửi không phải bằng chứng xác thực**. Attacker có RT-A có thể tự gửi key; key bị lộ cùng request cũng có thể bị replay. Trả lại **RT-B** chỉ vì cung cấp `RT-A` và một key là một cách tiềm năng giúp attacker đổi credential cũ lấy credential hiện hành.

Chỉ cân nhắc replay response chứa credential mới khi đã có **ràng buộc mạnh với Client/sender/session và giao dịch gốc**, có biện pháp chống sao chép/replay, thời hạn rất ngắn và threat review. Nếu không thể chứng minh an toàn, lựa chọn đúng có thể là **từ chối retry và yêu cầu reauthorization**.

### 6.3. Mô hình C: overlap grace

Ví dụ một policy **chỉ minh họa**:

```text
RT-A consumed_at = 10:00:00
grace_window      = 3 giây
retry_deadline    = 10:00:03
```

Nếu AS cho phép RT-A cũ được tiếp tục sử dụng đến 10:00:03, một attacker có RT-A và đến đúng thời điểm đó cũng có thể thử. **Không có một số W “an toàn tuyệt đối”**; W càng dài, cơ hội attacker càng lớn, nhưng W bằng vài giây không tự loại bỏ tấn công.

Một thiết kế đặc biệt nguy hiểm là **mỗi lần RT-A xuất hiện lại trong W đều phát RT-C mới**. Nó tạo nhiều nhánh successor và làm vô hiệu thuộc tính “mỗi generation chỉ tiêu thụ một lần”.

## 7. RFC 9700 quy định gì và không quy định gì?

**RFC 9700 — Best Current Practice for OAuth 2.0 Security** yêu cầu bảo vệ refresh token, đặc biệt với public clients. Khi refresh token được cấp cho public Client, AS phải triển khai **sender-constrained refresh tokens hoặc refresh token rotation** để phát hiện/giảm nguy cơ replay.

Theo mô hình rotation:

1. AS phát refresh token mới khi refresh thành công.
2. Refresh token trước **bị vô hiệu**.
3. AS giữ thông tin quan hệ giữa token trước và token kế nhiệm.
4. Nếu token đã bị vô hiệu được sử dụng lại, đây là dấu hiệu có thể có compromise; AS không nhất thiết phân biệt bên nào là legitimate, nên có thể thu hồi token hiện hành để chặn cả hai.
5. AS ràng buộc refresh token với Client/grant; scope/resource mới không được vượt quyền đã cấp.
6. Nếu có **predefined expiration time** của refresh token, rotation không được tự kéo dài thời gian sống qua mốc đã xác lập.

**RFC 9700 không đặt một grace period tiêu chuẩn kiểu “cho phép reuse 5 giây”**. Vì vậy không nên viết trong tài liệu tích hợp rằng “OAuth chuẩn cho retry mọi RT cũ trong W giây”.

### 7.1. Cảnh báo về compliance

Nếu AS áp dụng strict rotation để đáp ứng replay detection nhưng sau đó **bỏ qua reused token trong một grace window không có bằng chứng khác**, khả năng phát hiện bị suy yếu trong chính window đó. Cần xem profile/hệ thống còn đáp ứng các yêu cầu bảo mật áp dụng hay không.

Một sender-constrained refresh token có thể cung cấp thêm bằng chứng sở hữu khóa, nhưng **không tự biến RT-A đã consumed thành token hiện hành**, và vẫn phải phòng trường hợp token lẫn khóa bị đánh cắp.

## 8. Timeline: ranh giới trước, trong và sau grace

Giả sử một triển khai đã được đánh giá rủi ro cho phép xử lý retry trong W = 2 giây.

```text
10:00:00.000  RT-A được consumed; RT-B trở thành current.
10:00:00.100  Client retry RT-A do response mất.
10:00:01.900  Một request khác gửi RT-A.
10:00:02.000  Grace deadline chính xác.
10:00:02.100  Một request nữa gửi RT-A.
```

Cách đánh giá cần định nghĩa rõ:

| Thời điểm | RT-A | Quyết định an toàn cần xét |
|---|---|---|
| Trước khi commit rotation | CURRENT nếu chưa có transition khác. | Có thể thực hiện **một** transition atomic. |
| Sau commit, trước retry deadline | CONSUMED, có thể thuộc cửa sổ xử lý retry đặc biệt. | Chỉ xem xét theo **chính sách retry ràng buộc**; không mặc định active. |
| Đúng retry deadline | Không còn được hưởng ngoại lệ theo mô hình `now >= deadline`. | Từ chối/reuse policy. |
| Sau retry deadline | CONSUMED, không được dùng. | Từ chối, điều tra replay, có thể revoke family. |
| Bất kỳ thời điểm nào sau family revoke | REVOKED. | Không chấp nhận kể cả trong grace. |
| Bất kỳ thời điểm nào sau absolute/idle expiry | EXPIRED. | Không refresh, bất kể grace. |

**W = 2 giây chỉ là số dùng để lý giải.** Không phải khuyến nghị mặc định và không phải SLO hay giới hạn theo RFC.

### 8.1. Mốc thời gian nào khởi động grace?

Phải định nghĩa mốc tin cậy, thường là **thời điểm authoritative commit** của transition RT-A → RT-B. Nếu bắt đầu tính từ lúc Client gửi request hoặc lúc AS trả response, các instance có thể nhìn thời gian khác nhau.

```text
retry_deadline = rotation_committed_at + policy_grace_duration
```

Không đặt lại `retry_deadline` sau mỗi lần retry; nếu làm vậy, Client/attacker có thể duy trì “grace trượt” vô hạn.

### 8.2. Grace không được vượt giới hạn cứng

Một cửa sổ retry dù chưa kết thúc cũng không được thắng:

```text
now >= family.absolute_expires_at
now >= family.idle_deadline
family.revoked_at != null
client.disabled == true
sender_binding_failed == true
grant.no_longer_allowed == true
```

Chính sách cứng về trạng thái và thời hạn phải được xét **trước** việc chọn ngoại lệ retry.

## 9. State machine: biểu diễn token hiện hành và token cũ

Một mô hình trạng thái logic:

```mermaid
stateDiagram-v2
    [*] --> CURRENT: AS phát refresh token
    CURRENT --> CONSUMED: Refresh commit thành công
    CURRENT --> EXPIRED: Absolute / idle deadline
    CURRENT --> REVOKED: Thu hồi token/family/grant
    CONSUMED --> REJECTED_REUSE: Trình lại không đủ chứng cứ retry
    CONSUMED --> RECOGNIZED_RETRY: Trùng giao dịch có chứng cứ mạnh theo policy
    CONSUMED --> EXPIRED: Family hết hạn
    CONSUMED --> REVOKED: Family bị thu hồi
    RECOGNIZED_RETRY --> CONSUMED: Không tạo transition mới
    REJECTED_REUSE --> REVOKED: Reuse policy thu hồi family nếu áp dụng
    EXPIRED --> [*]
    REVOKED --> [*]
```

`RECOGNIZED_RETRY` là **nhánh xử lý một request**, không phải trạng thái nói refresh token cũ đã trở thành `CURRENT` lần nữa. Khi retry được cho phép trong một thiết kế đặc thù, AS phải tránh **tạo successor mới**, tránh làm lùi generation và không gỡ dấu `consumed`.

### 9.1. Một model record tối thiểu

```yaml
# Schema nội bộ minh họa, không phải định dạng OAuth bắt buộc.
refresh_family:
  family_id: family-42
  client_id: tasks-web-bff
  issuer_id: auth-main
  tenant_id: tenant-A
  grant_id: grant-17
  current_generation: 2
  current_refresh_digest: hmac-digest-RT-B
  absolute_expires_at: 1893456000
  idle_deadline: 1893000000
  revoked_at: null
  state_version: 15

consumed_refresh:
  generation: 1
  refresh_digest: hmac-digest-RT-A
  consumed_at: 1892999900
  successor_generation: 2
  rotation_operation_id: rot-op-42
  retry_deadline: 1892999902
  consumed_state_version: 15
```

Mọi timestamp chỉ mang tính ví dụ. `current_generation` và dấu `consumed` cần được giữ trong **nguồn trạng thái có thẩm quyền**, không chỉ trong cache dễ lỗi. Không ghi raw RT-A/RT-B vào logs, audit, Redis key hoặc request tracing.

## 10. Định nghĩa “retry giống request gốc” là vấn đề bảo mật

Khi cân nhắc idempotent retry, hãy tách ba khái niệm:

1. **Same token:** request mới có RT-A giống request cũ.
2. **Same Client ID:** request mới tự nói hoặc đã xác thực là cùng Client.
3. **Same original operation:** có bằng chứng mạnh rằng đây là một lần lặp của **chính giao dịch đã commit**, không phải kẻ có token cũ đang phát một request mới.

Chỉ có điều 1 hoặc điều 2 không đủ để phân biệt attacker và legitimate Client trong nhiều mô hình bearer token.

### 10.1. Idempotency-Key không phải secret

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credential>
Idempotency-Key: refresh-request-79
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT-A
```

`Idempotency-Key` là **header tùy biến của ví dụ hệ thống**, không phải trường bắt buộc trong RFC 6749. Nó giúp liên kết request, nhưng:

- Key có thể được sao chép/replay; không thay Client authentication.
- Cùng key với payload khác phải bị từ chối.
- Key phải được ràng buộc với Client/sender/issuer/family và giao dịch theo policy.
- Key không được làm AS **chấp nhận RT-A đã consumed như current**.
- Không trả lại RT-B chỉ vì attacker đoán/biết key; phải có chứng cứ bên gọi được phép lấy kết quả.

Một **Bearer RT-A** vẫn là credential có thể bị trình lại nếu lộ. Dù attacker không biết idempotency key gốc, nó có thể thử key mới. AS cần coi đó là **new attempted use of consumed token**, không phải mặc định là retry.

### 10.2. Replay lại response có thể làm lộ successor

Nếu AS lưu nguyên response có `refresh_token=RT-B` và đưa response đó cho bất kỳ request mang RT-A trong grace, attacker chỉ cần có RT-A để lấy **RT-B**, khiến rotation thất bại trong mục tiêu giảm giá trị token bị đánh cắp.

Một cách giảm rủi ro là **không hỗ trợ replay response chứa successor** đối với bearer-only refresh token, hoặc chỉ xem xét khi có sender-bound identity thật sự và một thiết kế replay protection được review. Kể cả vậy, **token và khóa có thể cùng bị compromise**; phải có giám sát và cơ chế chặn.

### 10.3. Retry hợp lệ nhưng không thể chứng minh

Hệ thống có thể chọn kết quả **từ chối + yêu cầu đăng nhập/ủy quyền lại**. Đây là đánh đổi UX có chủ đích để giữ ranh giới one-time use. Không có yêu cầu OAuth buộc AS phải cứu một retry mà không thể phân biệt với attacker.

## 11. Thiết kế AS với atomic state transition

Một refresh token generation chỉ được **tiêu thụ thành công một lần**. Quyết định current/consumed không được chỉ dựa vào stale Redis entry hoặc một biến bộ nhớ ở một node.

### 11.1. Dòng xử lý khái niệm

```text
function handleRefresh(request):
    client = authenticateOrIdentifyClient(request)
    if not acceptable(client):
        return OAUTH_CLIENT_ERROR

    tokenDigest = secureDigest(request.refreshToken, trustedPartition)
    family, token = authoritativeLookup(tokenDigest)

    if lookup is unavailable or cannot prove state:
        return SERVICE_UNAVAILABLE_FAIL_CLOSED

    if binding/issuer/tenant/permissions invalid:
        return OAUTH_ERROR_AS_APPROPRIATE

    if family.revoked or deadlinePassed(family) or client.disabled:
        return INVALID_GRANT

    if token.state == CURRENT:
        return atomicConsumeAndIssueSuccessor(
            token, family, validatedClient, request
        )

    if token.state == CONSUMED:
        return evaluateReplayOrBoundedRetryPolicy(
            token, family, validatedClient, request
        )

    return INVALID_GRANT
```

Các đoạn mã chỉ là **pseudocode**; quyết định cụ thể phải dựa vào OAuth profile, Client type và architecture. **Không có logic cho phép refresh token thiếu trạng thái đáng tin trở thành active**.

### 11.2. Transaction/CAS cho lần dùng đầu tiên

```text
transaction:
    current = lockOrCAS(family_id, expected_version)

    require current_generation == token.generation
    require token is CURRENT
    require not revoked / not expired
    require client + sender + grant + rights acceptable

    nextRT = cryptographicallyRandomRefreshToken()
    nextAccess = issueAccessTokenWithinGrant()

    mark token CONSUMED
    persist nextRT digest as CURRENT
    advance family generation and version
    keep original absolute deadline
    persist one rotation operation/audit record

    COMMIT

only after commit:
    send successful token response
```

Nếu transaction abort, **không trả refresh token mới như đã phát thành công**. Trong implementation thật cần xử lý việc tạo access token và việc ghi token metadata sao cho token phản hồi có thể được RS introspect nhất quán.

### 11.3. Pseudocode nhánh retry có điều kiện

```text
function evaluateReplayOrBoundedRetryPolicy(token, family, client, request):
    if now >= token.retryDeadline:
        recordSuspectedReuse()
        applyFamilyRevocationPolicy()
        return INVALID_GRANT

    if family.revoked or family.expired or client.disabled:
        return INVALID_GRANT

    if policy.mode == STRICT:
        recordSuspectedReuse()
        applyFamilyRevocationPolicy()
        return INVALID_GRANT

    if policy.mode == BOUNDED_IDEMPOTENT_RETRY:
        if not stronglyProvenSameCommittedOperation(
            request,
            client,
            verifiedSenderContext,
            token.rotationOperation
        ):
            recordSuspectedReuse()
            applyFamilyRevocationPolicy()
            return INVALID_GRANT

        // Tuyệt đối KHÔNG rotate thêm một lần.
        // Chỉ trả kết quả được policy cho phép, và không làm lộ RT-B.
        return safeRetryResultUnderReviewedPolicy()

    // Không có implicit 'old token still valid'.
    return INVALID_GRANT
```

`stronglyProvenSameCommittedOperation` và `safeRetryResultUnderReviewedPolicy` là **mốc yêu cầu bảo mật**, không phải API thư viện có sẵn. Nếu sản phẩm không có cách chứng minh an toàn, **không triển khai nhánh trả lại RT-B**. Cần cân nhắc liệu một “grace” chỉ trả kết quả không chứa successor có giải quyết được vấn đề UX hay không; nếu không, tốt hơn dùng strict mode và Client coordination.

### 11.4. Atomicity của transition và retry record

Nếu retry record được commit riêng sau khi RT-A đã consumed, một sự cố giữa hai write có thể làm request bị mất context. Nếu muốn hỗ trợ idempotency, cần thiết kế retry record và consumed state **nhất quán về commit, version và retention**, không tạo cửa sổ có hai current generations.

## 12. Client-side single-flight: giải quyết cạnh tranh trước khi đến AS

**Biện pháp ưu tiên** thường là giảm request refresh trùng tại Client thay vì mở thêm quyền dùng token cũ ở AS.

### 12.1. Một tiến trình

```typescript
// Pseudocode TypeScript, bỏ qua chi tiết HTTP/client SDK và storage.
let refreshInFlight: Promise<TokenPair> | null = null;

async function getFreshTokens(): Promise<TokenPair> {
  if (accessTokenIsFresh()) {
    return readStoredTokenPair();
  }

  if (refreshInFlight !== null) {
    return refreshInFlight;
  }

  refreshInFlight = refreshAndAtomicallyStoreCurrentPair();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
```

**Điểm cần kiểm:** phép kiểm token còn hạn và việc tạo `refreshInFlight` phải nằm trong **đúng critical section**. Trong môi trường đa worker/thread, cần primitive concurrency thực sự; đoạn code không tự giải quyết mọi race.

### 12.2. Nhiều browser tab

Một biến `refreshInFlight` của tab A không được tab B chia sẻ. Các lựa chọn có thể gồm:

- Kiến trúc **BFF** giữ refresh token và thực hiện rotation ở backend, tránh nhiều tab trực tiếp cầm RT.
- Web Locks/BroadcastChannel hoặc cơ chế coordination được nền tảng hỗ trợ, có handling khi tab crash.
- Shared worker/central token manager nếu architecture hỗ trợ và được review bảo mật.
- Kiểm generation/version khi ghi để **không overwrite RT mới bằng token cũ**.

Không lưu refresh token vào một kênh broadcast công khai hoặc postMessage tới origin không tin cậy chỉ để đồng bộ.

### 12.3. Nhiều BFF replicas

Backend có thể có hàng chục instances cùng phục vụ một session. Một mutex trong một pod không đủ. Cần:

- **Distributed single-flight** hoặc transaction lock theo session/family.
- Shared storage có **compare-and-swap** khi cập nhật current token pair.
- Generation/version để loại response đến muộn.
- Giới hạn timeout/lease và cơ chế fencing để lock holder cũ không ghi đè state.
- Recovery khi một pod crash giữa request refresh và ghi token kế nhiệm.

**Không dùng Redis lock như bằng chứng duy nhất rằng AS rotation đã hợp lệ**; AS vẫn cần atomic state transition riêng. Coordination Client giúp giảm lỗi nhưng không thay kiểm tra bảo mật của AS.

## 13. Out-of-order response và chống ghi đè RT mới

Một Client storage record nên có version/generation nếu thiết kế hỗ trợ:

```json
{
  "session_id": "session-42",
  "refresh_generation": 8,
  "access_token_expiry": 1893456000,
  "storage_version": 31
}
```

Refresh response được áp dụng có điều kiện:

```text
read current session record (version=31, generation=8)
perform one refresh to generation=9
CAS write only if current version still 31 and generation still 8

if another process already committed generation=9:
    discard stale response, reload latest
```

Nếu Client không biết server generation, nó vẫn có thể sử dụng **local monotonically increasing storage version** để chống ghi đè không đúng thứ tự. Tuy nhiên local version chỉ bảo vệ Client storage; AS vẫn là nơi quyết định refresh token nào thật sự CURRENT.

### 13.1. Mất RT-B sau khi AS đã commit

Đây không phải tình huống có thể luôn cứu được bằng local CAS. Nếu response RT-B chưa từng đến thiết bị, Client không có credential mới để tiếp tục. Lựa chọn an toàn có thể là **đăng nhập lại**.

Hệ thống có thể tìm cách cải thiện UX bằng network retry protocol đã được review, sender binding và state recovery, nhưng không được mặc nhiên trả RT-B cho mọi request mang RT-A.

## 14. Grace period và ràng buộc người gửi: mTLS/DPoP

### 14.1. Bearer-only refresh token

Với Bearer refresh token, **ai sở hữu chuỗi token có thể thử sử dụng nó** tại token endpoint, theo các điều kiện Client/grant. Đối với public Client, chỉ có `client_id` không chứng minh người gửi là thiết bị hợp lệ. Một grace window cho RT cũ có thể tạo cửa sổ attacker tranh lấy successor.

### 14.2. Sender-constrained refresh token

Nếu token gắn với khóa/chứng chỉ, request cần cung cấp chứng cứ mà AS kiểm được. Ví dụ:

- **mTLS** theo RFC 8705 với chứng chỉ/khóa được đăng ký và ràng buộc theo profile.
- **DPoP** theo RFC 9449, trong đó proof thể hiện possession của khóa và phải qua kiểm tra method/URL, thời hạn, `jti`, nonce khi áp dụng.

Một token `RT-A` bị lấy cắp **mà không có khóa** sẽ khó sử dụng hơn. Tuy nhiên:

- Khóa cũng có thể bị compromise.
- Replay proof có thể xảy ra nếu AS không kiểm chống replay.
- Hai request từ **chính thiết bị hợp lệ** vẫn có thể là concurrent refresh.
- Sender constraint không giải quyết out-of-order response và lost RT-B.
- AS vẫn phải kiểm expiry, revocation, Client/grant binding và rotation semantics.

**Không định nghĩa “cùng IP = cùng sender”.** NAT, mạng di động, proxy và attacker cùng mạng khiến địa chỉ IP là tín hiệu yếu, không thay được cryptographic binding.

### 14.3. Với confidential Client dùng secret

Client secret xác thực ứng dụng/backend, nhưng nếu nhiều instances có cùng secret, nó **không phân biệt request nào là retry hợp lệ và request nào là attacker đã lấy được cả secret và RT-A**. Vì vậy cùng Client authentication không tự đủ điều kiện trả lại successor.

## 15. Thời hạn grace, refresh family và chính sách hết hạn

Một schema chính sách có thể định nghĩa các giới hạn:

```yaml
# Config minh họa, không phải YAML OAuth chuẩn.
refreshRotation:
  mode: STRICT
  absoluteFamilyLifetimeSeconds: 2592000
  inactivityTimeoutSeconds: 604800
  duplicateHandling:
    enabled: false
    maximumWindowSeconds: 0
    requireVerifiedSenderBinding: true
  replayResponse:
    revokeFamilyOnConfirmedReuse: true
```

Nếu một ứng dụng đã có **bounded retry mode** được security review, cấu hình phải chỉ rõ:

- W tối đa, đo bằng **server time**, không kéo dài theo retry.
- Bằng chứng Client/sender/giao dịch bắt buộc.
- Có được replay response chứa credential mới không; mặc định **không** khi thiếu cơ chế bảo vệ mạnh.
- Trạng thái khi hết hạn cửa sổ hoặc family bị revoked.
- Thời gian giữ consumed token relationship/reuse evidence.
- Ứng xử khi DB/cache/clock không nhất quán.
- Metric và ngưỡng cảnh báo để biết grace có bị khai thác không.

### 15.1. Giới hạn hiệu lực

Giới hạn quyết định có thể mô tả:

```text
effective_retry_deadline = min(
    committed_at + max_grace_window,
    absolute_family_expires_at,
    idle_deadline_if_applicable
)
```

**Không dùng W để cộng thêm vào expiry của refresh token.** Nếu family đã hết hạn/thu hồi, retry không được hợp lệ chỉ vì vẫn trong W.

### 15.2. Dùng thời gian chính xác

- Lưu thời điểm theo UTC hoặc Unix epoch có đơn vị rõ.
- So sánh `now >= retry_deadline` để xử lý biên theo một quy ước.
- Không lấy `Date` header hoặc timestamp tự khai của Client để kéo dài grace.
- Nếu AS node lệch đồng hồ, có thể cần dùng commit timestamp hoặc clock của storage tin cậy.
- Đối với multi-region, đảm bảo ordering/consistency quan trọng hơn “tất cả node có NTP”.

## 16. Không được tăng scope, audience hoặc lifetime nhờ grace

Một token family chứa quyền được grant cho Client. Khi refresh, AS tiếp tục kiểm ràng buộc grant.

Ví dụ:

```text
family F:
    client_id   = tasks-web
    scope       = tasks:read
    audience    = https://tasks-api.example.com
    absolute_at = 2027-01-01T00:00:00Z
```

Một retry trong grace **không** được:

- Xin `tasks:delete` khi family chỉ được grant `tasks:read`.
- Chuyển audience sang `billing-api` mà không có authorization phù hợp.
- Gia hạn absolute family deadline.
- Bỏ qua grant revocation hoặc Client disablement.
- Đổi refresh token type thành access token dùng ở RS.

Ngay cả lần refresh đầu tiên cũng không được mở rộng scope ngoài grant ban đầu theo RFC 6749. **Grace là xử lý trùng request**, không phải một authorization grant mới.

## 17. Tác động tới opaque access token và introspection ở RS

Khi refresh thành công, AS có thể phát một **opaque access token** mới. RS không thể suy refresh generation chỉ từ hình dạng chuỗi opaque; nó phải xác minh token qua AS introspection hoặc cơ chế tin cậy theo hợp đồng.

### 17.1. Introspection access token

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_access_v2_demo&token_type_hint=access_token
```

Response minh họa:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS phải kiểm **active, trusted issuer/AS, audience, scope, expiration và object/tenant policy**. Kết quả `active=true` không cho phép gửi refresh token trực tiếp tới RS.

### 17.2. Grace cho refresh token không phải grace cho access token

- Nếu access token cũ đã hết hạn, RS không được tự kéo dài `exp` thêm W giây chỉ vì Client đang refresh.
- Nếu refresh response bị mất, access token mới có thể đã được AS phát; nó không nhất thiết tới được Client.
- Nếu một replay khiến AS revoke family/grant, access token hiện có có thể cũng bị vô hiệu theo **cascade policy**; RS cache introspection có thể làm hiệu lực thu hồi trễ.
- Nếu AS không truy vấn được token state do outage, RS phải **fail closed** khi không có cache còn hiệu lực theo policy; không suy “grace đang mở nên cho qua”.

**RS không cần biết idempotency key của refresh request** để bảo vệ endpoint Tasks API. RS chỉ cần kiểm metadata/token state đáng tin và quyền thực hiện thao tác.

## 18. Grace so với JWT access token và sender-constrained token

| Nội dung | Opaque access token | JWT access token |
|---|---|---|
| Xác minh ở RS | Introspection (có thể cache) hoặc cơ chế tin cậy tương đương. | Xác minh chữ ký/claims/profile cục bộ, có thể kết hợp online state. |
| Rotation grace áp dụng cho đâu? | **Refresh token tại AS**, không phải opaque access token ở RS. | Vẫn **refresh token tại AS**, không phải JWT access token. |
| Revocation access token sau family compromise | AS có thể đổi `active`; RS cache tạo độ trễ. | JWT offline có thể còn dùng tới `exp` nếu không có status check/blocklist/epoch. |
| Audience/scope | RS kiểm độc lập với grace. | RS kiểm độc lập với grace. |

Nếu AS phát JWT access token theo RFC 9068, RS không được dùng một JWT đã ký sai audience để gọi API khác, dù refresh grant của Client đang có grace period.

### 18.1. Sender-constrained access token khác refresh token binding

Token binding tại RS (DPoP/mTLS) giúp giảm khả năng lạm dụng **access token** bị lộ. Refresh token binding tại AS là một vấn đề khác: AS phải kiểm chứng cứ khi Client **refresh**. Không mặc nhiên suy “access token là DPoP-bound” nghĩa refresh endpoint đã kiểm DPoP đúng.

## 19. AS đa node, Redis và tính nhất quán

Một hệ thống production có thể chạy nhiều AS pods và Redis/database phân tán:

```text
Client A --> AS Node 1 --> DB primary
Client A --> AS Node 2 --> Redis replica / DB replica
```

Nếu Node 1 đã commit RT-A consumed nhưng Node 2 đọc replica chưa cập nhật, Node 2 có thể nghĩ RT-A vẫn `CURRENT` và phát RT-C. **Grace period không chữa được lỗi consistency này**, thậm chí có thể che giấu một double-use bug.

### 19.1. Nguồn trạng thái bắt buộc

- **Authoritative store** xác định family generation/current digest/consumed state.
- Transition RT-A → RT-B phải atomic theo một khóa/partition của family.
- Cache chỉ là lớp tăng tốc; không được cấp token mới dựa vào stale cache hit.
- Trong multi-region, dùng leader/partition routing hoặc consistency model đủ mạnh cho one-time consumption.
- Replication lag và failover phải được kiểm thử với concurrent refresh thực tế.

### 19.2. Compare-and-set và fencing

Một cách bảo vệ:

```text
UPDATE refresh_family
SET current_generation = current_generation + 1,
    current_digest = :digest_of_RT_B,
    version = version + 1
WHERE family_id = :F
  AND current_generation = :expected_generation
  AND current_digest = :digest_of_RT_A
  AND version = :expected_version
  AND revoked_at IS NULL
  AND absolute_expires_at > :trusted_now;
```

Câu SQL chỉ mang tính **minh họa một phần điều kiện**: implementation cần thực thi idle expiry, Client binding, grant policy, persistence of consumed relation và transaction cho token mới. Điều cốt lõi là **một lần CAS thành công**, những request khác nhận conflict/đọc lại state thay vì tự phát RT-C.

Distributed lock nếu dùng phải có **lease/fencing** và fail-safe, nhưng lock không thay transaction/CAS. Khi lock holder cũ tỉnh lại sau pause, nó không được overwrite state mới.

### 19.3. Retry record cũng cần consistency

Nếu AS muốn nhận diện một duplicate request trong W giây, mapping từ consumed token đến rotation operation phải được đọc nhất quán. Nếu retry record chỉ tồn tại ở L1 memory Node 1, retry tới Node 2 có thể cho kết quả khác; kiến trúc phải định nghĩa đường xử lý này.

## 20. Grace, cache TTL và revocation không phải cùng một cửa sổ

Ba cửa sổ thường bị nhầm:

| Cửa sổ | Câu hỏi | Điểm kiểm |
|---|---|---|
| **Rotation grace W** | Có xử lý đặc biệt một RT đã consumed vừa được trình lại không? | AS token endpoint, family state. |
| **AS token-store cache TTL** | Bản sao metadata token ở AS có thể cũ trong bao lâu? | AS store/read/invalidation. |
| **RS introspection cache TTL** | RS có thể dùng kết quả `active` cũ trong bao lâu? | RS validation/revocation SLO. |

Một lệnh revoke family cần **thắng cả ba** theo policy: không cho retry trong grace sau revoke, làm AS thấy grant state mới, và chặn access tokens tại RS theo giới hạn được cam kết.

### 20.1. Revocation giữa cửa sổ grace

```text
T0   RT-A -> RT-B, bắt đầu retry window W.
T0+1 Admin revoke family F.
T0+2 Client retry RT-A, vẫn dưới W.
```

**Kết quả:** Không cho refresh. Family revocation là ranh giới mạnh hơn ngoại lệ retry. Không trả RT-B từ cached response sau khi family đã revoked.

### 20.2. Invalidation và stale reads

Nếu cache vẫn cho RT-A trạng thái `CURRENT` sau commit consumed, request sau có thể được xử lý như refresh đầu tiên. Phải có **state version/consumed marker/CAS** ở authoritative store; chỉ `DEL` Redis key lúc rotation không ngăn read cũ ghi lại state.

### 20.3. Negative cache và lỗi AS

DB timeout hoặc Redis miss không phải chứng cứ `RT-A` là invalid hoặc còn current. AS nên trả lỗi dịch vụ phù hợp và **không cấp token mới bằng phỏng đoán**. Không tạo grace đặc biệt “chấp nhận mọi RT khi cache lỗi”.

## 21. Xử lý response, timeout và OAuth error codes

Lỗi từ token endpoint có thể thuộc nhiều lớp. Client nên phân biệt:

| Tình huống | Lỗi/response điển hình | Client cần làm |
|---|---|---|
| Refresh đầu tiên hợp lệ | HTTP 200, access token mới và RT kế nhiệm nếu rotation. | Lưu atomically, thay RT cũ. |
| RT đã consumed, ngoài grace | Thường `invalid_grant`. | Ngừng retry RT cũ; xử lý family/re-auth theo policy. |
| RT đã consumed, trong strict mode | Thường `invalid_grant`; có thể kích hoạt reuse policy. | Không đoán đây chỉ là lỗi mạng; có thể cần reauthorization. |
| Idempotent retry được nhận diện mạnh | Response **tùy hợp đồng đã review**, không có mã OAuth mới bắt buộc. | Không coi đó là lần rotation thứ hai. |
| Client secret/chứng cứ xác thực sai | `invalid_client`. | Sửa credential/method, không xoay RT để giải quyết lỗi auth. |
| Client không được phép dùng refresh grant | `unauthorized_client`. | Kiểm Client registration/policy. |
| Scope yêu cầu không hợp lệ | `invalid_scope`. | Không xin scope vượt grant. |
| AS/token store timeout hoặc 5xx | Không có kết quả tin cậy. | Retry có kiểm soát, biết nguy cơ ambiguous commit. |
| Client request timeout sau gửi | Không biết AS đã commit chưa. | Kiểm recovery policy; không retry vô hạn RT-A. |
| Family đã revoked/expired | Thường `invalid_grant`. | Kết thúc phiên hoặc cấp quyền lại theo sản phẩm. |

Ví dụ response không chấp nhận RT-A:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

AS không nên tiết lộ “RT-A đã bị attacker tại địa chỉ IP X dùng lúc 10:00:01” trong public error response. Các nguyên nhân chi tiết nằm trong **audit nội bộ có phân quyền**.

### 21.1. Không biến timeout thành `invalid_grant` một cách máy móc

Nếu AS chưa trả kết quả do timeout, Client không có bằng chứng RT đã consumed hay invalid. Ngược lại, retry RT cũ ngay không bảo đảm an toàn. Client nên có chính sách:

- Single-flight; không tạo retry song song.
- Backoff/jitter cho lỗi kết nối tạm thời khi profile cho phép.
- Hạn số lần thử và khả năng chuyển sang reauthorization.
- Không lặp refresh token cũ sau khi đã lưu token successor mới.
- Không sử dụng access token hết hạn ở RS chỉ vì refresh đang gặp lỗi.

### 21.2. Retry HTTP POST phải được kiểm soát

Một middleware tự retry mọi POST khi gặp 502 có thể phát lại refresh request không chủ ý. Cần cấu hình retry theo **giao thức refresh rotation**, không theo chính sách retry HTTP chung.

## 22. DPoP proof, replay window và grace: tránh nhầm nhiều “cửa sổ”

Một hệ thống dùng DPoP có thêm các hạn chế về thời gian và replay của **proof JWT**, ví dụ `iat`, `jti` và nonce nếu AS yêu cầu. Những giới hạn này **không đồng nhất** với grace của refresh token.

| Cơ chế | Cần bảo vệ điều gì? |
|---|---|
| Refresh rotation | Không để một refresh token cũ tạo nhiều lần transition hợp lệ. |
| Grace/retry handling | Có xử lý một duplicate request rất gần commit không; căn cứ xác minh gì? |
| DPoP proof replay prevention | Không để cùng một proof bị sao chép dùng lại ngoài chính sách. |
| Token lifetime | RT/family không còn hiệu lực sau deadline hoặc revocation. |

Một DPoP proof hợp lệ theo `iat`/`jti` không tự cho phép RT-A đã consumed được sử dụng lại. Nếu attacker có thể ký proof mới bằng **cùng khóa bị compromise**, AS vẫn phải dựa vào family state và reuse policy.

### 22.1. Ràng buộc Client/session không chỉ bằng User-Agent

IP, User-Agent, ngôn ngữ, vị trí địa lý và cookie có thể hỗ trợ anomaly detection, nhưng **không đủ** để chứng minh một request là duplicate của bên hợp lệ. Không bật bypass replay detection dựa duy nhất vào “giống thiết bị” từ những trường dễ giả mạo.

## 23. Mô hình đe dọa: kẻ tấn công có gì?

Khi đánh giá grace, phải nêu rõ attacker có thể sở hữu những tài sản nào.

| Attacker có | Nguy cơ khi có grace | Điều cần kiểm |
|---|---|---|
| Chỉ biết Client ID | Không đủ dùng RT nếu không có credential. | Không coi Client ID là bí mật xác thực. |
| Có bản sao Bearer RT-A | Có thể gửi request trong W sau rotation. | Strict mode hay sender constraint; không trả successor cho old RT đơn thuần. |
| Có RT-A và Idempotency-Key | Có thể giả retry cùng key. | Key không phải authentication; giới hạn replay response. |
| Có RT-A và Client secret chung | Có thể vượt Client authentication của backend. | Secret compromise response, binding, rotate credential, revoke family. |
| Có RT-A và DPoP private key | Có thể tạo proof mới dù sender constraint. | Reuse detection và incident policy vẫn cần. |
| Điều khiển một browser tab | Có thể tạo concurrent refresh hoặc lấy storage theo XSS. | BFF, XSS phòng vệ, coordination và session isolation. |
| Điều khiển một AS replica/đường cache | Có thể làm stale read/overwrite nếu trust boundary yếu. | CAS, version, least privilege và audit. |

### 23.1. Attacker dùng token cũ đúng trong W

Nếu chính sách cho RT-A “được dùng tiếp trong 3 giây”, attacker không cần giải mã token; chỉ cần **gửi RT-A thật nhanh**. Thời gian ngắn giảm cơ hội nhưng không làm cơ hội bằng 0, đặc biệt nếu attacker đã tự động hóa việc lạm dụng.

### 23.2. Attacker nhận được successor trong grace

Đây là trường hợp rất nguy hiểm: hệ thống vô tình dùng `RT-A` làm “vé lấy lại RT-B”. Nếu attacker nhận RT-B và Client cũng giữ RT-B, hai bên có thể tranh refresh sau đó. Rotation có thể phát hiện reuse trong tương lai, nhưng **lỗ hổng đã tạo khả năng tiếp cận successor**.

### 23.3. Grace làm mất tín hiệu security

Nếu hệ thống ghi nhận mọi reused RT trong grace như “normal retry”, SIEM không nhìn thấy một nhóm sự kiện bất thường. Ngay cả khi quyết định không thu hồi family trong một bounded window, **vẫn cần telemetry phân biệt retry, duplicate và suspected replay** theo mức độ cho phép.

## 24. Đánh giá rủi ro giữa ba chính sách

| Tiêu chí | Strict rotation | Bounded idempotent handling | Unconditional overlap |
|---|---|---|---|
| One-time transition | Rõ ràng. | Phải giữ được. | Dễ tạo nhánh nếu implementation sai. |
| Phát hiện reuse | Mạnh nhất trong mô hình bearer rotation. | Có thể suy giảm nếu phân loại retry sai. | Bị trì hoãn/bỏ qua trong W. |
| Khôi phục response bị mất | Kém, thường cần reauth. | Có thể tốt hơn với chứng cứ đủ mạnh và recovery protocol. | Tốt hơn về UX nhưng rủi ro lớn. |
| Độ phức tạp AS | Vừa phải. | Cao: idempotency, binding, result protection, consistency. | Tưởng đơn giản nhưng nhiều race/security traps. |
| Phù hợp public bearer Client | Cơ sở vững chắc. | Chỉ khi threat review rõ và không hạ chuẩn replay detection. | Thường là lựa chọn rủi ro, không nên mặc định. |
| Cần Client single-flight | Rất nên. | Vẫn cần. | Vẫn cần để tránh abuse và state divergence. |
| Audit/metrics | Reuse dễ nhận diện. | Phải phân biệt duplicate đã chứng minh và suspicious reuse. | Cần giám sát rủi ro bị bỏ qua trong W. |

**Hướng thiết kế ưu tiên:** sửa Client concurrency trước; dùng strict rotation kết hợp sender constraint khi phù hợp; chỉ cân nhắc retry grace đặc thù khi có threat model, tiêu chí chứng minh, chính sách không trả credential cho bên không tin cậy và kiểm thử mạnh. Không lấy “người dùng thường bị logout” làm lý do đủ để bỏ qua replay detection.

## 25. Case study: BFF nhiều replica và mobile Client

### 25.1. Kiến trúc

Hệ thống minh họa:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Web BFF Client: `tasks-web-bff`, confidential Client.
- Mobile Client: `tasks-mobile`, public Client dùng Authorization Code + PKCE.
- Access token: opaque, TTL 5 phút, audience Tasks API.
- Refresh token: rotation theo family, absolute expiry 30 ngày, idle timeout 7 ngày.
- RS xác minh opaque token qua introspection, có cache dương theo revocation SLO.

Các con số là **tình huống minh họa**, không phải tham số mặc định được tiêu chuẩn khuyến nghị.

### 25.2. Hai BFF replicas cùng refresh

```text
10:00:00.000  BFF-1 lấy RT-A cho session-42.
10:00:00.001  BFF-2 cũng lấy RT-A từ bản sao cache.
10:00:00.020  BFF-1 gửi refresh RT-A.
10:00:00.021  BFF-2 gửi refresh RT-A.
10:00:00.040  AS commit RT-A consumed, RT-B current.
10:00:00.042  BFF-2 tới AS sau commit.
```

Nếu AS strict rotation, request BFF-2 là reuse. AS không thể chắc chắn đây chỉ là duplicate của BFF-1, nhất là nếu credential bị compromise.

**Cách sửa gốc:** BFF dùng distributed single-flight và shared storage CAS theo session/family, tránh hai request refresh tới AS. Nếu Client architecture vẫn cần retry protocol, thiết kế phải được security review và không cho BFF-2 tạo RT-C chỉ bằng RT-A.

### 25.3. Mobile mất response

```text
Mobile gửi RT-M1.
AS commit RT-M1 -> RT-M2.
Network rớt, response RT-M2 không tới mobile.
Mobile chỉ còn RT-M1.
```

Mobile không thể tự tính RT-M2. Một grace cho phép RT-M1 lấy RT-M2 có thể cứu UX, nhưng **nếu attacker từng sao chép RT-M1 cũng có thể xin RT-M2**, rủi ro nghiêm trọng. AS có thể yêu cầu mobile reauthorize khi recovery không có bảo đảm đủ mạnh.

### 25.4. Reuse sau cửa sổ

Nếu RT-M1 được gửi lại sau khi đã consumed và sau retry deadline, AS xử lý theo reuse policy. Có thể thu hồi active family RT-M2 vì không biết request nào là legitimate.

Một hệ thống có sender constraint và đủ bằng chứng có thể đánh giá tình huống khác hơn, nhưng không được âm thầm bỏ qua sự kiện.

### 25.5. Khi người dùng/admin revoke family

Nếu mobile mất thiết bị, admin revoke family ngay giữa grace window. **Không được trả RT-M2 nữa**, kể cả khi request retry còn trong W. AS phải kiểm trạng thái family/grant ở quyết định cuối.

### 25.6. RS xử lý access token thế nào?

Tasks API chỉ nhận access token đúng audience/scope. Nó không nhận RT-M1/RT-M2 và không mở access-token grace theo refresh retry. Nếu family revoked có cascade lên access token, introspection mới có thể trả `active=false`; cache RS phải bị giới hạn theo SLO thu hồi.

## 26. Thiết kế kiểm thử: không chỉ happy path

### 26.1. Ma trận kiểm thử

| # | Tình huống | Kỳ vọng bảo mật |
|---|---|---|
| 1 | RT-A current, Client/grant đúng. | Một transition hợp lệ sang RT-B. |
| 2 | Hai request RT-A vào cùng AS instance. | Không tạo hai successor hợp lệ. |
| 3 | Hai request RT-A tới hai AS instances. | CAS/transaction chỉ cho một commit. |
| 4 | Request RT-A thứ hai sau commit, strict mode. | Reuse policy; không cấp RT-C. |
| 5 | Retry RT-A trong grace, không có chứng cứ cùng operation. | Từ chối; không phát successor. |
| 6 | Retry RT-A trong grace, chứng cứ idempotency được chấp nhận theo policy. | Không rotate lần nữa; response không tiết lộ RT-B cho unauthorized caller. |
| 7 | Retry ngay đúng `retry_deadline`. | Cửa sổ đã hết theo `now >= deadline`. |
| 8 | Retry sau deadline 1 ms. | Reuse policy, không gia hạn W. |
| 9 | Retry nhiều lần trong W. | Không kéo dài deadline, không tạo nhiều response successor. |
| 10 | Attacker biết RT-A, không biết idempotency key. | Không được nhận RT-B nhờ key tự tạo. |
| 11 | Attacker biết RT-A **và** key. | Không được nhận RT-B chỉ nhờ key. |
| 12 | Attacker có RT-A nhưng thiếu DPoP key theo binding. | AS từ chối proof/binding. |
| 13 | Attacker có cả RT-A và DPoP key. | Rotation/reuse policy vẫn bảo vệ; không coi sender constraint tuyệt đối. |
| 14 | Client secret sai, RT-A đúng. | `invalid_client`, không cấp token. |
| 15 | Token không đúng Client/grant. | Từ chối, không lộ token ownership. |
| 16 | RT-A đã bị revoke trong grace. | Không cấp, không trả cached successor. |
| 17 | Family hết absolute expiry trong grace. | Không cấp. |
| 18 | Family vượt idle timeout trong grace. | Không cấp. |
| 19 | Client disabled giữa hai request. | Không cấp dựa vào cached result cũ. |
| 20 | Scope yêu cầu mở rộng ngoài grant. | Không tăng quyền. |
| 21 | Resource/audience yêu cầu không được phép. | Không chuyển quyền sang API khác. |
| 22 | AS commit RT-A→RT-B rồi response mất. | Không tự accept RT-A; recovery theo policy. |
| 23 | AS crash trước commit. | Không trả token thành công; state không half-rotated. |
| 24 | AS crash sau commit, trước response. | RT-B là current; không sinh successor thứ hai khi retry. |
| 25 | DB unavailable và chỉ còn cache stale. | Fail closed, không quyết định current bằng dữ liệu cũ. |
| 26 | Redis replica chưa thấy RT-A consumed. | Atomic authoritative check chặn double-use. |
| 27 | Clock AS node lệch 2 giây. | Không kéo dài W ngoài policy; kiểm với clock/commit nguồn đáng tin. |
| 28 | Out-of-order refresh responses. | Client storage không overwrite token mới bằng token cũ. |
| 29 | Hai browser tabs cùng refresh. | Client coordination/single-flight giảm duplicate; AS vẫn chặn double-use. |
| 30 | BFF replica crash khi đang giữ distributed lock. | Lease/fencing và CAS cho phép recovery không tạo state sai. |
| 31 | Admin revoke family đồng thời refresh. | Thứ tự commit rõ; không cấp successor sau revoke boundary. |
| 32 | Grant bị thu hồi sau rotation. | Retry không phục hồi quyền đã revoke. |
| 33 | AS cache cũ ghi đè consumed marker. | Version/CAS ngăn hồi sinh RT-A. |
| 34 | Backup restore trước rotation. | Không phục hồi RT-A thành current nếu trạng thái consumed đáng tin đã tồn tại. |
| 35 | Introspection access token sau family revoke. | RS đáp ứng cascade/TTL theo SLO. |
| 36 | Client gửi refresh token tới RS. | RS từ chối sai token type/profile. |
| 37 | Client retry storm do 502 liên tục. | Backoff, rate limit, không phát vô hạn. |
| 38 | Observability dưới tải cao. | Ghi reason code, không log raw tokens/secret. |

### 26.2. Test race với barrier

```text
Arrange:
    Family F, RT-A CURRENT, generation 1

Task 1:
    enter refresh(RT-A)
    pause just before authoritative commit

Task 2:
    enter refresh(RT-A) on a different AS node

Release both:
    assert exactly one commit RT-A -> RT-B
    assert no second successor generation from RT-A
    assert replay policy applied to losing request
    assert family state/version monotonic
```

### 26.3. Test lost response

```text
AS commits consume RT-A and persist RT-B
Drop HTTP response after commit
Client retries RT-A

Strict mode:
    assert no RT-B is disclosed to replay solely via RT-A
    assert reuse handling follows configured policy

Reviewed idempotent mode:
    assert strong same-operation proof is required
    assert no new successor is created
    assert no response credential leaks across sender/client context
```

### 26.4. Test replay thật trong grace

Tạo một request từ attacker context có bản RT-A và thời điểm nằm trong W. Nếu hệ thống chỉ nhìn time window và cho phép, test phải **FAIL như một phát hiện security design risk**, không coi đó là expected happy path.

Nếu hệ thống cố ý cho overlap, test cần phản ánh rõ accepted residual risk, compensating controls và threat-model sign-off; không ẩn hành vi này dưới nhãn “retry recovery”.

## 27. Observability và cảnh báo khi có grace

Cần số liệu đủ phân biệt sự cố UX với dấu hiệu token compromise:

| Metric / audit | Tại sao cần |
|---|---|
| `refresh_rotation_success_total` | Theo dõi số transition hợp lệ. |
| `refresh_reuse_detected_total` | Đo các reused consumed tokens. |
| `refresh_duplicate_candidate_total` | Đo duplicate request gần commit. |
| `refresh_idempotent_retry_accepted_total` | Đếm retry được policy chấp nhận, không gộp với lần refresh mới. |
| `refresh_grace_window_reject_total` | Phát hiện requests quá hạn hoặc thiếu chứng cứ. |
| `refresh_family_revoked_on_reuse_total` | Đánh giá tác động security và UX. |
| `refresh_concurrent_conflict_total` | Tìm Client thực hiện refresh song song. |
| `refresh_network_ambiguous_total` | Ước lượng thất lạc response/timeout. |
| `refresh_sender_binding_failure_total` | Phát hiện DPoP/mTLS mismatch hoặc tấn công. |
| `refresh_store_cas_conflict_total` | Đo tranh chấp transaction, replication. |
| `refresh_absolute_idle_expired_total` | Phân biệt hết hạn tự nhiên với replay. |
| `refresh_reauth_required_total` | Đánh giá ảnh hưởng người dùng. |

**Không log raw refresh token, access token, Client secret, private key, JWT proof còn sống hoặc nguyên `Authorization` header.** Có thể dùng operation ID, family internal ID đã được phép hiển thị, state version, Client type, reason code và thời điểm UTC có kiểm soát quyền.

### 27.1. Cảnh báo cần ưu tiên

- Tỷ lệ reuse tăng mạnh sau một bản deploy Client hoặc AS.
- Một family có reused RT từ nhiều sender contexts trái policy.
- Idempotent retry accepted tăng bất thường mà Client concurrency không tăng tương ứng.
- Số lần rotation > 1 cho cùng token generation.
- Hệ thống trả RT successor cho request không đủ chứng cứ trong grace.
- Grace deadline bị kéo dài do retry liên tiếp.
- Revoke/expiry không chặn được requests trong retry window.
- AS failover khiến consumed state lùi version.

## 28. Checklist review thiết kế grace period

Trước khi triển khai, đội bảo mật và sản phẩm nên trả lời:

1. **Có thật cần grace tại AS không?** Đã thử single-flight và atomic client storage chưa?
2. **Client loại nào bị ảnh hưởng?** Public bearer, confidential backend, sender-constrained?
3. **Grace nghĩa chính xác là gì?** Chỉ phát hiện duplicate, trả cùng kết quả, hay chấp nhận RT cũ dùng lại?
4. **Ai được xem là cùng request?** Có chứng cứ cryptographic hay chỉ dựa IP/User-Agent/idempotency key?
5. **Có bao giờ trả RT-B cho bên chỉ biết RT-A không?** Nếu có, rủi ro rất cao.
6. **Một generation có thể sinh nhiều successor không?** Phải không, trừ mô hình đặc biệt được thiết kế với security reasoning tương ứng.
7. **W là bao nhiêu, bắt đầu và kết thúc thế nào?** Có dùng server commit timestamp và deadline bất biến không?
8. **Absolute/idle expiry và revocation có thắng grace không?** Phải có.
9. **Client/grant/sender binding có được kiểm lại không?** Phải có.
10. **AS transaction/CAS có ngăn double-use đa node không?** Kiểm bằng race tests.
11. **AS cache/replica stale có làm token cũ trở lại current không?** Phải ngăn.
12. **Mất response sau commit có giải pháp recovery an toàn không?** Nếu không, yêu cầu reauth.
13. **Sau reuse có revoke family không?** Quy tắc phát hiện và xử lý cần nhất quán.
14. **Có telemetry không lộ token không?** Phải phân biệt retry, suspicious replay và error.
15. **Có đánh giá sự phù hợp RFC 9700/profile đã cam kết không?** Không gắn nhãn compliant chỉ dựa vào ý định.
16. **Có quy trình giảm/loại grace nếu bị khai thác không?** Cấu hình, rollout và rollback phải được thử.
17. **RS có vẫn kiểm opaque access token qua introspection, audience/scope/hạn không?** Không được chịu tác động bởi grace của refresh grant.

## 29. Các hiểu lầm dễ gây lỗ hổng

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Grace period là yêu cầu của OAuth 2.0.” | Không có một W chuẩn bắt buộc trong RFC 6749/9700. |
| “Cho RT-A sống 5 giây nữa hoàn toàn an toàn.” | Attacker có RT-A cũng có thể dùng trong W. |
| “Grace chỉ áp dụng với request của người dùng hợp lệ.” | AS có thể không phân biệt legitimate retry và malicious replay. |
| “Có Client ID giống nhau là cùng bên gửi.” | Client ID không phải chứng cứ cryptographic; secret cũng có thể bị lộ. |
| “Idempotency-Key làm RT-A cũ an toàn.” | Key không phải authentication; có thể bị sao chép hoặc tự tạo. |
| “Có RT-A thì trả lại RT-B để khôi phục UX.” | Có thể trao successor cho attacker đã đánh cắp RT-A. |
| “Grace cho phép rotate RT-A thành RT-C lần nữa.” | Tạo nhiều successor phá vỡ one-time transition và phát hiện replay. |
| “Retry làm reset grace timer.” | Deadline phải cố định theo commit; không trượt vô hạn. |
| “PKCE bảo vệ RT-A bị đánh cắp.” | PKCE bảo vệ authorization code, không thay sender constraint/rotation của refresh token. |
| “DPoP/mTLS khiến mọi retry an toàn.” | Khóa có thể bị compromise; vẫn cần family state và replay protection. |
| “Redis cache hit RT-A active đủ để rotate.” | Cần authoritative atomic state transition. |
| “AS lỗi thì cho RT-A cũ qua grace.” | Outage không phải chứng cứ token hợp lệ; fail closed. |
| “Grace có thể vượt absolute deadline.” | Expiration/grant revocation là ranh giới cứng. |
| “Grace làm access token cũ tiếp tục dùng được.” | RS xác minh access token độc lập; không kéo dài expiration. |
| “Mọi timeout đều phải retry ngay.” | Có thể đã commit; retry có nguy cơ thành reuse. |
| “Response đến sau thì ghi token mới nhất.” | Thứ tự response không bảo đảm generation; cần version/CAS. |
| “Reused token trong grace không cần log.” | Có thể là attacker; telemetry vẫn cần có giới hạn quyền. |

## 30. Câu hỏi tự kiểm tra

**1.** AS đã commit RT-A → RT-B nhưng Client mất response. Vì sao retry RT-A có thể bị xem là replay?  
**Trả lời:** RT-A đã consumed; AS chỉ thấy token cũ xuất hiện lại. Nó không luôn phân biệt được request hợp lệ do mất mạng với attacker đã sao chép RT-A.

**2.** Grace period có phải tham số tiêu chuẩn bắt buộc của OAuth 2.0 không?  
**Trả lời:** Không. RFC 9700 mô tả refresh token rotation và replay detection nhưng không định nghĩa một thời gian mặc định cho phép reuse RT cũ.

**3.** Nếu RT-A được chấp nhận tự do thêm 10 giây sau rotation, rủi ro là gì?  
**Trả lời:** Attacker sở hữu RT-A có thể lợi dụng 10 giây đó để xin token mới, đồng thời khiến phát hiện replay bị suy yếu.

**4.** Có thể coi `Idempotency-Key` là bằng chứng Client hợp lệ không?  
**Trả lời:** Không. Key là công cụ gắn request; không phải credential, và có thể bị sao chép/replay.

**5.** Khi một retry được công nhận theo policy, AS có được tạo RT-C từ RT-A không?  
**Trả lời:** Không nên. Idempotency phải giữ **một transition** của RT-A; không tạo một successor độc lập thứ hai.

**6.** RT-A đã consumed, nhưng family vừa bị admin revoke trong W. Có được trả RT-B từ cached response không?  
**Trả lời:** Không. Revocation thắng mọi ngoại lệ retry; không phát hoặc tiết lộ credential của family đã bị thu hồi.

**7.** PKCE có tự bảo vệ refresh token trên SPA sau khi code exchange hoàn thành không?  
**Trả lời:** Không. Cần chính sách rotation hoặc sender constraint và storage/architecture an toàn theo loại Client.

**8.** Hai BFF pods dùng cùng RT-A. Mutex trong pod A đã giải quyết cạnh tranh chưa?  
**Trả lời:** Chưa. Cần phối hợp giữa pods và CAS/shared store; AS vẫn phải thực thi one-time consumption.

**9.** Một AS replica đọc RT-A active từ Redis cũ sau khi node khác đã commit RT-B. Điều gì phải ngăn nó phát RT-C?  
**Trả lời:** Authoritative transaction/CAS/version và consistency routing, không dựa vào cache hit hoặc grace.

**10.** Token family còn 1 giây tới absolute expiry, W còn 5 giây. Có được refresh sau absolute deadline không?  
**Trả lời:** Không. Grace không kéo dài family lifetime.

**11.** Với access token opaque đã hết `exp`, RS có cho phép thêm W giây vì refresh token đang retry không?  
**Trả lời:** Không. RS validation là độc lập; opaque access token phải được kiểm qua introspection/metadata tin cậy và expiration.

**12.** Attacker có RT-A nhưng không có DPoP private key khi AS yêu cầu binding. Có thể dùng RT-A không?  
**Trả lời:** Không nếu AS triển khai và kiểm proof đúng. Tuy vậy nếu cả RT-A lẫn khóa bị compromise, rotation/reuse detection vẫn cần thiết.

**13.** Vì sao “đã xác nhận same IP/User-Agent” không đủ để trả RT-B?  
**Trả lời:** Những thuộc tính này có thể bị chia sẻ/giả mạo và không chứng minh cùng giao dịch hay possession khóa hợp lệ.

**14.** Mất response sau commit có luôn giải quyết an toàn được không?  
**Trả lời:** Không. Trong một số trường hợp reauthorization là lựa chọn đúng nếu không thể khôi phục successor mà không làm lộ credential.

## 31. Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, ràng buộc Client, token response và lỗi `invalid_grant`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): yêu cầu an toàn cho refresh token, rotation và sender constraint, phát hiện replay, giới hạn expiry.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu hóa refresh/access token, tác động tới token liên quan.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE cho Authorization Code; không thay protection của refresh token bị đánh cắp.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS xác minh opaque access token qua `active` và metadata, phân biệt với refresh token rotation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access token và lỗi RS, không gửi refresh token như access token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication và sender constraint khi sử dụng mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): chứng cứ sở hữu khóa, replay protection và ràng buộc token với sender.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn access token theo resource/audience mà AS phê duyệt.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): xác minh JWT access token ở RS, khác với trạng thái refresh token family tại AS.

**Tổng kết:** **Grace period** trong refresh token rotation là cơ chế tùy chọn nhằm xử lý tình huống retry/duplicate sát thời điểm AS đã tiêu thụ refresh token. Một thiết kế an toàn phải giữ **atomic one-time transition, Client/grant/sender binding, absolute/idle expiry, revocation, replay detection và giới hạn thời gian bất biến**. Đặc biệt, **không được mặc định trả refresh token kế nhiệm cho người chỉ nắm token cũ**, vì đó có thể là attacker. Cải thiện Client bằng **single-flight, lưu token atomically và chống out-of-order responses** thường an toàn hơn mở rộng cửa sổ chấp nhận RT cũ. Sau refresh, RS vẫn xác minh **opaque access token** qua introspection và kiểm audience, scope, thời hạn, trạng thái thu hồi, quyền trên tài nguyên như bình thường.
