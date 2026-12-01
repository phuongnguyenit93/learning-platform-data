# Liên kết tài khoản sẵn có và ngăn chiếm tài khoản qua email

Một người dùng đã có tài khoản trên nền tảng học tập, sau đó chọn **Đăng nhập bằng tài khoản doanh nghiệp**. Nhà cung cấp danh tính trả về cùng địa chỉ email đang nằm trong tài khoản Keycloak. Hệ thống cần đưa người dùng về đúng dữ liệu học tập mà không tạo tài khoản trùng, nhưng cũng không được biến một email do bên ngoài khai báo thành chìa khóa mở tài khoản sẵn có.

Đây là bài toán **account linking**: gắn một danh tính bên ngoài với một tài khoản nội bộ. Liên kết không chỉ là cập nhật hồ sơ. Nó có thể thêm một đường đăng nhập vào tài khoản chứa dữ liệu, quyền và phương thức khôi phục quan trọng.

Bài học thuộc chương **Identity brokering** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Nội dung dùng các nguyên tắc bảo mật chung cho OIDC, SAML và social login, không phụ thuộc Java, Spring hay framework của ứng dụng.

## 1. Điều gì thực sự được liên kết?

Một tài khoản Keycloak có user ID nội bộ. Người dùng có thể kiểm soát nhiều danh tính bên ngoài, chẳng hạn tài khoản doanh nghiệp và tài khoản xã hội. Sau khi liên kết đúng, các danh tính đó có thể dẫn đến cùng tài khoản nội bộ theo chính sách.

```mermaid
flowchart LR
    A[Danh tính tại IdP doanh nghiệp] --> L1[Liên kết được kiểm soát]
    B[Danh tính tại social provider] --> L2[Liên kết được kiểm soát]
    L1 --> U[User ID nội bộ của Keycloak]
    L2 --> U
    U --> D[Dữ liệu và quyền theo chính sách ứng dụng]
```

Cần tách ba hoạt động:

| Hoạt động | Mục đích | Có tự chứng minh quyền liên kết không? |
|---|---|---|
| Xác thực upstream | Chứng minh quyền sử dụng danh tính tại một provider | Chưa chứng minh quyền vào tài khoản local khác |
| Tìm tài khoản có thể liên quan | Xác định ứng viên bằng email, username hoặc dữ liệu quản trị | Chưa đủ |
| Liên kết tài khoản | Ghi quan hệ bền vững giữa danh tính ngoài và user ID local | Cần chính sách và bằng chứng riêng |

Ví dụ, xác thực thành công tại provider X chỉ chứng minh điều mà provider X có thẩm quyền khẳng định. Nếu provider X cho người dùng tự điền email tùy ý, việc đăng nhập tại X chưa chứng minh họ sở hữu hộp thư đó, càng chưa chứng minh họ kiểm soát tài khoản Keycloak đang dùng cùng email.

## 2. Vì sao email trùng nhau không đủ?

Email rất hữu ích cho liên hệ và tìm kiếm, nhưng có thể thay đổi, bị tái cấp hoặc mang ngữ nghĩa khác nhau giữa các provider. Trong OIDC, định danh ổn định dựa trên issuer và subject; các claim như email không được dùng như một định danh duy nhất thay thế cho cặp đó. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Hai danh tính sau vẫn là hai danh tính ngoài khác nhau:

```text
issuer = https://login.company.example
subject = employee-8241
email = linh@example.com

issuer = https://social.example
subject = social-user-3928
email = linh@example.com
```

Chúng có thể thuộc cùng người, nhưng hệ thống chưa có bằng chứng để kết luận chỉ từ email.

### 2.1. Email do người dùng tự khai báo

Một upstream có thể trả email từ hồ sơ mà không kiểm tra quyền sở hữu. Nếu broker tự tìm tài khoản local bằng email rồi liên kết ngay, người kiểm soát danh tính ngoài có thể được đưa vào tài khoản của người khác.

### 2.2. Email đã xác minh nhưng sai phạm vi tin cậy

