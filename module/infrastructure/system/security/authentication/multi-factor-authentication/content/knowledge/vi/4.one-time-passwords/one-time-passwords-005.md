# Khởi tạo bí mật OTP và phân phối mã QR an toàn

Khi bật xác thực đa yếu tố bằng ứng dụng tạo mã một lần, người dùng thường quét một **mã QR** rồi nhìn thấy dãy sáu chữ số thay đổi liên tục trên điện thoại. Trải nghiệm đơn giản đó che giấu một bước bảo mật rất quan trọng: hệ thống phải tạo **bí mật dùng chung (shared secret)**, cấp đúng bí mật cho đúng tài khoản, bảo vệ nó khi hiển thị qua QR và chỉ kích hoạt sau khi xác minh ứng dụng của người dùng đã nhận được bí mật hợp lệ.

**Mã OTP không phải bí mật khởi tạo.** Mã sáu chữ số thường chỉ dùng được trong một khoảng thời gian ngắn hoặc theo bộ đếm. Ngược lại, **bí mật nằm trong QR có thể tạo ra nhiều mã OTP trong tương lai** cho đến khi bị thu hồi hoặc thay thế. Nếu kẻ khác chụp được QR trong lúc đăng ký, họ có thể tạo mã song song trên thiết bị của mình.

Bài thuộc chương **Mã dùng một lần** của nội dung **bảo mật xác thực đa yếu tố (MFA)** nói chung. Bài tập trung vào nguyên lý, quy trình và kiểm soát an toàn, **không phụ thuộc ngôn ngữ lập trình, framework hay nhà cung cấp ứng dụng xác thực**.

> **Nguyên tắc cốt lõi:** Sinh bí mật bằng nguồn ngẫu nhiên mật mã; chỉ chuyển cho người dùng trong phiên đăng ký được bảo vệ; xác minh mã đầu tiên trước khi kích hoạt; bảo vệ bí mật trên server trong suốt vòng đời; không xem QR là hình ảnh vô hại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **OTP**, **shared secret**, **QR provisioning** và **trạng thái kích hoạt yếu tố MFA**.
- Giải thích cách HOTP/TOTP sử dụng bí mật chung, bộ đếm hoặc thời gian để tạo mã.
- Xác định yêu cầu về **nguồn ngẫu nhiên, độ dài và tính duy nhất** khi tạo bí mật OTP.
- Đọc các trường thường dùng trong URI `otpauth://` và biết rủi ro khi mã hóa URI thành QR.
- Thiết kế quy trình **pending → xác minh mã → active** có ràng buộc tài khoản và phiên.
- Nhận diện các đường lộ bí mật qua QR generator bên thứ ba, URL, log, cache, screenshot và hỗ trợ khách hàng.
- Giải thích vì sao verifier phải chống **đoán mã, dùng lại mã, lệch thời gian và chạy đua đồng thời**.
- Lựa chọn cách lưu trữ, thu hồi và thay thế bí mật khi đổi hoặc mất thiết bị.
- Kiểm tra một luồng đăng ký MFA bằng các ca thử an toàn và checklist vận hành.

## 2. Ba đối tượng dễ bị nhầm lẫn

| Đối tượng | Bản chất | Thời gian tồn tại | Yêu cầu bảo mật |
| --- | --- | --- | --- |
| **Bí mật khởi tạo OTP** | Khóa ngẫu nhiên dùng chung giữa authenticator và verifier | Có thể tồn tại lâu, đến khi xoay vòng/thu hồi | Giữ bí mật như một khóa xác thực |
| **Mã OTP** | Giá trị ngắn được tính từ khóa và bộ đếm/thời gian | Một lượt sử dụng hoặc cửa sổ thời gian hữu hạn | Giới hạn thử, hết hạn và chống replay |
| **Mã QR đăng ký** | Cách biểu diễn dữ liệu cấp khóa, thường chứa URI `otpauth://` | Chỉ nên hiển thị trong phiên enrollment ngắn | Bảo vệ như **bí mật khởi tạo mà QR mang theo** |

Một QR có thể chứa thông tin không nhạy cảm trong ngữ cảnh khác. Nhưng **QR để thêm tài khoản TOTP/HOTP thường chứa bí mật xác thực ở dạng có thể đọc được bằng ứng dụng quét mã**. Việc QR trông như một ảnh đen trắng không tạo ra mã hóa hoặc kiểm soát truy cập nào.

### Hai phía tham gia

- **Authenticator:** ứng dụng hoặc thiết bị giữ bí mật và tính OTP.
- **Verifier:** dịch vụ xác minh OTP bằng một bản bí mật tương ứng và trạng thái thời gian/bộ đếm.

Hai phía không cần truyền bí mật cho nhau ở mỗi lần đăng nhập, nhưng phải **chia sẻ bí mật an toàn trong giai đoạn đăng ký**.

## 3. HOTP và TOTP dùng bí mật như thế nào?

Cả hai dựa trên phép tính HMAC với khóa bí mật. Chúng khác nhau ở giá trị dịch chuyển (*moving factor*):

| Đặc điểm | HOTP | TOTP |
| --- | --- | --- |
| Chuẩn tham chiếu | RFC 4226 | RFC 6238, xây dựng trên HOTP |
| Moving factor | **Bộ đếm** | **Bước thời gian** |
| Mã mới xuất hiện | Khi bộ đếm thay đổi | Khi đến bước thời gian mới |
| Trạng thái verifier | Phải theo dõi counter đã chấp nhận | Theo dõi thời gian/cửa sổ và lượt mã đã chấp nhận |
| Rủi ro vận hành nổi bật | Lệch bộ đếm giữa thiết bị và server | Lệch đồng hồ giữa thiết bị và server |
| Thông số URI đặc trưng | `counter` | `period` |

