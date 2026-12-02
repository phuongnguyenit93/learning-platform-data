# Thẻ thông minh và chứng thư kết hợp PIN trong xác thực đa yếu tố

## 1. Vì sao thẻ thông minh cộng PIN là một phương thức MFA?

Hãy tưởng tượng một nhân viên cần đăng nhập vào máy tính quản lý dữ liệu nhạy cảm. Người này cắm **thẻ thông minh (smart card)** vào đầu đọc, nhập **PIN của thẻ**, sau đó hệ thống kiểm tra chứng thư số và cho phép đăng nhập. Nếu kẻ tấn công chỉ biết PIN nhưng không có thẻ, họ không thể tạo chữ ký bằng khóa riêng đang nằm trong thẻ. Nếu kẻ tấn công chỉ nhặt được thẻ nhưng không biết PIN, một thẻ được thiết kế đúng có thể từ chối cho sử dụng khóa xác thực.

Hai bằng chứng kết hợp là:

- **Something you have – điều bạn có/kiểm soát:** thẻ hoặc thiết bị mật mã đang giữ **khóa riêng**.
- **Something you know – điều bạn biết:** PIN dùng để **kích hoạt việc sử dụng khóa** trên thẻ.

Đây là một ví dụ điển hình của **phương tiện xác thực mật mã đa yếu tố (multi-factor cryptographic authenticator)**. Nó khác việc nhập **mật khẩu tài khoản + một PIN khác** ở hai màn hình: hai bí mật ghi nhớ không tự trở thành hai loại yếu tố.

Bài học thuộc chương **FIDO2, passkey và sinh trắc học** của chủ đề bảo mật MFA tổng quát. Nội dung tập trung vào **thẻ thông minh, chứng thư X.509 và PIN**; chỉ so sánh với FIDO2/passkey/sinh trắc học khi cần để hiểu đúng cơ chế. Không cần biết một ngôn ngữ lập trình hay nền tảng cụ thể.

**Sau bài học, bạn có thể:**

1. Phân biệt thẻ, PIN, khóa riêng, khóa công khai và chứng thư số.
2. Giải thích cách chứng minh **quyền giữ khóa riêng** mà không tiết lộ khóa.
3. Mô tả luồng đăng nhập **thẻ + PIN + chứng thư** và điều kiện thực sự đạt MFA.
4. Hiểu PKI, CA, chuỗi tin cậy, mục đích chứng thư, ngày hết hạn và thu hồi.
5. So sánh smart card/PIV/CAC với FIDO2/WebAuthn và passkey.
6. Phân tích các điểm yếu: PIN bị nhìn trộm, thẻ thất lạc, chứng thư bị thu hồi, máy bị nhiễm mã độc, sai cấu hình xác minh và chiếm phiên.
7. Lập chính sách cấp phát, sử dụng, dự phòng, thay thế và thu hồi phương tiện.

## 2. Năm thành phần phải phân biệt

| Thành phần | Công dụng | Điều không nên hiểu nhầm |
| --- | --- | --- |
| **Thẻ thông minh** | Phần cứng có chip mật mã, lưu hoặc sử dụng khóa theo chính sách truy cập. | Miếng nhựa/thẻ hiện diện không tự chứng minh đúng chủ thẻ. |
| **Khóa riêng (private key)** | Bí mật mật mã dùng để ký phản hồi xác thực; với thẻ phù hợp, khóa xác thực không xuất được khỏi thẻ. | Khóa riêng **không** được gửi cho máy chủ khi đăng nhập. |
| **Khóa công khai (public key)** | Cho bên xác minh kiểm tra chữ ký do khóa riêng tương ứng tạo ra. | Khóa công khai không phải một mật khẩu cần giữ bí mật. |
| **Chứng thư số X.509 (certificate)** | Liên kết khóa công khai với danh tính/thuộc tính trong phạm vi do tổ chức cấp chứng thư xác nhận; có hiệu lực, mục đích, chữ ký của CA. | Sở hữu một **tệp chứng thư công khai** chưa chứng minh sở hữu khóa riêng. |
| **PIN của thẻ** | Yếu tố kích hoạt, cho phép thẻ thực hiện một số thao tác với khóa sau khi PIN được kiểm tra. | PIN thường được **thẻ xác minh cục bộ**, không phải một mã OTP gửi tới dịch vụ. |

Một **đầu đọc thẻ** chỉ tạo đường giao tiếp giữa máy tính và thẻ; nó không tự trở thành yếu tố thứ ba. Tương tự, **chứng thư X.509** là dữ liệu công khai để kiểm tra khóa và nhận diện, không phải một yếu tố xác thực độc lập được cộng thêm vào số yếu tố.

### 2.1. PIN kích hoạt khác mật khẩu tài khoản

**Mật khẩu đăng nhập** thường được dịch vụ xác minh tập trung qua kênh bảo vệ. **PIN kích hoạt thẻ** thường được kiểm tra tại authenticator để cho phép sử dụng khóa riêng.

Điều này có ba hệ quả:

- Dịch vụ có thể **không bao giờ nhận được PIN của thẻ**, nhưng vẫn nhận được bằng chứng xác thực mật mã từ thẻ.
- Việc nhập PIN chỉ mở quyền sử dụng khóa theo chính sách; **bằng chứng đưa tới dịch vụ** là kết quả của thao tác mật mã.
- Nếu một thẻ hỗ trợ nhiều loại khóa, **không phải thao tác nào trên thẻ cũng yêu cầu PIN**. Phải xác định **đúng khóa xác thực** và phương thức thẻ đang dùng.

Theo NIST SP 800-63B, PIN dùng để kích hoạt authenticator được gọi là **activation secret**. Việc một màn hình hiển thị chữ “PIN” không đủ để kết luận cơ chế bên dưới đã xác minh đa yếu tố.

## 3. Chứng thư X.509 và hạ tầng khóa công khai (PKI)

**PKI – Public Key Infrastructure** là tập hợp công nghệ và quy trình cấp phát, quản lý, kiểm tra và thu hồi chứng thư số.

Một chuỗi tin cậy đơn giản:

```text
Root CA được tổ chức tin cậy
    |
    +-- Intermediate CA được ủy quyền cấp chứng thư
            |
            +-- Chứng thư xác thực của nhân viên
                    |
                    +-- Public key khớp private key trên thẻ
```

Các vai trò:

- **CA (Certification Authority):** ký chứng thư trong phạm vi chính sách của tổ chức.
- **RA (Registration Authority):** tham gia xác minh danh tính/điều kiện cấp phát theo quy trình.
- **Chủ thẻ:** người được đăng ký với thẻ và phương tiện xác thực.
- **Verifier / relying system:** dịch vụ kiểm tra chứng thư, chữ ký và ánh xạ danh tính rồi quyết định có chấp nhận xác thực không.
- **CRL/OCSP:** cơ chế tra trạng thái chứng thư, ví dụ đã thu hồi hay chưa.

### 3.1. Những trường thường cần kiểm tra

