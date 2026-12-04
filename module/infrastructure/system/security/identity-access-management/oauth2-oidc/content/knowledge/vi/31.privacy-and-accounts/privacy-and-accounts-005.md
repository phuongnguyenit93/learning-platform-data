# Account linking, account recovery và xác minh chủ sở hữu

Một người dùng có thể đăng nhập cùng một dịch vụ bằng nhiều phương thức: tài khoản nội bộ, tài khoản doanh nghiệp, hoặc danh tính từ một nhà cung cấp OpenID Connect (OIDC). Họ cũng có thể mất quyền truy cập vào một phương thức và cần khôi phục tài khoản. Những thao tác này ảnh hưởng trực tiếp đến quyền sở hữu dữ liệu và quyền kiểm soát phiên, nên cần được thiết kế như các giao dịch bảo mật có xác minh rõ ràng.

**Account linking** liên kết một danh tính bên ngoài với tài khoản đã tồn tại trong ứng dụng. **Account recovery** khôi phục khả năng truy cập khi người dùng mất phương thức đăng nhập hoặc yếu tố xác thực. **Ownership verification** xác minh người đang yêu cầu thực sự kiểm soát tài khoản hoặc phương thức danh tính cần liên kết hay khôi phục.

OAuth 2.0 cấp quyền truy cập tài nguyên; OIDC cung cấp thông tin xác thực danh tính cho client. Khi liên kết tài khoản, ứng dụng phải xác minh danh tính OIDC từ issuer tin cậy và ràng buộc danh tính đó với đúng tài khoản nội bộ. Một email giống nhau hoặc một tên hiển thị giống nhau không đủ để chứng minh hai tài khoản thuộc cùng một người.

Bài học áp dụng cho ứng dụng web, mobile và dịch vụ trong module OAuth 2.0/OIDC. Nội dung tập trung vào định danh ổn định, luồng liên kết và gỡ liên kết, phục hồi tài khoản, xác minh quyền sở hữu, chống account takeover và bảo vệ dữ liệu cá nhân.

Sau bài học, người học có thể:

- Phân biệt tài khoản ứng dụng với danh tính do OpenID Provider phát hành.
- Dùng cặp issuer và subject để định danh một OIDC identity ổn định.
- Thiết kế account linking yêu cầu xác minh cả tài khoản hiện tại và danh tính mới.
- Ngăn login CSRF, account swapping và liên kết danh tính vào nhầm tài khoản.
- Phân biệt khôi phục tài khoản tại ứng dụng với khôi phục tài khoản tại Identity Provider.
- Xây dựng recovery flow có kiểm soát rủi ro, thông báo và thu hồi phiên.
- Thiết kế unlink, merge và thay đổi phương thức đăng nhập mà không làm mất quyền kiểm soát tài khoản.
- Giảm rò rỉ thông tin cá nhân và nguy cơ dò tìm tài khoản trong các luồng hỗ trợ.

## 1. Tài khoản ứng dụng và danh tính OIDC

Một ứng dụng thường có bản ghi tài khoản nội bộ để lưu hồ sơ, dữ liệu nghiệp vụ, thiết lập và quan hệ quyền. Người dùng có thể đăng nhập vào tài khoản đó bằng một hoặc nhiều danh tính xác thực.

Ví dụ, cùng một tài khoản ứng dụng có thể liên kết với:

- Danh tính từ OpenID Provider của tổ chức.
- Danh tính từ nhà cung cấp đăng nhập bên ngoài.
- Một phương thức đăng nhập nội bộ do ứng dụng quản lý.
- Một phương thức xác thực bổ sung như passkey hoặc yếu tố MFA.

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
|---|---|
| Application account | Tài khoản nội bộ chứa dữ liệu và quyền trong dịch vụ |
| External identity | Danh tính do một issuer hoặc Identity Provider quản lý |
| Authentication method | Phương thức người dùng dùng để chứng minh quyền truy cập, ví dụ mật khẩu, passkey hoặc đăng nhập liên kết |

Một external identity có thể được dùng để đăng nhập vào application account. Nó không nhất thiết là toàn bộ tài khoản ứng dụng. Nếu người dùng gỡ một identity, dữ liệu và quyền trong application account vẫn có thể tồn tại; ứng dụng phải bảo đảm người dùng còn một phương thức đăng nhập hợp lệ trước khi cho phép unlink.

### 1.1. Dùng issuer và subject làm khóa định danh

Trong OIDC, ID token chứa claim iss (issuer) và sub (subject). Cặp giá trị này xác định chủ thể trong phạm vi issuer:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-7f3a91",
  "aud": "web-client-123",
  "exp": 1796400000
}
~~~

Ứng dụng nên lưu external identity bằng cặp issuer và subject đã được xác minh. Ví dụ khóa logic:

~~~text
external_identity_key = (issuer, subject)
~~~

Không dùng riêng sub làm khóa toàn cục vì hai issuer khác nhau có thể cấp cùng một chuỗi subject cho hai người khác nhau. Cũng không dùng email, tên hiển thị hoặc số điện thoại làm định danh chính nếu issuer không bảo đảm chúng ổn định và duy nhất.

Một số issuer hỗ trợ pairwise subject identifier, nghĩa là cùng một người có thể nhận sub khác nhau ở các client hoặc sector khác nhau. Ứng dụng không nên tự ghép các subject này chỉ vì hồ sơ có email hoặc tên giống nhau. Nếu cần liên kết giữa các danh tính, phải có một quy trình xác minh riêng được kiểm soát.

