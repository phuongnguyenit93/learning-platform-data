# Xử lý token hết hạn, refresh đồng thời và phiên bị thu hồi

Người dùng đang chỉnh sửa phiếu khảo sát trên điện thoại. Ứng dụng gọi đồng thời ba API: tải danh sách phiếu, lấy ảnh đính kèm và đồng bộ công việc nền. **Access token vừa hết hạn**. Nếu cả ba request cùng tự gửi refresh bằng một **refresh token có rotation**, máy chủ có thể coi lần dùng lại token cũ là hành vi tấn công, thu hồi cả họ token và buộc người dùng đăng nhập lại. Ở chiều ngược lại, nếu tài khoản đã bị quản trị viên thu hồi, ứng dụng không được tự refresh mãi hoặc hiển thị dữ liệu cũ như thể phiên vẫn hợp lệ.

Bài này giải quyết một vấn đề cốt lõi của ứng dụng di động: **phân biệt hết hạn bình thường, tranh chấp refresh đồng thời, lỗi mạng tạm thời và phiên thực sự bị thu hồi**, rồi đưa ra hợp đồng và kiến trúc xử lý nhất quán trên Android/iOS.

Nội dung thuộc chương **Danh tính và phiên** trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, lưu ngoại tuyến, công việc nền và ranh giới giải pháp đa nền tảng. Ví dụ dùng Kotlin coroutines + OkHttp/Retrofit trên Android, Swift concurrency + URLSession trên iOS, cùng hệ thống API giả định **FieldNotes**. `F-204`, `test-A`, `op-731` và tên miền `auth.example.invalid` đều là **dữ liệu giả**, không dùng credential thực.

> **Thông điệp chính:** *Access token hết hạn* có thể là sự kiện bình thường; *refresh token bị thu hồi* là sự kiện bảo mật/phiên; *timeout trong lúc refresh* là kết quả **chưa xác định**. Không chuyển mọi lỗi thành “đăng nhập lại”, không refresh vô hạn và không gửi lại refresh token cũ bừa bãi.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt access token, refresh token, ID token, phiên đăng nhập phía máy chủ và thông tin quyền truy cập của resource server.
2. Giải thích `expires_in`, `exp`, clock skew, preemptive refresh, `401`/`403` và lý do không chỉ dựa vào đồng hồ thiết bị.
3. Xây **session state machine** cho SignedOut, Active, Refreshing, TemporarilyUnavailable và ReauthenticationRequired/Revoked.
4. Thiết kế **single-flight refresh** để nhiều request cùng đợi một kết quả, không đồng thời sử dụng refresh token có rotation.
5. Xử lý token rotation, lưu token mới an toàn, refresh bị timeout khi máy chủ có thể đã xoay token, và phát hiện reuse.
6. Phân biệt `invalid_grant` ở token endpoint với `401` ở protected API; ngăn retry/refresh loop.
7. Quản lý logout, account switching, remote revocation, request đến muộn, cache/offline outbox và công việc nền theo account.
8. Áp dụng Android Keystore-backed credential storage, iOS Keychain, URLSession/OkHttp và lifecycle phù hợp.
9. Xây unit/integration/device tests kiểm tra **10/100 request đồng thời**, refresh rotation, response lỗi, process death và thu hồi từ server.
10. Biết những bảo đảm cần được **authorization server/resource server** thực thi; client không tự có quyền quyết định rằng một token còn hợp lệ.

## 2. Khái niệm cốt lõi: token khác phiên và quyền

| Thành phần | Mục đích | Ai phát hành/xác thực? | Có nên gửi đến mọi API? |
| --- | --- | --- | --- |
| **Access token** | Truy cập resource server theo scope/audience/hạn dùng | Authorization server cấp; resource server kiểm tra | **Không**: chỉ tới audience/host được phép |
| **Refresh token** | Xin access token mới mà không yêu cầu user đăng nhập lại mỗi lần | Authorization server quản lý, có thể rotate/revoke | **Không**: chỉ gửi đến token endpoint được tin cậy |
| **ID token** (OpenID Connect) | Thông tin xác thực cho client về phiên đăng nhập/identity theo OIDC | OpenID Provider | **Không** dùng như access token cho resource API |
| **Authorization code** | Mã ngắn hạn để đổi token cùng PKCE verifier | Authorization server | Chỉ token endpoint, không đưa vào log |
| **Server-side session/grant** | Quan hệ người dùng, thiết bị/client, quyền và trạng thái thu hồi | Authorization server/backend | Client chỉ thấy kết quả; nguồn sự thật ở server |
| **Local session state** | Điều khiển UI và quyền đọc cache theo account trong app | Session owner của ứng dụng | Không phải bằng chứng cấp quyền từ server |

**Access token không nhất thiết là JWT.** Nó có thể là chuỗi opaque để resource server introspect. Dù là JWT, client không nên suy rằng việc **decode** payload (chỉ Base64URL decode) đã xác minh chữ ký, audience, issuer hoặc hiệu lực phiên. Resource server phải validate token đúng chuẩn và áp authorization riêng cho resource.

### 2.1. Access token và refresh token có vòng đời khác nhau

Ví dụ một chính sách giả định:

~~~text
Access token:  tồn tại 10 phút
Refresh token: rotation sau mỗi lần refresh
Refresh token inactivity expiry: do server quy định
Absolute session lifetime: do server quy định
Logout/revocation: có thể chấm dứt grant bất kỳ lúc nào
~~~

Không có con số tuổi thọ chung áp dụng cho mọi OAuth provider. **Thời hạn cấp bởi server là contract**; chính sách rủi ro, scope, loại thiết bị, hành động nhạy cảm và tổ chức có thể thay đổi yêu cầu.

### 2.2. Dữ liệu mẫu của một session

~~~json
{
  "account_id": "test-A",
  "session_id": "session-17",
  "token_type": "Bearer",
  "access_token": "<redacted-access-token>",
  "expires_in": 600,
  "refresh_token": "<redacted-refresh-token>",
  "scope": "drafts.read drafts.write"
}
~~~

Đây là **mẫu mô tả**; tên field như `account_id`/`session_id` là mở rộng do server quy định, không phải response chuẩn OAuth luôn có. `expires_in` cho biết số giây hiệu lực theo contract và cần gắn với **thời điểm nhận/cấp** để tính hạn. Không đưa nguyên response chứa secrets vào logs, screenshots, analytics hoặc tài liệu release.

## 3. Đăng nhập native: OAuth 2.0 Authorization Code + PKCE

Một thiết kế hiện đại cho mobile thường chọn **Authorization Code flow + PKCE** với browser/external user-agent phù hợp, thay vì đưa password người dùng vào một webview tự tạo hoặc nhúng client secret tĩnh trong ứng dụng.

~~~mermaid
sequenceDiagram
    participant App as Mobile app
    participant Browser as External user-agent
    participant AS as Authorization server
    App->>App: Tạo state + code_verifier + S256 challenge
    App->>Browser: Mở authorization URL
    Browser->>AS: Đăng nhập và đồng ý scope
    AS-->>App: Redirect authorization code + state
    App->>App: Kiểm tra state/redirect/issuer
    App->>AS: POST token: code + code_verifier
    AS-->>App: Access token + refresh token nếu được cấp
    App->>App: Commit phiên vào credential store
~~~

**PKCE** bảo vệ authorization code khi chuyển qua trình duyệt/redirect; `state`/nonce và cách ràng buộc authorization response cũng cần tuân thủ provider/OIDC contract để chống CSRF/mix-up. Native app là **public client**: client secret nhúng trong APK/IPA không thể được coi là bí mật bảo vệ như server-side secret.

- Android: có thể dùng **Custom Tabs**/browser và OAuth client library phù hợp chuẩn (ví dụ mẫu AppAuth).
- iOS: có thể dùng **ASWebAuthenticationSession** để triển khai external user-agent UX phù hợp, cùng thư viện OAuth/OIDC đáng tin cậy.
- Redirect URI cần được đăng ký, so khớp đúng và chống interception; app-claimed HTTPS redirect thường có lợi thế so với private URI scheme khi môi trường hỗ trợ.
- Không dùng implicit flow cho native app như một lựa chọn mặc định, không tự phát minh quy trình trao token dựa trên clipboard/deep link không xác thực.
- **Bài này tập trung vào refresh và session lifetime sau khi login**; code login đầy đủ phải tuân thủ cấu hình issuer, redirect, PKCE, scope và provider metadata.

