# Lừa đảo, chuyển tiếp xác thực và tấn công xen giữa AiTM

## 1. Mục tiêu bài học và vấn đề thực tế

**Xác thực đa yếu tố (MFA)** giúp tài khoản không còn phụ thuộc vào mật khẩu đơn lẻ. Nhưng không phải mọi phương thức MFA đều chống được kẻ tấn công **lừa người dùng xác thực trên một trang giả rồi chuyển tiếp bằng chứng ngay trong thời gian thực**. Một số kiểu tấn công còn nhắm vào **phiên đăng nhập đã được xác thực**, thay vì cố phá thuật toán OTP.

Ví dụ: nhân viên nhận email yêu cầu “xác minh lại tài khoản công việc”, mở đường dẫn giống trang đăng nhập thật, nhập mật khẩu và mã TOTP. Giao diện báo đăng nhập thành công. Ít phút sau, kẻ tấn công có thể truy cập hộp thư dù nhân viên vẫn đang sở hữu điện thoại sinh OTP. Vì sao? Đường dẫn giả có thể đã chuyển tiếp quá trình đăng nhập thật và lấy được **cookie phiên có khả năng sử dụng lại**.

Bài học thuộc chương **Mô hình đe dọa** của lĩnh vực xác thực đa yếu tố. Đây là kiến thức **bảo mật chung**, áp dụng cho tài khoản cá nhân, ngân hàng, email, dịch vụ đám mây, đăng nhập doanh nghiệp và ứng dụng web; không phụ thuộc ngôn ngữ lập trình.

Sau bài này, người học có thể:

1. Phân biệt **phishing**, **chuyển tiếp xác thực thời gian thực** và **Adversary-in-the-Middle (AiTM)**.
2. Mô tả ranh giới tin cậy giữa người dùng, website giả, dịch vụ thật và phiên đăng nhập.
3. Giải thích vì sao mật khẩu + SMS/TOTP/push **có thể vẫn bị phishing**, dù đúng là MFA.
4. Hiểu lý do **FIDO2/WebAuthn/passkey với kiểm tra origin đúng** được xem là chống phishing.
5. Nhận diện bằng chứng, giảm thiểu rủi ro và ứng phó khi nghi ngờ phiên đăng nhập bị chiếm.

> **Phạm vi an toàn:** Các sơ đồ và tình huống chỉ mô tả hành vi ở mức phòng thủ. Không cần tạo website giả, dựng proxy chiếm phiên, chuyển tiếp OTP thật hoặc thử với tài khoản của người khác. Mọi ví dụ là mô phỏng.

## 2. Ba thuật ngữ cần phân biệt

| Thuật ngữ | Bản chất | Ví dụ nhận biết | Mục tiêu của kẻ tấn công |
|---|---|---|---|
| **Phishing (lừa đảo)** | Dùng thông điệp hoặc giao diện giả để dụ người dùng tiết lộ dữ liệu hay thực hiện hành động | Email, QR, tin nhắn, cuộc gọi giả danh bộ phận hỗ trợ | Lấy mật khẩu, mã OTP, khiến người dùng chấp thuận yêu cầu hoặc mở liên kết độc hại |
| **Chuyển tiếp xác thực (authentication relay)** | Chuyển bằng chứng/challenge/response giữa nạn nhân và dịch vụ hợp lệ trong thời gian nó còn hiệu lực | Mã OTP nạn nhân vừa nhập được sử dụng gần như ngay lập tức ở phía dịch vụ thật | Hoàn tất xác thực mà không cần tự biết bí mật nền sinh OTP |
| **AiTM — Adversary-in-the-Middle** | Kẻ tấn công nằm trên **đường tương tác xác thực**, trung gian giữa người dùng và dịch vụ | Trang đăng nhập nhìn giống thật nhưng hoạt động như điểm trung chuyển tới dịch vụ thật | Quan sát/chuyển tiếp thông tin và, trong một số luồng, lấy bằng chứng phiên đã xác thực |

**Quan hệ giữa các thuật ngữ:** Phishing là cách **dụ người dùng**. Chuyển tiếp là một **kỹ thuật lợi dụng bằng chứng xác thực**. AiTM là **vị trí/kiến trúc trung gian** có thể thực hiện chuyển tiếp, lấy dữ liệu hoặc kết quả phiên. Một chiến dịch có thể kết hợp cả ba, nhưng chúng **không đồng nghĩa**.

Một trang giả chỉ ghi lại mật khẩu, không kết nối tới hệ thống thật, là **phishing lấy credential**; không nhất thiết là AiTM. Ngược lại, một tác nhân trung gian trên luồng xác thực có thể chuyển tiếp challenge/response mà không dùng email phishing, chẳng hạn khi một thành phần trung gian không đáng tin cậy được chèn vào đường truy cập. Cần mô tả **bằng chứng kỹ thuật**, không gộp tất cả thành “hack MFA”.

### 2.1. Khác gì với thuật ngữ MitM?

**Man-in-the-Middle (MitM)** hay **Machine-in-the-Middle** là tên gọi truyền thống chỉ tác nhân xen giữa hai bên giao tiếp. **Adversary-in-the-Middle (AiTM)** nhấn mạnh vai trò kẻ tấn công thay vì giới tính hoặc loại thiết bị. Trong bảo mật tài khoản hiện đại, “AiTM phishing” thường chỉ các tình huống **proxy trung gian của luồng đăng nhập**.

