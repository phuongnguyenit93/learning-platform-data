# Thiết lập đăng nhập, ghi nhớ đăng nhập và xác minh email

Các tùy chọn đăng nhập của realm quyết định người dùng dùng định danh nào, có thể tự đăng ký hay khôi phục tài khoản không và cần hoàn tất những bước nào trước khi tiếp tục vào ứng dụng. Tính năng ghi nhớ đăng nhập liên quan đến cookie và phiên SSO; xác minh email liên quan đến việc chứng minh khả năng kiểm soát một địa chỉ thư. Chúng phục vụ các mục tiêu khác nhau và cần được cấu hình cùng chính sách phiên, luồng xác thực và hệ thống gửi thư.

Bài học dùng một realm ứng dụng để giải thích các lựa chọn, tác động và cách kiểm chứng. Nội dung áp dụng cho mọi loại client tích hợp Keycloak, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Chuẩn bị trước khi thay đổi cấu hình

Giả sử realm là `workforce-lab`, có địa chỉ:

```text
https://id.auth-lab.test:8443/realms/workforce-lab
```

Chuẩn bị:

- Tài khoản quản trị có quyền thay đổi thiết lập realm.
- Một client thử nghiệm dùng luồng đăng nhập đã hoạt động.
- Một hồ sơ trình duyệt riêng cho người dùng.
- Người dùng lab có credential dùng được.
- Một hộp thư thử nghiệm hoặc hệ thống nhận thư lab mà người học kiểm soát.
- SMTP đã được chuẩn bị nếu sẽ kiểm tra xác minh hoặc khôi phục qua email.

Không sử dụng email giả không nhận được thư cho bước kiểm tra gửi liên kết. Có thể dùng dữ liệu giả ở các bài tạo user, nhưng bài xác minh email cần một đường nhận thư thực sự trong môi trường lab.

Ghi lại cấu hình hiện tại trước khi thay đổi. Vì các lựa chọn này ở cấp realm, chúng có thể ảnh hưởng nhiều client dùng chung SSO, không chỉ trang đăng nhập đang mở trong một tab.

## 2. Phân biệt các mục tiêu của cấu hình

| Nhóm lựa chọn | Câu hỏi cần trả lời | Thành phần liên quan |
| --- | --- | --- |
| Định danh đăng nhập | Người dùng nhập username, email hay cả hai? | Cấu hình realm, user profile, nguồn người dùng |
| Đăng ký và khôi phục | Người dùng có tự tạo hoặc khôi phục tài khoản không? | Registration flow, reset credentials flow, SMTP |
| Ghi nhớ đăng nhập | Trình duyệt và phiên có được duy trì theo chính sách lâu hơn không? | Cookie, SSO session, thời hạn Remember Me |
| Xác minh email | Địa chỉ email đã được người dùng chứng minh quyền kiểm soát chưa? | Email verified, required action, SMTP, action token |

Không nên bật mọi tùy chọn cùng lúc rồi kiểm tra bằng một tài khoản đã có sẵn phiên. Cách đó làm khó việc xác định thay đổi nào tạo ra hành vi đang quan sát.

## 3. Chọn định danh đăng nhập

Trong phần thiết lập đăng nhập của realm, Keycloak thường cung cấp các lựa chọn liên quan đến username và email. Tên trường và vị trí có thể khác theo phiên bản, nhưng cần phân biệt ý nghĩa.

### 3.1. Cho phép đăng nhập bằng email

Tùy chọn tương tự `Login with email` cho phép người dùng dùng email làm đầu vào đăng nhập theo điều kiện và cấu hình liên quan. Nó không có nghĩa mọi username đã được đổi thành email.

Ví dụ:

```text
username: learner01
email: learner01@lab-mail.example
```

Người dùng có thể đăng nhập bằng `learner01` hoặc email nếu chính sách cho phép. `sub` trong token vẫn là định danh chủ thể do issuer cung cấp, không nên bị ứng dụng thay bằng giá trị email đang dùng để đăng nhập.

Email có thể thay đổi. Không dùng nó làm khóa bất biến của người dùng trong mọi bảng nghiệp vụ chỉ vì giao diện đăng nhập chấp nhận email.

