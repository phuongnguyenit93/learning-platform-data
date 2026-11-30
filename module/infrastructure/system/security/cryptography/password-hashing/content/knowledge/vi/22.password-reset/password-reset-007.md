# Thông báo reset mật khẩu

## 1. Vì sao thông báo reset là một phần của bảo mật?

**Thông báo reset mật khẩu** là các thông điệp mà hệ thống cung cấp cho người dùng trong quy trình **quên mật khẩu/đặt lại mật khẩu**: phản hồi khi nhận yêu cầu, hướng dẫn qua kênh khôi phục đã đăng ký, và cảnh báo khi thông tin xác thực thực sự thay đổi. Mỗi thông báo phải phản ánh **đúng trạng thái**, đến **đúng đối tượng**, không làm lộ danh tính hay bí mật và không trở thành công cụ spam hoặc lừa đảo.

Trong chương **Đặt lại mật khẩu** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu tổng thể là nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2, dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Thông báo reset nối quy trình khôi phục tài khoản với các nguyên tắc đó: sau khi reset thành công, hệ thống phải **tạo password hash mới an toàn**, còn người dùng cần thông tin đủ rõ để nhận biết hành động hợp lệ hoặc dấu hiệu chiếm tài khoản.

Ví dụ, người dùng nhập email vào trang “Quên mật khẩu”. Nếu API trả ngay “Email này không có tài khoản”, bên thứ ba có thể dùng form để **liệt kê tài khoản**. Nếu email reset chứa mật khẩu tạm thời hoặc hash, người có quyền đọc hộp thư hay log gửi email có thể lấy được bí mật. Nếu hệ thống gửi “Mật khẩu đã được thay đổi” ngay khi *phát liên kết*, thông báo lại **sai sự thật**, gây hoang mang và làm mất giá trị audit.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **xác nhận đã tiếp nhận yêu cầu**, **email chứa liên kết reset** và **cảnh báo sau khi đổi mật khẩu thành công**.
2. Viết thông điệp trung tính chống **account enumeration**, không tiết lộ tài khoản có tồn tại hay không.
3. Xác định những dữ liệu có thể và **không bao giờ nên** đưa vào email, SMS, push notification, log hoặc analytics.
4. Thiết kế liên kết reset, kênh gửi và nội dung chống phishing, chống abuse và hạn chế rò rỉ token.
5. Đồng bộ trạng thái reset với notification queue, retry, audit và sự kiện cập nhật password hash.
6. Xây kiểm thử cho các tình huống thành công, thất bại, hết hạn, dùng lại token, đổi email và gián đoạn hệ thống gửi.

> **Nguyên tắc:** Yêu cầu reset **không đồng nghĩa mật khẩu đã đổi**. Chỉ phát thông báo “mật khẩu đã được thay đổi” sau khi cập nhật thông tin xác thực thành công; không gửi mật khẩu rõ, password hash hoặc OTP/khóa khôi phục trong thông báo.

## 2. Ba thời điểm cần phân biệt rõ

Một luồng reset thường có ít nhất ba loại thông điệp, với ngữ nghĩa và quyền truy cập khác nhau.

| Thời điểm | Người nhận | Nội dung được phép khẳng định | Không được khẳng định |
| --- | --- | --- | --- |
| **A. Tiếp nhận yêu cầu** | Người thao tác trên form web/app | “Nếu có tài khoản phù hợp, hướng dẫn sẽ được gửi qua kênh đã đăng ký” | “Email này có tài khoản”, “Đã gửi thành công đến hộp thư” nếu chưa biết |
| **B. Hướng dẫn reset** | Kênh khôi phục **đã xác minh** gắn với tài khoản | “Có yêu cầu đặt lại mật khẩu”; hành động chính thức và hạn dùng | “Mật khẩu đã thay đổi”, mật khẩu tạm thời, tiết lộ token cho bên thứ ba |
| **C. Cảnh báo sau reset** | Kênh liên lạc bảo mật theo chính sách | “Mật khẩu của tài khoản đã được đổi lúc…” | Gửi lại liên kết reset hoặc cung cấp mật khẩu mới |

Thông báo A có thể hiển thị công khai mà không cần biết tài khoản có tồn tại. B là **thông điệp phục vụ tác vụ**: nó có thể chứa liên kết một lần với **token khôi phục có quyền cao**. C là **thông báo sự kiện bảo mật**: nó **không** cần và **không nên** có token reset hoặc mật khẩu.

Đối với tài khoản có MFA, SSO, passkey hoặc chính sách recovery riêng, “quên mật khẩu” có thể không áp dụng hoặc phải thêm bước xác minh. Dù vậy, nguyên tắc thông báo chính xác, không tiết lộ tài khoản và không chứa bí mật không cần thiết vẫn giữ nguyên.

### 2.1. Sơ đồ vòng đời reset và điểm phát thông báo

```mermaid
flowchart TD
    A["Người dùng mở Quên mật khẩu"] --> B["Gửi identifier qua HTTPS"]
    B --> C["Rate limit và kiểm tra chính sách"]
    C --> D["Phản hồi chung cho người dùng"]
    C --> E{"Có tài khoản đủ điều kiện?"}
    E -- "Không" --> F["Không tạo token; audit có kiểm soát"]
    E -- "Có" --> G["Tạo token CSPRNG, lưu digest + TTL"]
    G --> H["Ghi công việc gửi email vào outbox"]
    H --> I["Mail service gửi hướng dẫn reset"]
    I --> J["Người dùng mở trang chính thức"]
    J --> K["Kiểm tra token và chính sách"]
    K --> L{"Token hợp lệ/chưa dùng/chưa hết hạn?"}
    L -- "Không" --> M["Thông báo lỗi an toàn, cho yêu cầu mới"]
    L -- "Có" --> N["Người dùng đặt mật khẩu mới"]
    N --> O["Hash bằng KDF hiện hành + salt mới"]
    O --> P["Commit hash mới, đánh dấu token đã dùng, xử lý session"]
    P --> Q["Outbox: cảnh báo reset thành công"]
    Q --> R["Gửi thông báo không chứa bí mật"]
```

Sơ đồ minh họa luồng chính, không thay thế quy tắc chi tiết về MFA, xác minh thiết bị, session revocation và xử lý transaction đồng thời. **Phản hồi chung ở D không phụ thuộc vào việc E là Có hay Không**, tránh tiết lộ sự tồn tại tài khoản qua nội dung.

## 3. Thông báo A: phản hồi công khai chống account enumeration

Form “Quên mật khẩu” thường cho phép một người **chưa đăng nhập** nhập email hoặc tên người dùng. Bất kỳ ai cũng có thể gửi identifier bất kỳ, nên phản hồi công khai không được trở thành API tra cứu tài khoản.

**Mẫu nên dùng:**

```text
Nếu thông tin bạn nhập khớp với tài khoản đủ điều kiện,
chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu qua kênh đã đăng ký.

Vui lòng kiểm tra thư đến và thư rác. Nếu chưa nhận được,
bạn có thể thử lại sau hoặc sử dụng kênh hỗ trợ chính thức.
```

**Mẫu cần tránh:**

```text
"Không tồn tại email này."
"Email đã được đăng ký. Đang gửi liên kết!"
"Tài khoản bị khóa vì đăng nhập sai nhiều lần."
"Đã gửi email thành công tới a***@example.com."
```

