# Làm mới token và xử lý phiên hết hạn trong lần quét dài

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **access token**, **refresh token**, **ID token** và **session cookie**; giải thích vòng đời, thời hạn, thu hồi và các giới hạn sử dụng của từng loại.
- Nhận biết lúc một lượt DAST đã mất xác thực, kể cả khi công cụ vẫn tiếp tục chạy và HTTP response cuối trả mã 200.
- Thiết kế cơ chế **kiểm tra phiên, làm mới token hoặc đăng nhập lại** theo tài khoản kiểm thử, bao gồm phòng gọi refresh đồng thời và xử lý lỗi có giới hạn.
- Đánh giá đúng status 401, 403, 302, phản hồi từ identity provider, token scope, CSRF và thay đổi trạng thái phiên.
- Đưa kiểm thử phiên dài vào **OWASP ZAP/CI/CD**, lưu bằng chứng hợp lệ và tránh coi các request ẩn danh sau khi logout là kiểm thử có xác thực.
- Triage cảnh báo và đối chiếu mã nguồn bằng Semgrep/CodeQL với hành vi DAST mà không khẳng định vượt quá bằng chứng.

## 1. Bối cảnh: vì sao quét dài dễ sai lệch?

Trong module **DEVSECOPS_SAST_DAST**, DAST gửi hoặc quan sát request tới **ứng dụng đang chạy**. Nhiều API yêu cầu session đăng nhập hoặc access token. Một lượt quét ZAP có thể kéo dài qua nhiều vòng spider, duyệt API, kiểm tra thụ động, kiểm tra chủ động và đánh giá nhiều vai trò. Trong lúc đó, token/cookie có thể hết hạn, bị làm mới, bị thu hồi hoặc mất hiệu lực khi phía server thay đổi trạng thái.

Ví dụ: tài khoản thử nghiệm MEMBER_A đăng nhập lúc 09:00, access token có thời hạn khoảng 15 phút. Job kéo dài 70 phút. Nếu công cụ không nhận biết token hết hạn vào 09:15, phần lớn request sau đó có thể chỉ nhận:

- **401 Unauthorized** từ API;
- **302 Location: /login**, rồi công cụ tự theo redirect và thấy **200 OK** của trang đăng nhập;
- **403 Forbidden** vì session không còn vai trò/scope dự kiến, hoặc một lớp gateway/WAF chặn;
- **200 OK** với body lỗi hoặc trang SPA shell, không phải dữ liệu API mong đợi.

Job vẫn có thể kết thúc mà không lỗi kỹ thuật. Điều đó **không chứng minh các chức năng đã được kiểm thử với tài khoản MEMBER_A**. Một finding “không có lỗ hổng” dựa trên dữ liệu như vậy có nguy cơ bỏ sót lớn.

**Nguyên tắc:** Mỗi kết quả DAST phải gắn với **danh tính, vai trò, trạng thái phiên, thời điểm và bản triển khai** của request thực tế. Thành công của scanner khác với thành công của đăng nhập và khác với mức bao phủ.

### 1.1. SAST và DAST bổ sung nhau ra sao?

- **Semgrep/CodeQL (SAST):** tìm đường xử lý token/session trong mã, ví dụ logic xác minh JWT, middleware, refresh endpoint, cookie attributes, điều kiện cấp quyền và các thao tác lưu token.
- **ZAP (DAST):** quan sát redirect, request mang cookie/bearer token, status, body và hành vi endpoint khi token hợp lệ hoặc hết hạn.
- **Unit/integration test:** kiểm chứng chính xác cơ chế làm mới, thu hồi, quay vòng refresh token, concurrency và lỗi nghiệp vụ.

SAST có thể cho thấy chỗ thực hiện refresh nhưng không đảm bảo gateway đã áp dụng cấu hình đúng. DAST nhìn thấy kết quả trên một môi trường và một danh tính, nhưng không thấy mọi branch hay luồng xử lý bên trong identity provider.

## 2. Các loại chứng thực cần phân biệt

### 2.1. Bảng thuật ngữ

| Thành phần | Mục đích thường gặp | Nơi được sử dụng | Chú ý bảo mật |
|---|---|---|---|
| Access token | Cho phép gọi resource server theo phạm vi được cấp | Header Authorization: Bearer tới API | Thường ngắn hạn; có thể là JWT hoặc token mờ (opaque) |
| Refresh token | Xin access token mới tại authorization server | Token endpoint, không phải API nghiệp vụ | Nhạy cảm, có thể bị thu hồi/quay vòng, không phải mọi client đều được cấp |
| ID token (OIDC) | Cung cấp thông tin kết quả xác thực cho client OIDC | Client xác minh theo OIDC | Không dùng thay access token để gọi API chỉ vì cùng có dạng JWT |
| Session cookie | Định danh/duy trì phiên ứng dụng theo cơ chế cookie | Browser tự gửi theo Domain/Path/Secure/SameSite | Có thể chứa session ID; cần HttpOnly/Secure và CSRF phù hợp |
| CSRF token | Liên kết một request nhạy cảm với phiên/nguồn được phép theo thiết kế | Form/header/body tùy ứng dụng | Không mặc định đồng nhất với access/refresh token |
| API key | Nhận dạng client hoặc quyền tích hợp theo thiết kế API | Header hoặc cách chuyển giao được phê duyệt | Có thể không đại diện cho một user/role cụ thể |

**Bearer token:** ai nắm được token hợp lệ thường có thể dùng nó trong phạm vi token cho phép. Vì vậy không để token trong URL, log, ảnh chụp, báo cáo, commit hoặc môi trường không được bảo vệ.

**Access token không phải lúc nào cũng là JWT.** Một chuỗi token mờ không thể được scanner suy ra ngày hết hạn bằng cách đọc payload. Ngay cả với JWT, trường exp chỉ là một tín hiệu; server còn có thể thu hồi token, thay đổi quyền, kiểm tra audience/issuer/scope hoặc từ chối vì chính sách riêng.

### 2.2. Hai mô hình phiên thường gặp

**Mô hình A — Session cookie của ứng dụng web:**

~~~text
Browser -> POST /login -> App
App -> Set-Cookie: __Host-session=...; Secure; HttpOnly; Path=/; SameSite=Lax
Browser -> GET /api/me (tự gửi Cookie theo chính sách) -> App
App -> tra session phía server và kiểm tra quyền -> response
~~~

