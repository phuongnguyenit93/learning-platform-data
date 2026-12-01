# Cấu hình mật khẩu ban đầu và mật khẩu tạm thời

Khi quản trị viên tạo một user mới, tài khoản đó chưa chắc đã có credential dùng được để đăng nhập. Một quy trình cấp tài khoản cần quyết định ai đặt mật khẩu, cách giao quyền kiểm soát cho chủ tài khoản và điều kiện nào phải hoàn thành trước khi vào ứng dụng.

Bài học thuộc chương **Người dùng và hồ sơ**, tập trung vào mật khẩu ban đầu của user, cờ Temporary và hành động bắt buộc đổi mật khẩu. Nội dung dành cho hệ thống danh tính dùng chung, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng tích hợp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt tạo user với cấp credential và cấp quyền.
- Chọn giữa mật khẩu do quản trị viên đặt và hành trình để người dùng tự đặt.
- Cấu hình password ban đầu qua Admin Console hoặc Admin REST API.
- Giải thích đúng ý nghĩa của Temporary và `UPDATE_PASSWORD`.
- Phân biệt đổi ở lần đăng nhập tiếp theo với hết hạn theo thời gian.
- Kiểm chứng rằng password mới dùng được và password ban đầu đã bị thay thế.
- Bảo vệ secret trong bàn giao, script, log và môi trường thử nghiệm.

Ví dụ dùng realm `acme-users-lab` và user tổng hợp `learner-onboarding-lab`. Không đặt lại password của người dùng thật chỉ để hoàn thành bài thực hành.

## 2. Ba bước không nên gộp làm một

```text
Tạo user → Cấp credential/phương thức đăng nhập → Cấp quyền theo nghiệp vụ
```

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| Tạo user | Tài khoản có tồn tại và được bật không? | Có user ID và hồ sơ |
| Cấp credential | User chứng minh quyền kiểm soát tài khoản bằng gì? | Password, passkey hoặc IdP theo thiết kế |
| Cấp quyền | Tài khoản được làm gì sau xác thực? | Học viên của nhóm/lớp được phép |

Tạo user thành công chưa chứng minh đăng nhập được. Đăng nhập được cũng chưa chứng minh đã có role để truy cập khóa học.

Không dùng việc thêm quyền quản trị để chữa lỗi password hoặc required action. Đây là các lớp vấn đề khác nhau.

## 3. Chọn đúng nơi quản lý password

Không phải mọi user hiển thị trong Keycloak đều nên được cấp password cục bộ.

| Nguồn tài khoản | Điều cần xác định trước khi đặt password |
|---|---|
| User cục bộ trong realm | Chính sách password và quy trình onboarding |
| User từ LDAP/nguồn liên kết | Chế độ đọc/ghi, nguồn giữ password và quy tắc cập nhật |
| User đăng nhập qua IdP bên ngoài | Có chủ đích cho thêm đường password cục bộ hay không |
| Service account | Cơ chế xác thực client, không dùng như user tương tác thông thường |

Ví dụ, nhân viên bắt buộc đi qua IdP doanh nghiệp không nên tự được mở một đường password cục bộ chỉ vì quản trị viên thấy nút đặt password. Đường mới có thể không đi qua cùng chính sách MFA hoặc vòng đời nghỉ việc.

Với nguồn liên kết, hành vi cập nhật cần phù hợp chế độ provider và quyền ở nguồn. Không thử nhiều lần để vượt một cấu hình chỉ đọc; xác định đúng nơi có thẩm quyền.

## 4. Mật khẩu ban đầu có thể được cấp theo hai hướng

### 4.1. Quản trị viên đặt giá trị ban đầu

Quản trị viên đặt một password riêng cho user, bàn giao theo kênh được kiểm soát và thường yêu cầu người dùng đổi trước khi hoàn tất đăng nhập.

Hướng này cần quản lý việc người khác từng biết secret. Credential phải riêng cho từng user, không phải một password chung cho cả lớp hoặc cả đợt nhân viên mới.

### 4.2. Người dùng tự đặt qua hành trình được xác minh

Hệ thống có thể gửi hành động cập nhật password đến địa chỉ đã được quản lý phù hợp hoặc cho người dùng đi qua một hành trình đăng ký được thiết kế đúng.

Khi đó, quản trị viên không nhất thiết phải tạo và truyền một password ban đầu mà mình biết. Tuy nhiên, link hành động là thông tin nhạy cảm; nó cần thời gian hiệu lực, người nhận và URL đúng.

