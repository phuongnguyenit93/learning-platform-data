# Sinh trắc học, PIN cục bộ, attestation và ranh giới tin cậy

> **Chương:** FIDO2, passkey và sinh trắc học  
> **Phạm vi module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố, các yếu tố và mức bảo đảm liên quan. Nội dung là **bảo mật nói chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay nhà cung cấp.

## 1. Vấn đề: “đăng nhập bằng vân tay” thực sự chứng minh điều gì?

Một người đăng ký passkey để đăng nhập dịch vụ. Khi đăng nhập lần sau, trình duyệt hiển thị hộp thoại, người dùng chạm vân tay và truy cập thành công. Nhóm vận hành báo cáo: “Máy chủ đã xác minh dấu vân tay của người dùng bằng FIDO2”.

Phát biểu đó **không chính xác trong mô hình WebAuthn/passkey thông thường**. Máy chủ (*Relying Party*, RP) không nhận ảnh vân tay, khuôn mặt hoặc mã PIN cục bộ. Thiết bị thực hiện **user verification (UV)**, cho phép dùng khóa riêng đã đăng ký, rồi ký một thử thách mật mã ràng buộc với RP. Máy chủ xác minh **chữ ký và các cờ trong dữ liệu được ký**, chứ không tự so khớp vân tay.

Trong một trường hợp khác, đội an ninh yêu cầu chỉ cho phép khóa bảo mật phần cứng. Họ nhìn thấy `AAGUID` hoặc thông tin `attestation` rồi kết luận “mọi passkey đăng ký qua đây đều không thể sao chép”. Kết luận ấy cũng chưa đủ: **attestation phải được kiểm chứng theo chính sách**, và cần phân biệt **khả năng sao lưu/đồng bộ khóa**, phần cứng bảo vệ khóa, đăng ký tài khoản và sự kiện xác thực hiện tại.

Bài học trả lời bốn câu hỏi:

1. **Sinh trắc hoặc PIN cục bộ làm nhiệm vụ gì?** Đó có phải bí mật gửi tới website không?
2. **Máy chủ chứng minh được gì?** Chữ ký, nguồn gốc (*origin*), RP ID, cờ hiện diện/xác minh người dùng và trạng thái credential.
3. **Attestation chứng minh được gì?** Thông tin về nguồn gốc/loại authenticator ở giai đoạn đăng ký, với các giới hạn về độ tin cậy và quyền riêng tư.
4. **Ranh giới tin cậy nằm ở đâu?** Giữa người dùng, cảm biến, hệ điều hành, authenticator, trình duyệt, RP, nhà cung cấp đồng bộ và quy trình khôi phục.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **user presence (UP)** với **user verification (UV)**; hiểu tại sao chạm khóa không mặc nhiên là hai yếu tố.
- Giải thích vai trò của **PIN cục bộ** và **sinh trắc** như yếu tố kích hoạt authenticator, không phải mật khẩu web.
- Phân biệt **sinh trắc cục bộ** với hệ thống thu thập/so khớp sinh trắc ở máy chủ.
- Mô tả luồng **WebAuthn registration** và **authentication** cùng bằng chứng được RP xác minh.
- Phân biệt **attestation tại đăng ký** với **assertion có chữ ký tại đăng nhập**.
- Hiểu ý nghĩa của `UV`, `UP`, `BE`, `BS`, `AAGUID` và `signCount` mà không suy diễn quá mức.
- Đánh giá passkey đồng bộ, passkey gắn thiết bị, khóa phần cứng và khả năng đáp ứng AAL2/AAL3 theo chứng cứ.
- Xây dựng chính sách an toàn và riêng tư cho đăng ký, xác thực, thay thiết bị, khôi phục và người dùng không thể sử dụng sinh trắc.

## 2. Hệ sinh thái FIDO2/WebAuthn và các bên tham gia

**FIDO2** kết hợp chuẩn **WebAuthn** (giao diện/giao thức giữa ứng dụng web và client để dùng khóa công khai) với **CTAP** (giao thức tương tác giữa client và authenticator, ví dụ khóa bảo mật rời). Nền tảng có thể có **platform authenticator** tích hợp trong thiết bị hoặc **roaming authenticator** như khóa bảo mật USB/NFC.

**Passkey** thường chỉ credential khóa công khai FIDO được dùng để xác thực. Một passkey có thể **gắn với một thiết bị** hoặc **được đồng bộ** thông qua một hệ sinh thái quản lý passkey. Cách sinh trắc/PIN được dùng để kích hoạt credential phụ thuộc authenticator và chính sách đã cấu hình.

| Thành phần | Trách nhiệm | Những gì không nên giả định |
|---|---|---|
| **Người dùng** | Chủ động yêu cầu đăng ký/đăng nhập, sử dụng thiết bị | Cảm biến nhận diện được ai thì đã có quyền truy cập |
| **Cảm biến và bộ xử lý sinh trắc** | Thu mẫu, so khớp theo ngưỡng, có thể chống giả mạo | Ảnh/mẫu sinh trắc luôn chính xác hoặc không thể đánh cắp |
| **Authenticator** | Tạo/giữ credential private key, thực thi UP/UV, ký challenge | Mọi authenticator đều giữ khóa không thể xuất |
| **Hệ điều hành/thiết bị** | Điều phối prompt, quyền truy cập cảm biến, phần cứng bảo mật | Thiết bị không thể bị malware can thiệp |
| **Trình duyệt/WebAuthn client** | Kiểm tra origin/RP ID, gọi authenticator và chuyển kết quả | RP có thể tin mọi trường do JavaScript tự tạo |
| **Relying Party (RP)** | Sinh challenge, xác minh assertion/attestation và áp chính sách | RP đã trực tiếp nhận PIN hoặc dấu vân tay |
| **Nhà cung cấp đồng bộ passkey** | Đồng bộ/khôi phục credential được phép đồng bộ | Mọi passkey đều đồng bộ hoặc không thể bị chiếm qua recovery |
| **CSP/IdP nếu có** | Quản lý tài khoản và kết quả xác thực/federation | Kết quả SSO tự phản ánh đúng AAL nếu thiếu hợp đồng |

### 2.1. Các ranh giới tin cậy điển hình

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"PIN / vân tay / khuôn mặt"| L["Xác minh cục bộ"]
    L --> A["Authenticator: private key"]
    A -->|"WebAuthn assertion được ký"| B["Trình duyệt / client"]
    B -->|"TLS + challenge response"| R["RP / verifier"]
    R -->|"Xác minh bằng public key"| D["Credential record"]
    S["Nhà cung cấp đồng bộ (nếu có)"] -.->|"Phân phối credential hợp lệ"| A
~~~

Hình trên đơn giản hóa một quá trình đăng nhập. **PIN/mẫu sinh trắc đi vào vùng xác minh cục bộ**, trong khi RP nhận **chữ ký và metadata giao thức**. Đồng bộ passkey, nếu được bật, là **một ranh giới tin cậy bổ sung**, khác với quá trình đăng nhập.

Trong triển khai WebAuthn thông thường, sinh trắc được kiểm tra tại authenticator và **không chuyển cho RP**. Tuy nhiên điều đó **không phải cam kết rằng hệ điều hành, ứng dụng khác hay cảm biến không bao giờ truy cập dữ liệu sinh trắc**. Mọi nền tảng phải được đánh giá theo triển khai cụ thể.

## 3. Sinh trắc học: yếu tố người dùng là ai, không phải khóa ký