Phiên có thể hết hạn tại server ngay cả khi cookie còn nằm trong trình duyệt. Cookie Max-Age/Expires của client không nhất thiết trùng giới hạn sống của session server.

**Mô hình B — API dùng OAuth 2.0 access token:**

~~~text
Test client -> Authorization Server: xin token qua luồng được phép
Authorization Server -> Test client: access token (có thể kèm refresh token)
Test client -> Resource API: Authorization: Bearer <ACCESS_TOKEN>
Resource API -> Test client: dữ liệu hoặc 401/403
~~~

OAuth 2.0 là cơ chế cấp quyền; OIDC bổ sung lớp nhận dạng người dùng. Authorization server/IdP và resource server có thể là hai hệ thống khác nhau, với URL và phạm vi quyền kiểm thử **riêng**. Không tự động cho ZAP quét IdP bên thứ ba chỉ vì ứng dụng chuyển hướng tới đó.

## 3. Access token hết hạn và refresh token hoạt động thế nào?

### 3.1. Vòng đời khái niệm

~~~mermaid
flowchart TD
    A[Đăng nhập hoặc lấy token test] --> B[Access token hợp lệ]
    B --> C[Gửi request có xác thực]
    C --> D{Token còn dùng được?}
    D -->|Có| E[Đọc response và kiểm tra vai trò]
    D -->|Sắp hết hạn| F[Refresh hoặc đăng nhập lại theo cơ chế được duyệt]
    D -->|Bị từ chối| G[Phân loại nguyên nhân và kiểm tra phiên]
    F --> H{Lấy credential mới thành công?}
    H -->|Có| B
    H -->|Không| I[Dừng phần authenticated; đánh dấu blocked]
    G --> I
    E --> C
~~~

Token có thể hết hạn theo thời gian, nhưng cũng có thể mất hiệu lực trước hạn vì logout, đổi mật khẩu, thu hồi, đổi quyền/scope, vô hiệu hóa session hoặc cấu hình server. Vì vậy **làm mới theo thời gian** và **kiểm tra phản hồi thực tế** đều cần thiết.

### 3.2. Ví dụ HTTP refresh token (mang tính minh họa)

Một số authorization server cho phép trao refresh token tại token endpoint:

~~~http
POST /oauth/token HTTP/1.1
Host: auth-staging.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REDACTED_TEST_REFRESH_TOKEN>
~~~

Phản hồi thành công có thể gồm:

~~~json
{
  "access_token": "<REDACTED_NEW_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<REDACTED_NEW_REFRESH_TOKEN>",
  "scope": "reports:read"
}
~~~

Ví dụ giản lược: **token endpoint thực tế có thể yêu cầu xác thực client** theo phương thức được cấu hình; không phải mọi hệ thống trả refresh token mới hoặc dùng đường dẫn /oauth/token. Một số ứng dụng không cho scanner trực tiếp nắm refresh token và yêu cầu đăng nhập lại thông qua backend/browser. Tài liệu OAuth/OIDC và cấu hình IdP của môi trường mới là nguồn xác định luồng hợp lệ.

Các điểm quan trọng:

1. Refresh token được gửi tới **authorization server được phê duyệt**, không gửi tới API nghiệp vụ.
2. Khi server cấp **refresh token mới theo cơ chế rotation**, client phải thay token cũ; không dùng lại token đã bị vô hiệu.
3. Nếu refresh token bị thu hồi hoặc hết hạn, việc thử lặp đi lặp lại có thể gây khóa phiên hoặc bị xem là reuse; phải dừng theo chính sách.
4. Cần kiểm tra token mới có **đúng account/tenant, issuer, audience và scope** dự kiến. Refresh thành công không đồng nghĩa quyền kiểm thử vẫn đúng.
5. Không lưu cả token cũ và token mới trong log hay artifact CI; chỉ ghi metadata không nhạy cảm như thời gian làm mới, account test ID và kết quả.

### 3.3. Rotation và yêu cầu xử lý đồng thời

Với **refresh token rotation**, sau một lần refresh thành công, token cũ có thể không còn giá trị. Nếu nhiều request phát hiện token sắp hết hạn rồi **cùng refresh bằng token cũ**, một request có thể thành công, request khác thất bại; một số hệ thống còn coi việc tái sử dụng token cũ là dấu hiệu rò rỉ và thu hồi cả nhóm token liên quan.

**Hệ quả với DAST:** Quản lý phiên theo từng user bằng một **điểm điều phối refresh**. Khi một tác vụ đang refresh, các request cần token nên dùng kết quả refresh duy nhất thay vì tự gửi nhiều yêu cầu. Không chia sẻ một refresh token giữa các worker/role độc lập nếu hệ thống không hỗ trợ mô hình đó.

## 4. Xác định lúc nào nên làm mới

### 4.1. Chủ động trước hạn

Nếu authorization server trả expires_in, runner có thể ghi nhận **thời điểm nhận token** và lên lịch refresh trước khi token hết hạn, ví dụ khi thời gian còn lại nhỏ hơn một ngưỡng dự phòng. Ngưỡng phải được cấu hình hợp lý theo độ trễ, clock skew và thời lượng request; không có một số giây cố định phù hợp mọi hệ thống.

Ví dụ minh họa:

~~~text
10:00:00  nhận access token, expires_in = 900 giây
10:13:00  bắt đầu làm mới với ngưỡng dự phòng 120 giây
10:13:01  nhận access token mới
10:13:02  xác minh GET /api/me bằng token mới
10:13:03  tiếp tục quét bằng credential mới
~~~

Lưu ý **expires_in** thường là thời lượng từ lúc token được cấp/nhận theo hợp đồng API; nên sử dụng bộ đo thời gian không chịu ảnh hưởng bởi thay đổi đồng hồ hệ thống để tính khoảng thời gian trong cùng tiến trình. Nếu runner bị restart, cần thiết kế lại thời điểm hết hạn từ dữ liệu được cấp thay vì giả định trạng thái bộ nhớ còn chính xác.

### 4.2. Phản ứng khi server từ chối

Không mặc định mọi lỗi đều do token hết hạn:

| Quan sát | Khả năng | Quyết định phù hợp |
|---|---|---|
| 401 từ resource API | Token thiếu, hết hạn, sai audience, bị thu hồi hoặc sai định dạng | Kiểm tra endpoint định danh/token state; chỉ refresh/đăng nhập lại theo policy |
| 403 từ resource API | Đã xác thực nhưng thiếu quyền, WAF hoặc policy khác | Kiểm tra role/scope và nguồn phản hồi; **không refresh vô hạn** |
| 302 /login | Session web mất hoặc luồng redirect bình thường | Kiểm tra Location, chuỗi redirect, logged-out indicator |
| 200 text/html ở endpoint JSON | Có thể là SPA shell, login HTML hoặc trang lỗi | So sánh Content-Type, body và chỉ dấu tài khoản |
| 400 invalid_grant ở token endpoint | Refresh token hết hạn, bị thu hồi, đã sử dụng hoặc không hợp lệ | Dừng refresh; yêu cầu tái xác thực hợp lệ nếu được cho phép |
| 429 ở token endpoint | Bị giới hạn tần suất | Tôn trọng Retry-After/chính sách backoff, không tăng tải |
| 5xx từ IdP/API | Lỗi hệ thống hoặc trung gian | Phân loại tạm thời, retry có giới hạn; không suy ra sai credential |
| 401 khi /api/me nhưng resource khác vẫn 200 | Policy của từng API khác nhau hoặc request bị cache | Điều tra đúng cơ chế, không kết luận đơn giản toàn bộ phiên còn hợp lệ |

**401 không tương đương chắc chắn “refresh ngay”.** Một token hợp lệ có thể dùng sai audience; refresh nhiều lần vẫn không sửa được. **403 không có nghĩa cứ làm mới token là sẽ được cấp thêm quyền.** Kiểm tra phải căn cứ hợp đồng xác thực và chính sách ứng dụng.

## 5. Máy trạng thái phiên dành cho scanner

Một runner quét dài nên coi danh tính là trạng thái có thể kiểm chứng, không chỉ một string token đặt lúc bắt đầu.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| UNAUTHENTICATED | Chưa có phiên hợp lệ để quét nội dung bảo vệ | Đăng nhập/cấp token test qua luồng cho phép |
| AUTHENTICATED | Có phiên đã xác minh đúng user/role | Gửi các request thuộc phạm vi |
| REFRESH_NEEDED | Token sắp hết hạn hoặc cần kiểm tra hạn | Tạm ngừng cấp request mới dùng credential cũ |
| REFRESHING | Đang làm mới một lần cho danh tính đó | Chỉ một luồng thực hiện refresh; các luồng khác chờ kết quả |
| REVERIFYING | Có credential mới nhưng chưa xác minh đúng danh tính | Gọi endpoint kiểm chứng như /api/me |
| REAUTH_REQUIRED | Refresh không hỗ trợ/hết hạn nhưng luồng login lại được phép | Đăng nhập lại có kiểm soát |
| BLOCKED | Không xác minh được phiên đúng vai trò | Dừng phần quét có xác thực, ghi rõ nguyên nhân và khoảng trống |

~~~mermaid
stateDiagram-v2
    [*] --> UNAUTHENTICATED
    UNAUTHENTICATED --> AUTHENTICATED: Login + identity check OK
    AUTHENTICATED --> REFRESH_NEEDED: Near expiry / suspect session loss
    REFRESH_NEEDED --> REFRESHING: Refresh allowed
    REFRESHING --> REVERIFYING: New credential received
    REVERIFYING --> AUTHENTICATED: Identity and scopes OK
    REFRESHING --> REAUTH_REQUIRED: Refresh unavailable/invalid
    REAUTH_REQUIRED --> REVERIFYING: Re-login succeeded
    REFRESHING --> BLOCKED: No recovery path
    REVERIFYING --> BLOCKED: Identity mismatch
    REAUTH_REQUIRED --> BLOCKED: Re-login failed
    BLOCKED --> [*]
~~~

**Thận trọng với request đang bay:** Nếu token cũ hết hạn giữa lúc scanner đã gửi nhiều request song song, một số response có thể thất bại. Những request đó phải được đánh dấu **không đủ điều kiện đánh giá chức năng đã đăng nhập**, hoặc thử lại khi phù hợp với phương thức và tác động, không được âm thầm tính là đã bao phủ.

### 5.1. Pseudocode quản lý token có kiểm soát

~~~text
function getCredentialFor(role):
    state = sessions[role]
    lock(state)
    if state.invalid_or_identity_unverified:
        markRoleBlocked(role)
        unlock(state)
        return NONE

    if state.expiresSoon:
        if state.refreshInProgress:
            waitForRefreshResult(state)
        else:
            state.refreshInProgress = true
            result = refreshOnceUsingAllowedFlow(state)
            if result.success:
                replaceAccessAndRotatedRefreshTokenAtomically(state, result)
                state.verified = verifyIdentityAndScopes(state)
            else:
                state.verified = false
            state.refreshInProgress = false

    credential = state.accessToken if state.verified else NONE
    unlock(state)
    return credential

function executeAuthorizedTest(role, testCase):
    credential = getCredentialFor(role)
    if credential is NONE:
        return BLOCKED_AUTH

    response = sendAllowedRequest(testCase, credential)
    if looksLoggedOut(response):
        markSessionSuspect(role)
        return INCONCLUSIVE_AUTH

    return evaluateAgainstExpectedBehavior(response, testCase)
~~~

Đây là **thuật toán minh họa**, không phải code đã kiểm thử hay API của ZAP. Trong triển khai thật, không nên giữ lock trong khi đợi thao tác mạng nếu mô hình lock gây kẹt; dùng cơ chế “single flight”/future/atomic update thích hợp. Các request nhận token phải kiểm tra trạng thái ngay trước lúc gửi và runner phải biết những request nào dùng token cũ.

Không tự động retry một request có **tác dụng phụ** sau khi nghi mất phiên: request POST/PATCH có thể đã được server xử lý trước khi kết nối lỗi. Với thao tác tạo giao dịch, chỉ retry khi ứng dụng có cơ chế idempotency key và chính sách cho phép, hoặc dùng test chuyên biệt có kiểm soát.

