# Lịch rotation trong OAuth 2.0: lập kế hoạch thay token và khóa mà không gián đoạn xác thực

Trong hệ thống OAuth 2.0 sử dụng **opaque access token**, Authorization Server (AS) phát hành chuỗi token khó đoán và giữ thông tin hiệu lực ở phía server. Client gửi token đến Resource Server (RS); RS thường dùng **introspection** theo RFC 7662 để kiểm tra `active`, audience, scope, thời hạn và trạng thái thu hồi. Khi token hoặc credential sắp hết hạn, bị lộ hay phải thay theo chính sách, hệ thống cần một **lịch rotation** rõ ràng để không gián đoạn dịch vụ và không kéo dài quyền quá thời gian được phép.

Từ “rotation” thường bị dùng chung cho nhiều hành động khác nhau: **làm mới access token**, **thay refresh token sau mỗi lần sử dụng**, **đổi client secret/private key**, **đổi khóa HMAC dùng để tra cứu opaque token**, hoặc **thay chứng thư mTLS/khóa DPoP**. Các hành động này có đối tượng, điều kiện kích hoạt và yêu cầu tương thích khác nhau. **Không có một “lịch rotation 30 ngày” được OAuth 2.0 áp dụng cho mọi loại token và khóa.**

Bài học thuộc chương **Rotation**, tập trung vào cách **xây dựng, công bố, vận hành và kiểm thử lịch rotation**: chọn thời điểm dựa trên `expires_in`/`exp`, tránh refresh storm, ngăn refresh token replay, thiết kế chồng lấn khóa cũ–mới, xử lý sự cố và bảo đảm AS/RS vẫn đánh giá token theo trạng thái đáng tin.

## 1. Lịch rotation là gì?

**Lịch rotation** là tập quy tắc xác định:

1. **Đối tượng** cần thay: access token, refresh token, client credential, HMAC lookup key, chứng thư hay khóa sender-constrained.
2. **Khi nào** cần thay: trước hạn, sau một lần sử dụng, theo chu kỳ vận hành hoặc ngay khi có sự cố.
3. **Ai chịu trách nhiệm**: client/BFF, Authorization Server, quản trị hệ thống khóa hay Resource Server.
4. **Điều kiện an toàn**: client/grant còn hợp lệ, không tăng quyền, có đồng bộ giữa các instance và có bằng chứng credential mới đã sẵn sàng.
5. **Khi nào ngừng chấp nhận credential cũ**: theo `exp`, sau rotation single-use, khi hết thời gian chồng lấn hoặc ngay lúc revoke.
6. **Cách quan sát và phục hồi**: cảnh báo, rollback có kiểm soát, kiểm chứng introspection, log không chứa bí mật.

**Rotation không đồng nghĩa revocation.** Rotation thay credential để sử dụng credential mới. Revocation vô hiệu credential theo chính sách, có thể xảy ra bất kỳ lúc nào, kể cả trước lịch. Không tự cho rằng token cũ đã bị thu hồi chỉ vì client nhận token mới; cũng không giữ token cũ hoạt động nếu chính sách rotation yêu cầu nó bị consumed.

## 2. Bảng phân loại: mỗi credential có một lịch khác nhau

| Đối tượng | Khi nào thường thay | Ai kích hoạt | Điều cần bảo đảm |
|---|---|---|---|
| **Access token (AT)** | Trước khi hết hạn hoặc khi cần quyền/resource mới | Client/BFF xin token từ AS theo grant hợp lệ | AT mới có `exp`, scope, audience và trạng thái riêng |
| **Refresh token (RT) dùng rotation** | **Mỗi lần refresh thành công**, theo chính sách AS | AS trong giao dịch refresh | RT cũ bị consumed, RT mới thay thế nguyên tử; có replay detection |
| **RT family/session** | Khi hết absolute/idle lifetime hoặc có rủi ro, re-authorization | AS, user hoặc security policy | Không kéo dài grant vô hạn; có cơ chế vô hiệu family |
| **Client secret** | Theo chu kỳ credential management hoặc khi lộ | Chủ sở hữu client và AS | Cập nhật các client instance trước khi vô hiệu secret cũ |
| **Private key client authentication** | Trước hạn chứng thư/khóa, theo chính sách hoặc khi lộ | Client owner/KMS/AS | Công bố public key mới, ký bằng key mới, ngừng tin key cũ đúng lúc |
| **HMAC lookup key của opaque token store** | Theo key lifecycle policy, sau nghi ngờ lộ khóa | AS/token platform | Tra được token đang sống trong lúc chuyển đổi; không phục hồi token đã revoke |
| **Chứng thư mTLS** | Trước `notAfter` và theo PKI policy | Client owner/PKI, RS/AS | Chuỗi chứng thư và token binding phù hợp từng giai đoạn |
| **Khóa DPoP** | Theo chính sách client/key storage hoặc khi bị lộ | Client và AS theo profile | AT mới ràng buộc đúng khóa, proof mới phù hợp request |
| **Khóa ký JWT** (nếu hệ lai) | Theo ký/xác minh JWT và JWKS lifecycle | AS/KMS, RS | Giữ khóa xác minh cũ đến hết hạn JWT hợp lệ hoặc revoke theo sự cố |

**Không nên đưa khóa ký JWT vào kế hoạch bắt buộc của opaque token chỉ vì cả hai cùng là access token.** Opaque token có thể không dùng JWT signature; nó thường cần **token-state store** và **khóa HMAC/fingerprint** nếu triển khai lựa chọn đó.

### 2.1. Rotation định kỳ, theo sự kiện và khẩn cấp

| Kiểu lịch | Ví dụ | Tính chất |
|---|---|---|
| **Theo thời hạn token** | AT sống 10 phút, xin AT mới khi còn khoảng 1 phút | Chủ động tránh request hết hạn |
| **Theo lần sử dụng** | RT1 đổi thành RT2 khi client refresh thành công | Có thể xảy ra sau 1 phút hoặc 1 ngày; không cố định theo lịch đồng hồ |
| **Theo chu kỳ quản trị** | Đổi client secret mỗi N ngày theo policy tổ chức | Cần chuẩn bị, overlap, cutover và xác nhận |
| **Theo sự kiện bảo mật** | Phát hiện key compromise, RT reuse, lộ bearer token | Có thể vô hiệu ngay, ưu tiên containment hơn overlap |
| **Theo thay đổi hợp đồng** | Chuyển audience, scope hoặc thuật toán/credential profile | Có migration và thử nghiệm xuyên AS/RS |

Một lịch hoàn chỉnh cần **đường phản ứng ngoài lịch**. Nếu client secret bị lộ hôm nay, không thể chờ đến “đợt rotation cuối tháng”.

## 3. Chuẩn OAuth 2.0 quy định gì và không quy định gì?

Các tiêu chuẩn liên quan:

- **RFC 6749**: token endpoint, `expires_in`, authorization grant, refresh grant, giới hạn scope khi làm mới.
- **RFC 6750**: Bearer token usage, lỗi `invalid_token`/`insufficient_scope` ở RS.
- **RFC 7009**: revocation endpoint, thu hồi token và quan hệ với grant.
- **RFC 7662**: introspection, trong đó `active` bắt buộc; `exp`, `iat`, `aud` và `scope` là metadata có thể công bố.
- **RFC 8705**: mTLS client authentication và certificate-bound access token.
- **RFC 9449**: DPoP và xác minh proof đối với sender-constrained token.
- **RFC 9700**: OAuth 2.0 Security BCP, đặc biệt các yêu cầu bảo vệ refresh token cho public client.

**Không có yêu cầu chung “mọi access token phải rotation sau đúng 10 phút” hoặc “mọi client secret phải đổi đúng 90 ngày”.** TTL, margin, thời hạn overlap, lịch đổi khóa và SLO phụ thuộc mô hình rủi ro, khả năng AS, độ trễ mạng, thời hạn credential và chính sách tổ chức.

Theo RFC 9700, đối với **public client** sử dụng refresh token, AS cần áp dụng **refresh token rotation hoặc sender-constrained refresh token** nhằm phát hiện/giảm rủi ro replay theo yêu cầu của BCP. **RT rotation** là một cơ chế bảo mật theo **sự kiện refresh**, không có nghĩa phải gửi refresh request **mỗi X ngày** chỉ để được gọi là rotation.

## 4. Hai đồng hồ: thời gian còn hạn và thời điểm cần hành động

Để lên lịch thay access token, cần phân biệt:

| Mốc | Nguồn | Ý nghĩa |
|---|---|---|
| `issued_at` / `iat` | AS | Token được phát hành ban đầu lúc nào |
| `expires_at` / `exp` | AS / introspection | Mốc tuyệt đối token không còn được dùng theo hạn |
| `expires_in` | Token endpoint response | Thời hạn tính theo **giây**, dùng để client lập lịch |
| `received_at` | Client | Khi client nhận được token response |
| `refresh_deadline` | Client policy | Mốc client bắt đầu xin token mới |
| `cache_valid_until` | RS policy | Mốc cache introspection dương ngừng dùng |
| `rt_family_expires_at` | AS policy | Hạn tuyệt đối của quyền sử dụng RT family nếu có |

**Thời điểm bắt đầu refresh không phải thời điểm token hết hạn.** Nếu AS cấp AT1 với TTL 600 giây, client có thể chủ động refresh trước hạn 60 giây nhưng RS không được tự kéo dài `exp` thêm 60 giây.

### 4.1. Mốc thời gian minh họa

```text
2026-12-05 09:00:00 UTC    AT1 được AS phát hành
2026-12-05 09:00:00 UTC    iat = 1796461200
2026-12-05 09:10:00 UTC    exp = 1796461800

Client margin                60 giây
Jitter làm mới sớm           0..20 giây
Khoảng refresh khuyến nghị   09:08:40 đến 09:09:00 UTC
Token AT1 hết hạn thật       09:10:00 UTC
```

Giả sử client chọn jitter 12 giây, lịch thử refresh là khoảng **09:08:48 UTC**. Nếu thành công, AS cấp **AT2 mới**, metadata của AT2 có `iat`/`exp` riêng. AT1 **không tự bị đổi chuỗi hoặc “đặt lại exp”**.

### 4.2. Lưu ý về `expires_in`

Token endpoint có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT1-opaque-example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT1-opaque-example"
}
```

Client không tự giải mã opaque token để lấy `exp`. Nó dựa vào `expires_in`, hợp đồng token endpoint và mốc thời gian mà chính client đo được. **`expires_in` là số giây**, trong khi `Date.now()` ở JavaScript là milliseconds; lẫn hai đơn vị có thể dẫn tới refresh quá sớm hoặc dùng token sau hạn.

## 5. Công thức chọn lịch proactive access token renewal

Một mô hình thực dụng:

```text
T0 = monotonic timestamp khi client bắt đầu token request
L  = expires_in_seconds * 1000
M  = safety_margin_ms
J  = random_jitter_ms, 0 <= J <= allowed_jitter_ms

estimated_usable_deadline = T0 + L - M
scheduled_refresh_time    = estimated_usable_deadline - J
```

**Vì dùng T0 tại lúc bắt đầu request**, phép tính có xu hướng bảo thủ hơn cách bắt đầu đếm từ lúc client nhận response, giúp không cộng nhầm network round-trip vào lifetime. Đây là **mô hình client**, không phải timestamp `exp` chính thức của AS.

Margin nên đủ bao phủ:

- Token endpoint latency p95/p99 và retry budget.
- Network round-trip, hàng đợi gateway và scheduler delay.
- Clock skew khi dùng timestamp tuyệt đối ở nhiều host.
- Thời gian chuẩn bị và gửi request tới Resource Server.
- Tính nhạy cảm của request (GET ngắn khác một workflow ghi dữ liệu dài).

Một mô hình tính:

```text
M = bounded(
      token_endpoint_latency_p99
      + network_budget
      + clock_skew_budget
      + application_scheduling_buffer
    )
```

`bounded` là **quy tắc chính sách của hệ thống**, không phải thuật toán bắt buộc của OAuth. Cần kiểm soát `M + J < L` để tránh token mới được cấp đã lập tức vào vòng refresh vô hạn. Nếu lifetime rất ngắn, nên xem lại TTL hoặc cách phối hợp ứng dụng thay vì âm thầm lặp refresh liên tục.

### 5.1. Ví dụ chính sách theo thời hạn

| AT lifetime minh họa | Base margin | Jitter sớm | Bắt đầu rotation khoảng |
|---|---|---|---|
| 60 phút | 120 giây | 0–30 giây | Khi còn 120–150 giây |
| 10 phút | 60 giây | 0–20 giây | Khi còn 60–80 giây |
| 2 phút | 15 giây | 0–5 giây | Khi còn 15–20 giây |
| 30 giây | 5 giây | 0–2 giây | Khi còn 5–7 giây |

Đây **không phải ngưỡng chuẩn**, và chỉ hợp lý nếu quan sát latency/skew cho phép. Với mobile network chậm hoặc hệ thống có p99 lớn, các ngưỡng ví dụ có thể **quá nhỏ**.

### 5.2. Jitter để tránh refresh storm

Nếu hàng chục nghìn client được cấp token ở mốc tròn giờ và đều refresh khi còn đúng 60 giây, AS có thể nhận một **đợt tải đột ngột**. Jitter nên phân tán thời điểm **sớm hơn deadline an toàn**:

```text
refresh_at = expiry_estimate - margin - bounded_random_jitter
```

**Không cộng jitter theo hướng làm trễ** vượt deadline. Khi retry sau lỗi 429/503, dùng **backoff có jitter** nhưng vẫn tôn trọng hạn token; không giữ AT cũ sống thêm chỉ vì token endpoint quá tải.

### 5.3. Lazy refresh và timer chạy nền

Không phải client nào cũng cần vòng timer độc lập:

- **Client ít request:** kiểm tra thời gian còn lại **trước mỗi API request** rồi refresh nếu cần.
- **Backend có tải liên tục:** single-flight refresh theo deadline hoặc khi có request đầu tiên vào vùng gần hạn.
- **Browser/mobile:** timer có thể bị throttle/suspend; khi app resume phải kiểm tra lại deadline, không tin timer đã chạy đúng.
- **Batch job:** nếu job dài, xác định các chặng gọi API và yêu cầu token phù hợp ở **điểm sử dụng**, tránh mang AT gần hết hạn sang chặng kế tiếp.

Timer chỉ là **tối ưu thực thi lịch**, không phải bằng chứng token hợp lệ. RS vẫn phải xác minh theo AS/policy.

## 6. Rotation access token khác gì refresh token rotation?

**Access token renewal:** client dùng grant được phép để nhận **AT mới**. Token AT cũ có thể còn hợp lệ đến `exp` nếu không bị revoke theo chính sách. Không có yêu cầu OAuth chung phải vô hiệu AT1 ngay khi cấp AT2.

**Refresh token rotation:** khi client **dùng một RT hợp lệ**, AS cấp RT mới và vô hiệu RT đã dùng theo mô hình single-use; AS lưu quan hệ family/generation để phát hiện reuse. Rotation được thực thi **ở token endpoint**, không phải RS.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Token Manager
    participant A as Authorization Server
    participant S as Refresh Family Store
    participant R as Resource Server
    Note over C: AT1 gần hết hạn
    C->>A: Refresh grant với RT1
    A->>S: Kiểm tra client, grant, family và RT1
    S-->>A: RT1 là current và ACTIVE
    A->>S: Atomic: consume RT1, tạo RT2 và AT2
    S-->>A: Commit thành công
    A-->>C: AT2 + RT2 nếu rotation
    C->>C: Lưu AT2/RT2 nhất quán
    C->>R: Authorization: Bearer AT2
    R->>A: Introspect AT2
    A-->>R: active=true, exp, aud, scope
    R-->>C: Kết quả API sau kiểm tra quyền
```

**Không đồng nhất “cứ đủ 30 ngày thì RT đổi” với refresh token rotation theo RFC 9700.** Nếu AS áp dụng rotation, RT đổi **khi được sử dụng hợp lệ**; thời gian thực giữa hai lần có thể rất khác nhau. AS vẫn có thể áp dụng **absolute expiry, idle expiry, family lifetime** hoặc yêu cầu cấp grant mới theo lịch của sản phẩm.

## 7. Lập lịch RT khi có absolute lifetime và idle lifetime

Refresh token có thể được AS quản lý bằng một hoặc nhiều giới hạn:

| Khái niệm | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
| **Absolute lifetime** | RT family hết hiệu lực tối đa sau 30 ngày kể từ grant | Rotation không tự làm phiên kéo dài mãi |
| **Idle timeout** | RT hết hiệu lực nếu không được dùng trong 7 ngày | Phiên không hoạt động bị yêu cầu xác thực/cấp quyền lại |
| **Rotation-on-use** | RT1 consumed khi refresh thành công, RT2 được cấp | Token cũ không được dùng lần thứ hai |
| **Reuse detection** | RT1 đã consumed bị gửi lại | AS xử lý replay và có thể revoke RT family |
| **Session/grant revocation** | User logout, admin disable hoặc incident | RT không còn được phép phát hành AT mới |
| **Sender constraint** | RT bound với khóa/chứng thư của client | Ngăn dùng RT bị sao chép khi không có proof tương ứng |

