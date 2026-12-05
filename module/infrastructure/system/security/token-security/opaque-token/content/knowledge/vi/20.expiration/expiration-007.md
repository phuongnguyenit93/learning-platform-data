# Gia hạn trước hạn đối với opaque access token trong OAuth 2.0

## Mục tiêu học tập

Sau bài học **“Gia hạn trước hạn”** trong chương **Expiration**, bạn có thể:

- Giải thích **gia hạn trước hạn (proactive token renewal)** và phân biệt rõ việc **xin access token mới** với việc sửa thời gian sống của một token đã phát hành.
- Dựa vào `expires_in`, `exp`, thời điểm nhận token, độ lệch đồng hồ, network latency và **safety margin** để quyết định khi nào cần làm mới token.
- Chọn đúng cơ chế xin token mới: **refresh token grant** khi Authorization Server (AS) cho phép, **client credentials grant** cho workload phù hợp hoặc **authorization flow** mới khi phải ủy quyền lại.
- Thiết kế bộ quản lý token ở Client/BFF/backend: cache theo issuer/resource/scope, **single-flight**, phối hợp đa instance, chống request dồn dập và tránh dùng refresh token đã bị xoay vòng.
- Hiểu vì sao **refresh token rotation**, thu hồi token, thay đổi scope/audience và lỗi `invalid_grant` có thể làm thất bại việc gia hạn.
- Phân loại lỗi **401 invalid_token**, **403 insufficient_scope** ở Resource Server (RS) và lỗi cấp token hoặc introspection tại AS, từ đó xử lý retry/backoff an toàn.
- Phân tích ảnh hưởng của **opaque token + RFC 7662 introspection**, cache TTL, yêu cầu thu hồi và sự cố AS đến chiến lược gia hạn.
- Viết kiểm thử cho các trường hợp gần hết hạn, đồng hồ lệch, nhiều request đồng thời, tab browser, crash sau rotation, network outage và token bị thu hồi.

## 1. “Gia hạn trước hạn” là gì?

Trong OAuth 2.0, **Client** được **Authorization Server (AS)** cấp **access token** để gọi **Resource Server (RS)**. Access token thường có thời gian sống hữu hạn, ví dụ 10 phút.

**Gia hạn trước hạn** là chiến lược Client **chủ động xin một access token mới trước khi token đang giữ hết hạn**, thay vì chờ request API thất bại rồi mới khắc phục.

Ví dụ hệ thống:

- **Client:** `shopping-web`.
- **AS:** `auth.example.test`.
- **RS:** `orders-api`.
- **Loại token:** opaque Bearer access token.
- **Scope:** `orders:read`.
- **Audience:** `orders-api`.
- **Thời gian sống access token:** 600 giây.

Nếu AS cấp token lúc 10:00:00 và token hết hạn lúc 10:10:00, Client có thể chủ động xin token mới từ **10:08:30**, với khoảng đệm 90 giây. Nếu xin thành công, các request mới có thể dùng token mới mà không đợi token cũ hết hạn.

**Điều quan trọng:** Gia hạn thường **không sửa `exp` của token cũ**. AS cấp **một token mới** với định danh, thời gian phát hành và thời hạn riêng. Token cũ vẫn có thể còn hiệu lực cho đến khi hết hạn hoặc bị AS thu hồi, tùy chính sách.

### 1.1. Vì sao không đợi tới giây cuối?

Giả sử Client chuẩn bị gửi request lúc 10:09:59, trong khi token hết hạn lúc 10:10:00. Ngay cả khi token còn hạn tại Client, request vẫn có thể thất bại vì:

1. **Độ trễ mạng:** request đến RS sau mốc hết hạn.
2. **Độ lệch đồng hồ:** Client và AS/RS không đồng bộ hoàn toàn.
3. **Thời gian xử lý:** RS kiểm tra token khi thời hạn đã qua.
4. **Retry hoặc hàng đợi:** request nằm chờ trước khi thực sự được gửi.
5. **AS chậm:** làm mới token có thể cần nhiều lượt network và storage.
6. **Cache introspection:** RS có chính sách xác minh riêng và có thể chặn token khi `exp` đã đến, dù Client vẫn giữ token cũ.

Chủ động làm mới trước hạn có thể giảm lỗi không đáng có và giúp Client xử lý AS chậm, nhưng **không bảo đảm token luôn có thể làm mới**.

### 1.2. Gia hạn trước hạn có bắt buộc trong OAuth?

**Không.** Đây là **chiến lược vận hành phía Client**, không phải một yêu cầu buộc mọi Client phải làm mới sớm một số giây cố định.

OAuth 2.0 định nghĩa những cơ chế cấp token, refresh token và dữ liệu thời hạn. **Thời điểm chủ động làm mới**, ngưỡng safety margin, cách cache và fallback là quyết định của hệ thống dựa trên rủi ro, độ trễ và khả năng AS.

## 2. Năm khái niệm thời gian phải phân biệt

| Khái niệm | Thông tin | Ai cung cấp / sử dụng? | Sai lầm thường gặp |
|---|---|---|---|
| **`expires_in`** | Số giây access token còn sống theo token response. | AS trả tại token endpoint; Client dùng để lập lịch. | Nhầm là timestamp tuyệt đối. |
| **`exp`** | Timestamp Unix theo giây chỉ thời điểm token hết hạn. | Có thể có trong introspection response; RS/AS dùng khi xác minh. | Nhầm là số giây còn lại. |
| **`iat`** | Timestamp token được phát hành. | Metadata tùy chọn trong introspection; có thể dùng cho audit/policy. | Coi `iat` là thời điểm Client mới introspect. |
| **`nbf`** | Thời điểm sớm nhất token được phép sử dụng. | AS/RS dùng theo policy khi có. | Cho rằng phát hành token là có thể dùng ngay trong mọi trường hợp. |
| **Refresh-token lifetime** | Thời gian/sự kiện còn được phép dùng refresh token. | AS quyết định qua grant, policy, rotation và trạng thái phiên. | Cho rằng refresh token sống vô hạn hoặc sống đúng bằng access token. |

Ví dụ token response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_old_access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rt_example_rotating_secret"
}
~~~

Các giá trị trên **chỉ là chuỗi giả**. Trong thực tế, cả access token và refresh token đều là credential nhạy cảm cần bảo vệ.

**`expires_in=600`** nghĩa là thời gian sống được mô tả bằng **600 giây**, không phải Unix timestamp `600`. Nếu nhận token lúc 10:00:00 theo ví dụ và không có trễ đáng kể, mốc hết hạn dự kiến là khoảng 10:10:00.

### 2.1. RS không nhất thiết tin đồng hồ của Client

Với opaque token, RS có thể introspect theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1893492000,
  "exp": 1893492600
}
~~~

