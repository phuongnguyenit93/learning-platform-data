# Phân biệt định danh, xác thực và phân quyền

Khi truy cập một dịch vụ, ba câu hỏi thường bị gộp làm một:

1. **Bạn tuyên bố mình là ai?**
2. **Hệ thống có đủ bằng chứng để tin tuyên bố đó không?**
3. **Nếu đã biết bạn là ai, bạn được phép làm gì?**

Ba câu hỏi tương ứng với **định danh (identification)**, **xác thực (authentication)** và **phân quyền/ủy quyền (authorization)**. Chúng liên quan chặt chẽ nhưng không thay thế cho nhau. Một người có thể khai đúng tên tài khoản mà không chứng minh được mình sở hữu tài khoản; người khác có thể đăng nhập thành công nhưng không có quyền xem tài liệu mật; và việc bật xác thực đa yếu tố (MFA) cũng không tự động trao quyền quản trị.

Bài học thuộc chương **Nền tảng xác thực đa yếu tố**. Nội dung giải thích các nguyên lý bảo mật chung, áp dụng cho dịch vụ trực tuyến, tài khoản doanh nghiệp, ngân hàng, hệ thống lưu trữ tài liệu, ứng dụng di động, thiết bị và hệ thống thông tin nói chung; **không phụ thuộc một ngôn ngữ lập trình hoặc nền tảng công nghệ cụ thể**.

Mục tiêu là hình thành một mô hình tư duy chính xác: từ việc nhận diện một chủ thể, kiểm chứng danh tính bằng các yếu tố phù hợp, đến quyết định quyền truy cập **đối với từng tài nguyên và hành động**.

## 1. Câu trả lời ngắn gọn: ba khái niệm, ba nhiệm vụ

| Khái niệm | Câu hỏi chính | Dữ liệu hoặc hoạt động điển hình | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| **Định danh — identification** | “Chủ thể đang tự nhận mình là ai?” | Tên đăng nhập, mã khách hàng, số nhân viên, định danh tài khoản | Hệ thống có một **danh tính được khai báo** hoặc đã xác định để xử lý tiếp |
| **Xác thực — authentication** | “Có bằng chứng hợp lệ rằng chủ thể kiểm soát danh tính này không?” | Mật khẩu, khóa bảo mật, passkey, mã OTP, sinh trắc học trong cơ chế được thiết kế đúng | Hệ thống có một **mức tin cậy nhất định** về danh tính đang đăng nhập |
| **Phân quyền/ủy quyền — authorization** | “Chủ thể này được làm gì với tài nguyên này, trong điều kiện nào?” | Vai trò, quyền, chính sách, thuộc tính tài nguyên, mối quan hệ sở hữu | Quyết định **allow/deny** cho một hành động cụ thể |

Ví dụ tại một thư viện trực tuyến:

- Người dùng nhập mã độc giả `reader-42`: họ đã **cung cấp thông tin định danh**.
- Người dùng chứng minh quyền kiểm soát tài khoản bằng một cơ chế đăng nhập hợp lệ: hệ thống đã **xác thực**.
- Người dùng yêu cầu tải tài liệu chỉ cấp cho nhân viên. Hệ thống kiểm tra chính sách và từ chối: đây là **phân quyền**. Việc đăng nhập thành công không làm thay đổi quyết định đó.

Cần phân biệt **tên đăng nhập là một định danh**, còn **mật khẩu/khóa là một bằng chứng xác thực**. Mã người dùng không trở thành bí mật chỉ vì nó là chuỗi số dài, và người biết mã người dùng không đương nhiên là chủ tài khoản.

## 2. Một ví dụ xuyên suốt: tài khoản ở tổ chức

Giả sử một tổ chức có nhân viên Lan, tài khoản `lan.n`, tài liệu `budget-2027.pdf` và ứng dụng quản lý tài liệu. Lan muốn đọc tệp trong thư mục của phòng tài chính.

```mermaid
flowchart TD
    A["Người dùng yêu cầu truy cập"] --> B["Định danh: tài khoản lan.n"]
    B --> C["Xác thực: chứng minh quyền kiểm soát tài khoản"]
    C --> D{"Bằng chứng hợp lệ?"}
    D -- "Không" --> X["Từ chối phiên đăng nhập"]
    D -- "Có" --> E["Thiết lập phiên với mức đảm bảo xác thực"]
    E --> F["Yêu cầu: đọc budget-2027.pdf"]
    F --> G["Phân quyền: chủ thể, hành động, tài nguyên, điều kiện"]
    G --> H{"Chính sách cho phép?"}
    H -- "Không" --> Y["Từ chối thao tác đọc"]
    H -- "Có" --> I["Cấp quyền truy cập đúng phạm vi"]
    I --> J["Ghi sự kiện audit theo chính sách"]
```

Quy trình thông dụng bắt đầu bằng việc nêu danh tính, sau đó kiểm chứng, rồi đánh giá quyền. Tuy nhiên **đây là mô hình khái niệm, không phải một thứ tự bất biến cho mọi hệ thống**: passkey có thể hỗ trợ đăng nhập không cần gõ tên tài khoản; tài nguyên công khai có thể cho người dùng ẩn danh truy cập; và chính sách phân quyền có thể được đánh giá lại giữa một phiên hoạt động.

### Ba kết quả có thể khác nhau

| Tình huống | Định danh | Xác thực | Phân quyền đọc tài liệu |
| --- | --- | --- | --- |
| Lan cung cấp đúng tên, nhập sai mật khẩu | Có | Không thành công | Không được cấp truy cập như Lan |
| Lan đăng nhập thành công nhưng không thuộc phòng tài chính | Có | Thành công | Bị từ chối nếu chính sách chỉ cho phòng tài chính |
| Lan đăng nhập thành công, đủ quyền và điều kiện truy cập | Có | Thành công | Được phép đọc |
| Người khác biết tên tài khoản của Lan | Có thông tin để khai danh tính | Chưa chứng minh được quyền kiểm soát | Không được lấy quyền của Lan |
| Lan đã đăng nhập nhưng quyền đọc vừa bị thu hồi | Có | Có thể vẫn còn phiên đăng nhập | Yêu cầu mới phải được kiểm tra lại theo chính sách cập nhật |

Điểm cuối cùng rất quan trọng: **xác thực có thể còn hiệu lực trong khi quyền truy cập đã thay đổi**. Nếu hệ thống chỉ kiểm tra quyền khi đăng nhập rồi tin kết quả đó mãi, việc thu hồi vai trò có thể không được áp dụng kịp thời.

## 3. “Định danh” có nghĩa gì chính xác?

Trong các hệ thống quản lý danh tính, **identity** là tập hợp thông tin mà một tổ chức dùng để biểu diễn một người, thiết bị, dịch vụ hoặc chủ thể khác. **Identifier** là giá trị giúp hệ thống tham chiếu đến identity đó, ví dụ mã nhân viên, tài khoản nội bộ, username hoặc định danh đối tượng.

