# Session fixation, login CSRF và liên kết giao dịch

Trong OAuth 2.0 và OpenID Connect (OIDC), đăng nhập thường đi qua nhiều bước: ứng dụng tạo yêu cầu xác thực, trình duyệt được chuyển đến OpenID Provider (OP), người dùng xác thực, OP chuyển phản hồi về callback, rồi ứng dụng xác minh kết quả và tạo phiên đăng nhập. Mỗi bước phải được liên kết với đúng trình duyệt, đúng giao dịch và đúng chủ thể. Nếu ứng dụng bỏ qua việc liên kết này, kẻ tấn công có thể khiến nạn nhân đăng nhập vào tài khoản của kẻ tấn công hoặc chiếm một phiên đã được xác thực.

Hai rủi ro cần phân biệt:

- **Session fixation:** kẻ tấn công biết hoặc kiểm soát session identifier trước khi người dùng đăng nhập, sau đó lợi dụng việc ứng dụng giữ nguyên định danh đó sau xác thực.
- **Login CSRF:** kẻ tấn công khiến trình duyệt của nạn nhân hoàn tất một giao dịch đăng nhập do kẻ tấn công khởi tạo, làm nạn nhân bị đăng nhập vào tài khoản của kẻ tấn công.

Biện pháp cốt lõi là liên kết callback với giao dịch xác thực mà chính trình duyệt đó đã khởi tạo, dùng state/PKCE/nonce đúng vai trò và thay session identifier sau khi xác thực thành công. Những biện pháp này phối hợp với nhau nhưng bảo vệ các mối liên hệ khác nhau.

## 1. Session fixation là gì?

Ứng dụng web thường duy trì phiên bằng một session identifier (session ID) trong cookie. Session ID là một bearer credential: người có được giá trị hợp lệ có thể được máy chủ nhận diện là cùng phiên. Nếu ứng dụng chấp nhận một session ID do kẻ tấn công biết trước rồi giữ nguyên nó sau khi đăng nhập, kẻ tấn công có thể dùng lại ID đó để truy cập phiên đã xác thực.

Một kịch bản đơn giản:

1. Kẻ tấn công tạo hoặc biết một session ID chưa đăng nhập.
2. Kẻ tấn công tìm cách khiến trình duyệt nạn nhân sử dụng session ID đó, chẳng hạn qua cấu hình cookie yếu, cookie domain quá rộng, URL session identifier hoặc một lỗ hổng ở ứng dụng.
3. Nạn nhân mở ứng dụng và đăng nhập thành công.
4. Ứng dụng giữ nguyên session ID cũ và chỉ thêm trạng thái “đã đăng nhập” vào phiên.
5. Kẻ tấn công gửi lại session ID đã biết và được nhận diện là phiên đã xác thực của nạn nhân.

~~~mermaid
sequenceDiagram
    participant A as Kẻ tấn công
    participant V as Trình duyệt nạn nhân
    participant APP as Ứng dụng
    A->>APP: Tạo/biết session ID S
    A->>V: Khiến trình duyệt dùng cookie S
    V->>APP: Đăng nhập với cookie S
    APP->>APP: Xác thực thành công nhưng giữ nguyên S
    APP-->>V: Phiên đã đăng nhập, vẫn dùng S
    A->>APP: Gửi lại cookie S
    APP-->>A: Nhận nhầm phiên đã xác thực
~~~

Điều kiện quan trọng của session fixation là session ID có thể bị đặt hoặc biết trước và ứng dụng không thay nó khi nâng quyền. Việc chỉ đặt thời hạn phiên ngắn hoặc dùng HTTPS không giải quyết được lỗi giữ nguyên định danh phiên.

## 2. Phòng chống session fixation

Sau khi xác thực thành công, ứng dụng phải **rotate session ID**: tạo một session ID mới, ngẫu nhiên và không thể suy ra từ ID cũ; vô hiệu hóa ID cũ; chuyển tiếp những dữ liệu trước đăng nhập thực sự cần thiết sang phiên mới theo danh sách cho phép.

Quy trình nên thực hiện:

1. Xác thực callback và xác minh kết quả OIDC thành công.
2. Lấy các dữ liệu trước đăng nhập cần giữ, ví dụ ngôn ngữ hoặc giỏ hàng chưa gắn danh tính, sau khi kiểm tra chúng không chứa quyền hoặc dữ liệu do client tự khai có thể nâng quyền.
3. Sinh session ID mới bằng nguồn ngẫu nhiên an toàn.
4. Tạo phiên đã xác thực dưới ID mới và gắn với đúng subject.
5. Vô hiệu hóa phiên trước đăng nhập hoặc ID cũ ở server-side session store.
6. Gửi cookie mới cho trình duyệt; làm cookie cũ hết hiệu lực theo cơ chế của ứng dụng.
7. Không để session ID cũ tiếp tục truy cập được phiên đã đăng nhập.

Phải rotate session ID sau đăng nhập, sau khi đổi tài khoản, sau step-up authentication hoặc khi quyền phiên được nâng lên đáng kể. Việc rotate không nên làm mất liên kết giao dịch đang xử lý: ứng dụng cần hoàn tất việc tìm và tiêu thụ transaction record trước khi thay session, hoặc chuyển đúng dữ liệu giao dịch tối thiểu sang phiên mới theo cách an toàn.

Nếu dùng session store phân tán, thao tác tiêu thụ phiên cũ và tạo phiên mới cần có tính nguyên tử hoặc được thiết kế để không có khoảng thời gian cả hai ID đều dùng được. Không chỉ đổi cookie ở trình duyệt trong khi session ID cũ vẫn hợp lệ ở backend.

## 3. Login CSRF là gì?

Login CSRF xảy ra khi kẻ tấn công khiến trình duyệt nạn nhân đăng nhập vào tài khoản của kẻ tấn công tại ứng dụng RP. Đây là lỗi liên kết giao dịch đăng nhập, khác với CSRF sau đăng nhập vốn nhằm khiến người dùng đã đăng nhập thực hiện hành động ngoài ý muốn.

Ví dụ:

1. Kẻ tấn công mở ứng dụng RP và bắt đầu đăng nhập qua OP bằng tài khoản của chính mình.
2. Kẻ tấn công nhận một authorization response hợp lệ dành cho giao dịch đó.
3. Kẻ tấn công tìm cách khiến trình duyệt nạn nhân mở callback của RP với authorization code hoặc phản hồi của giao dịch do kẻ tấn công tạo.
4. Nếu RP không xác minh phản hồi thuộc giao dịch đã bắt đầu trong trình duyệt nạn nhân, RP có thể tạo phiên cho tài khoản của kẻ tấn công trên trình duyệt nạn nhân.
5. Nạn nhân tưởng rằng đang dùng tài khoản của mình và có thể nhập dữ liệu cá nhân, tải tài liệu hoặc liên kết phương thức thanh toán vào tài khoản do kẻ tấn công kiểm soát.
6. Kẻ tấn công đăng nhập vào tài khoản của mình và nhìn thấy dữ liệu nạn nhân đã thêm.

Đây là lý do một phản hồi OIDC có chữ ký hợp lệ vẫn chưa đủ. ID token có thể hợp lệ đối với tài khoản của kẻ tấn công nhưng không thuộc giao dịch đăng nhập mà trình duyệt nạn nhân đã khởi tạo.

## 4. Liên kết callback với đúng authentication transaction

Mỗi lần đăng nhập cần một transaction record riêng. Khi bắt đầu flow, client tạo các giá trị ngẫu nhiên và lưu chúng gắn với phiên/trình duyệt đã khởi tạo. Khi callback quay về, client phải tìm đúng transaction, kiểm tra các giá trị ràng buộc và chỉ tiêu thụ giao dịch một lần.

Một transaction record có thể gồm:

| Trường | Vai trò |
|---|---|
| Transaction ID | Định danh nội bộ của lần đăng nhập đang chờ. |
| State (hoặc bản băm của state) | Tìm và xác minh callback thuộc giao dịch đã khởi tạo. |
| Browser/session binding | Liên kết giao dịch với phiên trình duyệt trước đăng nhập. |
| PKCE code_verifier | Bí mật ngắn hạn dùng khi đổi authorization code. |
| OIDC nonce | Giá trị phải khớp claim nonce trong ID token nếu request đã gửi nonce. |
| Expected issuer | OP mà client đã chuyển người dùng đến. |
| Client ID và redirect URI | Ngữ cảnh client và callback đã đăng ký. |
| Created time và expiry | Giới hạn thời gian chấp nhận phản hồi. |
| Response mode | Cách callback nhận tham số, ví dụ query hoặc form_post. |
| Status | Trạng thái pending, processing, consumed hoặc expired. |

