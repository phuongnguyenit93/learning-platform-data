# Nhiều tab, nhiều yêu cầu đăng nhập đồng thời

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi trong ứng dụng web, mobile và dịch vụ.

Bài này giải quyết một tình huống thường gặp: người dùng mở nhiều tab hoặc cửa sổ, bắt đầu nhiều lần đăng nhập trước khi lần đầu hoàn tất, hoặc đồng thời đăng nhập qua nhiều nhà cung cấp danh tính. Mỗi lần đăng nhập là một giao dịch độc lập. Nếu ứng dụng chỉ lưu một state, một nonce hoặc một code verifier dùng chung, các giao dịch có thể ghi đè dữ liệu của nhau, nhận nhầm callback hoặc đổi authorization code bằng verifier không tương ứng.

Mục tiêu là thiết kế cách tạo, lưu, tra cứu, tiêu thụ và dọn dẹp từng giao dịch sao cho callback chỉ hoàn tất đúng lần đăng nhập đã khởi tạo. Nội dung áp dụng cho web app, SPA, mobile/native và kiến trúc có backend; không phụ thuộc Java hay Spring Security.

Sau bài học, người học có thể:

- Giải thích vì sao mỗi authorization request phải có state, PKCE verifier/challenge và nonce riêng.
- Thiết kế transaction store hỗ trợ nhiều yêu cầu đang chờ mà không ghi đè lẫn nhau.
- Gắn callback với đúng tab, browser session, client và issuer.
- Xử lý callback lặp, callback đồng thời, giao dịch hết hạn, hủy đăng nhập và lỗi token exchange.
- Quản lý session rotation và tránh hai tab âm thầm đăng nhập hai tài khoản khác nhau vào cùng một phiên.
- Chọn cách lưu giao dịch phù hợp cho BFF, SPA và ứng dụng native.

## 2. Vì sao nhiều tab làm lộ lỗi thiết kế?

Một triển khai đơn giản có thể lưu các giá trị đang chờ trong một nhóm biến dùng chung:

    pending_state
    pending_nonce
    pending_code_verifier

Người dùng mở tab A và bắt đầu đăng nhập. Ứng dụng tạo state A, nonce A và verifier A rồi lưu vào các biến trên. Trước khi tab A quay lại, người dùng mở tab B và bắt đầu đăng nhập lần nữa. Ứng dụng ghi đè bằng state B, nonce B và verifier B.

Khi callback A trở về, ứng dụng chỉ còn dữ liệu của B. Một số lỗi có thể xảy ra:

- State A không khớp, khiến đăng nhập hợp lệ bị từ chối.
- Ứng dụng tra cứu nhầm verifier B và gửi nó cùng code A; token endpoint từ chối PKCE.
- Nếu kiểm tra state hoặc PKCE bị bỏ qua để “sửa lỗi”, ứng dụng có thể nhận nhầm phản hồi hoặc tạo lỗ hổng chiếm phiên.
- Callback B đến trước A có thể làm trạng thái bị tiêu thụ theo thứ tự khác dự kiến.
- Một callback cũ hoặc bị phát lại có thể tác động tới phiên mới nếu ứng dụng không đánh dấu giao dịch đã dùng.

Nguyên nhân gốc là ứng dụng coi trạng thái đăng nhập đang chờ như một bộ giá trị duy nhất. Cách đúng là coi mỗi lần bắt đầu authorization request là một **authentication transaction** độc lập, có định danh, dữ liệu và vòng đời riêng.

## 3. Một giao dịch đăng nhập cần lưu những gì?

Mỗi lần đăng nhập tạo một bản ghi riêng. Bản ghi nên chứa tối thiểu:

| Trường | Mục đích |
|---|---|
| Transaction ID hoặc state | Tìm đúng giao dịch khi callback trở về |
| Browser/session binding | Chứng minh callback thuộc browser session đã khởi tạo giao dịch |
| Client ID | Ghi nhận client đã tạo authorization request |
| Issuer/provider ID | Ghi nhận authorization server đã chọn |
| Authorization endpoint | Endpoint đã được chọn từ cấu hình/discovery đáng tin cậy |
| Token endpoint hoặc issuer reference | Đổi code tại đúng authorization server của giao dịch |
| Redirect URI | URI đã gửi trong authorization request và phải được đối chiếu khi đổi code |
| Code verifier | Bí mật tạm thời dùng để kiểm tra PKCE tại token endpoint |
| Nonce | Giá trị phải khớp claim nonce trong ID token của giao dịch OIDC |
| Requested scope/resource | Quyền và API đích đã yêu cầu |
| Created time / expiry | Giới hạn thời gian tồn tại của giao dịch |
| Return destination | Trang nội bộ người dùng muốn đến sau khi đăng nhập, đã được kiểm tra |
| Status | Trạng thái pending, processing, completed, failed hoặc cancelled |

Không phải mọi hệ thống đều cần lưu mọi trường dưới dạng bản sao. Có thể lưu issuer reference rồi tra cấu hình đã được tin cậy, nhưng phải bảo đảm cấu hình đó không thay đổi ngữ nghĩa của giao dịch trong lúc callback đang chờ.

State, nonce và code verifier có nhiệm vụ khác nhau:

- **State** liên kết authorization response với giao dịch client đã khởi tạo và giúp chống CSRF/login CSRF.
- **Code verifier** chứng minh bên đổi authorization code giữ dữ liệu bí mật tạm thời của giao dịch PKCE.
- **Nonce** liên kết ID token với yêu cầu xác thực OIDC cụ thể.

Mỗi giao dịch cần giá trị riêng cho cả ba. Không tái sử dụng state, nonce hoặc verifier giữa các tab hay các lần thử.

## 4. Tạo và lưu transaction độc lập

### 4.1. Sinh giá trị cho từng lần đăng nhập

Khi người dùng bắt đầu đăng nhập ở một tab:

1. Client tạo state mới bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), đủ khó đoán và không trùng với giao dịch đang hoạt động.
2. Client tạo code verifier mới theo RFC 7636; verifier phải đạt độ dài và tập ký tự được quy định.
3. Client tính code challenge bằng S256 từ verifier.
4. Nếu là OIDC, client tạo nonce mới cho giao dịch.
5. Client lưu các giá trị cùng issuer, redirect URI, scope/resource và browser/session binding trong một transaction record.
6. Client gửi authorization request chứa state, code challenge và nonce tương ứng.

Không dùng timestamp, số tăng dần, email, user ID hoặc ID tab làm state. Những giá trị này dễ đoán hoặc không bảo đảm duy nhất. ID tab cũng không thay thế state vì nó không chứng minh callback thuộc giao dịch đã tạo.

### 4.2. Dùng state làm khóa tra cứu, không làm nơi chứa dữ liệu tùy ý

State nên là chuỗi opaque, ngẫu nhiên và không mang thông tin nhạy cảm. Không nhét JSON gồm redirect URL, verifier, issuer, user ID hoặc token vào state rồi tin nội dung đó ở callback. Nếu cần truyền dữ liệu, lưu server-side và chỉ dùng state để tìm bản ghi.

Ví dụ cấu trúc transaction store:

    transaction_store[state_hash] = {
      browser_binding: browser_session_id,
      issuer_id: "corporate-idp",
      client_id: "web-client",
      redirect_uri: "https://app.example.com/oidc/callback",
      code_verifier: "...",
      nonce: "...",
      scopes: ["openid", "profile"],
      return_path: "/account",
      created_at: "...",
      expires_at: "...",
      status: "pending"
    }

Đây là cấu trúc khái niệm, không phải schema bắt buộc. State có thể được băm trước khi lưu làm khóa tra cứu để giảm tác động nếu kho giao dịch bị đọc trái phép. Code verifier và dữ liệu nhạy cảm cần được bảo vệ phù hợp với môi trường lưu trữ.