**AiTM phishing không nhất thiết phải phá TLS.** Người dùng có thể đang kết nối HTTPS hợp lệ tới **tên miền của kẻ tấn công**, còn trung gian sử dụng một kết nối HTTPS khác tới dịch vụ thật. Mỗi chặng có mã hóa, nhưng **người dùng đã tin sai đầu bên kia**. Vì thế biểu tượng ổ khóa trong trình duyệt chỉ nói về kết nối với hostname đang mở, **không chứng minh đó là website cần đăng nhập**.

## 3. Mô hình đe dọa: tài sản, tác nhân và ranh giới tin cậy

Trước khi chọn biện pháp chống tấn công, hãy xác định thứ cần bảo vệ:

| Tài sản | Vì sao quan trọng? | Hậu quả nếu bị lộ hoặc bị lạm dụng |
|---|---|---|
| Mật khẩu/passphrase | Yếu tố kiến thức; có thể dùng lại tại nhiều nơi nếu người dùng bất cẩn | Đăng nhập trái phép, thử dùng credential ở dịch vụ khác |
| TOTP/SMS OTP hoặc câu trả lời xác thực | Bằng chứng chỉ có hiệu lực ngắn nhưng có thể chuyển tiếp ngay | Vượt qua bước MFA nếu dịch vụ chấp nhận mã đang còn hiệu lực |
| Khóa riêng trong authenticator | Bằng chứng sở hữu mật mã | Bị lạm dụng nếu authenticator/khóa bị xâm phạm hoặc sử dụng trái phép |
| Session cookie/access token | Cho phép sử dụng phiên/tài nguyên sau khi xác thực | **Chiếm phiên** mà không phải thực hiện lại mọi bước MFA |
| Quy trình đăng ký/khôi phục MFA | Cho phép gắn, thay hoặc bỏ authenticator | Chiếm tài khoản lâu dài bằng cách gỡ/thêm phương tiện |
| Quyền truy cập ứng dụng | Email, dữ liệu, giao dịch, quyền quản trị | Rò rỉ dữ liệu, lạm dụng đặc quyền, phát tán phishing tiếp |

### 3.1. Các tác nhân

- **Người dùng hợp lệ:** có tài khoản và một hoặc nhiều authenticator đã đăng ký.
- **Dịch vụ/Identity Provider (IdP) hợp lệ:** kiểm tra bằng chứng và cấp phiên.
- **Kẻ tấn công:** có thể kiểm soát thông điệp lừa đảo, tên miền giả và thành phần trung gian; không nhất thiết có password/TOTP seed từ trước.
- **Hạ tầng phụ trợ:** trình duyệt, thiết bị, DNS, email, SMS, proxy doanh nghiệp, phần mềm chống mã độc và hệ thống giám sát.

### 3.2. Ba ranh giới không được đánh đồng

1. **Danh tính website:** người dùng có đang tương tác với đúng dịch vụ/origin không?
2. **Bằng chứng xác thực:** verifier có nhận được bằng chứng hợp lệ từ authenticator gắn với tài khoản không?
3. **Quyền sử dụng phiên:** ai đang nắm cookie/token đã được cấp và token đó có bị ràng buộc với thiết bị/kênh không?

Một ứng dụng có thể kiểm tra MFA chính xác nhưng vẫn mất an toàn ở **ranh giới số 1** nếu người dùng bị lừa chuyển tiếp mã, hoặc ở **ranh giới số 3** nếu cookie có thể bị sao chép và dùng lại. Đó là lý do số yếu tố không phải phép đo đầy đủ cho độ an toàn đăng nhập.

### 3.3. Cây mục tiêu tấn công, ở mức khái niệm

```mermaid
flowchart TD
    A[Chiếm quyền truy cập tài khoản] --> B[Đánh cắp credential]
    A --> C[Chuyển tiếp bằng chứng xác thực]
    A --> D[Chiếm hoặc lạm dụng session]
    A --> E[Lợi dụng quy trình recovery]
    B --> F[Trang giả / tin nhắn lừa đảo]
    C --> G[OTP, push hoặc luồng có thể chuyển tiếp]
    D --> H[Session token có thể bị dùng lại]
    E --> I[Thêm authenticator / reset trái phép]
```

Những đường này **khác nhau về bằng chứng và cách phòng vệ**. Không nên mặc định mọi sự cố tài khoản đều là “mật khẩu bị lộ” hoặc “MFA không hoạt động”.

## 4. Ba kịch bản tấn công ở mức khái niệm

### Kịch bản A — Phishing chỉ lấy mật khẩu

Người dùng mở trang giả, nhập username/password. Trang giả có thể báo lỗi hoặc điều hướng sang dịch vụ thật, nhưng **không thực hiện chuyển tiếp đăng nhập theo thời gian thực**. Kẻ tấn công có một mật khẩu, song nếu tài khoản yêu cầu MFA độc lập và không có đường bỏ qua, mật khẩu có thể **chưa đủ** để đăng nhập.

MFA giúp giảm rủi ro của trường hợp này. Tuy nhiên, mật khẩu bị lộ vẫn phải được thay và điều tra vì có thể đã bị dùng lại tại tài khoản khác.

### Kịch bản B — Chuyển tiếp OTP thời gian thực

Người dùng đã nhập mật khẩu trên trang giả, tiếp tục thấy yêu cầu mã OTP. Một luồng trung gian đưa thử thách hoặc yêu cầu OTP của dịch vụ thật tới người dùng, rồi sử dụng mã vừa nhận khi nó còn hiệu lực.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant P as Giao diện giả
    participant S as Dịch vụ thật
    U->>P: Nhập thông tin đăng nhập
    P->>S: Chuyển tiếp dữ liệu xác thực
    S-->>P: Yêu cầu bước OTP
    P-->>U: Hiển thị yêu cầu OTP
    U->>P: Nhập mã đang hiệu lực
    P->>S: Chuyển tiếp bằng chứng OTP
    S-->>P: Kết quả xác thực theo chính sách