Tài liệu nền tảng: [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html), [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636.html), [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

## 4. Token hết hạn: dự báo cục bộ và phản hồi thực tế

Có hai chiến lược bổ sung cho nhau:

1. **Proactive refresh:** trước khi gọi API, nếu access token gần hết hạn, xin token mới với **khoảng đệm hợp lý**.
2. **Reactive refresh:** nếu protected API trả `401` có ý nghĩa token hết hạn/không hợp lệ theo contract, điều phối một refresh và cân nhắc thử lại request an toàn **tối đa theo policy**.

Không chiến lược nào có thể bỏ qua **thu hồi phiên từ server**. Token nhìn vẫn còn hạn trong storage vẫn có thể đã bị revoke, bị đổi quyền, bị logout từ xa hoặc thuộc account khác.

### 4.1. Độ lệch đồng hồ và khoảng đệm

Giả sử server cấp access token có `expires_in = 600` giây. App không nên đặt một timer “10 phút là refresh” rồi tin chắc nó luôn chính xác:

- Device clock có thể sai hoặc bị user sửa.
- Request có thể mất nhiều giây để đi qua mạng.
- App bị suspend, timer không chạy theo kế hoạch.
- Server có thể thu hồi token trước thời hạn.
- Token response và JWT `exp` không nhất thiết cùng biểu diễn thời gian; phải dùng contract server đáng tin.

Một cách phổ biến: khi nhận token, ghi **expiresAt** theo thời điểm hệ thống và tạo khoảng đệm, ví dụ 60 giây tùy API/network:

\[
\mathrm{shouldRefresh} = \mathrm{now} + \mathrm{leeway} \geq \mathrm{expiresAt}
\]

Đây là **policy cho UX**, không phải security decision thay server. Khi đồng hồ bất thường, app vẫn cần xử lý `401` và không dùng expiry cục bộ làm lý do bỏ kiểm tra auth ở backend.

### 4.2. 401 khác 403 và khác lỗi offline

| Sự kiện | Có thể hiểu | Hướng xử lý |
| --- | --- | --- |
| `401` với auth challenge phù hợp | Token không có/hết hạn/không hợp lệ | Xem token hiện hành có đã được refresh bởi request khác; sau đó refresh có giới hạn |
| `403` | Token/identity đã được nhận biết nhưng thiếu quyền theo API | Không tự refresh vô hạn; báo Forbidden |
| `400 invalid_grant` từ token endpoint | Refresh grant/token không hợp lệ, hết hạn hoặc bị revoke theo contract | Xét phiên terminal/re-auth; không retry cùng token vô hạn |
| `429` | Bị giới hạn tốc độ | Respect Retry-After/backoff; không kết luận user logout |
| `500/503` từ token endpoint | Backend tạm lỗi | Giữ trạng thái tạm thời và retry có budget khi an toàn |
| Timeout/DNS/TLS | Không chắc request đã tới server | **Không mặc định xóa phiên**; với rotation có thể phải reconcile |
| JSON decode lỗi token response | Response không khớp schema, có thể refresh đã xảy ra | Không tự dùng lại token cũ bừa bãi |
| `401` sau khi đã refresh và retry | Token mới vẫn không được chấp nhận | Dừng loop; auth state review/server contract, có thể cần re-auth |

Cần kiểm tra challenge và mã lỗi cụ thể nếu server cung cấp, không coi **mọi 401** đều có thể khắc phục bằng refresh. Một số API yêu cầu step-up/MFA, audience khác hoặc policy khác.

## 5. Kiến trúc sở hữu phiên: một nguồn sự thật

~~~mermaid
flowchart TD
    UI["UI state: SignedIn/NeedsLogin/Offline"] --> OWNER["SessionCoordinator/SessionActor"]
    NETWORK["API interceptor / transport"] --> OWNER
    BG["Background sync/worker"] --> OWNER
    OWNER --> STORE["CredentialStore (secure + atomic)"]
    OWNER --> REFRESH["RefreshEndpoint client riêng"]
    OWNER --> EVENTS["Session events + generation"]
    REFRESH --> AS["Authorization server"]
    NETWORK --> RS["Resource server"]
    EVENTS --> UI
    EVENTS --> BG
    OWNER --> ACCOUNT["Account-scoped data/cache"]
~~~

**Một SessionCoordinator** sở hữu access token, refresh token, expiry, account ID, session generation, trạng thái refresh đang chạy và quyền kết thúc phiên. Các API clients **không tự** sửa token trong SharedPreferences/Keychain. UI chỉ được nhận **auth state đã được rút gọn**; không bind nguyên token vào Compose State/SwiftUI `@State`.

### 5.1. Các trạng thái cần phân biệt

| State | Ý nghĩa | UI/network action |
| --- | --- | --- |
| `SignedOut` | Chưa có/không còn phiên hợp lệ | Login screen; không gửi Bearer |
| `Active` | Có credential, có thể gọi API | Mỗi request lấy token theo coordinator |
| `Refreshing` | Có một refresh cho session hiện hành | Request khác đợi cùng kết quả hoặc phục vụ cache có policy |
| `TemporarilyUnavailable` | Mạng/token endpoint lỗi tạm, chưa kết luận token bị thu hồi | Giữ dữ liệu local đúng account, Retry policy |
| `RefreshOutcomeUnknown` | Request rotation có thể đã thành công nhưng client mất response | Không phát lại old RT một cách vô điều kiện; server-assisted recovery hoặc reauth |
| `ReauthenticationRequired` | Refresh grant hết hạn, invalid hoặc trust không còn | Xóa credential usable, chặn protected requests, điều hướng đăng nhập |
| `Revoked` | Server xác nhận phiên/grant bị thu hồi | Terminal theo generation; xóa credential và dữ liệu nhạy cảm theo policy |
| `SwitchingAccount` | Đang đổi account/tenant | Hủy/ignore request cũ; tách cache & work theo account |

Trạng thái có thể được mô hình hóa bằng sealed type/enum và metadata phù hợp. **“Offline” không giống “Revoked”**; một lỗi kết nối không cho client quyền tự suy đoán token bị mất hiệu lực.

### 5.2. Session generation — chìa khóa chống callback cũ

Mỗi lần login/logout/chuyển account/hủy session, tăng một **epoch/generation**. Mọi request mang snapshot:

~~~text
RequestContext {
  accountId: "test-A"
  sessionId: "session-17"
  epoch: 42
  operationId: "get-F-204"
}
~~~

Khi response đến, nếu `epoch` không còn bằng epoch hiện tại, **bỏ kết quả đối với UI/cache thuộc phiên mới**. Cần thêm account/tenant scoping ở database, cache, outbox và authorization backend. Epoch chỉ là công cụ client chống race; **không tự xác thực danh tính**.

## 6. Single-flight refresh: nhiều request, một refresh

Khi ba API cùng nhận `401`, coordinator phải bảo đảm các request dùng **một kết quả refresh** cho cùng phiên, thay vì tự gọi token endpoint ba lần.

~~~mermaid
sequenceDiagram
    participant A as GET /drafts
    participant B as GET /photos
    participant C as POST /sync (outbox)
    participant SC as SessionCoordinator
    participant AS as Authorization server
    A->>SC: validToken / 401
    B->>SC: validToken / 401
    C->>SC: validToken / 401
    SC->>SC: Mutex/Actor: 1 in-flight refresh
    SC->>AS: Refresh RT-7 (một lần)
    AS-->>SC: AT-8 + RT-8 (RT-7 invalidated)
    SC->>SC: Save AT-8, RT-8 atomically
    SC-->>A: AT-8
    SC-->>B: AT-8
    SC-->>C: AT-8
    A->>A: Retry GET 1 lần nếu an toàn
    B->>B: Retry GET 1 lần nếu an toàn
    C->>C: Chỉ retry POST theo outbox/idempotency
~~~

**Chú ý:** worker upload không có quyền tự động retry POST chỉ vì request GET được retry. Refresh token dùng chung là một bước auth; việc lặp business operation lại là quyết định riêng theo idempotency.

### 6.1. Pseudocode thuật toán

~~~text
getAccessToken(requestContext, forceRefresh=false):
    snap = currentSession()
    if snap absent / revoked / wrong account: fail AuthRequired
    if no refresh needed and !forceRefresh: return snap.accessToken

    under session lock:
        if session epoch changed: fail StaleSession
        if some other request already stored a newer access token:
            return newer token
        if refresh already in progress:
            await same inFlight result
        else:
            create one refresh task owned by session (not one UI request)
            publish as inFlight
            await result outside lock

    on success:
        before commit, recheck epoch/account/session
        atomically persist complete new token pair
        publish new token for all waiters

    on terminal invalid_grant / confirmed revoked:
        atomically invalidate current session generation
        notify UI, cancel/partition protected work

    on temporary or ambiguous failure:
        do not pretend logout happened
        throttle retries; never blindly replay rotated old RT
~~~

**Các quy tắc bắt buộc:**

1. Dùng một lock/actor/serial executor **cho mỗi phiên**, không khóa theo từng endpoint.
2. **Double-check** token sau khi vào lock: có thể request khác đã refresh thành công trong lúc đang chờ.
3. Mọi waiter cùng nhận kết quả/exception của một in-flight refresh.
4. Không chờ network I/O trong một global lock làm nghẽn toàn app nếu có thể; single-flight task nên được sở hữu đúng session.
5. Có **generation check sau khi await**: logout có thể xảy ra khi refresh đang chạy.
6. Đừng để việc một màn hình bị hủy kéo theo hủy refresh của các màn hình/worker còn đang cần, trừ khi policy cố ý làm vậy.
7. Nếu refresh thành công cùng token rotation, **persist token pair mới như một phiên bản duy nhất**, không ghi access token mới nhưng giữ refresh token cũ.
8. Không auto-refresh vòng lặp vì request vừa retry bằng token mới lại nhận `401`.

### 6.2. Chống “401 cũ” làm xoay token lần nữa

Một request A bắt đầu bằng AT-7; request B refresh thành AT-8. Sau đó A mới nhận `401` vì AT-7. A **không cần gọi refresh lần 2**: nó nên so token/version của request A với token hiện hành. Nếu đã khác, A có thể retry **một lần** bằng AT-8 (nếu request an toàn theo contract).

~~~text
sentAccessVersion = 7
on 401:
    latest = coordinator.snapshot()
    if latest.version > sentAccessVersion:
        retry once with latest token
    else:
        await coordinator.singleFlightRefresh()
        retry once if safe
~~~

Tránh so raw token trong log; có thể dùng version/generation nội bộ. Bảo đảm retry không mang dữ liệu/credential của account cũ.

## 7. Refresh token rotation và nguy cơ reuse

Theo OAuth 2.0 Security BCP **RFC 9700**, đối với public clients được cấp refresh token, authorization server cần dùng **refresh token rotation hoặc sender-constrained refresh token** để phát hiện/giảm nguy cơ replay. Không có quy tắc “mọi OAuth server phải luôn cấp refresh token”: server có thể không cấp dựa theo rủi ro.

Rotation thường có dòng sự kiện:

~~~text
T0: Client giữ RT-17
T1: POST /token grant_type=refresh_token, RT-17
T2: AS phát AT-18 + RT-18; RT-17 bị invalid
T3: Client phải lưu RT-18 thay RT-17
T4: Nếu RT-17 xuất hiện lại, AS có thể coi reuse/replay
    và revoke active token family/grant theo policy.
~~~

### 7.1. Hai request refresh song song có thể tự phá phiên

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant AS as Authorization server
    A->>AS: refresh_token=RT-17
    B->>AS: refresh_token=RT-17 (cùng lúc)
    AS-->>A: AT-18 + RT-18
    AS->>AS: RT-17 invalidated
    AS-->>B: invalid_grant / reuse detected
    AS->>AS: Có thể revoke token family
    A->>A: AT-18 có thể bị vô hiệu theo family policy
~~~

Đây là lý do “mỗi interceptor gặp `401` thì tự refresh” là anti-pattern. Có thể **không tái sử dụng** credential cũ sau response token mà chưa biết server có xoay token hay không.

### 7.2. Nếu server đã xoay nhưng response bị mất?

Đây là tình huống khó hơn refresh đồng thời:

1. Client gửi RT-17.
2. Server xử lý thành công, phát RT-18, vô hiệu RT-17.
3. Kết nối đứt trước khi client nhận RT-18.
4. Client không có RT-18 và **không biết request đã thành công hay chưa**.

**Không thể giải quyết hoàn hảo chỉ bằng một Mutex của client.** Retry RT-17 có thể kích hoạt reuse detection và thu hồi family. Những lựa chọn phải có **backend contract**:

- Server có cơ chế idempotent refresh/response replay được thiết kế an toàn và chống attacker replay.
- Server áp cơ chế xử lý retry race/grace period giới hạn, gắn client/session và rủi ro thích hợp.
- Token được **sender-constrained**, theo mô hình trust/khóa của provider.
- Client tạm dừng refresh, thử recovery do provider quy định, hoặc yêu cầu người dùng reauthenticate.

**Không tự giả định mọi provider có grace period hoặc cho phép dùng token cũ thêm một lần.** Nếu protocol không hỗ trợ recovery an toàn, reauthentication là lựa chọn đúng hơn việc tiếp tục replay RT cũ.

### 7.3. Persist rotation một cách nhất quán

Cần lưu **AT mới, RT mới, expiry, token type, scope, account/session/epoch** theo một transaction/logical credential record. Nếu storage API chỉ ghi từng key riêng lẻ, có thể gặp process death giữa chừng và giữ một cặp token không nhất quán.

Giải pháp có thể là:

- Một phiên bản token bundle được mã hóa và lưu theo thao tác ghi atomic được hỗ trợ.
- Record có `generation`/`refreshGeneration` và transaction/concurrency guard.
- Khi ghi không thành công, **không thông báo refresh thành công**; đánh dấu `RefreshOutcomeUnknown` và recovery theo server contract.
- Khi launch lại, validate version/metadata; nếu thiếu RT mới sau rotation, **không cố refresh RT cũ vô hạn**.

## 8. Terminal và non-terminal errors: không đăng xuất vì mất mạng

| Nguồn | Phản hồi | Loại | Hành động |
| --- | --- | --- | --- |
| Protected API | `401` với token cũ | Có thể khôi phục | Single-flight refresh hoặc dùng token mới hiện có |
| Protected API | `401` với token mới vừa retry | Có thể sai issuer/audience/session/policy | **Dừng** retry; yêu cầu policy xử lý/re-auth |
| Protected API | `403` | Authorization failure | Không refresh theo phản xạ |
| Token endpoint | `400 invalid_grant` xác thực | Terminal cho grant tương ứng | Re-auth, invalidate session usable |
| Token endpoint | `invalid_client` | Sai cấu hình/client authentication | Không gọi lại liên tục; ghi telemetry an toàn |
| Token endpoint | `429` | Rate limit | Backoff/Retry-After, không nói phiên bị thu hồi |
| Token endpoint | `500/503` | Transient server error | Budgeted retry khi an toàn |
| Token endpoint | Timeout sau request refresh | **Outcome unknown** nếu rotation | Không tự gửi lại old RT bừa bãi |
| Local | Keychain/Keystore bị khóa/không đọc được | Có thể là accessibility/credential unavailable | Không tự kết luận server revoke |
| Server event | Revocation/disabled grant confirmed | Terminal | Chặn API, invalidate epoch, cleanup |
| Logout | User yêu cầu kết thúc phiên | Terminal phía client ngay | Không chờ server revoke mới ẩn dữ liệu |

### 8.1. Vì sao 401 không luôn nghĩa “token hết hạn”?

Resource server có thể trả 401 do token sai audience, thiếu signature, nbf không hợp lệ, thay đổi key, hoặc bearer challenge khác. Một số provider cung cấp `WWW-Authenticate` với `invalid_token` theo Bearer Token Usage (RFC 6750); cần dựa trên **contract tin cậy**, không parse bất kỳ text lỗi tùy ý từ proxy rồi tự gửi refresh.

### 8.2. Đừng đếm mọi lỗi vào một trạng thái “SessionExpired”

Lỗi có thể cần phản hồi khác nhau:

- **Offline:** giữ màn hình dữ liệu local hợp lệ theo account, hiển thị chưa kết nối và Pending sync.
- **RefreshOutcomeUnknown:** có thể yêu cầu user thử đăng nhập lại sau khi kết nối hoặc chạy recovery contract; không báo sai rằng token “chắc chắn bị thu hồi”.
- **Revoked:** xoá credential usable, chặn truy cập dữ liệu nhạy cảm, giải thích đăng nhập lại.
- **Forbidden:** giữ phiên nếu các quyền khác còn, nhưng chặn một resource/action.
- **MFA/step-up required:** theo giao thức của provider, không tự dùng refresh token để bỏ qua xác thực bổ sung.

Không hiển thị raw `invalid_grant`, token body, request headers hay stack trace lên thông báo người dùng.

## 9. Android: nơi giữ credential và những ranh giới bảo mật

Android có **Android Keystore System** để quản lý **cryptographic keys**, không phải một bảng key-value tùy ý lưu thẳng refresh token bằng một dòng code. Một thiết kế thường là:

~~~text
Refresh token bundle
  → mã hóa AEAD (ví dụ AES-GCM) bằng key do Android Keystore quản lý
  → ghi encrypted blob trong app-private storage
  → không backup blob nếu key không khôi phục được ở máy mới
  → giải mã chỉ qua CredentialStore
  → SessionCoordinator giữ access token ngắn hạn trong memory
~~~

Yêu cầu thực tế phụ thuộc threat model, thiết bị, phiên bản Android, profile doanh nghiệp và cách tổ chức cấp token:

- **Không lưu plain refresh token** trong `SharedPreferences` không được bảo vệ, route, `SavedStateHandle`, `rememberSaveable`, Logcat hoặc analytics.
- **Keystore thường bảo vệ key material**, không tự làm tất cả dữ liệu đã mã hóa an toàn khỏi mọi hình thức compromise của thiết bị; malware có quyền chạy cùng app process có thể lợi dụng client code truy cập plaintext.
- **AndroidX `EncryptedSharedPreferences`/`security-crypto` đã có API bị deprecated ở các phiên bản thư viện hiện hành**; không mặc định đây là giải pháp khuyến nghị mới cho mọi app. Kiểm tra tài liệu và cấu hình mã hóa, backup, key rotation của stack đang sử dụng.
- Tránh backup ciphertext gắn với key không thể phục hồi sau restore: nếu data được restore qua Auto Backup nhưng Keystore key không còn, sẽ không giải mã được. Tách storage auth và policy backup.
- Với app nhiều Android processes, **Mutex trong một process không điều phối được process khác**. Cần một session broker/service owner duy nhất, interprocess lock/giao thức phối hợp phù hợp hoặc giải pháp server-side.
- Keyguard/user-auth-required key có thể không dùng được ở background; chọn tính năng bảo vệ và `KeyGenParameterSpec`/authentication validity theo yêu cầu thực tế của app.

### 9.1. Tách lưu token khỏi lưu dữ liệu người dùng

| Storage | Nên chứa | Không nên chứa |
| --- | --- | --- |
| In-memory session state | AT hiện hành, expiry, account ID, refresh task handle | Bản dump refresh token cho UI |
| Protected credential store | Refresh token và metadata cần thiết để tiếp tục phiên | Draft entities/ảnh lớn |
| Room (partition theo account) | Draft, outbox, revision, trạng thái SYNC | Refresh token plaintext |
| `SavedStateHandle`/navigation args | ID route, bước form nhỏ nếu an toàn | Token, mật khẩu, session secret |
| Android logs/telemetry | Endpoint category, status, latency, request ID | Authorization header, response token JSON |
| WorkManager input | Job ID/draft ID nhỏ theo account | Raw bearer/refresh token |

**Công việc nền nên lấy credential mới từ SessionCoordinator tại thời điểm thực hiện**. Token lưu vào Worker input data có thể hết hạn, bị lộ qua persistence/debug và không phản ánh logout. Nếu worker thuộc account A, sau khi B login không được dùng token B để upload outbox của A.

### 9.2. OAuth login và Android Credential Manager

Android Credential Manager hỗ trợ những luồng credential như passkeys/password/federated sign-in tùy phiên bản/provider; nó **không phải một API tổng quát tự xoay refresh token OAuth**. Một app cần kết hợp quy trình đăng nhập chuẩn (ví dụ browser + PKCE/OIDC), `CredentialStore` an toàn và session coordinator cho API access. Đừng xem một lần “Sign in with Google” thành công là đủ để giải quyết toàn bộ lifecycle của access/refresh token trên backend riêng.

## 10. Kotlin: single-flight coordinator và epoch an toàn

Mục tiêu của mã dưới là minh họa **một refresh đang diễn ra được chia sẻ giữa các caller**. Token bundle được lưu/đọc qua một abstraction; phần crypto, device lock, process persistence và backend errors phải triển khai phù hợp. Sườn cố tình không dùng cả `OkHttp interceptor` và `ViewModel` làm hai nơi cùng refresh.

### 10.1. Hợp đồng Kotlin

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class SessionTokens(
    val accountId: String,
    val sessionId: String,
    val accessToken: String,
    val refreshToken: String,
    val expiresAtMillis: Long,
    val tokenVersion: Long
)

interface RefreshTransport {
    suspend fun exchange(refreshToken: String): SessionTokens
}

interface SecureSessionStore {
    // Logical atomic replacement of a complete token bundle.
    suspend fun replaceForEpoch(
        expectedEpoch: Long,
        tokens: SessionTokens
    ): Boolean

    // Logout phải được phối hợp bởi cùng owner.
    suspend fun clearForEpoch(newEpoch: Long)
}

class AuthRequiredException : Exception()
class StaleSessionException : Exception()
class RefreshOutcomeUnknownException : Exception()
~~~

`replaceForEpoch` là **hợp đồng cần hiện thực** của credential store, không phải API Android có sẵn. Việc tạo API này nhấn mạnh rằng một khóa RAM không tự làm cho thao tác ghi token xuống đĩa có tính atomic với logout. Production cần kết hợp owner/transaction/epoch theo môi trường thực.

### 10.2. Coordinator dùng session-scoped Deferred

~~~kotlin
class SessionCoordinator(
    private val store: SecureSessionStore,
    private val transport: RefreshTransport,
    private val scope: CoroutineScope,
    private val nowMillis: () -> Long
) {
    private val mutex = Mutex()
    private var epoch: Long = 0
    private var current: SessionTokens? = null
    private var inFlight: Deferred<SessionTokens>? = null

    suspend fun getAccessToken(
        observedAccessToken: String? = null
    ): String {
        val task: Deferred<SessionTokens> = mutex.withLock {
            val session = current
                ?: throw AuthRequiredException()

            // 401 của một request cũ: token đã thay đổi.
            if (observedAccessToken != null &&
                observedAccessToken != session.accessToken) {
                return session.accessToken
            }

            val stillFresh =
                nowMillis() + 60_000 < session.expiresAtMillis

            if (observedAccessToken == null && stillFresh) {
                return session.accessToken
            }

            val active = inFlight?.takeUnless {
                it.isCompleted
            }
            if (active != null) {
                active
            } else {
                val capturedEpoch = epoch
                val previousRefresh = session.refreshToken

                scope.async {
                    // Network I/O KHÔNG được giữ mutex.
                    val rotated = transport.exchange(
                        previousRefresh
                    )

                    // Storage phải ngăn logout và refresh
                    // đến muộn ghi đè session mới.
                    val accepted = store.replaceForEpoch(
                        capturedEpoch,
                        rotated
                    )
                    if (!accepted) {
                        throw StaleSessionException()
                    }

                    mutex.withLock {
                        if (epoch != capturedEpoch) {
                            throw StaleSessionException()
                        }
                        current = rotated
                    }
                    rotated
                }.also { inFlight = it }
            }
        }

        return task.await().accessToken
    }

    // Called only after verified login and secure storage commit.
    suspend fun installAfterLogin(tokens: SessionTokens) {
        mutex.withLock {
            epoch += 1
            current = tokens
            inFlight = null
        }
    }
}
~~~

**Giới hạn được công khai của sườn:**

- `scope` phải là **scope do session/app owner quản lý**, không phải `viewModelScope` của một màn hình bất kỳ; nếu cancel waiter, refresh không nên tự bị cancel. `scope.async` được chia sẻ giữa các waiter.
- `replaceForEpoch` và `installAfterLogin` phải được thiết kế phối hợp để **không có khoảng đệm credential mới được lưu rồi logout clear, sau đó state cũ được hồi sinh**. Với implementation thực tế, thao tác kiểm tra epoch + persist + publish phải tuân một giao thức nhất quán; sườn chưa có mã logout toàn phần.
- Mã chưa phân loại exception. **Không dùng nguyên mẫu này trong production rồi mặc định mọi failure có thể tạo refresh mới bằng RT cũ**: phải bổ sung terminal/transient/outcome-unknown state như mục 7–8. Nếu network đã gửi request rotation rồi mất response, cần dừng reuse RT cũ khi provider không cho phép retry an toàn.
- `inFlight` giữ Deferred đã complete; khi cần refresh tiếp, mã tạo task mới vì kiểm tra `isCompleted`. Production nên cleanup task handle theo generation, giới hạn retry budget và ghi metrics mà không log token.
- `current` ở ví dụ chỉ được nạp qua `installAfterLogin`; ứng dụng thật phải **rehydrate từ secure store sau process restart**, xác minh account/session validity và xây state an toàn.
- Cần kiểm tra `rotated.accountId`/`sessionId`/scope/audience theo hợp đồng, không chỉ dựa vào captured epoch. Không đưa raw access token vào UI state hoặc log để kiểm tra.

### 10.3. Vì sao không giữ mutex xuyên suốt một network call?

Một cách đơn giản là `mutex.withLock { refresh(...) }`, nhưng với Kotlin `Mutex.withLock` action thông thường là lambda không suspend và cách này không được dùng nguyên xi để gọi HTTP suspend. Có thể dùng manual lock, nhưng giữ lock trong lúc network chậm sẽ chặn cả đọc session/logout; ngoài ra cancellation của leader có thể gây **ambiguous rotation**.

Đặt **một Deferred/Task** là in-flight và chỉ dùng mutex để chọn task/publish state thường có khả năng mở rộng tốt hơn. Tuy nhiên tính đúng vẫn phụ thuộc storage transaction và policy lỗi, không chỉ hình thức lock.

### 10.4. Không coi memory lock là distributed lock

Nếu Android app có nhiều process, iOS app và extension cùng dùng một identity provider, hoặc cùng account có nhiều thiết bị, local mutex/actor **chỉ đồng bộ trong một phạm vi owner**. Refresh token **thường được cấp theo client/session/device** chứ không nên dùng một token rotation value cho nhiều thiết bị mà không có server-side coordination. Backend phải mô hình hóa grant/token family, chống replay và phân quyền đúng.

## 11. Android OkHttp/Retrofit: gắn token và xử lý 401 đúng lớp

**Thứ nhất, gắn access token** khi request được chuẩn bị. **Thứ hai, xử lý 401** bằng cách yêu cầu coordinator cấp token mới hoặc dùng token đã được request khác cập nhật. Hai bước không được tự phát ra hai mạng refresh song song.

### 11.1. Interceptor chỉ gắn Bearer cho API host tin cậy

~~~kotlin
import okhttp3.Interceptor
import okhttp3.Response

interface AccessTokenSnapshot {
    fun currentAccessTokenOrNull(): String?
}

class ApiBearerInterceptor(
    private val tokens: AccessTokenSnapshot,
    private val trustedHost: String
) : Interceptor {
    override fun intercept(
        chain: Interceptor.Chain
    ): Response {
        val original = chain.request()
        if (original.url.host != trustedHost ||
            original.url.scheme != "https") {
            return chain.proceed(original)
        }

        val token = tokens.currentAccessTokenOrNull()
        val outbound = original.newBuilder().apply {
            if (!token.isNullOrBlank()) {
                header("Authorization", "Bearer $token")
            }
        }.build()

        return chain.proceed(outbound)
    }
}
~~~

Sườn này **đọc snapshot memory**; production cần bảo đảm token được cấp đúng audience/scope cho host và không rò qua redirects/cookies. **Interceptor không tự validate issuer hay refresh token.** Nếu app có API host khác hoặc dịch vụ ảnh bên thứ ba, sử dụng client khác hoặc một chính sách endpoint allowlist chặt chẽ.

### 11.2. Authenticator phải chống retry vô hạn

OkHttp `Authenticator` có thể phản ứng với `401` từ server, nhưng API `authenticate(...)` là **đồng bộ/blocking** trong OkHttp call chain. Nếu gọi refresh bằng `runBlocking` trên cùng dispatcher/connection resources thiếu kiểm soát, có thể deadlock hoặc cạn tài nguyên. Khi đó nên:

- Dùng **một refresh client riêng** không gắn authenticator của protected API.
- Gọi tới session coordinator với lock/single-flight và deadline.
- Kiểm tra token đã thay đổi từ lúc request được gửi trước khi refresh.
- Giới hạn số lần thử lại một request (qua `priorResponse`/application policy), không tự tạo vòng 401 vô tận.
- Không thử lại body không repeatable hoặc POST không-idempotent nếu chưa có contract.
- Dừng retry khi session đã logout/epoch đổi/`invalid_grant`.
- Cân nhắc cách khác: **repository/use case wrapper coroutine** làm auth retry với loại request đã biết an toàn, thay vì authenticator chung cho mọi method.

Sườn một bước trong application layer có thể rõ hơn:

~~~kotlin
suspend fun <T> executeWithAuthOnce(
    coordinator: SessionCoordinator,
    call: suspend (accessToken: String) -> T,
    isUnauthorized: (T) -> Boolean
): T {
    val initial = coordinator.getAccessToken()
    val first = call(initial)
    if (!isUnauthorized(first)) return first

    // Coordinator nhận token ĐÃ DÙNG trong request
    // để tránh refresh lần hai nếu request khác đã làm.
    val newer = coordinator.getAccessToken(
        observedAccessToken = initial
    )

    // Chỉ một lần retry; caller phải biết
    // operation có thể replay an toàn hay không.
    return call(newer)
}
~~~

**Đây là ví dụ cho GET/operation replay-safe**, không phải wrapper toàn cục cho POST/PUT/DELETE có side effects. Nếu response retry vẫn `401` thì caller phải kết thúc theo policy, **không gọi wrapper lồng vô hạn**. `isUnauthorized` phải dựa HTTP response/challenge đáng tin chứ không dựa vào message string tự do.

### 11.3. Không phá quy tắc retry khi dùng Retrofit

Với Retrofit, API có thể khai báo `suspend fun get(): Response<T>` để inspect `code()`, hoặc trả DTO trực tiếp và bắt `HttpException`. Nếu nhiều repository tự retry bên ngoài một authenticator cũng retry bên trong, số request có thể tăng ngoài dự kiến. **Chọn đúng một owner** cho retry auth ở ranh giới HTTP/application, và vẫn có idempotency/reconciliation cho business operations.

## 12. Android: background, WorkManager và phiên đã bị thu hồi

Một `CoroutineScope` có thể sống qua xoay Activity nhưng không sống qua mọi process death. `viewModelScope` bị cancel khi owner ViewModel bị clear. WorkManager có thể chạy lại job đã persist khi điều kiện OS cho phép; nhưng **Worker không nên chứa refresh token trong `Data`**.

~~~mermaid
flowchart TD
    DB["Room: PENDING draft operation + accountID"] --> W["WorkManager Worker"]
    W --> SESSION["SessionCoordinator: acquire token"]
    SESSION --> AUTH{"Auth state?"}
    AUTH -->|"Active"| HTTP["Authorized HTTPS request"]
    AUTH -->|"Offline/temporary"| RETRY["Retry policy"]
    AUTH -->|"Revoked/needs login"| PAUSE["Pause account work; prompt reauth"]
    HTTP --> ACK{"Server ack correct revision?"}
    ACK -->|"Yes"| SYNCED["Room: SYNCED"]
    ACK -->|"No/conflict"| PENDING["Keep PENDING/Conflict"]
~~~

### 12.1. Khi nào Worker nên retry?

- Mất mạng, DNS lỗi, server `503`: có thể retry theo backoff và giới hạn; **không xóa session**.
- Refresh token confirmed revoked: **không retry vô hạn**, chặn protected work của account tới khi reauth.
- Token refresh outcome unknown: dừng blind replay; phụ thuộc recovery contract hoặc reauth.
- Job thuộc account A, lúc chạy user đã login B: không dùng token B cho job A. Giữ job A lại theo retention policy hoặc hủy có kiểm soát.
- Server trả `403` cho operation: cần phân quyền/validation, không tự refresh rồi gửi lại.
- Server ack revision cũ: giữ record mới PENDING; identity chính xác không thay revision correctness.

### 12.2. Cancellation của caller không đồng nghĩa rollback

Nếu user đóng editor trong lúc POST đã gửi, server có thể đã xử lý. Không coi hủy coroutine hoặc `Call.cancel()` là bằng chứng không có side effects. Khi công việc được cam kết trong outbox, một lần POST phải có operation ID và retry semantics do backend hỗ trợ.

### 12.3. Những gì xảy ra khi process khởi động lại

1. Mở `SecureSessionStore` khi device/unlock policy cho phép.
2. Kiểm tra trạng thái token bundle/epoch và account.
3. Nạp UI state tối thiểu, không để splash chờ network vô hạn.
4. Khi cần API, thực hiện refresh qua coordinator mới. **Không giả định expiry local chứng minh phiên còn được server chấp nhận**.
5. Khôi phục work queue theo account từ persistent store, không từ snapshot của Activity.
6. Nếu secure store không đọc được do khóa/restore, phân biệt `CredentialTemporarilyUnavailable` với `Corrupted/NoSession`, tránh âm thầm ghi đè token cũ bằng chuỗi rỗng rồi “refresh” bừa bãi.

## 13. Logout và account switch trong Android

Một logout cần có hiệu lực **phía client ngay lập tức**, kể cả khi mạng offline và không gọi được token revocation endpoint:

~~~text
User chooses Logout
  1. Atomically advance session epoch / mark SignedOut
  2. Block new protected calls; invalidate shared refresh in-flight
  3. Clear usable credentials under secure storage policy
  4. Cancel/ignore old UI requests, notifications, dialogs
  5. Partition/clear old account cache and outbox per retention policy
  6. Best-effort / queued server revocation, without blocking local logout UI
  7. Navigate to login; no old account content remains visible
~~~

**Chú ý:** nếu còn phải gửi yêu cầu revoke bằng credential cũ, cần thiết kế thứ tự giữ tham chiếu an toàn, chỉ dùng cho revocation endpoint được cho phép, giới hạn thời gian và không kéo dài quyền UI. Một thao tác logout hoàn tất trên UI **không có nghĩa revocation server chắc chắn đã xảy ra**, đặc biệt offline. Server có thể vẫn chấp nhận access token cho tới khi expiry nếu hệ thống không kiểm tra revocation kịp thời.

### 13.1. Epoch thắng refresh muộn

Giả sử Refresh A bắt đầu với epoch 41. User logout, epoch thành 42. Server trả AT/RT mới cho request A sau logout. Coordinator/store phải từ chối commit của epoch 41 và **không khôi phục lại SignedIn**. Cần race tests chứng minh “logout always wins”.

### 13.2. Không tái sử dụng cache nhạy cảm giữa accounts

Android Room/table cache key phải gồm account/tenant; ảnh, preview, pending operations và notification nội dung riêng tư cũng theo account. Không dùng `draftId` một mình làm bằng chứng quyền: account B có thể có ID F-204 khác, hoặc không có quyền đọc draft của A. Backend vẫn xác thực và authorize mỗi request dù app đã dọn UI.

## 14. iOS: Keychain, vòng đời credential và dữ liệu riêng tư

Trên iOS, **Keychain Services** là cơ chế phù hợp để giữ những secrets nhỏ như refresh token, key hoặc chứng chỉ theo policy. Không dùng `UserDefaults`/`@AppStorage`/`@SceneStorage`/`@State` như một kho lưu refresh token lâu dài.

### 14.1. Chọn Keychain accessibility class

Các class như `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` hoặc `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` có đặc tính truy cập khác nhau:

| Chính sách | Lợi ích | Giới hạn |
| --- | --- | --- |
| **WhenUnlocked** | Giảm khả năng đọc secret khi thiết bị khóa | Background transfer/worker có thể chưa truy cập được khi máy khóa |
| **AfterFirstUnlock** | Có thể phù hợp tác vụ nền sau lần unlock đầu tiên | Cần đánh giá threat model, quản lý khi reboot/chưa unlock |
| **ThisDeviceOnly** | Giảm rủi ro secret được di chuyển sang thiết bị khác qua migration/backup | User có thể phải login lại sau chuyển máy |
| **Access control/biometrics** | Dùng cho hành động nhạy cảm khi cần user presence | Không phù hợp nếu mọi refresh nền đều yêu cầu prompt |

**Không có một class “an toàn nhất” phù hợp mọi use case.** Chọn theo yêu cầu background, phiên đăng nhập, chính sách doanh nghiệp, accessibility của thiết bị và khả năng recovery. Không giả định Keychain item luôn bị xóa khi user gỡ cài đặt; ứng dụng cần có chính sách xử lý cài mới/logout cụ thể.

### 14.2. Một Keychain record cho token bundle

Lưu cả token pair/metadata trong **một record có version** (được encode/serialize và bảo vệ bởi Keychain) thường dễ quản lý hơn việc cập nhật access token, refresh token và expiresAt qua ba key rời. Ví dụ tối giản:

~~~swift
import Foundation
import Security

struct KeychainSessionWriter {
    let service = "com.example.fieldnotes.session"
    let account = "active-session"

    func saveEncodedBundle(_ bytes: Data) throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]

        let update: [String: Any] = [
            kSecValueData as String: bytes,
            kSecAttrAccessible as String:
                kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        ]

        let status = SecItemUpdate(
            query as CFDictionary,
            update as CFDictionary
        )

        if status == errSecItemNotFound {
            var attributes = query
            for (key, value) in update {
                attributes[key] = value
            }
            let addStatus = SecItemAdd(
                attributes as CFDictionary,
                nil
            )
            guard addStatus == errSecSuccess else {
                throw KeychainFailure(status: addStatus)
            }
        } else if status != errSecSuccess {
            throw KeychainFailure(status: status)
        }
    }
}