**`exp` và `iat`** là timestamp Unix theo giây trong ngữ cảnh introspection. AS có thể trả `active:false` vì token đã hết hạn hoặc bị thu hồi. RS phải kiểm tra trạng thái và các ràng buộc của mình; **lịch gia hạn của Client không thay thế kiểm tra tại RS**.

Cả `exp` và `expires_in` đều không cam kết token sẽ tồn tại cho tới thời hạn dự kiến: AS có thể thu hồi token sớm, quyền bị gỡ hoặc RS từ chối do sai audience/scope.

### 2.2. Không nhầm thời hạn access token và phiên đăng nhập

Một access token được cấp mới lúc 10:08 không chứng minh người dùng vừa đăng nhập lại lúc 10:08. AS có thể cấp token qua **refresh token** mà không yêu cầu xác thực lại người dùng.

Nếu API có yêu cầu xác thực gần đây, phải có cơ chế **`auth_time` / step-up** phù hợp, không suy ra chỉ từ `iat` của access token mới.

## 3. Ba cách phổ biến để có access token mới

### 3.1. Refresh token grant

Một Client được AS cấp **refresh token** có thể gửi refresh token tới token endpoint để xin access token mới theo [RFC 6749, mục 6](https://www.rfc-editor.org/rfc/rfc6749#section-6).

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credential-neu-can>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=rt_example_old
~~~

Đây là ví dụ cho **confidential client** có phương thức xác thực phù hợp. Với **public client**, AS có thể cho phép cơ chế token endpoint không dùng client secret, nhưng phải áp dụng bảo vệ refresh token tương ứng với client type và security policy. Không gửi Client secret vào SPA/mobile.

Một response có thể là:

~~~json
{
  "access_token": "opq_example_new_access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rt_example_new_rotated_secret"
}
~~~

AS có thể trả **refresh token mới** khi rotation; cũng có hệ thống không trả refresh token mới trong một lần refresh nếu thiết kế không rotate ở request đó. **Client phải tuân thủ hợp đồng AS**, không giả định mọi lần refresh đều trả refresh token giống nhau.

**Access token mới không đương nhiên thu hồi access token cũ.** Hai token có thể cùng tồn tại trong khoảng thời gian ngắn; AS quyết định trạng thái và cơ chế revocation.

### 3.2. Client credentials grant

Một backend worker hoạt động theo quyền của chính Client có thể xin access token mới bằng **client credentials** mỗi khi cần, thay vì dùng refresh token.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <backend-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=inventory%3Aread&resource=https%3A%2F%2Fapi.example.test%2Finventory
~~~

`resource` là tham số theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) khi AS hỗ trợ. Trong RFC 6749, refresh token **thường không nên được cấp** cho client credentials grant; Client có thể xác thực để xin access token mới theo grant này.

**Không áp dụng client credentials trực tiếp cho SPA bằng cách nhúng shared secret trong JavaScript.** Một public client không có khả năng bảo vệ secret dài hạn như một backend.

### 3.3. Authorization flow mới khi cần ủy quyền lại

Nếu refresh token **hết hạn, bị thu hồi, bị phát hiện reuse hoặc grant/phiên không còn hợp lệ**, Client có thể phải bắt đầu lại luồng ủy quyền phù hợp, chẳng hạn **Authorization Code + PKCE** cho ứng dụng có người dùng.

Không phải mọi request refresh thất bại đều nên lập tức chuyển sang login mới. Cần phân biệt:

- Lỗi tạm thời của AS hoặc mạng;
- Refresh token thực sự không còn được AS chấp nhận;
- Client credential/cấu hình sai;
- Cần consent bổ sung hoặc tái xác thực;
- Scope/resource đích không còn được cấp.

**Một refresh token không thể tự làm tăng scope, đổi chủ thể hoặc bỏ qua chính sách AS.**

## 4. Lưu đồ gia hạn trước hạn từ Client đến Resource Server

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / Token Manager
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)

    C->>AS: Xin token bằng grant đã được phép
    AS-->>C: Access Token A + expires_in=600 + refresh token nếu có
    C->>C: Lưu token bảo vệ, lập lịch làm mới trước hạn
    C->>RS: GET /orders/123 với Token A
    RS->>AS: Token introspection
    AS-->>RS: active=true, aud=orders-api, scope=orders:read
    RS-->>C: 200 nếu quyền dữ liệu đạt

    Note over C: Tới mốc renewAt trước khi token A hết hạn
    C->>AS: refresh_token grant hoặc grant phù hợp
    AS->>AS: Xác thực Client/grant, kiểm tra trạng thái và quyền
    AS-->>C: Access Token B mới, expiry mới, refresh token mới nếu rotate
    C->>C: Lưu an toàn bundle token mới
    C->>RS: Request tiếp theo với Token B
    RS->>AS: Introspection Token B
    AS-->>RS: active=true, metadata Token B
    RS-->>C: Kết quả theo policy

    Note over C,AS: Token A không tự được kéo dài thời gian sống
~~~

**Điểm đặt ranh giới:** Client quyết định **khi nào cần xin mới**, nhưng **chỉ AS quyết định có cấp hay không**. RS quyết định request có được truy cập tài nguyên hay không dựa trên kết quả xác minh token hiện tại và chính sách riêng.

### 4.1. Điều gì được thay đổi sau gia hạn?

Một lần xin token mới có thể tạo:

| Thuộc tính | Token cũ | Token mới | Lưu ý |
|---|---|---|---|
| Giá trị Bearer token | A | B | Không tái sử dụng A như B. |
| `iat` | Thời điểm cấp A | Thời điểm cấp B | Thường khác, vì là hai token. |
| `exp` | Hạn A | Hạn B | Hạn mới theo AS; không lấy hạn cũ cộng bừa. |
| Scope | `orders:read` | Có thể cùng hoặc hẹp hơn | AS có thể thay đổi quyền đã cấp theo policy. |
| Audience | `orders-api` | Phải được cấp đúng resource | Không tự đổi audience từ Client. |
| Trạng thái A | Active hoặc revoked/expired | Không suy ra từ B | Token cũ có thể còn hiệu lực đến hạn. |
| Refresh token | RT1 | RT2 nếu rotation | Cần cập nhật atomically theo vòng quay. |

Mỗi access token có **vòng đời độc lập** theo AS. Nếu AS chỉ cho phép một token hoạt động cho một grant/phiên, token A có thể bị vô hiệu khi B được cấp; đó là **chính sách AS cụ thể**, không phải quy tắc mặc định của OAuth.

## 5. Tính mốc chủ động làm mới token

Một công thức đơn giản:

~~~text
expectedExpiry = tokenReceivedAt + expires_in
renewAt        = expectedExpiry - safetyMargin
~~~

Tuy nhiên, trong hệ thống phân tán, `tokenReceivedAt` và đồng hồ có sai số. Ta nên chọn **mốc hết hạn bảo thủ** và đưa vào safety margin đủ cho network, clock skew và thời gian xử lý.

