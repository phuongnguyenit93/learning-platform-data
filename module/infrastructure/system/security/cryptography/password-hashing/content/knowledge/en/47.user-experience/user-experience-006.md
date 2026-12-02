# Autocomplete cho biểu mẫu xác thực

Autocomplete giúp trình duyệt và trình quản lý mật khẩu nhận biết trường nhập liệu để điền thông tin phù hợp. Khi được khai báo đúng, người dùng có thể đăng nhập nhanh hơn, dùng mật khẩu dài và duy nhất do trình quản lý tạo, đồng thời giảm lỗi khi đăng ký hoặc đặt lại mật khẩu. Khi khai báo sai, trình duyệt có thể điền nhầm dữ liệu, không lưu mật khẩu mới hoặc buộc người dùng nhập lại thông tin bằng tay.

Trong module này, autocomplete có ý nghĩa trực tiếp với an toàn mật khẩu: trải nghiệm tốt khuyến khích người dùng sử dụng mật khẩu mạnh, riêng biệt và trình quản lý mật khẩu. Việc tự động điền không thay đổi cách máy chủ lưu mật khẩu. Mật khẩu vẫn được gửi qua kết nối bảo mật đến máy chủ và phải được xác minh bằng password hashing chuyên dụng như Argon2id theo chính sách của hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt autocomplete, autofill và trình quản lý mật khẩu.
- Chọn đúng giá trị HTML `autocomplete` cho tên đăng nhập, mật khẩu hiện tại, mật khẩu mới và mã xác minh một lần.
- Thiết kế biểu mẫu đăng nhập, đăng ký, đổi mật khẩu và reset password tương thích với trình duyệt và password manager.
- Nhận biết các lỗi khiến autofill không hoạt động hoặc điền nhầm trường.
- Đánh giá tác động của autocomplete đến khả năng sử dụng, khả năng tiếp cận và bảo mật.
- Kiểm thử luồng autofill trên nhiều trình duyệt, thiết bị và trình quản lý mật khẩu.

## 2. Autocomplete, autofill và password manager là gì?

Ba khái niệm liên quan nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| `autocomplete` | Thuộc tính HTML mô tả ý nghĩa của dữ liệu mà trường nhận | `autocomplete="current-password"` cho trường mật khẩu đăng nhập |
| Autofill | Hành động trình duyệt tự điền dữ liệu đã biết vào biểu mẫu | Trình duyệt điền tên đăng nhập và mật khẩu đã lưu |
| Password manager | Công cụ lưu, tạo, chọn và điền thông tin xác thực | Trình duyệt hoặc ứng dụng quản lý mật khẩu đề xuất mật khẩu mạnh mới |

Thuộc tính `autocomplete` là tín hiệu ngữ nghĩa cho trình duyệt. Nó giúp trình duyệt phân biệt mật khẩu đang dùng với mật khẩu mới, nhưng không ra lệnh tuyệt đối cho mọi trình quản lý mật khẩu. Trình duyệt còn cân nhắc origin, cấu trúc biểu mẫu, lịch sử tương tác, lựa chọn của người dùng và chính sách riêng.

Password manager có thể là tính năng tích hợp trong trình duyệt, hệ điều hành hoặc ứng dụng bên thứ ba. Công cụ này thường lưu credential gắn với website hoặc ứng dụng cụ thể, đề xuất mật khẩu ngẫu nhiên và điền lại khi người dùng quay lại. Hỗ trợ autofill tốt giúp người dùng không phải ghi nhớ hoặc tái sử dụng một mật khẩu cho nhiều dịch vụ.

## 3. Các giá trị autocomplete quan trọng cho xác thực

HTML định nghĩa các token mô tả loại dữ liệu. Với biểu mẫu xác thực, những giá trị sau thường quan trọng nhất:

| Token | Dùng khi nào | Ví dụ trường |
|---|---|---|
| `username` | Trường định danh đăng nhập, kể cả khi định danh là email | Email hoặc tên tài khoản ở trang đăng nhập |
| `current-password` | Mật khẩu hiện có mà người dùng đang dùng để xác thực | Mật khẩu ở trang đăng nhập hoặc trường mật khẩu hiện tại khi đổi mật khẩu |
| `new-password` | Mật khẩu mới đang được tạo hoặc thay thế | Đăng ký, đổi mật khẩu, reset password |
| `one-time-code` | Mã xác minh dùng một lần | OTP nhận qua SMS hoặc kênh xác minh tương thích |
| `email` | Địa chỉ email dùng làm thông tin liên hệ | Email liên hệ, email khôi phục không nhất thiết là username |
| `webauthn` | Gợi ý hỗ trợ autofill thông tin xác thực passkey; dùng như token bổ sung sau token trường phù hợp | `autocomplete="username webauthn"` trên trường username khi triển khai passkey autofill |

Không nên dùng `current-password` cho trường tạo mật khẩu mới. Trình quản lý có thể hiểu nhầm rằng người dùng đang nhập credential cũ và không đề xuất lưu mật khẩu vừa tạo. Tương tự, không gắn `new-password` cho trường đăng nhập thông thường.

Nếu người dùng đăng nhập bằng email, trường đó vẫn có thể dùng `autocomplete="username"`, vì ý nghĩa của trường là định danh tài khoản. Dùng `email` khi trường thu thập địa chỉ email liên hệ và không đóng vai trò username. Chọn token theo mục đích của dữ liệu, không chỉ theo kiểu bàn phím hoặc kiểu dữ liệu.

### 3.1. Cấu trúc token và phạm vi biểu mẫu

Giá trị `autocomplete` có thể gồm các token phân cách bằng khoảng trắng. Một số biểu mẫu cần phân nhóm để phân biệt nhiều địa chỉ hoặc nhiều nhóm thông tin. Với trường xác thực thông thường, dùng trực tiếp token trường là đủ. Khi có nhiều nhóm trường cùng loại trong một biểu mẫu dài, có thể dùng tiền tố `section-*` theo cú pháp HTML.

Ví dụ:

```html
<input
  id="account-email"
  name="username"
  type="email"
  autocomplete="username"
>
```

`id` liên kết với label và `name` xác định tên trường khi gửi form. Cả hai nên ổn định, có ý nghĩa và không thay đổi ngẫu nhiên giữa các lần render. Các trình duyệt và password manager có thể dùng nhiều tín hiệu, nên `autocomplete` không thay thế cấu trúc HTML chuẩn.

## 4. Thiết kế autocomplete theo từng luồng

### 4.1. Đăng nhập

Trang đăng nhập chứa username và mật khẩu hiện tại. Hãy dùng `username` cho định danh và `current-password` cho mật khẩu.

```html
<form action="/login" method="post" autocomplete="on">
  <label for="login-username">Email hoặc tên đăng nhập</label>
  <input
    id="login-username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="login-password">Mật khẩu</label>
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Đăng nhập</button>
</form>
```

Nếu hệ thống chỉ chấp nhận email, `type="email"` có thể cải thiện bàn phím trên thiết bị di động và kiểm tra định dạng cơ bản. Token `username` vẫn phù hợp nếu email là định danh đăng nhập. Không dùng placeholder làm nhãn duy nhất; label giúp công nghệ hỗ trợ và người dùng hiểu trường nhập.

Một số hệ thống chia đăng nhập thành hai bước: nhập username trước, sau đó mới hiển thị mật khẩu. Password manager vẫn có thể hoạt động nếu trường username và password giữ tên có ý nghĩa, có label, có `autocomplete` chính xác và được liên kết cùng luồng đăng nhập. Cần kiểm thử cả trường hợp biểu mẫu được render lại hoặc chuyển bước bằng JavaScript.

### 4.2. Đăng ký tài khoản

Trường mật khẩu đăng ký là mật khẩu mới, do đó dùng `new-password`. Nếu có trường xác nhận mật khẩu, trường xác nhận cũng nên được đánh dấu là `new-password` để trình quản lý nhận biết đây là thao tác tạo credential.