Sinh trắc có thể dùng dấu vân tay, đặc điểm khuôn mặt, mống mắt hoặc một số đặc điểm hành vi. Trong cơ chế **local biometric user verification**, mẫu mới được so với mẫu tham chiếu lưu trong vùng do nền tảng/authenticator quản lý; kết quả cho phép sử dụng private key cho **một thao tác xác thực phù hợp**.

Phân biệt ba đối tượng:

1. **Mẫu sinh trắc mới** (*sample*): ảnh/đặc trưng thu trong một lần quét.
2. **Mẫu tham chiếu/biometric template**: dữ liệu được thiết bị dùng để so khớp; không nhất thiết là ảnh gốc, nhưng vẫn nhạy cảm.
3. **Credential private key**: khóa mật mã dùng ký challenge WebAuthn; **không phải** vân tay hay khuôn mặt.

Ví dụ: người dùng chạm vân tay → hệ thống cục bộ xác nhận khớp → authenticator dùng private key ký thử thách của dịch vụ. Dịch vụ kiểm tra chữ ký. Nó **không giải mã chữ ký để lấy lại dấu vân tay**, vì chữ ký không chứa dấu vân tay.

### 3.1. Sinh trắc có đặc điểm khác mật khẩu

| Đặc điểm | Sinh trắc học | Mật khẩu/PIN |
|---|---|---|
| Bản chất | Đặc điểm cơ thể/hành vi, so khớp xác suất | Bí mật ký tự, thường so khớp theo quy tắc xác định |
| Có thể thay khi lộ? | Khó hoặc không thể thay đặc điểm sinh học | Có thể thay |
| Có nguy cơ bị quan sát? | Ảnh khuôn mặt, dấu vân tay để lại trên vật | Có thể bị nhìn trộm, ghi lại, đoán |
| Kết quả so khớp | Có xác suất chấp nhận nhầm/từ chối nhầm | Đúng/sai theo bí mật và kiểm soát thử |
| Vai trò trong FIDO2 | Thường là **activation factor** | PIN cục bộ có thể là activation factor khác |
| Có được gửi cho RP? | **Không** trong WebAuthn local UV thông thường | **Không** đối với PIN cục bộ authenticator |

**Sinh trắc không phải một bí mật có thể xoay vòng như password.** Rò rỉ template, ảnh hoặc dữ liệu cảm biến có thể ảnh hưởng quyền riêng tư lâu dài. Vì thế mô hình WebAuthn ưu tiên xử lý sinh trắc tại thiết bị là một lợi thế về giảm thu thập dữ liệu tại RP, nhưng việc bảo vệ thiết bị và dữ liệu cục bộ vẫn quan trọng.

### 3.2. Lỗi nhận diện và chống giả mạo

Hai chỉ số cơ bản:

- **False Match Rate (FMR):** xác suất hệ thống chấp nhận nhầm một so sánh của người không đúng khi thử như người hợp lệ.
- **False Non-Match Rate (FNMR):** xác suất từ chối nhầm người hợp lệ trong điều kiện thử tương ứng.

FMR thấp không có nghĩa miễn nhiễm ảnh giả, mặt nạ, dấu vân tay giả hoặc **presentation attack**. Cần đánh giá **Presentation Attack Detection (PAD)** và độ tin cậy của cảm biến. Một kẻ kiểm soát thiết bị cũng có thể tìm cách đưa dữ liệu giả vào đường cảm biến (*injection attack*); đây là rủi ro khác với đưa một ảnh trước camera.

Theo **NIST SP 800-63B-4**, trong phạm vi yêu cầu của tiêu chuẩn: hệ thống sinh trắc phải đạt FMR **không quá 1/10.000** theo các nhóm nhân khẩu liên quan, FNMR **nên dưới 5%**, PAD **bắt buộc cho nhận diện khuôn mặt**, **được khuyến nghị cho vân tay/mống mắt**; **so khớp sinh trắc bằng giọng nói không được sử dụng** cho cơ chế mà NIST quy định. Những ngưỡng này không tự chứng minh một thiết bị cụ thể đạt chuẩn: phải có kiểm thử/đánh giá tương ứng.

**Lưu ý:** giọng nói tự động đọc OTP qua cuộc gọi là một chức năng giao tiếp, **không phải** so khớp *voice biometrics*. Không nhầm hai khái niệm khi đọc giới hạn của NIST.

### 3.3. Không ép mọi người phải dùng sinh trắc

Người dùng có thể không thể cung cấp vân tay, khuôn mặt hoặc không muốn xử lý dữ liệu sinh trắc. NIST SP 800-63B-4 yêu cầu có **lựa chọn xác thực không sử dụng sinh trắc**. Với WebAuthn, một PIN cục bộ đủ điều kiện có thể thay thế sinh trắc để kích hoạt authenticator.

Thiết kế khả dụng cần tính tới găng tay, thương tích, điều kiện ánh sáng, thay đổi đặc điểm khuôn mặt, thiết bị dùng chung, người khuyết tật và quyền riêng tư. **Không nên hạ cấp sang email/SMS yếu hơn một cách tự động** chỉ vì người dùng không thể dùng sinh trắc; hãy cung cấp phương thức thay thế đạt mức bảo đảm của hành động.

## 4. PIN cục bộ: yếu tố kích hoạt khóa, không phải mật khẩu website

Một **local PIN** của thiết bị hoặc authenticator được dùng để **cho phép sử dụng khóa riêng**. Nó khác với password đăng nhập do RP trực tiếp kiểm tra.

~~~text
Mật khẩu tài khoản:
  người dùng -> website/verifier -> kiểm tra bí mật phía dịch vụ

PIN cục bộ của FIDO authenticator:
  người dùng -> thiết bị/authenticator -> kiểm tra tại thiết bị
  authenticator -> ký challenge -> RP xác minh chữ ký + cờ UV
~~~

**PIN cục bộ không được gửi cho RP trong luồng WebAuthn thông thường.** RP cũng không biết PIN là bao nhiêu hay nó có bao nhiêu ký tự; RP nhận bằng chứng mật mã và cờ xác minh người dùng theo giao thức.

### 4.1. Vì sao một PIN ngắn vẫn có thể phù hợp trong thiết bị bảo vệ?

Với mật khẩu trực tuyến, kẻ tấn công có thể cố đoán từ xa nếu verifier không kiểm soát tốt. Với **PIN cục bộ**, authenticator có thể giới hạn số lần nhập sai bằng phần cứng/phần mềm an toàn, áp dụng độ trễ, khóa tạm thời hoặc quy trình đặt lại khi vượt ngưỡng.

**Điều kiện quan trọng không phải “PIN bốn số luôn đủ”**, mà là:

- PIN có được kiểm tra **trong vùng tin cậy phù hợp**?
- Số lần thử có được giới hạn và chống reset bộ đếm trái phép?
- Khóa riêng có được bảo vệ nếu attacker đánh cắp thiết bị hoặc có quyền kiểm soát hệ điều hành?
- Nếu quên PIN, cơ chế reset có giữ an toàn của credential đã đăng ký?
- Chính sách có yêu cầu PIN/UV tại lần xác thực cần mức bảo đảm cao không?

Một PIN ngắn **không giới hạn thử sai** hoặc được truyền lên máy chủ như mật khẩu yếu là thiết kế khác, không được hưởng lợi từ cơ chế local UV.

### 4.2. Mở khóa điện thoại không luôn đồng nghĩa vừa xác thực FIDO

Người dùng có thể mở khóa điện thoại từ nhiều phút trước khi website yêu cầu xác thực. Việc thiết bị đang ở trạng thái “đã mở khóa” **không đủ bằng chứng** để RP tùy ý tuyên bố vừa có UV cho challenge này.

