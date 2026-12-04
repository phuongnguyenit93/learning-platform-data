# Code interception, code injection và tráo giao dịch

Authorization Code Flow chuyển một authorization code từ authorization server về OAuth client qua redirect URI. Client sau đó gửi code tới token endpoint để đổi lấy access token và, nếu dùng OpenID Connect (OIDC), có thể nhận thêm ID token. Authorization code chỉ có thời hạn ngắn và thường chỉ dùng một lần, nhưng nó vẫn là credential nhạy cảm trong khoảng thời gian tồn tại.

Ba nhóm tấn công cần phân biệt:

- **Code interception:** kẻ tấn công lấy được authorization code trên đường chuyển hướng hoặc tại thiết bị trước khi client hợp lệ đổi code.
- **Code injection:** kẻ tấn công khiến client xử lý một authorization code thuộc giao dịch khác, thường để đăng nhập người dùng vào tài khoản của kẻ tấn công hoặc gắn nhầm danh tính.
- **Transaction swapping:** response của một giao dịch bị ghép với ngữ cảnh của giao dịch khác, chẳng hạn đổi chéo state, verifier, nonce, issuer hoặc phiên người dùng.

Các cuộc tấn công này thường khai thác việc client không ràng buộc chặt authorization response với giao dịch đã khởi tạo. Authorization Code Flow cần bảo vệ cả code, callback, trạng thái giao dịch và danh tính issuer. PKCE là lớp bảo vệ quan trọng, nhưng cần kết hợp với state, nonce, redirect URI chính xác, xác minh issuer và quản lý giao dịch độc lập.

Bài học đặt các tình huống trong phạm vi OAuth 2.0 và OIDC, áp dụng cho ứng dụng web, ứng dụng di động native và dịch vụ. Các biện pháp được mô tả ở mức giao thức và kiến trúc, không phụ thuộc Java, Spring hay một framework cụ thể.

Sau bài học, người học có thể:

- Xác định tài sản, tác nhân và ranh giới tin cậy trong Authorization Code Flow.
- Phân biệt code interception, code injection và transaction swapping.
- Giải thích cách PKCE ràng buộc authorization code với giao dịch ban đầu.
- Dùng state và nonce đúng cách để chống response injection và nhầm lẫn phiên OIDC.
- Kiểm tra issuer, redirect URI, client và token endpoint để giảm nguy cơ mix-up.
- Thiết kế xử lý callback an toàn cho nhiều giao dịch đồng thời.
- Xây dựng test case và biện pháp giám sát cho các lỗi liên quan đến authorization response.

## 1. Mô hình giao dịch và tài sản cần bảo vệ

Một authorization transaction bắt đầu khi client tạo authorization request và kết thúc khi code được đổi lấy token hoặc giao dịch bị hủy. Mỗi lần đăng nhập hoặc xin quyền phải có ngữ cảnh giao dịch riêng.

Các tài sản quan trọng gồm:

- Authorization code: credential dùng một lần để đổi token.
- PKCE code_verifier: bí mật tạm thời chứng minh client giữ đúng ngữ cảnh đã khởi tạo.
- State: giá trị liên kết authorization response với giao dịch và phiên khởi tạo ở client.
- OIDC nonce: giá trị liên kết ID token với yêu cầu xác thực ban đầu.
- Issuer identity: danh tính authorization server đã xử lý yêu cầu.
- Redirect URI: đích nhận authorization response đã đăng ký.
- Client session: phiên người dùng hoặc ngữ cảnh đăng nhập mà client sẽ tạo sau khi hoàn tất.
- Access token và ID token: credential hoặc chứng thực được phát hành sau khi đổi code.

Các thành phần tham gia:

| Thành phần | Trách nhiệm và ranh giới tin cậy |
|---|---|
| User agent | Trình duyệt hoặc user-agent bên ngoài thực hiện đăng nhập và nhận redirect |
| OAuth client | Tạo giao dịch, giữ state/verifier/nonce, nhận callback và đổi code |
| Authorization server | Xác thực người dùng, xử lý consent, phát hành code và token |
| Resource server | Xác minh access token, sender constraint nếu có và quyền truy cập tài nguyên |
| Hệ điều hành/deep link router | Định tuyến callback tới ứng dụng native đã đăng ký |
| Proxy/gateway | Có thể chuyển tiếp request; chỉ được tin khi ranh giới và header đã được kiểm soát |

Một client an toàn phải biết response hiện tại thuộc giao dịch nào, issuer nào, client nào và redirect URI nào. Nếu một giá trị bị thiếu hoặc không khớp, client cần dừng giao dịch thay vì cố đoán.