| Dữ liệu trên chứng thư | Vai trò khi xác minh |
| --- | --- |
| **Issuer** | CA đã phát hành chứng thư; phải nối tới mỏ neo tin cậy (*trust anchor*) được chấp nhận. |
| **Subject / Subject Alternative Name (SAN)** | Dữ liệu nhận diện được quy ước sử dụng để ánh xạ tài khoản. |
| **Public key** | Dùng kiểm tra chữ ký tạo bởi khóa riêng tương ứng. |
| **Serial number** | Định danh chứng thư trong phạm vi CA phát hành; hữu ích cho thu hồi/kiểm toán. |
| **Not Before / Not After** | Khoảng thời gian chứng thư có hiệu lực. |
| **Key Usage / Extended Key Usage (EKU)** | Giới hạn các mục đích được phép dùng chứng thư, ví dụ xác thực client khi chính sách yêu cầu. |
| **Certificate Policies (OID)** | Chỉ thị chính sách cấp phát/bảo đảm; cần được hệ thống hiểu và tin cậy đúng phạm vi. |
| **Chữ ký của CA** | Giúp bên xác minh kiểm tra chứng thư không bị sửa và do CA phù hợp phát hành. |

**Chứng thư hợp lệ chưa đủ để cho phép đăng nhập.** Dịch vụ còn cần kiểm tra **người đăng nhập có chứng minh quyền giữ khóa riêng không**, chứng thư có được phép dùng cho mục đích này không, danh tính ánh xạ vào đúng tài khoản nào và tài khoản có quyền truy cập hay không.

### 3.2. Chứng thư không cần được giữ bí mật như khóa riêng

Bản sao một chứng thư X.509 thường có thể được phân phối công khai. Nếu chỉ tải một tệp `.cer` hoặc `.crt` của người khác về máy, bạn **không** thể dùng nó để tạo chữ ký của chủ thẻ, vì thiếu khóa riêng tương ứng.

Ngược lại, một tệp `.p12`/`.pfx` có thể chứa **cả chứng thư lẫn khóa riêng** được bảo vệ bằng mật khẩu. Đây là phương tiện phần mềm có mô hình bảo vệ khác với **khóa riêng không xuất được trong thẻ vật lý**. Không đánh đồng “có chứng thư X.509” với “đang dùng thẻ thông minh có bảo vệ phần cứng”.

## 4. Luồng xác thực thẻ + PIN + chứng thư

Hãy xét một ứng dụng doanh nghiệp chấp nhận thẻ nhân viên được cấp qua PKI.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Thẻ thông minh
    participant E as Máy/đầu đọc
    participant V as Dịch vụ xác minh
    U->>E: Chọn đăng nhập bằng thẻ
    E->>C: Đọc chứng thư công khai
    E->>V: Trình chứng thư / bắt đầu giao thức xác thực
    V->>V: Kiểm tra chuỗi CA, mục đích, hiệu lực, thu hồi
    V-->>E: Challenge / yêu cầu bằng chứng mật mã
    U->>E: Nhập PIN bằng giao diện được tin cậy
    E->>C: Yêu cầu kích hoạt khóa theo PIN
    C->>C: Xác minh PIN và điều kiện truy cập khóa
    C-->>V: Bằng chứng chữ ký qua giao thức được bảo vệ
    V->>V: Kiểm tra chữ ký và ràng buộc với phiên
    V->>V: Ánh xạ danh tính, kiểm tra quyền
    V-->>U: Cấp hoặc từ chối phiên đăng nhập