**HOTP/TOTP không đòi authenticator liên tục kết nối mạng để tính mã.** Đây là một lợi thế khi SMS không ổn định. Tuy nhiên, việc tạo mã offline **không bảo đảm mã chống phishing**: người dùng có thể nhập mã vào trang giả và kẻ tấn công sử dụng nó ngay trên trang thật.

### Mô hình luồng đăng ký

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as Dịch vụ xác thực
    participant A as Authenticator
    U->>V: Yêu cầu thêm ứng dụng OTP
    V->>V: Kiểm tra quyền + sinh secret
    V-->>U: Hiển thị QR trong phiên bảo vệ
    U->>A: Quét QR bằng ứng dụng tin cậy
    A-->>U: Hiển thị mã OTP đầu tiên
    U->>V: Nhập mã xác minh
    V->>V: Kiểm tra OTP, thời hạn, replay
    V-->>U: Kích hoạt yếu tố và thông báo
```

**Điểm phải ghi nhớ:** Dịch vụ không được đánh dấu yếu tố là đã kích hoạt **chỉ vì QR đã được hiển thị**. Một ảnh xuất hiện trên màn hình không chứng minh người dùng đã đăng ký được authenticator.

## 4. Sinh bí mật bằng bộ tạo số ngẫu nhiên mật mã

Bí mật OTP phải **khó dự đoán** ngay cả khi kẻ tấn công biết cách hệ thống cấp phát tài khoản và thời điểm người dùng bật MFA.

### Yêu cầu tối thiểu trong thiết kế

1. Dùng **CSPRNG** (*cryptographically secure pseudorandom number generator*) do nền tảng tin cậy cung cấp, với nguồn entropy được hệ thống quản lý.
2. Sinh một khóa mới cho **mỗi lần đăng ký yếu tố độc lập**. Không dùng chung seed cho nhiều người hoặc nhiều thiết bị nếu dịch vụ cho phép quản lý riêng.
3. Dùng độ dài phù hợp với tiêu chuẩn/thuật toán. Với HOTP, RFC 4226 yêu cầu khóa bí mật **ít nhất 128 bit** và khuyến nghị **160 bit**. TOTP nên dùng khóa ngẫu nhiên có độ dài phù hợp với thuật toán HMAC và khả năng tương thích của hai phía.
4. Không dùng thời gian hệ thống, tên người dùng, số điện thoại, mã tài khoản, số đếm tăng dần hoặc hàm băm đơn giản của các giá trị đó **làm nguồn bí mật**.
5. Không tạo bằng bộ sinh số ngẫu nhiên thông thường phục vụ thống kê/trò chơi.
6. Không tái dùng seed cũ khi thay yếu tố bị mất hoặc nghi lộ.

**Ví dụ kích thước:** một seed ngẫu nhiên **20 byte = 160 bit** là lựa chọn thường gặp khi dùng HMAC-SHA1. Khi biểu diễn bằng Base32 không padding, 20 byte tương đương **32 ký tự Base32**. Con số đó là mô tả kích thước, **không phải hướng dẫn tự bịa một chuỗi 32 ký tự**.

### Vì sao mã sáu chữ số không chứng minh seed đủ mạnh?

Một OTP sáu chữ số có khoảng một triệu giá trị có thể xuất hiện, nên verifier cần chống thử sai. Nhưng **không gian tìm kiếm mã OTP** khác với **độ khó đoán khóa HMAC**. Một seed có entropy thấp có thể bị suy đoán hoặc tái tạo từ dữ liệu phụ trợ, dù OTP hiển thị sáu chữ số và thay đổi đúng mỗi 30 giây.

**Kiểm soát quan trọng nhất là chất lượng sinh khóa ban đầu**, không phải kéo dài QR hoặc tăng số ký tự tên tài khoản.

## 5. Mã hóa Base32 không phải là mã hóa bảo mật

Ứng dụng xác thực thường nhận secret dạng **Base32** để dễ chuyển các byte nhị phân thành chuỗi có thể nhập tay.

- **Byte ngẫu nhiên:** bí mật gốc được CSPRNG sinh ra.
- **Base32:** một cách mã hóa biểu diễn, **có thể giải mã trực tiếp**, không che giấu bí mật.
- **QR:** phương tiện biểu diễn URI chứa chuỗi Base32, cũng **không mã hóa** dữ liệu.
- **Mã hóa dữ liệu lúc lưu:** biện pháp riêng để bảo vệ seed tại server, không phải Base32.

Do đó, việc một seed “không đọc được như câu chữ” không có nghĩa nó an toàn để đưa vào log, gửi qua email hoặc chia sẻ trong ticket hỗ trợ.

### Tham số cần nhất quán

| Tham số | Ví dụ phổ biến | Điều cần thống nhất |
| --- | --- | --- |
| `algorithm` | `SHA1` | Thuật toán HMAC mà cả hai phía hỗ trợ |
| `digits` | `6` | Số chữ số của mã, cả hai phía phải giống |
| `period` | `30` | Số giây mỗi bước TOTP |
| `counter` | `0` trong HOTP khi khởi tạo | Giá trị bộ đếm ban đầu và cách tăng/đồng bộ |
| `issuer` | Tên dịch vụ | Nhận diện tài khoản, tránh nhầm nhiều dịch vụ |
| Account label | Tên đăng nhập hoặc định danh hiển thị | Giúp người dùng chọn đúng mục OTP |

**HMAC-SHA1 trong TOTP không đồng nghĩa dùng SHA-1 làm hàm băm mật khẩu hoặc chữ ký số.** Nó là thuật toán HMAC theo cấu hình giao thức; khi chọn SHA-256/SHA-512 cần bảo đảm cả server lẫn authenticator tương thích. Không thay đổi thuật toán hoặc `digits/period` tùy ý sau khi đã phát hành seed mà không có quy trình chuyển đổi.

## 6. URI `otpauth://` thực sự chứa gì?