struct KeychainFailure: Error {
    let status: OSStatus
}
~~~

Đây là **sườn ghi một item**, chưa có đọc/xóa, account namespacing, access group, biometry, migration hoặc CAS theo epoch. `SecItemUpdate` có thể lỗi vì device/protection state, entitlement hoặc keychain access; **không được nuốt lỗi rồi tuyên bố token mới đã được lưu**.

Một điểm tinh vi: một Keychain update có thể lưu một record thống nhất, nhưng **không tự thực hiện compare-and-swap với session epoch của process**. Nếu logout cạnh tranh với một refresh callback, cần một actor/owner và storage operation có nguyên tắc phối hợp chống hồi sinh phiên cũ. Nếu app extension dùng chung access group, một Swift actor trong app **không khóa được extension**.

### 14.3. “Token ở Keychain” không có nghĩa bất khả xâm phạm

Jailbreak/thiết bị bị compromise, instrumentation runtime hoặc một lỗi code có thể làm token bị lộ khi app dùng nó. Các biện pháp vẫn cần thiết: token sống ngắn, ít scope/audience, rotation hoặc sender constraints theo provider, server revocation và phân vùng account. Không bao giờ log bytes của token dù đang ở Keychain.

## 15. Swift actor: chia sẻ đúng một refresh Task