Những câu trên có thể tiết lộ **tồn tại tài khoản, trạng thái tài khoản hoặc thông tin kênh liên hệ**, trừ khi người dùng đã được xác thực và có quyền biết. Việc che một phần email chưa chắc an toàn: độ dài, miền email hoặc vài ký tự đầu cũng có thể giúp suy đoán danh tính.

### 3.1. Cùng thông điệp không đồng nghĩa cùng timing

Hai nhánh “identifier tồn tại” và “không tồn tại” vẫn có thể khác nhau về thời gian nếu:

- Một nhánh tạo token và **gửi email đồng bộ**, còn nhánh kia trả ngay.
- Một nhánh tra nhiều bảng/kiểm tra trạng thái tài khoản, nhánh kia bỏ qua.
- Một nhánh báo lỗi SMTP trực tiếp cho client, nhánh kia không gọi SMTP.

Giảm khả năng enumeration bằng **cùng contract phản hồi**, đưa gửi email sang hàng đợi bất đồng bộ, không tiết lộ trạng thái gửi qua API công khai và kiểm thử phân phối độ trễ theo threat model. Không khẳng định toàn endpoint *constant-time tuyệt đối*; DB, cache, network và tải hệ thống vẫn có biến thiên. Jitter hoặc `sleep` cố định **không phải giải pháp thay thế** luồng xử lý an toàn.

### 3.2. Khi người dùng yêu cầu nhiều lần

Đối phương có thể lợi dụng form để spam hộp thư của người khác. Cần:

- **Giới hạn tốc độ** theo tín hiệu mạng, identifier được giả danh bằng keyed HMAC khi phù hợp, session/challenge và hành vi bất thường.
- **Cooldown/debounce** gửi lại hướng dẫn; tránh phát hàng chục email giống nhau trong thời gian ngắn.
- Giới hạn số token còn hiệu lực theo tài khoản và chính sách rõ ràng về việc token mới có vô hiệu hóa token cũ hay không.
- Cân nhắc CAPTCHA hoặc biện pháp tăng ma sát theo mức rủi ro, không chặn vô lý người dùng thật.
- Giữ **phản hồi công khai giống nhau** khi đang cooldown, bị hạn chế theo tài khoản hay không có tài khoản; chính sách có thể dùng phản hồi throttle chung khi cần bảo vệ hạ tầng, nhưng không nên biến nó thành tín hiệu tồn tại tài khoản.

Đừng khóa tài khoản hoặc vô hiệu hóa phiên đăng nhập hợp lệ **chỉ vì có người yêu cầu gửi reset**. Một kẻ tấn công có thể cố ý gửi liên tục để gây từ chối dịch vụ cho nạn nhân. Quy trình reset phải được thiết kế độc lập với quyết định khóa tài khoản và trạng thái session.

## 4. Thông báo B: email hoặc kênh chứa hướng dẫn reset

Đây là **thông điệp giao nhiệm vụ nhạy cảm**. Một liên kết reset có token hợp lệ thường cho phép người sở hữu liên kết đặt mật khẩu mới, vì thế cần đối xử với nó như **một credential tạm thời**.

### 4.1. Cấu trúc thông điệp dễ hiểu và hạn chế phishing

Một email chất lượng nên có:

| Thành phần | Gợi ý | Lý do |
| --- | --- | --- |
| Sender | Địa chỉ/sender domain chính thức do tổ chức quản lý | Người nhận có thể nhận diện nguồn; vẫn cần cấu hình xác thực email |
| Subject | `Yêu cầu đặt lại mật khẩu` | Rõ mục đích, không tạo hoảng loạn |
| Lời mở đầu | “Chúng tôi nhận được yêu cầu đặt lại mật khẩu…” | Không khẳng định đã thay đổi |
| Hành động chính | Link HTTPS trỏ đến **đúng origin tin cậy** | Tránh redirect đến site giả |
| Hiệu lực | “Liên kết chỉ dùng một lần, có thời hạn …” | Đặt kỳ vọng đúng với TTL server |
| Không phải bạn? | “Bạn có thể bỏ qua email này; không cần trả lời” | Không khiến nạn nhân tự động khóa tài khoản |
| Hỗ trợ | Hướng dẫn tự mở ứng dụng/trang chính thức để nhận trợ giúp | Tránh ép người dùng gọi số không thể xác minh |
| Chân trang | Thông tin sản phẩm không nhạy cảm | Giúp phân biệt thư hệ thống |

**Mẫu email hướng dẫn, dùng domain giả cho bài học:**

```text
Tiêu đề: Yêu cầu đặt lại mật khẩu

Chúng tôi đã nhận được yêu cầu đặt lại mật khẩu cho tài khoản của bạn.

Để tiếp tục, hãy mở liên kết đặt lại mật khẩu trên tên miền
chính thức của dịch vụ. Liên kết chỉ dùng một lần và hết hạn
theo thời gian ghi trong thông báo này.

[Liên kết HTTPS được tạo riêng cho yêu cầu của bạn]

Nếu bạn không yêu cầu đặt lại mật khẩu, bạn có thể bỏ qua email này.
Mật khẩu của bạn chưa thay đổi chỉ vì có yêu cầu này.

Để được hỗ trợ, hãy tự mở ứng dụng hoặc website chính thức.
```

Trong thông điệp thật, dòng trong ngoặc vuông được thay bằng **liên kết reset an toàn**. Không gửi cho người dùng chuỗi `<token>` hoặc diễn giải đó là mã mẫu có thể dùng. Email có thể có bản text/plain và HTML; nếu dùng HTML, phần hiển thị link và đích link phải **cùng domain chính thức**, tránh nút có nhãn tin cậy nhưng dẫn sang domain khác.

### 4.2. Token reset phải có tính chất gì?

Một luồng reset an toàn không được dùng chính mật khẩu hiện tại, password hash, mã OTP thường trực hay định danh tài khoản dễ đoán làm reset token. Token nên:

1. Được tạo bởi **CSPRNG** với entropy đủ cao; ví dụ **32 byte ngẫu nhiên** là một lựa chọn minh họa có không gian tìm kiếm rất lớn.
2. Có **thời gian hết hạn ngắn** được server kiểm tra; ví dụ 15–30 phút là khoảng minh họa, cần chọn theo chính sách và khả năng giao thư, không có một TTL đúng cho mọi ứng dụng.
3. **Dùng một lần** và gắn với đúng tài khoản, mục đích `password_reset`, trạng thái và policy cần thiết.
4. Chỉ lưu **digest/HMAC của token** trong kho server (cùng TTL, account ID, trạng thái); tránh lưu token thô hoặc ghi vào audit/log.
5. Được **tiêu thụ nguyên tử** khi reset thành công, bảo vệ trước hai request đồng thời dùng cùng token.
6. Bị vô hiệu hóa theo chính sách khi reset hoàn tất, khi xuất hiện reset request mới, khi rủi ro cao hoặc khi tài khoản bị thay đổi trạng thái.