Nhiều ứng dụng OTP hiểu URI provisioning theo định dạng **Key URI Format** phổ biến. Dạng khái niệm cho TOTP:

```text
otpauth://totp/ISSUER:ACCOUNT?secret=BASE32_SECRET&issuer=ISSUER&algorithm=SHA1&digits=6&period=30
```

Với HOTP:

```text
otpauth://hotp/ISSUER:ACCOUNT?secret=BASE32_SECRET&issuer=ISSUER&algorithm=SHA1&digits=6&counter=0
```

Hai dòng trên là **cú pháp minh họa**, không phải URL dùng được ngay. Giá trị `BASE32_SECRET` là chỗ trống cần thay bằng khóa được sinh an toàn; các thành phần nhãn phải được mã hóa đúng theo quy tắc URI.

Ví dụ về phần **nhãn đã percent-encode**:

```text
otpauth://totp/Example%20Org:alice%40example.test?secret=BASE32_SECRET&issuer=Example%20Org&algorithm=SHA1&digits=6&period=30
```

Các trường:

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `totp` hoặc `hotp` | Loại OTP | Không nhầm lẫn hai thuật toán |
| `Example%20Org:alice%40example.test` | Issuer prefix và account label | Mã hóa ký tự đặc biệt đúng chuẩn |
| `secret` | **Bí mật xác thực** ở dạng Base32 | Tuyệt đối không lưu ở log, URL công khai |
| `issuer` | Tên nhà phát hành | Nên nhất quán với issuer prefix |
| `algorithm` | Thuật toán HMAC | Có app không hỗ trợ đầy đủ mọi lựa chọn |
| `digits` | Số chữ số OTP | Phải trùng verifier |
| `period` | Bước thời gian TOTP | Không áp dụng cho HOTP |
| `counter` | Bộ đếm HOTP ban đầu | Không áp dụng cho TOTP |

Các ứng dụng xác thực có thể có khác biệt nhỏ về diễn giải tên hiển thị, thuật toán và tham số không mặc định. Trước khi triển khai diện rộng, phải thử trên những ứng dụng **được tổ chức chấp thuận**, và **server phải áp chính sách của chính mình** thay vì tin vào thông số do client tự sửa.

**URI `otpauth://` không phải endpoint HTTPS để trình duyệt truy cập.** Nó là **nội dung được mã hóa vào QR hoặc cung cấp cho ứng dụng OTP**. Tuy nhiên, một dịch vụ tạo QR từ xa có thể yêu cầu gửi nguyên URI qua HTTP; khi đó bí mật sẽ đi tới bên thứ ba. Đây là đường lộ cần tránh.

## 7. Tạo và hiển thị QR mà không tiết lộ bí mật

Mã QR là **phương tiện mang seed**. Vì vậy, vòng đời của ảnh, nội dung URI và màn hình hiển thị phải được kiểm soát.

### Cách thực hiện phù hợp

1. Sinh bí mật bên trong **thành phần dịch vụ có quyền cấp yếu tố**.
2. Lưu bản ghi **đang chờ xác minh** và chỉ trả dữ liệu provisioning cho **phiên người dùng được phép đăng ký**.
3. Tạo ảnh QR **trong miền kiểm soát của dịch vụ hoặc ứng dụng được tin cậy**; không chuyển URI chứa seed cho website tạo QR công cộng.
4. Truyền nội dung qua **HTTPS/TLS** với cấu hình phù hợp; không hiển thị QR qua HTTP thông thường.
5. Giữ URI/QR **ngoài URL của trình duyệt, query string, analytics, tracking, error report và log proxy**.
6. Đặt chính sách cache phù hợp, ví dụ `Cache-Control: no-store` cho nội dung nhạy cảm của bước đăng ký; đánh giá cả cache phía client, CDN và proxy.
7. Giới hạn script/tài nguyên bên thứ ba trên màn hình enrollment; kiểm soát XSS, CSRF và quyền truy cập.
8. Giảm thời gian tồn tại của **màn hình QR và phiên enrollment**; không giữ ảnh như một hồ sơ lâu dài hoặc đính kèm email.
9. Khi người dùng quét xong và mã được xác minh, kết thúc bước provisioning và không hiển thị lại secret trừ một quy trình được thiết kế rõ.
10. Nếu cần **nhập khóa thủ công** để hỗ trợ người khuyết tật/thiết bị không quét được, hiển thị nó trong cùng vùng bảo vệ và với mức cảnh báo như QR.

### Ranh giới tin cậy

```mermaid
flowchart LR
    S["Dịch vụ tạo secret"] --> P["Bản ghi pending<br/>phân quyền + mã hóa"]
    S --> Q["QR render trong miền tin cậy"]
    Q --> U["Màn hình người dùng"]
    U --> A["Ứng dụng xác thực"]
    A --> O["OTP để xác minh"]
    O --> S
    X["Dịch vụ QR bên ngoài"] -. "KHÔNG gửi URI chứa secret" .-> Q
```

**Không có cách làm QR “an toàn” chỉ bằng thêm logo, đổi màu hoặc làm mờ ảnh.** Bí mật vẫn có thể được khôi phục nếu QR được quét/đọc bằng phần mềm.

### Những nơi seed có thể vô tình xuất hiện

- Query string của API tạo ảnh hoặc URL của bên thứ ba.
- Access log của reverse proxy, CDN, hệ thống APM hoặc analytics.
- Screenshot, chia sẻ màn hình, ghi hình buổi hỗ trợ.
- Browser history, browser extensions, clipboard, bản in hoặc thư mục ảnh tải xuống.
- Ticket, chat nội bộ, email hỗ trợ, tài liệu hướng dẫn có ví dụ dùng seed thật.
- Sao lưu, bản dump cơ sở dữ liệu, log debug và artifact kiểm thử.

