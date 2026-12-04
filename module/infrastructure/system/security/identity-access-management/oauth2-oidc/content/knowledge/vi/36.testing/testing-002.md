# Callback thiếu hoặc sai state, nonce, issuer

## Mục tiêu bài học

Sau bài học, người học có thể thiết kế và chạy kiểm thử cho callback OAuth 2.0/OIDC; phân biệt `state`, OIDC `nonce` và `iss`; phát hiện callback thiếu, sai, hết hạn hoặc bị phát lại; kiểm tra ràng buộc callback với browser session và giao dịch đăng nhập ban đầu; phát hiện lỗi xác định nhầm authorization server trong môi trường nhiều issuer; đồng thời chứng minh rằng callback không hợp lệ không tạo phiên đăng nhập và không làm lộ authorization code hoặc token.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung kiểm thử ở mức giao thức và kiến trúc chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## Callback là ranh giới bảo mật

Trong Authorization Code Flow, client chuyển browser đến authorization endpoint. Sau khi người dùng hoàn tất hoặc từ chối yêu cầu, authorization server chuyển browser về `redirect_uri` đã đăng ký. Callback có thể mang authorization code hoặc OAuth error response cùng các tham số liên quan.

Callback là dữ liệu đến từ user-agent qua một ranh giới mạng. Client phải chứng minh response thuộc đúng giao dịch mà chính client đã khởi tạo, đến từ authorization server dự kiến và được xử lý trong đúng ngữ cảnh OIDC nếu có xác thực người dùng.

Ba giá trị thường bị nhầm lẫn có nhiệm vụ khác nhau:

| Giá trị | Nguồn tạo | Nơi kiểm tra | Mục tiêu bảo vệ |
|---|---|---|---|
| OAuth `state` | OAuth client | Authorization response/callback | Liên kết response với giao dịch do client khởi tạo, giảm CSRF và callback injection. |
| OIDC `nonce` | OIDC client | Claim `nonce` trong ID token | Liên kết ID token với authentication request, giảm replay hoặc injection ID token. |
| Issuer `iss` | Authorization server/OP | Authorization response nếu dùng RFC 9207; claim `iss` trong ID token | Xác nhận đúng authorization server đã xử lý giao dịch và đúng issuer phát hành ID token. |

`state` không thay PKCE; PKCE không thay `state`. OIDC `nonce` không thay `state`. Issuer validation không thay chữ ký hoặc audience validation của ID token. Một triển khai an toàn có thể cần tất cả các kiểm tra này vì chúng bảo vệ các ranh giới khác nhau.

## Mô hình giao dịch cần kiểm thử

Trước khi chuyển browser đến authorization server, client tạo một transaction riêng cho lần đăng nhập. Tùy flow và client type, transaction thường lưu:

- `state` ngẫu nhiên, khó đoán và chỉ dùng cho một giao dịch.
- `nonce` ngẫu nhiên nếu client thực hiện OIDC authentication.
- PKCE `code_verifier` và `code_challenge` cho Authorization Code Flow với PKCE.
- Issuer/authorization server dự kiến và token endpoint tương ứng.
- `client_id`, `redirect_uri`, response mode và loại flow.
- Browser session hoặc transaction binding cần thiết.
- Thời điểm tạo, thời hạn và trạng thái `pending/processing/consumed`.
- Đích điều hướng nội bộ đã được kiểm tra, nếu ứng dụng có lưu trang người dùng muốn quay lại.

Ví dụ transaction phía server:

```json
{
  "state": "random-opaque-state-value",
  "nonce": "random-oidc-nonce-value",
  "code_verifier_ref": "secure-transaction-bound-reference",
  "issuer": "https://identity.example.com/tenant-a",
  "authorization_endpoint": "https://identity.example.com/tenant-a/authorize",
  "token_endpoint": "https://identity.example.com/tenant-a/token",
  "client_id": "employee-web",
  "redirect_uri": "https://portal.example.com/oidc/callback",
  "created_at": "2026-12-04T10:15:00Z",
  "status": "pending"
}
```

Đây là dữ liệu minh họa, không phải cấu trúc chuẩn. Không đưa raw access token, refresh token hoặc client secret vào transaction log. Với ứng dụng web có backend, transaction và PKCE verifier thường được lưu phía server hoặc kho bảo mật phù hợp, liên kết với browser session. Public/native client cần lưu transaction trong vùng phù hợp với nền tảng và dùng external user-agent theo hướng dẫn native app.