Các thời hạn 30/7 ngày trong bảng **chỉ là ví dụ policy**, không phải quy định chung của OAuth. Client cần biết khi nào phải **re-authorization**, vì đổi RT không thể vượt quá absolute lifetime mà AS đã quy định.

### 7.1. Có nên chủ động dùng RT chỉ để giữ phiên sống?

Không tự động. Nếu client liên tục refresh RT chỉ để tránh idle timeout mà không có hoạt động có ý nghĩa, nó có thể đi ngược chính sách bảo mật/UX của AS. Hệ thống phải định nghĩa rõ **thế nào là hoạt động**, quy tắc idle extension, consent và điều kiện cần fresh authentication.

**RT rotation không thay thế user authentication freshness.** AT vừa cấp từ RT có `iat` mới, nhưng không chứng minh người dùng vừa đăng nhập; với tác vụ nhạy cảm cần cơ chế step-up/`auth_time` phù hợp.

### 7.2. Mỗi lần refresh phải cấp AT mới có metadata mới

AS kiểm tra current grant và cấp AT theo quyền **hiện tại**, không sao chép mù quáng scope/audience từ token cũ:

```text
AT1.iat   = t0
AT1.exp   = t0 + 600s
AT1.scope = orders:read

refresh RT1 ở t1:
  AT2.iat   = t1
  AT2.exp   = t1 + TTL_new
  AT2.scope = granted_scopes_under_current_policy
```

Nếu user/tenant bị giảm quyền, AT2 có thể được cấp scope hẹp hơn hoặc refresh bị từ chối. **Lịch rotation không tạo quyền mới và không khôi phục grant đã revoke**.

## 8. Single-flight: lịch rotation phải chịu được request song song

Một client có thể gửi 30 API request khi AT chỉ còn 45 giây. Nếu cả 30 request đều gọi refresh endpoint với **cùng RT1**, một request có thể thành công, số còn lại bị xem là dùng lại RT đã consumed.

```text
Request A -> refresh(RT1) -> AT2 + RT2
Request B -> refresh(RT1) -> invalid_grant / replay
Request C -> refresh(RT1) -> invalid_grant / replay
```

Cần **single-flight** cho cùng session/grant trong một process: nếu đã có refresh đang chạy, các request khác **chờ cùng kết quả**. Nếu nhiều BFF instance/worker có thể sử dụng cùng RT, cần **distributed coordination** qua lock/lease có fencing, CAS trên session version, hoặc một token manager thống nhất.

### 8.1. Giả mã token manager

```text
get_access_token(session, endpoint):
    state = load_session_token_state(session)
    remaining = estimate_remaining_lifetime(state.access_token)

    if remaining > required_refresh_margin(endpoint):
        return state.access_token

    acquire_or_join_single_flight_refresh(session.id, state.version)
    recheck_current_state_after_coordination()

    if access_token_now_has_sufficient_remaining_lifetime:
        return latest_access_token

    result = request_new_token_with_current_valid_grant()
    if result.success:
        CAS_persist_AT_and_rotated_RT(state.version, result)
        notify_waiters_of_new_generation()
        return latest_access_token

    if result.invalid_grant:
        stop_using_current_refresh_family()
        return REAUTHORIZATION_REQUIRED

    if result.transient_failure:
        return existing_AT_only_if_still_valid_and_allowed
    return FAILED_CLOSED
```

**Không xem client-side lock là biện pháp bảo mật duy nhất.** AS vẫn phải bảo đảm RT single-use bằng transaction/CAS, vì client hợp lệ và attacker có thể gửi cùng RT từ các tiến trình không phối hợp.

### 8.2. Atomic rotation ở AS

```text
BEGIN_ATOMIC_STATE_CHANGE
  verify RT1 is current / ACTIVE / not expired
  verify client, grant, resource and sender-binding
  mark RT1 as CONSUMED
  persist RT2 as current generation + 1
  persist AT2 with new iat, exp, aud, scope
  update family state
COMMIT
```

Đây là **mô hình giao dịch logic**. Nếu RT/AT/grant ở các kho khác nhau (SQL + Redis + event bus), một transaction trong một KV store không tạo nguyên tử xuyên toàn bộ hệ thống. Cần thiết kế consistency và recovery cho trường hợp lỗi từng phần.

### 8.3. Timeout sau khi AS đã rotate: đừng retry RT1 mù quáng

```text
Client gửi RT1
AS consume RT1, commit RT2 và AT2
Đường truyền lỗi trước khi response tới client
Client không có RT2
```

Nếu client gửi lại RT1, AS có thể coi đó là **replay** và revoke family. Lịch rotation phải có **chiến lược timeout/recovery** phù hợp AS, không phải “retry vô hạn cùng token”. Tùy profile, client cần khởi động lại authorization flow hoặc dùng một protocol phục hồi đã được AS hỗ trợ; không tự thêm “grace reuse” tùy tiện làm mất khả năng phát hiện đánh cắp RT.

## 9. Ví dụ lập lịch cho client backend

Ví dụ TypeScript dưới đây minh họa logic **proactive AT renewal + single-flight trong một process**. Nó giả định client/BFF giữ refresh token ở vùng được bảo vệ; hàm `refreshAtTokenEndpoint` đã thực hiện OAuth client authentication, TLS, parse response và kiểm tra chính sách.

```typescript
type TokenState = {
  accessToken: string;
  refreshToken: string;
  usableUntilMonotonicMs: number;
};

type TokenResponse = {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  expires_in: number;
};

let state: TokenState;
let inFlight: Promise<TokenState> | null = null;

declare function refreshAtTokenEndpoint(rt: string): Promise<TokenResponse>;
declare function persistSessionTokensAtomically(next: TokenState): Promise<void>;

async function getTokenForApi(): Promise<string> {
  const refreshMarginMs = 60_000; // Ví dụ policy cho AT TTL đủ dài.
  if (state.usableUntilMonotonicMs - performance.now() > refreshMarginMs) {
    return state.accessToken;
  }

  if (inFlight === null) {
    const old = state;
    const startedAt = performance.now();
    inFlight = (async () => {
      const response = await refreshAtTokenEndpoint(old.refreshToken);
      if (response.token_type.toLowerCase() !== "bearer" ||
          !response.access_token ||
          !Number.isSafeInteger(response.expires_in) ||
          response.expires_in <= 0) {
        throw new Error("Invalid token endpoint response");
      }

      const next: TokenState = {
        accessToken: response.access_token,
        refreshToken: response.refresh_token ?? old.refreshToken,
        // Tính từ lúc gửi request, không từ lúc nhận response.
        usableUntilMonotonicMs: startedAt + response.expires_in * 1000
      };
      await persistSessionTokensAtomically(next);
      state = next;
      return next;
    })();
  }

  const task = inFlight;
  try {
    return (await task).accessToken;
  } finally {
    if (inFlight === task) inFlight = null;
  }
}
```

**Giới hạn của ví dụ (bắt buộc hiểu trước khi dùng thật):**

- Chỉ phối hợp **trong một process**; nhiều instance cần CAS/lock/fencing trên session/grant.
- `performance.now()` là monotonic clock theo process, **không dùng giá trị cũ sau restart**. Khi khôi phục từ storage phải tái tính deadline từ thông tin đáng tin hoặc refresh trước request.
- Hàm giả định RT có sẵn; nếu grant `client_credentials` hoặc AS không cấp RT, dùng cơ chế xin AT mới theo grant, không gọi refresh giả.
- `persistSessionTokensAtomically` phải xử lý **RT rotation** và kiểm tra session version để không ghi đè RT mới bằng state cũ.
- Nếu AT lifetime ≤ margin hoặc token đã sát hạn, cần policy cap margin và tránh vòng refresh liên tục.
- Chưa có logic timeout recovery cho RT đã consumed, invalid_grant, rate limit, DPoP/mTLS, sender proof và clock skew ở nhiều host.
- Không lưu token/RT thô trong log hoặc frontend local storage chỉ vì ví dụ có biến string.

Ví dụ cho thấy **client chỉ lập lịch yêu cầu token mới**. AS vẫn quyết định có chấp nhận grant/RT không; RS vẫn kiểm tra `active`/scope/audience tại request.

## 10. Lịch rotation cho grant `client_credentials`

Nhiều workload backend dùng `client_credentials` và **không có refresh token**. RFC 6749 ghi nhận RT thông thường **không nên** cấp với grant này. Khi AT gần hết hạn, service dùng client authentication hợp lệ để **xin AT mới**.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

Với workload chạy thường xuyên:

1. Cache AT ở nơi được bảo vệ và biết deadline bảo thủ.
2. Một token manager giữ **single-flight** để tránh mọi request xin AT mới cùng lúc.
3. Lên lịch proactive renewal với margin/jitter như mục 5.
4. Nếu AS 429/503, retry có backoff trong ngân sách thời gian; không dùng AT sau `exp`.
5. Rotation **client secret/private key** là lịch khác với lịch **AT renewal**; cần quản lý cả hai.

Không nhúng client secret vào ứng dụng browser hoặc mobile chỉ vì service cần lịch cấp token mới. Confidential client cần nơi lưu credential thích hợp như secret manager/HSM/KMS và kiểm soát quyền truy cập.

## 11. Lịch định kỳ cho client secret

Client secret có thể có vòng đời nhiều ngày/tháng tùy chính sách tổ chức và khả năng AS hỗ trợ. Mục tiêu rotation là giảm thời gian một credential bị lộ có thể tiếp tục được sử dụng, đồng thời tránh outage do deploy chưa đồng bộ.

### 11.1. Quy trình chuẩn bị – chồng lấn – cutover – retire

```mermaid
flowchart LR
  A[Kiểm kê client và owner] --> B[Tạo secret mới, lưu trong secret manager]
  B --> C[AS cho phép secret mới theo policy]
  C --> D[Triển khai client dùng secret mới]
  D --> E[Canary + giám sát token endpoint]
  E --> F{Mọi client instance đã chuyển?}
  F -->|Chưa| D
  F -->|Đã| G[Vô hiệu secret cũ đúng hạn]
  G --> H[Kiểm chứng secret cũ bị từ chối + audit]
```

Trong **planned rotation**, AS có thể hỗ trợ **hai secret hợp lệ đồng thời trong một cửa sổ chồng lấn**, nếu sản phẩm có tính năng đó. Nếu AS chỉ cho một secret, cần phương án thay theo nhóm/cắt chuyển phù hợp, có thể gây gián đoạn ngắn và phải được thông báo.

### 11.2. Lịch vận hành minh họa

| Mốc tương đối | Công việc | Bằng chứng hoàn thành |
|---|---|---|
| `T−14 ngày` | Kiểm kê các instance, owner, vòng đời secret cũ | Có danh sách consumer và kế hoạch rollback |
| `T−7 ngày` | Tạo secret mới, cập nhật secret manager và AS | Secret mới sử dụng được ở môi trường kiểm thử |
| `T−2 ngày` | Canary/rollout theo nhóm instance | Token endpoint xác thực thành công với secret mới |
| `T` | Cắt toàn bộ traffic sang secret mới | Telemetry cho thấy không còn request dùng secret cũ |
| `T+2 ngày` | Vô hiệu secret cũ nếu policy overlap cho phép | Secret cũ bị từ chối, token issuance bình thường |
| `T+3 ngày` | Audit, cập nhật inventory và hoàn tất ticket | Không còn consumer cũ hoặc secret bị log |

Các ngày trên **chỉ là ví dụ để minh họa quy trình**, không phải chu kỳ bảo mật bắt buộc. Với credential bị lộ, **không chờ T+2 ngày**: ưu tiên chặn secret cũ ngay khi đã có phương án containment theo incident policy.

### 11.3. Secret mới không tự thu hồi AT đã cấp

Đổi credential của confidential client thường **chặn việc cấp token mới bằng credential cũ** sau khi retire. Access token đã phát hành trước đó có thể vẫn còn `active:true` đến `exp` nếu AS không thực thi revocation/grant-state gating.

Nếu nghi ngờ compromise, kế hoạch cần **thu hồi token/grant bị ảnh hưởng** và xác minh introspection, không chỉ đổi một secret trong secret manager.

## 12. Rotation khóa HMAC dùng để tra cứu opaque token

Một AS có thể tránh lưu bearer token thô ở token store bằng cách tra theo khóa được dẫn xuất:

```text
lookup_key = "at:v4:" + hex(
  HMAC_SHA256(K_lookup_v4, "access-token:" || raw_opaque_token)
)
```

**HMAC lookup key** khác với **opaque access token secret** và khác **khóa ký JWT**. Khi `K_lookup_v4` đổi thành `K_lookup_v5`, cùng một token sẽ cho ra HMAC khác. Nếu AS chỉ còn biết `v5`, các AT/RT được lưu dưới key theo `v4` có thể **không còn tra cứu được**.

### 12.1. Vòng đời khóa: PREPARE → DUAL-READ → NEW-WRITE → RETIRE

Một kế hoạch hợp lý khi **không có sự cố lộ khóa**:

1. **PREPARE:** tạo `K_lookup_v5` trong secret manager/HSM; phân phối tới toàn bộ AS instance được phép.
2. **READ-OLD-AND-NEW:** mỗi instance có khả năng tra cứu bằng v4 và v5 **theo key version được tin cậy**, hoặc theo cơ chế tra một số khóa được phép có giới hạn.
3. **WRITE-NEW:** AS bắt đầu phát hành token mới với HMAC/index v5; token cũ v4 vẫn tra được.
4. **DRAIN:** chờ token v4 hết hạn/được thu hồi, hoặc migrate index một cách nhất quán.
5. **RETIRE:** xóa quyền sử dụng v4 khi không còn credential hợp lệ phụ thuộc vào v4; xác minh không gây lỗi introspection.
6. **AUDIT:** kiểm tra số lookup dùng v4, lỗi key version và việc token đã revoke không hoạt động lại.

```mermaid
gantt
    title Ví dụ giai đoạn planned HMAC lookup-key rotation
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Khóa mới
    Tạo và phân phối v5           :a1, 2026-12-01, 3d
    Duy trì đọc v4 + v5           :a2, 2026-12-04, 25d
    Phát hành token mới bằng v5   :a3, 2026-12-05, 24d
    section Khóa cũ
    Theo dõi token v4 còn sống    :a4, 2026-12-05, 22d
    Kiểm chứng retire v4          :a5, 2026-12-27, 2d
```

**Biểu đồ chỉ minh họa cách chồng lấn**, không đặt lịch thật cho hệ thống. Nếu refresh token v4 có thể sống **90 ngày**, ví dụ retire sau 25 ngày là **không hợp lệ** trừ khi đã migrate/thu hồi credential phụ thuộc v4 bằng cách an toàn.

### 12.2. Cửa sổ giữ khóa cũ phải dựa vào lifetime thực tế

```text
retire_old_lookup_key_after >=
    latest_possible_expiry_of_all_credentials_indexed_with_old_key
    + allowed_operational_safety_buffer
```

Đây là **điều kiện bảo thủ minh họa**, không phải công thức OAuth bắt buộc. Với AT TTL 10 phút và RT family sống 30 ngày, khóa cũ vẫn có thể cần được dùng cho RT trong thời gian dài hơn, nếu không có cơ chế chuyển index. **Không lấy AT TTL ngắn làm cơ sở retire khóa HMAC RT**.

Nếu hệ thống dùng **key version gắn vào token identifier** để chọn lookup key, phải bảo đảm version không thay thế phần secret và không tạo khả năng đoán token. Nếu tra nhiều khóa, giới hạn số version và thời hạn hỗ trợ để tránh tăng tải/side-channel.

### 12.3. Khi khóa HMAC bị lộ

**Planned rollover có overlap** khác **emergency key compromise**. Nếu `K_lookup_v4` bị lộ cùng dữ liệu token store hoặc hệ thống bị xâm nhập, có thể phải:

- Cách ly quyền truy cập khóa/store và điều tra phạm vi.
- Tạo khóa mới bằng nguồn tin cậy, rotate chính sách quản lý bí mật.
- Thu hồi token/grant có nguy cơ bị ảnh hưởng hoặc buộc cấp mới theo incident policy.
- Giới hạn hoặc chấm dứt đọc khóa cũ dù điều đó khiến token cũ mất hiệu lực.
- Kiểm tra cache/backup/replica và chứng minh token đã revoked không sống lại.

Không cố duy trì overlap dài **chỉ vì muốn tránh logout** khi đang có bằng chứng khóa cũ bị lộ.

## 13. Lịch rotation DPoP và mTLS certificate

### 13.1. DPoP key rotation

Theo RFC 9449, DPoP-bound access token gắn với một public key; client gửi **DPoP proof** ở mỗi request để chứng minh quyền sở hữu private key. Nếu client đổi khóa DPoP:

1. Tạo key pair mới ở nơi bảo vệ thích hợp.
2. Hoàn thành flow xin **AT mới ràng buộc với khóa mới** theo khả năng AS.
3. Sử dụng proof ký bằng private key mới khi gọi RS với AT mới.
4. Đảm bảo các request đang chạy dùng **AT/khóa nhất quán**, không ký proof bằng khóa cũ cho token ràng buộc khóa mới.
5. Khi retire khóa cũ, không dùng lại AT cũ nếu không còn chứng minh được sender constraint.

