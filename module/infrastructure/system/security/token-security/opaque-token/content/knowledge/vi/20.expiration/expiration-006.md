# Token gần hết hạn trong OAuth 2.0: làm mới đúng lúc, xác minh đúng hạn

Một **opaque access token** được Authorization Server (AS) cấp để client gọi Resource Server (RS) trong một khoảng thời gian xác định. Khi thời điểm hết hạn đến gần, client có nguy cơ gửi token vừa hợp lệ lúc chuẩn bị request nhưng đã hết hạn trước khi API xử lý; hệ thống có thể trả hàng loạt lỗi `401`, thực hiện nhiều lần refresh đồng thời hoặc khiến người dùng gặp gián đoạn không cần thiết.

**“Token gần hết hạn” không phải một trạng thái chuẩn riêng trong RFC 6749 hay RFC 7662.** Đây là khái niệm **vận hành và chính sách**: token chưa hết hạn, nhưng thời gian hiệu lực còn lại quá ngắn so với ngưỡng an toàn do client hoặc hệ thống thiết kế. Cần phân biệt nó với **token đã hết hạn**, **token bị thu hồi**, **refresh token đã hết hạn**, **authorization grant không còn hợp lệ** và **Authorization Server đang lỗi**.

Trong hệ thống dùng opaque token, AS thường lưu `issued_at`, `expires_at`, scope, audience và trạng thái ở phía server. RS nhận token qua `Authorization: Bearer ...`, introspect với AS và áp dụng `active`, `exp`, `aud`, `scope` cùng quyền nghiệp vụ. **Client chủ động làm mới trước hạn** là kỹ thuật nâng cao trải nghiệm; nó **không được làm Resource Server chấp nhận token vượt hạn**.

Bài học thuộc chương **Expiration**, tập trung vào cách phát hiện token gần hết hạn, tính safety margin, refresh sớm nhưng không quá sớm, xử lý concurrency/rotation, request đang chạy, cache introspection, thu hồi, fail-closed, monitoring và kiểm thử thực tế.

## 1. Phân biệt bốn trạng thái dễ bị đánh đồng

| Tình huống | Ví dụ | Điều có thể làm | Điều không được suy ra |
|---|---|---|---|
| **Token còn hạn và chưa gần hết hạn** | Còn 8 phút, ngưỡng refresh 1 phút | Tiếp tục dùng nếu token và request hợp lệ | Không suy ra token chắc chắn chưa bị thu hồi |
| **Token gần hết hạn** | Còn 40 giây, ngưỡng refresh 60 giây | Chủ động xin token mới nếu có grant hợp lệ | Không coi token cũ là đã hết hạn chỉ vì qua ngưỡng |
| **Token đã hết hạn** | `now >= exp` | Không tiếp tục chấp nhận; client xin token mới theo luồng được phép | Không cộng thêm 60 giây “grace” tùy tiện |
| **Token bị thu hồi trước hạn** | AS đã revoke, `exp` còn 5 phút | Introspection mới có thể trả `active:false` | Không tiếp tục dùng vì `exp` chưa đến |

**Near-expiry là tín hiệu phục vụ scheduling, không phải bằng chứng authorization.** Client có thể dùng token cũ khi còn hạn trong lúc chuẩn bị refresh nếu chính sách cho phép, còn RS vẫn phải xác minh token thực sự được phép dùng ở thời điểm request.

### 1.1. Hai góc nhìn khác nhau

**Client** chủ yếu muốn trả lời: *“Nếu bắt đầu một API request bây giờ, có nên lấy access token mới trước không?”*

**Resource Server** muốn trả lời: *“Access token trình bày trong request này có còn được chấp nhận và đủ quyền cho API của tôi ngay tại thời điểm kiểm tra hay không?”*

**Authorization Server** muốn trả lời: *“Token/grant/refresh credential này còn hợp lệ theo trạng thái hiện hành và có được phép phát hành token tiếp theo không?”*

Ba câu hỏi liên quan nhau nhưng không thể thay thế bằng một phép so sánh thời gian duy nhất.

## 2. Các mốc thời gian và nguồn dữ liệu

Một OAuth token có nhiều metadata liên quan đến thời gian. Với opaque access token, các giá trị thường được lưu ở token store và có thể được AS công bố qua introspection.

| Trường/mốc | Ngữ cảnh | Ý nghĩa | Dùng khi gần hết hạn |
|---|---|---|---|
| **`expires_in`** | Token endpoint response RFC 6749 | Thời hạn access token tính bằng **giây** mà AS thông báo cho client | Client lên lịch làm mới sớm |
| **`exp`** | Introspection RFC 7662; cũng là JWT claim trong ngữ cảnh JWT | Thời điểm hết hạn **tuyệt đối**, thường Unix seconds | RS/AS kiểm tra hạn và giới hạn cache |
| **`iat`** | Introspection metadata | Thời điểm token được phát hành, Unix seconds | Audit/quan sát; không tự chứng minh token còn hiệu lực |
| **`nbf`** | Metadata “not before” khi profile hỗ trợ | Mốc token chưa có hiệu lực trước thời điểm đó | Không coi token đã có `iat` là luôn dùng được |
| **`received_at`** | Đo tại client | Lúc client nhận token response | Ước lượng deadline làm mới |
| **`refresh_at`** | Lịch do client thiết kế | Lúc **bắt đầu thử** lấy token mới | Chủ động né lỗi ở ranh giới `exp` |
| **RT expiry / idle expiry** | Chính sách refresh token | Khi refresh credential không thể dùng tiếp | Cần chuẩn bị cấp quyền lại nếu RT không còn hợp lệ |
| **`revoked_at`** | Trạng thái AS nội bộ | Thời điểm token/grant bị thu hồi | Có thể làm token inactive dù còn nhiều giây tới `exp` |

Theo RFC 7662, **`active` là trường bắt buộc** trong introspection response; `exp` và `iat` là những trường **tùy chọn**. Nếu RS có chính sách phải biết hạn tuyệt đối mà AS không trả `exp`, nó cần một cơ chế bảo đảm khác đã thiết kế; không tự đoán hạn chỉ từ độ dài token hoặc thời điểm nhận request.

### 2.1. Ví dụ tính thời gian còn lại

AS phát hành access token lúc **09:00:00 UTC ngày 05/12/2026**:

```text
issued_at = 2026-12-05T09:00:00Z
iat       = 1796461200
TTL       = 600 giây
exp       = 1796461800  (09:10:00 UTC)
```

Lúc client hoặc RS đo thời gian **09:09:20 UTC**, token còn **40 giây** đến `exp`. Nếu ngưỡng proactive refresh của client là **60 giây**, token đang ở vùng **near-expiry** đối với client dù chưa hết hạn.

```text
remaining_seconds = max(0, expires_at - now)
near_expiry       = remaining_seconds <= refresh_margin_seconds
expired           = now >= expires_at
```

Trong ví dụ, `near_expiry=true` và `expired=false`. **Không nhầm hai boolean này.**

### 2.2. Đơn vị giây và mili-giây

`expires_in=600` nghĩa là **600 giây**, không phải 600 milliseconds. `exp=1796461800` là **Unix seconds**, không phải thời điểm theo múi giờ địa phương. JavaScript thường trả `Date.now()` bằng **mili-giây**:

```javascript
const nowSeconds = Math.floor(Date.now() / 1000);
const remainingSeconds = Math.max(0, expUnixSeconds - nowSeconds);
const nearExpiry = remainingSeconds <= 60;
```