```

Điểm mấu chốt: kẻ tấn công **không cần biết seed TOTP lâu dài** nếu được nạn nhân cung cấp output đúng lúc. Độ ngắn của mã và thời hạn vài chục giây không đủ ngăn chuyển tiếp **ngay lập tức**. Dịch vụ thật có thể ghi nhận “MFA thành công”; bản ghi đó không chứng minh người dùng đã tương tác trực tiếp với đúng website.

### Kịch bản C — AiTM phishing và chiếm phiên

Một giao diện giả đóng vai trò trung gian cho quá trình đăng nhập. Nếu luồng và cách triển khai cho phép, sau khi người dùng hoàn tất password và MFA, dịch vụ thật cấp **session cookie hoặc token**. Trung gian có thể tiếp cận token đó và kẻ tấn công có thể cố sử dụng lại để tiếp tục phiên.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant M as Trung gian AiTM
    participant V as Dịch vụ/IdP thật
    U->>M: Mở trang giả và xác thực
    M->>V: Chuyển tiếp luồng đăng nhập
    V-->>M: Phản hồi sau xác thực
    Note over M,V: Một số luồng có session credential có thể bị sao chép
    M-->>U: Trả nội dung/phản hồi trang
    M-->>V: Kẻ tấn công thử dùng session credential đã lấy
```

**Điều kiện quan trọng:** Không phải mọi giao thức, cookie hoặc token đều có thể bị lấy và phát lại theo cách này. Thành công phụ thuộc cách ràng buộc bằng chứng với website, chính sách phiên, khả năng chống sao chép token, và việc trung gian có thật sự nhìn thấy giá trị phiên có thể dùng lại hay không. Ví dụ trong bài minh họa **một rủi ro phổ biến**, không khẳng định mọi lần dùng MFA đều bị chiếm phiên.

### So sánh nhanh

| Đặc điểm | Phishing mật khẩu | Chuyển tiếp OTP | AiTM chiếm phiên |
|---|---|---|---|
| Thời gian thực bắt buộc? | Không nhất thiết | **Thường có** | Thường có trong luồng xác thực |
| Thông tin chính bị nhắm đến | Mật khẩu | Password và output OTP/approval | Phản hồi xác thực hoặc session credential |
| MFA bằng TOTP có thể hạn chế? | Có, khi password chưa đủ | Có thể bị vượt nếu mã bị chuyển tiếp | Có thể xác thực thành công rồi mất phiên |
| Điều tra nên tập trung | Lộ/mượn mật khẩu | Luồng đăng nhập và MFA event bất thường | Session issuance, reuse, token revocation, thiết bị/IP |

## 5. Vì sao HTTPS và MFA có thể cùng “thành công” mà tài khoản vẫn bị chiếm?

Trong kết nối trực tiếp bình thường, trình duyệt của người dùng kiểm tra chứng chỉ HTTPS đối với **hostname trong thanh địa chỉ**. Trong AiTM qua trang giả, hostname có thể là một tên miền gần giống nhưng **khác** hostname hợp lệ. Kẻ tấn công có thể sở hữu chứng chỉ TLS hợp lệ cho **tên miền của chính họ**.

Vì vậy:

- **TLS hợp lệ** chứng minh kết nối mã hóa đúng với hostname đang truy cập, không tự chứng minh hostname đó thuộc nhà cung cấp thật.
- **MFA thành công** chứng minh verifier chấp nhận bằng chứng, không tự chứng minh người dùng đã nhận diện đúng trang đăng nhập.
- **Phiên đăng nhập được cấp** không tự có khả năng chống sao chép hoặc phát lại token.

Một màn hình có ổ khóa, logo đúng màu và mã OTP được dịch vụ thật chấp nhận **vẫn có thể là một trải nghiệm bị trung gian**. Biện pháp phòng vệ phải đi xa hơn việc yêu cầu “thêm một mã” hay “chỉ dùng HTTPS”.

## 6. Phương thức MFA nào đối phó được kiểu đe dọa nào?

| Phương thức xác thực | Giảm tác động khi password lộ? | Chống phishing thời gian thực? | Điều cần hiểu |
|---|---|---|---|
| Chỉ password hoặc password + PIN | Không có yếu tố sở hữu độc lập | **Không** | Hai bí mật kiến thức không tự tạo MFA |
| Password + SMS OTP | **Có**, nếu kẻ tấn công chỉ có password | **Không** | SMS có thể bị chuyển tiếp, đánh cắp hoặc chiếm qua SIM swap |
| Password + ứng dụng TOTP | **Có** | **Không** | Mã một lần vẫn có thể được dùng ngay trên dịch vụ thật |
| Password + token HOTP/TOTP phần cứng | **Có** | **Không** nếu vẫn nhập mã có thể chuyển tiếp | Giữ seed trong phần cứng giúp chống lộ seed, không bảo vệ ngữ cảnh website |
| Password + chấp thuận push thông thường | **Có**, tùy cách xác nhận | **Không mặc định** | Có rủi ro push fatigue, chấp thuận nhầm; number matching không tự ràng buộc origin |
| FIDO2/WebAuthn security key hoặc passkey | **Có thể**, theo chính sách xác thực | **Có** với luồng WebAuthn kiểm tra origin/RP ID đúng | Chữ ký gắn với dịch vụ thật, không phải OTP nhập vào trang bất kỳ |
| Smart card/PKI qua giao thức mutual authentication phù hợp | **Có thể** | **Có thể**, tùy giao thức và cách ràng buộc kênh | Không phải mọi hình thức “đăng nhập bằng chứng chỉ” đều giống nhau |