### 1.1. Luồng chuẩn

~~~mermaid
sequenceDiagram
    participant C as OAuth client
    participant B as Browser
    participant AS as Authorization server
    participant T as Token endpoint

    C->>C: Tạo state, nonce và PKCE verifier
    C->>C: Lưu transaction context riêng
    C->>B: Mở authorization request
    B->>AS: Authorization request + challenge + state
    AS->>AS: Xác thực người dùng và consent
    AS-->>B: Redirect URI + code + state
    B-->>C: Callback
    C->>C: Tìm transaction theo state và kiểm tra issuer
    C->>T: Code + đúng redirect_uri + code_verifier
    T->>T: Kiểm tra code, client, redirect_uri và PKCE
    T-->>C: Token response
    C->>C: Xác minh ID token, nonce và tạo phiên
~~~

Các giá trị state, nonce và code_verifier phải được tạo mới cho mỗi giao dịch. Client không nên dùng một biến toàn cục chứa “giao dịch đang đăng nhập” vì hai cửa sổ hoặc hai lần đăng nhập đồng thời có thể ghi đè dữ liệu của nhau.

## 2. Code interception — đánh cắp authorization code

Code interception xảy ra khi attacker lấy được code trong redirect trước khi client hợp lệ đổi code. Tình huống này đặc biệt quan trọng với ứng dụng native sử dụng custom URI scheme.

### 2.1. Kịch bản trên ứng dụng native

Giả sử ứng dụng A đăng ký callback bằng custom scheme:

~~~text
com.example.app:/oauth/callback
~~~

Hệ điều hành có thể cho phép ứng dụng B đăng ký cùng scheme. Khi authorization server chuyển hướng trình duyệt về URI đó, hệ điều hành có thể đưa callback tới ứng dụng B hoặc hiển thị lựa chọn ứng dụng. Nếu B nhận được authorization code, B có thể thử gửi code tới token endpoint.

Trong một triển khai không có PKCE, code có thể bị đổi thành token nếu các điều kiện khác của authorization server được đáp ứng. Kẻ tấn công khi đó có thể sử dụng token theo quyền đã được cấp.

### 2.2. PKCE ngăn đổi code bị chặn

PKCE được định nghĩa trong RFC 7636. Trước khi mở browser, client tạo một code_verifier ngẫu nhiên và tính code_challenge:

~~~text
code_challenge =
  BASE64URL-ENCODE(SHA256(code_verifier))
~~~

Client gửi code_challenge cùng code_challenge_method=S256 trong authorization request. Authorization server lưu challenge gắn với authorization code.

Khi đổi code, client gửi code_verifier. Authorization server tính lại challenge và chỉ cấp token nếu giá trị khớp.

Nếu ứng dụng B chỉ chặn được code nhưng không có verifier do A tạo, token request của B sẽ thất bại. Code bị chặn không đủ để lấy token.

### 2.3. Những điều PKCE cần được triển khai đúng

- Tạo verifier ngẫu nhiên, đủ entropy và mới cho từng authorization transaction.
- Dùng S256; không dùng verifier cố định hoặc tái sử dụng giữa nhiều lần đăng nhập.
- Lưu verifier trong transaction context phù hợp và không ghi vào log.
- Gửi challenge trong authorization request và verifier trong token request.
- Authorization server phải thực sự kiểm tra verifier; chỉ nhận tham số PKCE mà không xác minh không tạo ra bảo vệ.
- Không chuyển sang flow không PKCE khi token endpoint báo lỗi.
- Giữ nguyên ràng buộc giữa code, client và redirect URI theo quy tắc authorization server.

PKCE chủ yếu chống việc attacker lấy code rồi đổi code bằng một client không giữ verifier. Nó không bảo vệ verifier nếu malware hoặc XSS kiểm soát được chính client, và không thay thế state để ràng buộc callback với phiên người dùng.

### 2.4. Redirect URI và deep link

Đối với native app, ưu tiên claimed HTTPS redirect đã được liên kết với ứng dụng qua cơ chế nền tảng:

- iOS Universal Links.
- Android App Links.

Cơ chế này cho phép hệ điều hành xác minh mối liên kết giữa domain và ứng dụng, giảm nguy cơ ứng dụng khác chiếm custom scheme. Nếu cần dùng private-use URI scheme, chọn namespace riêng và luôn dùng PKCE.

Authorization server phải so khớp redirect URI chính xác theo quy tắc áp dụng. Client phải kiểm tra callback đúng scheme, host và path dự kiến. Không dùng wildcard quá rộng hoặc redirect trung gian không được kiểm soát.