```html
<form action="/register" method="post" autocomplete="on">
  <label for="register-email">Email đăng nhập</label>
  <input
    id="register-email"
    name="username"
    type="email"
    autocomplete="username"
    required
  >

  <label for="register-password">Tạo mật khẩu</label>
  <input
    id="register-password"
    name="password"
    type="password"
    autocomplete="new-password"
    required
  >

  <label for="register-password-confirm">Nhập lại mật khẩu</label>
  <input
    id="register-password-confirm"
    name="password_confirmation"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Tạo tài khoản</button>
</form>
```

Nếu trình quản lý mật khẩu hỗ trợ, nó có thể đề xuất mật khẩu mạnh và điền cùng giá trị vào cả hai trường. Nếu sản phẩm không thực sự cần xác nhận hai lần, có thể cân nhắc bỏ trường xác nhận để giảm thao tác; khi đó cần có nút hiện/ẩn mật khẩu và thông báo lỗi rõ ràng để người dùng kiểm tra trước khi gửi.

Không tự giới hạn độ dài mật khẩu ở giao diện theo một con số thấp. Giới hạn đầu vào cần được xác định nhất quán với backend và thuật toán KDF, có tính đến giới hạn triển khai như bcrypt nếu hệ thống còn hỗ trợ credential cũ. Trình quản lý mật khẩu thường tạo chuỗi dài và ngẫu nhiên; giao diện phải cho phép nhập, dán và autofill các mật khẩu hợp lệ theo chính sách.

### 4.3. Đổi mật khẩu khi người dùng đã đăng nhập

Biểu mẫu đổi mật khẩu có hai loại dữ liệu khác nhau: mật khẩu hiện tại để xác minh người dùng và mật khẩu mới để thay thế.

```html
<form action="/account/password" method="post" autocomplete="on">
  <label for="old-password">Mật khẩu hiện tại</label>
  <input
    id="old-password"
    name="current_password"
    type="password"
    autocomplete="current-password"
    required
  >

  <label for="new-password">Mật khẩu mới</label>
  <input
    id="new-password"
    name="new_password"
    type="password"
    autocomplete="new-password"
    required
  >

  <label for="confirm-new-password">Xác nhận mật khẩu mới</label>
  <input
    id="confirm-new-password"
    name="new_password_confirmation"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Cập nhật mật khẩu</button>
</form>
```

Không gắn cùng một token cho mọi trường password. Sự khác biệt giữa `current-password` và `new-password` giúp trình quản lý hiểu rằng người dùng đang thay credential cũ bằng credential mới. Sau khi đổi thành công, website nên cho phép trình duyệt hoặc password manager cập nhật thông tin đã lưu theo hành vi chuẩn của nền tảng.

### 4.4. Đặt lại mật khẩu qua liên kết email

Ở trang reset password, người dùng đã chứng minh quyền kiểm soát kênh khôi phục bằng token reset. Biểu mẫu thường chỉ cần mật khẩu mới và trường xác nhận; cả hai dùng `new-password`.

```html
<form action="/password/reset" method="post" autocomplete="on">
  <label for="reset-new-password">Mật khẩu mới</label>
  <input
    id="reset-new-password"
    name="new_password"
    type="password"
    autocomplete="new-password"
    required
  >

  <label for="reset-confirm-password">Xác nhận mật khẩu mới</label>
  <input
    id="reset-confirm-password"
    name="new_password_confirmation"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Lưu mật khẩu mới</button>
</form>
```

Token reset là credential tạm thời và cần được xử lý riêng theo thiết kế bảo mật của reset flow. Không đưa token vào trường password hiển thị, không gắn `current-password` cho token và không ghi URL chứa token vào log. Token cần có entropy cao, thời hạn, mục đích và khả năng sử dụng một lần; cơ sở dữ liệu chỉ nên lưu digest token. Khi đổi mật khẩu thành công, backend tạo password hash mới theo chính sách KDF hiện hành.

### 4.5. Mã xác minh một lần (OTP)