Transaction record phải được lưu ở nơi phù hợp với loại client. Backend web thường lưu ở server-side store và gắn với cookie phiên trước đăng nhập. SPA/native client phải giữ dữ liệu theo từng giao dịch và bảo vệ verifier khỏi bị lộ. Không dùng một biến toàn cục như current_state hoặc current_verifier cho tất cả tab và tất cả lần đăng nhập.

## 5. Vai trò của state, PKCE và nonce

Ba cơ chế thường cùng xuất hiện trong OIDC Authorization Code Flow nhưng không đồng nghĩa:

| Cơ chế | Được gửi ở đâu? | Bên kiểm tra | Mối liên hệ được bảo vệ |
|---|---|---|---|
| state | Authorization request; OP trả lại trong callback. | Client. | Callback thuộc giao dịch mà client đã khởi tạo; hỗ trợ chống CSRF và response injection. |
| PKCE challenge/verifier | Challenge trong authorization request; verifier trong token request. | Authorization Server. | Authorization code chỉ được đổi bởi bên giữ verifier của giao dịch. |
| nonce | Authentication request; OP phản ánh vào claim nonce trong ID token. | OIDC client. | ID token thuộc yêu cầu xác thực cụ thể; giảm replay hoặc tráo ID token. |

### State

Client tạo state mới bằng CSPRNG cho mỗi authorization request. Giá trị phải khó đoán, dùng một lần và liên kết với browser session/transaction đã bắt đầu đăng nhập. Khi callback đến, client so khớp state nhận được với transaction đang chờ. State thiếu, sai, hết hạn hoặc đã dùng phải khiến callback bị từ chối.

State nên là một giá trị opaque hoặc một handle ngẫu nhiên đến dữ liệu lưu phía server. Không nhúng URL tùy ý, thông tin cá nhân hoặc quyền truy cập vào state rồi tin lại nội dung đó khi callback quay về. Nếu cần điều hướng sau đăng nhập, lưu một đường dẫn nội bộ đã kiểm tra trong transaction record.

State giúp tương quan callback và chống login CSRF. Tuy nhiên, state chỉ hiệu quả khi được ràng buộc với đúng phiên/trình duyệt và được kiểm tra trước khi xử lý code hoặc lỗi. Một state ngẫu nhiên nhưng dùng chung cho mọi người hoặc không lưu theo giao dịch không bảo vệ được callback.

### PKCE

Client tạo code_verifier mới cho mỗi giao dịch, tính code_challenge bằng S256 và gửi challenge trong authorization request. Khi nhận code, client gửi verifier trong token request. Authorization Server chỉ đổi code nếu verifier tạo ra challenge khớp với challenge đã gắn vào code.

PKCE giảm nguy cơ code interception và code injection. Khi Authorization Server bắt buộc PKCE và client ràng buộc challenge đúng với giao dịch, PKCE cũng có thể cung cấp bảo vệ chống CSRF theo hướng dẫn OAuth Security BCP. Dù vậy, state vẫn hữu ích để liên kết callback với transaction, xử lý lỗi authorization response và giữ ngữ cảnh điều hướng. Client cần theo profile và bảo đảm PKCE được thực thi, không được âm thầm bỏ qua hoặc downgrade.

### Nonce

Trong OIDC, client có thể gửi nonce và OP đưa giá trị tương ứng vào ID token. Client phải xác minh chữ ký, issuer, audience, thời hạn và so khớp nonce với transaction đã lưu nếu request đã gửi nonce. Nonce không thay thế state vì nó được kiểm tra trong ID token sau khi nhận phản hồi; state giúp tìm và kiểm tra callback ngay ở ranh giới redirect.

## 6. Luồng callback an toàn

Một quy trình Authorization Code Flow với PKCE có thể được tổ chức như sau:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    RP->>RP: Tạo transaction, state, nonce và PKCE verifier
    RP-->>B: Cookie phiên trước đăng nhập + redirect đến OP
    B->>OP: Authorization request + state, nonce, challenge S256
    OP->>OP: Xác thực người dùng
    OP-->>B: Redirect callback + code + state
    B->>RP: Callback kèm cookie phiên
    RP->>RP: Tìm transaction và kiểm tra state, issuer, expiry
    RP->>OP: Token request + code + code_verifier
    OP->>OP: Xác minh PKCE và authorization code
    OP-->>RP: ID token và access token
    RP->>RP: Xác minh ID token, nonce và các claim
    RP->>RP: Tiêu thụ transaction; rotate session ID
    RP-->>B: Cookie phiên mới đã xác thực
~~~

Trình tự kiểm tra ở callback:

1. Chỉ nhận callback tại redirect URI đã đăng ký chính xác.
2. Tìm transaction đang chờ trong đúng browser session hoặc transaction store.
3. Kiểm tra state khớp chính xác, transaction chưa hết hạn và chưa được tiêu thụ.
4. Kiểm tra issuer phản hồi nếu có tham số iss hoặc cơ chế issuer binding theo profile; không chấp nhận phản hồi từ OP ngoài dự kiến.
5. Nếu response chứa error, vẫn kiểm tra state và transaction trước khi hiển thị hoặc xử lý lỗi.
6. Nếu có authorization code, đổi code với redirect URI và code_verifier đã lưu cho đúng transaction.
7. Xác minh ID token: chữ ký, issuer, audience, thời hạn và nonce nếu request đã gửi nonce.
8. Đánh dấu transaction đã dùng theo thao tác nguyên tử; không cho callback phát lại dùng lại transaction.
9. Rotate session ID, tạo phiên đăng nhập mới và xóa dữ liệu giao dịch tạm thời.

Không tạo phiên đăng nhập chỉ vì callback có code hoặc ID token. Phải hoàn tất các bước kiểm tra và xác minh theo đúng giao dịch.

## 7. Xử lý nhiều tab và nhiều lần đăng nhập đồng thời

Người dùng có thể mở nhiều tab, đăng nhập nhiều tài khoản hoặc bắt đầu lại flow khi một tab đang chờ OP. Mỗi flow phải có transaction record riêng với state, nonce, verifier, issuer và thời hạn riêng.

Ví dụ:

| Giao dịch | State | Nonce | PKCE verifier | Trạng thái |
|---|---|---|---|---|
| Tab A | state-A | nonce-A | verifier-A | pending |
| Tab B | state-B | nonce-B | verifier-B | pending |

Nếu callback của Tab B về trước, client phải tiêu thụ đúng transaction B. Callback Tab A sau đó vẫn phải tìm transaction A. Không dùng một biến current_state bị ghi đè khi Tab B bắt đầu đăng nhập; cách đó có thể gây lỗi ghép nhầm code với verifier hoặc khiến client chấp nhận nhầm response.

Transaction store nên hỗ trợ thao tác consume một lần. Hai callback đồng thời dùng cùng state không được cùng thành công. Transaction hết hạn phải bị từ chối, kể cả khi authorization code vẫn còn hiệu lực ở OP.

Nếu ứng dụng hỗ trợ chuyển đổi giữa nhiều OP, cần gắn expected issuer vào transaction và xác minh issuer phản hồi. Đây là một phần của phòng chống authorization server mix-up. Không chọn issuer chỉ dựa trên dữ liệu callback chưa được xác thực.

## 8. Session cookie và ràng buộc trình duyệt

Với web app có backend, cookie phiên thường là cách liên kết trình duyệt với transaction record và phiên ứng dụng. Cookie cần được cấu hình chặt:

- **Secure:** chỉ gửi qua HTTPS.
- **HttpOnly:** JavaScript không đọc trực tiếp cookie; thuộc tính này giảm khả năng lấy cookie qua một số kiểu XSS nhưng không ngăn script độc hại thực hiện hành động thay người dùng.
- **SameSite:** chọn Lax, Strict hoặc None theo response mode và luồng điều hướng. Lax thường phù hợp với top-level GET callback; form_post là cross-site POST và có thể không gửi cookie Lax. Nếu cần None, cookie phải có Secure và ứng dụng vẫn phải xác minh state/transaction.
- **Host-only và Path hẹp:** tránh chia sẻ cookie phiên cho các subdomain không cần thiết; cân nhắc tiền tố __Host- khi phù hợp.
- **Không đặt session ID trong URL:** URL có thể xuất hiện trong history, log, Referer và hệ thống quan sát.

SameSite là một lớp phòng vệ cookie, không thay thế state hoặc CSRF token cho các hành động thay đổi trạng thái sau đăng nhập. Cấu hình cookie phải được thử nghiệm với response mode thực tế của OP, đặc biệt khi dùng form_post.

Đối với SPA, cookie phiên của BFF có thể giảm việc để access/refresh token trong JavaScript. Nếu SPA tự xử lý callback, state, nonce và verifier phải được lưu riêng cho từng transaction và được bảo vệ trước XSS. Với mobile/desktop, transaction binding phải gắn với lần mở trình duyệt hệ thống và callback URI tương ứng; không dùng một giá trị toàn cục cho mọi lần đăng nhập.