Authenticator phải tạo **kết quả UV theo giao thức** và RP phải kiểm tra nó. Cơ chế platform có thể quản lý một phiên UV/activation hợp lệ theo quy tắc thiết bị; người dùng không nhất thiết thấy prompt PIN trên **mọi** request. Tuy nhiên phải đáp ứng yêu cầu của mức bảo đảm đã chọn. Trong ngữ cảnh NIST sử dụng sinh trắc làm activation factor, việc trình diện/so khớp phải gắn với thao tác xác thực theo yêu cầu, không được lấy việc mở khóa host từ trước thay thế một cách tùy tiện.

### 4.3. PIN và sinh trắc là hai **phương án** UV, không nhất thiết là hai yếu tố cộng dồn

Nếu authenticator dùng vân tay hoặc PIN để kích hoạt private key, thì:

- **Private key trên thiết bị** biểu đạt yếu tố sở hữu authenticator.
- **PIN** là yếu tố biết dùng để kích hoạt.
- **Sinh trắc** là yếu tố vốn có dùng để kích hoạt.

Không phải cứ dùng **cả PIN và vân tay** mới là MFA; một authenticator mật mã có UV phù hợp đã có thể là **multi-factor cryptographic authenticator** khi các yêu cầu khác đáp ứng. Ngược lại, hai thao tác trên **cùng nhóm** (như hai mật khẩu) không tạo thêm nhóm yếu tố.

## 5. User Presence (UP) và User Verification (UV) khác nhau

Đây là hai tín hiệu cốt lõi trong WebAuthn:

| Tín hiệu | Ý nghĩa | Ví dụ | Điều không chứng minh |
|---|---|---|---|
| **UP — User Presence** | Authenticator nhận dấu hiệu người dùng có tương tác/hiện diện | Chạm khóa bảo mật | Người dùng đã xác minh PIN/sinh trắc |
| **UV — User Verification** | Authenticator đã thực hiện phép xác minh người dùng cục bộ theo phương thức được hỗ trợ | PIN hoặc biometric match | RP biết chính xác phương thức nào được dùng |
| **UP + UV** | Hai kết quả có thể cùng hiện trong dữ liệu xác thực | Vân tay trong một thao tác trên platform authenticator | Tự động đạt AAL3 hoặc thiết bị không thể sao chép |
| **UP = 1, UV = 0** | Có tương tác, chưa có bằng chứng UV | Chạm khóa không có PIN | Multi-factor cryptographic authenticator |
| **UP = 0** | Thiếu tín hiệu hiện diện | Giao thức không đáp ứng điều kiện UP tương ứng | Có thể được RP tự ý bỏ qua mọi kiểm tra |

### 5.1. Cờ UV nằm trong dữ liệu được ký

Trong một WebAuthn assertion, authenticator tạo `authenticatorData` chứa `rpIdHash`, `flags` và thông tin khác, sau đó ký dữ liệu đã quy định cùng hash của `clientDataJSON`. **Cờ UV không phải lời hứa đơn thuần từ JavaScript của website**; nó là một phần của dữ liệu được bảo vệ bởi chữ ký của private key authenticator.

Tuy vậy, RP phải **tự xác minh chữ ký, challenge, origin, RP ID và chính sách UV**. Việc thư viện giao diện hiển thị “Biometrics successful” không thay thế xác minh tại máy chủ.

### 5.2. Yêu cầu UV cần cả phía client và phía RP

Khi thao tác nhạy cảm cần UV, RP có thể đặt `userVerification: "required"` trong yêu cầu WebAuthn. Nhưng **gửi yêu cầu không đủ**. Phía RP phải kiểm tra `UV = 1` trong phản hồi đã xác minh; nếu `UV = 0` thì từ chối đối với chính sách đó.

Các chế độ `preferred` và `discouraged` có vai trò tương tác người dùng, nhưng không được dùng làm căn cứ ngầm rằng authenticator đã xác minh thêm yếu tố. Trong bối cảnh đồng bộ passkey theo NIST, nếu không có UV thì không được tự tính đó là **multi-factor cryptographic authenticator**.

### 5.3. Có thể biết người dùng dùng vân tay hay PIN không?

**Cờ UV chỉ nói rằng phép xác minh cục bộ đã hoàn tất**, không mặc định nói **vân tay, khuôn mặt hay PIN**. Có extension cung cấp thêm tín hiệu về phương thức UV trong một số cấu hình, nhưng độ hỗ trợ, quyền riêng tư và tính đáng tin phải được đánh giá riêng.

Với nhiều dịch vụ, RP **không cần biết phương thức cụ thể** để cho phép đăng nhập. Chính sách nên ưu tiên kết quả UV và mức bảo vệ của authenticator, thay vì thu thập loại sinh trắc nếu không có mục đích chính đáng.

## 6. Hai nghi thức WebAuthn: đăng ký và đăng nhập

**Attestation** và **assertion** xuất hiện ở hai giai đoạn khác nhau. Đặt chúng cạnh nhau giúp tránh sai lầm về bằng chứng.

### 6.1. Đăng ký (registration/credential creation)

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant R as RP / dịch vụ
    participant C as Trình duyệt/client
    participant A as Authenticator
    U->>R: Yêu cầu đăng ký passkey
    R-->>C: Challenge + RP ID + chính sách
    C->>A: Tạo credential cho RP
    A->>A: Xác minh UP/UV theo policy; sinh cặp khóa
    A-->>C: Public key + credential ID + attestation object
    C-->>R: Client data + kết quả đăng ký
    R->>R: Kiểm tra challenge/origin/RP ID và policy attestation
    R->>R: Lưu public key, credential ID và metadata cần thiết
~~~

Trong giai đoạn này:

1. RP sinh **challenge ngẫu nhiên dùng một lần**, cung cấp RP ID và cấu hình đăng ký.
2. Browser/client thực thi kiểm tra nguồn gốc yêu cầu WebAuthn.
3. Authenticator tạo cặp khóa cho RP; private key được quản lý trong authenticator hoặc hệ sinh thái credential được phép.
4. Authenticator trả **public key**, **credential ID**, **authenticator data**, và **attestation statement** (nếu có).
5. RP xác minh challenge, origin, RP ID và các điều kiện chính sách; kiểm tra attestation nếu có yêu cầu.
6. RP gắn credential vào tài khoản **đang được phép đăng ký authenticator**.

**Attestation không làm bước liên kết tài khoản trở nên an toàn nếu người đăng ký vốn là kẻ tấn công.** Trước khi thêm passkey mới, RP phải xác thực/ủy quyền việc binding theo rủi ro và bảo vệ chống session hijacking.

### 6.2. Đăng nhập (authentication/assertion)

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant R as RP / dịch vụ
    participant C as Trình duyệt/client
    participant A as Authenticator
    U->>R: Yêu cầu đăng nhập
    R-->>C: Challenge mới + RP ID + yêu cầu UV
    C->>A: Yêu cầu assertion
    A->>A: Kiểm tra UP/UV; dùng private key
    A-->>C: authenticatorData + signature + credential ID
    C-->>R: assertion + clientDataJSON
    R->>R: Kiểm tra public key/challenge/origin/RP ID/cờ UV
    R-->>U: Phiên hợp lệ nếu chính sách và quyền cho phép
~~~

Trong WebAuthn, dữ liệu được ký ở bước đăng nhập về nguyên tắc gồm:

~~~text
signedData = authenticatorData || SHA-256(clientDataJSON)
signature  = Sign(credentialPrivateKey, signedData)

