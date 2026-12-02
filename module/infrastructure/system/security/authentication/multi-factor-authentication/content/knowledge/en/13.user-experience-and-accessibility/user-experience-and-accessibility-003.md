# Phương án cho người không có điện thoại thông minh hoặc kết nối mạng

## 1. Bài toán: MFA không nên đồng nghĩa với “phải có smartphone”

Một cơ quan yêu cầu nhân viên bật xác thực đa yếu tố (Multi-Factor Authentication — **MFA**) trước khi vào hệ thống. Luồng đăng nhập mặc định gửi thông báo phê duyệt đến ứng dụng trên điện thoại thông minh. Nhưng một số người chỉ có điện thoại cơ bản, một số không sở hữu điện thoại, người khác làm việc ở khu vực không có sóng di động; nhóm vận hành tại nhà máy còn phải sử dụng thiết bị trong mạng tách biệt với Internet.

Nếu chỉ có một lựa chọn “mở ứng dụng trên smartphone”, người dùng hợp lệ có thể bị loại khỏi dịch vụ. Nếu đội hỗ trợ giải quyết bằng cách **tắt MFA cho nhóm đó**, tổ chức lại tạo ra đường truy cập yếu hơn đúng với những người thường gặp khó khăn nhất.

Giải pháp là **thiết kế nhiều phương thức xác thực đủ bảo đảm**, tương thích với điều kiện thiết bị và kết nối, thay vì coi smartphone là một yếu tố bắt buộc. Có thể dùng **khóa bảo mật FIDO2 cắm USB**, **thẻ thông minh với PIN**, **token OTP phần cứng hiển thị mã** hoặc **authenticator tích hợp trên máy tính**; với hệ thống thực sự cách ly, cần mô hình xác thực cục bộ được thiết kế riêng.

Bài thuộc chương **Trải nghiệm và khả năng tiếp cận**, module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là **bảo mật xác thực chung**, không phụ thuộc ngôn ngữ lập trình, framework hay nhà cung cấp cụ thể.

**Kết thúc bài học, bạn có thể:**

1. Phân biệt “không có smartphone”, “không có Internet trên điện thoại”, “không có sóng di động” và “dịch vụ xác thực hoàn toàn ngoại tuyến”.
2. Đánh giá FIDO2 security key, authenticator nền tảng, smartcard và token TOTP/HOTP phần cứng trong từng hoàn cảnh.
3. Chỉ ra thành phần nào cần **kết nối với verifier** ngay cả khi authenticator tự hoạt động ngoại tuyến.
4. Chọn phương thức đáp ứng MFA, mức bảo đảm và yêu cầu chống phishing thay vì chỉ chọn phương thức dễ thao tác.
5. Thiết kế đăng ký, phân phát, sử dụng, dự phòng và khôi phục không phụ thuộc vào smartphone.
6. Đưa khả năng tiếp cận cho người dùng bàn phím, công nghệ hỗ trợ, giới hạn thị lực/vận động vào luồng đăng nhập.
7. Xây dựng chính sách hoạt động khi mất kết nối nhưng không mặc định **bỏ qua MFA**.
8. Kiểm thử các luồng thật, gồm thiết bị hỏng, mạng yếu, mất toàn bộ phương thức và đường đăng nhập dự phòng.

> **Nguyên tắc:** “Không cần mạng trên authenticator” **khác** “không cần kết nối tới dịch vụ xác minh”. Một token TOTP tạo mã khi không có Internet, nhưng máy chủ vẫn phải kiểm tra mã. Một khóa FIDO2 không cần SIM hay Internet riêng, nhưng lần đăng nhập web thông thường vẫn cần client trao đổi challenge và assertion với Relying Party (RP).

## 2. Chẩn đoán đúng kiểu thiếu thiết bị và kết nối

Đừng hỏi chung chung “người dùng có online không?”; hãy xác định **điểm nào trong chuỗi đang thiếu khả năng kết nối**.

| Hoàn cảnh | Vẫn có thể hoạt động | Hướng giải pháp phù hợp |
| --- | --- | --- |
| **Không sở hữu smartphone** nhưng có máy tính kết nối dịch vụ | Trình duyệt, USB, bàn phím, mạng tới RP/IdP | Khóa FIDO2 USB, thẻ thông minh, token OTP phần cứng, authenticator nền tảng nếu có |
| **Có máy tính và Internet**, nhưng điện thoại không có dữ liệu di động | Trình duyệt đến RP; có thể có Wi-Fi hoặc không dùng điện thoại | Khóa FIDO2 hoặc token OTP hiển thị mã, không phụ thuộc push |
| **Chỉ có điện thoại cơ bản**, có sóng thoại/SMS | Cuộc gọi/SMS qua mạng di động; dịch vụ vẫn online | Có thể xem SMS/voice theo chính sách hạn chế, nhưng ưu tiên phương thức mạnh hơn nếu khả thi |
| **Không có sóng di động** nhưng máy tính có mạng nội bộ/Internet | Máy tính đến hệ thống xác thực, không có SMS/voice | Khóa FIDO2, smartcard, token OTP phần cứng |
| **Máy người dùng tạm mất Internet**, dịch vụ ở xa vẫn online | Authenticator có thể tạo mã/ký cục bộ, nhưng máy không gửi được bằng chứng | Không thể hoàn tất **đăng nhập trực tuyến mới** cho tới khi có đường liên lạc; cân nhắc phiên đã xác thực còn hợp lệ hoặc mô hình offline được phê duyệt |
| **Mạng nội bộ có dịch vụ xác thực cục bộ**, không ra Internet | Client đến RP/IdP nội bộ | Có thể xác thực FIDO2/smartcard/token qua verifier nội bộ nếu được triển khai đúng |
| **Hệ thống cách ly hoàn toàn, không liên hệ được IdP trung tâm** | Chỉ còn verifier, khóa, trạng thái và policy cục bộ nếu đã chuẩn bị | Cần **kiến trúc offline authentication riêng**, khóa cục bộ/PKI, giới hạn quyền/thời hạn, cơ chế thu hồi và kiểm toán phù hợp |
| **Không thể dùng một thiết bị/phương thức vì khuyết tật hoặc hoàn cảnh cá nhân** | Có thể dùng bàn phím, reader, thiết bị hỗ trợ hoặc quy trình khác | Cung cấp phương án tương đương về bảo mật và tiếp cận được; không buộc quét mặt/chạm nút duy nhất |

### 2.1. Bốn câu hỏi kiểm tra đầu tiên

1. **Người dùng có thiết bị đầu cuối nào?** Máy tính cá nhân, máy dùng chung, máy kiosk, điện thoại cơ bản hay thiết bị chuyên dụng?
2. **Thiết bị đầu cuối nối được đến đâu?** Internet, IdP qua VPN, RP trong mạng nội bộ, hay không có bất kỳ đường truyền nào?
3. **Thiết bị xác thực cần những gì?** Cổng USB-A/USB-C, NFC reader, smartcard reader, màn hình để nhập mã, PIN hoặc công nghệ hỗ trợ?
4. **Tài nguyên yêu cầu bảo đảm gì?** Xem thông tin cơ bản, dữ liệu nhạy cảm, truy cập tài khoản quản trị hay hệ thống thiết yếu?

Nếu không trả lời được cả bốn, một phương thức có thể được ghi là “hỗ trợ offline” trong tài liệu sản phẩm nhưng **không hoạt động trên thiết bị thực** hoặc không đáp ứng chính sách bảo mật.

## 3. Thiết bị chỉ là phương tiện: MFA vẫn dựa trên yếu tố và bằng chứng

MFA yêu cầu xác minh **ít nhất hai loại yếu tố** theo phương thức và mức bảo đảm phù hợp. Những loại yếu tố thường gặp là:

| Loại yếu tố | Ví dụ | Điều kiện quan trọng |
| --- | --- | --- |
| **Kiến thức — something you know** | Mật khẩu, PIN được verifier/authenticator kiểm tra | Hai mật khẩu/PIN độc lập vẫn thường cùng loại kiến thức |
| **Sở hữu/kiểm soát — something you have** | Khóa bảo mật chứa private key, smartcard, token OTP đã đăng ký | Phải chứng minh quyền kiểm soát authenticator, không chỉ biết số sê-ri |
| **Sinh trắc — something you are** | Vân tay/khuôn mặt được kiểm tra bằng quy trình phù hợp | Trong mô hình NIST, sinh trắc được dùng cùng authenticator vật lý, không tự là một authenticator độc lập |