### 5.1. Dùng monotonic clock khi có thể

Nếu Client chỉ dựa vào `Date.now()` cho khoảng thời gian ngắn, người dùng hoặc NTP thay đổi đồng hồ có thể làm lịch gia hạn lệch.

Với token được quản lý **trong một process đang chạy**, có thể dùng **monotonic clock** để đo elapsed time:

~~~text
t0 = monotonicNow()  // ngay trước token request
sendTokenRequest()
receiveTokenResponse(expires_in=600)
conservativeExpiry = t0 + 600 seconds
renewAt = conservativeExpiry - 90 seconds
~~~

Dùng `t0` trước request là một lựa chọn **bảo thủ**: trừ gián tiếp thời gian trao đổi mạng thay vì cộng toàn bộ `expires_in` kể từ lúc response tới. Nếu response không thể nhận được trước khi token đã gần hết hạn theo phép đo này, Client nên xin mới hoặc từ chối dùng token cũ.

**Monotonic timestamp không nên được persist qua process restart**. Sau restart, cần tái lập deadline từ dữ liệu thời gian tuyệt đối tin cậy hoặc xin token mới theo policy. Đừng so sánh monotonic time từ hai process khác nhau.

### 5.2. Chọn safety margin thế nào?

Một mô hình cấu hình có thể là:

~~~text
safetyMarginSeconds = max(
    fixedMinimumMargin,
    estimatedTokenRequestLatencyBudget
      + estimatedClockSkewBudget
      + requestTransitAndQueueBudget
)

renewAt = conservativeExpiry - safetyMarginSeconds
~~~

Ví dụ cấu hình mang tính minh họa:

| Thông số | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| Access token lifetime | 600 giây | 10 phút. |
| Minimum margin | 60 giây | Làm mới ít nhất 1 phút trước hạn. |
| Token endpoint latency budget | 15 giây | Bao gồm tail latency/retry có giới hạn. |
| Clock skew budget | 10 giây | Sai lệch đồng hồ có thể gặp. |
| API transit/queue budget | 5 giây | Trễ trước RS kiểm tra token. |
| Safety margin chọn | 90 giây | Bảo thủ hơn tổng ngân sách 30 giây. |
| Renew at | Khoảng 510 giây sau mốc cấp bảo thủ | Tương ứng 10:08:30 nếu cấp lúc 10:00. |

**Không có RFC nào quy định mọi Client phải gia hạn trước 60 hoặc 90 giây.** Token chỉ sống 30 giây không thể dùng margin cố định 90 giây; cần chính sách tỷ lệ theo lifetime, loại Client và độ trễ thực tế.

### 5.3. Safety margin có thể cần giới hạn bởi lifetime

Nếu token sống 60 giây, một margin 90 giây sẽ cho lịch `renewAt` trước cả thời điểm cấp. Cách xử lý:

~~~text
effectiveMargin = min(
    configuredSafetyMargin,
    maxAllowedMarginFraction * tokenLifetime
)

renewAt = expiry - effectiveMargin
~~~

Ví dụ với `maxAllowedMarginFraction=0.2`, token 60 giây có margin tối đa 12 giây. Nhưng nếu hạ tầng **thực sự cần 20 giây** để làm mới, token lifetime 60 giây có thể không phù hợp yêu cầu dịch vụ. Đừng giảm margin chỉ để “làm công thức hợp lệ” mà bỏ qua rủi ro; hãy điều chỉnh thiết kế/lifetime hoặc xử lý request bằng policy nghiêm ngặt hơn.

### 5.4. Jitter để tránh đồng loạt refresh

Nếu một triệu Client cùng nhận token 10 phút và đều gia hạn ở phút 9, AS có thể bị tải tăng đột biến. Có thể chọn **jitter ngẫu nhiên nhưng bị giới hạn** để phân tán thời điểm:

~~~text
baseRenewAt = expiry - safetyMargin
jitter      = randomUniform(0, maxEarlyJitter)
renewAt     = baseRenewAt - jitter
~~~

Jitter ở đây làm mới **sớm hơn**, không đẩy mốc tới sát hoặc quá hạn. Random cho jitter không cần làm token khó đoán; **sinh token vẫn phải dùng CSPRNG**.

Phải giới hạn jitter để không gia hạn gần như ngay sau khi cấp và gây vòng lặp token request.

## 6. Đừng dùng một timer duy nhất làm điều kiện bảo mật

Dù lập lịch `renewAt`, Client vẫn cần **kiểm tra hạn khi chuẩn bị sử dụng token**. Browser có thể ngủ, thiết bị bị suspend, backend restart, timer bị trì hoãn hoặc request bị xếp hàng.

Một chiến lược hai lớp:

1. **Background/idle renewal:** khi mốc `renewAt` tới, chủ động làm mới nếu còn nhu cầu sử dụng.
2. **On-demand guard:** trước khi gọi API, kiểm tra token có đủ thời gian còn lại theo policy hay không; nếu không, dùng một refresh được điều phối hoặc trả lỗi phù hợp.

Không được hiểu “timer chưa chạy” nghĩa token vẫn an toàn. Một access token hết hạn phải được Client ngừng gửi và RS từ chối nếu được trình.

### 6.1. Không refresh liên tục khi ứng dụng không sử dụng

Gia hạn theo timer vô thời hạn có thể:

- Tăng tải AS và mạng không cần thiết;
- Duy trì phiên lâu hơn mong đợi;
- Tăng số token/refresh token được phát hành và audit;
- Làm việc thu hồi quyền của người dùng khó quản lý hơn nếu Client cố duy trì session bất chấp chính sách.

Nên cân nhắc **refresh on demand** hoặc gia hạn nền chỉ khi ứng dụng còn hoạt động, phiên hợp lệ và Client thực sự sắp cần API. AS vẫn có quyền áp dụng absolute lifetime, inactivity timeout và yêu cầu đăng nhập lại.

## 7. Single-flight: tránh nhiều request cùng làm mới token

Một lỗi phổ biến khi token gần hết hạn:

~~~text
10:08:30: Request A thấy token gần hết hạn -> refresh.
10:08:30: Request B thấy token gần hết hạn -> refresh.
10:08:30: Request C thấy token gần hết hạn -> refresh.
~~~

Nếu Client có **refresh token rotation**, việc dùng **cùng refresh token nhiều lần** có thể bị AS coi là dấu hiệu replay/reuse. Hệ quả có thể là cả token family bị thu hồi theo policy, hoặc một request thất bại `invalid_grant`.

### 7.1. Single-flight per token context

Giải pháp là chia sẻ **một promise/giao dịch refresh đang chạy** cho mọi request trong cùng ngữ cảnh token:

~~~text
getValidAccessToken(context):
    token = cache[context]
    if token is usable past requiredSafetyWindow:
        return token.value

    if refreshInFlight[context] exists:
        return await refreshInFlight[context]

    refreshInFlight[context] = refreshTokenOnce(context)
    try:
        return await refreshInFlight[context]
    finally:
        delete refreshInFlight[context]
~~~

**Ngữ cảnh** có thể gồm issuer, Client ID, chủ thể hoặc tenant, resource/audience, scope đã được phê duyệt và grant/session. **Không dùng chung token sai audience/scope** chỉ vì token đều thuộc một AS.

### 7.2. Mã TypeScript cho token cache trong một process

Ví dụ thiết kế in-memory có `performance.now()` monotonic và single-flight. Hàm `fetchNewBundle` là **dependency có triển khai riêng**, thực hiện grant hợp lệ và lưu refresh token an toàn; đoạn này không tự xử lý HTTP.

~~~typescript
type TokenBundle = {
  accessToken: string;
  expiresInSeconds: number;
  // Không đặt refresh token ở nơi có thể ghi log.
};

type CachedToken = {
  token: string;
  safeExpiryMonoMs: number;
};

class ProactiveTokenManager {
  private current?: CachedToken;
  private refreshInFlight?: Promise<string>;
  private readonly marginMs = 90_000;

  constructor(
    private readonly fetchNewBundle: () => Promise<TokenBundle>
  ) {}

  async getToken(): Promise<string> {
    const now = performance.now();

    if (this.current &&
        now + this.marginMs < this.current.safeExpiryMonoMs) {
      return this.current.token;
    }

    if (!this.refreshInFlight) {
      this.refreshInFlight = this.renewOnce();
    }
    return this.refreshInFlight;
  }

  private async renewOnce(): Promise<string> {
    // Lấy mốc trước network request để ước lượng expiry bảo thủ.
    const requestStartMonoMs = performance.now();
    try {
      const bundle = await this.fetchNewBundle();
      if (!Number.isFinite(bundle.expiresInSeconds) ||
          bundle.expiresInSeconds <= 0) {
        throw new Error("invalid_expires_in");
      }

      const safeExpiryMonoMs =
        requestStartMonoMs + bundle.expiresInSeconds * 1000;

      // Không nhận token quá gần hạn sau request chậm.
      if (performance.now() + this.marginMs >= safeExpiryMonoMs) {
        throw new Error("new_token_too_close_to_expiry");
      }

      this.current = {
        token: bundle.accessToken,
        safeExpiryMonoMs
      };
      return this.current.token;
    } finally {
      this.refreshInFlight = undefined;
    }
  }
}
~~~

**Giới hạn của ví dụ:**

- Đây là quản lý trong **một process và một token context**; production cần cache tách theo issuer/audience/scope/chủ thể và có policy khi refresh thất bại.
- `performance.now()` không áp dụng để persist expiration qua reload/restart; token có thể phải được xin lại.
- Đoạn mã không lưu/rotate refresh token. `fetchNewBundle` phải tuân thủ **token endpoint, credential và rotation** của AS.
- Với token có lifetime rất ngắn, margin 90 giây phải được thay bằng cấu hình thích hợp.
- Không bao giờ ghi access token hoặc refresh token thô vào log.
- Kết quả từ đây chỉ cung cấp credential cho Client; **RS vẫn tự xác minh token và quyền API**.

### 7.3. Nhiều instance hoặc nhiều tab cần điều phối khác

Single-flight trong bộ nhớ chỉ giải quyết cùng một process. Khi BFF có 10 instance, mobile chạy nhiều worker hoặc SPA mở nhiều tab cùng giữ refresh token, nguy cơ refresh trùng còn tồn tại.

Các chiến lược:

- **Một backend/BFF là nơi duy nhất giữ và rotate refresh token** cho một session.
- Dùng **distributed lock hoặc compare-and-swap (CAS)** theo token family/session với generation/version.
- Khi instance A đã rotate, instance B phải đọc bundle mới **trước khi dùng refresh token cũ**.
- Xử lý crash giữa **AS cấp RT2** và **Client persist RT2**: không tự giả định RT1 vẫn dùng lại được; cần recovery theo hợp đồng AS hoặc yêu cầu ủy quyền lại nếu không thể phục hồi.
- Với browser multi-tab, cần cơ chế điều phối phù hợp nhưng không tự coi cơ chế thông báo tab là ranh giới bảo mật; vẫn phải bảo vệ token trước XSS và cân nhắc BFF.

**Không đặt distributed lock mà bỏ qua đồng bộ trạng thái.** Lock hết hạn, máy chủ mất kết nối, request bị retry hoặc transaction lưu RT2 bị lỗi vẫn có thể dẫn đến reuse.

## 8. Refresh token rotation: không chỉ là đổi access token

**Refresh token rotation** là cơ chế Authorization Server cấp refresh token mới khi Client sử dụng refresh token cũ, đồng thời vô hiệu refresh token trước đó theo policy. Đây là một cách giảm rủi ro replay, đặc biệt quan trọng với public client.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client hoặc BFF
    participant AS as Authorization Server
    C->>AS: refresh_token=RT1
    AS->>AS: Kiểm tra RT1 và trạng thái grant
    AS-->>C: Access Token B + Refresh Token RT2
    C->>C: Lưu bundle mới, ngừng dùng RT1
    C->>AS: refresh_token=RT2 ở lần kế tiếp
    AS-->>C: Access Token C + Refresh Token RT3
~~~

Khi RT1 đã được tiêu thụ mà lại xuất hiện ở một request khác, AS **có thể** coi đây là dấu hiệu reuse và thu hồi cả token family/grant tùy cấu hình. Không phải mọi AS có cùng thuật toán rotation/reuse detection.

### 8.1. Đồng bộ bundle của access token và refresh token

Một BFF lưu phiên trong database cần cập nhật **bundle nhất quán**, không giữ access token mới cùng refresh token đã hết hiệu lực.

~~~text
Session hiện tại:
    generation = 17
    accessToken = AT1
    refreshToken = RT1

AS chấp nhận RT1 và trả AT2 + RT2

BFF cập nhật atomically với điều kiện generation vẫn là 17:
    accessToken = AT2
    refreshToken = RT2
    generation = 18

Khi cập nhật thành công:
    - Mọi request mới đọc bundle generation 18.
    - Không dùng RT1 lần nữa.
~~~

Một phương án là **compare-and-swap (CAS)** theo session/version. Nếu CAS thất bại, phải đọc lại phiên và xác định ai đã thay đổi trạng thái. **Không retry mù quáng RT1**, vì AS có thể đã tiêu thụ nó.

### 8.2. Crash hoặc timeout sau khi AS đã rotate

Một trường hợp khó:

~~~text
T1: Client/BFF gửi RT1.
T2: AS xác minh RT1, cấp RT2 và vô hiệu RT1.
T3: Response bị mất hoặc process Client crash.
T4: Client chỉ còn RT1, chưa lưu RT2.
~~~

