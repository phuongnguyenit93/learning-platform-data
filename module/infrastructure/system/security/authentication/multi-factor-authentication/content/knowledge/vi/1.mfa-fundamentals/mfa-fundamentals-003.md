# Phân biệt MFA, 2FA và xác minh hai bước

Một dịch vụ yêu cầu nhập mật khẩu rồi điền mã gửi qua email. Dịch vụ khác yêu cầu mật khẩu và mã từ ứng dụng xác thực. Một dịch vụ nữa cho đăng nhập bằng passkey: người dùng chỉ chạm cảm biến vân tay một lần. Cả ba đều có thể được mô tả trong quảng cáo là “bảo mật hai lớp”, nhưng **chúng không nhất thiết cung cấp cùng số yếu tố xác thực hoặc cùng mức chống tấn công**.

Trong an toàn thông tin, cần phân biệt **MFA (Multi-Factor Authentication, xác thực đa yếu tố)**, **2FA (Two-Factor Authentication, xác thực hai yếu tố)** và **2SV (Two-Step Verification, xác minh hai bước)** bằng *bằng chứng xác thực thực sự được kiểm tra*, thay vì đếm màn hình, số lần bấm hoặc số mã được nhập. Bài học thuộc chương **Nền tảng xác thực đa yếu tố** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`; phạm vi là bảo mật và xác thực nói chung, không gắn với ngôn ngữ lập trình, framework hay một nhà cung cấp cụ thể.

Sau bài này, bạn có thể:

- Định nghĩa chính xác MFA, 2FA và xác minh hai bước; giải thích quan hệ giữa chúng.
- Phân loại bằng chứng xác thực theo **điều bạn biết**, **điều bạn sở hữu/kiểm soát** và **đặc điểm sinh trắc học của bạn**.
- Xác định vì sao hai mật khẩu, mật khẩu cộng câu hỏi bí mật hay mật khẩu cộng mã email **không tự động chứng minh** có hai yếu tố độc lập.
- Giải thích vai trò của OTP, ứng dụng xác thực, SMS, thông báo đẩy, khóa bảo mật và passkey.
- Phân biệt **có MFA** với **chống phishing**, **không dùng mật khẩu** và **đã xác minh danh tính**.
- Đánh giá nguy cơ từ cùng thiết bị, mất yếu tố, phương thức dự phòng và khôi phục tài khoản.
- Áp dụng một bộ câu hỏi thực tế để phân loại và lựa chọn giải pháp xác thực thích hợp.

## 1. Bắt đầu từ bài toán: mật khẩu bị lộ

Trong xác thực bằng mật khẩu đơn thuần, hệ thống kiểm tra một bằng chứng: người đăng nhập biết hoặc có được mật khẩu hợp lệ. Khi mật khẩu bị lộ qua phishing, tái sử dụng, rò rỉ cơ sở dữ liệu hoặc phần mềm độc hại, kẻ tấn công có thể thử đăng nhập với chính bằng chứng ấy.

MFA đặt thêm một hoặc nhiều **yếu tố thuộc loại khác** vào quyết định xác thực. Ví dụ người dùng biết mật khẩu nhưng cũng phải chứng minh đang kiểm soát một thiết bị xác thực đã đăng ký. Khi đó, chỉ có mật khẩu chưa đủ để hoàn tất đăng nhập.

```mermaid
flowchart LR
    A["Người dùng yêu cầu đăng nhập"] --> B["Kiểm tra mật khẩu"]
    B --> C{"Mật khẩu hợp lệ?"}
    C -->|Không| X["Từ chối"]
    C -->|Có| D["Kiểm tra yếu tố sở hữu đã đăng ký"]
    D --> E{"Bằng chứng thứ hai hợp lệ?"}
    E -->|Không| X
    E -->|Có| F["Tạo phiên đăng nhập theo chính sách"]
```

Sơ đồ minh họa **mật khẩu + yếu tố sở hữu**, một trường hợp 2FA. Đây không phải mẫu bắt buộc cho mọi hệ thống MFA: một trình xác thực mật mã nhiều yếu tố như passkey có xác minh người dùng có thể tạo bằng chứng phù hợp mà không cần một bước nhập mật khẩu tách biệt.

MFA giúp giảm nguy cơ bị truy cập chỉ bằng mật khẩu bị đánh cắp. Tuy nhiên, MFA **không tuyệt đối**: phishing theo thời gian thực, chiếm phiên sau đăng nhập, phần mềm độc hại trên thiết bị hoặc lạm dụng quy trình khôi phục vẫn có thể dẫn tới truy cập trái phép. Muốn đánh giá đúng, cần xem loại yếu tố, cách xác minh và mô hình tấn công.

## 2. Ba khái niệm cốt lõi

| Thuật ngữ | Tiêu chí định nghĩa | Ví dụ rõ ràng | Điểm cần tránh nhầm |
| --- | --- | --- | --- |
| **MFA – Xác thực đa yếu tố** | Sử dụng **ít nhất hai loại yếu tố xác thực khác nhau**, theo cơ chế đủ tin cậy | Mật khẩu + khóa bảo mật đã đăng ký | Không phải cứ hỏi hai thông tin là MFA |
| **2FA – Xác thực hai yếu tố** | Một trường hợp của MFA, sử dụng **hai loại yếu tố** | Mật khẩu + mã TOTP từ ứng dụng xác thực | 2FA là tập con của MFA |
| **2SV – Xác minh hai bước** | Quá trình yêu cầu **hai bước/challenge** để xác minh người dùng; tên gọi thiên về luồng tương tác | Nhập mật khẩu, rồi nhập câu trả lời cho câu hỏi bí mật | Hai bước có thể thuộc cùng một loại yếu tố |

**Quan hệ quan trọng:**

- **Mọi 2FA đúng nghĩa đều là MFA.** Hai là một trường hợp của “từ hai trở lên”.
- **Không phải mọi MFA đều có đúng hai yếu tố.** Một cơ chế có thể yêu cầu ba loại yếu tố hoặc thay đổi tập yếu tố theo chính sách.
- **Không phải mọi 2SV đều là 2FA.** Hai bước vẫn có thể chỉ kiểm tra hai thông tin cùng loại.
- **Một 2SV có thể đồng thời là 2FA/MFA** nếu các bước thật sự chứng minh những yếu tố thuộc các loại khác nhau.
- **MFA không bắt buộc có hai màn hình.** Một trình xác thực mật mã đa yếu tố có thể kết hợp việc kiểm soát khóa/thiết bị với xác minh PIN hoặc sinh trắc học ngay trên thiết bị trong cùng một thao tác.

```mermaid
flowchart TD
    MFA["MFA: ít nhất hai loại yếu tố khác nhau"] --> TWO["2FA: đúng hai loại yếu tố"]
    MFA --> MORE["Có thể có hơn hai loại yếu tố"]
    SV["2SV: hai bước xác minh trong giao diện hoặc quy trình"] --> BOTH["Có thể là 2FA nếu hai bước kiểm tra các loại yếu tố khác nhau"]
    SV --> ONLY["Có thể chỉ là nhiều bước cùng một loại yếu tố"]