**Smartphone không phải một loại yếu tố.** Nó chỉ là một phương tiện có thể chứa authenticator, nhận SMS hoặc chạy ứng dụng push. Thiếu smartphone **không đồng nghĩa không thể dùng yếu tố sở hữu**: một khóa USB hay thẻ thông minh vẫn có thể là authenticator vật lý.

### 3.1. Các cấu hình thường gây nhầm

- **Mật khẩu + khóa FIDO2 chỉ yêu cầu chạm:** có thể là kiến thức + sở hữu nếu cả hai bằng chứng được xác minh đúng.
- **Khóa FIDO2 yêu cầu PIN cục bộ, có User Verification (UV) được verifier kiểm tra:** có thể là *multi-factor cryptographic authenticator*; không cần smartphone để đạt được trải nghiệm này.
- **Mật khẩu + mã từ token TOTP vật lý:** có thể là MFA kiến thức + sở hữu, nhưng mã nhập tay **không tự chống phishing**.
- **Hai mã được gửi tới cùng hộp thư:** không tự tạo hai loại yếu tố độc lập và còn phụ thuộc an toàn của hộp thư.
- **Chứng chỉ thiết bị đã cài trên máy dùng chung:** chứng minh quyền sử dụng khóa thiết bị theo cơ chế thực tế, không tự chứng minh **người đang ngồi trước máy** đã được xác thực đa yếu tố.

**Authentication Assurance Level (AAL)** còn phụ thuộc loại authenticator, khả năng bảo vệ khóa/bí mật, giao thức, user verification, quản lý vòng đời và chính sách phiên. Không kết luận “đạt AAL2/AAL3” chỉ vì người dùng mang một vật dụng hoặc chỉ vì có hai bước giao diện.

## 4. Bản đồ lựa chọn nhanh theo hoàn cảnh

```mermaid
flowchart TD
    A["Người dùng cần MFA, không có smartphone hoặc kết nối"] --> B{"Client có thể liên hệ verifier/RP?"}
    B -- "Có: Internet hoặc mạng nội bộ" --> C{"Có cổng/reader và authenticator phù hợp?"}
    C -- "USB/NFC tương thích" --> D["Ưu tiên khóa FIDO2 + PIN/UV hoặc yếu tố bổ sung"]
    C -- "Smartcard reader" --> E["Smartcard / PKI + PIN và chính sách chứng chỉ"]
    C -- "Không có reader" --> F{"Có thể nhập mã trên client?"}
    F -- "Có" --> G["Hardware TOTP/HOTP; cân nhắc phishing và đồng bộ"]
    F -- "Không" --> H["Thiết kế phương thức trợ năng/đổi client hoặc đường hỗ trợ"]
    B -- "Không liên hệ được verifier" --> I{"Có hệ thống xác thực cục bộ đã được thiết kế?"}
    I -- "Có" --> J["Áp offline policy, verifier/khóa cục bộ, thời hạn và thu hồi"]
    I -- "Không" --> K["Không cấp quyền mới bằng cách bỏ MFA; khôi phục kết nối hoặc quy trình giới hạn"]
```

Sơ đồ **không xếp thứ hạng assurance tuyệt đối**. Một FIDO2 key không có UV và một thẻ thông minh không yêu cầu PIN có tính chất khác với phiên bản có UV/PIN. Trong mọi trường hợp, chính sách của tài nguyên và thiết bị thực tế mới quyết định lựa chọn có hợp lệ hay không.

## 5. Khóa bảo mật FIDO2: phương án mạnh không cần điện thoại

Một **roaming authenticator** hỗ trợ FIDO2/WebAuthn thường là khóa cắm USB hoặc hỗ trợ NFC. Khóa quản lý private key; dịch vụ lưu public key đã đăng ký. Khi đăng nhập, máy tính và RP trao đổi **challenge**, authenticator ký dữ liệu theo giao thức và RP xác minh chữ ký, origin, RP ID và chính sách liên quan.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Máy tính / Trình duyệt
    participant K as Khóa FIDO2
    participant R as RP / Verifier
    U->>C: Mở trang đăng nhập của dịch vụ
    C->>R: Yêu cầu đăng nhập
    R-->>C: Challenge mới và RP context
    C->>K: Yêu cầu sử dụng credential của RP
    U->>K: Chạm, nhập PIN nếu được yêu cầu
    K-->>C: WebAuthn assertion có chữ ký
    C->>R: Gửi assertion
    R->>R: Kiểm tra challenge, origin, RP ID, chữ ký, UP/UV, tài khoản
    R-->>C: Chỉ cấp phiên khi đạt policy
```

### 5.1. Điều gì thực sự hoạt động ngoại tuyến?

**Khóa FIDO2 không cần SIM, ứng dụng smartphone hoặc kết nối Internet riêng.** Nó nhận yêu cầu từ client qua USB/NFC và sử dụng private key cục bộ. Nhưng trong **đăng nhập web thông thường**, máy tính vẫn cần trao đổi với **RP/verifier** để nhận challenge và gửi kết quả.

Vì vậy:

- **Không có smartphone, PC có mạng:** phù hợp.
- **Không có sóng di động, PC vào được RP nội bộ:** vẫn có thể phù hợp.
- **PC không liên hệ được RP/IdP nào:** không thể tự hoàn thành đăng nhập web trực tuyến mới chỉ nhờ cắm khóa.

### 5.2. Chạm khóa, PIN và số yếu tố

Một cú chạm thường thể hiện **User Presence (UP)**; nó **không mặc định** đồng nghĩa đã xác minh đúng người dùng. **User Verification (UV)** có thể được thực hiện qua PIN hoặc sinh trắc cục bộ bởi authenticator phù hợp. Verifier phải kiểm tra cờ/thuộc tính UV theo chính sách, không suy từ việc client hiện một màn hình “xác minh”.

Ví dụ, một khóa FIDO2 có **PIN và UV đúng** có thể cung cấp multi-factor cryptographic authentication; nếu khóa chỉ cần chạm, hệ thống có thể yêu cầu thêm **mật khẩu độc lập** để có hai loại yếu tố khi chính sách đòi MFA.

### 5.3. Yêu cầu về triển khai và trợ năng

- Kiểm tra khóa phù hợp **USB-A/USB-C**, trình duyệt, hệ điều hành và giao thức của RP; nếu chỉ có NFC thì **client phải có đầu đọc NFC**.
- Xác định nơi người dùng nhập PIN, vị trí cổng cắm và khả năng sử dụng với thiết bị hỗ trợ.
- Tránh quy trình phụ thuộc duy nhất vào **điện thoại quét QR**; một số luồng passkey qua thiết bị khác (*cross-device*) cần điện thoại, không phù hợp mọi người.
- Đăng ký ít nhất một **phương thức dự phòng** theo rủi ro và điều kiện người dùng.
- Nếu dùng khóa cho tài khoản đặc quyền, thẩm định mức bảo vệ private key, tính xuất được, UV và yêu cầu assurance; không coi mọi mẫu khóa là AAL3.

**Ưu điểm nổi bật:** khi WebAuthn được kiểm tra đúng, assertion có ràng buộc với dịch vụ, giúp chống phishing tốt hơn mã OTP nhập tay. **Giới hạn:** cần tương thích client/RP, phân phát khóa vật lý, xử lý mất khóa/PIN và tránh dùng chung authenticator trái chính sách.

## 6. Token TOTP/HOTP phần cứng: tạo mã không cần Internet

Một **hardware OTP token** có màn hình hoặc nút tạo mã là phương án khi người dùng không có smartphone nhưng có thể **nhập mã trên máy tính hoặc thiết bị đầu cuối**.

| Phương thức | Cách tạo mã | Điểm cần xử lý |
| --- | --- | --- |
| **TOTP** | Mã dựa trên secret đã đăng ký và bước thời gian | Đồng hồ token và verifier phải đủ đồng bộ; mã chỉ được chấp nhận trong cửa sổ hạn chế |
| **HOTP** | Mã dựa trên secret và bộ đếm | Counter có thể lệch nếu bấm tạo mã nhiều lần; quy trình đồng bộ lại phải an toàn |

### 6.1. Phân biệt token và verifier

```text
Token TOTP/HOTP phần cứng:
    Có secret đã được cấp phát
    -> Tự tính mã cục bộ
    -> Không cần Internet hoặc sóng di động

Máy tính / cổng đăng nhập:
    Người dùng nhập mã
    -> Phải đưa mã đến verifier đang hoạt động