Khi so sánh, phải thống nhất đơn vị. Dùng `long` hoặc kiểu nguyên đủ rộng cho Unix seconds trong backend để tránh giới hạn số nguyên 32-bit.

## 3. Client nên refresh trước hạn bao lâu?

Không tồn tại một ngưỡng “60 giây” hay “20% TTL” bắt buộc trong OAuth 2.0. **Refresh margin** là chính sách client, lựa chọn dựa trên:

1. Độ trễ mạng giữa client và AS, đặc biệt ở p95/p99.
2. Thời gian chờ hàng đợi và xử lý ở AS/token endpoint.
3. Sai lệch đồng hồ giữa client, AS và RS.
4. Độ dài request API và khoảng thời gian xử lý có thể kéo dài.
5. TTL access token và tần suất request của ứng dụng.
6. Số lượng client cùng refresh và khả năng chịu tải của AS.
7. Nguy cơ nếu dùng token gần hạn cho một thao tác không thể tự retry an toàn.

Một cách chọn margin:

```text
refresh_margin =
    bounded_margin(
      network_latency_p99
      + token_endpoint_processing_budget
      + clock_skew_budget
      + scheduling_and_request_buffer
    )
```

`bounded_margin` là một **hàm chính sách** để đặt ngưỡng tối thiểu/tối đa phù hợp token lifetime. Không phải thuật toán chuẩn OAuth; cần đo dữ liệu thực tế để hiệu chỉnh.

### 3.1. Ví dụ ngưỡng phù hợp theo TTL

| Access token lifetime | Margin minh họa | Client bắt đầu refresh khi còn | Nhận xét |
|---|---|---|---|
| 60 phút | 2 phút | 120 giây | Không cần refresh quá sớm nếu mạng ổn định |
| 10 phút | 60 giây | 60 giây | Thường đủ không gian cho một vòng refresh, nhưng cần đo p99 |
| 2 phút | 15 giây | 15 giây | Chú ý độ trễ/clock skew ở mạng di động |
| 30 giây | 5 giây | 5 giây | Token TTL ngắn; có thể cần cân nhắc lại kiến trúc nếu thường xuyên vượt hạn |

Đây chỉ là **tham số ví dụ**, không phải giá trị mặc định chung. Margin không nên quá lớn đến mức client refresh liên tục ngay sau lúc được cấp token; cũng không nên quá nhỏ so với latency thực tế.

### 3.2. Margin khác “cho token thêm thời gian sống”

```text
Token hết hạn lúc:      09:10:00
Client refresh từ:      09:09:00  (margin 60 giây)
RS ngừng chấp nhận:     theo exp/policy AS, không phải 09:11:00
```

**Không lấy margin cộng vào `exp` phía RS.** Margin là cách *client hành động sớm*, không phải extension cho hiệu lực access token.

### 3.3. Không phải ứng dụng nào cũng cần timer nền

Client có traffic thưa có thể làm **lazy refresh** ngay trước request nếu token đã gần hạn. Ứng dụng gọi API liên tục có thể kết hợp một lịch refresh chủ động với bước kiểm tra **ngay khi request được tạo**.

Một timer chạy một lần lúc login không đủ tin cậy: máy tính có thể sleep, tab bị background-throttling, mobile bị suspend, instance restart hoặc đồng hồ hệ thống đổi. **Phải kiểm tra remaining time tại điểm sử dụng token**; timer chỉ là tối ưu trải nghiệm.

## 4. Tính deadline phía client từ `expires_in`

Token endpoint thường trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT1-opaque-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**Client không thể giải mã opaque token để lấy `exp`.** Nó dựa vào `expires_in` hoặc cơ chế metadata có hợp đồng riêng, đồng thời nhớ thời điểm nhận response và khoảng dự phòng.

### 4.1. Cách lên lịch bảo thủ

```text
received_at_monotonic = monotonic_now()
expires_in_seconds    = 600
margin_seconds        = 60

refresh_when_elapsed >= expires_in_seconds - margin_seconds
```

Với đồng hồ monotonic trong **cùng tiến trình**, việc tính elapsed time không bị sai chỉ vì máy chủ chỉnh wall-clock. Ví dụ JavaScript có thể dùng `performance.now()` trong một phiên trang, nhưng không mang giá trị đó qua process restart. Khi khôi phục ứng dụng, cần timestamp được lưu an toàn hoặc refresh sớm nếu không còn cơ sở chắc chắn về thời gian.

**Khoảnh khắc AS tính `expires_in` có thể sớm hơn lúc client nhận response.** Nếu client chỉ lấy `received_at + expires_in`, thời điểm dự đoán có thể muộn hơn expiry thật do network latency. Safety margin phải bao phủ độ trễ và sai số này; không diễn giải thời gian client nhận response là thời điểm token chắc chắn vừa được phát hành.

### 4.2. Công thức bảo thủ hơn với RTT

Nếu client đo được request bắt đầu tại `t_start` và nhận response ở `t_end`, một lựa chọn có thể là:

```text
predicted_expiry_bound = t_start + expires_in_seconds
refresh_deadline       = predicted_expiry_bound - safety_margin
```

Cách này **cố ý refresh sớm hơn**, tránh coi toàn bộ network delay là thời gian token còn sống. Tuy nhiên, ngữ nghĩa chính xác của `expires_in`, độ trễ AS và cách clock được đo vẫn cần được xác nhận với client library/AS đang sử dụng; không khẳng định công thức này cho ra `exp` tuyệt đối.

### 4.3. Đồng bộ clock cho Resource Server

Resource Server thường có `exp` dưới dạng **Unix timestamp** từ AS; nó cần wall-clock tin cậy đã đồng bộ để xác minh. Khi API triển khai clock skew cho JWT/introspection metadata, phải giới hạn rõ số giây và tác động an ninh. **Không dùng clock skew như một “grace period” không giới hạn sau expiry**.

## 5. Những tình huống “token gần hết hạn” thực tế

### 5.1. API request đến trước hạn nhưng xử lý sau hạn

```text
09:09:58  Client gửi AT1 (exp 09:10:00)
09:09:59  Gateway xác minh token hợp lệ
09:10:02  Backend hoàn tất request
```

**Có buộc hủy request khi token hết hạn giữa chừng không?** Không có một quy tắc OAuth bắt buộc áp dụng giống nhau cho mọi kiểu request. Hệ thống phải xác định **điểm kiểm tra hiệu lực**:

- Với HTTP request ngắn, phổ biến là kiểm tra khi request được chấp nhận.
- Với tác vụ dài, job bất đồng bộ, WebSocket/streaming hoặc thao tác có giá trị cao, có thể cần **kiểm tra lại authorization** tại bước quan trọng.
- Không để token hết hạn làm một tác vụ dài tự có quyền vĩnh viễn; cũng không tùy tiện hủy giao dịch đã commit giữa chừng chỉ vì đồng hồ đi qua `exp`.

Đây là **chính sách xử lý tác vụ**, khác với chính sách client proactive refresh.

### 5.2. Token còn đủ hạn cho request GET nhưng không đủ cho thao tác dài

Ví dụ một thao tác tải báo cáo mất khoảng 2 phút. Client thấy token còn 25 giây. Nếu backend chỉ kiểm tra tại điểm vào và tiếp tục xử lý sau đó, hành vi có thể hợp lệ theo contract; nhưng nếu tác vụ có các bước gọi API khác cần bearer token, các bước đó có thể bị từ chối khi AT hết hạn.