## 6. Các trường hợp đặc biệt với session cookie

### 6.1. Cookie chưa hết hạn không có nghĩa session còn hiệu lực

~~~http
Set-Cookie: __Host-session=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie có thể tồn tại trong cookie jar nhưng session server đã bị xóa khi logout, thay mật khẩu, hết idle timeout hoặc server thay đổi key. Ngược lại, một request có Set-Cookie mới sau refresh có thể làm client phải thay giá trị cookie. Scanner cần dùng **cookie jar/session management đúng danh tính** và kiểm tra logged-in indicator.

### 6.2. Session rotation và cookie scope

Một ứng dụng có thể cấp session ID mới sau login hoặc sau bước xác thực mạnh hơn để giảm session fixation. Nếu runner tiếp tục dùng cookie cũ, các request sau có thể thành anonymous. Cần:

- Quan sát và lưu cookie mới trong **kho phiên riêng của từng tài khoản**.
- Tôn trọng Domain, Path, Secure, SameSite và chính sách trình duyệt khi tái hiện bằng browser.
- Không chuyển cookie giữa hai host khác nhau nếu thuộc tính và quyền không cho phép.
- Không sao chép cookie từ MEMBER_A sang MEMBER_B hoặc giữa các tác vụ quét độc lập.
- Không log Cookie/Set-Cookie dạng nguyên văn.

**HttpOnly** hạn chế JavaScript phía trang đọc cookie, nhưng không ngăn trình duyệt gửi cookie theo chính sách. **SameSite** giảm một số kiểu CSRF, không thay thế token CSRF và kiểm tra Origin khi thiết kế yêu cầu.

### 6.3. CSRF token có thể thay đổi cùng session

Trong ứng dụng form/session, request thay đổi trạng thái có thể yêu cầu một CSRF token lấy từ form, meta tag hoặc endpoint được phép. Token có thể gắn với session hoặc được quay vòng, tùy triển khai.

Một request tự động thất bại 403 vì CSRF token hết hạn **không đồng nghĩa tài khoản đã mất đăng nhập**. Scanner cần:

1. Xác nhận session bằng endpoint chỉ đọc trả danh tính.
2. Kiểm tra cơ chế cấp và vòng đời CSRF token của ứng dụng.
3. Lấy token mới bằng luồng được phép trước request nhạy cảm.
4. Không bỏ qua hoặc tắt CSRF để “cho scanner chạy được” nếu điều đó làm mất tính đại diện của kiểm thử.

CSRF token, session cookie và access token là những thực thể khác nhau. Một bộ quản lý login chỉ cập nhật access token chưa chắc đã xử lý được CSRF token cần cho các request POST.

## 7. OAuth/OIDC, SSO, MFA và giới hạn tự động hóa

Một website có SSO có thể dùng redirect sang IdP, Authorization Code + PKCE, cookie trình duyệt, consent, MFA và state parameter. Một HTTP script chỉ gửi POST username/password thường **không tái hiện đủ** luồng này và có thể không được IdP hỗ trợ.

Các phương án được phép cho môi trường kiểm thử:

- Dùng **test identity provider** hoặc tenant sandbox với tài khoản chuyên dụng.
- Dùng cơ chế **browser-based authentication** hoặc script tương thích với phiên bản ZAP/add-on được cài đặt.
- Dùng luồng cấp test token do tổ chức phê duyệt, không giả lập user bằng client credentials nếu mục tiêu là kiểm thử phân quyền theo user.
- Dùng integration harness tách biệt để cấp token ngắn hạn cho một vai trò, tránh lưu mật khẩu hoặc refresh token lâu dài trong repository.
- Nếu MFA hoặc CAPTCHA không tự động hóa được theo phạm vi, ghi **BLOCKED** cho những ca cần đăng nhập thay vì tìm cách vượt bảo vệ production.

**Không lạm dụng account quản trị:** Admin có thể nhìn thấy nhiều endpoint, nhưng việc quét bằng admin làm tăng quyền và tác động của scanner. Thử phân quyền phải có account thấp hơn và dữ liệu giả để kiểm tra sự từ chối.

### 7.1. Client credentials khác user session

Token phát hành cho service account có thể mang quyền của ứng dụng chứ không có danh tính user đang đăng nhập. Nếu mục tiêu là “MEMBER_A có đọc được đơn của MEMBER_B hay không”, token client credentials thường **không tương đương** token của MEMBER_A. Phải ghi principal/role/audience/scope trong kết quả.

### 7.2. Token mới nhưng danh tính khác

Một lỗi cấu hình có thể khiến luồng refresh thành công nhưng đổi sang default service account hoặc tenant khác. Vì vậy sau mỗi lần làm mới/đăng nhập lại cần kiểm tra **expected user ID, role và tenant**, không chỉ nhận thấy access_token không rỗng hoặc API trả 200.

## 8. OWASP ZAP: giữ đúng trạng thái trong quét dài

Khi dùng ZAP với ứng dụng yêu cầu đăng nhập, hãy xem các phần cấu hình sau như các **trách nhiệm riêng**:

| Thành phần | Vai trò | Câu hỏi kiểm tra |
|---|---|---|
| Context và include/exclude | Giới hạn URL và tài nguyên được phép | Quét có tràn sang IdP, host khác, logout hoặc endpoint phá hủy dữ liệu không? |
| Authentication method | Cách lấy phiên ban đầu hoặc đăng nhập lại | Form, browser hay script có tái hiện luồng hợp lệ không? |
| Session management | Cách lưu và gửi cookie/token trong request tiếp theo | Có theo kịp Set-Cookie/token rotation không? |
| User | Account test cụ thể và credential | Đúng role/tenant, có tách biệt giữa các job không? |
| Logged-in/logged-out indicator | Nhận biết khi phiên hợp lệ hoặc bị mất | Dùng dấu hiệu đáng tin hơn status 200 không? |
| Reauthentication/refresh orchestration | Phục hồi phiên hoặc lấy token mới theo luồng được phép | Có khóa refresh đồng thời, giới hạn retry, xác minh lại không? |
| Scan/reporting job | Thu kết quả theo request đã thực hiện | Có phân biệt những request trước/sau khi mất phiên không? |