**Chú ý:** Bảng nói về *một lớp đe dọa phishing/relay cụ thể*, không xếp hạng tuyệt đối mọi phương tiện. Một phương pháp chống phishing có thể vẫn bị ảnh hưởng bởi malware trên máy, chiếm quyền quản trị hệ thống định danh, quy trình khôi phục yếu hoặc token phiên bị trộm qua **đường khác**.

### 6.1. “MFA mạnh” không đồng nghĩa “phishing-resistant MFA”

Password + TOTP thật sự có thể là hai yếu tố khác nhau và **giúp đáng kể** khi password bị lộ đơn lẻ. Nhưng nếu người dùng chủ động nhập cả password và OTP vào một nơi giả mạo, hai yếu tố có thể bị **chuyển tiếp cùng lúc**.

Trong khi đó, cơ chế chống phishing phải ràng buộc bằng chứng xác thực với **dịch vụ đích hoặc kênh xác thực cụ thể**. Nói cách khác, chỉ biết “mã đúng” chưa đủ: verifier phải có cơ sở kiểm tra bằng chứng **được tạo cho đúng bên nhận**.

### 6.2. Vì sao FIDO2/WebAuthn khác OTP?

Đối với WebAuthn/passkey, authenticator sử dụng khóa riêng để ký thử thách. Trình duyệt và verifier kiểm tra các thuộc tính liên quan đến **origin** và **relying party identifier (RP ID)**. Trong triển khai đúng, một trang ở tên miền của kẻ tấn công không thể đơn giản nhận được chữ ký dùng để xác thực với tên miền thật rồi chuyển tiếp như OTP.

```text
OTP thông thường:
  Người dùng nhìn mã -> nhập vào biểu mẫu -> mã có thể bị chuyển tiếp

WebAuthn đúng giao thức:
  Trình duyệt kiểm tra origin/RP ID
  Authenticator ký thử thách theo ngữ cảnh dịch vụ
  Verifier kiểm tra origin, RP ID, challenge và chữ ký
```

**Hai lưu ý quan trọng:**

1. **User presence** (chạm khóa) khác **user verification** (xác minh người dùng cục bộ bằng PIN/sinh trắc). Để một authenticator đáp ứng yêu cầu MFA, phải kiểm tra đúng chính sách và thuộc tính thực sự được xác minh, không chỉ vì sản phẩm mang nhãn passkey.
2. Phishing-resistant authentication không tự làm cho **mọi session cookie** trở thành token ràng buộc với thiết bị. Nếu phiên đã được cấp bị đánh cắp qua malware, extension độc hại hoặc một lỗ hổng khác, vẫn cần cơ chế bảo vệ và thu hồi phiên.

### 6.3. Number matching, CAPTCHA và kiểm tra IP có đủ không?

- **Number matching** có thể giảm nguy cơ chấp thuận push nhầm hoặc mệt mỏi vì thông báo, nhưng không tự tạo **origin binding**.
- **CAPTCHA** chủ yếu giúp phân biệt một số loại tương tác tự động; không phải yếu tố MFA.
- **IP/địa lý lạ** có thể làm tăng điểm rủi ro và kích hoạt kiểm tra, nhưng không tự chứng minh người dùng sở hữu một authenticator.
- **Chỉ bật HTTPS** không giải quyết việc người dùng đã truy cập **đúng tên miền giả được mã hóa**.

Các biện pháp bổ sung vẫn hữu ích khi kết hợp đúng nơi, nhưng không nên quảng bá chúng là tương đương WebAuthn chống phishing.

## 7. Chiếm phiên là mối đe dọa riêng sau MFA

Một phiên đăng nhập thường được duy trì bằng **session cookie** hoặc **access token**. Nhiều hệ thống dùng bearer token: **ai có token hợp lệ có thể thực hiện yêu cầu trong phạm vi quyền của token**. Bước MFA có thể đã hoàn tất từ trước, vì vậy phía server không yêu cầu người gửi token chứng minh TOTP lần nữa ở mỗi request.

### 7.1. Vì sao dùng lại token có thể vượt qua yêu cầu nhập OTP?

Quy trình bình thường:

```text
Người dùng -> password/MFA -> verifier -> cấp session -> gửi request kèm session
```

Khi một kẻ tấn công có được token phiên có thể sử dụng lại qua một đường không được phép, điểm kiểm tra tiếp theo có thể là **tính hợp lệ của session**, không phải **MFA ban đầu**. Do đó, nghi vấn chiếm phiên cần được điều tra riêng với nghi vấn password lộ.

**Không phải tất cả token đều phát lại được ở mọi nơi.** Một số hệ thống ràng buộc token với khóa/thiết bị/kênh, áp dụng thời hạn ngắn, phát hiện phát lại hoặc bắt buộc xác thực lại khi hành động nhạy cảm. Hiệu quả phụ thuộc vào hệ thống cụ thể, không thể kết luận từ tên “cookie” hoặc “JWT” một cách đơn lẻ.

### 7.2. Những kiểm soát phiên có ích nhưng không phải “thuốc chữa” duy nhất