## Kiểm thử OAuth `state`

### Hành vi mong đợi

Client tạo `state` có entropy đủ lớn, không thể đoán thực tế, gắn với transaction đang chờ và kiểm tra giá trị callback khớp chính xác với transaction đó. `state` phải có thời hạn và chỉ được chấp nhận một lần. Khi callback không có `state`, có `state` sai, không tìm thấy transaction hoặc transaction đã hết hạn/được dùng, client phải từ chối xử lý.

Kiểm tra `state` cả khi authorization server trả thành công lẫn khi trả OAuth error như `access_denied`. Nếu client đã gửi `state`, error callback cũng phải liên kết với đúng transaction. Không được bỏ qua kiểm tra chỉ vì response mang lỗi.

### Bộ ca kiểm thử

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| ST-01 | Callback hợp lệ có `state` khớp transaction pending | Tiếp tục xử lý theo flow. |
| ST-02 | Callback thiếu `state` trong flow đã gửi state | Từ chối; không đổi code lấy token, không tạo session. |
| ST-03 | `state` rỗng hoặc chỉ có khoảng trắng | Từ chối như state không hợp lệ. |
| ST-04 | `state` bị thay một ký tự | Từ chối; không thử transaction gần giống. |
| ST-05 | `state` ngẫu nhiên không tồn tại | Từ chối và ghi reason code an toàn. |
| ST-06 | `state` thuộc browser session khác | Từ chối; không ghép transaction chỉ bằng state nếu thiếu session binding theo thiết kế. |
| ST-07 | Transaction đã hết TTL | Từ chối; yêu cầu bắt đầu đăng nhập mới. |
| ST-08 | Callback phát lại sau khi transaction đã consume | Từ chối; không tạo session thứ hai. |
| ST-09 | Hai callback đồng thời dùng cùng state | Chỉ một request có thể chuyển transaction sang processing/consumed. |
| ST-10 | Hai tab đăng nhập có hai state khác nhau | Mỗi callback chỉ hoàn tất đúng transaction của tab tương ứng. |
| ST-11 | OAuth error response thiếu hoặc sai state | Không hiển thị kết quả giao dịch như thể thuộc người dùng hiện tại. |
| ST-12 | Callback có nhiều tham số `state` trùng hoặc xung đột | Từ chối theo quy tắc parser rõ ràng; không chọn tùy tiện một giá trị. |
| ST-13 | `state` bị encode/decode khác với giá trị ban đầu | Chỉ chấp nhận nếu quy trình URL/form decoding chuẩn tạo ra đúng giá trị opaque đã lưu; không normalize tùy tiện. |
| ST-14 | Callback đến sau khi người dùng đã hủy transaction | Từ chối và giữ trạng thái đã hủy. |

`state` là opaque value. Không phân tích nội dung state để quyết định user, role, issuer hoặc redirect đích. Nếu cần lưu return path, lưu riêng trong transaction phía server và chỉ cho phép đích nội bộ đã được kiểm tra.

## Ràng buộc `state` với browser session và nhiều tab

Một state đúng về giá trị nhưng được gửi từ browser context khác vẫn có thể là dấu hiệu callback injection. Với web application dùng backend session, transaction nên gắn với session/browser context đã khởi tạo flow. Không chỉ tra state toàn cục rồi hoàn tất đăng nhập mà không kiểm tra ngữ cảnh đã tạo transaction.

Kiểm thử các trường hợp:

- Người dùng mở hai tab và bắt đầu hai giao dịch đăng nhập song song.
- Cookie session không được gửi về callback do cấu hình `SameSite`, `Secure`, domain hoặc response mode.
- Callback `form_post` và callback query mode có hành vi cookie khác nhau trên browser mục tiêu.
- Ứng dụng chạy nhiều instance nhưng transaction store không được chia sẻ nhất quán.
- Session ID thay đổi giữa lúc bắt đầu authorization và callback.
- Người dùng đăng xuất hoặc session hết hạn trong khi authorization đang diễn ra.
- Callback bị gửi đến browser profile khác hoặc thiết bị khác.