**Nếu một ảnh QR đăng ký thật đã bị công khai, hãy coi seed đó có nguy cơ lộ.** Biện pháp an toàn là thu hồi/yêu cầu đăng ký lại bằng seed mới theo quy trình, thay vì chỉ ẩn ảnh sau khi sự cố đã xảy ra.

## 8. Gắn enrollment với đúng tài khoản và đúng phiên

Một QR được hiển thị đúng trang chưa bảo đảm khóa được liên kết an toàn. Địch thủ có thể lợi dụng **phiên bị chiếm**, **CSRF**, lỗi phân quyền hoặc thao tác đổi tài khoản để tạo yếu tố cho người khác.

### Điều kiện trước khi sinh QR

- Người dùng đã được xác thực đủ mức theo **chính sách đăng ký yếu tố**.
- Nếu thêm yếu tố vào tài khoản đã có MFA, yêu cầu **step-up** bằng cơ chế còn tin cậy khi phù hợp.
- Request được bảo vệ chống CSRF và kiểm tra phân quyền server-side.
- Enrollment gắn vào **account ID thực**, không dựa riêng vào trường tên/email do client gửi.
- Phiên đăng ký có **mục đích, thời hạn và định danh riêng**, không thể dùng cho tài khoản khác.
- Có giới hạn số lần bắt đầu enrollment để tránh spam/tạo nhiều seed không dùng.

**Không gửi QR qua email chỉ vì “email đã được xác minh”.** Email có thể bị chuyển tiếp, có phiên còn mở trên máy khác hoặc đã bị chiếm. Đăng ký MFA là thao tác nhạy cảm hơn gửi thông báo thông thường.

### Trạng thái gợi ý

```text
NONE
  |
  | yêu cầu đăng ký hợp lệ + sinh seed mới
  v
PENDING
  |
  | OTP kiểm tra thành công
  v
ACTIVE
  |
  | người dùng/quản trị viên thu hồi đúng chính sách
  v
REVOKED

PENDING -- hết hạn / hủy / thất bại quá nhiều --> EXPIRED
```

**PENDING không phải ACTIVE.** Seed pending không được chấp nhận như yếu tố đăng nhập thông thường. Nếu enrollment bị hủy/hết hạn, seed pending phải bị vô hiệu hóa và dọn dẹp theo chính sách. Thời hạn **pending** có thể ngắn; điều đó **không tự làm bí mật đã quét trong app biến mất**. Vì vậy, pending seed hết hạn không bao giờ được tái kích hoạt hoặc tái dùng làm seed mới.

## 9. Xác minh mã đầu tiên trước khi kích hoạt

Sau khi quét QR, người dùng nhập **mã OTP do authenticator của mình tạo ra**. Bước này kiểm tra rằng thiết bị có bí mật tương ứng và tham số thống nhất với verifier.

### Quy trình phía verifier

1. Tìm bản ghi **PENDING** theo account và enrollment session; kiểm tra trạng thái, hạn và quyền.
2. Xác định loại HOTP/TOTP, thuật toán, chữ số, period/counter đã được lưu ở server.
3. Tính/kiểm tra mã theo bí mật **đang ở trạng thái pending**, không dùng dữ liệu seed do client gửi lại.
4. Áp dụng giới hạn thử và cửa sổ chấp nhận hợp lý.
5. Nếu mã sai, trả lỗi không tiết lộ seed/cấu hình nội bộ; giữ trạng thái pending hoặc xử lý khóa/hết hạn theo chính sách.
6. Nếu mã đúng, **kích hoạt atomically** bản ghi gắn với đúng tài khoản, đồng thời ghi dấu mã/bước thời gian đã được chấp nhận để tránh replay.
7. Tạo audit event và thông báo rằng tài khoản vừa được đăng ký yếu tố mới.

### Chống dùng lại mã

Với TOTP, một mã có thể trông giống nhau trong khoảng 30 giây. Nhưng **“mã chưa đổi trên màn hình” không có nghĩa được phép dùng lại vô hạn**. Khi đã dùng một OTP để hoàn tất enrollment, hệ thống không nên chấp nhận lại đúng OTP trong cùng cửa sổ để mở một phiên thứ hai nếu chính sách yêu cầu một lần sử dụng.

Ở hệ thống nhiều node, việc đánh dấu **mốc thời gian/bộ đếm đã sử dụng** cần đồng bộ và cập nhật có tính nguyên tử. Nếu hai request cùng mã được xử lý đồng thời ở hai node, chỉ một request hợp lệ nên thành công theo chính sách chống replay.

### Không bật MFA quá sớm

Nếu hệ thống kích hoạt seed ngay khi phát QR, người dùng có thể đóng trang trước khi quét và bị khóa khỏi tài khoản. Mặt khác, nếu không kiểm tra mã đầu tiên mà vẫn cho xác thực bằng seed, có thể tồn tại những yếu tố không thuộc quyền người dùng mong đợi. **Xác minh trước khi kích hoạt** vừa phục vụ an toàn vừa giảm lỗi trải nghiệm.

## 10. TOTP: cửa sổ thời gian và đồng hồ lệch

TOTP thường dùng **bước 30 giây** và mã sáu chữ số, nhưng phải theo cấu hình thực tế.

- Đồng hồ của thiết bị và server có thể lệch; verifier có thể chấp nhận một **cửa sổ lệch giới hạn**.
- Mở rộng cửa sổ quá lớn làm tăng số mã có thể chấp nhận tại một thời điểm, vì vậy tăng bề mặt thử sai.
- Mã vẫn phải bị giới hạn thử, chống replay và gắn đúng account/secret.
- Nếu người dùng thường xuyên thấy mã sai, cần kiểm tra thời gian và tham số thay vì liên tục mở rộng cửa sổ xác minh.
- Mã có thời hạn ngắn **không làm QR bí mật ngắn hạn**: seed vẫn có thể sinh mã mới trong các khoảng thời gian tiếp theo.