### 1.2. Xác minh ID token trước khi dùng danh tính

Client chỉ được tin claim sau khi xác minh ID token theo OIDC. Các kiểm tra cơ bản gồm:

- Chữ ký hợp lệ theo khóa tin cậy của issuer.
- iss khớp chính xác issuer đã cấu hình cho giao dịch.
- aud chứa client ID của ứng dụng.
- exp còn hiệu lực và các điều kiện thời gian khác phù hợp.
- nonce khớp với giao dịch xác thực đã khởi tạo.
- azp được kiểm tra theo quy tắc OIDC khi có nhiều audience.
- Các claim bổ sung được sử dụng theo đúng ngữ nghĩa và profile đã thỏa thuận.

Không chỉ giải mã payload rồi đọc sub. Một ID token hợp lệ về mặt chữ ký nhưng sai audience, sai nonce hoặc thuộc issuer khác không được dùng để liên kết danh tính.

Access token có mục đích gọi resource server. Không dùng access token thay ID token để xác định người dùng đăng nhập vào ứng dụng, trừ khi một giao thức/profile riêng quy định cách xác minh danh tính phù hợp.

### 1.3. Email không phải bằng chứng liên kết

Hai tài khoản có thể cùng hiển thị một địa chỉ email nhưng không nhất thiết thuộc cùng một chủ thể:

- Email có thể thay đổi hoặc được cấp lại cho người khác.
- Một số issuer không bảo đảm email luôn duy nhất.
- Claim email có thể chưa được xác minh.
- Email có thể là alias, địa chỉ dùng chung hoặc địa chỉ do tổ chức quản lý.
- Một email đã được xác minh ở issuer A không chứng minh người dùng đang kiểm soát tài khoản ở issuer B.

Claim email_verified chỉ có ý nghĩa theo hợp đồng và chính sách của issuer. Nó không thay thế việc xác minh danh tính OIDC hoặc xác minh quyền kiểm soát application account hiện tại.

Không tự động gộp hai application account chỉ vì email trùng nhau. Việc gộp dữ liệu tài khoản là một thao tác nghiệp vụ riêng, có tác động lớn hơn account linking và cần quy trình xác nhận, kiểm tra xung đột và audit riêng.

## 2. Account linking là giao dịch bảo mật

Account linking cho phép người dùng thêm một phương thức đăng nhập vào application account hiện tại. Ví dụ, người dùng đã đăng nhập bằng tài khoản nội bộ và muốn liên kết danh tính doanh nghiệp để lần sau dùng SSO.

Luồng an toàn cần xác minh hai phía:

1. Người dùng đang kiểm soát application account hiện tại.
2. Người dùng đang kiểm soát external identity muốn liên kết.
3. Yêu cầu liên kết được khởi tạo trong đúng phiên và đúng mục đích.
4. External identity chưa bị gắn với một application account khác theo chính sách uniqueness.
5. Người dùng xác nhận kết quả trước khi thay đổi dữ liệu liên kết.

Chỉ xác minh external identity là chưa đủ. Nếu attacker có thể dụ người dùng đăng nhập vào tài khoản của attacker rồi gắn danh tính đó vào application account của nạn nhân, họ có thể duy trì một con đường truy cập sau này.

### 2.1. Xác minh tài khoản hiện tại trước khi liên kết

Trước khi bắt đầu link flow, ứng dụng nên xác nhận người dùng có phiên hợp lệ và có quyền quản lý phương thức đăng nhập. Với thao tác nhạy cảm, yêu cầu reauthentication hoặc step-up authentication theo chính sách.

Ví dụ, ứng dụng có thể yêu cầu người dùng xác thực lại bằng passkey hoặc yếu tố đã đăng ký gần đây. Không coi một cookie phiên tồn tại lâu hoặc một trang settings đang mở là bằng chứng đủ cho thao tác liên kết.

Nếu OIDC ID token có auth_time, acr hoặc amr, ứng dụng có thể sử dụng chúng theo semantics và chính sách của issuer để đánh giá thời điểm, mức hoặc phương thức xác thực. Không suy diễn rằng một giá trị acr bất kỳ tương đương MFA; cần cấu hình mức xác thực được chấp nhận.

### 2.2. Tạo link transaction riêng

Khi người dùng chọn “Liên kết tài khoản”, ứng dụng tạo một transaction riêng với mục đích link identity. Transaction nên lưu:

- ID giao dịch nội bộ.
- Application account đang đăng nhập.
- Browser session hoặc ngữ cảnh ứng dụng khởi tạo.
- Issuer dự kiến và client ID.
- Redirect URI và token endpoint lấy từ cấu hình tin cậy.
- State, nonce và PKCE verifier nếu dùng Authorization Code Flow.
- Thời điểm tạo, thời hạn và trạng thái pending/consumed.
- Mục đích giao dịch là account linking, không phải login thông thường.

Không dùng chung state hoặc verifier của luồng đăng nhập thông thường cho thao tác linking. Không cho phép callback tự chọn application account đích bằng một tham số URL không được ràng buộc với transaction record.

### 2.3. Xác thực external identity

Ứng dụng mở Authorization Code Flow với PKCE qua external user-agent phù hợp. Authorization request cần yêu cầu scope openid và các claim tối thiểu cần thiết để xác minh danh tính.

Sau callback, ứng dụng:

