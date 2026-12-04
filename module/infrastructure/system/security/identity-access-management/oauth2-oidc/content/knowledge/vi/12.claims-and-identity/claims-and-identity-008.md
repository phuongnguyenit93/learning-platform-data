# Đổi tên, đổi email và xóa tài khoản tại provider

Trong OpenID Connect (OIDC), OpenID Provider (OP) xác thực người dùng và cung cấp các claim mô tả danh tính cho ứng dụng (Relying Party, RP). Một số claim phản ánh thuộc tính hồ sơ có thể thay đổi, chẳng hạn tên hiển thị hoặc email. Một số claim khác có vai trò định danh chủ thể trong phạm vi issuer, đặc biệt là **sub**. Khi người dùng đổi tên, đổi email hoặc xóa tài khoản tại OP, RP cần hiểu thuộc tính nào thay đổi, cách nhận biết cùng một chủ thể và cách đồng bộ trạng thái tài khoản của mình.

Điểm quan trọng là email và tên không phải định danh bền vững. RP không nên dùng email làm khóa tài khoản hoặc tự động gộp hai tài khoản chỉ vì chúng có cùng email. OIDC cung cấp **iss** và **sub** để xác định chủ thể theo issuer; còn việc thông báo thay đổi hồ sơ, thu hồi phiên, xóa dữ liệu và deprovision ở các ứng dụng phụ thuộc vào khả năng của provider cùng chính sách tích hợp của tổ chức.

## 1. Claim hồ sơ và định danh chủ thể

OIDC ID token và UserInfo endpoint có thể cung cấp các claim về người dùng. Các claim thường gặp:

| Claim | Ý nghĩa | Có thể thay đổi? | Cách RP nên sử dụng |
|---|---|---|---|
| **iss** | Issuer phát hành ID token. | Thường cố định theo OP/tenant đã cấu hình. | Kết hợp với sub để xác định không gian định danh. |
| **sub** | Định danh chủ thể do OP cấp trong phạm vi issuer. | Theo OIDC, phải ổn định và không được tái cấp cho chủ thể khác trong phạm vi issuer. | Dùng làm khóa liên kết tài khoản bên ngoài, cùng với iss. |
| **name** | Tên đầy đủ hoặc tên hiển thị theo quy ước claim. | Có. | Hiển thị hồ sơ; không dùng làm khóa tài khoản. |
| **given_name** | Tên gọi. | Có. | Hiển thị hoặc cá nhân hóa. |
| **family_name** | Họ. | Có. | Hiển thị hoặc cá nhân hóa. |
| **preferred_username** | Tên đăng nhập hoặc tên người dùng ưa thích do OP công bố. | Có. | Chỉ dùng làm nhãn hoặc thông tin đăng nhập nếu hợp đồng provider cho phép; không mặc định là bất biến. |
| **email** | Địa chỉ email được OP công bố. | Có. | Dùng liên hệ hoặc hiển thị theo chính sách; không mặc định là định danh duy nhất, bất biến. |
| **email_verified** | OP cho biết email đã được xác minh theo quy trình của mình. | Có thể thay đổi theo email và trạng thái xác minh. | Đánh giá trạng thái email tại thời điểm claim được phát hành. |
| **phone_number** | Số điện thoại. | Có. | Dùng liên hệ nếu được cấp và có cơ sở phù hợp. |
| **picture** | URL ảnh hồ sơ. | Có. | Dùng làm ảnh hiển thị; không coi URL là bằng chứng danh tính. |

**sub** là định danh chủ thể, không phải tên đăng nhập hay email. RP nên lưu cặp **(iss, sub)** làm khóa tham chiếu tới danh tính bên ngoài. Cùng một sub ở hai issuer khác nhau là hai định danh khác nhau. Nếu OP dùng pairwise subject identifier, cùng một người có thể nhận sub khác nhau ở các client/sector khác nhau; RP phải tuân theo phạm vi định danh mà provider cam kết.

Claim hồ sơ có thể thay đổi theo thời gian. ID token là một ảnh chụp claim tại thời điểm token được phát hành. Một ID token cũ không tự thay đổi khi người dùng sửa hồ sơ tại OP. RP muốn hiển thị dữ liệu mới cần lấy claim mới theo luồng được provider hỗ trợ, chẳng hạn UserInfo endpoint hoặc một sự kiện đồng bộ đã được xác thực.

## 2. Người dùng đổi tên tại provider