Thiết kế đúng cần xác định **token cho từng chặng**, cách tái xác thực và delegation cho service-to-service. **Không chuyển tiếp token gần hết hạn sang các microservice không thuộc audience** hoặc cố kéo dài `exp`.

### 5.3. Ứng dụng idle và vừa được mở lại

Client có thể ngủ 15 phút khi AT chỉ sống 10 phút. Khi ứng dụng thức dậy, đừng dựa vào timer đã lên lịch trước đó. Kiểm tra lại deadline; nếu AT đã hết hạn hoặc gần hết hạn, dùng refresh grant nếu RT còn hợp lệ, nếu không thì thực hiện flow cấp quyền mới theo chính sách.

## 6. Sơ đồ luồng refresh trước khi API gọi

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Orders API
    participant K as Token Store
    Note over C: AT1 còn 40 giây, margin=60 giây
    C->>C: Phát hiện near-expiry
    C->>A: POST /token grant_type=refresh_token + RT1
    A->>K: Xác minh RT1, client, grant và rotation
    K-->>A: RT1 hợp lệ, commit rotation nếu cần
    A-->>C: AT2 (expires_in=600), RT2 nếu rotation
    C->>R: Authorization: Bearer AT2
    R->>A: POST /introspect token=AT2
    A->>K: Kiểm tra trạng thái AT2
    K-->>A: AT2 active, aud, scope, exp
    A-->>R: active=true, aud=orders-api, scope=orders:read
    R->>R: Kiểm tra audience, scope, TTL và quyền đơn hàng
    R-->>C: Kết quả nghiệp vụ
```

Client **không bắt buộc có refresh token** ở mọi grant. Nếu dùng `client_credentials`, confidential client thường tự xác thực để xin **access token mới**; RFC 6749 nêu refresh token thông thường **không nên** được cấp trong grant này. Nếu là browser public client dùng Authorization Code + PKCE, việc lưu và sử dụng RT phải đáp ứng chính sách của AS, rotation hoặc sender constraint phù hợp.

## 7. Refresh token grant khi AT gần hết hạn

Khi có refresh token hợp lệ, client gửi request tới **token endpoint**, **không** gửi RT tới Resource Server:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

Trong ví dụ, client là **confidential client** được AS chấp nhận HTTP Basic; public client có phương thức định danh/ràng buộc khác theo đăng ký và grant. AS phải kiểm tra RT, client, grant, thời hạn, trạng thái rotation, scope/audience và chính sách hiện hành.

Một phản hồi có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2-opaque-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT2-opaque-value"
}
```

Nếu AS áp dụng **refresh token rotation**, client phải thay RT1 bằng RT2 theo hợp đồng. Không tiếp tục gửi RT1 sau khi nó đã được tiêu thụ. Nếu AS không trả refresh token mới, cách dùng RT hiện tại phải theo chính sách/contract của AS; không giả định luôn có rotation hoặc RT luôn được giữ nguyên.

### 7.1. Token mới không tự có nhiều quyền hơn

Giả sử AT1 có `scope=orders:read`, `aud=orders-api`. Refresh không phải một luồng để client tự thêm `orders:write` hay chuyển sang `payments-api` ngoài grant. AS phải kiểm tra requested scope/resource phù hợp grant và policy. Một AT2 mới có thể:

- Có scope/audience bằng hoặc hẹp hơn quyền còn được cho phép.
- Bị từ chối nếu grant hoặc client đã disabled/revoked.
- Có thời hạn riêng từ lúc phát hành AT2, không sao chép `exp` của AT1.

**Token “mới hơn” không đồng nghĩa token “quyền lớn hơn”.**

### 7.2. Refresh token cũng có thể gần hết hạn

Nếu RT hết hạn hoặc bị revoke, làm mới AT **không thể** tiếp tục bằng RT đó. Phải phân biệt:

- `AT gần hết hạn` → chủ động đổi bằng RT hợp lệ nếu có.
- `RT gần hết hạn` → cần chuẩn bị user re-authorization, session continuation hoặc quy trình cấp grant mới theo policy.
- `RT đã consumed` do rotation → không gửi lại RT cũ; có thể kích hoạt replay detection.
- `Client/grant disabled` → không tự refresh lại liên tục để “vượt qua” trạng thái bảo mật.

## 8. Tránh nhiều refresh cùng lúc: single-flight

Một ứng dụng có thể bắn 20 request song song khi AT còn 30 giây. Nếu mỗi request tự gọi token endpoint, có thể tạo **20 lần refresh** cho cùng RT. Với refresh token rotation, nhiều request dùng cùng RT1 có nguy cơ bị AS phát hiện là replay và **thu hồi cả RT family** theo chính sách bảo mật.

### 8.1. Race condition thường thấy

```text
GET /orders:   thấy near-expiry -> refresh(RT1)
GET /profile:  thấy near-expiry -> refresh(RT1)
GET /reports:  thấy near-expiry -> refresh(RT1)

AS nhận nhiều lần dùng RT1; một request thắng, các request khác thất bại.
```

**Giải pháp:** dùng **single-flight** hoặc một cơ chế phối hợp để tại một thời điểm có **một** request refresh cho cùng cặp client/session/grant; những request khác chờ cùng kết quả.

```mermaid
sequenceDiagram
    autonumber
    participant Q1 as API Request 1
    participant Q2 as API Request 2
    participant M as Token Manager
    participant A as Authorization Server
    Q1->>M: getValidAccessToken()
    M->>M: AT gần hết hạn; tạo một refresh promise
    Q2->>M: getValidAccessToken()
    M-->>Q2: Chờ cùng refresh promise
    M->>A: Refresh RT1 (một lần)
    A-->>M: AT2 + RT2
    M->>M: Cập nhật AT/RT atomically trong session
    M-->>Q1: AT2
    M-->>Q2: AT2
```

### 8.2. Ví dụ TypeScript: single-flight trong một process

Đoạn mã minh họa **backend/BFF giữ credential ở nơi an toàn**, không phải hướng dẫn đưa RT vào mã JavaScript chạy công khai trong trình duyệt. `refreshAtTokenEndpoint` là hàm tích hợp giả định đã xác thực client với AS, bảo vệ secret, xử lý TLS và parse response.

```typescript
type TokenState = {
  accessToken: string;
  refreshToken: string;
  expiresAtMs: number;
};

type RefreshResult = {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
};

let tokenState: TokenState;
let refreshInFlight: Promise<string> | null = null;

declare function refreshAtTokenEndpoint(
  refreshToken: string
): Promise<RefreshResult>;

async function getAccessToken(): Promise<string> {
  const marginMs = 60_000; // Example policy; tune to latency and TTL.

  if (tokenState.accessToken &&
      tokenState.expiresAtMs - Date.now() > marginMs) {
    return tokenState.accessToken;
  }

  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const result = await refreshAtTokenEndpoint(tokenState.refreshToken);
      if (!result.access_token ||
          !Number.isFinite(result.expires_in) ||
          result.expires_in <= 0) {
        throw new Error("Invalid token endpoint response");
      }

      // Conservative clock margin is also applied when using this token.
      tokenState = {
        accessToken: result.access_token,
        refreshToken: result.refresh_token ?? tokenState.refreshToken,
        expiresAtMs: Date.now() + result.expires_in * 1000
      };
      return tokenState.accessToken;
    })();
  }

  const currentTask = refreshInFlight;
  try {
    return await currentTask;
  } finally {
    if (refreshInFlight === currentTask) {
      refreshInFlight = null;
    }
  }
}
```

**Giới hạn rất quan trọng của ví dụ:**

