# Account linking và xác minh quyền sở hữu tài khoản

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, một người dùng có thể đăng nhập vào cùng một ứng dụng bằng nhiều nhà cung cấp danh tính (Identity Provider, IdP) hoặc nhiều tài khoản ở cùng một nhà cung cấp. **Account linking** cho phép liên kết các danh tính đã được xác minh với một tài khoản nội bộ để người dùng có thể sử dụng nhiều phương thức đăng nhập mà vẫn truy cập đúng hồ sơ và quyền của mình.

Liên kết tài khoản là thao tác bảo mật nhạy cảm: nếu ứng dụng gắn nhầm danh tính của người khác, kẻ tấn công có thể đăng nhập vào tài khoản nạn nhân hoặc chiếm quyền truy cập dữ liệu. Vì vậy, ứng dụng phải xác minh người dùng đang kiểm soát tài khoản hiện tại và tài khoản bên ngoài được liên kết. Không được tự động liên kết chỉ vì hai tài khoản có cùng địa chỉ email.

OAuth 2.0 cung cấp cơ chế ủy quyền; OpenID Connect (OIDC) bổ sung xác thực danh tính. Trong OIDC, ứng dụng dùng ID token đã xác minh để nhận diện danh tính từ issuer; access token được dùng để gọi resource server theo scope và audience phù hợp. Bài học này áp dụng cho web, SPA, mobile và dịch vụ nói chung, không phụ thuộc Java hoặc Spring Security.

## 1. Account linking giải quyết vấn đề gì?

Một ứng dụng có thể cho phép người dùng đăng nhập bằng tài khoản công ty, tài khoản đối tác hoặc một nhà cung cấp danh tính bên ngoài. Nếu mỗi lần đăng nhập tạo một hồ sơ nội bộ mới, cùng một người có thể có nhiều hồ sơ, dữ liệu bị phân mảnh và quyền truy cập khó quản lý.

Account linking tạo quan hệ giữa một tài khoản nội bộ và một hoặc nhiều danh tính bên ngoài đã được xác minh. Ví dụ, người dùng có thể liên kết tài khoản OIDC của tổ chức với tài khoản đăng nhập cá nhân để dùng một trong hai cách đăng nhập vào cùng hồ sơ.

Cần phân biệt ba thao tác:

| Thao tác | Ý nghĩa | Rủi ro chính |
|---|---|---|
| Account linking | Gắn một external identity vào tài khoản nội bộ hiện có | Gắn nhầm danh tính, account takeover |
| Account merging | Hợp nhất hai hồ sơ nội bộ thành một hồ sơ | Mất dữ liệu, sai quyền, vi phạm ranh giới tenant |
| Account recovery | Khôi phục quyền kiểm soát tài khoản khi mất phương thức đăng nhập | Kẻ tấn công lợi dụng quy trình khôi phục |

Linking không tự động đồng nghĩa với merging. Khi hai hồ sơ nội bộ đã tồn tại, ứng dụng cần một quy trình hợp nhất riêng có xác minh, kiểm tra xung đột dữ liệu, quyền và lịch sử kiểm toán. Không nên âm thầm gộp hai hồ sơ chỉ vì chúng có cùng email.

## 2. Định danh bên ngoài: dùng cặp issuer và subject

Trong OIDC, cặp **issuer (iss) và subject (sub)** là cơ sở nhận diện một chủ thể tại một OP. Issuer xác định nhà cung cấp danh tính; subject là định danh người dùng do issuer cấp.

Ví dụ hai ID token có thể chứa:

~~~json
{
  "iss": "https://login.corp.example",
  "sub": "user-83a91",
  "aud": "portal-client"
}
~~~

~~~json
{
  "iss": "https://accounts.partner.example",
  "sub": "user-83a91",
  "aud": "portal-client"
}
~~~

Dù sub giống nhau, hai danh tính vẫn khác nhau vì issuer khác nhau. Không dùng riêng sub làm khóa toàn cục. Một định danh bên ngoài thường được biểu diễn bằng cặp issuer và subject đã được xác minh:

~~~text
external_identity = (issuer, subject)
~~~

Một số OP dùng pairwise subject identifier, nghĩa là cùng người dùng có thể nhận sub khác nhau tùy client hoặc sector identifier. Ứng dụng không nên tự tìm cách suy ra hai subject là cùng người chỉ từ email, tên hiển thị hoặc dữ liệu hồ sơ.

Trong hệ thống nhiều tenant, cần xác định issuer và cấu hình kết nối theo tenant. Không dùng một issuer do người dùng tự khai báo để tạo identity link. Nếu cùng issuer được cấu hình theo nhiều provider connection hoặc tenant, mô hình dữ liệu cần lưu thêm connection/tenant context để phân biệt đúng phạm vi.

## 3. Email không đủ để chứng minh quyền sở hữu tài khoản

Email là thuộc tính hồ sơ có thể thay đổi, được tái cấp hoặc chưa được xác minh. Hai tài khoản có cùng email không có nghĩa chúng thuộc cùng một người hoặc người đang đăng nhập kiểm soát cả hai.

Các trường hợp có thể gây nhầm lẫn:

- Một provider trả email nhưng không xác nhận email đã được xác minh.
- Người dùng đổi email ở một provider nhưng email cũ vẫn được gán cho người khác.
- Một tổ chức tái sử dụng địa chỉ email của nhân viên đã nghỉ việc.
- Hai provider có quy tắc khác nhau về xác minh email.
- Một tài khoản dùng email làm tên đăng nhập nhưng không bảo đảm người dùng hiện tại kiểm soát hộp thư.
- Provider phát hành email alias hoặc địa chỉ email ẩn danh.

Claim email_verified=true có thể là tín hiệu hữu ích theo hợp đồng của provider, nhưng vẫn không thay thế việc xác minh quyền kiểm soát cả hai tài khoản trong một quy trình linking. Email cũng không phải khóa liên kết ổn định tương đương cặp issuer và subject.

**Nguyên tắc:** không tự động link hoặc merge chỉ dựa trên email trùng nhau. Hãy yêu cầu người dùng đăng nhập vào tài khoản nội bộ đang sở hữu và xác thực riêng tài khoản bên ngoài cần liên kết.

## 4. Xác minh quyền sở hữu hai tài khoản

Một quy trình an toàn cần có bằng chứng cho cả hai phía:

1. **Tài khoản nội bộ hiện tại:** người dùng đã đăng nhập vào đúng tài khoản đích và phiên đó được bảo vệ.
2. **Tài khoản bên ngoài:** người dùng hoàn tất một OIDC Authentication Request mới với provider mà họ muốn liên kết; client xác minh ID token và danh tính trả về.
3. **Ý định liên kết:** người dùng nhìn thấy provider/tài khoản sẽ được thêm và xác nhận thao tác.
4. **Ràng buộc giao dịch:** callback được gắn với đúng phiên nội bộ, state, issuer, redirect URI, nonce và PKCE verifier của giao dịch linking.
5. **Tính duy nhất:** external identity chưa được gắn với một tài khoản nội bộ khác theo ràng buộc dữ liệu.

Việc chỉ có phiên đăng nhập nội bộ không chứng minh người dùng sở hữu tài khoản bên ngoài. Ngược lại, chỉ xác thực thành công tại provider bên ngoài cũng không chứng minh người dùng được phép gắn danh tính đó vào một tài khoản nội bộ bất kỳ.

Với tài khoản có dữ liệu hoặc quyền nhạy cảm, ứng dụng nên yêu cầu xác thực lại tài khoản nội bộ gần thời điểm linking, chẳng hạn dùng max_age phù hợp và kiểm tra auth_time. Nếu policy cần mức assurance cao hơn, cần yêu cầu ngữ cảnh xác thực được provider cam kết và kiểm tra kết quả acr/amr theo hợp đồng. Không coi việc phiên ứng dụng vẫn còn hiệu lực là bằng chứng người dùng vừa xác thực lại.

