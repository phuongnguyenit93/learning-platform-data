# Khóa bảo mật phần cứng và bộ xác thực nền tảng

## 1. Mục tiêu và tình huống mở đầu

Một nhân viên có hai cách đăng nhập tài khoản công việc: cắm **khóa bảo mật USB** rồi chạm nút, hoặc chọn **passkey trên laptop** và xác minh bằng vân tay. Cả hai đều có thể sử dụng mật mã khóa công khai theo FIDO2/WebAuthn, nhưng khác nhau về nơi giữ khóa, khả năng mang sang thiết bị khác, cơ chế mở khóa, sao lưu và quy trình xử lý khi thiết bị bị mất.

Bài học thuộc chương **FIDO2, passkey và sinh trắc học**, trong lĩnh vực xác thực đa yếu tố (MFA). Nội dung giải thích **bảo mật chung**, không yêu cầu kiến thức về ngôn ngữ lập trình hay hệ điều hành cụ thể.

Sau bài, bạn có thể:

1. Phân biệt **khóa bảo mật phần cứng** (*hardware security key*, thường là roaming authenticator) và **bộ xác thực nền tảng** (*platform authenticator*).
2. Mô tả vai trò của WebAuthn, CTAP, khóa riêng, khóa công khai và thử thách (*challenge*).
3. Giải thích **user presence** khác **user verification**, vì sao chạm nút không đồng nghĩa quét sinh trắc hoặc đã đủ MFA.
4. Phân biệt **passkey đồng bộ** và **credential gắn thiết bị**, chọn phương án dự phòng và thu hồi phù hợp.
5. Đánh giá phishing resistance, rủi ro chiếm phiên, mất thiết bị và yêu cầu của một tổ chức.

**Nguyên tắc cốt lõi:** Website không cần nhận mật khẩu, mã OTP hay mẫu vân tay từ authenticator FIDO2; nó kiểm tra **bằng chứng mật mã** được tạo cho đúng dịch vụ. Tuy nhiên, cách xác minh người dùng cục bộ và cách bảo vệ khóa riêng vẫn phải được đánh giá theo thiết kế cụ thể.

## 2. FIDO2, WebAuthn, CTAP và passkey liên quan thế nào?

| Khái niệm | Vai trò | Không nên nhầm với |
|---|---|---|
| **FIDO2** | Hệ sinh thái tiêu chuẩn xác thực dựa trên mật mã khóa công khai | Một thiết bị, một ứng dụng hay một loại sinh trắc duy nhất |
| **WebAuthn** | Giao diện và giao thức giữa website, trình duyệt/client và authenticator để đăng ký/đăng nhập bằng public-key credential | Một mã OTP có thể nhập ở bất kỳ website nào |
| **CTAP** (*Client to Authenticator Protocol*) | Giao thức để client giao tiếp với authenticator tương thích, đặc biệt thiết bị ngoài | Giao thức thay thế HTTPS giữa trình duyệt và website |
| **Authenticator** | Thành phần giữ/sử dụng khóa mật mã và thực hiện thao tác xác thực | Username hoặc cookie phiên |
| **Passkey** | Credential đăng nhập mật mã dựa trên FIDO/WebAuthn, thường hướng đến trải nghiệm không cần password | Đồng nghĩa bắt buộc với vân tay hoặc với khóa chỉ có trên một thiết bị |
| **Relying party (RP)** | Dịch vụ dựa vào xác thực và xác minh chữ ký bằng public key đã đăng ký | Authenticator của người dùng |

Trong WebAuthn, dịch vụ thường đăng ký một **cặp khóa theo ngữ cảnh relying party**. Authenticator giữ hoặc quản lý **private key**, còn dịch vụ lưu **public key**, credential ID và dữ liệu liên quan. Khi đăng nhập, dịch vụ gửi challenge mới và kiểm tra chữ ký cùng thông tin ngữ cảnh như **origin** và **RP ID**.

Phải phân biệt hai đường liên lạc:

```mermaid
flowchart LR
    U[Người dùng] --> C[Trình duyệt hoặc hệ điều hành]
    C <-->|WebAuthn request / response| R[Dịch vụ / Relying Party]
    C <-->|CTAP hoặc giao diện nội bộ| A[Authenticator]
    A --> K[Khóa riêng được bảo vệ]
    R --> P[Public key + bản ghi credential]
```

Ở **khóa bảo mật ngoài**, trình duyệt/client có thể giao tiếp qua USB, NFC hoặc giao thức được hỗ trợ khác. Với **bộ xác thực nền tảng**, hệ điều hành có thể dùng một giao diện nội bộ thay cho đường CTAP vật lý. Website dùng WebAuthn và không cần biết mọi chi tiết phần cứng bên dưới.

## 3. Khóa bảo mật phần cứng: phương tiện mang theo được

**Hardware security key** là thiết bị chuyên dụng, chẳng hạn dạng USB-A/USB-C hoặc NFC, có thể giữ và sử dụng khóa mật mã cho đăng nhập. Khi dùng theo FIDO2, nó thường đóng vai trò **roaming/cross-platform authenticator**: cùng chiếc khóa có thể được dùng trên nhiều máy tương thích.