- Chỉ phối hợp trong **một process**; hai BFF instance dùng chung RT vẫn cần lock/CAS/owner theo session.
- `Date.now()` dùng ở đây để minh họa deadline tương đối; production nên tính thêm network allowance và xử lý clock change.
- Cập nhật AT và **RT mới từ rotation phải được lưu an toàn, đồng bộ**; thay biến in-memory chưa đủ nếu session được lưu ở database.
- Kiểm tra đầy đủ response `token_type`, scope, policy RT và các lỗi OAuth; không chỉ `access_token`/`expires_in`.
- Nếu AT mới có lifetime ngắn hơn margin 60 giây, hàm có thể refresh liên tục. Cần **giới hạn margin theo TTL** và xử lý trường hợp không có thêm RT.
- Nếu refresh thất bại, ứng dụng phải phân loại lỗi và quyết định cấp quyền lại/backoff; không log RT.

### 8.3. Single-flight không thay thế coordination đa instance

Trong hệ thống nhiều process, có thể dùng:

- Distributed lock hoặc lease theo session/grant cùng deadline và fencing token.
- Compare-and-swap trên **RT generation/version** trong session store.
- Một token manager service duy nhất chịu trách nhiệm refresh cho session.
- Atomic refresh-token rotation phía AS, nơi **single-use** được cưỡng chế độc lập với behavior client.

Không dùng một Redis lock không có xử lý expiry/fencing rồi giả định đã giải quyết mọi race. Nếu lease hết hạn trong lúc refresh kéo dài, hai process có thể cùng sử dụng RT cũ. **Phần trạng thái RT tại AS phải vẫn chống replay/ghi đè**.

## 9. Proactive refresh và retry khi API trả 401

Làm mới trước hạn giảm xác suất gặp `401` vì expiry, nhưng không loại bỏ hoàn toàn:

- Clock skew làm client tưởng token còn hạn.
- Token bị revoke hoặc client/grant bị disabled trước `exp`.
- Token gửi sai audience hoặc thiếu sender proof.
- Request bị xếp hàng lâu, đến RS sau `exp`.
- Gateway/RS cache, timeout hoặc policy đánh giá token khác client.

### 9.1. Không coi mọi 401 là “hết hạn”

| API/AS phản hồi | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| API `401`, `invalid_token` và AT cũ đã sát/qua hạn | Access token hết hạn | Client có thể refresh **một lần** nếu grant hợp lệ |
| API `401` với AT mới | Sai audience/issuer, token bị thu hồi, sai scheme hoặc chính sách | Không refresh vô hạn; kiểm tra contract |
| API `403`, `insufficient_scope` | Token active nhưng thiếu quyền | Cần grant/scope phù hợp, **refresh cùng grant không tự tăng quyền** |
| API `503` | Không xác minh được hoặc API không sẵn sàng | Retry/backoff theo semantics API, không ép login |
| AS token endpoint `invalid_grant` | RT/grant hết hạn, revoked, consumed hoặc không hợp lệ | Ngừng dùng RT cũ; cấp quyền lại theo chính sách |
| AS `invalid_client` | Client authentication có vấn đề | Sửa credential/cấu hình; không tự retry vô hạn |
| AS `429/5xx/timeout` | Lỗi rate-limit/hạ tầng hoặc kết quả chưa biết | Backoff/jitter; xử lý kết quả refresh không chắc chắn đặc biệt với RT rotation |

**Timeout khi refresh có thể khó xử lý:** AS có thể **đã tiêu thụ RT1 và cấp RT2**, nhưng response không tới client. Retry RT1 ngay có thể bị AS xem là replay. Cần thiết kế recovery theo khả năng của AS, chính sách rotation và an toàn credential; không giả định mỗi timeout là “refresh chưa xảy ra”.

### 9.2. Không tự động gửi lại mọi request nghiệp vụ

Nếu một `GET` không có side effects bị `401` do token hết hạn, client có thể refresh rồi retry một lần theo policy. Nhưng một `POST /payments`, `POST /orders` hoặc lệnh ghi có nguy cơ **bị thực hiện hai lần** nếu application retry mù quáng khi response timeout hoặc kết quả không rõ.

Đối với request có side effects:

1. Thiết kế **idempotency key** hoặc operation ID khi API hỗ trợ.
2. Chỉ retry khi có căn cứ request trước chưa được thực thi hoặc retry được API bảo đảm idempotent.
3. Không dùng cùng idempotency key cho nhiều giao dịch khác nhau.
4. Không tạo vòng `401 -> refresh -> retry` vô hạn.
5. Không tự động replay body stream không thể đọc lại, file upload lớn hoặc credential nhạy cảm.

**Kết quả API lỗi khác với kết quả AS token endpoint lỗi.** Cần lưu trạng thái/idempotency ở đúng tầng.

## 10. Resource Server phải kiểm tra token thế nào khi sắp hết hạn?

Với opaque access token, RS thường gửi introspection tới AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-value&token_type_hint=access_token
```

`Authorization: Basic ...` trong ví dụ là **credential riêng của RS** với AS; `token=...` là access token của client cần kiểm tra. Token không được tự dùng làm credential cho RS ở introspection.

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1796461200,
  "exp": 1796461800
}
```

**RS không được kết luận “token chắc chắn dùng được đến phút cuối” chỉ từ `active:true`** nếu chính request được xử lý muộn, hoặc nó đang dùng cache cũ. Nó cần tiếp tục:

- So thời gian với `exp` theo chính sách.
- Kiểm tra audience, scope, token type/sender constraint.
- Đánh giá quyền chủ thể, tenant và đối tượng dữ liệu cụ thể.
- Chỉ tái sử dụng introspection cache còn TTL.

### 10.1. `active:true` với `exp` rất gần

Giả sử AS trả `active:true` lúc 09:09:58, token hết hạn lúc 09:10:00. RS có thể nhận phản hồi đó trễ, ví dụ 09:10:01. Nếu chính sách của RS yêu cầu token còn hạn tại thời điểm chấp nhận request, token **không còn hợp lệ** và phải bị từ chối, dù AS đã trả active ở thời điểm trước.

Một số hệ thống chọn xác minh tại **điểm vào**; những hệ khác còn yêu cầu “thời gian hiệu lực còn tối thiểu N giây” cho job dài. Các yêu cầu này phải được định nghĩa theo nghiệp vụ và kiểm thử. **Không mở rộng `exp` âm thầm để đảm bảo availability**.

### 10.2. Nếu introspection response thiếu `exp`

Theo RFC 7662, `exp` là **tùy chọn**, còn `active` là bắt buộc. API có thể dựa vào `active` đã được AS xác nhận để quyết định hiện tại nếu hợp đồng phù hợp; nhưng **không được tự tưởng tượng một `exp`** hoặc cache kết quả dương vô hạn. Nếu policy bắt buộc TTL tuyệt đối trong response, thiếu `exp` là lỗi hợp đồng và API nên từ chối/ghi cảnh báo.

## 11. Cache introspection khi token gần hết hạn

RS có thể cache kết quả `active:true` để giảm latency và tải AS. Nhưng cache có **thời hạn riêng**, không được vượt expiry token mà nó đang xác minh.

```text
positive_cache_ttl =
    min(configured_cache_ttl, max(0, token_exp - now))
```

Ví dụ:

| `exp - now` lúc lưu cache | Cache policy | TTL tối đa minh họa |
|---|---|---|
| 300 giây | 15 giây | 15 giây |
| 30 giây | 15 giây | 15 giây |
| 4 giây | 15 giây | 4 giây |
| 0 giây | 15 giây | 0 giây, không cache `active:true` |
| Đã quá `exp` | 15 giây | Không cho phép token theo expiry |

Cần dành thêm sai số đồng hồ/độ trễ hệ thống phù hợp policy khi dùng timestamp tuyệt đối để tránh cache sống quá `exp` ở RS.

### 11.1. AS trả `active:false`

```json
{"active": false}
```

Đây là phản hồi hợp lệ khi token không hoạt động, bị revoke, hết hạn hoặc AS không công bố trạng thái cho caller. Không yêu cầu metadata `exp` cho token inactive.

**Không sử dụng `scope`, `aud` hay `exp` từng lưu trong cache cũ để phủ định kết quả `active:false` mới đáng tin.**

### 11.2. Token gần hết hạn nhưng cache dương còn thời gian

Client gửi cùng AT1 nhiều lần. RS có thể tái sử dụng kết quả introspection cho đến khi cache hết TTL **và trước thời điểm token hết hạn**, theo policy đã chọn. Dữ liệu cache cần ràng buộc với token, AS/issuer, Resource Server/audience và những điều kiện xác minh có liên quan.

Cache key nên dùng fingerprint/HMAC hoặc cơ chế bảo vệ tương đương, không đưa raw bearer token vào log hay metric label.

### 11.3. AS không khả dụng

| Tình huống | Cách xử lý an toàn |
|---|---|
| Cache dương còn hạn và policy cho phép | Có thể dùng trong TTL còn lại, vẫn kiểm tra `exp`/quyền |
| Cache đã hết hạn | Không gia hạn cache chỉ vì AS timeout |
| Không từng introspect token | Không cho phép vì header Bearer trông hợp lệ |
| Introspection HTTP 401 | Có thể credential của RS với AS sai; không kết luận AT bị revoke |
| Introspection HTTP 429/5xx/timeout | Không có kết quả mới, fail closed nếu không có cache hợp lệ |

Một lỗi 503 từ API do introspection outage **khác với** 401 do token đã hết hạn; client không nên bị ép login lại vì lỗi mạng.

## 12. Thu hồi trước `exp`: expiry và revocation độc lập

Access token có thể bị thu hồi lúc 09:07 dù `exp` là 09:10. Nếu AS cập nhật trạng thái, introspection mới có thể trả `active:false` từ lúc thu hồi có hiệu lực.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: AT1 với exp=09:10
    R->>A: Introspect AT1 lúc 09:06
    A-->>R: active=true
    Note over A: 09:07 Admin revoke AT1
    C->>R: AT1 còn hạn, gửi tiếp
    R->>A: Introspect mới (hoặc sau cache TTL)
    A-->>R: active=false
    R-->>C: 401 invalid_token khi phù hợp
```

**Làm mới token trước hạn không chữa được revocation** nếu chính authorization grant/client/RT family đã bị vô hiệu. Một request refresh có thể bị `invalid_grant` hoặc chính sách khác từ chối.

### 12.1. Độ trễ thu hồi

Ngay cả khi AS đã revoke, RS có thể vẫn còn cache `active:true` trong TTL. **Revocation-to-denial latency** phụ thuộc:

- Thời gian cập nhật token/grant state ở AS.
- Replication lag và consistency của token store.
- TTL introspection cache ở RS/gateway.
- Sự tồn tại và độ tin cậy của invalidation.
- Request đã được xác minh và đang chạy.

Nếu cần thu hồi trong tối đa 5 giây, cache 30 giây mà không có invalidation **không đạt mục tiêu**. “Token sắp hết hạn tự nhiên” không thay thế khả năng thu hồi khẩn cấp.

### 12.2. Client disabled và token cũ

Khi client disabled, AS có thể:

- Chặn cấp AT/RT mới.
- Làm token cũ `active:false` qua client-state gating.
- Thu hồi grant/RT/token cũ và dùng security epoch để ngăn hồi sinh sau re-enable.

Đây là **chính sách token-state**, không phải kết luận tự động của RFC 6749. Một client bị disable có thể khiến refresh thất bại ngay cả khi AT1 còn 2 phút; RS phải xét trạng thái theo AS, không tin mỗi `exp`.

## 13. Token gần hết hạn và sender-constrained token

Không phải mọi access token đều là Bearer thuần túy. Trong hệ dùng **DPoP** (RFC 9449), mỗi request có thể cần proof được ký bởi khóa gắn với token; trong mTLS certificate-bound token (RFC 8705), RS phải kiểm tra chứng thư theo metadata `cnf`.

Refresh AT gần hạn **không cho phép bỏ qua** những ràng buộc đó:

1. Client chỉ sử dụng token theo đúng token type/authorization scheme.
2. DPoP proof mới phải khớp HTTP method/target, access token hash `ath`, khóa và yêu cầu replay/nonce theo profile.
3. mTLS-bound token phải có chứng thư phù hợp request/kết nối.
4. Nếu AS cấp AT2 ràng buộc với một khóa mới theo policy, client/RS phải sử dụng binding của AT2, không tái sử dụng giả định của AT1.

**Không chuyển DPoP token thành `Authorization: Bearer AT1` chỉ vì AT1 gần hết hạn và client muốn thử nhanh.**

## 14. Xử lý nhiều tab, nhiều thiết bị và nhiều instance

**Một process single-flight** không giải quyết được mọi môi trường:

- Nhiều browser tab có thể mỗi tab định refresh cùng session.
- Hai BFF instance sau load balancer có thể cùng thấy RT1.
- Mobile app và backend có thể nắm credential khác nhau nhưng dùng chung grant.
- AS có thể chạy đa region, có replica chậm hoặc chịu retry storm.

### 14.1. Ranh giới phối hợp

Nên xác định **đối tượng nào thực sự dùng cùng RT**:

```text
scope_of_coordination =
    same_client
    + same_authorization_grant_or_session
    + same_refresh_token_family
```

Không dùng một mutex toàn cục cho mọi người dùng nếu không cần, vì nó tạo bottleneck; cũng không dựa vào lock tên theo raw RT được ghi vào Redis/log. Dùng session ID/family ID đã được bảo vệ hoặc HMAC fingerprint.

### 14.2. Thực thi rotation an toàn ở AS

Khi nhận RT1, AS cần một cơ chế **single-use/atomic**:

```text
BEGIN_ATOMIC_ROTATION
    verify RT1 is current, active, bound to client and grant
    verify client/grant policy and absolute expiry
    mark RT1 as consumed
    create RT2 and new AT2 with allowed aud/scope
    save family generation/version