## 3. Code injection — chèn code thuộc giao dịch khác

Code injection xảy ra khi client nhận một authorization code hợp lệ nhưng code đó không thuộc giao dịch mà client đang chờ. Khác với code interception, attacker có thể không cần đánh cắp code của nạn nhân. Họ tạo một code trong giao dịch của chính mình rồi tìm cách đưa code đó vào callback của nạn nhân.

### 3.1. Login CSRF bằng authorization code

Giả sử một ứng dụng web không kiểm tra state:

1. Attacker mở ứng dụng và bắt đầu đăng nhập với tài khoản của attacker.
2. Attacker hoàn tất xác thực tại authorization server và nhận code cho tài khoản của mình.
3. Attacker tạo URL callback chứa code đó.
4. Attacker gửi URL cho nạn nhân qua tin nhắn hoặc một trang web.
5. Nạn nhân mở URL; ứng dụng nhận code và đổi code lấy token.
6. Ứng dụng tạo phiên trình duyệt của nạn nhân nhưng phiên đó thuộc tài khoản attacker.

Nạn nhân có thể tưởng rằng họ đang dùng tài khoản của mình trong khi mọi dữ liệu họ nhập hoặc liên kết trong phiên lại được gắn với tài khoản attacker. Đây là dạng login CSRF hoặc account/session confusion.

Tác động có thể gồm:

- Nạn nhân tải dữ liệu cá nhân lên tài khoản attacker.
- Nạn nhân liên kết tài khoản bên ngoài vào hồ sơ attacker.
- Nạn nhân tạo hoặc phê duyệt dữ liệu trong một tài khoản không thuộc họ.
- Hành động sau đó bị gán nhầm chủ thể và khó điều tra.

### 3.2. State liên kết callback với giao dịch đã khởi tạo

Client tạo state ngẫu nhiên cho mỗi lần bắt đầu authorization. Giá trị này được lưu trong session hoặc transaction context. Khi callback quay lại, client phải:

1. Đọc state từ response.
2. Tìm giao dịch đang chờ có state khớp chính xác.
3. Xác nhận giao dịch thuộc phiên hoặc ngữ cảnh khởi tạo dự kiến.
4. Đánh dấu state đã sử dụng một cách nguyên tử.
5. Chỉ sau đó mới tiếp tục xử lý code.

Nếu attacker gửi code từ giao dịch của họ nhưng không có state hợp lệ của giao dịch đang chờ trong phiên nạn nhân, callback bị từ chối.

State phải khó đoán, mới cho từng giao dịch và không chứa dữ liệu bí mật hoặc dữ liệu cá nhân. State có thể là một khóa tham chiếu tới transaction record lưu phía server, thay vì mã hóa toàn bộ thông tin phiên vào URL.

### 3.3. PKCE và state có vai trò khác nhau

PKCE và state bổ sung cho nhau:

| Cơ chế | Câu hỏi được trả lời | Lỗi được giảm thiểu |
|---|---|---|
| PKCE | Bên đổi code có giữ verifier của giao dịch đã tạo challenge không? | Code bị chặn hoặc code được đưa cho client không giữ verifier |
| State | Callback có thuộc giao dịch mà client đã khởi tạo trong ngữ cảnh hiện tại không? | Login CSRF, callback injection và nhầm phiên |
| OIDC nonce | ID token có được phát hành cho yêu cầu xác thực cụ thể này không? | ID token replay hoặc token bị ghép với giao dịch khác |
| Issuer validation | Response và token đến từ authorization server nào? | Authorization server mix-up và nhầm issuer |
| Redirect URI binding | Code có được phát hành cho redirect URI đã đăng ký của client không? | Code bị chuyển tới endpoint không được phép |

Không nên bỏ state chỉ vì đã bật PKCE. Cũng không nên coi state thay thế việc kiểm tra PKCE ở token endpoint.

## 4. Tráo giao dịch — transaction swapping

Transaction swapping là nhóm lỗi trong đó dữ liệu của một authorization transaction bị ghép với transaction khác. Lỗi thường xuất hiện khi client cho phép nhiều lần đăng nhập đồng thời nhưng chỉ lưu một state, verifier hoặc nonce; hoặc khi client không xác minh issuer trước khi gửi code tới token endpoint.

### 4.1. Ghi đè transaction context

Giả sử người dùng mở hai lần đăng nhập trong hai tab:

- Giao dịch A tạo state-A, verifier-A và nonce-A.
- Giao dịch B tạo state-B, verifier-B và nonce-B.
- Client chỉ lưu một biến currentVerifier và một biến currentState.
- Giao dịch B ghi đè dữ liệu của A.
- Callback A quay lại nhưng client dùng verifier-B hoặc nonce-B.

Kết quả có thể là request bị từ chối, hoặc nghiêm trọng hơn là response bị xử lý sai nếu client có fallback hoặc ghép dữ liệu không chặt.

Cách xử lý:

- Mỗi giao dịch có transaction ID và record riêng.
- State là khóa tra cứu transaction record.
- Record chứa verifier, nonce, issuer dự kiến, client ID, redirect URI, thời điểm tạo và trạng thái.
- Callback chỉ tiêu thụ record có state khớp.
- Record được đánh dấu consumed nguyên tử trước hoặc trong quá trình đổi code.
- Giao dịch hết hạn hoặc đã sử dụng không được dùng lại.

Không lưu một verifier hoặc nonce duy nhất cho toàn ứng dụng khi có thể tồn tại nhiều authorization transaction.

### 4.2. Authorization server mix-up

Một client có thể hỗ trợ nhiều authorization server, ví dụ đăng nhập bằng tài khoản công ty hoặc tài khoản đối tác. Nếu client không xác minh response thuộc issuer nào, attacker có thể lợi dụng luồng của một authorization server để làm client gửi code tới token endpoint của authorization server khác.

Hậu quả có thể là code bị gửi nhầm tới token endpoint, credential bị lộ hoặc client gắn nhầm danh tính issuer với người dùng.

Biện pháp giảm thiểu:

- Dùng issuer đã cấu hình và metadata discovery từ nguồn tin cậy.
- Gắn issuer dự kiến vào transaction record ngay khi khởi tạo.
- Xác minh authorization response issuer trước khi gửi code tới token endpoint.
- Dùng authorization response parameter iss theo RFC 9207 khi authorization server hỗ trợ.
- Có thể dùng redirect URI riêng cho từng authorization server để tách biệt callback.
- Xác minh claim iss trong ID token, chữ ký, aud và nonce trước khi tạo phiên OIDC.
- Không chọn token endpoint dựa trên dữ liệu tùy ý do callback hoặc client request cung cấp.

Kiểm tra iss trong ID token sau khi đổi code là cần thiết cho OIDC, nhưng nếu code đã bị gửi tới nhầm token endpoint trước đó thì việc kiểm tra muộn có thể không ngăn được rò rỉ code. Vì vậy, cần xác định issuer từ response hoặc từ ranh giới redirect trước khi token exchange.

### 4.3. Ghép nhầm response giữa người dùng hoặc phiên

Một response hợp lệ về mặt chữ ký vẫn có thể bị gắn vào phiên người dùng sai nếu client không liên kết state với session khởi tạo. Ví dụ, callback của người dùng A bị xử lý trong cookie session của người dùng B do một proxy, tab hoặc callback handler dùng sai session context.

Client cần kiểm tra transaction record thuộc đúng session khởi tạo. Với ứng dụng web, state thường được gắn với browser session hoặc một transaction record phía server. Với native app, state phải gắn với giao dịch cục bộ và callback phải được xác nhận là đang chờ trong ứng dụng.

Nếu ứng dụng hỗ trợ account linking, cần yêu cầu người dùng đã đăng nhập xác nhận rõ hành động liên kết và xác minh danh tính tài khoản đích. Không tự động coi một authorization response bất kỳ là sự chấp thuận liên kết tài khoản.

## 5. Xác minh OIDC để tránh nhầm danh tính

OAuth 2.0 tập trung vào ủy quyền. Khi dùng OIDC, client còn phải xác minh ID token để biết danh tính được xác thực trong giao dịch.

Sau khi đổi code, client cần kiểm tra ít nhất:

- Chữ ký ID token theo khóa tin cậy của issuer.
- iss khớp issuer dự kiến trong transaction context.
- aud chứa client ID của ứng dụng.
- exp còn hiệu lực; các claim thời gian khác được xử lý theo OIDC.
- nonce khớp giá trị của chính transaction đã tạo.
- azp được kiểm tra khi có nhiều audience theo quy tắc OIDC.
- Các điều kiện bổ sung theo profile và chính sách của ứng dụng.

Không chỉ giải mã payload rồi lấy sub hoặc email để tạo phiên. Không dùng ID token của giao dịch A để hoàn tất giao dịch B chỉ vì chữ ký token hợp lệ.