**Ví dụ:** với bước 30 giây, verifier có thể cân nhắc cửa sổ gồm bước hiện tại và một số bước lân cận nhỏ tùy rủi ro. Đây là quyết định chính sách phải kết hợp rate limiting; không có một cửa sổ “càng rộng càng tốt”.

Trong log, có thể lưu **lý do lỗi** hoặc tín hiệu lệch thời gian ở mức không nhạy cảm; không ghi toàn bộ seed hoặc mã OTP người dùng đã nhập.

## 11. HOTP: khởi tạo và đồng bộ bộ đếm

HOTP không tính mã theo đồng hồ mà theo **counter**. Ở lúc provisioning, server và authenticator phải cùng hiểu giá trị khởi đầu.

- URI HOTP thường chứa `counter`, chẳng hạn `counter=0` cho một bản ghi mới.
- Mỗi khi authenticator phát sinh mã HOTP, bộ đếm phía ứng dụng có thể tăng; server phải có chính sách kiểm tra cửa sổ **look-ahead** hữu hạn để xử lý lệch.
- Sau khi chấp nhận một mã, server phải **đẩy counter tiến lên** phù hợp và ngăn sử dụng lại mã cũ.
- Không cho phép thử không giới hạn nhiều counter hoặc cho nhìn lại những bộ đếm đã bị tiêu thụ.

**Lỗi thực tế:** người dùng nhấn sinh HOTP nhiều lần trước khi nhập mã đầu tiên; server còn ở counter cũ, nên xác minh thất bại nếu cửa sổ quá hẹp. Giải pháp là cơ chế đồng bộ an toàn, không phải bỏ giới hạn thử.

**Khác TOTP:** việc tự động tăng counter và lưu trạng thái phải có tính nguyên tử trên hệ thống nhiều node để tránh chấp nhận lại hoặc làm counter đi lùi.

## 12. Lưu trữ bí mật OTP tại server

Verifier cần **truy cập được khóa gốc hoặc khả năng thực hiện phép HMAC bằng khóa** để xác minh OTP. Vì vậy, không thể đơn giản thay seed bằng **một giá trị hash một chiều** như cách lưu mật khẩu rồi vẫn tính TOTP/HOTP thông thường.

Các kiểm soát cần có:

| Kiểm soát | Mục đích |
| --- | --- |
| **Mã hóa seed khi lưu** | Giảm tác động nếu dữ liệu lưu bị truy cập trái phép |
| **Quản lý khóa mã hóa riêng** | Không lưu khóa bảo vệ seed ngay cạnh dữ liệu theo cách ai đọc DB cũng giải mã được |
| **Quyền truy cập tối thiểu** | Chỉ dịch vụ/thành phần verifier được phép truy xuất hoặc tính HMAC |
| **Quản lý key qua KMS/HSM khi phù hợp** | Tách quyền, ghi nhận sử dụng khóa và hạn chế xuất khóa |
| **Không ghi seed vào log** | Tránh lộ qua monitoring, backup, APM và đội hỗ trợ |
| **Bảo vệ backup** | Không để bản sao cũ chứa seed trở thành đường truy cập dễ dàng |
| **Theo dõi phiên bản/trạng thái** | Phân biệt pending, active, revoked, thời gian thay thế |
| **Audit thao tác nhạy cảm** | Biết ai thêm, thay hoặc thu hồi authenticator |

**HSM không tự bảo đảm mọi hệ thống đều an toàn.** Phải xem tính năng hỗ trợ HMAC/secret handling, quyền sử dụng khóa, sự cô lập ứng dụng và quy trình vận hành thực tế.

### Metadata cần lưu, không chứa dữ liệu log thô

Một bản ghi đăng ký có thể cần:

- ID account và ID authenticator riêng.
- Loại OTP và các tham số `algorithm/digits/period` hoặc `counter`.
- Tham chiếu tới **seed được bảo vệ**.
- Trạng thái `pending/active/revoked/expired`.
- Thời gian tạo, thời gian xác minh/kích hoạt, thời gian thu hồi.
- Dấu thời gian/bộ đếm đã chấp nhận gần nhất phục vụ chống replay.
- Số lần thử sai hoặc trạng thái rate limit theo chính sách.

**Không lưu mã OTP người dùng nhập vào trường log phục vụ audit**, trừ khi có một lý do bảo mật được xem xét kỹ; trong vận hành thông thường chỉ cần sự kiện thành công/thất bại và metadata tối thiểu.

## 13. Chống thử sai và replay là phần của provisioning

Ngay cả khi secret đủ mạnh, OTP sáu chữ số có không gian giá trị nhỏ và phải được bảo vệ ở **verifier**.

| Rủi ro | Kiểm soát |
| --- | --- |
| Đoán OTP nhiều lần | Giới hạn lượt thử theo account và ngữ cảnh, tăng thời gian chờ phù hợp |
| Gửi nhiều request đồng thời | Kiểm tra và cập nhật trạng thái nguyên tử |
| Dùng lại TOTP đã được chấp nhận | Ghi nhận bước TOTP đã sử dụng và từ chối replay |
| Dùng lại HOTP cũ | Counter tiến một chiều, kiểm tra đồng bộ |
| Dò sự tồn tại tài khoản qua lỗi | Phản hồi không tiết lộ quá mức, giám sát enumeration |
| Brute force làm người dùng bị khóa | Thiết kế rate limit cân bằng với availability và recovery |
| Phishing lấy OTP | Ưu tiên phương thức chống phishing cho tài khoản rủi ro cao |

**Không sửa lỗi bằng cách chấp nhận tất cả mã từ một khoảng thời gian dài hoặc bỏ rate limit.** Việc người dùng hay nhập sai có thể xuất phát từ đồng hồ lệch, cấu hình issuer, loại OTP, thuật toán không tương thích hoặc họ đang nhìn nhầm tài khoản trong authenticator.

