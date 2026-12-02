# Recovery codes và bảo vệ đường khôi phục

Recovery codes cung cấp một đường xác thực dự phòng khi người dùng không còn dùng được OTP hoặc authenticator chính. Chúng giúp tránh mất quyền truy cập chỉ vì điện thoại hỏng, khóa bảo mật bị mất hoặc thiết bị không sẵn sàng.

Đường dự phòng cũng là một đường vào tài khoản. Nếu mã bị lưu lộ, được cấp lại quá dễ hoặc được đặt sai vị trí trong authentication flow, nó có thể làm yếu chính sách MFA của cả hệ thống. Vì vậy, cần quản lý recovery codes như credential: có quy trình cấp, lưu, sử dụng, tiêu thụ, thay bộ và thu hồi rõ ràng.

Bài học sử dụng các khả năng quản trị Keycloak và thiết kế bảo mật chung, không phụ thuộc Java, Spring hoặc framework ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt recovery authentication code với TOTP, mật khẩu và liên kết reset.
- Cấu hình recovery codes như phương án dự phòng trong nhóm yếu tố thứ hai.
- Hướng dẫn người dùng lưu mã và biết mã nào cần dùng.
- Bảo vệ việc tạo lại hoặc xóa credential recovery.
- Thiết kế cách xử lý sau khi dùng mã hoặc khi nghi lộ bộ mã.
- Kiểm thử dùng một lần, dùng sai thứ tự, tạo lại, cạn mã và xử lý đồng thời.

## 2. Recovery codes trong Keycloak là gì?

Keycloak cung cấp **Recovery Authentication Codes**: một bộ mã dùng một lần do hệ thống sinh. Tài liệu hiện hành mô tả các mã được yêu cầu và tiêu thụ theo thứ tự. Khi giao diện yêu cầu mã số 1, người dùng cần nhập mã tương ứng, không phải một mã tùy ý còn chưa sử dụng.

Ví dụ khái niệm, không phải mã có thể dùng thật:

```text
Bộ recovery của user
#1: [BÍ MẬT ĐÃ CHE]
#2: [BÍ MẬT ĐÃ CHE]
#3: [BÍ MẬT ĐÃ CHE]
...
```

Các mã được dùng như một phương thức yếu tố thứ hai thông qua execution **Recovery Authentication Code Form**. Chúng thường dự phòng cho OTP hoặc WebAuthn khi phương thức đó không sẵn sàng. [Hướng dẫn recovery codes của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_recovery-codes).

### 2.1. Phân biệt các loại bí mật

| Loại | Đặc điểm |
| --- | --- |
| Mật khẩu | Bí mật được dùng lại theo vòng đời chính sách |
| TOTP | Mã được tạo từ một secret và thời gian trên ứng dụng authenticator |
| Recovery authentication code | Mã trong bộ đã được cấp, dùng một lần theo cơ chế của Keycloak |
| Email reset link | Liên kết/action token có ngữ cảnh, thời hạn và quy trình riêng |
| Passkey | Credential khóa công khai, không phải chuỗi recovery để chép vào form |

Không nhập recovery code vào ô mật khẩu hoặc OTP chỉ vì chúng đều là chuỗi ký tự. Phải chọn đúng phương thức và dùng đúng màn hình mà flow cung cấp.

### 2.2. Khôi phục yếu tố thứ hai khác khôi phục toàn bộ tài khoản

Một recovery code đặt sau mật khẩu giúp khi người dùng còn yếu tố đầu tiên nhưng mất phương thức thứ hai. Nó không mặc nhiên giải quyết việc quên mật khẩu, mất email, mất mọi thiết bị hoặc tài khoản bị khóa vì một chính sách khác.