Đổi tên thường là thay đổi thuộc tính hồ sơ, không phải tạo một chủ thể mới. Nếu người dùng sửa tên hiển thị, OP có thể trả **name**, **given_name** hoặc **family_name** mới trong ID token được phát hành sau đó hoặc trong phản hồi UserInfo tiếp theo.

RP nên xử lý việc đổi tên như cập nhật dữ liệu hồ sơ gắn với cùng cặp (iss, sub):

1. Nhận claim mới từ một ID token đã xác minh hoặc từ UserInfo response hợp lệ.
2. Kiểm tra issuer và chủ thể; chỉ cập nhật hồ sơ của tài khoản đã liên kết với cặp (iss, sub) đó.
3. Cập nhật các trường tên được phép đồng bộ theo chính sách của RP.
4. Giữ lịch sử thay đổi nếu nghiệp vụ hoặc yêu cầu kiểm toán cần biết tên hiển thị trước đây.
5. Không đổi khóa nội bộ của tài khoản chỉ vì tên thay đổi.

Tên có thể trùng giữa nhiều người và có thể được sửa tùy ý. Vì vậy, không dùng name, given_name, family_name hoặc preferred_username làm bằng chứng để gộp tài khoản. Nếu ứng dụng có tên pháp lý cần xác minh, phải có nguồn và quy trình xác thực riêng; claim tên thông thường không tự chứng minh danh tính pháp lý.

## 3. Người dùng đổi email tại provider

Email là thuộc tính liên hệ có thể đổi, được tái sử dụng hoặc chưa được xác minh. Khi người dùng thay email ở OP, provider có thể yêu cầu xác minh địa chỉ mới trước khi đặt email_verified thành true. RP cần phân biệt ít nhất ba tình huống:

- Email thay đổi và đã được provider xác minh.
- Email thay đổi nhưng chưa được xác minh.
- Provider không cung cấp claim email hoặc không cho phép RP đọc claim này.

RP chỉ nên dùng email cho mục đích được người dùng và tổ chức cho phép. Nếu email được dùng để gửi thông báo quan trọng, nên yêu cầu trạng thái xác minh phù hợp. Nếu email được dùng làm tên đăng nhập cục bộ, RP phải có quy trình xử lý trùng lặp, đổi địa chỉ và xác minh quyền kiểm soát email mới.

### Quy trình cập nhật email an toàn

1. OP xác thực người dùng theo chính sách phù hợp trước khi cho đổi email; thao tác nhạy cảm có thể yêu cầu xác thực lại hoặc MFA.
2. OP xác minh quyền kiểm soát email mới theo quy trình của provider.
3. OP cập nhật claim email và trạng thái email_verified theo kết quả xác minh.
4. RP nhận claim mới từ một nguồn OIDC đã xác minh, liên kết với đúng cặp (iss, sub).
5. RP cập nhật email liên hệ hoặc thông tin hồ sơ, xử lý xung đột theo quy tắc riêng và thông báo thay đổi nếu cần.
6. Nếu email mới đang được gắn với một tài khoản RP khác, dừng quy trình tự động và yêu cầu quy trình liên kết/khôi phục tài khoản có xác minh.

Không nên tự động chuyển quyền sở hữu tài khoản RP sang người có email mới chỉ dựa trên chuỗi email. Người khác có thể nhận lại một địa chỉ email cũ hoặc provider có thể cho phép thay đổi email. Định danh bên ngoài vẫn là (iss, sub) nếu OP giữ nguyên chủ thể.

### Ý nghĩa và giới hạn của email_verified

**email_verified: true** cho biết OP khẳng định địa chỉ email tương ứng đã được xác minh theo quy trình của OP. Claim này không có nghĩa email là định danh bất biến, không bảo đảm người dùng hiện vẫn kiểm soát hộp thư mãi mãi và không thay thế các kiểm soát xác minh riêng mà RP cần cho giao dịch rủi ro cao.

RP nên xem email và email_verified như trạng thái tại thời điểm claim được cấp. Khi email đổi, RP cần nhận dữ liệu mới và không tiếp tục coi email cũ là địa chỉ đã xác minh cho các mục đích liên hệ mới.

## 4. Xóa tài khoản tại provider có nghĩa gì?

Khi người dùng xóa tài khoản tại OP, provider có thể vô hiệu hóa tài khoản đăng nhập, xóa hoặc ẩn hồ sơ, thu hồi phiên và token, hoặc giữ một số dữ liệu theo chính sách pháp lý/vận hành. Cách xử lý cụ thể khác nhau giữa các provider.