### 3.2. Dùng email làm username

Tùy chọn tương tự `Email as username` là một lựa chọn khác: email được dùng làm username trong mô hình tài khoản theo cấu hình đó.

Trước khi bật trên realm đã có người dùng, cần xem xét:

- Tài khoản hiện tại có email đầy đủ và hợp lệ không?
- Có email trùng lặp không?
- Thay đổi email có tác động thế nào tới trải nghiệm đăng nhập và hệ thống liên quan?
- Nguồn người dùng liên kết có cho phép và đồng bộ theo cách dự kiến không?
- Ứng dụng hoặc quy trình hỗ trợ có đang phụ thuộc username cũ không?

Không coi một lần bật công tắc là kế hoạch chuyển đổi đầy đủ cho dữ liệu tài khoản hiện có. Kiểm tra trên bản dữ liệu thử nghiệm đại diện trước.

### 3.3. Email trùng lặp và khả năng phân biệt tài khoản

Nếu email là một định danh đăng nhập hoặc kênh khôi phục, tính duy nhất cần được thiết kế rõ. Cho phép nhiều tài khoản có cùng email có thể tạo sự mơ hồ trong một số luồng.

Keycloak có các điều kiện tương thích giữa những tùy chọn như email đăng nhập, email làm username và email trùng lặp. Cần tôn trọng kiểm tra của phiên bản đang sử dụng và thử cả luồng đăng nhập lẫn khôi phục.

Đối với lab dùng email để đăng nhập, một cấu hình dễ quan sát là giữ username riêng, cho phép đăng nhập bằng email và không cho phép email trùng lặp. Đây là lựa chọn của bài thực hành, không phải tuyên bố về cấu hình mặc định của mọi realm.

## 4. Đăng ký, đổi username và quên mật khẩu

### 4.1. Tự đăng ký người dùng

Bật `User registration` mở thêm đường tạo tài khoản theo registration flow của realm. Cần xác định ai được đăng ký, dữ liệu nào bắt buộc và có cần xác minh email trước khi tiếp tục hay không.

Một realm nhân viên được cấp tài khoản từ hệ thống nhân sự có thể không cần tự đăng ký công khai. Một cổng khách hàng lại có thể cần chức năng này. Quyết định theo vòng đời danh tính của hệ thống.

### 4.2. Cho phép sửa username

Username có thể xuất hiện trong quy trình hỗ trợ, đồng bộ hoặc ánh xạ dữ liệu. Nếu cho phép sửa, cần bảo đảm hệ thống liên quan không dùng username như một định danh bất biến mà không có cơ chế xử lý thay đổi.

Tương tự, việc sửa tên hiển thị không nên được hiểu là sửa chủ thể tài khoản. Ứng dụng cần biết thuộc tính nào phục vụ hiển thị và thuộc tính nào được dùng để định danh.

### 4.3. Quên mật khẩu

Bật `Forgot password` hoặc lựa chọn tương đương cần đi cùng reset credentials flow và kênh gửi thông báo hoạt động.

Có một liên kết “Quên mật khẩu” trên trang không chứng minh luồng đã sẵn sàng. Cần kiểm tra:

- Người dùng nhập định danh nào để bắt đầu?
- Phản hồi có tránh tiết lộ tài khoản ngoài chính sách không?
- Thư có tới đúng hộp thư không?
- Link có dùng đúng hostname HTTPS không?
- Thời hạn và các bước xác minh tiếp theo có phù hợp không?

Khôi phục mật khẩu có thể trở thành một đường kiểm soát tài khoản quan trọng. Không thiết kế chính sách MFA mạnh rồi bỏ qua mức bảo vệ của luồng khôi phục.

## 5. Remember Me ghi nhớ điều gì?

Khi được bật, `Remember Me` thường đưa thêm lựa chọn ghi nhớ trên giao diện đăng nhập phù hợp. Nó tác động đến cách duy trì trạng thái phía trình duyệt và có thể sử dụng các thời hạn SSO dành cho phiên Remember Me.