Các menu, add-on và cú pháp cấu hình **ZAP Automation Framework** có thể khác theo phiên bản và kiểu xác thực. Không mặc định có một khóa YAML chung “refreshToken” áp dụng mọi tích hợp. Với OAuth/OIDC phức tạp, có thể cần browser-based auth, authentication script hoặc thành phần cấp token riêng do tổ chức kiểm soát. Trước khi chạy CI, phải xác nhận tính năng/phương thức thực sự được ZAP phiên bản đang dùng hỗ trợ.

### 8.1. Cấu hình chỉ dấu đăng nhập đáng tin

**Chỉ dấu yếu:**

~~~text
HTTP status == 200
Trang có chữ "Welcome"
Có Cookie trong request
~~~

**Chỉ dấu tốt hơn:**

~~~text
GET /api/me trả JSON đúng định dạng
response.userId == test-member-a
response.role == MEMBER
response.tenantId == T1
request thực sự đến API, không phải trang login/gateway
~~~

Endpoint kiểm tra phải là **read-only**, ít tác động, ổn định, thuộc phạm vi và dùng đúng credential của tài khoản. Có thể cần thêm header chống cache hoặc xác nhận từ log backend để tránh dùng response cache sai. Khi app trả 200 kèm lỗi JSON, phải kiểm tra nội dung chứ không chỉ status.

### 8.2. Các checkpoint nên đặt ở đâu?

- **Trước khi bắt đầu scan:** đăng nhập và xác minh danh tính.
- **Sau refresh hoặc re-login:** kiểm tra danh tính, role, tenant và scope.
- **Giữa các pha:** ví dụ sau spider, trước active scan và sau một nhóm endpoint.
- **Sau dấu hiệu nghi mất phiên:** 401, 302 login, response HTML bất ngờ, error code do ứng dụng định nghĩa.
- **Trước khi kết luận coverage:** xác minh rằng các request đã thực hiện trong trạng thái đăng nhập dự kiến.

Checkpoint có thể dựa vào **thời gian, số request hoặc ranh giới job**, nhưng phải phù hợp TTL của token và mức độ thay đổi ứng dụng. Nếu job chạy 2 giờ với TTL 10 phút, chỉ kiểm tra trước và sau toàn job là không đủ.

### 8.3. Tránh quét lạc sang IdP hoặc endpoint logout

Redirect tới IdP có thể là một phần của **luồng đăng nhập**, nhưng không có nghĩa scanner được quyền spider/active scan hệ thống IdP. Hãy tách luồng xác thực được phép khỏi phạm vi quét an ninh. Endpoint logout, revoke, rotate password, gửi email, giao dịch thanh toán hoặc xóa dữ liệu nên được loại khỏi quét chủ động không kiểm soát.

### 8.4. Quét thụ động và quét chủ động

**Passive scan** phân tích lưu lượng đã thu; bản thân việc ghi nhận phân tích không yêu cầu gửi payload tấn công mới. Tuy nhiên, **spider và client tạo traffic vẫn có thể gửi request thật**, và active scan có thể tăng tải/đổi trạng thái. Nếu token mất hiệu lực, passive scanner có thể ghi cảnh báo liên quan trang login thay vì API; đó là sai lệch của **đối tượng đang được quan sát**.

Đặt giới hạn request, thời gian, rate và danh sách thao tác cấm ngay cả ở môi trường staging. Không tự động gửi lại request POST chỉ để “bù coverage” sau khi phiên hết hạn.

## 9. Ví dụ: 90 phút quét nhưng token chỉ sống 20 phút

Giả sử hệ thống staging cấp access token cho MEMBER_A lúc 10:00 với thời gian sống 20 phút. Quét dự kiến 90 phút, có 120 route/method/role case được phê duyệt.

### 9.1. Nếu không quản lý refresh

~~~text
10:00  Login MEMBER_A thành công
10:01  GET /api/me -> 200 userId=member-a
10:10  Spider -> 200 JSON của các API đúng quyền
10:21  GET /api/orders -> 302 /login
10:21  GET /login -> 200 HTML
10:40  Scan tiếp tục chạy với response login
11:30  Job kết thúc: 0 alert; đã ghi nhận nhiều request 200
~~~

Kết luận **không hợp lệ:** “Quét authenticated 90 phút, không phát hiện lỗ hổng”.

Kết luận phù hợp: tài khoản được xác minh lúc 10:01; có bằng chứng mất phiên lúc 10:21. Những ca yêu cầu MEMBER_A sau dấu mốc đó **chưa được xác minh** và phải đánh dấu blocked/inconclusive, trừ khi có bằng chứng riêng rằng phiên đã được phục hồi đúng vai trò. Không tự đoán chính xác phút hết phiên từ một response: nếu thiếu checkpoint, phải điều tra khoảng thời gian giữa hai lần kiểm tra.

### 9.2. Nếu làm mới và xác minh lại

~~~text
10:00  Login -> token A, /api/me OK
10:17  Refresh A một lần -> token B
10:17  /api/me với token B -> MEMBER_A đúng tenant
10:35  Refresh B -> token C
10:35  /api/me -> MEMBER_A đúng tenant
10:54  Refresh C -> token D
10:54  /api/me -> MEMBER_A đúng tenant
11:12  Refresh D -> token E
11:12  /api/me -> MEMBER_A đúng tenant
11:30  Phân tích kết quả, đối chiếu các request và coverage
~~~

Đây là timeline **minh họa**, không phải lịch cố định cho mọi môi trường. Nếu một lần refresh lỗi hoặc /api/me báo tài khoản sai, job phải ghi dấu mốc và ngừng tính các request bị ảnh hưởng là authenticated.

### 9.3. Đếm số ca hợp lệ thay vì đếm số request

Một endpoint có thể nhận hàng trăm request nhưng vẫn chưa được kiểm thử theo đúng role hoặc object ID. Ví dụ:

| Kết quả | Số ca trong ma trận |
|---|---:|
| PASS: thực hiện đúng account và đúng kỳ vọng | 76 |
| FAIL: hành vi khác kỳ vọng, cần triage | 8 |
| BLOCKED_AUTH: mất phiên hoặc không lấy được token | 21 |
| NOT_RUN: thiếu dữ liệu test/ngoài thời gian | 15 |
| **Tổng** | **120** |

