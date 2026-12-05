# Expiring token: xử lý access token sắp hết hạn trong OAuth 2.0

Một access token có thể **đang hoạt động ở thời điểm hiện tại** nhưng sẽ **hết hạn chỉ vài giây sau**. Tình huống này được gọi là **expiring token** — token **sắp hết hạn**, khác với **expired token** — token **đã hết hạn**. Nếu client cứ gửi token cho đến sát giây cuối, ứng dụng có thể gặp lỗi `401 invalid_token` giữa lúc tải trang, gọi nhiều API song song hoặc chạy một tác vụ dài. Nhưng nếu refresh quá sớm hoặc quá nhiều, Authorization Server có thể bị quá tải, refresh token bị sử dụng lặp và phát sinh rủi ro bảo mật.

Trong hệ thống **opaque access token** của OAuth 2.0, không thể xác định thời hạn bằng cách giải mã chuỗi access token. **Client** thường dựa vào `expires_in` từ token endpoint và trạng thái phiên; **Resource Server (RS)** xác minh hiệu lực qua **OAuth 2.0 Token Introspection (RFC 7662)**, dùng `active` và các metadata đáng tin như `exp` nếu được cung cấp. Với JWT access token, RS có thể kiểm tra claim `exp` sau khi xác minh chữ ký và những điều kiện bắt buộc khác.

Bài **“Expiring token”** thuộc chương **Expiration** hướng dẫn cách phân biệt sắp hết hạn/đã hết hạn, tính thời điểm refresh an toàn, xử lý đồng thời giữa nhiều request/replica, ràng buộc cache introspection với thời hạn, quản lý refresh token rotation và xử lý khi Authorization Server không khả dụng. Mục tiêu là duy trì trải nghiệm ổn định **mà không nới lỏng điều kiện bảo mật**.

> **Nguyên tắc trung tâm:** Client có thể **chủ động lấy access token mới trước khi token cũ hết hạn**, nhưng Resource Server phải **từ chối token đã hết hiệu lực**. Thời hạn token không thể được gia hạn chỉ bằng cách tăng TTL cache hoặc sửa đồng hồ phía client.

## 1. “Expiring” khác “expired” như thế nào?

Giả sử một opaque access token được AS phát hành lúc **10:00:00**, có thời hạn **300 giây**. Khi đó:

| Mốc thời gian | Trạng thái xét theo thời hạn | Hành động phù hợp |
| --- | --- | --- |
| 10:00:00 | Token mới cấp, còn 300 giây | Client có thể sử dụng |
| 10:04:00 | Còn 60 giây | Client có thể chuẩn bị refresh theo chính sách |
| 10:04:45 | Còn 15 giây | Token **expiring**; tránh gửi request mới có rủi ro vượt hạn |
| 10:05:00 | Đạt mốc hết hạn | Token **expired** theo thời hạn |
| Sau 10:05:00 | Đã hết hạn | Không trình token cũ để kỳ vọng được chấp nhận |

Các mốc trên chỉ là **ví dụ**; OAuth 2.0 không quy định mọi access token phải sống 5 phút, hoặc phải refresh đúng 60 giây trước hạn.

Cần phân biệt ba câu hỏi độc lập:

1. **Còn thời hạn?** Chưa tới thời điểm hết hạn của token.
2. **Còn hoạt động?** AS chưa thu hồi hoặc vô hiệu hóa token theo chính sách.
3. **Được phép dùng cho request?** Token có audience, scope, subject/client và các quyền tài nguyên cần thiết.

Token còn 4 phút nhưng **đã bị thu hồi** vẫn phải bị từ chối. Token còn 4 phút và active nhưng audience Billing cũng không được chấp nhận tại Orders API. Ngược lại, một access token sắp hết hạn vẫn có thể hợp lệ **tại thời điểm kiểm tra** nếu tất cả điều kiện khác thỏa mãn.

### 1.1. Sơ đồ vòng đời

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Active: Token bắt đầu có hiệu lực
    Active --> Expiring: Còn ít thời gian theo ngưỡng client
    Expiring --> Expired: Đạt mốc hết hạn
    Active --> Revoked: AS thu hồi trước hạn
    Expiring --> Revoked: AS thu hồi trước hạn
    Expired --> [*]
    Revoked --> [*]
    note right of Expiring: Expiring là trạng thái theo chính sách client
    note right of Revoked: Revoke và expire là hai nguyên nhân khác nhau