RP kiểm tra:
  - type / challenge / origin trong clientDataJSON;
  - rpIdHash tương ứng RP ID hợp lệ;
  - credential ID thuộc tài khoản hoặc userHandle được phép;
  - chữ ký bằng public key đã đăng ký;
  - cờ UP và UV theo policy;
  - trạng thái/thuộc tính credential và chính sách phiên.
~~~

Đây là **diễn giải giao thức**, không phải đoạn mã sản xuất. Kết quả thành công cho thấy bên có quyền sử dụng credential private key đã ký challenge đúng RP, cùng những cờ xác thực cục bộ được kiểm chứng. RP **không** nhận private key, PIN hoặc dữ liệu sinh trắc.

### 6.3. Vì sao ràng buộc RP ID/origin chống phishing?

Credential của WebAuthn được đặt trong phạm vi một RP ID. Browser và authenticator thực thi kiểm tra nguồn gốc, và RP xác minh **origin**, **challenge** và `rpIdHash` khi nhận assertion. Một trang giả ở domain khác không thể lấy một assertion dùng hợp lệ cho RP thật bằng cách hỏi người dùng “nhập mã ký” theo mô hình OTP.

Điều này cung cấp **phishing resistance ở lớp giao thức** khi triển khai đúng. Nhưng không chống mọi dạng tấn công: session cookie bị lấy cắp, thiết bị bị kiểm soát, lỗi cấp quyền hoặc quy trình khôi phục yếu vẫn là những rủi ro riêng.

## 7. Attestation là gì, và không phải là gì?

**Attestation** là cơ chế cho phép RP nhận **bằng chứng về nguồn gốc hoặc đặc tính của authenticator tạo credential** trong **lần đăng ký**. Attestation có thể bao gồm thông tin loại thiết bị, chứng chỉ hoặc chứng thực được ký, tùy định dạng và chính sách trình duyệt/authenticator.

Nói ngắn gọn:

- **Attestation tại registration:** *“Credential được tạo bởi loại authenticator nào, có bằng chứng nguồn gốc/đặc tính nào đáng tin?”*
- **Assertion tại authentication:** *“Credential đã đăng ký có ký challenge mới cho RP này, và các cờ UP/UV của thao tác hiện tại ra sao?”*

Hai bằng chứng **không thay thế nhau**.

### 7.1. Chuỗi bằng chứng và chính sách tin cậy

~~~text
Kết quả đăng ký
   |
   +-- Credential public key và credential ID
   |
   +-- Authenticator data (bao gồm AAGUID, cờ...)
   |
   +-- Attestation statement (nếu được cung cấp)
           |
           +-- Chữ ký / chứng chỉ / định dạng attestation
           |
           +-- Trust anchors / metadata bên được phép công nhận
           |
           +-- Kiểm tra chính sách thiết bị của RP
~~~

Nếu RP cần bảo đảm thiết bị thuộc dòng đã được phê duyệt, quy trình đúng phải:

1. Xác minh đúng **định dạng attestation** và những trường liên quan.
2. Kiểm tra chữ ký và **chuỗi tin cậy** nếu loại attestation cung cấp chứng chỉ.
3. Đối chiếu **trust anchor** và metadata từ nguồn được tổ chức chấp nhận (ví dụ FIDO Metadata Service khi phù hợp).
4. Đánh giá trạng thái chứng nhận, cảnh báo an ninh và thuộc tính thiết bị từ metadata đã xác thực.
5. Áp chính sách chấp nhận/từ chối có giải trình rủi ro, kèm phương án khôi phục cho thiết bị khác.
6. Ghi đủ **bằng chứng tối thiểu** phục vụ audit, không giữ chứng chỉ nhận diện cá nhân nếu không cần.

**Không được suy ra tính xác thực của thiết bị chỉ từ một AAGUID tự khai báo**; WebAuthn nêu rõ AAGUID không thể chứng minh nguồn gốc nếu không có attestation phù hợp.

### 7.2. Attestation conveyance preference

Khi RP yêu cầu tạo credential, cấu hình `attestation` có thể mang các giá trị điển hình:

| Giá trị | Mục đích khái quát | Hệ quả chính sách |
|---|---|---|
| `none` | Không yêu cầu bằng chứng nguồn gốc authenticator | Tốt cho quyền riêng tư; không dùng để chứng minh model phần cứng cụ thể |
| `indirect` | Cho phép client trả dạng attestation đã được điều chỉnh/ẩn bớt thông tin | RP phải kiểm tra bằng chứng thực tế nhận được |
| `direct` | RP muốn nhận attestation do authenticator cung cấp | Trình duyệt/nền tảng có thể hạn chế để bảo vệ riêng tư; không bảo đảm lúc nào cũng có |
| `enterprise` | Phục vụ trường hợp doanh nghiệp quản lý thiết bị và có chính sách cho phép | Có thể tiết lộ thông tin nhận diện thiết bị; cần kiểm soát tổ chức và quyền riêng tư nghiêm ngặt |

**Yêu cầu `direct` không có nghĩa trình duyệt nhất định gửi được chứng chỉ mà RP mong muốn.** Nếu attestation bị lược bỏ hoặc không hợp lệ, RP phải có chính sách rõ: chấp nhận với mức bảo đảm khác, yêu cầu phương thức khác, hoặc từ chối thao tác cần thiết bị đã chứng nhận.

### 7.3. Attestation không chứng minh những điều sau

- Không chứng minh **danh tính pháp lý** của người cầm thiết bị.
- Không chứng minh người dùng đã **thực hiện UV trong mọi lần đăng nhập tương lai**.
- Không chứng minh browser/OS hoàn toàn không có malware.
- Không chứng minh mọi credential cùng model đều đang có private key non-exportable mà không đối chiếu thuộc tính/validation cần thiết.
- Không đảm bảo tài khoản đã đăng ký đúng người nếu **binding/recovery** yếu.
- Không tự trao quyền truy cập: **authorization** vẫn phải được đánh giá độc lập.

Attestation tốt là một nguồn bằng chứng cho **chính sách thiết bị/authenticator**, không phải “chứng nhận người dùng hợp lệ” hay một yếu tố xác thực mới.

## 8. Các cờ và metadata: biết giới hạn của từng tín hiệu

WebAuthn Level 3 định nghĩa cờ trong `authenticatorData`. RP phải xử lý chúng theo đúng giao thức và chính sách.

| Trường/cờ | Ý nghĩa cơ bản | Dùng để đánh giá | Không nên suy ra |
|---|---|---|---|
| `UP` | User Presence | Có tương tác người dùng | Có PIN/vân tay |
| `UV` | User Verification | Có xác minh người dùng cục bộ | Loại sinh trắc, AAL3 tự động |
| `BE` | Backup Eligibility | Credential có khả năng là multi-device/backup eligible | Khóa đã thực sự sao lưu |
| `BS` | Backup State | Trạng thái credential hiện đang được backup theo authenticator | Ai đã xem private key hoặc mức an toàn toàn bộ hệ thống đồng bộ |
| `AAGUID` | Định danh **loại authenticator** | Gợi ý model và kiểm tra kèm attestation | Một định danh duy nhất của người dùng hoặc thiết bị |
| `signCount` | Bộ đếm chữ ký nếu authenticator có dùng | Tín hiệu điều tra về clone/misuse khi thay đổi bất thường | Chứng minh tuyệt đối khóa không bị sao chép |

### 8.1. Trạng thái backup có nhiều mức

Bốn tổ hợp `BE/BS` cơ bản:

| BE | BS | Diễn giải |
|---:|---:|---|
| 0 | 0 | Credential **single-device** theo giao thức |
| 0 | 1 | Tổ hợp **không hợp lệ** |
| 1 | 0 | Credential **multi-device**, chưa ở trạng thái backed up |
| 1 | 1 | Credential multi-device, đang ở trạng thái backed up |

**BE = 1 không tự chứng minh khóa đã đồng bộ.** **BE = 0 không tự chứng minh khóa được bảo vệ trong secure hardware đúng tiêu chuẩn AAL3**. Nếu RP cần xác minh non-exportability, cần bằng chứng thiết bị/khóa và policy mạnh hơn cờ BE riêng lẻ.

### 8.2. `signCount` không phải công cụ phát hiện clone hoàn hảo

Một số authenticator không duy trì bộ đếm theo mỗi credential, có thể trả `signCount = 0`. Với nhiều thiết bị đồng bộ credential, counter có thể không tăng đơn điệu theo một chuỗi sự kiện mà RP dễ theo dõi.

Bộ đếm **có thể hỗ trợ nhận diện bất thường** nhưng không chứng minh “chưa từng bị clone” nếu nó không thay đổi, và không nên là bằng chứng duy nhất để từ chối đồng loạt passkey đồng bộ. Cần đối chiếu chính sách, loại credential và mô hình đe dọa.

### 8.3. Xử lý dữ liệu thiếu bằng chứng

Nếu RP không nhận được attestation có thể xác minh, không được ngầm gắn nhãn “đã xác nhận phần cứng đạt chuẩn”. Nếu `UV = 0`, không được gắn nhãn “đã xác minh sinh trắc”. Nếu `BE = 1`, không được quảng bá “private key không thể xuất”.

**Đánh giá bảo đảm luôn dựa trên bằng chứng thực nhận**, không dựa vào tên thương mại của authenticator hay phần tử giao diện.

## 9. Passkey đồng bộ và credential gắn thiết bị

Hai loại này cùng có thể dùng WebAuthn, nhưng đường lưu giữ khóa và phục hồi khác nhau.

| Khía cạnh | Device-bound / single-device credential | Syncable / multi-device credential |
|---|---|---|
| Private key | Thường được giữ trong authenticator cụ thể | Được quản lý để có thể sử dụng trên nhiều thiết bị theo nhà cung cấp |
| Đổi thiết bị | Thường phải đăng ký authenticator mới hoặc dùng dự phòng | Có thể khôi phục qua hệ sinh thái đồng bộ |
| Rủi ro nổi bật | Mất thiết bị, thiếu dự phòng, quy trình recovery | Chiếm account đồng bộ, phục hồi sai người, quản lý mã hóa/sync |
| Tính tiện dụng | Thường thấp hơn với nhiều thiết bị | Cao hơn cho người dùng nhiều thiết bị |
| Ý nghĩa đối với AAL | Có thể dùng làm nền đánh giá mức cao nếu đáp ứng mọi yêu cầu | Có thể đạt AAL2 nếu đáp ứng điều kiện; **không đạt AAL3** khi khóa có thể đồng bộ/xuất |
| Bằng chứng cần | Attestation/validation phần cứng, khóa và UV | UV, trạng thái BE/BS, chính sách bảo vệ sync/recovery |

**NIST SP 800-63B-4** cho phép syncable authenticators tại **AAL2** khi đáp ứng các điều kiện liên quan, nhưng **AAL3 yêu cầu private key không thể xuất và các đặc tính bảo vệ khóa**, nên credential có khả năng đồng bộ không phù hợp với yêu cầu non-exportability đó.

### 9.1. Cross-device authentication không đồng nghĩa đồng bộ passkey

Người dùng có thể đăng nhập trên máy tính bằng passkey đang nằm trên điện thoại, thông qua luồng xác thực chéo thiết bị do nền tảng hỗ trợ. Trong trường hợp này, **private key có thể vẫn ở điện thoại**; browser máy tính nhận kết quả đã ký thay vì nhận private key.

Đừng nhầm:

- **Sử dụng một passkey trên thiết bị khác qua giao thức xác thực chéo**: thiết bị giữ khóa có thể vẫn là một nơi.
- **Đồng bộ credential sang thiết bị khác**: khóa có thể được phân phối/khôi phục theo cơ chế của nhà cung cấp.

Đánh giá cần xem chính **credential properties**, không chỉ người dùng nói “tôi quét QR từ điện thoại”.

### 9.2. Nhà cung cấp đồng bộ là một ranh giới tin cậy khác

Các câu hỏi cần đánh giá:

- Khóa được mã hóa như thế nào trong quá trình đồng bộ và lưu trữ?
- Ai có thể khôi phục credential trên thiết bị mới?
- Những yếu tố nào cần để khôi phục tài khoản của nhà cung cấp?
- Người dùng có thể xem/gỡ thiết bị và credential đã đồng bộ không?
- Nếu tài khoản nhà cung cấp đồng bộ bị chiếm, quy trình thu hồi passkey tại RP hoạt động thế nào?
- Dữ liệu sự kiện đồng bộ có được ghi và bảo vệ để kiểm toán không?

Không thể kết luận một hệ thống đồng bộ an toàn hay không chỉ bằng việc tính năng có mặt. Cần xem model/triển khai và **recovery của nhà cung cấp**.

## 10. Mức bảo đảm AAL: bằng chứng cần và giới hạn

AAL (**Authenticator Assurance Level**) nói về mức bảo đảm của **quá trình xác thực thực tế**, không phải việc người dùng đã cài bao nhiêu thiết bị.

Theo NIST SP 800-63B-4:

- **AAL1:** có thể dùng một yếu tố hoặc nhiều yếu tố phù hợp.
- **AAL2:** yêu cầu hai yếu tố khác nhau; multi-factor cryptographic authenticator có **UV đủ điều kiện** có thể đáp ứng khi đồng thời thỏa điều kiện của tiêu chuẩn. Tại AAL2 phải có **một lựa chọn chống phishing**; lựa chọn đó được khuyến khích sử dụng.
- **AAL3:** cần authenticator mật mã **chống phishing**, private key **không thể xuất** và các điều kiện bổ sung về bảo vệ phần cứng, authentication intent, replay resistance và yếu tố khác theo quy định.

### 10.1. Ma trận kết luận theo bằng chứng

| Cấu hình thực tế | Nhận định hợp lý | Cần thêm gì trước khi kết luận đạt mức |
|---|---|---|
| Khóa bảo mật chỉ cần chạm; `UP=1, UV=0` | Có tương tác, chưa chứng minh yếu tố kích hoạt thứ hai | Nếu policy cần MFA, thêm yếu tố/UV đủ điều kiện |
| Passkey có UV bằng PIN cục bộ | Có thể là multi-factor cryptographic authenticator | Xác minh assertion và toàn bộ AAL2 requirements |
| Passkey có UV bằng sinh trắc cục bộ | Có thể là multi-factor cryptographic authenticator | Đảm bảo bảo vệ sinh trắc, verifier, phiên và chuẩn áp dụng |
| Passkey có `BE=1` và UV | Có thể là AAL2, không được nhận là non-exportable AAL3 | Đánh giá sync fabric, recovery, policy |
| Khóa phần cứng được attested, non-exportable và có PIN/UV | **Ứng viên AAL3** | Validation khóa/phần cứng, phishing resistance, intent, chính sách verifier và các yêu cầu đầy đủ |
| `attestation: none` nhưng login có UV | Có bằng chứng login, không có attestation provenance đáng tin từ bước đăng ký | Không được tuyên bố đã chứng nhận model phần cứng |
| Màn hình báo “Face ID thành công” nhưng RP không kiểm UV | Không có bằng chứng RP đã áp đúng chính sách UV | Phải xác minh cờ UV trong assertion hợp lệ |