1. Kiểm tra state khớp link transaction và session hiện tại.
2. Xác minh issuer response theo cấu hình và cơ chế hỗ trợ.
3. Đổi code bằng đúng redirect URI và PKCE verifier.
4. Xác minh ID token: chữ ký, iss, aud, exp, nonce và các điều kiện OIDC khác.
5. Lấy cặp issuer và subject từ ID token đã xác minh.
6. Kiểm tra external identity chưa thuộc application account khác.
7. Hiển thị danh tính sắp liên kết bằng thông tin tối thiểu, dễ nhận biết.
8. Yêu cầu xác nhận cuối cùng theo mức rủi ro và chính sách.

Ví dụ authorization request minh họa:

~~~text
response_type=code
client_id=web-client-123
redirect_uri=https://app.example.com/identity/link/callback
scope=openid
state=<unique-link-transaction-state>
nonce=<unique-oidc-nonce>
code_challenge=<base64url-sha256-verifier>
code_challenge_method=S256
~~~

Đây là request cho mục đích liên kết. Callback của nó không được tự động tạo một phiên đăng nhập mới hoặc thay thế tài khoản đang đăng nhập.

### 2.4. Kiểm tra xung đột và ghi liên kết nguyên tử

Trước khi lưu liên kết, kiểm tra:

- External identity chưa được liên kết với application account khác.
- Application account hiện tại còn active và chưa bị khóa.
- Link transaction vẫn pending, chưa hết hạn hoặc bị tiêu thụ.
- Người dùng vẫn đang trong đúng phiên đã khởi tạo.
- Chính sách tổ chức hoặc tenant cho phép issuer và identity này.
- Không có thao tác unlink, recovery hoặc merge đang xung đột.

Cần đặt ràng buộc uniqueness ở tầng dữ liệu để ngăn hai yêu cầu đồng thời cùng liên kết một external identity vào hai application account. Việc kiểm tra rồi ghi phải có tính nguyên tử hoặc được bảo vệ bằng transaction/constraint thích hợp.

Mô hình dữ liệu minh họa:

~~~text
ApplicationAccount
  account_id
  status
  created_at

ExternalIdentity
  identity_id
  issuer
  subject
  account_id
  linked_at
  verified_at

UNIQUE(issuer, subject)
~~~

Cấu trúc thật có thể khác, nhưng cặp issuer/subject cần được xử lý như một định danh duy nhất trong phạm vi mà ứng dụng hỗ trợ. Không dùng email làm khóa uniqueness thay thế cho external identity.

### 2.5. Xác nhận và thông báo

Sau khi liên kết thành công, ứng dụng nên hiển thị phương thức vừa thêm và gửi thông báo tới kênh liên hệ đã đăng ký trước đó. Thông báo nên cho người dùng biết:

- Một danh tính đăng nhập mới đã được liên kết.
- Thời điểm và loại issuer hoặc phương thức liên kết.
- Cách xem lại hoặc gỡ liên kết nếu họ không thực hiện thao tác.
- Cách báo cáo hoạt động đáng ngờ.

Không gửi token, authorization code hoặc dữ liệu xác thực trong thông báo. Nếu có dấu hiệu rủi ro cao, có thể yêu cầu xác nhận bổ sung hoặc tạm hoãn việc kích hoạt link theo chính sách.

## 3. Chống account linking attack

### 3.1. Login CSRF và link injection

Attacker tạo một authorization response cho danh tính của họ rồi gửi callback cho nạn nhân. Nếu ứng dụng chỉ kiểm tra ID token hợp lệ mà không kiểm tra state và transaction purpose, ứng dụng có thể gắn danh tính attacker vào tài khoản nạn nhân.

Cách phòng vệ:

- State ngẫu nhiên, riêng cho từng link transaction và gắn với phiên hiện tại.
- Transaction record xác định rõ account đích và purpose=link.
- PKCE để code chỉ được đổi bởi giao dịch giữ verifier.
- Nonce để ID token gắn với yêu cầu xác thực ban đầu.
- Xác minh issuer và redirect URI.
- Không cho callback login thông thường được sử dụng làm callback linking.
- Hiển thị xác nhận cuối cùng trước khi ghi liên kết.

### 3.2. Account swapping

Account swapping xảy ra khi external identity được liên kết nhầm vào application account khác do session context bị thay đổi, callback được xử lý ở phiên khác hoặc dữ liệu transaction bị ghi đè.

Ví dụ: người dùng A bắt đầu link flow; sau đó browser session đổi sang người dùng B; callback quay lại và ứng dụng dùng session mới để ghi liên kết. Nếu không ràng buộc transaction với session/account ban đầu, identity có thể được gắn nhầm.

Cách phòng vệ:

- Gắn link transaction với account ID và session ID đã xác thực.
- Kiểm tra phiên không thay đổi theo chính sách trước khi hoàn tất.
- Không lấy account ID đích từ callback hoặc client body.
- Dùng transaction record riêng cho mỗi lần liên kết.
- Tiêu thụ transaction một lần bằng thao tác nguyên tử.
- Yêu cầu reauthentication khi session có dấu hiệu thay đổi hoặc quá cũ.

### 3.3. Identity đã được liên kết ở tài khoản khác

Nếu external identity đã gắn với một application account, không tự động chuyển nó sang tài khoản mới chỉ vì người dùng chứng minh được quyền truy cập identity đó. Việc chuyển liên kết có thể là account takeover hoặc account merge trá hình.