```

Đây là cách **phân biệt về mặt khái niệm**. Trong tài liệu thương mại, một số nhà cung cấp dùng “two-step verification”, “two-factor authentication” hay “MFA” gần như thay thế nhau. Khi đánh giá sản phẩm, đừng kết luận dựa trên nhãn; hãy hỏi **hệ thống thực sự yêu cầu loại bằng chứng nào và ràng buộc chúng ra sao**.

## 3. “Yếu tố xác thực” được phân loại như thế nào?

Một yếu tố xác thực là bằng chứng thuộc một **nhóm thuộc tính khác nhau** được dùng để xác nhận người đang yêu cầu truy cập. Ba nhóm cơ bản được sử dụng rộng rãi:

| Loại yếu tố | Câu hỏi | Ví dụ | Rủi ro điển hình |
| --- | --- | --- | --- |
| **Kiến thức (knowledge)** – *something you know* | Bạn biết gì? | Mật khẩu, PIN, mật khẩu của khóa bảo mật, câu trả lời bí mật | Bị đoán, lộ, ghi lại, dùng lại, phishing |
| **Sở hữu/kiểm soát (possession)** – *something you have* | Bạn kiểm soát vật hoặc trình xác thực nào? | Khóa bảo mật vật lý, thiết bị giữ khóa riêng, ứng dụng TOTP đã đăng ký, token phần cứng | Mất thiết bị, sao chép/chuyển secret, SIM swap, thiết bị bị xâm phạm |
| **Đặc điểm gắn với con người (inherence)** – *something you are* | Đặc điểm sinh trắc của bạn là gì? | Vân tay, khuôn mặt, mống mắt theo hệ thống nhận dạng có kiểm soát | Giả mạo, sai số, dữ liệu sinh trắc khó thay thế, cảm biến/thiết bị bị tấn công |

Ba loại này không đồng nghĩa ba thiết bị hoặc ba thao tác.

**Ví dụ:** mật khẩu và PIN đều thuộc nhóm **kiến thức**. Việc nhập chúng trên hai màn hình không tự biến chúng thành hai loại yếu tố. Ngược lại, mật khẩu và khóa FIDO2 đã đăng ký thuộc hai loại **kiến thức + sở hữu**, dù cả hai được sử dụng trong cùng một trình duyệt.

### 3.1. Một mã OTP thuộc yếu tố nào?

“OTP” (*one-time password*, mã dùng một lần) mô tả **đặc điểm của mã**, không tự nói lên loại yếu tố xác thực.

- **TOTP trong ứng dụng xác thực:** thường là cách chứng minh quyền kiểm soát một trình xác thực đã đăng ký và giữ bí mật tạo mã, tức yếu tố sở hữu. Nếu secret bị sao chép sang nơi khác, độ bảo đảm về quyền kiểm soát thiết bị giảm.
- **Mã SMS:** thường được xem là bằng chứng kiểm soát thuê bao/thiết bị nhận tin và có thể tạo yếu tố thứ hai với mật khẩu; tuy nhiên có rủi ro SIM swap, chuyển số, hạ tầng viễn thông và lừa đảo lấy mã.
- **Mã email:** chứng minh một mức độ truy cập vào hộp thư/kênh email. **Không mặc nhiên** chứng minh một yếu tố sở hữu độc lập với mật khẩu của tài khoản đang bảo vệ. Cần đánh giá cách email account được bảo vệ, có dùng chung mật khẩu/phiên hay không và chính sách của hệ thống.
- **Mã gửi qua một phiên đã xác thực trên cùng dịch vụ:** có thể chỉ là một challenge phụ, không thêm yếu tố độc lập nếu người có được phiên đó cũng nhận được mã.

Nói ngắn gọn: **đừng phân loại chỉ từ chữ “mã”**; hãy phân loại theo bí mật, thiết bị hoặc cơ chế kiểm soát đứng phía sau mã.

### 3.2. Vị trí, hành vi và CAPTCHA có phải yếu tố MFA?

Địa chỉ IP, vị trí địa lý, thời gian đăng nhập, mẫu thao tác chuột, độ tin cậy thiết bị và điểm rủi ro thường là **tín hiệu ngữ cảnh hoặc rủi ro**. Chúng có thể giúp yêu cầu thêm xác thực (*step-up*), nhưng không tự động trở thành một trong ba nhóm yếu tố xác thực cổ điển chỉ vì hệ thống sử dụng chúng.

CAPTCHA chủ yếu giúp phân biệt tương tác tự động với con người; nó **không chứng minh một người cụ thể sở hữu yếu tố xác thực độc lập**. “Mật khẩu + CAPTCHA” thường không được coi là 2FA.

### 3.3. “Độc lập” nghĩa là gì?

Độc lập có hai lớp:

1. **Khác loại yếu tố:** ví dụ kiến thức kết hợp sở hữu, không phải hai mật khẩu.
2. **Khó bị một sự cố duy nhất làm mất cả hai:** ví dụ không để mọi bí mật và quy trình khôi phục đều bị chiếm qua cùng một tài khoản email không bảo vệ.

Hai yếu tố có thể **khác loại trên lý thuyết** nhưng có rủi ro chung nếu cùng thiết bị chứa mật khẩu đã lưu và TOTP secret. Cấu hình đó vẫn có thể được gọi là 2FA về mặt phân loại, nhưng nếu thiết bị hoặc tài khoản đồng bộ bị chiếm, mức bảo vệ thực tế thấp hơn mô hình tách biệt.

Vì vậy, **khác loại là điều kiện nhận diện MFA, còn tính độc lập vận hành là vấn đề đánh giá độ mạnh và rủi ro**.

## 4. 2FA và MFA: khác nhau ở phạm vi, không phải hai công nghệ đối lập

Nếu một dịch vụ yêu cầu **mật khẩu + khóa bảo mật**, nó có hai loại yếu tố:

```text
Mật khẩu        → điều bạn biết
Khóa bảo mật    → điều bạn sở hữu
Kết quả         → 2FA, đồng thời là MFA
```

Nếu một chính sách thực sự yêu cầu **mật khẩu + khóa bảo mật + đối chiếu sinh trắc học riêng biệt**, có thể có ba loại yếu tố:

```text
Mật khẩu        → kiến thức
Khóa            → sở hữu
Sinh trắc       → đặc điểm cá nhân
Kết quả         → MFA với ba loại yếu tố, không chỉ 2FA
```

Nhưng cần kiểm tra xem đối chiếu sinh trắc trong ví dụ có **tham gia quyết định xác thực** hay chỉ mở khóa giao diện. Nếu thao tác “quét mặt” chỉ mở ứng dụng lưu sẵn mật khẩu, máy chủ có thể vẫn chỉ nhận bằng chứng mật khẩu. Đếm một thao tác nhìn thấy bằng mắt không đủ để xác định số yếu tố.

### Một hiểu lầm về cụm “MFA mạnh hơn 2FA”

Không chính xác nếu chỉ so sánh tên. **2FA đã là MFA**. Hơn nữa, một cơ chế 2FA chống phishing sử dụng khóa bảo mật hoặc passkey có thể chống một số tấn công tốt hơn một luồng có ba challenge nhưng đều dễ bị lừa lấy hoặc chuyển tiếp.

Đánh giá sức mạnh phải xét:

- Các loại yếu tố và mức độc lập.
- Bằng chứng mật mã có **ràng buộc với nguồn gốc dịch vụ (origin)** không.
- Khả năng chống phishing, replay và chuyển tiếp mã.
- Cách đăng ký, thay đổi, mất và khôi phục yếu tố.
- Khả năng chiếm thiết bị, chiếm phiên hoặc lừa bộ phận hỗ trợ.
- Các điều kiện giới hạn như quyền truy cập của người dùng và nhu cầu tiếp cận.

**Mục tiêu là khả năng chống các nguy cơ thực tế**, không phải tối đa hóa số ô nhập mã.

## 5. Xác minh hai bước (2SV) khác ở đâu?

“Hai bước” mô tả **trải nghiệm hoặc trình tự xác minh**. Có thể có hai màn hình, hai câu hỏi hoặc một thao tác kiểm tra tiếp theo. Nhưng một bước không mặc nhiên tương ứng với một loại yếu tố riêng.

### Ví dụ A: mật khẩu rồi câu hỏi bí mật

```text
Bước 1: Nhập mật khẩu                 → kiến thức
Bước 2: Tên trường tiểu học đầu tiên → kiến thức