Ví dụ: nhân viên dùng một khóa đã đăng ký với cổng công việc, lần lượt đăng nhập từ laptop ở văn phòng và một máy trạm được phép ở nhà. Hai máy **không cần sở hữu private key** của credential; chúng chỉ chuyển yêu cầu/xác nhận với thiết bị khóa.

### 3.1. Chạm, PIN và sinh trắc trên khóa

- **Chạm nút (user presence, UP):** chứng minh có tương tác vật lý tại thời điểm yêu cầu; không nhất thiết xác minh *ai* đang chạm.
- **Nhập PIN của authenticator (user verification, UV):** một cơ chế xác minh người dùng cục bộ trước khi dùng khóa theo chính sách.
- **Quét sinh trắc ngay trên khóa (nếu được hỗ trợ):** một cơ chế UV khác, tùy thiết kế phần cứng và bảo vệ mẫu sinh trắc.

Không phải mọi khóa hỗ trợ sinh trắc, và **khóa chỉ cần chạm không tự thành xác thực hai yếu tố**. Khóa có thể cung cấp yếu tố sở hữu và chống phishing rất tốt, nhưng nếu một chính sách yêu cầu *multi-factor authentication* thì cần kiểm tra phương thức UV, cờ/đáp ứng của authenticator hoặc kết hợp với một yếu tố khác theo chuẩn áp dụng.

### 3.2. Điểm mạnh và giới hạn

**Ưu điểm:** dễ tách khỏi thiết bị sử dụng, có thể dùng trên nhiều máy được cấp phép, không cần đồng bộ private key lên mọi máy; một số mẫu có bảo vệ phần cứng và quy tắc PIN mạnh. Phù hợp với quản trị viên, tài khoản giá trị cao và môi trường không cho sao chép khóa theo chính sách.

**Giới hạn:** có thể mất/hỏng, phải có cổng hoặc kết nối tương thích, cần bảo quản khóa dự phòng; giao thức/loại credential được hỗ trợ khác nhau giữa các mẫu. Một khóa từng hỗ trợ U2F hoặc có chức năng OTP **không tự chứng minh** mọi tính năng FIDO2, discoverable credential hay user verification đều được hỗ trợ.

## 4. Bộ xác thực nền tảng: tích hợp trên thiết bị người dùng

**Platform authenticator** là authenticator được tích hợp với laptop, điện thoại hoặc máy tính bảng. Hệ điều hành, cơ chế quản lý khóa và thành phần phần cứng/phần mềm của thiết bị phối hợp để tạo và sử dụng credential.

Ví dụ: người dùng chọn “Đăng nhập bằng passkey trên thiết bị này”, xác minh bằng vân tay, khuôn mặt hoặc PIN/khóa màn hình, rồi hệ thống tạo chữ ký cho website. Website thường **không nhận ảnh khuôn mặt, mẫu vân tay hoặc PIN cục bộ**: nó nhận kết quả mật mã và thuộc tính xác thực do giao thức cung cấp.

### 4.1. “Tích hợp” không có nghĩa mọi khóa luôn bất khả xuất

Một platform authenticator có thể sử dụng TPM, Secure Enclave, TEE hoặc cơ chế kho khóa bảo vệ khác, tùy thiết bị. **Đừng mặc định mọi passkey nền tảng đều có private key chỉ tồn tại vĩnh viễn trên một chip**: một số credential có thể được **đồng bộ hóa an toàn** giữa các thiết bị thuộc hệ sinh thái của nhà cung cấp.

Cần phân biệt:

- **Credential gắn thiết bị (*device-bound*):** private key được giữ gắn với thiết bị/authenticator theo chính sách, thường không xuất để đồng bộ như passkey đa thiết bị.
- **Passkey có thể đồng bộ (*syncable/multi-device*):** credential có thể được khôi phục hoặc đồng bộ sang nhiều thiết bị sau khi chủ tài khoản vượt qua các kiểm soát của hệ sinh thái đồng bộ.

Cả hai có thể sử dụng **WebAuthn với khả năng chống phishing**. Khác biệt chính là **mô hình sao chép, phục hồi và bảo vệ khóa**, không phải việc website có nhận password hay không.

### 4.2. Dùng điện thoại để đăng nhập trên máy tính khác

Một số hệ sinh thái hỗ trợ xác thực liên thiết bị: trình duyệt trên máy tính yêu cầu passkey từ điện thoại ở gần, người dùng quét QR/xác nhận trên điện thoại và các thiết bị thiết lập kết nối được bảo vệ theo giao thức. Có thể dùng Bluetooth hoặc cơ chế kiểm tra tính gần phù hợp.