Với mã OTP dạng số, `one-time-code` giúp trình duyệt và hệ điều hành nhận biết trường nhập mã xác minh. `inputmode="numeric"` gợi ý bàn phím số trên thiết bị di động.

```html
<label for="verification-code">Mã xác minh</label>
<input
  id="verification-code"
  name="one_time_code"
  type="text"
  inputmode="numeric"
  autocomplete="one-time-code"
  pattern="[0-9]{6}"
  maxlength="6"
  required
>
```

Ví dụ giả định mã gồm đúng sáu chữ số. Nếu định dạng thực tế có độ dài khác hoặc chứa ký tự khác, cần điều chỉnh kiểm tra tương ứng. Không dùng `type="number"` cho OTP vì mã có thể bắt đầu bằng số 0 và không phải một đại lượng cần tính toán.

Cho phép người dùng dán toàn bộ mã vào một trường. Nếu giao diện chia OTP thành nhiều ô, cần xử lý việc dán cả chuỗi, di chuyển focus hợp lý và hỗ trợ công nghệ hỗ trợ. Không bắt người dùng nhập từng chữ số bằng tay khi hệ điều hành có thể cung cấp mã.

`one-time-code` chỉ hỗ trợ trải nghiệm nhập mã. Nó không làm OTP trở thành phương thức chống phishing. Với tài khoản có rủi ro cao, nên đánh giá passkey hoặc MFA chống phishing; SMS OTP vẫn có những rủi ro như chiếm đoạt SIM và chuyển tiếp tin nhắn.

### 4.6. Passkey và đăng nhập không mật khẩu

Nếu triển khai passkey với trải nghiệm autofill, có thể khai báo `webauthn` như token bổ sung sau token trường phù hợp, ví dụ `autocomplete="username webauthn"` trên trường username. Khả năng hiển thị passkey và hành vi gợi ý phụ thuộc trình duyệt, hệ điều hành và cách tích hợp WebAuthn. Không nên giả định chỉ thêm token này là đã triển khai xác thực passkey; backend vẫn cần quy trình WebAuthn đầy đủ, xác minh challenge, origin, RP ID và chữ ký.

## 5. Vì sao không nên tắt autocomplete trên biểu mẫu mật khẩu?

Một số ứng dụng đặt `autocomplete="off"` trên form hoặc trường mật khẩu vì cho rằng trình duyệt lưu credential là nguy cơ bảo mật. Cách làm này thường gây hại cho khả năng sử dụng và không tạo ra một ranh giới bảo mật đáng tin cậy. Nhiều trình duyệt hiện đại có thể bỏ qua yêu cầu tắt autocomplete đối với thông tin đăng nhập, và password manager bên thứ ba có thể có hành vi riêng.

Khi cố tắt autofill, người dùng có thể phải nhập mật khẩu bằng tay, chọn mật khẩu ngắn dễ nhớ hoặc tái sử dụng mật khẩu. Điều đó làm tăng nguy cơ credential stuffing khi một website khác bị lộ. Việc cho phép password manager lưu và tạo mật khẩu riêng biệt thường cải thiện mức an toàn thực tế.

Không dùng autocomplete như một cơ chế kiểm soát truy cập. Bảo vệ tài khoản phải dựa trên các kiểm soát phía máy chủ: TLS, xác minh password hash bằng KDF phù hợp, giới hạn tốc độ, phát hiện hành vi bất thường, MFA hoặc passkey, quản lý session và quy trình khôi phục an toàn.

Nếu một trường thực sự cần tránh autofill vì lý do nghiệp vụ, hãy đánh giá đúng mục đích và kiểm thử hành vi trên các trình duyệt mục tiêu. Không dùng `autocomplete="off"` như biện pháp thay thế cho bảo vệ dữ liệu hoặc xác thực. Với trường username/password đăng nhập và trường tạo mật khẩu mới, hãy ưu tiên token ngữ nghĩa chính xác.

## 6. Các lỗi triển khai khiến autofill hoạt động kém

### 6.1. Dùng sai token