Vì token có entropy cao, lưu SHA-256 digest của token ngẫu nhiên là một phương án thường dùng cho lookup; HMAC với secret server có thể bổ sung rào cản nếu cần, nhưng không nên nhầm với password hashing: **mật khẩu người dùng có entropy thấp cần Argon2id/scrypt/bcrypt/PBKDF2 có cost; token ngẫu nhiên 256 bit không cần chạy password KDF nặng để phòng đoán**.

Không mã hóa token bằng Base64 rồi cho rằng đã giữ bí mật. **Base64URL chỉ là biểu diễn URL-safe**; tính bảo mật đến từ entropy, TTL, TLS, lưu digest, kiểm tra một lần và hạn chế rò rỉ.

### 4.3. Liên kết HTTPS và nguy cơ rò rỉ token

Nếu link reset mang token trên URL, token có thể vô tình xuất hiện ở log reverse proxy, lịch sử trình duyệt, công cụ analytics, referrer, screenshot, bộ theo dõi email hoặc trình quét link. Cần:

- Tạo URL từ **server-side canonical origin đã cấu hình**, không lấy hostname tùy ý từ header `Host`, `X-Forwarded-Host` hoặc tham số `redirect` của người gửi request; tránh *host header poisoning* và *open redirect*.
- Bắt buộc HTTPS; không truyền token qua HTTP hoặc endpoint của bên thứ ba.
- Trên trang reset: đặt chính sách **Referrer-Policy** chặt chẽ (thường `no-referrer`), loại analytics/third-party scripts/assets không thiết yếu và không tự nhúng token vào telemetry.
- **Redact token khỏi access log**, application log, error tracker và trace; bảo vệ cả hệ thống gửi email, queue/DLQ, backup.
- Đảm bảo link preview/email security scanner chỉ mở URL **không tự tiêu thụ token**; hành động đổi mật khẩu phải là bước người dùng chủ động gửi form hợp lệ bằng POST với xác minh server-side.
- Không đặt mật khẩu mới, OTP hoặc dữ liệu tài khoản nhạy cảm vào URL, kể cả query string.

Một thiết kế có thể dùng landing page GET để hiển thị form và chỉ đánh dấu token đã dùng sau một hành động POST thành công. Nhưng **không đủ chỉ chặn GET**: phải kiểm tra TTL, mục đích, token/CSRF theo ngữ cảnh, trạng thái tài khoản, giao dịch đồng thời và chống token bị dùng lại.

### 4.4. Email không phải chứng cứ về danh tính tuyệt đối

Email là kênh khôi phục phổ biến nhưng có thể bị truy cập trái phép, bị chuyển tiếp tự động hoặc bị lộ trên thiết bị dùng chung. SPF, DKIM và DMARC giúp giảm giả mạo người gửi **khi cấu hình/áp dụng phù hợp**, nhưng không biến mọi email nhận được thành hoàn toàn đáng tin và không chống được tất cả dạng phishing.

Với tài khoản nhạy cảm, cân nhắc thêm **yếu tố xác minh độc lập** hoặc chính sách recovery mạnh hơn. Không tự động coi việc một người đọc được email reset là đủ để vượt qua mọi bảo vệ nếu mô hình đe dọa yêu cầu assurance cao hơn.

## 5. Thông báo C: mật khẩu đã thực sự được thay đổi

**Thông báo bảo mật sau khi reset thành công** nên được tạo **sau khi transaction đổi mật khẩu đã commit**. Đây là cảnh báo để người dùng nhận diện thay đổi bất thường và tìm kênh trợ giúp nếu không phải họ.

### 5.1. Nội dung được khuyến nghị

```text
Tiêu đề: Mật khẩu tài khoản của bạn đã được thay đổi

Mật khẩu của tài khoản đã được đặt lại thành công.
Thời gian: [thời gian chính xác, kèm múi giờ]

Nếu chính bạn thực hiện thay đổi này, không cần làm gì thêm.

Nếu bạn không thực hiện, hãy mở ứng dụng hoặc website chính thức
để bảo vệ tài khoản, kiểm tra các phiên đang đăng nhập,
và sử dụng kênh hỗ trợ bảo mật của dịch vụ.

Vì lý do an toàn, thông báo này không chứa mật khẩu mới
hoặc liên kết đặt lại mật khẩu có token.
```

Thông báo có thể bổ sung tên thiết bị/vùng đăng nhập ở mức **đủ hữu ích nhưng không suy diễn quá mức**; dữ liệu IP/geo có thể sai do VPN, proxy, mạng di động. Không phơi bày địa chỉ IP đầy đủ, vị trí chính xác hay email khác chỉ vì muốn “tăng chi tiết”.

### 5.2. Gửi tới kênh nào?

Ưu tiên **kênh liên hệ đã được xác minh và gắn với tài khoản trước thời điểm reset** theo chính sách. Nếu hệ thống vừa cho đổi email/điện thoại đồng thời với reset, cần quy trình an toàn cho thay đổi kênh liên hệ; không cho kẻ kiểm soát một link reset tự động **đổi luôn kênh nhận cảnh báo** mà không có kiểm soát riêng.

Với tài khoản có nhiều kênh độc lập đã xác minh, có thể cân nhắc gửi cảnh báo đến **kênh thứ hai** để giảm phụ thuộc vào mailbox có thể đã bị chiếm. Tuy nhiên cần cân nhắc bảo mật, riêng tư và độ tin cậy của từng kênh; gửi tràn lan sang số điện thoại/emails không xác minh có thể gây lộ danh tính hoặc spam.

### 5.3. Liên quan tới session và token sau reset

Chính sách reset phải quy định rõ việc **thu hồi các session/refresh token đang hoạt động** và yêu cầu đăng nhập lại ở các thiết bị khác hay không. Với nhiều ứng dụng, thu hồi session hiện tại là một biện pháp an toàn quan trọng sau khi khôi phục tài khoản. Nếu thu hồi, thông báo có thể nói “Bạn có thể cần đăng nhập lại trên các thiết bị”.

Đừng khẳng định “Đã đăng xuất khỏi tất cả thiết bị” nếu chưa thực sự hoàn tất thao tác thu hồi tại các session store liên quan. Tương tự, việc reset mật khẩu không nhất thiết vô hiệu hóa mọi **passkey, OAuth token hoặc thiết bị tin cậy**; cần mô tả theo đúng chính sách từng phương thức và trạng thái thực tế.

## 6. Trường hợp không gửi hoặc không hiển thị gì?

Quyết định **không gửi notification** cũng phải có lý do được thiết kế trước.

| Tình huống | Phản hồi hiển thị | Sự kiện/kênh gửi nội bộ |
| --- | --- | --- |
| Identifier không tương ứng tài khoản | Cùng thông điệp trung tính | Không tạo token cho identifier không có tài khoản; audit có kiểm soát |
| Tài khoản tồn tại, đủ điều kiện | Cùng thông điệp trung tính | Tạo token và gửi hướng dẫn qua kênh đã xác minh |
| Bị cooldown vì vừa gửi gần đây | Không tiết lộ trạng thái tài khoản | Hạn chế hoặc gộp thông báo theo chính sách |
| Provider email tạm lỗi | Không hứa thư đã đến | Durable outbox và retry/alert; không log link thô |
| Token reset hết hạn | “Liên kết không hợp lệ hoặc đã hết hạn” | Cho yêu cầu mới; không tiết lộ tài khoản qua URL |
| Token đã dùng | Phản hồi từ chối tương tự | Không tái phát token/không đổi mật khẩu lần nữa |
| Reset thành công | Trang thành công sau khi DB commit | Gửi cảnh báo reset thành công, audit và xử lý session |
| Reset bị lỗi trước commit | Trang báo lỗi an toàn/cho thử lại | **Không** gửi cảnh báo “mật khẩu đã thay đổi” |
| Mailbox có dấu hiệu bị chiếm | Thực thi chính sách rủi ro cao | Có thể cần kênh recovery độc lập và hỗ trợ đã xác minh |