### 4.3. Không dùng một khóa lưu trữ chung cho mọi tab

Không lưu state/verifier/nonce trong các key cố định như pending_state hoặc current_verifier rồi ghi đè ở mỗi lần đăng nhập. Hãy dùng một record cho mỗi transaction, được tra cứu bằng state hoặc transaction ID ngẫu nhiên.

Nếu một tab bắt đầu hai lần đăng nhập liên tiếp, mỗi lần cũng phải có record riêng. Khi người dùng hủy một lần, chỉ hủy record đó; không xóa toàn bộ giao dịch đang chờ của các tab khác trừ khi chính sách logout hoặc bảo mật yêu cầu.

## 5. Ràng buộc giao dịch với browser session và tab

### 5.1. Browser/session binding

Trong web app có backend, state cần được liên kết với browser session đã bắt đầu đăng nhập. Cách phổ biến là lưu một browser/session identifier trong cookie an toàn và ghi giá trị binding tương ứng vào transaction record. Khi callback trở về, backend tìm record theo state rồi kiểm tra cookie/session hiện tại có khớp binding đã lưu hay không.

Cookie phiên nên dùng HTTPS và thuộc tính phù hợp như Secure, HttpOnly và SameSite. Giá trị SameSite cần phù hợp với response mode:

- Với callback top-level GET thường dùng query response mode, cookie SameSite=Lax thường có thể được gửi trong điều hướng top-level an toàn.
- Với callback cross-site POST như form_post, cookie Lax có thể không được gửi; có thể cần SameSite=None; Secure cùng biện pháp bảo vệ CSRF phù hợp.

Không chọn SameSite theo một cấu hình chung mà không kiểm tra response mode và hành vi trình duyệt thực tế. Cookie không thay thế state hoặc PKCE.

### 5.2. Một browser session có thể có nhiều transaction

Nhiều tab thường dùng chung cookie của cùng một browser profile. Điều đó không có nghĩa các tab phải dùng chung state hoặc verifier. Backend có thể lưu nhiều transaction cùng gắn với một browser session:

    browser_session_42
       |
       +-- transaction A: state A, verifier A, nonce A, issuer A
       |
       +-- transaction B: state B, verifier B, nonce B, issuer B
       |
       +-- transaction C: state C, verifier C, nonce C, issuer C

Callback mang state B chỉ được tra cứu transaction B. Không chọn “giao dịch mới nhất” hoặc “giao dịch gần nhất” theo thời gian, vì thứ tự callback không bảo đảm giống thứ tự khởi tạo.

### 5.3. Có cần ràng buộc với đúng tab không?

State và browser/session binding là cơ chế tương quan chính. Nếu ứng dụng cần giữ tab nào đã khởi tạo giao dịch để khôi phục đúng màn hình, có thể lưu tab-local transaction handle hoặc return destination trong record. Không dùng tab ID làm bằng chứng bảo mật duy nhất; callback có thể mở trong cùng tab, cửa sổ khác hoặc thay đổi do trình duyệt.

Với SPA, sessionStorage thường được phân vùng theo tab và có thể hữu ích để lưu transaction của tab đó. Tuy nhiên, một số cách mở hoặc nhân bản tab có thể sao chép trạng thái ban đầu; do đó state vẫn phải ngẫu nhiên, mỗi giao dịch phải có key riêng và callback phải tiêu thụ transaction một lần. Không dùng một key sessionStorage cố định cho mọi lần đăng nhập.

LocalStorage được chia sẻ giữa các tab cùng origin. Nếu dùng nó làm transaction store, cần key theo transaction và cơ chế xử lý đồng thời; không ghi một biến pending chung. XSS có thể đọc dữ liệu web storage, nên không xem sessionStorage hay localStorage là kho bí mật an toàn trước script độc hại. Khi cần giảm token và verifier trong browser, cân nhắc BFF giữ transaction và token ở server.