## 9. Login CSRF khác CSRF sau đăng nhập

Hai loại tấn công có mục tiêu khác nhau:

| Tiêu chí | Login CSRF | CSRF sau đăng nhập |
|---|---|---|
| Thời điểm | Trong quá trình thiết lập phiên đăng nhập. | Sau khi nạn nhân đã có phiên đăng nhập. |
| Mục tiêu | Khiến nạn nhân đăng nhập vào tài khoản do kẻ tấn công kiểm soát. | Khiến trình duyệt nạn nhân gửi hành động ngoài ý muốn bằng phiên đang đăng nhập. |
| Ví dụ | Callback chứa code của giao dịch do kẻ tấn công khởi tạo. | Trang độc hại kích hoạt yêu cầu đổi email hoặc chuyển tiền. |
| Kiểm soát chính | Transaction correlation bằng state/PKCE/nonce theo flow; kiểm tra callback và issuer. | CSRF token, SameSite cookie, kiểm tra Origin/Referer và xác nhận lại cho hành động nhạy cảm. |

State ở OAuth/OIDC bảo vệ giao dịch authorization response. Sau khi phiên được tạo, ứng dụng vẫn phải bảo vệ các endpoint thay đổi trạng thái bằng cơ chế CSRF phù hợp. Không coi việc đã xác minh state ở callback là bảo vệ cho mọi form hoặc API trong phiên sau đó.

## 10. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Giữ nguyên session ID sau đăng nhập | Kẻ tấn công có thể dùng ID đã biết để truy cập phiên đã xác thực. | Rotate ID sau xác thực và vô hiệu hóa ID cũ phía server. |
| Chấp nhận callback không có state hoặc transaction hợp lệ | Có thể bị login CSRF hoặc response injection. | Tạo state mới, gắn với browser transaction và kiểm tra trước khi xử lý. |
| Dùng một state/verifier/nonce chung cho mọi tab | Callback có thể bị ghép nhầm giao dịch. | Lưu transaction riêng, dùng một lần và có thời hạn. |
| Chỉ kiểm tra chữ ký ID token | Token hợp lệ của tài khoản khác vẫn có thể bị gắn vào phiên hiện tại. | Kiểm tra transaction, state, issuer và nonce theo request. |
| Không dùng hoặc bỏ qua PKCE | Authorization code có thể bị chặn hoặc chèn vào giao dịch khác. | Dùng PKCE S256, lưu verifier theo transaction và yêu cầu AS thực thi. |
| Tin issuer từ callback chưa xác thực | Có thể xảy ra authorization server mix-up. | Lưu expected issuer trong transaction và xác minh issuer response. |
| Chấp nhận callback lặp | Một phản hồi có thể tạo nhiều phiên hoặc phát lại giao dịch. | Consume transaction nguyên tử và từ chối trạng thái đã dùng. |
| Dùng URL làm nơi lưu session ID hoặc state nhạy cảm | Giá trị có thể rò qua history, log hoặc Referer. | Dùng cookie an toàn và transaction store; state chỉ là handle ngẫu nhiên. |
| Dùng SameSite như biện pháp duy nhất | Callback hoặc hành động ứng dụng vẫn có thể bị tấn công trong cấu hình khác. | Kết hợp state, PKCE, CSRF token và kiểm tra nguồn theo từng ngữ cảnh. |
| Cho phép subdomain không tin cậy đặt cookie phiên | Có thể xảy ra cookie tossing hoặc session fixation. | Dùng host-only cookie, domain hẹp và cấu hình cookie chặt. |

## 11. Ví dụ pseudocode cho transaction correlation

Ví dụ dưới đây minh họa logic ở mức khái niệm; cần điều chỉnh theo loại client, response mode và thư viện giao thức đang sử dụng:

~~~text
start_login(browser_session):
    tx = {
        state: random_value_from_CSPRNG(),
        nonce: random_value_from_CSPRNG(),
        code_verifier: random_value_from_CSPRNG(),
        expected_issuer: configured_issuer,
        redirect_uri: registered_redirect_uri,
        expires_at: now + short_transaction_lifetime,
        status: "pending"
    }
    tx.code_challenge = BASE64URL_NOPAD(SHA256(tx.code_verifier))
    transaction_store.save(
        browser_session_binding = browser_session.id,
        transaction = tx
    )
    redirect_to_authorization_endpoint(tx)