Lựa chọn phải dựa trên nguồn danh tính, khả năng email, chính sách xác minh và rủi ro của hệ thống. Không tự dùng một email chưa được kiểm soát làm bằng chứng đủ cho mọi tài khoản có đặc quyền.

## 5. Temporary thực sự có nghĩa gì?

Khi đặt password trong Keycloak, cờ **Temporary** điều khiển yêu cầu người dùng thay password ở lần đăng nhập cần hoàn thành hành động đó. Nếu Temporary tắt, user được phép giữ giá trị đã được cấp, trừ các chính sách khác yêu cầu thay đổi. [Hướng dẫn đặt password cho user](https://www.keycloak.org/docs/latest/server_admin/index.html).

### 5.1. Bảng phân biệt

| Khái niệm | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|
| Password ban đầu | Giá trị dùng để bắt đầu kiểm soát tài khoản | Luôn là password tạm |
| Temporary bật | Yêu cầu đổi password trong hành trình đăng nhập | Tự hết hạn sau một số phút mặc định |
| Temporary tắt | Không buộc đổi chỉ vì cờ này | Password được dùng vĩnh viễn bất chấp policy |
| `UPDATE_PASSWORD` | Hành động cần hoàn thành để cập nhật password | Một password mới đã được tạo sẵn |
| Link hành động có lifespan | Link có thời gian hiệu lực riêng | TTL mặc định của password tạm |

### 5.2. Password tạm không phải OTP

Nếu người dùng nhập password tạm rồi đóng trình duyệt trước khi hoàn tất thay đổi, không nên mặc định giá trị đó đã tự bị tiêu hủy như mã dùng một lần.

Người biết password tạm có thể cố đi qua hành trình trước chủ tài khoản. Vì vậy, Temporary không thay thế xác minh người nhận hoặc bảo vệ kênh bàn giao.

Nếu nghiệp vụ yêu cầu tài khoản chưa nhận phải hết hiệu lực sau một khoảng thời gian, cần thiết kế chính sách/provisioning hoặc hành trình có thời hạn phù hợp. Đừng chỉ bật Temporary rồi kết luận đã có cơ chế hết hạn theo thời gian.

### 5.3. Khác với tài khoản bootstrap quản trị

Temporary admin account dùng để bootstrap hoặc phục hồi quyền quản trị là một khái niệm vòng đời tài khoản. Cờ Temporary trên password là hành vi của credential/hành trình đổi password.

Tắt Temporary của một password không biến tài khoản bootstrap thành tài khoản quản trị thường trực. Bài này xử lý password của user; quy trình thu hồi tài khoản bootstrap cần được quản lý riêng.

## 6. Chuẩn bị password policy trước khi cấp tài khoản

Cấu hình policy của realm trước khi tạo hàng loạt credential. Những nhóm điều kiện có thể gồm độ dài, giá trị bị cấm, liên hệ với username/email hoặc hạn chế dùng lại theo chính sách.

Không coi mọi realm mới đều đã có sẵn một chính sách phù hợp production. Kiểm tra cấu hình thực tế và đối chiếu yêu cầu của tổ chức.

Khi policy được đổi, password đã lưu không tự biến thành một chuỗi mới đáp ứng điều kiện vừa thêm. Cần kế hoạch áp dụng với user hiện có và hành trình cập nhật phù hợp. [Password policies trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html).

### 6.1. Hai giá trị đều cần đúng policy

- Password ban đầu do quản trị viên đặt cần đáp ứng quy tắc hiện hành được áp dụng cho thao tác đó.
- Password người dùng chọn sau đó phải được kiểm tra ở bước cập nhật.

Không tắt policy để nhập một password mẫu yếu rồi quên bật lại. Cũng không dùng lại username hoặc thông tin hồ sơ dễ đoán chỉ vì credential dự kiến được dùng trong thời gian ngắn.

### 6.2. Hash không phải cách bàn giao password

Với password cục bộ, Keycloak quản lý biểu diễn credential và việc hash theo cấu hình được hỗ trợ. Quản trị viên không cần tự tạo một hash rồi điền vào ô đặt password thông thường.

Không lưu password rõ vào custom attribute để sau này “đọc lại cho người dùng”. Nếu user quên password, thực hiện quy trình đặt lại có xác minh, không lấy lại secret cũ.

Với nguồn ngoài, cách lưu và xử lý credential cần theo hệ thống có thẩm quyền; không suy từ user cục bộ sang mọi provider.

## 7. Đặt password ban đầu qua Admin Console

### Bước 1: Xác nhận đúng user

Trong môi trường lab:

1. Đăng nhập bằng quản trị viên có quyền quản lý credential phù hợp.
2. Chọn realm `acme-users-lab`.
3. Tìm user `learner-onboarding-lab`.
4. Đối chiếu user ID, username và thông tin tổng hợp đã chuẩn bị.
5. Xác nhận nguồn tài khoản là loại cho phép đặt password theo thiết kế.

Không chỉ nhìn tên hiển thị rồi chọn user; tên có thể trùng. Đặc biệt khi quản lý nhiều realm, phải đối chiếu realm và ID tài nguyên.

### Bước 2: Mở credential của user

Mở phần **Credentials**. Nếu chưa có password, giao diện cung cấp thao tác đặt; nếu đã có, thao tác có thể được trình bày như reset. Tên nút và vị trí có thể thay đổi theo phiên bản.

Tạo password dài, khó đoán, riêng cho tài khoản bằng trình quản lý password hoặc cơ chế sinh secret phù hợp. Không dùng một giá trị cố định được chép nguyên trong tài liệu học tập.

### Bước 3: Chọn Temporary có chủ đích

Với bài onboarding của user:

```text
Temporary: bật
Mục tiêu: người dùng phải chọn password mới trong lần đăng nhập hoàn tất tiếp theo
```

Nhập và xác nhận password theo giao diện, sau đó lưu thao tác. Kiểm tra thông báo kết quả và hành động bắt buộc liên quan theo khả năng phiên bản.

Với trường hợp người dùng tự đặt password thường trực ngay tại phiên của chính mình, lựa chọn có thể khác. Điều quan trọng là lý do của cờ Temporary phải được ghi rõ, không dựa vào vị trí mặc định của công tắc.

### Bước 4: Xem lại điều kiện tài khoản

Trước bàn giao, xác nhận:

- User đã bật ở thời điểm được phép sử dụng.
- Realm và client thử nghiệm hoạt động.
- Các required action cần thiết được cấu hình và hỗ trợ trong luồng.
- Username hoặc cách nhập tài khoản đã rõ.
- MFA, email hoặc hồ sơ bắt buộc không bị bỏ qua ngoài chính sách.

Không xóa toàn bộ required action để làm mất một thông báo “tài khoản chưa hoàn tất”. Hãy xử lý đúng bước đang còn thiếu.

## 8. Đặt password bằng Admin REST API

Endpoint quản trị nhận `CredentialRepresentation` để thiết lập password cho đúng user:

```http
PUT /admin/realms/acme-users-lab/users/<user-id-da-xac-nhan>/reset-password HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Content-Type: application/json

{
  "type": "password",
  "value": "<gia-tri-password-duoc-cap-an-toan>",
  "temporary": true
}
```

`value` là placeholder để mô tả cấu trúc, không phải password mẫu. Công cụ thật phải tạo payload tại runtime bằng giá trị được bảo vệ và không ghi nó vào log hoặc artifact dùng chung.

Tham số `{realm}` là tên realm; `{user-id}` là ID nội bộ của user, không phải username tùy ý. API mô tả thành công bằng `204`, nhưng vẫn cần kiểm chứng trạng thái và hành trình user. [API reset password Keycloak](https://www.keycloak.org/docs-api/latest/rest-api/).

### 8.1. Những điều công cụ phải xử lý

- HTTPS khi truyền credential qua mạng.
- Quyền tối thiểu phù hợp với việc đặt lại password.
- Tránh in request body, token quản trị hoặc secret vào log lỗi.
- Kiểm tra đúng user ngay trước thay đổi.
- Phân biệt lỗi policy, lỗi nguồn user và lỗi quyền.
- Không retry mù một thao tác đặt password khi không rõ request trước đã hoàn tất chưa.

Nếu request timeout, có thể cần đọc trạng thái và thử hành trình theo quy trình để xác định kết quả. Việc sinh password khác rồi gửi lại có thể làm giá trị vừa bàn giao mất hiệu lực ngoài ý muốn.

### 8.2. Không dùng API đọc credential để lấy password cũ

Danh sách metadata credential không phải cơ chế trả password dạng rõ. Thiết kế công cụ hỗ trợ người dùng không nên dựa trên khả năng đọc lại secret.

Cũng không truyền password trong query string để tiện thử API. Query string có thể được lưu ở nhiều lớp log và lịch sử công cụ.

## 9. Bàn giao quyền kiểm soát tài khoản

Khi quản trị viên biết password ban đầu, bàn giao cần trả lời:

```text
Ai là người nhận đã được xác minh?
Kênh nào được phép chuyển secret?
Người nhận phải dùng URL nào?
Khi nào phải hoàn thành đổi password?
Làm gì nếu quá hạn hoặc nghi secret bị lộ?
```

Dùng credential riêng từng người và cơ chế chia sẻ secret có kiểm soát theo chính sách. Không đặt toàn bộ username/password của một đợt tài khoản vào bảng chia sẻ rộng.

Có thể gửi hướng dẫn không chứa secret riêng với thông tin nhạy cảm theo quy trình. Tuy nhiên, việc chia thành hai tin nhắn không tự tạo an toàn nếu cả hai đều ở cùng nơi mọi người truy cập được.

Người dùng cần biết cách xác nhận đúng hostname đăng nhập. Không yêu cầu họ cung cấp password mới hoặc mã MFA cho quản trị viên để chứng minh đã đổi xong.

### 9.1. Sau khi đổi, quản trị viên không cần biết giá trị mới

Bằng chứng hoàn tất là trạng thái hành động và phép đăng nhập phù hợp, không phải một tin nhắn chứa password mới.

Dọn các bản lưu password ban đầu không còn cần, đồng thời hiểu rằng dọn file/chat không thể thu hồi một secret nếu nó vẫn còn hiệu lực. Nếu có nghi vấn, thay thế hoặc thu hồi ở nơi có thẩm quyền theo quy trình.

## 10. Hành trình đổi password lần đầu

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant K as Keycloak
    participant A as Ứng dụng
    U->>A: Mở trang cần đăng nhập
    A-->>U: Chuyển đến luồng xác thực Keycloak
    U->>K: Username và password ban đầu
    K->>K: Kiểm tra credential và trạng thái tài khoản
    K-->>U: Yêu cầu Update Password
    U->>K: Password mới và xác nhận
    K->>K: Kiểm tra policy, lưu credential mới
    K->>K: Tiếp tục required action khác nếu có
    K-->>U: Hoàn tất luồng xác thực theo giao thức
    U->>A: Trở về ứng dụng
```

Sơ đồ minh họa luồng tương tác; MFA hoặc các required action khác có thể thêm bước theo cấu hình.

Keycloak có các required action được yêu cầu sau khi người dùng cung cấp credential. `UPDATE_PASSWORD` thể hiện yêu cầu cập nhật, nhưng việc đăng nhập hoàn tất còn có thể phụ thuộc những bước khác. [Required actions của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### 10.1. Không dùng cookie cũ để chứng minh password mới

Một tab mới cùng profile có thể dùng lại phiên SSO nên không hỏi password. Để kiểm chứng credential, dùng cửa sổ riêng tư hoặc profile thử nghiệm độc lập và thực hiện đường xác thực phù hợp.

Nếu muốn kiểm tra password mới, cần bảo đảm lần thử thực sự dùng phương thức password dự kiến chứ không tự động chuyển qua IdP hoặc passkey.

### 10.2. Password ban đầu bị thay thế

Sau khi chọn một giá trị mới khác và hoàn tất cập nhật:

- Password mới phải dùng được trong lần xác thực mới theo chính sách.
- Password ban đầu phải không còn xác thực được.
- Hành động đổi password do lần cấp tạm này không được yêu cầu lặp lại vô cớ.
- Các yêu cầu khác như MFA vẫn phải được thực hiện đúng.

Chỉ kiểm tra thất bại cũ trong phạm vi cần thiết, tránh thử liên tục dẫn đến trạng thái chống brute force làm nhiễu kết quả.

## 11. Gửi hành động để người dùng tự đặt hoặc đổi password

Khi hệ thống có email và quy trình người nhận phù hợp, quản trị viên có thể gửi yêu cầu `UPDATE_PASSWORD` thay vì trực tiếp giao một password mình đã đặt.

Ví dụ API minh họa với lifespan của link được chọn cho lab:

```http
PUT /admin/realms/acme-users-lab/users/<user-id-da-xac-nhan>/execute-actions-email?lifespan=900 HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Content-Type: application/json

["UPDATE_PASSWORD"]
```

`900` là số giây trong ví dụ, không phải khuyến nghị mặc định cho mọi môi trường. Link có vòng đời riêng; nó không đặt TTL cho password ban đầu theo cùng giá trị.

API hỗ trợ gửi email để thực hiện các action; các tham số client/redirect, khi dùng, phải hợp lệ theo client đích. Endpoint reset-password-email cũ đã được tài liệu hóa là deprecated và hướng sang execute-actions-email với `UPDATE_PASSWORD`. [API email hành động](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 11.1. Các điều kiện cần kiểm chứng

- Email và nguồn xác minh người nhận phù hợp với độ nhạy tài khoản.
- SMTP của đúng realm hoạt động.
- Link dùng đúng HTTPS, hostname, realm và base path trong môi trường mạng thật.
- Thời gian hiệu lực phù hợp quy trình.
- Người dùng có thể hoàn tất action theo flow và policy.
- Link không bị ghi vào log hoặc chia sẻ như nội dung thông thường.

SMTP chấp nhận thư chưa chứng minh người dùng đã nhận và hoàn thành cập nhật. Bài kiểm thử cần theo dõi đến kết quả tài khoản.

## 12. Password, MFA và phiên là những lớp riêng

Một password mới không tự chứng minh tài khoản đã có MFA. Ngược lại, có OTP không giải quyết việc password ban đầu bị giao nhầm người nếu quy trình chưa xác minh chủ tài khoản.

Khi cấp tài khoản, xác định đầy đủ các bước onboarding cần thiết. Đừng tắt `CONFIGURE_TOTP` hoặc một action liên quan chỉ để bỏ qua màn hình trong lab rồi giữ cấu hình đó cho production.

### 12.1. Reset password và phiên đang tồn tại

Không mặc định mọi cách đổi/reset password ở mọi phiên bản, provider và flow có cùng hành vi với phiên. Xác định rõ yêu cầu: cần kết thúc những phiên nào, xử lý refresh/offline session ra sao và ứng dụng ngoài Keycloak phản ứng thế nào.

Nếu lý do reset là nghi bị xâm nhập, quy trình còn phải xem các credential khác, phiên, token và dấu hiệu thao tác bất thường. Chỉ đổi password không tự hoàn thành toàn bộ ứng phó tài khoản bị chiếm.

Một API xác minh access token cục bộ có thể có chính sách chấp nhận token đã phát hành đến khi hết hiệu lực. Không hứa rằng đặt password mới luôn làm mọi token ở mọi nơi biến mất tức thời.

### 12.2. Luồng không tương tác và required action

Một request giao thức không có giao diện để người dùng cập nhật password có thể không hoàn tất khi tài khoản đang còn required action. Đây là lý do cần kiểm tra đúng loại flow trong lab.

Không xóa yêu cầu bảo mật để làm một script lấy token chạy được. Với tự động hóa, dùng loại client và credential phù hợp nhiệm vụ thay vì biến user đang onboarding thành tài khoản máy dùng chung.

## 13. Bài thực hành hai tài khoản tổng hợp

Chuẩn bị hai user cục bộ riêng trong realm lab:

```text
learner-temp-lab       → password ban đầu Temporary bật
learner-regular-lab    → password ban đầu Temporary tắt cho mục tiêu so sánh
```

Không dùng cùng password cho hai user. Giá trị thứ hai cũng chỉ là credential lab được bảo vệ, không phải mẫu bàn giao mặc định cho người dùng thật.

### Phần A: Tài khoản có password tạm

1. Kiểm tra đúng realm, user ID và policy.
2. Đặt password ban đầu với Temporary bật.
3. Đăng nhập qua client thử nghiệm bằng profile trình duyệt riêng.
4. Xác nhận người dùng được yêu cầu cập nhật password.
5. Thử một giá trị không đáp ứng một policy đã chọn để quan sát từ chối trong phạm vi lab.
6. Nhập giá trị mới hợp lệ, riêng và khác password ban đầu.
7. Hoàn thành các bước còn lại.
8. Đăng nhập mới để xác nhận password mới hoạt động.
9. Kiểm tra một lần rằng password ban đầu không còn xác thực được.

### Phần B: Tài khoản không có yêu cầu đổi do cờ Temporary

1. Đặt password với Temporary tắt.
2. Kiểm tra không có `UPDATE_PASSWORD` từ một nguồn/chính sách khác làm nhiễu phép so sánh.
3. Đăng nhập bằng phiên độc lập.
4. Xác nhận không bị buộc đổi chỉ vì cờ Temporary.
5. Ghi những required action khác nếu vẫn xuất hiện.

Kết quả không được diễn giải thành “Temporary tắt thì user không bao giờ phải đổi password”. Policy hết hạn hoặc hành động do quản trị viên yêu cầu vẫn có thể tác động.

### Phần C: Hành động qua email nếu đã có sandbox

Gửi một email `UPDATE_PASSWORD` cho user tổng hợp. Kiểm tra email, link, thời hạn và kết quả cuối. Không tải email chứa link còn hiệu lực lên báo cáo công khai.

## 14. Chẩn đoán lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| User có trong danh sách nhưng không đăng nhập được | Đã có credential chưa, enabled và đúng nguồn user không? |
| Đặt password bị từ chối | Policy, quyền, trạng thái nguồn liên kết và dữ liệu request |
| Temporary tắt nhưng vẫn bị hỏi đổi | `UPDATE_PASSWORD`, policy khác hoặc trạng thái nguồn ngoài |
| Temporary bật nhưng không thấy màn hình đổi | Có thực sự dùng user và password mới qua flow tương tác không? |
| Đổi xong vẫn bị hỏi lại | Flow/action, policy nguồn ngoài và cập nhật credential có hoàn tất không? |
| Profile trình duyệt đăng nhập không hỏi password | Phiên SSO hoặc phương thức xác thực khác đang được dùng |
| API reset trả `403` | Quyền quản lý credential của đúng user/realm |
| Request báo thành công nhưng credential bàn giao không dùng được | Đúng user, đúng realm, lần ghi đè sau đó hoặc kênh bàn giao sai |
| Email không đến | SMTP, người nhận, thời điểm, queue và chính sách gửi |
| Link mở sai server | Hostname/proxy/base path và thiết bị đang mở |
| Password cũ bị từ chối cùng password mới | Kiểm tra chống brute force, user enabled và phương thức đang được dùng |

Không cung cấp password thật cho người hỗ trợ để họ thử hộ. Gửi phiên bản, realm, loại tài khoản, thao tác, thời điểm và thông báo đã làm sạch là đủ để bắt đầu khoanh vùng.

Không bật log request body chứa secret chỉ để tìm lỗi policy. Nếu cần dữ liệu quan sát bổ sung, chọn cơ chế không lộ giá trị credential.

## 15. Quản lý bằng chứng và dọn lab

Bằng chứng nên gồm:

```text
Realm, phiên bản và user ID:
Nguồn tài khoản:
Password policy được dùng cho phép thử:
Temporary đã chọn:
Required action quan sát:
Kết quả đổi ở lần đăng nhập đầu:
Kết quả đăng nhập mới:
Kết quả kiểm tra password ban đầu:
MFA/phiên đã kiểm chứng tới đâu:
Artifact hoặc credential lab còn giữ:
```

Không ghi password, OTP, QR MFA, cookie, access token hoặc link hành động còn hiệu lực vào báo cáo.

Kết thúc lab:

- Thu hồi hoặc xóa đúng user thử theo quyết định vòng đời.
- Xử lý phiên và credential của công cụ quản trị chuyên dùng cho lab.
- Dọn thư sandbox và các bản lưu secret không còn cần.
- Không xóa password policy chung hoặc user của người khác để đưa môi trường về trạng thái mặc định.
- Nếu giữ user để học tiếp, lưu credential bằng cơ chế được kiểm soát và ghi rõ người chịu trách nhiệm.

## 16. Câu hỏi tự kiểm tra

1. Tạo user, đặt credential và gán role giải quyết ba câu hỏi nào khác nhau?
2. Temporary bật có tự đặt thời gian hết hạn theo phút cho password không?
3. Vì sao password tạm không thể được coi như OTP?
4. Khi nào không nên tự thêm password cục bộ cho user đang đăng nhập qua IdP ngoài?
5. Temporary tắt nhưng user vẫn bị hỏi đổi có thể đến từ đâu?
6. Vì sao không dùng một tab mới cùng profile để chứng minh password mới hoạt động?
7. Đổi policy có tự làm mọi password cũ trở thành giá trị phù hợp policy mới không?
8. Link `UPDATE_PASSWORD` và password tạm có những vòng đời nào khác nhau?
9. Sau reset vì nghi bị xâm nhập, còn phải xem những trạng thái nào ngoài password?
10. Quản trị viên nên dùng bằng chứng gì thay vì yêu cầu user gửi password mới?

Cấp password ban đầu là một bước chuyển giao quyền kiểm soát tài khoản. Một quy trình hoàn chỉnh cần đúng chủ thể, đúng nguồn credential, yêu cầu đổi có chủ đích và kiểm chứng bằng lần xác thực mới mà không làm lộ secret.