Hai bước: Có
Hai loại yếu tố: Không
Phân loại: 2SV, không phải 2FA theo định nghĩa yếu tố
```

Câu hỏi bí mật còn có nguy cơ bị đoán, tra cứu thông tin cá nhân hoặc lộ chung với dữ liệu tài khoản. Việc hỏi thêm câu trả lời bí mật có thể tăng chút độ khó trong một số tình huống, nhưng không tương đương yếu tố sở hữu hay sinh trắc.

### Ví dụ B: mật khẩu rồi TOTP từ ứng dụng đã đăng ký

```text
Bước 1: Mật khẩu            → kiến thức
Bước 2: Mã TOTP             → sở hữu/kiểm soát trình xác thực

Hai bước: Có
Hai loại yếu tố: Có, theo thiết kế thông thường
Phân loại: 2FA, MFA, đồng thời có thể được gọi là 2SV
```

TOTP bổ sung yếu tố nhưng mã vẫn có thể bị phishing và sử dụng ngay khi còn hiệu lực. Nó không mặc nhiên chống phishing như cơ chế ràng buộc theo tên miền/origin.

### Ví dụ C: mật khẩu rồi mã email

```text
Bước 1: Mật khẩu tài khoản A
Bước 2: Mã gửi đến hộp thư B