| Kiểm soát | Giúp giảm rủi ro nào? | Giới hạn cần nhớ |
|---|---|---|
| Cookie `Secure` | Tránh gửi cookie qua HTTP không mã hóa trong điều kiện phù hợp | Không tự ngăn trung gian ở tên miền giả có phiên hợp lệ |
| Cookie `HttpOnly` | Giảm khả năng script phía trang đọc cookie | Không ngăn mọi hình thức lộ token qua proxy, malware hoặc hạ tầng khác |
| `SameSite` và phòng vệ CSRF | Giảm một số tình huống gửi cookie liên trang ngoài ý muốn | Không phải cơ chế chống AiTM hoặc chiếm phiên toàn diện |
| Thời hạn phiên, idle timeout | Giới hạn thời gian token còn hữu dụng | Phiên vẫn có thể bị lợi dụng trước khi hết hạn |
| Thu hồi phiên/token | Cắt khả năng tiếp tục dùng token đã bị nghi lộ | Phải thu hồi đúng phiên, mọi thiết bị và refresh token liên quan theo thiết kế |
| Xác thực lại cho hành động nhạy cảm | Yêu cầu chứng minh mới trước khi đổi email, thêm MFA hoặc chuyển tiền | Phải tránh phương thức reauth có thể bị chuyển tiếp như lần đầu |
| Ràng buộc phiên với khóa/thiết bị khi khả thi | Giảm giá trị của token khi chỉ bị sao chép | Cần giao thức, client và verifier hỗ trợ; không phải mọi sản phẩm đều có |
| Giám sát phiên/rủi ro theo ngữ cảnh | Tăng khả năng phát hiện reuse bất thường | IP/địa lý là tín hiệu không chắc chắn, có thể có false positive |

**Phân biệt: bảo vệ cookie trong trình duyệt và bảo vệ token trên đường đi.** `HttpOnly` rất hữu ích để giảm nguy cơ một số kiểu JavaScript đánh cắp cookie, nhưng không có nghĩa mọi proxy trung gian đã nắm được session đều bị vô hiệu hóa. Hãy xác định **đường lộ token cụ thể** trước khi chọn biện pháp.

## 8. Tình huống thực tế giả định: nhân viên nhận “thông báo khẩn”

Một doanh nghiệp sử dụng đăng nhập email bằng password + TOTP. Nhân viên nhận thông báo: “Tài khoản của bạn sẽ bị khóa nếu không xác minh trong hôm nay”, kèm đường dẫn có hình thức gần giống cổng đăng nhập công việc.

### Diễn biến giả định

1. **09:10** — Nhân viên nhận email ngoài luồng thông thường, được yêu cầu mở liên kết ngay.
2. **09:12** — Nhân viên thấy giao diện và biểu tượng quen thuộc; kiểm tra sơ sài thanh địa chỉ.
3. **09:13** — Nhân viên nhập password và TOTP; ở phía dịch vụ hợp lệ có một sự kiện MFA thành công.
4. **09:14** — Giám sát ghi nhận một phiên mới có bối cảnh truy cập bất thường; nhân viên không chủ động mở ứng dụng từ nơi đó.
5. **09:17** — Có hành động bất thường trên tài khoản, ví dụ đọc lượng lớn dữ liệu hoặc tạo quy tắc chuyển tiếp email.

Đây là **tình huống mô phỏng**, không phải bản tin về một sự cố cụ thể. Một khả năng là AiTM đã chuyển tiếp luồng xác thực và lợi dụng phiên; các khả năng khác gồm malware trên thiết bị, tài khoản đã bị chiếm trước đó hoặc sự kiện hợp lệ bị hiểu nhầm. **Không kết luận nguyên nhân chỉ từ một địa chỉ IP lạ.**

### Phân tích theo mô hình đe dọa

| Câu hỏi | Nhận định cần kiểm chứng |
|---|---|
| Tài sản nào có nguy cơ? | Password, phiên đăng nhập, dữ liệu email và quyền thay đổi cấu hình tài khoản |
| Điểm vào khả dĩ? | Liên kết phishing và trang đăng nhập có hostname không khớp |
| MFA có hoạt động không? | Có thể **hoạt động đúng** nhưng output bị chuyển tiếp, hoặc phiên bị lộ sau xác thực |
| Dấu hiệu nào đáng chú ý? | URL đã truy cập, IdP sign-in log, MFA event, session issuance, hoạt động nhạy cảm bất thường |
| Việc cần ưu tiên? | Báo sự cố; theo chính sách, thu hồi session/token, bảo vệ tài khoản và thiết bị, lưu chứng cứ |
| Giải pháp dài hạn? | Phishing-resistant MFA, bảo vệ recovery, kiểm soát session và giảm hiệu quả email giả |

### Bài học từ tình huống

**“Nhân viên đã nhập đúng mã TOTP” không mâu thuẫn với “tài khoản bị chiếm”.** MFA và việc người dùng chọn đúng website là hai kiểm tra khác nhau. Cần tập trung **đường tin cậy của xác thực**, **khả năng dùng lại token** và **hành động sau khi đăng nhập**.

## 9. Nhận diện và điều tra: dấu hiệu không phải kết luận

### 9.1. Tín hiệu từ phía người dùng

- Thông điệp gây áp lực: “tài khoản sắp khóa”, “phải xác nhận hóa đơn”, “phải đăng nhập lại để tiếp tục họp”.
- Đường dẫn có **tên miền khác** dịch vụ thường dùng, dùng ký tự gây nhầm lẫn, địa chỉ rút gọn hoặc QR không rõ nguồn.
- Trình duyệt yêu cầu nhập lại password và OTP trong hoàn cảnh không bình thường, dù đã có phiên đăng nhập.
- Thông báo MFA/push xuất hiện khi bản thân người dùng **không bắt đầu đăng nhập**.
- Sau khi nhập mã, trang chuyển hướng bất thường hoặc người dùng nhận thông báo đăng nhập từ một thiết bị/vị trí không nhận ra.