## 5. Luồng linking với OIDC

Một luồng điển hình bắt đầu khi người dùng đang đăng nhập vào tài khoản nội bộ và chọn “Liên kết tài khoản”. Ứng dụng tạo một giao dịch riêng, chuyển người dùng đến provider bên ngoài và nhận callback. Sau khi xác minh danh tính bên ngoài, ứng dụng kiểm tra phiên nội bộ ban đầu và yêu cầu người dùng xác nhận.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Ứng dụng
    participant OP as OpenID Provider
    U->>APP: Đang đăng nhập tài khoản nội bộ
    U->>APP: Chọn Liên kết tài khoản ngoài
    APP->>APP: Tạo link transaction, state, nonce, PKCE
    APP->>U: Chuyển đến authorization endpoint
    U->>OP: Xác thực tài khoản bên ngoài
    OP->>U: Redirect callback với code và state
    U->>APP: Callback
    APP->>APP: Kiểm tra state, phiên và issuer
    APP->>OP: Đổi code với PKCE verifier
    OP->>APP: Token response và ID token
    APP->>APP: Xác minh ID token, iss, sub, aud, nonce
    APP->>U: Hiển thị danh tính sẽ liên kết
    U->>APP: Xác nhận
    APP->>APP: Kiểm tra xung đột và ghi liên kết nguyên tử
    APP->>U: Thông báo liên kết thành công
~~~

Trong thực tế, authorization request cần dùng response_type=code, client ID và redirect URI đã đăng ký. Client tạo state, nonce và PKCE verifier riêng cho lần linking. Nếu ứng dụng hỗ trợ nhiều issuer, transaction record phải lưu issuer dự kiến và callback cần có cơ chế issuer binding phù hợp.

Linking không cần yêu cầu scope API rộng nếu mục tiêu chỉ là xác thực danh tính. Chỉ yêu cầu openid và các scope/claim tối thiểu cần thiết. Không xin quyền truy cập dữ liệu bên ngoài như email, danh bạ hoặc lịch nếu chức năng linking không cần chúng.

## 6. Xác minh ID token trước khi tạo liên kết

ID token là tuyên bố xác thực của OP. Client chỉ được sử dụng iss và sub sau khi xác minh ID token theo OIDC.

Các kiểm tra tối thiểu:

- **Chữ ký:** xác minh chữ ký bằng khóa tin cậy của issuer, dùng thuật toán được cho phép.
- **Issuer (iss):** khớp chính xác issuer đã chọn và gắn với giao dịch.
- **Audience (aud):** chứa client ID của ứng dụng; kiểm tra azp khi áp dụng.
- **Thời hạn:** exp chưa hết hạn; kiểm tra các claim thời gian như iat theo policy.
- **Nonce:** khớp nonce đã lưu trong transaction record.
- **Subject (sub):** có mặt, hợp lệ và được lưu nguyên vẹn cùng issuer.
- **Authentication time:** kiểm tra auth_time khi request có max_age hoặc policy yêu cầu xác thực gần đây.
- **Authentication context:** kiểm tra acr/amr nếu policy linking yêu cầu mức assurance hoặc phương thức cụ thể.

Không chỉ giải mã payload JWT rồi tin claim. Việc giải mã không xác minh chữ ký hoặc issuer. Không lấy sub từ query string, form do người dùng nhập hoặc access token không có hợp đồng định danh phù hợp.

Nếu gọi UserInfo endpoint để lấy thuộc tính bổ sung, client gửi access token qua HTTPS theo đúng cơ chế và phải xác nhận sub trong UserInfo khớp với sub trong ID token đã xác minh. Dữ liệu UserInfo không được phép thay thế định danh đã xác minh hoặc tự động ghi đè thuộc tính nội bộ nhạy cảm.