```

Sơ đồ cho thấy các bước **về mặt logic**; trên thực tế bằng chứng đi qua máy tính, đầu đọc và giao thức, không phải thẻ trực tiếp kết nối Internet tới dịch vụ.

### 4.1. Điều dịch vụ thực sự xác minh

Về nguyên tắc, dịch vụ cần có bằng chứng rằng:

1. Chứng thư được phát hành bởi **chuỗi CA đáng tin** và phù hợp chính sách.
2. Chứng thư **đang hiệu lực**, không bị thu hồi theo chính sách.
3. Khóa công khai trong chứng thư **khớp** chữ ký do authenticator tạo ra cho thử thách/giao thức hiện tại.
4. Thao tác sử dụng khóa đáp ứng yêu cầu **activation factor**, nếu chính sách đòi MFA.
5. Danh tính trong chứng thư ánh xạ tới **tài khoản đúng** và được phép đăng nhập.

Không nên thiết kế hệ thống kiểu “người dùng tải chứng thư lên là đăng nhập được”: nếu không kiểm tra **proof of possession** của khóa riêng, bất cứ ai có bản chứng thư công khai cũng có thể thử mạo danh.

### 4.2. Tính mới của thử thách chống replay

Nếu thẻ chỉ ký một chuỗi cố định và dịch vụ chấp nhận chữ ký đó mãi mãi, kẻ tấn công có thể ghi lại và sử dụng lại. Giao thức đúng cần ràng buộc bằng chứng với **thử thách/phiên mới** và chống replay.

Trong **TLS có xác thực client (mTLS/client-authenticated TLS)**, bằng chứng xác thực client được ràng buộc với quá trình bắt tay TLS của phiên cụ thể. Với một giao thức ký challenge khác, cần thiết kế **nonce, ngữ cảnh và phía xác minh** thích hợp; không suy ra mọi thao tác ký bằng smart card đều mặc nhiên chống phishing/replay.

## 5. Vì sao đây là MFA, dù chỉ dùng một thẻ?

Thẻ có thể được xem như **multi-factor cryptographic authenticator** nếu việc sử dụng khóa xác thực thực sự đòi **hai nhóm yếu tố**:

- **Possession:** quyền kiểm soát thẻ có khóa riêng.
- **Knowledge:** PIN kích hoạt mà người dùng biết, hoặc một yếu tố sinh trắc phù hợp trong biến thể được thiết kế để hỗ trợ.

| Tình huống | Có thể coi là MFA không? | Lý do |
| --- | --- | --- |
| Thẻ giữ khóa riêng + PIN bắt buộc để dùng khóa xác thực | **Có thể**, nếu giao thức và kiểm tra activation đáp ứng chính sách. | Hai nhóm yếu tố được kết hợp trong một authenticator mật mã. |
| Chỉ đưa thẻ vào đầu đọc, khóa có thể ký mà không cần activation | **Không mặc nhiên** | Có thể chỉ chứng minh possession. |
| Chỉ nhập PIN nhưng không có thẻ/khóa mật mã | **Không** | Chỉ có yếu tố knowledge. |
| Trình chứng thư công khai trên màn hình | **Không** | Không chứng minh đang giữ khóa riêng. |
| Thẻ + mật khẩu tài khoản riêng | **Có thể** | Possession + knowledge nếu cả hai được xác minh đúng; không cần giả định PIN của thẻ cũng đã dùng. |
| Thẻ + PIN + vân tay, cả ba đều được kiểm tra phù hợp | **Có thể có nhiều bằng chứng hơn** | Không tự động đạt mức bảo đảm cao nếu giao thức hoặc recovery yếu. |
| Thẻ có nhiều chứng thư/khóa cho các mục đích khác nhau | **Không tự cộng thêm yếu tố** | Nhiều credential trên một vật không đồng nghĩa nhiều nhóm yếu tố. |

### 5.1. “Chạm thẻ” khác “xác minh PIN”

Một thao tác chạm, cắm thẻ hoặc chọn chứng thư chỉ chứng tỏ **sự hiện diện hoặc tương tác** ở một mức nào đó. Nó không tự chứng minh người sử dụng biết PIN hay qua xác minh sinh trắc.

Một số thẻ duy trì trạng thái **đã kích hoạt** trong một phiên hoặc trong khoảng thời gian theo chính sách, nên người dùng có thể không phải nhập PIN cho mỗi phép ký. Điều này khác nhau theo loại thẻ, loại khóa và cấu hình. Khi đánh giá MFA, cần xác định **lúc nào activation được yêu cầu và verifier có bằng chứng đáng tin rằng yêu cầu đó được thực thi hay không**.

## 6. PIV, CAC và các loại thẻ chứng thư khác

Một số khái niệm thường gặp:

| Tên gọi | Mô tả |
| --- | --- |
| **Smart card** | Thuật ngữ rộng cho thẻ có chip; **không phải mọi smart card đều hỗ trợ PKI hoặc MFA**. |
| **PIV – Personal Identity Verification** | Hệ thống thẻ/credential theo tiêu chuẩn **FIPS 201** của chính phủ liên bang Hoa Kỳ, có các cơ chế xác thực và quản lý vòng đời cụ thể. |
| **CAC – Common Access Card** | Thẻ định danh trong môi trường quốc phòng Hoa Kỳ; có sử dụng chứng thư và khóa phục vụ xác thực, với quy trình riêng. |
| **Thẻ PKI doanh nghiệp** | Thẻ được tổ chức phát hành hoặc chấp nhận theo CA/chính sách riêng. |
| **Thẻ định danh điện tử** | Thẻ điện tử do cơ quan cấp trong một hệ sinh thái pháp lý/kỹ thuật nhất định; **không mặc định tương đương PIV hoặc FIDO2**. |

### 6.1. Đừng chọn nhầm chứng thư trên cùng một thẻ

Một thẻ PIV có thể có nhiều **khóa và chứng thư với mục đích khác nhau**. Ví dụ:

- **PIV authentication key/certificate:** hỗ trợ xác thực chủ thẻ với cơ chế phù hợp.
- **Card authentication key/certificate:** có thể phục vụ xác thực **thẻ** trong cơ chế khác và không nhất thiết đòi PIN như xác thực **chủ thẻ**.
- **Digital signature key:** dùng để ký tài liệu/thông điệp theo chính sách.
- **Key management key:** phục vụ thiết lập/trao đổi khóa, không phải tự động là khóa đăng nhập.

NIST FIPS 201-3 mô tả rõ **PKI-AUTH**: kiểm tra chứng thư PIV authentication, yêu cầu kích hoạt thẻ bằng PIN hoặc cơ chế được phép, gửi challenge và kiểm tra chữ ký. Cơ chế **PKI-CAK** dùng *card authentication key* có ngữ nghĩa khác, nên không tự coi mọi kiểu “đọc được thẻ” là xác thực đa yếu tố của chủ thẻ.

**Quy tắc thiết kế:** cấu hình hệ thống nhận **đúng loại chứng thư, key usage/EKU, policy OID và cơ chế cardholder authentication** mà chính sách yêu cầu. Không lấy chứng thư dùng ký tài liệu hoặc khóa quản lý rồi giả định nó có cùng điều kiện kích hoạt và bảo đảm.

## 7. Thẻ thông minh và FIDO2/passkey: giống và khác

Cả smart card PKI và FIDO2/WebAuthn đều sử dụng **mật mã khóa công khai**; verifier không cần giữ bản sao khóa riêng của người dùng. Tuy nhiên hệ sinh thái và cách ràng buộc bằng chứng khác nhau.

| Tiêu chí | Smart card + chứng thư X.509 + PIN | FIDO2/WebAuthn/passkey |
| --- | --- | --- |
| **Đăng ký** | PKI cấp chứng thư cho public key, xác định danh tính/chính sách cấp phát. | Dịch vụ đăng ký credential public key cho RP; không nhất thiết cần PKI X.509 cấp danh tính người dùng. |
| **Khóa riêng** | Thường được giữ và sử dụng trên thẻ phần cứng đã quản lý. | Trong authenticator: khóa bảo mật, TPM/secure element hoặc cơ chế đồng bộ tùy loại passkey. |
| **Kích hoạt** | PIN thẻ hoặc phương pháp kích hoạt được tiêu chuẩn/thiết bị hỗ trợ. | PIN, sinh trắc hoặc phương thức xác minh người dùng; kiểm tra yêu cầu UV của RP. |
| **Phía xác minh** | Kiểm tra proof of possession, chuỗi CA, mục đích và trạng thái chứng thư. | Kiểm tra chữ ký, challenge, origin/RP ID và trạng thái UP/UV theo chính sách. |
| **Chống phishing** | Có thể chống phishing qua **channel binding** khi dùng client-authenticated TLS đúng cách. | Có thể chống phishing qua **verifier name binding** dựa trên RP ID/origin trong WebAuthn đúng cách. |
| **Thu hồi** | Có cơ chế thu hồi chứng thư, CRL/OCSP hoặc tương đương theo chính sách. | RP quản lý credential đã đăng ký/thu hồi; không mặc định có cùng mô hình PKI/CRL. |
| **Khả năng dùng** | Đòi hệ sinh thái thẻ, middleware, đầu đọc/chỗ kết nối và PKI phù hợp. | Hỗ trợ trình duyệt/OS/authenticator theo WebAuthn; có thể dùng thiết bị sẵn có hoặc khóa ngoài. |

**Không nên nói “smart card là FIDO2”** hoặc “thẻ PKI lỗi thời nên luôn yếu hơn passkey”. Chúng giải quyết bài toán xác thực mạnh qua các mô hình khác nhau. Mức độ an toàn phụ thuộc cấu hình thực tế, khả năng bảo vệ khóa, phương thức kích hoạt, giao thức, vòng đời và đường khôi phục.

### 7.1. Sinh trắc có thể thay PIN không?

Một số authenticator hỗ trợ **sinh trắc học để kích hoạt**. Tuy nhiên một thẻ có cảm biến vân tay hoặc một máy trạm có đăng nhập khuôn mặt không tự chứng minh rằng cơ chế xác thực bằng **chứng thư của thẻ** đã dùng yếu tố sinh trắc hợp lệ.

Cần phân biệt:

- Sinh trắc chỉ mở khóa **hệ điều hành**, còn thẻ có thể ký theo quyền riêng.
- Sinh trắc được xác minh **trên thẻ** và là điều kiện thực tế để khóa xác thực hoạt động.
- Sinh trắc được dùng cho **WebAuthn/passkey** của một authenticator khác.

Hãy đối chiếu yêu cầu bảo vệ mẫu sinh trắc, xử lý khi thất bại, liveness/anti-spoofing, khóa khi thử quá số lần và tín hiệu mà bên xác minh nhận được. Không suy ra “có vân tay trên thiết bị” là một factor đã được verifier xác minh.

## 8. Khi nào thẻ + PIN có khả năng chống phishing?

NIST SP 800-63B nhận diện **client-authenticated TLS với PIV/CAC** là ví dụ về phương thức chống phishing nhờ **ràng buộc kênh (channel binding)**. Khi khóa trên thẻ được dùng trong cơ chế mTLS đúng cách, bằng chứng xác thực gắn với **phiên TLS** đang thiết lập, nên trang giả khó dùng lại bằng chứng cho một phiên tới dịch vụ thật.

Ngược lại, những cách dùng thẻ **không bảo đảm tương đương**:

- Một ứng dụng chỉ yêu cầu người dùng nhập **mã PIN vào website** và kiểm tra PIN như chuỗi bí mật.
- Một ứng dụng cho upload **chứng thư công khai** nhưng không có proof of possession.
- Một trang lạ gửi **dữ liệu tùy ý** để người dùng ký bằng thẻ mà không ràng buộc đúng verifier/phiên.
- Một proxy chấp nhận header “tên chủ thẻ” từ client bên ngoài mà không xác minh mTLS ở điểm kết thúc tin cậy.

**Chống phishing là thuộc tính của toàn bộ giao thức và cấu hình**, không phải tính năng thần kỳ của miếng thẻ. Việc yêu cầu PIN đúng cũng không tự làm một ứng dụng web giả mạo trở nên an toàn.

### 8.1. TLS termination và reverse proxy

Trong một số kiến trúc, mTLS được kết thúc ở cổng mạng/reverse proxy, sau đó cổng truyền danh tính cho ứng dụng phía sau. Khi đó:

1. Proxy phải kiểm tra **chứng thư, trust chain, thời hạn, trạng thái thu hồi, usage và proof of possession**.
2. Ứng dụng chỉ chấp nhận thông tin danh tính từ **proxy được tin cậy**, qua kết nối nội bộ được bảo vệ.
3. Các header nhận dạng do client tự gửi phải bị xóa/ghi đè ở biên tin cậy, không được dùng làm nguồn danh tính.
4. Quy tắc ánh xạ chứng thư → tài khoản và quyền phải rõ ràng, không chỉ so tên hiển thị hay email dễ gây trùng.
5. Phiên/token sau mTLS vẫn cần bảo vệ, thời hạn và thu hồi.

Nếu ứng dụng cho phép đường đăng nhập khác yếu hơn, việc có một endpoint mTLS mạnh **không** tự bảo vệ toàn bộ hệ thống khỏi việc đi vòng.

## 9. Xác minh chứng thư: không chỉ xem “còn hạn”

Một verifier đáng tin cậy phải đánh giá chứng thư theo **quy tắc kiểm tra đường dẫn chứng thư** và chính sách của ứng dụng; không chỉ đọc tên chủ thẻ rồi cho đăng nhập.

| Kiểm tra | Mục đích | Ví dụ lỗi cần từ chối |
| --- | --- | --- |
| **Chuỗi tin cậy** | Kiểm tra chữ ký và chuỗi CA dẫn tới trust anchor được duyệt. | Chứng thư tự ký hoặc từ CA ngoài danh sách được phép. |
| **Thời gian** | Kiểm tra `notBefore`/`notAfter` cùng thời gian đáng tin. | Chứng thư hết hạn hoặc chưa tới ngày có hiệu lực. |
| **Trạng thái thu hồi** | Tra CRL/OCSP hoặc cơ chế được chính sách cho phép. | Thẻ mất, chứng thư đã bị CA thu hồi. |
| **Mục đích sử dụng** | Kiểm tra `keyUsage`, `extendedKeyUsage` và chính sách liên quan. | Chứng thư ký tài liệu được dùng sai mục đích để đăng nhập. |
| **Chính sách cấp phát** | Xác minh `certificatePolicies`/policy OID khi hệ thống yêu cầu. | Chứng thư cấp bảo đảm thấp bị coi là thẻ đã định danh ở mức cao. |
| **Ánh xạ danh tính** | Liên kết định danh trong chứng thư với đúng tài khoản và trạng thái công việc. | Hai người trùng tên hiển thị bị gán chung quyền. |
| **Proof of possession** | Kiểm tra chữ ký/thử thách hoặc cơ chế mật mã của phiên hiện tại. | Chỉ upload tệp chứng thư hoặc dùng chữ ký cũ. |
| **Trạng thái tài khoản** | Kiểm tra tài khoản còn hoạt động và có quyền truy cập. | Thẻ còn hạn nhưng nhân viên đã nghỉ việc. |

Chuẩn **RFC 5280** mô tả kiểm tra đường dẫn chứng thư X.509. Trên hệ thống thực tế, cần áp dụng profile và yêu cầu riêng của ứng dụng; một chứng thư được tin cho **ký email** không mặc định được tin để **đăng nhập máy trạm**.

### 9.1. Thu hồi: CRL, OCSP và tình huống mất kết nối

Khi thẻ bị mất hoặc bị đánh cắp, tổ chức có thể **thu hồi chứng thư**, không cần chờ ngày hết hạn. Hai cơ chế thường gặp:

- **CRL – Certificate Revocation List:** danh sách chứng thư bị thu hồi do CA phát hành, được cập nhật theo chu kỳ.
- **OCSP – Online Certificate Status Protocol:** truy vấn tình trạng một chứng thư qua dịch vụ đáp ứng được cấu hình.

Cả hai có giới hạn vận hành: CRL có độ trễ cập nhật và cần quản lý tính mới; OCSP có thể bị gián đoạn hoặc timeout. Verifier cần có chính sách rõ về **độ tươi dữ liệu thu hồi, caching, thời gian chờ và cách xử lý khi không biết trạng thái**.

Đối với hệ thống nhạy cảm, không nên mặc định “OCSP lỗi thì coi mọi chứng thư đều tốt”. Ngược lại, cách từ chối mọi lần đăng nhập khi CRL/OCSP lỗi có thể gây outage diện rộng. Đây là **quyết định chính sách dựa trên rủi ro và khả năng dự phòng**, phải được thiết kế trước, thử trong lab và giám sát; không phải hành vi nên được thay đổi tùy hứng khi phát sinh sự cố.

**Chứng thư chưa hết hạn không đồng nghĩa chưa bị thu hồi.** Và **thu hồi chứng thư** không tự thu hồi tất cả cookie phiên, token hoặc quyền đã cấp trước đó: cần quản lý phiên và quyền riêng.

### 9.2. Ánh xạ chứng thư với danh tính

Một lỗi nguy hiểm là cho rằng tên người trong `Subject` trùng tên tài khoản thì đủ để xác thực. Tên có thể đổi, trùng nhau hoặc không duy nhất.

Hệ thống nên dùng **định danh được phê duyệt theo chính sách** như mã định danh trong SAN/thuộc tính phù hợp, hoặc ánh xạ chứng thư đã đăng ký trong kho danh tính, có kiểm tra CA và ràng buộc rõ ràng. Không dùng email hay chuỗi `CN` do người dùng tự kiểm soát làm quyền đăng nhập đặc quyền.

Sau khi nhận diện tài khoản, **phân quyền vẫn là bước riêng**: đúng chủ thẻ không có nghĩa được phép truy cập mọi tài nguyên.

## 10. Bảo vệ PIN và thao tác với thẻ

PIN là yếu tố *knowledge* để kích hoạt khóa. Nếu bị đoán được hoặc bị quan sát trong lúc thẻ bị đánh cắp, lợi ích đa yếu tố giảm đáng kể.

### 10.1. PIN phải được bảo vệ tại authenticator

Các biện pháp quan trọng:

- Người dùng chọn **PIN khó đoán**, không dùng `123456`, ngày sinh hoặc mã in trên thẻ.
- Chip/thẻ thực thi **giới hạn số lần nhập sai** và khóa khi vượt ngưỡng.
- Không để ứng dụng tự ý ghi PIN vào log, clipboard, tệp cấu hình, lệnh dòng lệnh hoặc hệ thống giám sát.
- PIN được nhập qua giao diện đáng tin, người dùng biết **đang kích hoạt thẻ nào, cho thao tác gì**.
- Không yêu cầu người dùng đọc PIN cho bộ phận hỗ trợ; quy trình mở khóa/đặt lại không được biến thành cơ hội mạo danh.
- Khi có thể, dùng **đầu đọc có bàn phím PIN riêng (PIN pad)** hoặc cơ chế nhập PIN bảo vệ tốt để giảm cơ hội malware trên máy trạm quan sát PIN.
- Quản lý trạng thái PIN đã kích hoạt: thời hạn, khi rút thẻ, khi khóa máy và khi đổi người dùng, theo khả năng của thiết bị/phần mềm.

Trong **FIPS 201-3**, PIN trên thẻ PIV tuân thủ tiêu chuẩn có yêu cầu riêng, gồm **ít nhất sáu chữ số** và giới hạn số lần thử. Các con số/điều kiện này áp dụng **cho PIV theo FIPS 201**, không nên bê nguyên làm nhận định về mọi thẻ thương mại.

Theo NIST SP 800-63B, các **activation secret** có yêu cầu bảo vệ và giới hạn thử riêng, khác mật khẩu do máy chủ xác minh. Khi thiết kế tuân thủ phải dùng đúng chuẩn/phiên bản và loại authenticator.

### 10.2. Một thẻ có PIN không có nghĩa an toàn trước máy bị nhiễm mã độc

Nếu PIN được nhập qua bàn phím máy tính đã bị chiếm quyền, malware có thể quan sát PIN. Ngay cả khi khóa riêng không xuất được, malware còn có thể **điều khiển phiên đăng nhập** hoặc yêu cầu thẻ thực hiện phép ký trong trạng thái đã được kích hoạt, tùy cơ chế.

Do vậy cần:

- Bảo vệ hệ điều hành, trình duyệt và phần mềm điều khiển thẻ.
- Giới hạn thời gian/điều kiện sử dụng khóa và các ứng dụng được phép gọi.
- Có bước xác nhận thao tác khi phù hợp, nhất là ký tài liệu/giao dịch nhạy cảm.
- Không đánh đồng “private key không xuất được” với “máy bị nhiễm mã độc cũng không thể gây tác động”.

### 10.3. Khóa PIN, mở khóa và cấp lại

Một thẻ có thể bị khóa sau khi nhập sai PIN nhiều lần. Quy trình phục hồi hợp lệ có thể sử dụng **mã quản lý/mở khóa** hoặc cần đơn vị cấp phát đặt lại theo chính sách. Cách làm thay đổi tùy thiết bị, thường cần phân quyền chặt và xác minh danh tính.

Tuyệt đối không hướng dẫn người dùng “nhập PIN thử thật nhiều cho chắc”. Khi thẻ sắp hết số lần thử, ngừng đoán và liên hệ quy trình hỗ trợ chính thức. Việc **reset PIN** không nhất thiết thay đổi khóa/chứng thư; nếu thẻ hoặc khóa bị nghi chiếm quyền, còn phải xem **thu hồi và cấp lại credential**.

## 11. Vòng đời thẻ và chứng thư từ lúc cấp tới khi thu hồi

Độ mạnh của xác thực không chỉ đến từ thao tác đăng nhập; nó phụ thuộc vào việc tổ chức **gắn thẻ đúng người** và **ngừng tin thẻ đúng thời điểm**.

```mermaid
flowchart LR
    A["Xác minh danh tính / phê duyệt cấp"] --> B["Tạo hoặc cấp khóa trên thẻ"]
    B --> C["CA cấp chứng thư theo chính sách"]
    C --> D["Bàn giao thẻ + đặt PIN an toàn"]
    D --> E["Đăng ký tài khoản và thử đăng nhập"]
    E --> F["Sử dụng, theo dõi, gia hạn"]
    F --> G{"Mất, hết hạn, nghỉ việc hoặc nghi lộ?"}
    G -->|Không| F
    G -->|Có| H["Khóa/thu hồi chứng thư và quyền"]
    H --> I["Thu hồi phiên; cấp lại nếu hợp lệ"]