**Không được mặc định gửi lại RT1 là an toàn.** Nếu AS có reuse detection, request thứ hai có thể khiến grant bị thu hồi. Cần cơ chế phục hồi theo hợp đồng AS, idempotency nếu AS hỗ trợ, hoặc yêu cầu ủy quyền lại khi không thể bảo đảm an toàn.

### 8.3. Refresh token có thể hết hạn trước khi Client muốn gia hạn

Các nguyên nhân thường gặp:

- **Absolute lifetime** hoặc inactivity timeout của refresh token/grant.
- Người dùng đăng xuất, phiên bị vô hiệu hóa hoặc thay đổi mật khẩu theo policy.
- Refresh token bị thu hồi hoặc phát hiện bị dùng lại.
- Client authentication thất bại, sender-constrained token thiếu bằng chứng.
- Scope/consent hoặc resource không còn được phép.
- Hệ thống giới hạn số lần hoặc tần suất refresh.

Do đó, “làm mới trước hạn” **không phải quyền được gia hạn mãi mãi**. Với public client, cần bảo vệ refresh token theo [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), như rotation hoặc sender-constraining khi được hỗ trợ và phù hợp mô hình.

## 9. Xử lý lỗi token endpoint khác lỗi Resource Server

### 9.1. Lỗi khi Client xin token mới

| Kết quả từ AS/token endpoint | Ý nghĩa thường gặp | Hành động phù hợp |
|---|---|---|
| HTTP 200, access token hợp lệ | AS cấp token mới theo grant. | Lưu bundle được bảo vệ, thay thế token cho request mới. |
| `invalid_grant` | Refresh token/grant hết hạn, bị thu hồi, dùng lại, sai ngữ cảnh. | Không lặp vô hạn cùng RT; cân nhắc yêu cầu ủy quyền mới. |
| `invalid_client` | Confidential client xác thực sai, credential không còn hợp lệ. | Khắc phục cấu hình/credential server-side. |
| `invalid_scope` | Scope yêu cầu không được chấp nhận. | Không tự nâng quyền; điều chỉnh yêu cầu hoặc cấp quyền hợp lệ. |
| `invalid_target` | Resource indicator không hợp lệ/không được phép theo RFC 8707. | Xin token đúng resource được phê duyệt. |
| HTTP 429, 5xx | AS quá tải hoặc lỗi tạm thời. | Backoff/jitter, giới hạn retry theo deadline. |
| Timeout sau khi gửi refresh token | Không rõ AS đã tiêu thụ RT chưa. | Không retry RT cũ mù quáng khi có rotation. |
| TLS/DNS/certificate lỗi | Không thiết lập được kết nối tin cậy. | Không bỏ xác thực TLS hoặc gửi credential sang host khác. |
| JSON thiếu trường bắt buộc | Response không đúng hợp đồng. | Không dùng token bundle không đáng tin. |

**Tách lỗi cấu hình Client khỏi lỗi token lifetime.** Thay đổi đồng hồ local hoặc gửi lại refresh token liên tục không giải quyết được `invalid_client`, `invalid_scope` hay `invalid_grant`.

### 9.2. Lỗi API từ Resource Server

| Phản hồi RS | Ý nghĩa | Gia hạn có tự giải quyết không? |
|---|---|---|
| **401 `invalid_token`** | RS từ chối token do inactive, hết hạn, sai audience hoặc lý do hợp lệ khác. | Có thể xin token mới đúng context **một lần** theo policy; không chắc thành công. |
| **403 `insufficient_scope`** | Token có thể active nhưng thiếu scope endpoint. | **Không.** Refresh cùng quyền không tự tạo scope bổ sung. |
| **403/404 nghiệp vụ** | Chủ thể thiếu quyền trên dữ liệu cụ thể. | **Không.** Token mới không tự mở rộng quyền object. |
| **503 do introspection lỗi** | RS chưa xác minh được vì AS/network/sự cố phụ thuộc. | Không kết luận token sai; tránh bão refresh. |

Ví dụ RS từ chối token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Một anti-pattern nguy hiểm là:

~~~text
API trả 401 -> refresh -> gọi lại -> 401 -> refresh -> ...
~~~

**Giới hạn vòng lặp:** tối đa một lần xử lý 401 bằng token mới cho cùng request khi policy cho phép, sau đó dừng và báo lỗi có ngữ nghĩa. Với request gây side effect, **không tự replay** nếu chưa có idempotency key hoặc chiến lược chống lặp và biết trạng thái thao tác.

HTTP 401 của **introspection endpoint** vì credential RS sai cũng **không chứng minh access token Client bị thu hồi**. Cần phân loại và xử lý lỗi phụ thuộc riêng, có thể báo 503 từ RS.

## 10. Scope, audience và subject phải đúng sau khi gia hạn

Một token mới có thể còn hạn nhưng **không đúng đích sử dụng**. Ví dụ:

~~~text
API request:      GET /orders/123
RequiredAudience: orders-api
RequiredScope:    orders:read

New token:
  aud   = payments-api
  scope = payments:read
  active = true

=> orders-api phải từ chối, dù token vừa cấp.
~~~

### 10.1. Không tự nâng quyền nhờ refresh

RFC 6749 yêu cầu scope của access token được cấp từ refresh không vượt scope đã được cấp ban đầu theo grant. AS có thể **thu hẹp quyền** khi người dùng, Client hoặc chính sách thay đổi.

Nếu Client cần `orders:cancel` nhưng chỉ được cấp `orders:read`, phải xin quyền thông qua quy trình AS hợp lệ; không chỉ điền `scope=orders:cancel` rồi mong token được nâng quyền.

### 10.2. Cache token theo đúng ngữ cảnh

| Context | Audience | Scope | Sử dụng |
|---|---|---|---|
| Token O | `orders-api` | `orders:read` | Gọi orders-api. |
| Token P | `payments-api` | `payments:read` | Gọi payments-api. |

Một cache key thực tế có thể cần **issuer/AS, Client ID, chủ thể hoặc tenant, session/grant, resource/audience, scope**. Không dùng token user A cho user B hoặc token audience orders-api ở payments-api.

Với hệ thống nhiều dịch vụ, cân nhắc xin token riêng, `resource` theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), hoặc token exchange theo [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693) khi cần chuyển ngữ cảnh ủy quyền; mỗi cơ chế đều phải qua AS/policy.

### 10.3. User-delegated token khác workload token

- **User-delegated token:** phụ thuộc user session, consent, grant, scope và có thể cần reauthentication.
- **Client credentials token:** backend xác thực theo quyền workload, thường xin token mới bằng client credentials.
- **BFF:** browser có thể chỉ giữ session cookie, còn BFF giữ token/refresh token server-side và gia hạn nội bộ.

Client cần chọn grant và nơi lưu credential đúng loại; **không nhúng shared client secret trong SPA** để dùng client credentials.