## 7. Ràng buộc link transaction với phiên nội bộ

Đây là điểm đặc biệt quan trọng: callback của provider bên ngoài phải quay về đúng tài khoản nội bộ đã khởi tạo thao tác linking.

Transaction record có thể gồm:

| Trường | Mục đích |
|---|---|
| link_transaction_id | Định danh giao dịch linking |
| internal_account_id | Tài khoản nội bộ đích đã đăng nhập |
| internal_session_id | Phiên nội bộ khởi tạo thao tác |
| state | Đối chiếu authorization response |
| issuer | Provider dự kiến |
| client_id | Client registration sử dụng |
| redirect_uri | Callback đã đăng ký |
| code_verifier | PKCE verifier của giao dịch |
| nonce | OIDC nonce của giao dịch |
| created_at, expires_at | Thời gian tạo và hết hạn |
| status | pending, processing, confirmed, completed hoặc failed |

Bản ghi phải được lưu phía server hoặc trong vùng lưu trữ được bảo vệ phù hợp. Nó cần thời hạn ngắn và chỉ được tiêu thụ một lần. Khi callback đến, ứng dụng xác minh state, transaction status, session binding và issuer trước khi đổi code.

Không lấy internal_account_id từ tham số callback. Không để người dùng thay ID tài khoản trong request xác nhận để đổi tài khoản đích. Đích liên kết phải lấy từ transaction record được tạo trong phiên nội bộ đã xác thực.

Nếu phiên nội bộ hết hạn, người dùng đăng xuất hoặc đổi tài khoản trong lúc giao dịch đang chờ, client phải hủy hoặc yêu cầu khởi tạo lại giao dịch. Không được gắn danh tính bên ngoài vừa xác thực vào tài khoản nội bộ mới chỉ vì callback vẫn hợp lệ.

## 8. Chống CSRF, login CSRF và account-linking CSRF

Các tấn công CSRF có thể khiến trình duyệt của nạn nhân gửi yêu cầu liên kết mà họ không chủ ý. Login CSRF có thể khiến nạn nhân bị đăng nhập vào tài khoản của kẻ tấn công; trong bối cảnh linking, kẻ tấn công có thể tìm cách gắn danh tính do họ kiểm soát vào tài khoản nạn nhân.

Các kiểm soát cần có:

- Sinh state ngẫu nhiên cho từng giao dịch, lưu cùng phiên nội bộ và xác minh chính xác tại callback.
- Dùng PKCE S256 để ràng buộc authorization code với client khởi tạo.
- Dùng nonce riêng và xác minh trong ID token.
- Ràng buộc giao dịch với session nội bộ đã xác thực, không chỉ dựa vào cookie trình duyệt chung.
- Bảo vệ endpoint bắt đầu, xác nhận và hủy linking bằng CSRF protection phù hợp.
- Yêu cầu một hành động xác nhận rõ ràng sau khi hiển thị danh tính bên ngoài.
- Không thực hiện ghi liên kết chỉ vì callback đến; callback chỉ xác minh danh tính, còn thao tác link cần bước xác nhận theo policy.
- Xử lý giao dịch một lần và chống race condition.

State, PKCE và nonce giải quyết các rủi ro khác nhau. Không dùng một giá trị thay cho tất cả. Đặc biệt, PKCE không chứng minh người dùng có quyền gắn external identity vào tài khoản nội bộ; session binding và xác nhận linking vẫn cần thiết.

## 9. Kiểm tra xung đột và ràng buộc dữ liệu duy nhất

Trước khi ghi liên kết, ứng dụng phải kiểm tra external identity đã được gắn với tài khoản nào chưa. Cần có ràng buộc duy nhất ở tầng dữ liệu để hai yêu cầu đồng thời không thể gắn cùng một external identity vào hai tài khoản khác nhau.

Một mô hình khái niệm:

~~~text
ExternalIdentity
  id
  internal_account_id
  issuer
  subject
  provider_connection_id
  linked_at
  linked_by
  last_authenticated_at