Nếu ứng dụng dùng nhiều issuer, cần định danh người dùng bằng issuer và subject phù hợp, tránh coi hai subject giống nhau từ hai issuer khác nhau là cùng một danh tính. Email có thể thay đổi hoặc không duy nhất; không dùng email làm khóa định danh chính nếu hợp đồng danh tính không bảo đảm điều đó.

## 6. Xử lý callback an toàn

Callback handler là điểm tiếp nhận dữ liệu từ một ranh giới bên ngoài. Mọi tham số trong callback đều cần được coi là đầu vào không tin cậy cho đến khi được kiểm tra.

### 6.1. Trình tự kiểm tra

Một cách xử lý tổng quát:

~~~text
handleAuthorizationCallback(callback, browserSession):

    params = parseStrictly(callback)

    if params contain duplicate security parameters:
        reject

    state = requireSingleValue(params.state)
    transaction = findPendingTransaction(browserSession, state)

    if transaction does not exist:
        reject

    if transaction is expired or already consumed:
        reject

    if response issuer does not match transaction.expectedIssuer:
        reject

    if response contains error:
        consume transaction
        handle authorization error
        return

    code = requireSingleValue(params.code)

    atomically mark transaction as consumed or exchanging

    tokenResponse = exchangeCode(
        code = code,
        redirectUri = transaction.redirectUri,
        codeVerifier = transaction.codeVerifier,
        tokenEndpoint = transaction.tokenEndpoint
    )

    validateTokenResponse(tokenResponse, transaction)

    if OIDC:
        validate ID token signature, issuer, audience, time and nonce

    create application session for the intended user
    erase temporary transaction secrets
~~~

Đây là giả mã mô tả thứ tự kiểm tra; tên hàm và cách lưu transaction tùy kiến trúc. Việc đánh dấu transaction cần được thiết kế để hai callback đồng thời không cùng đổi một code hoặc tiêu thụ một state.

### 6.2. Từ chối tham số trùng hoặc không hợp lệ

Callback có thể chứa tham số bị lặp như hai giá trị state, code hoặc iss. Nếu parser chọn giá trị đầu ở một lớp và giá trị cuối ở lớp khác, các thành phần có thể hiểu callback khác nhau.

Client nên:

- Từ chối tham số bảo mật xuất hiện nhiều lần nếu profile không cho phép.
- Từ chối state thiếu, sai định dạng hoặc không tìm thấy transaction.
- Từ chối response có cả code và error nếu không phù hợp với giao thức.
- Giới hạn kích thước URL và số lượng tham số.
- Parse URL theo chuẩn, không tìm chuỗi con bằng regex đơn giản.
- Không tự động theo redirect tiếp theo trước khi xác minh đích.

### 6.3. Không làm lộ code và state

Authorization code thường được truyền trong URL callback. Vì vậy:

- Không ghi nguyên callback URL vào access log hoặc analytics.
- Không đưa code vào crash report, telemetry hoặc thông báo.
- Giảm các tài nguyên bên thứ ba được tải trên trang callback.
- Không để trang callback chuyển tiếp code qua query string tới domain khác.
- Xóa hoặc thay thế URL callback khỏi thanh địa chỉ sau khi xử lý nếu kiến trúc trình duyệt cho phép.
- Không lưu state, verifier hoặc code trong nơi dùng chung không được bảo vệ.

PKCE làm giảm giá trị của code bị lộ, nhưng không phải lý do để cho phép log credential.

## 7. Biện pháp theo loại client

### 7.1. Ứng dụng web server-side

Ứng dụng web thường giữ session phía server và nhận callback qua endpoint backend. Các biện pháp chính:

- State được tạo và gắn với browser session trước khi redirect.
- Verifier được lưu trong transaction record phía server.
- Cookie session có thuộc tính bảo vệ phù hợp như Secure, HttpOnly và SameSite theo kiến trúc.
- Callback xác minh state và issuer trước token exchange.
- Token endpoint được lấy từ cấu hình issuer tin cậy, không lấy từ callback.
- Chỉ tạo session đăng nhập sau khi token response và ID token được xác minh.
- Ngăn open redirect tại callback và các endpoint tiếp theo.

PKCE vẫn hữu ích cho confidential web client. Client secret hoặc phương thức xác thực client không thay thế state và không tự ngăn code injection vào browser session.

### 7.2. Ứng dụng trình duyệt chạy JavaScript

Ứng dụng browser-based cần lưu transaction context trong phạm vi phù hợp và bảo vệ nó khỏi XSS. Nếu attacker thực thi được JavaScript trong origin của ứng dụng, họ có thể thao tác với luồng đăng nhập hoặc lấy dữ liệu trong bộ nhớ.

