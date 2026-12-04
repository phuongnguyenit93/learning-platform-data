# Không tự động hợp nhất tài khoản chỉ vì email trùng

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này giải quyết tình huống một người đăng nhập bằng nhiều nhà cung cấp danh tính, hoặc một tài khoản ứng dụng đã tồn tại có cùng địa chỉ email với danh tính vừa nhận từ OIDC. **Email trùng không đủ để kết luận hai danh tính thuộc cùng một tài khoản và không phải căn cứ để tự động hợp nhất dữ liệu hoặc quyền truy cập.**

Ứng dụng cần phân biệt ba khái niệm:

- **Danh tính bên ngoài (external identity):** tài khoản người dùng do một OpenID Provider (OP) quản lý.
- **Liên kết danh tính (account linking):** gắn một external identity đã được xác minh vào một tài khoản nội bộ mà người dùng đang kiểm soát.
- **Hợp nhất tài khoản (account merging):** chuyển hoặc kết hợp dữ liệu, quyền, lịch sử và tài nguyên từ hai tài khoản nội bộ thành một tài khoản. Đây là thao tác riêng, có tác động lớn hơn linking.

Phạm vi là bảo mật giao thức và kiến trúc tổng quát, áp dụng cho web app, SPA, mobile/native và dịch vụ. Không sử dụng hướng dẫn riêng cho Java, Spring hay framework cụ thể.

Sau bài học, người học có thể:

- Giải thích vì sao định danh OIDC nên dựa trên cặp issuer và subject thay vì email.
- Phân biệt account linking với account merging.
- Hiểu giới hạn của claim email và email_verified.
- Thiết kế quy trình liên kết danh tính yêu cầu người dùng chứng minh quyền kiểm soát tài khoản hiện tại và danh tính mới.
- Xử lý xung đột khi một external identity đã gắn với tài khoản khác.
- Phòng chống login CSRF, account pre-hijacking, session swapping và các lỗi liên kết tài khoản.
- Thiết kế quy trình unlink, recovery, thông báo và kiểm toán.

## 2. Vì sao email trùng không chứng minh hai tài khoản là một?

Email thường được dùng làm tên đăng nhập hoặc thông tin liên hệ. Tuy nhiên, email không bảo đảm tính ổn định hoặc duy nhất toàn cục; địa chỉ có thể thay đổi hoặc được cấp lại cho người khác. Có nhiều lý do khiến hai bản ghi có cùng email nhưng không nên được tự động xem là một người:

- Người dùng có thể thay đổi địa chỉ email theo thời gian.
- Hộp thư có thể được cấp lại cho người khác sau khi chủ cũ rời tổ chức hoặc đóng tài khoản.
- Một địa chỉ có thể là email dùng chung, email nhóm hoặc alias do tổ chức quản lý.
- Các nhà cung cấp có quy tắc khác nhau về chuẩn hóa, xác minh và cập nhật email.
- Một OP có thể trả email chưa xác minh; OP khác có thể trả email_verified=true theo chính sách riêng của họ.
- Kẻ tấn công có thể đăng ký hoặc kiểm soát một tài khoản ở nhà cung cấp khác với email trùng email của nạn nhân.
- Email có thể thay đổi sau khi tài khoản đã được liên kết; điều đó không có nghĩa danh tính bên ngoài đã thay đổi.

Ví dụ: tài khoản nội bộ Alice được tạo bằng alice@example.com. Một người khác kiểm soát hộp thư đó sau khi địa chỉ được tổ chức cấp lại, rồi đăng nhập bằng một OP khác. Nếu ứng dụng tự động hợp nhất theo email, người mới có thể được cấp quyền truy cập vào dữ liệu của Alice.

Ngay cả khi cả hai OP trả email_verified=true, ứng dụng cũng không được mặc định hợp nhất. Claim này chỉ thể hiện OP đã xác minh địa chỉ email theo chính sách của chính OP đó. Nó không chứng minh hai tài khoản bên ngoài có cùng chủ sở hữu trong mọi thời điểm, cũng không chứng minh chủ sở hữu có quyền kế thừa dữ liệu của tài khoản nội bộ.