Verifier:
    Kiểm tra mã theo secret và policy
    -> Áp hạn dùng, chống phát lại, rate limit
    -> Chỉ đánh dấu yếu tố sở hữu thành công khi mã hợp lệ
```

Token có thể sinh mã **ngoại tuyến** nhưng dịch vụ **không thể kiểm tra mã từ xa nếu hoàn toàn không liên hệ được verifier**. Trong mạng cách ly, vẫn có thể sử dụng TOTP/HOTP nếu tổ chức **đặt verifier phù hợp trong mạng nội bộ** và bảo vệ secret/trạng thái.

### 6.2. Các yêu cầu bảo mật không được bỏ qua

1. **Provisioning:** liên kết đúng token/seed với tài khoản; không phân phát seed qua email hoặc ticket không được bảo vệ.
2. **Bảo vệ secret ở verifier:** seed là bí mật dùng để kiểm tra, cần hạn chế quyền, bảo vệ khi lưu và không xuất vào log.
3. **Rate limiting:** mã ngắn có thể bị đoán khi thử trực tuyến; giới hạn theo authenticator/tài khoản, không chỉ IP.
4. **Single-use:** một mã đã được chấp nhận không được dùng lại trong khoảng hiệu lực theo chính sách; cần trạng thái nguyên tử trên các verifier.
5. **Đồng bộ:** TOTP cần kiểm soát clock drift; HOTP cần xử lý counter và giới hạn look-ahead, không cho thử vô hạn.
6. **Thu hồi:** khi mất token hoặc nghi lộ secret, verifier phải vô hiệu phương thức và đánh giá các phiên liên quan.

**TOTP/HOTP nhập tay không tự chống phishing.** Kẻ gian có thể dụ người dùng nhập mã vào giao diện giả rồi chuyển tiếp khi mã còn hiệu lực. Vì vậy, với quản trị hệ thống nhạy cảm, nên ưu tiên phương thức mật mã ràng buộc với dịch vụ nếu khả thi.

### 6.3. Trợ năng của token hiển thị mã

Token màn hình nhỏ có thể gây khó khăn với người có thị lực yếu, giảm độ khéo tay hoặc khó đọc mã trong thời gian ngắn. Cần kiểm tra kích thước chữ, tương phản, thao tác bấm, thời gian còn hạn và **phương thức thay thế có bảo đảm tương đương**. Không buộc mọi người phải đọc sáu chữ số từ một màn hình không thể tiếp cận được.

## 7. Smartcard/PIV và chứng chỉ: không phụ thuộc smartphone

Trong doanh nghiệp, trường học hoặc cơ quan có quản lý thiết bị, **thẻ thông minh** với private key bảo vệ trên thẻ có thể tham gia xác thực dựa trên **PKI/chứng chỉ số**. Người dùng cắm thẻ vào reader và nhập **PIN được kiểm tra trong kiến trúc thẻ/authenticator phù hợp** trước khi sử dụng khóa.

### 7.1. Mô hình chứng minh

```text
Người dùng + Smartcard + PIN
   -> Thiết bị đầu cuối yêu cầu sử dụng private key
   -> Thẻ thực hiện phép mật mã/chữ ký theo giao thức
   -> Verifier kiểm tra chứng chỉ, chain trust, identity binding
   -> Kiểm tra trạng thái thu hồi, mục đích sử dụng, policy
   -> Cấp quyền nếu bảo đảm và quyền tài nguyên đều đạt