## 11. Gia hạn trước hạn không thay thế token validation

Khi Client có Access Token B mới, Resource Server **vẫn phải introspect B hoặc xác minh bằng cơ chế đáng tin**. Kết quả `active:true` của Token A không thể tự được sao chép sang B.

| Lớp | Dữ liệu | Trách nhiệm |
|---|---|---|
| **Client token cache** | Access token, expires_in/deadline, refresh token nếu có. | Chủ động xin token mới và bảo vệ credential. |
| **AS token store** | Thời điểm cấp/hết hạn, thu hồi, grant, scope, audience. | Là nguồn trạng thái của token trong kiến trúc opaque. |
| **RS introspection cache** | Metadata `active`, `exp`, scope, audience đã xác minh. | Chỉ sử dụng trong TTL và ngữ cảnh được phép. |

### 11.1. RS phải giới hạn cache bởi expiration

~~~text
remainingLifetime = max(0, exp - currentTimeSeconds)
positiveCacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

Nếu AS không trả `exp`, RS phải có TTL hữu hạn theo hợp đồng. Không để cache Token A sống lâu hơn thời hạn Token A chỉ vì Client đã nhận Token B.

### 11.2. Thu hồi trước hạn vẫn có hiệu lực

AS có thể thu hồi Token A lúc 10:04 dù Client dự kiến refresh 10:08. Khi RS hỏi AS mới, nó có thể nhận:

~~~json
{"active": false}
~~~

**Client không được tiếp tục dùng Token A chỉ vì `expires_in` từ lúc cấp còn thời gian.** Nếu RS cache trạng thái active cũ, việc nhận biết thu hồi có thể trễ theo TTL; cần kiểm thử và bảo vệ theo SLO.

Nếu AS đã thu hồi cả grant/refresh token, Client không có quyền tự tạo Token B để vượt revocation. Gia hạn là request được AS đánh giá, không phải thao tác gia tăng hạn local.

### 11.3. Cache và AS outage

Nếu AS hoặc token store lỗi, RS **không được tự coi token active**. Nếu có cache introspection tin cậy còn TTL, RS có thể dùng theo policy. Nếu không có, RS cần **fail closed**, thường trả lỗi phụ thuộc như 503. Việc Client refresh token không giải quyết được mọi lỗi xác minh ở RS.

## 12. Bảo vệ token manager và credential

**Gia hạn trước hạn không làm giảm yêu cầu bảo vệ token.** Ngược lại, Client thường phải giữ một refresh token nhạy cảm và có logic tự động gửi token endpoint; sai sót ở đây có thể cho phép attacker xin access token liên tục.

| Môi trường | Cách tiếp cận | Điểm cần bảo vệ |
|---|---|---|
| **Browser SPA** | Public client, Authorization Code + PKCE; cân nhắc BFF. | XSS, token exposure, refresh rotation, không nhúng client secret. |
| **Backend/BFF** | Giữ access/refresh token server-side, confidential client khi bảo vệ được credential. | Encryption, quyền đọc/ghi session, refresh CAS, cookie/CSRF. |
| **Native mobile** | Public client, PKCE, OS secure storage nếu phù hợp. | Deep link, malware/root, log/debug, refresh token leakage. |
| **Backend worker** | Client credentials với credential bảo vệ trong KMS/secret manager. | Secret rotation, scope/audience tối thiểu, không log Authorization. |

Các giá trị **không được ghi rõ vào log/trace/analytics** bao gồm: access token, refresh token, Authorization header, Client secret, PKCE verifier, authorization code và token endpoint request body có refresh token.

Nên log **request ID, Client ID nếu được phép, issuer logic, resource, loại grant, token age bucket, kết quả refresh, số retry, latency và generation**. Không biến token thô thành metric label hoặc cache key xuất hiện trong log.

### 12.1. Sender-constrained token

Bearer token bị lộ có thể được trình lại nếu vẫn hợp lệ. Khi mô hình rủi ro yêu cầu mạnh hơn, cân nhắc:

- **mTLS certificate-bound access token** theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).
- **DPoP** theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), khi AS/Client/RS hỗ trợ token binding và proof đúng chuẩn.
- Access token ngắn hạn, scope/audience hẹp, bảo vệ phía Client và thu hồi.

**PKCE không tự ràng buộc access token với bên gửi sau khi cấp.** Sender constraint giảm khả năng replay khi attacker không có khóa, nhưng không loại trừ việc Client/thiết bị bị chiếm quyền.

### 12.2. BFF không miễn nhiễm rủi ro browser

Trong BFF, browser có thể dùng session cookie thay vì trực tiếp cầm access token. BFF tự gia hạn token theo grant và lưu refresh token server-side. Nhưng vẫn cần:

- Cookie `Secure`, `HttpOnly`, `SameSite` phù hợp;
- Bảo vệ CSRF và chống session fixation/hijacking;
- Kiểm soát XSS, vì script độc hại có thể điều khiển hành động qua session;
- Ràng buộc user/tenant/session trong token cache;
- Thu hồi session/token khi phát hiện chiếm quyền.

**Chuyển token khỏi browser là giảm bề mặt lộ credential**, không phải chứng minh mọi request đến BFF đều hợp lệ.

## 13. Resilience khi AS chậm hoặc mất kết nối

Proactive renewal thường bắt đầu lúc access token cũ **vẫn còn hạn**, tạo một khoảng để xử lý lỗi tạm thời. Tuy nhiên, Client không được gia tăng `exp` hay bỏ qua revocation để giữ uptime.

### 13.1. Làm gì khi refresh tạm lỗi nhưng AT cũ còn hạn?

Giả sử:

~~~text
10:08:30 Client bắt đầu xin token mới.
10:08:35 AS trả lỗi tạm thời.
10:10:00 Token cũ hết hạn.
~~~

Nếu token cũ chưa được biết là bị thu hồi và **còn đủ khoảng thời gian an toàn**, Client **có thể tiếp tục sử dụng token cũ theo policy** trong lúc retry refresh. Nhưng:

- Không gửi token sau thời hạn dự kiến hoặc khi đã được biết `invalid_token`.
- Không dùng token chỉ còn vài giây cho request yêu cầu lifetime tối thiểu dài hơn.
- Không tự coi token active chỉ nhờ Client tính `expires_in`; RS vẫn tự kiểm tra.
- Không kéo dài token bằng cách đổi `expires_in` trong cache local.
- Không giả định quyền/scope cũ còn nguyên khi AS vừa thu hồi grant.

### 13.2. Retry có ngân sách và backoff

Một chính sách retry minh họa:

~~~text
onRefreshFailure(error):
    classify(error)

    if error is permanent (invalid_grant, invalid_client, invalid_scope):
        stopAndHandleAuthorizationOrConfig()

    if transactionOutcomeUnknownAfterSendingRotatingRT:
        enterASDefinedRecoveryPath()
        doNotBlindlyReuseRT()

    if error may be temporary:
        if requestDeadlineReached or retryBudgetExhausted:
            stop
        else:
            delay = boundedExponentialBackoffWithJitter()
            retryWhenSafe()
~~~

Retry cần **deadline, giới hạn số lần, jitter**, và phải phân biệt timeout **trước** khi AS nhận request với timeout **sau** khi AS có thể đã rotate refresh token.

**Không chuyển sang một token endpoint không được cấu hình tin cậy** để “thử lại”, vì có thể làm lộ refresh token hoặc Client credential.

### 13.3. Circuit breaker không có quyền cấp token

Circuit breaker giảm bão request khi AS quá tải. Khi breaker mở:

- Client có thể dùng access token **còn hạn và đủ điều kiện** theo chính sách, nếu nó không đã bị từ chối.
- Request cần token mới nhưng không thể xin được phải trả lỗi có kiểm soát.
- Client không được kéo dài lifetime cũ.
- Chỉ thử khôi phục có giới hạn; không cho hàng nghìn Client retry đồng loạt.

### 13.4. Không phải lúc nào cũng cần background refresh

Một batch job chạy mỗi đêm có thể **xin access token mới khi bắt đầu job** thay vì giữ refresh token quanh năm. Một SPA đã idle lâu có thể ngừng refresh nền và yêu cầu ủy quyền lại khi người dùng quay lại, tùy chính sách.

Mục tiêu là giảm **tải AS, độ phức tạp token storage và rủi ro duy trì session không cần thiết**, thay vì cố làm mới mãi.

### 13.5. Lưu đồ quyết định trước mỗi request API

~~~mermaid
flowchart TD
    A["Client chuẩn bị gọi API"] --> B{"Có token đúng issuer, audience, scope và session?"}
    B -->|"Không"| C["Xin token mới bằng grant được phép"]
    B -->|"Có"| D{"Token còn đủ thời gian an toàn?"}
    D -->|"Có"| G["Gửi token đến Resource Server"]
    D -->|"Không"| C
    C --> E["Single-flight hoặc phối hợp refresh token rotation"]
    E --> F{"AS cấp token mới thành công?"}
    F -->|"Có"| H["Lưu bundle mới nhất quán"]
    H --> G
    F -->|"Không"| I{"Token cũ vẫn còn hạn và đáp ứng policy?"}
    I -->|"Có"| G
    I -->|"Không"| J["Không gửi token hết hạn, trả lỗi hoặc yêu cầu ủy quyền lại"]
    G --> K["RS tự xác minh active, audience, scope và quyền dữ liệu"]
~~~

Lưu đồ chỉ mô tả **lựa chọn phía Client** và bước xác minh riêng của RS. Nhánh dùng token cũ chỉ hợp lệ khi token đó chưa bị biết là `invalid_token`, không vượt expiration, đúng ngữ cảnh và đủ lifetime cho request; khi nghi ngờ thu hồi hoặc trạng thái không xác minh được, không tự cho phép quyền API.

## 14. Case study: BFF chủ động gia hạn token đọc đơn hàng

### Bối cảnh

- **AS:** `auth.example.test`.
- **Client:** `shopping-web` qua BFF.
- **RS:** `orders-api`.
- **Audience:** `orders-api`.
- **Scope:** `orders:read`.
- **Lifetime access token:** 600 giây.
- **Margin chủ động:** 90 giây; jitter làm mới sớm 0–20 giây.
- **Refresh token:** rotation mỗi lần refresh theo chính sách AS của ví dụ.
- **RS introspection cache:** TTL tối đa 10 giây, không quá `exp`.

Tất cả các con số trên đều là **dữ liệu giả định để học**, không phải quy tắc chuẩn OAuth.

### Dòng thời gian thành công

| Thời điểm | Hoạt động | Kết quả |
|---|---|---|
| 10:00:00 | AS cấp AT1 + RT1, AT1 hạn 10:10:00. | BFF lưu bundle bí mật. |
| 10:08:10–10:08:30 | Đến renewAt có jitter. | BFF single-flight chỉ tạo một refresh. |
| 10:08:20 | AS xác minh RT1, cấp AT2 + RT2. | RT1 bị tiêu thụ theo rotation. |
| 10:08:21 | BFF persist AT2/RT2 với generation mới. | Không dùng RT1. |
| 10:08:22 | BFF dùng AT2 gọi orders-api. | RS introspect AT2, kiểm tra scope/audience. |
| 10:10:00 | AT1 hết hạn tự nhiên nếu không bị thu hồi sớm. | BFF đã dùng AT2 cho request mới. |

### Khi hai instance tranh nhau RT1

Nếu BFF-A và BFF-B đồng thời đọc RT1 rồi cùng gửi refresh, AS có thể coi lần sử dụng thứ hai là reuse. Distributed lock/CAS cần phối hợp theo **session/token family**, có recovery cho lock timeout, CAS conflict và AS response bị mất.

**Chỉ dùng lock nội bộ mỗi instance là không đủ** nếu token store chia sẻ giữa nhiều instance.

### Khi AS gỡ scope

AT1 có `orders:read orders:cancel`, nhưng quyền `orders:cancel` vừa bị gỡ. Khi AS cấp AT2, nó có thể chỉ cấp `orders:read`.

BFF không được lấy danh sách scope đã cấp cho AT1 rồi gán cho AT2. RS phải introspect AT2 và từ chối endpoint cancel nếu scope đó không còn.

### Khi AT1 đã bị thu hồi

Nếu AS thu hồi AT1 lúc 10:04, AT1 có thể bị RS từ chối ngay cả khi Client nghĩ token còn hạn đến 10:10. BFF không được chờ tới lịch renewAt rồi tiếp tục gửi AT1; cần xử lý kết quả `invalid_token` theo policy.

Nếu AS thu hồi cả RT1/grant, việc refresh trước hạn cũng không được phép vượt qua trạng thái thu hồi. **Xin token mới là một phép cấp quyền của AS**, không phải một cách tự hồi sinh token.

## 15. Ma trận kiểm thử gia hạn trước hạn

