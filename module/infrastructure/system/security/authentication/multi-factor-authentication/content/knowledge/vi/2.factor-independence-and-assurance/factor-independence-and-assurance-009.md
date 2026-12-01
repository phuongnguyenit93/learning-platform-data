# Mức bảo đảm xác thực AAL và cách đối chiếu yêu cầu bảo mật

> **Chương:** Tính độc lập và mức bảo đảm xác thực  
> **Phạm vi:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các loại yếu tố và mức bảo đảm của quá trình xác thực. Nội dung thuộc **an toàn thông tin nói chung**, không gắn với bất kỳ ngôn ngữ lập trình, nền tảng hay nhà cung cấp nào.

## 1. Vấn đề: “Đã bật MFA” chưa đủ để đánh giá độ tin cậy

Một tổ chức có ba tình huống:

- Khách hàng xem các tùy chọn hiển thị không nhạy cảm trong tài khoản.
- Nhân viên xem hồ sơ có thông tin cá nhân và thay đổi thông tin liên hệ.
- Quản trị viên có quyền cấp lại tài khoản, đổi chính sách và truy cập dữ liệu nhạy cảm của nhiều người.

Cả ba ứng dụng đều có thể hiện thông báo “MFA enabled”, nhưng **hậu quả khi kẻ tấn công đăng nhập sai người** khác nhau rõ rệt. Hơn nữa, “MFA” có thể là mật khẩu kết hợp SMS OTP, mật khẩu kết hợp TOTP, passkey trên thiết bị cá nhân có xác minh người dùng, hay khóa bảo mật phần cứng với khóa bí mật không thể xuất. Các phương pháp ấy không có cùng sức kháng phishing, tấn công phát lại, chiếm số điện thoại hoặc đánh cắp khóa.

Vì thế cần một cách hỏi chính xác hơn:

> **Quá trình xác thực đã thực hiện có mức bảo đảm nào, có đáp ứng rủi ro của hành động đang được yêu cầu không, và có đường vòng nào làm suy giảm mức bảo đảm ấy không?**

NIST gọi mức này là **Authenticator Assurance Level (AAL)**. Bài học dùng bộ tiêu chuẩn **NIST SP 800-63B-4, bản cuối tháng 7/2025**, kết hợp phương pháp quản trị rủi ro trong NIST SP 800-63-4. Đây là khung tham chiếu kỹ thuật phổ biến; phạm vi yêu cầu bắt buộc của NIST phụ thuộc tổ chức và chế độ áp dụng. Một doanh nghiệp ngoài phạm vi liên bang Hoa Kỳ có thể sử dụng nó làm chuẩn thiết kế nhưng không nên mặc định mọi điều khoản `SHALL` là nghĩa vụ pháp lý của mình.

### Mục tiêu học tập

Sau bài học, bạn sẽ:

1. Giải thích AAL đánh giá **chất lượng quá trình xác thực**, không phải danh tiếng của phương thức hay số bước xuất hiện trên giao diện.
2. Phân biệt AAL1, AAL2 và AAL3 theo yêu cầu về yếu tố, mật mã, chống phishing, chống phát lại và đặc tính khóa.
3. Xác định **hai yếu tố thực sự độc lập** thay vì chỉ đếm hai ô nhập liệu.
4. Đánh giá TOTP, SMS, thông báo đẩy, passkey đồng bộ và khóa bảo mật phần cứng trong bối cảnh thực tế.
5. Phân biệt AAL với IAL (bảo đảm kiểm chứng danh tính) và FAL (bảo đảm liên kết/federation).
6. Đối chiếu AAL với mức độ thiệt hại khi bị chiếm tài khoản, phân quyền và loại giao dịch.
7. Xây dựng tiêu chí chấp nhận, phương thức dự phòng, quy trình khôi phục và kiểm thử để không hạ cấp xác thực.
8. Trình bày kết luận đánh giá theo bằng chứng thay vì chỉ gắn nhãn “đã bật MFA”.

## 2. Những khái niệm phải tách biệt trước khi chọn AAL

### 2.1. Xác thực, danh tính và phân quyền là ba câu hỏi khác nhau

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Identity proofing (IAL)** | Ban đầu đã có độ tin cậy nào rằng người đăng ký tương ứng với danh tính được tuyên bố? | Đối chiếu giấy tờ và hồ sơ khi mở tài khoản |
| **Authentication (AAL)** | Trong **lần truy cập này**, người yêu cầu có chứng minh được quyền kiểm soát authenticator đã liên kết với tài khoản ở mức tin cậy cần thiết? | Password + TOTP hoặc passkey có user verification |
| **Federation (FAL)** | Bên sử dụng dịch vụ có thể tin thông tin xác thực được chuyển từ nhà cung cấp danh tính qua liên kết hay không? | Ứng dụng nhận assertion bảo vệ mật mã từ IdP |
| **Authorization** | Tài khoản đã xác thực được phép làm gì? | Người dùng chỉ được xem dữ liệu của mình, quản trị viên được duyệt thao tác |

Một người có thể **xác thực AAL3** nhưng vẫn không có quyền duyệt giao dịch vì chính sách phân quyền từ chối. Ngược lại, một tài khoản được cấp quyền quản trị cao nhưng chỉ đăng nhập bằng mật khẩu sẽ không vì quyền cao mà tự có AAL cao.

**AAL không thay thế IAL hay FAL.** Đăng nhập rất mạnh không chứng minh danh tính pháp lý lúc đăng ký là đúng; assertion liên kết an toàn cũng không tự tạo ra yếu tố xác thực thứ hai.

### 2.2. Mức bảo đảm gắn với giao dịch xác thực, không gắn cố định với nhãn tài khoản

Tài khoản có thể đăng ký một khóa phần cứng đủ điều kiện cho AAL3, nhưng **phiên vừa tạo** có thể chỉ dùng mật khẩu. Khi đó không thể tự gán phiên là AAL3 vì tài khoản “có hỗ trợ khóa mạnh”.

Khi đánh giá, hãy tách:

- **Khả năng đã đăng ký:** tài khoản có những authenticator nào?
- **Phương thức thực tế được sử dụng:** verifier đã xác minh những bằng chứng nào trong lần đăng nhập?
- **Điều kiện kỹ thuật:** khóa có bảo vệ như yêu cầu, giao thức có chống phishing, có chống replay và có authentication intent không?
- **Trạng thái phiên:** xác thực diễn ra khi nào, có cần xác thực lại hay nâng mức cho hành động mới không?
- **Đường dự phòng:** có con đường khác yếu hơn cho phép truy cập cùng tài nguyên không?

Đó là lý do kiểm thử phải xem **sự kiện/phiên xác thực** chứ không chỉ kiểm tra “MFA = ON” trong hồ sơ.

### 2.3. Từ vựng

