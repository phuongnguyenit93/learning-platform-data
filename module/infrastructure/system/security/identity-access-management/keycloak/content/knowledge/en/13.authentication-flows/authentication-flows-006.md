# Required action khác với bước xác thực

Một người dùng nhập đúng mật khẩu nhưng chưa được quay về ứng dụng vì Keycloak yêu cầu đổi mật khẩu hoặc cấu hình OTP. Một người dùng khác nhìn thấy form OTP để chứng minh quyền sở hữu yếu tố đã đăng ký. Hai trải nghiệm đều có thể có màn hình nhập mã hoặc mật khẩu, nhưng chúng giải quyết hai nhiệm vụ khác nhau.

**Bước xác thực** giúp thiết lập hoặc kiểm tra danh tính trong một authentication flow. **Required action** yêu cầu người dùng hoàn tất một hành động tài khoản trước khi tiếp tục quá trình đang áp dụng hành động đó, chẳng hạn cập nhật mật khẩu, xác minh email hoặc đăng ký một credential.

Sự phân biệt này quan trọng khi thiết kế MFA, onboarding, quản lý thông tin xác thực và trải nghiệm SSO. Nếu dùng việc đăng ký một yếu tố mới như bằng chứng rằng người dùng đã sở hữu yếu tố đó từ trước, chính sách có thể yếu hơn điều mà nhóm vận hành tưởng đang thực thi.

Bài học áp dụng cho Keycloak như một nền tảng danh tính tập trung, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng tích hợp.

## 1. Hai câu hỏi bảo mật khác nhau

Một execution xác thực thường trả lời những câu hỏi như:

- Người gửi có biết mật khẩu của tài khoản đã xác định không?
- Người gửi có chứng minh được quyền sở hữu credential đã đăng ký không?
- Phiên SSO hiện tại có đáp ứng điều kiện để tiếp tục không?
- Nhánh xác thực này đã hoàn thành các nghĩa vụ của nó chưa?

Required action thường trả lời những câu hỏi khác:

- Tài khoản còn việc bắt buộc nào cần hoàn tất không?
- Mật khẩu có phải thay đổi theo chính sách không?
- Email có cần được xác minh không?
- Người dùng có phải đăng ký một phương thức xác thực hoặc bổ sung hồ sơ không?

Chúng có thể phối hợp trong cùng lượt đăng nhập. Việc một execution thành công không đồng nghĩa toàn bộ quá trình đã hoàn tất; Keycloak còn có thể yêu cầu hành động tài khoản trước khi trả kết quả xác thực bình thường cho ứng dụng.

### Bảng so sánh

| Khía cạnh | Execution trong authentication flow | Required action |
|---|---|---|
| Nhiệm vụ chính | Thực hiện một bước của chính sách xác thực | Hoàn tất một nghĩa vụ hoặc thao tác tài khoản |
| Cấu trúc | Nằm trong flow/subflow | Thuộc cơ chế required action và trạng thái liên quan |
| Điều khiển | Requirement, thứ tự, nhánh và cấu hình execution | Bật provider, gán cho người dùng, chính sách kích hoạt hoặc yêu cầu hành động |
| Ví dụ | Cookie, form mật khẩu, OTP Form | Update Password, Configure OTP, Verify Email |
| Tần suất | Theo đường đi của từng lượt xác thực | Theo điều kiện còn tồn tại hoặc yêu cầu hành động cụ thể |
| Sau khi thành công | Bước hoặc nhánh hoàn tất phần trách nhiệm | Hành động được hoàn tất; có thể được yêu cầu lại nếu có nguyên nhân mới |
| Bằng chứng | Phụ thuộc credential và cơ chế đã thực hiện | Phụ thuộc hành động; không mặc định là thêm yếu tố xác thực |

Từ Required trong requirement `REQUIRED` của một execution và cụm Required action có cùng ý nghĩa ngôn ngữ là “bắt buộc”, nhưng chúng không phải cùng một loại cấu hình.

## 2. Vị trí trong vòng đời đăng nhập

Trong luồng trình duyệt thông thường, có thể hình dung các giai đoạn như sau:

```mermaid
flowchart LR
    A[Yêu cầu đăng nhập] --> B[Authentication flow]
    B --> C[Danh tính đáp ứng bước xác thực]
    C --> D[Đánh giá và thực hiện required actions]
    D --> E[Hoàn tất điều kiện của lượt đăng nhập]
    E --> F[Trả kết quả giao thức cho ứng dụng]
```

Sơ đồ là mô hình khái niệm. Các đường như email action token, đăng ký hoặc hành động do ứng dụng khởi tạo có thể đi vào một quy trình khác với ví dụ đăng nhập mật khẩu thuần túy.

Với OIDC Authorization Code Flow thông thường, ứng dụng chỉ nên xử lý kết quả đăng nhập khi Keycloak đã hoàn tất các bước cần thiết trước khi trả authorization code theo luồng đó. Việc người dùng vừa vượt qua form mật khẩu ở Keycloak không phải tín hiệu để ứng dụng tự tạo phiên từ một trạng thái trung gian.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng
    participant K as Keycloak
    A-->>U: Chuyển tới yêu cầu đăng nhập OIDC
    U->>K: Bắt đầu xác thực
    K-->>U: Form nhập thông tin xác thực
    U->>K: Chứng minh danh tính
    K->>K: Đánh giá required action còn áp dụng
    K-->>U: Yêu cầu đổi mật khẩu hoặc hoàn tất hành động
    U->>K: Hoàn tất hành động
    K-->>U: Chuyển về callback với kết quả OIDC
    U->>A: Callback đăng nhập
    A->>K: Đổi authorization code theo giao thức
    K-->>A: Token nếu yêu cầu hợp lệ
```

Phân biệt hai mốc giúp giải thích thông báo “đã nhập đúng mật khẩu nhưng chưa vào được ứng dụng”. Đó có thể là việc Keycloak đang thực thi chính sách tài khoản, chứ không phải mật khẩu bị từ chối.

## 3. Required action được kích hoạt bằng cách nào?

### Gán cho một người dùng

Quản trị viên có thể thêm hành động vào danh sách Required User Actions của một tài khoản. Ví dụ, một tài khoản mới nhận mật khẩu ban đầu và phải đổi mật khẩu trước khi tiếp tục sử dụng theo chính sách.

Hành động phải được hiểu trong ngữ cảnh người dùng và realm đang quản lý. Không lấy việc đã gán cho một người dùng làm bằng chứng tất cả người dùng khác cũng bị áp dụng.

### Đặt làm hành động mặc định cho người dùng mới

Trong khu vực Required Actions, Keycloak có lựa chọn đặt hành động làm mặc định. Tài liệu mô tả lựa chọn này cho lần đăng nhập đầu của **người dùng mới** được tạo theo các đường được hỗ trợ, như thêm người dùng hoặc tự đăng ký. Nó không phải một thao tác tự động gán ngược cho toàn bộ tài khoản đã tồn tại. [Required actions trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Nếu tổ chức muốn áp dụng một hành động cho nhóm tài khoản đang có, cần kế hoạch gán hoặc chính sách kích hoạt phù hợp. Với các đường tạo người dùng khác như broker, nhập dữ liệu hoặc hệ thống cấp tài khoản riêng, phải kiểm thử hành vi thực tế thay vì chỉ suy từ một checkbox.

### Chính sách tự phát hiện nhu cầu

Một số hành động có thể được kích hoạt trong quá trình đánh giá chính sách, dù quản trị viên không thêm thủ công vào danh sách tài khoản. Ví dụ là yêu cầu đổi mật khẩu theo chính sách tuổi mật khẩu hoặc yêu cầu bổ sung thuộc tính hồ sơ chưa đạt quy định.

Vì vậy, nếu màn hình tài khoản không còn một mục chờ mà người dùng vẫn bị yêu cầu thực hiện hành động, cần xem cả điều kiện chính sách. Xóa một mục đang chờ không nhất thiết loại bỏ nguyên nhân khiến hành động được yêu cầu lại.

### Hành động do ứng dụng khởi tạo

Một ứng dụng có thể yêu cầu người dùng thực hiện hành động ở phía Keycloak, chẳng hạn người dùng bấm “Đổi mật khẩu” trong trang cài đặt tài khoản. Đây là Application Initiated Action, thường viết tắt là AIA.

AIA tạo một yêu cầu tương tác có chủ đích, không phải cách tự biến mọi API của ứng dụng thành một màn hình quản trị credential. Nên dùng cơ chế và thư viện được hỗ trợ cho việc điều hướng đến Keycloak.

## 4. Bật provider khác với áp dụng hành động

Một required action có thể có nhiều khía cạnh cấu hình:

| Khía cạnh | Ý nghĩa cần kiểm tra |
|---|---|
| Provider được bật | Loại hành động có sẵn và được cho phép thực hiện trong realm |
| Đặt làm mặc định | Áp dụng mặc định cho người dùng mới theo hành vi được hỗ trợ |
| Gán cho tài khoản | Tài khoản cụ thể đang có nghĩa vụ chờ xử lý |
| Chính sách kích hoạt | Trạng thái tài khoản có làm phát sinh yêu cầu tự động không? |
| AIA | Có một yêu cầu từ ứng dụng cho lần tương tác này không? |

Chỉ bật Configure OTP không tự chứng minh mọi người dùng đều phải đăng ký OTP ngay ở lần đăng nhập tiếp theo. Ngược lại, một hành động có thể xuất hiện do chính sách ngay cả khi không được gán tay từ trước.

Đừng dùng việc tắt một provider như một lối xử lý chung cho lỗi tài khoản chưa hoàn tất. Cần biết vì sao hành động tồn tại, ai phải thực hiện và điều kiện hoàn tất là gì. Nếu mục tiêu là bỏ một nghĩa vụ cụ thể trong lab, hãy thay đổi đúng phạm vi và xác minh kết quả, không thay đổi toàn realm để che nguyên nhân.

Thứ tự của required action cũng cần được xem theo cơ chế riêng của nó. Nó không phải các hàng mới tự chèn vào đúng vị trí sau OTP trong cây authentication flow. Khi một hành động phụ thuộc một trạng thái khác, phải kiểm thử việc phối hợp thay vì suy từ thứ tự hiển thị trong danh sách của người dùng.

## 5. Ví dụ 1: xác minh mật khẩu và đổi mật khẩu

Giả sử một người dùng nhận mật khẩu ban đầu cần thay đổi.

### Bước xác thực bằng mật khẩu

Execution form mật khẩu kiểm tra thông tin được gửi theo cơ chế xác thực của flow. Nếu dữ liệu không hợp lệ, người dùng chưa vượt qua bước xác thực đó.

### Required action đổi mật khẩu

Sau khi đáp ứng phần xác thực phù hợp, người dùng được yêu cầu đặt mật khẩu mới. Keycloak kiểm tra chính sách mật khẩu và cập nhật credential theo quy trình hành động.

Hai thao tác có mối liên hệ nhưng không thay thế nhau:

```text
Chứng minh thông tin xác thực hiện tại
        ↓