OIDC Core chuẩn hóa cách xác thực và trao đổi claim, nhưng không định nghĩa một sự kiện phổ quát bắt buộc phải được gửi đến mọi RP khi người dùng xóa tài khoản tại OP. Vì vậy, RP không thể giả định rằng việc xóa ở provider sẽ tự động xóa tài khoản cục bộ, dữ liệu nghiệp vụ, phiên hoặc token trong hệ thống của RP.

RP cần có một quy trình vòng đời tài khoản rõ ràng. Quy trình này có thể nhận tín hiệu từ webhook/event riêng của provider, SCIM hoặc hệ thống quản trị danh tính, thông báo hỗ trợ, hoặc đối soát định kỳ. Mỗi cơ chế phải xác thực nguồn và chống xử lý lặp; không tin một yêu cầu xóa tài khoản chỉ vì nó chứa email hoặc user ID.

### Các trạng thái cần phân biệt

| Trạng thái tại provider | Ý nghĩa có thể có | Hành động cần cân nhắc ở RP |
|---|---|---|
| Tài khoản bị khóa/tạm ngưng | Người dùng tạm thời không được đăng nhập. | Tạm dừng đăng nhập mới; cân nhắc vô hiệu hóa phiên hiện tại theo mức rủi ro. |
| Consent bị thu hồi | Client không còn được phép dùng một số quyền đã cấp. | Ngừng sử dụng quyền bị thu hồi; xử lý access/refresh token theo cơ chế revocation và policy. |
| Phiên đăng nhập bị kết thúc | Phiên tại OP hoặc phiên SSO đã đóng. | Đồng bộ logout nếu tích hợp hỗ trợ; không mặc định mọi phiên RP tự kết thúc. |
| Tài khoản bị xóa | Danh tính tại OP không còn hoạt động hoặc đang trong quy trình xóa. | Deprovision tài khoản liên kết, thu hồi phiên/token cục bộ và áp dụng chính sách dữ liệu. |
| Tài khoản được khôi phục | Provider cho phép khôi phục trong một khoảng thời gian. | Chỉ kích hoạt lại sau khi xác minh đúng subject và chính sách tổ chức. |

Khóa tài khoản, thu hồi consent, logout và xóa tài khoản là các sự kiện khác nhau. Không nên gộp chúng thành một cờ inactive mà không giữ nguyên lý do và thời điểm, vì hành động tiếp theo có thể khác nhau.

## 5. Đồng bộ thay đổi giữa OP và RP

Một tích hợp có thể cập nhật hồ sơ khi người dùng đăng nhập lại, gọi UserInfo endpoint, nhận sự kiện từ provider hoặc đối soát theo lịch. Không có một cách duy nhất phù hợp mọi nhà cung cấp; RP cần xác định nguồn dữ liệu chuẩn cho từng thuộc tính và độ trễ đồng bộ chấp nhận được.

| Cách đồng bộ | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Cập nhật khi đăng nhập | Thay đổi tên/email không cần đồng bộ tức thời. | ID token phải được xác minh; token cũ không phản ánh thay đổi mới. |
| UserInfo endpoint | RP cần lấy claim mới sau khi có access token hợp lệ. | Gửi access token qua TLS; kiểm tra sub trong UserInfo khớp sub của ID token đã xác minh. |
| Webhook hoặc event provider | Cần nhận thay đổi gần thời gian thực. | Xác thực chữ ký/nguồn gửi, chống replay, xử lý idempotent và kiểm soát thứ tự sự kiện. |
| SCIM hoặc hệ thống quản trị danh tính | Tổ chức cần provision/deprovision tài khoản ở nhiều ứng dụng. | Xác thực API, phân quyền, audit và xử lý retry/xung đột. |
| Đối soát định kỳ | Provider không có event hoặc cần phát hiện sai lệch. | Giới hạn quyền truy cập, theo dõi lần đồng bộ cuối và xử lý tài khoản không còn tồn tại. |

### Dùng UserInfo để cập nhật claim

UserInfo endpoint nhận access token và trả claim về người dùng theo scope/quyền được cấp. Khi RP nhận UserInfo response, phải kiểm tra claim sub khớp chính xác với sub trong ID token đã xác minh của cùng phiên. Nếu không khớp, RP phải loại bỏ response vì có thể đang nhận dữ liệu của một subject khác.