```

Việc biết PIN mà **không có thẻ** không đủ dùng private key. Việc có thẻ mà **không thể vượt qua cơ chế PIN/activation** có thể không đủ sử dụng khóa. Khi thỏa mãn các điều kiện của authenticator và chính sách, đây có thể là cơ sở cho multi-factor cryptographic authentication.

### 7.2. Điều kiện vận hành

- Máy cần có **reader**, driver/middleware phù hợp và cổng giao tiếp tương thích.
- Chứng chỉ phải do **CA tin cậy** cấp đúng tài khoản/chủ thể, còn hạn và phù hợp mục đích.
- Kiểm tra **chuỗi chứng chỉ, hostname/danh tính bên xác minh khi áp dụng, revocation** và authorization; không chỉ kiểm tra chữ ký đúng.
- Với thiết bị dùng chung, thiết lập chính sách **rút thẻ/khóa màn hình**, vòng đời PIN và không để session tiếp tục vô hạn.
- Có quy trình **thay thẻ, khóa PIN, cấp lại và thu hồi** được bảo vệ.

### 7.3. Khi không có mạng để kiểm tra thu hồi

Một smartcard vẫn có thể ký cục bộ, nhưng hệ thống cần quyết định **chứng chỉ còn được tin cậy không**. Kiểm tra trạng thái thu hồi trực tuyến như OCSP có thể không khả dụng; danh sách thu hồi (CRL) đã tải trước có thể **bị cũ**.

Thiết kế offline phải quy định: dữ liệu thu hồi được cập nhật như thế nào, thời hạn tối đa chấp nhận bản cache, phản ứng khi vượt hạn và quyền nào vẫn được phép. **Không mặc định bỏ qua kiểm tra thu hồi khi mất mạng**, đặc biệt với quyền quản trị. Các quyết định offline có thể phải giới hạn phạm vi và thời gian.

**Không đồng nhất chứng chỉ máy với MFA người dùng.** Một chứng chỉ tự động trên laptop có thể xác thực thiết bị; cần đánh giá liệu nó có được ràng buộc với **đúng người dùng**, có yêu cầu PIN/UV hoặc yếu tố bổ sung hay không.

## 8. Authenticator tích hợp trên máy tính: không cần điện thoại riêng

Một máy tính có thể có **platform authenticator** gắn với phần cứng, hỗ trợ tạo và dùng credential mật mã qua hệ điều hành/trình duyệt. Người dùng có thể kích hoạt bằng **PIN cục bộ hoặc sinh trắc** và đăng nhập bằng passkey/credential tương ứng.

**Lợi ích:** không phải mua điện thoại hay mang thêm token trong mọi hoàn cảnh; có thể hỗ trợ bàn phím, sinh trắc và công cụ tiếp cận của hệ điều hành. **Giới hạn:** phụ thuộc cấu hình máy, khả năng bảo vệ private key, tài khoản hệ điều hành và cơ chế khôi phục.

Các câu hỏi cần thẩm định:

- Credential **gắn thiết bị** hay có thể **đồng bộ** giữa thiết bị? Đồng bộ có phụ thuộc tài khoản đám mây và khả năng kết nối không?
- Verifier có thực sự kiểm tra **UV** nếu policy yêu cầu hay không?
- Máy là tài sản cá nhân hay **kiosk/máy dùng chung**? Có tách user profiles, credential stores và khóa phiên đúng không?
- Khi mất máy, credential được thu hồi tại RP như thế nào và người dùng dùng authenticator dự phòng nào?
- Máy có chạy được khi offline cục bộ không, và trong lúc đó **dịch vụ cần liên hệ verifier nào**?

**Passkey đồng bộ** và **passkey gắn thiết bị** đều sử dụng bằng chứng khóa công khai khi xác thực; nhưng tính xuất được, tính sẵn sàng khi đổi máy và mức assurance cần đánh giá riêng. Không coi việc “có passkey” là bằng chứng thỏa mọi yêu cầu AAL.

## 9. Điện thoại cơ bản, SMS, cuộc gọi thoại và email: phương án có điều kiện

Người không có smartphone **vẫn có thể có điện thoại cơ bản** nhận SMS hoặc cuộc gọi. Nhưng việc không có điện thoại thông minh **không biện minh để xem SMS/voice có cùng bảo đảm** với khóa mật mã.

| Phương án | Cần gì? | Điểm mạnh thực dụng | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **SMS OTP tới điện thoại cơ bản** | Có sóng di động, SIM còn hoạt động | Không cần Internet dữ liệu hoặc ứng dụng | SIM swap, chuyển số, chuyển tiếp mã, phishing; PSTN OOB có các hạn chế theo NIST |
| **Voice OTP tới điện thoại cơ bản/đường cố định** | Có kết nối thoại hoạt động | Có thể dùng khi không đọc được SMS trên thiết bị nào đó | Chuyển hướng cuộc gọi, voicemail, lừa đảo; không phù hợp mọi người dùng |
| **Email OTP** | Có kết nối đến mailbox/thiết bị đọc thư | Có thể không cần smartphone nếu dùng PC | Hộp thư có thể bị chiếm, email cần mạng, không mặc nhiên là yếu tố độc lập |
| **Push trên app** | Smartphone/tablet có app, mạng tới dịch vụ push | Tiện lợi ở môi trường hỗ trợ | Không khả dụng khi không có thiết bị/app/kết nối; MFA fatigue |

### 9.1. Phân biệt không có Internet với không có sóng

- **Không có Internet di động**, nhưng điện thoại vẫn có sóng SMS/voice: mã SMS hoặc cuộc gọi **có thể hoạt động** nếu kênh được chính sách cho phép.
- **Không có sóng di động**, kể cả SMS/voice: gửi mã qua mạng di động sẽ **không tới nơi**; không nên yêu cầu người dùng thử mãi.
- **Có mạng trên PC nhưng không có điện thoại:** SMS/push hoàn toàn không giải quyết được nhu cầu; dùng phương án phần cứng hoặc platform authenticator.

### 9.2. Khi buộc phải dùng kênh PSTN

NIST SP 800-63B coi xác thực ngoài băng dùng **PSTN** là một phương thức có **hạn chế sử dụng**. Nếu chính sách áp dụng cho phép, cần đánh giá các yếu tố như thay số, chuyển SIM, rủi ro chiếm kênh, xác minh số đã đăng ký, rate limit và chống gửi mã hàng loạt. Không dùng **số mới vừa nhập** để tự xác nhận quyền thay MFA của tài khoản cũ.

Đặc biệt với **quyền đặc biệt hoặc yêu cầu chống phishing**, nên cung cấp khóa FIDO2/smartcard hoặc phương thức được phê duyệt khác; không cho kênh yếu trở thành **fallback tự động** để bỏ qua yêu cầu mạnh hơn.

### 9.3. Không biến hỗ trợ qua điện thoại thành yếu tố xác thực giả

Việc nhân viên nói qua điện thoại “tôi đã nhận ra giọng của anh/chị” không tự tương đương một yếu tố sinh trắc được kiểm tra theo tiêu chuẩn. Số gọi đến, mã nhân viên, ngày sinh và địa chỉ dễ bị giả mạo hoặc thu thập. Nếu người dùng không có phương thức khả dụng, phải có **quy trình khôi phục được bảo vệ**, không đơn giản tắt MFA bằng lời hứa.

## 10. Ba mức “ngoại tuyến”: tuyệt đối không nhầm lẫn

### Mức 1 — Authenticator ngoại tuyến, RP/verifier trực tuyến

**Ví dụ:** Người dùng cắm khóa FIDO2 hoặc đọc mã từ token TOTP; máy tính kết nối dịch vụ. Đây là trường hợp phổ biến nhất khi mô tả “MFA không cần Internet trên điện thoại”.

- FIDO2: khóa ký cục bộ, client gửi assertion để RP xác minh.
- TOTP: token tạo mã cục bộ, verifier kiểm tra mã theo secret.
- Smartcard: private key ký cục bộ, hệ thống nhận/chứng thực bằng chứng theo giao thức.

**Kết luận:** có thể dùng MFA mạnh **không cần smartphone**.

### Mức 2 — RP/IdP nội bộ có mạng, không có Internet công cộng

**Ví dụ:** Máy trạm trong một nhà máy kết nối được IdP nội bộ và ứng dụng nội bộ, nhưng toàn bộ mạng bị chặn Internet.

- Có thể triển khai **WebAuthn/FIDO2** nếu client có thể liên lạc với RP được phục vụ trong ngữ cảnh bảo mật/giao thức phù hợp; việc triển khai web cần nguồn gốc tin cậy và HTTPS theo yêu cầu.
- Có thể dùng verifier TOTP/HOTP **nội bộ**, giữ bí mật và trạng thái một lần ở nơi có thẩm quyền.
- Có thể dùng smartcard và PKI nội bộ, kèm quy trình kiểm tra chứng chỉ/thu hồi.

**Kết luận:** không cần Internet công cộng **không đồng nghĩa hệ thống xác thực đã offline hoàn toàn**; verifier nội bộ vẫn hoạt động và trả quyết định.

### Mức 3 — Không có bất kỳ đường liên lạc nào tới verifier có thẩm quyền

**Ví dụ:** Máy công nghiệp hoặc trạm từ xa mất kết nối với toàn bộ IdP/RP trung tâm. Không có server nội bộ đã triển khai phương thức xác minh và lưu trạng thái.

Trong trường hợp này, **không thể dùng cùng quy trình đăng nhập trực tuyến bình thường mà chỉ “bỏ qua bước kiểm tra mạng”**. Nếu cần quyền mới khi cách ly, tổ chức phải thiết kế **offline authentication/authorization riêng** từ trước:

1. Xác định **verifier cục bộ hoặc phần cứng tin cậy** nào có thể kiểm tra bằng chứng.
2. Provision trước danh tính, public keys/certificates hoặc các secret cần thiết một cách an toàn.
3. Quy định **quyền truy cập ngoại tuyến tối thiểu**, phạm vi thiết bị, điều kiện và thời hạn.
4. Kiểm soát đồng hồ, trạng thái phiên, khóa cục bộ và giới hạn dùng lại bằng chứng.
5. Có chiến lược cho **thu hồi bị trễ**, đồng bộ chính sách và nhật ký khi nối lại.
6. Chỉ chấp nhận rủi ro ngoại tuyến theo quyết định có thẩm quyền; quyền đặc biệt có thể cần **fail-closed**.

Không nên lưu **một mã mở khóa tĩnh chung**, một tài khoản quản trị offline chung hoặc một bản sao secret không được bảo vệ rồi gọi đó là MFA.

## 11. Thiết kế xác thực cục bộ cho môi trường thật sự cách ly

### 11.1. Mô hình kiến trúc tham khảo

```mermaid
flowchart LR
    U["Người dùng + smartcard / khóa được phê duyệt"] --> L["Client hoặc bộ xác minh cục bộ"]
    P["Policy/CA cấp trước khi cách ly"] -->|Gói cấu hình có chữ ký, thời hạn| L
    L --> V{"Kiểm tra bằng chứng, danh tính và policy cục bộ"}
    V -- "Không đạt / hết hạn" --> D["Từ chối"]
    V -- "Đạt, trong phạm vi" --> S["Phiên cục bộ với quyền tối thiểu"]
    S --> A["Audit log được bảo vệ"]
    A -. "Đồng bộ có kiểm soát khi có kết nối" .-> C["IAM / SOC trung tâm"]
    C -. "Cập nhật khóa, quyền, thu hồi" .-> P