Swift concurrency có **actor isolation** giúp quản lý `SessionCoordinator` trong một process. Nhưng actor **reentrant qua `await`**: hai lời gọi có thể đi vào actor trong lúc request refresh trước đang chờ mạng. Chỉ viết một actor **không đủ** để chống hai refresh đồng thời; vẫn phải lưu và tái sử dụng **một in-flight Task**.

### 15.1. DTO, backend transport và vault

~~~swift
import Foundation

struct SessionBundle: Codable, Sendable {
    let accountID: String
    let sessionID: String
    let accessToken: String
    let refreshToken: String
    let expiresAt: Date
    let tokenVersion: Int
}

protocol OAuthRefreshEndpoint: Sendable {
    func exchange(
        refreshToken: String
    ) async throws -> SessionBundle
}

protocol SessionVault: Sendable {
    // Mô hình này yêu cầu vault thực thi CAS/epoch thật sự.
    func replaceIfCurrent(
        _ newBundle: SessionBundle,
        epoch: UInt64
    ) async throws -> Bool

    func clearAndAdvanceEpoch(
        to newEpoch: UInt64
    ) async throws
}

enum SessionFailure: Error {
    case needsLogin
    case staleSession
    case refreshOutcomeUnknown
}
~~~

`replaceIfCurrent`/`clearAndAdvanceEpoch` là **interface ứng dụng phải tự triển khai**, không phải Apple Keychain APIs. Trách nhiệm của vault: từ chối callback đến muộn sau logout, commit token pair có version và bảo vệ data theo cấu hình Keychain.

### 15.2. Actor thực hiện single-flight

~~~swift
import Foundation

actor SessionActor {
    private let endpoint: OAuthRefreshEndpoint
    private let vault: SessionVault

    private var current: SessionBundle?
    private var epoch: UInt64 = 0
    private var sequence: UInt64 = 0
    private var inflight: (
        sequence: UInt64,
        epoch: UInt64,
        task: Task<SessionBundle, Error>
    )?

    init(
        endpoint: OAuthRefreshEndpoint,
        vault: SessionVault
    ) {
        self.endpoint = endpoint
        self.vault = vault
    }

    func installCommittedSession(
        _ bundle: SessionBundle,
        generation: UInt64
    ) {
        epoch = generation
        current = bundle
        inflight = nil
    }

    func accessToken(
        tokenUsedByFailedRequest: String? = nil
    ) async throws -> String {
        guard let session = current else {
            throw SessionFailure.needsLogin
        }

        if let used = tokenUsedByFailedRequest,
           used != session.accessToken {
            return session.accessToken
        }

        if tokenUsedByFailedRequest == nil &&
           Date().addingTimeInterval(60) < session.expiresAt {
            return session.accessToken
        }

        let taskInfo: (
            sequence: UInt64,
            epoch: UInt64,
            task: Task<SessionBundle, Error>
        )

        if let existing = inflight {
            taskInfo = existing
        } else {
            sequence += 1
            let number = sequence
            let capturedEpoch = epoch
            let oldRT = session.refreshToken

            let task = Task { [endpoint, vault] in
                // Network I/O may suspend this actor.
                let updated = try await endpoint.exchange(
                    refreshToken: oldRT
                )
                let accepted = try await vault.replaceIfCurrent(
                    updated,
                    epoch: capturedEpoch
                )
                guard accepted else {
                    throw SessionFailure.staleSession
                }
                return updated
            }

            taskInfo = (
                sequence: number,
                epoch: capturedEpoch,
                task: task
            )
            inflight = taskInfo
        }

        do {
            let updated = try await taskInfo.task.value
            guard epoch == taskInfo.epoch,
                  current?.sessionID == updated.sessionID else {
                throw SessionFailure.staleSession
            }

            if updated.tokenVersion >
                (current?.tokenVersion ?? -1) {
                current = updated
            }

            if inflight?.sequence == taskInfo.sequence {
                inflight = nil
            }

            return current?.accessToken
                ?? updated.accessToken

        } catch {
            if inflight?.sequence == taskInfo.sequence {
                inflight = nil
            }
            throw error
        }
    }
}
~~~

**Đọc code với các giới hạn quan trọng:**

- Đoạn trên thể hiện **Task sharing và kiểm tra epoch sau khi await**, nhưng **chưa đủ production**. Nó chưa triển khai logout và chưa có state `RefreshOutcomeUnknown`/`Revoked`. Vault vẫn phải thực thi epoch CAS, và mọi code bổ sung cần **so sánh epoch trước mọi state mutation/return**, không chỉ so sessionID. Việc reset/ghi token sau terminal error phải theo cùng quy tắc.
- `installCommittedSession` chỉ được gọi sau khi backend auth + vault commit hoàn tất. Cần tăng epoch/clear credential đồng bộ ở vault khi logout.
- Khi in-flight refresh ném lỗi mạng có **outcome unknown**, không tự tạo Task mới với refresh token cũ trong lần gọi tiếp theo. Cần chặn tại state machine và server recovery contract.
- Nhiều waiter cùng gọi `task.value` có thể resume sau thời gian khác nhau. `tokenVersion`/`sequence` và epoch phải ngăn waiter cũ hồi sinh token cũ. Không dùng Swift actor như một giải pháp tự động cho credential atomicity ở Keychain.
- `Task` được tạo trong actor scope chia sẻ kết quả, không gắn vào `.task(id:)` của một màn hình; caller hủy chờ có thể không tự hủy task shared. Điều này phù hợp với nhiều consumer, nhưng session owner phải có policy dừng task khi logout/đổi account.
- Token refresh transport, vault và actor phải tuân Sendable/isolation rules của toolchain Swift đang sử dụng; ví dụ là **sườn thiết kế** để tích hợp và kiểm thử, không thay build validation trong dự án thật.