- **Claimant:** bên đang tuyên bố mình là chủ tài khoản.
- **Authenticator:** phương tiện/bí mật được dùng để chứng minh kiểm soát tài khoản, ví dụ mật khẩu, phần mềm tạo OTP hoặc khóa bảo mật.
- **Verifier:** thành phần xác minh bằng chứng xác thực.
- **Relying Party (RP):** dịch vụ dựa vào kết quả xác thực để quyết định truy cập.
- **Credential Service Provider (CSP):** đơn vị quản lý tài khoản/đăng ký authenticator theo mô hình NIST.
- **Authentication intent:** bằng chứng cho thấy người dùng thực sự chủ động tham gia xác thực, không chỉ bị kích hoạt ngầm.
- **Phishing resistance:** giao thức ngăn kẻ giả mạo verifier lấy được bí mật hoặc đầu ra dùng hợp lệ để đăng nhập, không dựa hoàn toàn vào người dùng nhận biết trang giả.

## 3. Tính độc lập của yếu tố: điều kiện nền tảng để nói về AAL2

Ba nhóm yếu tố thường gặp:

| Nhóm | Nghĩa | Ví dụ |
|---|---|---|
| **Something you know** | Điều người dùng biết | Mật khẩu, PIN độc lập theo mục đích xác thực |
| **Something you have** | Điều người dùng sở hữu/kiểm soát | Khóa mật mã, authenticator tạo OTP, thiết bị out-of-band |
| **Something you are** | Đặc tính sinh trắc | Vân tay, khuôn mặt dùng để kích hoạt authenticator phù hợp |

**Đếm hai thao tác không bằng hai yếu tố.** Mật khẩu và câu hỏi bí mật đều là tri thức; hai mã gửi đến cùng một hộp thư có thể phụ thuộc cùng một phiên đăng nhập; hai ứng dụng trên cùng thiết bị có thể cùng bị ảnh hưởng nếu thiết bị đã bị chiếm quyền điều khiển.

### 3.1. Những ví dụ dễ nhầm

| Cấu hình | Hai yếu tố độc lập? | Giải thích |
|---|---|---|
| Mật khẩu + câu hỏi “Tên thú cưng đầu tiên?” | **Không** | Cùng nhóm thông tin người dùng biết; câu hỏi dễ suy đoán |
| Hai mật khẩu khác nhau | **Không** | Vẫn là hai bí mật tri thức |
| Mật khẩu + TOTP từ ứng dụng authenticator được liên kết hợp lệ | **Có thể** | Một yếu tố biết và một yếu tố sở hữu; phải bảo vệ seed và quy trình đăng ký |
| Mật khẩu + SMS OTP | **Có thể** trong cấu hình đáp ứng yêu cầu, nhưng yếu hơn | PSTN là authenticator bị hạn chế, có nguy cơ SIM swap và chuyển số |
| PIN mở thiết bị + mã từ chính ứng dụng đã không yêu cầu kích hoạt riêng | **Không thể kết luận chỉ từ hai màn hình** | Phải xét PIN có thực sự là activation factor của authenticator không |
| Khóa bảo mật + chạm xác nhận | **Chưa đủ để kết luận đa yếu tố** | Chạm giúp chứng minh sự hiện diện/intent, không nhất thiết là yếu tố thứ hai |
| Khóa mật mã + xác minh PIN/sinh trắc để dùng khóa | **Có thể là multi-factor cryptographic authenticator** | Phải xác minh giao thức, user verification và đặc tính khóa |

**Một yếu tố sinh trắc đơn lẻ không được NIST SP 800-63B-4 coi là authenticator tự đứng riêng**. Nó được dùng kết hợp với authenticator vật lý hoặc làm yếu tố kích hoạt của thiết bị mật mã. Điều này khác với việc nhìn thấy một ô “Face ID” trên giao diện.

### 3.2. Độc lập về loại yếu tố vẫn chưa đủ để bảo đảm chống tấn công

Một hệ thống có thể sử dụng hai nhóm yếu tố nhưng vẫn tồn tại **điểm phụ thuộc chung**:

- Password và TOTP seed cùng được lưu trong một password manager bị chiếm.
- Cả password reset và thêm thiết bị MFA mới đều được phê duyệt chỉ bằng email.
- Thiết bị nhận push notification đồng thời là thiết bị đang bị phần mềm độc hại kiểm soát.
- Tổng đài hỗ trợ có thể vô hiệu hóa MFA sau khi chỉ hỏi dữ liệu cá nhân công khai.
- Phiên trình duyệt bị đánh cắp sau khi xác thực mạnh; kẻ tấn công không cần lặp lại hai yếu tố.

Vì thế đánh giá AAL phải kết hợp **yêu cầu giao thức** với **vòng đời thiết bị, liên kết tài khoản, khôi phục, phiên và mô hình đe dọa**.

## 4. AAL1: mức bảo đảm cơ bản

Theo NIST SP 800-63B-4, **AAL1** cung cấp mức tin cậy cơ bản rằng claimant kiểm soát một authenticator đã được liên kết với tài khoản. AAL1 **cho phép xác thực một yếu tố hoặc nhiều yếu tố**. Việc ứng dụng bật MFA là điều được khuyến khích, nhưng không phải điều kiện tối thiểu để đạt AAL1.

Ví dụ khả dĩ ở AAL1:

- Đăng nhập bằng một mật khẩu đáp ứng chính sách liên quan.
- Sử dụng single-factor OTP authenticator theo giao thức phù hợp.
- Sử dụng single-factor cryptographic authenticator.
- Một cấu hình MFA mạnh hơn cũng có thể thỏa yêu cầu tối thiểu AAL1.

Điều kiện thực tế còn gồm **giao thức xác thực an toàn và kênh truyền được bảo vệ**, không chỉ trang đăng nhập có ô password.

**AAL1 không có nghĩa “không cần bảo mật”.** Với mật khẩu, vẫn phải thực hiện bảo vệ chống dò đoán trực tuyến, kiểm tra mật khẩu yếu/bị lộ, lưu trữ bảo vệ và các yêu cầu tương ứng của tiêu chuẩn. AAL1 chỉ nói rằng **không bắt buộc hai nhóm yếu tố khác nhau** như AAL2.

### 4.1. Phù hợp với loại rủi ro nào?

Ví dụ suy luận **minh họa, không phải bảng ánh xạ bắt buộc của NIST**:

- Xem dữ liệu không nhạy cảm, tùy chọn cá nhân ít tác động.
- Tài khoản demo không có quyền truy cập dữ liệu nhạy cảm.
- Tính năng có thiệt hại thấp nếu một người giả mạo được chủ tài khoản.

Nếu tài khoản đó cũng có chức năng xem thông tin cá nhân, rút tiền hoặc thay đổi quyền, phải **đánh giá riêng chức năng nhạy cảm**, không dùng mức rủi ro thấp của màn hình ban đầu để bao phủ cả hệ thống.

## 5. AAL2: hai yếu tố khác nhóm và quy trình xác thực đáng tin cậy

**AAL2** yêu cầu claimant chứng minh quyền sở hữu/kiểm soát **hai yếu tố xác thực khác nhau** thông qua giao thức an toàn. Có hai cách triển khai chính:

1. **Một authenticator đa yếu tố (multi-factor authenticator):** thiết bị mật mã cần PIN hoặc sinh trắc để kích hoạt khóa trong **chính sự kiện xác thực**.
2. **Kết hợp hai authenticator một yếu tố:** ví dụ mật khẩu + single-factor TOTP, hoặc mật khẩu + single-factor cryptographic authenticator, nếu đáp ứng toàn bộ yêu cầu kỹ thuật của tiêu chuẩn.

### 5.1. Những yêu cầu thường bị bỏ sót

Ngoài đếm yếu tố, AAL2 đòi hỏi:

- **Approved cryptography** và kênh được xác thực, bảo vệ.
- **Chống phát lại (replay resistance)** đối với ít nhất một authenticator theo yêu cầu cụ thể.
- **Phải cung cấp ít nhất một lựa chọn chống phishing** cho người dùng theo NIST SP 800-63B-4; nên khuyến khích sử dụng lựa chọn ấy.
- **Authentication intent** được khuyến nghị cho ít nhất một authenticator.
- Quản lý vòng đời authenticator, thử sai, khôi phục và phiên theo các điều khoản liên quan.

**Phân biệt quan trọng:** tiêu chuẩn yêu cầu **phải có sẵn lựa chọn chống phishing tại AAL2**, nhưng không nói mọi lượt AAL2 trong mọi ngữ cảnh đều bắt buộc dùng phương thức chống phishing. Riêng nhân sự, nhà thầu và đối tác truy cập hệ thống thông tin liên bang Hoa Kỳ có yêu cầu chặt hơn phải dùng xác thực chống phishing. Tổ chức khác nên cân nhắc quy định riêng theo rủi ro và nghĩa vụ áp dụng.

### 5.2. Password + TOTP có thể thuộc AAL2 nhưng không chống phishing

Một người dùng nhập password, rồi mã TOTP 6 chữ số từ ứng dụng. Nếu phương thức, seed, verifier, throttling, replay handling, liên kết tài khoản và kênh truyền đều đúng, cấu hình đó **có thể đạt AAL2**.

Tuy nhiên kẻ giả mạo website có thể yêu cầu người dùng nhập ngay mã TOTP và chuyển tiếp nó vào phiên đăng nhập hợp lệ. **Mã OTP nhập tay không có ràng buộc mật mã với website/phiên cụ thể**, nên **không được xem là phishing-resistant**.

Do đó cần phân biệt:

> **Đạt AAL2** không đồng nghĩa **kháng phishing**.

### 5.3. SMS và voice OTP: phương án bị hạn chế, không phải mức cao mặc định

NIST xếp out-of-band qua mạng điện thoại công cộng (**PSTN**, gồm SMS/voice) vào **restricted authenticator**. Khi chấp nhận, tổ chức phải đánh giá và chấp nhận nguy cơ, có lựa chọn thay thế và xem các chỉ báo như SIM swap/chuyển số.

Trong triển khai thỏa các điều khoản liên quan, password + SMS OTP **có thể** đóng vai trò AAL2. Nhưng không nên coi nó ngang với khóa mật mã chống phishing về chất lượng phòng thủ.

**Email OTP không được NIST SP 800-63B-4 chấp nhận làm out-of-band authenticator** cho quá trình đăng nhập theo định nghĩa này. Mã gửi để xác nhận địa chỉ email hoặc phục hồi tài khoản là trường hợp chức năng khác; không nên dùng sự tồn tại của “mã email” để tự tuyên bố đạt AAL2.

## 6. AAL3: chống phishing bắt buộc và khóa riêng không thể xuất

**AAL3** nhắm đến mức bảo đảm rất cao. Ngoài yêu cầu có hai yếu tố, NIST SP 800-63B-4 yêu cầu một **cryptographic authenticator**:

- Sử dụng mật mã khóa công khai.
- Có **private key không thể xuất (non-exportable)**.
- Có cơ chế bảo vệ khóa **trong môi trường phần cứng được cô lập** theo yêu cầu tiêu chuẩn.
- Cung cấp **phishing resistance**, chống replay và authentication intent.
- Được kích hoạt bằng yếu tố thứ hai hoặc phối hợp với password/biometric comparison như các tổ hợp được cho phép.

Có hai kiểu tổ hợp chính:

1. **Multi-factor cryptographic authenticator** đáp ứng đầy đủ các điều kiện nêu trên.
2. **Single-factor cryptographic authenticator** đáp ứng yêu cầu mật mã tương ứng **kết hợp** password hoặc biometric comparison.

Các yêu cầu chi tiết về validation mật mã, khóa và thiết bị phải được đối chiếu với NIST và tiêu chuẩn liên quan; **không gán AAL3 chỉ vì sản phẩm được quảng cáo là “khóa phần cứng”**.

### 6.1. Vì sao khóa không thể xuất quan trọng?

Nếu private key có thể được sao chép sang dịch vụ đồng bộ hoặc thiết bị khác, kẻ chiếm quyền điều khiển cơ chế đồng bộ/khôi phục có thể có đường tiếp cận khóa, làm thay đổi mô hình sở hữu thiết bị.

NIST SP 800-63B-4 cho phép **syncable authenticator** trong những điều kiện nhất định ở **AAL2**, nhưng **không cho phép ở AAL3** vì đồng bộ đòi hỏi khả năng xuất/nhân bản khóa. Một passkey dùng giao thức WebAuthn có thể chống phishing nhưng **không tự đạt AAL3** nếu private key có thể đồng bộ.

### 6.2. Ví dụ ứng viên AAL3

Một khóa mật mã phần cứng với private key không thể xuất, có bảo vệ phần cứng, chỉ ký challenge của đúng RP, yêu cầu người dùng chủ động xác nhận và có PIN/sinh trắc kích hoạt theo giao thức là **ứng viên** để đánh giá AAL3.

Để kết luận chính thức còn cần **bằng chứng** về các thuộc tính khóa, validation, binding, phiên và cấu hình verifier. “Dùng FIDO2” hoặc “có vân tay” **không đủ** nếu không xác định cách thiết bị và verifier thực sự hoạt động.

### 6.3. Điều kiện phiên chặt hơn

Trong NIST SP 800-63B-4, AAL3 có ngưỡng tái xác thực chặt hơn AAL2: **overall timeout không quá 12 giờ** và **inactivity timeout được khuyến nghị không quá 15 phút**. Khi tái xác thực AAL3, tiêu chuẩn yêu cầu cùng mức bảo đảm như xác thực ban đầu.

Đây là chính sách **tái xác thực/phiên**, không đơn thuần là thời gian tồn tại token trên trình duyệt. Ứng dụng phải xem xét hành vi phiên và cách kết quả xác thực được truyền đến RP khi dùng SSO.

## 7. So sánh AAL1, AAL2 và AAL3 trên cùng một bảng

