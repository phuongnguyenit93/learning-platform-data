# Login CSRF và session fixation

Đăng nhập qua OAuth 2.0 hoặc OpenID Connect có thể bị tấn công ngay cả khi Authorization Server xác thực người dùng đúng và token được ký hợp lệ. Hai rủi ro cần phân biệt là **login CSRF** và **session fixation**. Login CSRF khiến trình duyệt nạn nhân hoàn tất một giao dịch đăng nhập do kẻ tấn công khởi tạo, có thể làm nạn nhân bị đăng nhập vào tài khoản của kẻ tấn công. Session fixation khiến ứng dụng tiếp tục dùng một session identifier mà kẻ tấn công đã biết sau khi nạn nhân đăng nhập, từ đó kẻ tấn công có thể chiếm phiên đã được xác thực.

OAuth/OIDC client phải ràng buộc authorization response với đúng giao dịch do chính trình duyệt/phiên đó khởi tạo. Ứng dụng cũng phải thay session identifier khi trạng thái xác thực hoặc mức đặc quyền thay đổi. `state`, PKCE và OIDC `nonce` bảo vệ các phần khác nhau của luồng; cookie an toàn, session rotation và vô hiệu hóa session cũ bảo vệ vòng đời phiên. Không cơ chế đơn lẻ nào thay thế toàn bộ các kiểm soát còn lại.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho web, mobile và dịch vụ. Nội dung là kiến thức bảo mật giao thức và kiến trúc tổng quát; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## 1. Phân biệt hai mối đe dọa

| Thuộc tính | Login CSRF | Session fixation |
|---|---|---|
| Điểm yếu chính | Ứng dụng không chứng minh authorization response thuộc giao dịch đăng nhập mà trình duyệt hiện tại đã khởi tạo. | Ứng dụng giữ nguyên session ID đã tồn tại trước khi xác thực hoặc nâng quyền. |
| Mục tiêu của kẻ tấn công | Làm nạn nhân đăng nhập vào tài khoản do kẻ tấn công kiểm soát, hoặc gắn sai danh tính vào phiên nạn nhân. | Biết hoặc kiểm soát trước session ID, rồi dùng lại ID đó sau khi nạn nhân đăng nhập. |
| Ranh giới bị phá vỡ | Liên kết giữa browser, authorization transaction và danh tính được trả về. | Liên kết giữa session identifier và trạng thái xác thực/đặc quyền. |
| Kiểm soát cốt lõi | `state` ngẫu nhiên, ràng buộc với phiên khởi tạo; PKCE; OIDC `nonce`; kiểm tra issuer và callback. | Tạo session ID mới sau login/step-up, vô hiệu hóa ID cũ, bảo vệ cookie và session store. |
| Kiểm soát bổ sung | Chặn unsolicited callback, kiểm tra redirect URI, one-time transaction, không để lộ code. | Chống session adoption, không truyền session ID trong URL, timeout và logout đúng cách. |

Login CSRF không giống CSRF thông thường trên một phiên đã đăng nhập. Trong login CSRF, nạn nhân có thể chưa có phiên xác thực; chính callback đăng nhập bị gắn vào sai trình duyệt. Session fixation lại nhắm vào session identifier được giữ qua thời điểm đăng nhập hoặc thay đổi đặc quyền.

## 2. Login CSRF trong OAuth/OIDC là gì?

Login CSRF xảy ra khi relying party (RP/OIDC client) chấp nhận một authorization response mà không xác minh nó thuộc giao dịch do chính browser hiện tại khởi tạo. Một tình huống điển hình:

1. Kẻ tấn công mở ứng dụng RP và bắt đầu đăng nhập bằng tài khoản của chính họ.
2. Authorization Server xác thực kẻ tấn công và tạo authorization response cho giao dịch đó.
3. Kẻ tấn công khiến trình duyệt nạn nhân mở callback của RP mang authorization response thuộc giao dịch của kẻ tấn công.
4. Nếu RP không ràng buộc callback với giao dịch đã lưu trong browser/session nạn nhân, RP có thể hoàn tất đăng nhập vào tài khoản của kẻ tấn công trong trình duyệt nạn nhân.
5. Nạn nhân tưởng mình đang dùng tài khoản riêng và có thể nhập dữ liệu, tải tài liệu hoặc liên kết thông tin nhạy cảm vào tài khoản do kẻ tấn công kiểm soát.

Kết quả là danh tính ở RP không khớp với ý định của người dùng. Đây là vấn đề liên kết giao dịch và phiên, dù authorization code hoặc ID token có thể hoàn toàn hợp lệ theo chữ ký và thời hạn.

```mermaid
sequenceDiagram
    actor A as Kẻ tấn công
    actor V as Nạn nhân
    participant RP as Ứng dụng RP
    participant AS as Authorization Server
    A->>RP: Bắt đầu login trên browser của A
    RP-->>A: Authorization request
    A->>AS: Đăng nhập bằng tài khoản của A
    AS-->>A: Authorization response thuộc giao dịch của A
    A-->>V: Dẫn dụ mở callback/response của A
    V->>RP: Browser nạn nhân gửi response không thuộc transaction của V
    Note over RP: Nếu không ràng buộc state/PKCE với browser V,
    Note over RP: RP có thể tạo phiên cho tài khoản A trong browser V
```

Ứng dụng không được coi “callback có code” là bằng chứng đủ để tạo phiên. Code phải khớp với một transaction do RP đã tạo, gắn với đúng browser/session và còn hiệu lực.

## 3. Tác động của login CSRF

Login CSRF thường không khiến kẻ tấn công đăng nhập vào tài khoản nạn nhân. Ngược lại, nạn nhân có thể bị đăng nhập vào tài khoản của kẻ tấn công. Điều này có thể dẫn đến:

- Nạn nhân nhập thông tin cá nhân hoặc dữ liệu nghiệp vụ vào tài khoản của kẻ tấn công.
- Nạn nhân tải tài liệu, hình ảnh hoặc dữ liệu riêng tư lên không gian do kẻ tấn công kiểm soát.
- Nạn nhân liên kết tài khoản bên thứ ba, phương thức thanh toán hoặc thiết bị vào tài khoản sai.
- Nạn nhân thực hiện thao tác tưởng là trên tài khoản của mình nhưng thực tế làm thay đổi tài khoản của kẻ tấn công.
- Dữ liệu do nạn nhân tạo ra có thể được kẻ tấn công đọc lại sau đó.

Rủi ro đặc biệt đáng chú ý với ứng dụng có luồng “connect account”, liên kết danh tính, đăng nhập một lần, onboarding hoặc tự động tạo tài khoản sau callback. Không được xem việc người dùng đã nhìn thấy trang đăng nhập của Authorization Server là bằng chứng RP đã liên kết đúng browser với response.

## 4. `state`: ràng buộc callback với giao dịch khởi tạo

OAuth `state` là giá trị do client tạo và gửi trong authorization request. Khi Authorization Server trả response, client kiểm tra giá trị `state` có khớp với transaction đang chờ hay không.

Để bảo vệ login CSRF, `state` cần:

- Được tạo bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), đủ khó đoán.
- Được gắn với browser/session đã khởi tạo giao dịch, không chỉ lưu ở một kho dùng chung cho mọi người dùng.
- Có thời hạn ngắn và chỉ được chấp nhận một lần.
- Được so sánh chính xác với giá trị đã lưu; không chấp nhận thiếu, rỗng hoặc giá trị không khớp.
- Được tiêu thụ/đánh dấu hoàn tất khi callback hợp lệ để ngăn replay.
- Không chứa thông tin nhạy cảm hoặc dữ liệu có thể bị lợi dụng nếu lộ trong URL/log.