Không đơn giản đổi DPoP key ở client rồi tiếp tục dùng AT cũ như bearer. Với token cần DPoP proof, RS phải xác minh `htm`, `htu`, `iat`, `jti`, `ath`, khóa và nonce khi có.

### 13.2. mTLS certificate rotation

Với RFC 8705, AT có thể được ràng buộc với chứng thư client. Một kế hoạch đổi cert cần:

- Cấp cert mới trước hạn `notAfter`; kiểm tra chain, trust anchors, certificate mapping.
- Cập nhật client authentication tại token endpoint nếu AS dùng mTLS.
- Xin AT mới phù hợp **chứng thư mới** theo policy.
- Giữ đúng routing giữa token và cert cũ/mới trong cửa sổ overlap nếu được phép.
- Vô hiệu chứng thư/credential cũ đúng kế hoạch hoặc ngay khi compromise.

**`Authorization: Bearer ...` vẫn có thể xuất hiện với mTLS-bound access token**, nhưng bearer string một mình không đủ: RS phải đối chiếu chứng thư client với binding đã được AS xác nhận.

### 13.3. Không trộn ba vòng đời

| Rotation | Điều thay đổi | Điều không tự thay đổi |
|---|---|---|
| DPoP key | Private/public key dùng proof | Grant và scope không tự tăng |
| mTLS cert | Chứng thư và khóa xác thực kết nối | AT cũ không tự gắn với cert mới |
| Client secret | Credential xác thực client với AS | AT đã phát hành không tự revoke |

Mỗi kế hoạch cần có **owner và điều kiện cutover riêng**; không giả định một nút “Rotate all” có thể thay an toàn mọi credential trong cùng một transaction.

## 14. Lịch rotation cho hệ sử dụng JWT song song opaque token

Nền tảng có thể cấp **opaque token** cho một nhóm API, **JWT access token** cho nhóm khác. Khi rotate khóa ký JWT:

- AS ký JWT mới bằng key mới có `kid` thích hợp.
- RS phải biết khóa xác minh mới trước hoặc đồng thời với thời điểm AS bắt đầu phát JWT ký mới.
- Nếu planned rotation, RS có thể tiếp tục tin khóa cũ cho các JWT còn hiệu lực trong khoảng policy cho phép.
- Nếu signing key compromise, có thể phải ngừng tin khóa cũ **trước khi JWT tự hết hạn** và chấp nhận gián đoạn/reauthorization.

Điều này **không đồng nghĩa** phải kiểm tra `kid` trên một chuỗi opaque ngẫu nhiên. Đối với opaque, AS vẫn là nơi quản lý trạng thái; rotation HMAC lookup key theo mục 12 phục vụ một chức năng khác.

## 15. Lịch vận hành mẫu: nhiều lớp và chủ sở hữu

Một bảng lịch phù hợp giúp không nhầm ba loại công việc: **refresh AT thường xuyên**, **RT single-use**, và **thay khóa/credential có đợt rollout**.

| Đối tượng | Trigger minh họa | Cửa sổ thực thi | Chủ sở hữu | Tiêu chí hoàn tất |
|---|---|---|---|---|
| AT của Orders Portal | Còn 60–80 giây với TTL 10 phút | Trước API request hoặc timer nếu phù hợp | Client/BFF | AT mới lấy được; request dùng AT hợp lệ |
| RT của Orders Portal | Mỗi refresh grant thành công | Trong cùng transaction AS | AS + client token manager | RT1 consumed, RT2 hiện hành, không có replay |
| RT family | Revoke, absolute/idle expiry hoặc risk | Theo policy và incident SLO | AS Security | RT không cấp AT mới, family state được xác minh |
| AT của inventory backend | Gần `exp` | Trước workload tiếp theo | Backend token manager | Token client_credentials mới, đúng audience/scope |
| Client secret đối tác | Chu kỳ nội bộ minh họa 90 ngày | Canary, cutover, retire old | Partner owner + AS | Secret cũ bị từ chối, secret mới hoạt động |
| HMAC lookup key | Chu kỳ nội bộ minh họa 180 ngày | DUAL-READ/NEW-WRITE/DRAIN | Token Platform | Token chưa hết hạn vẫn introspect được hoặc được xử lý theo chính sách |
| mTLS cert | Trước `notAfter`, ví dụ trước 14 ngày | Overlap cert/key/token phù hợp | PKI + client owner | Kết nối/AT mới dùng cert mới, cert cũ retire |
| DPoP key | Khi policy yêu cầu hoặc key rủi ro | Gắn với việc cấp AT mới | Client + AS | Token/proof mới khớp, không downgrade |

**90/180/14 ngày đều là ví dụ**, không phải chính sách khuyến nghị mặc định cho mọi công ty. Hãy chọn dựa trên rủi ro, lifetime credential, nhu cầu recovery và khả năng kỹ thuật của AS/RS.

### 15.1. Mẫu metadata lịch rotation

```yaml
# Ví dụ tài liệu vận hành; KHÔNG phải cú pháp bắt buộc của OAuth.
rotation_policy:
  audience: orders-api
  access_token:
    example_lifetime_seconds: 600
    refresh_margin_seconds: 60
    early_jitter_seconds: 20
    renewal_strategy: before_use_or_proactive
  refresh_token:
    rotation: on_successful_refresh
    replay_detection: enabled
    absolute_lifetime: defined_by_authorization_server
    multi_instance_coordination: required
  client_credential:
    owner: orders-platform
    cadence: according_to_secret_management_policy
    overlap: only_when_supported_and_approved
  hmac_lookup_key:
    rollover: dual_read_then_new_write
    retire_when: no_live_dependents_or_emergency_revoke
  validation:
    positive_introspection_cache_ttl_seconds: 15
    no_cache_beyond_token_exp: true
    no_reactivation_after_revocation: true
```

Không sao chép cấu hình minh họa làm policy production mà chưa kiểm tra **lifetime RT thực tế, AS hỗ trợ overlap hay không, rủi ro key compromise và các vùng triển khai**.

## 16. Quan hệ giữa lịch rotation và introspection

Khi client refresh AT1 thành AT2, RS **không thể tin token mới chỉ vì tên `AT2`**. Với opaque token, RS phải dùng introspection hoặc cơ chế tin cậy tương đương:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT2-opaque-example&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1796461740,
  "exp": 1796462340
}
```

RS vẫn cần kiểm tra **`active`, audience, scope, hạn và quyền trên dữ liệu**. `active:true` không tự cho phép đọc đơn hàng của tenant khác. Trong RFC 7662, `active` là field bắt buộc; các metadata khác như `aud`/`scope`/`exp` có thể tùy chọn theo chuẩn, nhưng API cần policy/hợp đồng rõ nếu buộc phải có.

### 16.1. Token AT1 có còn hoạt động sau AT2?

**Tùy chính sách AS.** AT1 và AT2 là hai token riêng:

- AS có thể để AT1 hoạt động tới `exp` trong khi AT2 cũng hợp lệ.
- AS có thể thu hồi AT1 khi cấp AT2 nếu chính sách security/session yêu cầu.
- AS có thể khóa cả hai nếu grant/client bị revoke hoặc client disabled có policy gating.

Lịch client **không phải là lệnh thu hồi AT1**. Nếu hệ thống muốn “mỗi session chỉ có một AT active”, AS phải thiết kế điều kiện trạng thái/epoch và consistency phù hợp.

### 16.2. TTL cache introspection không đi theo lịch client

```text
positive_cache_ttl =
    min(RS_policy_cache_ttl, max(0, token_exp - now))