**Identification** trong luồng đăng nhập thường có nghĩa chủ thể **khai danh tính mình muốn sử dụng** hoặc hệ thống xác định hồ sơ tương ứng. Nó không phải bằng chứng rằng người khai là chủ danh tính.

Ví dụ:

```text
Chủ thể khai báo: username = "lan.n"
Hệ thống tìm thấy: account_id = "employee-0042"
Kết quả: đã xác định được tài khoản cần kiểm chứng
Chưa kết luận: người đang thao tác là Lan
```

Một số điều cần nhớ:

- **Username** có thể công khai và được nhiều người biết.
- **Email** có thể đổi hoặc được tái cấp cho người khác; đừng tự coi email là khóa định danh vĩnh viễn.
- **Tên người** dễ trùng; họ tên không đủ để phân biệt mọi cá nhân.
- **Mã tài khoản nội bộ** có thể ổn định hơn tên hiển thị nhưng phải được quản lý vòng đời, tránh tái sử dụng gây nhầm lẫn.
- **Identifier không phải credential**. Không dùng mã định danh người dùng như mật khẩu chỉ vì người khác khó đoán.

### 3.1. Định danh khai báo và định danh tìm kiếm

Trong sinh trắc học, đôi khi thuật ngữ được dùng theo nghĩa chuyên biệt:

- **Xác minh 1:1 (verification)**: “Tôi là người A”, hệ thống so sánh mẫu với hồ sơ của A.
- **Nhận dạng 1:N (identification/search)**: hệ thống tìm xem mẫu khớp với ai trong nhiều hồ sơ.

Cả hai đều liên quan đến nhận dạng danh tính, nhưng **không tự thay thế toàn bộ quy trình xác thực an toàn**. Chất lượng cảm biến, chống giả mạo, sai số đối sánh, quyền riêng tư và kiểm soát đăng ký mẫu vẫn quan trọng. Với đăng nhập trực tuyến, cần phân biệt rõ xác minh sinh trắc học cục bộ trên thiết bị với việc máy chủ nhận một bằng chứng mật mã về phiên đăng nhập.

### 3.2. Chủ thể không nhất thiết là con người

Khái niệm định danh áp dụng cả cho:

| Chủ thể | Ví dụ định danh | Kiểu chứng minh phù hợp |
| --- | --- | --- |
| Người dùng | Account ID, tên đăng nhập | Mật khẩu và MFA, passkey hoặc cơ chế định danh liên kết |
| Thiết bị | Device ID, certificate subject | Khóa/certificate và cơ chế xác thực thiết bị |
| Dịch vụ | Service account, workload identity | Chữ ký, token có audience và thời hạn, mTLS |
| Tổ chức | Enterprise/tenant ID | Quy trình đăng ký/đối chiếu pháp lý, chứng thư hoặc federation phù hợp |

**MFA trong bài học này chủ yếu xét tài khoản con người.** Không nên bê nguyên quy trình nhận OTP qua điện thoại vào xác thực giữa hai dịch vụ máy móc. Với máy, thường cần định danh workload, khóa mật mã, certificate, token ngắn hạn và quyền API được giới hạn.

## 4. Một bước riêng: chứng minh danh tính khi đăng ký

Một người nhập tên “Lan” khi tạo tài khoản không có nghĩa tổ chức đã kiểm chứng **người ngoài đời** đúng là Lan. Vì thế cần phân biệt:

- **Định danh/khai danh tính:** chọn hoặc cung cấp tên, mã, hồ sơ.
- **Chứng minh danh tính ban đầu (identity proofing):** thu thập và kiểm tra bằng chứng để liên kết một người thật với một hồ sơ, nếu dịch vụ cần mức bảo đảm như vậy.
- **Xác thực mỗi lần sử dụng (authentication):** kiểm tra chủ thể hiện tại có kiểm soát tài khoản hoặc authenticator đã đăng ký hay không.

Ví dụ ngân hàng có thể cần đối chiếu giấy tờ hoặc quy trình nhận biết khách hàng khi mở tài khoản. Sau khi đăng ký, đăng nhập bằng passkey/MFA nhằm xác thực **người đang sử dụng tài khoản**, chứ không lặp lại đầy đủ bước chứng minh danh tính pháp lý mỗi lần.

Ngược lại, một diễn đàn có thể cho phép tạo tài khoản biệt danh mà không cần xác minh danh tính pháp lý. Hệ thống vẫn có thể bảo vệ tài khoản bằng MFA. **Có MFA không có nghĩa danh tính pháp lý ban đầu đã được chứng minh.**

### Vòng đời danh tính

```mermaid
flowchart LR
    A["Đăng ký / tạo tài khoản"] --> B["Identity proofing nếu cần"]
    B --> C["Gắn authenticator và kênh khôi phục"]
    C --> D["Định danh + xác thực khi truy cập"]
    D --> E["Đánh giá quyền theo chính sách"]
    E --> F["Thay đổi vai trò / phục hồi / thu hồi"]
    F --> D
    F --> G["Vô hiệu hóa hoặc kết thúc vòng đời"]
```

Nếu ai đó chiếm quyền ở bước **đăng ký authenticator** hoặc **khôi phục tài khoản**, họ có thể vượt qua các lần đăng nhập sau mà không cần đánh bại phương thức MFA ban đầu. Do đó, quy trình đăng ký yếu tố mới, thay điện thoại và phục hồi cũng là một phần của kiến trúc xác thực.

## 5. Xác thực trả lời câu hỏi nào?

Xác thực là quá trình kiểm tra **bằng chứng** cho một tuyên bố danh tính hoặc sự hiện diện của một chủ thể đã đăng ký. Bằng chứng thường đến từ một **authenticator**: mật khẩu, khóa mật mã, thiết bị, phần mềm tạo mã hoặc yếu tố sinh trắc học được kết hợp trong một giao thức phù hợp.

Các thành phần thường gặp:

| Thành phần | Vai trò |
| --- | --- |
| **Claimant** | Chủ thể đang yêu cầu được xác thực |
| **Identifier/account** | Danh tính hoặc tài khoản mà claimant muốn sử dụng |
| **Authenticator** | Phương tiện tạo ra bằng chứng, ví dụ khóa bảo mật, ứng dụng OTP |
| **Verifier** | Bên kiểm tra bằng chứng theo giao thức |
| **Identity Provider (IdP)** | Dịch vụ quản lý/khẳng định sự kiện xác thực cho các dịch vụ tin cậy khác, khi có federation |
| **Relying Party (RP)** | Dịch vụ dựa vào kết quả xác thực để phục vụ người dùng |

Trong một ứng dụng đơn giản, nhiều vai trò có thể nằm trong cùng hệ thống. Trong đăng nhập liên kết, IdP có thể thực hiện phần xác thực còn ứng dụng nhận bằng chứng đã được ký/kiểm tra.

### Kết quả xác thực không chỉ là “đúng/sai”

Bên cạnh thành công hay thất bại, hệ thống có thể cần biết:

- Phương thức nào được dùng (mật khẩu, OTP, khóa mật mã, v.v.).
- Khi nào việc xác thực diễn ra.
- Có bước kiểm tra thêm tại hành động nhạy cảm hay chưa.
- Mức độ bảo đảm của phương thức theo chính sách tổ chức.
- Phiên nào đang liên kết với lần xác thực đó.

Ví dụ một phiên đăng nhập bằng mật khẩu từ nhiều giờ trước có thể đủ để đọc bảng tin thông thường nhưng **chưa đủ** để đổi mật khẩu, thêm thiết bị MFA mới hoặc thực hiện chuyển tiền lớn. Khi đó có thể yêu cầu **xác thực bổ sung (step-up authentication)**.

## 6. Ba nhóm yếu tố xác thực của MFA

**MFA (Multi-Factor Authentication)** sử dụng bằng chứng từ **ít nhất hai nhóm yếu tố khác nhau** để tăng độ tin cậy rằng người yêu cầu thực sự kiểm soát tài khoản.

| Nhóm | Tên tiếng Anh | Ví dụ | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Thứ bạn biết** | Something you know | Mật khẩu, PIN | Có thể bị lộ, đoán, tái sử dụng hoặc bị lừa nhập |
| **Thứ bạn sở hữu/kiểm soát** | Something you have | Khóa bảo mật phần cứng, thiết bị có khóa mật mã, ứng dụng OTP trên thiết bị đã đăng ký | Thiết bị có thể mất, bị chiếm quyền hoặc bị lừa xác nhận |
| **Thuộc tính sinh học của bạn** | Something you are | Vân tay, khuôn mặt qua hệ thống xác minh sinh trắc học thích hợp | Có sai số, rủi ro giả mạo, quyền riêng tư và yêu cầu phương án dự phòng |

Hai bước **không nhất thiết** là hai yếu tố khác nhau.

Ví dụ:

- **Mật khẩu + PIN**: đều thuộc nhóm “biết”; thông thường **không** phải hai yếu tố độc lập.
- **Mật khẩu + câu hỏi bảo mật**: vẫn chủ yếu là hai thông tin “biết”; không được coi là MFA đáng tin.
- **Mật khẩu + TOTP từ ứng dụng tạo mã đã đăng ký**: kết hợp “biết” và “kiểm soát thiết bị/secret tạo OTP”, là một ví dụ MFA phổ biến.
- **Mật khẩu + khóa bảo mật phần cứng**: kết hợp “biết” và “sở hữu/kiểm soát khóa”.
- **Hai mã OTP do cùng cơ chế/thiết bị cung cấp**: hai mã không tự động trở thành hai nhóm yếu tố khác nhau.

**Tính độc lập và độ tin cậy của yếu tố** quan trọng hơn số lượng màn hình hay số lần bấm. Nếu cả hai yếu tố dễ bị chiếm cùng lúc qua một thiết bị đã xâm nhập, lợi ích bảo mật thực tế có thể thấp hơn kỳ vọng.

### 6.1. Sinh trắc học cần được hiểu đúng

Một cảm biến vân tay hoặc khuôn mặt có thể giúp **mở khóa một authenticator trên thiết bị** để thiết bị sử dụng khóa riêng ký một thử thách. Khi đó máy chủ thường xác minh một kết quả mật mã, **không nhận trực tiếp ảnh vân tay/khuôn mặt**. Sự khác nhau này ảnh hưởng lớn tới bảo mật và quyền riêng tư.

Một thao tác “mở khóa điện thoại bằng vân tay” **không tự chứng minh** dịch vụ từ xa đã dùng MFA. Cần biết giao thức đăng nhập có gì: thiết bị đã đăng ký thế nào, có kiểm tra sự hiện diện hoặc xác minh người dùng không, khóa nào đã được dùng và máy chủ nhận bằng chứng gì.

### 6.2. Passkey và khóa bảo mật có phải MFA không?

Các cơ chế như **FIDO2/WebAuthn** sử dụng cặp khóa mật mã và có thể chống lừa đảo kiểu giả mạo tên miền nhờ ràng buộc với origin/dịch vụ. Khi authenticator yêu cầu **user verification** bằng PIN hoặc sinh trắc học phù hợp, một lần tương tác có thể kết hợp việc kiểm soát authenticator với xác minh người dùng, dù người dùng chỉ thấy một bước giao diện.

Tuy nhiên:

- **User presence** (ví dụ chạm nút) không đồng nghĩa mọi trường hợp đều có **user verification**.
- Authenticator chỉ chứng minh sự kiểm soát khóa mà không có xác minh người dùng không tự tạo cùng mức đảm bảo như một authenticator nhiều yếu tố.
- **Passkey đồng bộ** giữa thiết bị và **khóa gắn thiết bị** có đặc tính vòng đời/khôi phục khác nhau; chính sách bảo mật còn phụ thuộc tài khoản đồng bộ, đăng ký thiết bị và cách khôi phục.
- Không nên khẳng định mọi “đăng nhập bằng passkey” có mức bảo đảm giống nhau chỉ dựa vào tên gọi.

Điểm cần nhớ là **đánh giá phương thức thực tế, giao thức và thuộc tính bảo vệ**, thay vì đếm số hộp thoại.

## 7. Xác thực đa yếu tố chống được gì và không chống được gì?

MFA thường làm giảm rủi ro từ **mật khẩu bị lộ hoặc bị đoán**, vì mật khẩu đơn lẻ không còn đủ để hoàn tất xác thực theo chính sách.

Nhưng MFA không phải “lá chắn tuyệt đối”:

| Kiểu tấn công hoặc sự cố | MFA giúp thế nào? | Giới hạn |
| --- | --- | --- |
| Mật khẩu bị lộ từ một vụ rò rỉ | Kẻ tấn công cần thêm bằng chứng nếu MFA được bắt buộc đúng cách | Không hiệu quả nếu có lối đăng nhập không yêu cầu MFA |
| Phishing lấy mật khẩu | OTP/MFA có thể chặn việc chỉ biết mật khẩu | OTP có thể bị chuyển tiếp qua trang giả mạo theo thời gian thực |
| Phishing giả website đăng nhập | Phương thức mật mã ràng buộc origin như FIDO2 có thể giảm mạnh rủi ro | Người dùng vẫn có thể gặp các hình thức lừa đảo khác |
| MFA fatigue/push bombing | Giới hạn yêu cầu và xác nhận số/context giảm rủi ro | Người dùng có thể bấm chấp nhận nhầm hoặc bị lừa |
| Chiếm quyền phiên sau khi đăng nhập | Có thể giới hạn bằng kiểm soát phiên và reauthentication | MFA lúc đăng nhập không tự bảo vệ cookie/token bị đánh cắp |
| Quyền truy cập cấu hình sai | Hầu như không giải quyết | Người dùng đã xác thực vẫn có thể xem dữ liệu bị phân quyền nhầm |
| Chiếm quyền qua khôi phục tài khoản | Quy trình phục hồi chặt giúp giảm rủi ro | Nếu phục hồi yếu, kẻ tấn công có thể đăng ký authenticator mới |
| Thiết bị nhiễm mã độc | Bảo vệ nhất định tùy authenticator và thiết kế | Malware có thể can thiệp phiên, thao tác người dùng hoặc kênh khôi phục |