Các biện pháp:

- Dùng Authorization Code Flow với PKCE.
- Tạo state, verifier và nonce mới cho mỗi transaction.
- Không chia sẻ một transaction object giữa nhiều tab nếu không có cơ chế đồng bộ an toàn.
- Dùng Content Security Policy và các biện pháp chống XSS.
- Không lưu token hoặc verifier trong URL hay log.
- Cân nhắc BFF để giữ token phía server khi phù hợp.

### 7.3. Ứng dụng native

Ứng dụng native nên:

- Được đăng ký là public client.
- Dùng Authorization Code Flow với PKCE S256.
- Mở external user-agent thay cho embedded WebView.
- Ưu tiên claimed HTTPS redirect đã xác minh.
- Nếu dùng custom scheme, giả định có khả năng ứng dụng khác nhận callback và dựa vào PKCE để bảo vệ code.
- Lưu verifier cho từng giao dịch trong vùng lưu trữ phù hợp.
- Kiểm tra state và issuer trước khi đổi code.
- Xóa transaction context sau khi hoàn tất hoặc hết hạn.

### 7.4. Dịch vụ backend hoặc service-to-service

Với dịch vụ gọi dịch vụ, authorization code thường không phải flow chính cho workload không có người dùng. Tuy nhiên, nếu một dịch vụ đóng vai trò OAuth client trong Authorization Code Flow, vẫn cần ràng buộc code với client, redirect URI, state và PKCE theo profile áp dụng.

Không dùng authorization code làm credential dài hạn. Không chuyển code qua queue hoặc log như dữ liệu nghiệp vụ. Với workload không có user interaction, chọn grant phù hợp theo mô hình OAuth và chính sách của authorization server.

## 8. Bảng phân biệt các tấn công

| Tấn công | Điều attacker muốn đạt được | Điểm yếu thường bị khai thác | Biện pháp chính |
|---|---|---|---|
| Code interception | Lấy code để đổi thành token | Custom scheme bị chiếm, không có PKCE | PKCE S256, redirect URI an toàn, code dùng một lần |
| Code injection | Đưa code của attacker vào callback của nạn nhân | Thiếu state hoặc state không gắn với session | State per transaction, PKCE, xác minh phiên |
| Transaction swapping | Ghép response với verifier/nonce/issuer/session khác | Transaction context dùng chung hoặc ghi đè | Transaction record riêng, state lookup, consume nguyên tử |
| Authorization server mix-up | Gửi code tới token endpoint sai issuer | Không xác minh issuer hoặc endpoint động không tin cậy | iss response parameter, redirect URI riêng, metadata tin cậy |
| OIDC response replay | Dùng lại ID token hoặc response cũ | Không kiểm tra nonce/thời hạn hoặc không tiêu thụ transaction | Nonce, exp, state, replay protection |
| Callback parameter pollution | Khiến các lớp parse code/state/iss khác nhau | Tham số trùng, parser không nhất quán | Parse nghiêm ngặt, từ chối tham số bảo mật trùng |

Các nhóm tấn công có thể kết hợp. Ví dụ, attacker chặn code rồi chèn code vào callback khác; hoặc tráo response giữa hai issuer và sau đó gây nhầm lẫn danh tính. Phân tích threat model cần xét chuỗi sự kiện và ranh giới tin cậy, không chỉ một lỗi riêng lẻ.

## 9. Kiểm soát tại authorization server

Authorization server cũng có trách nhiệm giảm nguy cơ code interception và injection:

- Yêu cầu PKCE cho public clients; ưu tiên S256.
- Gắn code với client ID và redirect URI đã được đăng ký.
- Dùng authorization code ngẫu nhiên, thời hạn ngắn và chỉ đổi một lần.
- Từ chối code đã dùng, hết hạn, sai client hoặc sai redirect URI.
- Lưu PKCE challenge gắn với code và xác minh code_verifier tại token endpoint.
- Không redirect tới URI không khớp đăng ký.
- Cung cấp issuer identification trong authorization response khi hỗ trợ nhiều issuer theo RFC 9207.
- Không tiết lộ code hoặc token trong error message và log không cần thiết.
- Áp dụng bảo vệ chống brute force và giới hạn tốc độ ở endpoint phù hợp.

Client và authorization server cần phối hợp. PKCE không hiệu quả nếu authorization server chấp nhận token request mà không kiểm tra verifier. State không hiệu quả nếu client không lưu hoặc không xác minh nó.

## 10. Threat modeling theo tài sản, mối đe dọa và kiểm soát