| Tiêu chí | AAL1 | AAL2 | AAL3 |
|---|---|---|---|
| **Mục tiêu** | Tin cậy cơ bản | Tin cậy cao | Tin cậy rất cao |
| **Số nhóm yếu tố tối thiểu** | Có thể chỉ một | Hai nhóm yếu tố khác nhau | Hai nhóm yếu tố khác nhau |
| **Loại phương thức** | Một hoặc nhiều yếu tố đủ điều kiện | MFA authenticator hoặc tổ hợp hai single-factor theo quy định | Mật mã mạnh với non-exportable private key và yếu tố bổ sung |
| **Chống phishing** | Không bắt buộc | Phải có **lựa chọn**; nên dùng | **Bắt buộc** |
| **Chống phát lại** | Không bắt buộc ở mức yêu cầu tổng quan | Bắt buộc | Bắt buộc |
| **Authentication intent** | Không yêu cầu ở mức tổng quan | Khuyến nghị | Bắt buộc |
| **Private key có thể xuất** | Có thể được phép | Có thể được phép, có điều kiện | **Không được phép** |
| **Passkey đồng bộ** | Có thể sử dụng nếu phù hợp | Có thể đạt AAL2 khi các điều kiện đáp ứng | Không đạt AAL3 theo yêu cầu non-exportability |
| **Ví dụ cần đánh giá** | Password riêng | Password + TOTP; passkey có UV | Authenticator phần cứng non-exportable đủ điều kiện |
| **Reauthentication — overall** | Khuyến nghị không quá 30 ngày | Khuyến nghị không quá 24 giờ | **Bắt buộc** không quá 12 giờ |
| **Inactivity timeout** | Không bắt buộc riêng ở AAL1 | Khuyến nghị không quá 1 giờ | Khuyến nghị không quá 15 phút |

**Ghi chú:** bảng tóm tắt, không thay thế điều khoản của NIST. Chỉ nhìn tên phương thức không cho biết đã đáp ứng toàn bộ yêu cầu verifier, authenticator, đăng ký/khôi phục, phiên và mật mã. Với các hệ thống thuộc phạm vi liên bang Hoa Kỳ, còn cần đối chiếu các yêu cầu FIPS 140 và quy định riêng.

## 8. Các phương thức MFA thường gặp: nên và không nên kết luận gì?

| Phương thức | Tính chất bảo mật | Điều không được suy luận tự động |
|---|---|---|
| Password | Tri thức; không chống phishing | “Có password mạnh nên đạt AAL2” |
| Password + câu hỏi bí mật | Hai thử thách cùng loại tri thức | “Hai bước = hai yếu tố” |
| Password + SMS OTP | Có thể hai nhóm yếu tố, PSTN bị hạn chế | “Chống phishing” hoặc “luôn là phương án chuẩn cho dữ liệu nhạy cảm” |
| Password + TOTP | Có thể phù hợp AAL2 khi kiểm soát đầy đủ | “Không thể bị relay qua phishing” |
| Password + push thông thường | Có thể hai nhóm yếu tố, phụ thuộc cách thiết kế OOB | “Chỉ cần bấm Approve là đã chứng minh intent chắc chắn” |
| Push có number matching/chống MFA fatigue | Giảm một số hình thức phê duyệt nhầm | “Tự động đạt phishing resistance chuẩn NIST” |
| Passkey/WebAuthn với user verification hợp lệ | Mật mã khóa công khai, ràng buộc RP, có thể đa yếu tố | “Mọi passkey đều đạt AAL3” |
| Passkey WebAuthn không có user verification | Có thể là single-factor cryptographic authenticator | “Sự hiện diện trên thiết bị đủ thay thế yếu tố thứ hai” |
| Syncable passkey có UV | Có thể đạt AAL2 khi thỏa yêu cầu về sync và xác thực | “Có khóa đồng bộ nhưng vẫn thỏa non-exportability AAL3” |
| Khóa bảo mật phần cứng non-exportable, UV/activation và validation đầy đủ | Ứng viên đạt AAL3 | “Cứ cắm USB security key là AAL3” |

### 8.1. User Presence khác User Verification

Trong WebAuthn/FIDO:

- **User Presence (UP):** có thao tác thể hiện người dùng hiện diện và tham gia, ví dụ chạm khóa.
- **User Verification (UV):** authenticator đã kiểm tra thêm người dùng qua PIN, sinh trắc hoặc cơ chế hợp lệ khác ở thiết bị.

**UP không tự là yếu tố “biết” hoặc “sinh trắc”.** Một lần chạm khóa với UP nhưng không có UV có thể chỉ chứng minh sở hữu authenticator.

Ở phía verifier, cần **kiểm tra đúng cờ và bằng chứng nhận được**, thay vì tin rằng giao diện hiển thị hộp thoại PIN nghĩa là sự kiện đã có hai yếu tố. Với syncable passkeys, NIST Appendix B nêu rõ nếu không có UV, authenticator phải được đối xử như single-factor cryptographic authenticator trong ngữ cảnh áp dụng.

### 8.2. Phishing resistance không đồng nghĩa chống mọi tấn công

WebAuthn/FIDO2 với kiểm tra RP ID/origin và challenge thích hợp giúp ngăn việc dùng bí mật/đầu ra hợp lệ tại verifier giả. Nhưng vẫn cần bảo vệ trước:

- Chiếm quyền session token sau xác thực.
- Cài phần mềm độc hại trên endpoint, điều khiển trình duyệt.
- Social engineering vào kênh khôi phục và hỗ trợ.
- Thay đổi trái phép authenticator đã liên kết.
- Lạm dụng quyền của tài khoản đã được đăng nhập hợp lệ.

Mức AAL cao giảm rủi ro một lớp quan trọng, **không thay thế bảo vệ phiên, endpoint và phân quyền**.

## 9. Đối chiếu AAL với yêu cầu bảo mật: một quy trình theo rủi ro

NIST SP 800-63-4 trình bày quy trình **Digital Identity Risk Management (DIRM)**. Với tổ chức sử dụng NIST làm tham chiếu, có thể vận dụng năm bước:

1. **Mô tả dịch vụ:** người dùng nào, thao tác nào, dữ liệu gì, phụ thuộc hệ thống nào.
2. **Đánh giá tác động ban đầu:** nếu một người giả mạo chiếm tài khoản, thiệt hại đối với người dùng, tổ chức và bên liên quan là gì?
3. **Chọn mức bảo đảm ban đầu:** chọn IAL, AAL, FAL thích hợp theo loại rủi ro và quy định áp dụng.
4. **Điều chỉnh có giải trình:** xem xét rủi ro residual, quyền riêng tư, accessibility, usability và các kiểm soát bù đắp.
5. **Theo dõi và cải tiến:** đánh giá gian lận thực tế, tài khoản bị chiếm, thất bại đăng nhập, sự cố khôi phục và thay đổi đe dọa.

### 9.1. Một ma trận ánh xạ minh họa

Ma trận dưới đây là **ví dụ thiết kế của tổ chức**, **không phải** bảng ấn định AAL cho mọi ứng dụng theo NIST.