Do đó, “bật MFA” là một biện pháp xác thực quan trọng, **không phải bằng chứng hệ thống đã phân quyền đúng, bảo vệ phiên tốt hoặc an toàn khỏi mọi hình thức tấn công**.

## 8. Phân quyền: đã biết ai rồi, họ được làm gì?

**Authorization** là quá trình ra quyết định về quyền **đối với một tài nguyên, hành động và bối cảnh**. Nó có thể diễn ra sau bước đăng nhập, nhưng về nguyên tắc chính sách phải được thực thi **ở điểm mỗi yêu cầu cần kiểm soát**, không chỉ tại màn hình đầu tiên.

Ví dụ về một quyết định:

```yaml
# Mô hình chính sách minh họa, không phải cú pháp của sản phẩm cụ thể
subject:
  id: employee-0042
  department: finance
  role: analyst
action: read
resource:
  type: document
  id: budget-2027
  department: finance
context:
  device_trust: managed
decision: allow
```

Đây là **dữ liệu mô tả logic**, không phải một định dạng chính sách tiêu chuẩn cần triển khai nguyên xi. Trong hệ thống thật, quyền phải do nguồn đáng tin cậy cấp và kiểm tra, không lấy trực tiếp từ một giá trị người dùng có thể tự gửi.

### 8.1. Quyền cần có ít nhất bốn thành phần

1. **Subject (chủ thể):** người dùng/dịch vụ đang yêu cầu truy cập.
2. **Action (hành động):** xem, tạo, sửa, xóa, phê duyệt, xuất dữ liệu, v.v.
3. **Resource (tài nguyên):** hồ sơ, tài liệu, giao dịch, thiết bị, API hoặc đối tượng cụ thể.
4. **Context (ngữ cảnh):** thời gian, môi trường, trạng thái thiết bị, mức đảm bảo xác thực, rủi ro phiên và các điều kiện chính sách.

Câu hỏi “người này có quyền không?” thường thiếu thông tin. Cần hỏi cụ thể **quyền gì, trên cái gì, lúc nào và theo chính sách nào**.

### 8.2. Các mô hình phân quyền phổ biến

| Mô hình | Ý tưởng | Ví dụ | Giới hạn thường gặp |
| --- | --- | --- | --- |
| **RBAC — Role-Based Access Control** | Quyền gắn với vai trò | Nhân viên hỗ trợ đọc ticket, quản trị viên cấu hình hệ thống | Vai trò quá rộng hoặc phát sinh quá nhiều vai trò |
| **ABAC — Attribute-Based Access Control** | Quyền dựa trên thuộc tính subject/resource/action/context | Chỉ nhân viên phòng tài chính đọc tài liệu thuộc phòng mình, từ thiết bị đạt chuẩn | Chính sách phức tạp, cần dữ liệu thuộc tính đáng tin |
| **ReBAC — Relationship-Based Access Control** | Quyền dựa trên quan hệ giữa các đối tượng | Chủ sở hữu dự án được sửa hồ sơ của dự án đó | Cần mô hình quan hệ và kiểm soát lan truyền quyền |
| **ACL — Access Control List** | Quyền được liệt kê cho từng đối tượng hoặc nhóm | File A cho phép nhóm kế toán đọc | Khó bảo trì nếu quá nhiều đối tượng và cấu hình phân tán |

Nhiều hệ thống kết hợp các mô hình. **Chọn mô hình phù hợp không thay thế việc kiểm thử chính sách và dữ liệu quyền thực tế.**

### 8.3. Nguyên tắc đặc quyền tối thiểu

**Least privilege** yêu cầu chỉ cấp đủ quyền cho nhiệm vụ cần thực hiện, trong phạm vi và thời gian cần thiết.

Ví dụ:

- Nhân viên phân tích được **đọc** báo cáo của phòng mình, nhưng không mặc định được **xóa** báo cáo.
- Người phụ trách dự án có thể sửa dự án A, không tự động sửa dự án B.
- Quản trị viên dùng tài khoản/quyền đặc biệt khi cần, thay vì duy trì quyền mạnh cho mọi hoạt động thường ngày.
- Tài khoản dịch vụ chỉ được gọi API và tài nguyên đã quy định, không mang toàn bộ quyền của người tạo nó.

**MFA không cấp thêm role.** Sau khi người dùng vượt qua xác thực mạnh, nếu họ không có quyền `delete`, hệ thống vẫn phải trả quyết định từ chối `delete`.

## 9. Đối chiếu các câu hỏi bằng ví dụ thực tế

### 9.1. Ngân hàng trực tuyến

Một khách hàng mở ứng dụng ngân hàng:

- **Định danh:** nhập mã khách hàng hoặc chọn hồ sơ được lưu.
- **Xác thực:** chứng minh quyền kiểm soát tài khoản bằng yếu tố đã đăng ký, có thể kết hợp MFA.
- **Phân quyền:** chỉ xem tài khoản và giao dịch mà khách hàng được phép xem; khoản chuyển tiền phải thuộc quyền hạn/hạn mức của người dùng.
- **Step-up hoặc phê duyệt giao dịch:** với giao dịch nhạy cảm, dịch vụ có thể yêu cầu xác thực bổ sung, xác nhận nội dung giao dịch hoặc cơ chế phê duyệt theo chính sách.

Một người biết số tài khoản của khách hàng **không được phép chuyển tiền**. Một người đăng nhập hợp lệ cũng không thể chuyển tiền từ tài khoản không thuộc quyền của họ.

### 9.2. Kho tài liệu doanh nghiệp

Người dùng đăng nhập bằng passkey:

- Passkey cung cấp bằng chứng **xác thực**.
- Role `employee` có thể cho phép truy cập tài liệu chung.
- Quan hệ thành viên phòng tài chính mới cho phép xem `budget-2027.pdf`.
- Nếu tài liệu yêu cầu thiết bị được quản lý, hệ thống cần xét thêm thuộc tính thiết bị.
- Khi nhân viên chuyển phòng, yêu cầu mới phải được đánh giá theo quyền đã cập nhật.

Vấn đề phân quyền lộ tài liệu cho toàn bộ nhân viên **không thể được chữa chỉ bằng cách bắt mọi người dùng MFA**.

### 9.3. Quản lý thiết bị cá nhân

Một dịch vụ hiển thị danh sách thiết bị:

- Chủ thể đăng nhập đã được xác thực.
- Mỗi thiết bị có một `owner_id` hoặc chính sách chia sẻ đáng tin.
- Yêu cầu đọc dữ liệu thiết bị phải kiểm tra chủ thể có quyền với **đúng device ID** đó.
- Việc thay `device_id` trong URL không được làm lộ dữ liệu thiết bị người khác.