Ứng dụng cần một quy trình chuyển đổi riêng, có xác minh quyền kiểm soát cả tài khoản cũ và tài khoản mới, đánh giá dữ liệu liên quan và thông báo tới các kênh đã đăng ký. Nếu không thể xác minh tài khoản cũ, chuyển sang quy trình hỗ trợ/recovery có kiểm soát thay vì tự động reassign identity.

### 3.4. Không tự động liên kết theo email

Không dùng email giống nhau để tự động link hai danh tính. Nếu sản phẩm muốn gợi ý tài khoản có thể liên quan, chỉ dùng email như một tín hiệu hiển thị và yêu cầu người dùng hoàn tất xác minh hai phía. Không tiết lộ rằng một email đã có tài khoản nếu điều đó tạo điều kiện account enumeration.

## 4. Unlink và quản lý phương thức đăng nhập

Gỡ liên kết cũng là thao tác nhạy cảm. Attacker có thể cố gỡ phương thức của chủ tài khoản rồi thay bằng danh tính của họ, hoặc người dùng có thể vô tình tự khóa mình khỏi tài khoản.

Trước khi unlink, ứng dụng nên:

- Xác minh người dùng hiện tại và yêu cầu reauthentication theo rủi ro.
- Kiểm tra tài khoản còn phương thức đăng nhập hoặc recovery hợp lệ khác.
- Giải thích ảnh hưởng của unlink tới SSO, dữ liệu và quyền truy cập.
- Kiểm tra external identity không phải phương thức duy nhất bắt buộc theo chính sách tổ chức.
- Ghi audit event và gửi thông báo tới kênh đã xác minh.

Không cho phép unlink phương thức cuối cùng nếu điều đó khiến tài khoản không thể truy cập hoặc không thể khôi phục, trừ khi có quy trình thay thế được xác minh và người dùng hiểu rõ hậu quả.

Unlink khỏi application account không nhất thiết đăng xuất người dùng khỏi Identity Provider. Nó cũng không nhất thiết thu hồi access token hoặc refresh token đã phát hành cho một client khác. Nếu ứng dụng có lưu token riêng, cần xử lý revocation và xóa credential theo chính sách; nếu cần kết thúc phiên SSO tại issuer, dùng luồng logout phù hợp.

### 4.1. Account linking khác account merging

| Thao tác | Ý nghĩa | Rủi ro chính |
|---|---|---|
| Account linking | Thêm một external identity làm phương thức truy cập cùng application account | Liên kết nhầm identity hoặc chiếm phiên |
| Unlinking | Gỡ một identity khỏi application account | Người dùng mất phương thức đăng nhập hoặc bị khóa tài khoản |
| Account merging | Hợp nhất hai application account và dữ liệu nghiệp vụ | Mất dữ liệu, xung đột quyền, chuyển nhầm tài sản |
| Account recovery | Khôi phục quyền truy cập vào một application account | Attacker vượt qua quy trình xác minh và chiếm tài khoản |

Không coi merge là bước phụ của link. Nếu hai application account đã tồn tại, việc hợp nhất có thể ảnh hưởng lịch sử giao dịch, quyền sở hữu, audit trail, tenant, subscription và dữ liệu pháp lý. Cần quy trình riêng để xác minh quyền trên cả hai tài khoản, xử lý xung đột và giữ khả năng truy vết.

## 5. Account recovery: khôi phục tài khoản ở đâu?

Trong hệ thống liên kết, cần phân biệt hai loại recovery:

**Identity Provider recovery:** Người dùng mất khả năng đăng nhập vào tài khoản tại issuer, ví dụ quên mật khẩu hoặc mất yếu tố MFA. Quy trình này do issuer quản lý. Ứng dụng relying party không nên tự đặt lại mật khẩu hoặc giả mạo recovery cho tài khoản bên ngoài.

**Application account recovery:** Người dùng vẫn có thể đăng nhập vào một issuer nhưng mất mọi phương thức được liên kết với application account, hoặc mất quyền truy cập vào tài khoản nội bộ. Quy trình này do ứng dụng quản lý và phải xác minh quyền sở hữu application account.

Ví dụ, nếu nhân viên không thể đăng nhập vào Identity Provider của công ty, ứng dụng relying party nên chuyển họ tới quy trình hỗ trợ của tổ chức. Nếu người dùng mất điện thoại chứa passkey của ứng dụng nhưng vẫn còn một recovery method đã đăng ký, ứng dụng có thể dùng quy trình recovery riêng để khôi phục phương thức đăng nhập.

### 5.1. Xác định mức độ rủi ro

Recovery thường là mục tiêu hấp dẫn của attacker vì nó có thể vượt qua MFA hoặc thay đổi các phương thức đăng nhập. Trước khi chấp nhận recovery, đánh giá:

- Tài khoản có quyền truy cập dữ liệu hoặc giao dịch nhạy cảm không?
- Người dùng còn phiên đăng nhập đáng tin cậy nào không?
- Có yếu tố xác thực đã đăng ký khác có thể dùng để xác minh không?
- Kênh recovery có mới được thay đổi hoặc có dấu hiệu bị chiếm quyền không?
- Yêu cầu đến từ thiết bị, vị trí hoặc hành vi bất thường không?
- Có yêu cầu đổi email, số điện thoại, MFA và mật khẩu cùng lúc không?
- Có hoạt động link/unlink hoặc thay đổi quyền gần đây không?

Một tín hiệu rủi ro không nhất thiết chứng minh gian lận, nhưng có thể yêu cầu bước xác minh mạnh hơn, trì hoãn thao tác hoặc chuyển sang hỗ trợ thủ công.