## 6. Xử lý callback đồng thời và callback lặp

### 6.1. Tìm transaction bằng state

Khi callback tới:

1. Đọc state từ authorization response.
2. Tìm đúng transaction record bằng state hoặc state hash.
3. Kiểm tra record tồn tại, chưa hết hạn và đang ở trạng thái pending.
4. Kiểm tra browser/session binding, client, issuer và callback route tương ứng.
5. Kiểm tra issuer response nếu hệ thống hỗ trợ nhiều authorization server, ví dụ tham số iss theo RFC 9207.
6. Chỉ sau khi mọi điều kiện tương quan hợp lệ mới chuyển transaction sang bước xử lý token exchange.

Không lấy issuer, token endpoint hoặc verifier từ tham số callback do bên ngoài cung cấp. Các dữ liệu này phải đến từ transaction record và cấu hình đã được tin cậy.

### 6.2. Tiêu thụ transaction theo cách nguyên tử

Hai callback giống nhau có thể đến gần như đồng thời do người dùng tải lại trang, proxy retry hoặc trình duyệt mở lại URL. Backend cần thao tác nguyên tử để chỉ một request có thể chuyển record từ pending sang processing:

    pending --atomic claim--> processing
        |                         |
        |                         +-- token exchange thành công --> completed
        |                         |
        |                         +-- lỗi/không rõ kết quả --------> failed
        |
        +-- hết hạn hoặc người dùng hủy --> expired / cancelled

Một request khác nhìn thấy record processing hoặc completed phải bị từ chối như callback trùng. Không cho hai request đồng thời cùng lấy verifier rồi đổi cùng authorization code.

Sau khi token exchange thành công, đánh dấu transaction completed/consumed và không cho dùng lại. Nếu token endpoint trả lỗi hoặc kết nối bị ngắt khiến client không biết code đã bị tiêu thụ hay chưa, không phát lại code vô hạn. Thông thường cần khởi tạo một authorization request mới để có code mới.

### 6.3. Không dùng callback cũ để thay đổi phiên mới

Transaction hết hạn, đã bị hủy hoặc đã hoàn tất phải bị từ chối. Không khôi phục record chỉ vì callback có state trông hợp lệ. Không chấp nhận callback khi không còn transaction tương ứng, ngay cả khi code có vẻ hợp lệ.

Nếu callback bị mở lại từ browser history, client nên hiển thị thông báo giao dịch đã hoàn tất hoặc hết hạn và hướng người dùng bắt đầu đăng nhập mới. Không gửi lại code đến token endpoint.

## 7. Xử lý nhiều issuer và nhiều tài khoản

Người dùng có thể bắt đầu đăng nhập qua hai nhà cung cấp khác nhau ở hai tab. Mỗi transaction phải giữ issuer đã chọn, authorization endpoint, token endpoint hoặc issuer reference và quy tắc xác minh token của chính nó.

Ví dụ:

| Tab | Issuer | State | PKCE verifier | Nonce |
|---|---|---|---|---|
| A | Nhà cung cấp công ty | state A | verifier A | nonce A |
| B | Nhà cung cấp đối tác | state B | verifier B | nonce B |

Khi callback B về trước, backend chỉ sử dụng dữ liệu của transaction B. Không dùng token endpoint của A chỉ vì A là issuer được dùng gần nhất. Sau khi đổi code, OIDC client phải xác minh ID token theo issuer và nonce của transaction B.

Nếu ứng dụng hỗ trợ nhiều issuer, cần kiểm tra issuer trong authorization response theo RFC 9207 khi được hỗ trợ, hoặc dùng redirect URI riêng theo issuer như một biện pháp chống mix-up phù hợp. Việc chỉ có state không đủ nếu ứng dụng không giữ issuer gắn với từng transaction.

### 7.1. Hai tab đăng nhập hai tài khoản khác nhau