Hoàn tất yêu cầu thay mật khẩu
        ↓
Tiếp tục lượt đăng nhập khi các điều kiện khác đã đạt
```

Một màn hình nhập mật khẩu mới không mặc định là nơi chứng minh người gửi biết mật khẩu cũ. Việc có cần xác thực lại và xác thực bằng cách nào phụ thuộc đường vào hành động, trạng thái phiên và chính sách áp dụng.

Tương tự, đặt `UPDATE_PASSWORD` làm required action không có nghĩa mọi lần đăng nhập sau này đều phải đổi mật khẩu. Sau khi yêu cầu được hoàn tất, hành động có thể không còn được yêu cầu cho đến khi có lần gán hoặc điều kiện chính sách mới.

Nếu người dùng đổi mật khẩu xong mà vẫn bị hỏi lại liên tục, cần xem kết quả cập nhật, trạng thái hành động, chính sách kích hoạt và đường điều hướng; không nên thêm một execution mật khẩu mới vào Browser flow chỉ để xử lý vòng lặp chưa rõ nguyên nhân.

## 6. Ví dụ 2: Configure OTP và OTP Form

Đây là cặp dễ gây nhầm lẫn nhất khi thiết kế MFA.

### Configure OTP: đăng ký thông tin xác thực

Người dùng nhận cấu hình cần thiết để thiết lập ứng dụng tạo mã, sau đó hoàn tất các bước kiểm tra được yêu cầu để Keycloak lưu credential. Mục tiêu là tạo ra một phương thức có thể dùng cho các lần xác thực phù hợp sau đó.

### OTP Form: sử dụng credential để xác thực

Người dùng nhập mã theo credential đã liên kết với tài khoản và Keycloak kiểm tra nó trong flow xác thực. Mục tiêu là chứng minh quyền sở hữu phương thức đang được yêu cầu tại thời điểm xác thực.

### Vì sao khác biệt này ảnh hưởng mức bảo đảm?

Nếu người dùng chỉ biết mật khẩu rồi được phép tự đăng ký một OTP mới ngay trong lượt đó, việc hoàn tất đăng ký không chứng minh họ đã sở hữu **một yếu tố độc lập được đăng ký từ trước**.

Quy trình đăng ký vẫn có thể yêu cầu nhập mã để kiểm tra thiết lập mới, nhưng bằng chứng đó khác việc yêu cầu một credential đã được tổ chức cấp hoặc đăng ký trước sự kiện đang đánh giá.

Ví dụ chính sách cần phân biệt:

| Ý định | Phần cần thiết kế |
|---|---|
| Mời người dùng đăng ký OTP ở lần đầu | Required action và quy trình đăng ký phù hợp |
| Yêu cầu dùng OTP đã đăng ký khi đăng nhập | Execution OTP trong nhánh xác thực thích hợp |
| Người chưa có OTP không được truy cập client nhạy cảm | Nhánh và điều kiện từ chối hoặc chính sách cấp credential tương ứng |
| Cho phép đăng ký OTP sau xác thực ban đầu | Chấp nhận rõ mô hình onboarding và kiểm tra yếu tố đầu tiên |
| Bảo vệ thao tác thêm hoặc thay yếu tố | Chính sách xác thực lại và mức bảo đảm phù hợp |

Một số authenticator yếu tố thứ hai đặt Required có thể dẫn tới yêu cầu thiết lập credential nếu người dùng chưa có. Do đó, việc thấy OTP Form Required trong cây không đủ để kết luận “tài khoản không có OTP chắc chắn bị từ chối”. Cần thử cả tài khoản đã có và chưa có credential. [Lưu ý về credential trong authentication flow Keycloak](https://www.keycloak.org/docs/26.8.0/server_admin/).

## 7. Ví dụ 3: Verify Email và xác thực bằng email

Verify Email yêu cầu hoàn tất việc xác minh địa chỉ email theo chính sách và cơ chế của Keycloak. Nó có thể cung cấp bằng chứng người thực hiện kiểm soát hộp thư tại thời điểm hành động được hoàn tất.

Điều đó không tự có nghĩa email trở thành yếu tố được hỏi ở mọi lần đăng nhập. Trạng thái email đã xác minh và việc xác thực một lần đăng nhập mới là hai điều khác nhau.

Ví dụ:

```text
Lần đầu:
  Xác thực theo flow
  Hoàn tất Verify Email
  Tài khoản ghi nhận email đã xác minh theo quy trình