| Tài nguyên/hành động | Hậu quả nếu giả mạo | Điểm xuất phát để đánh giá | Kiểm soát bổ sung cần xét |
|---|---|---|---|
| Xem nội dung công khai, không gắn tài khoản | Thấp | Không cần đăng nhập hoặc AAL1 nếu có tài khoản | Chống abuse, quản lý phiên |
| Xem dữ liệu cá nhân và sửa hồ sơ | Trung bình đến cao | AAL2 là ứng viên hợp lý | Bảo vệ riêng tư, thông báo thay đổi |
| Thay đổi thông tin nhận tiền hoặc rút giá trị lớn | Cao | Ít nhất xem xét AAL2 mạnh, step-up chống phishing; có thể AAL3 theo rủi ro | Kiểm soát giao dịch, giới hạn, xác nhận ngoài băng theo chính sách |
| Truy cập dữ liệu nhạy cảm quy mô lớn | Cao đến rất cao | Xem xét AAL3 hoặc chính sách tương đương có giải trình | Phân quyền, giám sát, quản lý thiết bị |
| Thao tác quản trị danh tính và khôi phục MFA | Rất cao | Xem xét AAL3 cho người được giao quyền đặc biệt | Phân tách nhiệm vụ, phê duyệt kép, audit |
| Kiosk dùng chung/thiết bị công cộng | Tùy dữ liệu | Xác định AAL theo tính năng | Kết thúc phiên, bảo vệ quyền riêng tư và khả năng tiếp cận |

**Không có quy tắc chung “tất cả giao dịch ngân hàng đều bắt buộc AAL3”.** Pháp luật chuyên ngành, mô hình đe dọa, đối tượng người dùng và thiết kế tổng thể có thể yêu cầu chính sách khác. Mọi đề xuất phải được chứng minh bằng đánh giá rủi ro và yêu cầu thực tế.

### 9.2. Đánh giá tác động theo chức năng, không lấy giá trị trung bình toàn ứng dụng

Cùng một tài khoản có thể có:

- Chức năng A: đọc thông báo không nhạy cảm.
- Chức năng B: xem hồ sơ riêng tư.
- Chức năng C: chuyển quyền quản trị hoặc thay đổi cơ chế khôi phục.

Nếu lấy rủi ro trung bình của cả ứng dụng, nhóm có thể áp AAL quá thấp cho C. Ngược lại, buộc AAL3 cho mọi thao tác A có thể gây bất tiện, loại trừ người dùng và tăng chi phí mà không có lợi ích tương xứng.

**Thiết kế theo tài nguyên, vai trò, hành động và mức tác động**, đồng thời bảo đảm không tồn tại đường truy cập thay thế bỏ qua kiểm tra.

### 9.3. Flow quyết định cho một lần truy cập

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu tài nguyên/hành động"] --> B["Xác định vai trò + tác động nếu bị giả mạo"]
    B --> C["Tra chính sách AAL mục tiêu"]
    C --> D["Đọc bằng chứng từ lần xác thực thực tế"]
    D --> E{"AAL hiện tại và thời gian xác thực đáp ứng?"}
    E -->|Có| F["Tiếp tục kiểm tra authorization, thiết bị, rủi ro phiên"]
    E -->|Không| G["Yêu cầu step-up bằng phương thức đủ điều kiện"]
    G --> H{"Step-up thành công và không hạ cấp?"}
    H -->|Có| F
    H -->|Không| I["Từ chối hoặc đưa vào luồng khôi phục an toàn"]
    F --> J["Cho phép/không cho phép theo quyền và chính sách giao dịch"]
~~~

Mô hình trên là **logic chính sách**, không phải đoạn mã; có thể thực hiện bằng nhiều nền tảng khác nhau. Điểm quan trọng là kiểm tra **trạng thái thực tế của phiên** và **quyền truy cập**, không chỉ thuộc tính người dùng “đã đăng ký MFA”.

## 10. Nâng mức theo thao tác (step-up) và quản lý phiên

**Step-up authentication** là yêu cầu thêm một lần xác thực đủ mạnh khi người dùng chuyển từ hoạt động rủi ro thấp sang hoạt động rủi ro cao.

Ví dụ:

1. Người dùng đăng nhập xem thông báo bằng AAL1.
2. Khi yêu cầu sửa dữ liệu riêng tư, hệ thống yêu cầu chứng minh hai yếu tố phù hợp AAL2.
3. Khi muốn thay khóa khôi phục của tài khoản quản trị, hệ thống yêu cầu AAL3 theo chính sách được phê duyệt.
4. Nếu người dùng từ chối hoặc thất bại, **hành động rủi ro cao bị từ chối**, không tự động chuyển sang đường yếu hơn.

**Không áp dụng step-up bằng cách yêu cầu nhập lại cùng mật khẩu** rồi coi đó là yếu tố khác. Một lần nhập lại có thể là reauthentication ở mức hiện tại, không làm xuất hiện nhóm yếu tố mới.

### 10.1. Timeout và yêu cầu tái xác thực

Theo NIST SP 800-63B-4:

| Mức | Overall timeout | Inactivity timeout | Ghi chú |
|---|---|---|---|
| AAL1 | **SHOULD** không quá 30 ngày | Có thể áp dụng, không bắt buộc riêng ở mức này | Cần có cơ chế tái xác thực định kỳ |
| AAL2 | **SHOULD** không quá 24 giờ | **SHOULD** không quá 1 giờ | Một số trường hợp reauthentication có thể dùng một yếu tố cùng session secret |
| AAL3 | **SHALL** không quá 12 giờ | **SHOULD** không quá 15 phút | Reauthentication phải giữ cùng yêu cầu AAL3 |

**SHALL** là yêu cầu chuẩn tắc; **SHOULD** là khuyến nghị mạnh trong ngữ cảnh tiêu chuẩn. Khi xây chính sách nội bộ, có thể chọn timeout ngắn hơn tùy rủi ro và khả năng sử dụng.

Một phiên còn sống về mặt cookie/token **không tự chứng minh** lần xác thực mạnh gần nhất còn hiệu lực cho thao tác rủi ro cao. Cần theo dõi thời điểm, phương thức đã dùng và chính sách yêu cầu xác thực lại.

### 10.2. Kết quả xác thực trong SSO/federation

Với SSO, RP thường không trực tiếp nhìn thấy PIN, sinh trắc hoặc private key; nó dựa vào kết quả do IdP cung cấp. Do đó cần xác minh:

- IdP thực thi chính sách AAL nào cho lần xác thực **thực tế**.
- Kết quả được ràng buộc với đúng người dùng và được truyền qua assertion/token bảo vệ phù hợp.
- Bằng chứng thời điểm xác thực còn mới cho hành động được yêu cầu.
- Không có trường hợp RP chấp nhận sự kiện đăng nhập cũ hoặc phương thức yếu hơn.
- Các giá trị như `acr`, `amr` và `auth_time` (khi giao thức/IdP hỗ trợ) được **giải thích theo hợp đồng của IdP**, không tự suy luận từ một chuỗi `mfa`.

