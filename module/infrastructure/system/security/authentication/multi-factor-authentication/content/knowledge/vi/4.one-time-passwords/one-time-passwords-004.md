# Ứng dụng tạo mã và thiết bị OTP phần cứng

## 1. Mã dùng một lần được tạo ở đâu và bảo vệ điều gì?

Khi một dịch vụ yêu cầu **mã OTP** (One-Time Password) sau mật khẩu, mã có thể đến từ ứng dụng trên điện thoại hoặc một thiết bị nhỏ chuyên tạo mã. Hai phương thức trông giống nhau ở bước nhập sáu chữ số, nhưng khác đáng kể về cách giữ bí mật, cấp phát, chi phí, khả năng sử dụng và xử lý khi mất thiết bị.

Ví dụ, nhân viên văn phòng có thể dùng ứng dụng TOTP trên điện thoại sẵn có; nhân viên không được mang điện thoại vào khu vực làm việc có thể được cấp token OTP phần cứng. Cả hai đều cần được **đăng ký với đúng tài khoản**, sử dụng đúng cơ chế kiểm tra mã và có phương án khôi phục an toàn.

Sau bài này, bạn có thể:

- Giải thích **HOTP** và **TOTP**, vai trò của khóa bí mật dùng chung (*seed*) và bộ kiểm chứng (*verifier*).
- Phân biệt ứng dụng OTP, token OTP phần cứng và **khóa bảo mật FIDO2/WebAuthn**.
- Đánh giá khi nào OTP đóng vai trò yếu tố sở hữu, khi nào một OTP authenticator thực sự có nhiều yếu tố.
- So sánh độ an toàn, khả dụng, khả năng tiếp cận và chi phí vòng đời của hai cách tạo mã.
- Thiết kế các bước đăng ký, kiểm tra, thay thiết bị, thu hồi và khôi phục không tạo đường vòng yếu.

**Phạm vi:** Đây là kiến thức an ninh xác thực chung, không phụ thuộc ngôn ngữ lập trình, nền tảng hay thương hiệu thiết bị. Các kịch bản và mã minh họa không phải credential thật.

## 2. Cơ chế nền tảng: HOTP và TOTP

Với OTP được **tạo cục bộ**, thiết bị hoặc ứng dụng giữ một **khóa bí mật `K`** đã đăng ký; máy chủ xác thực giữ hoặc có khả năng truy xuất một bản khóa tương ứng. Hai bên độc lập tính ra mã từ khóa và một giá trị thay đổi. Người dùng chỉ nhập **kết quả ngắn**, không phải khóa `K`.

```mermaid
flowchart LR
  A[Đăng ký ban đầu: seed riêng K] --> B[Ứng dụng hoặc token]
  A --> C[Verifier giữ seed được bảo vệ]
  B --> D[Tạo OTP từ K và thời gian/bộ đếm]
  D --> E[Người dùng nhập mã]
  E --> C
  C --> F{Mã hợp lệ, chưa sử dụng, còn lượt thử?}
  F -->|Đúng| G[Chấp nhận yếu tố OTP]
  F -->|Sai| H[Từ chối và ghi nhận thử sai]
```

### 2.1. HOTP — mã dựa trên bộ đếm

**HOTP** (*HMAC-Based One-Time Password*, RFC 4226) kết hợp khóa bí mật `K` với **bộ đếm sự kiện `C`**. Mỗi lần người dùng yêu cầu tạo một mã mới, token có thể tăng bộ đếm. Verifier dựa vào bộ đếm và khóa tương ứng để xác minh.

```text
HOTP = Truncate(HMAC(K, C))  →  mã ngắn để người dùng nhập
```

HOTP không cần đồng hồ chính xác, nhưng có thể **lệch bộ đếm** nếu người dùng nhấn nút tạo mã nhiều lần mà không đăng nhập. Verifier có thể dùng một *cửa sổ nhìn trước* (look-ahead window) có giới hạn để tái đồng bộ. Cửa sổ quá rộng tăng số mã có thể được chấp nhận, làm tăng cơ hội đoán mã; không nên mở vô hạn để sửa lỗi.

### 2.2. TOTP — mã dựa trên thời gian

**TOTP** (*Time-Based One-Time Password*, RFC 6238) dùng HOTP với **bộ đếm suy ra từ thời gian**:

```text
T    = floor((Unix_time - T0) / X)
TOTP = HOTP(K, T)

K  : seed bí mật, riêng cho mỗi authenticator
T0 : mốc thời gian khởi đầu (thường là Unix epoch)
X  : độ dài mỗi bước thời gian (RFC 6238 mặc định 30 giây)
```

Vì cùng biết `K`, `T0` và `X`, ứng dụng/token có thể tạo mã ngay cả khi **không có Internet**. Tuy nhiên, để hoàn tất đăng nhập vào dịch vụ trực tuyến, **trình duyệt/thiết bị người dùng vẫn phải kết nối đến verifier**. `X = 30 giây` là một cấu hình phổ biến, **không phải lời khẳng định mọi hệ thống đều dùng 30 giây**.