Tỷ lệ thực thi có bằng chứng hợp lệ là **(76 + 8) / 120 = 70%**, không phải 100%. PASS/FAIL thể hiện kết quả bảo mật của ca đã chạy; BLOCKED_AUTH và NOT_RUN không được xếp vào PASS. Cần lưu cả các sai khác bảo mật phát hiện được, không chỉ phần trăm.

## 10. Phân biệt lỗi ứng dụng và lỗi môi trường quét

### 10.1. Ma trận điều tra

| Dấu hiệu | Có thể là | Cần kiểm tra trước khi kết luận |
|---|---|---|
| 401 sau một thời gian | Access token hết hạn hoặc bị thu hồi | Thời gian, scope/audience, /api/me, token endpoint |
| 403 ở một POST nhưng GET /api/me vẫn tốt | CSRF, quyền chức năng, WAF hoặc policy | CSRF token, role, header, nguồn response |
| 302 login rồi 200 HTML | Phiên cookie mất, scanner theo redirect | Chuỗi response, cookie jar, logged-out indicator |
| 200 JSON nhưng userId khác | Lẫn phiên hoặc refresh đổi principal | Phân tách account, secret, cấu hình user và tenant |
| 400 invalid_grant khi refresh | Refresh token sai/hết hạn/đã được sử dụng | Refresh rotation, race, thu hồi và chính sách IdP |
| Token mới không thể truy cập API | Scope/audience khác, quyền bị đổi | Claims hoặc introspection khi được phép, API policy |
| Nhiều 429 liên tiếp | Rate limit bảo vệ IdP/API | Retry-After, tốc độ scan và giới hạn phục hồi |
| 500/502/503 tại bước login | IdP/backend lỗi hoặc tải quá mức | Log và tình trạng staging; không đoán sai mật khẩu |
| Request chậm và timeout | Server quá tải, proxy timeout, network | Xác minh request đã có tác động hay chưa trước khi retry |

### 10.2. Bốn nguồn cảnh báo sai phổ biến

1. **Scanner coi response login là response API.** Một cảnh báo “thiếu CSP/cookie” có thể được gắn nhầm với endpoint API nếu response thực ra là trang login.
2. **Scanner cho rằng 403 là phân quyền đúng.** Có thể 403 do CSRF token cũ, WAF hoặc IdP, không phải kiểm soát quyền nghiệp vụ.
3. **Scanner kết luận mọi endpoint được quét.** Trong thực tế sau logout, các route bảo vệ không còn được thực thi.
4. **Scanner tự lặp refresh/token request.** Điều này có thể dẫn tới rate limiting hoặc thu hồi token do reuse, làm số request thành công giảm tiếp.

Một lỗi **không tái hiện được vì token hết hạn** chưa phải false positive. Cần thử lại với phiên hợp lệ và bối cảnh đúng, hoặc ghi unresolved/blocked nếu không thể xác minh.

### 10.3. Khi nào có thể kết luận lỗ hổng thật?

Ví dụ MEMBER_B có thể đọc đơn của MEMBER_A qua GET /api/orders/ORD-A:

- Phải chứng minh token dùng là của **MEMBER_B**, còn hợp lệ và đúng tenant.
- Phải có dữ liệu giả chứng minh ORD-A thuộc MEMBER_A và B không được chia sẻ quyền.
- Phải đối chiếu response từ API thật, không phải cache hoặc login HTML.
- Phải xác định quyền kỳ vọng từ yêu cầu nghiệp vụ.

Khi đủ điều kiện, đó có thể là BOLA/IDOR. Việc cập nhật token giữa lượt quét không được làm mất thông tin danh tính và chủ sở hữu của ca kiểm tra.

## 11. Kết hợp với Semgrep/CodeQL và Spring Security

Khi DAST phát hiện lỗi mất phiên hoặc hành vi phân quyền không đúng, cần đối chiếu mã nguồn ở những nơi như:

| Thành phần Java/Spring | Câu hỏi review | DAST có thể quan sát |
|---|---|---|
| Spring SecurityFilterChain | Route nào yêu cầu xác thực/role, route nào permitAll? | Anonymous vs authenticated response |
| JWT verifier/resource server | Có xác minh issuer, audience, signature, lifetime, scope đúng không? | 401/403 với token test hợp lệ/không hợp lệ |
| Session store và timeout | Idle/absolute TTL và session rotation có đúng chính sách không? | Trạng thái login theo thời gian |
| Token refresh service | Có kiểm tra refresh token, rotation, revoke và reuse không? | Kết quả refresh được phép trong staging |
| AuthenticationEntryPoint/AccessDeniedHandler | 401/403/redirect có rõ cho browser/API không? | Response và chuỗi redirect |
| CSRF và cookie configuration | CSRF token có gắn với session đúng không, cookie attributes phù hợp không? | POST bị từ chối, Set-Cookie, request header |
| Object-level authorization | Service/repository kiểm tra owner/tenant trước khi trả dữ liệu chưa? | So sánh A/B/khác tenant |

Semgrep có thể tìm các mẫu cấu hình và lời gọi đáng rà soát; CodeQL có thể hỗ trợ điều tra dữ liệu/đường gọi theo query phù hợp. **Một annotation không xuất hiện không chứng minh thiếu xác thực**, vì quyền có thể nằm ở filter chain/gateway hoặc service. Tương tự, sự hiện diện của @PreAuthorize không tự chứng minh mọi object được bảo vệ đúng.

### 11.1. Ví dụ API định danh cho checkpoint

~~~java
@RestController
class IdentityController {
    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("userId", authentication.getName());
    }
}
~~~

Ví dụ chỉ minh họa một endpoint đọc danh tính từ security context. Trong sản phẩm thật cần:

- Bảo vệ endpoint bằng cấu hình xác thực thích hợp.
- Trả thêm thông tin role/tenant **đã được xác minh** khi cần, không tin một header client tự khai.
- Tránh gửi thông tin nhạy cảm hoặc token trong response.
- Không để phản hồi bị cache dùng chung làm sai nhận diện.
- Không giả định authentication luôn khác null ở mọi route; quyền nên được cấu hình rõ.

Endpoint /api/me không chứng minh một tài khoản có quyền trên mọi tài nguyên. Nó chỉ là **một checkpoint** cho trạng thái và danh tính tại thời điểm request.