Khái niệm account recovery rộng hơn còn bao gồm các phương án như mã đã lưu, mã được cấp khi cần, người liên hệ khôi phục hoặc xác minh danh tính lại. Không nên coi việc bật một authenticator dự phòng là đã hoàn thành mọi yêu cầu khôi phục tài khoản. [NIST SP 800-63B về account recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#sec4).

## 3. Mô hình rủi ro của recovery codes

Recovery code là một bí mật có thể được sao chép. Người có mật khẩu đúng và mã dự phòng còn hợp lệ có thể đi qua đường mà chính sách cho phép.

Các tình huống cần xét:

| Tình huống | Rủi ro |
| --- | --- |
| Lưu mã cùng chỗ với mật khẩu | Một lần lộ nơi lưu có thể làm lộ cả hai phần |
| Chỉ lưu trên điện thoại đang dùng OTP | Mất điện thoại có thể mất cả phương thức chính lẫn dự phòng |
| Gửi bộ mã vào email/chat hỗ trợ | Tạo thêm nhiều bản sao và người có thể đọc |
| Chụp ảnh mã rồi đồng bộ vào thư viện ảnh chung | Bộ mã có thể xuất hiện trên thiết bị/tài khoản khác |
| Tạo lại bằng một phiên không đủ tin cậy | Kẻ chiếm phiên có thể cấp bộ mã mà họ kiểm soát |
| Đặt recovery ở nhánh có thể hoàn tất một mình | Có thể làm mất yêu cầu xác thực nền |
| Không thu hồi bộ nghi lộ | Kẻ giữ bản sao tiếp tục có cơ hội dùng mã còn hiệu lực |

Recovery codes dạng nhập lại cũng không có cùng tính ràng buộc origin như WebAuthn/passkey. Một trang giả có thể dụ người dùng tiết lộ mã. Không gán cho đường này nhãn chống phishing chỉ vì nó là phương án dự phòng của passkey.

## 4. Định nghĩa chính sách trước khi bật

Một chính sách cần trả lời:

```text
Ai được có recovery codes?
Mã thay thế phương thức nào?
Yếu tố xác thực nào vẫn phải có trước khi dùng mã?
Hành động nào được phép sau recovery?
Ai được tạo lại/xóa bộ mã?
Người dùng cần làm gì khi bộ mã bị lộ hoặc sắp hết?
Nếu mất mọi credential thì quy trình hỗ trợ là gì?
```

Ví dụ cho cổng người học:

```text
Mật khẩu đúng + OTP hoặc recovery code hợp lệ
→ có thể đăng nhập theo chính sách thông thường.

Hành động cần phương thức chống phishing cụ thể
→ recovery code không tự được coi là tương đương.

Sau khi mất thiết bị chính
→ cần khôi phục phương thức chính và đánh giá các phiên liên quan.
```

Đây là ví dụ chính sách nghiệp vụ, không phải hành vi tự động của mọi realm Keycloak.

## 5. Điều kiện tính năng và required action

### 5.1. Kiểm tra phiên bản và feature

Recovery codes có trạng thái hỗ trợ và cách kích hoạt khác nhau ở các bản Keycloak. Tài liệu feature hiện hành liệt kê `recovery-codes`, nhưng một môi trường cụ thể có thể đã tắt tính năng hoặc đang dùng bản cũ.

Kiểm tra đúng cấu hình server và tài liệu của phiên bản. Không bật toàn bộ nhóm preview chỉ để làm xuất hiện một phương thức khi phiên bản đang dùng đã có cơ chế hỗ trợ rõ ràng. [Tài liệu feature của Keycloak](https://www.keycloak.org/server/features).

### 5.2. Bật Recovery Authentication Codes required action

Trong Admin Console:

```text
Authentication → Required actions → Recovery Authentication Codes
```

Bật **Enabled** theo phạm vi triển khai. **Default Action** có ý nghĩa yêu cầu phù hợp cho user mới; nó khác việc chỉ bật để phương thức khả dụng.

Cần phân biệt:

- Action được bật để có thể thực hiện.
- Action được gán cho một user cụ thể.
- Action được áp dụng mặc định cho user mới.
- User đã hoàn tất việc tạo và lưu bộ mã.

Một action có trạng thái Enabled không chứng minh mọi user hiện tại đã có recovery codes.

### 5.3. Tích hợp với Configure OTP

Keycloak có cấu hình **Add recovery codes** trên required action Configure OTP để kết hợp onboarding theo khả năng phiên bản.

Cần thử cả user mới và user đã có OTP từ trước. Không giả định đổi một switch sẽ tự buộc mọi tài khoản cũ hoàn tất việc lưu mã ở lần sử dụng kế tiếp nếu chưa xác định cơ chế áp dụng.

### 5.4. Warning Threshold

Required action recovery có cấu hình ngưỡng cảnh báo về số mã còn lại theo tài liệu. Khi số mã dưới ngưỡng, Account Console có thể nhắc user tạo bộ mới.

Đây là thông báo hỗ trợ vòng đời credential, không phải cơ chế tự chứng minh người dùng đã cất bộ mới ở nơi an toàn.

## 6. Đặt recovery ở đúng nhóm trong authentication flow

Một quan hệ logic phổ biến:

```text
Đăng nhập bằng mật khẩu
├── Xác thực nền                         Required
└── Nhóm yếu tố thứ hai                  Required
    ├── OTP                              Alternative
    └── Recovery Authentication Code     Alternative
```

Mục tiêu là giữ yêu cầu nền, rồi cho phép một trong những phương thức thứ hai được chính sách chấp nhận.

Trong Browser flow mặc định của những bản Keycloak tương ứng, Recovery Authentication Code Form có thể đã tồn tại bên trong Browser - Conditional 2FA ở trạng thái Disabled. Cần chuyển requirement theo cấu trúc được tài liệu hóa và kiểm thử flow thực tế.

Nếu đang thay đổi flow đang vận hành, nên thực hiện trên bản sao có alias rõ ràng, kiểm tra trước rồi gắn vào đúng binding/override.

### 6.1. Không đặt recovery song song với toàn bộ việc đăng nhập

Một cấu trúc như sau có thể không diễn đạt mục tiêu “yếu tố thứ hai dự phòng”:

```text
Root
├── Username Password Form              Alternative
└── Recovery Authentication Code Form   Alternative
```

Không suy ra việc đặt hai authenticator cùng cấp Alternative tạo thành mật khẩu cộng recovery code. Cần xét requirement, các phần tử cha và ngữ cảnh user của từng bước.

### 6.2. Conditional 2FA không tự buộc user chưa có credential

Nếu subflow chỉ chạy khi user đã cấu hình một phương thức thứ hai, user chưa có OTP lẫn recovery code có thể được bỏ qua nhánh theo cấu trúc mặc định đó.

Nếu chính sách bắt buộc MFA, phải có hành vi enrollment hoặc từ chối rõ ràng. Việc thêm recovery vào nhánh conditional không tự làm mọi user bắt buộc có MFA.

### 6.3. Recovery không tự thay thế mọi đường IdP/SSO

Một OTP/recovery group trong nhánh form không mặc nhiên áp dụng sau cookie SSO hoặc trên mọi đường broker. Cần xác định phạm vi chính sách và flow có hiệu lực.

Việc tích hợp recovery vào nhóm 2FA, lựa chọn Try Another Way và các bước setup được mô tả trong [hướng dẫn Recovery Authentication Codes của Keycloak](https://www.keycloak.org/2025/10/recovery-codes). Khi triển khai, ưu tiên đối chiếu thêm tài liệu phiên bản hiện tại.

## 7. Cấp và lưu bộ mã cho người dùng

### 7.1. Cấp trong một ngữ cảnh đã xác minh

User có thể được gán required action hoặc tự khởi động thiết lập từ Account Console nếu tính năng/flow đã cho phép.

Trước khi cấp hoặc tạo lại, cần chính sách tái xác thực phù hợp. Một phiên mở sẵn từ lâu không nên luôn có quyền tạo credential dự phòng mới mà không có kiểm tra cần thiết.

Quy trình cơ bản:

1. Xác thực user theo chính sách quản lý credential.
2. Khởi động Recovery Authentication Codes setup.
3. Keycloak sinh và hiển thị bộ mã.
4. User lưu bằng cách phù hợp.
5. User xác nhận đã lưu và hoàn tất setup.
6. Kiểm tra trạng thái credential đã được tạo.

### 7.2. Checkbox không phải bằng chứng đã sao lưu tốt

Keycloak cung cấp lựa chọn in, tải xuống hoặc sao chép và có xác nhận đã lưu trước khi hoàn tất. Tuy nhiên, user có thể đánh dấu mà chưa thật sự lưu ở một nơi khả dụng khi mất thiết bị.

Hướng dẫn onboarding cần giải thích ngắn gọn:

```text
Giữ bộ mã riêng tư.
Để có thể truy cập khi mất phương thức chính.
Không gửi mã cho người hỗ trợ.
Khi dùng, chọn đúng mã số giao diện yêu cầu.
```

Không yêu cầu user gửi một mã thật để “kiểm tra đã lưu”. Một bài thử có kiểm soát có thể tiêu thụ một mã trên realm/tài khoản thử nghiệm rồi ghi nhận chỉ số mã, không ghi bí mật.

### 7.3. Không dựa vào khả năng xem lại toàn bộ mã

Giao diện setup cần được xem như thời điểm người dùng phải cất bộ mã. Không xây quy trình hỗ trợ dựa trên giả định quản trị viên có thể đọc lại nguyên bộ bí mật từ giao diện hoặc database rồi gửi cho user.

Nếu user không còn bản lưu, hướng xử lý là tạo/thay credential bằng quy trình đã xác minh phù hợp, không trích xuất bí mật từ hệ thống.

## 8. Lưu trữ an toàn và khả năng phục hồi

| Cách lưu | Điều cần cân nhắc |
| --- | --- |
| Bản in | Tránh người khác nhìn thấy, máy in dùng chung và vị trí dễ mất |
| Kho mật khẩu/bí mật được bảo vệ | Kiểm tra quyền truy cập, khả năng khôi phục và rủi ro tập trung credential |
| Tệp tải xuống | Tệp có thể nằm dạng dễ đọc trong Downloads, bản sao lưu hoặc thư mục chia sẻ |
| Clipboard | Có thể bị ứng dụng khác, lịch sử clipboard hoặc đồng bộ thiết bị lưu lại |
| Ảnh chụp | Có thể bị đồng bộ lên thư viện ảnh, thư mục chia sẻ hoặc tài khoản khác |

Một nơi lưu được bảo vệ và có thể phục hồi giúp cân bằng bảo mật với tính khả dụng. Không có lựa chọn nào an toàn chỉ vì nó mang tên “offline” hay “cloud”.

Nếu mật khẩu và toàn bộ mã nằm cùng một kho, cần xem ảnh hưởng khi kho đó bị lộ. Nếu mã chỉ nằm trên thiết bị đang dùng OTP, cần xem việc mất thiết bị làm mất cả hai đường.

Không đưa bộ mã vào email, ticket, chat nhóm, tài liệu nội bộ dùng chung hoặc ảnh chụp màn hình để hướng dẫn. Ví dụ và báo cáo chỉ nên dùng placeholder đã che.

## 9. Sử dụng mã khi mất phương thức chính

Một tình huống bình thường:

```text
User còn nhớ mật khẩu
→ đăng nhập bằng mật khẩu
→ không có điện thoại OTP
→ chọn Try Another Way
→ chọn Recovery Authentication Code
→ nhập mã số được Keycloak yêu cầu
→ tiếp tục theo kết quả flow
```

Không cần xóa OTP của user chỉ để làm xuất hiện phương thức recovery nếu flow đã hỗ trợ đúng.

### 9.1. Mã phải khớp vị trí được yêu cầu

Một danh sách có nhiều mã không có nghĩa tất cả đều có thể được nhập tùy thứ tự. Keycloak mô tả cơ chế tuần tự: sau khi mã hiện tại được tiêu thụ, lần sau yêu cầu mã tiếp theo.

User nên đánh dấu cục bộ mã đã dùng theo cách không làm lộ danh sách. Giao diện server là nguồn xác định mã nào được yêu cầu; một bản in cũ có thể có dấu đánh dấu chưa cập nhật sau một lần thử không rõ kết quả.

### 9.2. Một mã không dùng lại

Sau khi được chấp nhận và tiêu thụ, cùng mã đó phải bị từ chối khi cố dùng lại. Đây là thuộc tính cần kiểm thử, bao gồm trường hợp hai request hoặc hai tab gửi đồng thời.

Không tạo một cơ chế ứng dụng riêng tự chấp nhận lại mã vì người dùng nói “lần trước ứng dụng bị lỗi”. Nếu Keycloak đã tiêu thụ mã nhưng bước sau bị lỗi, mã có thể không còn dùng được dù user chưa vào trang ứng dụng.

### 9.3. Khi không rõ kết quả

Nếu bị mất mạng sau khi gửi mã, không giả định server chưa xử lý. Bắt đầu lại theo ngữ cảnh được hỗ trợ và xem chỉ số mã được yêu cầu tiếp theo.

Không gửi thử hàng loạt những mã còn lại. Nếu danh sách không còn nhất quán hoặc user không chắc đã bảo vệ được bí mật, dùng quy trình phục hồi/tạo lại phù hợp.

## 10. Điều cần làm sau một lần recovery

Dùng được mã có thể chỉ là tạm lấy lại khả năng đăng nhập. Tổ chức cần xác định bước tiếp theo tùy nguyên nhân:

| Nguyên nhân | Hành động cần cân nhắc |
| --- | --- |
| Điện thoại hết pin tạm thời | Không nhất thiết xóa authenticator chính; ghi nhận mã đã dùng |
| Mất điện thoại chứa OTP | Khôi phục/thay credential chính và đánh giá thiết bị/phiên liên quan |
| Nghi lộ cả bộ recovery | Thay hoặc thu hồi bộ mã, đánh giá quyền truy cập đã phát sinh |
| Nghi tài khoản bị chiếm | Xử lý credential, phiên, offline access và thông tin khôi phục theo sự cố |
| Gần hết mã | Tạo bộ mới trong ngữ cảnh đã xác minh, bảo đảm đã lưu |

Không giả định Keycloak tự ép mọi bước xử lý sự cố chỉ vì user dùng Recovery Authentication Code Form. Nếu nghiệp vụ cần hạn chế một số hành động sau recovery hoặc buộc hoàn tất credential chính, phải có thiết kế và tích hợp được kiểm chứng.

Một mã recovery không tự làm user được quyền bỏ các kiểm tra nghiệp vụ, scope hoặc mức xác thực đặc thù tại API.

## 11. Tạo lại và thu hồi bộ mã

### 11.1. Tạo lại là một thay đổi credential

User có thể tạo lại recovery codes qua khả năng quản lý tài khoản/required action được cung cấp. Hoạt động này cần được bảo vệ tương tự việc thêm hoặc thay credential.

Sau khi bộ mới được hoàn tất và có hiệu lực, cần xác minh bộ cũ không còn được chấp nhận theo hành vi thay bộ. Không coi một bản mã cũ vẫn nằm trên giấy là phương án dự phòng còn hợp lệ.

Cần kiểm thử riêng việc:

```text
Bắt đầu tạo lại nhưng hủy
Tải lại trang khi đang setup
Hoàn tất setup bộ mới
Dùng một mã chưa dùng của bộ cũ
Dùng mã đúng của bộ mới
```

Không giả định trạng thái đã được thay ngay khi trang sinh mã xuất hiện hoặc chưa thay chỉ vì user chưa vào ứng dụng. Căn cứ vào thao tác hoàn tất và kết quả xác minh ở bản triển khai.

### 11.2. Cạn mã

Warning Threshold giúp nhắc trước khi hết. Cần kiểm thử mã cuối cùng và việc hệ thống yêu cầu/tạo bộ mới trong luồng tương ứng của phiên bản.

Tổ chức không nên chờ đến lúc user đã mất mọi phương thức và không còn mã mới bắt đầu nghĩ về đường khôi phục.

### 11.3. Thu hồi credential bằng quản trị

Quản trị viên có thể kiểm tra metadata credential của đúng user:

```http
GET /admin/realms/training/users/USER_ID/credentials HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

Sau khi xác định chính xác credential recovery cần xử lý, API xóa credential có dạng:

```http
DELETE /admin/realms/training/users/USER_ID/credentials/CREDENTIAL_ID HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

`CREDENTIAL_ID` là ID credential nội bộ, không phải số thứ tự mã như `#1`. Không xóa mọi credential của user để thu hồi riêng bộ recovery.

Các endpoint credential được mô tả trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html). Tác nhân quản trị phải có quyền phù hợp; metadata không phải lý do để sao chép bí mật vào log.

### 11.4. Thu hồi mã và kết thúc phiên là hai phạm vi

Xóa hoặc thay bộ recovery không tự chứng minh mọi phiên đã được tạo bằng bộ cũ đều kết thúc, hoặc mọi access token đã bị thu hồi ngay. Nếu nghi mã từng bị dùng trái phép, cần đánh giá các phiên/token đã phát sinh và xử lý riêng theo mục tiêu sự cố.

## 12. Bảo vệ quy trình hỗ trợ khi người dùng không còn mã

Nếu user mất cả authenticator chính lẫn bộ recovery, đây là một tình huống khôi phục tài khoản cần xác minh phù hợp, không phải một request “tắt MFA giúp tôi” được chấp nhận chỉ vì biết email.

Một quy trình hỗ trợ cần có:

1. Xác định chính xác realm và user mục tiêu.
2. Thu thập bằng chứng theo chính sách đã định, tránh chỉ dựa vào thông tin công khai.
3. Phân biệt người yêu cầu thật với tình huống chiếm email hoặc chiếm phiên.
4. Giới hạn quyền của người hỗ trợ và phạm vi credential có thể thay.
5. Thực hiện hành động cấp lại/khôi phục đã được cho phép.
6. Thông báo phù hợp và ghi audit không chứa bí mật.
7. Xác minh user thiết lập lại phương thức chính, dự phòng và các phiên liên quan.

Không yêu cầu user đọc recovery code cho nhân viên hỗ trợ qua điện thoại hay gửi cả bộ mã trong ticket. Nhân viên hỗ trợ cần xác minh quy trình, không trở thành nơi nhận và giữ credential của user.

Nếu tổ chức cần bước chờ hoặc phê duyệt bổ sung cho tài khoản có đặc quyền, phải thiết kế trước và truyền đạt rõ. Không tự bịa một ngoại lệ cấp bách để bỏ toàn bộ kiểm tra khi nhận yêu cầu gấp.

## 13. Giới hạn thử, chống phishing và chính sách mức xác thực

### 13.1. Chặn đoán mã

Cần bật và kiểm thử brute-force detection/rate limiting phù hợp. Recovery code vẫn là một bí mật được nhập vào hệ thống; không dựa vào việc nó “dài” để bỏ mọi giới hạn thử.

Kiểm tra các bộ đếm thật sự được áp dụng cho execution recovery ở phiên bản đang chạy, nhất là khi phối hợp nhiều bước thành công/thất bại trong flow.

### 13.2. Không gán cùng tính chất cho mọi yếu tố thứ hai

Mật khẩu cộng recovery code có thể là một đường dự phòng được tổ chức chấp nhận. Nhưng nếu một hành động yêu cầu phương thức chống phishing hoặc ràng buộc thiết bị cụ thể, đường mã nhập lại không tự đáp ứng cùng tính chất.

Nếu dùng ACR/LoA, cách gán mức phải phản ánh chính sách thực tế. Không gán một mức có ý nghĩa “hardware-backed, phishing-resistant” cho cả đường recovery chỉ để các phương thức Alternative trông tương đương trên giao diện.

### 13.3. Kiểm tra tại tài nguyên

API vẫn phải kiểm tra token/ngữ cảnh tin cậy, quyền nghiệp vụ và yêu cầu mức/độ mới. Không tin một tham số do frontend tự gắn như `usedRecovery=false`.

Nếu nghiệp vụ cần biết phương thức recovery đã được dùng, phải thiết kế nguồn dữ liệu tin cậy và kiểm chứng khả năng cung cấp của Keycloak/tích hợp. Không mặc định một custom claim như vậy có sẵn trong mọi token.

## 14. Quan sát và vòng đời dữ liệu

Các sự kiện hữu ích gồm:

```text
Đã yêu cầu tạo recovery credential
Đã hoàn tất setup hoặc thay bộ
Đã dùng recovery authentication
Thất bại lặp lại khi dùng recovery
Credential recovery bị xóa
Hành động hỗ trợ cấp lại quyền truy cập
```

Cần kiểm tra phiên bản và cấu hình sự kiện thực tế; danh sách trên là nhu cầu quan sát, không phải lời hứa mọi event có sẵn với cùng tên.

Một bản ghi nghiệp vụ có thể như sau:

```json
{
  "event": "RECOVERY_CREDENTIAL_REPLACED",
  "realm": "training",
  "targetUserId": "USER_ID",
  "performedBy": "SELF_SERVICE",
  "verificationContext": "VERIFIED_CREDENTIAL_MANAGEMENT",
  "result": "COMPLETED"
}
```

Không ghi giá trị mã, ảnh chụp bộ mã, password, OTP secret hoặc token vào event. Cần giới hạn cả công cụ phân tích phiên, ghi hình màn hình và cơ chế hỗ trợ từ xa trên trang hiển thị bí mật.

### 14.1. Thông báo thay đổi

Thông báo về tạo lại hoặc thay đổi credential giúp user phát hiện việc họ không thực hiện. Tuy nhiên, đừng gửi chính bộ recovery codes trong thông báo đó.

Tần suất và kênh thông báo phải tránh việc một tác nhân lạm dụng gây spam. Đồng thời, việc đổi địa chỉ nhận thông báo cũng là thay đổi bảo mật cần được bảo vệ.

### 14.2. Sao lưu và phục hồi hệ thống

Khôi phục một snapshot cũ có thể đưa trạng thái credential về quá khứ. Nhóm vận hành cần xem xét hệ quả đối với mã đã tiêu thụ hoặc bộ đã bị thu hồi sau thời điểm backup.

Không tự sửa trực tiếp dữ liệu credential để “đồng bộ lại số thứ tự”. Phục hồi cần có quy trình đánh giá trạng thái bí mật và thu hồi/thay credential phù hợp.

## 15. Ma trận kiểm thử

| Ca | Điều cần kiểm chứng |
| --- | --- |
| User có OTP và recovery | Đường OTP bình thường và Try Another Way đều đúng |
| User chỉ có OTP | Không giả định đã được cấp recovery nếu chưa setup |
| User chưa có cả hai | Không được bỏ MFA ngoài ý muốn do conditional false |
| Mã đúng số thứ tự | Được chấp nhận theo flow và bị tiêu thụ |
| Mã đã dùng | Bị từ chối khi thử lại |
| Mã chưa dùng nhưng sai thứ tự | Xử lý đúng cơ chế Keycloak; không coi mọi mã đều thay thế được nhau |
| Hai tab cùng gửi một mã | Không tạo khả năng dùng lại thành công ngoài thuộc tính một lần |
| Response mất sau khi gửi mã | Có thể xác định mã tiếp theo cần dùng mà không replay mù |
| Flow lỗi sau bước recovery | Không suy ra mã chắc chắn chưa được tiêu thụ |
| Setup bị hủy hoặc tải lại | Không tạo trạng thái bí mật/credential ngoài dự kiến |
| Thay bộ mã | Bộ cũ bị vô hiệu theo hành vi đã xác minh, bộ mới hoạt động |
| Còn ít mã hoặc dùng mã cuối | Cảnh báo và tạo lại theo bản triển khai |
| Thu hồi credential | Không dùng được credential cũ ở lần xác thực mới |
| Phiên tồn tại trước thu hồi | Ghi nhận và xử lý theo chính sách phiên/token riêng |
| Nhân viên hỗ trợ không đủ quyền | Không được xóa/cấp lại credential trái phạm vi |
| Đăng nhập IdP hoặc cookie SSO | Xác minh phạm vi recovery/MFA thật sự được áp dụng |

Dùng tài khoản và mã thử nghiệm do nhóm kiểm soát. Báo cáo chỉ ghi số thứ tự hoặc mã định danh giao dịch đã che, không ghi giá trị bí mật.

## 16. Bài thực hành hoàn chỉnh

Trong realm thử nghiệm:

1. Kiểm tra feature, required action và Browser flow có hiệu lực.
2. Chuẩn bị nhánh mật khẩu cùng nhóm OTP/recovery theo chính sách.
3. Bật Recovery Authentication Codes action và các tùy chọn onboarding cần dùng.
4. Tạo bộ mã cho user thử nghiệm và lưu vào nơi thử được kiểm soát.
5. Đăng xuất rồi đăng nhập bằng mật khẩu và mã được yêu cầu.
6. Thử dùng lại mã đó và thử một mã sai thứ tự.
7. Tạo lại bộ mã, kiểm tra bộ cũ và bộ mới.
8. Thử tình huống mất phương thức chính và khôi phục phương thức chính sau khi vào được tài khoản.
9. Thử xóa đúng credential recovery, đồng thời quan sát các phiên đang có.
10. Xác minh audit và thông báo không chứa mã thật.

Một đường khôi phục đáng tin cậy phải giúp người dùng hợp lệ quay lại mà vẫn giữ được điều kiện xác thực phù hợp. Điều đó đòi hỏi cấu hình flow đúng, cấp và lưu bí mật có kiểm soát, thuộc tính dùng một lần được kiểm thử và một quy trình thay/thu hồi không làm xuất hiện đường vào yếu hơn chính sách.