```

Đây là sơ đồ **mô hình**, không phải khẳng định một USB security key tự xác minh được danh tính người dùng trên mọi thiết bị. Phải có **phần mềm/giao thức xác minh** phù hợp với loại authenticator, được bảo vệ và đánh giá theo policy.

### 11.2. Đánh đổi của offline mode

| Kiểm soát | Khi trực tuyến | Khi tách khỏi trung tâm |
| --- | --- | --- |
| **Kiểm tra chữ ký / OTP** | Verifier có thể tra trạng thái mới | Cần verifier hoặc khóa/secret cục bộ đã cấp trước |
| **Thu hồi credential** | Có thể kiểm tra trạng thái hiện hành | Bản sao thu hồi có thể cũ; cần giới hạn thời hạn tin cậy |
| **Tài khoản vừa bị khóa** | Hệ thống trung tâm có thể từ chối | Máy offline có thể chưa biết; cần hạn mức quyền và tuổi chính sách |
| **Giới hạn thử sai** | Có thể chia sẻ counters giữa instances | Bộ đếm cục bộ phải chống reset do restart và thao tác gian lận |
| **Audit** | Chuyển log về hệ thống tập trung | Lưu log cục bộ được bảo vệ và đồng bộ khi có thể |
| **Step-up sang IdP** | Có thể yêu cầu thêm bằng chứng trực tuyến | Không khả dụng nếu không có verifier tương ứng ở nội bộ |

### 11.3. Những bất biến phải giữ

- Một phiên được tạo khi offline phải mang **phạm vi quyền, tài nguyên, hạn dùng và nguồn xác thực** rõ ràng.
- Dữ liệu cấp trước (public keys, policy, trạng thái thu hồi) phải được **xác minh tính toàn vẹn và hạn hiệu lực**; bản cache không được vô hạn.
- Khi thời gian, trạng thái hoặc khóa cần thiết không đáng tin, phản ứng phải theo **fail-safe policy**, không cho tất cả truy cập.
- Phải tách **truy cập vận hành tối thiểu** với **quyền quản trị/di chuyển dữ liệu nhạy cảm**; những thao tác rủi ro cao có thể bị cấm khi offline.
- Sau khi nối lại, đánh giá phiên được tạo offline, đối chiếu sự kiện thu hồi và chuyển log an toàn; không mặc định các phiên đó hợp lệ mãi sau khi mạng phục hồi.

Không có công thức chung để đạt AAL trong offline mode. Cần kiểm tra từng yếu tố, bảo vệ private key/secret, quy trình verifier, cơ chế chống phát lại, phiên và điều kiện tiêu chuẩn áp dụng.

## 12. Khả năng tiếp cận: cung cấp lựa chọn thực sự sử dụng được

Việc “có thêm một cách MFA” chưa chắc tạo ra **quyền truy cập công bằng** nếu cách đó không thể thao tác bằng bàn phím, khó nhìn mã, cần thao tác tinh vi hoặc buộc sử dụng điện thoại cá nhân.

### 12.1. Nguyên tắc thiết kế luồng

| Nhu cầu thực tế | Thiết kế phù hợp |
| --- | --- |
| **Không có smartphone cá nhân** | Cho đăng ký khóa FIDO2/thẻ thông minh/token OTP phần cứng do tổ chức hỗ trợ |
| **Không thể đọc màn hình token nhỏ** | Chọn phương thức phù hợp với screen reader hoặc khóa FIDO2 dùng PIN/bàn phím |
| **Không thể chạm nút cứng hoặc cắm USB liên tục** | Cân nhắc authenticator nền tảng, đầu đọc/dụng cụ hỗ trợ hoặc phương án thay thế được đánh giá |
| **Dùng keyboard-only** | Toàn bộ đăng nhập, chọn phương thức, nhập PIN/mã và khôi phục dùng được bằng bàn phím |
| **Dùng screen reader** | Nhãn trường và thông báo lỗi có ngữ nghĩa; mã và thời hạn được thông báo dễ hiểu |
| **Khó ghi nhớ hoặc sao chép mã** | Ưu tiên phương thức không yêu cầu chuyển chép mã; cho phép paste/password manager khi phù hợp |
| **Kết nối chập chờn** | Retry có trạng thái, thông báo rõ challenge còn hạn, không bắt nhập lại mọi thứ vô lý |
| **Không thể dùng sinh trắc** | Có PIN/khóa khác tương đương; sinh trắc không phải điều kiện duy nhất |

### 12.2. WCAG 2.2 và Accessible Authentication

**WCAG 2.2** có tiêu chí về *Accessible Authentication*, trong đó các tác vụ xác thực không nên buộc người dùng thực hiện bài kiểm tra chức năng nhận thức (như ghi nhớ hoặc chép lại chuỗi ký tự) nếu không có cơ chế hỗ trợ hoặc ngoại lệ được quy định.

Trong thiết kế MFA, điều đó gợi ý:

- Cho phép **trình quản lý mật khẩu, tính năng hỗ trợ của trình duyệt hoặc sao chép/dán** khi phù hợp và an toàn.
- Không vô hiệu paste trong ô mã chỉ để “ngăn bot”; bảo mật phải nằm ở **rate limit, single-use và verifier**.
- Ưu tiên phương thức **không phải đọc rồi nhập lại mã** khi người dùng khó thực hiện.
- Kiểm tra thực tế với **bàn phím, screen reader, phóng to, tương phản cao và công nghệ hỗ trợ**.
- Không mặc định một captcha phức tạp hoặc thao tác nhận diện hình ảnh là đường duy nhất để tiếp tục đăng nhập.

Các tiêu chí WCAG có phạm vi và ngoại lệ chính xác; cần đánh giá theo **WCAG 2.2 mục 3.3.8 và 3.3.9** thay vì diễn giải rằng mọi loại OTP đều bị cấm hoặc mọi màn hình phải hoạt động giống nhau.

### 12.3. Thời hạn và thông báo lỗi

Đối với mã có thời hạn:

1. Cho biết mã **sắp hết hạn** và cách yêu cầu mã mới nếu chính sách cho phép.
2. Không phạt người dùng vì thao tác chậm bằng việc khóa tài khoản không có cơ chế khôi phục.
3. Cung cấp thông báo khi hết hạn/nhập sai mà không tiết lộ thông tin giúp đoán secret.
4. Nếu người dùng đang sử dụng công nghệ hỗ trợ, hạn chế thay đổi tiêu điểm đột ngột hoặc tự động xóa nội dung họ vừa nhập.
5. Đặt timeout dựa trên **độ an toàn của giao thức**, đồng thời cung cấp phương thức khác cho trường hợp không thể hoàn tất trong thời gian cho phép.

Không giải quyết vấn đề bằng cách kéo dài cửa sổ TOTP tùy ý hoặc cho mã được dùng lại; đó là **giảm bảo mật**, không phải trợ năng bền vững.

## 13. Chính sách lựa chọn phương thức theo hoàn cảnh

Đây là **ma trận tham khảo**, không phải một bảng công nhận AAL cho mọi sản phẩm. Tổ chức cần xác minh chi tiết kỹ thuật và mức bảo đảm khi triển khai.

| Người dùng / Tài nguyên | Lựa chọn ưu tiên | Phương án khi không phù hợp | Điều không chấp nhận |
| --- | --- | --- | --- |
| Nhân viên dùng PC có mạng, không có smartphone | **Khóa FIDO2** với UV/PIN hoặc mật khẩu + khóa tùy policy | Smartcard + PIN, hardware OTP khi chính sách cho phép | Bỏ MFA chỉ vì không có điện thoại |
| Nhân viên ở khu vực không có sóng di động, PC có intranet | FIDO2/smartcard với RP/IdP nội bộ hoặc Internet qua PC | Hardware TOTP/HOTP qua verifier nội bộ | Phụ thuộc SMS/push không thể nhận |
| Người chỉ có điện thoại cơ bản, dịch vụ có bảo vệ vừa phải | Phát thiết bị bảo mật phù hợp nếu có điều kiện | SMS/voice **nếu** được policy cho phép và kênh an toàn | Coi PSTN là chống phishing |
| Quản trị viên cần chống phishing | FIDO2/PKI có các thuộc tính assurance được kiểm tra | Authenticator mật mã khác được phê duyệt | Fallback OTP/SMS yếu làm mất yêu cầu chống phishing |
| Máy kiosk hoặc thiết bị dùng chung | Khóa riêng từng người, smartcard, tách phiên | Hardware token với tài khoản và phiên được ràng buộc đúng | Dùng chung một khóa hoặc PIN cho mọi người |
| Người dùng keyboard-only/screen reader | Khóa/PIN và giao diện đã kiểm thử tiếp cận | Authenticator nền tảng hoặc phương án hỗ trợ tương đương | Bắt buộc đọc mã trên màn hình quá nhỏ hoặc nhận diện hình ảnh |
| Hệ thống vận hành hoàn toàn cách ly | Verifier cục bộ/PKI với quyền offline được giới hạn theo thiết kế | Quy trình break-glass được kiểm soát cho nhu cầu thiết yếu | Mật khẩu offline chung, quyền không giới hạn |

### 13.1. Quy tắc quyết định không hạ assurance

```text
Xác định resource và mức assurance tối thiểu
    -> Kiểm tra thiết bị/kết nối/nhu cầu trợ năng của người dùng
    -> Chọn authenticator khả dụng và được phê duyệt
    -> Đảm bảo các loại yếu tố và bảo vệ giao thức đủ theo policy
    -> Đăng ký/bind authenticator với đúng account
    -> Xác minh bằng chứng, cấp session với phạm vi phù hợp

Nếu không có phương án đạt assurance:
    Không cấp quyền cao bằng cách tắt MFA
    Chuyển hỗ trợ/trang bị thiết bị hoặc recovery được phê duyệt