Ví dụ thường gặp là đặt `autocomplete="new-password"` trên trang đăng nhập hoặc `current-password` trên trang tạo tài khoản. Trình quản lý có thể không đề xuất đúng credential, lưu nhầm mật khẩu mới hoặc điền mật khẩu cũ vào trường tạo mật khẩu. Hãy xác định trạng thái nghiệp vụ của từng trường trước khi chọn token.

### 6.2. Thiếu label, name hoặc cấu trúc form rõ ràng

Các trường chỉ có placeholder, không có `name`, thay đổi tên sau mỗi lần render hoặc không nằm trong form chuẩn có thể làm giảm khả năng nhận diện. Dùng label liên kết bằng `for` và `id`, `name` ổn định, kiểu input phù hợp và nút submit chuẩn. Không tạo form giả chỉ để đánh lừa password manager.

### 6.3. Chặn paste hoặc ép người dùng gõ từng ký tự

Chặn paste làm giảm khả năng dùng mật khẩu dài, password manager và công nghệ hỗ trợ. Không chặn thao tác dán vào trường mật khẩu hoặc OTP. Tránh các quy tắc JavaScript chỉ cho phép gõ phím theo thứ tự nhất định; hãy kiểm tra dữ liệu ở thời điểm submit và trả lỗi có thể hiểu được.

### 6.4. Tạo các ô mật khẩu tùy biến không tương thích

Một component tự vẽ bằng `div`, canvas hoặc các ô ký tự riêng có thể không được nhận diện như trường password. Ưu tiên phần tử `<input>` HTML thật. Nếu cần giao diện tùy biến, giữ ngữ nghĩa và hành vi của input gốc, label, focus, bàn phím và sự kiện form.

### 6.5. Ẩn hoặc thay thế trường bằng JavaScript

Một số thiết kế render một tập trường ẩn để bắt autofill rồi đồng bộ sang trường hiển thị. Cách này dễ làm password manager điền nhầm, tạo thêm nơi lưu plaintext và gây khó khăn cho hỗ trợ tiếp cận. Không tạo các trường giả hoặc trường ẩn nhằm thu thập credential. Chỉ hiển thị các trường người dùng thực sự cần điền.

### 6.6. State của frontend không đồng bộ với giá trị được autofill

Với framework frontend, input có thể được điều khiển bởi state JavaScript. Một số trình duyệt hoặc password manager có cách cập nhật giá trị và phát sự kiện khác nhau. Nếu ứng dụng chỉ tin vào state được cập nhật qua một handler cụ thể, giao diện có thể hiển thị trường đã điền nhưng lúc submit lại gửi giá trị rỗng hoặc cũ.

Để giảm lỗi:

- Ưu tiên form và input HTML chuẩn; không can thiệp giá trị nếu không cần.
- Kiểm tra giá trị thực tế của form control tại thời điểm submit.
- Đảm bảo cơ chế đồng bộ state xử lý các cập nhật giá trị từ trình duyệt theo cách tương thích.
- Không dùng sự kiện `keydown` làm nguồn dữ liệu duy nhất; autofill không nhất thiết mô phỏng chuỗi phím người dùng.
- Kiểm thử với autofill tích hợp và password manager bên thứ ba trên trình duyệt mục tiêu.

Không nên xây một cơ chế phát hiện autofill dựa trên màu nền, thời gian hoặc selector nội bộ của trình duyệt. Những tín hiệu đó không ổn định và có thể hỏng sau bản cập nhật.

## 7. Thiết kế trải nghiệm hỗ trợ mật khẩu mạnh

Autocomplete chỉ có ích khi biểu mẫu cho phép người dùng sử dụng credential tốt. Một số nguyên tắc thiết kế:

1. **Cho phép mật khẩu dài:** giới hạn tối đa phải đủ lớn và nhất quán với backend. Tránh cắt chuỗi âm thầm.
2. **Cho phép paste:** không chặn dán vào trường mật khẩu, trường xác nhận hoặc OTP.
3. **Hỗ trợ password manager:** dùng token `current-password` và `new-password` đúng mục đích, tên trường ổn định và form HTML rõ ràng.
4. **Có tùy chọn hiện mật khẩu:** nút hiện/ẩn phải có nhãn truy cập được, giữ nguyên giá trị và không làm mất focus bất ngờ.
5. **Thông báo lỗi cụ thể:** chỉ rõ trường nào sai và cách khắc phục, không xóa các trường không liên quan khi có lỗi xác thực.
6. **Không ép quy tắc thành phần tùy tiện:** chính sách mật khẩu nên dựa trên độ dài, kiểm tra mật khẩu phổ biến hoặc bị lộ và threat model; tránh bắt buộc một tổ hợp ký tự gây khó cho password manager.
7. **Không tiết lộ thông tin tài khoản:** phản hồi đăng nhập và reset cần tránh tạo kênh dò tìm tài khoản.
8. **Giữ bí mật trong frontend:** không gửi mật khẩu tới analytics, công cụ ghi phiên, log, URL, crash report hoặc hệ thống theo dõi bên thứ ba.

Nút hiện/ẩn mật khẩu có thể đổi thuộc tính `type` giữa `password` và `text`, nhưng cần giữ nguyên `name`, `id`, `autocomplete`, giá trị và vị trí focus. Nút phải có `type="button"` để không vô tình submit form. Trạng thái hiện mật khẩu cần được thông báo cho công nghệ hỗ trợ bằng tên hoặc trạng thái truy cập được.

## 8. Autocomplete không thay thế password hashing

Autocomplete hoạt động ở trình duyệt và thiết bị người dùng. Password hashing diễn ra ở backend khi hệ thống tạo hoặc xác minh credential. Hai phần cần phối hợp nhưng giải quyết hai vấn đề khác nhau.

Luồng thông thường:

1. Password manager điền mật khẩu vào trường `current-password` hoặc đề xuất mật khẩu cho trường `new-password`.
2. Người dùng gửi form qua HTTPS/TLS.
3. Backend kiểm tra yêu cầu, áp dụng chính sách đăng nhập hoặc đăng ký và xử lý password.
4. Khi tạo hoặc đổi mật khẩu, backend tạo salt ngẫu nhiên mới và tính password hash bằng KDF được phê duyệt, chẳng hạn Argon2id với tham số được hiệu chỉnh.
5. Khi đăng nhập, backend đọc verifier đã lưu và xác minh bằng hàm verify tương ứng, có giới hạn tài nguyên và kiểm soát tần suất.

Không nên băm mật khẩu bằng SHA-256 nhanh ở JavaScript rồi gửi digest lên máy chủ như một giải pháp thay thế cho password hashing. Digest đó có thể trở thành password-equivalent: kẻ lấy được nó có thể phát lại để xác thực nếu giao thức không được thiết kế đặc biệt. Backend vẫn phải nhận và xử lý credential theo một giao thức bảo mật được thiết kế đúng, rồi lưu verifier bằng KDF phù hợp.

Autofill cũng không làm mật khẩu tự động an toàn nếu website gửi plaintext qua HTTP, ghi giá trị vào log hoặc lưu password hash bằng hàm băm nhanh. Các kiểm soát bảo vệ phải được thực hiện ở toàn bộ đường đi từ trình duyệt đến backend và kho lưu trữ credential.

## 9. Quyền riêng tư và bảo vệ dữ liệu khi autofill

Trình duyệt và password manager thường gắn credential với website hoặc ứng dụng cụ thể. Tuy vậy, ứng dụng vẫn phải tránh tạo thêm nơi rò rỉ dữ liệu:

- Không đưa username/password vào query string, fragment URL, tên sự kiện analytics hoặc thuộc tính HTML không cần thiết.
- Không log request body của endpoint đăng nhập, đăng ký, đổi mật khẩu hoặc reset.
- Cấu hình reverse proxy, APM, tracing và công cụ ghi phiên để loại bỏ trường credential.
- Không đưa giá trị trường mật khẩu vào thông báo lỗi, telemetry, crash report hoặc dữ liệu thử nghiệm.
- Không sao chép mật khẩu vào clipboard tự động; nếu cung cấp nút copy thì phải có hành động rõ ràng của người dùng và cân nhắc rủi ro trên thiết bị dùng chung.
- Dùng HTTPS toàn bộ luồng và cấu hình cookie session với thuộc tính bảo mật phù hợp.
- Không tự động điền credential vào một origin không đúng hoặc hiển thị thông tin xác thực của tài khoản khác trên thiết bị dùng chung.