Tính năng này không lưu lại mật khẩu để tự điền như trình quản lý mật khẩu của trình duyệt. Nó cũng không tự làm access token có hiệu lực vô thời hạn.

```mermaid
flowchart TB
    Login[Người dùng hoàn tất đăng nhập]
    Choice{Có chọn Remember Me?}
    Normal[Cookie và chính sách phiên thông thường]
    Remember[Cookie và chính sách phiên Remember Me]
    Token[Token vẫn có thời hạn và ràng buộc riêng]
    Login --> Choice
    Choice -->|Không| Normal
    Choice -->|Có| Remember
    Normal --> Token
    Remember --> Token
```

### 5.1. Cookie và phiên server là hai phần phối hợp

Cookie giúp trình duyệt chứng minh mối liên hệ với phiên. Phiên phía server vẫn có giới hạn và trạng thái do Keycloak quản lý.

Một cookie còn tồn tại không bảo đảm phiên server còn hợp lệ. Ngược lại, xóa cookie không nhất thiết xóa ngay mọi trạng thái phiên hoặc token đã cấp ở phía server và ứng dụng.

Đóng rồi mở lại trình duyệt cũng không phải phép thử tuyệt đối cho session cookie, vì một số trình duyệt có khả năng khôi phục phiên. Cần quan sát cả chính sách cookie và trạng thái phiên, thay vì chỉ dựa vào việc cửa sổ đã đóng.

### 5.2. Thời hạn SSO thường và thời hạn Remember Me

Trong phần thiết lập phiên, có thể có các mục riêng cho idle timeout và maximum lifespan của Remember Me. Tên thường tương tự:

```text
SSO Session Idle
SSO Session Max
SSO Session Idle Remember Me
SSO Session Max Remember Me
```

Cần hiểu:

- **Idle timeout** giới hạn thời gian không có hoạt động được hệ thống tính là duy trì phiên.
- **Maximum lifespan** đặt giới hạn tổng của phiên theo chính sách, ngay cả khi có hoạt động.
- **Access token lifespan** là một giới hạn khác; không nên sửa nó chỉ để mô phỏng ghi nhớ đăng nhập.
- **Phiên ứng dụng** có thể có cookie và thời hạn riêng, cần phối hợp với SSO của Keycloak.

Ví dụ giả định cho một bài quan sát:

| Chính sách | Phiên thông thường | Phiên Remember Me |
| --- | --- | --- |
| SSO idle | 20 phút | 2 giờ |
| SSO max | 8 giờ | 24 giờ |

Các con số chỉ phục vụ minh họa. Giá trị thực tế phải dựa vào rủi ro, loại thiết bị và yêu cầu vận hành. Cũng cần xác nhận hành vi khi một trường để trống hoặc dùng giá trị đặc biệt theo đúng phiên bản.

Một phiên Remember Me không được hiểu là “được hoạt động đủ 24 giờ dù bỏ không”. Nếu idle timeout đã hết trước, phiên có thể không còn tiếp tục được. Các lần refresh hoặc hoạt động liên quan có thể ảnh hưởng idle theo cách triển khai xử lý, nên phép thử phải kiểm soát cả hoạt động nền của client.

### 5.3. Thiết bị dùng chung cần chính sách rõ ràng

Ghi nhớ đăng nhập trên máy công cộng hoặc thiết bị chia sẻ làm tăng khả năng người khác tiếp tục sử dụng phiên. Cần quyết định liệu có cho phép tính năng này trong realm và hướng dẫn người dùng phù hợp.

Một công tắc Remember Me ở cấp realm không mặc nhiên là chính sách chi tiết theo từng thiết bị hoặc từng client. Nếu cần phân biệt nhiều loại rủi ro, phải đánh giá khả năng của luồng, chính sách và kiến trúc được hỗ trợ.

### 5.4. Remember Me không phải offline access

Offline token và các cơ chế truy cập khi người dùng không còn tương tác có vòng đời và quyền riêng. Không cấp offline access chỉ để trình duyệt nhớ đăng nhập lâu hơn. Các trường hợp đó cần được thiết kế và quản lý riêng.

## 6. Xác minh email chứng minh điều gì?