Hai bước: Có
Hai loại yếu tố độc lập: Chưa thể kết luận chỉ từ mô tả
```

Vì sao? Hộp thư B có thể đăng nhập bằng cùng mật khẩu, đã lưu phiên trên cùng thiết bị bị chiếm hoặc được khôi phục qua tài khoản A. Như vậy mã email có thể không đại diện cho bằng chứng sở hữu độc lập theo chính sách bảo đảm mong muốn. Nó vẫn có thể là bước xác minh bổ sung có ích cho một số luồng, nhưng **không nên quảng bá chắc chắn là 2FA mạnh chỉ vì hệ thống gửi một mã**.

### Ví dụ D: passkey có xác minh người dùng

Một dịch vụ cho phép đăng nhập bằng passkey, yêu cầu người dùng xác minh trên thiết bị bằng vân tay hoặc PIN. Trình xác thực sử dụng khóa mật mã đã đăng ký và xác minh người dùng cục bộ để cho phép sử dụng khóa.

```text
Giao diện có thể chỉ có một lần chạm/xác nhận.
Bằng chứng có thể kết hợp sở hữu/kiểm soát khóa + xác minh người dùng.
Kết luận: có thể đạt tính chất MFA mà không có hai màn hình tách biệt.
```

Chú ý: không phải mọi cách dùng passkey hoặc WebAuthn đều có cùng mức bảo đảm. Nếu **user verification** bị bỏ qua, nếu thiết bị/khóa được chia sẻ hoặc nếu chính sách đồng bộ/khôi phục yếu, phải phân tích cơ chế cụ thể trước khi kết luận mức xác thực. Các hệ thống dùng *multi-factor cryptographic authenticator* có thể chứng minh nhiều yếu tố trong một luồng.

## 6. Bảng phân loại các tình huống thường gặp

Bảng dưới phân loại theo **cách thiết kế điển hình**; kết luận cuối cùng phải kiểm tra cấu hình và luồng thực tế.

| Cách đăng nhập | Hai bước? | MFA/2FA? | Lý do, điều kiện |
| --- | --- | --- | --- |
| Chỉ mật khẩu | Không | Không | Một yếu tố kiến thức |
| Mật khẩu + PIN | Thường có | **Không** | Hai bí mật thuộc cùng loại kiến thức |
| Mật khẩu + câu hỏi bí mật | Có | **Không** | Hai bằng chứng kiến thức |
| Mật khẩu + CAPTCHA | Có thao tác thêm | **Không** | CAPTCHA không phải yếu tố xác thực danh tính độc lập |
| Mật khẩu + TOTP từ ứng dụng đã đăng ký | Có | **Thường có: 2FA** | Kiến thức + quyền kiểm soát trình tạo OTP |
| Mật khẩu + SMS OTP | Có | **Thường có: 2FA** | Kiến thức + kiểm soát số/thiết bị nhận mã, nhưng yếu trước SIM swap và phishing |
| Mật khẩu + mã/email link | Có | **Không mặc nhiên** | Cần đánh giá quyền kiểm soát hộp thư và tính độc lập; thường mô tả an toàn là 2SV |
| Mật khẩu + khóa FIDO2 đã đăng ký | Có hoặc luồng gộp | **Có: 2FA** | Kiến thức + yếu tố sở hữu, nếu được ràng buộc và xác minh đúng |
| Mật khẩu + push xác nhận từ thiết bị đã đăng ký | Thường có | **Thường có: 2FA** | Kiến thức + possession; cần chống chấp thuận nhầm và push fatigue |
| Hai mã TOTP từ hai ứng dụng | Có thể có | **Không tự động** | Có thể vẫn là hai bằng chứng cùng loại sở hữu |
| Vân tay chỉ mở trình quản lý mật khẩu rồi tự điền mật khẩu | Một hoặc nhiều thao tác | **Không thể kết luận 2FA** | Máy chủ có thể chỉ xác minh mật khẩu |
| Passkey kèm user verification bằng PIN/sinh trắc cục bộ | Có thể chỉ một thao tác | **Có thể là MFA** | Trình xác thực mật mã nhiều yếu tố; phụ thuộc chính sách và xác minh thực tế |
| Passkey chỉ chứng minh quyền kiểm soát khóa, không có user verification | Có thể một thao tác | **Không mặc nhiên là MFA** | Có thể là một yếu tố sở hữu |
| Mật khẩu + thẻ vật lý + sinh trắc độc lập | Có thể ba thao tác | **MFA nhiều hơn hai loại** | Kiến thức, sở hữu, inherence đều tham gia xác thực |

**Cách đọc bảng:** cột “hai bước” và cột “MFA/2FA” trả lời hai câu hỏi khác nhau. Không được suy ra cột thứ hai chỉ từ số dấu nhắc giao diện.

## 7. Ba ví dụ phân tích từ đầu đến cuối

### 7.1. Nhân viên truy cập hệ thống nội bộ

Giả sử hệ thống yêu cầu:

1. Nhập mật khẩu tài khoản công ty.
2. Chạm khóa bảo mật đã đăng ký; khóa tạo phản hồi mật mã cho đúng dịch vụ.

Phân tích:

| Câu hỏi | Câu trả lời |
| --- | --- |
| Có bao nhiêu loại yếu tố? | Hai: kiến thức và sở hữu |
| Có phải 2FA/MFA không? | Có, nếu cả hai bằng chứng được xác minh đúng |
| Có thể chống phishing không? | Cơ chế FIDO/WebAuthn có khả năng ràng buộc với nguồn gốc dịch vụ, mạnh hơn mã OTP có thể bị chuyển tiếp |
| Rủi ro còn lại? | Thiết bị đầu cuối bị chiếm, phiên bị đánh cắp, quy trình thêm khóa/khôi phục yếu |

Điểm quan trọng là **phản hồi mật mã gắn với dịch vụ hợp lệ**, chứ không đơn thuần việc có một thiết bị cắm vào máy tính.

### 7.2. Người dùng đăng nhập mạng xã hội bằng mật khẩu và SMS

Giả sử người dùng nhập mật khẩu và mã SMS gửi đến số điện thoại đã đăng ký.

Đây thường được xem là **2FA** vì kết hợp kiến thức với yếu tố kiểm soát số/thiết bị nhận mã. Nhưng mức bảo vệ có các giới hạn:

- Tấn công **SIM swap** có thể chuyển quyền nhận tin sang SIM khác.
- Mã có thể bị **phishing** bằng trang đăng nhập giả hoặc gọi điện lừa người dùng cung cấp mã.
- Có thể có chuyển tiếp SMS, chiếm thiết bị hoặc khai thác kênh viễn thông.
- Quy trình đổi số điện thoại và khôi phục tài khoản có thể là điểm yếu.

Kết luận: **“Có 2FA” không đồng nghĩa “đã chống được mọi cách chiếm tài khoản”**. Nếu dịch vụ hỗ trợ khóa bảo mật hoặc passkey có tính chống phishing và phù hợp nhu cầu người dùng, đó thường là lựa chọn đáng ưu tiên hơn SMS cho tài khoản có rủi ro cao.

### 7.3. Người dùng đăng nhập dịch vụ bằng email OTP

Giả sử dịch vụ A yêu cầu mật khẩu, sau đó gửi mã đến địa chỉ email B. Để phân loại, cần hỏi:

1. Email B có được bảo vệ bằng một thông tin đăng nhập độc lập không?
2. Có dùng lại mật khẩu của A trên B không?
3. Người đang có quyền truy cập A có tự truy cập B hoặc đổi email nhận mã được không?
4. Mã có bị chuyển tiếp qua phiên email đã đăng nhập trên máy bị xâm phạm không?
5. Hệ thống có chính sách công nhận email là một trình xác thực độc lập hay chỉ dùng làm xác minh bổ sung?

Chỉ nhìn vào hai ô nhập, cách gọi chắc chắn là **xác minh hai bước**; gọi nó là 2FA theo mức bảo đảm nghiêm ngặt đòi hỏi thêm phân tích. Một bước email có thể giảm một số loại tấn công tự động, nhưng không thể suy ra nó có độ mạnh ngang khóa mật mã được ràng buộc với dịch vụ.

## 8. OTP, push, khóa bảo mật và passkey khác nhau ở đâu?

Các phương thức đều có thể xuất hiện trong luồng MFA, nhưng chống lại các nguy cơ rất khác nhau.

| Phương thức | Bằng chứng điển hình | Rủi ro nổi bật | Phân biệt quan trọng |
| --- | --- | --- | --- |
| SMS OTP | Kiểm soát kênh nhận SMS | SIM swap, đánh cắp/chuyển tiếp mã, phishing | Có thể hỗ trợ 2FA nhưng không phải phishing-resistant |
| Email OTP/link | Quyền truy cập hộp thư | Hộp thư bị chiếm, dùng chung mật khẩu/phiên | Không tự chứng minh một yếu tố độc lập |
| TOTP trong ứng dụng | Trình xác thực giữ bí mật tạo mã | Phishing mã theo thời gian thực, sao chép secret, malware | Mã đổi theo thời gian nhưng không tự ràng buộc với website |
| Push approve/deny | Thiết bị/app xác thực đã đăng ký | Push fatigue, người dùng chấp thuận nhầm, đăng ký thiết bị trái phép | Number matching/hiển thị ngữ cảnh giúp giảm chấp thuận nhầm nhưng không biến mọi push thành FIDO |
| Khóa bảo mật FIDO2/WebAuthn | Khóa riêng trên trình xác thực, tạo chữ ký phù hợp | Mất thiết bị, quy trình dự phòng, thiết bị bị chiếm | Có khả năng chống phishing qua cơ chế ràng buộc origin/RP ID khi triển khai đúng |
| Passkey có user verification | Khóa mật mã + PIN hoặc sinh trắc cục bộ | Phụ thuộc mức bảo vệ thiết bị, đồng bộ và account recovery | Có thể đạt đặc tính MFA trong một thao tác, không cần mật khẩu dịch vụ |

### 8.1. Vì sao TOTP vẫn có thể bị phishing?

TOTP tạo mã mới theo khoảng thời gian dựa trên một secret đã được chia sẻ với bên xác thực. Mã ngắn hạn không tự biết **trang web nào đang yêu cầu nó**.

Nếu người dùng nhập mã hợp lệ vào một trang giả đang chuyển tiếp yêu cầu đến dịch vụ thật, kẻ tấn công có thể dùng mã trong thời gian còn hiệu lực. Giới hạn thời gian sử dụng và phát hiện replay giảm nguy cơ, nhưng **không tự tạo được ràng buộc với nguồn gốc website**.

### 8.2. Vì sao FIDO2/WebAuthn có tính chống phishing?

Trong thiết kế FIDO/WebAuthn, trình xác thực tạo bằng chứng mật mã dựa trên challenge và ngữ cảnh dịch vụ đã đăng ký. Trình duyệt và giao thức sử dụng **origin/RP ID** để ràng buộc xác thực với bên nhận hợp lệ. Một trang giả có tên miền khác thông thường không thể lấy chữ ký hợp lệ cho tên miền thật chỉ bằng cách yêu cầu người dùng “nhập mã”.

Điều này là **phishing-resistant authentication**, không phải cam kết rằng thiết bị, trình duyệt, recovery flow hoặc phiên sau đăng nhập không thể bị tấn công.

### 8.3. Push notification có phải MFA không?

Một thông báo đẩy chỉ trở thành bằng chứng sở hữu phù hợp nếu hệ thống thực sự xác minh phản hồi từ **trình xác thực đã đăng ký**. Một pop-up hiển thị thông báo rồi người dùng bấm “OK” trên chính trang web không tự thêm yếu tố nào.

Ngay cả khi là một app xác thực hợp lệ, người dùng có thể bị “dội” thông báo liên tục và chấp thuận nhầm (*MFA fatigue*). Số đối chiếu (*number matching*), thông tin vị trí/thiết bị có thể giúp người dùng phát hiện yêu cầu bất thường, nhưng phải đi cùng hướng dẫn **chỉ duyệt yêu cầu do chính mình vừa khởi tạo**.

## 9. Passkey và tình huống “một thao tác nhưng nhiều yếu tố”

Passkey là một hình thức thông tin xác thực mật mã theo mô hình FIDO/WebAuthn, thường dùng khóa riêng được bảo vệ trong hệ sinh thái thiết bị và khóa công khai đăng ký tại dịch vụ. Khi người dùng đăng nhập, thiết bị tạo bằng chứng mật mã; dịch vụ không cần biết mật khẩu dùng chung hoặc thu nhận bản mẫu sinh trắc từ trình xác thực.

### 9.1. Sinh trắc có được gửi cho máy chủ không?

Trong một triển khai WebAuthn/passkey điển hình, vân tay/khuôn mặt hoặc PIN được dùng **cục bộ** để cho phép trình xác thực sử dụng khóa riêng; máy chủ nhận kết quả giao thức xác thực và các cờ/thông tin liên quan, **không nhận ảnh vân tay hoặc khuôn mặt từ bước xác minh cục bộ**.

Vì vậy, thông báo “đăng nhập bằng Face ID” không có nghĩa dịch vụ đang trực tiếp lưu mẫu khuôn mặt để so sánh. Đây là điểm quan trọng đối với quyền riêng tư và cách đếm yếu tố.

### 9.2. Một passkey có nhất thiết là MFA?

Không thể trả lời chỉ dựa trên từ *passkey*. Cần xem:

- Trình xác thực có yêu cầu **user verification (UV)** hay không?
- UV được thực hiện bằng PIN, sinh trắc hoặc cơ chế được phép nào?
- Khóa được bảo vệ, đồng bộ, khôi phục và chia sẻ ra sao?
- Dịch vụ có kiểm tra cờ/kết quả UV theo chính sách không?
- Tài khoản có cho phép fallback sang một phương thức yếu hơn không?

Nếu trình xác thực chứng minh **quyền kiểm soát khóa** đồng thời **xác minh người dùng** bằng một yếu tố bổ sung, nó có thể hoạt động như **multi-factor cryptographic authenticator**. Nếu chỉ chứng minh quyền kiểm soát khóa và không xác minh người dùng, không được tự kết luận có hai yếu tố.

### 9.3. Passkey đồng bộ và khóa bảo mật vật lý

Một khóa bảo mật vật lý chuyên dụng và một passkey đồng bộ qua hệ sinh thái thiết bị có thể cùng sử dụng WebAuthn, nhưng khác nhau ở:

- Cách lưu và di chuyển khóa.
- Mô hình khôi phục tài khoản khi mất thiết bị.
- Khả năng tách biệt khỏi phần mềm/thiết bị hàng ngày.
- Điều kiện bảo đảm và chính sách quản lý thiết bị của tổ chức.

Không phải mọi passkey có cùng mức assurance. Với tài khoản đặc quyền hoặc hệ thống trọng yếu, cần xác định chính sách về loại trình xác thực, user verification, quản lý khóa và phương thức dự phòng; không chỉ bật một checkbox có chữ “passkey”.

## 10. MFA, xác minh danh tính và phân quyền không phải một

Ba thuật ngữ thường bị trộn:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identity proofing / xác minh danh tính ban đầu** | Người đăng ký là ai, và danh tính được khẳng định có đủ căn cứ? | Xác minh giấy tờ, kiểm tra đối chiếu thông tin khi mở tài khoản |
| **Authentication / xác thực** | Người đang đăng nhập có kiểm soát các bằng chứng đã gắn với tài khoản không? | MFA bằng mật khẩu và khóa bảo mật |
| **Authorization / phân quyền** | Tài khoản đã xác thực được phép làm gì? | Được xem hồ sơ nhưng không được quản trị hệ thống |

MFA không tự chứng minh tài khoản được cấp cho **đúng con người ngoài đời** nếu quy trình đăng ký ban đầu bị giả mạo. MFA cũng không quyết định một người đã đăng nhập có quyền xem hồ sơ hoặc thay đổi cấu hình; đó là nhiệm vụ của chính sách phân quyền.

Ngoài ra, người dùng có thể đã hoàn tất MFA nhưng **phiên đăng nhập bị đánh cắp** sau đó. Bảo vệ cookie/token, giới hạn thời gian phiên, phát hiện bất thường và xác thực lại cho thao tác nhạy cảm vẫn rất quan trọng.

## 11. Vòng đời yếu tố xác thực: bật MFA chưa phải kết thúc

Một thiết kế MFA tốt cần xét cả khi đăng ký và khi người dùng không còn dùng được yếu tố.

```mermaid
flowchart LR
    A["Chứng minh quyền đăng ký yếu tố"] --> B["Đăng ký khóa/app/thiết bị"]
    B --> C["Xác nhận thiết bị và ràng buộc với tài khoản"]
    C --> D["Sử dụng khi đăng nhập"]
    D --> E["Theo dõi, cảnh báo thay đổi bất thường"]
    E --> F["Thay thế/thu hồi yếu tố"]
    F --> G["Khôi phục tài khoản theo chính sách"]
    G --> B