Không dùng UserInfo response chưa được ràng buộc với phiên và token hiện tại để cập nhật hồ sơ. Access token phải dành cho đúng OP/resource, còn kết nối phải dùng TLS. RP chỉ yêu cầu và lưu những claim cần thiết.

### Event thay đổi và chống replay

Nếu provider gửi event về đổi email, khóa tài khoản hoặc xóa tài khoản, RP cần xác minh event đến từ nguồn được tin cậy bằng chữ ký, mTLS, credential API hoặc cơ chế mà hợp đồng tích hợp quy định. Event nên có định danh duy nhất, thời điểm và subject/issuer phù hợp để RP chống xử lý lặp.

RP nên thiết kế handler theo hướng idempotent: nhận lại cùng một event không tạo thêm tác động ngoài ý muốn. Nếu event đến sai thứ tự, RP cần dùng version hoặc timestamp có quy tắc rõ ràng và không để một event cũ kích hoạt lại tài khoản đã bị xóa.

## 6. Quản lý phiên và token sau khi thay đổi danh tính

Đổi tên hoặc email thường không bắt buộc phải kết thúc phiên. Tuy nhiên, đổi email dùng để khôi phục tài khoản, thay đổi thông tin bảo mật, nghi ngờ chiếm đoạt hoặc xóa tài khoản có thể cần xác thực lại, thu hồi phiên hoặc chặn token.

Khi nhận sự kiện xóa/khóa tài khoản đã xác minh, RP nên đánh giá:

- Phiên ứng dụng nào đang hoạt động và có cần kết thúc ngay không.
- Refresh token nào có thể tiếp tục tạo access token mới.
- Access token hiện tại là opaque hay JWT và resource server phát hiện thu hồi bằng cách nào.
- API có kiểm tra trạng thái tài khoản hoặc phiên hiện tại cho thao tác nhạy cảm không.
- Các dịch vụ downstream có cache quyền hoặc hồ sơ cũ cần vô hiệu hóa không.

Opaque access token thường có thể bị vô hiệu hóa tập trung nếu resource server introspect trạng thái mới. JWT tự chứa có thể tiếp tục vượt qua kiểm tra chữ ký cho đến khi hết hạn nếu API không kiểm tra trạng thái bổ sung. Vì vậy, khi cần deprovision nhanh, tổ chức có thể kết hợp thu hồi refresh token, access token revocation/introspection, token lifetime ngắn, denylist hoặc kiểm tra trạng thái tài khoản tại API.

Logout khỏi OP không nhất thiết đồng nghĩa logout khỏi mọi RP; tương tự, xóa tài khoản ở OP không tự xóa phiên và dữ liệu trong mọi ứng dụng. Cần có hợp đồng logout/deprovision cụ thể giữa các hệ thống.

## 7. Xóa tài khoản và dữ liệu tại RP

Khi nhận được yêu cầu xóa tài khoản từ provider hoặc người dùng, RP phải xác định dữ liệu nào cần xóa, dữ liệu nào phải giữ lại theo nghĩa vụ pháp lý, kế toán, an toàn hoặc kiểm toán. Việc xóa định danh đăng nhập không nhất thiết có nghĩa mọi bản ghi nghiệp vụ được xóa ngay.

Một quy trình deprovision có thể gồm:

1. Xác minh yêu cầu và subject (iss, sub) liên quan.
2. Đánh dấu tài khoản RP là đang deprovision hoặc không cho đăng nhập mới.
3. Thu hồi phiên cục bộ, refresh token và credential do RP quản lý; phát tín hiệu đến dịch vụ liên quan.
4. Chặn quyền truy cập API theo trạng thái tài khoản, kể cả khi access token cũ chưa hết hạn.
5. Xử lý dữ liệu cá nhân theo chính sách: xóa, ẩn danh hoặc giữ lại phần bắt buộc phải lưu.
6. Gỡ liên kết với provider và các tài khoản/ứng dụng khác theo quy trình đã xác minh.
7. Ghi audit event tối thiểu cần thiết, không giữ thêm dữ liệu nhạy cảm ngoài mục đích hợp lệ.
8. Hoàn tất deprovision và có cơ chế xử lý retry, lỗi một phần hoặc yêu cầu khôi phục hợp lệ.

Không nên xóa ngay bản ghi liên kết (iss, sub) trước khi hoàn tất các bước thu hồi và audit nếu việc xóa đó khiến hệ thống không còn biết token hoặc phiên nào thuộc tài khoản. Có thể giữ một tombstone tối thiểu, không chứa dữ liệu hồ sơ không cần thiết, để ngăn tài khoản cũ tự động được tạo lại ngoài ý muốn.