Lần sau:
  Flow xác thực được áp dụng cho yêu cầu mới
  Không tự phát sinh một thử thách email chỉ vì từng Verify Email
```

Nếu muốn người dùng xác thực bằng mã email ở mỗi lần hoặc trong một tình huống rủi ro, cần cơ chế xác thực được thiết kế cho mục đích đó. Không coi Verify Email như một bước MFA lặp mặc định.

Tương tự, Update Profile yêu cầu cập nhật dữ liệu hồ sơ; Terms and Conditions yêu cầu chấp thuận điều khoản. Các hành động ấy có giá trị nghiệp vụ nhưng không tự thêm bằng chứng sở hữu một yếu tố đăng nhập.

## 8. Application Initiated Action: có thể bắt đầu khi đã có SSO

Với client OIDC, Keycloak hỗ trợ yêu cầu hành động qua tham số riêng `kc_action`, chẳng hạn `kc_action=UPDATE_PASSWORD`. Đây là cơ chế mở rộng của Keycloak, không phải tham số chuẩn chung của OIDC. Người dùng có thể hủy một AIA; Keycloak có thể trả trạng thái `kc_action_status=cancelled` theo luồng được hỗ trợ. [Application Initiated Actions của Keycloak](https://www.keycloak.org/docs/26.8.0/server_admin/).

Ví dụ khái niệm ở phía ứng dụng:

```text
Người dùng mở trang Cài đặt tài khoản
        ↓