Đây là dạng lỗi kiểm soát truy cập cấp đối tượng, thường được gọi là **broken object-level authorization** hoặc có liên hệ với lỗi IDOR. MFA không tự khắc phục được lỗi thiếu kiểm tra quyền theo đối tượng.

## 10. MFA tham gia vào quyết định phân quyền ở mức nào?

Xác thực và phân quyền là hai lớp khác nhau, nhưng **kết quả xác thực có thể là một đầu vào của chính sách phân quyền**.

Ví dụ tài liệu công khai có thể chỉ yêu cầu đăng nhập thông thường, còn hành động thêm một người nhận chuyển khoản có thể yêu cầu xác thực gần đây bằng phương thức được chấp nhận.

```mermaid
flowchart TD
    A["Yêu cầu thực hiện hành động"] --> B{"Chủ thể có quyền nghiệp vụ?"}
    B -- "Không" --> X["Deny: thiếu quyền"]
    B -- "Có" --> C{"Mức đảm bảo xác thực và độ mới đủ?"}
    C -- "Có" --> D["Cho phép nếu mọi điều kiện khác đạt"]
    C -- "Không" --> E["Yêu cầu step-up authentication"]
    E --> F{"Step-up thành công?"}
    F -- "Không" --> Y["Deny / không hoàn tất hành động"]
    F -- "Có" --> G["Đánh giá lại chính sách và thực hiện có kiểm soát"]
```

Trong mô hình này, **step-up không phải là cách “mua quyền”**. Nếu người dùng không phải chủ sở hữu hoặc không được cấp quyền, hoàn thành MFA bổ sung vẫn không biến họ thành người có quyền. Step-up chỉ đáp ứng thêm **điều kiện tin cậy xác thực** của một hành động vốn đã được cấp quyền nghiệp vụ.

### Quyền khác với mức đảm bảo xác thực

| Câu hỏi | Cơ chế phụ trách |
| --- | --- |
| “Có đúng chủ tài khoản đang đăng nhập không?” | Authentication |
| “Phiên đăng nhập đã sử dụng phương thức đủ mạnh chưa?” | Authentication assurance / risk policy |
| “Chủ tài khoản có quyền duyệt giao dịch này không?” | Authorization |
| “Giao dịch vượt hạn mức cho phép không?” | Authorization / business rule |
| “Nên hỏi lại MFA trước khi thay mật khẩu không?” | Step-up authentication policy |
| “Ai đã thực hiện giao dịch lúc nào?” | Audit/accountability |

Một hệ thống an toàn cần **kết hợp** các cơ chế này, nhưng không được trộn chúng thành một nút “đã đăng nhập thì được làm mọi thứ”.

## 11. Xác thực tạo phiên; phân quyền tiếp tục áp dụng trong phiên

Sau khi xác thực thành công, hệ thống thường tạo **session** hoặc cấp token để người dùng không phải nhập bằng chứng mỗi yêu cầu.

```text
Đăng nhập được xác thực
        |
        v
Phiên / token được cấp
        |
        v
Yêu cầu đọc, sửa, xóa ...
        |
        v
Kiểm tra phiên + phân quyền đối tượng/hành động
```

**Phiên đăng nhập không phải là quyền vô hạn.**

Rủi ro cần phân biệt:

- **Chiếm session cookie/token:** kẻ tấn công có thể sử dụng phiên đã được xác thực mà không cần biết mật khẩu hay vượt MFA tại màn hình đăng nhập.
- **Phiên quá lâu:** quyền hoặc mức xác thực có thể lỗi thời.
- **Token có phạm vi quá rộng:** một token có thể cho phép nhiều thao tác hơn mức cần thiết.
- **Không kiểm tra phân quyền mỗi yêu cầu:** người dùng truy cập tài nguyên không thuộc sở hữu bằng cách thay ID.
- **Thay đổi role chưa có hiệu lực:** hệ thống vẫn tin thông tin quyền cũ, cần cơ chế refresh/revocation phù hợp.

Để hạn chế rủi ro, cần cơ chế bảo vệ session/token, thời hạn và làm mới phù hợp, phát hiện rủi ro, đăng xuất/thu hồi và tái đánh giá quyền khi có thay đổi quan trọng.

MFA mạnh ở thời điểm đăng nhập **không thay thế** các biện pháp này.

## 12. Đăng nhập liên kết: IdP và ứng dụng đang tin nhau về điều gì?

Trong môi trường doanh nghiệp, một người có thể đăng nhập vào nhiều dịch vụ thông qua **Identity Provider (IdP)**. Ứng dụng không nhất thiết tự kiểm tra mật khẩu hoặc khóa; nó dựa vào kết quả xác thực do IdP cung cấp qua một giao thức phù hợp.

### Sơ đồ đơn giản

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng (RP)
    participant I as Identity Provider
    U->>A: Yêu cầu truy cập
    A->>I: Yêu cầu đăng nhập
    I->>U: Thực hiện xác thực/MFA theo chính sách
    U->>I: Cung cấp bằng chứng
    I-->>A: Kết quả xác thực được bảo vệ
    A->>A: Xác minh kết quả và lập phiên
    U->>A: Yêu cầu tài nguyên cụ thể
    A->>A: Kiểm tra phân quyền
    A-->>U: Cho phép hoặc từ chối