### 5.2. Phương thức recovery

Các phương thức có thể gồm:

- Recovery code được tạo trước, có entropy cao và người dùng lưu ở nơi an toàn.
- Passkey hoặc yếu tố xác thực dự phòng đã đăng ký.
- Xác minh qua kênh liên hệ đã được xác minh từ trước.
- Quy trình hỗ trợ có kiểm tra danh tính và bằng chứng theo chính sách.
- Khôi phục qua quản trị viên tổ chức đối với tài khoản doanh nghiệp, có audit và phân quyền rõ ràng.

Không dựa duy nhất vào kiến thức dễ đoán như ngày sinh, câu hỏi bí mật hoặc thông tin công khai. Không coi việc có quyền truy cập vào một hộp thư vừa được đổi trong cùng recovery flow là bằng chứng độc lập để khôi phục tài khoản.

Email hoặc SMS có thể hữu ích như một kênh xác minh, nhưng mức bảo đảm phụ thuộc nguy cơ chiếm hộp thư, SIM swap, forwarding và quy trình đổi thông tin liên hệ. Với tài khoản nhạy cảm, nên yêu cầu một yếu tố độc lập hoặc bước xác minh tăng cường.

### 5.3. Recovery code

Recovery code nên:

- Được tạo bằng bộ sinh số ngẫu nhiên mật mã.
- Có entropy đủ cao và không chứa thông tin cá nhân.
- Chỉ sử dụng một lần.
- Được lưu dạng hash ở phía server nếu cần đối chiếu, không lưu bản rõ.
- Có giới hạn số lần thử và cơ chế rate limiting.
- Bị vô hiệu sau khi dùng hoặc sau khi người dùng tạo bộ code mới.
- Không xuất hiện trong log, analytics hoặc email hỗ trợ.

Người dùng nên được hướng dẫn lưu recovery code ở nơi an toàn và tạo bộ mới nếu nghi ngờ bộ cũ bị lộ. Recovery code không nên được gửi lại ở dạng bản rõ sau khi đã tạo.

### 5.4. Xác minh qua kênh liên hệ

Nếu dùng email hoặc SMS:

1. Chỉ gửi tới địa chỉ hoặc số điện thoại đã được xác minh trước khi bắt đầu recovery.
2. Tạo token ngẫu nhiên, thời hạn ngắn và chỉ dùng một lần.
3. Lưu hash token ở server và ràng buộc với account, purpose, thời hạn.
4. Giới hạn số lần yêu cầu và thử xác minh.
5. Không thay đổi email/điện thoại chính trong cùng bước xác minh nếu kênh mới chưa được chứng minh độc lập.
6. Sau khi recovery thành công, thông báo tới các kênh cũ và mới theo chính sách.
7. Ghi audit event không chứa token hoặc mã bí mật.

Một link recovery nên dẫn tới HTTPS origin chính thức, không chuyển tiếp qua domain không tin cậy và không chứa thông tin nhạy cảm ngoài token ngẫu nhiên cần thiết. Trang recovery cần chống open redirect và không tải script bên thứ ba không cần thiết.

### 5.5. Hỗ trợ thủ công

Một quy trình support có thể cần thiết khi người dùng mất toàn bộ yếu tố. Nhân viên hỗ trợ không nên chỉ dựa vào tên, email, số điện thoại hoặc thông tin dễ tìm trên mạng.

Quy trình nên có:

- Kịch bản xác minh nhất quán và phù hợp mức rủi ro.
- Phân tách người yêu cầu, người xét duyệt và người thực hiện thay đổi ở thao tác có tác động cao.
- Bằng chứng được thu thập tối thiểu và có thời hạn lưu rõ ràng.
- Audit đầy đủ người xử lý, thời điểm, lý do và kết quả.
- Cơ chế escalation khi có dấu hiệu tài khoản bị chiếm.
- Thông báo sau recovery và cơ hội báo cáo nếu người dùng không thực hiện.

Nhân viên hỗ trợ không được yêu cầu người dùng gửi mật khẩu, OTP, recovery code hoặc private key. Không có quy trình nội bộ nào nên cho phép nhân viên biết hoặc tái sử dụng bí mật xác thực của người dùng.

## 6. Hoàn tất recovery an toàn

Recovery không kết thúc ngay khi người dùng đặt lại một yếu tố. Ứng dụng cần xử lý các credential và phiên cũ có thể đã bị attacker kiểm soát.

Sau khi recovery thành công, cân nhắc:

1. Đặt lại hoặc đăng ký phương thức xác thực mới theo quy trình đã xác minh.
2. Thu hồi refresh token, grant hoặc session cũ theo chính sách.
3. Kết thúc các phiên khác nếu rủi ro cho thấy attacker có thể đang đăng nhập.
4. Yêu cầu đăng nhập lại trên thiết bị tin cậy.
5. Kiểm tra các identity đã liên kết và gỡ những liên kết được xác định là gian lận.
6. Yêu cầu xác nhận lại thông tin liên hệ mới qua một quy trình riêng.
7. Gửi thông báo bảo mật tới kênh đã đăng ký trước recovery.
8. Áp dụng thời gian chờ hoặc hạn chế thao tác nhạy cảm nếu rủi ro cao.

Không nên giữ nguyên mọi refresh token chỉ vì người dùng vừa đặt lại mật khẩu. Một attacker có thể đang giữ phiên hoặc token cũ. Cần có chính sách thu hồi phù hợp với loại credential và kiến trúc.