Email phù hợp để hiển thị, liên hệ hoặc hỗ trợ tìm tài khoản. Email không nên là khóa chính để liên kết external identity.

## 3. Định danh OIDC: issuer và subject

OIDC định danh người dùng bằng claim **sub** trong ID token. Subject là định danh duy nhất trong phạm vi issuer. Vì vậy, ứng dụng nên nhận diện một external identity bằng cặp:

    (iss, sub)

Trong đó:

- iss là issuer đã được ứng dụng cấu hình hoặc xác minh qua discovery.
- sub là subject do issuer phát hành trong ID token đã được xác minh.

Ví dụ:

    iss = https://login.example.com
    sub = 00u123abc

Một OP khác có thể trả cùng email nhưng iss khác hoặc sub khác. Đó là external identity khác cho tới khi người dùng thực hiện quy trình linking được ứng dụng chấp thuận.

### 3.1. Vì sao phải giữ cả issuer và subject?

Chỉ lưu sub là không đủ vì hai issuer có thể cùng phát hành giá trị subject giống nhau cho hai người khác nhau. Chỉ lưu iss cũng không đủ vì một issuer quản lý nhiều subject. Cặp issuer + subject phân biệt danh tính trong phạm vi trust đã xác lập.

Không lấy iss từ ID token chưa xác minh để tự chọn OP hoặc JWKS. Ứng dụng phải biết issuer mong đợi từ cấu hình/trust registry, xác minh chữ ký và kiểm tra iss trước khi sử dụng sub.

### 3.2. Subject public và pairwise

OIDC hỗ trợ public subject identifier và pairwise subject identifier. Với pairwise subject, cùng một người có thể nhận giá trị sub khác nhau ở các client hoặc sector khác nhau nhằm hạn chế việc liên kết hoạt động giữa các ứng dụng.

Do đó:

- Không giả định cùng một người luôn có cùng sub tại mọi client.
- Không cố nối các subject khác nhau chỉ vì email giống nhau.
- Nếu một tổ chức cần nhận diện người dùng xuyên nhiều client, phải có cơ chế định danh/federation được thiết kế và tin cậy riêng.
- Tuân thủ chính sách subject identifier của OP và không suy ra danh tính toàn cục ngoài phạm vi được cấp.

## 4. Phân biệt account linking và account merging

| Thuộc tính | Account linking | Account merging |
|---|---|---|
| Mục đích | Thêm một phương thức đăng nhập/danh tính ngoài cho tài khoản nội bộ hiện có | Kết hợp hai tài khoản nội bộ |
| Kết quả | Nhiều external identity cùng ánh xạ tới một principal nội bộ | Một principal nhận dữ liệu/quyền từ nhiều principal cũ |
| Bằng chứng cần có | Kiểm soát tài khoản nội bộ hiện tại và xác thực thành công với danh tính mới | Bằng chứng kiểm soát cả hai tài khoản, cùng xác nhận và quy trình xử lý dữ liệu |
| Tác động dữ liệu | Thường không chuyển dữ liệu nghiệp vụ | Có thể chuyển lịch sử, quyền, tài nguyên, sở hữu và quan hệ |
| Rủi ro chính | Gắn nhầm danh tính của kẻ tấn công vào tài khoản nạn nhân | Gộp nhầm dữ liệu, quyền hoặc danh tính của hai người |

Một người có thể liên kết tài khoản công ty và tài khoản đối tác vào cùng một tài khoản nội bộ nếu ứng dụng hỗ trợ và người dùng chứng minh quyền kiểm soát cả hai. Việc đó không tự động có nghĩa hệ thống nên hợp nhất hai tài khoản nội bộ chỉ vì chúng có cùng email.

Nếu sản phẩm cần tính năng merge, hãy thiết kế nó thành quy trình riêng có xác nhận rõ ràng, kiểm tra xung đột quyền sở hữu và khả năng phục hồi. Không âm thầm biến một lần đăng nhập OIDC thành thao tác merge.