**FAL vẫn là một chiều bảo đảm riêng.** IdP có thể xác thực mạnh nhưng RP xử lý assertion sai; hoặc giao thức federation rất an toàn nhưng IdP chỉ chứng minh một yếu tố. Phải kiểm tra cả hai chiều tương ứng.

## 11. Khôi phục và đăng ký authenticator mới: nơi AAL dễ bị hạ cấp

Một thiết kế đăng nhập chính mạnh có thể bị vô hiệu hóa bởi quy trình phụ:

~~~text
Đăng nhập chính:
  khóa phần cứng + PIN + challenge chống phishing

Đường vòng yếu:
  "Quên thiết bị?" → email thường → gỡ MFA → đặt mật khẩu mới

Kết quả:
  Đường vòng có thể quyết định mức bảo vệ tài khoản thực tế.
~~~

Đây là ví dụ **anti-pattern**, không phải quy trình được khuyến nghị.

### 11.1. Những chặng phải kiểm tra trong vòng đời

| Chặng | Rủi ro | Câu hỏi kiểm toán |
|---|---|---|
| **Đăng ký ban đầu** | Kẻ gian thêm authenticator vào tài khoản của nạn nhân | Ai được phép binding, chứng minh quyền kiểm soát thế nào? |
| **Thêm thiết bị mới** | Chuyển tài khoản sang thiết bị do kẻ tấn công kiểm soát | Có yêu cầu xác thực thích hợp trước khi bind mới? |
| **Mất thiết bị** | Hỗ trợ bỏ qua MFA quá dễ | Quy trình recovery theo chuẩn, có xác minh và giám sát? |
| **Đổi số điện thoại** | SIM swap/number porting | Có xem việc đổi số là thay authenticator và đánh giá rủi ro? |
| **Dùng recovery codes** | Mã rò rỉ, dùng lại, lưu không an toàn | Mã được cấp/bảo vệ/giới hạn lần dùng/thu hồi ra sao? |
| **Trợ giúp người dùng** | Social engineering nhân viên support | Có phê duyệt, ghi log và phân quyền chặt chẽ? |
| **Vô hiệu hóa MFA** | Người dùng/kẻ gian bỏ lớp bảo vệ | Có step-up, thông báo và thời gian trì hoãn phù hợp? |

Không thể đánh giá AAL chỉ từ màn hình login. Phải xem **cả quá trình binding authenticator và recovery** theo điều khoản tương ứng của NIST SP 800-63B-4.

### 11.2. Tính khả dụng và sự công bằng cũng là yêu cầu bảo mật

Một thiết kế bắt buộc duy nhất số điện thoại có thể bỏ rơi người dùng không có sóng hoặc không sở hữu điện thoại cá nhân. Một triển khai chỉ hỗ trợ sinh trắc có thể gây khó khăn cho người dùng khuyết tật hay không thể thực hiện thao tác đó.

Các phương án dự phòng **không nên trở thành lối tắt kém an toàn**, nhưng cũng cần đủ lựa chọn phù hợp để người dùng thật không bị buộc tìm đường vòng rủi ro. Đó là lý do NIST DIRM xem xét cả bảo mật, quyền riêng tư, khả năng tiếp cận và tổn hại do cơ chế danh tính gây ra.

## 12. Case study: chọn yêu cầu AAL theo mức độ thiệt hại

### 12.1. Case A — Cổng thông tin cá nhân

**Dữ liệu:** địa chỉ liên hệ, lịch sử giao dịch nội bộ; không có quyền thay đổi vai trò quản trị.

**Rủi ro:** lộ dữ liệu riêng tư và thay thông tin liên hệ dẫn tới chiếm tài khoản.

**Đề xuất bước đầu:** AAL2 cho xem/sửa dữ liệu riêng tư; ưu tiên WebAuthn/passkey có user verification để chống phishing, có phương thức thay thế đáp ứng chính sách.

**Điều kiện chấp nhận:** khi phiên chỉ có password, truy cập phần nhạy cảm phải bị chặn hoặc step-up; quy trình mất thiết bị không cấp lại tài khoản chỉ bằng email thường. Nếu chỉ sử dụng TOTP, cần hiểu rằng đã giảm rủi ro dùng password bị đánh cắp nhưng còn rủi ro phishing relay.

### 12.2. Case B — Công cụ quản trị danh tính nội bộ

**Dữ liệu và quyền:** cấp/reset authenticator của người khác, gỡ yếu tố thứ hai, thay chính sách tài khoản.

**Rủi ro:** một kẻ giả mạo có thể chiếm nhiều tài khoản và tạo tác động dây chuyền.

**Đề xuất bước đầu:** xem xét AAL3 cho vai trò đặc quyền; sử dụng thiết bị mật mã đáp ứng non-exportability, phishing resistance, authentication intent và những yêu cầu chuẩn tắc khác. Bổ sung phân tách nhiệm vụ, phê duyệt kép và nhật ký kiểm toán.

**Điều kiện chấp nhận:** không thể giảm xuống AAL1/AAL2 qua chức năng hỗ trợ hoặc recovery không được kiểm soát; việc cấp quyền mới vẫn phải đi qua authorization và approval.

**Lưu ý:** đây là **kiến nghị theo rủi ro minh họa**, không phải tuyên bố NIST bắt buộc mọi tài khoản quản trị trên thế giới phải AAL3.

### 12.3. Case C — Người dùng đã có passkey đồng bộ

**Cấu hình:** tài khoản đăng nhập bằng passkey có user verification, private key có thể được đồng bộ giữa nhiều thiết bị.

**Kết luận có điều kiện:** có thể đáp ứng AAL2 khi phù hợp NIST Appendix B và các yêu cầu khác. Không được tự coi là AAL3 vì khóa có thể xuất để đồng bộ. Nếu ứng dụng yêu cầu AAL3 cho giao dịch đặc quyền, cần phương án authenticator khác đủ chuẩn hoặc không cho thực hiện hành động.

**Bằng chứng cần:** tình trạng user verification, binding RP, cơ chế bảo vệ sync fabric, chính sách recovery, cờ/thuộc tính WebAuthn liên quan và công bố đặc tính authenticator.

### 12.4. Case D — Khách hàng chỉ có SMS

**Cấu hình:** mật khẩu + SMS OTP, mạng điện thoại không ổn định, người dùng khó tiếp cận security key.

**Đánh giá:** cần cân nhắc hỗ trợ AAL2 với restricted authenticator theo những điều kiện được phép và đánh giá rủi ro đã chấp nhận; không coi nó chống phishing. Phải cung cấp lựa chọn thay thế và xây dựng lộ trình chuyển sang phương thức mạnh, đồng thời bảo đảm khả năng tiếp cận của nhóm người dùng.