**Gợi ý triển khai chính xác hơn:** định nghĩa `InFlightRefresh(epoch, sessionID, sequence, task)`, lưu state `terminal/unknown` trong actor; tách `performRefresh` có ownership rõ và vault có atomic epoch. Mọi chỗ `await` xong đều phải kiểm tra session epoch, kể cả trong nhánh thành công và lỗi. Cần test actor reentrancy bằng hàng chục Task.

### 15.3. Quy tắc chống 401 cũ trên Swift

Khi URLSession request A gửi AT-7, nhưng request B đã làm refresh thành AT-8, A nhận 401 muộn. Cung cấp **token A đã dùng** cho actor; nếu khác current, actor trả AT-8 thay vì refresh lần nữa. Đây là cùng nguyên tắc với Kotlin `observedAccessToken`, không phải logic riêng tùy từng UIView.

## 16. iOS URLSession: token endpoint, protected API và retry có giới hạn

### 16.1. Chỉ gọi token endpoint bằng HTTPS và form-encoded body

Refresh token trong OAuth thường gửi tới token endpoint dưới dạng `application/x-www-form-urlencoded`, không đặt trong query URL và không nhét vào JSON body nếu provider không quy định.

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.invalid
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<redacted>&client_id=fieldnotes-mobile
~~~

Đây là mô tả **wire format**, không phải credential thật. Việc có `client_id` và yêu cầu client authentication phụ thuộc client type/provider; mobile public client không nên phát hành một client secret nhúng app như credential bí mật.

### 16.2. Swift request builder cho refresh

~~~swift
import Foundation

func makeRefreshRequest(
    endpoint: URL,
    refreshToken: String,
    clientID: String
) throws -> URLRequest {
    guard endpoint.scheme == "https",
          endpoint.host == "auth.example.invalid" else {
        throw SessionFailure.needsLogin
    }

    var components = URLComponents()
    components.queryItems = [
        URLQueryItem(name: "grant_type", value: "refresh_token"),
        URLQueryItem(name: "refresh_token", value: refreshToken),
        URLQueryItem(name: "client_id", value: clientID)
    ]

    var request = URLRequest(url: endpoint)
    request.httpMethod = "POST"
    request.setValue(
        "application/x-www-form-urlencoded",
        forHTTPHeaderField: "Content-Type"
    )

    // URLComponents percent-encodes the form-ish parameters.
    // Validate server requirements for '+' vs '%20' encoding.
    request.httpBody = components
        .percentEncodedQuery?
        .data(using: .utf8)

    return request
}
~~~

`URLComponents` thường cho biểu diễn percent-encoding của query items; **OAuth yêu cầu form encoding**, nên trong production nên dùng encoder `application/x-www-form-urlencoded` đã kiểm thử (đặc biệt dấu cách thành `+`, `+` literal, unicode, ký tự `&`/`=`), không giả định mọi giá trị token sẽ luôn là alphanumeric. Code minh họa **vị trí** của tham số trong body; cần test bằng fixture có ký tự đặc biệt và provider thực. Cũng không log `request.httpBody`.

### 16.3. Inspect HTTP status và OAuth error response

~~~swift
import Foundation

struct RefreshSuccess: Decodable {
    let access_token: String
    let refresh_token: String?
    let token_type: String
    let expires_in: Int
}

struct OAuthErrorPayload: Decodable {
    let error: String
    let error_description: String?
}

func decodeRefreshResponse(
    data: Data,
    response: URLResponse
) throws -> RefreshSuccess {
    guard let http = response as? HTTPURLResponse else {
        throw SessionFailure.refreshOutcomeUnknown
    }

    if http.statusCode == 400 {
        if let payload = try? JSONDecoder().decode(
            OAuthErrorPayload.self,
            from: data
        ), payload.error == "invalid_grant" {
            throw SessionFailure.needsLogin
        }
    }

    guard (200...299).contains(http.statusCode) else {
        // Map 429/5xx/401/invalid_client separately
        // in the production transport adapter.
        throw SessionFailure.refreshOutcomeUnknown
    }

    let payload = try JSONDecoder().decode(
        RefreshSuccess.self,
        from: data
    )
    guard !payload.access_token.isEmpty,
          payload.expires_in > 0,
          payload.token_type.lowercased() == "bearer" else {
        throw SessionFailure.refreshOutcomeUnknown
    }
    return payload
}
~~~

Khi refresh token rotation được bật, **server có thể trả refresh token mới**, client phải persist nó. `refresh_token` optional trong response model vì một số provider không rotate hoặc có semantics khác; **không tự giữ old RT nếu provider đã yêu cầu rotation mà response thiếu refresh token**. Việc map mọi `429/5xx` thành `refreshOutcomeUnknown` trong sườn này là **chưa đủ**, vì có thể là transient và có thể chưa được xử lý; production cần taxonomy như mục 8 với khả năng phân biệt giai đoạn gửi request và sự kiện server chắc chắn đã xử lý.

### 16.4. Nhắc lại protected API bằng token mới

~~~text
GET /v1/drafts/F-204 with AT-7
  → 401

SessionActor.getAccessToken(tokenUsedByFailedRequest: AT-7)
  → returns AT-8 shared by concurrent callers

If request is replay-safe and session epoch unchanged:
  → retry GET once with AT-8

If second attempt returns 401:
  → STOP, assess session/provider policy; no loop
~~~

**Không tự retry PUT/POST body đã stream hoặc operation có side effect** chỉ vì bạn đã có token mới. Auth retry và business retry là hai chính sách tách biệt.

## 17. iOS: background URLSession, scene và session lock

Trên iOS, app có thể bị suspend/terminated khi đang background. `SwiftUI .task(id:)`/`Task.detached` thông thường **không phải persistent background transfer**. Với file upload/download dài, xem `URLSessionConfiguration.background` và delegate restoration theo tài liệu Apple.

### 17.1. Không đặt token vào file upload job khi không cần

- Lưu `operationID`/draft ID/account scope trong persistent outbox, không lưu raw bearer token vào database công việc.
- Khi chuẩn bị transfer, lấy credential hiện hành từ session owner; policy khác nhau nếu background URLSession đã gửi request với headers trước lúc token hết hạn.
- Không giả định background URLSession tự chạy OAuth refresh logic khi app không còn process; khi transfer trả 401 trong background, phải có **reconciliation** và schedule lại bằng token mới khi app có quyền thực hiện.
- Với app extensions (Share Extension, widgets), không chia sẻ refresh token vô điều kiện chỉ vì cùng app group; đánh giá mô hình credential access và race giữa processes.
- Nếu Keychain item bị khóa/không đọc được khi thiết bị chưa unlock, worker phải có lỗi **credential temporarily unavailable**, không tự kết luận user bị revoke.

### 17.2. Xử lý scene/account switch

Ứng dụng iPad có thể mở nhiều scene. `@SceneStorage`/`@State` không phải session authority. Một actor trong main app có thể chia sẻ trạng thái giữa các scene cùng process, nhưng backend vẫn kiểm tra tài khoản/tenant của mỗi API. Khi người dùng logout A trong scene 1, scene 2 không được tiếp tục hiển thị phiếu A hoặc dùng callback A để ghi vào repository của B.

## 18. Backend contract: phía máy chủ phải làm gì?

Client có thể giảm refresh race nhưng **không thể tự quyết định token còn hợp lệ hoặc revoked**. Authorization server và resource server có trách nhiệm xác nhận:

| Nhiệm vụ | Server |
| --- | --- |
| Cấp token và expiry | Authorization server |
| Quản lý refresh rotation/token family | Authorization server |
| Đánh dấu grant/session bị revoked | Authorization server/identity backend |
| Kiểm tra chữ ký/issuer/audience/expiry JWT hoặc introspection | Resource server |
| Kiểm tra scope, role, tenant và quyền trên resource | Resource/backend |
| Xử lý `If-Match`/revision, outbox operation ID | Backend nghiệp vụ |
| Phát auth event/revocation signal đến client khi hỗ trợ | Identity/backend + push/socket channel |
| Bảo vệ replay/DPoP/sender binding | Authorization server/resource server theo chuẩn đã chọn |

### 18.1. Ví dụ kết quả token endpoint

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<redacted-AT-18>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<redacted-RT-18>"
}
~~~

`Cache-Control: no-store` cho response chứa credential là điều kiện quan trọng để tránh credential lưu nhầm trong HTTP cache. Client vẫn phải xử lý response in-memory/secure storage theo policy và không log body.

Lỗi terminal:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

**Mã và thông điệp cần được chuẩn hóa**. Không mặc định tất cả `invalid_grant` đều do người dùng bấm logout: có thể hết hạn, token bị revoke, token reuse detected, grant invalid hoặc binding khác nhau. Client thường cần reauth, còn server logs/telemetry có thể phân biệt nguyên nhân bảo mật mà không tiết lộ chi tiết nhạy cảm cho attacker.

### 18.2. Server phải có token family/replay policy

Một server dùng refresh token rotation thường lưu:

~~~text
Grant:
    grantId, userId, clientId, device/session binding
    scope, audience, createdAt, expiresAt, revokedAt
    familyId, latestRefreshTokenHash/generation
    reuseDetectionState, risk signals

On refresh RT-k:
    validate client binding + grant/session + expiry + scope
    check active family and provided RT generation
    atomically invalidate RT-k and issue RT-k+1
    record token family relationship and replay policy
    return AT-k+1 / RT-k+1
~~~

Đây là mô hình **khái niệm**, không phải schema OAuth bắt buộc. Refresh token là secret, server nên lưu dạng hash/representation bảo vệ theo hệ thống; áp transaction/locking phân tán cần thiết nếu nhiều auth nodes xử lý cùng grant.

### 18.3. Hai request cùng đến token endpoint

Nếu server chỉ “read latest RT → issue next RT” mà không có atomic concurrency control, cả hai request có thể được chấp nhận, tạo hai nhánh token family. Phải xử lý bằng transaction/CAS/locking theo grant family. Tùy risk policy, request thứ hai sau token rotation có thể bị từ chối và **trigger reuse detection**. Client single-flight giúp tránh sự cố do chính ứng dụng gây ra, nhưng server vẫn phải chịu trách nhiệm chống replay của attacker hoặc client instance khác.

### 18.4. Server có grace period thì sao?

Một số hệ thống cho phép một khoảng rất ngắn xử lý request race/retry theo cùng client/device/operation, nhưng không phải yêu cầu chung và phải cân bằng security risks. **Không dạy client tự thử lại old RT trong một khoảng “30 giây mặc định”**: chỉ làm nếu authorization server **có hợp đồng cụ thể** xử lý case này an toàn.

## 19. Phiên bị thu hồi: access token còn hạn thì sao?

Một user bị quản trị viên khóa tài khoản hoặc logout-all-devices lúc 10:00. Access token được cấp trước đó có `exp = 10:10`. Server sẽ xử lý thế nào trong mười phút còn lại?

| Mô hình token validation | Thu hồi có thể có hiệu lực khi nào? | Đánh đổi |
| --- | --- | --- |
| Opaque token + introspection server-side mỗi request | Gần tức thời theo cache/propagation | Tăng độ trễ và tải AS |
| Opaque token + introspection cache | Phụ thuộc TTL cache | Hiệu năng tốt hơn, có cửa sổ chấp nhận token cũ |
| JWT signed access token kiểm tra offline | Có thể được chấp nhận đến expiry nếu không check revocation/session | Low latency, nhưng thu hồi không tức thì |
| JWT + denylist/session version lookup | Theo tốc độ đồng bộ/lookup | Tăng tải/complexity, giảm cửa sổ |
| Short-lived AT + revoke RT | Không phát AT mới; AT cũ có thể còn hợp lệ tới expiry | Đơn giản hơn, không phù hợp mọi hành động nhạy cảm |
| Sender-constrained token (DPoP/mTLS) | Giảm lợi ích của token bị đánh cắp; không tự thay kiểm tra grant revoked | Cần proof/key management và server support |

**Không nói “xoá refresh token là lập tức chặn mọi access token”** nếu API chỉ kiểm tra chữ ký/`exp` của JWT. Backend cần chính sách revocation ở resource server, session version, introspection/cache TTL hoặc token TTL phù hợp yêu cầu rủi ro. Xem [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html) và [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html).

### 19.1. Client không phải trọng tài phiên bị thu hồi

App có thể nhận một `401`, push event hoặc response `session_revoked`, nhưng **server-side authorization mới quyết định quyền trên resource**. Việc ẩn nút admin, xóa local token, khóa UI không thay endpoint kiểm tra scope/tenant/role. Một access token hợp lệ nhưng **thiếu quyền** cần trả Forbidden, không phải “refresh thử tới khi có quyền”.

### 19.2. Push/signal revocation là tăng tốc, không phải sự bảo đảm duy nhất

Có thể dùng APNs/FCM, WebSocket hoặc app polling để thông báo phiên bị thu hồi, nhưng message có thể trễ/mất khi thiết bị offline/OS background. Server phải enforce revocation khi nhận request; client coi signal đáng tin từ channel được xác thực và reconcile auth state, không tin bất kỳ notification text tùy ý.

## 20. Đăng xuất, revoke endpoint và kết thúc session