Xác minh email thường yêu cầu người dùng nhận một thư và sử dụng liên kết hoặc hành động tương ứng. Kết quả xác nhận rằng người dùng có khả năng kiểm soát địa chỉ đó trong ngữ cảnh kiểm tra.

Nó không tự chứng minh:

- Danh tính pháp lý của người sử dụng.
- Người đó là nhân viên hợp lệ của một tổ chức.
- Thiết bị đang dùng là thiết bị được quản lý.
- Tài khoản đã hoàn tất MFA.
- Email sẽ luôn thuộc về cùng người trong tương lai.

Ứng dụng có thể cần `email_verified` theo hợp đồng token hoặc dữ liệu danh tính, nhưng vẫn phải kiểm tra issuer và cách nguồn danh tính thiết lập trạng thái đó.

## 7. Chuẩn bị SMTP trước khi yêu cầu xác minh

Trong phần email của realm, cấu hình dịch vụ gửi thư phù hợp. Các thông tin thường gồm:

- SMTP host và cổng của dịch vụ.
- Địa chỉ người gửi và tên hiển thị nếu cần.
- Cách xác thực với SMTP.
- Cơ chế bảo vệ kết nối như TLS theo cấu hình dịch vụ.
- Secret để đăng nhập dịch vụ gửi thư.

Không tự bật các lựa chọn TLS khác nhau mà không hiểu dịch vụ SMTP yêu cầu kết nối mã hóa ngay từ đầu hay nâng cấp bằng STARTTLS. Dùng đúng cấu hình và xác minh chứng chỉ phù hợp.

Nếu giao diện có chức năng thử kết nối hoặc gửi thử, dùng nó để kiểm tra bước đầu. Sau đó vẫn phải chạy một lần xác minh email thật trong lab, vì link được tạo còn phụ thuộc hostname công khai, realm và action token.

Các kiểm tra cần thiết:

```text
Keycloak kết nối được SMTP
    -> SMTP chấp nhận xác thực và người gửi
    -> Thư tới được hộp thư lab
    -> Người dùng mở được link HTTPS
    -> Link đi vào đúng realm và hoàn tất hành động
```

Mỗi mũi tên có thể gặp lỗi riêng. Một lần SMTP chấp nhận gửi không bảo đảm thư đã xuất hiện trong hộp thư đến.

## 8. Bật Verify Email và quan sát required action

Sau khi SMTP hoạt động, bật lựa chọn yêu cầu xác minh email của realm theo giao diện. Với người dùng chưa có trạng thái email đã xác minh, luồng tiêu chuẩn sẽ yêu cầu xử lý hành động xác minh theo cấu hình liên quan.

Một đường đi khái quát:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant K as Keycloak
    participant M as Hộp thư lab
    participant A as Ứng dụng
    U->>K: Đăng nhập qua client
    K->>K: Kiểm tra email và trạng thái xác minh
    K->>M: Gửi thư chứa hành động xác minh
    K-->>U: Hướng dẫn hoàn tất xác minh
    U->>M: Mở thư
    U->>K: Truy cập link hợp lệ
    K->>K: Kiểm tra action token và cập nhật trạng thái
    K-->>U: Tiếp tục luồng theo ngữ cảnh
    U->>A: Trở lại ứng dụng khi luồng hoàn tất