```

Một “thiết bị đáng tin”, vị trí quen hoặc thói quen đăng nhập có thể làm **tín hiệu rủi ro**, nhưng **không thay thế yếu tố sở hữu/sinh trắc**. Khi tài nguyên yêu cầu chống phishing, phải xác minh giao thức ràng buộc với dịch vụ và không tự hạ xuống OTP nhập tay.

## 14. Đăng ký và phân phát thiết bị khi không có smartphone

Khả năng dùng lâu dài phụ thuộc không chỉ tính năng thiết bị mà còn **chuỗi giao nhận, cấp phát và thay thế**.

### 14.1. Quy trình trước khi người dùng cần đăng nhập

1. **Khảo sát nhu cầu:** người dùng có thiết bị nào, cổng giao tiếp, reader, công nghệ hỗ trợ và đường kết nối nào?
2. **Chọn thiết bị theo chính sách:** khóa USB/NFC, smartcard, OTP hardware token hoặc platform authenticator; kiểm thử tương thích.
3. **Xác minh quyền nhận authenticator:** gắn việc phân phát với **đúng tài khoản/chủ thể**, không chỉ tên hiển thị hoặc email mới.
4. **Giao thiết bị an toàn:** có hồ sơ giao nhận và hướng dẫn PIN/khôi phục; không chia sẻ PIN, private key hoặc seed.
5. **Đăng ký với verifier:** chứng minh quyền kiểm soát authenticator mới, kiểm tra bằng chứng trên đúng RP/account, chỉ kích hoạt sau xác minh.
6. **Thử đăng nhập trên thiết bị thực tế:** xác nhận người dùng tự hoàn thành được với các công cụ hỗ trợ cần thiết.
7. **Thiết lập dự phòng:** khóa thứ hai được đăng ký riêng, recovery code/quy trình phù hợp, không giữ cả hai khóa tại cùng nơi dễ mất.
8. **Hướng dẫn xử lý mất/hỏng:** kênh báo cáo, cách thu hồi và cách yêu cầu phương thức thay thế không cần smartphone.

### 14.2. Rủi ro từ phân phát trước và phát hành số lượng lớn

| Rủi ro | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Giao nhầm khóa cho người khác | Credential bị gắn sai chủ tài khoản | Xác minh người nhận, binding tại thời điểm cấp |
| Secret OTP bị sao chép trong quá trình cấp phát | Có nhiều bản có thể tạo mã hợp lệ | Provisioning an toàn, bảo vệ seed, kiểm soát nhà cung cấp |
| Chia sẻ một authenticator cho cả nhóm | Mất khả năng quy trách nhiệm từng người | Cấp credential cá nhân, quản lý theo account |
| Không kiểm thử USB/reader | Người dùng không thể đăng nhập khi cần | Thử trên thiết bị/OS thực, có dự phòng tương thích |
| Không có phương án dự phòng | Mất một khóa làm gián đoạn truy cập | Phát khóa dự phòng/recovery phù hợp trước sự cố |
| Hàng tồn kho còn credential đã ràng buộc | Người khác có thể dùng credential chưa thu hồi | Quản lý trạng thái, hủy/thu hồi khi hoàn trả hoặc hỏng |

**Không tự động kích hoạt** authenticator chỉ vì đã nhập số sê-ri vào hệ thống tài sản. Cần có **bằng chứng ràng buộc** theo giao thức và quyền của người nhận.

## 15. Mất thiết bị, hỏng khóa và không thể kết nối: hỗ trợ không được tắt MFA

### 15.1. Còn phương thức dự phòng

Nếu người dùng mất một khóa FIDO2 nhưng còn khóa thứ hai đã đăng ký:

1. Dùng khóa dự phòng để **xác thực lại** theo chính sách.
2. Báo mất và thu hồi credential của khóa cũ **tại RP/verifier**.
3. Đăng ký khóa mới, kiểm tra trước khi kích hoạt.
4. Đánh giá session/tokens cũ nếu có nguy cơ người khác đã sử dụng khóa bị mất.
5. Cập nhật hồ sơ cấp phát và thông báo thay đổi.

Việc rút khóa USB hoặc xóa passkey khỏi thiết bị **không tự thu hồi quyền sử dụng credential tại RP**. Nếu private key có bản đồng bộ hoặc có thể sao chép, càng cần phân biệt xóa cục bộ với **revocation ở nguồn có thẩm quyền**.

### 15.2. Mất toàn bộ phương thức

Khi không còn authenticator hoặc recovery code, tổ chức cần **account recovery có kiểm soát**. Help desk phải xác minh đúng chủ thể và quyền đối với tài khoản theo chính sách, thay vì:

- Gửi link reset đến email/số mới tự khai;
- Hỏi vài thông tin cá nhân dễ biết rồi tắt MFA;
- Cấp phiên đầy đủ chỉ bằng mật khẩu;
- Cấp cùng một “khóa khẩn cấp” dùng chung nhiều người.

Có thể cấp một **restricted recovery session** chỉ dùng để **đăng ký và kiểm tra authenticator mới**, hết hạn sớm và có kiểm toán. Sau đó thu hồi credential cũ, đánh giá phiên và khôi phục quyền theo policy.

### 15.3. Nếu mạng tạm mất

**Phân biệt thiếu phương thức xác thực và thiếu kết nối.** Khi thiết bị đã có khóa nhưng server không thể liên lạc:

- Kiểm tra liệu có **verifier nội bộ** hoặc kết nối thay thế hợp lệ không.
- Không phát hành một session trực tuyến mới trên cơ sở “chắc người dùng có khóa” khi không thể kiểm chứng.
- Với phiên đã xác thực và còn hạn, áp **quy tắc duy trì phiên** riêng; không tự kéo dài tuổi assurance vô hạn.
- Nếu môi trường đòi vận hành cách ly, dùng **offline mode được thiết kế và kiểm thử trước**, với quyền hạn và TTL rõ ràng.
- Khi kết nối trở lại, đồng bộ log/quyết định, kiểm tra cập nhật thu hồi và kết thúc các đặc quyền ngoại tuyến tạm thời.

### 15.4. Không dùng một recovery code để bỏ toàn bộ bảo vệ

Recovery code là phương án khôi phục có giới hạn, nên có entropy phù hợp, **chỉ dùng một lần**, giới hạn thử và lưu an toàn. Nó không tự là một yếu tố sở hữu độc lập chỉ vì được in ra giấy. Chức năng recovery cần **phạm vi hẹp** và không nên tự cấp quyền quản trị hoặc truy cập dữ liệu nhạy cảm trước khi khôi phục đủ assurance.

## 16. Kiểm soát vận hành: từ chi phí tới độ tin cậy

### 16.1. Tổng chi phí không chỉ là giá một chiếc khóa

Khi so sánh phương án, tính cả:

- Chi phí mua, giao, thay thế khóa, smartcard reader hoặc token OTP.
- Khả năng tương thích **client, VPN, trình duyệt, hệ điều hành và phần mềm hỗ trợ**.
- Chi phí enrollment, đào tạo, help desk, mất/hỏng và thu hồi.
- Nhu cầu đồng bộ đồng hồ TOTP, counter HOTP, PKI và cập nhật trạng thái chứng chỉ.
- Tần suất gián đoạn mạng và độ sẵn sàng verifier nội bộ.
- Khả năng đạt **phishing resistance/AAL** theo yêu cầu thực sự.
- Tác động tới người dùng không có smartphone, người dùng khuyết tật và nhân viên làm việc ngoại tuyến.

Giải pháp rẻ lúc mua nhưng khiến nhiều người bị khóa tài khoản hoặc tạo fallback yếu có thể **đắt hơn và kém an toàn** trong vòng đời sử dụng.

### 16.2. Dữ liệu và quyền riêng tư

Không cần thu thập vị trí GPS, mẫu sinh trắc hoặc hình ảnh giấy tờ của mọi người chỉ để xác minh một chữ ký từ khóa FIDO2. Chỉ lưu các trường cần thiết: account/credential reference, loại phương thức, trạng thái, thời điểm, mức assurance và sự kiện thu hồi/khôi phục. Bảo vệ log, không ghi **mật khẩu, seed TOTP, PIN, private key, recovery code, cookie phiên hay token truy cập**.

### 16.3. Khi cơ sở hạ tầng không sẵn sàng

Một máy chủ IdP/OTP/verifier bị lỗi không nên dẫn đến chính sách “cho tất cả đăng nhập bằng mật khẩu cho đến khi sửa xong”. Phải có **HA**, verifier dự phòng hoặc fail-safe đã được phê duyệt. Trong hệ thống thiết yếu, **break-glass** nếu cần phải có tài khoản/phạm vi/thời hạn riêng, cơ chế bảo vệ phù hợp, người chịu trách nhiệm và audit; không trở thành đường đăng nhập mặc định.

## 17. Mô hình đe dọa: các sai lầm cần tránh

| Sai lầm | Vì sao không an toàn hoặc không tiếp cận được | Cách khắc phục |
| --- | --- | --- |
| “Ai không có smartphone thì tắt MFA” | Tạo nhóm người dùng được bảo vệ thấp hơn | Phát hành authenticator vật lý hoặc platform authenticator phù hợp |
| “Token OTP ngoại tuyến nên server cũng không cần mạng” | Trộn lẫn **tạo mã** với **xác minh mã** | Cần verifier truy cập được hoặc offline verifier đã triển khai |
| “FIDO2 USB luôn dùng được khi mạng hoàn toàn mất” | WebAuthn thông thường vẫn cần RP/challenge | Phân biệt client offline với RP nội bộ và mode cách ly |
| “Mật khẩu + SMS là chống phishing” | Mã nhập tay dễ bị relay | Ưu tiên FIDO2/PKI cho tài nguyên yêu cầu chống phishing |
| “Cứ có chứng chỉ máy là người dùng đã MFA” | Chứng chỉ có thể xác thực **thiết bị**, không phải con người | Kiểm tra đúng user binding, PIN/UV và chính sách |
| “Khóa chỉ cần chạm đã tự là hai yếu tố” | Chạm thường chỉ là UP, không tự là UV | Dùng PIN/UV được kiểm tra hoặc yếu tố độc lập |
| “Không có OCSP thì cứ tin chứng chỉ mãi” | Không biết chứng chỉ vừa bị thu hồi | Giới hạn tuổi cache, offline rights, đồng bộ trạng thái |
| “Một seed TOTP cài trên hai thiết bị là hai yếu tố” | Cùng secret có cùng điểm thất bại | Dùng credentials dự phòng độc lập |
| “Cho phép OTP được dùng lại để hỗ trợ người thao tác chậm” | Mở đường replay | Cung cấp phương thức khác, giữ single-use |
| “Cho nút dán mã sẽ làm yếu OTP” | Chặn paste gây khó cho trợ năng, không ngăn đoán thử ở server | Rate limiting, verifier an toàn, hỗ trợ paste khi phù hợp |
| “Mất mạng thì nâng quyền offline vô thời hạn” | Thu hồi chậm, chính sách cũ và không kiểm toán | Chỉ offline mode có thời hạn, quyền hạn rõ, fail-safe |
| “Mất khóa thì help desk chỉ cần xác minh ngày sinh” | Thông tin cá nhân dễ thu thập, recovery bypass | Quy trình xác minh quyền tài khoản và binding mới có bảo vệ |

## 18. Ma trận kiểm thử khả dụng và an toàn

Các kiểm thử chỉ áp dụng với **tài khoản thử, thiết bị được phép và môi trường lab/staging**, không làm gián đoạn hệ thống đang phục vụ người dùng. Kiểm tra cả trải nghiệm lẫn bảo đảm xác thực.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **D1** | Người dùng không có smartphone, PC có USB và Internet | Đăng nhập bằng FIDO2 key phù hợp; không bắt mở app di động |
| **D2** | Không có sóng di động, PC có mạng nội bộ | Không phụ thuộc SMS/push; phương án có verifier nội bộ hoạt động |
| **D3** | Máy không có cổng USB phù hợp | Có phương thức/reader tương thích khác theo policy |
| **D4** | Khóa FIDO2 chỉ có UP, policy cần UV | Verifier yêu cầu UV hoặc yếu tố bổ sung; không gắn nhãn MFA sai |
| **D5** | Khóa FIDO2 đúng nhưng RP ID/origin hoặc challenge sai | Từ chối dù signature khác có thể hợp lệ |
| **D6** | Token TOTP phần cứng không có Internet | Vẫn sinh mã cục bộ; server phải xác minh theo secret được đăng ký |
| **D7** | Mã TOTP đã dùng được gửi lại | Không được chấp nhận lần thứ hai |
| **D8** | HOTP token lệch counter trong lab | Quy trình resync có giới hạn, không bỏ kiểm soát thử sai |
| **D9** | Người dùng chỉ có điện thoại cơ bản với sóng SMS | Nếu policy cho PSTN thì hoạt động với giới hạn; không gắn nhãn chống phishing |
| **D10** | Không có sóng di động, đăng nhập buộc nhận SMS | Đường đó không khả dụng; có lựa chọn đủ bảo đảm khác |
| **D11** | Client hoàn toàn không liên hệ được RP/IdP | Không tự cấp session trực tuyến mới; chỉ offline mode đã phê duyệt |
| **O1** | Verifier nội bộ còn hoạt động nhưng mất Internet công cộng | MFA với verifier nội bộ hoạt động đúng policy |
| **O2** | Offline policy/certificate cache quá hạn | Quyền nhạy cảm bị từ chối hoặc giảm theo chính sách an toàn |
| **O3** | Credential bị thu hồi ở trung tâm khi thiết bị đang cách ly | Phân tích rủi ro cửa sổ offline, giới hạn quyền, đồng bộ khi nối lại |
| **O4** | Đồng hồ TOTP hoặc máy verifier bị lệch | Xác minh theo sai số được phép, không mở cửa sổ vô hạn |
| **O5** | Offline audit storage đầy hoặc có dấu hiệu sửa đổi | Fail-safe theo policy và không im lặng bỏ ghi nhận hoạt động nhạy cảm |
| **A1** | Người dùng keyboard-only thực hiện đăng nhập | Có thể thao tác mọi bước mà không cần chuột |
| **A2** | Người dùng dùng screen reader chọn phương thức/nhập PIN | Nhãn, lỗi, trạng thái và các bước có thể được đọc/điều hướng |
| **A3** | Không thể đọc màn hình token OTP | Có lựa chọn đủ bảo đảm không đòi đọc/chép mã |
| **A4** | Người dùng không thể dùng sinh trắc | Có PIN hoặc phương thức khác theo policy, không bị khóa ngoài |
| **A5** | Người dùng thử paste OTP | Giao diện không chặn vô lý; verifier vẫn giới hạn thử và single-use |
| **L1** | Khóa bảo mật bị mất nhưng còn khóa dự phòng | Có thể reauthenticate, thu hồi khóa mất, thêm khóa mới |
| **L2** | Mất toàn bộ authenticator, không còn smartphone | Recovery hạn chế và có xác minh; không tắt MFA tùy tiện |
| **L3** | Tài khoản admin đổi sang SMS yếu hơn | Từ chối nếu vi phạm assurance/phishing-resistance floor |
| **L4** | Khóa/seed bị thu hồi nhưng session trước đó còn hoạt động | Áp chính sách thu hồi/reauth session, không giả định tự hết hiệu lực |

### 18.1. Đánh giá PASS cần quan sát gì?

- **Khả dụng:** người dùng thực tế có hoàn tất được trên phần cứng đang dùng không, có cần smartphone hoặc app riêng bị cấm không?
- **Bằng chứng:** yếu tố gì được verifier kiểm tra; PIN/UV có được yêu cầu đúng không; binding đúng tài khoản không?
- **Mức bảo đảm:** đạt AAL/phishing resistance bắt buộc theo chính sách hay chỉ thành công về mặt giao diện?
- **Trạng thái:** mã OTP có bị chấp nhận lại, credential đã thu hồi còn dùng được không?
- **Kết nối:** mất mạng ở đoạn nào; hệ thống có cấp quyền ngoài chính sách khi offline không?
- **Trợ năng:** keyboard, screen reader, hiển thị thông báo và phương thức dự phòng có khả dụng không?
- **Kiểm toán:** có thể giải thích quyết định mà không lưu secret hoặc dữ liệu cá nhân thừa không?

## 19. Bài tập tình huống và tự đánh giá

### Bài tập 1 — Không có điện thoại, vẫn có máy tính

Một người dùng laptop kết nối được Internet nhưng không sở hữu điện thoại thông minh, chỉ có cổng USB-C. Hãy thiết kế hai phương án MFA, chỉ rõ điều kiện cần về client/RP và sự khác biệt chống phishing.

### Bài tập 2 — Không có sóng di động trong nhà máy

Nhà máy có mạng nội bộ và IdP nội bộ, nhưng không có sóng điện thoại. Hiện tại quy trình đăng nhập chỉ gửi push hoặc SMS. Hãy chọn phương thức thay thế, xây dựng luồng xác minh và chỉ ra verifier cần đặt ở đâu.

### Bài tập 3 — Thiết bị OTP hoạt động mà server không vào được

Một nhân viên dùng hardware TOTP token vẫn thấy mã mới, nhưng máy trạm mất liên lạc với verifier. Họ yêu cầu cấp quyền vì “mã đúng mà”. Giải thích giới hạn và đề xuất phương án vận hành được phê duyệt.

### Bài tập 4 — Smartcard trong hệ thống cách ly

Một hệ thống công nghiệp dùng smartcard + PIN và không có kết nối trung tâm suốt nhiều ngày. Hãy lập danh sách kiểm soát về public key/certificate, dữ liệu thu hồi, tuổi policy, quyền offline, audit và đồng bộ sau kết nối.

### Bài tập 5 — Người dùng thị lực yếu

Tổ chức chỉ cấp token TOTP với màn hình nhỏ, mã hết hạn nhanh; người dùng không đọc được mã. Thiết kế phương thức thay thế cùng mức bảo vệ và các kiểm thử trợ năng. Vì sao không nên giải quyết bằng cách cho OTP dùng lại nhiều lần?

### Bài tập 6 — Điện thoại cơ bản có SMS

Một người dùng chỉ có điện thoại cơ bản, vẫn nhận SMS nhưng không có dữ liệu Internet. Phân biệt **khả dụng** với **mức bảo đảm** của SMS; nêu biện pháp nếu buộc phải hỗ trợ và khi nào nên cấp khóa FIDO2.

### Bài tập 7 — Máy dùng chung

Một thư viện có kiosk dùng chung, người dùng thay nhau đăng nhập dịch vụ nhạy cảm. Tại sao không nên dùng chung một passkey hoặc PIN của kiosk? Đề xuất phương thức cá nhân, session timeout và thu hồi dữ liệu sau đăng xuất.

### Bài tập 8 — Phân phối và khôi phục

Đơn vị phát khóa bảo mật cho 500 nhân viên không có smartphone. Sau một năm nhiều khóa bị mất; help desk bắt đầu tắt MFA để xử lý nhanh. Thiết kế quy trình inventory, dự phòng, recovery và chỉ số vận hành để tránh đường vòng đó.

### Câu hỏi tự đánh giá

1. Smartphone có phải một loại yếu tố xác thực không?
2. Vì sao FIDO2 security key không cần Internet riêng nhưng WebAuthn thông thường vẫn cần RP?
3. TOTP/HOTP phần cứng hoạt động thế nào khi không có sóng?
4. Điều gì làm mã OTP nhập tay kém chống phishing hơn WebAuthn?
5. Touch (UP) khác User Verification (UV) thế nào?
6. Chứng chỉ máy khác xác thực MFA người dùng ở đâu?
7. Khi nào SMS vẫn có thể nhận được dù người dùng không có Internet di động?
8. Ba mức offline được phân biệt như thế nào?
9. Tại sao không thể bỏ qua revocation hoàn toàn khi offline?
10. Những kiểm tra trợ năng nào cần cho người dùng keyboard-only và screen reader?
11. Khi mất toàn bộ yếu tố, help desk có được cấp quyền bằng cách hỏi ngày sinh không?
12. Vì sao một hardware OTP token có thể không đủ cho tài khoản bắt buộc chống phishing?

## 20. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1:** Có thể dùng khóa FIDO2 USB-C có PIN/UV theo policy hoặc mật khẩu kết hợp hardware OTP; smartcard là một phương án khác nếu có reader. FIDO2 được kiểm tra đúng ràng buộc với RP/origin, trong khi OTP nhập tay có nguy cơ relay/phishing.

**Bài 2:** Nếu có IdP/RP nội bộ, sử dụng FIDO2 với máy tính tương thích, smartcard hoặc token OTP qua verifier nội bộ; không phụ thuộc push/SMS không thể nhận. Cần kiểm tra bảo vệ kênh nội bộ, chứng thực người dùng, trạng thái và phiên.

**Bài 3:** Token chỉ **tạo mã**, chưa có verifier xác nhận. Không cấp session mới chỉ vì người dùng đọc một con số. Khôi phục kết nối hoặc dùng cơ chế offline local authentication đã thiết kế, giới hạn quyền/thời gian.

**Bài 4:** Kiểm tra chain trust, certificate còn hạn, cơ chế kiểm tra hoặc cache thu hồi có TTL, khóa cục bộ, đồng hồ, chính sách offline, hạn quyền và log không sửa được tùy ý. Khi nối lại, đối chiếu revocation và audit; không duy trì quyền mạnh vô hạn khi trạng thái đã cũ.

**Bài 5:** Cung cấp phương thức không phải đọc mã như khóa FIDO2 có PIN/UV với client hỗ trợ, có thể dùng smartcard/reader phù hợp; kiểm thử với screen reader/keyboard, thông báo và thời gian. Không nới cửa sổ hoặc cho mã dùng nhiều lần vì làm giảm chống replay.

**Bài 6:** SMS có thể tới điện thoại cơ bản qua sóng di động mà không cần Internet dữ liệu; nhưng dễ bị SIM swap và phishing, không tự chống phishing. Chỉ hỗ trợ khi policy cho phép và có kiểm soát; quyền cao nên ưu tiên authenticator mật mã.

**Bài 7:** Credential trên kiosk dùng chung không thể quy trách nhiệm rõ theo người nếu chỉ có một tài khoản/khóa chung. Dùng khóa/smartcard của từng người, tách tài khoản và phiên, khóa màn hình khi rút thẻ, xóa dữ liệu phiên khi logout, giới hạn thời gian.

**Bài 8:** Phát khóa có xác minh người nhận, đăng ký credential riêng, cấp phương thức dự phòng, theo dõi trạng thái, thu hồi khi mất, có recovery giới hạn và help desk với quyền tối thiểu. Đo số lần bị khóa, thất lạc, thời gian khôi phục và các trường hợp được miễn MFA để phát hiện chính sách yếu.

**Tiêu chí bài làm đạt yêu cầu:** (1) nêu đúng đoạn kết nối đang thiếu; (2) chọn authenticator hoạt động được trên phần cứng thực; (3) chứng minh verifier vẫn kiểm tra **bằng chứng thật**; (4) giữ yêu cầu MFA/AAL và chống phishing nếu có; (5) có luồng dự phòng/recovery không hạ bảo mật; (6) kiểm tra trợ năng, thu hồi và quyền truy cập khi mất mạng.

## 21. Tổng kết

**Không có điện thoại thông minh không đồng nghĩa không thể xác thực đa yếu tố.** Khóa bảo mật FIDO2, smartcard + PIN, token TOTP/HOTP phần cứng và authenticator tích hợp trên máy tính là những phương án có thể triển khai tùy điều kiện người dùng và hệ thống. SMS/voice trên điện thoại cơ bản đôi khi hữu ích, nhưng có hạn chế bảo mật và không thay thế phương thức chống phishing cho tài nguyên yêu cầu mức bảo đảm cao.

Điểm quyết định là **phân biệt thiết bị tạo bằng chứng ngoại tuyến với hệ thống xác minh**. Một khóa USB không cần SIM, một token TOTP không cần Internet; nhưng **cấp phiên đăng nhập mới vẫn cần verifier đáng tin**. Khi mạng cách ly hoàn toàn, phải có thiết kế offline riêng với khóa/policy được cấp trước, phạm vi và thời hạn quyền chặt chẽ, kiểm toán và xử lý thu hồi chậm — không phải chế độ “bỏ qua MFA”.

Thiết kế tốt kết hợp **khả dụng, bảo đảm và khả năng tiếp cận**: cho người dùng nhiều phương thức phù hợp thực tế, kiểm thử với công nghệ hỗ trợ, chuẩn bị thiết bị dự phòng và khôi phục an toàn. Một cơ chế MFA chỉ an toàn trên lý thuyết nhưng không ai trong môi trường cần bảo vệ sử dụng được thì vẫn là thiết kế chưa hoàn chỉnh.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): loại authenticator, MFA, rate limiting, phishing resistance, recovery và session.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): cryptographic authenticator, activation secrets, OTP.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–3 và các điều kiện bảo đảm.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): WebAuthn challenge, RP ID/origin, public-key credential, UP/UV.
- [FIDO Alliance — FIDO2](https://fidoalliance.org/fido2/): FIDO2, WebAuthn, CTAP và roaming/platform authenticators.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey gắn thiết bị/đồng bộ và trải nghiệm đa thiết bị.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): OTP theo thời gian, đồng bộ và chống sử dụng lại.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): OTP theo counter và resynchronization.
- [W3C — WCAG 2.2, Accessible Authentication (Minimum)](https://www.w3.org/TR/WCAG22/#accessible-authentication-minimum): khả năng tiếp cận các tác vụ xác thực.
- [W3C — WCAG 2.2, Accessible Authentication (Enhanced)](https://www.w3.org/TR/WCAG22/#accessible-authentication-enhanced): các yêu cầu bổ sung cho xác thực tiếp cận được.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn phương thức, yếu tố dự phòng, khôi phục và quản trị vòng đời.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): bảo vệ luồng đăng nhập và xác thực lại.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): giới hạn phiên, thu hồi và trạng thái đăng nhập.