COMMIT
```

Nếu RT1 bị gửi lại, xử lý theo chính sách replay detection. Khi các thay đổi nằm ở nhiều nguồn lưu trữ (SQL/Redis/event bus), một script KV đơn lẻ **không tạo transaction xuyên hệ**; cần thiết kế recovery/consistency rõ.

### 14.3. Jitter để tránh “refresh storm”

Nếu hàng chục nghìn client có token cùng hết hạn lúc 10:00:00, việc tất cả refresh vào đúng 09:59:00 có thể quá tải token endpoint.

Có thể dùng **jitter có giới hạn để làm mới sớm hơn**, ví dụ:

```text
base_margin = 60 giây
jitter      = random(0..20 giây)
refresh_at  = exp_estimate - base_margin - jitter
```

Đặt jitter **sớm hơn** mốc an toàn; đừng cộng jitter khiến client refresh sau deadline. Kiểm tra thêm lifetime tối thiểu để không refresh ngay sau khi nhận token hoặc liên tục trong vòng lặp.

## 15. Client Credentials không có refresh token: xin AT mới

Một service `warehouse-sync` được phép dùng grant `client_credentials` có thể nhận AT với `expires_in=600`. Khi AT gần hết hạn, backend **không cần RT** nếu grant được AS thiết kế như vậy: nó dùng **client authentication hợp lệ** để yêu cầu AT mới.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

Client phải giữ client secret/private key trong secret manager, không nhúng vào frontend hoặc image có thể bị đọc tùy ý. Khi AS lỗi, backend cần backoff, single-flight và TTL của AT cũ, không tự kéo dài quyền. Việc AS từ chối issuance do client disabled không thể được vượt qua bằng request lại liên tục.

### 15.1. Không reuse AT khi đã hết hạn

Nếu endpoint token lỗi và AT cũ còn 15 giây, backend có thể tiếp tục dùng AT cũ **trong thời gian còn hạn** nếu policy API cho phép và rủi ro chấp nhận được. Nhưng khi token đã hết hạn, backend không được tiếp tục gửi nó với hy vọng Resource Server “nới hạn” vì AS down.

Thậm chí khi AT cũ còn hạn, Resource Server vẫn có thể từ chối vì revocation, sai audience hoặc scope.

## 16. Caching access token phía client khác introspection cache

Một hệ thống thường có **hai bộ nhớ đệm dễ bị nhầm**:

| Cache | Chủ sở hữu | Lưu gì? | Hết hạn theo gì? |
|---|---|---|---|
| **Client token cache** | Client/BFF/backend | Access token và metadata thời hạn sử dụng | `expires_in`/deadline conservative, refresh margin, session |
| **RS introspection cache** | Resource Server/gateway | Kết quả đã được AS xác minh, `active`, scope, aud, exp | Policy TTL, `exp` và invalidation |

Client refresh AT1 thành AT2 **không xóa tự động** các bản cache introspection của AT1 ở RS. Tương tự, RS thấy AT1 `active:false` không có nghĩa RT của client luôn mất hiệu lực; việc refresh được quyết định tại AS theo trạng thái grant/RT.

**Không đặt raw bearer token vào Redis key hay log dễ đọc.** Client token cache và RS cache cần lưu ở vùng bảo vệ riêng, tách quyền đọc/ghi và có kế hoạch xóa khi logout, revoke hoặc incident.

## 17. Tối ưu trải nghiệm mà không làm yếu an toàn

### 17.1. “Refresh trước, gửi API sau”

Khi AT gần hết hạn và request có side effects hoặc latency lớn, ưu tiên hoàn tất refresh **trước khi** gửi request mới. Cách này giảm khả năng request bị từ chối giữa chừng hoặc client phải replay request.

### 17.2. “Stale-while-refresh” có giới hạn

Một số ứng dụng có thể tiếp tục sử dụng AT1 **khi token vẫn còn hạn** trong lúc AT2 đang được xin. Điều này không phải yêu cầu OAuth và có đánh đổi:

- Phù hợp hơn với GET ngắn, ít rủi ro và token còn đủ thời gian.
- Với API nhạy cảm hoặc `exp` quá gần, nên **đợi refresh** thay vì gửi AT1.
- Không sử dụng AT1 sau `exp` chỉ vì refresh đang chậm.
- Nếu AT1 đã revoke, request vẫn phải bị RS từ chối dù đang refresh.

### 17.3. Không gây đăng xuất hàng loạt khi AS tạm lỗi

AS `503` hoặc timeout khi refresh **không đồng nghĩa refresh token bị thu hồi**. Client nên backoff, hiển thị trạng thái dịch vụ nếu cần và tránh xóa mọi session. Tuy nhiên, nếu không còn AT hợp lệ và refresh không thể hoàn thành, client không được gọi API có bảo vệ với credential không còn hiệu lực.

Chỉ với lỗi xác thực/grant thực sự như `invalid_grant` mới chuyển sang luồng cấp quyền lại theo policy. Không dùng retry không giới hạn làm quá tải AS.

## 18. Thiết kế pseudocode token manager có kiểm soát

Giả mã dưới đây tách **điểm ra quyết định** và **điểm refresh**; nó không phải implementation OAuth hoàn chỉnh:

```text
get_token_for_api(request_kind):
    current = load_protected_client_token_state()

    if current.access_token is missing:
        return perform_permitted_authorization_flow()

    remaining = estimate_remaining_validity(current)
    if remaining > configured_margin(request_kind, current.lifetime):
        return current.access_token

    if refresh_credential_or_client_grant_available:
        result = SINGLE_FLIGHT_REFRESH_BY_SESSION_OR_GRANT()

        if result.success:
            persist_AT_and_rotated_RT_consistently(result)
            return result.new_access_token

        if result.invalid_grant_or_client_disabled:
            mark_session_for_reauthorization()
            return AUTHORIZATION_REQUIRED

        if result.transient_error:
            if remaining > min_safe_remaining_for_request(request_kind):
                return current.access_token  # Only while genuinely valid.
            return TEMPORARILY_UNAVAILABLE

    return AUTHORIZATION_REQUIRED