```

Nếu user chưa có địa chỉ email hoặc user profile yêu cầu bổ sung thông tin, có thể cần hoàn tất bước đó trước. Nếu dùng flow tùy chỉnh hoặc nguồn người dùng liên kết, phải kiểm tra hành vi thực tế thay vì giả định mọi user đi qua cùng đường.

### 8.1. Trạng thái Email Verified không phải một nút bỏ qua lỗi SMTP

Quản trị viên có thể có quyền thay đổi trạng thái xác minh. Nếu đánh dấu verified chỉ để vượt một lỗi gửi thư, hệ thống không còn kiểm chứng rằng người dùng thực sự nhận được liên kết.

Trong lab cần kiểm tra gửi email, giữ một user chưa xác minh và hoàn tất luồng thật. Trong vận hành, chỉ cập nhật trạng thái bằng quy trình có bằng chứng và quyền phù hợp.

### 8.2. Giới hạn thời gian của liên kết

Liên kết xác minh sử dụng cơ chế action token với thời hạn tương ứng. Cần chọn thời hạn đủ cho hành vi nhận thư nhưng không kéo dài tùy tiện.

Kiểm tra các tình huống:

- Link còn hiệu lực và thuộc đúng người dùng.
- Link đã hết hạn.
- Hành động đã hoàn tất trước đó.
- Email hoặc trạng thái user đã thay đổi.
- Người dùng mở link trong một trình duyệt hoặc phiên khác.

Thông báo có thể khác theo ngữ cảnh và phiên bản, nhưng một link không hợp lệ không được tạo ra quyền hoặc trạng thái ngoài chính sách.

### 8.3. Thay đổi email và nguồn bên ngoài

Khi email thay đổi, phải xác định ai chịu trách nhiệm xác minh địa chỉ mới. Với user liên kết, email có thể do nguồn bên ngoài quản lý hoặc đồng bộ.

Nếu cấu hình tin trạng thái email do identity provider gửi, chỉ làm điều đó khi đã hiểu mức bảo đảm của nhà cung cấp và ánh xạ dữ liệu. Không coi một claim bất kỳ từ một nguồn chưa được kiểm soát là bằng chứng đủ để đánh dấu địa chỉ đã xác minh.

## 9. Một cấu hình minh họa cho realm nội bộ

Giả sử tổ chức cấp tài khoản nhân viên theo quy trình tập trung, muốn cho phép dùng email để đăng nhập và cần xác minh email trước khi sử dụng chức năng liên quan.

Một phần thuộc tính realm có thể thể hiện ý định như sau:

```json
{
  "registrationAllowed": false,
  "registrationEmailAsUsername": false,
  "loginWithEmailAllowed": true,
  "duplicateEmailsAllowed": false,
  "editUsernameAllowed": false,
  "rememberMe": false,
  "verifyEmail": true,
  "resetPasswordAllowed": true
}
```

Đây là minh họa các thuộc tính liên quan, không phải một bản cấu hình đầy đủ để nhập đè lên realm đang hoạt động. Các giá trị phải được đối chiếu với khả năng của phiên bản và cấu hình thực tế.

Giải thích lựa chọn:

- Không tự đăng ký vì tài khoản được cấp tập trung.
- Giữ username riêng nhưng cho phép email là đầu vào đăng nhập.
- Không cho email trùng để giảm mơ hồ trong các luồng cần dùng email.
- Chưa bật Remember Me trong giai đoạn đầu.
- Yêu cầu xác minh email khi đường gửi thư đã sẵn sàng.
- Cho phép khôi phục mật khẩu khi đã kiểm tra reset credentials flow và SMTP.

Khi muốn kiểm tra Remember Me, bật riêng tính năng đó, đặt rõ thời hạn phiên rồi thực hiện ma trận thử nghiệm. Không thay đồng thời tuổi thọ token, flow và mapper nếu mục tiêu chỉ là quan sát cookie và SSO.

## 10. Ma trận kiểm thử có thể lặp lại

Chuẩn bị ít nhất hai user hoặc trạng thái lab: một email đã xác minh và một email chưa xác minh. Dùng hồ sơ trình duyệt sạch cho các kịch bản cần lần đăng nhập mới.

| Kịch bản | Điều cần quan sát |
| --- | --- |
| Username đúng và credential đúng | Đăng nhập theo luồng được cấu hình |
| Email đúng khi cho phép login bằng email | Tìm đúng tài khoản và không nhầm với tài khoản khác |
| User chưa xác minh email | Bị yêu cầu thực hiện hành động theo chính sách |
| User đã xác minh email | Không bị lặp lại bước không cần thiết theo trạng thái hiện tại |
| SMTP cấu hình sai trong lab | Có lỗi quan sát được; không tự coi email là verified |
| Link xác minh hết hạn | Không hoàn tất hành động bằng link không còn hợp lệ |
| Không chọn Remember Me | Áp dụng chính sách phiên thông thường |
| Chọn Remember Me | Áp dụng cookie và chính sách phiên Remember Me dự kiến |
| Đóng và mở lại trình duyệt | Đối chiếu cả hành vi khôi phục của trình duyệt và trạng thái server |
| Vượt idle hoặc max của phiên | Phiên không tiếp tục ngoài giới hạn đã cấu hình |
| Đăng xuất ứng dụng | Kiểm tra có kết thúc SSO theo luồng mong muốn không |
| Đổi email | Quan sát trạng thái xác minh và nguồn sở hữu dữ liệu theo chính sách |

Khi kiểm tra timeout, kiểm soát hoạt động nền của client như refresh token. Nếu ứng dụng vẫn liên tục duy trì phiên, việc người dùng không chạm bàn phím không nhất thiết tương đương server không nhận hoạt động.

Một phiên đã tồn tại trước khi bật Verify Email hoặc thay đổi chính sách có thể không phản ứng như một lần đăng nhập mới. Không giả định bật một công tắc sẽ ngay lập tức thu hồi mọi phiên và access token đã cấp. Kiểm tra riêng yêu cầu áp dụng cho phiên hiện tại và token đang được API chấp nhận.

## 11. Chẩn đoán lỗi theo từng nhóm

### Người dùng không đăng nhập được bằng email

Kiểm tra lựa chọn đăng nhập, email thực tế trên user, email trùng, realm đang dùng và nguồn người dùng. Không đổi username hàng loạt trước khi xác định nguyên nhân.

### Đã bật Remember Me nhưng vẫn phải đăng nhập lại

Kiểm tra người dùng có chọn ô ghi nhớ trong đúng flow không, cookie có được giữ không, phiên server có hết idle hoặc max không và client có yêu cầu xác thực mới không. Xem thêm chính sách trình duyệt và việc đăng xuất ở ứng dụng khác.

### Không chọn Remember Me nhưng mở lại trình duyệt vẫn có SSO

Xem cơ chế khôi phục phiên của trình duyệt, profile thực sự đã đóng chưa và trạng thái cookie. Không dùng kết quả này để kết luận Keycloak đã bỏ qua chính sách phiên.

### Thư gửi được nhưng link trỏ sai hostname

Kiểm tra hostname công khai và cấu hình proxy. Sửa nguồn tạo URL thay vì yêu cầu người dùng tự thay địa chỉ trong email.

### User đã verified nhưng vẫn bị yêu cầu hành động

Kiểm tra đúng user, đúng realm, required actions còn lại và dữ liệu từ nguồn liên kết. Một flow tùy chỉnh hoặc dữ liệu đồng bộ có thể tạo hành vi khác với giả định ban đầu.

### Quên mật khẩu hoạt động nhưng bỏ qua yêu cầu bảo vệ mong muốn

Rà soát reset credentials flow, kênh email và các bước xác thực. Đánh giá toàn bộ đường phục hồi tài khoản, không chỉ trang đăng nhập chính.

## 12. Tiêu chí hoàn thành cấu hình

Người quản trị cần giải thích và chứng minh được:

- Người dùng có thể nhập định danh nào và email có cần duy nhất không.
- Ai được tự đăng ký, ai được đổi username và ai được bắt đầu khôi phục mật khẩu.
- Remember Me tác động tới cookie và phiên nào, với các giới hạn nào.
- SMTP gửi được thư và link sử dụng đúng hostname HTTPS.
- User chưa xác minh phải hoàn tất bước nào trước khi tiếp tục.
- Trạng thái email verified đến từ luồng nào hoặc nguồn tin cậy nào.
- Các phiên và token đã tồn tại được xử lý ra sao khi chính sách thay đổi.

Khi các phần này được cấu hình cùng nhau, trải nghiệm đăng nhập sẽ có ranh giới rõ: định danh giúp tìm tài khoản, credential và flow xác thực chủ thể, phiên duy trì trạng thái theo thời hạn, còn xác minh email bổ sung bằng chứng về quyền kiểm soát địa chỉ thư. Mỗi chức năng có mục đích riêng và cần được kiểm tra bằng đúng tình huống của nó.