`email_verified=true` là một khẳng định của issuer. Nó không phải chứng nhận toàn cầu rằng bất kỳ tài khoản nào mang email đó đều thuộc cùng chủ thể.

Cần biết issuer có được tin cậy để xác minh email theo chính sách của sản phẩm không, cách xác minh là gì và provider có cho tổ chức khác quản lý cùng thuộc tính đó không. Chữ ký hợp lệ chứng minh nguồn của khẳng định; nó không tự chứng minh mọi nội dung đều đủ cho quyết định liên kết.

### 2.3. Email bị tái cấp hoặc đổi chủ

Một nhân viên rời tổ chức; địa chỉ cũ sau đó được cấp cho nhân viên mới. Người mới có thể thực sự kiểm soát hộp thư ở hiện tại nhưng không phải chủ tài khoản ứng dụng chứa lịch sử của người cũ.

Nếu chỉ đối chiếu email, sự kiện quản trị hộp thư có thể trở thành chuyển giao tài khoản ngoài ý muốn. Định danh nhân sự hoặc federated subject phải có chính sách vòng đời rõ ràng.

### 2.4. Tài khoản được tạo trước bằng email của người khác

Một tài khoản local có thể đã được tạo trước bằng email chưa xác minh. Sau đó, chủ hộp thư thật đăng nhập qua một IdP trả email đã xác minh. Nếu hệ thống gộp mù quáng nhưng giữ các credential hoặc phiên của người tạo ban đầu, chủ hộp thư thật và người khác có thể cùng giữ đường vào một tài khoản.

Không giải quyết tình huống này chỉ bằng cách đặt `emailVerified=true`. Cần quy trình xác định tài khoản chuẩn, kiểm tra credential, liên kết và phiên đang tồn tại.

## 3. Nguyên tắc: chứng minh quyền kiểm soát cả hai phía

Một chính sách liên kết có thể mô tả bằng điều kiện:

```text
kết quả xác thực danh tính ngoài hợp lệ
VÀ danh tính ngoài được phép dùng trong phạm vi này
VÀ người dùng chứng minh quyền kiểm soát tài khoản sẵn có
VÀ có ý định liên kết rõ ràng
VÀ không vi phạm liên kết hoặc chính sách hiện có
```

Việc vừa đăng nhập tại IdP mới chưa thể là bằng chứng độc lập cho tài khoản local mà IdP đó chưa được liên kết. Nếu dùng chính khẳng định đang cần kiểm chứng để xác nhận tài khoản đích, quy trình trở thành vòng tròn.