| Kịch bản | Kết quả mong đợi |
|---|---|
| AT còn xa expiry | Dùng AT hiện tại đúng context, không gọi token endpoint dư thừa. |
| AT tới renewAt, RT hợp lệ | AS cấp AT mới theo grant, Client cập nhật bundle an toàn. |
| `expires_in` ngắn hơn margin cấu hình | Điều chỉnh policy hoặc từ chối token quá sát hạn, không refresh loop. |
| Token endpoint response rất chậm | Kiểm tra safe-expiry tính từ thời điểm bảo thủ, không dùng AT mới gần hết hạn. |
| Client đổi wall-clock hoặc NTP chỉnh giờ | Elapsed time trong process dùng monotonic clock khi thích hợp. |
| Process restart | Không so sánh monotonic timestamp của process cũ; tái lập policy an toàn. |
| Browser sleep, timer chưa chạy | On-demand guard phát hiện hết/gần hạn trước API request. |
| Hàng chục request đồng thời cùng context | Single-flight tạo một refresh và chia sẻ kết quả. |
| Nhiều BFF instance có cùng RT1 | Distributed coordination/CAS tránh hoặc xử lý reuse. |
| AS rotate RT1 → RT2 | Client lưu RT2, không tiếp tục dùng RT1. |
| AS đã tiêu thụ RT1 nhưng response bị mất | Không retry RT1 mù quáng; dùng recovery/re-auth theo AS. |
| Refresh token expired/revoked | Dừng retry `invalid_grant`; đánh giá authorization flow mới. |
| Confidential Client credential sai | Khắc phục `invalid_client`, không quy hết cho access token. |
| AS 429/5xx | Retry có ngân sách/backoff nếu an toàn, không gây bão. |
| Refresh cấp AT mới sai audience API đích | API từ chối; token manager không dùng token sai resource. |
| Refresh cấp scope hẹp hơn | API thiếu scope phải từ chối; Client không tự tăng quyền. |
| RS trả 403 insufficient_scope | Không làm mới vô hạn với cùng scope. |
| RS trả 401 invalid_token | Không tiếp tục dùng AT bị từ chối, chỉ thử token mới có giới hạn. |
| RS trả 503 introspection unavailable | Không coi token đã revoked, tránh bão refresh. |
| AT cũ revoked nhưng `expires_in` local còn | RS xác minh trạng thái và từ chối theo AS. |
| AT hết hạn nhưng client cache chưa xóa | Không gửi AT để vượt policy hết hạn. |
| RS introspection cache active qua mốc exp | TTL phải ngăn cache kéo dài hơn expiration. |
| Client credentials worker cần token mới | Xin bằng client credentials và Client authentication phù hợp. |
| SPA nhúng client secret để refresh | Không coi secret nhúng là confidential; sửa kiến trúc. |
| Cache token lẫn user/tenant | Phát hiện và từ chối sử dụng sai context. |
| XSS hoặc log lộ refresh token | Phải có kế hoạch thu hồi, giới hạn phạm vi và xử lý sự cố. |

## 16. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Gia hạn làm tăng `exp` của token cũ.” | Thường **AS cấp token mới** với vòng đời riêng. |
| “Có refresh token nghĩa là có thể gia hạn mãi.” | RT/grant có thể expired, revoked, rotated hoặc cần reauthentication. |
| “Chỉ cần refresh đúng giây cuối.” | Có network latency, clock skew và queue; nên có margin. |
| “Mọi Client đều phải refresh trước 60 giây.” | Margin tùy lifetime, latency và policy, không có một giá trị bắt buộc. |
| “Timer chưa chạy thì token chắc còn hạn.” | Timer có thể suspend; cần kiểm tra trước request. |
| “Nhiều refresh đồng thời càng nhanh.” | Có thể gây RT reuse và token family revocation. |
| “Refresh timeout cứ gửi lại RT cũ.” | AS có thể đã tiêu thụ RT; phải xử lý trạng thái không rõ. |
| “Refresh với cùng scope chữa được 403.” | Không tự tăng quyền, cần quy trình cấp quyền phù hợp. |
| “Token mới dùng được mọi API chung issuer.” | Phải xác minh audience/scope của token mới. |
| “Token còn hạn theo Client chắc active ở RS.” | AS có thể đã thu hồi; introspection phản ánh trạng thái theo thời điểm. |
| “Đổi token mới thu hồi token cũ tự động.” | Không phải mặc định OAuth; AS quyết định chính sách. |
| “AS lỗi thì kéo dài token cũ để giữ uptime.” | Không có quyền sửa expiration hoặc bỏ qua xác minh. |
| “PKCE ngăn replay của access token.” | PKCE bảo vệ code exchange, không tự ràng buộc Bearer token. |
| “Opaque token không cần lịch gia hạn.” | Client vẫn cần quản lý lifetime như các access token khác. |

## 17. Câu hỏi tự kiểm tra

1. Gia hạn trước hạn khác với sửa thời gian hết hạn của token đang giữ như thế nào?
2. Phân biệt `expires_in`, `exp`, `iat` và thời hạn refresh token.
3. Vì sao gửi request sát giây hết hạn vẫn có thể bị RS từ chối?
4. Khi nào dùng refresh token grant, client credentials grant, hoặc authorization flow mới?
5. Token sống 600 giây, margin 90 giây, jitter sớm 0–20 giây: khoảng thời gian renew dự kiến từ lúc cấp là bao nhiêu?
6. Vì sao dùng monotonic clock có lợi trong process, nhưng không persist timestamp đó qua restart?
7. Tại sao cần on-demand guard dù đã có timer tự refresh?
8. Single-flight giúp gì khi 50 request cùng cần access token mới?
9. Hai BFF instance dùng RT1 song song có thể gây điều gì dưới refresh token rotation?
10. Khi AS cấp RT2 nhưng response bị mất, vì sao retry RT1 có rủi ro?
11. `invalid_grant` và `invalid_client` tại token endpoint khác nhau như thế nào?
12. Một token mới có audience payments-api được gửi tới orders-api: RS phải làm gì?
13. Vì sao refresh không tự khôi phục scope đã bị AS gỡ?
14. Phân biệt 401 invalid_token, 403 insufficient_scope và 503 introspection unavailable.
15. Nếu AT1 còn hạn lúc AS 5xx, Client có thể dùng AT1 trong điều kiện nào?
16. Vì sao Client không được dùng AT1 quá expiration dù AS không thể kết nối?
17. Client gia hạn Token B có làm RS cache Token A bị invalidated tự động không?
18. Vì sao public client không nên nhúng shared client secret để xin token mới?
19. Thiết kế kiểm thử cho một SPA và một backend worker: chúng khác nhau về grant, token storage, rotation và retry thế nào?
20. Khi cần bảo đảm thu hồi trong 5 giây, ngoài lịch refresh của Client còn phải đo những tầng cache và đồng bộ nào?

**Ghi nhớ:** Gia hạn trước hạn nghĩa là **Client chủ động xin access token mới** trước khi token đang sử dụng hết hạn, với **safety margin, single-flight và chính sách retry** phù hợp. Token mới chỉ được cấp theo quyết định của **Authorization Server**, có thể mang scope/audience khác và refresh token rotation phải được xử lý nhất quán. **Resource Server vẫn phải xác minh active, audience, scope, expiration và quyền nghiệp vụ** qua introspection hoặc cơ chế tin cậy. Gia hạn không tự bỏ qua thu hồi, không thể tự kéo dài token đã hết hạn và không cho phép retry vô hạn khi credential/grant không còn hợp lệ.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)