```

**Expiring không phải trạng thái giao thức bắt buộc.** Đây là một **ngưỡng vận hành do client xác định** để chuẩn bị lấy token mới. AS không nhất thiết có trạng thái lưu trữ tên là `EXPIRING`.

## 2. Phân biệt `expires_in`, `exp`, `iat` và `nbf`

Khi làm việc với expiration, dễ nhầm **thời lượng** và **thời điểm tuyệt đối**.

| Thuộc tính | Nơi thường thấy | Ý nghĩa | Đơn vị |
| --- | --- | --- | --- |
| **`expires_in`** | OAuth token endpoint response | Thời gian access token có hiệu lực, ví dụ `300` | **Giây** |
| **`exp`** | Introspection metadata nếu AS trả; JWT claim | Mốc hết hạn tuyệt đối (*expiration time*) | **Unix seconds / NumericDate** |
| **`iat`** | JWT hoặc introspection metadata khi có | Thời điểm token được phát hành | Unix seconds |
| **`nbf`** | JWT hoặc metadata nếu có | Thời điểm trước đó token chưa được chấp nhận | Unix seconds |
| **`active`** | Introspection response | AS đánh giá token đang hoạt động theo ngữ cảnh | Boolean |

### 2.1. Ví dụ `expires_in` ở token endpoint

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "opq_6hP9...opaque-value...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

**`expires_in: 300` không phải Unix timestamp.** Nó biểu thị khoảng thời gian **300 giây**, không phải “ngày 1/1/1970 cộng 300 giây”. Theo RFC 6749, `expires_in` được **khuyến nghị** có trong token response; nếu không có, AS phải cung cấp thời hạn theo phương tiện khác hoặc client cần có hợp đồng cụ thể.

Client nên dùng giá trị đã được AS công bố, thay vì tự mặc định mọi token đều có TTL bằng nhau.

### 2.2. Ví dụ `exp` trong introspection response

RS có thể nhận:

```json
{
  "active": true,
  "token_type": "Bearer",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Giả sử đồng hồ đáng tin của RS đọc:

```text
nowEpochSeconds = 1893455700
exp             = 1893456000
remaining       = exp - nowEpochSeconds = 300 giây
```

`exp` có ý nghĩa là **mốc tuyệt đối**, khác `expires_in`. Trong JWT, RFC 7519 quy định token **không được chấp nhận tại hoặc sau `exp`** (có thể áp dụng một độ lệch đồng hồ nhỏ theo chính sách). Khi dùng opaque token, AS thường xét expiration khi xác định `active`; RS vẫn cần tôn trọng những giới hạn thời gian trong hợp đồng và không dùng cache tích cực vượt hạn token.

### 2.3. `exp` không bắt buộc có mặt trong introspection

**RFC 7662 yêu cầu `active` trong phản hồi introspection thành công**; `exp`, `scope`, `aud` và các metadata khác là các trường tùy chọn. Vì thế:

```json
{"active": true}
```

có thể là một phản hồi introspection hợp lệ về cấu trúc, **nhưng chưa chắc đủ dữ liệu** cho RS áp dụng chính sách về audience, scope và cache.

Nếu API yêu cầu `exp` để giới hạn cache nhưng AS không trả, có hai cách an toàn:

- Dùng **TTL introspection hữu hạn** theo chính sách AS–RS, hoặc **không cache** kết quả tích cực trên đường nhạy cảm.
- Thống nhất với AS cung cấp `exp` hay một bảo đảm tin cậy tương đương nếu cần đáp ứng SLO thu hồi/hạn dùng chính xác.

**Không tự giải mã opaque token để bịa ra `exp` hoặc lấy từ phần chuỗi trông giống Base64/JWT.**

## 3. Ai chịu trách nhiệm với token sắp hết hạn?

**Authorization Server** xác định thời hạn khi cấp token, kiểm tra policy và quản lý khả năng thu hồi. **Client** quyết định lúc nào nên xin token mới để tránh trải nghiệm gián đoạn. **Resource Server** quyết định có chấp nhận token tại thời điểm xử lý request theo chứng cứ tin cậy hay không.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    C->>AS: POST /token
    AS-->>C: opaque access token + expires_in=300
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: Introspection khi cần
    AS-->>RS: active=true, aud, scope, exp
    RS-->>C: 200 nếu đủ quyền
    Note over C: Token gần hết hạn theo ngưỡng client
    C->>AS: Xin access token mới bằng grant được phép
    AS-->>C: Access token mới (và RT mới nếu rotate)
    C->>RS: Request mới bằng access token mới
```

Quan trọng: không phải lúc nào client cũng có refresh token. Với **client credentials**, client có thể yêu cầu access token mới bằng client authentication. Với **Authorization Code + PKCE**, việc cấp token tiếp theo phụ thuộc refresh token và chính sách AS hoặc cần authorization lại.

### 3.1. Đừng coi countdown của client là nguồn thẩm quyền

Client có thể có timer dự kiến token hết hạn sau 20 giây, nhưng AS có thể đã **thu hồi token** hoặc thay chính sách ngay lúc đó. Browser/mobile cũng có thể có đồng hồ lệch hoặc bị pause. Client dùng countdown để **tối ưu trải nghiệm**, không để quyết định token có được RS chấp nhận.

## 4. Chọn thời điểm refresh trước hạn

Không nên chờ đúng giây `expires_in` về 0 rồi mới xin token mới. Round trip mạng, thời gian xử lý AS, độ trễ queue và đồng hồ lệch có thể làm token hết hạn trước khi request cuối tới RS.

Một cách tiếp cận là sử dụng **safety window**:

```text
remainingLifetime = estimatedExpiration - currentTime

if remainingLifetime <= refreshWindow:
    acquireNewAccessToken()
else:
    reuseCurrentToken()
```

Ví dụ token TTL 300 giây và refresh window 45 giây:

```text
T0         = 10:00:00  nhận token
T_refresh  = 10:04:15  bắt đầu xin token mới
T_expire   = 10:05:00  token cũ không còn hợp lệ theo hạn
```

**45 giây chỉ là lựa chọn minh họa**, không phải giá trị bắt buộc của OAuth.

### 4.1. Những yếu tố quyết định refresh window

- **P95/P99 thời gian tới AS**: gọi token endpoint mất bao lâu khi hệ thống tải cao?
- **Thời gian còn lại khi request đến RS**: cần tính network latency và queue time.
- **Clock skew và độ chính xác đồng hồ**: node client/AS/RS có đồng bộ không?
- **TTL token**: không dùng cửa sổ 60 giây cho token chỉ sống 30 giây mà không xử lý trường hợp đặc biệt.
- **Loại client**: BFF, batch worker, server-to-server, SPA background tab có hành vi khác nhau.
- **Tải hệ thống**: nhiều client cùng refresh một mốc có thể gây thundering herd.
- **Yêu cầu dữ liệu/tác vụ**: tác vụ dài hoặc thao tác nhạy cảm có thể đòi bảo đảm token còn hợp lệ ở thời điểm bắt đầu xử lý.

Một thiết kế có thể chọn cửa sổ dựa trên **tỉ lệ TTL với giới hạn min/max** và **jitter hữu hạn** để phân tán tải. Không dùng một công thức chung khiến mọi token vừa cấp đã lập tức bị coi “sắp hết hạn”.

### 4.2. Ví dụ chọn thời điểm refresh

```text
function refreshLeadTime(tokenTtlSeconds):
    if tokenTtlSeconds <= 0:
        return IMMEDIATE_REFRESH_OR_REAUTH

    // Policy minh họa: 10% TTL, tối thiểu 5s, tối đa 60s.
    lead = min(60, max(5, tokenTtlSeconds * 0.10))

    // Không đặt lead >= toàn bộ TTL.
    return min(lead, tokenTtlSeconds * 0.5)
```

Hàm trên chỉ là ví dụ. Hệ thống thật phải đo latency, chọn ngưỡng phù hợp độ tin cậy AS, tránh refresh liên tục nếu token TTL rất ngắn và xử lý trường hợp refresh token không còn hiệu lực.

## 5. Tính deadline an toàn khi có clock skew và network latency

Giả sử client ghi nhận token response sau một request dài 2 giây. Nếu client chỉ lấy `responseReceivedAt + expires_in` làm hạn tuyệt đối, nó có thể **ước tính hơi muộn** so với lúc AS bắt đầu tính TTL.

Cách bảo thủ hơn:

```text
requestStartMonotonic = monotonicClock.now()
response = callTokenEndpoint()

ttl = response.expires_in
safety = chosenRefreshLeadTime + networkAndClockAllowance
refreshDeadlineMonotonic = requestStartMonotonic + max(0, ttl - safety)
```

Cần phân biệt hai loại đồng hồ:

- **Wall clock / Unix time**: dùng để so sánh `exp` trong metadata/JWT; cần đồng bộ NTP và xử lý clock skew phù hợp.
- **Monotonic clock**: dùng đo thời lượng từ lúc nhận hoặc yêu cầu token trong cùng process, ít bị ảnh hưởng bởi việc đồng hồ hệ thống bị chỉnh.

Nếu process restart, không thể mang nguyên một giá trị monotonic clock sang process mới như Unix timestamp. Một cache chia sẻ giữa các process/region cần **lưu expiration metadata thích hợp** và áp dụng cách tính TTL tin cậy riêng. Đừng tự dùng một deadline tính ở process A như deadline monotonic của process B.

### 5.1. Không nới hạn token để “bù” clock skew tùy tiện

Với JWT, xác minh `exp` có thể cho phép **clock skew nhỏ** theo chính sách, nhưng việc tăng leeway quá lớn mở rộng thời gian chấp nhận token. Với opaque token, AS là nguồn đánh giá trạng thái, còn RS không nên **cache hoặc giả định token còn hợp lệ sau hạn đã biết**.

Nguyên tắc an toàn: **client refresh sớm để tránh rủi ro**, thay vì **Resource Server cho phép token expired trễ hơn vô hạn**.

## 6. Kiểm tra expiring token trong BFF và service-to-service

Một **Backend for Frontend (BFF)** có thể giữ access token và refresh token trong server-side token store. Khi browser gọi BFF bằng session cookie, BFF chọn token còn đủ thời gian và audience/scope tương ứng.

Pseudocode:

```text
function getTokenForOrders(session):
    entry = tokenStore.get(session, audience="Orders")

    if entry exists and entry.hasSufficientRemainingLifetime():
        return entry.accessToken

    return singleFlightRefresh(session, audience="Orders")
```

Điểm quan trọng:

1. Browser **không cần cầm Bearer token** nếu BFF có thể gọi RS thay nó.
2. Token store phải phân tách theo session/client, audience, scope và quyền truy cập.
3. Refresh phải được **đồng bộ giữa các request cùng session**, tránh dùng lại refresh token cũ.
4. Nếu không thể lấy token mới an toàn, không trả dữ liệu như thể request đã được cấp quyền.
5. Chỉ forward token tới **backend destination đã được allowlist**, tránh open proxy làm lộ token.

### 6.1. Client credentials: không cần refresh token

Một service chạy batch có thể sử dụng:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

Khi access token sắp hết hạn, service có thể **yêu cầu access token mới bằng `client_credentials`**, nếu credential và policy còn hợp lệ. **Không giả định mọi grant đều được cấp refresh token**; với client credentials, refresh token thường không được cấp theo khuyến nghị RFC 6749.

Credential dùng gọi AS cũng cần quản lý vòng đời và rotation riêng. Đổi client secret **không đồng nghĩa** thay đổi hạn của access token cũ; AS/RS vẫn đánh giá token cũ theo trạng thái và policy.

## 7. SPA và browser tab bị pause: không dựa hoàn toàn vào timer

Browser có thể đưa tab vào background, giới hạn timer, sleep máy hoặc khôi phục từ session restore. Vì vậy một `setTimeout` đặt đúng thời điểm refresh **không bảo đảm callback thực thi đúng giờ**.

Hướng xử lý:

- Khi ứng dụng **khởi chạy, resume, tab trở lại foreground hoặc ngay trước API call**, đánh giá lại thời gian sống ước tính.
- Không chỉ dựa vào scheduled timer; có **on-demand freshness check**.
- Tránh nhiều tab thực hiện refresh cùng lúc.
- Nếu refresh token đã hết hạn hoặc grant không còn hợp lệ, thực hiện authorization flow mới khi cần; không retry token cũ vô hạn.
- Với public browser client, áp dụng **Authorization Code + PKCE**, không nhúng client secret trong JavaScript.
- Giảm khả năng lộ access/refresh token qua XSS; cân nhắc BFF giữ token ở server khi có thể.

### 7.1. Không nhầm token expiring với user session expired

SPA có thể còn phiên đăng nhập với Identity Provider nhưng access token Orders đã hết hạn; BFF có thể còn cookie session nhưng access token trong token store đã hết hạn. **Session và access token có vòng đời khác nhau**.

Ngược lại, access token chưa hết hạn không có nghĩa người dùng vẫn còn session hoặc được dùng token bất chấp logout/grant revocation.

## 8. Refresh token rotation và nguy cơ request đồng thời

Theo **RFC 9700 — OAuth 2.0 Security Best Current Practice**, refresh token cấp cho public client phải có bảo vệ replay phù hợp như **sender-constrained refresh token** hoặc **refresh token rotation**. Khi rotation, sử dụng một refresh token thành công có thể khiến AS vô hiệu hóa token đó và cấp refresh token mới.

Ví dụ:

```text
Access token AT1 gần hết hạn
Refresh token RT1 đang hợp lệ

Request A gửi RT1 tới AS
    -> AS cấp AT2 + RT2
    -> RT1 không còn được dùng lại

Request B đồng thời gửi RT1
    -> AS phát hiện token cũ/reuse theo policy
    -> Có thể kích hoạt xử lý token family hoặc grant
```

**Nếu hai luồng dùng cùng RT1, đó không đơn giản là lỗi có thể retry vô hạn.** Hành vi chính xác khi reuse phụ thuộc AS, nhưng có thể dẫn đến thu hồi token family và yêu cầu authorization lại.

### 8.1. Single-flight refresh trong một instance

Ý tưởng pseudocode:

```text
inFlightRefreshBySession = Map()

function getFreshToken(sessionId):
    entry = tokenStore.get(sessionId)
    if tokenHasEnoughLifetime(entry):
        return entry.accessToken

    if inFlightRefreshBySession has sessionId:
        return await inFlightRefreshBySession[sessionId]

    promise = refreshWithCurrentTokenVersion(sessionId)
    inFlightRefreshBySession[sessionId] = promise
    try:
        return await promise
    finally:
        if inFlightRefreshBySession[sessionId] == promise:
            delete inFlightRefreshBySession[sessionId]
```

Đây là mô hình cho **một process**. Với BFF chạy nhiều replica, cần thêm **distributed coordination**, lock/lease hoặc cơ chế versioned compare-and-swap theo token family. Một map trong memory của một instance **không bảo vệ các instance khác**.

### 8.2. Cập nhật refresh token phải nguyên tử

Giả sử AS trả AT2 và RT2 nhưng client **lưu AT2 thành công, lưu RT2 thất bại**. Lần refresh tiếp theo sẽ thử dùng RT1 đã vô hiệu hóa, có thể kích hoạt reuse detection.

Cần thiết kế:

1. Bảo vệ kho refresh token bằng transaction hoặc cơ chế **atomic version update**.
2. Đánh dấu phiên bản RT đã sử dụng, chỉ một worker được quyền gửi RT cũ.
3. Nếu có lỗi mạng **sau khi AS đã xử lý refresh nhưng trước khi client nhận response**, không tự phát lại RT1 vô hạn; trạng thái có thể không chắc chắn.
4. Thực hiện khôi phục an toàn theo chính sách AS: tái ủy quyền hoặc quy trình client có thể sử dụng.
5. Không ghi RT vào logs, tracing, error response hoặc message queue không bảo vệ.

### 8.3. Thundering herd khi nhiều client hết hạn cùng lúc

Nếu hàng chục nghìn client được cấp token cùng thời điểm, tất cả có thể refresh đúng `T-60s`. Giải pháp:

- Dùng **jitter nhỏ có giới hạn** trong refresh window.
- Giới hạn concurrency, backoff cho lỗi tạm thời và áp dụng circuit breaker phù hợp.
- Tái sử dụng token còn đủ lifetime khi hợp lệ; không refresh cho mọi request.
- Theo dõi tỉ lệ token endpoint requests, lỗi `invalid_grant`, latency và tải AS.
- Không phát lại request refresh theo cách vi phạm rotation/replay policy.

## 9. Khi request đang chạy mà token hết hạn

Một request gửi token còn 5 giây hiệu lực có thể đến RS sau 2 giây; RS kiểm tra và chấp nhận hoặc từ chối dựa trên chính sách tại thời điểm xác minh. Đối với tác vụ xử lý rất dài, token có thể hết hạn **trong khi công việc đang chạy**.

OAuth **không có quy tắc chung** rằng mọi RS phải lập tức hủy một tác vụ đã được xác thực nếu token hết hạn giữa chừng. Cần định nghĩa chính sách theo loại thao tác:

| Tình huống | Cách tiếp cận |
| --- | --- |
| Request GET ngắn, token còn hạn khi RS xác minh | Xác minh/authorize request như bình thường |
| Request đến RS sau khi token hết hạn | Từ chối token |
| Tác vụ kéo dài nhiều phút/giờ | Xác thực khi bắt đầu; có thể kiểm tra lại quyền ở điểm nhạy cảm theo policy |
| Job bất đồng bộ sau khi trả 202 | Dùng identity/grant, job authorization và credential riêng đúng phạm vi; không lưu token cũ vô hạn |
| Download/stream dài | Có chính sách về điểm bắt đầu, timeout, quyền thu hồi và bảo vệ stream |
| Retry sau 401 ở request ghi | Không phát lại mù quáng thao tác có side effect; dùng idempotency key/transaction semantics |

**Không gửi trước token sắp hết hạn chỉ để hy vọng RS sẽ “cho qua”**. Client nên refresh sớm và có chiến lược nếu một request đã đến ranh giới hạn.

## 10. Phản hồi 401: khi nào nên refresh rồi thử lại?

Theo **RFC 6750**, RS có thể trả `401 Unauthorized` và Bearer challenge nếu token đã hết hạn hoặc không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Nhưng **401 không phải lúc nào cũng nghĩa là chỉ cần refresh**. Token có thể bị thu hồi, sai audience, không còn grant hoặc bị từ chối bởi sender constraint. Client cần giới hạn cơ chế xử lý.

Một chiến lược client:

1. Phát hiện `401` và xem xét Bearer error theo hợp đồng.
2. Nếu token có thể đã hết hạn và **client có cách xin token mới hợp lệ**, thực hiện một lần refresh/acquire có điều phối.
3. Chỉ retry request khi an toàn, token mới đúng audience/scope và không vượt số lần retry cho phép.
4. Nếu token request trả `invalid_grant` hoặc refresh token không còn hợp lệ, ngừng retry và thực hiện authorization lại nếu thích hợp.
5. Nếu RS liên tục từ chối token mới, **dừng vòng lặp** và báo lỗi rõ ràng.
6. Với **POST/PUT/PATCH/DELETE**, đánh giá idempotency/replay safety trước khi retry; đừng tự lặp một thanh toán hoặc thao tác có tác động kép.

### 10.1. Phân biệt 401, 403 và 503

| Kết quả | Ý nghĩa thường gặp | Hành động phù hợp |
| --- | --- | --- |
| **401 + `invalid_token`** | Token không được chấp nhận (hết hạn, thu hồi hoặc nguyên nhân khác) | Chỉ xin token mới nếu có grant hợp lệ; retry giới hạn |
| **403 + `insufficient_scope`** | Token thiếu quyền thao tác | Không refresh cùng scope vô hạn; cần quyền hợp lệ |
| **403/404 theo policy đối tượng** | Chủ thể không có quyền dữ liệu | Không cố refresh để vượt quyền |
| **503 từ RS** | Introspection/AS hoặc dependency xác minh không khả dụng | Retry có backoff nếu phù hợp; không kết luận người dùng hết phiên |
| **400 + `invalid_grant` từ token endpoint** | Grant/refresh token không hợp lệ theo AS | Ngừng lặp refresh, xử lý phiên/ủy quyền lại |
| **401/403 từ introspection endpoint** | Caller RS có thể không xác thực/được phân quyền | Lỗi tích hợp phía RS, không phải token client tự nhiên inactive |

Không có một mapping HTTP duy nhất cho mọi triển khai; cần tuân theo RFC và hợp đồng API cụ thể, đồng thời **không che giấu lỗi dependency bằng cách cho phép request**.

## 11. Resource Server xác minh opaque access token gần hết hạn

Với opaque token, RS thường nhận:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_6hP9...opaque-value...
```

RS gọi introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_6hP9...opaque-value...&token_type_hint=access_token
```

Phản hồi khi đang active:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Phản hồi khi không hoạt động có thể tối giản:

```json
{"active": false}
```

RS cần kiểm tra:

- Response từ **AS đáng tin**, qua HTTPS và xác thực caller introspection.
- `active` phải là **JSON boolean `true`**, không phải chuỗi `"true"` hoặc HTTP 200 đơn thuần.
- **Audience** đúng Resource Server hiện tại, không chỉ cùng issuer.
- **Scope** đủ cho route và đúng phần tử, không substring.
- **Thời hạn** còn chấp nhận được theo AS/RS contract; nếu `exp` có mặt, không dùng kết quả vượt hạn.
- **Sender constraint** (mTLS/DPoP) nếu token/profile yêu cầu.
- **Quyền đối tượng/tenant** hiện thời, không suy từ scope rằng có thể đọc mọi dữ liệu.

**`active: true` không thay thế kiểm tra thời hạn, audience, scope và quyền trên tài nguyên.** Một token gần `exp` có thể phù hợp để hoàn thành request ngắn, nhưng RS không tự bảo đảm token đó sẽ được chấp nhận ở request tiếp theo.

### 11.1. JWT access token khác ở đâu?

Đối với **JWT access token có chữ ký (JWS)**, RS có thể kiểm tra offline:

```text
verify signature + trusted issuer + audience + token profile
AND now < exp (theo clock-skew policy)
AND token not before its valid time
AND scope + request authorization
```

Giải mã Base64URL payload mà **không verify chữ ký** không phải validation. JWT offline có lợi thế tránh gọi AS cho mỗi request, nhưng **không tự nhận biết revoke trước `exp`** nếu thiếu cơ chế trạng thái/denylist bổ sung.

| Đặc điểm | Opaque access token | JWT access token dạng JWS |
| --- | --- | --- |
| Client biết khi nào sắp hết hạn | `expires_in` hoặc hợp đồng AS | `expires_in`; có thể biết claim nhưng không tự tin claims chưa verify |
| RS chứng minh trạng thái | Introspection/lookup tin cậy | Chữ ký + claims + chính sách; có thể thêm trạng thái |
| RS biết expiration | `active` và metadata `exp` nếu AS cung cấp | Claim `exp` đã được verify |
| Revoke trước hạn | Introspection mới có thể thấy inactive | Chữ ký/`exp` offline không tự thấy revoke |
| Nguy cơ cache | Metadata `active` stale | JWKS/profile cache và state/revocation policy |
| Scope/audience/đối tượng | Luôn cần kiểm tra | Luôn cần kiểm tra |

## 12. Introspection cache khi token sắp hết hạn

Caching introspection giúp giảm độ trễ và tải AS, nhưng chỉ an toàn nếu **TTL của cache không kéo dài sự sống của token**.

Giả sử lúc 10:04:50, token còn 10 giây nhưng RS muốn cache metadata 60 giây. Nếu RS dùng nguyên 60 giây, nó có thể tiếp tục chấp nhận token **sau khi `exp` đã qua**.

### 12.1. Công thức TTL chặn vượt hạn

```text
now = trustedUnixTimeSeconds()
remaining = max(0, exp - now - clockSkewMargin)
positiveTtl = min(configuredMaxCacheTtl, remaining)

if positiveTtl <= 0:
    doNotCacheAsActive()
```

`configuredMaxCacheTtl` còn phải thỏa mục tiêu độ trễ thu hồi, không chỉ expiration. Nếu AS không trả `exp`, dùng TTL hữu hạn đã thống nhất với AS hoặc không cache kết quả tích cực ở API nhạy cảm.

**Không kéo dài cache đến lần refresh sau của client**: access token cũ và access token mới là **hai credential khác nhau**; token mới không làm token cũ có thêm thời gian sống.

### 12.2. Hai cache khác nhau

| Cache | Bên sử dụng | Nội dung | Quy tắc |
| --- | --- | --- | --- |
| **Client-side token cache** | SPA/BFF/service | Access token đã cấp và hạn dự kiến | Refresh/acquire trước hạn; không trình credential quá hạn |
| **RS introspection cache** | RS/gateway | Metadata `active`, `aud`, `scope`, `exp` | TTL hữu hạn; không vượt `exp`; hạn chế stale revocation |
| **Authorization/object cache** | RS/policy engine | Quyền trên bản ghi, tenant hoặc đối tượng | Phải invalidated khi quyền dữ liệu thay đổi theo policy |

Cache metadata token **không đồng nghĩa cache kết luận được đọc mọi tài nguyên**. Một token có `orders.read` không cho phép user đọc đơn của tenant khác chỉ vì RS cache `active: true`.

### 12.3. Cache key và ngữ cảnh

Một ý tưởng cache key:

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + configuredIssuerNamespace
         + introspectionCallerOrResourceContext
```

Không ghi raw token vào log, URL hoặc cache key dễ thu thập. Khi AS giới hạn metadata theo caller, cache phải giữ **ngữ cảnh RS** đúng; Orders API không được dùng kết quả `active` của Billing API như bằng chứng thay thế.

### 12.4. Revocation khác expiration

Token còn 5 phút vẫn có thể bị thu hồi ngay bây giờ. Nếu RS cache `active: true` trong 30 giây, revoke tại AS có thể mất đến cửa sổ cache trước khi được RS nhìn thấy.

| Thời điểm | Sự kiện | Hệ quả |
| --- | --- | --- |
| 10:00:00 | RS introspect `active: true`, cache 30 giây | Token có metadata còn hạn |
| 10:00:01 | AS thu hồi token | AS coi token inactive |
| 10:00:15 | Token cũ được trình | RS có thể vẫn dùng cache active |
| 10:00:30 | Cache hết TTL hoặc bị invalidation | RS introspect lại và từ chối |

**Công thức TTL theo `exp` chỉ ngăn cache vượt hạn**, không tự giải quyết **thu hồi tức thời**. Với SLO thu hồi chặt, cần TTL ngắn hơn, invalidation chủ động hoặc cơ chế xác minh mới ở các request nhạy cảm.

## 13. Xử lý lỗi khi refresh hoặc introspection không khả dụng

**Expiring token** thường xuất hiện cùng câu hỏi: “Nếu AS lỗi đúng lúc token sắp hết hạn, hệ thống phải làm gì?”

### 13.1. Client-side: còn hạn thì sao?

Nếu token **còn thời gian và được RS chấp nhận**, client có thể tiếp tục dùng token theo policy trong lúc thử xin token mới với backoff phù hợp. Tuy nhiên:

- Không tự kéo dài expiration vì token endpoint đang lỗi.
- Nếu token hết hạn trước khi lấy được token mới, dừng trình token cũ và xử lý trạng thái mất khả năng xác thực.
- Nếu token refresh đã bị thu hồi, tiếp tục dùng access token cũ trong thời hạn còn lại **không phải bảo đảm luôn được phép**; AS/RS policy quyết định.
- Không retry refresh token cũ vô hạn khi chưa biết AS đã xử lý request trước hay chưa, nhất là với rotation.

### 13.2. Resource Server: lỗi AS không chứng minh token active

| Trường hợp | Hành vi an toàn |
| --- | --- |
| AS trả HTTP 200 + `active: true` và metadata hợp lệ | Tiếp tục kiểm tra aud/scope/expiration/quyền |
| AS trả HTTP 200 + `active: false` | Từ chối token |
| AS timeout, không có cache hợp lệ | **Không cấp quyền**, trả lỗi dịch vụ thích hợp |
| AS timeout, cache còn hạn đúng context | Có thể sử dụng theo chính sách đã xác định |
| AS timeout, cache hết hạn | Không dùng lại `active: true` cũ |
| AS trả JSON thiếu `active` hoặc sai kiểu | Không cấp quyền, lỗi giao thức/tích hợp |
| Caller RS xác thực introspection thất bại | Không cấp quyền, báo lỗi tích hợp |
| Token đã vượt `exp` nhưng cache chưa hết do bug | Không cấp quyền; sửa TTL và kiểm thử |
| Permission store lỗi khi kiểm tra quyền dữ liệu | Không mặc định ALLOW |

**Fail closed** nghĩa là không cấp quyền khi thiếu chứng cứ bắt buộc. Nó không có nghĩa phải trả 401 cho mọi lỗi: với dependency failure, **503** có thể phù hợp hơn để frontend không ép user login lại một cách vô ích.

### 13.3. Retry có kiểm soát và safety của request

- Đặt **timeout rõ ràng** cho token endpoint và introspection.
- Dùng **bounded retry, exponential backoff và jitter** khi lỗi tạm thời được phép retry.
- Với refresh-token rotation, đánh giá khả năng **request đã được AS xử lý** trước khi retry cùng refresh token.
- Không retry tự động tác vụ có side effect nếu chưa có idempotency key hoặc cơ chế chống thực hiện hai lần.
- Ngừng vòng lặp khi `invalid_grant`, caller auth failed hoặc policy từ chối không thể khắc phục bằng retry.
- Theo dõi tỉ lệ lỗi để phân biệt AS outage với credential/grant bị thu hồi.

## 14. Sơ đồ quyết định khi token gần hết hạn

```mermaid
flowchart TD
    A["Client sắp gọi API"] --> B{"Có access token hiện tại?"}
    B -->|Không| R["Xin token bằng grant/flow được phép"]
    B -->|Có| C{"Còn đủ lifetime sau safety window?"}
    C -->|Có| D["Gửi API request với token hiện tại"]
    C -->|Không| E{"Đang có refresh/acquire in-flight?"}
    E -->|Có| F["Đợi kết quả chung"]
    E -->|Không| G["Thực hiện refresh/acquire có điều phối"]
    G --> H{"Nhận token mới hợp lệ?"}
    F --> H
    R --> H
    H -->|Có| I["Cập nhật token store nguyên tử"]
    I --> D
    H -->|Không| J["Không gửi credential hết hạn; xử lý auth/dependency"]
    D --> K{"RS chấp nhận?"}
    K -->|200/đúng policy| L["Tiếp tục xử lý kết quả"]
    K -->|401| M["Phân loại và retry tối đa có điều kiện"]
    K -->|403| N["Thiếu quyền; không refresh vô hạn"]
    K -->|503| O["Lỗi dependency; retry backoff có giới hạn"]
```

Sơ đồ tập trung vào **quy trình client**. RS vẫn phải tự xác minh token; một giá trị `hasSufficientRemainingLifetime` ở client không thay thế introspection hoặc JWT verification.

## 15. Pseudocode token manager cho BFF

Ví dụ mang tính thiết kế; chưa phải mã production.

```text
function getUsableToken(session, targetAudience, neededScope):
    key = (session.id, targetAudience, neededScope)

    entry = tokenStore.read(key)

    if entry exists
       and not entry.isRevokedLocally
       and entry.remainingLifetime() > configuredSafetyWindow:
        return entry.accessToken

    lease = distributedRefreshCoordinator.acquireSingleFlight(key)
    if lease not acquired:
        return await distributedRefreshCoordinator.waitForFreshToken(key)

    try:
        latest = tokenStore.read(key)
        if latest exists and latest.remainingLifetime() > configuredSafetyWindow:
            return latest.accessToken

        if latest.refreshToken available:
            newTokens = safelyRefreshUsingCurrentVersion(latest)
        else if clientCredentialsGrantAllowed(session):
            newTokens = requestNewTokenWithClientAuthentication(
                audience = targetAudience,
                scope = neededScope
            )
        else:
            return REAUTHORIZATION_REQUIRED

        if newTokens not valid for requested audience/scope:
            return CANNOT_USE_TOKEN

        tokenStore.atomicReplaceIfVersionMatches(
            key,
            expectedVersion = latest.version,
            accessToken = newTokens.accessToken,
            refreshToken = newTokens.refreshTokenIfRotated,
            expiry = deriveConservativeExpiry(newTokens)
        )

        return tokenStore.read(key).accessToken
    finally:
        distributedRefreshCoordinator.releaseOwnedLease(key)
```

Các giới hạn cần xử lý khi triển khai:

- **Phân biệt refresh-token flow với client credentials**; không phải grant nào cũng có RT.
- **Không log token và refresh token**, kể cả trong exception từ token endpoint.
- **Kiểm tra token response** theo `token_type`, scope đã cấp, audience qua cơ chế đáng tin/hợp đồng; không tin tự suy từ chuỗi opaque.
- **Distributed lease phải có fencing/versioning** để tránh worker cũ ghi đè token mới sau khi lease hết hạn.
- **Thất bại lưu RT mới có thể làm mất khả năng refresh**, không chỉ là một lỗi cache vô hại.
- **Không gửi request backend khi không có credential còn dùng được**, trừ khi endpoint thực sự public.
- **AS timeout** khác với `invalid_grant`; không xử lý tất cả bằng vòng login lặp.

### 15.1. Trường hợp version race giữa hai replica

Giả sử replica A đọc token version 7; replica B đã refresh và lưu version 8. A không được ghi kết quả cũ (hoặc dùng lại RT version 7) làm mất version 8. Cần lock/CAS và chính sách giải quyết trạng thái chưa chắc chắn.

Nếu hệ thống có **refresh token reuse detection**, các race này có thể gây ảnh hưởng bảo mật lớn hơn một request 401. Hãy kiểm thử đa replica, AS latency cao và quá trình restart trong lúc refresh.

## 16. Thiết kế lifetime theo độ nhạy cảm và tải hệ thống

Thời hạn phù hợp là đánh đổi giữa bảo mật và vận hành:

| Thiết kế | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Access token ngắn hạn** | Giảm cửa sổ lạm dụng token bị lộ | Refresh/acquire thường xuyên hơn, tăng tải AS |
| **Access token dài hạn** | Ít gọi token endpoint | Credential bị lộ có thể hữu dụng lâu hơn nếu chưa revoke |
| **Refresh sớm** | Giảm request dùng token gần hết hạn | Tăng cấp token nếu chọn ngưỡng quá lớn |
| **Refresh đúng lúc hết hạn** | Ít lấy token dư trước hạn | Dễ gặp 401, timeout và race |
| **Introspection trực tiếp mỗi request** | Trạng thái mới hơn, phát hiện revoke sớm | Tăng latency và phụ thuộc AS |
| **Cache introspection có TTL** | Giảm AS load | Có thể chậm phát hiện revoke |
| **Token tách theo audience** | Cô lập quyền và vòng đời theo API | Client/BFF quản lý nhiều credential |

**Không có TTL chuẩn duy nhất cho mọi OAuth system.** AS nên cân nhắc dữ liệu nhạy cảm, token type, loại client, sender constraints, rủi ro lộ token, năng lực introspection và yêu cầu revoke SLO. Những con số trong bài chỉ minh họa.

### 16.1. Vì sao không dùng refresh token để tạo access token “vĩnh viễn”?

Refresh token giúp xin access token mới trong phạm vi grant/policy còn hợp lệ; nó **không có nghĩa authorization tồn tại mãi mãi**. Refresh token có thể hết hạn, bị revoke, bị rotation/reuse detection hoặc bị giới hạn theo inactivity. AS phải đánh giá chính sách khi xử lý yêu cầu mới.

### 16.2. Long-running workers cần phân biệt token với job identity

Một worker xử lý báo cáo nhiều giờ không nên lưu access token sắp hết hạn rồi mặc định nó còn dùng được ở mọi chặng. Worker cần credential được cấp hợp lệ **mỗi khi gọi API bảo vệ** và phải xác định user consent/authorization có còn phù hợp hay không. Với job nhạy cảm, cân nhắc quyền riêng, token exchange hoặc cơ chế ủy quyền tác vụ có kiểm soát.

## 17. Các lỗi triển khai thường gặp

**Lỗi 1 — Tự giải mã opaque token để tìm `exp`.** Opaque không có claims client/RS được phép tự tin. Dùng `expires_in` ở client; introspection hoặc nguồn tin cậy ở RS.

**Lỗi 2 — Coi `expires_in` là Unix timestamp.** `expires_in=300` là 300 giây, không phải mốc thời gian tuyệt đối.

**Lỗi 3 — Refresh chính xác tại thời điểm token hết hạn.** Thời gian mạng, clock skew và queue khiến request cuối có thể bị RS từ chối. Cần safety window hợp lý.

**Lỗi 4 — Timer browser là nguồn duy nhất quyết định refresh.** Tab background/sleep có thể làm timer chạy muộn; kiểm tra lại khi resume hoặc trước API call.

**Lỗi 5 — Nhiều request cùng dùng một rotating refresh token.** Race có thể kích hoạt reuse detection. Dùng single-flight và đồng bộ ở mọi replica/tab khi cần.

**Lỗi 6 — Client refresh vô hạn khi API trả 403.** Thiếu scope/quyền đối tượng không tự được sửa bằng refresh cùng grant.

**Lỗi 7 — Retry POST nhạy cảm sau 401 mà không kiểm tra idempotence.** Có thể thực hiện thao tác nhiều lần. Phân loại response và dùng idempotency/transaction policy.

**Lỗi 8 — Cache `active: true` lâu hơn `exp`.** RS có thể nhận token quá hạn dù AS đã hết hạn. Ràng buộc TTL theo `exp` và chính sách.

**Lỗi 9 — AS outage thì kéo dài TTL token.** Thiếu kết quả xác minh không thể là lý do cho phép token quá hạn; fail closed.

**Lỗi 10 — Nhầm token expired với token revoked.** Expired là kết thúc theo thời gian; revoked là vô hiệu hóa theo AS policy trước/ngoài hạn. Xử lý, audit và thông báo khác nhau.

**Lỗi 11 — Gia hạn access token bằng cách sửa metadata ở RS.** RS không có quyền tự mở rộng grant/hạn do AS quyết định. Cần AS cấp token mới theo quy trình hợp lệ.

**Lỗi 12 — Chỉ kiểm tra active mà bỏ aud/scope/quyền bản ghi.** Token còn hạn vẫn có thể không dành cho API hoặc chủ thể không có quyền trên dữ liệu.

**Lỗi 13 — Bỏ qua ràng buộc mTLS/DPoP vì token vừa refresh.** Token mới vẫn phải được trình với sender proof hợp lệ nếu profile yêu cầu.

**Lỗi 14 — Token cache toàn cục cho nhiều user/tenant/audience.** Có thể gửi token của người khác hoặc API khác. Cache key và quyền truy cập phải ràng buộc context đáng tin.

**Lỗi 15 — Log access/refresh token khi refresh thất bại.** Bearer token là credential. Dùng mã lỗi, request ID, token fingerprint an toàn và redaction.

## 18. Bảng kiểm thử “Expiring token”

| Test case | Kết quả mong đợi |
| --- | --- |
| Token còn 120 giây, refresh window 30 giây | Client có thể dùng token hiện tại nếu policy cho phép |
| Token còn 20 giây, refresh window 30 giây | Client xin token mới trước request mới |
| Token vừa đạt `exp` | RS từ chối ở mốc hết hạn |
| Token hết hạn nhưng client còn session BFF | BFF xin token hợp lệ mới hoặc xử lý lỗi; không dùng token cũ |
| Token hết hạn nhưng refresh token còn hợp lệ | Client có thể xin access token mới qua AS |
| Token còn hạn nhưng đã bị revoke | RS từ chối khi nhìn thấy trạng thái hiện hành |
| Token active, còn hạn nhưng `aud` sai | RS từ chối |
| Token active, aud đúng nhưng thiếu scope | 403 theo policy |
| Token active/scope đúng nhưng không có quyền order | RS từ chối do object authorization |
| Token response `expires_in=300` | Client hiểu là 300 giây, không phải timestamp |
| Introspection có `exp` theo Unix seconds | RS/cache dùng đúng đơn vị |
| Introspection không có `exp` | Cache vẫn có TTL hữu hạn hoặc không cache |
| Introspection trả `active: false` | RS từ chối |
| Introspection HTTP 200 nhưng thiếu `active` | RS không cấp quyền |
| AS timeout, không có cache hợp lệ | RS fail closed |
| AS timeout, cache còn hạn đúng context | Chỉ dùng theo chính sách; không vượt TTL/`exp` |
| Token còn 5 giây, cache config 60 giây | Cache TTL tối đa theo hạn còn lại, không giữ 60 giây |
| AS revoke token khi cache active 30 giây | Đo độ trễ revoke → deny |
| Đồng hồ client chỉnh lùi 2 phút | Client dùng estimate an toàn; không tự kéo dài token |
| Client process restart giữa hai lần gọi | Không tái sử dụng deadline monotonic từ process khác |
| Browser background tab qua thời điểm refresh | Khi resume/API call, kiểm tra lại và xin token mới nếu cần |
| Hai request cùng refresh RT1 | Chỉ một refresh hoặc xử lý race theo AS policy |
| Hai BFF replica cùng refresh một session | Distributed coordination/atomic versioning tránh reuse |
| RT1 đã được dùng và RT2 cấp | Client lưu RT2 an toàn và không phát lại RT1 |
| AS nhận RT1 nhưng response bị mất trên mạng | Client không retry RT1 vô hạn; recovery an toàn |
| Client credentials access token sắp hết hạn | Service xin token mới với client auth phù hợp, không đòi RT |
| Token request trả `invalid_grant` | Dừng vòng refresh, xử lý reauthorization |
| Token request lỗi 5xx tạm thời, token cũ còn hạn | Retry bounded; không tự gia hạn hạn |
| API trả 403 insufficient scope | Không refresh vô hạn |
| API trả 401, request POST có side effect | Không phát lại tự động nếu thiếu bảo đảm idempotency |
| Token sender-constrained thiếu proof sau refresh | RS từ chối |
| Một token của user A được đưa cho cache key user B | Hệ thống không dùng chéo credential |
| Độ trễ AS tăng cao tại sát hạn token | Client có safety window/backoff phù hợp |
| Các client đồng loạt refresh cùng mốc | Jitter/rate limiting giảm thundering herd |
| Job bất đồng bộ chạy qua hạn access token | Sử dụng credential hợp lệ mới cho các API call tiếp theo |

Các test nên chạy với **đồng hồ giả lập**, **clock skew**, **network delay**, **AS outage**, nhiều tab/replica, cache distributed và concurrency cao. Kiểm thử trực tiếp đường **Client → AS → RS** mới chứng minh được token hết hạn thực sự bị từ chối trong hệ thống.

### 18.1. Chỉ số quan sát hữu ích

- **Time-to-expiry tại thời điểm bắt đầu API call** theo phân bố.
- **Số lần refresh/acquire trên mỗi session hoặc client**.
- **Tỉ lệ refresh success, `invalid_grant`, timeout và retry**.
- **Thời gian token endpoint p95/p99**, độ lệch so với refresh window.
- **Số 401 do token hết hạn**, phân biệt với 403 thiếu quyền.
- **Cache introspection TTL, hit/miss và stale-response rejection**.
- **Revoke-to-deny latency** trên nhiều RS và replica.
- **Tỉ lệ đồng thời refresh cùng RT/token version**, số sự cố reuse.
- **Số request API phải retry**, đặc biệt thao tác không idempotent.

Không ghi raw token/RT trong metrics; dùng phân nhóm, định danh log an toàn và audit có phân quyền.

## 19. Checklist triển khai an toàn

1. **Định nghĩa lifetime tại AS:** TTL theo loại client/grant/sensitivity, không giả định TTL chung.
2. **Tách `expires_in` khỏi `exp`:** một cái là thời lượng, cái kia là mốc Unix seconds.
3. **Xác định expiring threshold ở client:** căn cứ vào network latency, skew và risk, không refresh sát hạn.
4. **Dùng deadline an toàn:** đo duration bằng monotonic clock trong process, đồng bộ wall clock khi cần `exp`.
5. **Không phụ thuộc browser timer:** kiểm tra lại trước request và khi resume.
6. **Phân biệt grant:** client credentials xin token mới; public client/BFF dùng RT hoặc reauthorization theo AS.
7. **Điều phối refresh đồng thời:** single-flight; multi-tab/multi-replica phải có chiến lược phân tán.
8. **Lưu refresh token rotation nguyên tử:** quản lý phiên bản, xử lý trạng thái response mất và reuse detection.
9. **Retry an toàn:** giới hạn retry cho AS và API; không phát lại tác vụ có side effect khi chưa chắc chắn.
10. **Không tự nới hạn token:** AS/RS quyết định theo hợp đồng; cache không được biến token expired thành active.
11. **Introspect opaque token đáng tin:** kiểm tra `active` boolean, audience, scope, exp/binding, quyền đối tượng.
12. **Cache introspection đúng TTL:** không vượt `exp`, có giới hạn stale-revocation và context key.
13. **Fail closed:** AS, cache hoặc policy dependency lỗi không được mặc định ALLOW.
14. **Tách logout, revoke và expire:** xem xét access/refresh token, session và độ trễ RS.
15. **Bảo vệ token:** không đưa token vào URL/log; dùng TLS, secrets manager, browser threat model phù hợp.
16. **Kiểm thử time boundary:** trước, tại, sau `exp`, race refresh, clock skew và long-running jobs.
17. **Quan sát vận hành:** phát hiện refresh storm, 401/403/503 tăng, revoke latency và lỗi token-store CAS.

**Kết luận:** **Expiring token** là access token **gần tới mốc hết hạn**, không phải token đã bị AS thu hồi hay đã hết hiệu lực ở mọi hoàn cảnh. Client nên **ước tính hạn một cách bảo thủ và xin token mới trước khi hết hạn**, xử lý đồng thời/refresh-token rotation đúng cách. Với **opaque access token**, Resource Server vẫn dựa trên **introspection** và chính sách để kiểm tra `active`, thời hạn, scope, audience và quyền tài nguyên. **Caching, retry và khả năng chịu lỗi không được kéo dài hiệu lực token quá hạn hoặc làm hệ thống fail open**.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `expires_in`, token endpoint, access/refresh token và scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `invalid_token`, `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `exp`, `aud` và metadata của opaque token.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token trước hạn.
- **RFC 7519 — JSON Web Token (JWT):** `exp`, `iat`, `nbf` và NumericDate.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** bảo vệ authorization code flow.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience phù hợp API đích.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** thời hạn và validation JWT access token.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** bảo vệ refresh token, hạn chế replay và hướng dẫn an toàn OAuth 2.0.