Thiết kế không nên dùng một biến `state` toàn cục cho mọi tab. Mỗi transaction phải độc lập. Nếu cookie không có trong callback, không được tắt CSRF/state validation để “sửa lỗi đăng nhập”; cần sửa cấu hình cookie/response mode hoặc transaction storage phù hợp.

## Kiểm thử OIDC `nonce`

### Hành vi mong đợi

Khi gửi OIDC authentication request có `nonce`, client phải giữ nonce gắn với transaction và xác minh claim `nonce` trong ID token nhận được khớp với giá trị đã gửi. Nếu nonce bị thiếu, sai hoặc thuộc một transaction khác, client phải từ chối ID token và không tạo phiên người dùng.

Nonce là một claim trong ID token, không phải tham số callback thay thế state. Client phải xác minh chữ ký và các điều kiện ID token khác theo OIDC trước khi dùng claim để hoàn tất đăng nhập. Kiểm tra nonce không thể bù cho chữ ký sai, issuer sai, audience sai hoặc token hết hạn.

### Bộ ca kiểm thử

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| NO-01 | ID token có nonce đúng transaction | Tiếp tục sau khi mọi kiểm tra ID token khác đều pass. |
| NO-02 | ID token thiếu claim `nonce` dù request đã gửi nonce | Từ chối ID token. |
| NO-03 | Nonce trong ID token khác transaction | Từ chối; không tạo session. |
| NO-04 | Nonce của lần đăng nhập trước được dùng lại | Từ chối do không khớp transaction hiện tại. |
| NO-05 | ID token từ issuer khác nhưng nonce trùng | Từ chối vì issuer/signature context không hợp lệ. |
| NO-06 | ID token có nonce đúng nhưng chữ ký không hợp lệ | Từ chối; nonce đúng không làm token hợp lệ. |
| NO-07 | ID token có nonce đúng nhưng `aud` không chứa client ID | Từ chối. |
| NO-08 | ID token hết hạn hoặc `nbf` chưa đến | Từ chối theo kiểm tra thời gian. |
| NO-09 | Hai giao dịch OIDC đồng thời nhận ID token chéo | Mỗi token chỉ khớp nonce của transaction tương ứng; token chéo bị từ chối. |
| NO-10 | OIDC error callback không có ID token | Kiểm tra state/issuer của response; không đòi nonce claim khi không có ID token. |

Nếu client dùng flow OIDC có ID token được trả ở một vị trí khác, vẫn phải ràng buộc token với authentication request theo profile áp dụng. Không giả định mọi OAuth callback đều phải có nonce: nonce là OIDC parameter, còn state thuộc OAuth client transaction.

## Kiểm thử issuer và ngăn authorization server mix-up

### Hai nơi có thể xuất hiện `iss`

Trong tích hợp OAuth/OIDC có ít nhất hai ngữ cảnh issuer cần phân biệt:

1. **Authorization response issuer parameter:** authorization server có thể trả tham số `iss` trực tiếp trong authorization response theo RFC 9207. Client so sánh giá trị này với issuer đã gắn vào transaction trước khi gửi authorization code đến token endpoint.
2. **ID token issuer claim:** OIDC OP phát hành ID token có claim `iss`. OIDC client phải xác minh claim này khớp chính xác issuer được tin cậy của transaction.

Hai giá trị có liên quan nhưng không nằm cùng một đối tượng. Tham số `iss` trong authorization response giúp client nhận biết authorization server đã tạo response; claim `iss` trong ID token xác định issuer của ID token. Kiểm tra một giá trị không thay thế kiểm tra giá trị còn lại khi cả hai được sử dụng.

### Vì sao multi-issuer cần kiểm thử riêng?

Một client có thể tích hợp nhiều authorization server, ví dụ nhiều tenant hoặc nhiều identity provider. Nếu client không ràng buộc transaction với issuer ban đầu, attacker có thể khai thác authorization server mix-up: response/code từ server này bị xử lý như thể đến từ server khác, dẫn đến gửi code đến token endpoint sai hoặc chấp nhận danh tính sai.

Client nên lưu issuer dự kiến, authorization endpoint, token endpoint và client registration trong transaction ban đầu. Không chọn token endpoint bằng cách đọc một URL tùy ý từ callback hoặc token chưa xác minh.