### 6.1. Thu hồi phiên và token

Các lớp trạng thái có thể độc lập:

- Application session của ứng dụng.
- Refresh token và grant ở authorization server.
- Access token đã phát hành.
- Phiên SSO tại Identity Provider.
- Credential của thiết bị như passkey hoặc certificate.

Đăng xuất ứng dụng không nhất thiết thu hồi phiên SSO. Thu hồi refresh token không nhất thiết làm JWT access token đã phát hành mất hiệu lực ngay nếu API chỉ xác minh chữ ký cục bộ. Gỡ external identity khỏi application account cũng không tự động xóa phiên tại issuer.

Vì vậy, recovery policy phải nêu rõ những phiên và token nào bị thu hồi, cơ chế nào được gọi, thời gian tối đa để quyền cũ ngừng hiệu lực và những API nào cần kiểm tra trạng thái bổ sung.

## 7. Bảo vệ quyền riêng tư trong linking và recovery

Account linking và recovery thường xử lý dữ liệu nhạy cảm như email, số điện thoại, định danh issuer, lịch sử đăng nhập, thiết bị và bằng chứng xác minh. Chỉ thu thập dữ liệu cần thiết cho mục đích đã nêu.

### 7.1. Tối thiểu hóa claim

Khi yêu cầu OIDC, chỉ yêu cầu scope và claim cần thiết. Không xin profile, địa chỉ, ngày sinh hoặc thông tin liên hệ nếu chỉ cần xác minh issuer và subject để liên kết.

Không sao chép toàn bộ ID token vào hồ sơ người dùng. Lưu các trường cần thiết như issuer, subject, thời điểm xác minh và metadata tối thiểu theo chính sách. Nếu cần giữ token để gọi API, lưu theo mục đích và thời hạn riêng, có bảo vệ thích hợp.

### 7.2. Chống account enumeration

Một endpoint recovery có thể bị lạm dụng để dò xem email hoặc số điện thoại nào có tài khoản. Cần:

- Dùng response bên ngoài nhất quán cho tài khoản tồn tại và không tồn tại.
- Không tiết lộ số lượng phương thức đã liên kết hoặc kênh liên hệ đầy đủ.
- Rate limit theo nhiều chiều như IP, account identifier và thiết bị.
- Áp dụng chống automation phù hợp mà không tạo rào cản quá mức cho người dùng hợp lệ.
- Không đưa account ID hoặc thông tin nội bộ vào URL công khai.
- Ghi nhận và cảnh báo mẫu thử lặp bất thường.

Thông báo có thể nói “Nếu thông tin phù hợp với tài khoản, chúng tôi sẽ gửi hướng dẫn” thay vì xác nhận email có tài khoản.

### 7.3. Bảo vệ audit log

Audit log cần đủ để điều tra:

- Ai yêu cầu link, unlink hoặc recovery.
- Application account và external identity liên quan bằng mã định danh nội bộ phù hợp.
- Issuer và client ID đã dùng.
- Thời điểm, kết quả, lý do từ chối hoặc bước xác minh.
- Phiên và credential nào bị thu hồi.
- Người hỗ trợ hoặc quản trị viên đã can thiệp, nếu có.

Không ghi mật khẩu, OTP, recovery code, authorization code, access token, refresh token, ID token nguyên vẹn hoặc nội dung bằng chứng nhạy cảm không cần thiết. Giới hạn người được xem log, thời hạn lưu và mục đích sử dụng.

## 8. Mô hình luồng account linking

Một luồng link an toàn có thể được biểu diễn như sau:

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Application
    participant IDP as OpenID Provider
    participant DB as Account store

    U->>APP: Đã đăng nhập, chọn Link identity
    APP->>APP: Reauthenticate / step-up
    APP->>APP: Tạo link transaction + state + nonce + PKCE
    APP->>IDP: Authorization request qua browser
    IDP->>IDP: Xác thực người dùng
    IDP-->>APP: Redirect callback + code + state
    APP->>APP: Kiểm tra state, issuer và transaction
    APP->>IDP: Token request + code_verifier
    IDP-->>APP: ID token
    APP->>APP: Xác minh chữ ký, iss, aud, exp, nonce
    APP->>DB: Kiểm tra (iss, sub) chưa được liên kết
    DB-->>APP: Identity còn khả dụng
    APP->>U: Xác nhận identity sắp liên kết
    U-->>APP: Xác nhận
    APP->>DB: Ghi liên kết nguyên tử
    APP-->>U: Hiển thị thành công và gửi thông báo
~~~

Điểm quan trọng là callback chỉ hoàn tất một link transaction đã được khởi tạo. Việc xác minh ID token thành công chưa tự động cho phép ghi liên kết; ứng dụng còn phải kiểm tra phiên, account đích, uniqueness và xác nhận theo chính sách.

## 9. Những lỗi thường gặp

### Tự động liên kết theo email

**Lỗi:** Nếu email từ hai issuer giống nhau, ứng dụng gộp identity hoặc tài khoản.

**Rủi ro:** Email có thể thay đổi, được cấp lại hoặc chưa được xác minh; attacker có thể chiếm tài khoản bằng một địa chỉ trùng.

**Cách sửa:** Dùng issuer và subject đã xác minh để định danh external identity. Yêu cầu xác minh cả application account hiện tại và identity mới.

### Chỉ xác minh tài khoản bên ngoài

**Lỗi:** Người dùng hoàn tất OIDC login là ứng dụng lập tức link identity vào tài khoản đang mở.