| Tiêu chí | HOTP | TOTP |
|---|---|---|
| Giá trị làm mã thay đổi | Bộ đếm sự kiện | Bước thời gian |
| Thiết bị cần đồng hồ? | Không bắt buộc | Có, đồng hồ phải đủ chính xác |
| Rủi ro mất đồng bộ | Nhấn tạo mã nhiều lần | Đồng hồ lệch, sai tham số thời gian |
| Cách xử lý hợp lý | Tái đồng bộ bộ đếm có giới hạn và xác minh người dùng | Đồng bộ thời gian, cửa sổ sai lệch có giới hạn |
| Điểm chung | Seed phải được bảo vệ; mã ngắn cần giới hạn thử và chống dùng lại | Seed phải được bảo vệ; mã ngắn cần giới hạn thử và chống dùng lại |

**Không tự viết thuật toán OTP cho môi trường thật** chỉ dựa trên công thức tóm tắt. Việc cắt HMAC, định dạng mã, xử lý sai lệch và chống replay phải theo RFC và thư viện/giao thức đã được kiểm chứng.

### 2.3. Mã sinh ra, mã được gửi đến và passkey là ba khái niệm khác nhau

- **TOTP/HOTP app hoặc token:** tạo mã dựa trên seed lưu trong authenticator và thời gian/bộ đếm.
- **SMS/email OTP:** dịch vụ thường tạo mã rồi **gửi** qua mạng viễn thông/hộp thư; điện thoại không tự tính cùng mã từ seed đã ghép cặp theo HOTP/TOTP. Chúng có tập rủi ro khác.
- **Khóa FIDO2/WebAuthn:** trả lời thử thách mật mã bằng khóa riêng và gắn lời đáp với đúng bên xác minh; **không phải token HOTP/TOTP chỉ vì cũng là thiết bị phần cứng**.

Phân biệt này rất quan trọng khi chọn giải pháp chống phishing: **OTP phải được người dùng nhập lại có thể bị trang giả chuyển tiếp ngay trong thời hạn hiệu lực**, kể cả OTP được tạo bởi thiết bị phần cứng.

## 3. Ứng dụng tạo mã OTP (software authenticator)

Ứng dụng TOTP trên điện thoại, máy tính hoặc thiết bị tương thích lưu seed đã được đăng ký rồi hiển thị mã ngắn thay đổi theo thời gian. Một ứng dụng có thể giữ nhiều tài khoản và dán nhãn để người dùng chọn đúng mã.

**Ưu điểm thực tế:**

- Không cần cấp phát một token riêng cho mỗi người nếu đã có thiết bị tương thích.
- Mã TOTP thường được tạo **không cần sóng điện thoại hoặc kết nối dữ liệu** tại thời điểm tạo mã.
- Có thể hỗ trợ nhiều tài khoản, tìm kiếm, sao lưu/di chuyển và khả năng tiếp cận tốt hơn màn hình token nhỏ — tùy sản phẩm.
- Phù hợp với tổ chức có số lượng người dùng lớn nếu quản lý tốt việc đăng ký và thay thiết bị.

**Giới hạn cần đánh giá:**

- Điện thoại bị mất, hỏng, hết pin hoặc bị phần mềm độc hại kiểm soát có thể khiến người dùng không tạo được mã hoặc seed bị lộ.
- Việc xuất/đồng bộ seed qua một tài khoản cloud làm tăng tính tiện lợi nhưng cũng tạo **phụ thuộc bảo mật vào tài khoản đồng bộ và cơ chế phục hồi của nhà cung cấp**.
- Không phải ứng dụng nào cũng bảo vệ seed giống nhau; cần kiểm tra khóa màn hình, mã hóa cục bộ, export, backup, quyền truy cập và chính sách cập nhật.
- Người không sở hữu smartphone hoặc thiết bị tương thích cần một lựa chọn khác đáp ứng mức bảo đảm yêu cầu.

### 3.1. PIN/sinh trắc mở điện thoại có biến TOTP thành hai yếu tố không?

Theo NIST SP 800-63B-4, **single-factor OTP authenticator** chứng minh yếu tố **sở hữu**. Một **multi-factor OTP authenticator** phải yêu cầu và kiểm tra **yếu tố kích hoạt** như PIN hoặc sinh trắc phù hợp **mỗi lần sử dụng authenticator** để tạo mã. Vì vậy:

| Tình huống | Cách đánh giá thận trọng |
|---|---|
| App TOTP hiển thị mã ngay, không cần yếu tố kích hoạt riêng | Authenticator OTP một yếu tố sở hữu |
| Người dùng nhập **mật khẩu tài khoản** rồi mã từ app | Có thể là hai yếu tố (biết + sở hữu), nếu được triển khai và kiểm chứng đúng |
| App yêu cầu PIN hoặc sinh trắc **để kích hoạt OTP mỗi lần sử dụng**, đáp ứng yêu cầu liên quan | Có thể là **multi-factor OTP authenticator** |
| Điện thoại từng được mở khóa từ trước, sau đó app cho thấy mã tự do | Không mặc nhiên coi OTP là multi-factor authenticator chỉ nhờ lần mở khóa cũ |