Ví dụ logic phía RP:

```text
onLoginStart(browserSession):
    state = secureRandom()
    transaction = {
        stateHash: hash(state),
        browserSessionId: browserSession.id,
        createdAt: now,
        status: PENDING
    }
    store(transaction)
    redirectToAuthorizationServer(state)

onCallback(browserSession, response):
    transaction = findPendingTransaction(hash(response.state))
    if transaction is missing:
        rejectCallback()
    if transaction.browserSessionId != browserSession.id:
        rejectCallback()
    if transaction.expired or transaction.status != PENDING:
        rejectCallback()
    consumeTransactionAtomically(transaction)
    continueWithCodeExchange(response.code)
```

Đây là pseudocode minh họa. Trong thực tế, cần bảo vệ transaction store, xử lý nhiều tab/giao dịch song song và tiêu thụ transaction theo cách nguyên tử. Không chỉ kiểm tra rằng `state` có tồn tại; phải kiểm tra nó khớp với giá trị đã tạo và gắn đúng phiên.

## 5. PKCE ràng buộc authorization code với client transaction

PKCE (RFC 7636) bổ sung `code_verifier` và `code_challenge` vào Authorization Code Flow. Client tạo verifier bí mật cho giao dịch, gửi challenge trong authorization request, rồi gửi verifier khi đổi code tại token endpoint. Authorization Server chỉ chấp nhận code nếu verifier khớp challenge.

PKCE giúp chống authorization code interception và là một lớp bảo vệ quan trọng cho public client. Khi response/code của giao dịch do kẻ tấn công khởi tạo bị đưa sang browser nạn nhân, RP/browser nạn nhân không có verifier tương ứng để đổi code thành token.

Quy tắc triển khai:

- Dùng `code_challenge_method=S256`; không dùng `plain` cho triển khai mới.
- Tạo verifier riêng cho mỗi authorization transaction.
- Lưu verifier gắn với đúng state, issuer, redirect URI và browser/session.
- Không tái sử dụng verifier giữa người dùng, tab hoặc giao dịch.
- Xóa verifier sau khi giao dịch hoàn tất hoặc hết hạn.
- Không gửi verifier trong authorization request hoặc URL; chỉ gửi tại token request.

PKCE không thay thế `state`. `state` giúp client đối chiếu callback với transaction browser đã khởi tạo; PKCE bảo vệ việc đổi authorization code. Cần dùng cả hai theo thiết kế OAuth/OIDC phù hợp.

## 6. OIDC `nonce`: liên kết ID token với authentication request

Trong OpenID Connect, client có thể gửi `nonce` trong authentication request. OP đưa giá trị này vào ID token; client kiểm tra nó khớp với nonce của giao dịch đã lưu. Nonce giúp chống việc sử dụng lại ID token hoặc gắn ID token từ giao dịch khác vào phiên hiện tại.

Phân biệt rõ ba giá trị:

| Giá trị | Mục tiêu | Nơi kiểm tra |
|---|---|---|
| OAuth `state` | Liên kết authorization response với transaction do browser/client khởi tạo; chống login CSRF và response injection. | Callback handler của OAuth client/RP. |
| PKCE `code_verifier` | Chứng minh bên đổi authorization code sở hữu verifier tương ứng với challenge. | Token endpoint của Authorization Server. |
| OIDC `nonce` | Liên kết ID token với authentication request cụ thể; giảm replay/mix-up ID token. | OIDC client khi xác minh ID token. |

Nonce không thay thế state vì nonce nằm trong ID token và chỉ có sau bước token response; state bảo vệ callback correlation sớm hơn. State cũng không thay PKCE vì state không chứng minh người đổi code sở hữu verifier. Ba cơ chế bổ sung cho nhau.

## 7. Kiểm tra issuer và redirect/callback

Trong hệ thống có nhiều Authorization Server, callback phải được gắn với issuer mà client đã chọn trước khi điều hướng browser.