**Điều quan trọng:** QR trong luồng này thường giúp ghép nối hoặc khởi tạo **xác thực liên thiết bị**, không mặc định là QR chứa private key/passkey cần chuyển đi. Không đánh đồng với QR đăng ký TOTP (thường chứa shared secret). Chi tiết triển khai và điều kiện kết nối tùy nền tảng; luôn kiểm tra màn hình, website và thiết bị yêu cầu xác thực.

## 5. So sánh hai loại authenticator

| Tiêu chí | Khóa bảo mật phần cứng ngoài | Bộ xác thực nền tảng |
|---|---|---|
| **Vị trí** | Thiết bị riêng, mang theo | Tích hợp hoặc được quản lý trên máy/điện thoại |
| **Cách dùng** | Cắm USB, chạm NFC hoặc phương thức tương thích | Chọn passkey, mở khóa thiết bị/PIN/sinh trắc |
| **Khóa riêng** | Thường được quản lý trong thiết bị khóa | Có thể gắn thiết bị hoặc đồng bộ tùy credential và nhà cung cấp |
| **Dùng trên nhiều máy** | Mang cùng khóa sang máy khác | Có thể thông qua đồng bộ hoặc xác thực liên thiết bị |
| **UP/UV** | Chạm; PIN/sinh trắc nếu mẫu và policy hỗ trợ | PIN/biometric/mở khóa cục bộ theo policy |
| **Mất thiết bị** | Cần khóa dự phòng hoặc recovery được duyệt | Có thể phục hồi passkey đồng bộ; credential device-bound có thể phải đăng ký lại |
| **Rủi ro đặc thù** | Mất/cướp khóa, quên PIN, không tương thích đầu đọc | Chiếm thiết bị, chiếm tài khoản đồng bộ, khôi phục yếu |
| **Phù hợp** | Quản trị, máy dùng chung được kiểm soát, chính sách không xuất khóa | Đăng nhập hằng ngày, nhiều thiết bị cá nhân, trải nghiệm không password |

**Không có lựa chọn luôn tốt nhất.** Cần đánh giá loại tài khoản, yêu cầu bảo đảm, khả năng tiếp cận của người dùng, chính sách sao lưu và độ tin cậy của hệ thống quản lý thiết bị. Một dịch vụ cũng có thể cho phép **cả hai phương án** trên cùng tài khoản.

## 6. Đăng ký credential và xác thực diễn ra thế nào?

### 6.1. Đăng ký (registration)

Khi thêm khóa bảo mật hoặc passkey vào tài khoản, một luồng WebAuthn điển hình có các bước:

1. Người dùng bắt đầu đăng ký từ **phiên đăng nhập đủ tin cậy**; với tài khoản quan trọng, dịch vụ yêu cầu xác minh lại trước khi thêm authenticator mới.
2. Dịch vụ tạo một **challenge mới**, chỉ định thông tin relying party, chính sách chọn authenticator và yêu cầu UV phù hợp.
3. Trình duyệt/client kiểm tra ngữ cảnh website và yêu cầu authenticator tạo credential. Authenticator tạo/đăng ký cặp khóa trong cơ chế lưu trữ tương ứng.
4. Người dùng thực hiện chạm, PIN hoặc sinh trắc theo yêu cầu và khả năng thiết bị.
5. Dịch vụ xác minh phản hồi đăng ký, **challenge**, **origin**, **RP ID**, các thuộc tính cần thiết, rồi lưu **public key, credential ID** và metadata liên quan cho tài khoản.

**Khóa riêng không được gửi tới website trong luồng WebAuthn.** Với passkey có đồng bộ, một bản mã hóa của credential có thể được xử lý bởi hệ sinh thái đồng bộ theo chính sách của nhà cung cấp; điều này khác với việc gửi private key cho relying party để xác minh.

### 6.2. Xác thực (authentication)

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt/client
    participant RP as Website/IdP
    participant A as Authenticator
    U->>B: Chọn đăng nhập bằng passkey hoặc khóa bảo mật
    B->>RP: Yêu cầu xác thực
    RP-->>B: Challenge mới + RP ID
    B->>A: Yêu cầu tạo assertion
    A->>U: Chạm / PIN / sinh trắc theo chính sách
    U-->>A: Hoàn tất tương tác
    A-->>B: Chữ ký + authenticator data
    B-->>RP: Assertion + client data
    RP->>RP: Kiểm tra challenge, origin, RP ID, chữ ký, UV/UP
    RP-->>B: Quyết định xác thực, cấp phiên nếu hợp lệ