**Rủi ro:** Login CSRF hoặc callback injection có thể gắn identity attacker vào account nạn nhân.

**Cách sửa:** Reauthenticate account hiện tại, state/nonce/PKCE riêng cho link transaction, ràng buộc transaction với account và session, xác nhận trước khi ghi.

### Dùng callback login cho linking

**Lỗi:** Cùng một callback xử lý cả login và link, không phân biệt mục đích giao dịch.

**Rủi ro:** Response đăng nhập có thể bị hiểu nhầm là yêu cầu liên kết hoặc ngược lại.

**Cách sửa:** Gắn purpose rõ ràng vào transaction record, kiểm tra purpose tại callback và chỉ cho phép đúng trạng thái chuyển tiếp.

### Chuyển external identity đang thuộc tài khoản khác

**Lỗi:** Cho phép link lại khi identity đã được sử dụng, chỉ vì người dùng vừa xác thực được issuer.

**Rủi ro:** Có thể chiếm tài khoản cũ hoặc chuyển nhầm dữ liệu và quyền.

**Cách sửa:** Áp dụng uniqueness constraint. Dùng quy trình chuyển đổi/merge riêng xác minh quyền kiểm soát cả hai application account và audit đầy đủ.

### Recovery chỉ dựa vào email mới

**Lỗi:** Người dùng nhập email mới rồi nhận link recovery tại địa chỉ đó.

**Rủi ro:** Attacker có thể thay kênh liên hệ trước khi chứng minh quyền sở hữu tài khoản.

**Cách sửa:** Gửi challenge tới kênh đã xác minh từ trước hoặc yêu cầu yếu tố độc lập. Thay đổi kênh liên hệ là một giao dịch riêng cần xác minh.

### Không thu hồi phiên cũ sau recovery

**Lỗi:** Đặt lại mật khẩu nhưng giữ tất cả refresh token và session.

**Rủi ro:** Attacker đang có phiên vẫn tiếp tục truy cập.

**Cách sửa:** Xác định session, grant và token cần thu hồi; thông báo người dùng; yêu cầu đăng nhập lại theo mức rủi ro.

### Cho unlink phương thức cuối cùng

**Lỗi:** Người dùng gỡ identity cuối cùng mà không thêm recovery method.

**Rủi ro:** Tài khoản bị khóa hoặc quy trình hỗ trợ phải can thiệp thủ công.

**Cách sửa:** Kiểm tra phương thức đăng nhập và recovery còn lại; yêu cầu thêm và xác minh phương thức thay thế trước khi unlink.

### Tiết lộ tài khoản trong recovery response

**Lỗi:** API trả “email không tồn tại” hoặc liệt kê các phương thức liên kết.

**Rủi ro:** Attacker dò danh sách người dùng và chuẩn bị tấn công có mục tiêu.

**Cách sửa:** Dùng phản hồi bên ngoài nhất quán, rate limit, che thông tin và giám sát enumeration.

## 10. Checklist triển khai

| Khu vực | Câu hỏi cần kiểm tra |
|---|---|
| Identity key | External identity được định danh bằng issuer và subject đã xác minh? |
| ID token | Chữ ký, iss, aud, exp, nonce và các điều kiện OIDC được kiểm tra? |
| Link initiation | Người dùng đã xác minh application account hiện tại và step-up khi cần? |
| Transaction | State, nonce, PKCE verifier và purpose có riêng cho từng link transaction? |
| Session binding | Transaction có gắn với account ID và session khởi tạo? |
| Conflict | Có uniqueness constraint cho external identity và xử lý liên kết đồng thời? |
| Confirmation | Người dùng thấy rõ identity sắp liên kết và xác nhận theo chính sách? |
| Unlink | Có kiểm tra phương thức đăng nhập/recovery còn lại và thông báo bảo mật? |
| Recovery | Có phân biệt recovery tại issuer với recovery tại ứng dụng? |
| Proof of ownership | Kênh recovery đã được xác minh trước, token ngắn hạn và dùng một lần? |
| Revocation | Session, refresh token, grant và identity bị xâm phạm được xử lý rõ? |
| Privacy | Claim được tối thiểu hóa; response không tiết lộ tài khoản? |
| Audit | Link, unlink, recovery và hỗ trợ thủ công có audit mà không ghi bí mật? |

Các kiểm thử bảo mật nên bao gồm:

1. ID token sai issuer, audience, nonce, chữ ký hoặc thời hạn.
2. Hai issuer cấp cùng giá trị sub nhưng phải tạo hai external identity khác nhau.
3. Hai identity có email giống nhau nhưng không được tự động liên kết.
4. Callback của link transaction được gửi trong session khác.
5. State hoặc transaction purpose không khớp.
6. Hai yêu cầu đồng thời cố liên kết cùng external identity vào hai account.
7. Identity đã liên kết với account khác.
8. Unlink phương thức cuối cùng khi chưa có phương thức thay thế.
9. Recovery token hết hạn, bị dùng lại hoặc thử quá số lần.
10. Recovery request cho account tồn tại và không tồn tại có response bên ngoài nhất quán.
11. Recovery thành công nhưng refresh token hoặc session cũ vẫn còn.
12. Support agent cố thực hiện recovery mà thiếu bằng chứng theo chính sách.

## 11. Tình huống thực tế

Một ứng dụng quản lý dịch vụ cho phép người dùng đăng nhập bằng tài khoản nội bộ hoặc SSO của tổ chức. Người dùng đã tạo tài khoản bằng email cá nhân, sau đó muốn liên kết danh tính doanh nghiệp để thuận tiện đăng nhập.