## 12. Ghi hồ sơ và kiểm soát secret trong CI/CD

### 12.1. Hồ sơ minh họa cho một đợt quét

~~~yaml
scan_id: dast-session-staging-001
application: example-checkout
environment: staging
deployment_revision: "<COMMIT_SHA>"
allowed_hosts:
  - "app-staging.example.test"
  - "auth-staging.example.test" # only approved authentication traffic
identity:
  id: MEMBER_A
  expected_role: MEMBER
  expected_tenant: T1
credential_source: "CI secret manager"
session_policy:
  refresh_strategy: "approved OAuth token flow"
  early_refresh_margin_seconds: 120
  max_refresh_attempts_per_event: 1
  identity_check: "GET /api/me"
scan_scope:
  include:
    - "GET /api/me"
    - "GET /api/orders/**"
  exclude:
    - "POST /logout"
    - "production transaction endpoints"
results:
  pass: 76
  fail: 8
  blocked_auth: 21
  not_run: 15
status: INCOMPLETE_AUTH_COVERAGE
~~~

Đây là **schema báo cáo/kiểm thử khái niệm**, **không phải cấu hình chạy trực tiếp bằng ZAP Automation Framework**. Thực tế phải đối chiếu schema và phương thức xác thực của ZAP phiên bản đang dùng. Phân biệt host IdP chỉ được dùng để **đăng nhập/làm mới được phê duyệt** với host được phép **quét an ninh chủ động**.

### 12.2. Secret và log phải được bảo vệ

- Dùng **secret manager hoặc biến bảo mật của CI**, không đưa password/access token/refresh token vào repository.
- Tách secret cho từng role và tenant, cấp quyền tối thiểu; ưu tiên tài khoản test có thể thu hồi.
- Nếu phải ghi HTTP trace, **che Authorization, Cookie, Set-Cookie, CSRF token, refresh token, PII và dữ liệu thật** trước khi lưu/export.
- Không đưa token vào URL/query để tránh rò qua history, proxy, referer và log.
- Giới hạn quyền truy cập artifact, thời gian lưu và quy trình xóa; tránh chia sẻ HAR chưa được làm sạch.
- Đảm bảo output lỗi của IdP hoặc runner không tự in nguyên request body chứa refresh token.
- Khi phát hiện refresh token có thể đã lộ, phải xử lý theo quy trình thu hồi/ứng phó của môi trường, không tiếp tục dùng token đó để quét.

## 13. Chiến lược pipeline: fail closed khi mất phiên

### 13.1. Các pha tách biệt

~~~mermaid
flowchart TD
    A[Deploy staging và fixture] --> B[Kiểm tra phạm vi và dữ liệu test]
    B --> C[Login/cấp token cho từng role]
    C --> D[Xác minh danh tính/scope/tenant]
    D --> E[DAST phase có checkpoint]
    E --> F{Còn đúng phiên?}
    F -->|Có| G[Tiếp tục phase kế tiếp]
    F -->|Không| H[Refresh hoặc re-login có giới hạn]
    H --> I{Phục hồi và xác minh OK?}
    I -->|Có| G
    I -->|Không| J[BLOCKED_AUTH và dừng ca bị ảnh hưởng]
    G --> K[Đối chiếu coverage và finding]
    J --> K
    K --> L[Gate theo chính sách, báo cáo]
~~~

Một pipeline bảo mật cần phân biệt:

1. **Tool success:** ZAP/API client chạy và xuất report thành công.
2. **Authentication success:** session đúng user/role được xác minh ở những checkpoint.
3. **Coverage success:** các ca endpoint + method + role + data đã thực thi và có bằng chứng.
4. **Security result:** ca đạt/không đạt chính sách hoặc finding đã được triage.

Một job có exit code 0 nhưng không qua bước authentication **không được đánh dấu authenticated scan PASS**. Các ca chưa thực hiện phải ở trạng thái BLOCKED_AUTH/NOT_RUN và dẫn tới quyết định gate theo chính sách đã thống nhất.

### 13.2. Cách chọn recovery policy

| Loại lỗi | Recovery tự động | Lưu ý |
|---|---|---|
| Access token sắp hết hạn theo metadata đáng tin | Refresh một lần có khóa per-user | Kiểm tra lại danh tính/scope/tenant |
| Session cookie bị logout | Re-login theo luồng test được phép | Đừng lặp vô hạn hoặc vượt MFA/cơ chế bảo vệ |
| Refresh trả invalid_grant | Không lặp refresh token cũ | Re-login nếu được phép, không thì BLOCKED |
| Token endpoint 429 | Backoff theo policy, tôn trọng Retry-After | Không tạo bão request |
| API trả 403 vì quyền | Không đổi role chỉ để qua lỗi | Đánh giá theo kỳ vọng testcase |
| Request POST timeout sau khi gửi | Không tự retry | Cần xác nhận tác động/idempotency trước |
| SSO chuyển sang host ngoài allowlist scan | Ngừng quét ngoài phạm vi | Chỉ dùng luồng auth được phê duyệt riêng |

### 13.3. Ghi nhận khoảng không chắc chắn

Nếu checkpoint lúc 10:05 còn hợp lệ, nhưng đến 10:25 đã mất phiên, không thể tự động kết luận request lúc 10:18 còn đăng nhập. Có thể dùng log/request-level evidence để xác định tình trạng chính xác; nếu thiếu dữ liệu, đánh dấu **INCONCLUSIVE** cho khoảng không chắc chắn và chỉ chạy lại các ca an toàn với phiên được xác minh.

Vì vậy một lịch checkpoint ngắn hơn, ghi chú thời điểm request và phân biệt dữ liệu từ gateway/login giúp nâng độ tin cậy của kết quả hơn là chỉ tăng tổng số request.

## 14. Bài thực hành: xử lý token trong lần quét 75 phút

**Bối cảnh:** Một API staging có ba vai trò test: MEMBER_A, MEMBER_B và ADMIN_T1. API sử dụng bearer access token có thời gian sống 15 phút và refresh token rotation. Nhóm được phép kiểm tra GET các đơn giả và POST tạo đơn giả qua integration test riêng. Identity provider chỉ cho phép request login/refresh được phê duyệt, không cho phép active scan IdP.