**Không dùng một dấu hiệu đơn lẻ để kết luận bị tấn công.** Chẳng hạn, công ty có thể thay đổi giao diện SSO hoặc nhà mạng cấp IP ở vùng khác. Nhưng khi nghi ngờ, **dừng thao tác tại trang đó**, mở ứng dụng/website bằng đường truy cập đã biết và thông báo bộ phận an toàn thông tin.

### 9.2. Tín hiệu từ hệ thống xác thực và ứng dụng

| Nguồn quan sát | Cần đối chiếu | Giá trị điều tra |
|---|---|---|
| Email gateway và báo cáo phishing | Sender, URL, thời điểm gửi, số người nhận và người nhấp | Xác định phạm vi chiến dịch |
| IdP sign-in logs | Tài khoản, giờ, kết quả MFA, phương thức, thiết bị, IP, user agent | Liên hệ các lần xác thực và phiên |
| Session logs | Session ID được băm/ẩn danh phù hợp, thời điểm cấp, refresh/revoke, các hành động sau xác thực | Phát hiện phiên bị dùng ngoài kỳ vọng |
| MFA events | Yêu cầu push, số lần từ chối, yếu tố sử dụng, thay đổi phương tiện | Phát hiện MFA fatigue hoặc thay đổi authenticator |
| Audit logs ứng dụng | Tải dữ liệu lớn, tạo forwarding rule, đổi email, thêm credential, cấp quyền mới | Xác định hành động thực tế sau khi tài khoản bị dùng |
| EDR/thiết bị | Malware, extension, trình duyệt/ứng dụng bất thường | Phân biệt AiTM trên web với đánh cắp phiên tại endpoint |

Ví dụ một **MFA success** sau khi nạn nhân mở URL đáng nghi, liền sau đó xuất hiện session mới và quy tắc chuyển tiếp email trái phép, là chuỗi tín hiệu cần ưu tiên điều tra. Nhưng **IP khác hoặc “impossible travel” một mình** không phải chứng cứ chắc chắn: VPN, mạng di động, proxy doanh nghiệp hoặc định vị IP sai có thể tạo kết quả tương tự.

### 9.3. Kiểm tra có cấu trúc

Khi phân tích nghi vấn, giữ một dòng thời gian: **thông điệp lừa đảo → URL người dùng mở → yêu cầu đăng nhập → phương thức MFA → lúc cấp phiên → hoạt động sau đăng nhập → lúc thu hồi**. Đối chiếu chứng cứ từ nhiều nguồn, tránh phát tán mật khẩu, cookie phiên, seed OTP hoặc link reset trong báo cáo.

**Không thu thập cookie phiên dưới dạng rõ để gửi qua chat hoặc ticket hỗ trợ.** Nếu cần bảo toàn dữ liệu phục vụ điều tra, chỉ nhóm được ủy quyền sử dụng quy trình chứng cứ/forensics và kiểm soát truy cập phù hợp.

## 10. Phòng vệ nhiều lớp, từ người dùng đến hệ thống

### 10.1. Đối với người dùng

1. Truy cập dịch vụ qua **bookmark hoặc ứng dụng đã biết**, không đăng nhập từ liên kết khẩn cấp trong email/SMS.
2. Kiểm tra **hostname đầy đủ**, không chỉ logo, chữ “https” hoặc biểu tượng ổ khóa; cẩn trọng với tên miền gần giống.
3. Khi nhận push/OTP ngoài dự kiến, **không chấp thuận**, không chia sẻ mã hoặc recovery code qua điện thoại/chat.
4. Ưu tiên **passkey/security key** khi dịch vụ hỗ trợ và triển khai đúng; đăng ký phương tiện dự phòng theo chính sách.
5. Nếu đã nhập thông tin vào trang đáng ngờ, **không chờ dấu hiệu thiệt hại**: báo ngay qua kênh chính thức và làm theo hướng dẫn bảo vệ tài khoản.

Chỉ dựa vào việc người dùng “phải nhận diện URL” là một lớp phòng vệ yếu vì tên miền có thể được trình bày tinh vi. Cần kết hợp **cơ chế xác thực chống phishing** để giảm phụ thuộc vào quyết định của con người.

### 10.2. Đối với tổ chức và chủ dịch vụ

| Lớp kiểm soát | Hành động ưu tiên | Rủi ro được giảm |
|---|---|---|
| Xác thực | Ưu tiên FIDO2/WebAuthn/passkey hoặc phương thức chống phishing đạt chính sách phù hợp | OTP/push bị chuyển tiếp tới website thật |
| Chính sách MFA | Áp dụng nhất quán cho đăng nhập, thay đổi phương tiện và hành động đặc quyền | Đường vòng qua luồng yếu hơn |
| Đăng ký/khôi phục | Xác minh trước khi thêm/gỡ authenticator, thông báo thay đổi, audit | Chiếm tài khoản thông qua recovery |
| Phiên | Cookie flags phù hợp, TTL, revocation, reauthentication, cơ chế ràng buộc token nếu hỗ trợ | Chiếm quyền tiếp tục dùng phiên |
| Rủi ro truy cập | Giám sát thiết bị, hành vi, địa lý, sự kiện MFA và hành động sau đăng nhập | Phát hiện bất thường, giảm thời gian tồn tại của phiên trái phép |
| Email và web | Xác thực email domain, lọc URL, cảnh báo tên miền giả, browser protections | Giảm số người tiếp xúc với lừa đảo |
| Thiết bị | Cập nhật phần mềm, bảo vệ endpoint, quản lý trình duyệt/extension và khóa | Giảm nguy cơ malware đánh cắp cookie/credential |
| Phản ứng sự cố | Playbook thu hồi phiên, khóa credential, điều tra và thông báo | Giảm tác động sau xâm nhập |