Phiên bản đầu tiên của ứng dụng tự động tìm application account theo email trong ID token và gắn external identity nếu email trùng. Cách làm này không xác minh người dùng đang kiểm soát tài khoản nội bộ hiện tại và không phân biệt issuer. Một người có thể nhận được email đã được cấp lại hoặc một issuer có thể phát hành email không cùng semantics.

Nhóm thay đổi quy trình:

- Người dùng đăng nhập vào application account hiện tại và xác thực lại bằng yếu tố đã đăng ký.
- Ứng dụng tạo link transaction gắn với account, session, issuer và purpose.
- Authorization Code Flow dùng PKCE; state và nonce được tạo riêng.
- Callback xác minh state và issuer trước khi đổi code.
- Ứng dụng xác minh ID token, lấy cặp issuer/subject và kiểm tra identity chưa thuộc account khác.
- Người dùng xác nhận danh tính sắp liên kết; dữ liệu được ghi với uniqueness constraint.
- Ứng dụng thông báo về phương thức mới và cung cấp cách unlink nếu không phải người dùng thực hiện.

Vài tháng sau, người dùng mất thiết bị chứa passkey. Họ vẫn còn recovery code đã tạo trước đó. Ứng dụng xác minh recovery code một lần, yêu cầu thiết lập phương thức mới, thu hồi phiên và refresh token cũ theo chính sách, rồi thông báo tới kênh liên hệ đã đăng ký. Nếu người dùng không còn recovery method nào, yêu cầu được chuyển qua quy trình hỗ trợ có xác minh và audit.

Cách thiết kế này tách rõ quyền sở hữu application account, quyền kiểm soát external identity và khả năng khôi phục. Một lần xác thực ở issuer không tự động cho phép thay đổi mọi liên kết hoặc khôi phục mọi dữ liệu trong ứng dụng.

## 12. Tự kiểm tra

**Tình huống 1:** Hai ID token từ hai issuer khác nhau có cùng sub và email. Ứng dụng có thể coi chúng là cùng một external identity không?

Không. External identity cần được định danh bằng cặp issuer và subject. Email và subject riêng lẻ không đủ để gộp danh tính giữa các issuer.

**Tình huống 2:** Người dùng đang đăng nhập vào application account A và hoàn tất OIDC login cho identity B. Có thể link B vào A ngay khi chữ ký ID token hợp lệ không?

Chưa đủ. Ứng dụng phải kiểm tra state, nonce, issuer, audience, PKCE transaction, session/account đích, uniqueness và yêu cầu xác nhận theo chính sách. Cũng cần chứng minh người dùng kiểm soát account A hiện tại.

**Tình huống 3:** Một identity đã được liên kết với application account khác. Người dùng chứng minh họ đăng nhập được vào issuer. Có thể chuyển identity sang account mới không?

Không tự động. Cần quy trình chuyển liên kết riêng, xác minh quyền kiểm soát account cũ và mới, đánh giá dữ liệu và audit. Nếu không chứng minh được account cũ, dùng quy trình recovery/support.

**Tình huống 4:** Người dùng quên mật khẩu tại Identity Provider của công ty. Ứng dụng relying party có nên tự đặt lại mật khẩu đó không?

Không. Recovery của tài khoản tại issuer thuộc trách nhiệm của Identity Provider hoặc tổ chức quản lý. Relying party chuyển người dùng tới quy trình hỗ trợ phù hợp và chỉ xử lý recovery cho application account của mình.

**Tình huống 5:** Người dùng mất thiết bị nhưng vẫn có recovery code. Sau khi xác minh code, ứng dụng có nên giữ nguyên mọi phiên cũ không?

Không nên mặc định giữ nguyên. Cần đánh giá rủi ro và thu hồi session, refresh token hoặc grant có thể đã bị lộ; yêu cầu đăng nhập lại và đăng ký phương thức mới theo chính sách.

**Tình huống 6:** Người dùng muốn unlink identity duy nhất đang dùng để đăng nhập. Ứng dụng nên làm gì?

Yêu cầu người dùng thiết lập và xác minh một phương thức đăng nhập hoặc recovery thay thế trước, giải thích tác động và xác nhận lại thao tác. Không để tài khoản mất khả năng truy cập ngoài quy trình được thiết kế rõ.

## 13. Nguyên tắc cần ghi nhớ

- Application account và external identity là hai đối tượng khác nhau.
- Dùng cặp issuer và subject đã xác minh để định danh OIDC identity; không tự động link theo email.
- Account linking cần xác minh cả quyền kiểm soát application account hiện tại và external identity mới.
- Mỗi link transaction cần state, nonce, PKCE verifier, issuer và purpose riêng, gắn với đúng account/session.
- Uniqueness constraint ngăn một external identity bị gắn đồng thời vào nhiều application account.
- Unlink phải bảo đảm còn phương thức đăng nhập hoặc recovery hợp lệ.
- Phân biệt recovery tại Identity Provider với recovery tại ứng dụng; mỗi bên chịu trách nhiệm cho tài khoản mình quản lý.
- Recovery cần bằng chứng sở hữu đủ mạnh, token một lần, rate limit, thông báo và audit.
- Sau recovery hoặc sự cố, đánh giá thu hồi session, grant và token cũ.
- Tối thiểu hóa claim, chống account enumeration và không ghi credential hoặc recovery secret vào log.