## 8. Liên kết tài khoản và nguy cơ chiếm đoạt

Một tình huống phổ biến là người dùng đổi email ở provider, sau đó đăng nhập vào RP bằng email mới. Nếu RP tìm tài khoản chỉ theo email, ứng dụng có thể gắn nhầm danh tính mới với tài khoản cũ hoặc tài khoản của người khác.

Nguyên tắc an toàn:

- Liên kết danh tính bên ngoài bằng (iss, sub), không bằng email hoặc tên.
- Nếu một tài khoản RP cần liên kết thêm provider, yêu cầu người dùng đã đăng nhập xác thực lại và xác nhận rõ hành động.
- Xác minh quyền kiểm soát cả tài khoản RP hiện tại và danh tính provider mới theo mức rủi ro.
- Không tự động gộp tài khoản chỉ vì email trùng, kể cả khi email_verified là true, trừ khi có chính sách liên kết được đánh giá và xác nhận rõ.
- Nếu sub thay đổi do chuyển tenant, thay đổi pairwise sector hoặc di chuyển provider, xử lý như một quy trình migration/linking riêng có bằng chứng, không suy ra từ email.
- Ghi audit cho liên kết, hủy liên kết, đổi email và deprovision.

Ví dụ: tài khoản RP A liên kết với iss=https://login.example.net và sub=U-100. Người dùng đổi email từ old@example.net sang new@example.net; provider vẫn giữ sub=U-100. RP cập nhật email trên cùng tài khoản A. Một người khác sau này nhận lại old@example.net và đăng nhập với sub=U-900; RP phải tạo hoặc liên kết tài khoản theo quy trình mới, không chuyển tài khoản A cho người đó.

## 9. Quyền riêng tư và tối thiểu hóa claim

Tên, email, số điện thoại, ảnh và thuộc tính hồ sơ là dữ liệu cá nhân. RP chỉ nên yêu cầu scope và claim cần cho chức năng thực tế, giải thích mục đích thu thập, giới hạn thời gian lưu và kiểm soát quyền truy cập nội bộ.

Các thực hành nên áp dụng:

- Không yêu cầu profile hoặc email nếu ứng dụng không cần các claim tương ứng.
- Không sao chép toàn bộ UserInfo response vào mọi hệ thống downstream.
- Tách định danh liên kết khỏi dữ liệu hồ sơ; dùng ID nội bộ của RP cho quan hệ nghiệp vụ.
- Hạn chế log email và claim cá nhân; che hoặc loại bỏ dữ liệu không cần thiết trong log/trace.
- Khi email đổi, cập nhật nơi sử dụng email theo mục đích; không để bản sao cũ tồn tại vô thời hạn ở cache và hệ thống phụ.
- Khi xóa tài khoản, thực hiện xóa/ẩn danh theo chính sách và ghi nhận phần dữ liệu phải giữ lại.

sub cũng có thể là dữ liệu định danh có tính nhạy cảm. Không công khai subject identifier trong URL, log không kiểm soát hoặc tài liệu chia sẻ rộng. Nếu dùng pairwise subject, không cố gắng ghép các giá trị khác nhau thành một người dùng nếu không có cơ chế liên kết được provider và người dùng cho phép.

## 10. Ví dụ tích hợp từ đầu đến cuối

Một tổ chức dùng OP https://id.example.net cho ứng dụng quản lý công việc. Khi nhân viên đăng nhập, RP xác minh ID token, lấy cặp (iss, sub) và tạo tài khoản nội bộ. RP lấy thêm name và email theo scope đã được chấp thuận.

Sau vài tháng, nhân viên đổi tên và email tại OP. Trong lần đăng nhập tiếp theo, RP nhận ID token mới đã xác minh và gọi UserInfo bằng access token hợp lệ. RP xác nhận sub trong UserInfo khớp ID token, rồi cập nhật tên và email trên tài khoản nội bộ hiện có. Khóa liên kết (iss, sub) không đổi.