## 14. Tài khoản nhiều thiết bị và bí mật dùng chung

Một người có thể muốn đăng ký OTP trên hai điện thoại. Có hai mô hình khác nhau:

**Mô hình 1 — Quét cùng một QR trên nhiều thiết bị.** Hai thiết bị giữ **cùng seed**, nên có thể tạo mã giống nhau. Server thường khó biết mã đến từ thiết bị nào; khi mất một thiết bị, **cần thu hồi seed chung**, kéo theo việc đăng ký lại trên thiết bị còn lại.

**Mô hình 2 — Mỗi thiết bị có seed và ID riêng.** Khi hệ thống hỗ trợ nhiều authenticator, người dùng có thể đăng ký từng thiết bị theo một quy trình có kiểm soát. Một thiết bị bị mất có thể được **thu hồi riêng** mà không buộc xóa yếu tố khác.

**Không tự động coi khả năng đồng bộ của ứng dụng OTP là một authenticator độc lập.** Một số ứng dụng có thể sao lưu/đồng bộ seed qua tài khoản nhà cung cấp; rủi ro khi chiếm tài khoản đồng bộ phải được xem trong threat model.

### Khi cần thay thiết bị

1. Xác thực người dùng đủ mạnh theo chính sách.
2. Tạo **seed mới** cho authenticator mới thay vì lộ lại seed cũ.
3. Cho người dùng quét QR trong phiên bảo vệ và xác minh mã đầu tiên.
4. Xác nhận hoạt động của yếu tố mới trước khi thu hồi yếu tố cũ nếu đây là thay đổi hợp lệ.
5. Khi thiết bị cũ bị mất hoặc nghi bị chiếm, thu hồi ngay theo quy trình ưu tiên an toàn; không giữ seed cũ chỉ để tiện.
6. Thông báo thay đổi và cho phép rà soát danh sách thiết bị/yếu tố đang hoạt động.

Không đưa QR seed qua email, chat hoặc ticket chỉ để giúp người dùng “chuyển máy nhanh”.

## 15. Mã khôi phục không phải seed OTP

Một hệ thống có thể cung cấp **recovery codes** để người dùng vẫn truy cập khi mất ứng dụng OTP. Chúng khác với seed dùng để tạo TOTP/HOTP:

| Tiêu chí | Seed TOTP/HOTP | Mã khôi phục |
| --- | --- | --- |
| Công dụng | Sinh hàng loạt OTP theo thời gian/bộ đếm | Khôi phục quyền truy cập trong tình huống đặc biệt |
| Số lần sử dụng | Dùng lâu dài đến khi bị thu hồi | Thường mỗi mã chỉ chấp nhận một lần |
| Lưu trữ phía server | Cần bảo vệ khóa để xác minh HMAC | Có thể dùng giá trị băm phù hợp và chống đoán nếu thiết kế như token một lần |
| Thời điểm cấp | Khi đăng ký authenticator | Theo chính sách sau khi bật MFA |
| Rủi ro | Lộ seed làm kẻ khác tạo OTP liên tục | Lộ mã khôi phục có thể vượt bước MFA |

Người dùng nên lưu mã khôi phục **ở nơi được bảo vệ, tách khỏi thiết bị chính**, và hệ thống phải kiểm soát số lần dùng, việc tạo lại, thu hồi và thông báo khi recovery được sử dụng.

**Không biến kênh khôi phục thành lối bỏ MFA không kiểm soát.** Nếu người gọi chỉ cần vài thông tin công khai để được bộ phận hỗ trợ xóa yếu tố, mọi quy trình tạo secret và QR ở trên đều có thể bị vượt qua.

## 16. Kịch bản sai sót thường gặp và hướng xử lý

| Tình huống | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Secret sinh từ timestamp/tên tài khoản | Seed có mẫu giống nhau hoặc có thể tái tạo | Thay bằng CSPRNG, kiểm tra và xoay vòng seed đã phát hành |
| QR đưa vào API tạo ảnh công khai | URI chứa `secret` xuất hiện ở URL/log nhà cung cấp | Ngừng dùng bên thứ ba, kiểm tra lộ dữ liệu, thu hồi seed bị ảnh hưởng |
| QR không được mã hóa đường truyền | Hiển thị qua HTTP hoặc bị proxy ghi nội dung | Sử dụng TLS và kiểm soát log/cache |
| QR hiển thị xong được kích hoạt ngay | Người dùng chưa quét đã bị yêu cầu OTP | Dùng trạng thái PENDING và xác minh mã đầu tiên |
| Người dùng liên tục báo sai mã | Đồng hồ lệch, sai tài khoản, thuật toán/period sai | Kiểm tra tham số và đồng hồ, không mở cửa sổ tùy tiện |
| HOTP lệch counter | Mã mới không khớp dù seed đúng | Đồng bộ theo cửa sổ hữu hạn, cập nhật counter nguyên tử |
| Một mã TOTP được dùng nhiều lần | Thiếu trạng thái chống replay | Ghi nhận bước đã chấp nhận và từ chối lần dùng lại |
| QR/seed nằm trong ticket hỗ trợ | Bí mật bị chia sẻ ngoài luồng | Xử lý như lộ credential; thu hồi và cấp seed mới |
| Cùng seed trên hai điện thoại | Không thể thu hồi riêng máy mất | Dùng seed riêng mỗi authenticator nếu hệ thống hỗ trợ |
| Mất điện thoại là mất tài khoản | Không có dự phòng | Thiết kế recovery/đăng ký yếu tố dự phòng từ trước |
| Bật MFA nhưng API cũ bỏ qua OTP | Thiếu enforcement nhất quán | Kiểm tra mọi luồng và đóng đường bypass |
| Đồng bộ OTP app bị chiếm | Seed tồn tại ở thiết bị khác | Đánh giá tài khoản đồng bộ, thu hồi và rotate khi cần |