**Số thiết bị và số bước giao diện không quyết định số yếu tố.** Một app ở cùng điện thoại đang dùng đăng nhập vẫn có thể tham gia MFA; tuy nhiên việc tập trung các thành phần trên cùng hệ điều hành phải được đánh giá như một rủi ro chung.

## 4. Thiết bị OTP phần cứng (hardware OTP token)

Token OTP phần cứng là thiết bị chuyên dụng giữ seed và tạo mã. Một số loại **hiển thị TOTP theo đồng hồ**; loại khác có **nút tạo HOTP**; một số hỗ trợ **PIN hoặc sinh trắc tích hợp** trước khi xuất mã. Công nghệ và chức năng cụ thể phải được xác nhận từ nhà cung cấp.

```text
Ví dụ hình thức thiết bị (minh họa):

[Token TOTP có màn hình]       [Token HOTP có nút]
  mã: 123 456                  nhấn nút → mã mới
  cập nhật theo đồng hồ        tăng bộ đếm sau mỗi lần tạo mã

Các số ở đây là ví dụ giả, không phải mã xác thực hợp lệ.
```

**Điểm mạnh:** seed có thể được giữ trên thiết bị chuyên dụng; không nhất thiết phụ thuộc điện thoại cá nhân, thông báo push hoặc hệ điều hành smartphone; phù hợp nơi hạn chế mang điện thoại và nhóm không có smartphone.

**Đánh đổi:** phải cấp phát, giao nhận, quản lý serial, thu hồi, thay thiết bị hết pin/hỏng, kiểm tra khả năng chống can thiệp và chính sách lưu seed của nhà cung cấp. Token hiển thị số nhỏ cũng có thể khó sử dụng với người gặp trở ngại về thị giác hoặc vận động.

### 4.1. Phần cứng **không** tự động đồng nghĩa chống phishing

Một token TOTP phần cứng chỉ hiển thị sáu chữ số có thể bị trang giả yêu cầu người dùng nhập mã. Trang giả có thể chuyển tiếp mã sang dịch vụ thật khi mã còn hiệu lực. Khả năng seed khó trích xuất hơn là **một ưu điểm về bảo vệ khóa**, **không phải** đặc tính *phishing-resistant authentication*.

Khóa bảo mật **FIDO2/WebAuthn** tạo lời đáp mật mã gắn với dịch vụ thật, khác token OTP thông thường. Một số thiết bị vật lý có **nhiều chức năng** (ví dụ OTP và FIDO2); phải đánh giá **chức năng thực sự được dùng trong lần đăng nhập**, không suy từ tên hoặc hình dáng thiết bị.

### 4.2. Thiết bị OTP có PIN: cần xác minh cách PIN được sử dụng

Chỉ bật màn hình token bằng PIN chưa đủ để khẳng định đạt một AAL cụ thể. Để coi là **multi-factor OTP authenticator**, cần xem cơ chế yêu cầu yếu tố kích hoạt **mỗi lần dùng**, bảo vệ seed, giới hạn thử PIN, các yêu cầu kỹ thuật và cách verifier ghi nhận loại authenticator. Khi ghép **mật khẩu tài khoản + token OTP đơn yếu tố**, MFA có thể hình thành từ **hai authenticator riêng** mà không cần PIN trên token.

## 5. So sánh hai hình thức để lựa chọn

| Tiêu chí | Ứng dụng OTP | Token OTP phần cứng |
|---|---|---|
| Giữ seed | Phụ thuộc thiết bị, hệ điều hành, app và chính sách đồng bộ | Phụ thuộc chất lượng phần cứng, khả năng xuất seed và quy trình cấp phát |
| Cần smartphone? | Thường có, nhưng có app cho thiết bị khác | Không bắt buộc |
| Mạng để **tạo** TOTP | Thường không cần | Không cần với token TOTP độc lập |
| Chi phí đầu vào | Thường thấp nếu người dùng có thiết bị | Mua/cấp phát riêng, bảo hành/thay pin và vận chuyển |
| Mất hoặc đổi thiết bị | Cần app backup/re-enrollment có kiểm soát | Cần token dự phòng, thay/cấp lại đúng tài khoản |
| Số tài khoản | Nhiều trong một app, tùy ứng dụng | Tùy loại, thường giới hạn hơn |
| Rủi ro thiết bị | Malware, backup/cloud account, mất điện thoại | Mất cắp, giả mạo, hỏng/hết pin, lộ seed từ khâu cung ứng |
| Dễ sử dụng | Có thể hỗ trợ đọc màn hình, copy/paste, nhãn | Không phải token nào cũng hỗ trợ người có hạn chế thị giác/vận động |
| Chống phishing bằng **OTP nhập tay** | **Không** | **Không** |

**Kết luận lựa chọn:** phương thức 'mạnh hơn' phụ thuộc **threat model và quản trị seed**, không thể suy rằng mọi token phần cứng đều an toàn hơn mọi ứng dụng. Nếu hệ thống cần chống phishing, hãy đánh giá **phương thức cryptographic** như WebAuthn thay vì kỳ vọng nâng cấp từ app TOTP sang token TOTP sẽ giải quyết phishing.