Một trường hợp khó hơn là tab A đăng nhập tài khoản Alice, tab B đăng nhập tài khoản Bob. Nếu cả hai callback cùng hoàn tất trong một browser session, ứng dụng không nên âm thầm áp dụng kết quả đến sau để thay danh tính của phiên đã đăng nhập.

Hãy định nghĩa chính sách rõ ràng:

- Nếu phiên chưa đăng nhập, transaction đầu tiên hoàn tất có thể thiết lập phiên; transaction tiếp theo phải kiểm tra danh tính mới có trùng principal hiện tại hay không.
- Nếu principal giống nhau, ứng dụng có thể xử lý lần hoàn tất thứ hai theo cách idempotent hoặc yêu cầu người dùng tiếp tục trong phiên hiện tại.
- Nếu principal khác nhau, không tự động thay account. Từ chối transaction thứ hai hoặc yêu cầu một thao tác account switch rõ ràng, có xác nhận và bảo vệ CSRF.
- Nếu sản phẩm cho phép nhiều account song song, mỗi account cần một profile/session context được tách biệt thay vì ghi đè principal trong cùng một cookie session.

Chính sách này ngăn login race khiến một tab hiển thị tài khoản này nhưng các tab khác hoặc backend lại sử dụng tài khoản khác.

## 8. Session rotation khi nhiều giao dịch đang chờ

Sau khi xác thực thành công, ứng dụng thường xoay session identifier để giảm nguy cơ session fixation. Tuy nhiên, nếu transaction A và B cùng gắn với session ID trước đăng nhập, việc xoay session sau callback A có thể khiến callback B không còn tìm thấy browser/session binding cũ.

Có ba cách thiết kế:

1. **Giữ transaction binding độc lập với authenticated session ID.** Dùng một browser transaction context riêng, ngẫu nhiên và an toàn để liên kết các giao dịch đang chờ; session đăng nhập vẫn được xoay sau xác thực.
2. **Chuyển các transaction còn chờ sang session mới một cách có kiểm soát.** Sau khi xoay session, cập nhật binding cho những transaction pending thuộc browser context cũ trong một thao tác nguyên tử; không chuyển transaction đã expired, cancelled hoặc completed.
3. **Hủy các transaction còn lại sau lần đăng nhập đầu tiên.** Cách này đơn giản và an toàn nếu sản phẩm chấp nhận yêu cầu các tab khác đăng nhập lại. Cần thông báo rõ thay vì để callback sau thất bại khó hiểu.

Không giữ nguyên session ID cũ chỉ để các tab còn lại tiếp tục hoạt động. Điều đó có thể làm mất lợi ích của session rotation. Cũng không tự động chuyển mọi transaction từ browser context cũ sang bất kỳ session mới nào; phải xác minh quan hệ với browser đã khởi tạo.

Nếu hai callback hoàn tất đồng thời, việc thiết lập principal và xoay session cần được đồng bộ. Dùng thao tác compare-and-set hoặc cơ chế khóa phù hợp để chỉ một kết quả thiết lập phiên ban đầu. Callback còn lại phải đọc trạng thái mới và áp dụng chính sách cùng principal/account switch.

## 9. Hủy, hết hạn và lỗi giao dịch

Mỗi transaction cần có thời hạn và trạng thái kết thúc rõ ràng:

| Tình huống | Cách xử lý |
|---|---|
| Người dùng hủy đăng nhập | Đánh dấu đúng transaction là cancelled; giữ nguyên các transaction khác |
| Authorization server trả error | Đối chiếu state, ghi nhận lỗi cho transaction tương ứng và kết thúc giao dịch |
| Transaction hết hạn | Từ chối callback và yêu cầu bắt đầu luồng mới |
| Callback không có state | Từ chối; không đoán transaction theo tab hoặc thời gian |
| State không tìm thấy | Từ chối và ghi log kiểm toán không chứa credential |
| State/session binding không khớp | Từ chối callback, không đổi code |
| Code đã dùng hoặc callback lặp | Từ chối; không thử đổi code lần nữa |
| PKCE verifier không khớp | Dừng token exchange; không hạ kiểm tra |
| Issuer response không khớp | Từ chối giao dịch và không gửi code tới token endpoint |
| Token endpoint lỗi không rõ kết quả | Không phát lại code một cách mù quáng; bắt đầu giao dịch mới khi cần |
| Logout | Hủy transaction đang chờ theo chính sách phiên và xóa dữ liệu giao dịch liên quan |

Thời hạn transaction phải tương thích với thời hạn authorization code và chính sách của authorization server. Không giữ verifier và nonce lâu hơn cần thiết. Dọn transaction hoàn tất, bị hủy hoặc hết hạn bằng cơ chế có giới hạn; việc dọn dẹp không được xóa nhầm giao dịch đang processing.

## 10. Thiết kế theo loại ứng dụng

### 10.1. Web app có backend hoặc BFF

Đây là nơi dễ quản lý nhiều transaction nhất vì backend có thể lưu transaction store tập trung. Mỗi authorization request tạo một state riêng và một record riêng, được gắn với browser session context. Cookie phiên dùng Secure, HttpOnly và SameSite theo response mode.

Callback tra cứu theo state, kiểm tra binding và atomically claim record trước khi đổi code. Backend giữ verifier và token; browser không cần đọc các giá trị này. Sau khi đăng nhập, backend xoay session ID và áp dụng chính sách với những transaction khác còn pending.

Không dùng một session field như currentState hoặc currentCodeVerifier nếu field đó bị ghi đè khi tab khác bắt đầu đăng nhập. Dùng transaction table/store có khóa riêng và TTL.

### 10.2. Single-page application

SPA là public client, không thể giữ client secret. Mỗi tab cần transaction độc lập, thường được lưu theo state trong sessionStorage hoặc được quản lý bởi BFF. Không dùng một key duy nhất như oauth_state hoặc pkce_verifier cho toàn bộ origin.

Nếu dùng sessionStorage, lưu record riêng cho từng state và xóa đúng record sau callback/hủy/hết hạn. Không coi sessionStorage là nơi chống XSS; script chạy cùng origin có thể đọc dữ liệu. Không đưa access token hoặc verifier vào URL.

Nếu nhiều tab cần chia sẻ phiên, cân nhắc BFF để transaction và token được lưu server-side. BFF cần quản lý callback atomic, cookie, CSRF và session rotation; kiến trúc BFF không tự động giải quyết xung đột hai tài khoản.

### 10.3. Mobile/native

Ứng dụng native có thể có nhiều yêu cầu đăng nhập đang chờ, ví dụ đăng nhập tài khoản công ty và kết nối một tài khoản đối tác. Mỗi yêu cầu cần state, verifier, nonce và issuer riêng. Lưu transaction trong bộ nhớ hoặc vùng lưu trữ bảo mật phù hợp, tra cứu callback bằng state và tiêu thụ một lần.

Dùng trình duyệt hệ thống và redirect URI gắn với ứng dụng. Khi app nhận deep link hoặc claimed HTTPS link, không lấy verifier của lần đăng nhập gần nhất; phải tìm đúng transaction theo state. Nếu app bị đóng rồi mở lại, chỉ khôi phục transaction còn hạn và có binding hợp lệ.

### 10.4. Dịch vụ và workload

Dịch vụ nền thường không có nhiều tab hoặc user agent; không nên dùng authorization code chỉ để mô phỏng tương tác người dùng. Với workload, dùng client credentials hoặc workload identity phù hợp.

Nếu một frontend bắt đầu authorization code flow thay mặt người dùng rồi backend tiếp tục xử lý, backend phải giữ transaction context và ràng buộc token với đúng user/session. Các yêu cầu service-to-service sau đó cần audience riêng và quyền phù hợp, không tái sử dụng transaction đăng nhập của browser.