## 5. Claim email và email_verified có ý nghĩa gì?

OIDC có thể trả các claim:

| Claim | Ý nghĩa | Giới hạn khi liên kết tài khoản |
|---|---|---|
| email | Địa chỉ email OP gắn với subject | Có thể thay đổi, thiếu, dùng chung hoặc được cấp lại |
| email_verified | OP khẳng định email đã được xác minh theo chính sách của OP | Không chứng minh hai issuer đang nói về cùng một chủ thể hoặc cùng quyền sở hữu tài khoản nội bộ |
| sub | Định danh subject trong phạm vi issuer | Phải được dùng cùng issuer; có thể là pairwise |
| iss | Issuer phát hành ID token | Phải khớp issuer đã được tin cậy |

email_verified=true là tín hiệu hữu ích về trạng thái xác minh email của OP. Nhưng ứng dụng không nên diễn giải nó thành “được phép truy cập tài khoản nội bộ có email này”. Một địa chỉ đã được xác minh ở thời điểm trước vẫn có thể được tái sử dụng hoặc thay đổi quyền kiểm soát sau đó.

Nếu ứng dụng cần chứng minh quyền kiểm soát một mailbox cho một tác vụ cụ thể, có thể thực hiện xác minh email riêng theo chính sách của ứng dụng. Tuy vậy, việc xác minh mailbox cũng không thay thế yêu cầu người dùng xác thực vào tài khoản nội bộ hiện có trước khi linking.

Không nên tự chuẩn hóa email bằng cách bỏ dấu chấm, bỏ phần +tag, thay đổi quy tắc chữ hoa/thường hoặc áp dụng quy tắc của một nhà cung cấp cho mọi domain. Các phép biến đổi này có thể làm hai địa chỉ khác nhau bị coi là một. Nếu cần so sánh email, dùng quy tắc chuẩn hóa có tài liệu rõ ràng và chỉ cho mục đích hiển thị/tra cứu phù hợp, không làm căn cứ duy nhất để gộp tài khoản.

## 6. Quy trình account linking an toàn

Một quy trình linking nên bắt đầu từ tài khoản nội bộ mà người dùng đã đăng nhập và đang kiểm soát.

### 6.1. Bước 1 — Xác thực tài khoản nội bộ hiện tại

Người dùng đăng nhập vào tài khoản nội bộ hiện có. Với thao tác nhạy cảm như thêm phương thức đăng nhập, ứng dụng nên yêu cầu xác thực lại hoặc step-up authentication theo chính sách, đặc biệt nếu phiên hiện tại đã tồn tại lâu.

Không cho phép một người chỉ đăng nhập bằng external identity mới rồi tự nhận tài khoản nội bộ có email trùng. Người dùng cần chứng minh quyền kiểm soát principal nội bộ trước.

### 6.2. Bước 2 — Tạo linking transaction riêng

Backend tạo transaction record gắn với:

- principal_id nội bộ đang đăng nhập.
- Browser/session context đã xác thực.
- Issuer/provider đã được cấu hình tin cậy.
- state, nonce và PKCE code_verifier riêng.
- Redirect URI và token endpoint của issuer đã chọn.
- Mục đích giao dịch là link_identity, không phải đăng nhập thông thường.
- Thời điểm tạo, thời hạn và trạng thái pending.

Không nhúng principal_id, verifier hoặc thông tin nhạy cảm vào state để client tự gửi lại. State nên là giá trị ngẫu nhiên opaque dùng tra cứu transaction server-side.

### 6.3. Bước 3 — Xác thực với OP mới

Client thực hiện OIDC Authorization Code Flow với PKCE. Authorization request dùng issuer đã được chọn từ danh sách tin cậy, redirect URI đã đăng ký và scope tối thiểu cần thiết, thường có openid. Chỉ xin email hoặc profile nếu giao diện linking thực sự cần hiển thị thông tin đó.