Nếu email giao chậm, người dùng có thể nhận link hết hạn. Trang đích cần phản hồi rõ và hỗ trợ yêu cầu mới, **không tự kéo dài TTL** theo thời điểm email đến vì dễ khiến chính sách bảo mật khó dự đoán.

Một ứng dụng chỉ có thể biết message đã được mail provider **chấp nhận để xử lý**, không thể mặc định chứng minh người dùng đã nhận hoặc đọc thư. Vì vậy phân biệt `queued`, `provider_accepted`, `delivery_confirmed` (nếu được provider hỗ trợ) và `read` (thường không đáng tin, có vấn đề riêng tư).

## 7. Thiết kế payload thông báo: allowlist và quyền truy cập

Mỗi loại thông báo cần **schema riêng**, không tái sử dụng một JSON toàn bộ thông tin reset rồi “hy vọng template không in hết”.

| Trường | Email chứa reset link | Cảnh báo sau đổi mật khẩu | Audit event |
| --- | --- | --- | --- |
| Account reference nội bộ | Chỉ dùng định tuyến trong hệ thống | Chỉ dùng định tuyến | Có thể có theo quyền |
| Email/phone đích | Có, để giao cho provider tin cậy | Có, theo chính sách | Tránh raw nếu không cần |
| Reset URL chứa token | **Có, chỉ trong payload bảo mật phục vụ gửi** | **Không** | **Không bao giờ** |
| Token digest/DB ID | Không cần | Không | Chỉ dùng opaque reference khi thực sự cần |
| Mật khẩu mới hoặc cũ | **Không** | **Không** | **Không** |
| Password hash (PHC/bcrypt) | **Không** | **Không** | **Không** |
| Challenge expiry | Có, nếu nội dung nêu hạn | Không cần | Có thể có dạng metadata an toàn |
| Thời gian đổi mật khẩu | Chưa đổi | **Có, sau commit** | Có |
| Session revocation outcome | Không | Chỉ nói đúng trạng thái | Có thể có event riêng |
| Correlation/event ID | Có thể dùng ID không bí mật | Có thể dùng ID không bí mật | **Có** để truy vết |

**Không dùng một template logging chung cho cả mail payload và audit.** Link reset có thể cần xuất hiện trong mail gửi qua kênh được kiểm soát nhưng không được trôi sang **log, APM, trace, DLQ có quyền đọc rộng, hệ thống analytics** hoặc các API hỗ trợ khách hàng.

### 7.1. Tránh chèn nội dung do người yêu cầu kiểm soát

Không tin tên hiển thị, tên công ty, query parameter, header `Host`, `redirect`, user-agent hoặc “custom message” do người gửi yêu cầu reset nhập vào. Nếu nội dung đó được đưa thẳng vào email, kẻ tấn công có thể biến thông báo chính thức thành nơi phát tán link phishing, HTML hoặc log injection.

- Chỉ chèn trường trong **allowlist**, giới hạn kích thước và escape đúng theo HTML/text context.
- Dùng **origin reset cấu hình server-side**, không xây liên kết từ dữ liệu client.
- Không thêm nút/link ngoài domain chính thức do đối phương cung cấp.
- Với HTML mail, có **plain-text alternative**, ngôn ngữ phù hợp, tránh hình ảnh tracking không cần thiết.
- Template ID và version phải do server lựa chọn; không nhận HTML template tùy ý từ request công khai.

## 8. Ví dụ Python: tách reset mail, security notice và audit metadata

Mục đích của ví dụ là **minh họa ranh giới dữ liệu** và cách tạo token ngẫu nhiên, không phải một hệ thống reset hoàn chỉnh. Ví dụ không kết nối mail provider hay database thật, không chạy KDF hoặc xác thực session; các thao tác này phải dùng thư viện, transaction và chính sách bảo mật của ứng dụng.

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from urllib.parse import urlencode

# Chỉ domain mẫu. Production phải dùng origin HTTPS được cấu hình, tin cậy.
RESET_ORIGIN = "https://accounts.example.invalid"
RESET_TTL = timedelta(minutes=20)  # Tham số minh họa, cần chốt policy.


@dataclass(repr=False)
class ResetInstruction:
    """Payload nhạy cảm: chỉ đi qua mail sender đã được ủy quyền."""
    recipient: str = field(repr=False)
    subject: str = "Yêu cầu đặt lại mật khẩu"
    reset_url: str = field(default="", repr=False)
    expires_at: datetime | None = None


@dataclass(frozen=True)
class ResetChallengeRecord:
    """Metadata lưu trong DB; KHÔNG chứa token rõ hoặc email."""
    account_id: str
    token_digest: bytes
    expires_at: datetime
    purpose: str = "password_reset"


def issue_reset_challenge(account_id: str, recipient: str):
    # Phải được gọi chỉ sau khi kiểm tra quyền/cooldown và kênh đã xác minh.
    raw_token = secrets.token_urlsafe(32)  # 32 byte random, biểu diễn URL-safe.
    token_digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    expiry = datetime.now(timezone.utc) + RESET_TTL

    record = ResetChallengeRecord(account_id, token_digest, expiry)
    reset_url = RESET_ORIGIN + "/reset?" + urlencode({"token": raw_token})
    email = ResetInstruction(
        recipient=recipient,
        reset_url=reset_url,
        expires_at=expiry,
    )
    # raw_token/reset_url chỉ được đưa vào mail payload bí mật.
    # DB lưu digest/TTL/metadata, KHÔNG lưu raw_token.
    return record, email


def make_reset_completed_notice(occurred_at: datetime) -> dict:
    """Nội dung cảnh báo sau khi password hash mới đã được commit."""
    return {
        "template": "password-reset-completed-v1",
        "subject": "Mật khẩu tài khoản của bạn đã được thay đổi",
        "changed_at_utc": occurred_at.astimezone(timezone.utc).isoformat(),
        "has_reset_token": False,
    }


def make_audit_event(event_type: str, flow_id: str) -> dict:
    # Không nhận thông tin URL/email từ payload gửi đi.
    allowed = {
        "auth.reset.instructions.queued",
        "auth.reset.password.changed",
        "auth.reset.notice.queued",
    }
    if event_type not in allowed:
        raise ValueError("Loại event không hợp lệ")
    return {
        "event_type": event_type,
        "flow_id": flow_id,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }
```

Trong thực tế, cần tạo **record trong transaction** gắn với tài khoản, lập kế hoạch gửi qua outbox (có kiểm soát bí mật), và **xác minh token** bằng digest/HMAC theo chính sách. Không serialize thẳng đối tượng `ResetInstruction` vào một log có quyền đọc rộng; `repr=False` chỉ giúp giảm rủi ro in ngẫu nhiên và **không phải biện pháp bảo mật đầy đủ**. Nếu ghi reset URL vào một queue, queue đó cũng trở thành kho chứa credential tạm thời và cần mã hóa/quyền truy cập/TTL chặt chẽ.

### 8.1. Kiểm tra rằng email hoàn tất không chứa token

```python
from datetime import datetime, timezone