UNIQUE(provider_connection_id, issuer, subject)
~~~

Khóa duy nhất cụ thể phụ thuộc mô hình multi-tenant và cách provider connection được định danh. Nếu issuer là định danh toàn cục trong hệ thống, cặp issuer và subject có thể đủ; nếu cùng issuer được cấu hình ở nhiều tenant hoặc connection, cần thêm phạm vi tương ứng.

Quy trình ghi cần có tính nguyên tử:

1. Bắt đầu transaction dữ liệu.
2. Kiểm tra tài khoản nội bộ đích vẫn tồn tại và người dùng còn quyền thay đổi.
3. Kiểm tra external identity chưa gắn với tài khoản khác.
4. Kiểm tra tài khoản nội bộ chưa có một liên kết xung đột theo policy.
5. Ghi association và audit event trong cùng transaction.
6. Commit; nếu ràng buộc duy nhất vi phạm, từ chối và yêu cầu quy trình xử lý xung đột.

Không dựa vào một lần kiểm tra trước khi ghi rồi bỏ qua race condition. Hai request đồng thời có thể cùng thấy identity chưa được link. Ràng buộc duy nhất và transaction dữ liệu là lớp bảo vệ cuối cùng.

## 10. Xử lý khi external identity đã thuộc tài khoản khác

Nếu cặp issuer và subject đã được liên kết với một tài khoản nội bộ khác, ứng dụng không nên tự động chuyển liên kết hoặc merge hồ sơ. Đây có thể là dấu hiệu người dùng chọn nhầm tài khoản, tài khoản bị chiếm quyền hoặc dữ liệu đã tồn tại từ trước.

Cách xử lý an toàn:

- Từ chối thao tác linking hiện tại.
- Hiển thị thông báo chung, không tiết lộ thông tin cá nhân của tài khoản đang sở hữu identity.
- Ghi audit event với mã lý do nội bộ, không ghi token hoặc dữ liệu xác thực nhạy cảm.
- Hướng người dùng đến quy trình account recovery hoặc hỗ trợ đã xác minh.
- Chỉ chuyển hoặc gỡ liên kết cũ khi chủ sở hữu tài khoản hiện tại được xác minh và policy cho phép.
- Không dùng email trùng nhau làm căn cứ tự động chuyển quyền sở hữu.

Thông báo có thể nói “Danh tính này không thể liên kết với tài khoản hiện tại; hãy dùng quy trình khôi phục hoặc liên hệ hỗ trợ”. Tránh tiết lộ email, tên hoặc ID của tài khoản khác vì thông tin đó có thể hỗ trợ dò tìm tài khoản.

## 11. Xác nhận ý định và thông báo cho người dùng

Sau khi xác minh provider identity, ứng dụng nên hiển thị thông tin đủ để người dùng nhận ra tài khoản sẽ được thêm, chẳng hạn tên provider và tên tài khoản đã được xác minh theo chính sách hiển thị. Không hiển thị token, subject nội bộ nhạy cảm hoặc dữ liệu không cần thiết.

Nội dung xác nhận nên làm rõ:

- Tài khoản bên ngoài nào sẽ được liên kết.
- Liên kết cho phép dùng tài khoản đó để đăng nhập vào hồ sơ nội bộ nào.
- Ứng dụng sẽ nhận hoặc lưu những thuộc tính nào.
- Quyền truy cập API nào được yêu cầu nếu có.
- Người dùng có thể gỡ liên kết ở đâu và điều gì xảy ra sau khi gỡ.
- Liên kết không tự động chia sẻ mọi dữ liệu từ provider nếu không có scope/consent tương ứng.

Việc hiển thị xác nhận giúp người dùng nhận ra lựa chọn sai hoặc provider không mong muốn. Với tài khoản rủi ro cao, có thể yêu cầu xác thực lại nội bộ ngay trước thao tác xác nhận cuối cùng.