Người dùng đăng nhập tại OP. Ứng dụng không yêu cầu hoặc thu thập mật khẩu của OP.

### 6.4. Bước 4 — Xác minh callback và ID token

Khi callback trở về:

1. Tìm transaction bằng state và xác minh browser/session binding.
2. Kiểm tra transaction còn hạn, đang pending và chưa được xử lý.
3. Kiểm tra issuer của response theo cơ chế chống mix-up phù hợp nếu có nhiều OP.
4. Đổi code tại token endpoint đã gắn với transaction bằng PKCE verifier.
5. Xác minh ID token: chữ ký, thuật toán, iss, aud, azp khi cần, exp, iat và nonce.
6. Lấy sub từ ID token đã xác minh; không lấy subject từ query parameter hoặc UserInfo chưa kiểm chứng.
7. Nếu gọi UserInfo để hiển thị thông tin, xác minh sub của UserInfo khớp sub trong ID token.

Email có thể được hiển thị để người dùng nhận biết tài khoản vừa xác thực, nhưng không dùng nó để tự chọn principal nội bộ.

### 6.5. Bước 5 — Kiểm tra xung đột và ghi liên kết nguyên tử

Ứng dụng tra cứu external identity theo cặp (iss, sub):

- Nếu chưa được liên kết với principal nào, có thể tiếp tục sau khi người dùng xác nhận.
- Nếu đã liên kết với chính principal hiện tại, xử lý idempotent và thông báo rằng danh tính đã được thêm.
- Nếu đã liên kết với principal khác, từ chối linking. Không tự chuyển identity, không merge hai principal và không ghi đè liên kết hiện tại.

Việc kiểm tra và tạo mapping phải được thực hiện nguyên tử với ràng buộc duy nhất ở tầng lưu trữ. Hai yêu cầu linking đồng thời không được cùng tạo hai mapping trái quy tắc.

Ví dụ mô hình dữ liệu khái niệm:

    local_principal
      principal_id
      status

    external_identity
      issuer
      subject
      principal_id
      linked_at
      linked_by

    UNIQUE (issuer, subject)

Mỗi external identity chỉ được ánh xạ tới một principal theo chính sách này. Nếu sản phẩm có mô hình multi-tenant cho phép cùng một identity có quan hệ khác nhau trong các tenant, cần định nghĩa rõ ranh giới tenant và khóa duy nhất; không tự thêm tenant vào khóa chỉ để bỏ qua xung đột.

### 6.6. Bước 6 — Xác nhận, thông báo và kiểm toán

Trước khi hoàn tất, hiển thị rõ nhà cung cấp và thông tin nhận diện phù hợp để người dùng xác nhận. Sau khi liên kết thành công:

- Ghi audit event gồm principal, issuer, subject reference, thời điểm và kết quả.
- Thông báo tới kênh liên hệ đã đăng ký của tài khoản nội bộ nếu chính sách yêu cầu.
- Xóa transaction state, verifier và nonce sau khi hoàn tất.
- Không ghi authorization code, ID token, access token hoặc refresh token vào audit log.

Thông báo bảo mật giúp chủ tài khoản phát hiện việc một phương thức đăng nhập mới bị liên kết trái phép.

## 7. Xử lý khi email trùng nhưng tài khoản chưa liên kết

Giả sử người dùng đăng nhập bằng OP mới. ID token đã xác minh trả:

    iss = https://identity.partner.example
    sub = partner-user-884
    email = alex@example.com
    email_verified = true

Ứng dụng tìm thấy một tài khoản nội bộ có email alex@example.com, nhưng không có mapping (iss, sub).

Hành vi an toàn:

1. Không tự đăng nhập vào principal nội bộ chỉ dựa trên email.
2. Không tự gộp hồ sơ, dữ liệu hoặc quyền.
3. Có thể thông báo rằng email này đã được dùng và hướng dẫn người dùng đăng nhập vào tài khoản hiện có.
4. Sau khi người dùng xác thực tài khoản nội bộ hiện có, cho phép họ bắt đầu quy trình linking rõ ràng.
5. Nếu người dùng không còn truy cập tài khoản cũ, chuyển sang quy trình recovery có kiểm tra danh tính theo chính sách.