```

Ví dụ RS cache 15 giây nhưng AT1 còn 3 giây đến `exp`: **không dùng cache dương quá 3 giây**. Cache của AT1 không tự chuyển thành cache AT2; cache key phải gắn với đúng token, issuer/AS và RS/audience/policy.

**Client đổi token không tự xóa cache introspection AT1.** Nếu AT1 bị revoke và RS vẫn còn positive cache, độ trễ vô hiệu chịu ảnh hưởng TTL/invalidation. Điều này phải được đo theo **revocation-to-denial SLO**, không chỉ theo lịch refresh.

## 17. AS nhiều instance và lịch key cutover

Trong hệ phân tán, lỗi thường xảy ra lúc các AS instance **không cùng phiên bản key hoặc token policy**:

```text
AS node A: biết HMAC key v5, ghi token v5
AS node B: chưa nhận v5, chỉ đọc key v4
Client nhận token từ A, RS introspect qua B
-> B không tìm thấy token, trả inactive dù token vừa được phát hành
```

Một trình tự rollout an toàn:

1. **Distribute-read-first:** triển khai khả năng **đọc/xác minh v5** đến mọi AS instance trước.
2. **Readiness gate:** kiểm tra từng node/region đã có key version và health check tương ứng.
3. **Enable-new-write:** bật phát hành token/key v5 tại các node sau khi đã sẵn sàng.
4. **Observe:** giám sát tỷ lệ introspection false inactive, HMAC lookup failures, token endpoint errors.
5. **Drain-old:** theo dõi token cũ đang sống và RT family phụ thuộc key v4.
6. **Retire-old:** vô hiệu v4 đúng hạn và xác minh các token hợp lệ không bị mất truy cập bất thường.

### 17.1. Eventual consistency sau rotation/revocation

Nếu AS đọc token store từ replica chậm, một token mới có thể chưa nhìn thấy ngay; một token vừa bị thu hồi vẫn có thể bị nhìn là `ACTIVE`. Lịch cutover phải đi kèm:

- Yêu cầu read-after-write cho token mới.
- Mức nhất quán của kiểm tra revoke/client epoch.
- Hạn độ trễ replica/region.
- Phương án fail closed khi không xác minh được dữ liệu.
- Kiểm thử đường request thật qua gateway/RS/AS các vùng.

**Không có một thao tác “rotate key” có thể sửa mọi cache/replica đồng thời** nếu hạ tầng không cung cấp ràng buộc đó.

## 18. Planned rotation khác emergency rotation

| Đặc điểm | Planned rotation | Emergency rotation do compromise |
|---|---|---|
| Mục tiêu | Thay thế có kiểm soát, tránh gián đoạn | Ngăn credential bị lạm dụng càng nhanh càng tốt |
| Thời gian chuẩn bị | Có thể dùng canary và cảnh báo | Hạn chế, ưu tiên containment |
| Overlap cũ–mới | Có thể hỗ trợ nếu policy cho phép | Có thể phải ngừng chấp nhận khóa cũ ngay |
| Token cũ | Thường còn hiệu lực theo hạn/grant | Có thể phải revoke diện rộng |
| Rollback | Có thể quay lại trong cửa sổ có điều kiện | **Không** khôi phục khóa/credential đã xác nhận bị lộ |
| Kiểm chứng | Tính sẵn sàng, backward compatibility | Đường tấn công bị chặn; token cũ không active |

**Khi phát hiện rủi ro, lịch định kỳ bị ghi đè bởi incident policy.** Nếu client secret bị lộ, không đợi đến kỳ rotation 90 ngày; nếu signing/HMAC key bị lộ cùng token store, không kéo dài overlap chỉ vì tránh sự cố UX.

### 18.1. Vì sao không đơn giản khôi phục credential cũ?

Một key đã lộ có thể vẫn nằm trong tay attacker. Nếu rollback bằng cách **re-enable key cũ** sau khi đã xác nhận compromise, hệ thống mở lại đường tấn công. Recovery an toàn thường là **phát hành credential mới bằng nguồn tin cậy, revoke credential cũ và cập nhật consumer**.

Với token/grant đã revoke, không bật lại token cũ khi user/client được re-enable nếu chính sách yêu cầu vô hiệu không thể đảo ngược. Dùng **security epoch/tombstone** hoặc cơ chế trạng thái tương đương.

## 19. Ngăn refresh storm và key-rotation storm

Một lịch rotation có thể gây quá tải nếu nhiều client/AS instance cùng hành động:

- **Token thundering herd:** nhiều AT có cùng deadline và refresh cùng lúc.
- **RT concurrency:** nhiều tab/process dùng RT cũ cùng lúc, dẫn tới `invalid_grant`/reuse detection.
- **Secret cutover storm:** mọi backend restart/reconnect cùng lúc với key mới.
- **Cache miss burst:** invalidate toàn bộ introspection cache khiến AS nhận QPS tăng đột ngột.
- **Multi-region mismatch:** một vùng bắt đầu phát hành token mới trước vùng khác sẵn sàng xác minh.

Biện pháp:

1. Jitter **sớm hơn** AT deadline và backoff có giới hạn sau lỗi tạm thời.
2. Single-flight theo session/grant, không tạo mutex toàn cục làm nghẽn mọi user.
3. AS atomic RT rotation và replay detection độc lập với client coordination.
4. Canary/rollout theo batch, có health gate ở mỗi vùng.
5. Thử tải với `token endpoint`, `introspection` và cache invalidation trong thời kỳ peak.
6. Circuit breaker/queue admission ở AS; **không** bỏ xác minh token để chống quá tải.

## 20. Khi rotation gặp lỗi: quyết định theo lớp

| Tình huống | Điều biết chắc | Hành động nên làm |
|---|---|---|
| AT gần `exp`, token endpoint khỏe | Còn thời gian và grant hợp lệ | Xin AT mới theo lịch; không gia hạn `exp` cũ |
| AT đã `exp`, chưa xin được AT mới | AT cũ không còn hợp lệ theo hạn | Không gửi AT cũ để hy vọng RS bỏ kiểm tra |
| Refresh response timeout sau khi AS có thể đã commit RT2 | Không chắc RT1 còn dùng được | Không retry RT1 mù quáng; áp dụng recovery policy |
| AS trả `invalid_grant` | RT/grant bị AS từ chối | Ngừng dùng RT; cấp quyền lại nếu hợp lệ |
| AS trả `invalid_client` | Credential client bị từ chối | Kiểm tra secret/key cutover, không tạo loop refresh |
| AS trả 429/503 | Dịch vụ tạm lỗi hoặc rate limit | Backoff/jitter, theo `Retry-After` nếu có; không tăng quyền |
| RS trả 401 `invalid_token` sau AT2 | AT2 không được chấp nhận | Kiểm tra issuance visibility, audience, expiry, revocation, sender constraint |
| RS trả 403 `insufficient_scope` | Token có hiệu lực nhưng thiếu quyền | Không coi refresh lại cùng grant là cách nâng scope |
| Introspection timeout, không có cache còn hạn | RS chưa có kết quả xác minh đáng tin | Fail closed, lỗi dịch vụ phù hợp, ví dụ 503 |
| Secret mới chưa tới một instance | Node đó thất bại client authentication | Đóng canary/rollout, sửa phân phối secret, tránh hồi sinh key bị lộ |
| Retire HMAC v4 sớm | AT/RT còn sống không tra được | Điều tra key/version support; phục hồi theo policy planned vs compromise |

**Lỗi 401 ở token endpoint/introspection khác lỗi 401 ở Resource Server.** Nếu RS gọi introspection và bị AS trả 401 vì credential của RS sai, đó là lỗi cấu hình/ủy quyền bên gọi introspection, không phải bằng chứng AT người dùng đã bị revoke.

## 21. Lịch rotation và lịch thu hồi là hai đường vận hành

Một **lịch rotation hoàn chỉnh** phải có cơ chế vượt lịch:

```text
Planned schedule:
    refresh AT before exp
    rotate RT on valid use
    roll credential/key at policy milestone

Security event:
    immediately evaluate scope of compromise
    revoke affected AT/RT family/grant/client/key
    invalidate cache or shorten acceptance window
    verify actual denial at Resource Servers
    issue replacement credentials via approved flows
```

### 21.1. Security epoch

Một mô hình nội bộ:

```text
client.security_epoch = 9
AT1.issued_epoch = 8

Introspection active =
    token.status == ACTIVE
    AND token.issued_epoch == client.security_epoch
    AND client.status == ENABLED
    AND now < token.expires_at
    AND grant_and_other_policy_valid