record, instruction = issue_reset_challenge(
    "demo-account-01",
    "demo@example.invalid",  # Địa chỉ giả, không gửi email thật.
)

assert len(record.token_digest) == 32
assert record.purpose == "password_reset"
assert instruction.reset_url.startswith(RESET_ORIGIN + "/reset?")

completed = make_reset_completed_notice(datetime.now(timezone.utc))
assert completed["has_reset_token"] is False
assert "reset_url" not in completed
assert "token" not in completed

audit = make_audit_event("auth.reset.notice.queued", "demo-flow-id")
assert "reset_url" not in audit
assert "password" not in audit
```

Đây là **kiểm tra cấu trúc mẫu**, không phải kiểm thử bảo mật đầy đủ. Cần thêm thử nghiệm bảo đảm link reset không xuất hiện trong HTTP access log, error tracker, analytics, outbox debug, retry/DLQ và email preview ngoài phạm vi được ủy quyền.

### 8.2. Token được kiểm chứng trong transaction, không chỉ bằng một lệnh `if`

Một quy trình kiểm chứng/giao dịch có thể trình bày bằng mã giả:

```text
POST /reset/complete
  candidate_token = input token
  new_password = input password

  validate input size and policy
  digest = SHA256(candidate_token)
  begin transaction
    find challenge by digest and purpose=password_reset
    lock challenge row / use atomic conditional update
    if not found, expired, used, revoked or account not eligible:
        rollback; return generic invalid/expired response

    password_hash = Argon2id(new_password, fresh_salt, approved_cost)
    update account password_hash
    mark challenge consumed and revoke conflicting reset tokens
    record session revocation intent according to policy
    append audit and "reset completed" notification intent to outbox
  commit

  show success only after commit
  deliver security notice asynchronously without reset token
```

**Không tạo hash mới bằng SHA-256 trực tiếp của mật khẩu**. Với mật khẩu do người dùng chọn, phải dùng password KDF được phê duyệt như Argon2id (hoặc bcrypt, scrypt, PBKDF2 theo ràng buộc áp dụng), salt riêng và chi phí được benchmark. Cập nhật mật khẩu, tiêu thụ token và bản ghi ý định gửi cảnh báo cần được phối hợp **nguyên tử hoặc có kế hoạch phục hồi lỗi** để tránh trạng thái “đã đổi nhưng token còn dùng lại được”.

Không dùng thời điểm `notification sent` làm chứng cứ token đã được tiêu thụ; trạng thái an toàn thực tế nằm ở **database và giao dịch thay đổi thông tin xác thực**.

## 9. Pipeline gửi thông báo đáng tin cậy

Với email/SMS/push, việc gọi `send()` không chứng minh người dùng đã nhận nội dung. Hệ thống gửi có thể bị timeout, giao trùng, giao trễ hoặc provider nhận nhưng không chuyển tới hộp thư.

### 9.1. Outbox, retry và idempotency

```mermaid
flowchart LR
    A["Reset service"] --> B["DB transaction/outbox"]
    B --> C["Notification worker"]
    C --> D["Email/SMS provider"]
    C --> E["Retry, backoff, deadline"]
    E --> C
    C --> F["Audit trạng thái gửi đã làm sạch"]
    D --> G["Recipient inbox/device"]