## 11. Ví dụ thuật toán xử lý callback

Pseudocode dưới đây minh họa nguyên tắc tương quan và tiêu thụ transaction. Nó không thay thế thư viện OAuth/OIDC đã được kiểm chứng.

    function handleCallback(request):
        state = request.query["state"]
        if state is missing:
            reject()

        tx = transactionStore.find(hash(state))
        if tx is missing:
            reject()

        if tx.expiresAt <= now():
            transactionStore.markExpired(tx.id)
            reject()

        if tx.status != "pending":
            rejectDuplicateOrInProgress()

        if not matchesBrowserBinding(request, tx):
            reject()

        if not matchesExpectedIssuer(request, tx):
            reject()

        if not transactionStore.compareAndSet(
            tx.id, "pending", "processing"
        ):
            rejectDuplicateOrInProgress()

        try:
            tokens = exchangeCode(
                issuer = tx.issuer,
                tokenEndpoint = tx.tokenEndpoint,
                clientId = tx.clientId,
                redirectUri = tx.redirectUri,
                code = request.query["code"],
                codeVerifier = tx.codeVerifier
            )

            validateTokens(tokens, tx.issuer, tx.clientId, tx.nonce)
            establishSessionWithAccountPolicy(tokens, tx)
            transactionStore.markCompleted(tx.id)
        catch error:
            transactionStore.markFailed(tx.id)
            showSafeError()

Trong triển khai thực tế, cần xử lý riêng authorization error response, response mode query/form_post, callback parsing, issuer parameter, token endpoint authentication và lỗi mạng không rõ kết quả. Không ghi code, verifier, token hoặc secret vào log.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Một state dùng chung cho mọi tab | Callback ghi đè hoặc nhận nhầm giao dịch | State riêng, ngẫu nhiên cho từng transaction |
| Một PKCE verifier dùng chung | Code của tab này có thể bị đổi bằng verifier sai hoặc làm yếu ràng buộc | Verifier riêng cho từng giao dịch |
| Một nonce dùng chung | ID token của giao dịch khác có thể bị ghép nhầm | Nonce riêng và kiểm tra theo transaction |
| Lưu issuer toàn cục | Callback của provider này có thể dùng endpoint của provider khác | Lưu issuer/token endpoint trong từng transaction |
| Chọn transaction mới nhất | Callback đến sai thứ tự sẽ lấy nhầm verifier | Tra cứu chính xác bằng state |
| Không gắn state với browser session | Callback có thể bị đưa từ browser khác vào phiên hiện tại | Kiểm tra browser/session binding |
| Không tiêu thụ transaction nguyên tử | Callback đồng thời có thể đổi code nhiều lần | Atomic claim pending → processing |
| Xóa toàn bộ transaction khi một tab hủy | Làm hỏng đăng nhập hợp lệ ở các tab khác | Hủy đúng transaction |
| Không xử lý session rotation | Các callback đang chờ thất bại hoặc dùng binding cũ | Tách browser transaction context, migrate có kiểm soát hoặc hủy pending |
| Tab sau ghi đè tài khoản của tab trước | Phiên có thể đổi danh tính âm thầm | Chính sách principal/account switch rõ ràng |
| Dùng localStorage một key chung | Các tab ghi đè dữ liệu của nhau | Key theo transaction hoặc BFF server-side |
| Tin callback chỉ vì có code | Code injection/login CSRF | State, PKCE, nonce và issuer binding |

## 13. Checklist kiểm thử nhiều tab và nhiều giao dịch