Các cơ chế SPF, DKIM và DMARC có thể giúp xác thực nguồn email và giảm một số kiểu giả mạo, nhưng **không ngăn mọi email phishing**, nhất là khi kẻ tấn công gửi từ một tên miền khác hợp lệ hoặc tài khoản đã bị chiếm. Tương tự, chính sách nhận diện IP lạ không đủ để thay thế xác thực mật mã chống phishing.

### 10.3. Ưu tiên theo mức độ rủi ro

Với **tài khoản quản trị, email chính, tài chính và hệ thống có dữ liệu nhạy cảm**, nên ưu tiên phương thức chống phishing và kiểm soát chặt recovery, đặc quyền, session. Khi chỉ có SMS/TOTP, vẫn nên bật MFA thay vì không dùng; đồng thời xác định đây là **bước giảm rủi ro**, không phải trạng thái bảo vệ hoàn tất trước AiTM.

## 11. Ứng phó khi nghi ngờ đã nhập MFA qua trang giả

Đây là quy trình phòng vệ ở mức tổng quát; khi hệ thống liên quan đến tổ chức, cần tuân thủ chính sách ứng phó sự cố và nhóm chuyên trách.

### Giai đoạn 1 — Ngay khi nghi ngờ

1. **Dừng tương tác** với trang nghi vấn, không nhập thêm password/OTP/recovery code và không chấp thuận push mới.
2. **Báo cáo bằng kênh đã biết**: ứng dụng hỗ trợ chính thức, tổng đài đã xác minh hoặc nhóm bảo mật nội bộ; không dùng số điện thoại trong email đáng ngờ.
3. Nếu có quyền và quy trình cho phép, sử dụng **thiết bị/đường truy cập đáng tin cậy** để đổi password và **đăng xuất/thu hồi các phiên khác**. Đổi password **một mình có thể không làm mọi session đã cấp hết hiệu lực**.
4. Kiểm tra thông báo đăng nhập mới, thay đổi phương tiện MFA, email/điện thoại khôi phục và hành động bất thường trên tài khoản.

### Giai đoạn 2 — Khoanh vùng và khôi phục

- Nhóm phụ trách xác định phạm vi tài khoản/ứng dụng bị ảnh hưởng, thời điểm và phương thức xác thực.
- Thu hồi session/refresh token phù hợp; vô hiệu hóa hoặc luân chuyển credential bị nghi lộ, kể cả mật khẩu ứng dụng/API token nếu bị ảnh hưởng.
- Kiểm tra và đảo các thay đổi trái phép: forwarding rule, quyền ứng dụng đã cấp, recovery email, authenticator mới, giao dịch hoặc dữ liệu đã xuất.
- Xác định có malware/extension độc hại trên thiết bị không; nếu nghi thiết bị bị chiếm, cần kiểm tra hoặc khôi phục thiết bị theo quy trình trước khi nhập credential mới.
- Lưu chứng cứ đúng cách và thông báo các bên liên quan theo quy định.

### Giai đoạn 3 — Ngăn tái diễn

Đánh giá đường bị khai thác: lộ password, chuyển tiếp OTP, chiếm session, đăng ký lại authenticator hay tấn công vào endpoint. Từ đó ưu tiên biện pháp phù hợp: chuyển sang phishing-resistant MFA, cải thiện session revocation, siết recovery, giám sát sign-in risk và đào tạo người dùng.

**Không coi sự cố đã kết thúc chỉ vì mã TOTP cũ hết hạn.** Nếu session còn hiệu lực hoặc kẻ tấn công đã thêm authenticator/ứng dụng được cấp quyền, tài khoản có thể tiếp tục bị sử dụng trái phép.

## 12. Bài tập tình huống có lời giải

### Bài 1 — Trang giả có HTTPS

**Tình huống:** Một người thấy ổ khóa HTTPS trên trang yêu cầu nhập OTP, nhưng tên miền gần giống cổng SSO công ty.

**Câu hỏi:** HTTPS có đủ chứng minh an toàn không?

**Giải:** Không. HTTPS xác thực kết nối với **hostname đang mở**, có thể là hostname hợp lệ của bên lừa đảo. Cần dùng đúng đường vào dịch vụ và phương thức chống phishing.

### Bài 2 — Mã OTP có hiệu lực 30 giây

**Tình huống:** Người dùng cho rằng TOTP không thể bị lừa vì chỉ có hiệu lực ngắn.

**Câu hỏi:** Điều gì còn có thể xảy ra?

**Giải:** Một tác nhân có thể chuyển tiếp mã **trong thời gian còn hiệu lực**. Mã ngắn hạn giúp hạn chế phát lại về sau, không tự ràng buộc mã với đúng website.

### Bài 3 — “MFA success” và “account compromise”

**Tình huống:** IdP ghi nhận MFA thành công; sau đó có hoạt động trái phép.

**Câu hỏi:** Có mâu thuẫn không?

**Giải:** Không. Verifier có thể đã nhận bằng chứng hợp lệ qua một luồng bị chuyển tiếp; hoặc session bị chiếm sau khi MFA hoàn tất. Cần kiểm tra sign-in logs, phiên được cấp và hành động tiếp theo.