## 6. Đăng ký ứng dụng OTP an toàn

Đăng ký (*binding/enrollment*) là thời điểm nhạy cảm: nếu kẻ tấn công đăng ký seed vào app của họ, các mã sinh ra có thể được dùng để mạo danh người dùng trong tương lai.

Quy trình khuyến nghị cho **ứng dụng TOTP**:

1. **Xác minh người yêu cầu:** bắt đầu từ phiên đã được xác thực ở mức phù hợp; nếu đổi authenticator, áp dụng bước xác minh lại hoặc quy trình khôi phục đã duyệt.
2. **Sinh seed riêng:** verifier tạo seed ngẫu nhiên có chất lượng mật mã và đủ độ mạnh, không tái sử dụng cùng seed cho nhiều tài khoản hoặc thiết bị.
3. **Chuyển seed an toàn:** hiển thị QR provisioning hoặc chuỗi nhập thủ công qua kênh đã xác thực, bảo vệ bằng TLS. QR có thể chứa **seed thật**, không phải ảnh vô hại.
4. **Người dùng nhập/scan trong app tin cậy:** xác minh tên dịch vụ và tài khoản được hiển thị; không scan QR được gửi bất ngờ qua chat/email.
5. **Xác nhận bằng OTP đầu tiên:** người dùng nhập một mã mới; verifier kiểm tra đúng seed, thuật toán, tham số và liên kết với đúng tài khoản trước khi kích hoạt.
6. **Hoàn tất và thông báo:** lưu metadata authenticator, thời điểm đăng ký, chính sách quản lý thiết bị; thông báo bằng kênh phù hợp, hướng dẫn đăng ký phương án dự phòng.

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant V as Verifier / Dịch vụ
  participant A as Ứng dụng OTP
  U->>V: Yêu cầu đăng ký từ phiên đã xác minh
  V->>V: Sinh seed K riêng cho authenticator
  V-->>U: QR/seed qua kênh bảo vệ
  U->>A: Scan QR hoặc nhập seed
  A-->>U: Hiển thị OTP đầu tiên
  U->>V: Nhập OTP để xác nhận
  V->>V: Kiểm tra và gắn với đúng tài khoản
  V-->>U: Hoàn tất, hướng dẫn backup an toàn