Không hiển thị quá nhiều thông tin về tài khoản hiện có cho người chưa xác thực. Thông báo lỗi cần tránh tiết lộ dữ liệu cá nhân hoặc tạo điều kiện dò tìm tài khoản.

## 8. Các kiểu tấn công liên quan đến account linking

### 8.1. Account pre-hijacking

Kẻ tấn công có thể tạo trước một tài khoản ở ứng dụng bằng email của nạn nhân, sau đó liên kết một external identity do kẻ tấn công kiểm soát. Khi nạn nhân đăng ký hoặc đăng nhập sau này, hệ thống có thể đưa họ vào tài khoản đã bị chuẩn bị trước.

Biện pháp:

- Không tự liên kết external identity theo email.
- Yêu cầu xác thực vào tài khoản nội bộ hiện có trước khi thêm identity.
- Không để người chưa xác minh mailbox hoặc chưa chứng minh quyền kiểm soát tài khoản chiếm chỗ định danh.
- Cung cấp recovery và cảnh báo khi có phương thức đăng nhập mới.

### 8.2. Login CSRF và identity injection

Kẻ tấn công có thể khởi tạo OIDC flow bằng tài khoản của chính mình rồi khiến trình duyệt nạn nhân hoàn tất callback đó. Nếu ứng dụng không ràng buộc callback với transaction và browser session, identity của kẻ tấn công có thể bị gắn vào phiên nạn nhân.

Biện pháp:

- State ngẫu nhiên, kiểm tra theo transaction và browser/session binding.
- PKCE S256 riêng cho mỗi transaction.
- Nonce riêng và xác minh trong ID token.
- Chỉ cho phép linking khi transaction được khởi tạo từ phiên đã xác thực principal nội bộ.
- Callback chỉ hoàn tất một lần bằng thao tác nguyên tử.

### 8.3. Session swapping

Nếu ứng dụng dùng trạng thái toàn cục như current_user hoặc pending_provider, một tab có thể ghi đè transaction của tab khác. Người dùng có thể vô tình liên kết identity vào sai principal.

Biện pháp:

- Lưu principal ID, issuer, state, nonce và verifier theo từng transaction.
- Callback tìm transaction chính xác bằng state.
- Xác minh principal/session binding vẫn còn hiệu lực trước khi commit.
- Không chọn principal theo email hoặc transaction mới nhất.

### 8.4. Issuer mix-up và provider substitution

Nếu client hỗ trợ nhiều OP nhưng không gắn issuer với transaction, code từ OP A có thể bị gửi tới token endpoint của OP B hoặc token được xác minh theo khóa sai.

Biện pháp:

- Chỉ cho phép issuer đã được phê duyệt.
- Lưu issuer và token endpoint trong transaction.
- Kiểm tra issuer response theo RFC 9207 khi được hỗ trợ hoặc dùng redirect URI riêng theo issuer.
- Xác minh iss của ID token đúng issuer mong đợi.
- Không cho email domain tự động chọn issuer nếu không có quy trình discovery/federation được tin cậy.

### 8.5. External identity đã thuộc tài khoản khác

Kẻ tấn công có thể cố liên kết một identity đã được dùng ở principal khác. Hệ thống không được chuyển mapping chỉ vì email trùng hoặc vì một request mới đã xác thực thành công.

Biện pháp:

- Ràng buộc duy nhất (iss, sub) ở tầng dữ liệu.
- Khi phát hiện xung đột, từ chối và hướng tới quy trình recovery có kiểm soát.
- Không tiết lộ principal đang sở hữu identity cho người chưa được phép.
- Ghi nhận sự kiện xung đột để giám sát.

## 9. Unlink và khôi phục tài khoản