Có thể lập threat model bằng cách ghi rõ tài sản, đường tấn công, tác động và biện pháp giảm thiểu.

| Tài sản | Mối đe dọa | Tác động | Kiểm soát |
|---|---|---|---|
| Authorization code | Bị chặn tại redirect | Attacker đổi code lấy token | PKCE, redirect URI an toàn, code ngắn hạn |
| Transaction state | Bị giả mạo hoặc tráo | Callback gắn vào session sai | State ngẫu nhiên, lưu theo session, kiểm tra một lần |
| PKCE verifier | Bị lộ hoặc ghi đè | Attacker đổi code hoặc giao dịch bị ghép | Lưu riêng theo transaction, bảo vệ bộ nhớ/storage |
| OIDC nonce | Bị bỏ qua hoặc dùng lại | ID token gắn sai yêu cầu | Nonce riêng, xác minh trong ID token |
| Issuer identity | Bị nhầm giữa nhiều AS | Code gửi tới token endpoint sai | iss, redirect riêng, metadata tin cậy |
| Redirect URI | Bị chiếm hoặc chuyển tiếp | Code bị gửi tới attacker | Exact redirect matching, claimed HTTPS link |
| Client session | Bị đăng nhập nhầm tài khoản | Account confusion, dữ liệu gắn sai | State-session binding, xác minh danh tính trước tạo session |

Đánh giá rủi ro nên xem xét:

- Khả năng attacker kiểm soát một ứng dụng khác trên cùng thiết bị.
- Khả năng attacker gửi link hoặc deep link cho nạn nhân.
- Ứng dụng có hỗ trợ nhiều issuer hoặc nhiều giao dịch đồng thời không.
- Có proxy, gateway, open redirect hoặc callback endpoint trung gian không.
- Token được phát hành cho API nào và có quyền nhạy cảm gì.
- Việc đăng nhập nhầm tài khoản có thể dẫn tới tác động tài chính, dữ liệu hoặc quyền quản trị nào.

## 11. Kiểm thử và giám sát

Các kiểm thử nên chạy trên cả happy path và các tình huống lỗi có chủ đích:

1. Callback thiếu state.
2. State không khớp transaction hiện tại.
3. Code được tạo từ transaction khác.
4. Code đã dùng hoặc hết hạn.
5. Code bị đổi với verifier sai.
6. Hai lần đăng nhập đồng thời hoàn tất theo thứ tự đảo ngược.
7. Callback A quay lại sau khi transaction B được tạo.
8. Callback từ issuer không đúng issuer đã chọn.
9. Code của issuer A bị gửi tới token endpoint của issuer B.
10. ID token có nonce không khớp.
11. Callback chứa nhiều tham số code, state hoặc iss.
12. Redirect URI khác giá trị đã đăng ký.
13. Callback bị gửi qua ứng dụng khác đăng ký cùng custom scheme.
14. Proxy thay đổi Host hoặc forwarded header không tin cậy.
15. Người dùng mở lại callback cũ sau khi transaction đã được tiêu thụ.

Giám sát nên ghi nhận sự kiện bảo mật mà không lưu credential:

- Transaction ID nội bộ không nhạy cảm.
- Issuer đã chọn và kết quả kiểm tra issuer.
- Kết quả state/nonce/PKCE validation.
- Lý do callback bị từ chối theo mã lỗi chuẩn hóa.
- Số lần code exchange thất bại hoặc code bị dùng lại.
- Số lần phát hiện state replay hoặc transaction đã consumed.
- Client ID, redirect URI theo cấu hình đã đăng ký, và thời điểm.

Không ghi authorization code, code_verifier, access token, refresh token, ID token nguyên vẹn hoặc callback URL chứa code vào log. Khi cần điều tra, dùng mã tương quan không mang khả năng xác thực và giới hạn quyền truy cập log.

## 12. Tình huống thực tế

Một ứng dụng di động hỗ trợ đăng nhập bằng tài khoản công ty và tài khoản đối tác. Ban đầu, ứng dụng dùng custom URI scheme chung, không bật PKCE và lưu một biến toàn cục cho state. Người dùng mở hai lần đăng nhập gần nhau, khiến state của giao dịch thứ hai ghi đè giao dịch thứ nhất. Một ứng dụng khác cũng đăng ký cùng scheme và nhận được callback.

Trong một thử nghiệm bảo mật, nhóm xác định ba vấn đề. Ứng dụng khác có thể chặn code vì thiếu PKCE; callback có thể được chèn từ một giao dịch khác vì state không được kiểm tra đúng; và client có thể gửi code tới token endpoint không đúng issuer do không lưu issuer trong transaction context.