Sau đó nhân viên yêu cầu xóa tài khoản tại provider. OP phát event deprovision đã ký theo hợp đồng tích hợp. RP xác minh nguồn, chống xử lý lặp và tìm đúng tài khoản bằng issuer/subject. RP chặn đăng nhập mới, thu hồi phiên và refresh token, cập nhật trạng thái tại API, rồi xử lý dữ liệu theo chính sách lưu giữ. Các dịch vụ downstream nhận event tương ứng để vô hiệu hóa cache và quyền. Nếu một dịch vụ tạm thời không khả dụng, event được retry; tombstone ngăn tài khoản tự tạo lại khi có callback hoặc token cũ.

Ví dụ này cho thấy đổi tên/email thường là cập nhật thuộc tính của cùng chủ thể, còn xóa tài khoản là một quy trình deprovision có tác động đến phiên, token, quyền và dữ liệu ở nhiều hệ thống.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng email làm khóa tài khoản | Đổi email hoặc tái sử dụng email có thể làm nhầm chủ thể. | Dùng (iss, sub) làm khóa liên kết danh tính ngoài. |
| Dùng name hoặc preferred_username làm định danh ổn định | Đổi tên có thể tạo tài khoản mới hoặc ghi đè nhầm. | Chỉ dùng claim này để hiển thị theo hợp đồng. |
| Tin ID token cũ phản ánh hồ sơ hiện tại | RP giữ tên/email đã lỗi thời. | Nhận claim mới qua token/UserInfo/event đã xác minh. |
| Coi email_verified là bằng chứng vĩnh viễn | Email cũ có thể không còn thuộc người dùng. | Xem trạng thái xác minh theo thời điểm và xử lý đổi email. |
| Tự động gộp tài khoản theo email trùng | Có thể dẫn đến account takeover hoặc lộ dữ liệu. | Yêu cầu xác thực lại và liên kết tài khoản có kiểm soát. |
| Giả định xóa ở OP tự xóa ở RP | Phiên, token và dữ liệu cục bộ vẫn hoạt động. | Xây dựng quy trình event/deprovision và đối soát. |
| Chỉ xóa hồ sơ nhưng giữ refresh token | Token có thể tiếp tục tạo quyền truy cập. | Thu hồi credential, kết thúc phiên và cập nhật trạng thái API. |
| Tin webhook không xác thực | Kẻ tấn công có thể khóa/xóa tài khoản người khác. | Xác minh chữ ký/nguồn gửi, chống replay và audit. |
| Xử lý event không idempotent | Retry có thể lặp tác động hoặc kích hoạt lại tài khoản. | Dùng event ID, version và handler idempotent. |
| Lưu toàn bộ claim không cần thiết | Tăng rủi ro lộ dữ liệu và vi phạm nguyên tắc tối thiểu hóa. | Chỉ yêu cầu/lưu claim phục vụ chức năng. |

## 12. Nguyên tắc cần ghi nhớ

1. name, email và preferred_username là thuộc tính có thể thay đổi; không dùng chúng làm khóa định danh bền vững.
2. Dùng cặp (iss, sub) để liên kết tài khoản RP với subject tại provider; hiểu rõ phạm vi public/pairwise subject.
3. ID token là ảnh chụp claim tại thời điểm phát hành; muốn dữ liệu mới phải lấy từ một nguồn OIDC/provider đã xác minh.
4. Khi dùng UserInfo, sub phải khớp chính xác với sub của ID token đã xác minh trong cùng ngữ cảnh.
5. email_verified là khẳng định của OP về trạng thái xác minh email tại thời điểm cấp claim, không biến email thành định danh bất biến.
6. OIDC không định nghĩa một sự kiện xóa tài khoản phổ quát bắt buộc đến mọi RP; cần cơ chế lifecycle/deprovision theo hợp đồng tích hợp.
7. Xóa tài khoản cần xử lý phiên, refresh/access token, quyền API, dữ liệu và hệ thống downstream theo chính sách.
8. Không tự động gộp tài khoản theo email; liên kết provider mới cần xác thực và xác nhận có kiểm soát.
9. Chỉ yêu cầu, đồng bộ và lưu các claim cần thiết; bảo vệ dữ liệu hồ sơ trong log, cache và hệ thống phụ.

Khi thiết kế tích hợp OIDC, hãy tách định danh chủ thể khỏi thuộc tính hồ sơ, xác định nguồn dữ liệu chuẩn cho từng claim và định nghĩa rõ cách RP nhận biết đổi tên, đổi email, khóa hoặc xóa tài khoản tại provider. Nhờ đó, thay đổi hồ sơ không làm sai liên kết tài khoản và việc deprovision có thể kết thúc quyền truy cập trên toàn hệ thống theo chính sách đã thống nhất.