Liên kết danh tính cần có vòng đời đầy đủ. Người dùng có thể muốn gỡ một OP, thay đổi phương thức đăng nhập hoặc khôi phục tài khoản khi mất quyền truy cập.

Trước khi unlink:

- Yêu cầu người dùng xác thực lại hoặc step-up nếu thao tác có rủi ro cao.
- Kiểm tra tài khoản còn ít nhất một phương thức đăng nhập hoặc recovery hợp lệ.
- Cảnh báo nếu việc gỡ identity sẽ khiến tài khoản không thể đăng nhập.
- Xác nhận rõ identity/issuer nào sẽ bị gỡ.
- Thực hiện thay đổi nguyên tử và ghi audit event.
- Thông báo cho người dùng theo chính sách bảo mật.

Nếu identity bị gỡ, ứng dụng cần quyết định có thu hồi token của OP hay chỉ xóa mapping nội bộ. Hai hành động này khác nhau: xóa mapping không nhất thiết thu hồi token đã phát hành; thu hồi token không nhất thiết xóa phiên nội bộ. Cần áp dụng chính sách session/token riêng và không giữ credential không còn cần thiết.

Không cho phép người dùng unlink identity đang được dùng trong giao dịch hiện tại nếu điều đó làm trạng thái phiên không nhất quán. Có thể yêu cầu đăng nhập lại bằng phương thức khác trước khi hoàn tất.

## 10. Account merge là quy trình riêng

Nếu hai tài khoản nội bộ thực sự thuộc cùng một người và sản phẩm cần hợp nhất, quy trình merge cần nhiều kiểm soát hơn linking:

1. Người dùng đăng nhập và chứng minh quyền kiểm soát cả hai tài khoản.
2. Xác định principal chính và principal sẽ được hợp nhất.
3. Liệt kê dữ liệu, tài nguyên, quyền, subscription, lịch sử và quan hệ sẽ chuyển.
4. Phát hiện xung đột sở hữu, tenant, vai trò và chính sách retention.
5. Yêu cầu xác nhận rõ ràng trước khi commit.
6. Thực hiện chuyển dữ liệu theo transaction hoặc quy trình có thể phục hồi.
7. Vô hiệu hóa hoặc đánh dấu principal cũ theo chính sách, không xóa dấu vết kiểm toán.
8. Gửi thông báo và lưu audit record đầy đủ.

Không dùng email trùng làm điều kiện tự động kích hoạt merge. Không coi việc xác thực thành công với một OP là bằng chứng người dùng kiểm soát hai tài khoản nội bộ.

## 11. Áp dụng theo kiến trúc

### 11.1. Web app có backend hoặc BFF

Backend là nơi phù hợp để quản lý transaction linking và mapping (iss, sub). Backend giữ principal_id, state, nonce, PKCE verifier và issuer trong transaction store server-side. Cookie phiên dùng Secure, HttpOnly và SameSite phù hợp.

Callback phải kiểm tra state, browser binding, issuer và ID token trước khi tạo mapping. Dùng unique constraint để ngăn cùng một external identity bị gắn đồng thời vào hai principal. Không dùng email làm khóa join giữa bảng user nội bộ và bảng external identity.

### 11.2. SPA

SPA là public client và cần authorization code với PKCE. Có thể lưu transaction riêng theo state trong sessionStorage, nhưng không dùng một key cố định dùng chung giữa các tab. XSS có thể đọc dữ liệu web storage; nếu yêu cầu bảo vệ cao, cân nhắc BFF giữ verifier và token phía server.

Quyết định liên kết phải được backend xác nhận với principal đang đăng nhập. Không để JavaScript tự gửi principal_id tùy ý rồi backend tin giá trị đó.

### 11.3. Mobile/native

Ứng dụng native dùng trình duyệt hệ thống, authorization code với PKCE và redirect URI gắn với ứng dụng. Mỗi thao tác linking có state, nonce và verifier riêng. Callback được đối chiếu với transaction lưu an toàn và phiên tài khoản nội bộ đang hoạt động.