Bấm Đổi mật khẩu
        ↓
Ứng dụng tạo yêu cầu OIDC hợp lệ có yêu cầu hành động UPDATE_PASSWORD
        ↓
Keycloak kiểm tra phiên và yêu cầu xác thực lại nếu chính sách cần
        ↓
Người dùng hoàn tất hoặc hủy hành động
        ↓
Ứng dụng xử lý lượt quay về và cập nhật giao diện phù hợp
```

Không tự ghép một URL thiếu kiểm tra state, redirect URI hoặc các bảo vệ mà thư viện OIDC đang chịu trách nhiệm. Tham số hành động chỉ bổ sung mục đích tương tác; nó không thay thế cơ chế liên kết yêu cầu và callback.

### SSO không đồng nghĩa luôn được thực hiện hành động ngay

Người dùng đang có SSO có thể không cần nhập lại thông tin ở bước đăng nhập thông thường, nhưng một hành động thay đổi thông tin xác thực có thể yêu cầu xác thực lại. Cần xem chính sách độ mới xác thực và yêu cầu của hành động cụ thể.

Không viết giả định “AIA luôn hỏi lại mật khẩu” hoặc “AIA luôn dùng SSO mà không hỏi gì”. Hành vi còn phụ thuộc chính sách, trạng thái phiên và mức xác thực cần thiết.

### Hủy AIA khác với bỏ qua required action bắt buộc

Nếu người dùng tự chọn một hành động từ ứng dụng rồi hủy, ứng dụng phải biết đó là kết quả bị hủy. Không hiển thị “Đổi mật khẩu thành công” chỉ vì callback đã được truy cập.

Ngược lại, một nghĩa vụ còn bắt buộc để hoàn tất lượt đăng nhập không thể được ứng dụng tự bỏ qua bằng cách nhận bất kỳ request nào tại trang callback. Ứng dụng phải xử lý kết quả giao thức hợp lệ, không coi việc người dùng đã đi qua một trang trung gian là đăng nhập thành công.

## 9. Required action không phải cơ chế thu hồi phiên đang có

Giả sử U đã có phiên ứng dụng A và access token còn hạn. Quản trị viên thêm một required action cho U. Không nên suy rằng:

- Cookie phiên A lập tức biến mất.
- Mọi request API đang dùng token cũ lập tức bị từ chối.
- Các ứng dụng trên thiết bị khác tự chuyển ngay tới màn hình hành động.
- Mọi lần refresh đều tự hiển thị một trang tương tác.

Required action chủ yếu được xử lý ở các đường tương tác phù hợp. Nếu yêu cầu nghiệp vụ là dừng quyền sử dụng hiện tại ngay để buộc hoàn tất một nghĩa vụ, cần thiết kế cả quản trị phiên, thu hồi hoặc chặn truy cập, và đường đưa người dùng vào luồng tương tác.

Có thể tách yêu cầu thành hai phần:

```text
Phần A: nghĩa vụ tài khoản
  người dùng phải thực hiện hành động nào, khi nào và điều kiện hoàn tất là gì?

Phần B: quyền truy cập đang tồn tại
  các phiên/token cũ có tiếp tục được dùng không, trong bao lâu và ai quyết định?