```

Khi incident làm tăng epoch từ 8 lên 9, AT1 trở nên inactive dù chưa hết hạn. Re-enable client không làm AT1 trở lại active. **Epoch không phải field bắt buộc của RFC 7662**, nhưng là cách xử lý thu hồi tập token và ngăn credential cũ “sống lại” khi thay khóa hoặc mở lại client.

### 21.2. Không tự thu hồi dựa trên lịch sai

Một AT được phát hành đúng quyền và còn hạn nhưng client chưa refresh theo timer **không tự bị AS revoke** chỉ vì nó chưa được thay đúng lịch. Quy tắc `exp`, revoke/grant state và sender binding do AS/policy quyết định. Ngược lại, một AT mới được rotation thành công vẫn có thể bị revoke ngay nếu phát hiện rủi ro.

## 22. Runbook triển khai lịch rotation

### 22.1. Trước đợt thay đổi

1. Lập **inventory** credential: loại, owner, issuer, client/grant, audience, hệ lưu, hạn, key version.
2. Xác định **nguồn sự thật** cho trạng thái token/khóa: AS, KMS, token store, client session.
3. Tính **latest dependent expiry** cho key cần retire, đặc biệt refresh token dài hạn.
4. Chọn mốc rollout, thời gian overlap theo policy, cách giám sát và rollback có điều kiện.
5. Kiểm tra các instance đã hỗ trợ cả version cũ/mới trước khi bật **new-write**.
6. Chuẩn bị runbook sự cố và quyền phê duyệt khi phải revoke ngay.

### 22.2. Trong đợt thay đổi

1. Tạo/phân phối credential mới qua kênh quản lý bí mật đáng tin; không đưa raw key vào ticket/log.
2. Canary theo nhóm client/AS/RS/region; kiểm tra token endpoint và introspection.
3. Xác nhận việc cấp AT đúng audience/scope và RS chấp nhận token mới.
4. Theo dõi `invalid_client`, `invalid_grant`, `active:false` bất thường, cache miss và p99 latency.
5. Giữ overlap trong giới hạn **đã được phê duyệt**, không tăng vô hạn khi rollout chậm.
6. Khi đạt health gate, cutover toàn bộ consumer sang credential mới.

### 22.3. Sau đợt thay đổi

1. Vô hiệu credential cũ đúng hạn; kiểm tra request với credential cũ bị từ chối.
2. Xác nhận không còn token hợp lệ phụ thuộc key/version cũ hoặc xử lý theo policy đã công bố.
3. Audit các trường hợp AS/RS sai version, token còn bị cache, RT reuse hoặc lỗi rotation.
4. Kiểm thử failover/restore: không làm token đã revoke hoạt động lại.
5. Cập nhật inventory, owner, mốc tiếp theo và kết quả kiểm chứng.

Không đánh dấu “complete” chỉ vì secret mới đã được tạo. **Hoàn tất rotation** cần có bằng chứng **consumer đang dùng credential mới**, **credential cũ đã retire đúng policy** và **hệ xác minh không chấp nhận sai**.

## 23. SLO và số liệu cần giám sát

| Metric | Câu hỏi vận hành |
|---|---|
| `access_token_remaining_lifetime_at_request` | Client có thường gửi AT gần `exp`? |
| `proactive_renewal_success_rate` | Lịch chủ động có tránh 401 do hết hạn không? |
| `token_endpoint_latency_p95_p99` | Safety margin còn đủ không? |
| `refresh_attempts_per_session` | Có refresh storm hoặc thiếu single-flight? |
| `refresh_token_reuse_detected` | Có concurrency lỗi hay dấu hiệu replay không? |
| `rotation_generation_conflicts` | CAS/phiên bản RT có bị tranh chấp? |
| `client_secret_old_version_usage` | Consumer nào vẫn dùng secret cũ? |
| `hmac_lookup_key_version_reads` | Còn token nào phụ thuộc key cũ? |
| `introspection_active_false_after_rotation` | Token mới có bị AS instance khác hiểu là inactive không? |
| `cert_days_until_not_after` | Chứng thư nào sắp hết hạn? |
| `rollout_key_version_mismatch` | Node/region nào chưa nhận key mới? |
| `revocation_to_denial_latency` | Credential bị lộ được chặn ở RS nhanh đến đâu? |
| `positive_cache_ttl_tail` | Có RS cache kết quả quá `exp` hoặc quá SLO revoke không? |
| `rotation_failure_recovery_time` | Khi đợt rotation lỗi, dịch vụ phục hồi trong bao lâu? |

**Không gắn raw AT/RT, Authorization header, client secret, private key hoặc DPoP proof vào metric labels/log/tracing.** Dùng fingerprint/HMAC, version, request ID và mã lỗi không nhạy cảm.

## 24. Tình huống thực tế: Orders Portal + partner backend

Nền tảng có:

- **Orders Portal:** public client Authorization Code + PKCE, được AS cấp AT và RT theo policy.
- **Orders API:** RS introspect opaque AT, yêu cầu `aud=orders-api` và scope `orders:read`/`orders:write`.
- **Partner Sync:** confidential client dùng `client_credentials`, không có RT.
- **Authorization Server:** token store, RT family state và HMAC lookup key version.

### 24.1. Lịch AT/RT của Orders Portal

Giả sử:

```text
AT1 được phát hành:       09:00:00 UTC
AT1 hết hạn:             09:10:00 UTC
Client margin:           60 giây
Jitter đã chọn:          12 giây
Client refresh dự kiến:  09:08:48 UTC
RT rotation policy:      one-use RT per successful refresh
```

| Mốc | Diễn biến | Điều cần xác minh |
|---|---|---|
| 09:00:00 | Client nhận AT1/RT1 | Token được lưu an toàn, TTL tính đúng |
| 09:08:48 | Token manager nhận diện AT1 gần hạn | Chỉ một refresh cho cùng RT1 |
| 09:08:49 | AS consume RT1, cấp AT2/RT2 | Giao dịch rotation nguyên tử, AT2 đúng aud/scope |
| 09:08:50 | Client lưu AT2/RT2 | Không ghi đè RT2 bằng RT1 từ process khác |
| 09:08:51 | Client gọi Orders API với AT2 | RS introspect `active:true`, đúng audience/scope |
| 09:10:00 | AT1 đến `exp` | RS không chấp nhận AT1 sau hạn |

### 24.2. Đợt đổi client secret của Partner Sync

Giả sử policy nội bộ yêu cầu đổi secret đối tác theo chu kỳ được phê duyệt:

1. Đăng ký secret mới vào AS và secret manager, xác định overlap khả dụng.
2. Canary một instance Partner Sync bằng secret mới để xin AT qua `client_credentials`.
3. Đảm bảo token nhận được chỉ dành cho `inventory-api` và scope được grant.
4. Chuyển toàn bộ instance, đo `invalid_client` và token endpoint latency.
5. Retire secret cũ; kiểm thử nó không xin được AT mới.
6. Nếu secret cũ từng bị lộ, thu hồi token/grant chịu ảnh hưởng theo incident policy; không chỉ retire secret.

### 24.3. Đợt đổi HMAC lookup key

Giả sử AT của Partner Sync chỉ sống 10 phút, nhưng RT của Orders Portal có thể sống đến 30 ngày. Nếu cùng HMAC version được dùng cho cả hai (với domain separation), AS **không thể retire khóa cũ sau 10 phút** nếu RT còn hợp lệ dựa vào index cũ và chưa migrate. Hệ thống phải duy trì dual-read có kiểm soát, migrate index hoặc revoke/re-authorization theo kế hoạch.

**Lịch đúng phải xét dependency dài nhất, không chỉ credential ngắn hạn nhất.**

## 25. Ma trận kiểm thử lịch rotation

| Ca kiểm thử | Đầu vào / sự kiện | Kỳ vọng |
|---|---|---|
| AT còn nhiều hạn | Remaining 300 giây, margin 60 | Không refresh vô ích |
| AT tới ngưỡng | Remaining = 60 giây | Bắt đầu refresh theo điều kiện `<=` |
| AT đã `exp` | `now >= exp` | RS từ chối AT cũ, client không dùng tiếp |
| Milliseconds/seconds | `expires_in=600`, `Date.now()` ms | Deadline đúng đơn vị |
| Browser sleep | Tab suspend qua mốc refresh | Kiểm tra lại trước API call |
| Jitter | 10.000 client cùng `exp` | Thời điểm refresh được phân tán sớm hơn hạn |
| Margin vượt lifetime | AT TTL 30 giây, margin 60 | Không tạo vòng refresh tức thì vô hạn |
| Nhiều request một process | 20 request cùng RT1 | Một refresh single-flight |
| Nhiều BFF instance | Cùng session/RT family | CAS/coordination và AS single-use |
| RT rotation thành công | RT1 → RT2 | RT1 consumed, RT2 current |
| RT1 bị gửi lại | Reuse sau consumption | Replay policy xử lý, không cấp RT3 tùy ý |
| Timeout sau AS commit | Client không nhận RT2 | Không retry RT1 mù quáng |
| RT family absolute expiry | RT rotation nhiều lần | Không vượt absolute lifetime AS |
| Grant revoked | Client thử refresh | AS từ chối cấp AT mới |
| Refresh xin scope rộng hơn | Grant chỉ có `orders:read` | Không cấp `orders:write` ngoài grant |
| Client Credentials | Không có RT | Xin AT mới bằng client authentication |
| Secret mới canary | AS chấp nhận secret mới | Token endpoint hoạt động, scope/aud đúng |
| Secret cũ retire | Client dùng secret cũ | Bị AS từ chối, trừ overlap được phép còn hạn |
| HMAC v5 new-write | AS node B chưa biết v5 | Health gate ngăn cutover, không tạo false inactive |
| HMAC dual-read | Token cũ index v4, token mới v5 | Cả hai tra được trong overlap phù hợp |
| Retire HMAC quá sớm | RT v4 còn sống | Test chặn retire hoặc kế hoạch migration/revoke |
| Signing key JWT rollover | RS chưa nhận public key mới | Không bắt đầu phát JWT mới quá sớm |
| DPoP key thay | AT cũ ràng buộc key cũ | Không cho proof ký key mới với AT cũ |
| mTLS cert thay | AT mới ràng buộc cert mới | RS kiểm tra cert/token binding đúng |
| HMAC/secret compromise | Security event trước kỳ lịch | Emergency revoke/rotate, không giữ overlap nguy hiểm |
| Re-enable sau incident | Token cũ còn `exp` | Không hồi sinh token cũ khi policy irreversible |
| Introspection `active:false` | RS có AT mới nhưng AS revoke | Từ chối dù client vừa rotate |
| Cache RS gần `exp` | Token còn 3 giây, cache policy 15 | Cache không quá 3 giây |
| AS outage và cache hết hạn | Không có xác minh mới | Fail closed, lỗi dịch vụ |
| Replica lag | AS A phát AT2, AS B chưa thấy | Read-after-write/consistency đáp ứng SLO |
| Rollback planned rotation | Chưa phát hiện compromise | Khôi phục theo cửa sổ được phê duyệt |
| Rollback compromised key | Khóa cũ đã xác nhận bị lộ | Không re-enable key cũ |
| Restore backup cũ | Backup trước revocation | Không hồi sinh token đã revoke |
| Redaction | Token/secret có trong request thật | Không lộ vào logs, traces, dashboard |

Kiểm thử nên thực hiện **end-to-end qua client/BFF → gateway → RS → AS → token/credential store**, gồm AS nhiều instance, multi-region, failover và failure injection. Đếm “bao nhiêu token được cấp” không đủ để chứng minh lịch rotation an toàn.

## 26. Các hiểu lầm cần tránh

**“Rotation nghĩa là mọi credential đổi vào cùng một ngày cố định.”** Sai. AT renewal theo TTL; RT rotation theo lần refresh; secret/key/cert có lịch quản trị riêng; incident có thể buộc đổi ngay.

**“RFC yêu cầu refresh access token trước đúng 60 giây.”** Sai. Margin và jitter là tham số ứng dụng, lựa chọn từ latency, skew và SLO.

**“AT2 được cấp thì AT1 tự bị thu hồi.”** Không mặc nhiên. Hai AT có thể đồng thời còn hiệu lực theo chính sách AS.

**“Refresh token rotation là gửi refresh request đúng mỗi 30 ngày.”** Sai. Rotation là **thay RT sau lần sử dụng hợp lệ** khi AS triển khai cơ chế này, không phải lịch đồng hồ cố định.

**“Có single-flight ở frontend là AS không cần replay detection.”** Sai. Attacker hoặc process khác vẫn có thể gửi RT1; AS phải cưỡng chế single-use theo mô hình rotation.

**“Timeout refresh có thể retry RT cũ mãi.”** Nguy hiểm. AS có thể đã consume RT1; retry có thể kích hoạt reuse detection và revoke family.

**“Rotate client secret đồng nghĩa mọi AT cũ mất hiệu lực.”** Sai. Cần token/grant revocation riêng nếu muốn chặn credential đã cấp.

**“Rotate HMAC lookup key chỉ cần thay một biến config.”** Sai. Token cũ có thể không tra cứu được; phải có key-version support, overlap hoặc migration.

**“AT chỉ sống 10 phút nên HMAC key cũ có thể xóa sau 10 phút.”** Sai nếu RT/credential khác sống lâu hơn và dùng index cùng key version.

**“Dùng DPoP key mới cho access token cũ cũng được.”** Không nếu token bị ràng buộc với khóa cũ; cần AT mới gắn binding mới.

**“mTLS cert mới làm token bound với cert cũ tự chuyển sang cert mới.”** Sai. Binding của token phải được xác minh đúng.

**“Khi AS lỗi, nới `exp` ở Resource Server để đảm bảo rotation thành công.”** Sai. Client scheduling không được mở rộng quyền hiệu lực của token.

**“Có overlap cũ–mới thì luôn nên giữ key cũ càng lâu càng tốt.”** Sai. Overlap làm tăng cửa sổ chấp nhận credential cũ; phải có hạn và hủy sớm nếu compromise.

**“Sau khi re-enable client, token trước sự cố có thể tự hoạt động lại.”** Không an toàn nếu policy yêu cầu revoke không thể đảo ngược; dùng epoch/tombstone và cấp token mới.

## 27. Checklist thiết kế lịch rotation

1. **Phân loại từng loại credential**: AT, RT, client secret, private key, HMAC lookup, mTLS cert, DPoP key, JWT signing key nếu có.
2. **Gán owner và nguồn trạng thái** cho từng loại: client/BFF, AS, KMS, PKI, token store.
3. **Định nghĩa trigger rõ**: `expires_in`/`exp`, successful refresh, absolute/idle lifetime, lịch nội bộ, compromise event.
4. **Chọn margin bằng số đo latency/skew**, có cap phù hợp lifetime và jitter sớm để tránh herd.
5. **Kiểm tra deadline tại điểm sử dụng**; không chỉ trông cậy timer trong browser/mobile.
6. **Không kéo dài `exp` ở RS** để cứu một đợt refresh trễ.
7. **Dùng đúng grant**; client credentials thường xin AT mới, không giả định có RT.
8. **RT rotation single-use** theo policy và **atomic CAS** tại AS.
9. **Single-flight/coordination đa instance** cho session/grant dùng chung RT.
10. **Xử lý timeout sau AS commit**; không retry RT cũ mù quáng.
11. **Không nâng scope/audience** khi refresh hoặc rotate, kiểm tra client/grant hiện hành.
12. **Tài liệu hóa absolute/idle RT family lifetime**, tránh giữ session vô hạn ngoài policy.
13. **Client secret rollover có rollout/canary** và retire key cũ đúng hạn, không lưu secret ở log.
14. **HMAC lookup-key rollover hỗ trợ dual-read/new-write**, tính lifetime của credential phụ thuộc dài nhất.
15. **DPoP/mTLS key/cert rotation đi cùng AT binding mới**, không downgrade cơ chế sender constraint.
16. **Nền tảng JWT lai có lịch JWKS/signing key riêng**, không áp logic JWT lên opaque token.
17. **AS/RS multi-region sẵn sàng key version mới trước new-write**; kiểm tra read-after-write.
18. **Cache introspection dương không vượt `exp`**, không dùng cache hết hạn khi AS outage.
19. **Có emergency revoke/rotate path** và cấm re-enable key/token đã xác nhận compromise.
20. **Theo dõi rollout bằng metrics và audit không lộ token**; đo lỗi/latency, RT reuse, version mismatch, revoke SLO.
21. **Kiểm thử failover/restore** chống token đã revoke sống lại, không coi “secret mới tạo” là hoàn tất.
22. **Chỉ đóng lịch rotation sau kiểm chứng** client mới hoạt động, credential cũ bị từ chối theo policy và RS không cấp quyền sai.

## 28. Kết luận

**Lịch rotation** trong hệ thống opaque token không phải một cron job đổi mọi chuỗi bí mật theo chu kỳ. Đó là **kế hoạch phối hợp nhiều vòng đời**: client xin **access token mới trước hạn** dựa trên `expires_in` và safety margin; Authorization Server thực thi **refresh token rotation theo lần sử dụng** với single-use/replay detection; đội vận hành thay **client credential, HMAC lookup key, DPoP/mTLS key/cert** theo lịch được phê duyệt và có đường khẩn cấp khi phát hiện rủi ro.

Một lịch an toàn phải xác định **thời điểm thay, phạm vi phụ thuộc, overlap/retire, atomicity, consistency, khả năng failover và tiêu chí hoàn tất**, không mở rộng `exp` hoặc quyền token vì lý do availability. Với opaque access token, Resource Server tiếp tục dựa trên **introspection, `active`, audience, scope, thời hạn, sender constraint và quyền nghiệp vụ**. Khi đồng bộ lịch rotation với token-state, caching/thu hồi và kiểm thử đa instance, hệ thống có thể thay credential thường xuyên hơn **mà không làm token cũ bị chấp nhận ngoài chính sách hoặc gây gián đoạn không cần thiết**.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework, `expires_in` và refresh grant); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 7519 (JSON Web Token, để đối chiếu trường hợp JWT); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 8707 (Resource Indicators); RFC 9449 (DPoP); **RFC 9700 (OAuth 2.0 Security Best Current Practice)**.