### Bộ ca kiểm thử issuer

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| IS-01 | Authorization response `iss` khớp issuer của transaction | Tiếp tục nếu các kiểm tra khác pass. |
| IS-02 | Authorization response `iss` khác issuer dự kiến | Từ chối trước khi gửi code đến token endpoint. |
| IS-03 | Response thiếu `iss` trong tích hợp yêu cầu RFC 9207 issuer identification | Từ chối theo policy; không suy đoán issuer. |
| IS-04 | ID token `iss` khác issuer của transaction | Từ chối ID token, không tạo session. |
| IS-05 | ID token `iss` chỉ khác path/tenant hoặc trailing slash | Từ chối nếu không khớp chính xác issuer đã cấu hình. |
| IS-06 | Response đến từ AS-B nhưng transaction được khởi tạo cho AS-A | Từ chối; không gửi code đến token endpoint của AS-A hoặc AS-B tùy tiện. |
| IS-07 | Hai issuer có `kid` giống nhau nhưng public key khác nhau | Chỉ chọn key từ JWKS của issuer trong transaction; không dùng cache key theo `kid` toàn cục. |
| IS-08 | Callback chứa `iss` URL lạ hoặc không thuộc registry | Từ chối; không tự Discovery URL đó. |
| IS-09 | Issuer đúng nhưng ID token có chữ ký sai | Từ chối. |
| IS-10 | Issuer đúng nhưng audience/`azp` không phù hợp | Từ chối theo OIDC validation rules. |

Nếu authorization server không hỗ trợ RFC 9207, kiến trúc multi-issuer cần biện pháp mix-up mitigation phù hợp, chẳng hạn redirect URI riêng cho từng issuer và transaction binding rõ ràng. Không được bỏ issuer binding chỉ vì response không có tham số `iss`; phải dùng biện pháp đã được thiết kế và kiểm thử cho provider đó.

## Quy trình xử lý callback an toàn

Một quy trình khái quát cho web client:

```text
function handleCallback(response, browserSession):
    params = parseStrictly(response)
    requireExactlyOne(params.state)

    tx = transactionStore.find(params.state)
    if tx is missing or tx.expired or tx.status != "pending":
        rejectCallback()

    if not browserSession.matches(tx.browserBinding):
        rejectCallback()

    if responseIssuerIsRequired(tx):
        if params.iss != tx.expectedIssuer:
            rejectCallback()

    atomicallyMarkProcessing(tx)

    if params.error exists:
        recordSafeFailure(params.error)
        consumeTransaction(tx)
        showSafeError()
        return

    requireExactlyOne(params.code)
    tokenResponse = exchangeCode(
        endpoint = tx.tokenEndpoint,
        code = params.code,
        redirectUri = tx.redirectUri,
        codeVerifier = tx.codeVerifier
    )

    validateTokenResponse(tokenResponse, tx)
    if tx.isOidc:
        validateIdTokenSignatureIssuerAudienceTimeAndNonce(tokenResponse.idToken, tx)

    rotateApplicationSessionId()
    createAuthenticatedSession()
    consumeTransaction(tx)
```

Đây là pseudocode mô tả thứ tự kiểm soát, không phải thư viện triển khai. Hệ thống cần xử lý nguyên tử trạng thái transaction để callback đồng thời không tạo hai phiên. Khi token exchange timeout và kết quả không rõ, không tự động phát lại authorization code vô hạn; code thường chỉ dùng một lần. Xử lý retry phải theo trạng thái giao dịch và đặc tính provider.

Issuer response parameter cần được kiểm tra trước khi gửi code đến token endpoint trong mô hình multi-issuer. ID token chỉ được dùng để tạo phiên sau khi xác minh chữ ký, issuer, audience, thời gian, nonce và các quy tắc OIDC khác.

## Kiểm thử parser và response mode

Callback có thể dùng query response mode hoặc `form_post` tùy cấu hình. Parser cần kiểm tra:

- Chỉ chấp nhận HTTP method và content type phù hợp với response mode đã đăng ký.
- Từ chối tham số bắt buộc bị thiếu hoặc xuất hiện nhiều lần với giá trị xung đột.
- Xử lý URL/form decoding đúng một lần; không double-decode state hoặc code.
- Giới hạn kích thước request và độ dài tham số để tránh lạm dụng tài nguyên.
- Không cho tham số lạ ghi đè `issuer`, `redirect_uri`, `client_id` hoặc transaction state.
- Không đưa raw callback URL có code/state vào access log, analytics hoặc referrer.
- Chỉ cho phép callback tại path/host đã cấu hình; không biến callback thành open redirect.