Client cần:

- Lưu issuer mong đợi trong transaction server-side.
- Kiểm tra `iss` trong authorization response nếu provider hỗ trợ RFC 9207 và profile yêu cầu.
- Nếu dùng JARM, xác minh JWT response và issuer/audience theo JARM profile.
- Chỉ đổi code tại token endpoint thuộc đúng issuer đã chọn.
- So khớp redirect URI chính xác với URI đã đăng ký; không dùng wildcard hoặc redirect URI do request tự quyết định.
- Từ chối callback thiếu state, sai issuer, sai transaction hoặc có response parameters mâu thuẫn.

Không dùng một callback chung rồi chọn token endpoint theo dữ liệu do browser gửi mà chưa xác minh. Authorization Server mix-up có thể làm client gửi code hoặc credential đến sai endpoint.

## 8. Chặn unsolicited callback và xử lý callback đúng một lần

Một callback OAuth/OIDC chỉ được chấp nhận khi có transaction tương ứng đang chờ. RP nên:

1. Tạo transaction trước khi redirect browser.
2. Lưu state, PKCE verifier, nonce (nếu OIDC), issuer, redirect URI, thời điểm tạo và session binding.
3. Dùng transaction ID ngẫu nhiên nội bộ; không để client tự đặt transaction record.
4. Khi callback đến, kiểm tra cookie/session của browser và state.
5. Kiểm tra transaction chưa hết hạn, chưa bị tiêu thụ và thuộc đúng issuer/client.
6. Tiêu thụ transaction nguyên tử trước khi xử lý tiếp, tránh callback đồng thời dùng cùng transaction.
7. Nếu code exchange thất bại, không mở lại transaction đã tiêu thụ để thử response khác; khởi tạo giao dịch mới theo policy.

Nếu RP nhận callback không có transaction đang chờ, phải từ chối hoặc đưa người dùng về luồng đăng nhập mới. Không tự động tạo session chỉ dựa trên code/ID token vừa nhận.

## 9. Session fixation là gì?

Session fixation xảy ra khi ứng dụng chấp nhận một session identifier đã tồn tại trước khi đăng nhập và tiếp tục dùng chính identifier đó sau khi người dùng xác thực. Nếu kẻ tấn công biết hoặc đã kiểm soát identifier này, họ có thể sử dụng nó sau khi trạng thái phiên được nâng lên thành đã đăng nhập.

Một mô hình khái niệm:

1. Ứng dụng tạo session chưa xác thực với ID `S-OLD`.
2. Kẻ tấn công biết hoặc khiến nạn nhân sử dụng `S-OLD` qua một đường session adoption/injection.
3. Nạn nhân đăng nhập thành công.
4. Ứng dụng giữ nguyên `S-OLD` và gắn trạng thái authenticated/user identity vào session đó.
5. Kẻ tấn công dùng `S-OLD` nếu còn hiệu lực và có thể truy cập phiên đã xác thực.

```mermaid
sequenceDiagram
    actor A as Kẻ tấn công
    actor V as Nạn nhân
    participant RP as Ứng dụng
    A->>RP: Nhận/biết một session ID trước xác thực
    A-->>V: Khiến browser sử dụng session ID đó
    V->>RP: Đăng nhập thành công
    Note over RP: Thiết kế yếu giữ nguyên session ID cũ
    RP-->>V: Phiên authenticated vẫn dùng ID cũ
    A->>RP: Dùng lại session ID đã biết
    RP-->>A: Có nguy cơ truy cập phiên nạn nhân
```

Kẻ tấn công không nhất thiết phải biết mật khẩu hoặc đánh cắp token OAuth. Lỗi nằm ở việc ứng dụng nâng quyền một session identifier mà kẻ tấn công đã biết.

## 10. Các đường dẫn dẫn đến session fixation