```

Những điều kiện phụ phải có trong triển khai:

1. `estimate_remaining_validity` dùng nguồn thời gian đáng tin, xử lý restart, latency và clock skew.
2. Margin được **chặn trong giới hạn lifetime**; không tạo vòng refresh vô hạn.
3. Refresh-token rotation và storage update có atomicity hoặc CAS theo hệ thống.
4. Bảo vệ client secret/RT, không log raw token hoặc thông tin refresh request nhạy cảm.
5. Client không tự tăng scope/audience so với grant.
6. Việc dùng AT cũ khi còn hạn không vượt policy rủi ro của request.
7. API response `401` không kích hoạt vòng retry bất tận.

## 19. Phân tích lỗi: 401, 403, 429 và 503

| Nơi xảy ra | Biểu hiện | Nguyên nhân có thể | Hành vi nên làm |
|---|---|---|---|
| Resource Server | `401 invalid_token` | AT expired, revoked, sai audience/loại token | Nếu phù hợp, refresh một lần và đánh giá lại; không kết luận duy nhất do expiry |
| Resource Server | `403 insufficient_scope` | Token có hiệu lực nhưng thiếu quyền | Xin quyền/grant hợp lệ, không chỉ refresh theo RT cũ để nâng scope |
| Resource Server | `503` | AS/introspection không khả dụng hoặc lỗi hệ thống | Backoff/retry theo semantics API; không ép login |
| Token endpoint | `invalid_grant` | RT/grant invalid, expired, revoked, consumed | Ngừng dùng RT; re-authorize theo chính sách |
| Token endpoint | `invalid_client` | Client authentication không được AS chấp nhận | Sửa cấu hình/credential, không retry mù quáng |
| Token endpoint | `invalid_scope` | Xin scope ngoài quyền | Sửa request/cấp quyền mới, không tự lấy scope bất kỳ |
| Token endpoint | HTTP `429` | Bị rate limit | Tuân thủ `Retry-After` nếu có, jitter/backoff và giới hạn tổng retries |
| Token endpoint | Timeout/`5xx` | Kết quả cấp/rotate có thể không chắc chắn | Phân biệt transient, cân nhắc RT rotation, tránh replay nguy hiểm |
| Introspection endpoint | HTTP `401` tới RS | Credential introspection của RS lỗi | Lỗi tích hợp, không coi AT user bị revoke |
| Introspection endpoint | HTTP `200`, `active:false` | Token không hoạt động | RS từ chối token dù `exp` còn xa |

Các trường `WWW-Authenticate` trong RFC 6750 có thể truyền `invalid_token` hoặc `insufficient_scope` ở API. **Không trả một lỗi OAuth `invalid_grant` như thể đó là lỗi trực tiếp từ Resource Server**; `invalid_grant` thuộc token endpoint/grant processing.

## 20. Tình huống thực tế: Orders Portal với AT gần hết hạn

Giả sử:

```text
AS cấp AT1:        09:00:00 UTC
AT1 exp:           09:10:00 UTC
AT1 audience:      orders-api
AT1 scope:         orders:read
Client margin:     60 giây
RS cache TTL:      15 giây tối đa, không vượt exp
Refresh token:     RT1 có rotation
```

### 20.1. Luồng thành công

| Thời điểm UTC | Sự kiện | Quyết định |
|---|---|---|
| 09:08:30 | Client cần đọc đơn hàng, AT1 còn 90 giây | Có thể gửi AT1 nếu điều kiện khác hợp lệ |
| 09:09:00 | AT1 còn 60 giây | Client bắt đầu proactive refresh |
| 09:09:01 | Hai request API đồng thời cần token | Token manager **chỉ thực hiện một refresh** |
| 09:09:02 | AS nhận RT1, rotation thành RT2 và cấp AT2 | Client lưu AT2/RT2 nhất quán |
| 09:09:03 | Client gọi Orders API bằng AT2 | RS introspect AT2, kiểm tra scope/audience và quyền đơn hàng |
| 09:10:00 | AT1 đến `exp` | AT1 không được chấp nhận sau mốc hết hạn theo policy |

### 20.2. Luồng lỗi AS gần thời điểm hết hạn

| Thời điểm UTC | Sự kiện | Hành vi phù hợp |
|---|---|---|
| 09:09:00 | Client thử refresh, AS trả 503 | Backoff có giới hạn; không mặc nhiên xóa RT |
| 09:09:20 | AT1 còn 40 giây | Một GET an toàn có thể dùng AT1 nếu policy cho phép |
| 09:09:59 | AT1 còn 1 giây | Với request dài/nhạy cảm, nên đợi refresh thay vì gửi AT1 |
| 09:10:00 | AT1 đã hết hạn | Không dùng AT1 nữa |
| 09:10:05 | AS vẫn lỗi, không có AT hợp lệ | Trả trạng thái tạm không khả dụng/đăng nhập lại khi thích hợp, không tự gia hạn token |

### 20.3. Luồng bị revoke

Nếu AS revoke RT family của client lúc 09:08:00, token AT1 có thể **hoặc không** bị vô hiệu ngay tùy policy liên kết grant/AT. Khi client xin AT2 bằng RT1, AS phải từ chối nếu RT1 đã revoked. Khi RS introspect AT1, kết quả cũng phải theo **token-state policy** chứ không chỉ theo thời gian `exp`.

Tình huống này cho thấy **near-expiry scheduling**, **refresh grant validity** và **RS authorization** là ba lớp khác nhau.

## 21. Quan sát vận hành và cảnh báo

Một hệ thống hoạt động tốt nên đo:

| Metric / sự kiện | Câu hỏi vận hành |
|---|---|
| Remaining lifetime khi client gửi request | Client có thường gửi AT chỉ còn vài giây? |
| Proactive refresh success rate | Margin có đủ an toàn và AS có ổn định? |
| Token endpoint latency p50/p95/p99 | Margin cần bao phủ bao nhiêu độ trễ? |
| Refresh attempts per session/grant | Có refresh storm hoặc thiếu single-flight? |
| RT reuse/replay detected | Có race/concurrent refresh hoặc token bị đánh cắp? |
| `invalid_grant` và `invalid_client` | Lỗi chính sách hay client configuration? |
| API 401 do expired AT | Client refresh quá muộn hay API clock skew? |
| API 403 insufficient_scope | Token mới có bị downscope hoặc sai quyền endpoint? |
| Introspection cache hit/miss và TTL phân bố | Cache có sống quá `exp` hoặc làm trễ revoke? |
| Revocation-to-denial latency | API chặn token cũ nhanh đến đâu? |
| Clock drift AS/RS/client server | Sai số giờ có làm token bị nhận/từ chối sai? |
| AS 429/503/timeouts | Refresh concurrency/rate có làm tăng sự cố? |

**Không log raw access token, refresh token, DPoP proof, client secret hoặc `Authorization` header.** Khi cần liên kết sự kiện, dùng request ID, session ID được bảo vệ hoặc token fingerprint/HMAC. Không gắn thông tin nhạy cảm vào metric labels.

### 21.1. Cảnh báo hữu ích

- Nhiều `401 invalid_token` ngay sau một đợt refresh thành công: kiểm tra audience, AS consistency, exp và RS clock.
- RT reuse tăng sau khi triển khai parallel requests: kiểm tra single-flight/rotation CAS.
- AS load tăng mạnh tại các mốc tròn 10 phút: thêm jitter hoặc điều chỉnh cách phát hành.
- RS cache dương gần expiry vẫn được dùng: kiểm tra TTL cap và clock.
- Quá nhiều RT sắp hết hạn nhưng client không có recovery path: cải thiện re-authorization flow.

## 22. Ma trận kiểm thử token gần hết hạn

Các bài test cần có **clock injection** và khả năng mô phỏng AS/RS latency, không chờ thời gian thật để test ngưỡng biên.

| Ca kiểm thử | Đầu vào / tình huống | Kỳ vọng |
|---|---|---|
| AT còn nhiều hạn | Remaining 300 giây, margin 60 | Không refresh vô ích |
| AT đúng ngưỡng | Remaining = 60 giây | Kích hoạt refresh theo quy tắc `<=` |
| AT chưa hết hạn nhưng dưới ngưỡng | Remaining 40 giây | Near-expiry, không tự coi expired |
| AT hết hạn đúng mốc | `now == exp` | Không chấp nhận AT theo expiry |
| AT đã quá hạn | `now > exp` | Refresh/cấp token mới; RS từ chối AT cũ |
| `expires_in` mili-giây bị hiểu sai | `600` bị xử lý như 600ms | Test phát hiện unit mismatch |
| Client/AS clock skew | Clock lệch trong/out ngưỡng | Conservative margin và policy skew nhất quán |
| Browser tab bị suspend | Timer không chạy đúng lúc | Kiểm tra deadline khi request mới bắt đầu |
| Client restart | In-memory deadline mất | Không coi AT cũ còn hạn vô hạn |
| 20 request đồng thời | Cùng RT1 và near-expiry | Chỉ một refresh trong process |
| Hai BFF instance đồng thời | Cùng session RT1 | Coordination/CAS tránh replay ngoài ý muốn |
| RT rotation thành công | AS trả AT2/RT2 | Cập nhật đồng bộ, không gửi lại RT1 |
| RT refresh timeout sau commit AS | Client không nhận RT2 | Có recovery policy, không retry RT1 mù quáng |
| AS `invalid_grant` | RT expired/revoked | Chuyển luồng re-authorization |
| AS `503` trước AT exp | AT1 còn hạn | Có thể dùng AT1 trong policy; không tự gia hạn |
| AS `503` sau AT exp | Không còn AT hợp lệ | Không gọi API với AT hết hạn |
| API 401 do revoked | AT còn hạn nhưng inactive | Không retry refresh vô hạn |
| API 403 thiếu scope | AT mới active nhưng downscoped | Không nâng quyền bằng retry |
| POST không idempotent | Timeout/request result unknown | Không replay mù quáng |
| Introspection `active:false` | AT vẫn còn vài giây theo `exp` | RS từ chối |
| Introspection 200, active=true exp còn 1 giây | Network delay lớn | RS không cho qua khi đã quá exp |
| Cache dương, exp còn 4 giây | TTL policy 15 giây | Cache max 4 giây hoặc ít hơn |
| Cache hết hạn và AS outage | Không có kết quả xác minh | Fail closed, lỗi dịch vụ |
| Client disabled khi refresh | AS từ chối token mới | Không vượt policy bằng retry |
| Jitter trên 10.000 client | Các AT hết hạn cùng mốc | Refresh phân tán sớm hơn deadline |
| DPoP/mTLS-bound AT2 | Sender proof/cert phải khớp token mới | Không hạ cấp thành Bearer |
| Long-running stream/job | Hết hạn trong quá trình xử lý | Hành vi recheck đúng contract của nghiệp vụ |
| Multi-region AS/RS | Replication và đồng hồ lệch | Xác minh chính sách nhất quán, đo SLO |

Kiểm thử tích hợp nên đi qua **client/BFF → gateway → RS → AS/token store** và bao gồm failure injection ở token endpoint, introspection, cache và các node đa region.

## 23. Những hiểu lầm thường gặp

**“Gần hết hạn nghĩa là token đã không còn hợp lệ.”** Sai. Near-expiry là ngưỡng scheduling riêng; token có thể vẫn được RS chấp nhận cho đến `exp` nếu không bị vô hiệu bởi lý do khác.

**“OAuth 2.0 bắt buộc refresh trước 60 giây.”** Sai. Margin do client chọn theo TTL, latency, clock skew và chính sách rủi ro.

**“`expires_in=600` nghĩa token chắc chắn sống 600 giây từ lúc client nhận response.”** Không chắc. Thời điểm AS tính TTL và độ trễ mạng có thể khiến thời gian còn lại tại client ít hơn; dùng safety margin.

**“Opaque token tự chứa `exp` cho client đọc.”** Sai. Metadata thường ở AS; client dựa vào `expires_in` và hợp đồng đáng tin.

**“Cứ `active:true` là có thể cache 15 giây dù chỉ còn 1 giây đến `exp`.”** Sai. TTL dương không được vượt mốc expiry token.

**“Thêm 60 giây grace vào `exp` để tránh 401.”** Sai nếu không có chính sách thời gian được phê duyệt và bảo đảm an ninh. Chủ động refresh sớm thay vì nới quyền RS.

**“Refresh token gần hết hạn có thể xử lý bằng cách refresh access token liên tục.”** Không mặc nhiên. RT có lifetime/idle expiration riêng; có thể phải cấp quyền lại.

**“20 request đồng thời sẽ refresh RT an toàn vì AS biết xử lý.”** Không nên giả định. Với rotation, replay có thể làm RT family bị revoke; cần single-flight và atomicity phía AS.

**“Retry mọi POST sau 401/timeout đều an toàn.”** Sai. Phải xét idempotency và tình trạng request đã được xử lý hay chưa.

**“AS timeout nghĩa access token đã revoked.”** Sai. Đó là thiếu kết quả xác minh mới; không được tự biến thành `active:false` có căn cứ.

**“Token mới phát hành chắc chắn đủ quyền cho mọi API.”** Sai. AT2 vẫn có scope/audience/grant và sender constraint riêng.

**“Client disabled sẽ làm mọi token cũ inactive theo OAuth chuẩn.”** Không tự động. Phải có token-state/revocation policy AS rõ ràng.

**“`iat` mới nghĩa người dùng vừa xác thực lại.”** Sai. AT2 có thể được cấp từ refresh token của phiên đăng nhập cũ; cần `auth_time`/fresh authentication nếu nghiệp vụ yêu cầu.

## 24. Checklist triển khai

1. **Định nghĩa ngưỡng near-expiry** cho từng client/loại request, đo theo p99 latency, clock skew và lifetime.
2. **Dùng `expires_in` đúng đơn vị giây**, lưu deadline bảo thủ và kiểm tra trước mỗi request quan trọng.
3. **Không dùng timer làm nguồn sự thật duy nhất**; xử lý sleep, background, restart và clock changes.
4. **Không gia hạn `exp` ở Resource Server** chỉ vì client chưa kịp refresh.
5. **Dùng đúng grant:** refresh token nếu có và hợp lệ; với Client Credentials thường xin AT mới bằng client authentication.
6. **Không mở rộng scope/audience qua refresh** ngoài quyền grant và resource được phép.
7. **Triển khai single-flight** theo session/grant, phối hợp đa instance nếu cùng RT.
8. **Refresh token rotation atomic**, lưu AT/RT mới nhất quán và có chính sách phát hiện replay/recovery.
9. **Giới hạn jitter trước deadline** để tránh refresh storm, không refresh quá sớm so với lifetime.
10. **Phân loại API 401/403/503 và AS `invalid_grant`/`invalid_client`/429/5xx**; không retry vô hạn.
11. **Chỉ retry request nghiệp vụ theo idempotency policy**, nhất là POST/operations có side effects.
12. **RS xác minh `active`, `aud`, `scope`, `exp`**, sender constraint và quyền dữ liệu cụ thể.
13. **Cache introspection dương không vượt `exp`**, không gia hạn sau timeout, ràng buộc cache đúng issuer/RS.
14. **Tách AT expiry và revocation/client disabled**; bảo đảm kiểm tra trạng thái AS hiện hành.
15. **Thiết kế behavior cho request/job dài**, xác định điểm cần recheck và cách xử lý tác vụ đang chạy.
16. **Bảo vệ AT/RT/credential** trong secret manager, storage, gateway, logs và tracing.
17. **Quan sát near-expiry traffic**, refresh latency, RT replay, 401 expired, cache hit/miss và revocation latency.
18. **Kiểm thử ranh giới thời gian và concurrent refresh** trên nhiều process/region và sau failover.

## 25. Kết luận

**Token gần hết hạn** là trạng thái **theo ngưỡng chủ động của client**, không phải một trạng thái quyền riêng được OAuth 2.0 chuẩn hóa. Client có thể dùng `expires_in` cùng safety margin để refresh **trước** khi access token hết hạn, nhưng cần tránh refresh storm, xử lý refresh token rotation/single-flight, clock skew, timeout và retry theo idempotency.

Với **opaque access token**, Authorization Server vẫn là nguồn quản lý hạn dùng và trạng thái; Resource Server cần introspection hoặc cơ chế tin cậy tương đương để kiểm tra **`active`, `exp`, audience, scope, sender constraint và quyền nghiệp vụ**. **Cache không được vượt hạn token**, còn lỗi AS không biến token cũ thành hợp lệ vô hạn. Thiết kế đúng ngưỡng refresh kết hợp kiểm tra trạng thái, thu hồi và fail-closed giúp duy trì trải nghiệm ổn định mà không mở rộng quyền vượt thời gian được cấp.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework: `expires_in`, token response và refresh grant), RFC 6750 (Bearer Token Usage, `invalid_token`/`insufficient_scope`), RFC 7009 (Token Revocation), **RFC 7662 (Token Introspection: `active`/`exp`)**, RFC 8705 (mTLS certificate-bound access tokens), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice về refresh token rotation/sender constraint), RFC 9110 (HTTP Semantics, idempotent methods).