## 12. Gỡ liên kết (unlink) và bảo vệ khả năng khôi phục

Unlink là xóa quan hệ giữa external identity và tài khoản nội bộ. Đây không phải thao tác logout, token revocation hoặc xóa tài khoản tại provider.

Trước khi cho phép unlink, ứng dụng cần kiểm tra người dùng còn phương thức đăng nhập hoặc khôi phục khác hay không. Nếu external identity là phương thức duy nhất, gỡ liên kết có thể khiến người dùng mất quyền truy cập vĩnh viễn.

Các bước nên thực hiện:

1. Xác thực người dùng đang thao tác trên đúng tài khoản nội bộ.
2. Hiển thị rõ identity sẽ được gỡ.
3. Kiểm tra có phương thức đăng nhập/khôi phục khác còn hoạt động.
4. Yêu cầu xác thực lại nếu policy yêu cầu.
5. Xóa association bằng transaction dữ liệu và ghi audit event.
6. Thu hồi token hoặc grant liên quan nếu ứng dụng đang giữ chúng và policy yêu cầu.
7. Thông báo cho người dùng và ghi nhận kết quả.

Không xóa tài khoản tại IdP khi người dùng chỉ yêu cầu unlink. Không tự động thu hồi toàn bộ phiên ứng dụng nếu policy không yêu cầu; unlink, logout và revoke là các thao tác riêng. Nếu provider hỗ trợ thông báo sự kiện hoặc thu hồi grant, cần thực hiện theo hợp đồng và ghi nhận trạng thái thành công/thất bại.

## 13. Audit, thông báo và phát hiện hành vi bất thường

Account linking thay đổi các phương thức có thể dùng để truy cập tài khoản, vì vậy cần audit rõ ràng. Nhật ký nên ghi:

- Internal account ID và external identity reference đã được bảo vệ hoặc mã hóa theo policy.
- Issuer/provider connection đã xác minh.
- Hành động link, unlink, từ chối hoặc xung đột.
- Thời điểm, request/correlation ID và kết quả.
- Phiên hoặc actor nội bộ đã khởi tạo hành động.
- Lý do policy hoặc mã lỗi nội bộ phù hợp.

Không ghi authorization code, access token, refresh token, ID token đầy đủ, PKCE verifier, session cookie hoặc bí mật xác thực. Nếu cần đối chiếu subject trong log, dùng tham chiếu đã giảm khả năng nhận diện hoặc cơ chế bảo vệ phù hợp.

Nên gửi thông báo bảo mật cho người dùng khi có identity mới được liên kết hoặc gỡ bỏ, đặc biệt với tài khoản nhạy cảm. Có thể yêu cầu người dùng xem lại hoạt động gần đây nếu xuất hiện linking bất thường, chẳng hạn từ thiết bị mới hoặc ngay sau khi khôi phục tài khoản.

## 14. Các tình huống tấn công và biện pháp phòng vệ

| Tình huống | Hậu quả | Biện pháp |
|---|---|---|
| Tự động link theo email trùng | Danh tính người khác có thể bị gắn vào tài khoản | Xác minh cả hai tài khoản; dùng issuer+sub |
| Không ràng buộc callback với phiên nội bộ | External identity có thể gắn vào tài khoản sai | Transaction record và session binding |
| Bỏ kiểm tra state | Callback giả hoặc bị tráo có thể được chấp nhận | State ngẫu nhiên, một lần, gắn phiên |
| Bỏ PKCE hoặc dùng verifier sai | Authorization code có thể bị đánh cắp/đổi sai | PKCE S256 theo từng giao dịch |
| Tin ID token chưa xác minh | Kẻ tấn công có thể giả mạo issuer/subject | Xác minh chữ ký và claim OIDC |
| Chỉ dùng sub mà bỏ iss | Hai provider có thể cấp cùng subject | Dùng cặp issuer và subject |
| Hai request link đồng thời | Một identity có thể bị gắn vào nhiều tài khoản | Unique constraint và transaction nguyên tử |
| Chuyển identity đã link sang tài khoản khác tự động | Chiếm quyền hoặc mất liên kết hợp lệ | Quy trình recovery có xác minh chủ sở hữu |
| Unlink phương thức cuối cùng | Người dùng mất quyền truy cập | Kiểm tra phương thức thay thế trước khi unlink |
| Log token hoặc callback URL | Rò rỉ thông tin xác thực | Redact log và loại bỏ code khỏi URL sau callback |