RFC 7009 định nghĩa token revocation endpoint theo OAuth, cho client yêu cầu invalidate refresh/access token theo capability và policy server. Revocation thường là **POST HTTPS** tới endpoint của authorization server, khác với xóa local Keychain/Keystore.

~~~text
1. User bấm Logout / Logout all devices.
2. Client: chặn dữ liệu cũ, advance epoch, clear usable credentials.
3. Nếu mạng/provider cho phép: gửi revocation request có auth hợp lệ.
4. Server: revoke token/grant theo RFC/policy và propagation.
5. Client: account-scoped cleanup, stop/reconcile pending work.
6. UI: SignedOut ngay, không hiện phiếu A.
~~~

Một provider có thể trả HTTP `200` khi token đã không còn hợp lệ, nhằm không tiết lộ trạng thái token. **Không suy từ status 200 rằng mọi server/region/resource server đã cập nhật tức thời**; revocation có thể cần propagation.

### 20.1. Logout offline có thật là logout không?

Ở phía ứng dụng, user có thể được **logout local ngay**: không gửi thêm authenticated requests và không hiển thị dữ liệu nhạy cảm của account cũ. Nhưng khi offline, chưa chứng minh server revoke grant; app cần policy retry revocation hoặc tin cậy vào server-side TTL/re-auth theo hợp đồng. Nếu giữ credential riêng chỉ để gửi revoke sau khi có mạng, phải bảo vệ và giới hạn chặt chẽ, không làm session “tự login trở lại” sau logout.

### 20.2. Logout A và login B phải là chuyển generation

~~~mermaid
sequenceDiagram
    participant API as In-flight API A
    participant SC as Session owner
    participant UI as UI
    participant VAULT as Secure store
    UI->>SC: Logout A
    SC->>SC: epoch 41 -> 42; SignedOut
    SC->>VAULT: Clear A's usable tokens
    UI->>SC: Login B
    SC->>VAULT: Persist B credentials
    SC->>SC: epoch 43; Active B
    API-->>SC: Response from A (epoch 41)
    SC->>SC: Epoch mismatch: discard
    SC-->>UI: Only B's data visible
~~~

Nếu callback A đến muộn, không lưu cache A dưới account B và không khôi phục màn hình của A. Cleanup phải bao gồm notification pending, image preview, deep links/route state nhạy cảm và background uploads theo account.

### 20.3. Logout all devices

Một nút “Đăng xuất trên mọi thiết bị” là lệnh **server-side**, không phải app tự gửi lệnh local logout tới các điện thoại khác qua UI. Server cần revoke các grant/session liên quan, ngăn tạo token mới theo policy và xử lý access token đã phát còn hạn. Thiết bị offline có thể chưa biết cho đến request sau hoặc tín hiệu được giao thành công.

## 21. Ma trận chuyển trạng thái khi sự kiện đến cùng lúc

Một coordinator cần xử lý refresh thành công, 401 cũ, logout, remote revoke, background retry và storage failure **có tính thứ tự và kiểm tra epoch**, không để từng callback tự chỉnh UI/vault.

| State ban đầu | Event | State sau | Hành vi |
| --- | --- | --- | --- |
| Active AT-7 | Sắp hết hạn | Refreshing | Một task per session |
| Refreshing RT-7 | Request khác cần token | Refreshing | Join in-flight, không gọi thêm |
| Refreshing | AT-8/RT-8 + vault commit OK | Active AT-8 | Publish sau commit/epoch check |
| Refreshing | `invalid_grant` chắc chắn | ReauthenticationRequired | Không dùng lại RT-7 |
| Refreshing | Lỗi trước khi gửi | TemporarilyUnavailable | Có thể retry theo budget |
| Refreshing | Timeout sau khi request có thể đến server | RefreshOutcomeUnknown | Không retry old RT blind |
| Active | API 401 với AT-7 trong khi current AT-8 | Active AT-8 | Retry 1 lần nếu replay-safe |
| Active | API 403 | Active + Forbidden | Không refresh vô hạn |
| Any | Logout | SignedOut, epoch+1 | Response cũ bị từ chối |
| Refreshing epoch 7 | Logout epoch 8 rồi refresh success | SignedOut | Không persist token cũ |
| Active A | Login B | Active B, epoch mới | Cache/outbox theo account |
| Active | Remote revoke confirmed | Revoked | Clear credential, chặn API |
| Revoked | Mạng có lại | Revoked | Không tự refresh RT cũ |
| Active | Token store corruption | Recovery/Error | Không tạo session giả |

### 21.1. Chưa gửi và không biết đã gửi khác nhau

Một lỗi cấu hình trước khi tạo request có thể chứng minh server chưa nhận refresh. Ngược lại timeout/connection reset sau khi POST refresh được gửi **không chứng minh server chưa rotate RT**. Không tự “bắt IOException rồi retry 3 lần” trừ khi provider có **backend contract cho retry an toàn**. Nếu không, tạm dừng và recovery/reauth theo policy.

### 21.2. Kiểm tra đủ metadata

~~~text
AuthSnapshot {
  issuer, clientId, accountId, sessionId,
  epoch, tokenVersion, expiresAt,
  allowedAudience / scope metadata,
  secure token references
}
~~~

Một access token khác chuỗi không đồng nghĩa mới hơn hoặc thuộc đúng tài khoản. Kiểm tra account/session/epoch/tokenVersion trước khi publish; resource server vẫn phải kiểm tra issuer/audience/scope/tenant.

## 22. Sender-constrained token, DPoP và token bị đánh cắp

RFC 9700 mô tả **sender-constrained access/refresh tokens** để giảm lợi ích của token bị sao chép. **DPoP** theo RFC 9449 là một cơ chế chứng minh quyền sở hữu key; cả client, authorization server và resource server cần triển khai proof binding, nonce/replay validation và key lifecycle.

| Biện pháp | Giảm nguy cơ | Không tự giải quyết |
| --- | --- | --- |
| Refresh token rotation | Phát hiện dùng lại RT cũ | Access token còn hạn, OS storage |
| Sender-constrained RT | Khó dùng RT sao chép không kèm key | Thiết bị compromise có quyền dùng key |
| DPoP access token | Giảm bearer-token replay bên ngoài client | Authorization role/tenant |
| Short-lived AT | Thu hẹp cửa sổ bị lộ | Revocation tức thì nếu RS không kiểm tra |
| Introspection/session check | Resource server biết token inactive | Cache TTL, AS availability |
| User reauthentication | Khôi phục tin cậy khi grant invalid | Side effects đã xảy ra |

**Không “bật DPoP” chỉ bằng một header tùy ý**. Key material cần bảo vệ; secure hardware/Keystore/Secure Enclave nếu dùng vẫn có lifecycle và recovery riêng. Token có proof hợp lệ không đồng nghĩa người dùng có quyền xóa draft F-204.

Nếu attacker và legitimate client cùng dùng một rotated refresh token, server có thể phát hiện reuse mà **không biết ai là attacker** và thu hồi active family. Đây là hành vi security policy, không phải lý do để client cố dùng RT cũ tiếp.

## 23. Authentication, authorization và step-up

Ba câu hỏi cần tách:

1. **Authentication:** user đã xác thực danh tính bằng OIDC/passkeys/provider chưa?
2. **Session management:** token/grant nào có thể sử dụng ở thời điểm hiện tại?
3. **Authorization:** user có quyền xem/sửa/xóa F-204 trong tenant, role và trạng thái hiện tại không?

### 23.1. Refresh không tự thêm scope

Token chỉ có `drafts.read` không được biến thành quyền `drafts.delete` chỉ vì client gọi refresh nhiều lần. Việc yêu cầu scope mới/consent/step-up theo policy của provider; backend resource kiểm tra quyền ở mỗi operation.

### 23.2. Khi cần xác thực lại cho thao tác nhạy cảm

Ứng dụng có thể cho đọc phiếu bằng session bình thường, nhưng yêu cầu reauthentication khi đổi password, xuất dữ liệu hoặc xóa tài khoản. Có thể dùng OIDC `max_age`/`acr_values` hay contract riêng. Refresh token không được dùng để âm thầm vượt qua yêu cầu user presence/MFA.

### 23.3. Passkeys không loại bỏ session lifecycle

Passkeys/WebAuthn giúp xác thực user. Sau login, mobile API vẫn có access token/session/cookie với expiry/revocation riêng. Android Credential Manager và Apple AuthenticationServices cải thiện login UX chứ không tự giải quyết single-flight refresh, logout và account-scoped cache.

## 24. Offline UX, dữ liệu local và thông báo phiên

FieldNotes có thể hoạt động offline nhiều giờ dù AT đã hết hạn. Nếu sản phẩm cho phép, user vẫn đọc được draft đã commit local; nhưng offline access phải có **thời hạn, phân vùng account và bảo vệ dữ liệu** phù hợp rủi ro.

| Tình huống | UI | Quy tắc |
| --- | --- | --- |
| Offline, chưa biết grant bị revoke | “Đang ngoại tuyến; sẽ đồng bộ sau” | Giữ local data theo offline lease |
| Token gần hết hạn, có mạng | Thường không cần popup | Single-flight refresh |
| Token endpoint 503 | “Dịch vụ tạm thời không khả dụng” | Không tự suy revoked |
| Grant revoked được xác nhận | “Phiên đã kết thúc; đăng nhập lại” | Chặn protected calls và xóa credentials |
| Keychain/Keystore tạm không đọc được khi khóa | Đợi unlock/retry đúng policy | Không suy đã logout |
| Account switch A→B | Chỉ render dữ liệu B | Cache/outbox/notifications tách account |

Client offline có thể **chưa biết server đã thu hồi grant**; với dữ liệu nhạy cảm, cần quy định thời gian offline tối đa hoặc yêu cầu online revalidation trước thao tác rủi ro.

Thông báo auth failure cần có text và action rõ cho TalkBack/VoiceOver, không chỉ icon màu đỏ. Không tạo một dialog mới cho mỗi API cùng nhận 401; session owner phát **một transition** và UI hiển thị “Phiên đã hết hiệu lực. Đăng nhập lại để đồng bộ những thay đổi chưa gửi” nếu đúng với dữ liệu đã lưu.

## 25. Kiểm thử concurrency và refresh trên Android

**Test quan trọng nhất:** 10–100 API request cùng phát hiện AT hết hạn. Kết quả phải có **một refresh network** cho session, các caller nhận cùng credential mới và không gây token family reuse.

### 25.1. Fake refresh endpoint có barrier

~~~kotlin
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.CompletableDeferred

class FakeRefreshTransport : RefreshTransport {
    val calls = AtomicInteger(0)
    val release = CompletableDeferred<Unit>()

    override suspend fun exchange(
        refreshToken: String
    ): SessionTokens {
        calls.incrementAndGet()
        release.await()

        return SessionTokens(
            accountId = "test-A",
            sessionId = "session-17",
            accessToken = "AT-18",
            refreshToken = "RT-18",
            expiresAtMillis = 1_000_000,
            tokenVersion = 18
        )
    }
}
~~~

Mọi token ở đây là chuỗi giả. `expiresAtMillis` rất nhỏ so với thời gian thật; cần inject **clock cố định** để fixture có thể kiểm tra expiry đúng, không dùng system clock.

### 25.2. Test 10 callers chia sẻ một refresh

~~~kotlin
@Test
fun tenCallersShareOneRefresh() = runTest {
    val endpoint = FakeRefreshTransport()
    val store = FakeSecureSessionStore()

    val coordinator = SessionCoordinator(
        store = store,
        transport = endpoint,
        scope = backgroundScope,
        nowMillis = { 0L }
    )

    coordinator.installAfterLogin(
        SessionTokens(
            accountId = "test-A",
            sessionId = "session-17",
            accessToken = "AT-17",
            refreshToken = "RT-17",
            expiresAtMillis = 100,
            tokenVersion = 17
        )
    )

    val waiters = (1..10).map {
        async { coordinator.getAccessToken() }
    }

    runCurrent()
    assertEquals(1, endpoint.calls.get())

    endpoint.release.complete(Unit)
    advanceUntilIdle()

    assertEquals(
        List(10) { "AT-18" },
        waiters.awaitAll()
    )
}
~~~

**Sườn test:** cần `FakeSecureSessionStore` thực hiện CAS/epoch thật theo hợp đồng, JUnit, kotlinx-coroutines-test và imports phù hợp. `backgroundScope` phải dùng đúng TestScope/scheduler; khi chạy bộ test thật có thể cần explicit synchronization barrier thay vì dựa vào timing.

### 25.3. Race test: logout thắng refresh đến muộn

~~~text
Arrange:
    epoch=41, account A, POST refresh RT-17 đã gửi;
    fake server giữ response chưa trả.
Act:
    Logout A -> epoch=42, clear token usable.
    Login B -> epoch=43 với RT-B.
    Cho refresh A trả AT-18/RT-18.
Assert:
    Vault reject commit thuộc epoch 41.
    UI/session chỉ có B; không ghi cache A dưới account B.
    Không thử lại RT-17 trong phiên mới.
~~~

### 25.4. Các trường hợp phải test riêng

| Fixture | Kỳ vọng |
| --- | --- |
| 100 request cần refresh | Một network refresh; không deadlock |
| Protected 401 từ AT cũ sau khi AT mới đã commit | Không refresh lần nữa |
| Token endpoint `invalid_grant` | ReauthenticationRequired; không retry RT cũ |
| Token endpoint 503/429 | Budgeted retry, không gán Revoked |
| Timeout sau server rotate | OutcomeUnknown, không replay blind |
| Một waiter cancel | Shared refresh vẫn phục vụ waiter khác |
| Secure store commit lỗi | Không phát Success giả |
| Second 401 sau token mới | Dừng retry |
| Worker account A chạy sau login B | Không gửi credential B |
| Nhiều Android processes | Không tin in-process Mutex khóa toàn thiết bị |
| Process chết giữa rotation/persist | Token bundle/recovery nhất quán |
| Thiết bị khóa khiến key temporarily unavailable | Không suy invalid_grant |