Nếu ứng dụng bị đóng rồi mở lại, chỉ khôi phục transaction còn hạn và có binding hợp lệ. Không lấy email từ deep link hoặc dữ liệu local để quyết định principal cần liên kết.

### 11.4. Dịch vụ và workload

Dịch vụ backend có thể quản lý external identity mapping thay cho frontend. Service-to-service không nên tự hợp nhất danh tính người dùng theo email trong payload. Nếu cần truyền danh tính, dùng subject và issuer đã được xác minh, đồng thời giữ tenant context theo trust policy.

Với multi-tenant, không suy ra tenant chỉ từ phần domain email. Tenant membership phải được xác định từ cấu hình tổ chức, claim/authorization context đã được tin cậy hoặc quy trình invitation/approval. Một email thuộc domain công ty không tự động chứng minh người dùng có quyền vào mọi tenant của công ty.

## 12. Mô hình dữ liệu và quy tắc xử lý

Một mô hình tối thiểu có thể gồm:

| Bảng/đối tượng | Trường chính | Vai trò |
|---|---|---|
| Principal | principal_id, status, created_at | Tài khoản nội bộ |
| External identity | issuer, subject, principal_id, linked_at | Mapping từ OIDC identity sang principal |
| Contact email | principal_id, email, verified_at, source | Email liên hệ, tách khỏi khóa định danh |
| Linking transaction | transaction_id, principal_id, issuer_id, state_hash, nonce, verifier, expires_at, status | Giao dịch linking đang chờ |
| Audit event | principal_id, event_type, identity_reference, timestamp, result | Theo dõi linking/unlink/merge |

Các quy tắc:

- External identity được tra cứu bằng issuer + subject đã xác minh.
- Email được lưu như thuộc tính liên hệ, không phải khóa liên kết.
- Một external identity không được gắn với nhiều principal nếu sản phẩm không có mô hình chia sẻ danh tính được thiết kế rõ ràng.
- Thao tác kiểm tra và insert mapping phải nguyên tử.
- Không cập nhật mapping hiện có khi email đổi.
- Không xóa audit trail khi unlink hoặc merge.

Pseudocode khái niệm:

    function linkIdentity(currentPrincipal, verifiedIdToken, transaction):
        require transaction.intent == "link_identity"
        require transaction.principalId == currentPrincipal.id
        require transaction.status == "processing"
        require transaction.notExpired()

        claims = verifyOidcIdToken(
            token = verifiedIdToken,
            expectedIssuer = transaction.issuer,
            expectedClientId = transaction.clientId,
            expectedNonce = transaction.nonce
        )

        identity = (claims.iss, claims.sub)

        atomically:
            existing = findExternalIdentity(identity)

            if existing belongs to currentPrincipal:
                return ALREADY_LINKED

            if existing belongs to another principal:
                return CONFLICT

            insertExternalIdentity(
                issuer = claims.iss,
                subject = claims.sub,
                principalId = currentPrincipal.id
            )

            writeAuditEvent("identity_linked")

        return LINKED

Đây là pseudocode mô tả các ràng buộc nghiệp vụ. Việc xác minh chữ ký, issuer, audience, thời hạn, nonce, transaction và session phải được thực hiện bằng thư viện OIDC đáng tin cậy.

## 13. Checklist bảo mật account linking