```

Các nguyên tắc:

1. **Outbox/queue** lưu *ý định gửi* bền vững theo mức bảo đảm được phê duyệt; reset completion alert nên được tạo sau hoặc đồng bộ với transaction thay đổi credential.
2. Mỗi notification có **ID/idempotency key riêng**; khi provider timeout hoặc ACK thất lạc, retry có thể giao trùng — không tự giả định exactly-once.
3. Retry có **backoff**, giới hạn số lần, deadline và dead-letter handling có kiểm soát; không retry vô hạn trong request web.
4. Thông báo B chứa link reset nhạy cảm, nên outbox/queue/DLQ phải có quyền truy cập tối thiểu, mã hóa và TTL **không dài quá mức cần thiết**. Hạn chế sao chép toàn bộ payload sang log.
5. Nếu link đã **hết hạn trước khi mail được gửi**, worker nên kiểm tra trạng thái và bỏ gửi hoặc tạo lại theo quy trình được phê duyệt; **không tự kéo dài TTL của token cũ**.
6. Cảnh báo C sau reset không chứa token; nếu gửi trùng, email vẫn an toàn hơn link reset, nhưng vẫn gây phiền và có thể kích hoạt support — cần dedup.

### 9.2. Provider accepted khác delivered

| Trạng thái | Cách diễn giải đúng |
| --- | --- |
| `queued` | Công việc gửi được ghi vào queue/outbox |
| `attempted` | Worker đã gọi provider |
| `accepted_by_provider` | Provider nhận request, **không bảo đảm inbox đã nhận** |
| `delivery_failed` | Provider báo lỗi hoặc hết retry |
| `delivered` nếu provider có bằng chứng | Có tín hiệu giao tới đích theo khả năng provider, **không chứng minh người dùng đã đọc** |

Không trình bày `accepted_by_provider` thành “email đã chắc chắn đến” trong UI. Open tracking pixel/read receipt thường không đáng tin và tạo thêm rủi ro riêng tư; thông báo reset không cần theo dõi việc người dùng mở thư trừ khi có nhu cầu chính đáng được đánh giá.

### 9.3. Cảnh báo nếu pipeline bất thường

Theo dõi tỷ lệ queueing thất bại, latency từ yêu cầu tới provider, email bounce, số lần retry, backlog, độ tuổi message, tỷ lệ token hết hạn trước giao và event `reset completed` không có corresponding notice intent. Phân quyền dashboard: các chỉ số tổng hợp thường đủ cho vận hành; chi tiết recipient/token không nên xuất hiện ở dashboard công khai.

## 10. Thông báo, audit và chống abuse

Audit bảo mật cần phản ánh **chính xác diễn biến**, nhưng không nhân bản link reset.

| Audit event gợi ý | Ý nghĩa | Trường được lưu |
| --- | --- | --- |
| `auth.reset.request.accepted` | Form tiếp nhận request ở tầng API, **không đồng nghĩa tài khoản tồn tại** | Flow ID, timestamp, policy decision |
| `auth.reset.instructions.queued` | Có ý định gửi hướng dẫn cho tài khoản đủ điều kiện | Opaque account ref, notification ID, không có URL |
| `auth.reset.instructions.provider_accepted` | Provider chấp nhận request gửi | Provider message ref đã được kiểm soát, trạng thái |
| `auth.reset.token.rejected` | Token sai/hết hạn/dùng lại | Lý do nội bộ dạng enum, không lưu token thô |
| `auth.reset.password.changed` | Password hash mới đã được commit | Account ref, flow ID, policy/algorithm version |
| `auth.reset.sessions.revoked` | Các session bị thu hồi theo policy | Outcome và số lượng/chỉ số, không có token session |
| `auth.reset.notice.queued` | Có ý định gửi cảnh báo sau reset | Notification ID, kênh, template version |
| `auth.reset.delivery_failed` | Gửi thất bại sau retry hoặc theo policy | Loại thông báo, error category, không có payload bí mật |

Để phát hiện abuse, kết hợp:

- Số request reset theo **identifier giả danh** bằng keyed HMAC khi thích hợp, theo nguồn mạng từ proxy tin cậy và theo thiết bị/flow.
- Tỷ lệ request so với reset thành công; lưu ý **nhiều yêu cầu không đồng nghĩa tài khoản bị xâm nhập**.
- Tỷ lệ gửi bị bounce, liên kết hết hạn, token bị từ chối và số lần gửi lặp.
- Chênh lệch nhiều lần request từ một nguồn đến nhiều identifier: tín hiệu *spraying* hoặc spam nhắm mục tiêu.
- Khả năng lộ DB/email provider và các truy cập bất thường vào hạ tầng mail/queue/outbox.

**Không log:** mật khẩu cũ/mới, PHC Argon2id, bcrypt/PBKDF2 verifier, token reset/digest nếu không cần, OTP, cookie, Authorization header, toàn bộ request/response và raw email payload. Event mang account/recipient reference vẫn là dữ liệu có thể liên kết cá nhân, phải áp dụng quyền truy cập và retention phù hợp.

### 10.1. Hai loại tấn công cần phân biệt

**Online abuse:** bot gọi form reset để spam, liệt kê account hoặc dò token qua API. Rate limiting, anti-bot, TTL/token entropy, thông điệp chung và audit giúp phòng vệ.

**Offline guessing:** nếu DB password hash bị sao chép, kẻ tấn công có thể thử mật khẩu trên máy riêng, **không xuất hiện request reset**. Vì vậy notification reset **không thay thế** Argon2id/bcrypt/scrypt/PBKDF2 với cost phù hợp, salt riêng và bảo vệ DB/backup.

## 11. Phân biệt kênh email, SMS, push và thông báo trong ứng dụng

| Kênh | Điểm mạnh | Hạn chế/rủi ro | Cách sử dụng phù hợp |
| --- | --- | --- | --- |
| Email đã xác minh | Rộng rãi, truyền link được | Mailbox compromise, forwarding, phishing, link scanners, delay | Hướng dẫn reset và cảnh báo thay đổi theo chính sách |
| SMS | Đến số điện thoại đã xác minh, dễ nhận | SIM swap, chuyển số, interception, độ tin cậy/chi phí | Chỉ chọn khi policy cho phép, giới hạn dữ liệu nhạy cảm |
| Push tới thiết bị tin cậy | Có thể cảnh báo ngoài hộp thư | Thiết bị mất/compromised, push payload hiện trên lock screen | Cảnh báo ngắn, mở app chính thức để xem chi tiết |
| In-app sau xác thực | Có thể hiển thị trạng thái an toàn và chi tiết hợp lý | Không hữu ích khi người dùng đang bị khóa tài khoản | Lịch sử bảo mật, hướng dẫn tự kiểm tra các phiên |
| Hỗ trợ thủ công | Hỗ trợ trường hợp mất kênh khôi phục | Social engineering, xác minh danh tính khó | Quy trình riêng với kiểm soát rủi ro cao, audit |

**SMS không phải mặc định là một yếu tố khôi phục mạnh**: rủi ro chuyển SIM, mất số và thiết bị dùng chung phải được cân nhắc. Đối với hệ thống yêu cầu mức bảo đảm cao, quyết định dùng kênh nào phụ thuộc vào tiêu chuẩn và threat model áp dụng.

### 11.1. Push notification trên màn hình khóa

Push có thể bị đọc khi thiết bị khóa hoặc xuất hiện trong bản sao notification của hệ điều hành. Nội dung nên giới hạn “Có hoạt động bảo mật liên quan tới tài khoản” hoặc “Mật khẩu đã thay đổi”, tránh in email đầy đủ, địa chỉ chính xác, OTP hay token. Khi nhấn, mở màn hình chính thức trong app và yêu cầu xác thực bổ sung nếu cần để xem thông tin chi tiết.

## 12. Trường hợp đặc biệt dễ bị bỏ sót

### 12.1. Nhiều yêu cầu reset sát nhau

Nếu người dùng nhấn “Gửi lại” ba lần, họ có thể nhận ba email và không biết link nào còn dùng được. Chính sách nên xác định rõ:

- Chỉ một token reset đang hoạt động tại một thời điểm, **hoặc** cho phép một số token đồng thời nhưng tiêu thụ/vô hiệu hóa nhất quán.
- Có cooldown/giới hạn gửi lại và thông điệp giải thích phù hợp.
- Email có thể đến sai thứ tự; giao diện khi gặp link cũ cần hiển thị **lỗi hết hạn/không còn hợp lệ** và cho request mới.
- Token đã dùng **không được hồi sinh** khi email bị retry hoặc khi worker gửi lại message.

### 12.2. Email đến sau khi mật khẩu đã đổi

Một email chứa reset link có thể bị provider giữ lâu. Khi đó link cần **không còn quyền** nếu phiên reset đã thành công hoặc token đã bị thu hồi. Gửi chậm không làm server tự mở rộng hạn dùng. Nếu người dùng nhận được cả hướng dẫn cũ lẫn cảnh báo thay đổi, nội dung cần đủ rõ để tránh họ hiểu nhầm đó là “mật khẩu bị đổi lần nữa”.

### 12.3. Email liên hệ vừa được đổi

Nếu kẻ tấn công chiếm một phiên và thay đổi kênh email trước reset, chỉ gửi cảnh báo đến địa chỉ mới có thể che giấu hành vi khỏi chủ tài khoản. Nên có **quy trình thay đổi kênh liên hệ riêng**, xác minh kênh mới, cân nhắc cảnh báo tới kênh cũ còn tin cậy và chính sách trì hoãn/kiểm tra bổ sung trong trường hợp rủi ro cao.

**Không** cố gửi thông báo đến một địa chỉ cũ không còn thuộc người dùng nếu thông tin đã lỗi thời; các lựa chọn cần dựa vào trạng thái xác minh, yêu cầu riêng tư và chính sách retention.

### 12.4. Tài khoản SSO/passwordless

Tài khoản chỉ đăng nhập qua nhà cung cấp danh tính hoặc passkey có thể **không có mật khẩu cục bộ để reset**. Form khôi phục phải tránh tiết lộ phương thức đăng nhập của một identifier chưa xác thực. Người dùng đã xác minh có thể được hướng dẫn tới kênh khôi phục của IdP/phương thức tương ứng; không tự tạo mật khẩu cục bộ chỉ vì có yêu cầu reset công khai.

### 12.5. Support ticket và email bị chuyển tiếp

Một liên kết reset được chuyển tiếp tới support chat, issue tracker hoặc email group trở thành credential có thể bị nhiều người đọc. Nhân viên hỗ trợ không nên yêu cầu khách hàng **chuyển tiếp reset URL, OTP, password hoặc session token** để xử lý sự cố. Hỗ trợ nên xác minh bằng quy trình riêng, không tự đăng nhập thay người dùng bằng token khôi phục.

## 13. Kiểm thử end-to-end và tiêu chí an toàn

| Kịch bản | UI/email mong đợi | Bất biến bảo mật cần kiểm tra |
| --- | --- | --- |
| Identifier tồn tại, đủ điều kiện | UI chung, email hướng dẫn | Token chỉ tới kênh đã xác minh |
| Identifier không tồn tại | **Cùng UI chung** | Không tạo token; API không tiết lộ danh sách account |
| Request bị cooldown | UI không tiết lộ tài khoản | Không spam và không tạo vô hạn token |
| Token sai/hết hạn | Báo link không còn hợp lệ, cho yêu cầu mới | Không thay hash và không gửi “đã đổi mật khẩu” |
| Link được scanner GET | Hiển thị/kiểm tra an toàn | Không tự tiêu thụ token hoặc đổi mật khẩu |
| Token dùng lại sau reset | Báo không hợp lệ | Password hash chỉ được thay ở request đầu hợp lệ |
| Hai request POST đồng thời cùng token | Một giao dịch hoàn tất theo policy | Chống double-use, một lần consume nguyên tử |
| Mật khẩu mới không đạt chính sách | Thông báo nhập lại | Không consume token nếu chính sách/transaction thất bại |
| Reset thành công | UI thành công, cảnh báo sau commit | Hash KDF+salt mới, token used/revoked, session policy |
| DB transaction thất bại | Thông báo lỗi chung an toàn | **Không** phát `reset completed` giả |
| Provider email lỗi | UI không hứa mail đã tới | Retry/alert/outbox, không log link nhạy cảm |
| Mail đến trễ hoặc sai thứ tự | Nội dung phù hợp trạng thái khi mở | TTL của token không tự kéo dài |
| HTML email có link bên thứ ba | Phải bị chặn trong template | URL reset chỉ thuộc origin tin cậy |
| Header Host do đối phương cung cấp | Không ảnh hưởng link reset | Không có host header poisoning |
| Queue/DLQ/trace bị đọc ngoài ý muốn | Không có bí mật trong audit/trace | Outbox chứa URL phải có quyền và bảo vệ riêng |
| User thay email + reset gần nhau | Thông báo theo policy kênh đã xác minh | Không tự che giấu sự kiện khỏi kênh bảo mật còn tin cậy |

### 13.1. Test không rò rỉ token qua phụ trợ

Trên môi trường thử nghiệm dùng dữ liệu giả, đi qua toàn bộ chuỗi: web gateway → reset service → DB → outbox → worker → provider sandbox → audit/trace/error tracker. Kiểm tra **token thô, reset URL, mật khẩu, PHC hash** có xuất hiện trong access log, metrics tags, analytics event hoặc exception message hay không. Cần thực hiện cả nhánh lỗi và retry, vì nhiều rò rỉ chỉ xuất hiện khi provider bị timeout hoặc code debug bật.

Tránh kiểm thử bằng hộp thư người dùng thật hoặc gửi lượng lớn email gây gián đoạn. Nếu cần đo hiệu năng/khả năng chống abuse, sử dụng sandbox/recipient được cấp phép và rate limits an toàn.

### 13.2. Test ngữ nghĩa sau transaction

Sau khi request reset thành công, kiểm tra:

```text
password_hash_updated             == true
reset_token_can_be_reused          == false
reset_completion_intent_persisted  == true
plaintext_password_in_audit        == false
reset_token_in_completion_notice   == false
```

Nếu hệ thống cho phép gửi thông báo bất đồng bộ, `reset_completion_intent_persisted` khác với “email đã được nhận”. Test nên có **timeout và kiểm tra retry** thay vì kết luận thất bại khi chưa thấy email ngay lập tức.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Người dùng yêu cầu reset nghĩa là mật khẩu đã đổi.” | Yêu cầu chỉ khởi tạo quy trình; chỉ sau commit mới có reset thành công. |
| “Báo email tồn tại giúp UX tốt hơn.” | Với form công khai, nó tạo nguy cơ account enumeration. |
| “Chỉ email có tài khoản mới cần nhận response thành công.” | UI công khai nên có contract phản hồi trung tính và kiểm soát timing. |
| “Reset link gửi email là vô hại vì không có mật khẩu.” | Link có token hợp lệ thường là credential khôi phục có quyền cao. |
| “Base64URL đã mã hóa bí mật.” | Base64URL chỉ là encoding; cần entropy/TTL/one-time/TLS. |
| “Token nên được lưu cùng password hash.” | Token reset là credential tạm riêng, lưu digest và metadata có TTL. |
| “Nhấn vào link là tiêu thụ token.” | Email scanner có thể mở GET; hành động dùng token nên là POST chủ động, kiểm tra nguyên tử. |
| “Đã dùng HTTPS thì token không thể xuất hiện trong log.” | Query URL có thể bị access log/trace/analytics ghi lại nếu không redact. |
| “Gửi mail provider trả 200 nghĩa người dùng đã đọc.” | Provider accepted không đồng nghĩa delivered hoặc read. |
| “Gửi thành công cảnh báo trước DB commit là được.” | Có thể báo giả khi transaction rollback; cần ràng buộc theo commit/outbox. |
| “Thông báo sau reset nên đính kèm link reset lần nữa.” | Cảnh báo sau thay đổi không cần token và phải tránh tạo thêm đường chiếm quyền. |
| “User yêu cầu nhiều lần thì khóa luôn tài khoản.” | Có thể bị lạm dụng gây DoS; giới hạn yêu cầu/sending thay vì khóa người dùng vô cớ. |
| “Cứ có email là đủ xác minh recovery ở mọi mức rủi ro.” | Mailbox có thể bị chiếm; hệ thống nhạy cảm có thể cần assurance bổ sung. |
| “Audit cần giữ toàn bộ mail payload để điều tra.” | Token, recipient và thông tin nhạy cảm phải được kiểm soát, tách audit metadata khỏi nội dung gửi. |
| “Reset mật khẩu tự động thu hồi mọi passkey/token.” | Các phương thức khác nhau; chỉ thông báo trạng thái thu hồi đã thực sự xảy ra. |

## 15. Bài tập thực hành và lời giải

### Bài 1 — Thông điệp công khai

**Đề:** Form quên mật khẩu nhận hai email: một có tài khoản, một không. API trả `"Không tìm thấy tài khoản"` ở trường hợp thứ hai. Cần thay đổi gì?

**Lời giải:** Trả **cùng một thông điệp trung tính** cho cả hai trường hợp, không tiết lộ tài khoản tồn tại. Đưa sending sang worker phù hợp, áp dụng rate limit/cooldown và đánh giá rò rỉ thời gian giữa hai nhánh.

### Bài 2 — Phân biệt hai loại email

**Đề:** Sau khi tạo token reset, hệ thống gửi email “Mật khẩu của bạn đã được đổi thành công!”. Tác hại chính là gì?

**Lời giải:** Thông báo **không đúng trạng thái**; mới có yêu cầu và token, chưa cập nhật password hash. Email lúc này phải nói “Có yêu cầu đặt lại mật khẩu” và hướng dẫn thao tác; chỉ gửi “Đã thay đổi” sau transaction commit.

### Bài 3 — Token ở đâu được phép xuất hiện?

**Đề:** Một notification worker ghi cả `reset_url` vào application log để “gỡ lỗi nhanh”. Điều này có an toàn không?

**Lời giải:** Không. Reset URL thường chứa token có quyền cao; log có thể được nhiều người đọc và giữ lâu hơn TTL. Chỉ chuyển token/link trong mail payload bảo vệ chặt, không xuất vào audit/APM/trace; log ID thông báo và trạng thái đã làm sạch.

### Bài 4 — Email scanner mở link

**Đề:** Provider bảo mật email tự truy cập URL qua GET trước khi người dùng đọc thư. Ứng dụng lại đánh dấu token đã dùng ngay khi GET. Hậu quả và sửa thế nào?

**Lời giải:** Token có thể bị tiêu thụ bởi scanner, khiến người dùng không reset được. GET nên hiển thị trang/form an toàn, không đổi trạng thái thông tin xác thực. Bước POST do người dùng thực hiện kiểm tra TTL, quyền và consume nguyên tử khi đổi mật khẩu thành công.

### Bài 5 — Reset đồng thời

**Đề:** Hai request POST gần như đồng thời cùng token, cả hai đều thấy `used=false` trước khi đặt hash. Làm sao bảo đảm token dùng một lần?

**Lời giải:** Cần transaction/locking hoặc conditional update **nguyên tử**, gắn việc tiêu thụ token với thay đổi password hash. Không dựa vào hai câu lệnh `SELECT` rồi `UPDATE` không có bảo vệ concurrency.

### Bài 6 — Provider trả thành công

**Đề:** API gửi email nhận HTTP 202 từ provider. UI hiển thị “Thư đã đến hộp thư của bạn”. Đúng không?

**Lời giải:** Không. HTTP 202/accepted thường chỉ nói provider đã nhận công việc. Phản hồi công khai cần trung tính; nội bộ phân biệt queued, accepted, delivered nếu có xác nhận phù hợp và không khẳng định người dùng đã đọc.

### Bài 7 — Thông báo sau đổi mật khẩu

**Đề:** Một người nhận email cảnh báo đổi mật khẩu mà không hề làm gì. Họ nên được hướng dẫn ra sao?

**Lời giải:** Hướng dẫn mở ứng dụng/trang chính thức **bằng cách tự điều hướng**, kiểm tra phiên và phương thức xác thực, sử dụng quy trình bảo vệ/khôi phục tài khoản và hỗ trợ bảo mật đã xác minh. Không yêu cầu trả lời email bằng mật khẩu/OTP, không gửi link token reset mới trong cảnh báo.

### Bài 8 — Tấn công spam reset

**Đề:** Kẻ xấu gọi form mỗi giây cho một địa chỉ hợp lệ. Đội sản phẩm định khóa tài khoản mỗi khi đạt 5 email reset. Phản biện?

**Lời giải:** Kẻ tấn công có thể cố ý khóa tài khoản của nạn nhân. Nên dùng rate limits/cooldown, kiểm soát token và sending, đánh giá risk-based friction và audit, không khóa người dùng chỉ do có yêu cầu reset chưa được xác minh.

### Bài 9 — Link chứa domain do client nhập

**Đề:** Ứng dụng xây URL reset từ header `Host` hoặc query `return_to`. Một request ác ý có thể ảnh hưởng gì?

**Lời giải:** Có nguy cơ tạo email chính thức chứa link tới domain giả (*host header poisoning/open redirect*), làm lộ token hoặc dẫn người dùng sang site phishing. Chỉ dùng **origin HTTPS đã cố định trong cấu hình server**, allowlist đích nếu có redirect được phê duyệt.

### Bài 10 — Audit offline leak và thông báo reset

**Đề:** DB bcrypt hash bị sao chép nhưng không có yêu cầu reset hay đăng nhập thất bại. Có thể kết luận không có kẻ thử mật khẩu?

**Lời giải:** Không. Đối phương có thể dò đoán **ngoại tuyến** với hash đã lấy mà không đi qua API. Cần bảo vệ và audit DB/backup, KDF/cost/salt đúng, MFA và quy trình ứng phó sự cố; notification reset không giám sát được mọi kiểu tấn công mật khẩu.

## 16. Checklist triển khai và tiêu chí hoàn thành

- [ ] Đã phân biệt rõ **response nhận yêu cầu**, **hướng dẫn có token** và **cảnh báo sau commit**.
- [ ] UI công khai trả thông điệp không tiết lộ tài khoản, trạng thái khóa, email đã che một phần hoặc kết quả gửi riêng.
- [ ] Đã phân tích timing/account enumeration; gửi mail bất đồng bộ và giới hạn thử/reset để giảm abuse.
- [ ] Token reset có entropy cao từ CSPRNG, TTL ngắn hợp lý, lưu digest, một lần dùng, gắn tài khoản và mục đích.
- [ ] Link reset chỉ về origin HTTPS tin cậy, không nhận host/redirect tùy ý từ request.
- [ ] Trang reset hạn chế referrer/analytics/third-party assets; GET/link scanner không tự tiêu thụ token.
- [ ] Không log raw token, reset URL, mật khẩu, password hash, OTP, cookie hay Authorization header.
- [ ] Email hướng dẫn nêu yêu cầu reset và hạn dùng; không khẳng định mật khẩu đã thay đổi.
- [ ] Email cảnh báo sau reset không chứa token/mật khẩu; chỉ phát sau khi password hash mới đã commit.
- [ ] Mật khẩu mới được hash bằng KDF được phê duyệt (Argon2id/bcrypt/scrypt/PBKDF2 theo policy), salt mới và tham số phù hợp.
- [ ] Token được tiêu thụ nguyên tử, các token khác bị xử lý theo policy; tránh double-use và xung đột transaction.
- [ ] Chính sách thu hồi session/refresh token và thay đổi kênh liên hệ được thực hiện/diễn đạt đúng.
- [ ] Notification queue/outbox có idempotency, retry, backoff, TTL, quyền truy cập và metric cho delivery failure.
- [ ] Audit tách metadata khỏi mail payload; không lưu link có credential trong event hoặc dashboard.
- [ ] Đã kiểm thử tài khoản có/không có, cooldown, token sai/hết hạn/dùng lại, GET scanner, rollback, concurrent POST, provider outage và email đến chậm.
- [ ] Có nội dung chống phishing, kênh hỗ trợ chính thức, giảm thiểu PII, retention và phân quyền phù hợp.

**Tiêu chí hoàn thành:** Bạn thiết kế được luồng **thông báo reset mật khẩu chính xác, riêng tư và có khả năng phục hồi**: phản hồi trung tính cho người chưa xác thực, gửi hướng dẫn một lần qua kênh đã xác minh, thông báo sau khi thay đổi mật khẩu **thực sự hoàn tất**, kiểm soát token và giao dịch, không làm rò rỉ bí mật qua URL/log/queue, đồng thời giảm account enumeration, spam, phishing và DoS.

### Tài liệu tham khảo

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): phản hồi đồng nhất, token ngẫu nhiên, thời hạn, thông báo người dùng và session.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): giảm user enumeration, xác thực, kiểm soát login và bảo vệ tài khoản.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDF, salt, cost, rehash và bảo vệ password verifier.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh ghi token/password/PII, audit và kiểm soát dữ liệu log.
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): tránh link reset bị điều hướng sang miền không tin cậy.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu đối với xác thực và quy trình vòng đời credential.