## 15. Áp dụng cho Web, SPA, Mobile và dịch vụ

### Web backend

Backend lưu session và link transaction phía server. Khi người dùng đang đăng nhập chọn link provider, backend tạo state, nonce, PKCE và gắn giao dịch với internal account/session. Callback được xử lý ở server, xác minh ID token và chỉ ghi liên kết sau bước xác nhận của người dùng.

Cookie phiên cần có thuộc tính bảo vệ phù hợp như Secure, HttpOnly và SameSite. Endpoint link/unlink cần CSRF protection và kiểm tra quyền tại server.

### SPA và BFF

SPA có thể khởi tạo Authorization Code + PKCE, nhưng không nên tự quyết định cuối cùng việc link tài khoản nhạy cảm chỉ bằng dữ liệu trong JavaScript. XSS có thể đọc hoặc thao tác transaction state. BFF có thể giữ transaction record, verifier và liên kết phiên ở server, đồng thời thực hiện xác minh token và ghi association.

Nếu không dùng BFF, backend vẫn cần xác minh kết quả OIDC và ràng buộc yêu cầu link với phiên nội bộ. Không tin một cờ frontend như linkConfirmed=true nếu không có xác thực server-side.

### Mobile

Mobile thường dùng trình duyệt hệ thống cho OIDC và quay lại ứng dụng qua app link/claimed HTTPS link hoặc URI scheme được cấu hình an toàn. Ứng dụng cần giữ transaction state, nonce và PKCE verifier theo từng lần link, ràng buộc với tài khoản nội bộ hiện tại và từ chối callback không thuộc giao dịch.

Nếu thiết bị bị mất hoặc người dùng chuyển tài khoản trong khi linking đang chờ, cần hủy giao dịch hoặc yêu cầu bắt đầu lại. Không gắn callback cũ vào phiên tài khoản mới.

### Dịch vụ và hệ thống nhiều tenant

Service-to-service client credentials đại diện cho workload, không tự chứng minh người dùng cuối sở hữu một tài khoản. Nếu dịch vụ thực hiện linking thay mặt người dùng, cần có delegated user context và một thành phần đáng tin cậy xác minh cả hai danh tính.

Trong hệ thống multi-tenant, association phải có ranh giới tenant rõ ràng. Không để external identity của tenant A được link vào tài khoản tenant B nếu policy không cho phép. Kiểm tra tenant từ phiên đã xác thực và provider connection đã cấu hình; không tin tenant ID do client tự gửi.

## 16. Ví dụ tổng hợp: liên kết tài khoản tổ chức với tài khoản cá nhân

Một nhân viên đang đăng nhập cổng nội bộ bằng tài khoản cá nhân. Họ muốn liên kết tài khoản OIDC do tổ chức cấp để lần sau có thể đăng nhập bằng SSO.

Cổng nội bộ tạo link transaction gắn với tài khoản cá nhân hiện tại, session ID, issuer tổ chức, redirect URI, state, nonce và PKCE verifier. Trình duyệt chuyển đến OP của tổ chức. Người dùng xác thực tại OP; callback trả code và state.

Backend tìm transaction theo state, xác minh session vẫn thuộc tài khoản cá nhân đã khởi tạo, kiểm tra issuer response và đổi code tại token endpoint của issuer đã lưu bằng PKCE verifier tương ứng. Backend xác minh chữ ký ID token, iss, aud, exp, nonce và sub. Nếu cần xác thực gần đây, backend kiểm tra auth_time.