NIST mô tả liên kết như việc gắn nhiều federated identifier với cùng tài khoản tại bên sử dụng danh tính. Hướng dẫn yêu cầu phiên xác thực của tài khoản sẵn có khi liên kết và khuyến nghị xác thực bằng một định danh đã được liên kết trước đó. [NIST SP 800-63C: Account Linking](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#account-linking).

Trong một triển khai Keycloak, bằng chứng có thể là:

- Xác thực lại bằng credential hiện có của tài khoản local theo mức bảo đảm yêu cầu.
- Xác thực lại qua một IdP đã được liên kết và được chấp nhận cho thao tác này.
- Quy trình xác minh qua kênh đã đăng ký, nếu chính sách cho phép và mức rủi ro phù hợp.
- Quy trình quản trị liên kết được kiểm soát bằng dữ liệu định danh có thẩm quyền.

Lựa chọn nào cũng cần gắn với đúng tài khoản, đúng danh tính ngoài và giao dịch đang xử lý. Một phiên SSO cũ trên trình duyệt dùng chung có thể chưa đủ cho thao tác thêm đường đăng nhập mới.

## 4. Hai hành trình liên kết cần thiết kế riêng

### 4.1. Liên kết phát sinh khi đăng nhập lần đầu qua broker

Người dùng chưa đăng nhập local, chọn IdP ngoài và broker nhận được danh tính chưa có liên kết. Sau khi tìm thấy một tài khoản có thuộc tính trùng, hệ thống cần xử lý xung đột thay vì tự suy ra quyền sở hữu.

```mermaid
flowchart TD
    A[Kết quả upstream hợp lệ] --> B{Đã có liên kết ổn định?}
    B -- Có --> C[Dùng tài khoản đã liên kết theo chính sách]
    B -- Chưa --> D{Có tài khoản ứng viên?}
    D -- Không --> E[Tạo tài khoản nếu được phép]
    D -- Có --> F[Giải thích yêu cầu liên kết]
    F --> G[Chứng minh quyền kiểm soát tài khoản sẵn có]
    G --> H{Bằng chứng hợp lệ và không xung đột?}
    H -- Có --> I[Ghi liên kết và thông báo]
    H -- Không --> J[Chưa liên kết; cung cấp đường xử lý phù hợp]
```

Sơ đồ là mô hình quyết định, không phải bản sao cấu hình flow có thể import trực tiếp. Bước tạo tài khoản mới và bước liên kết phải có chính sách riêng; không dùng việc tắt tự đăng ký để suy ra rằng mọi đường tạo tài khoản qua broker đã bị tắt.

### 4.2. Liên kết do người dùng đang đăng nhập chủ động yêu cầu

Hành trình thứ hai bắt đầu từ trang quản lý tài khoản hoặc Account Console:

1. Người dùng đang có phiên của tài khoản local đã xác định.
2. Họ chọn thêm một provider.
3. Hệ thống yêu cầu xác thực lại nếu chính sách cần bằng chứng mới hơn hoặc mạnh hơn.
4. Người dùng xác thực tại provider mới.
5. Hệ thống kiểm tra kết quả thuộc giao dịch liên kết đang chờ.
6. Xác nhận và ghi liên kết nếu không có xung đột.
7. Thông báo thay đổi qua kênh phù hợp.

Điểm khác biệt là tài khoản đích đã được xác định từ phiên tin cậy, không phải do trình duyệt gửi một `userId` tùy ý. Tuy vậy, vẫn phải bảo vệ khỏi CSRF, nhầm tài khoản upstream, phiên local bị đánh cắp và callback bị phát lại.

Ưu tiên chức năng được Keycloak hỗ trợ như Account Console hoặc cơ chế liên kết chính thức. Không tạo một endpoint nghiệp vụ có đặc quyền quản trị rồi cho trình duyệt chỉ định tùy ý tài khoản local và external ID để liên kết.

## 5. First broker login trong Keycloak

Keycloak sử dụng first broker login flow để xử lý trường hợp danh tính ngoài chưa có liên kết. Những thành phần thường gặp gồm bước xem lại hồ sơ, tạo người dùng nếu duy nhất, xác nhận liên kết và xác minh quyền vào tài khoản đã có. [First login flow của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_first_login_flow).

Cần hiểu ý nghĩa bảo mật của từng bước:

| Thành phần thường gặp | Vai trò | Không được nhầm với |
|---|---|---|
| Review Profile | Cho xem hoặc bổ sung hồ sơ theo cấu hình | Chứng minh quyền sở hữu tài khoản local |
| Create User If Unique | Xử lý tạo người dùng khi không có xung đột phù hợp | Quy tắc cho phép gộp mọi email trùng |
| Confirm Link Existing Account | Thu nhận ý định liên kết | Bằng chứng xác thực của tài khoản sẵn có |
| Verify Existing Account By Email | Xác nhận qua kênh email theo flow | MFA mạnh hoặc chứng minh danh tính bất biến |
| Verify Existing Account By Re-authentication | Xác thực lại tài khoản được liên kết | Chỉ đăng nhập lại tại IdP mới chưa được tin cho tài khoản đó |

Một nút **Đồng ý liên kết** không thay thế bước xác minh. Người điều khiển một phiên upstream bất kỳ cũng có thể bấm nút đó.

### 5.1. Kiểm tra các nhánh thay thế

Một flow có nhiều execution `ALTERNATIVE` có thể cho phép một nhánh hoàn thành thay cho nhánh khác. Nếu chính sách yêu cầu credential hiện có và MFA, phải kiểm tra có nhánh email hoặc nhánh tự động nào vẫn cho qua mà không đáp ứng điều kiện không.

Không chỉ kiểm tra tên flow. Cần kiểm tra:

- Provider thực tế đang gắn first login flow nào.
- Bản sao flow đã được thay đổi và lưu đúng chưa.
- Requirement của từng subflow và execution.
- Tài khoản có password, OTP, passkey hay chỉ có liên kết IdP khác.
- Nhánh hiệu lực khi có SMTP, không có SMTP hoặc email không gửi được.

Trước khi thay đổi, tạo bản sao phù hợp và kiểm thử các loại tài khoản đại diện. Việc cấu hình flow phải được đối chiếu với phiên bản Keycloak đang chạy; không áp dụng một ảnh cấu hình của phiên bản khác mà không kiểm tra.

### 5.2. Tài khoản không có mật khẩu local

Nếu tài khoản chỉ đăng nhập bằng IdP đã liên kết, buộc nhập mật khẩu local có thể khiến người dùng bị kẹt. Giải pháp không phải bỏ xác minh tài khoản đích. Cần một đường chứng minh bằng danh tính đã được liên kết hoặc một quy trình khôi phục được chấp nhận.

Tránh cấu hình vòng lặp: muốn liên kết IdP mới phải dùng credential chưa từng tồn tại, còn muốn tạo credential đó lại cần liên kết IdP mới.

## 6. Trust Email và auto-link là hai quyết định khác nhau

### 6.1. Trust Email không phải quyền gộp tài khoản

Cấu hình Trust Email ảnh hưởng cách Keycloak xử lý trạng thái xác minh email từ provider, cùng với tín hiệu cụ thể và chế độ đồng bộ đang dùng. Nó không nên được hiểu là cho phép bỏ mọi bước xác minh khi liên kết tài khoản sẵn có.

Trước khi bật, cần biết:

- Ai có thể sửa email ở upstream?
- Upstream có xác minh email và truyền trạng thái xác minh đáng tin cậy không?
- Nếu claim xác minh không tồn tại hoặc có giá trị phủ định, hệ thống xử lý thế nào?
- IdP có nhiều tenant hoặc nhiều tổ chức quản trị dữ liệu không?
- Email đã xác minh có thể bị tái cấp không?
- Chế độ đồng bộ có ghi đè email hoặc trạng thái local ở lần đăng nhập sau không?

Một câu trả lời “token có chữ ký” chưa đủ. Provider có thể ký hợp lệ dữ liệu mà người dùng được tự khai báo.

### 6.2. Rủi ro của Automatically Set Existing User

Keycloak có thành phần **Automatically Set Existing User** để chọn tài khoản sẵn có mà không có bước xác minh riêng trong chính thành phần đó. Tài liệu cảnh báo auto-link nguy hiểm trong môi trường cho phép đăng ký username/email tùy ý. [Cảnh báo auto-link của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_first_login_flow).

Không loại bỏ các bước xác minh chỉ để người dùng không phải xử lý thông báo “tài khoản đã tồn tại”. Thông báo đó có thể đang ngăn việc liên kết sai.

Auto-link chỉ nên được xem xét khi có một mô hình tin cậy khép kín đã chứng minh được, chẳng hạn:

- Cả tài khoản local và danh tính ngoài được cấp từ nguồn quản trị có thẩm quyền.
- Khóa đối chiếu ổn định, duy nhất, không do người dùng tự sửa và không bị tái cấp trái chính sách.
- Phạm vi issuer, tenant và nhóm người dùng được kiểm soát.
- Quy trình xử lý xung đột, thay đổi và thu hồi được xác định.
- Tài khoản đặc quyền được bảo vệ bằng yêu cầu bổ sung nếu cần.

Ngay trong mô hình đó, chỉ biết hai email cùng domain chưa phải bằng chứng đầy đủ. Nếu sau này tổ chức bật tự đăng ký hoặc thêm một provider công cộng, các giả định của auto-link phải được đánh giá lại.

## 7. Xác minh bằng email: điều kiện và giới hạn

Xác minh qua hộp thư đã đăng ký có thể là lựa chọn cho một số hệ thống, nhưng mức bảo đảm phải được chấp nhận rõ ràng. Email không nên được coi là yếu tố xác thực mạnh cho mọi thao tác. [OWASP: Email Validation and Verification](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html).

Một quy trình xác nhận liên kết qua email cần kiểm tra:

1. Kênh nhận là địa chỉ thuộc tài khoản đích theo chính sách, không phải địa chỉ vừa được người yêu cầu thay tùy ý trong hồ sơ.
2. Liên kết xác nhận gắn với đúng tài khoản, provider và định danh ngoài đang chờ.
3. Có thời hạn và cách chống sử dụng lại phù hợp.
4. Nội dung cho người dùng biết đây là **thêm đường đăng nhập**, không chỉ xác minh địa chỉ.
5. Người nhận có thể từ chối hoặc báo hoạt động không mong muốn.
6. Lỗi gửi thư không làm liên kết được tự chấp nhận.

Không gửi một thông báo mơ hồ “xác minh email để tiếp tục” nếu hành động thực tế là gắn một danh tính ngoài với tài khoản chứa dữ liệu quan trọng. Người dùng cần hiểu hậu quả của thao tác.

Đối với tài khoản đặc quyền, phiên có dấu hiệu rủi ro hoặc địa chỉ có thể bị tái cấp, nên yêu cầu bằng chứng mạnh hơn theo chính sách. Nếu cả việc khôi phục tài khoản và xác nhận liên kết đều chỉ dựa vào cùng một hộp thư đã bị xâm nhập, hai màn hình không tạo thành hai yếu tố độc lập.

## 8. Ngăn liên kết sai do biến đổi dữ liệu

### 8.1. Không tự tạo quy tắc chuẩn hóa email quá rộng

Một số hệ thống muốn bỏ dấu chấm, bỏ phần sau dấu cộng hoặc đổi toàn bộ email thành chữ thường rồi coi đó là một người. Các quy tắc như vậy có thể đúng với một provider nhất định nhưng sai với provider khác.

Chính sách chuẩn hóa phải được định nghĩa và áp dụng nhất quán, đồng thời không biến kết quả chuẩn hóa thành bằng chứng quyền sở hữu. Khi có nhiều ứng viên sau chuẩn hóa, xử lý xung đột thay vì chọn bản ghi đầu tiên.

### 8.2. Không dùng thuộc tính có thể sửa làm khóa liên kết bền vững

Với OIDC, cần giữ quan hệ với issuer/subject của nguồn đã cấu hình. Với SAML, cần thống nhất NameID hoặc định danh ổn định theo quan hệ tin cậy. Username hiển thị, email hoặc tên đầy đủ có thể dùng cho trải nghiệm, nhưng không nên âm thầm thay định danh đã liên kết.

Khi người dùng đổi email ở upstream, hệ thống nên tiếp tục nhận diện bằng liên kết ổn định theo chính sách, sau đó xử lý cập nhật hồ sơ. Đừng tìm lại tài khoản khác theo email mới và chuyển liên kết sang đó.

### 8.3. Một danh tính ngoài đã thuộc tài khoản khác

Đây là xung đột thực sự, không phải lỗi giao diện có thể bỏ qua. Cần ngăn việc ghi đè hoặc chuyển danh tính ngoài sang tài khoản mới chỉ vì người đang thao tác đã đăng nhập một tài khoản local khác.

Nếu sản phẩm hỗ trợ di chuyển hoặc hợp nhất tài khoản, đó phải là quy trình riêng với bằng chứng và hậu quả rõ ràng. Hợp nhất còn ảnh hưởng dữ liệu học tập, thanh toán, tenant, quyền và lịch sử kiểm toán; việc thêm broker link không tự thực hiện an toàn toàn bộ quá trình đó.

## 9. Phiên đang hoạt động, mức xác thực và quyền sau liên kết

Thêm một provider có thể tạo đường vào cùng tài khoản bằng mức xác thực khác. Ví dụ, tài khoản local đang dùng passkey nhưng provider mới chỉ yêu cầu mật khẩu. Nếu chức năng đặc quyền chấp nhận mọi phiên của tài khoản như nhau, đường mới có thể làm giảm mức bảo vệ thực tế.

Cần quyết định:

- Những provider nào được phép liên kết với tài khoản đặc quyền?
- Có yêu cầu xác thực lại và MFA khi thêm hoặc gỡ liên kết không?
- Phiên đăng nhập qua từng provider có được sử dụng cùng tập chức năng không?
- Mức xác thực upstream có được kiểm chứng và ánh xạ theo hợp đồng không?
- Có giới hạn chức năng đến khi hoàn thành bước bổ sung tại Keycloak không?

OWASP khuyến nghị xác thực lại trước các thay đổi nhạy cảm để giảm rủi ro từ phiên bị chiếm hoặc truy cập tạm thời vào trình duyệt. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#require-re-authentication-for-sensitive-features).

Sau khi gỡ một liên kết, không mặc định access token đã phát hành hoặc phiên ứng dụng đã tự mất hiệu lực ngay. Quy trình gỡ liên kết, thu hồi phiên và vòng đời token cần được phối hợp nếu mục tiêu là dừng một đường truy cập bị nghi ngờ.

Cũng cần tránh gỡ đường đăng nhập cuối cùng rồi làm người dùng mất mọi khả năng truy cập. Trước khi gỡ, xác định còn credential, IdP hoặc đường khôi phục hợp lệ nào theo chính sách.

## 10. Ví dụ: giữ nguyên tài khoản học tập khi thêm IdP doanh nghiệp

Giả sử Linh có tài khoản local `u-1042`, đang sở hữu dữ liệu khóa học và có MFA. Tài khoản có email `linh@example.com`. Khi Linh đăng nhập qua IdP doanh nghiệp lần đầu, broker nhận subject `employee-8241` với cùng email.

Một quyết định thiếu an toàn:

```text
email upstream trùng email local
→ chọn u-1042
→ ghi liên kết
→ đăng nhập như u-1042
```

Quyết định phù hợp hơn:

1. Xác minh kết quả upstream thuộc issuer và tenant được chấp nhận.
2. Tìm `u-1042` như một ứng viên, chưa cấp phiên của tài khoản đó.
3. Giải thích việc liên kết và yêu cầu bằng chứng quyền kiểm soát `u-1042` theo chính sách MFA.
4. Ràng buộc kết quả xác minh với subject `employee-8241` và giao dịch đang chờ.
5. Kiểm tra subject đó chưa gắn với một tài khoản khác ngoài chính sách.
6. Ghi liên kết, giữ nguyên user ID nội bộ và dữ liệu cần bảo toàn.
7. Thông báo cho chủ tài khoản và ghi sự kiện kiểm toán.
8. Kiểm tra quyền truy cập theo nguồn đăng nhập và mức xác thực yêu cầu.

Nếu người thao tác không chứng minh được quyền vào `u-1042`, không liên kết chỉ vì họ nói có cùng email. Có thể hướng dẫn đăng nhập bằng phương thức cũ hoặc đi qua quy trình khôi phục phù hợp.

Nếu phát hiện `u-1042` vốn được tạo bằng email chưa xác minh và credential do người khác thiết lập, phải xử lý như một xung đột quyền sở hữu. Không âm thầm giữ mọi credential và phiên rồi tuyên bố việc liên kết đã giải quyết vấn đề.

## 11. Bộ kiểm thử ngăn chiếm tài khoản

Sử dụng tài khoản và hộp thư do nhóm kiểm thử kiểm soát. Không thử nhận diện hoặc liên kết tài khoản thật của người khác.

| Kịch bản | Kết quả cần đạt |
|---|---|
| Upstream khai báo email trùng nhưng chưa xác minh | Không tự mở tài khoản local |
| Upstream được ký hợp lệ nhưng không thuộc phạm vi tin cậy | Không được dùng để liên kết tài khoản đích |
| `email_verified=true` từ provider không đủ thẩm quyền | Không thay thế bằng chứng quyền kiểm soát local |
| Người dùng bấm xác nhận nhưng không hoàn tất xác minh | Liên kết chưa được ghi |
| Xác minh local bằng đúng credential và MFA cần thiết | Liên kết đúng user ID và subject |
| Tài khoản chỉ có IdP cũ, không có mật khẩu local | Có đường xác minh phù hợp hoặc hướng dẫn an toàn, không bỏ kiểm tra |
| Email upstream thay đổi sau khi đã liên kết | Không chuyển sang tài khoản local khác theo email mới |
| Email đã bị tái cấp | Không tự chuyển lịch sử và quyền của người cũ |
| Link xác nhận hết hạn hoặc bị dùng lại | Không tạo liên kết ngoài giao dịch hợp lệ |
| Người dùng đổi tài khoản upstream trong quá trình | Kết quả không bị gắn nhầm vào danh tính đã lưu trước đó |
| Hai tab hoặc hai yêu cầu đồng thời | Không tạo liên kết trùng hoặc ghi đè trái phép |
| Subject ngoài đã thuộc tài khoản local khác | Xử lý xung đột, không âm thầm di chuyển |
| SMTP lỗi ở nhánh xác nhận email | Không tự chuyển sang nhánh bỏ xác minh |
| Provider công cộng mới được thêm vào realm | Chính sách auto-link khép kín không vô tình áp dụng cho provider mới |
| Gỡ liên kết bị nghi ngờ | Kiểm tra cả đường đăng nhập mới và phiên/token còn tồn tại |
| Người dùng có cùng email tại tenant khác | Không liên kết xuyên tenant ngoài chính sách |

Ca kiểm thử cần xem cả kết quả đăng nhập lẫn dữ liệu sau thao tác: user ID, danh tính ngoài, credential, role/group, thành viên tenant và phiên. Một thông báo “liên kết thành công” không đủ chứng minh hệ thống giữ đúng ranh giới tài khoản.

## 12. Kiểm toán, cảnh báo và xử lý khi liên kết sai

Mỗi lần thêm, gỡ hoặc thay liên kết nên có dấu vết gồm người dùng nội bộ, provider, loại thao tác, thời điểm, kênh khởi phát và kết quả. Không đưa token, assertion đầy đủ hoặc liên kết xác nhận vào log thông thường.

Gửi thông báo tới kênh đã được chấp nhận của chủ tài khoản khi thay đổi đường đăng nhập. Thông báo không thay thế xác minh trước thao tác, nhưng giúp phát hiện sớm hoạt động ngoài ý muốn. Người dùng cần có cách báo cáo và xem các phương thức đăng nhập đang gắn với tài khoản.

Khi phát hiện liên kết sai, quy trình có thể cần:

1. Bảo toàn dấu vết để xác định tài khoản, provider và thời điểm liên quan.
2. Ngăn đường liên kết đáng ngờ theo quyền quản trị phù hợp.
3. Đánh giá và thu hồi các phiên, token hoặc credential bị ảnh hưởng theo thiết kế.
4. Xác minh chủ tài khoản bằng nguồn độc lập phù hợp.
5. Rà soát email, phương thức khôi phục, quyền và thành viên tenant đã thay đổi.
6. Khắc phục nguyên nhân flow hoặc chính sách, rồi kiểm thử lại các nhánh liên quan.

Không chỉ xóa broker link rồi coi sự cố đã kết thúc. Một phiên đã được phát hành hoặc một credential mới được thêm trong khoảng bị chiếm có thể tiếp tục tạo truy cập.

Bài thực hành là xây bảng quyết định cho ba nhóm: người dùng cá nhân, nhân viên được cấp sẵn và quản trị viên. Với mỗi nhóm, xác định provider được phép, bằng chứng liên kết, chính sách email, yêu cầu xác thực lại và cách xử lý xung đột. Thiết kế đạt yêu cầu khi một email trùng chỉ khởi động quá trình xác minh, không tự trở thành quyền truy cập tài khoản của người khác.