- [ ] Không tự động hợp nhất hoặc liên kết tài khoản chỉ vì email trùng.
- [ ] Dùng cặp issuer + subject từ ID token đã xác minh làm định danh external identity.
- [ ] Issuer đến từ cấu hình/trust registry; không lấy từ token chưa xác minh hoặc email domain tùy ý.
- [ ] Kiểm tra chữ ký, thuật toán, iss, aud, azp khi cần, exp, iat và nonce.
- [ ] Nếu gọi UserInfo, claim sub phải khớp ID token.
- [ ] email_verified chỉ được xem là claim theo chính sách OP, không phải quyền truy cập tài khoản nội bộ.
- [ ] Người dùng phải đăng nhập vào principal nội bộ trước khi bắt đầu linking.
- [ ] Với linking nhạy cảm, yêu cầu re-authentication hoặc step-up.
- [ ] Mỗi linking transaction có state, nonce, PKCE verifier và issuer riêng.
- [ ] Transaction được gắn với principal/session và callback chỉ được xử lý một lần.
- [ ] External identity đã thuộc principal khác bị từ chối; không tự chuyển mapping.
- [ ] (issuer, subject) có ràng buộc duy nhất theo mô hình dữ liệu.
- [ ] Email được lưu tách khỏi khóa định danh; không dùng quy tắc chuẩn hóa email tùy tiện.
- [ ] Unlink kiểm tra phương thức đăng nhập/recovery còn lại và ghi audit event.
- [ ] Account merge là quy trình riêng có xác minh hai tài khoản, kiểm tra dữ liệu và xác nhận.
- [ ] Không ghi authorization code, ID token, access token, refresh token hoặc verifier vào log.
- [ ] Có thông báo bảo mật khi identity được liên kết hoặc gỡ bỏ.

## 14. Bài tập thực hành

1. Một tài khoản nội bộ và một ID token từ OP khác có cùng email, email_verified=true. Giải thích vì sao không được tự động hợp nhất.
2. Hai OP phát hành cùng sub nhưng iss khác nhau. Chứng minh vì sao chỉ dùng sub làm khóa external identity sẽ gây nhầm lẫn.
3. Một user đã đăng nhập vào tài khoản nội bộ A rồi bắt đầu linking OP mới. Hãy liệt kê các trường phải lưu trong linking transaction và các bước xác minh callback.
4. External identity (iss, sub) đã được liên kết với principal B nhưng người dùng đang đăng nhập principal A. Xác định phản hồi an toàn và quy trình recovery phù hợp.
5. Một SPA lưu currentPrincipalId trong localStorage rồi gửi giá trị đó khi callback. Phân tích nguy cơ và thiết kế lại để backend lấy principal từ phiên đã xác thực.
6. Một người dùng muốn gỡ OP duy nhất đang cho phép đăng nhập vào tài khoản. Đề xuất các kiểm tra trước khi unlink.
7. Một tổ chức có nhiều tenant dùng chung email domain. Giải thích vì sao domain email không tự chứng minh tenant membership.
8. Phân biệt linking hai external identity vào một principal với merge hai principal nội bộ; nêu bằng chứng và tác động dữ liệu của từng quy trình.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| External identity | Danh tính do một issuer/OP quản lý |
| Issuer (iss) | Định danh OP phát hành ID token |
| Subject (sub) | Định danh người dùng trong phạm vi issuer |
| Account linking | Gắn external identity vào principal nội bộ đã tồn tại |
| Account merging | Hợp nhất dữ liệu/quyền của hai tài khoản nội bộ |
| email_verified | Claim OP xác nhận email đã được xác minh theo chính sách của OP |
| Pairwise subject | Subject identifier khác nhau theo client/sector để giảm khả năng liên kết chéo |
| Login CSRF | Khiến browser hoàn tất đăng nhập bằng identity không mong muốn |
| Account pre-hijacking | Chuẩn bị hoặc chiếm chỗ tài khoản trước khi chủ thể hợp lệ sử dụng |
| Session swapping | Gắn nhầm kết quả xác thực vào phiên hoặc principal khác |
| Identity mapping | Bản ghi ánh xạ issuer + subject tới principal nội bộ |
| Recovery | Quy trình khôi phục quyền kiểm soát tài khoản khi mất phương thức đăng nhập |

**Nguyên tắc thiết kế:** dùng issuer và subject đã xác minh để nhận diện external identity; dùng email như thông tin liên hệ; yêu cầu người dùng chứng minh quyền kiểm soát tài khoản hiện tại trước khi linking; và xử lý account merging như một quy trình riêng. Cách này ngăn email trùng trở thành con đường cấp nhầm quyền truy cập hoặc ghép dữ liệu của hai người khác nhau.