```

### 11.1. Đăng ký yếu tố mới

Nếu một kẻ tấn công đã biết mật khẩu có thể **tự thêm thiết bị MFA mới** mà không cần xác minh bước quan trọng nào khác, hệ thống có thể bị chiếm tài khoản từ chính bước thiết lập.

Khi đăng ký hoặc đổi yếu tố, cần xem:

- Người yêu cầu đã có phiên đủ mức tin cậy chưa?
- Có cần xác thực lại bằng yếu tố hiện có không?
- Có thông báo đến kênh độc lập khi thêm/xóa thiết bị không?
- Có chính sách chờ hoặc phê duyệt bổ sung cho thay đổi nhạy cảm không?
- Mọi thay đổi có được ghi audit và có cơ chế thu hồi không?

### 11.2. Mất điện thoại, đổi số hoặc hỏng khóa

Nếu chỉ có một phương thức duy nhất, người dùng có thể bị khóa khỏi tài khoản khi mất thiết bị. Cách chuẩn bị thường gồm:

1. Đăng ký phương thức dự phòng đủ mạnh nếu dịch vụ cho phép, ví dụ khóa bảo mật thứ hai.
2. Lưu mã khôi phục ở nơi an toàn, tách khỏi thiết bị thường dùng.
3. Có quy trình xác minh lại khi thay thiết bị hoặc số điện thoại.
4. Thu hồi yếu tố cũ đã mất, không chỉ thêm yếu tố mới.
5. Gửi cảnh báo khi yếu tố được thêm, đổi hoặc xóa.

**Mã khôi phục không phải “bằng chứng MFA mạnh” chỉ vì nó là một chuỗi dài.** Nó thường là cơ chế dự phòng có quyền đi vòng qua luồng MFA thông thường, nên phải được bảo vệ tương xứng với khả năng cấp lại quyền truy cập.

### 11.3. Khôi phục yếu nhất có thể vô hiệu hóa MFA mạnh

Giả sử đăng nhập thường dùng khóa FIDO2 chống phishing. Nhưng để “quên khóa”, người dùng chỉ cần gọi tổng đài, đọc tên và ngày sinh, rồi được cấp quyền đăng nhập. Kẻ tấn công có thể bỏ qua cơ chế FIDO2 bằng **social engineering qua kênh hỗ trợ**.

Vì vậy phải đánh giá **mức bảo đảm của kênh recovery so với kênh đăng nhập chính**, bao gồm việc chống mạo danh, ghi nhận yêu cầu, thời gian chờ, thông báo và kiểm soát nhân viên hỗ trợ.

## 12. Xác thực thích ứng và step-up MFA

Không phải hệ thống nào cũng hiện yêu cầu MFA ở mọi phiên theo cùng một cách. Một số dịch vụ sử dụng tín hiệu rủi ro:

- Thiết bị đăng nhập mới hoặc chưa được tin cậy.
- Thay đổi địa điểm, mạng hoặc hành vi bất thường.
- Quyền truy cập nhạy cảm, ví dụ thay mật khẩu hoặc chuyển tiền.
- Đăng nhập sau thời gian dài hoặc phiên có độ tin cậy thấp.

Khi rủi ro tăng, hệ thống có thể yêu cầu **xác thực lại hoặc nâng mức bảo đảm (step-up)**. Tuy nhiên:

**Rủi ro được đánh giá thấp không đồng nghĩa hệ thống đã chứng minh thêm một yếu tố.** Nếu hệ thống bỏ qua challenge thứ hai ở một phiên, cần phân biệt giữa việc **đã có xác thực mạnh được duy trì bằng phiên còn hợp lệ** và việc **một đăng nhập chỉ dùng một yếu tố được phép tiếp tục**.

### Ví dụ luồng step-up

```text
Đăng nhập ban đầu: passkey có user verification
Xem trang thông tin chung: dùng phiên đã được bảo vệ
Đổi khóa khôi phục hoặc chuyển tiền: yêu cầu xác thực lại
Sau khi hoàn tất: ghi nhận thay đổi và gửi thông báo bảo mật
```

Không nhất thiết phải yêu cầu lại mật khẩu hoặc OTP ở mọi lần chuyển trang. Chính sách phải cân bằng mức rủi ro, tính khả dụng, khả năng tiếp cận và nguy cơ làm người dùng quen bấm xác nhận một cách máy móc.

## 13. So sánh theo khả năng chống tấn công

Số yếu tố là một trục; **khả năng chống loại tấn công cụ thể** là một trục khác.

| Mối đe dọa | Mật khẩu đơn thuần | Mật khẩu + TOTP/SMS | WebAuthn/FIDO2 có cấu hình đúng |
| --- | --- | --- | --- |
| Mật khẩu bị lộ | Có thể đủ để đăng nhập | Thường cần thêm yếu tố | Không dùng chung bí mật mật khẩu để xác thực kiểu này |
| Phishing mã theo thời gian thực | Mật khẩu có thể bị lấy | Mã OTP có thể bị chuyển tiếp | Ràng buộc origin/RP ID giúp chống phishing |
| SIM swap | Không phụ thuộc SMS | SMS OTP dễ bị ảnh hưởng; TOTP không trực tiếp phụ thuộc SIM | Không phụ thuộc SMS trong xác thực chính |
| Tấn công bấm đồng ý push | Không áp dụng | Liên quan đến push MFA, không phải TOTP/SMS thuần túy | Không phải giao thức chấp thuận push đơn giản |
| Thiết bị đầu cuối bị xâm phạm | Có rủi ro | Vẫn có rủi ro, nhất là khi cả hai yếu tố ở cùng thiết bị | Vẫn có thể bị tác động qua thiết bị hoặc phiên |
| Chiếm cookie/session sau đăng nhập | Có rủi ro | Vẫn có rủi ro | Vẫn có rủi ro |
| Quy trình recovery yếu | Có rủi ro | Có thể đi vòng qua MFA | Vẫn có thể đi vòng qua xác thực mạnh |

Đọc bảng theo nghĩa **xu hướng và cơ chế phòng vệ**, không phải tỉ lệ thành công tuyệt đối. Một hệ thống WebAuthn thiếu kiểm tra thích hợp, bị cấu hình sai fallback hoặc bị chiếm hệ thống danh tính vẫn có thể gặp sự cố.

### Ví dụ về “MFA nhưng không chống phishing”

Người dùng nhập mật khẩu và TOTP vào một website giả có giao diện rất giống website thật. Website giả chuyển tiếp hai giá trị ngay lập tức tới website thật. Nếu dịch vụ chấp nhận chúng, kẻ tấn công có thể hoàn tất một phiên đăng nhập.

**Bài học:** điều quan trọng không chỉ là *có yếu tố thứ hai*, mà còn là *yếu tố đó có được gắn với đúng dịch vụ và đúng giao dịch không*.

## 14. Cách đánh giá một sản phẩm ghi “có hỗ trợ MFA”

Không nên chỉ hỏi “có MFA không?”. Hãy dùng quy trình:

**Bước 1 — Liệt kê phương thức đăng nhập.** Ghi rõ mật khẩu, mã email, SMS, TOTP, push, khóa bảo mật, passkey, xác thực thiết bị, backup codes.

**Bước 2 — Xác định bằng chứng đằng sau từng phương thức.** Yếu tố thuộc kiến thức, sở hữu hay sinh trắc? Hay chỉ là tín hiệu rủi ro, CAPTCHA, kênh recovery?

**Bước 3 — Kiểm tra độc lập.** Người biết mật khẩu có thể lấy luôn mã email không? TOTP secret có thể bị đồng bộ/sao chép bởi cùng tài khoản đã bị chiếm không? Ai được thêm trình xác thực mới?

**Bước 4 — Kiểm tra chống phishing.** Người dùng có thể bị lừa nhập mã trên trang giả rồi bị chuyển tiếp không? Hệ thống hỗ trợ WebAuthn/FIDO2 ràng buộc origin không?

**Bước 5 — Kiểm tra lifecycle.** Đăng ký, mất thiết bị, backup, thay số, chuyển thiết bị, khôi phục và thu hồi yếu tố được bảo vệ thế nào?

**Bước 6 — Kiểm tra phạm vi áp dụng.** MFA có bắt buộc với người quản trị, người dùng từ xa, API nhạy cảm và thao tác đổi cài đặt bảo mật không? Có đường đăng nhập cũ chỉ dùng mật khẩu không?

**Bước 7 — Kiểm tra phiên sau đăng nhập.** Cookie/token, thời gian sống, thu hồi phiên và step-up cho hành động quan trọng có phù hợp không?

**Bước 8 — Thử với các kịch bản thực tế.** Dùng tài khoản thử được phép, không thử trên tài khoản của người khác; xác minh đăng nhập, từ chối challenge, thay thiết bị và hành vi recovery ở môi trường test.

### Câu hỏi kiểm toán mẫu

| Câu hỏi | Kết quả mong muốn |
| --- | --- |
| “Hai bước” đó thuộc những loại yếu tố nào? | Có giải thích từ bằng chứng, không chỉ số màn hình |
| OTP/email có bị phụ thuộc vào cùng mật khẩu bị lộ không? | Đã đánh giá và giảm rủi ro chung |
| Có lựa chọn chống phishing không? | Có FIDO/WebAuthn hoặc chính sách tương ứng nếu yêu cầu rủi ro cao |
| Người dùng có thể bỏ MFA mà không xác thực lại không? | Không có bypass tùy tiện |
| Ai được cấp lại yếu tố khi mất thiết bị? | Quy trình recovery có kiểm soát và audit |
| Có bypass account cũ/API/IMAP/đường đăng nhập phụ không? | Các đường truy cập trong phạm vi được bao phủ bởi chính sách |
| Có thể chấp thuận push do người khác khởi tạo không? | Có cảnh báo, số đối chiếu/ngữ cảnh khi áp dụng |
| Quản trị viên và người dùng rủi ro cao có chính sách riêng không? | Yêu cầu phù hợp rủi ro |

## 15. Chọn phương thức trong một số bối cảnh phổ biến

### 15.1. Tài khoản email cá nhân

Email thường là kênh khôi phục của nhiều tài khoản khác. Vì vậy mất quyền truy cập email có thể dẫn đến chiếm các tài khoản liên quan. Nên ưu tiên một trình xác thực chống phishing khi dịch vụ hỗ trợ, đăng ký phương thức dự phòng an toàn và kiểm tra recovery settings.

TOTP thường là cải thiện đáng kể so với chỉ mật khẩu. Nếu chỉ có SMS thì dùng SMS MFA vẫn có thể tốt hơn không thêm bảo vệ, nhưng cần hiểu nguy cơ SIM swap và không chia sẻ mã với bất kỳ ai.

### 15.2. Tài khoản quản trị hệ thống

Rủi ro cao vì một lần chiếm tài khoản có thể ảnh hưởng nhiều người hoặc dịch vụ. Chính sách thường cần:

- Trình xác thực chống phishing phù hợp, ví dụ khóa bảo mật hoặc WebAuthn.
- Bảo vệ bước đăng ký, thay đổi và recovery.
- Phân tách tài khoản quản trị với hoạt động thường ngày khi cần.
- Xác thực lại cho hành động nhạy cảm.
- Nhật ký truy cập, phát hiện bất thường và thu hồi phiên.

**Chỉ bật SMS OTP không đủ để kết luận một tài khoản đặc quyền đã được bảo vệ phù hợp**. Quyết định phải xuất phát từ mô hình rủi ro và yêu cầu bảo đảm của tổ chức.

### 15.3. Người dùng có hạn chế về thiết bị hoặc khả năng tiếp cận

Không thể yêu cầu mọi người phải có smartphone mới nhất, nhận được SMS mọi nơi hoặc dùng được vân tay. Khi triển khai, phải có phương án phù hợp và an toàn cho người không thể sử dụng một loại trình xác thực, ví dụ khóa bảo mật, PIN trên thiết bị thích hợp hoặc quy trình hỗ trợ đã được bảo vệ.

Yêu cầu bảo mật cao và **khả năng tiếp cận** không loại trừ nhau; thiết kế recovery và lựa chọn phương thức là một phần của chất lượng MFA.

## 16. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “Nhập hai mật khẩu là 2FA” | Cả hai đều là kiến thức | Cần hai loại yếu tố |
| “Có hai màn hình là MFA” | Số màn hình không cho biết loại bằng chứng | Xem bằng chứng thực sự được xác minh |
| “2FA khác MFA” | 2FA là trường hợp cụ thể của MFA | 2FA ⊂ MFA |
| “Xác minh hai bước luôn là hai yếu tố” | Hai bước có thể cùng loại | 2SV không tự chứng minh 2FA |
| “OTP nào cũng là yếu tố sở hữu” | Kênh phát mã và cơ chế kiểm soát khác nhau | Phân tích nguồn và tính độc lập của mã |
| “Mã email luôn là 2FA” | Hộp thư có thể phụ thuộc cùng mật khẩu/phiên | Gọi 2SV khi chưa xác minh yếu tố độc lập |
| “SMS 2FA chống phishing” | Mã có thể bị lừa cung cấp/chuyển tiếp | Ưu tiên cơ chế ràng buộc origin cho yêu cầu cao |
| “Vân tay trên điện thoại luôn là yếu tố thứ hai của website” | Có thể chỉ mở khóa ứng dụng lưu mật khẩu | Xem giao thức mà dịch vụ xác minh |
| “Passkey có một thao tác nên chỉ là một yếu tố” | Trình xác thực có thể kết hợp possession + user verification | Đánh giá WebAuthn UV và thiết kế |
| “Passkey nào cũng là MFA” | Có trường hợp không yêu cầu user verification | Không kết luận từ tên phương thức |
| “Có ba yếu tố thì chắc chắn an toàn hơn” | Chất lượng yếu tố và phishing resistance khác nhau | Đánh giá mô hình đe dọa |
| “Đã có MFA thì không bị chiếm phiên” | Session token có thể bị đánh cắp sau đăng nhập | Bảo vệ phiên và phát hiện bất thường |
| “Mất điện thoại thì chỉ cần tắt MFA” | Quy trình tắt có thể là cửa hậu | Recovery có xác minh và audit |
| “MFA là xác minh giấy tờ tùy thân” | Authentication khác identity proofing | Tách bước chứng minh danh tính ban đầu và đăng nhập |
| “MFA quyết định quyền của tài khoản” | Authentication khác authorization | Phân quyền riêng sau xác thực |

## 17. Bài tập phân loại

### Bài tập 1 — Mật khẩu và PIN

Một hệ thống yêu cầu mật khẩu sau đó hỏi PIN bí mật do người dùng tự đặt. Đây là 2SV hay 2FA?

**Đáp án gợi ý:** Có hai bước nhưng cả hai đều là **kiến thức**; theo định nghĩa phân loại yếu tố, đây là 2SV, **không phải 2FA**.

### Bài tập 2 — Mật khẩu và TOTP

Người dùng đăng nhập bằng mật khẩu và mã TOTP từ ứng dụng xác thực đã đăng ký.

**Đáp án gợi ý:** Thông thường đây là **2FA và MFA**, đồng thời có thể được mô tả là 2SV. Phải bảo vệ secret TOTP; mã không có khả năng chống phishing tương đương WebAuthn.

### Bài tập 3 — Mật khẩu rồi CAPTCHA

Một website chỉ hiện CAPTCHA sau khi người dùng nhập đúng mật khẩu.

**Đáp án gợi ý:** Không tự hình thành MFA. CAPTCHA đánh giá sự tương tác, không bổ sung bằng chứng xác thực danh tính thuộc loại khác.

### Bài tập 4 — Email OTP

Người dùng nhập mật khẩu tài khoản A, sau đó mã gửi qua email B. Người dùng dùng **cùng mật khẩu** cho A và B.

**Đáp án gợi ý:** Đây là xác minh hai bước, nhưng hai luồng có rủi ro phụ thuộc chung; **không nên khẳng định có hai yếu tố độc lập** nếu chỉ dựa vào mã email. Nên bảo vệ riêng hộp thư và chọn cơ chế MFA rõ yếu tố hơn.

### Bài tập 5 — SMS OTP

Tài khoản yêu cầu mật khẩu và mã SMS. Kẻ tấn công chiếm được số điện thoại bằng SIM swap.

**Đáp án gợi ý:** Cơ chế này thường được phân loại là 2FA, nhưng **yếu tố sở hữu có thể bị chiếm qua kênh viễn thông**. Cần đánh giá lại phương thức, ưu tiên FIDO/passkey phù hợp cho tài khoản nhạy cảm.

### Bài tập 6 — Passkey với PIN cục bộ

Người dùng đăng nhập bằng passkey và phải nhập PIN để trình xác thực sử dụng khóa riêng. Có cần hai màn hình từ máy chủ mới được gọi MFA?

**Đáp án gợi ý:** Không. Một trình xác thực mật mã nhiều yếu tố có thể kết hợp **quyền kiểm soát khóa + xác minh người dùng cục bộ** trong một luồng. Phải xác minh yêu cầu và kết quả user verification theo thiết kế hệ thống.

### Bài tập 7 — Trình quản lý mật khẩu mở bằng vân tay

Người dùng dùng vân tay để mở ứng dụng quản lý mật khẩu; ứng dụng tự điền một mật khẩu vào website không yêu cầu thêm yếu tố.

**Đáp án gợi ý:** Website có thể chỉ nhận **mật khẩu**. Vân tay bảo vệ kho mật khẩu cục bộ nhưng không tự chứng minh website đã xác minh hai loại yếu tố.

### Bài tập 8 — Push fatigue

Người dùng liên tục nhận yêu cầu xác thực không do mình khởi tạo và cuối cùng bấm “Approve”.

**Đáp án gợi ý:** Đây là rủi ro **MFA fatigue**. Không nên chấp nhận yêu cầu bất ngờ; hệ thống nên dùng cơ chế xác nhận gắn với yêu cầu thực như number matching, thông tin ngữ cảnh và giới hạn/lưu log phù hợp.

### Bài tập 9 — Hai ứng dụng tạo OTP

Dịch vụ yêu cầu mã từ hai ứng dụng tạo OTP khác nhau nhưng không yêu cầu mật khẩu hoặc PIN.

**Đáp án gợi ý:** Có hai bằng chứng, nhưng cả hai có thể thuộc cùng **loại sở hữu**. Chưa thể gọi là 2FA chỉ vì có hai ứng dụng; phải kiểm tra cơ chế thực sự.

### Bài tập 10 — Recovery yếu

Một tài khoản quản trị dùng khóa FIDO2, nhưng bộ phận hỗ trợ có thể gỡ khóa chỉ khi người gọi cung cấp họ tên và ngày sinh.

**Đáp án gợi ý:** Luồng đăng nhập chính có thể mạnh nhưng **đường recovery làm giảm bảo đảm tổng thể**. Cần quy trình khôi phục chống mạo danh, có phê duyệt, cảnh báo và audit.

### Bài tập 11 — Phân quyền

Một nhân viên hoàn thành MFA thành công nhưng không được phép xem dữ liệu lương của đồng nghiệp. Có lỗi MFA không?

**Đáp án gợi ý:** Không. MFA xác minh người đang đăng nhập; **authorization** quyết định tài nguyên và thao tác được phép.

### Bài tập 12 — Xác thực đã xong nhưng bị chiếm phiên

Người dùng hoàn tất MFA, sau đó một mã độc đánh cắp cookie phiên đăng nhập.

**Đáp án gợi ý:** MFA vẫn có thể đã hoạt động đúng lúc đăng nhập, nhưng **bảo vệ phiên** bị thất bại. Cần các biện pháp về session/token, thiết bị, thu hồi và phát hiện bất thường; không kết luận MFA ngăn mọi kiểu chiếm tài khoản.

## 18. Checklist tự kiểm tra kiến thức

Bạn đã phân biệt được ba thuật ngữ nếu có thể trả lời:

| Câu hỏi tự kiểm | Câu trả lời cần nắm |
| --- | --- |
| 2FA có phải MFA không? | Có, 2FA là trường hợp MFA dùng hai loại yếu tố |
| 2SV có phải lúc nào cũng là MFA không? | Không; hai bước có thể cùng loại yếu tố |
| Đếm số màn hình có xác định số yếu tố không? | Không; phải xét bằng chứng thực sự |
| Mật khẩu và PIN là mấy loại yếu tố? | Một loại: kiến thức |
| Mật khẩu và TOTP thường là gì? | 2FA: kiến thức + quyền kiểm soát trình xác thực |
| OTP qua email có chắc là 2FA không? | Không; phải đánh giá tính độc lập của kênh email |
| CAPTCHA có phải yếu tố MFA không? | Không tự động |
| SMS OTP có chống phishing mạnh như FIDO không? | Không |
| Passkey có thể cung cấp MFA trong một thao tác không? | Có thể, nếu kết hợp bằng chứng mật mã và user verification phù hợp |
| Có MFA rồi có còn cần bảo vệ session không? | Có; session theft vẫn có thể xảy ra |
| Mất thiết bị có thể làm vô hiệu hóa chính sách MFA không? | Có, nếu recovery yếu hoặc không kiểm soát |
| Được xác thực có nghĩa được phân quyền mọi thứ không? | Không |

## 19. Ghi nhớ

1. **MFA là xác thực bằng ít nhất hai loại yếu tố khác nhau**; **2FA là một trường hợp của MFA**.
2. **Xác minh hai bước mô tả trình tự**, không tự xác nhận có hai loại yếu tố. Hai mật khẩu hoặc mật khẩu cộng câu hỏi bí mật không trở thành 2FA.
3. **OTP là cách trình bày bằng chứng**, không phải nhãn yếu tố. TOTP, SMS và email có nguồn, độ độc lập và rủi ro khác nhau.
4. **MFA không đồng nghĩa chống phishing.** Mã OTP có thể bị chuyển tiếp; WebAuthn/FIDO2 có cơ chế ràng buộc với dịch vụ hợp lệ khi triển khai đúng.
5. **Một passkey có user verification có thể cung cấp xác thực đa yếu tố trong một thao tác**. Không thể suy ra số yếu tố từ số màn hình hoặc từ chữ “passkey”.
6. **Yếu tố phải được đăng ký và khôi phục an toàn**. Cửa hậu qua hỗ trợ khách hàng, email, backup code hoặc đổi thiết bị có thể làm suy yếu cơ chế mạnh.
7. **Xác thực khác chứng minh danh tính ban đầu và phân quyền.** MFA không tự giải quyết cả ba.
8. **Đánh giá bảo mật dựa trên mô hình tấn công và toàn bộ vòng đời tài khoản**, không dựa duy nhất trên nhãn “MFA”, “2FA” hay “2SV”.

### Tài liệu tham khảo và học sâu

- [NIST Digital Identity Guidelines, SP 800-63](https://pages.nist.gov/800-63-4/) — các khái niệm yếu tố xác thực, trình xác thực, mức bảo đảm và khôi phục.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa) — hướng dẫn tổng quan, lựa chọn phương thức và phòng vệ trước chiếm tài khoản.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/) — tổng quan passkey và xác thực mật mã chống phishing.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/) — mô hình trình xác thực, RP ID/origin và user verification.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — triển khai MFA, recovery, threat model và các lỗi thiết kế phổ biến.

Các thuật ngữ triển khai và yêu cầu mức bảo đảm cụ thể có thể thay đổi giữa các phiên bản tiêu chuẩn hoặc nhà cung cấp. Khi ra quyết định tuân thủ, cần đối chiếu với phiên bản chính sách đang có hiệu lực của tổ chức thay vì suy ra từ một nhãn trên giao diện.