**Không thể suy ra AAL3 từ đúng một cờ, đúng một kiểu cảm biến hay một chứng chỉ attestation riêng lẻ.** Khóa phần cứng không có UV vẫn có thể kết hợp với yếu tố khác theo các tổ hợp được NIST cho phép; việc phân loại cần dựa vào toàn bộ sự kiện xác thực.

### 10.2. Attestation có bắt buộc với mọi dịch vụ không?

Không. Với dịch vụ công cộng phục vụ đa dạng thiết bị, yêu cầu attestation chi tiết từ mọi authenticator có thể gây **giảm khả năng tương thích, khó tiếp cận và phát sinh rủi ro quyền riêng tư**. Khi rủi ro cần chứng minh thiết bị được quản lý hoặc phần cứng đạt đặc tính cụ thể, RP có thể xem attestation có kiểm chứng là một phần chính sách.

Câu hỏi đúng là **chính sách cần bằng chứng nào** chứ không phải “attestation càng nhiều dữ liệu càng tốt”.

## 11. Các ranh giới tấn công và yêu cầu bảo vệ

| Ranh giới | Kẻ tấn công có thể làm gì? | Biện pháp trọng tâm |
|---|---|---|
| Người dùng ↔ cảm biến | Dùng ảnh/mẫu giả, ép buộc, quan sát PIN | PAD phù hợp, giới hạn thử, hướng dẫn an toàn |
| Cảm biến ↔ OS/authenticator | Thay thế cảm biến, inject dữ liệu, malware thiết bị | Bảo vệ đường cảm biến, integrity và security hardware |
| PIN ↔ authenticator | Đoán PIN, reset sai phép, dùng PIN bị nhìn trộm | Rate limiting tại thiết bị, secure activation, quy trình recovery |
| Authenticator ↔ browser/client | Client bị can thiệp hoặc sai origin | WebAuthn origin/RP ID checks, TLS, cập nhật nền tảng |
| Browser/client ↔ RP | Replay/mix-up challenge, sai kiểm tra signature | Challenge mới, validate origin, RP ID, chữ ký, UP/UV |
| Đăng ký credential ↔ tài khoản | Kẻ xâm nhập session gắn khóa riêng của mình | Step-up trước binding, thông báo, audit và hạn chế tài khoản |
| Attestation ↔ chính sách thiết bị | Tin AAGUID tự khai báo, chuỗi chứng chỉ giả | Kiểm chứng trust path/metadata, xử lý attestation không có |
| Đồng bộ ↔ thiết bị mới | Chiếm tài khoản sync/recovery | Bảo vệ recovery, thiết bị được tin cậy, quản lý khóa |
| Phiên sau xác thực ↔ ứng dụng | Đánh cắp cookie, lỗi quyền, session fixation | Bảo vệ session, authorization, kiểm soát rủi ro và step-up |
| Hỗ trợ/khôi phục ↔ chủ tài khoản | Bypass passkey bằng kênh yếu | Quy trình khôi phục tương xứng, phân quyền và giám sát |

### 11.1. Không nhầm phishing resistance với “không thể bị chiếm tài khoản”

WebAuthn ràng buộc chữ ký với RP/challenge nên bảo vệ tốt trước trang đăng nhập giả lừa nhập OTP. Tuy nhiên:

- Malware hoặc trình duyệt bị kiểm soát có thể lạm dụng phiên đã đăng nhập.
- Kẻ tấn công có thể thuyết phục bộ phận hỗ trợ **thêm passkey của hắn**.
- Mất thiết bị hoặc mất tài khoản sync có thể mở đường chiếm credential.
- Lỗi authorization có thể cho tài khoản hợp lệ xem dữ liệu không được phép.

Do đó FIDO2 cần kết hợp **bảo vệ phiên, binding/recovery, kiểm toán và quyền tối thiểu**, chứ không thay thế chúng.

### 11.2. Không nhầm biometric login với kiểm chứng danh tính ban đầu

Nếu một người tự đăng ký tài khoản dưới tên người khác rồi tạo passkey, từ đó hệ thống có thể xác thực rất mạnh rằng **cùng bên kiểm soát credential đang đăng nhập**, nhưng chưa chứng minh họ là chủ danh tính pháp lý đã khai. **Identity proofing (IAL)** là lĩnh vực riêng với **AAL**.

Tương tự, dùng passkey không tự cấp quyền quản trị. RP phải kiểm tra **authorization** sau khi xác thực thành công.

## 12. Chính sách thiết kế theo rủi ro và quyền riêng tư

Một mẫu nguyên tắc thiết kế cho ba mức nhạy cảm:

| Ngữ cảnh | Chính sách đề xuất | Tại sao |
|---|---|---|
| Người dùng phổ thông | Cho đăng ký passkey đa dạng; yêu cầu UV khi cần MFA; cung cấp tùy chọn không sinh trắc | Giảm phishing, hỗ trợ accessibility, tránh thu sinh trắc ở RP |
| Thao tác nhạy cảm | Yêu cầu phiên có UV phù hợp và gần thời điểm thao tác; kiểm soát recovery/binding | Không dựa vào trạng thái “đã có passkey” cũ |
| Tài khoản đặc quyền với mục tiêu AAL3 | Authenticator non-exportable/hardware-protected đủ chuẩn, phishing-resistant, activation phù hợp; thiết lập attestation/thiết bị theo bằng chứng | Đòi bảo đảm về khóa và thiết bị vượt quá nhãn “passkey” |

Đây là **ma trận định hướng**, không phải bảng quy định mức AAL pháp lý cho từng ngành. Quyết định cuối cùng phải dựa trên đánh giá rủi ro, người dùng, yêu cầu tuân thủ và khả năng triển khai.

### 12.1. Quy tắc quyền riêng tư

1. **Không thu mẫu sinh trắc tại RP chỉ để làm WebAuthn.** RP chỉ cần xác minh bằng chứng giao thức; sinh trắc ở thiết bị.
2. Không lưu ảnh, template, bản ghi cảm biến hoặc PIN trong telemetry/ticket hỗ trợ.
3. Giảm thu thập attestation không cần thiết; **enterprise attestation** có thể tiết lộ định danh thiết bị và cần giới hạn đối tượng được phép sử dụng.
4. Đánh giá `AAGUID` và metadata là thông tin có thể góp phần fingerprinting; giới hạn retention và phân quyền.
5. Minh bạch về việc passkey có đồng bộ, dữ liệu nào RP lưu và cách người dùng quản lý/thu hồi.
6. Đảm bảo có lựa chọn xác thực **không sinh trắc** mà không tự làm suy giảm bảo đảm yêu cầu.
7. Xem quy trình quản lý trẻ em, thiết bị dùng chung và trường hợp hỗ trợ truy cập thay mặt người khác theo quy định tổ chức.

### 12.2. Thao tác đăng ký phải có quyền

Việc thêm credential mới là sự kiện bảo mật có tác động lớn. Một quy trình phù hợp cần:

- Đòi xác thực hiện tại đủ mạnh trước khi thêm passkey hoặc đổi phương thức.
- Bảo vệ chống CSRF/session takeover ở hành động nhạy cảm.
- Ghi nhận thiết bị và loại credential ở mức cần thiết; không lưu dữ liệu dư thừa.
- Thông báo qua kênh đáng tin rằng tài khoản vừa thêm authenticator.
- Cho xem và thu hồi authenticator đã đăng ký, với kiểm tra quyền thích hợp.
- Không cho kẻ chiếm phiên dễ dàng thêm một passkey rồi khóa chủ tài khoản thật.

## 13. Checklist kiểm thử nghiệm thu

### 13.1. Kiểm thử WebAuthn và bằng chứng xác thực

| Mã | Trường hợp thử | Kết quả cần |
|---|---|---|
| T01 | Đăng ký credential hợp lệ, challenge/origin đúng | Lưu public key/credential ID sau xác minh |
| T02 | Replay challenge đăng ký hoặc đăng nhập cũ | Từ chối |
| T03 | Assertion có `rpIdHash` không khớp | Từ chối |
| T04 | `clientDataJSON.origin` sai miền RP cho phép | Từ chối |
| T05 | Chữ ký không hợp lệ với public key đăng ký | Từ chối |
| T06 | Policy yêu cầu UV, assertion `UV=0` | **Từ chối** |
| T07 | Authenticator có `UP=1, UV=0` | Không tự ghi nhận hai yếu tố chỉ vì có chạm |
| T08 | UV bằng PIN cục bộ đủ điều kiện | RP chấp nhận theo policy, **không nhận PIN** |
| T09 | UV bằng sinh trắc cục bộ đủ điều kiện | RP chấp nhận theo policy, **không nhận mẫu sinh trắc** |
| T10 | Browser/client yêu cầu UV nhưng server không kiểm flag | **Fail** trong kiểm thử chính sách |
| T11 | Cờ `BE=0, BS=1` | Từ chối tổ hợp trạng thái không hợp lệ |
| T12 | `BE=1` trong luồng yêu cầu AAL3 non-exportable | Không tự tuyên bố đạt AAL3 |
| T13 | `signCount=0` từ authenticator hỗ trợ chế độ này | Không kết luận clone chỉ từ counter không tăng |
| T14 | Authenticator không trả attestation nhưng policy yêu cầu thiết bị có chứng cứ | Từ chối hoặc đưa vào phương thức khác theo policy |
| T15 | Attestation có chữ ký nhưng trust anchor không được chấp thuận | Không coi là đã chứng nhận thiết bị |
| T16 | AAGUID không có attestation kiểm chứng | Chỉ xem là gợi ý, không là chứng minh phần cứng |
| T17 | User đã mất authenticator và recovery kém | Không cho bypass bằng quy trình chưa được phê duyệt |
| T18 | Đăng nhập thành công nhưng người dùng không có authorization | Vẫn từ chối tài nguyên |
| T19 | Passkey đồng bộ được khôi phục trên thiết bị mới | Đánh giá chính sách AAL và quản lý sync/recovery |
| T20 | Thêm passkey mới trong phiên bị đánh cắp hoặc không step-up | Chặn việc binding trái phép |

**Kiểm thử an toàn:** dùng tài khoản, authenticator và thiết bị lab được phép; không thu ảnh sinh trắc thật, PIN thật hoặc certificate mang định danh cá nhân vào bài thực hành công khai.

### 13.2. Bằng chứng kiểm toán cần giữ

| Nhóm | Bằng chứng tối thiểu |
|---|---|
| **WebAuthn protocol** | Challenge/origin/RP ID checks, signature verification, UP/UV decisions |
| **Registration** | Tài khoản được phép bind credential, kết quả kiểm tra attestation nếu có |
| **Authenticator** | Credential type, backup eligibility/state, attestation verdict, chính sách chấp nhận |
| **Biometric/PIN policy** | Bằng chứng thiết bị có local UV phù hợp, giới hạn thử và phương án không sinh trắc |
| **AAL policy** | Yêu cầu theo hành động, kết quả sự kiện xác thực, thời hạn phiên |
| **Lifecycle** | Thêm/gỡ authenticator, sync/recovery, thông báo và audit |
| **Privacy** | Loại metadata được thu, retention, quyền truy cập và đánh giá thu thập attestation |

Không cần ghi nguyên assertion chứa mọi metadata hoặc **mẫu sinh trắc** vào log sản xuất để chứng minh hệ thống hoạt động. Ghi quyết định xác minh, thông tin chính sách và trường cần phục vụ kiểm toán theo nguyên tắc tối thiểu.

## 14. Tình huống phân tích

### Tình huống A — Chạm USB key nhưng không nhập PIN

Một ứng dụng nói “có khóa bảo mật nên đã có hai yếu tố”. Authenticator trả `UP=1, UV=0`.

**Phân tích:** chạm là bằng chứng hiện diện/intent, không phải một yếu tố biết hoặc sinh trắc. Nếu phiên yêu cầu MFA/AAL2 mà chỉ dùng một authenticator mật mã một yếu tố, phải có yếu tố bổ sung phù hợp hoặc yêu cầu UV. Không khẳng định AAL2 chỉ dựa vào thao tác chạm.

### Tình huống B — Người dùng mở khóa điện thoại bằng khuôn mặt buổi sáng

Đến chiều, trình duyệt thực hiện WebAuthn; dịch vụ lưu trạng thái “đã xác minh khuôn mặt” từ việc mở máy trước đó nhưng không kiểm `UV` trên assertion.

**Phân tích:** thiết bị mở khóa trong quá khứ không tự chứng minh thao tác WebAuthn hiện tại đã có UV đạt yêu cầu. RP phải xác minh cờ UV được bảo vệ bởi chữ ký và đáp ứng chính sách về tính mới/activation, không dùng trạng thái giao diện của host thay thế.

### Tình huống C — Yêu cầu attestation direct nhưng nhận none

Một dịch vụ chỉ chấp nhận credential từ thiết bị doanh nghiệp đã duyệt. Nó yêu cầu `attestation: "direct"`, nhưng nhiều browser trả `none` hoặc chuỗi không đủ chứng thực.

**Phân tích:** RP không thể kết luận model thiết bị chỉ từ AAGUID tự khai báo. Nếu policy bắt buộc provenance đã xác minh, phải từ chối đăng ký hoặc chuyển sang luồng có authenticator được hỗ trợ. Với dịch vụ người dùng công cộng, có thể xem xét chấp nhận passkey không attestation khi mức rủi ro cho phép, tránh yêu cầu riêng tư không cần thiết.

### Tình huống D — Passkey đồng bộ có UV

Người dùng tạo passkey trên điện thoại, sau đó credential có thể được khôi phục trên máy mới qua tài khoản đồng bộ. Mỗi lần đăng nhập, UV bằng PIN/vân tay hợp lệ.

**Phân tích:** credential có thể hỗ trợ AAL2 nếu đáp ứng NIST và các điều kiện đồng bộ, nhưng **không mặc nhiên đạt AAL3** do private key có thể xuất/đồng bộ. Muốn bảo đảm cao hơn phải chọn loại authenticator thích hợp và đánh giá khóa/phần cứng, không chỉ kiểm `UV=1`.

### Tình huống E — Máy tính dùng chung

Nhiều người có thể mở khóa một thiết bị và cùng sử dụng tài khoản hệ điều hành có passkey được lưu. Dịch vụ chỉ biết assertion hợp lệ cùng UV.

**Phân tích:** cần quản lý **ai được phép dùng authenticator cục bộ**, enrollment sinh trắc/PIN trên thiết bị, tài khoản OS tách biệt và vòng đời người dùng. UV chỉ xác nhận thiết bị đã thực hiện phép kiểm tra cục bộ; **không thay thế** phân quyền và quản trị danh tính người dùng trong môi trường dùng chung.