```

Trong giao thức như **OpenID Connect (OIDC)**, ứng dụng phải xác minh các thuộc tính bảo mật liên quan của token/response (ví dụ chữ ký, issuer, audience, thời hạn và các ràng buộc luồng như nonce khi áp dụng) theo cấu hình chính xác. **Không được tin một giá trị `role`, `email` hoặc `sub` chỉ vì nó xuất hiện trong chuỗi JSON chưa được xác minh.**

### OIDC và OAuth 2.0 khác nhau ở trọng tâm

| Khái niệm | Mục tiêu cơ bản |
| --- | --- |
| **OpenID Connect** | Lớp nhận diện/xác thực người dùng xây trên OAuth 2.0; cung cấp cách ứng dụng biết người dùng đã được xác thực |
| **OAuth 2.0** | Khuôn khổ ủy quyền cấp quyền truy cập cho client trong một phạm vi, không phải giao thức xác thực người dùng độc lập |
| **ID token** | Thông tin/khẳng định về sự kiện xác thực và chủ thể trong OIDC |
| **Access token** | Bằng chứng client được cấp quyền truy cập đến resource server theo cơ chế được chấp nhận |
| **Scope/claims** | Mô tả phạm vi và thuộc tính, cần diễn giải theo chính sách; không tự chứng minh quyền trên mọi đối tượng cụ thể |

**Sai lầm phổ biến:** “Đã nhận access token nên đã biết chắc người dùng là ai.” Access token có mục đích truy cập API; nếu muốn xác thực người dùng cho ứng dụng, phải dùng luồng OIDC và xác minh bằng chứng đúng cách. Ngược lại, **ID token không phải vật thay thế access token để gọi API**.

Ngay cả khi IdP đã thực hiện MFA, ứng dụng vẫn cần kiểm tra **quyền nghiệp vụ riêng** đối với tài liệu, giao dịch hay hồ sơ mà ứng dụng quản lý. IdP xác thực tốt không tự quyết định ai được xóa mọi tài liệu.

## 13. Những nhầm lẫn phổ biến và hậu quả

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Biết username nghĩa là biết người dùng” | Username có thể công khai | Cần bằng chứng xác thực |
| “Email nhận OTP chứng minh danh tính pháp lý” | Kiểm soát email không tự chứng minh con người ngoài đời | Identity proofing là bước riêng nếu cần |
| “Đăng nhập đúng là có quyền xem mọi tài liệu” | Quyền khác nhau theo tài nguyên và vai trò | Đánh giá authorization trên từng thao tác |
| “Đã MFA thì không bị phishing” | OTP có thể bị lừa và chuyển tiếp | Phương thức ràng buộc origin như FIDO2 chống phishing tốt hơn |
| “Hai mật khẩu = hai yếu tố” | Đều thuộc nhóm kiến thức | MFA cần các nhóm yếu tố phù hợp |
| “Chạm xác nhận push luôn là an toàn” | Có thể bị push fatigue/lừa chấp nhận | Number matching, context và kiểm soát rủi ro |
| “Quét vân tay trên điện thoại nghĩa là server nhận vân tay” | Nhiều thiết kế chỉ dùng biometric để mở khóa trên thiết bị | Phân biệt kiểm tra cục bộ và bằng chứng mật mã tới server |
| “MFA tự bảo vệ session” | Cookie/token sau đăng nhập vẫn có thể bị chiếm | Bảo vệ phiên, token và đánh giá rủi ro |
| “Role admin là một yếu tố xác thực” | Role mô tả quyền được cấp | Role là dữ liệu authorization |
| “Thêm MFA có thể sửa lỗi truy cập tài nguyên của người khác” | Nguyên nhân là thiếu kiểm soát quyền đối tượng | Kiểm tra quyền cho từng object/action |
| “OIDC và OAuth là một thứ” | Có mục đích khác nhau | OIDC tập trung nhận diện; OAuth cấp quyền truy cập |
| “Dùng MFA xong thì không cần quy trình khôi phục” | Người dùng có thể mất thiết bị | Recovery có kiểm soát, tránh lối đi yếu hơn login |
| “Tắt tài khoản là xong” | Phiên/token cũ có thể vẫn còn thời hạn | Thu hồi/giới hạn phiên và quyền liên quan |
| “MFA càng nhiều bước càng mạnh” | Các bước có thể cùng yếu tố và cùng điểm yếu | Đánh giá độc lập, phishing resistance và vòng đời |

## 14. Nguyên tắc xây dựng quy trình định danh–xác thực–phân quyền

Một thiết kế tốt bắt đầu từ việc xác định **mục tiêu bảo vệ**:

1. **Tài sản cần bảo vệ là gì?** Hồ sơ sức khỏe, tài liệu nội bộ, dữ liệu tài chính hay máy móc?
2. **Ai là chủ thể?** Người, tổ chức, thiết bị, dịch vụ hay khách ẩn danh?
3. **Cần biết danh tính ở mức nào?** Bí danh, tài khoản nội bộ, hay danh tính đã được kiểm chứng?
4. **Đe dọa nào cần phòng?** Lộ mật khẩu, phishing, chiếm thiết bị, giả mạo phiên, truy cập vượt quyền?
5. **Cần xác thực mạnh đến đâu?** Yêu cầu MFA khi nào, chọn phương thức nào, hỗ trợ người dùng nào?
6. **Quyền được cấp ra sao?** Vai trò, sở hữu tài nguyên, quan hệ, hạn mức, điều kiện môi trường?
7. **Đánh giá quyền ở đâu?** API/resource server phải thực thi chính sách, không chỉ ẩn nút trên giao diện.
8. **Khi điều kiện thay đổi thì sao?** Thu hồi vai trò, mất thiết bị, khóa tài khoản, phát hiện rủi ro hoặc kết thúc phiên?
9. **Người dùng khôi phục thế nào?** Thêm/thay authenticator qua quy trình chống chiếm đoạt.
10. **Audit có trả lời được chuyện gì đã xảy ra không?** Ghi thời gian, loại sự kiện, chủ thể, tài nguyên, quyết định, nhưng tránh lưu bí mật.

### Chính sách từ chối mặc định

Với thao tác cần bảo vệ, nguyên tắc thường áp dụng là **deny by default**: nếu không có cơ sở cho phép theo chính sách thì từ chối. Việc một người đã xác thực không tự tạo cơ sở cho phép đọc một đối tượng không thuộc phạm vi được cấp.

Ví dụ chính sách logic:

```text
Yêu cầu: người dùng U muốn DELETE hồ sơ R

Nếu phiên không hợp lệ        -> DENY
Nếu U không có quyền DELETE   -> DENY
Nếu R không thuộc phạm vi U   -> DENY
Nếu thao tác cần step-up
  mà xác thực bổ sung chưa đạt -> REQUIRE STEP-UP / DENY