Cổng nội bộ hiển thị tài khoản tổ chức sẽ được liên kết và yêu cầu người dùng xác nhận. Trước khi ghi, backend kiểm tra cặp issuer và sub chưa thuộc tài khoản nội bộ khác và thực hiện ghi trong transaction có unique constraint. Sau khi thành công, cổng ghi audit event và gửi thông báo cho người dùng.

Nếu cặp issuer-sub đã gắn với một tài khoản khác, hệ thống từ chối linking và chuyển sang quy trình recovery có xác minh. Không chuyển association chỉ vì email của hai tài khoản trùng nhau.

## 17. Checklist triển khai

Trước khi bật account linking, hãy xác nhận:

- [ ] Đã xác định rõ linking, merging và recovery là các quy trình khác nhau.
- [ ] External identity được định danh bằng issuer và subject đã xác minh, cùng tenant/provider connection khi cần.
- [ ] Không tự động link hoặc merge chỉ dựa trên email trùng nhau.
- [ ] Người dùng đang xác thực trong tài khoản nội bộ đích.
- [ ] Tài khoản bên ngoài được xác thực qua OIDC Authorization Code Flow và ID token hợp lệ.
- [ ] ID token được xác minh chữ ký, iss, aud, exp, nonce và các claim thời gian cần thiết.
- [ ] Link transaction lưu internal account/session, issuer, redirect URI, state, nonce và PKCE verifier.
- [ ] Callback được kiểm tra state, issuer, session binding, TTL và trạng thái một lần.
- [ ] Người dùng nhìn thấy danh tính sẽ liên kết và xác nhận rõ ràng.
- [ ] Có unique constraint và transaction nguyên tử để chống link trùng/race condition.
- [ ] Xung đột identity được xử lý bằng recovery có xác minh; không tự chuyển liên kết.
- [ ] Unlink kiểm tra phương thức đăng nhập/khôi phục thay thế.
- [ ] Audit và thông báo được ghi mà không lưu token hoặc bí mật.
- [ ] Backend/API thực thi policy; không chỉ dựa vào trạng thái frontend.
- [ ] Có kiểm thử CSRF, login CSRF, callback sai phiên, identity đã link, nhiều request đồng thời và unlink phương thức cuối cùng.

## 18. Những điểm cần ghi nhớ

- Account linking gắn external identity đã xác minh với một tài khoản nội bộ; account merging và recovery là các quy trình riêng.
- Trong OIDC, dùng cặp issuer (iss) và subject (sub) để định danh external identity; không dùng riêng sub hoặc email.
- Email trùng nhau không chứng minh quyền sở hữu hai tài khoản và không phải căn cứ tự động link.
- Phải xác minh cả tài khoản nội bộ đích và tài khoản bên ngoài; callback phải gắn với đúng session và transaction.
- ID token chỉ được tin sau khi xác minh chữ ký, issuer, audience, thời hạn, nonce và claim cần thiết.
- State, PKCE, nonce và session binding bổ sung cho nhau; không cơ chế nào thay thế toàn bộ các cơ chế còn lại.
- Kiểm tra xung đột bằng unique constraint và ghi liên kết nguyên tử để tránh race condition.
- Unlink cần bảo đảm người dùng còn phương thức đăng nhập/khôi phục; unlink không đồng nghĩa logout hoặc xóa tài khoản tại provider.
- Ghi audit và thông báo bảo mật, nhưng không lưu authorization code, token, verifier hoặc session cookie.

Khi thiết kế account linking, hãy xác định rõ tài khoản nội bộ nào là đích, issuer-sub nào đang được xác minh, phiên nào khởi tạo giao dịch và hệ thống sẽ xử lý thế nào nếu identity đã thuộc tài khoản khác. Những ràng buộc đó giúp liên kết danh tính đúng chủ sở hữu và tránh biến tính năng đăng nhập tiện lợi thành con đường chiếm quyền tài khoản.