Kiểm thử riêng khi browser không gửi cookie session trong `form_post`, khi reverse proxy thay đổi host/path và khi ứng dụng chạy nhiều instance. Nếu cookie policy không tương thích, sửa thiết kế session/response mode; không bỏ kiểm tra state hoặc browser binding.

## Kiểm thử PKCE và authorization code liên quan callback

State và nonce đúng vẫn không đủ nếu code exchange không được ràng buộc với client transaction. Với Authorization Code Flow có PKCE, cần kiểm thử:

- `code_verifier` được lưu cùng transaction, không lấy từ request callback.
- Token request dùng đúng token endpoint của issuer đã xác minh.
- `redirect_uri` trong token request khớp URI dùng trong authorization request theo quy tắc áp dụng.
- `code_verifier` sai, thiếu hoặc thuộc transaction khác làm token endpoint từ chối code exchange.
- Authorization code không được đổi hai lần.
- Callback sai state/issuer không được kích hoạt token request.
- Code, verifier và token không xuất hiện trong log hoặc error page.

Không coi PKCE là lý do bỏ `state`. PKCE bảo vệ code exchange khỏi một số dạng interception; state liên kết authorization response với browser transaction và là biện pháp chống CSRF trong client flow.

## Kiểm thử session sau callback

Sau khi callback hợp lệ, ứng dụng mới được tạo phiên đăng nhập. Cần kiểm thử:

- Session ID được rotate sau khi xác thực thành công để giảm session fixation.
- Callback không hợp lệ không tạo hoặc nâng cấp session thành authenticated.
- Session mới được gắn đúng subject và issuer đã xác minh.
- Multi-issuer account mapping dùng cặp định danh có namespace issuer, thường là `(iss, sub)`, không tự động ghép tài khoản chỉ bằng email.
- Session cookie có thuộc tính bảo vệ phù hợp như `Secure`, `HttpOnly` và `SameSite` theo kiến trúc.
- Return URL sau đăng nhập chỉ được chuyển đến đích nội bộ đã allowlist.
- Transaction pending được consume hoặc hủy theo kết quả; không để state dùng lại.
- Logout hoặc session expiry trong lúc đăng nhập không làm callback cũ tạo phiên ngoài ý muốn.

## Ma trận kiểm thử tổng hợp

| Nhóm | Positive test | Negative test | Bằng chứng cần quan sát |
|---|---|---|---|
| State | State đúng, pending, đúng browser binding | Thiếu, sai, hết hạn, replay, session khác, duplicate | Callback result, transaction status, không có session mới khi fail. |
| Nonce | ID token nonce khớp request | Thiếu, sai, replay, chéo transaction | ID token validation result, session creation bị chặn. |
| Issuer | Response/ID token đúng issuer đã cấu hình | Sai issuer, thiếu issuer khi bắt buộc, mix-up | Token endpoint không bị gọi sai; ID token không được chấp nhận. |
| PKCE | Verifier đúng transaction | Sai/thiếu verifier, code exchange chéo | Token endpoint error; không có token mới. |
| Parser | Query/form response mode đúng | Duplicate params, encoding lỗi, method/content type sai | Reason code an toàn, request không vượt parser. |
| Session | Tạo phiên mới sau xác minh đầy đủ | Session fixation, callback replay, sai `(iss, sub)` | Session ID rotation, identity mapping đúng. |
| Logging | Correlation ID và reason code | Raw code/state/nonce/token/cookie bị log | Kiểm thử redaction và log sink. |

## Ví dụ test case dạng dữ liệu

Một bộ integration test có thể định nghĩa transaction và response giả lập như sau:

```json
{
  "transaction": {
    "state": "state-A",
    "nonce": "nonce-A",
    "expected_issuer": "https://identity.example.com/tenant-a",
    "browser_binding": "session-reference-A",
    "status": "pending"
  },
  "callback": {
    "code": "test-code-123",
    "state": "state-B",
    "iss": "https://identity.example.com/tenant-a"
  },
  "expect": {
    "accepted": false,
    "token_endpoint_called": false,
    "authenticated_session_created": false
  }
}
```