## 17. Minh họa quy trình đăng ký an toàn từ đầu đến cuối

Giả định một người dùng đang ở trong ứng dụng tin cậy và muốn bật TOTP lần đầu:

**Pha chuẩn bị:**

1. Người dùng vào cài đặt bảo mật tài khoản và yêu cầu thêm ứng dụng OTP.
2. Dịch vụ xác minh phiên và yêu cầu xác thực lại nếu rủi ro hoặc chính sách đòi hỏi.
3. Dịch vụ sinh **seed 160 bit từ CSPRNG** và tạo bản ghi **PENDING**, liên kết đúng account/enrollment ID.
4. Dịch vụ chọn tham số TOTP đã được hỗ trợ; mã hóa seed thành Base32 chỉ để đưa vào URI.

**Pha phân phối:**

5. Tạo URI `otpauth://totp/...` với issuer và account label chính xác.
6. Render QR **trong miền tin cậy**, truyền qua HTTPS và chống cache/log/analytics làm lộ nội dung.
7. Hiển thị lời nhắc “Chỉ quét bằng ứng dụng xác thực mà bạn tin cậy; không chụp hoặc chia sẻ QR”.
8. Người dùng quét QR. Nếu không thể quét, có thể nhập seed thủ công trong cùng phiên bảo vệ.

**Pha xác minh:**

9. Authenticator hiển thị OTP mới; người dùng nhập mã trên **đúng trang của dịch vụ**.
10. Verifier đối chiếu bằng seed PENDING, kiểm tra cửa sổ, giới hạn thử và chống replay.
11. Nếu đúng, chuyển trạng thái sang **ACTIVE** theo thao tác nguyên tử; nếu sai, không kích hoạt.
12. Kết thúc phiên enrollment, thu hồi khả năng xem lại URI và ghi audit event.

**Pha hoàn tất:**

13. Thông báo người dùng vừa bật MFA; nếu có, đề nghị thiết lập thiết bị hoặc mã khôi phục dự phòng.
14. Yêu cầu OTP theo chính sách ở những lần đăng nhập tiếp theo.
15. Kiểm tra đường thay/yếu tố và khôi phục không yếu hơn chính sách MFA chung.

**Điều gì khiến quy trình này an toàn hơn một màn hình QR đơn lẻ?** Từng giai đoạn có kiểm tra danh tính, giới hạn phạm vi và trạng thái; seed không tự được chấp nhận trước khi xác minh, và người dùng có đường khôi phục rõ ràng.

## 18. Kiểm thử an toàn trong môi trường được phép

Các ca dưới đây dùng **tài khoản và thiết bị thử nghiệm**. Không thử quét/lấy seed của người khác hoặc khai thác hệ thống không thuộc phạm vi được ủy quyền.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Cùng một seed được cấp cho hai tài khoản mới | **Không xảy ra**; mỗi enrollment có seed mới |
| Người dùng chưa xác thực yêu cầu QR | Bị chặn hoặc chuyển sang xác thực đúng chính sách |
| Phiên người A yêu cầu seed của tài khoản B | Bị từ chối bởi kiểm tra phân quyền server-side |
| QR chưa quét/chưa xác minh | Yếu tố vẫn **PENDING**, không dùng để đăng nhập |
| Nhập đúng mã đầu tiên | Kích hoạt đúng một authenticator, có audit |
| Nhập mã sai liên tục | Có giới hạn thử và điều khiển lỗi phù hợp |
| TOTP sai kỳ/thuật toán | Không bị “chữa” bằng cách mở cửa sổ vô hạn |
| Gửi cùng OTP đồng thời | Không có hai lần chấp nhận trái chính sách |
| URI/QR đi qua analytics hoặc dịch vụ tạo QR bên ngoài | **Không được phép**; kiểm tra mạng/log và kiến trúc |
| Nội dung enrollment bị cache ngoài ý muốn | Cache policy/ngữ cảnh nhạy cảm được kiểm soát |
| QR của bản PENDING hết hạn | Không thể kích hoạt lại seed cũ |
| Revoke authenticator sau khi mất thiết bị | OTP từ seed cũ không còn được chấp nhận |
| Revoke nhưng session cũ vẫn hoạt động | Phải đối chiếu **chính sách thu hồi phiên riêng**, không coi là đã xử lý xong |
| Kênh recovery có thể bỏ MFA | Phải được bảo vệ bằng xác minh và audit tương xứng |

### Đánh giá không chỉ dựa trên việc “mã đúng”

Một verifier có thể chấp nhận OTP đúng nhưng hệ thống vẫn chưa an toàn nếu seed xuất hiện trong log hoặc quá trình enrollment không kiểm tra quyền. Kết quả kiểm thử nên bao gồm **đầu vào, trạng thái trước/sau, log ở mức không nhạy cảm và đường đi dữ liệu**, không chỉ “đăng nhập thành công”.

## 19. Bài tập tự kiểm tra

**1. Tại sao không gửi QR TOTP qua email để người dùng lưu lại?**

Vì QR chứa seed có thể sinh nhiều mã trong tương lai; bất cứ ai đọc được email hoặc bản sao lưu có thể nhập seed vào authenticator khác. Email không phải kho bảo mật mặc định của shared secret.

**2. Một hệ thống tạo OTP đúng 30 giây/lần nhưng seed được ghép từ username và ngày tạo tài khoản. Vấn đề chính là gì?**

Khóa **dự đoán được** và không có entropy đủ mạnh. Chu kỳ 30 giây không bù đắp việc sinh khóa không an toàn. Phải sinh seed mới bằng CSPRNG.

**3. Vì sao sau khi hiển thị QR phải yêu cầu người dùng nhập mã đầu tiên?**

Để xác minh authenticator đã nhận seed đúng và để tránh kích hoạt một yếu tố mà người dùng chưa thiết lập. Verifier chỉ chuyển PENDING sang ACTIVE khi xác minh thành công.