```

### 11.1. Cấp phát ban đầu (*issuance*)

1. **Xác minh danh tính:** theo độ tin cậy của loại thẻ và tổ chức cấp.
2. **Tạo khóa:** ưu tiên tạo khóa xác thực ngay trong thẻ/phần cứng được duyệt, không cho xuất khóa riêng khi chính sách yêu cầu.
3. **Cấp chứng thư:** CA kiểm tra yêu cầu, ký chứng thư với đúng mục đích và danh tính.
4. **Bàn giao:** xác nhận đúng người nhận, không phát PIN mặc định công khai hoặc in PIN trên thẻ.
5. **Liên kết tài khoản:** đăng ký đúng chứng thư hoặc thuộc tính phù hợp với tài khoản, kiểm tra quyền.
6. **Thử thực tế:** xác nhận thẻ đúng, PIN đúng và chứng thư được dịch vụ chấp nhận.

**Một thẻ được phát đúng người nhưng chứng thư bị gán nhầm tài khoản vẫn là lỗi danh tính.** Kiểm tra khớp người–thẻ–chứng thư–tài khoản phải là một bước có thể kiểm toán.

### 11.2. Gia hạn chứng thư và thay thẻ

- **Chứng thư hết hạn:** phải cấp/gia hạn theo chính sách và cập nhật trạng thái trong hệ thống nhận chứng thư.
- **Thẻ hết vòng đời hoặc mất:** thường cần thay phương tiện; có thể tạo cặp khóa mới và chứng thư mới.
- **Thay khóa:** nếu khóa riêng bị nghi lộ hoặc chính sách rotation yêu cầu, không chỉ phát lại cùng chứng thư.
- **Cập nhật trust store:** khi CA đổi hoặc chính sách thay đổi, phải quản lý chuyển tiếp cẩn thận, tránh tin cả một CA không còn được phép.

Không nên gia hạn hoặc cấp lại mà bỏ qua chứng minh danh tính, nhất là khi người yêu cầu nói đang mất thẻ và không thể thực hiện phương thức xác thực cũ.

### 11.3. Nghỉ việc, mất thẻ và xử lý sự cố

Khi người dùng không còn quyền:

- Vô hiệu hóa hoặc thu hồi **tài khoản và quyền** theo quy trình nhân sự.
- Thu hồi **chứng thư xác thực** và thẻ theo phạm vi cần thiết.
- Thu hồi **phiên đang hoạt động**, token và các phương thức truy cập liên quan.
- Kiểm tra các ứng dụng riêng có còn chấp nhận chứng thư bị thu hồi không.
- Lưu nhật ký cấp phát/thu hồi, người phê duyệt và thời điểm tác động.

Đừng chỉ chờ chứng thư hết hạn: một thẻ bị mất có thể còn thời hạn nhiều tháng. Cũng đừng chỉ thu hồi chứng thư rồi để nguyên API token hoặc phiên đã cấp không kiểm soát.

## 12. Mối đe dọa và biện pháp kiểm soát

| Kịch bản | Vì sao nguy hiểm? | Kiểm soát chính |
| --- | --- | --- |
| **Nhặt được thẻ** | Kẻ tấn công có một yếu tố possession. | PIN/activation bắt buộc, khóa thử sai, báo mất và thu hồi sớm. |
| **Biết PIN nhưng không có thẻ** | Chưa có khóa riêng để chứng minh possession. | Khóa không xuất được, quản lý thẻ và không chuyển sang đăng nhập chỉ bằng PIN. |
| **Thẻ mất và PIN bị lộ** | Hai yếu tố có thể bị chiếm đồng thời. | Thu hồi chứng thư/tài khoản, kiểm tra log, thay thẻ/khóa, thu hồi phiên. |
| **Máy tính bị nhiễm mã độc** | PIN có thể bị ghi lại; thao tác với thẻ/phiên có thể bị lạm dụng. | Bảo vệ endpoint, nhập PIN an toàn, yêu cầu xác nhận theo rủi ro, giám sát phiên. |
| **Chứng thư hết hạn hoặc bị thu hồi** | Tài khoản có thể bị chặn, hoặc hệ thống lỗi vẫn chấp nhận credential cũ. | Kiểm tra thời hạn và CRL/OCSP, kế hoạch gia hạn, chính sách lỗi rõ. |
| **CA không được tin cậy bị đưa vào trust store** | Chứng thư ngoài chính sách có thể được chấp nhận. | Quản lý root/intermediate CA, EKU, policy OID và cấu hình mapping. |
| **Chứng thư công khai bị sao chép** | Bản chứng thư bị dùng thử để mạo danh. | Bắt buộc proof of possession; bản sao certificate đơn thuần không đủ. |
| **Reverse proxy tin header do client gửi** | Đường giả mạo danh tính vượt qua xác thực mTLS. | Kết thúc TLS ở proxy tin cậy, làm sạch header, bảo vệ đường proxy–app. |
| **Ký challenge không ràng buộc dịch vụ** | Kẻ tấn công có thể lừa người dùng ký dữ liệu rồi relay. | Giao thức có channel/name binding và kiểm tra challenge đúng phiên. |
| **Chiếm cookie/session sau đăng nhập** | Không cần dùng thẻ lại nếu ứng dụng tiếp nhận token đã cấp. | Phiên ngắn phù hợp, thu hồi, giám sát, step-up khi thao tác nhạy cảm. |
| **Quy trình reset PIN/MFA yếu** | Kẻ tấn công đi vòng qua xác thực chính. | Xác minh danh tính, phân quyền nhân viên hỗ trợ, phê duyệt và kiểm toán. |
| **Thẻ dự phòng cấp tràn lan** | Tăng số credential có thể dùng để chiếm tài khoản. | Inventory thẻ, kiểm soát cấp, lưu trữ dự phòng và rà soát định kỳ. |

**Nguyên tắc đánh giá:** phương tiện phần cứng giúp hạn chế khả năng sao chép khóa, nhưng không thay thế bảo mật đầu cuối, chính sách CA, quản lý quyền và quản lý phiên.

## 13. Mức bảo đảm xác thực (AAL) và giới hạn kết luận

Trong bộ **NIST SP 800-63B**, mức bảo đảm xác thực được quyết định bởi **tập yêu cầu kỹ thuật và vận hành**, chứ không chỉ tên của phương tiện.

- **AAL1** có thể cho phép xác thực đơn yếu tố theo phạm vi chuẩn.
- **AAL2** yêu cầu xác thực đa yếu tố bằng tổ hợp thích hợp, bao gồm phương tiện mật mã đa yếu tố đáp ứng yêu cầu.
- **AAL3** yêu cầu mạnh hơn về mật mã, bảo vệ khóa, chống phishing và thuộc tính phần cứng/quy trình theo tiêu chuẩn áp dụng.

**Không thể kết luận “thẻ + PIN = AAL3”** nếu chưa có bằng chứng về bảo vệ khóa, module mật mã, cách activation, giao thức chống phishing, định danh, verifier, reauthentication và vòng đời. Cũng không thể kết luận toàn bộ hệ thống tuân thủ chỉ vì sử dụng thẻ có nhãn PIV/CAC hoặc chứng thư do một CA uy tín cấp.

Cần tách ba phép đánh giá:

1. **Authentication factors:** có thực sự xác minh possession và knowledge/inherence hay không?
2. **Phishing resistance:** cơ chế có ràng buộc bằng chứng với bên xác minh/kênh phù hợp không?
3. **Assurance & operation:** có đáp ứng những yêu cầu chuẩn cụ thể, quản lý vòng đời và recovery tương xứng không?

Ba câu trả lời liên quan, nhưng **không thay thế nhau**.

## 14. Những mô hình ứng dụng thường gặp

### 14.1. Đăng nhập máy trạm hoặc miền doanh nghiệp

Hệ thống có thể dùng thẻ và chứng thư để xác thực người dùng khi đăng nhập máy tính doanh nghiệp. Ví dụ môi trường Windows domain có thể dùng **Kerberos với chứng thư X.509**; môi trường khác có cơ chế tương đương.

Điều cần kiểm tra: hỗ trợ reader/middleware, ánh xạ tài khoản, domain/CA trust, loại chứng thư, tình trạng thu hồi, cơ chế khóa khi rút thẻ và cách đăng nhập dự phòng. **Rút thẻ không tự động thu hồi mọi phiên hay khóa màn hình** trừ khi có chính sách tương ứng được cấu hình.

### 14.2. VPN hoặc cổng truy cập nội bộ

Một VPN có thể yêu cầu **chứng thư client từ thẻ** và PIN để kích hoạt khóa; gateway xác minh mTLS hoặc giao thức được hỗ trợ, sau đó áp chính sách nhóm/quyền.

Điều cần kiểm tra: xác minh trust chain và EKU phù hợp, thu hồi, binding với phiên, phân quyền theo tài khoản và hoạt động khi nhà cung cấp CRL/OCSP mất kết nối. Không coi “client có chứng thư” là điều kiện đủ để cấp mọi mạng/quyền.

### 14.3. Ký tài liệu và xác thực đăng nhập là hai mục đích khác nhau

Thẻ có thể dùng để ký tài liệu nhằm bảo đảm **người ký và tính toàn vẹn của văn bản**. Nhưng chữ ký tài liệu không tự chứng minh người đang đăng nhập vào dịch vụ theo yêu cầu MFA.

Một hệ thống không nên sử dụng khóa **digital signature** cho đăng nhập chỉ vì cả hai đều là chữ ký số. Chứng thư và khóa có mục đích, yêu cầu thao tác, điều kiện kích hoạt và quy trình phê duyệt khác nhau.

## 15. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân cần phân biệt | Hướng xử lý |
| --- | --- | --- |
| **Không thấy thẻ** | Đầu đọc, driver/middleware, kết nối, thẻ bị hỏng. | Kiểm tra thiết bị được phê duyệt, reader và hệ thống nhận thẻ. |
| **Có thẻ nhưng không thấy chứng thư phù hợp** | Sai slot/ứng dụng trên thẻ, chứng thư không có mục đích yêu cầu. | Kiểm tra đúng loại cert/Key Usage/EKU và phần mềm đọc thẻ. |
| **PIN sai hoặc thẻ bị khóa** | Nhầm PIN, đã vượt số lần thử, chính sách activation. | Ngừng đoán; dùng quy trình mở khóa/đặt lại có xác minh. |
| **Chứng thư không đáng tin** | Thiếu CA/intermediate hoặc trust store sai. | Kiểm tra trust chain theo chính sách, không thêm CA tùy ý để “cho chạy”. |
| **Chứng thư hết hạn** | Chưa gia hạn, chứng thư cũ vẫn nằm trên thẻ. | Cấp/gia hạn đúng quy trình và thử lại với chứng thư mới. |
| **Thu hồi không kiểm tra được** | CRL/OCSP gián đoạn, proxy/network sai. | Xử lý hạ tầng và quy tắc phản ứng lỗi đã phê duyệt. |
| **Chứng thư hợp lệ nhưng bị từ chối** | Sai ánh xạ tài khoản, mục đích, policy OID hoặc quyền. | Kiểm tra từng bước xác minh và authorization. |
| **Đăng nhập được nhưng rút thẻ vẫn còn phiên** | Chưa cấu hình chính sách khóa/đăng xuất khi rút thẻ. | Bổ sung kiểm soát phiên phù hợp; không coi là lỗi chứng thư. |
| **Một trình duyệt hoạt động, trình duyệt khác không** | Hỗ trợ mTLS, middleware, chọn chứng thư khác. | Kiểm tra môi trường client và đường xác thực đúng. |
| **Máy cá nhân chạy được nhưng qua proxy lại sai quyền** | Reverse proxy chuyển danh tính thiếu tin cậy hoặc ánh xạ sai. | Rà soát mTLS termination, header trust và bảo vệ đường nội bộ. |

Khi điều tra, không yêu cầu người dùng **gửi PIN, tệp chứa khóa riêng hoặc bản sao credential có thể dùng đăng nhập**. Có thể sử dụng thông tin chứng thư công khai đã được xử lý theo chính sách và log kỹ thuật phù hợp để xác định nguyên nhân.

## 16. Checklist nghiệm thu một phương thức thẻ + PIN

Dùng bảng kiểm sau khi đánh giá thiết kế hoặc chuẩn bị đưa phương thức xác thực vào hệ thống:

| Nhóm kiểm tra | Điều kiện đạt |
| --- | --- |
| **Đúng yếu tố** | Có chứng minh possession của khóa trên thẻ và **PIN/activation được xác minh** khi yêu cầu MFA, không chỉ nhìn thấy đầu đọc hoặc chứng thư. |
| **Bảo vệ khóa** | Khóa xác thực được sinh/cất giữ theo chính sách, không cho xuất nếu cần bảo đảm phần cứng; thuật toán và độ dài khóa được duyệt. |
| **Đúng chứng thư** | Xác nhận đúng chứng thư xác thực, mục đích `keyUsage`/`EKU` và policy OID thích hợp, không lấy nhầm chứng thư ký tài liệu. |
| **PKI tin cậy** | Chuỗi CA hợp lệ, chứng thư đúng thời hạn, trạng thái thu hồi có thể xác minh theo chính sách. |
| **Phiên mật mã** | Có proof of possession và challenge/phiên chống replay; yêu cầu chống phishing được đáp ứng qua giao thức phù hợp. |
| **Ánh xạ danh tính** | Chứng thư được liên kết tới tài khoản duy nhất theo quy tắc tin cậy; account còn hoạt động và quyền tối thiểu. |
| **PIN** | PIN không bị gửi cho verifier như mật khẩu thông thường; có giới hạn thử, bảo vệ nhập PIN, quy tắc activation và xử lý khóa thẻ. |
| **Thiết bị** | Đầu đọc/middleware/hệ điều hành được quản lý; bảo vệ endpoint và xác định rõ tác động khi rút thẻ. |
| **Vòng đời** | Cấp thẻ đúng người, lưu hồ sơ bàn giao, gia hạn, thu hồi khi mất/nghỉ việc và kiểm tra được chứng thư bị thu hồi thật sự bị từ chối. |
| **Dự phòng/khôi phục** | Có thẻ hoặc phương thức dự phòng phù hợp mức bảo đảm; reset PIN/thẻ cần xác minh danh tính và audit. |
| **Phiên truy cập** | Cookie/token có thời hạn và cơ chế thu hồi; thao tác đặc quyền có thể yêu cầu xác thực lại. |
| **Đường phụ** | Không có tài khoản/quy trình đăng nhập yếu hơn tự động vượt qua chính sách bắt buộc smart card MFA. |
| **Kiểm toán** | Ghi nhận phát hành, gia hạn, thu hồi, chứng thư được dùng và kết quả xác thực **mà không ghi PIN hoặc khóa riêng**. |

Một vài kiểm tra cần làm bằng chính **môi trường kiểm thử được cấp phép**, không chỉ đánh dấu trên tài liệu: thử dùng thẻ đã thu hồi, thẻ chưa kích hoạt PIN, chứng thư sai mục đích, tài khoản đã vô hiệu và yêu cầu đăng nhập qua proxy. Với thẻ vật lý mất, cần diễn tập quy trình thông báo–thu hồi–cấp lại và đánh giá thời gian lỗ hổng trước khi chứng thư bị chặn.

## 17. Tình huống thực hành và câu hỏi tự đánh giá

### Tình huống A – Thẻ bị đánh cắp nhưng PIN chưa lộ

Một nhân viên báo mất thẻ ngay trước giờ làm việc. Chứng thư còn hiệu lực ba tháng và người này có một phương thức dự phòng được quản lý.

**Câu hỏi:**

1. Vì sao kẻ tấn công chưa chắc đăng nhập được chỉ bằng thẻ?
2. Tại sao vẫn phải **thu hồi chứng thư** sớm thay vì đợi hết hạn?
3. Những phiên/token đã cấp trước đó có cần rà soát không?
4. Làm thế nào cho phép nhân viên làm việc tiếp mà không tự bỏ MFA?

**Gợi ý:** PIN và cơ chế khóa khi nhập sai là rào cản, nhưng thẻ mất vẫn là sự cố possession; xử lý credential, phiên và phương thức dự phòng phải theo quy trình.

### Tình huống B – Chứng thư công khai bị sao chép

Một người gửi cho bộ phận IT bản `.cer` của đồng nghiệp và yêu cầu được đăng nhập với danh tính trong chứng thư đó.

**Câu hỏi:**

1. Vì sao `.cer` thường không chứa bí mật cần thiết để ký?
2. Verifier cần yêu cầu bằng chứng gì bên cạnh việc kiểm tra chuỗi CA?
3. Vì sao một tệp `.p12` có khóa riêng phải được quản lý khác với `.cer`?
4. Nếu ứng dụng chỉ kiểm tra tên trong `Subject`, điều gì có thể xảy ra?

**Gợi ý:** chứng thư chứa khóa công khai và thuộc tính; proof of possession, mapping tài khoản và phân quyền là những kiểm tra riêng.

### Tình huống C – Mất kết nối kiểm tra thu hồi

Một gateway VPN vẫn đọc được chứng thư và kiểm tra được chữ ký, nhưng máy chủ OCSP đang không đáp ứng.

**Câu hỏi:**

1. Verifier đã biết chắc chứng thư không bị thu hồi chưa?
2. Chính sách **fail open/fail closed** ảnh hưởng bảo mật và khả năng sẵn sàng ra sao?
3. Có thể dùng CRL còn đủ mới hoặc tuyến OCSP dự phòng theo chính sách không?
4. Đội vận hành cần thu thập metric/cảnh báo gì?

**Gợi ý:** không thay đổi chính sách trong lúc sự cố mà không có phê duyệt; kiểm tra tính mới và nguồn của thông tin thu hồi.

### Tình huống D – Thẻ PKI hay passkey?

Một tổ chức đang dùng thẻ PIV cho máy trạm, nhưng muốn cho nhân viên truy cập một dịch vụ web mới bằng trình duyệt trên điện thoại.

Hãy so sánh **giữ PKI smart card qua client-authenticated TLS** với **đăng ký FIDO2/WebAuthn passkey** theo các chiều: phần cứng/tính tương thích, cấp phát credential, identity binding, user verification, channel/name binding, thu hồi, thiết bị dự phòng và quản trị phiên. Không mặc định một bên mạnh hơn trong mọi hệ thống.

### Bài thực hành không dùng thông tin thật

Lập một **bảng quy trình xác thực giả định** với các vai trò: người dùng, thẻ, đầu đọc, dịch vụ PKI và ứng dụng. Vẽ từ lúc cấp phát đến lúc xác minh đăng nhập, đánh dấu:

- Dữ liệu nào **công khai**: chứng thư, public key và một số metadata.
- Dữ liệu nào phải bảo vệ: private key, PIN và thông tin cấp phát nhạy cảm.
- Bước nào chứng minh **quyền giữ khóa riêng**.
- Bước nào kiểm tra **chứng thư/thu hồi** và **ánh xạ tài khoản**.
- Cơ chế nào ngăn phát lại chữ ký và ngăn truy cập qua một trang giả.
- Khi mất thẻ hoặc nghỉ việc, **những bước nào cần thu hồi**.

Không nhập, ghi lại hoặc chia sẻ **PIN, private key, tệp `.p12` chứa khóa, thông tin khôi phục hay cookie phiên của người thật**. Đây là bài đánh giá thiết kế, không phải hướng dẫn truy cập một hệ thống chưa được phép.

### Câu hỏi ôn tập

1. Thẻ thông minh, chứng thư X.509, public key và private key khác nhau thế nào?
2. Vì sao “thẻ + PIN” có thể là MFA dù người dùng chỉ dùng một phương tiện?
3. PIN kích hoạt thẻ khác mật khẩu gửi tới máy chủ để xác minh ra sao?
4. Vì sao chỉ có bản `.cer` chưa đủ để mạo danh người có khóa riêng?
5. Một verifier cần kiểm tra gì ngoài việc chữ ký hợp lệ?
6. `Key Usage`, `EKU` và `certificatePolicies` có vai trò gì?
7. Tại sao thẻ PIV có card authentication key không đòi PIN không nên bị nhầm với PKI-AUTH của chủ thẻ?
8. Client-authenticated TLS và WebAuthn chống phishing qua các cơ chế ràng buộc khác nhau thế nào?
9. Nếu khóa riêng không xuất được, malware trên máy trạm còn có thể gây rủi ro gì?
10. Vì sao thẻ vẫn còn hạn có thể phải bị từ chối đăng nhập?
11. Tại sao rút thẻ không tự đồng nghĩa mọi phiên đăng nhập đã được thu hồi?
12. Những kiểm soát nào cần có trong quy trình reset PIN, thay thẻ hoặc cấp thẻ dự phòng?
13. Có thể kết luận tự động đạt AAL3 chỉ vì thẻ có PIN và chứng thư được CA ký không?

## 18. Tài liệu tham khảo chính thức và kết luận

Các nguồn chuẩn dưới đây nên được tra theo phiên bản tổ chức áp dụng khi xây dựng chính sách thực tế:

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): multi-factor cryptographic authenticator, activation secret, phishing resistance, mức bảo đảm và quản lý authenticator.
- [NIST SP 800-63B – Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): yêu cầu cụ thể đối với khóa mật mã, PIN kích hoạt, giao thức và các cơ chế ràng buộc chống phishing.
- [NIST FIPS 201-3 – Personal Identity Verification](https://pages.nist.gov/FIPS201/FIPS201.html): kiến trúc thẻ PIV, khóa/chứng thư, PIN và vòng đời cấp phát.
- [NIST FIPS 201 – PIV Cardholder Authentication](https://pages.nist.gov/FIPS201/authentication/): mô tả PKI-AUTH, PKI-CAK, kiểm tra chứng thư, kích hoạt thẻ và chữ ký challenge.
- [IETF RFC 5280 – Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://datatracker.ietf.org/doc/html/rfc5280): đường dẫn chứng thư, trường X.509 và xử lý CRL.
- [IETF RFC 8446 – TLS 1.3](https://datatracker.ietf.org/doc/html/rfc8446): giao thức TLS, bao gồm xác thực client bằng chứng thư.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): xác thực khóa công khai và ràng buộc với RP ID/origin để so sánh với cơ chế smart card.
- [Microsoft Learn – Smart cards](https://learn.microsoft.com/en-us/windows/security/identity-protection/smart-cards/smart-card-windows-smart-card-technical-reference): ví dụ triển khai smart card logon và sự khác nhau giữa các cơ chế trong môi trường máy trạm.

**Ghi nhớ:** **chứng thư số không phải khóa bí mật, PIN không phải OTP và bản thân việc cắm thẻ chưa đủ để chứng minh MFA**. Một phương thức thẻ + PIN đáng tin phải xác minh việc giữ **khóa riêng** và kích hoạt bằng **PIN**, kiểm tra **chuỗi CA – mục đích – thời hạn – thu hồi – danh tính**, dùng giao thức có **ràng buộc phiên và chống replay**, đồng thời bảo vệ **quy trình cấp phát, phục hồi và phiên đã cấp**.

Một hệ thống thực sự an toàn không dừng ở câu hỏi **“thẻ và PIN có đúng không?”** mà còn hỏi: **“khóa được bảo vệ thế nào, hệ thống tin CA nào, có phát hiện thẻ bị thu hồi không, và nếu mất thẻ hoặc phiên bị chiếm thì đường xử lý có giữ được mức bảo đảm mong muốn không?”**