### Nhiệm vụ A — Thiết kế vòng đời

Vẽ luồng từ login, verify /api/me, quét theo từng role, refresh sớm, kiểm tra lại danh tính, và dừng khi refresh thất bại. Cho biết vì sao một worker riêng nên điều phối refresh cho mỗi role khi có nhiều request song song.

### Nhiệm vụ B — Phân tích trace

~~~text
08:00 MEMBER_A login OK; token A expires after 15 minutes
08:01 GET /api/me -> 200 userId=member-a
08:14 GET /api/orders/ORD-A -> 200 JSON
08:16 GET /api/orders/ORD-B -> 302 /login
08:16 GET /login -> 200 text/html
08:18 GET /api/me -> 401
08:30 ZAP finished: 0 alerts
~~~

**Câu hỏi:** Có được báo các request sau 08:16 là kiểm thử có xác thực không? GET ORD-B với status ban đầu 302 chứng minh điều gì? Cần làm gì trước khi đánh giá BOLA/IDOR của ORD-B?

### Nhiệm vụ C — Refresh bị chạy đồng thời

Hai worker thấy token A sắp hết hạn và cùng gửi refresh với refresh token R1. Worker 1 nhận access token B + refresh token R2; worker 2 nhận lỗi invalid_grant. Nêu nguyên nhân có thể và cách sửa cơ chế quản lý token. Có nên retry R1 thêm nhiều lần không?

### Nhiệm vụ D — Phân biệt các mã phản hồi

Một request POST của MEMBER_A trả 403, nhưng GET /api/me vẫn trả đúng userId. Hãy liệt kê ít nhất ba khả năng ngoài “token hết hạn” và cách kiểm tra bằng bằng chứng an toàn. Giải thích vì sao không nên refresh vô hạn hoặc tắt CSRF.

### Nhiệm vụ E — Đo coverage

Ma trận có 50 ca. 30 ca PASS, 4 ca FAIL, 10 ca BLOCKED_AUTH và 6 ca NOT_RUN. Tính tỷ lệ ca có bằng chứng hợp lệ, nêu vì sao 0 alert từ scanner không đại diện cho kết quả của 16 ca chưa thực hiện.

### Gợi ý đáp án

1. **A:** Tách session per-user, một luồng refresh, thay token atomically, kiểm tra /api/me sau refresh, chỉ dùng kết quả khi đúng user/role/tenant; dừng/blocked khi không phục hồi.
2. **B:** Không được tính là authenticated khi đã thấy 302 /login và /api/me 401, trừ khi có bằng chứng phiên được phục hồi. Cần dùng token hợp lệ của đúng role, dữ liệu sở hữu giả và đối chiếu response thật trước khi kiểm thử phân quyền.
3. **C:** Rotation có thể vô hiệu R1 sau refresh đầu; refresh song song gây lỗi và có thể kích hoạt reuse detection. Cần single-flight/lock theo role và dùng R2 cho lần sau; không lặp R1.
4. **D:** Có thể thiếu quyền chức năng, CSRF token sai, WAF/policy chặn, sai scope hoặc tenant. Dùng endpoint định danh, log, cấu hình và test được phép để xác minh; đừng bỏ qua phòng vệ thật.
5. **E:** Ca có bằng chứng hợp lệ = 30 + 4 = 34; tỷ lệ **34/50 = 68%**. Có 16 ca chưa đủ điều kiện đánh giá; chúng không phải PASS và phải được xử lý.

**Tiêu chí hoàn thành:** Bài làm có sơ đồ trạng thái, chính sách refresh/re-login có giới hạn, kiểm tra đúng role trước/sau refresh, xử lý riêng 401/403/302/429, phân loại request bị ảnh hưởng và báo cáo coverage chính xác.

## 15. Checklist trước khi chốt báo cáo DAST dài

- [ ] Host ứng dụng và host authentication được phê duyệt đúng mục đích; không quét IdP ngoài phạm vi.
- [ ] Có account test riêng cho từng role/tenant; không dùng token production.
- [ ] Phân biệt access token, refresh token, ID token, session cookie và CSRF token.
- [ ] Ghi nhận thời hạn, cơ chế rotation/revocation và phương án refresh/re-login hợp lệ.
- [ ] Không refresh đồng thời với cùng refresh token; không retry invalid_grant vô hạn.
- [ ] Có checkpoint identity, role, tenant và scope trước, sau refresh và giữa các phase quét.
- [ ] Logged-out indicator không chỉ dựa trên một status 200 hoặc một chuỗi chung.
- [ ] Phân biệt 401/403/302/429 và response login/gateway với response của API mục tiêu.
- [ ] Không tự động phát lại POST/PATCH/DELETE có tác dụng phụ sau lỗi mạng/session.
- [ ] ZAP session management và user context được kiểm chứng bằng request/response thực.
- [ ] Khi mất phiên, ca bị ảnh hưởng được đánh dấu BLOCKED_AUTH/INCONCLUSIVE, không âm thầm thành PASS.
- [ ] Có số liệu coverage theo endpoint, method, role, object và bản triển khai.
- [ ] Tách tool execution, authentication success, coverage và kết quả bảo mật.
- [ ] Che token/cookie/secret và bảo vệ log, HAR, artifact CI.
- [ ] Finding được đối chiếu với mã/config và trạng thái phiên tại thời điểm quan sát.

## Tổng kết

Một lượt DAST dài chỉ đáng tin khi scanner **duy trì hoặc khôi phục được đúng danh tính** trong suốt các request cần xác thực. Access token, refresh token và session cookie có cơ chế vòng đời khác nhau; refresh token rotation đòi hỏi xử lý cập nhật atomically và tránh gọi song song bằng token cũ. Khi gặp 401, 403, 302 hoặc phản hồi bất thường, phải phân loại nguyên nhân, xác minh phiên bằng bằng chứng danh tính và không tự động đếm các request đã mất phiên là kiểm thử thành công. OWASP ZAP cung cấp quan sát runtime; Semgrep/CodeQL và review mã giúp điều tra logic token, session và phân quyền. Trong CI/CD, giá trị của kết quả nằm ở **bằng chứng theo role, thời điểm, revision và mức bao phủ**, không chỉ việc job chạy xong hay báo 0 alert.