**Sai lầm cần tránh:** âm thầm bỏ MFA cho người dùng gặp khó khăn; hoặc tuyên bố mọi phương án SMS đều chắc chắn không thể đáp ứng bất kỳ mức nào trong mọi bối cảnh.

## 13. Cách lập hồ sơ đối chiếu yêu cầu: từ chính sách tới bằng chứng

Một bản đánh giá AAL không chỉ là ô “Compliant: Yes”. Hãy lưu **hợp đồng kiểm soát** có thể kiểm tra:

| Trường hồ sơ | Nội dung cần ghi |
|---|---|
| Tài nguyên/hành động | Ví dụ: sửa thông tin nhận tiền |
| Nhóm người dùng | Khách hàng thường, nhân viên, quản trị viên |
| Hậu quả của giả mạo | Mất dữ liệu, tài sản, uy tín, tác động lan truyền |
| AAL mục tiêu | Mức do đánh giá rủi ro/quy định chọn |
| Authenticator được phép | Các tổ hợp đáp ứng chính sách, có nêu ngoại lệ |
| Bằng chứng xác thực | Loại yếu tố thực dùng, thời điểm, phishing resistance, replay resistance |
| Chính sách step-up/reauth | Thao tác nào yêu cầu xác thực lại và thời hạn |
| Binding và recovery | Ai có thể thêm/gỡ thiết bị, mã recovery và giám sát |
| Federation | IdP, assertion, ý nghĩa claim, contract giữa IdP–RP |
| Biện pháp hỗ trợ | Rate limiting, quản lý session, thiết bị, RBAC, thông báo |
| Ngoại lệ và chủ sở hữu rủi ro | Lý do, thời hạn, biện pháp bù đắp, người phê duyệt |
| Kiểm thử và kết quả | Test pass/fail, nhật ký được phép, ngày review, người chịu trách nhiệm |

### 13.1. Một mẫu policy dạng ngôn ngữ tự nhiên

~~~text
Tài nguyên: Thao tác thay đổi quyền quản trị tài khoản

AAL mục tiêu: AAL3 (được chọn qua đánh giá rủi ro nội bộ)
Authenticator: loại mật mã có private key non-exportable, chống phishing,
               authentication intent và yếu tố bổ sung theo yêu cầu.
Tái xác thực: tuân thủ giới hạn AAL3.
Đường dự phòng: không cho phép dùng email/SMS thường để thay thế.
Khôi phục: quy trình chuyên biệt, có ghi nhận và kiểm soát truy cập.
Điều kiện cho phép: AAL phiên đạt mục tiêu + đủ quyền + giao dịch được duyệt.
Ngoại lệ: phải ghi nhận rủi ro, có chủ sở hữu và ngày hết hiệu lực.
~~~

Đây là mẫu **chính sách thiết kế**, không phải chứng nhận rằng hệ thống nào đã đáp ứng NIST.

## 14. Kiểm thử nghiệm thu: xác minh mức bảo đảm thực tế

### 14.1. Test tích cực

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | Tài nguyên yêu cầu AAL1, phiên có một authenticator hợp lệ | Truy cập được nếu authorization cũng cho phép |
| T02 | Tài nguyên yêu cầu AAL2, login bằng hai yếu tố khác nhóm đủ điều kiện | Truy cập được; ghi nhận mức phiên thực tế |
| T03 | Tài nguyên yêu cầu AAL2, passkey có UV và thỏa chính sách | Không ép nhập thêm mã chỉ để tạo “hai ô”, nếu sự kiện đã đủ điều kiện |
| T04 | Tài nguyên yêu cầu AAL3, thiết bị mật mã non-exportable đủ chuẩn và yếu tố bổ sung | Truy cập được nếu đáp ứng toàn bộ yêu cầu |
| T05 | Phiên AAL1 chọn hành động AAL2 | Step-up thành công mới được thực hiện |
| T06 | Phiên quá hạn theo chính sách | Yêu cầu reauthentication với mức cần thiết |

### 14.2. Test âm tính, đường vòng và thất bại

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| N01 | Hai mật khẩu thay cho hai nhóm yếu tố | Không được công nhận là MFA/AAL2 chỉ vì có hai bước |
| N02 | WebAuthn UP có nhưng UV không có, lại tự nhận multi-factor | Bị đánh giá theo đúng loại authenticator và mục tiêu |
| N03 | Passkey đồng bộ dùng cho chức năng yêu cầu AAL3 | Không chấp nhận như AAL3 |
| N04 | TOTP gửi tới site giả rồi bị relay | Không tuyên bố TOTP chống phishing |
| N05 | Thêm authenticator bằng email yếu khi policy yêu cầu mức cao | Bị chặn hoặc đưa vào quy trình recovery đủ chuẩn |
| N06 | Xác thực thất bại nhưng vẫn còn session cũ được nâng AAL | Không được nâng mức phiên |
| N07 | Phiên AAL2 cũ đã hết hạn nhưng truy cập hành động mới | Yêu cầu reauthentication thích hợp |
| N08 | IdP assertion thiếu/không được xác thực hoặc claim không rõ nghĩa | RP từ chối coi claim là bằng chứng AAL mục tiêu |
| N09 | Đăng nhập AAL3 nhưng tài khoản không có quyền | Authorization vẫn từ chối |
| N10 | Người dùng mất thiết bị, support cố bypass MFA không có thẩm quyền | Quy trình phải chặn, ghi nhận và escalated review |

### 14.3. Đo và giám sát khi vận hành

Nên theo dõi các chỉ số theo quyền riêng tư và chính sách lưu dữ liệu:

- Tỷ lệ phiên thực sự đạt mức AAL yêu cầu theo nhóm hành động.
- Tỷ lệ sử dụng phương thức chống phishing, không chỉ tỷ lệ “MFA enabled”.
- Tỷ lệ khôi phục/đổi authenticator và trường hợp recovery bị từ chối.
- Tỷ lệ thất bại xác thực, lockout không mong muốn và tác động accessibility.
- Số vụ nghi vấn chiếm tài khoản hoặc MFA fatigue.
- Số trường hợp RP/IdP bất đồng về mức xác thực đã thực hiện.
- Số ngoại lệ chính sách, thời hạn và tình trạng xử lý.

**Giám sát rủi ro không phải yếu tố xác thực thứ ba.** Tín hiệu vị trí, thiết bị hoặc IP có thể kích hoạt step-up, nhưng bản thân chúng không làm thay đổi AAL theo định nghĩa NIST.

## 15. Lỗi nhận thức thường gặp