```

Sự tách biệt này đặc biệt quan trọng khi dùng Keycloak với nhiều ứng dụng, nhiều thiết bị hoặc các API xác minh JWT cục bộ. Một cờ trên tài khoản không tự truyền thành quyết định mới đến mọi hệ thống đang giữ trạng thái.

## 10. Luồng không có giao diện và hành động cần tương tác

Required action thường cần người dùng tương tác trong môi trường phù hợp. Một yêu cầu dùng tên người dùng và mật khẩu để lấy token trực tiếp không tự có khả năng hiển thị trang Verify Email hoặc Configure OTP.

Tài liệu Keycloak nêu Direct Grant không hỗ trợ các luồng tương tác như tự đăng ký hoặc required actions. Không lấy một lỗi do tài khoản còn nghĩa vụ làm lý do xóa chính sách trên toàn realm. Cần dùng đường đăng nhập và hoàn tất hành động phù hợp. [Giới hạn Direct Grant trong Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

Với tài khoản dịch vụ, trước tiên cần xác định đúng mô hình danh tính máy. Các nghĩa vụ tài khoản dành cho con người không thể được giải quyết bằng cách chờ một process tự bấm trang đăng ký OTP. Chính sách cho service account và chính sách onboarding người dùng là hai bài toán khác nhau.

Với SAML, required action của tài khoản trong Keycloak và việc trả kết quả xác thực vẫn cần được xét theo đường trình duyệt phù hợp, nhưng không áp dụng trực tiếp `kc_action` như thể đó là phần chuẩn của SAML. AIA được mô tả ở trên dành cho client OIDC.

## 11. Chọn đúng cơ chế từ yêu cầu nghiệp vụ

| Yêu cầu | Cơ chế cần xem trước |
|---|---|
| Người dùng phải nhập mật khẩu để chứng minh danh tính | Execution xác thực trong flow |
| Phải dùng yếu tố thứ hai đã có theo chính sách | Execution và nhánh MFA thích hợp |
| Tài khoản mới phải tạo OTP | Required action và quy trình cấp credential |
| Người dùng phải đổi mật khẩu tạm | Required action và trạng thái credential liên quan |
| Hồ sơ thiếu thuộc tính bắt buộc | Chính sách hồ sơ và hành động bổ sung dữ liệu |
| Người dùng bấm Đổi mật khẩu khi đang có SSO | Account Console hoặc AIA được hỗ trợ |
| Buộc dừng truy cập từ mọi phiên đang hoạt động | Quản trị phiên và chính sách token/API |
| Cấm người thiếu role truy cập tài nguyên | Quyết định phân quyền ở đúng điểm thực thi, không chỉ hành động cập nhật tài khoản |

Một required action có thể là một phần của giải pháp lớn hơn, nhưng không nên được gán trách nhiệm mà nó không thực hiện. Ví dụ, bắt người dùng bấm chấp thuận điều khoản không thay cho kiểm tra role của API; bắt cấu hình OTP không tự bảo đảm mọi phiên cũ đã đạt MFA.

## 12. Kiểm thử để phân biệt hai loại hành vi

Một bộ kiểm thử có ích cần quan sát cả trạng thái trước và sau hành động:

| Ca thử | Điều cần xác minh |
|---|---|
| Người mới có action mặc định | Có được yêu cầu ở đường tạo và đăng nhập đã chọn không? |
| Người tồn tại trước khi bật default action | Có thực sự bị áp dụng hay chưa có nghĩa vụ mới? |
| Người được gán Update Password | Nhập đúng mật khẩu cũ chưa làm lượt đăng nhập hoàn tất nếu action còn bắt buộc |
| Hoàn tất action thành công | Trạng thái tài khoản và lượt quay về phản ánh kết quả đúng |
| Bỏ dở action | Không coi màn hình đã mở là đã hoàn tất nghĩa vụ |
| Chưa có OTP | Hệ thống đăng ký, bỏ qua hay từ chối đúng chính sách? |
| Đã có OTP | Execution có thực sự kiểm tra credential cần thiết không? |
| Có SSO từ trước | Hành động có áp dụng và yêu cầu xác thực lại đúng chính sách không? |
| Hủy AIA | Giao diện phân biệt hủy với thành công |
| Tài khoản còn action trong đường không hỗ trợ tương tác | Xử lý lỗi rõ ràng, không tự bỏ chính sách |
| Gán action khi người dùng đang có phiên ứng dụng | Tác động tới phiên/token cũ được đánh giá riêng |
| Chính sách tự kích hoạt lại | Không nhầm việc tái xuất hiện với lỗi lưu trạng thái |

Khi chẩn đoán, thu thông tin về loại yêu cầu, realm, client, flow thực tế, trạng thái credential, required action và kết quả giao thức. Không ghi mật khẩu, OTP, secret thiết lập hoặc token email vào log.

Cách đọc chính xác là xác định người dùng vừa **chứng minh danh tính**, đang **thiết lập hay cập nhật dữ liệu tài khoản**, hay đã **hoàn tất toàn bộ điều kiện để tiếp tục đăng nhập**. Ba mốc đó có thể nằm trong cùng một trải nghiệm, nhưng chúng cung cấp những kết quả và bằng chứng khác nhau.