```

Trong mô hình này:

- **Challenge** giúp tránh việc dùng lại một bằng chứng cũ như thể yêu cầu mới.
- **RP ID và origin** ràng buộc quá trình xác thực với đúng dịch vụ/web origin được cho phép.
- **Public key** đã đăng ký cho phép verifier kiểm tra chữ ký mà không giữ private key của người dùng.
- **Cờ user presence (UP)/user verification (UV)** là tín hiệu giao thức phải được verifier kiểm tra đúng chính sách.
- Sau khi xác thực, dịch vụ thường cấp **session cookie/token**; đó là quyền sử dụng phiên, **không phải yếu tố FIDO2 mới**.

Nếu kẻ tấn công dụ người dùng mở một trang giả ở tên miền khác, trình duyệt/authenticator WebAuthn đúng chuẩn **không đơn giản tạo chữ ký cho RP ID của website thật từ trang giả**. Đây là nền tảng của tính **chống phishing** so với việc nhập OTP vào bất kỳ biểu mẫu nào.

## 7. User presence, user verification và khái niệm MFA

**User presence (UP)** chỉ cho biết có sự tương tác với authenticator, chẳng hạn chạm một nút. Nó không tự khẳng định người chạm là chủ sở hữu.

**User verification (UV)** là bước authenticator xác minh người dùng cục bộ, ví dụ PIN, sinh trắc hoặc cơ chế được thiết kế tương đương. Với WebAuthn, phía dịch vụ có thể yêu cầu UV và **phải kiểm tra kết quả**; việc thiết bị *có khả năng quét vân tay* không chứng minh phiên hiện tại đã dùng UV.

| Luồng | Điều được chứng minh | Điều **không** nên suy ra |
|---|---|---|
| Khóa FIDO2 chỉ chạm, không bắt buộc UV | Kiểm soát thiết bị có khóa riêng; có UP | Đã xác minh danh tính cục bộ bằng PIN/sinh trắc |
| Khóa bảo mật có PIN, verifier yêu cầu và xác minh UV | Kiểm soát khóa và hoàn tất xác minh cục bộ theo policy | PIN được gửi về website để website tự so sánh |
| Passkey trên laptop mở bằng vân tay | Authenticator cho phép sử dụng khóa sau bước UV | Website đã lưu ảnh/mẫu vân tay của người dùng |
| Passkey có thể mở bằng vân tay **hoặc** PIN | Một đường UV tương ứng đã được thực hiện | Cả PIN **và** vân tay đều đã được kiểm tra trong một lần |

### 7.1. Một authenticator có thể đáp ứng nhiều yếu tố

Trong một số thiết kế, việc sử dụng **khóa mật mã được kiểm soát trên thiết bị** kết hợp **PIN hoặc sinh trắc để kích hoạt** có thể đáp ứng yêu cầu về authenticator đa yếu tố. Đó là điều khác với việc nhập password website rồi thêm mã OTP.

Tuy nhiên, **không kết luận “FIDO2 = MFA” cho mọi trường hợp**. Cần xác định loại authenticator, cách bảo vệ khóa, UV thực tế, chính sách của RP và chuẩn bảo đảm mà tổ chức áp dụng. Chỉ dùng UP không đồng nghĩa hai yếu tố, còn “Face ID/Touch ID” là cách gọi giao diện người dùng, không phải một mức bảo đảm tự động.

### 7.2. Sinh trắc được xử lý ở đâu?

Trong cách dùng passkey phổ biến, dữ liệu sinh trắc được so khớp **cục bộ** bởi thiết bị hoặc thành phần xác minh được ủy quyền. Kết quả cho phép authenticator sử dụng khóa riêng để tạo chữ ký; website nhận bằng chứng mật mã, **không cần nhận template sinh trắc**.

Điều này giúp giảm việc chia sẻ dữ liệu sinh trắc không cần thiết. Nhưng thiết bị vẫn cần kiểm soát **giả mạo cảm biến, sai số nhận diện, quyền riêng tư và cơ chế fallback**. Sinh trắc không phải bí mật có thể dễ dàng đổi như password.

## 8. Passkey gắn thiết bị, passkey đồng bộ và credential có thể khám phá

Ba khái niệm thường bị trộn lẫn:

1. **Device-bound:** yêu cầu khóa riêng không được đồng bộ/xuất theo thiết kế của authenticator. Thường phù hợp khi tổ chức muốn kiểm soát chặt vật mang khóa, nhưng phải chuẩn bị đường dự phòng nếu thiết bị mất.
2. **Syncable passkey:** credential có thể sử dụng ở nhiều thiết bị sau khi hoàn tất kiểm soát đồng bộ và khôi phục của nhà cung cấp. Tiện lợi cho người dùng, nhưng **tài khoản đồng bộ, thiết bị được thêm mới và recovery** trở thành một phần mô hình đe dọa.
3. **Discoverable credential:** authenticator có thể tìm credential tương ứng từ thông tin RP mà không nhất thiết phải nhận danh sách credential ID do website cung cấp; điều này hỗ trợ trải nghiệm đăng nhập **không cần nhập username trước**. Tính *discoverable* **không đồng nghĩa** *syncable* hay *device-bound*.

Ví dụ: một khóa bảo mật có thể lưu discoverable credential ngay trên thiết bị nhưng **không đồng bộ** nó; ngược lại một passkey trên điện thoại có thể vừa discoverable vừa được đồng bộ tùy nền tảng.

**Cần đọc tài liệu thiết bị/sản phẩm cụ thể.** Số lượng credential có thể lưu, cơ chế đồng bộ, xuất khẩu khóa, dùng liên thiết bị và PIN/UV không giống nhau trên mọi authenticator. Tránh suy ra đặc tính kỹ thuật chỉ từ tên “passkey” hay “hardware key”.

## 9. Mô hình đe dọa và giới hạn bảo vệ

| Kịch bản | Khóa bảo mật / platform authenticator giúp gì? | Giới hạn còn lại |
|---|---|---|
| Website giả yêu cầu OTP/mật khẩu | Chữ ký WebAuthn được ràng buộc với đúng RP/origin, **chống chuyển tiếp kiểu phishing phổ biến** | Người dùng vẫn có thể bị lừa tiết lộ dữ liệu khác hoặc cấp quyền ứng dụng độc hại |
| Cơ sở dữ liệu public keys của website bị lộ | Không lộ trực tiếp private key chỉ vì public key bị sao chép | Metadata tài khoản và dữ liệu khác vẫn cần bảo vệ; kẻ tấn công có thể tấn công dịch vụ |
| Khóa bảo mật bị mất/cướp | PIN/UV, chính sách giới hạn thử và thu hồi credential có thể giảm rủi ro | Nếu chỉ yêu cầu UP, người cầm khóa có thể sử dụng trong phạm vi đăng ký theo cấu hình |
| Laptop/điện thoại bị chiếm | Bảo vệ khóa/UV có thể ngăn một số thao tác trái phép | Malware, phiên đăng nhập đang mở hoặc thao tác bị điều khiển vẫn đáng lo |
| Tài khoản đồng bộ passkey bị chiếm | Mã hóa và xác minh thiết bị có thể giảm rủi ro tùy nhà cung cấp | Quy trình thêm thiết bị và recovery có thể trở thành đường xâm nhập |
| Cookie phiên bị đánh cắp | WebAuthn bảo vệ **bước xác thực ban đầu** | Session token có thể bị lạm dụng qua đường khác nếu không được bảo vệ/ràng buộc |
| Email khôi phục bị chiếm | Khóa FIDO2 có thể vẫn bảo vệ luồng đăng nhập chính | Quy trình recovery yếu có thể cho phép thay/gỡ credential không được phép |

### 9.1. Chống phishing không phải “không bao giờ mất tài khoản”

WebAuthn thiết kế để ngăn việc lấy chữ ký có thể dùng tại website thật thông qua một website giả tên miền khác. Nó **không tự ngăn** mọi đường chiếm tài khoản, ví dụ lạm dụng session, cấp quyền OAuth qua consent phishing, malware trên thiết bị, lỗ hổng ứng dụng hay quy trình thêm authenticator không an toàn.

Do đó hệ thống cần kết hợp **chính sách phiên**, giới hạn quyền, giám sát thay đổi phương tiện, bảo vệ thiết bị và thủ tục recovery đáng tin cậy.

## 10. Đăng ký, dự phòng, mất thiết bị và thu hồi

### 10.1. Đăng ký ban đầu an toàn

Giả sử Mai muốn dùng khóa USB để bảo vệ tài khoản công việc:

1. Mai mở **đúng cổng đăng nhập** từ bookmark hoặc ứng dụng được tổ chức cung cấp.
2. Cổng yêu cầu xác thực lại bằng phương tiện hiện có đủ tin cậy trước khi thêm khóa.
3. Mai chọn “Thêm khóa bảo mật”, kết nối thiết bị, thực hiện tương tác và **PIN/UV nếu hệ thống yêu cầu**.
4. Dịch vụ hoàn tất WebAuthn registration, lưu public key và credential ID gắn với tài khoản, hiển thị tên dễ nhận biết như “Khóa USB công việc”.
5. Mai xác minh khóa có thể đăng nhập, đồng thời đăng ký **khóa dự phòng độc lập** hoặc một phương án phục hồi được duyệt.

Chỉ đặt mua một chiếc khóa không bảo vệ tài khoản. Nó **phải được đăng ký với dịch vụ**, và người dùng cần nhận diện **cổng đăng ký hợp lệ** để tránh thêm credential của kẻ tấn công qua quy trình bị chiếm.

### 10.2. Hai khóa dự phòng không phải hai yếu tố cùng lúc

Nếu một tài khoản đăng ký **khóa A và khóa B**, dịch vụ lưu **hai credential khác nhau**. Trong một lần đăng nhập có thể chỉ dùng **một** trong hai khóa; khóa còn lại là dự phòng. Điều này tăng **tính sẵn sàng**, không đồng nghĩa dịch vụ đã yêu cầu cả hai khóa đồng thời để đăng nhập.

Nên ghi nhãn dễ phân biệt từng khóa/thiết bị, giữ khóa dự phòng ở nơi an toàn riêng, định kỳ xác minh khả năng sử dụng và kiểm tra **danh sách credential đã đăng ký**. Không chia sẻ PIN hay khóa vật lý với người khác.

### 10.3. Khi mất khóa bảo mật hoặc máy chứa passkey

- **Khóa ngoài bị mất:** dùng phương tiện dự phòng đã đăng ký để đăng nhập; gỡ/thu hồi **credential tương ứng với khóa mất** ở mỗi dịch vụ liên quan. Không cho rằng xóa tên thiết bị khỏi một ứng dụng sẽ tự động thu hồi ở tất cả dịch vụ khác.
- **Thiết bị chứa passkey device-bound bị mất:** kiểm tra khả năng đăng nhập bằng credential dự phòng rồi thu hồi credential cũ tại dịch vụ. Nếu không còn phương tiện nào, dùng quy trình recovery chính thức.
- **Thiết bị chứa passkey syncable bị mất:** khóa/thu hồi phiên và quyền truy cập của thiết bị bị mất trong hệ sinh thái đồng bộ theo chính sách, đồng thời rà soát credential và phiên của từng dịch vụ. Việc một passkey được đồng bộ có thể giúp **khôi phục khả năng đăng nhập**, nhưng không tự bảo đảm thiết bị mất không còn bản sao sử dụng được.

**Khôi phục không phải chỉ gửi một email rồi bỏ MFA.** Một hệ thống có cơ chế FIDO2 rất mạnh nhưng cho phép nhân viên hỗ trợ gỡ mọi khóa chỉ dựa trên thông tin công khai có thể bị chiếm qua đường recovery. Với tài khoản quan trọng, cần xác minh theo rủi ro, thông báo thay đổi, audit và thủ tục khôi phục đã được phê duyệt.

### 10.4. Thay thế và thu hồi phải gắn với credential

Một quy trình đổi khóa là: **đăng ký credential mới → kiểm chứng đăng nhập bằng nó → thu hồi credential cũ**. Khi có dấu hiệu bị chiếm đoạt, cần xử lý khẩn cấp hơn và có thể **thu hồi credential cũ ngay** tùy rủi ro. Đừng làm mất phương tiện truy cập duy nhất trước khi xác định đường phục hồi cho người dùng hợp lệ, trừ khi đang cần cô lập tài khoản theo quy trình sự cố.

Thu hồi credential tại relying party làm dịch vụ đó **ngừng chấp nhận chữ ký từ credential bị gỡ**; không đồng nghĩa phần cứng tự bị vô hiệu hóa toàn cầu. Sau sự cố, rà soát cả **cookie phiên, recovery codes, quyền ứng dụng đã cấp** và credential mới bị thêm trái phép.

## 11. Chọn loại authenticator cho người dùng cá nhân và tổ chức

| Tình huống | Lựa chọn gợi ý | Điểm bắt buộc kiểm tra |
|---|---|---|
| Người dùng cá nhân có điện thoại/laptop riêng | Passkey nền tảng được hỗ trợ, phương án dự phòng an toàn | Kiểm soát tài khoản đồng bộ, khóa màn hình, recovery |
| Quản trị viên truy cập hệ thống nhạy cảm | Khóa bảo mật được tổ chức phê duyệt hoặc credential gắn thiết bị theo policy | UV/PIN, quản lý vòng đời thiết bị, credential dự phòng |
| Nhân viên dùng nhiều máy trạm được quản lý | Khóa ngoài mang theo hoặc xác thực liên thiết bị | Quyền sử dụng trên máy được phép, cổng/NFC, bảo vệ trình duyệt |
| Môi trường cấm sao chép credential | Authenticator/credential có bảo đảm **device-bound** phù hợp | Bằng chứng kỹ thuật, attestation nếu chính sách cần, recovery |
| Người dùng khó thao tác USB/NFC hoặc không thể dùng sinh trắc | Authenticator nền tảng, PIN hoặc lựa chọn tiếp cận phù hợp | Tính tương thích, hỗ trợ accessibility, không khóa người dùng hợp lệ |
| Người dùng dễ mất thiết bị hoặc thay máy thường xuyên | Passkey đồng bộ được bảo vệ và/hoặc khóa dự phòng | Bảo vệ tài khoản đồng bộ, thêm thiết bị, khôi phục và thu hồi |

### 11.1. Chính sách kỹ thuật quan trọng hơn nhãn sản phẩm

Khi đặt yêu cầu cho hệ thống:

- Xác định **đăng nhập phải có UV hay chỉ UP**, và verifier phải kiểm tra đáp ứng thực tế.
- Chọn mức bảo đảm cần đạt theo **bản tiêu chuẩn** và quy định đang áp dụng; không suy từ một logo FIDO hoặc từ có sinh trắc là đủ mọi cấp bảo đảm.
- Quy định có cho phép **passkey đồng bộ** hay yêu cầu **credential gắn thiết bị**; làm rõ chính sách backup/recovery.
- Kiểm soát việc **thêm/gỡ credential, thay đổi recovery, cấp quyền quản trị**, không chỉ luồng sign-in.
- Có phương án cho thiết bị không tương thích, mất/hỏng và nhu cầu tiếp cận đặc biệt.

### 11.2. Attestation có vai trò gì?

**Attestation** có thể cung cấp một số thông tin để dịch vụ đánh giá **loại/nguồn gốc authenticator** trong lúc đăng ký. Một tổ chức quản trị thiết bị có thể dùng chính sách attestation và metadata để kiểm tra loại khóa được chấp thuận, nếu client/authenticator/dịch vụ hỗ trợ.

Nhưng **attestation không tự chứng minh danh tính con người đang cầm khóa**, không thay cho user verification và có thể có giới hạn **riêng tư/khả dụng**. Nhiều dịch vụ tiêu dùng không cần yêu cầu attestation chặt. Chỉ yêu cầu dữ liệu này khi mô hình rủi ro và chính sách hỗ trợ, không coi việc thiếu attestation là bằng chứng mặc định rằng passkey không an toàn.

## 12. Thực hành an toàn: hai kịch bản không cần lập trình

### Kịch bản A — Đăng ký khóa bảo mật dự phòng

**Mục đích:** Hiểu ràng buộc credential và khả năng phục hồi nếu mất thiết bị chính.

**Điều kiện:** Chỉ dùng **tài khoản lab hoặc tài khoản cá nhân do chính bạn sở hữu**, dịch vụ có hỗ trợ WebAuthn/FIDO2, và một khóa bảo mật tương thích. Không thử trên tài khoản người khác hoặc tài khoản production chưa được phép.

1. Kiểm tra địa chỉ chính thức và mở trang **Security / Passkeys / Security keys**.
2. Ghi nhận danh sách authenticator đã đăng ký **theo nhãn/loại**, không chụp màn hình chứa mã recovery hoặc token nhạy cảm.
3. Đăng ký khóa dự phòng; làm theo yêu cầu chạm/PIN của **dịch vụ và thiết bị**, không tự bỏ qua kiểm tra.
4. Kiểm tra khóa mới có thể đăng nhập trong một **phiên thử riêng**; không đăng xuất đồng thời khỏi mọi thiết bị khi chưa có recovery.
5. Xác nhận trang quản lý hiển thị **hai credential riêng** và hiểu cách gỡ đúng credential nếu một khóa mất.

**Kết quả cần giải thích:** Vì sao thêm khóa B không biến một lần đăng nhập bằng khóa A thành “hai yếu tố”, và khi khóa A mất cần gỡ credential nào?

### Kịch bản B — So sánh passkey nền tảng và khóa ngoài

**Mục đích:** Nhìn rõ khác biệt giữa **nơi quản lý khóa** và **cách xác minh người dùng**.

Với môi trường lab được cho phép, thử đăng nhập cùng dịch vụ bằng một passkey trên laptop và một khóa bảo mật ngoài. Quan sát:

| Câu hỏi quan sát | Passkey nền tảng | Khóa bảo mật ngoài |
|---|---|---|
| Bước người dùng thực hiện | PIN/vân tay/khuôn mặt hay cơ chế khác? | Chạm, PIN hay sinh trắc trên khóa? |
| Cần kết nối thiết bị khác? | Có thể không | Thường cắm/chạm hoặc kết nối tương thích |
| Có thể dùng ở máy khác? | Đồng bộ, xác thực liên thiết bị hay không? | Mang khóa sang nếu hệ thống hỗ trợ |
| Dịch vụ lưu gì? | Public key/credential ID | Public key/credential ID riêng |
| Nếu mất thiết bị thì sao? | Recovery hoặc passkey đồng bộ theo policy | Khóa dự phòng hoặc re-enrollment |

**Không cố xuất private key**, không cài công cụ trích xuất credential và không yêu cầu người khác cung cấp PIN/sinh trắc. Quan sát qua giao diện và trang quản lý credential là đủ cho bài thực hành.

## 13. Lỗi nhận thức và sự cố thường gặp

| Nhận định/biểu hiện | Giải thích đúng hoặc hướng xử lý |
|---|---|
| “Chạm khóa bảo mật là quét sinh trắc” | Chạm thường chỉ là UP; sinh trắc/PIN là các cơ chế UV khác |
| “Có passkey thì mọi đăng nhập tự đạt MFA” | Cần kiểm tra UV thực tế, chính sách và đặc tính authenticator |
| “Website giữ vân tay để đối chiếu” | Với WebAuthn phổ biến, việc xác minh sinh trắc ở cục bộ; website kiểm tra assertion |
| “Passkey đồng bộ và khóa device-bound giống nhau” | Khác mô hình lưu, xuất/đồng bộ, recovery và mất thiết bị |
| “Discoverable credential nghĩa là syncable passkey” | Discoverable nói về **cách tìm credential**, không nói về đồng bộ |
| “Đăng ký hai khóa là mỗi lần đăng nhập phải dùng hai khóa” | Hai credential có thể là lựa chọn thay thế, chỉ dùng một trong một lần |
| Khóa ngoài không được phát hiện | Kiểm tra trình duyệt/hệ điều hành, USB/NFC, giao thức FIDO2 được thiết bị hỗ trợ và chính sách dịch vụ |
| Thiết bị yêu cầu PIN nhưng người dùng không nhớ | Dùng phương án recovery chính thức; không đoán liên tục hoặc reset khóa khi chưa hiểu tác động |
| Passkey có trên điện thoại nhưng không thấy trên laptop | Kiểm tra tài khoản đồng bộ, quyền truy cập, hỗ trợ liên thiết bị và trạng thái credential tại dịch vụ |
| Đăng nhập WebAuthn thành công nhưng tài khoản vẫn có hoạt động lạ | Kiểm tra session, thiết bị, recovery và quyền ứng dụng; không tự kết luận giao thức đã bị phá |
| Đổi thiết bị xong không thấy passkey | Có thể là credential device-bound không được đồng bộ; cần thiết bị dự phòng hoặc re-enrollment |

## 14. Câu hỏi tự kiểm tra có đáp án

**1. Khóa ngoài và platform authenticator khác nhau chủ yếu ở đâu?**  
Khóa ngoài là authenticator chuyên dụng thường mang sang nhiều máy; platform authenticator tích hợp hoặc được quản lý trên thiết bị. Cả hai có thể tạo chữ ký WebAuthn theo cùng nguyên tắc.

**2. Khóa chỉ cần chạm có chắc là MFA không?**  
Không. Chạm thường là **user presence**, không tự chứng minh đã có **user verification** bằng kiến thức/sinh trắc; cần xét chính sách và phương pháp thực sự được kiểm tra.

**3. Dịch vụ lưu private key của passkey để xác minh chữ ký?**  
Không. Dịch vụ lưu **public key và credential ID**; private key do authenticator hoặc hệ sinh thái quản lý khóa được bảo vệ, không gửi đến relying party trong luồng WebAuthn.

**4. Passkey đồng bộ có tự mất khả năng chống phishing không?**  
Không. Nó vẫn có thể dùng WebAuthn với RP ID/origin binding. Rủi ro thay đổi ở **đồng bộ, khôi phục và quản lý thiết bị**, không phải tự động trở thành mã OTP có thể chuyển tiếp.

**5. Vì sao cần hai khóa/đường dự phòng?**  
Để người dùng có đường đăng nhập hợp lệ khi thiết bị chính mất/hỏng. Đăng ký hai khóa không có nghĩa hai khóa đều được dùng trong cùng một lần xác thực.

**6. Nếu cookie phiên bị đánh cắp sau một lần đăng nhập bằng FIDO2 thì sao?**  
Phishing-resistant authentication **không tự bảo vệ mọi session token**. Dịch vụ vẫn cần thu hồi phiên, bảo vệ endpoint, kiểm soát token và yêu cầu xác thực lại cho thao tác nhạy cảm.

## 15. Checklist đánh giá và tài liệu tham khảo

### Checklist

- [ ] Phân biệt được **khóa ngoài/roaming authenticator** và **platform authenticator**.
- [ ] Hiểu vai trò của **WebAuthn, CTAP, RP ID/origin, challenge, public/private key**.
- [ ] Không nhầm **UP** với **UV** hoặc cho rằng mọi khóa có sinh trắc.
- [ ] Xác định credential có **device-bound**, **syncable** và/hoặc **discoverable** theo thông tin kỹ thuật, không suy từ tên thương mại.
- [ ] Dịch vụ yêu cầu và kiểm tra đúng **UV/chính sách MFA** theo mức bảo đảm cần thiết.
- [ ] Có ít nhất một đường **khôi phục hoặc credential dự phòng** đã được phê duyệt.
- [ ] Có thể gỡ/thu hồi **đúng credential** khi thiết bị mất, đồng thời rà soát session/recovery.
- [ ] Quy trình thêm authenticator mới có xác thực lại, thông báo và ghi audit phù hợp.
- [ ] Không đánh đồng **chống phishing** với miễn nhiễm trước malware, chiếm phiên hoặc recovery yếu.
- [ ] Bảo đảm thiết bị và phương thức đăng nhập **phù hợp nhu cầu tiếp cận** của người dùng.

### Tài liệu tra cứu

- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): registration, authentication, origin, RP ID, UP/UV và public-key credentials.
- [FIDO Alliance — FIDO2](https://fidoalliance.org/fido2/): vai trò WebAuthn và CTAP, thiết bị và ứng dụng của chuẩn FIDO2.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkeys, trải nghiệm không password, thiết bị và khôi phục.
- [NIST — Digital Identity Guidelines / SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): quản lý authenticator, mức bảo đảm, phishing resistance và phiên.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn phương thức, quản lý vòng đời, khôi phục và rủi ro MFA.

**Kết luận:** Khóa bảo mật phần cứng và bộ xác thực nền tảng cùng có thể dùng **mật mã WebAuthn chống phishing**, nhưng khác ở **nơi quản lý khóa, tính di động, cơ chế UP/UV và cách khôi phục**. Chọn loại phù hợp cần xem cả chính sách xác thực, bảo vệ thiết bị, credential dự phòng và phiên đăng nhập, thay vì chỉ đếm thiết bị hoặc dựa vào nhãn “passkey” hay “sinh trắc”.