Session fixation có thể xuất hiện khi ứng dụng:

- Cho phép session ID được chọn từ URL hoặc tham số request.
- Chấp nhận session identifier do client tự đặt mà không tạo lại sau đăng nhập.
- Dùng session ID qua query string, fragment hoặc URL chia sẻ.
- Giữ nguyên session cookie khi người dùng đăng nhập, đổi tài khoản hoặc nâng quyền.
- Có cơ chế session adoption không kiểm soát, ví dụ gắn một session chưa xác thực vào danh tính sau callback.
- Dùng session ID dễ đoán hoặc entropy thấp.
- Không vô hiệu hóa session cũ sau khi tạo session mới.
- Chia sẻ session store giữa môi trường hoặc tenant không đúng ranh giới.

Không được coi `SameSite`, `HttpOnly` hoặc HTTPS là biện pháp thay thế session rotation. Các thuộc tính cookie giảm một số rủi ro truyền tải/truy cập từ script, nhưng không tự làm mới session identifier sau đăng nhập.

## 11. Session rotation sau login và thay đổi đặc quyền

Biện pháp cốt lõi chống session fixation là phát hành session ID mới sau khi xác thực thành công hoặc khi phiên được nâng lên mức đặc quyền cao hơn.

Quy trình:

1. Xác thực người dùng thành công.
2. Tạo session ID mới bằng CSPRNG với entropy đủ lớn.
3. Chuyển các thuộc tính phiên được phép sang session mới; không sao chép dữ liệu không tin cậy hoặc trạng thái pre-auth không cần thiết.
4. Gắn danh tính đã xác minh và authentication context vào session mới.
5. Vô hiệu hóa session ID cũ ngay lập tức ở server-side store.
6. Gửi cookie mới cho browser với thuộc tính bảo mật phù hợp.
7. Xóa hoặc rotate CSRF token và các secret gắn với session cũ.
8. Bảo đảm request tiếp theo chỉ chấp nhận session ID mới.

Session rotation cũng nên xem xét khi:

- Người dùng đổi tài khoản.
- Người dùng hoàn tất step-up/MFA hoặc nâng quyền quản trị.
- Phiên chuyển từ anonymous sang authenticated.
- Người dùng thay đổi credential hoặc recovery factor theo policy.
- Có dấu hiệu session compromise hoặc cần rebind thiết bị.

Việc xoay ID phải đi cùng vô hiệu hóa ID cũ. Chỉ phát cookie mới mà session cũ vẫn hợp lệ không loại bỏ rủi ro fixation.

## 12. Cookie phiên an toàn

Cookie chứa session ID nên được cấu hình phù hợp:

```http
Set-Cookie: __Host-rp_session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Các thuộc tính:

- `Secure`: browser chỉ gửi cookie qua HTTPS.
- `HttpOnly`: JavaScript không đọc trực tiếp cookie.
- `SameSite=Lax` hoặc `Strict`: giảm một số request cross-site tự động gửi cookie; phải kiểm thử với callback flow thực tế.
- `Path=/`: cần thiết cho prefix `__Host-`.
- Không đặt `Domain` khi dùng `__Host-`, để cookie chỉ thuộc host đã phát hành.
- Giá trị cookie là opaque random ID, không chứa user ID, access token hoặc refresh token.

`SameSite=Strict` có thể khiến cookie phiên không được gửi trong một số luồng quay lại từ Authorization Server. `SameSite=Lax` thường tương thích hơn với top-level GET callback, nhưng callback dùng `response_mode=form_post` có thể cần thiết kế cookie/CSRF riêng vì đây là cross-site POST. Không thay đổi SameSite tùy tiện để “sửa login”; cần hiểu response mode và kiểm thử browser mục tiêu. Nếu cần `SameSite=None`, phải có `Secure` và biện pháp CSRF bổ sung.

## 13. Session ID không được xuất hiện trong URL

Không truyền session ID trong:

- Query string hoặc path parameter.
- URL fragment.
- Link chia sẻ, email hoặc bookmark.
- Referer header hoặc analytics event.
- Log truy cập, trace và error message.

URL có thể bị lưu trong browser history, proxy log, analytics, screenshot và header Referer. Cookie là cơ chế phù hợp hơn cho browser session nếu được cấu hình an toàn. Khi session ID bị lộ, rotation/revocation phải có thể vô hiệu hóa ID cũ.

## 14. Session lifecycle và logout

Một phiên đã xác thực cần có vòng đời rõ ràng:

- **Idle timeout:** hết hạn khi không có hoạt động trong khoảng thời gian quy định.
- **Absolute timeout:** giới hạn tổng thời gian phiên tồn tại, kể cả khi có hoạt động liên tục.
- **Reauthentication/step-up:** yêu cầu xác thực lại cho hành động rủi ro hoặc sau thời gian nhất định.
- **Logout:** vô hiệu hóa session ở server-side store và xóa cookie phía browser.
- **Account disable/revoke:** vô hiệu hóa các phiên liên quan theo policy khi tài khoản bị khóa hoặc sự cố xảy ra.

Xóa cookie ở browser nhưng giữ session hợp lệ phía server không đủ. Ngược lại, xóa server-side session nhưng không xóa cookie cũng nên được xử lý bằng cách cookie cũ không còn tham chiếu đến session hợp lệ. Logout cần idempotent và có audit event an toàn.

## 15. Ràng buộc transaction OAuth với browser session

RP nên lưu một bản ghi transaction cho mỗi lần login:

| Trường | Mục đích |
|---|---|
| `state_hash` | Tìm transaction từ state callback mà không phải lưu state thô nếu thiết kế dùng hash. |
| `pre_auth_session_id` hoặc session binding | Ràng buộc transaction với browser đã bắt đầu login. |
| `code_verifier` | Hoàn tất PKCE tại token endpoint. |
| `nonce` | Kiểm tra ID token của đúng authentication request. |
| `issuer` | Gắn response với Authorization Server đã chọn. |
| `redirect_uri` | Đảm bảo code được đổi theo callback URI đã đăng ký. |
| `created_at`/`expires_at` | Giới hạn tuổi thọ transaction. |
| `status` | Đảm bảo transaction chỉ được xử lý một lần. |

Khi callback hợp lệ, RP tiêu thụ transaction và tạo session authenticated mới với session ID đã rotate. Không biến pre-auth session ID thành authenticated session ID.

## 16. Luồng login an toàn tổng quát

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant RP as OAuth/OIDC client
    participant AS as Authorization Server
    U->>B: Mở ứng dụng
    B->>RP: Request chưa xác thực
    RP->>RP: Tạo pre-auth session và transaction
    RP->>RP: Tạo state, PKCE verifier/challenge, nonce
    RP-->>B: Redirect authorization request
    B->>AS: Authorization request
    AS->>U: Xác thực và consent
    AS-->>B: Callback với code + state (+ iss)
    B->>RP: Callback kèm cookie/session browser
    RP->>RP: Kiểm tra state, session binding, issuer, expiry, one-time
    RP->>AS: Token request với code + PKCE verifier
    AS->>AS: Xác minh PKCE và cấp token
    AS-->>RP: Token response
    RP->>RP: Xác minh ID token, nonce, iss, aud, exp
    RP->>RP: Rotate session ID, invalidate session cũ
    RP-->>B: Set-Cookie session ID mới
```

Điểm quan trọng là callback chỉ được chấp nhận nếu transaction gắn với browser hiện tại. Sau khi xác minh danh tính, RP tạo session mới. Không giữ nguyên pre-auth session ID và không lấy session ID từ URL.

## 17. Pseudocode xử lý callback và session rotation