| Nhận định sai | Sửa lại cho đúng |
|---|---|
| “Có hai lần nhập là MFA.” | Cần hai **nhóm yếu tố khác nhau** hoặc multi-factor authenticator đủ điều kiện |
| “MFA bật nên tự là AAL2.” | Phải xác minh quá trình thực tế và yêu cầu kỹ thuật verifier/authenticator |
| “TOTP là chống phishing.” | OTP nhập tay có thể bị relay qua trang giả |
| “Có passkey là AAL3.” | Syncable key không đạt non-exportability; phải kiểm tra UV và thuộc tính khóa |
| “Chạm khóa bảo mật nghĩa là hai yếu tố.” | UP/intent khác với UV/activation factor |
| “Face ID một mình là một authenticator hoàn chỉnh.” | Sinh trắc phải được xem trong tổ hợp với authenticator vật lý theo tiêu chuẩn |
| “Đã đăng ký AAL3 thì mọi session đều AAL3.” | Mỗi lần xác thực và bước tái xác thực phải đạt mức tương ứng |
| “SSO claim mfa chắc chắn là AAL2.” | Phải hiểu ngữ nghĩa claim, bằng chứng và hợp đồng IdP–RP |
| “Có lớp MFA mạnh thì không cần kiểm soát recovery.” | Recovery/binding yếu có thể tạo đường vòng chiếm tài khoản |
| “Mức AAL càng cao càng tốt cho mọi người.” | Chọn theo rủi ro, usability, privacy, accessibility và yêu cầu thực |
| “Đạt AAL3 nghĩa là có quyền quản trị.” | Authorization độc lập với authentication |
| “Tín hiệu IP lạ tự tăng thành AAL2.” | Risk signal có thể yêu cầu step-up, không thay thế yếu tố |

## 16. Bài tập thực hành tư duy và thảo luận

**Bối cảnh:** Một dịch vụ có ba nhóm: khách hàng, nhân viên chăm sóc và quản trị viên bảo mật. Khách hàng xem dữ liệu cá nhân; nhân viên có thể đổi thông tin liên lạc; quản trị viên có thể thêm/gỡ authenticator của người khác. Nền tảng đang hỗ trợ password, SMS OTP, TOTP, passkey đồng bộ có UV và khóa phần cứng non-exportable.

### Nhiệm vụ

1. Liệt kê các tài nguyên/hành động và hậu quả nếu một người giả mạo được truy cập.
2. Chọn **AAL mục tiêu đề xuất** cho từng hành động theo ma trận rủi ro và nêu đây là quyết định nội bộ hay yêu cầu pháp lý.
3. Phân loại các tổ hợp: hai mật khẩu, password + SMS, password + TOTP, passkey có UV, khóa phần cứng chỉ UP, khóa phần cứng có UV và non-exportable key.
4. Với mỗi tổ hợp, ghi rõ: **số nhóm yếu tố**, có chống phishing không, có chống replay không và **bằng chứng còn thiếu**.
5. Thiết kế step-up khi khách hàng từ xem dữ liệu chuyển sang thay thông tin nhận tiền.
6. Thiết kế tình huống mất điện thoại nhưng người dùng hợp lệ vẫn có thể phục hồi an toàn.
7. Đặt một đường kiểm thử bảo đảm support không thể gỡ MFA đặc quyền chỉ bằng email.
8. Xác định claim/bằng chứng mà RP cần nhận khi sử dụng SSO với IdP bên ngoài.
9. Đưa ra lý do tại sao passkey đồng bộ có thể phù hợp AAL2 nhưng không AAL3.
10. Đề xuất phương thức thay thế cho người không có smartphone, vẫn giữ mức bảo đảm của thao tác.
11. Viết một chính sách phiên bao gồm thời gian overall, inactivity và reauthentication theo AAL mục tiêu.
12. Lập danh sách bằng chứng cần cho kiểm toán, phân biệt câu “nhà cung cấp hỗ trợ FIDO2” với “Job/session thực tế đạt AAL yêu cầu”.
13. Đề xuất chỉ số theo dõi tỷ lệ bị chiếm tài khoản và các tác động không mong muốn về khả năng tiếp cận.

### Câu hỏi tự kiểm tra

- AAL khác IAL và FAL ở đâu?
- Có thể dùng nhiều yếu tố ở AAL1 không?
- Vì sao password + TOTP có thể đạt AAL2 mà không chống phishing?
- Ở AAL2, yêu cầu “phải cung cấp một lựa chọn chống phishing” khác gì “mọi lượt login phải chống phishing”?
- Phishing resistance khác replay resistance ở điểm nào?
- Tại sao một passkey đồng bộ có thể không đáp ứng AAL3?
- User Presence và User Verification khác nhau ra sao?
- Khóa phần cứng có non-exportable key đã tự đủ AAL3 nếu không có yếu tố bổ sung chưa?
- Tại sao chức năng quên mật khẩu hoặc thêm thiết bị phải nằm trong kiểm toán?
- Đạt AAL3 có bảo đảm tài khoản được phép truy cập mọi hệ thống không?
- Vì sao risk signals và danh sách thiết bị không phải những yếu tố MFA mới?
- Khi chọn AAL, cần xem xét những tác động nào với người dùng không thể tiếp cận một loại authenticator?

**Tiêu chí hoàn thành:** người học phân biệt AAL1–AAL3 đúng tiêu chuẩn; không nhầm hai bước với hai yếu tố, TOTP với phishing-resistant, syncable passkey với AAL3; chọn mức cho hành động có giải trình rủi ro; mô tả step-up, recovery, federated assertions và bộ kiểm thử chặn đường vòng.

## 17. Tổng kết và nguồn tham khảo

**AAL là mức bảo đảm của một quá trình xác thực cụ thể**. AAL1 có thể dùng một yếu tố; AAL2 yêu cầu hai nhóm yếu tố khác nhau, có yêu cầu mật mã và chống replay, đồng thời phải cung cấp lựa chọn chống phishing; AAL3 yêu cầu phương thức mật mã chống phishing với private key không thể xuất, các bảo vệ phần cứng và bằng chứng người dùng tham gia theo chuẩn.

Cách chọn AAL đúng không phải “mọi người phải dùng phương thức mạnh nhất”, mà là:

1. Đánh giá **hậu quả của kẻ giả mạo** theo chức năng và nhóm người dùng.
2. Chọn yêu cầu ban đầu từ khung tiêu chuẩn và quy định áp dụng.
3. Xác minh **phương thức thực dùng** đáp ứng yêu cầu, không dựa vào nhãn quảng cáo.
4. Giữ mức bảo đảm qua **đăng ký, đăng nhập, session, step-up, khôi phục và federation**.
5. Kiểm thử, ghi bằng chứng và cải tiến theo rủi ro thật, quyền riêng tư và khả năng tiếp cận.

**Tài liệu nguồn chính thức (đối chiếu khi áp dụng):**

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (final, 2025)](https://csrc.nist.gov/pubs/sp/800/63/B/4/final): tài liệu chuẩn về các mức AAL và yêu cầu authenticator/verifier.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3, phishing resistance, reauthentication và bảng so sánh.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): password, OTP, out-of-band, cryptographic authenticator, bảo vệ khóa và các hạn chế.
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): passkey đồng bộ, cờ WebAuthn và giới hạn AAL3.
- [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/): đánh giá tác động, chọn assurance levels, điều chỉnh và theo dõi rủi ro.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): giao thức xác thực bằng khóa công khai, RP ID, challenge và các cờ xác minh.