- [ ] Hai tab bắt đầu đăng nhập gần như đồng thời tạo hai state khác nhau.
- [ ] Mỗi transaction có code verifier và nonce riêng.
- [ ] Callback B đến trước callback A vẫn lấy đúng transaction B.
- [ ] Callback A không thể lấy verifier, nonce hoặc issuer của transaction B.
- [ ] Callback không có state, state sai hoặc state hết hạn bị từ chối.
- [ ] Callback được gửi từ browser/session khác bị từ chối.
- [ ] Hai request callback cùng state chỉ một request claim transaction thành công.
- [ ] Callback lặp sau completed không đổi code lần nữa.
- [ ] Hủy tab A không làm mất transaction B.
- [ ] Transaction hết hạn được dọn mà không xóa transaction đang processing.
- [ ] Nhiều issuer được lưu riêng theo transaction; code chỉ gửi tới token endpoint đúng issuer.
- [ ] OIDC ID token được đối chiếu nonce của đúng transaction.
- [ ] Session rotation không vô tình làm callback còn pending vượt qua binding cũ hoặc thất bại ngoài dự kiến.
- [ ] Hai tab đăng nhập hai principal khác nhau không âm thầm ghi đè cùng một phiên.
- [ ] Không có state, verifier, nonce, code hoặc token trong log và URL sau khi xử lý.
- [ ] SPA không dùng một key web storage dùng chung; BFF/native transaction store có TTL và atomic consume.

## 14. Bài tập thực hành

1. Người dùng mở tab A và tab B, mỗi tab bắt đầu OIDC login. Vẽ hai transaction record và chỉ ra state, verifier, nonce, issuer và redirect URI của từng tab.
2. Callback B đến trước A. Giải thích vì sao không được lấy verifier từ transaction được tạo gần nhất và mô tả cách tra cứu đúng.
3. Hai callback cùng state đến đồng thời. Đề xuất trạng thái transaction và thao tác nguyên tử để chỉ một callback được đổi code.
4. Tab A bị hủy trong khi tab B đang chờ. Xác định dữ liệu nào cần xóa và dữ liệu nào phải giữ lại.
5. Người dùng đăng nhập Alice ở tab A và Bob ở tab B. Đề xuất chính sách để phiên không âm thầm đổi từ Alice sang Bob.
6. Callback A hoàn tất và session ID được xoay. Tab B quay lại với transaction binding cũ. So sánh cách dùng browser transaction context riêng, migrate pending transaction và hủy transaction còn lại.
7. Một SPA lưu state và verifier trong localStorage bằng hai key cố định. Phân tích race condition và đề xuất cấu trúc lưu theo transaction hoặc dùng BFF.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Authentication transaction | Một lần authorization/authentication đang chờ callback và token exchange |
| State | Giá trị ngẫu nhiên dùng để tìm và xác minh giao dịch callback |
| Code verifier | Bí mật tạm thời riêng của một giao dịch PKCE |
| Code challenge | Giá trị dẫn xuất từ verifier gửi ở authorization request |
| Nonce | Giá trị OIDC được kiểm tra trong ID token của đúng giao dịch |
| Browser/session binding | Liên kết transaction với browser context đã khởi tạo |
| Transaction store | Kho lưu các giao dịch đang chờ và trạng thái vòng đời |
| Atomic claim | Thao tác nguyên tử để chỉ một callback chuyển pending sang processing |
| Session rotation | Thay session identifier sau đăng nhập hoặc thay đổi đặc quyền |
| Login CSRF | Khiến trình duyệt nạn nhân hoàn tất đăng nhập vào tài khoản không mong muốn |
| Account switch | Chuyển phiên hiện tại sang một principal khác theo hành động có kiểm soát |

Khi hỗ trợ nhiều tab, hãy xem mỗi lần đăng nhập là một giao dịch độc lập từ lúc tạo state đến khi callback hoàn tất hoặc hết hạn. Tra cứu bằng state, giữ verifier và nonce riêng, gắn giao dịch với browser context, tiêu thụ callback nguyên tử và áp dụng chính sách tài khoản rõ ràng. Như vậy, thứ tự callback không còn quyết định nhầm dữ liệu hoặc danh tính của phiên.