**4. Nếu người dùng quét cùng một QR vào hai máy, khi một máy bị mất có thể chỉ chặn máy đó không?**

Thông thường **không thể phân biệt hai máy bằng OTP** nếu chúng chia sẻ cùng seed. Muốn thu hồi riêng, cần hai authenticator có seed/ID độc lập hoặc một cơ chế thiết bị khác do hệ thống hỗ trợ.

**5. Tại sao không chỉ lưu hash của seed TOTP như lưu hash mật khẩu?**

Verifier cần seed làm khóa HMAC để tính mã dự kiến, nên hash một chiều đơn thuần không cung cấp nguyên liệu xác minh. Cần lưu seed **được bảo vệ**, hoặc sử dụng cơ chế thực thi HMAC trong thành phần bảo mật thích hợp.

**6. Một QR vừa xuất hiện trong ảnh chụp màn hình công khai. Chỉ xóa ảnh là đủ chưa?**

Chưa. Seed có thể đã bị sao chép; phải đánh giá sự cố và **thu hồi/đăng ký lại bằng seed mới** nếu có nguy cơ lộ.

**7. Người dùng đổi điện thoại nhưng không biết mã OTP cũ, help desk có thể bỏ MFA ngay sau khi hỏi ngày sinh không?**

Không nên. Khôi phục và thay yếu tố cần cơ chế xác minh danh tính, hạn chế quyền và audit tương xứng; thông tin công khai như ngày sinh không đủ bảo đảm.

## 20. Checklist triển khai và vận hành

- [ ] Seed được sinh bằng **CSPRNG**, đủ entropy và duy nhất cho mỗi enrollment.
- [ ] Đã thống nhất loại `totp`/`hotp`, `algorithm`, `digits`, `period` hoặc `counter`.
- [ ] Chuỗi Base32 chỉ là **biểu diễn**, không bị hiểu nhầm là mã hóa bảo mật.
- [ ] URI `otpauth://` có issuer/account label rõ, percent-encoding đúng và tương thích authenticator được hỗ trợ.
- [ ] Không dùng dịch vụ QR công khai hoặc script theo dõi bên thứ ba để nhận seed.
- [ ] QR/seed chỉ được hiển thị qua kết nối bảo vệ trong phiên enrollment có quyền.
- [ ] Không đưa secret vào browser URL, query string HTTP, log, analytics, ticket, email hoặc cache ngoài ý muốn.
- [ ] Có bảo vệ CSRF/XSS, phân quyền server-side và reauthentication/step-up khi phù hợp.
- [ ] Seed mới ở trạng thái **PENDING**, có thời hạn và ràng buộc account/enrollment.
- [ ] Chỉ kích hoạt **sau khi xác minh OTP đầu tiên**.
- [ ] Verifier có giới hạn thử, cửa sổ xác minh phù hợp và **chống replay nguyên tử**.
- [ ] HOTP có đồng bộ counter an toàn; TOTP có xử lý lệch đồng hồ trong giới hạn.
- [ ] Seed được bảo vệ khi lưu, backup được kiểm soát và quyền truy cập tối thiểu.
- [ ] Có audit cho thêm, xác minh, thay, thu hồi authenticator mà không log seed/OTP.
- [ ] Có quy trình đăng ký nhiều thiết bị với secret riêng nếu muốn thu hồi từng thiết bị.
- [ ] Có phương án khôi phục/mất thiết bị không làm hạ bảo đảm MFA.
- [ ] Khi lộ QR/seed, có quy trình **thu hồi và cấp khóa mới**.
- [ ] Sau revoke, đã đánh giá session/token và các đường đăng nhập khác theo chính sách.
- [ ] Đã kiểm thử trên hệ thống và authenticator được phép, trước khi triển khai rộng.

## Ghi nhớ

- **QR đăng ký OTP chứa bí mật dài hạn**; không phải chỉ chứa mã sáu chữ số dùng một lần.
- **CSPRNG + seed đủ mạnh + duy nhất** là nền tảng của HOTP/TOTP.
- **Base32 và QR chỉ mã hóa biểu diễn, không mã hóa bảo mật.**
- **Đăng ký an toàn là một giao dịch có trạng thái:** xác thực người đăng ký → cấp seed PENDING → QR bảo vệ → kiểm tra OTP → ACTIVE.
- **Đăng nhập an toàn còn cần verifier chống thử sai/replay**, xử lý counter/clock drift và quản lý phiên riêng.
- **Seed bị lộ phải được thu hồi**, không thể “vá” bằng việc làm mới ảnh QR hay đổi màu mã.
- **Recovery và chuyển thiết bị** là phần của vòng đời MFA, cần được bảo vệ như chính bước đăng nhập.

### Tài liệu tham khảo

- [IETF RFC 4226 – HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): yêu cầu seed, thuật toán và quản lý bộ đếm.
- [IETF RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): TOTP, khóa, bước thời gian và verifier.
- [IETF RFC 4648 – Base Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base32 và các cách mã hóa biểu diễn dữ liệu.
- [Google Authenticator – Key URI Format](https://github.com/google/google-authenticator/wiki/Key-Uri-Format): cú pháp `otpauth://` thường được các ứng dụng xác thực hỗ trợ.
- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): bảo vệ authenticator, xác minh, vòng đời và giới hạn OTP.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): đăng ký, thay thế, khôi phục và điểm yếu MFA.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): kiểm soát đăng nhập, giới hạn thử và xác thực lại.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ phiên và xử lý token sau xác thực.

**Lưu ý:** Các ví dụ về URI, mã QR và quy trình trong bài chỉ phục vụ học thuật. Khi triển khai thực tế, cần đối chiếu phiên bản tiêu chuẩn, ứng dụng authenticator, mức bảo đảm và chính sách bảo vệ dữ liệu của tổ chức.