## 15. Những hiểu nhầm cần tránh

| Nhận định sai | Sửa lại cho đúng |
|---|---|
| “Website lưu dấu vân tay để xác thực WebAuthn.” | Trong local UV thông thường, dấu vân tay không được chuyển tới RP; RP kiểm chữ ký và UV |
| “Vân tay chính là private key.” | Sinh trắc là activation factor; private key là bí mật mật mã khác |
| “PIN thiết bị được gửi lên website.” | PIN cục bộ được kiểm tra trong thiết bị/authenticator theo cơ chế phù hợp |
| “Chạm khóa USB = hai yếu tố.” | UP khác UV; chạm đơn thuần không chứng minh factor thứ hai |
| “UV=1 có nghĩa đã quét khuôn mặt.” | UV có thể đạt bằng PIN hoặc sinh trắc; flag không nêu modality |
| “Có attestation là đã biết đúng người dùng.” | Attestation liên quan nguồn gốc/loại authenticator, không phải identity proofing |
| “AAGUID tự khẳng định thiết bị đạt FIPS/AAL3.” | Cần attestation/metadata/validation tin cậy; AAGUID một mình không đủ |
| “Request direct thì luôn nhận chứng chỉ thật.” | Trình duyệt/nền tảng có thể ẩn hoặc không cung cấp attestation |
| “BE=0 là bằng chứng khóa ở secure element.” | BE chỉ biểu đạt backup eligibility, không chứng minh cấu trúc phần cứng |
| “Passkey nào cũng đồng bộ.” | Có cả device-bound và syncable credentials |
| “Một lần xác thực mạnh thì phiên không thể bị chiếm.” | Session hijacking và recovery bypass vẫn có thể xảy ra |
| “Sinh trắc lúc nào cũng tiện và công bằng.” | Có false reject, hạn chế accessibility và nguy cơ về quyền riêng tư |
| “Passkey chống phishing nên không cần authorization.” | Quyền truy cập, binding, phiên và kiểm toán vẫn độc lập |

## 16. Bài tập tự học và tiêu chí hoàn thành

**Bối cảnh:** một tổ chức muốn cung cấp passkey cho người dùng thông thường, đồng thời yêu cầu mức bảo đảm cao cho nhân viên quản lý danh tính. Một nhóm muốn bắt buộc sinh trắc và attestation đối với tất cả mọi người; nhóm khác chỉ muốn kiểm tra “đăng nhập bằng passkey thành công”.

### Nhiệm vụ

1. Vẽ ranh giới giữa người dùng, cảm biến, authenticator, browser, RP và nhà cung cấp sync.
2. Chỉ ra **private key, public key, PIN, biometric template, challenge và assertion** được xử lý ở đâu.
3. Giải thích vì sao RP kiểm chứng `UV` mà không cần biết người dùng dùng vân tay hay PIN.
4. Đặt policy `userVerification` cho màn hình xem dữ liệu ít nhạy cảm và thao tác quản trị có yêu cầu MFA.
5. Lập bảng khác biệt giữa UP và UV; lấy ví dụ có UP nhưng không có UV.
6. Giải thích vì sao mở khóa điện thoại sớm hơn không đủ để tự tuyên bố một sự kiện WebAuthn đã có UV.
7. Mô tả đăng ký passkey: challenge, origin, RP ID, public key, credential ID và attestation nếu có.
8. Mô tả đăng nhập: chữ ký, public key, `clientDataJSON`, `rpIdHash`, UP và UV.
9. Chọn trường hợp nào nên yêu cầu attestation, trường hợp nào nên dùng `none` để bảo vệ riêng tư.
10. Đưa ra nhận định đúng về `AAGUID`, `BE/BS`, `signCount` và những giới hạn của từng tín hiệu.
11. Đánh giá passkey đồng bộ có UV cho AAL2 và yêu cầu authenticator phù hợp AAL3 theo NIST.
12. Thiết kế phương thức không sinh trắc cho người dùng không muốn/không thể dùng sinh trắc.
13. Kiểm thử tình huống kẻ gian chiếm session rồi thêm passkey của chính mình.
14. Lập checklist cho thiết bị dùng chung và quy trình mất/đổi thiết bị.
15. Giải thích vì sao attestation và xác minh sinh trắc không thay thế identity proofing/authorization.

### Câu hỏi tự kiểm tra

- Sự khác biệt giữa local biometric verification và lưu biometric template ở server là gì?
- Trong WebAuthn, RP xác minh được gì từ `UV=1`?
- PIN authenticator khác mật khẩu đăng nhập như thế nào?
- UP có đủ để khẳng định authenticator đa yếu tố không?
- Attestation cung cấp bằng chứng gì, ở bước nào?
- Vì sao AAGUID không thể tự chứng minh model thiết bị đáng tin?
- Passkey có `BE=1` có thể đạt AAL3 non-exportable không?
- Vì sao `signCount=0` không tự chứng minh credential bị clone?
- Khóa bảo mật phần cứng có UV và attestation hợp lệ đã đủ kết luận AAL3 chưa?
- Vì sao WebAuthn chống phishing vẫn cần bảo vệ session và account recovery?

**Tiêu chí đạt:** người học mô tả được luồng local UV, phân biệt PIN/sinh trắc với private key, đọc đúng các cờ WebAuthn, hiểu attestation khác assertion, đánh giá đúng device-bound/syncable và mức AAL theo bằng chứng; có thể đề xuất chính sách bảo vệ quyền riêng tư, accessibility và đường khôi phục.

## 17. Tổng kết và nguồn tham khảo

**Sinh trắc và PIN cục bộ chủ yếu giúp bảo vệ quyền dùng credential private key tại authenticator; attestation giúp RP đánh giá nguồn gốc hoặc đặc tính của authenticator ở thời điểm đăng ký; assertion giúp RP xác minh quyền kiểm soát credential trong lần đăng nhập cụ thể.** Ba chức năng này khác nhau và nằm ở các **ranh giới tin cậy** khác nhau.

Không nên hỏi “website có vân tay không?” mà nên hỏi:

1. **Authenticator có thực hiện UV phù hợp không, và RP có kiểm UV trong assertion hợp lệ không?**
2. **Có cần chứng minh thiết bị/khóa thuộc loại được phép không, và attestation có đủ tin cậy không?**
3. **Credential có thể đồng bộ/xuất hay phải gắn phần cứng, theo AAL/rủi ro đã chọn?**
4. **Quy trình binding, session, recovery và phân quyền có làm suy giảm mức bảo đảm không?**
5. **Có bảo vệ quyền riêng tư và cung cấp cách xác thực không sinh trắc phù hợp không?**

**Tài liệu tiêu chuẩn chính thức:**

- [W3C Web Authentication — Level 3](https://www.w3.org/TR/webauthn-3/): luồng registration/authentication, UP, UV, BE/BS, attestation, AAGUID và xác minh tại RP.
- [W3C WebAuthn — Authenticator Attestation](https://www.w3.org/TR/webauthn-3/#sctn-attestation): định dạng/bằng chứng attestation, chuỗi tin cậy và cân nhắc quyền riêng tư.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu sinh trắc, activation, bảo vệ authenticators và định nghĩa AAL.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL2/AAL3, yêu cầu phishing resistance và private key non-exportable.
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): syncable credentials, WebAuthn UP/UV/BE/BS và giới hạn AAL3.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): mô hình passkey, xác minh cục bộ và xác thực chéo thiết bị.