Nếu các điều kiện đều đạt     -> ALLOW
```

Đây là **mô hình suy nghĩ**, không phải đặc tả cài đặt. Trong thực tế cần xét race condition, quyền bị thu hồi, transaction, tính nhất quán của dữ liệu và logging. Nhưng nguyên tắc dễ nhớ: **xác thực ai đang yêu cầu; phân quyền điều họ được làm**.

## 15. Lựa chọn MFA theo rủi ro và khả năng sử dụng

Chọn MFA không chỉ là chọn “gửi mã qua đâu”. Cần cân nhắc rủi ro, quyền riêng tư, khả năng tiếp cận và nhu cầu dự phòng.

| Phương thức | Ưu điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| **TOTP trong ứng dụng xác thực** | Phổ biến, có thể hoạt động không cần SMS, tạo mã tại thiết bị | Mã có thể bị phishing, secret chia sẻ có thể bị sao chép |
| **SMS/thoại** | Dễ tiếp cận với nhiều người dùng | SIM swap, chuyển hướng số, rủi ro mạng viễn thông và phishing |
| **Push approval** | Thao tác thuận tiện | Push fatigue và lừa xác nhận; cần number matching/context phù hợp |
| **FIDO2 security key** | Xác thực mật mã, có khả năng chống phishing nhờ ràng buộc origin | Cần hỗ trợ thiết bị/trình duyệt, chính sách đăng ký và khóa dự phòng |
| **Passkey** | Trải nghiệm thuận tiện, có thể giảm phụ thuộc mật khẩu và chống phishing theo giao thức | Phải phân biệt synced/device-bound, user verification, thiết bị mới và recovery |
| **Biometric dùng với authenticator** | Thuận tiện để xác minh người dùng tại thiết bị | Chống giả mạo, fallback, quyền riêng tư và trợ năng |

Một tổ chức có thể lựa chọn **phương thức chống phishing** cho vai trò quản trị hoặc các giao dịch nhạy cảm, trong khi hỗ trợ phương thức khác cho nhóm người dùng chưa có thiết bị tương thích. Tuy nhiên, **mức an toàn của toàn hệ thống có thể bị kéo xuống bởi phương thức dự phòng hoặc phục hồi yếu nhất**.

### Tình huống mất thiết bị

Giả sử người dùng mất điện thoại có ứng dụng OTP. Nếu bộ phận hỗ trợ chỉ hỏi ngày sinh rồi tắt MFA, một kẻ tấn công biết thông tin cá nhân có thể chiếm tài khoản mà không cần biết secret OTP.

Quy trình khôi phục tốt cần:

- Cách chứng minh chủ tài khoản đủ mạnh theo rủi ro.
- Cơ chế xác minh độc lập và xử lý yêu cầu bất thường.
- Thông báo khi authenticator mới được thêm hoặc yếu tố cũ bị xóa.
- Kiểm soát trì hoãn/phê duyệt cho hành động nhạy cảm khi cần.
- Phương án dự phòng an toàn, ví dụ khóa dự phòng đã đăng ký hoặc recovery code được bảo vệ, không coi recovery code tự thân là “hai yếu tố” trong mọi tình huống.
- Audit và khả năng thu hồi phiên/thiết bị bị mất.

Vòng đời xác thực bao gồm **đăng ký, sử dụng, thay đổi, phục hồi và thu hồi**, không chỉ màn hình đăng nhập.

## 16. Kiểm thử ba lớp bằng các tình huống đối lập

Một đội bảo mật có thể thiết kế test theo ma trận, không cần xem mã nguồn:

| Ca kiểm thử | Đầu vào/tình trạng | Kỳ vọng |
| --- | --- | --- |
| T1 — sai định danh | Username chưa tồn tại | Không cung cấp quyền truy cập; thông báo lỗi không làm lộ dữ liệu không cần thiết |
| T2 — đúng tên, sai bằng chứng | Username có thật nhưng mật khẩu sai | Xác thực thất bại, không tạo phiên đăng nhập như chủ tài khoản |
| T3 — thiếu yếu tố thứ hai | Mật khẩu đúng, MFA bắt buộc nhưng không hoàn tất | Không cấp phiên có mức đảm bảo yêu cầu |
| T4 — đúng MFA, thiếu quyền | Đăng nhập thành công, role không cho xóa | Yêu cầu xóa bị từ chối |
| T5 — đổi object ID | User A truy vấn đối tượng chỉ thuộc User B | Bị từ chối ở phía hệ thống xử lý yêu cầu |
| T6 — thu hồi vai trò | Role bị thu hồi khi phiên vẫn hoạt động | Yêu cầu mới không được dùng quyền đã thu hồi vượt quá chính sách |
| T7 — hành động nhạy cảm | User có quyền nhưng phiên xác thực đã quá cũ | Yêu cầu reauthentication/step-up theo chính sách |
| T8 — mất thiết bị | User cần đăng ký authenticator mới | Đi qua recovery được bảo vệ và có audit |
| T9 — token/phiên hết hạn | Phiên không còn hợp lệ | Không cho truy cập qua phiên cũ |
| T10 — tài nguyên công khai | Người dùng chưa đăng nhập | Cho phép hoặc từ chối theo chính sách của tài nguyên công khai, không “tự động” buộc tài khoản |

Lưu ý: **ẩn một nút trong giao diện không phải phân quyền**. Với ca T4/T5, thử gửi yêu cầu trực tiếp tới API hoặc tài nguyên tương ứng trong môi trường kiểm thử được phép; kết quả phải do **backend/resource server** kiểm soát.

Tương tự, “MFA đã được đánh dấu complete” trên client chưa phải bằng chứng: hệ thống xác thực phải kiểm chứng bằng chứng hợp lệ và phía ứng dụng phải kiểm tra kết quả từ nguồn đáng tin cậy.

## 17. Một bài tập tình huống: chuyển tiền trong doanh nghiệp

Giả sử một hệ thống thanh toán có ba vai trò:

| Vai trò | Xem giao dịch | Tạo lệnh chuyển | Duyệt lệnh chuyển |
| --- | --- | --- | --- |
| `viewer` | Có | Không | Không |
| `maker` | Có | Có | Không |
| `approver` | Có | Không theo chính sách minh họa | Có |

Chính sách bổ sung:

- Mọi vai trò đều đăng nhập bằng cơ chế xác thực được tổ chức chấp nhận.
- Người duyệt lệnh lớn cần **step-up authentication** gần thời điểm phê duyệt.
- Một người không được vừa tạo vừa tự duyệt cùng giao dịch khi chính sách yêu cầu **separation of duties**.
- Mọi quyết định duyệt cần ghi audit phù hợp.

Xét bốn trường hợp:

**Trường hợp A:** người dùng nhập đúng username của một `approver` nhưng không vượt qua xác thực. Hệ thống phải dừng ở bước **authentication**, không dựa vào role của tài khoản đã được khai để cho truy cập.

**Trường hợp B:** một `maker` đăng nhập bằng phương thức MFA mạnh và gửi yêu cầu phê duyệt. **Authorization** vẫn từ chối vì role không có hành động `approve`; step-up thêm không làm role biến thành `approver`.

**Trường hợp C:** một `approver` đăng nhập đúng, có quyền duyệt, nhưng phiên đã quá lâu. Hệ thống có thể yêu cầu **step-up** trước khi phê duyệt, rồi đánh giá lại các điều kiện khác.

**Trường hợp D:** một `approver` có quyền và xác thực đủ mạnh nhưng chính họ là người tạo giao dịch cần duyệt. Nếu chính sách tách nhiệm vụ áp dụng, hệ thống vẫn **từ chối** do ràng buộc nghiệp vụ.

Bài tập này cho thấy xác thực và phân quyền có thể cùng xuất hiện trong một quyết định nhưng **không đồng nghĩa**: xác thực chứng minh chủ thể; phân quyền cùng các ràng buộc nghiệp vụ quyết định thao tác có được phép hay không.

## 18. Bài tập thực hành và thảo luận

**Bài 1 — Gắn nhãn ba hoạt động.** Với một dịch vụ lưu trữ ảnh, hãy phân loại: người dùng nhập email, xác nhận bằng passkey, xem ảnh của mình, cố xóa ảnh của người khác, và thay đổi vai trò được cấp.

**Bài 2 — Nhận diện hai yếu tố thật.** Xét các cặp: mật khẩu + PIN, mật khẩu + TOTP, mật khẩu + câu hỏi bí mật, mật khẩu + khóa FIDO2. Giải thích vì sao “hai lần nhập” không đủ để kết luận là MFA.

**Bài 3 — Identity proofing.** Một ứng dụng đặt lịch cho phép đăng ký bằng tên tự chọn. Một ngân hàng yêu cầu đối chiếu danh tính trước khi mở tài khoản. Hãy phân biệt yêu cầu identity proofing ở hai môi trường và vì sao cả hai vẫn có thể dùng MFA.

**Bài 4 — Object-level authorization.** Cho người dùng A và B đã đăng nhập. B sở hữu tài liệu số 200, A sở hữu tài liệu số 100. Hãy viết các trường subject, action, resource, context tối thiểu cho yêu cầu A đọc tài liệu 200. Kết quả mong đợi là gì?

**Bài 5 — Step-up đúng mục tiêu.** Một người có quyền thay đổi mật khẩu của **chính** tài khoản mình, nhưng phiên đăng nhập từ nhiều giờ trước. Hãy mô tả khi nào hệ thống yêu cầu xác thực bổ sung và vì sao việc xác thực lại không cấp quyền đổi mật khẩu tài khoản người khác.

**Bài 6 — Đăng nhập liên kết.** Vẽ một sơ đồ có người dùng, IdP, ứng dụng và resource server. Chỉ rõ nơi xác thực, nơi kiểm tra token và nơi quyết định quyền đọc tài liệu.

**Bài 7 — Khôi phục tài khoản.** Người dùng mất thiết bị MFA. Thiết kế ít nhất ba kiểm soát để người thật phục hồi được mà kẻ lừa đảo không dễ thêm thiết bị của mình.

**Bài 8 — Review rủi ro.** Một hệ thống đã bật OTP nhưng vẫn bị lộ dữ liệu vì API không kiểm tra owner ID. Xác định lỗ hổng thuộc lớp nào và nêu biện pháp cần sửa mà không chỉ nói “bật MFA mạnh hơn”.

**Bài 9 — Quyền bị thu hồi.** Một nhân viên chuyển phòng ban trong khi vẫn đăng nhập. Hãy mô tả điều gì cần xảy ra ở lần yêu cầu xem dữ liệu tiếp theo, và những vấn đề có thể có với cache quyền/token đã cấp.

**Bài 10 — Thiết kế bài kiểm thử.** Xây dựng ít nhất sáu ca test bao phủ đăng nhập sai, thiếu MFA, đủ MFA nhưng sai quyền, truy cập sai đối tượng, step-up và khôi phục authenticator. Với mỗi ca, ghi đầu vào, quyết định mong đợi và bằng chứng cần thu thập không chứa bí mật.

### Câu hỏi tự đánh giá

1. Định danh khác xác thực ở điểm nào?
2. Username hoặc mã khách hàng có phải bí mật đủ để xác thực không?
3. Identity proofing khi tạo tài khoản khác gì với authentication khi đăng nhập?
4. Có MFA có đồng nghĩa hệ thống đã xác minh danh tính pháp lý ngoài đời không?
5. Vì sao mật khẩu + PIN thường không phải MFA?
6. Vì sao việc có hai mã OTP không tự động tạo ra hai yếu tố độc lập?
7. Tại sao sinh trắc học mở khóa thiết bị không đồng nghĩa máy chủ nhận hoặc lưu ảnh sinh trắc học?
8. FIDO2/WebAuthn hỗ trợ chống phishing ở đặc điểm giao thức nào?
9. Một người đăng nhập thành công nhưng không có quyền đọc hồ sơ sẽ nhận quyết định gì?
10. RBAC, ABAC và ReBAC khác nhau ở tiêu chí ra quyết định nào?
11. MFA bổ sung ở một giao dịch nhạy cảm có tự cấp quyền duyệt giao dịch cho người chưa có quyền không?
12. Vì sao access token không nên được xem là ID token?
13. Nếu quyền của nhân viên bị thu hồi, phiên đang hoạt động cần được xử lý thế nào?
14. Vì sao một hệ thống có MFA vẫn có thể gặp lỗi broken object-level authorization?
15. Vì sao quy trình khôi phục tài khoản có thể làm suy yếu toàn bộ lợi ích của MFA?
16. Những dữ liệu nào không nên ghi vào audit log, ngay cả khi cần truy vết đăng nhập?

## 19. Bảng thuật ngữ ngắn

| Thuật ngữ | Nghĩa thực hành |
| --- | --- |
| **Identity** | Hồ sơ danh tính của một chủ thể được hệ thống/tổ chức quản lý |
| **Identifier** | Giá trị tham chiếu tới identity, chẳng hạn account ID |
| **Identification** | Khai hoặc xác định danh tính được sử dụng trong một tương tác |
| **Identity proofing** | Kiểm tra bằng chứng để liên kết cá nhân thực với identity khi cần |
| **Authentication** | Kiểm chứng bằng chứng kiểm soát danh tính/authenticator |
| **Authenticator** | Phương tiện tạo bằng chứng xác thực |
| **MFA** | Kết hợp ít nhất hai nhóm yếu tố xác thực phù hợp |
| **Authorization** | Quyết định chủ thể có được thực hiện hành động với tài nguyên không |
| **Least privilege** | Cấp quyền tối thiểu theo nhiệm vụ, phạm vi và thời gian |
| **Step-up authentication** | Yêu cầu xác thực bổ sung khi độ mạnh hoặc độ mới chưa đáp ứng hành động |
| **Session** | Trạng thái duy trì việc người dùng đã xác thực trong một khoảng thời gian |
| **IdP / RP** | Nhà cung cấp danh tính / dịch vụ tin vào bằng chứng xác thực |
| **RBAC / ABAC / ReBAC** | Phân quyền theo vai trò / thuộc tính / quan hệ |
| **Audit** | Ghi nhận sự kiện để kiểm tra, điều tra và quy trách nhiệm theo chính sách |

## 20. Ghi nhớ

- **Định danh** trả lời “đang khai mình là ai?”, **xác thực** trả lời “có bằng chứng hợp lệ không?”, **phân quyền** trả lời “được làm gì với tài nguyên nào?”.
- **Identity proofing** là công việc liên kết tài khoản với con người/danh tính thật khi cần; nó không đồng nhất với việc nhập username hoặc xác thực đăng nhập hàng ngày.
- **MFA** nâng độ tin cậy của xác thực nhờ các yếu tố phù hợp, nhưng **không tự cấp vai trò, không sửa lỗi phân quyền và không bảo vệ mọi phiên bị chiếm đoạt**.
- **Hai bước không nhất thiết là hai yếu tố**. Đánh giá MFA dựa trên loại yếu tố, phương thức, mức độ độc lập, khả năng chống phishing và cách bảo vệ/khôi phục authenticator.
- **Authorization phải kiểm tra quyền của đúng chủ thể đối với đúng hành động, đúng tài nguyên và điều kiện**, kể cả sau khi người dùng đã đăng nhập thành công.
- **Step-up authentication chỉ tăng mức bảo đảm**, không thay thế quyền nghiệp vụ. Người không có quyền vẫn không được phép thao tác sau khi làm thêm MFA.
- **Bảo vệ toàn bộ vòng đời** gồm đăng ký, xác thực, thiết lập phiên, thu hồi quyền, đăng ký thiết bị, phục hồi tài khoản và audit để MFA thực sự phát huy tác dụng.