## 26. Swift actor, URLSession và Keychain tests trên iOS

Dùng hai lớp test:

1. **Session actor unit tests:** fake refresh endpoint và vault, điều khiển thời điểm response, assert single-flight, epoch và cancellation.
2. **URLSession adapter tests:** `URLProtocol` test double với 200 token pair, `400 invalid_grant`, 429, 503, invalid JSON, timeout/cancel và không rò secrets.

### 26.1. Fake refresh endpoint kiểu actor

~~~swift
import Foundation

actor FakeRefreshEndpoint: OAuthRefreshEndpoint {
    private(set) var callCount = 0

    func exchange(
        refreshToken: String
    ) async throws -> SessionBundle {
        callCount += 1

        return SessionBundle(
            accountID: "test-A",
            sessionID: "session-17",
            accessToken: "AT-18",
            refreshToken: "RT-18",
            expiresAt: Date().addingTimeInterval(600),
            tokenVersion: 18
        )
    }
}
~~~

Fake ở trên trả ngay: muốn **chứng minh overlap**, thêm controlled gate bằng `CheckedContinuation` hoặc fake async barrier, để 10 callers đến trong khi first request vẫn đang chờ. Nếu fake hoàn tất tức thì, `callCount=1` chưa đủ chứng minh in-flight Task sharing.

### 26.2. XCTest skeleton

~~~swift
import XCTest

final class SessionActorTests: XCTestCase {
    func testTenConcurrentCalls() async throws {
        let endpoint = FakeRefreshEndpoint()
        let vault = FakeSessionVault()

        let coordinator = SessionActor(
            endpoint: endpoint,
            vault: vault
        )

        await coordinator.installCommittedSession(
            SessionBundle(
                accountID: "test-A",
                sessionID: "session-17",
                accessToken: "AT-17",
                refreshToken: "RT-17",
                expiresAt: Date().addingTimeInterval(-10),
                tokenVersion: 17
            ),
            generation: 41
        )

        let tokens = try await withThrowingTaskGroup(
            of: String.self
        ) { group in
            for _ in 0..<10 {
                group.addTask {
                    try await coordinator.accessToken()
                }
            }
            var values: [String] = []
            for try await token in group {
                values.append(token)
            }
            return values
        }

        let count = await endpoint.callCount
        XCTAssertEqual(count, 1)
        XCTAssertEqual(tokens.count, 10)
        XCTAssertTrue(
            tokens.allSatisfy { $0 == "AT-18" }
        )
    }
}
~~~

**Sườn cần bổ sung:** `FakeSessionVault` với CAS/epoch nhất quán, fixed clock, controlled gate và XCTest target có Swift concurrency phù hợp. Đọc actor property bằng `await` vào biến local **trước** `XCTAssert...` vì XCTest macro autoclosure không luôn nhận biểu thức await trực tiếp.

### 26.3. Test actor reentrancy và data races

- 20 callers đến trong lúc token endpoint đang chờ: chỉ một refresh.
- Logout khi Task đang await: epoch đổi; vault từ chối commit.
- Login B rồi refresh A về: không tái lập state A.
- Một waiter bị cancel: shared refresh vẫn phục vụ caller khác theo session ownership policy.
- `invalid_grant`: một terminal transition, không refresh mỗi lần SwiftUI render.
- Timeout outcome unknown: không dùng lại RT cũ không có backend recovery contract.
- Token pair commit rồi app crash trước UI update: reopen vault có RT mới nhất.
- Keychain locked/temporarily unavailable: không tự gán Revoked.
- App extension dùng chung keychain access group: không coi main-app actor là interprocess lock.

### 26.4. URLProtocol không thay device tests

`URLProtocol` kiểm tra request/response logic, không thể tự chứng minh Keychain accessibility khi khóa iPhone, ASWebAuthenticationSession redirects, push revoke, background URLSession hoặc server-side reuse detection. Những phần đó cần device/simulator/staging, test account giả và giới hạn của hệ điều hành.

## 27. Backend integration tests và giám sát phiên

### 27.1. Ma trận authorization/resource server

| Tình huống | Kỳ vọng server |
| --- | --- |
| Refresh token hợp lệ | Access token mới, RT mới nếu rotation, old RT invalid |
| Hai refresh cùng RT đến đồng thời | Atomic family logic, không hai active branches |
| RT cũ được dùng lại | Reuse detection/revoke policy |
| RT bị revoke | Invalid grant, không cấp token |
| AT đúng signature nhưng sai audience | Resource server từ chối |
| AT hết hạn/nbf không hợp lệ | Resource server từ chối |
| JWT còn hạn nhưng session revoked | Theo revocation policy, không bỏ qua cam kết realtime |
| Introspection token inactive | Không cho đọc resource |
| Account A dùng AT hợp lệ đọc draft của B | Backend authorization từ chối |
| Logout all devices | Revoke grants đúng scope, ngăn refresh tiếp |
| Refresh response mất sau rotate | Recovery contract an toàn hoặc client phải reauth |
| RT sender-constrained | Server xác minh proof/key/nonce/replay |
| Token endpoint 429/503 | Rate limit/transient semantics không rò secrets |
| Auth server bị lỗi nhiều node | Không issue refresh family không nhất quán |

### 27.2. Telemetry chỉ ghi event và metadata an toàn

~~~text
auth.refresh.start
auth.refresh.join_inflight
auth.refresh.success
auth.refresh.invalid_grant
auth.refresh.outcome_unknown
auth.refresh.rate_limited
auth.session.revoked
auth.session.logout
auth.session.stale_response_discarded
auth.storage.commit_failed
~~~

Log có thể chứa request correlation ID, provider, epoch/token generation **số** và latency, không chứa raw AT/RT/ID token, `Authorization`, `code_verifier`, email/PII hoặc full URL/query nhạy cảm.

### 27.3. Các chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| `refresh_calls_per_session` | Spike có thể do refresh loop/race |
| `refresh_join_ratio` | Mức độ chia sẻ in-flight thay vì gọi thêm |
| `invalid_grant_rate` | Grant hết hạn/revoked/config issues |
| `refresh_reuse_detection` | Có thể là theft hoặc client race |
| `revoked_to_enforced_latency` | Cửa sổ propagation của revocation |
| `stale_response_drop_count` | Race khi đổi account/route |
| `auth_retry_per_request` | Vòng lặp retry sai |
| `credential_store_failure_rate` | Keychain/Keystore/device/backup issues |
| `reauth_required_rate` | Tác động UX của session policy |
| `auth_blocked_outbox_age` | Offline work chờ reauth quá lâu |

**Spike reuse detection không tự chứng minh user bị hack.** Điều tra client race, multi-process, provider và security incidents theo quy trình, đồng thời bảo vệ privacy.

## 28. Case Study tổng hợp: FieldNotes gặp 401 đồng thời và thu hồi phiên

### 28.1. Dữ liệu bài toán

Ứng dụng **FieldNotes** có hai tài khoản test A/B (dữ liệu giả):

~~~text
Account A: test-A
Session: session-17, epoch 41
Token pair: AT-17 và RT-17
AT-17 expiry: đã hết hạn
Server policy: refresh token rotation; RT cũ vô hiệu ngay
Protected resources:
    GET /v1/drafts/F-204
    GET /v1/attachments/photo-1
    POST /v1/sync (outbox operation op-731)
Local draft F-204: revision 5, syncStatus=PENDING
Account B: test-B (chỉ đăng nhập trong kịch bản thứ ba)
~~~

Giả sử backend hỗ trợ operation ID để retry `POST /v1/sync` và cho phép nhận biết revision đã đồng bộ. **Không có API thực nào được gọi**; các giá trị chỉ phục vụ học tập.

### 28.2. Kịch bản A — 10 request cùng cần refresh

~~~mermaid
sequenceDiagram
    participant UI as 10 protected requests
    participant CO as SessionCoordinator
    participant AS as Auth server
    participant RS as Resource server
    UI->>CO: Cùng phát hiện AT-17 expired
    CO->>CO: Join shared inFlight RT-17
    CO->>AS: POST refresh RT-17 (1 lần)
    AS-->>CO: AT-18 + RT-18
    CO->>CO: Vault commit token pair epoch 41
    CO-->>UI: AT-18
    UI->>RS: GET replay-safe with AT-18
    RS-->>UI: Success
~~~

**Kỳ vọng:**

- Số HTTP requests tới token endpoint: **1**, không phải 10.
- Số lần commit token pair hợp lệ: **1**, không có token cũ sống song song.
- Các waiter chỉ nhận AT-18 sau khi refresh đã commit và epoch không đổi.
- Các GET có thể retry theo policy; POST outbox phải có idempotency/reconciliation riêng.
- Không hiển thị 10 dialog “Phiên đã hết hạn”.

### 28.3. Kịch bản B — RT đã rotate nhưng response bị mất

~~~text
T0: Client gửi RT-17, bắt đầu một shared refresh.
T1: AS chấp nhận, invalid RT-17, issue AT-18 + RT-18.
T2: Mạng đứt trước khi client nhận RT-18.
T3: Client không biết AS có xử lý refresh hay không.
T4: Coordinator -> RefreshOutcomeUnknown.
T5: Không gửi RT-17 thêm 10 lần.
T6: Nếu provider hỗ trợ recovery an toàn, dùng đúng contract đó.
T7: Nếu không thể recover, yêu cầu reauthentication.
~~~

Câu hỏi trọng tâm: **Mutex có giải quyết được T2 không?** Không. Mutex ngăn nhiều refresh cùng lúc trong client, nhưng không khôi phục được một RT mới chỉ tồn tại trên server. Cần backend contract hoặc reauth.

### 28.4. Kịch bản C — Remote revoke trong khi user đang offline

Admin vô hiệu hóa `session-17` khi user A đang mất mạng. Máy có một bản local F-204 revision 5 chưa sync. App:

1. Không thể biết ngay revocation nếu không có connection.
2. Theo offline access policy, có thể cho xem bản local đã commit và hiển thị “Chờ đồng bộ”, hoặc cần khóa truy cập với dữ liệu nhạy cảm.
3. Khi có mạng, token endpoint hoặc resource server cho biết grant đã bị revoke.
4. Coordinator chuyển ReauthenticationRequired/Revoked **một lần**, không retry RT-17.
5. Bảo vệ/dọn credential và tài nguyên theo account A. Outbox A không tự biến thành outbox B.
6. Nếu user login B, callback A đến muộn phải bị bỏ qua theo epoch/account, không hiển thị F-204 của A trong UI của B.
7. Khi A đăng nhập lại được, khôi phục pending work **chỉ theo retention và authorization policy**; revision 5 không tự được đánh dấu SYNCED.

### 28.5. Kịch bản D — 401 muộn với token cũ

Tại T0 request A gửi AT-17. Request B refresh thành AT-18 trước khi A nhận 401. Nếu A gọi refresh tiếp bằng RT-18 mà không kiểm tra token từng dùng, nó có thể gây refresh không cần thiết, tăng tần suất rotation và rủi ro race.

**Cách đúng:** A chuyển `observedAccessToken = AT-17`; SessionCoordinator thấy current token là AT-18 nên trả AT-18. A chỉ retry một lần nếu replay-safe. Nếu A là một POST đã gửi tới server, phải kiểm tra operation ID/outbox trước khi gửi lại.

### 28.6. Tiêu chí chấp nhận cụ thể

| Mã | Acceptance criterion | Bằng chứng |
| --- | --- | --- |
| AC-01 | 10/100 concurrent callers chỉ tạo một refresh cho session | Counter trên fake endpoint |
| AC-02 | RT cũ không bị replay sau rotation success | Server token family audit test |
| AC-03 | Unknown outcome không auto-retry RT cũ | State machine test |
| AC-04 | `invalid_grant` terminal không trở thành retry loop | Auth state test |
| AC-05 | `403` không kích hoạt refresh vô hạn | Repository/transport test |
| AC-06 | Token bundle commit cùng một logical version | Vault/storage test |
| AC-07 | Logout A thắng mọi refresh A đến muộn | Epoch race test |
| AC-08 | Login B không đọc cache/draft A | Integration security test |
| AC-09 | Local PENDING không bị xóa do lỗi refresh tạm | Room/Core Data test |
| AC-10 | JWT/opaque token revocation đúng cam kết backend | Server staging test |
| AC-11 | Credential không xuất hiện ở URL/log/backup sai policy | Release/security check |
| AC-12 | Android/iOS có trải nghiệm auth failure đồng nhất | Device UI/Accessibility tests |