```text
handleOidcCallback(request):
    browserSession = loadPreAuthSessionFromSecureCookie(request)
    if browserSession is missing:
        reject()

    tx = loadTransactionByState(request.query.state)
    if tx is missing or tx.status != PENDING:
        reject()
    if tx.browserSessionId != browserSession.id:
        reject()
    if tx.expired:
        reject()
    if responseIssuer(request) != tx.expectedIssuer:
        reject()

    consumeTransactionAtomically(tx)
    tokens = exchangeCodeAtExpectedIssuer(
        code = request.query.code,
        codeVerifier = tx.codeVerifier,
        redirectUri = tx.redirectUri
    )

    idToken = validateIdToken(tokens.idToken)
    if idToken.nonce != tx.nonce:
        reject()

    newSessionId = generateSecureSessionId()
    createAuthenticatedSession(newSessionId, idToken.subject)
    invalidateSession(browserSession.id)
    clearPreAuthSecrets(tx)
    setSecureSessionCookie(newSessionId)
    return success
```

Đây là pseudocode khái niệm; callback có thể dùng query hoặc form_post tùy response mode. Cần kiểm tra lỗi OAuth, JARM nếu sử dụng, token response, audience, issuer và các claim OIDC bắt buộc. Không thực hiện session rotation trước khi biết danh tính được xác minh; cũng không giữ session cũ sau khi phiên mới đã được tạo.

## 18. Các lỗi triển khai thường gặp

- **Không dùng `state`:** RP không có correlation đáng tin cậy giữa callback và login transaction.
- **Chỉ kiểm tra state có tồn tại:** giá trị cố định hoặc không ràng buộc với browser không ngăn login CSRF.
- **Dùng chung state cho mọi người dùng:** response có thể bị chuyển giữa các browser/session.
- **Dùng nonce thay state:** nonce bảo vệ ID token, không thay thế callback correlation.
- **Bỏ PKCE vì client là confidential:** PKCE vẫn là lớp bảo vệ code exchange quan trọng; áp dụng theo profile hiện hành.
- **Chấp nhận callback không có transaction:** tạo điều kiện unsolicited login response.
- **Không kiểm tra issuer khi hỗ trợ nhiều AS:** có nguy cơ mix-up và đổi code sai token endpoint.
- **Giữ nguyên session ID sau login:** tạo nguy cơ session fixation.
- **Chỉ phát cookie mới nhưng không vô hiệu hóa ID cũ:** session cũ vẫn có thể bị dùng.
- **Đưa session ID vào URL:** lộ qua history, log và Referer.
- **Cho rằng SameSite thay state/CSRF protection:** SameSite chỉ là một lớp giảm thiểu và có thể ảnh hưởng callback.
- **Không rotate session sau step-up hoặc đổi tài khoản:** session identifier cũ tiếp tục được dùng qua thay đổi đặc quyền.
- **Không tiêu thụ transaction một lần:** callback có thể bị replay hoặc xử lý đồng thời.

## 19. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Login callback có state đúng, transaction còn hạn và browser binding khớp | Tiếp tục code exchange. |
| Callback thiếu state | Từ chối; không tạo phiên. |
| State không khớp transaction | Từ chối; không tạo phiên. |
| State được tạo trong browser A nhưng callback mở ở browser B | Từ chối do session binding không khớp. |
| Callback được gửi lại lần hai | Từ chối vì transaction đã được tiêu thụ. |
| Callback không có transaction đang chờ | Từ chối unsolicited response. |
| Authorization code của giao dịch khác được đưa vào browser hiện tại | PKCE/state/session binding ngăn hoàn tất giao dịch. |
| ID token có nonce không khớp | Từ chối xác thực OIDC. |
| Issuer response khác issuer đã chọn | Từ chối; không gửi code đến token endpoint sai. |
| Redirect URI không khớp registration | Authorization Server/client từ chối theo policy. |
| Pre-auth session ID trước login là `S-OLD` | Sau login browser nhận `S-NEW`; `S-OLD` bị vô hiệu hóa. |
| Thử dùng lại `S-OLD` sau login | Không truy cập được phiên authenticated. |
| Session ID thay đổi sau step-up/nâng quyền | ID cũ bị vô hiệu hóa, ID mới gắn trạng thái mới. |
| Session ID xuất hiện trong URL | Kiểm thử thất bại; không cho phát hành URL có session ID. |
| Cookie thiếu Secure/HttpOnly theo policy | Kiểm thử cấu hình thất bại. |
| Callback `form_post` với SameSite cookie policy | Browser gửi đúng cookie/CSRF context theo thiết kế; callback hợp lệ không bị xử lý như anonymous. |
| Logout | Server-side session bị vô hiệu hóa và cookie được xóa/hết hiệu lực. |
| Hai callback đồng thời cùng transaction | Chỉ một request tiêu thụ transaction và tạo phiên. |