```

**Không chụp, in, ghi log hoặc gửi QR/seed qua nhóm chat.** Nếu thông tin provisioning bị lộ, nên **hủy đăng ký đang chờ và tạo seed mới**, không chỉ xóa ảnh ở một vị trí. Nếu seed đã được dùng trong môi trường thật và nghi ngờ bị sao chép, thu hồi authenticator đó rồi đăng ký lại.

### 6.1. App hỗ trợ đồng bộ/di chuyển seed có an toàn không?

Đồng bộ và export làm giảm nguy cơ mất hết mã khi hỏng điện thoại, nhưng mở rộng nơi seed tồn tại. Hỏi rõ **seed được mã hóa và bảo vệ thế nào, ai có thể khôi phục tài khoản đồng bộ, ai có quyền xuất, và thiết bị cũ được thu hồi ra sao**.

Theo NIST SP 800-63B-4, khi đổi thiết bị chứa software OTP, một hướng là **gắn ứng dụng mới và vô hiệu hóa ứng dụng cũ**. Một hướng khác là chuyển/đồng bộ khóa qua *sync fabric* đáp ứng yêu cầu liên quan. Không tự cho phép export seed hàng loạt chỉ vì nhà cung cấp app có nút backup.

## 7. Cấp phát và gắn token phần cứng

Thiết bị OTP phần cứng có thêm các bước vận hành so với app:

1. **Chọn model và chuẩn:** TOTP/HOTP hay giao thức riêng; hiển thị mã, số chữ số, chu kỳ, yêu cầu PIN và khả năng tương thích với verifier.
2. **Kiểm tra nguồn cung:** mua từ kênh tin cậy, kiểm tra dấu hiệu can thiệp; rõ nguồn seed, cách phân phối và trách nhiệm bảo mật của nhà cung cấp.
3. **Gắn seed và serial đúng tài khoản:** quản lý thông tin thiết bị **không đồng nghĩa** serial chính là seed; seed phải được lưu bảo vệ riêng.
4. **Bàn giao an toàn:** xác minh người nhận, kiểm tra mã trong phiên đăng ký, hướng dẫn bảo quản và cách báo mất.
5. **Quản lý vòng đời:** thay pin/hết hạn, thiết bị hỏng, nhân sự nghỉ việc, thay thiết bị, thu hồi seed và audit.

Với token TOTP, kiểm tra đồng bộ thời gian theo quy trình nhà cung cấp. Với token HOTP, kiểm tra bộ đếm sau khi người dùng nhấn nhiều lần; không reset hoặc tăng cửa sổ look-ahead vô hạn. **Không lấy seed dùng chung cho cả một lô token** để tiết kiệm thao tác cấp phát.

### Gắn tài khoản và yếu tố sở hữu phải đi cùng nhau

Việc đọc serial trên nhãn thiết bị không chứng minh người đăng ký thực sự kiểm soát authenticator. Phải có bước kiểm tra **OTP hợp lệ do thiết bị tạo** và bảo đảm quy trình gắn với **đúng người, đúng tài khoản**. Mất token cần được báo cáo, thu hồi quyền sử dụng và thay bằng thiết bị/seed mới theo chính sách.

## 8. Sử dụng hằng ngày và các lỗi người dùng thường gặp

Quy trình đăng nhập thông thường:

1. Truy cập **đúng địa chỉ dịch vụ**; không mở liên kết đăng nhập đáng ngờ.
2. Hoàn thành yếu tố đầu tiên nếu quy trình yêu cầu, ví dụ mật khẩu.
3. Mở ứng dụng đã đăng ký hoặc thiết bị OTP được cấp; chọn đúng tài khoản và lấy mã đang hiển thị.
4. Nhập mã vào **dịch vụ thật**. Không đưa OTP cho nhân viên hỗ trợ, người gọi điện hay một cửa sổ bất ngờ yêu cầu mã.
5. Nếu thất bại, kiểm tra sai tài khoản, mã hết hạn, đồng hồ/bộ đếm và thông báo; không thử liên tục tới khi khóa tài khoản.

| Triệu chứng | Nguyên nhân có thể | Cách xử lý an toàn |
|---|---|---|
| TOTP vừa hiện ra đã hết hạn | Người dùng nhập chậm, gần mép chu kỳ | Chờ mã mới; UI nên hỗ trợ paste/autofill và thời gian nhập hợp lý |
| TOTP liên tục báo sai | Đồng hồ thiết bị lệch; chọn nhầm tài khoản hoặc sai seed | Bật đồng bộ thời gian tin cậy, kiểm tra nhãn; nếu nghi seed sai, đăng ký lại |
| HOTP mã đầu tiên đúng, mã sau sai | Bộ đếm token và verifier lệch | Dùng quy trình tái đồng bộ có giới hạn, xác minh người dùng |
| App biến mất sau đổi điện thoại | Không chuyển seed hoặc không có backup | Dùng authenticator dự phòng/recovery được bảo vệ; thu hồi thiết bị cũ |
| Token phần cứng không hiển thị | Hết pin, hỏng hoặc bị khóa PIN | Cấp lại theo quy trình; không yêu cầu người dùng chia sẻ seed |
| Người dùng nhận yêu cầu OTP không chủ động | Có thể là phishing hoặc phiên đăng nhập trái phép | Từ chối, kiểm tra tài khoản/phiên và báo sự cố |

**Múi giờ không phải nguyên nhân tự thân khiến TOTP sai** nếu cả hai phía dùng thời gian Unix đúng. Lỗi liên quan **đồng hồ thực tế**, tham số hoặc seed; đừng tùy tiện đổi múi giờ để sửa mã.

## 9. Rủi ro bảo mật: nơi nào OTP còn yếu?

| Đe dọa | App OTP | Token OTP phần cứng | Biện pháp bổ sung |
|---|---|---|---|
| **Phishing/AiTM** | Mã có thể bị chuyển tiếp | Mã có thể bị chuyển tiếp | Dùng WebAuthn/FIDO2 khi cần chống phishing; giáo dục nhận biết trang giả |
| **Seed bị lộ** | Malware, export, sync account | Cấp phát, nhà cung cấp, truy xuất seed hoặc thiết bị bị xâm phạm | Seed riêng; kiểm soát truy cập, audit, thu hồi và thay seed |
| **Mã bị dùng lại** | Có nếu verifier thiết kế sai | Có nếu verifier thiết kế sai | Chỉ chấp nhận mỗi OTP **một lần trong thời hạn hợp lệ** |
| **Đoán mã/brute force** | Mã ngắn nên có không gian nhỏ | Tương tự | Giới hạn thử theo tài khoản, phát hiện bất thường, backoff thích hợp |
| **Mất thiết bị** | Điện thoại mất/hỏng | Token thất lạc/hết pin | Backup, khóa hoặc yếu tố kích hoạt, thu hồi kịp thời |
| **Helpdesk/recovery bị lừa** | Có | Có | Xác minh thay authenticator, phê duyệt, ghi audit và thông báo |
| **Thiết bị đăng nhập bị chiếm** | Có thể lấy session, đôi khi truy cập seed | Không nhất thiết lấy seed, nhưng vẫn có thể lấy session/relay mã | Hardening endpoint và bảo vệ phiên; OTP không tự chống session theft |

### 9.1. Mã ngắn không phải bí mật có thể đoán không giới hạn

Một mã sáu chữ số có **1.000.000** khả năng trước khi xét các điều kiện khác. Nếu verifier nhận quá nhiều lần thử, khóa mạnh phía seed không cứu được khỏi hành vi đoán online. Cần **rate limiting ở verifier**, gắn với tài khoản/authenticator và bảo vệ cả các lần thử song song; tránh khóa tài khoản vô hạn chỉ vì kẻ xấu cố ý gửi mã sai gây từ chối dịch vụ.

### 9.2. Khóa seed quan trọng hơn mã hiển thị nhất thời

OTP ngắn chỉ có hiệu lực trong điều kiện giới hạn. **Seed là bí mật dài hạn** có thể tạo được nhiều mã về sau. Nếu seed bị lộ, kẻ tấn công có thể tính mã như một bản sao authenticator. Không lưu seed trong log, ticket, tài liệu bàn giao hoặc bản sao không mã hóa. Trên verifier, giới hạn phần mềm/quyền có thể truy xuất seed và bảo vệ nó khi lưu trữ và xử lý.

## 10. Yêu cầu cơ bản đối với verifier và dịch vụ

Khi đánh giá một hệ thống có app OTP/token phần cứng, không chỉ xem màn hình tạo mã. **Máy chủ xác minh mới quyết định mã có được chấp nhận an toàn hay không.**

| Kiểm soát | Yêu cầu triển khai thực tế |
|---|---|
| **Seed riêng và bí mật** | Sinh seed độc lập đủ độ mạnh cho từng authenticator; bảo vệ khi truyền/lưu, quản lý quyền truy xuất |
| **Bảo vệ kênh nhập OTP** | Dùng kênh xác thực và mã hóa phù hợp, ví dụ HTTPS/TLS đúng cấu hình |
| **Xác minh đúng tài khoản** | Mã phải được so với authenticator **đã gắn với đúng tài khoản**, không chấp nhận mã do tài khoản khác tạo |
| **OTP dùng một lần** | Sau khi chấp nhận, **không chấp nhận lại cùng mã trong cùng thời hạn hợp lệ**; cập nhật trạng thái chống replay theo cách không có race |
| **Giới hạn thử** | Hạn chế đoán online theo tài khoản và ngữ cảnh, có giám sát/giảm tốc độ phù hợp |
| **Cửa sổ TOTP** | Chọn khoảng chấp nhận sai lệch đồng hồ và trễ nhập có giới hạn; cửa sổ rộng tăng rủi ro |
| **HOTP resynchronization** | Cửa sổ look-ahead nhỏ, có kiểm soát và thao tác xác minh bổ sung nếu lệch nhiều |
| **Không làm lộ mã** | Không ghi OTP/seed vào log, analytics, support ticket hoặc phản hồi lỗi |
| **Thu hồi và thay thiết bị** | Mất thiết bị hoặc nghi seed lộ phải vô hiệu hóa authenticator tương ứng; binding mới cần được xác minh |

**Điểm cần chú ý khi có nhiều server:** cơ chế lưu trạng thái 'OTP đã được sử dụng' phải đủ nhất quán giữa các verifier/replica. Nếu hai yêu cầu dùng cùng OTP được chấp nhận đồng thời trên hai máy chủ, tính **dùng một lần** đã bị phá vỡ, dù thuật toán TOTP đúng.

NIST SP 800-63B-4 phân biệt **single-factor OTP** và **multi-factor OTP** theo việc authenticator có kiểm tra yếu tố kích hoạt không. Đáp ứng AAL2 còn đòi các điều kiện khác; theo NIST 2025, **verifier AAL2 phải cung cấp ít nhất một lựa chọn chống phishing**. Chỉ thêm TOTP sau mật khẩu không tự bảo đảm tuân thủ toàn bộ AAL2; OTP không thể thay cho xác thực AAL3 chống phishing.

## 11. Backup, di chuyển và khôi phục tài khoản

Người dùng sẽ có lúc mất điện thoại, làm hỏng token hoặc đổi thiết bị. Nếu không chuẩn bị trước, hệ thống có thể bị cám dỗ mở đường reset yếu hơn phương thức chính.

### 11.1. Phương án dự phòng đáng tin

- **Authenticator thứ hai đã đăng ký:** app trên thiết bị khác hoặc token phần cứng dự phòng, với mức bảo đảm phù hợp. Kiểm tra có thực sự độc lập hay cùng tài khoản đồng bộ/cùng điểm lỗi.
- **Mã khôi phục (recovery codes):** có thể là lựa chọn trong quy trình recovery theo chính sách; không mặc nhiên tương đương OTP multi-factor hoặc đạt cùng AAL. Hướng dẫn lưu an toàn, giới hạn sử dụng và thu hồi sau khi dùng.
- **Quy trình hỗ trợ được kiểm soát:** xác minh đủ mạnh trước khi thay authenticator, ghi nhận quyết định và thông báo thay đổi; với tài khoản đặc quyền, có thể yêu cầu phê duyệt tăng cường.

### 11.2. Khi đổi điện thoại

1. Xác thực từ phương thức hiện còn hợp lệ hoặc quy trình recovery đã duyệt.
2. Đăng ký **app/thiết bị mới** với seed và ràng buộc tài khoản được xác minh, hoặc dùng cơ chế đồng bộ khóa đạt yêu cầu nếu tổ chức cho phép.
3. Kiểm tra mã mới tạo; **thu hồi app/thiết bị cũ** nếu không còn được sử dụng.
4. Thông báo cho chủ tài khoản, rà soát phiên đáng ngờ và lưu audit không chứa seed.

Nếu nghi thiết bị cũ đã bị chiếm, **không chỉ copy seed cũ sang thiết bị mới** rồi coi là an toàn: bản sao bị đánh cắp vẫn tạo được mã. Cần tạo seed mới và thu hồi seed cũ. Với token phần cứng mất cắp, liên kết tài khoản và serial của token mất phải được vô hiệu hóa trước khi bàn giao token thay thế.

### 11.3. Không cho một kênh khôi phục đánh bại mọi yếu tố

Nếu màn hình đăng nhập yêu cầu mật khẩu + OTP, nhưng bất kỳ ai kiểm soát email là có thể tắt OTP ngay, email đã trở thành **đường vòng chiếm tài khoản**. Đánh giá phương thức recovery theo **quyền có thể giành được**, không dựa vào tên gọi 'hỗ trợ người dùng'.

## 12. Khả dụng và khả năng tiếp cận

OTP nhập tay có thể khó với người gặp hạn chế thị giác, vận động hoặc khả năng ghi nhớ/chuyển thông tin giữa thiết bị. Vì thế, khả năng sử dụng là **yêu cầu thiết kế**, không phải lý do tắt bảo mật.

| Khó khăn | Hướng xử lý phù hợp |
|---|---|
| Người dùng không có smartphone | Cấp token OTP phần cứng hoặc lựa chọn khác đủ mức bảo đảm |
| Màn hình token quá nhỏ | Chọn token có hiển thị phù hợp hoặc authenticator tương thích công cụ hỗ trợ |
| Khó chép sáu chữ số nhanh | Hỗ trợ **dán nguyên mã, autofill**, phóng to, điều hướng bàn phím và screen reader; thiết kế cửa sổ chấp nhận hợp lý |
| Người dùng không nghe được hướng dẫn thoại | Không dùng voice OTP làm phương thức duy nhất; cung cấp lựa chọn phù hợp |
| Không thao tác được nút vật lý | Chọn thiết bị/app khác có cơ chế kích hoạt và giao diện tiếp cận được |
| Thiết bị không có kết nối dữ liệu | TOTP/HOTP vẫn có thể tạo mã cục bộ, nhưng cần kết nối đến dịch vụ để xác minh trực tuyến |

**Không chặn copy/paste OTP** chỉ vì cho rằng như vậy an toàn hơn. Kiểm tra toàn bộ luồng theo **WCAG 2.2, Accessible Authentication (3.3.8/3.3.9)** và với người dùng thật. Nếu tổ chức yêu cầu phương thức chống phishing, việc token OTP thuận tiện hơn không biến nó thành lựa chọn đáp ứng yêu cầu; cần cung cấp phương thức **khác đủ chuẩn và tiếp cận được**.

## 13. Chọn app OTP hay token phần cứng trong từng tình huống?

| Tình huống | Lựa chọn có thể phù hợp | Điều kiện phải xác minh |
|---|---|---|
| Nhân viên có thiết bị tương thích và rủi ro thông thường | App TOTP | Chất lượng app, bảo vệ seed, thay máy, recovery và AAL yêu cầu |
| Nhân viên không được mang smartphone vào khu vực kiểm soát | Token OTP phần cứng | Cấp phát, tương thích verifier, mất/hỏng token và lối hỗ trợ |
| Nơi thiếu sóng di động | TOTP app hoặc token TOTP/HOTP | Mã tạo offline nhưng dịch vụ vẫn cần đường kết nối xác minh |
| Người dùng gặp khó khăn khi nhập mã nhỏ | App có hỗ trợ tiếp cận, hoặc phương thức khác được thử nghiệm | Bàn phím, screen reader, paste, cửa sổ thời gian và phương án phi OTP nếu cần |
| Tài khoản có nguy cơ phishing cao hoặc quản trị quyền lớn | **Ưu tiên đánh giá WebAuthn/FIDO2** thay OTP nhập tay | Giao thức chống phishing, AAL, enrollment, backup và quyền thiết bị |
| Tổ chức quản lý hàng nghìn token | Chọn theo tổng chi phí vòng đời, không chỉ giá mỗi thiết bị | Kho seed bảo mật, serial, bàn giao, thu hồi, pin, logistics và trợ giúp |

Không phải lúc nào cũng cần chọn **một** phương thức cho tất cả người dùng. Có thể cung cấp một tập authenticator đáp ứng chính sách, miễn **đường dự phòng không làm giảm mức bảo đảm bắt buộc**.

## 14. Bài tập tình huống

### Bài 1 — HOTP hay TOTP?

Một thiết bị có nút bấm; mỗi lần nhấn sinh mã mới. Người dùng nhấn 15 lần khi không đăng nhập, đến lần kế tiếp server từ chối. Xác định cơ chế khả dĩ và giải thích vì sao hệ thống cần một cơ chế tái đồng bộ có **giới hạn**.

**Gợi ý:** Đây là hành vi điển hình của HOTP. Bộ đếm token đã đi trước bộ đếm verifier. Cửa sổ look-ahead có giới hạn giúp phục hồi nhưng không được mở rộng vô hạn vì làm tăng số mã được thử khớp.

### Bài 2 — Phần cứng có chặn được phishing?

Một nhân viên dùng mật khẩu + token TOTP phần cứng. Trang đăng nhập giả yêu cầu mã đang hiển thị rồi chuyển tiếp nó sang trang thật. Token có vỏ chống tháo và seed khó xuất. Hãy phân biệt **chống lấy cắp seed** với **chống chuyển tiếp mã**.

**Đáp án định hướng:** phần cứng giúp bảo vệ seed nhưng mã OTP vẫn có thể bị relay; để chống phishing cần một giao thức ràng buộc với verifier, ví dụ WebAuthn/FIDO2 được triển khai đúng.

### Bài 3 — Đổi điện thoại không an toàn

Người dùng chụp ảnh QR chứa seed rồi lưu vào thư viện ảnh đồng bộ; sau đó điện thoại bị mất. Hãy chỉ ra rủi ro và quy trình khôi phục phù hợp.

**Đáp án:** ảnh QR có thể cho phép khôi phục seed, kẻ khác tạo mã về sau. Kiểm tra quyền truy cập, coi seed có khả năng đã lộ, thu hồi/đăng ký seed mới và xóa các bản sao theo quy trình; không chỉ xóa nhãn tài khoản trong app.

### Bài 4 — Thiết kế verifier

Một verifier chấp nhận **cùng mã TOTP hai lần** trong một chu kỳ 30 giây và cho mỗi kết nối thử OTP không giới hạn. Hãy nêu hai lỗi bảo mật và biện pháp sửa.

**Đáp án:** thiếu chống replay và rate limiting. Cần ghi nhận mã/bước thời gian đã được chấp nhận theo cách nhất quán giữa các replica, không nhận lại trong thời hạn hợp lệ, giới hạn lượt thử theo tài khoản và theo dõi bất thường.

### Bài 5 — Khả dụng không được biến thành bypass

Người dùng không có smartphone. Hệ thống chỉ hỗ trợ app TOTP và helpdesk có thể gỡ MFA khi nhận email. Hãy đề xuất lựa chọn thay thế, đồng thời sửa điểm yếu recovery.

**Gợi ý:** cung cấp token phần cứng hoặc authenticator khác **đáp ứng mức yêu cầu**, đăng ký và quản lý đúng người; recovery phải xác minh độc lập, có phê duyệt/audit phù hợp, không chỉ dựa vào email.

## 15. Checklist triển khai và vận hành

- [ ] Xác định hệ thống dùng **HOTP** hay **TOTP**, tham số và kiểu authenticator thực tế.
- [ ] Mỗi authenticator có seed riêng, đủ mạnh, bảo vệ trong đăng ký, lưu trữ, truyền tải và thu hồi.
- [ ] Không nhầm **app/token OTP** với khóa **FIDO2/WebAuthn** hoặc tự cho OTP nhập tay là phishing-resistant.
- [ ] Nhận diện rõ single-factor OTP, multi-factor OTP và việc ghép OTP với mật khẩu; không suy từ hình thức thiết bị.
- [ ] Enrollment xác minh đúng tài khoản, kiểm tra OTP đầu tiên và không ghi lại QR/seed trong log.
- [ ] Verifier dùng kênh bảo vệ, giới hạn thử, kiểm tra sai lệch thời gian/bộ đếm và **không chấp nhận OTP dùng lại**.
- [ ] Có phương án backup, đổi app, cấp lại token và thu hồi authenticator mất hoặc nghi lộ seed.
- [ ] Quy trình hỗ trợ và recovery không tạo lối đăng nhập yếu hơn mức bảo đảm yêu cầu.
- [ ] Đánh giá điện thoại mất/hết pin, token hỏng, thiếu sóng, chi phí cấp phát và khả năng tiếp cận.
- [ ] Nếu chính sách đòi chống phishing, chọn **authenticator/giao thức đáp ứng yêu cầu**, không cố nâng nhãn bảo mật của TOTP.
- [ ] Có giám sát, thông báo thay đổi authenticator, audit và lịch rà soát phương thức đã triển khai.

## Tài liệu tham khảo chính thức

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): bộ đếm, xác minh, chống brute force và đồng bộ lại.
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): seed, bước thời gian, độ lệch đồng hồ và giới hạn hiệu lực mã.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): single-factor/multi-factor OTP, bảo vệ seed, verifier, chống replay, AAL và usability.
- [NIST SP 800-63-4 — Authenticator Examples](https://pages.nist.gov/800-63-4-Implementation-Resources/authenticator/): so sánh OTP app, token phần cứng và authenticator mật mã chống phishing.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): triển khai, giới hạn thử, replay, recovery và các mối đe dọa MFA.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): nguyên tắc khả năng tiếp cận, đặc biệt Accessible Authentication.