### Bài 4 — Cookie có `HttpOnly`

**Tình huống:** Kỹ sư khẳng định `HttpOnly` loại bỏ toàn bộ nguy cơ chiếm phiên.

**Câu hỏi:** Đúng không?

**Giải:** Không. `HttpOnly` giảm khả năng script phía trang đọc cookie, nhưng không ngăn mọi kiểu lộ token qua các kênh khác. Cần kết hợp cấu hình cookie, kiểm soát phiên và cơ chế phát hiện/thu hồi.

### Bài 5 — Passkey vẫn bị đăng nhập trái phép

**Tình huống:** Tài khoản dùng WebAuthn chống phishing nhưng xuất hiện hoạt động trái phép.

**Câu hỏi:** Có thể loại trừ mọi nguyên nhân khác không?

**Giải:** Không. Có thể có session theft bằng malware/extension, đường recovery yếu, thêm authenticator trái phép, hoặc phân quyền bị lạm dụng. Điều tra theo bằng chứng; **không vội kết luận WebAuthn đã bị chuyển tiếp**.

### Bài 6 — Cải tiến nhanh cho tài khoản quản trị

**Tình huống:** Công ty dùng password + SMS cho tài khoản quản trị, có nhiều email phishing.

**Câu hỏi:** Nên ưu tiên thay đổi gì?

**Giải:** Ưu tiên **phương thức phishing-resistant** (chẳng hạn FIDO2/WebAuthn theo policy), tăng kiểm soát enrollment/recovery, thu hồi phiên, audit và bảo vệ thiết bị. SMS có thể tốt hơn chỉ password, nhưng không nên được xem là phòng vệ đầy đủ trước AiTM.

## 13. Checklist nhận diện và phòng vệ AiTM

- [ ] Phân biệt **phishing**, **chuyển tiếp OTP** và **AiTM trung gian**; không coi chúng luôn là một.
- [ ] Xác định tài sản có thể bị lấy: password, OTP, session token, quyền thay authenticator hay dữ liệu.
- [ ] Kiểm tra hostname/origin của dịch vụ, không chỉ biểu tượng ổ khóa HTTPS.
- [ ] Hiểu rằng TOTP/SMS/push thông thường có thể bị chuyển tiếp và **không mặc định chống phishing**.
- [ ] Ưu tiên WebAuthn/FIDO2/passkey khi phù hợp; kiểm tra ràng buộc origin/RP ID và yêu cầu user verification.
- [ ] Không nhầm **MFA thành công** với **không có nguy cơ chiếm phiên**.
- [ ] Bảo vệ cookie/token bằng chính sách phiên phù hợp, thời hạn, khả năng thu hồi và xác thực lại.
- [ ] Giám sát sign-in/MFA/session events **cùng hành động sau đăng nhập**, không kết luận chỉ từ IP.
- [ ] Bảo vệ đường đăng ký, đổi và khôi phục phương tiện MFA.
- [ ] Có cách báo cáo phishing dễ sử dụng và quy trình thu hồi phiên khi nghi sự cố.
- [ ] Đã diễn tập tình huống bằng tài khoản lab hoặc mô phỏng được phép, **không thu thập OTP/cookie thật của người khác**.
- [ ] Tổ chức kiểm tra cả bảo mật endpoint, email, trình duyệt, phân quyền và session.

## 14. Tài liệu tham khảo chính thức

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): khái niệm authenticator, phishing resistance, chống phát lại và quản lý phiên.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): origin, RP ID, challenge, chữ ký, user presence và user verification.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phương thức MFA, các mối đe dọa, đăng ký và khôi phục.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực, reauthentication và giám sát rủi ro.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie/session, thuộc tính bảo mật và vòng đời phiên.
- [CISA — Phishing-resistant MFA](https://www.cisa.gov/resources-tools/resources/phishing-resistant-mfa): định hướng triển khai MFA có khả năng chống phishing.
- [MITRE ATT&CK — Adversary-in-the-Middle (T1557)](https://attack.mitre.org/techniques/T1557/): khung phân loại hành vi tác nhân xen giữa; xem các kỹ thuật liên quan và ngữ cảnh cụ thể.

Đối chiếu tài liệu theo phiên bản và chính sách tổ chức đang sử dụng. Các nguồn có mục tiêu khác nhau: **tiêu chuẩn xác thực**, **hướng dẫn thiết kế ứng dụng**, **khuyến nghị triển khai** và **phân loại hành vi tấn công**; không dùng một thuật ngữ chung để kết luận mức bảo đảm của một sản phẩm.

## 15. Tổng kết

**Phishing** là cách lừa người dùng tương tác sai nơi; **chuyển tiếp xác thực** lợi dụng bằng chứng còn hiệu lực; **AiTM** đặt tác nhân trung gian vào đường xác thực, đôi khi có thể tiếp cận session credential đã cấp. Chúng có thể phối hợp, nhưng cần được mô tả và điều tra riêng.

MFA dạng password + OTP **vẫn có giá trị**, song không tự chống được chuyển tiếp thời gian thực. **FIDO2/WebAuthn với kiểm tra origin/RP ID đúng** hạn chế mạnh dạng phishing này; hệ thống vẫn phải bảo vệ **phiên, thiết bị, đăng ký/khôi phục và quyền truy cập sau đăng nhập**. Một mô hình đe dọa tốt luôn hỏi không chỉ *người dùng đã xác thực bằng gì*, mà còn *người dùng đã xác thực với ai, bằng chứng đi qua đâu và ai đang sử dụng phiên sau đó*.