Nhóm sửa luồng như sau:

- Đăng ký native app là public client và bật Authorization Code Flow với PKCE S256.
- Dùng claimed HTTPS app link đã xác minh làm redirect URI.
- Tạo state, nonce và verifier riêng cho mỗi transaction.
- Lưu issuer, token endpoint, redirect URI và verifier trong transaction record độc lập.
- Kiểm tra state và issuer trước khi đổi code.
- Xác minh ID token theo chữ ký, issuer, audience, thời hạn và nonce.
- Tiêu thụ transaction một lần, xử lý callback đồng thời an toàn và xóa dữ liệu tạm.
- Bổ sung test cho code bị chặn, code injection, response tráo chéo và callback replay.

Sau thay đổi, ứng dụng khác có thể nhận một callback trong trường hợp cấu hình nền tảng sai, nhưng code không thể đổi nếu không có verifier. Một code do attacker tạo không được chấp nhận trong session nạn nhân vì state không khớp. Response từ issuer khác cũng bị từ chối trước token exchange. Các lớp kiểm soát giải quyết những điểm yếu khác nhau trong cùng một luồng.

## 13. Tự kiểm tra

**Tình huống 1:** Một ứng dụng native dùng custom URI scheme. Ứng dụng khác nhận được authorization code. Kẻ tấn công có thể đổi code thành token không?

Chỉ có code chưa đủ nếu client dùng PKCE đúng cách. Authorization server yêu cầu code_verifier khớp challenge của giao dịch ban đầu; ứng dụng nhận code nhưng không có verifier sẽ không đổi được token.

**Tình huống 2:** Một ứng dụng web không kiểm tra state. Attacker gửi callback chứa code của tài khoản attacker cho nạn nhân. Rủi ro là gì?

Client có thể tạo phiên của nạn nhân dưới tài khoản attacker. Nạn nhân có thể nhập hoặc liên kết dữ liệu vào tài khoản sai. Đây là dạng login CSRF hoặc code injection.

**Tình huống 3:** Client đã bật PKCE. Có thể bỏ kiểm tra state để đơn giản hóa callback không?

Không. PKCE chứng minh bên đổi code giữ verifier; state liên kết callback với giao dịch và session đã khởi tạo. Hai cơ chế xử lý các rủi ro khác nhau.

**Tình huống 4:** Một client hỗ trợ hai authorization server. Client chỉ xác minh iss trong ID token sau khi gửi code tới token endpoint. Điều đó đã đủ chống mix-up chưa?

Chưa. Code có thể đã bị gửi tới nhầm token endpoint trước khi ID token được xác minh. Client cần xác minh issuer trong authorization response hoặc dùng ranh giới redirect riêng trước token exchange.

**Tình huống 5:** Hai lần đăng nhập đồng thời dùng chung một biến verifier. Callback của lần đầu về sau lần thứ hai. Điều gì có thể xảy ra?

Verifier đã bị ghi đè, khiến code không còn khớp PKCE transaction hoặc client xử lý nhầm response. Mỗi transaction cần record riêng được tra cứu bằng state và chỉ được tiêu thụ một lần.

**Tình huống 6:** Một ID token có chữ ký hợp lệ nhưng nonce thuộc giao dịch khác. Có nên tạo session không?

Không. Client phải xác minh nonce khớp transaction hiện tại. Chữ ký hợp lệ không chứng minh token thuộc yêu cầu đăng nhập đang xử lý.

## 14. Nguyên tắc cần ghi nhớ

- Code interception là lấy code; code injection là đưa code của giao dịch khác vào client; transaction swapping là ghép response với ngữ cảnh giao dịch sai.
- PKCE S256 ràng buộc code với verifier của giao dịch đã tạo challenge.
- State ràng buộc callback với transaction và session đã khởi tạo.
- OIDC nonce ràng buộc ID token với yêu cầu xác thực cụ thể.
- Issuer phải được xác minh trước token exchange khi client hỗ trợ nhiều authorization server.
- Mỗi giao dịch phải có state, verifier, nonce và issuer context riêng; không dùng biến toàn cục có thể bị ghi đè.
- Authorization server phải ràng buộc code với client và redirect URI, dùng code ngắn hạn và chỉ cho phép đổi một lần.
- Callback cần parse nghiêm ngặt, từ chối tham số trùng và không ghi credential vào log.
- Chỉ tạo phiên ứng dụng sau khi code exchange, token validation và các ràng buộc giao dịch đều thành công.