## 20. Checklist triển khai

- [ ] Mỗi authorization transaction có `state` ngẫu nhiên, ngắn hạn, one-time và gắn với browser/session.
- [ ] Dùng PKCE `S256` với verifier riêng cho từng transaction.
- [ ] OIDC dùng nonce riêng và kiểm tra nonce trong ID token đã xác minh.
- [ ] Lưu issuer, redirect URI, state, verifier, nonce và expiry trong transaction server-side phù hợp.
- [ ] Từ chối callback thiếu state, sai state, sai issuer hoặc không có transaction đang chờ.
- [ ] Tiêu thụ transaction nguyên tử để ngăn replay/callback đồng thời.
- [ ] Kiểm tra redirect URI chính xác và dùng token endpoint của issuer đã chọn.
- [ ] Tạo session ID mới sau login, đổi tài khoản và step-up/nâng quyền.
- [ ] Vô hiệu hóa session ID cũ ngay sau khi rotate.
- [ ] Cookie session có Secure, HttpOnly, SameSite phù hợp và không có session ID trong URL.
- [ ] Bảo vệ pre-auth session và transaction store; xóa verifier/nonce/state sau khi hoàn tất.
- [ ] Kiểm thử callback GET và `form_post` với SameSite/cookie policy trên browser mục tiêu.
- [ ] Có idle timeout, absolute timeout, logout và revocation/session invalidation.
- [ ] Không ghi authorization code, state, token hoặc session ID vào log/analytics.

## 21. Ghi nhớ

Login CSRF xảy ra khi RP chấp nhận authorization response không thuộc giao dịch do browser hiện tại khởi tạo; nạn nhân có thể bị đăng nhập vào tài khoản của kẻ tấn công. Ràng buộc `state` ngẫu nhiên với browser session, dùng một lần và thời hạn ngắn; kết hợp PKCE để bảo vệ code exchange, OIDC `nonce` để liên kết ID token với authentication request, và kiểm tra issuer/redirect URI. Session fixation xảy ra khi session ID đã biết trước đăng nhập vẫn được giữ sau khi xác thực. Sau login hoặc thay đổi đặc quyền, tạo session ID mới, chuyển trạng thái cần thiết, vô hiệu hóa ID cũ và phát cookie an toàn. Không truyền session ID trong URL; SameSite là lớp bổ sung chứ không thay state hoặc session rotation. Callback chỉ được chấp nhận khi transaction hợp lệ và gắn đúng browser; mỗi request nhạy cảm tiếp tục được phân quyền độc lập sau khi phiên đã được tạo.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 10.12 Cross-Site Request Forgery.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, CSRF, redirect URI và authorization code protection.
- OpenID Connect Core 1.0 — Authentication Request, `state`, `nonce` và ID Token Validation.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- OWASP Cheat Sheet Series — Session Management, Cross-Site Request Forgery Prevention và Session Fixation.
- OWASP ASVS — Session Management and Authentication Verification Requirements.