## 29. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mỗi request 401 tự refresh | RT reuse, family bị revoke | Một session-level single-flight |
| Dùng 10 interceptor refresh khác nhau | Vòng lặp, khó test | Một owner và retry budget |
| Retry RT cũ ngay sau timeout | Có thể kích hoạt reuse detection | Unknown outcome + recovery contract |
| Token endpoint 503 được coi là invalid_grant | Logout giả khi dịch vụ lỗi | Phân loại HTTP/transport rõ |
| Cho `403` kích hoạt refresh | Không giải quyết thiếu quyền | Forbidden/step-up policy |
| Retry 401 nhiều lần sau token mới | Token storm, pin/network drain | Max một auth retry có kiểm soát |
| Lưu access token mới nhưng giữ RT cũ | Lần refresh sau invalid_grant | Commit token pair như một logical record |
| Ghi RT plaintext vào SharedPreferences/UserDefaults | Secret lộ qua storage/backup | Protected vault/Keychain/Keystore strategy |
| Lưu RT vào WorkManager Data | Dữ liệu tồn tại lâu và stale | Worker chỉ giữ account/operation ID |
| Trust JWT chỉ vì decode Base64 | Chấp nhận token giả/sai audience | RS validate signature, iss, aud, exp và policy |
| Cho JWT còn hạn bỏ qua revoked session | Remote logout không có hiệu lực kịp | Server-side denylist/introspection/version/TTL policy |
| Xóa local credential nhưng hứa server đã revoke | Nguy cơ cấp token còn có hiệu lực | Revocation endpoint + trạng thái kết quả trung thực |
| Logout đợi network mới ẩn dữ liệu | User vẫn thấy dữ liệu nhạy cảm | Local logout ngay, revoke server riêng |
| Refresh A trả về sau login B được lưu đè | Sai tài khoản/credential | Epoch + vault CAS + account check |
| Một Swift actor tự coi là đủ | Actor reentrant, hai request có thể refresh | Shared Task in-flight, epoch check |
| Mutex trong process coi là khóa toàn hệ thống | Android multi-process/iOS extension race | Single owner + interprocess coordination |
| Task UI hủy là tự rollback server POST | Side effects trùng | Operation ID và reconcile |
| Không backup/key mismatch policy | Không thể giải mã token sau restore | Exclude/restore strategy, reauth an toàn |
| Gọi token endpoint bằng client có authenticator của chính nó | Recursion/deadlock | Refresh client riêng, không auth retry vòng |
| Ghi token vào analytics hoặc URL query | Credential leak | Sanitized metrics, HTTPS body |
| Refresh bằng hardcoded client secret mobile | Không bảo mật được public client secret | Authorization Code + PKCE |
| Cho dữ liệu cache A hiện khi B login | Rò privacy | Account-scoped cache/clear routing |
| Không test mất mạng giữa rotation và response | Sự cố production hiếm nhưng nghiêm trọng | Fault injection + outcome policy |
| Gắn mọi trạng thái vào “Session expired” | UX sai, mất local work | Distinct Auth states |

## 30. Bài tập thực hành

**Bài A — Token taxonomy.** Phân biệt AT, RT, ID token và server grant. Vì sao một OIDC ID token còn hạn không được dùng để gọi API xóa phiếu?

**Bài B — Proactive/reactive refresh.** AT còn 25 giây, app có leeway 60 giây, ba GET đang bắt đầu. Hãy mô tả nơi quyết định refresh và số lần token endpoint được phép gọi. Nếu một GET cũ về 401 sau khi refresh thành công thì sao?

**Bài C — Rotation race.** Hai request dùng RT-17 cùng lúc. Server rotate RT-17 thành RT-18 và phát hiện reuse ở request thứ hai. Giải thích tại sao có thể làm cả phiên bị revoke và cách client/server phòng tránh.

**Bài D — Response mất sau rotation.** Client gửi refresh, server trả token pair mới nhưng mạng đứt trước response. Có nên retry RT cũ sau 500 ms? Thiết kế trạng thái/recovery theo backend contract.

**Bài E — Android coordinator.** Nêu điểm mạnh và các phần cần hoàn thiện của `SessionCoordinator` ở mục 10: async ownership, epoch check trước/sau persist, secure store, retry phân loại và multi-process.

**Bài F — Swift actor reentrancy.** Hai call vào một actor gặp `await endpoint.exchange`. Vì sao actor không tự đảm bảo chỉ có một refresh? Sửa bằng `inFlight Task` và chỉ rõ nơi cần epoch check khi await hoàn tất.

**Bài G — Logout trên máy không có mạng.** User logout A khi offline rồi login B. Thiết kế clear state, outbox, revocation pending, UI và server-side guarantee. Làm sao để callback A không xuất hiện trong B?

**Bài H — Access token còn hạn nhưng session revoked.** API dùng JWT verify signature/exp offline. Admin revoke lúc 10:00, JWT còn hạn tới 10:10. Hệ thống có chặn ngay không? Đề xuất phương án để đáp ứng yêu cầu bảo mật.

**Bài I — Refresh 401/403/invalid_grant.** Đặt mỗi phản hồi vào state machine và nêu retry budget. Khi server trả `429 Retry-After` có nên xóa RT local?

**Bài J — Credential storage.** So sánh Android Keystore-backed protected record với iOS Keychain. Vì sao không tự nhét RT vào `SavedStateHandle` hay `@SceneStorage`, và vì sao chỉ dùng Keychain/Keystore cũng chưa đủ chống token bị lộ khi runtime compromise?

**Bài K — Kiểm thử cạnh tranh.** Xây lịch sự kiện gồm 20 GET, một refresh blocked, user logout, user B login, refresh A trả về và background Worker A thức dậy. Liệt kê ít nhất sáu assertion cần có.

**Bài L — Thiết kế API backend.** Nếu bạn sở hữu authorization server, hãy đề xuất token family, rotation transaction, reuse detection, revocation endpoint, introspection/resource enforcement và khả năng recovery khi mất response. Nêu rõ trade-off giữa bảo mật và UX.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** AT cấp quyền resource; RT xin AT; ID token phục vụ identity client theo OIDC; grant/session là nguồn hiệu lực phía server. ID token không phải resource authorization token.
- **B:** Leeway 60 giây làm AT 25 giây cần refresh. Mọi request chia một in-flight task. 401 cũ dùng token mới đã commit nếu request an toàn, không refresh lần nữa.
- **C:** Rotation invalid RT cũ; lần dùng lại có thể bị coi là replay và revoke family. Single-flight ở client; backend xử lý token family atomic và chống reuse.
- **D:** Không retry mù; outcome unknown. Recovery chỉ theo contract provider có kiểm soát hoặc reauth.
- **E:** Session owner độc lập UI, task sharing; cần vault CAS atomic, logout epoch, error taxonomy, secure storage/backup, no old RT reuse, process boundaries.
- **F:** Actor có reentrancy sau await; lưu một Task in-flight rồi join, validate epoch/account trước commit/publish và chặn stale callbacks.
- **G:** Local logout có hiệu lực ngay, session generation đổi, cache phân vùng, A outbox không dùng token B. Server revoke khi có mạng theo policy, không giả vờ revoke đã hoàn tất offline.
- **H:** Chỉ check signature/exp có thể chấp nhận JWT cũ tới expiry. Cần denylist/session version, introspection, short TTL hoặc kiến trúc khác đúng revocation SLA.
- **I:** 401 có thể refresh một lần; 403 không refresh theo phản xạ; invalid_grant terminal; 429 tạm thời theo Retry-After, không mặc định logout.
- **J:** Keychain giữ secret nhỏ; Keystore giữ key để bảo vệ encrypted record. Không lưu token trong UI state; runtime vẫn có thể dùng credential nên cần backend/TTL/sender binding/revocation.
- **K:** Refresh count, vault CAS rejects stale epoch, B state không bị ghi đè, no A content in B, Worker A chờ đúng account, no old RT replay và auth UI chỉ transition một lần.
- **L:** Server phải enforce atomically, revocation/replay policy và resource checks. Response-loss recovery an toàn có thể giảm logout giả nhưng tăng độ phức tạp/rủi ro.

</details>

## 31. Checklist review trước phát hành

**Hợp đồng với identity provider**

- [ ] Native login dùng Authorization Code + PKCE qua external user-agent phù hợp.
- [ ] Base auth/token URLs là HTTPS, issuer/redirect/client/audience được validate.
- [ ] Biết provider có cấp RT không và dùng rotation hay sender constraints.
- [ ] Có chính sách timeout, rate limit, `invalid_grant` và ambiguous refresh outcomes.
- [ ] Không có client secret tĩnh được coi là bí mật trong APK/IPA.
- [ ] Backend enforce JWT/opaque token verification, scope, tenant và revocation SLA.

**Session owner và concurrency**

- [ ] Một session coordinator, không refresh ở nhiều UI screens/interceptors.
- [ ] Nhiều request đồng thời join đúng một refresh Task/Deferred.
- [ ] Double-check current token khi xử lý 401 cũ.
- [ ] Có retry budget; dừng nếu token mới vẫn 401.
- [ ] Mọi token pair được persist atomically và versioned.
- [ ] Logout/account switch tăng epoch, không cho refresh cũ hồi sinh phiên.
- [ ] Actor reentrancy/multi-process access được phân tích, có test.
- [ ] Outcome unknown không auto-retry RT cũ khi provider không cho phép.

**Bảo vệ credential và dữ liệu**

- [ ] RT không xuất hiện trong logs, URLs, screenshots, saved UI state hoặc outbox.
- [ ] Android Keystore-backed strategy/Keychain access class phù hợp threat model.
- [ ] Có backup/restore, device lock, keychain entitlement và key loss policy.
- [ ] Account cache, routes, notifications, files và pending jobs được partition.
- [ ] Logout local chặn access ngay, server revocation xử lý theo policy.
- [ ] API host/audience allowlist; redirect không leak Authorization.
- [ ] Trạng thái offline/temporary/terminal khác nhau, không logout vì 503.

**Kiểm thử và vận hành**

- [ ] Test 10–100 simultaneous requests và đúng số lần refresh.
- [ ] Test invalid_grant, 401 cũ, 403, 429, 503, malformed JSON.
- [ ] Test response lost *sau* khi server đã rotate RT.
- [ ] Test logout trong refresh, login B, stale callback từ A.
- [ ] Test storage commit failure, process death, Keychain/Keystore unavailable.
- [ ] Test server token family/replay detection và revocation propagation.
- [ ] Android WorkManager/iOS background transfer lấy credential đúng account.
- [ ] Test device trên nhiều OS, wifi/cellular/offline và logout offline.
- [ ] Telemetry phát hiện refresh loops mà không ghi secrets.
- [ ] Release/TestFlight-like build không có bypass TLS/debug credentials.

## 32. Tổng kết

- **Hết hạn access token là bình thường**, nhưng **thu hồi refresh token hoặc grant** là vấn đề trust/session và cần reauthentication khi không còn đường refresh hợp lệ.
- **Single-flight refresh là bắt buộc về mặt thiết kế với token rotation trên mobile**: nhiều request cùng dùng RT cũ có thể dẫn đến replay detection và family revocation.
- **Mutex/actor chỉ giải quyết concurrency trong owner**. Để đúng còn phải có epoch, double-check token, secure vault atomic commit, error taxonomy và server-side token family policy.
- **Timeout refresh có thể là outcome unknown**. Nếu server đã rotate nhưng response mất, client không thể tự lấy RT mới bằng phép retry RT cũ nếu không có recovery contract.
- **401, 403, invalid_grant, 429 và lỗi mạng khác nhau**; mỗi loại cần retry/auth UI riêng, không một vòng retry vô hạn.
- **Android Keystore và iOS Keychain** bảo vệ secret ở mức nền tảng nhưng không thay TLS, authorization, sender constraints, revocation hoặc account isolation.
- **Logout phải thắng refresh đến muộn**: generation mới chặn credential cũ, và resource server quyết định token còn quyền sau revoke.
- **Offline và background work** cần outbox theo account, trạng thái trung thực và xác thực lại khi được phép; không dùng token B để hoàn tất công việc của A.
- **Kiểm thử concurrent/ambiguous/revoked** quan trọng hơn chỉ test login thành công; cần fake transport, vault CAS, token family server tests và device tests.

Một ứng dụng di động xử lý phiên tốt **không để người dùng đăng nhập lại vì mỗi lần mất mạng**, nhưng cũng **không tiếp tục tin một phiên đã bị thu hồi**. Mục tiêu là đồng thời đúng về **bảo mật, tính nhất quán dữ liệu và trải nghiệm trên Android/iOS**.

## Tài liệu tham khảo chính thức

- IETF RFC Editor — [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html) — refresh token rotation, replay prevention và public clients.
- IETF RFC Editor — [RFC 8252: OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html) — external user-agent, PKCE, redirect URI.
- IETF RFC Editor — [RFC 7636: Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636.html).
- IETF RFC Editor — [RFC 6749: OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html).
- IETF RFC Editor — [RFC 6750: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html).
- IETF RFC Editor — [RFC 7009: OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html).
- IETF RFC Editor — [RFC 7662: OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html).
- IETF RFC Editor — [RFC 9449: OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html).
- IETF RFC Editor — [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).
- IETF RFC Editor — [RFC 9068: JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html).
- IETF RFC Editor — [RFC 7519: JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html).
- IETF RFC Editor — [RFC 8414: OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html).
- Android Developers — [Android Keystore System](https://developer.android.com/privacy-and-security/keystore).
- Android Developers — [Authentication with Credential Manager](https://developer.android.com/identity/sign-in/credential-manager).
- Android Developers — [Security tips](https://developer.android.com/privacy-and-security/security-tips).
- Android Developers — [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [WorkManager for persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Square — [OkHttp](https://square.github.io/okhttp/).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
- Apple Developer — [ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [Swift actors](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).
- Apple Developer — [Background URLSession transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- OWASP — [Mobile Application Security Verification Standard (MASVS)](https://mas.owasp.org/MASVS/).