handle_callback(browser_session, response):
    tx = transaction_store.find_by_state_and_browser(
        response.state,
        browser_session
    )
    if tx is missing or tx.status != "pending" or tx.is_expired():
        reject_callback()
    if issuer_parameter_is_used and response.issuer != tx.expected_issuer:
        reject_callback()
    atomically_mark_processing(tx)
    tokens = exchange_code(response.code, tx.code_verifier, tx.redirect_uri)
    verify_id_token_signature_issuer_audience_time(tokens.id_token)
    verify_nonce(tokens.id_token, tx.nonce)
    atomically_consume(tx)
    rotate_session_identifier()
    create_authenticated_session(tokens.subject)
~~~

Pseudocode chỉ nêu các điểm kiểm soát quan trọng. Triển khai thực tế cần xử lý response lỗi, issuer parameter theo khả năng OP, client authentication nếu là confidential client, lỗi token endpoint, timeout và trường hợp transaction đã chuyển sang processing nhưng tiến trình bị gián đoạn. Không được đánh dấu transaction thành công trước khi xác minh xong ID token.

## 12. Kiểm thử bảo mật

Nên kiểm thử các trường hợp sau trước khi đưa luồng đăng nhập vào vận hành:

- Session ID trước đăng nhập thay đổi sau khi đăng nhập thành công; ID cũ không còn truy cập được.
- Cookie session không thể bị đặt từ subdomain không tin cậy và không xuất hiện trong URL.
- Callback không có state, state sai, state hết hạn hoặc state đã dùng đều bị từ chối.
- Authorization response do một trình duyệt khác khởi tạo không thể tạo phiên trong trình duyệt hiện tại.
- PKCE verifier sai hoặc thiếu bị OP từ chối; client không downgrade sang plain hoặc bỏ PKCE.
- ID token có nonce sai hoặc thuộc giao dịch khác bị từ chối.
- Callback từ issuer không mong đợi bị từ chối.
- Hai tab đăng nhập đồng thời có thể hoàn tất theo đúng transaction riêng.
- Hai callback gửi đồng thời cho cùng một state chỉ có một callback được tiêu thụ.
- Callback lỗi như access_denied vẫn phải khớp state/transaction trước khi xử lý.
- Cookie SameSite hoạt động đúng với query GET và form_post theo response mode được cấu hình.
- CSRF token của ứng dụng vẫn bảo vệ các hành động thay đổi trạng thái sau khi đăng nhập.

Khi kiểm tra log, chỉ ghi transaction ID nội bộ, thời điểm, issuer đã cấu hình và kết quả kiểm tra. Không ghi authorization code, access token, refresh token, ID token, PKCE verifier hoặc session ID đầy đủ.

## 13. Nguyên tắc cần ghi nhớ

1. Session fixation xảy ra khi ứng dụng giữ session ID mà kẻ tấn công đã biết qua thời điểm xác thực hoặc nâng quyền.
2. Rotate session ID sau đăng nhập và thay đổi mức đặc quyền; vô hiệu hóa ID cũ ở phía server.
3. Login CSRF khiến nạn nhân đăng nhập vào tài khoản của kẻ tấn công bằng authorization response do kẻ tấn công khởi tạo.
4. Mỗi lần đăng nhập phải có transaction record riêng, gắn với browser session, issuer, redirect URI và thời hạn.
5. State liên kết callback với giao dịch; PKCE ràng buộc authorization code với verifier; nonce liên kết ID token với authentication request.
6. Kiểm tra state trước khi xử lý code hoặc error; consume transaction một lần và chống callback replay.
7. Kiểm tra issuer và nonce theo OIDC; chữ ký hợp lệ không chứng minh token thuộc đúng giao dịch của trình duyệt hiện tại.
8. Cookie Secure, HttpOnly, SameSite và host-only hỗ trợ bảo vệ phiên nhưng không thay thế transaction correlation hoặc CSRF protection.
9. Xử lý nhiều tab bằng transaction riêng, không dùng state/verifier/nonce toàn cục.
10. Sau khi callback hợp lệ, tạo phiên mới với session ID mới rồi mới cho phép truy cập tài nguyên đã xác thực.

Một luồng OIDC an toàn cần chứng minh được ba điều: callback thuộc giao dịch mà trình duyệt đã bắt đầu, authorization code được đổi bằng verifier của chính giao dịch đó và phiên ứng dụng sau xác thực dùng một session ID mới. Khi các mối liên hệ này được kiểm tra rõ ràng, ứng dụng giảm đáng kể nguy cơ login CSRF, response injection và session fixation.