Nếu sản phẩm có tính năng ghi lại phiên người dùng, cần xác nhận công cụ đó che giá trị input nhạy cảm ở mọi trạng thái, kể cả khi input chuyển sang `type="text"` để hiện mật khẩu. Không giả định công cụ tự nhận diện mọi component tùy biến.

## 10. Kiểm thử autocomplete và password manager

Kiểm thử cần bao phủ nhiều trình duyệt, thiết bị và luồng. Ít nhất hãy kiểm tra trình duyệt chính trên desktop và mobile, password manager tích hợp và một password manager bên thứ ba được tổ chức hỗ trợ.

| Luồng | Hành vi cần xác minh | Lỗi cần tìm |
|---|---|---|
| Đăng nhập | Gợi ý đúng tài khoản; điền username và current password | Mật khẩu mới hoặc credential của origin khác bị điền |
| Đăng ký | Password manager đề xuất mật khẩu mới và lưu sau khi thành công | Không đề xuất mật khẩu hoặc lưu nhầm trường |
| Đổi mật khẩu | Nhận diện current password và new password riêng biệt | Mật khẩu cũ bị lưu thành credential mới |
| Reset password | Có thể tạo mật khẩu mới và cập nhật credential đã lưu | Không đề xuất mật khẩu mới hoặc không cập nhật mục đã lưu |
| OTP | Có thể nhận gợi ý mã một lần và dán cả chuỗi | Mã mất số 0 đầu hoặc không thể paste |
| Passkey | Gợi ý passkey khi nền tảng hỗ trợ | Giao diện báo thành công dù WebAuthn chưa được triển khai đúng |
| Mobile | Bàn phím phù hợp, autofill không che nút submit | Focus sai, bàn phím che form hoặc không điền được |
| Frontend framework | Submit gửi đúng giá trị sau autofill | UI đã điền nhưng request thiếu hoặc chứa giá trị cũ |
| Hiện/ẩn mật khẩu | Giá trị và focus được giữ nguyên | Mất giá trị, submit ngoài ý muốn hoặc lộ qua log |

Một bộ kiểm thử thủ công có thể thực hiện theo trình tự:

1. Tạo tài khoản thử nghiệm bằng mật khẩu được password manager tạo.
2. Xác nhận trình quản lý lưu credential cho đúng origin và username.
3. Đăng xuất, mở lại trang đăng nhập và kiểm tra autofill.
4. Đổi mật khẩu; xác nhận trình quản lý nhận biết credential mới và cập nhật mục đã lưu.
5. Thực hiện reset password bằng token giả lập trong môi trường kiểm thử; xác nhận password manager đề xuất mật khẩu mới.
6. Thử OTP với mã có số 0 ở đầu và dán cả chuỗi.
7. Lặp lại trên trình duyệt và thiết bị khác, bao gồm khi form có bước xác thực riêng.
8. Kiểm tra request, log và telemetry bằng dữ liệu thử nghiệm để xác nhận không có bí mật bị ghi lại.

Không chỉ kiểm tra trường có được điền hay không. Hãy gửi form và xác minh backend nhận đúng giá trị, cập nhật credential đúng tài khoản, lưu password hash theo chính sách và không phát sinh bản ghi log chứa bí mật.

## 11. Tiêu chí chấp nhận

Một biểu mẫu xác thực có hỗ trợ autocomplete tốt khi đáp ứng các tiêu chí sau:

- Mỗi trường có label, `id`, `name`, kiểu input và token `autocomplete` đúng mục đích.
- Trang đăng nhập dùng `username` và `current-password`.
- Trường tạo mới hoặc thay thế mật khẩu dùng `new-password`.
- Trường OTP dùng `one-time-code` khi phù hợp với loại mã.
- Form hoạt động với autofill tích hợp và các password manager được hỗ trợ.
- Người dùng có thể dán mật khẩu và mã OTP; mật khẩu dài hợp lệ không bị cắt hoặc từ chối ngoài chính sách.
- Autofill không khiến frontend gửi giá trị rỗng hoặc cũ.
- Trình quản lý có thể lưu và cập nhật credential sau đăng ký, đổi mật khẩu và reset.
- Tính năng hiện/ẩn mật khẩu, thông báo lỗi và điều hướng bàn phím có thể sử dụng bằng bàn phím và công nghệ hỗ trợ.
- Mật khẩu, token reset và OTP không xuất hiện trong URL, log, analytics, tracing hoặc dữ liệu ghi phiên.
- Backend vẫn áp dụng xác minh credential và password hashing đúng chính sách.

## 12. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| `autocomplete="off"` ngăn mọi password manager lưu mật khẩu | Trình duyệt hoặc extension có thể bỏ qua thuộc tính này; đây không phải kiểm soát bảo mật đáng tin cậy |
| `current-password` và `new-password` có thể dùng thay nhau | Chúng mô tả hai trạng thái khác nhau và giúp công cụ chọn hành vi phù hợp |
| Dùng `type="password"` là đủ | Vẫn cần label, name ổn định, token autocomplete và form chuẩn |
| Email luôn phải có token `email` | Nếu email là username đăng nhập, `username` thường đúng với mục đích của trường |
| Chặn paste giúp mật khẩu an toàn hơn | Chặn paste cản trở password manager và khuyến khích mật khẩu dễ nhớ hoặc tái sử dụng |
| Autofill có nghĩa là trình duyệt gửi mật khẩu cho website trước khi người dùng submit | Autofill điền vào trường; website nhận dữ liệu khi form được gửi hoặc mã ứng dụng gửi request |
| Băm mật khẩu ở frontend là đủ vì trình duyệt đã autofill | Việc băm ở frontend không thay thế giao thức xác thực và password hashing an toàn phía máy chủ |
| Có `autocomplete="webauthn"` là đã hỗ trợ passkey | Token chỉ là gợi ý cho autofill; vẫn cần triển khai WebAuthn đúng chuẩn |

## 13. Checklist triển khai

- [ ] Xác định rõ mục đích từng trường trong từng luồng xác thực.
- [ ] Dùng `username`, `current-password`, `new-password` và `one-time-code` đúng vị trí.
- [ ] Giữ `id`, `name`, label và cấu trúc form ổn định.
- [ ] Không tắt autocomplete cho biểu mẫu đăng nhập hoặc tạo mật khẩu chỉ vì lo ngại chung chung.
- [ ] Không chặn paste, không dùng ô nhập tùy biến làm mất ngữ nghĩa password input.
- [ ] Kiểm tra frontend state và giá trị thực tế khi submit sau autofill.
- [ ] Hỗ trợ hiện/ẩn mật khẩu và công nghệ hỗ trợ.
- [ ] Kiểm thử lưu, điền và cập nhật credential trên các trình duyệt mục tiêu.
- [ ] Kiểm thử OTP với mã có số 0 đầu và thao tác paste.
- [ ] Che bí mật trong log, analytics, APM, tracing và công cụ ghi phiên.
- [ ] Xác minh backend dùng password hashing chuyên dụng, salt riêng và chính sách tham số phù hợp.
- [ ] Xác minh reset token, session và quy trình đổi mật khẩu được bảo vệ độc lập với autocomplete.

Autocomplete được triển khai đúng giúp người dùng tận dụng password manager để tạo và sử dụng mật khẩu mạnh, duy nhất. Thiết kế biểu mẫu cần mô tả đúng ý nghĩa từng trường, cho phép thao tác tự nhiên và giữ bí mật ngoài các hệ thống ghi nhận. Backend tiếp tục chịu trách nhiệm xác minh credential và lưu password hash an toàn.