Trong ví dụ, state không khớp nên callback bị từ chối trước khi đổi code lấy token. Test cần xác nhận không có token request, không lưu token và không tạo phiên authenticated.

Một test issuer mismatch:

```json
{
  "transaction": {
    "state": "state-A",
    "expected_issuer": "https://identity.example.com/tenant-a",
    "status": "pending"
  },
  "callback": {
    "code": "test-code-456",
    "state": "state-A",
    "iss": "https://attacker.example.net"
  },
  "expect": {
    "accepted": false,
    "token_endpoint_called": false,
    "authenticated_session_created": false
  }
}
```

Test nonce mismatch nên dùng chữ ký ID token hợp lệ trong môi trường test, issuer/audience hợp lệ nhưng claim nonce không khớp. Khi đó test chứng minh riêng nonce validation từ chối token, thay vì thất bại sớm do chữ ký sai.

## Tổ chức kiểm thử nhiều lớp

### Unit tests

Kiểm tra parser, transaction lookup, TTL, state comparison, nonce comparison, issuer allowlist và transition state machine. Dùng clock giả lập để kiểm tra hết hạn và clock skew một cách ổn định.

### Integration tests với authorization server giả lập

Dùng test OP/AS để trả callback thành công, error, thiếu state, sai issuer, ID token nonce sai và các tình huống multi-issuer. Ghi nhận request đến token endpoint để chứng minh callback không hợp lệ không làm lộ code.

### Staging tests với provider thật

Kiểm tra Discovery, issuer, redirect URI, response mode, cookie, PKCE và ID token validation trên cấu hình gần production. Dùng tenant, client và tài khoản thử nghiệm riêng; không dùng token production trong fixture.

### Browser/device tests

Kiểm tra nhiều tab, nhiều cửa sổ, browser privacy mode, cookie policy, mobile deep link, external user-agent và callback quay về ứng dụng đúng. Không giả định mọi browser có hành vi cookie giống nhau.

### Security regression tests

Giữ các test state/nonce/issuer mismatch như regression suite. Mỗi lần thay đổi callback handler, proxy, issuer registry, session store hoặc provider configuration đều phải chạy lại.

## Telemetry an toàn khi test và vận hành

Log nên đủ để chẩn đoán mà không chứa credential hoặc giá trị có thể phát lại. Có thể ghi:

- Correlation/request ID.
- Client ID và issuer reference đã cấu hình.
- Callback route và response mode.
- Reason code như `state_missing`, `state_mismatch`, `transaction_expired`, `issuer_mismatch`, `nonce_mismatch`.
- Transaction reference không chứa raw state/nonce.
- Token endpoint có được gọi hay không và kết quả tổng quát.
- Session creation có xảy ra hay không.

Không ghi raw authorization code, `state`, OIDC `nonce`, PKCE verifier, access token, refresh token, ID token, session cookie hoặc toàn bộ callback URL. Giá trị state/nonce có thể bị dùng trong replay/correlation và không cần xuất hiện trong log để biết phép so sánh thành công hay thất bại.

Test redaction bằng cách gửi marker giả có thể nhận diện vào môi trường test, rồi kiểm tra mọi log sink, trace, analytics, reverse proxy và error reporting. Không dùng credential thật để kiểm thử redaction.

## Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Chấp nhận callback khi thiếu state | CSRF hoặc callback injection. | Bắt buộc state khi transaction đã gửi state; fail closed. |
| Chỉ kiểm tra state trong success response | Error callback có thể bị gắn nhầm với transaction khác. | Kiểm tra state cho cả success và OAuth error response. |
| Dùng state toàn cục cho mọi tab | Giao dịch chéo hoặc ghi đè state. | Mỗi authorization request có transaction riêng. |
| Không gắn state với browser context | Callback từ browser khác có thể hoàn tất transaction. | Dùng browser/session binding phù hợp. |
| Dùng OIDC nonce thay state | Không bảo vệ đúng callback transaction/CSRF. | Dùng state và nonce riêng cho mục tiêu riêng. |
| Không kiểm tra nonce trong ID token | ID token replay/injection có thể được chấp nhận. | So khớp nonce với transaction sau khi xác minh token. |
| Chỉ kiểm tra nonce mà bỏ chữ ký/issuer/audience | Token giả hoặc token của client khác có thể được chấp nhận. | Thực hiện đầy đủ OIDC ID token validation. |
| Dùng issuer từ callback để tự chọn token endpoint | Authorization server mix-up hoặc SSRF. | Ràng buộc endpoint với issuer đã lưu trong transaction. |
| Không kiểm tra authorization response `iss` khi policy yêu cầu | Khó phát hiện mix-up trong multi-AS client. | Dùng RFC 9207 hoặc biện pháp mix-up mitigation phù hợp. |
| Cache JWKS chỉ theo `kid` | Hai issuer có thể dùng cùng kid nhưng key khác. | Namespace key cache theo issuer. |
| Tạo session trước khi xác minh ID token | Session có thể được tạo từ response không hợp lệ. | Chỉ tạo authenticated session sau tất cả validation. |
| Log callback URL nguyên vẹn | Lộ code, state hoặc thông tin giao dịch. | Redact query/body và log reason code. |
| Tắt state validation để sửa SameSite issue | Hạ thấp bảo vệ callback. | Sửa cookie/response mode/session binding. |

## Checklist trước khi phát hành callback handler

- Mỗi authorization request có state ngẫu nhiên, riêng và có TTL không?
- Transaction có gắn với issuer, client, redirect URI, PKCE verifier và browser context không?
- Callback thiếu, sai, hết hạn hoặc replay state có bị từ chối không?
- Error response cũng được kiểm tra state không?
- Duplicate/conflicting parameters có bị từ chối rõ ràng không?
- OIDC nonce có được tạo riêng cho mỗi transaction và kiểm tra trong ID token không?
- ID token có được xác minh chữ ký, issuer, audience, thời gian và các quy tắc liên quan trước khi tạo session không?
- Authorization response `iss` có được kiểm tra theo RFC 9207 khi sử dụng không?
- Multi-issuer transaction có gắn token endpoint với issuer ban đầu không?
- Nếu không có RFC 9207, có biện pháp mix-up mitigation tương đương được kiểm thử không?
- Callback không hợp lệ có tránh gọi token endpoint và không tạo authenticated session không?
- Transaction được consume nguyên tử để chống callback đồng thời/replay không?
- PKCE verifier có gắn đúng transaction và không xuất hiện trong log không?
- Session ID có rotate sau xác thực thành công không?
- Cookie, response mode, proxy và nhiều tab đã được kiểm thử trên browser mục tiêu chưa?
- Log/trace/analytics có tránh raw code, state, nonce, token và cookie không?
- Có regression tests cho state, nonce, issuer mismatch và mix-up không?

## Tự kiểm tra

1. `state`, OIDC `nonce` và `iss` bảo vệ những ranh giới nào?
2. Vì sao callback thiếu state phải bị từ chối dù authorization code có vẻ hợp lệ?
3. Tại sao phải kiểm tra state trong cả success response và error response?
4. Một ứng dụng có nhiều tab cần quản lý transaction như thế nào?
5. Khi nào client kiểm tra OIDC nonce và vì sao nonce đúng không đủ để chấp nhận ID token?
6. Authorization response issuer parameter theo RFC 9207 khác claim `iss` trong ID token như thế nào?
7. Authorization server mix-up có thể xảy ra nếu client chọn token endpoint từ dữ liệu callback ra sao?
8. Nếu provider không hỗ trợ RFC 9207, client multi-issuer cần biện pháp nào?
9. Callback sai state hoặc issuer phải tạo ra những side effect nào? Những side effect nào tuyệt đối không được xảy ra?
10. Làm thế nào ghi log reason code mà không lưu raw state, nonce, code hoặc token?

Callback chỉ được hoàn tất khi response khớp transaction đang chờ, đúng browser context và đúng authorization server. Với OIDC, ID token còn phải vượt qua xác minh chữ ký, issuer, audience, thời gian và nonce trước khi tạo phiên. Hãy kiểm thử cả trường hợp hợp lệ lẫn thiếu/sai/replay, multi-tab và multi-issuer; đồng thời chứng minh callback không hợp lệ không đổi code lấy token và không tạo authenticated session.
