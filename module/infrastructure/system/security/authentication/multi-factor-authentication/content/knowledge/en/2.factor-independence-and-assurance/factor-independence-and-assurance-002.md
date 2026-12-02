# Lựa chọn mức bảo đảm xác thực theo mô hình đe dọa

## 1. Tại sao không thể chọn MFA chỉ bằng cách đếm số bước?

Một hệ thống có thể yêu cầu người dùng nhập mật khẩu, mã SMS rồi xác nhận email, nhưng vẫn bị chiếm tài khoản nếu kẻ tấn công điều khiển cùng số điện thoại hoặc hộp thư dùng để khôi phục cả ba bước. Ngược lại, một **passkey có xác minh người dùng tại thiết bị** có thể thực hiện xác thực đa yếu tố trong một tương tác: người dùng sở hữu thiết bị chứa khóa mật mã và phải kích hoạt khóa bằng PIN hoặc sinh trắc học. Số màn hình người dùng nhìn thấy không phản ánh đầy đủ số yếu tố hay độ an toàn.

Để lựa chọn biện pháp phù hợp, câu hỏi quan trọng là: **Nếu người không có quyền đăng nhập thành công, hậu quả lớn đến đâu, bằng những con đường tấn công nào, và cơ chế xác thực nào thực sự cản được các con đường đó?**

Ví dụ:

- Tài khoản chỉ lưu một danh sách sở thích công khai có thể có mức tác động thấp hơn tài khoản quản lý số dư và thông tin thanh toán.
- Cổng quản trị có quyền thay đổi tài khoản của hàng nghìn người dùng phải xét cả việc một lần chiếm quyền có thể lan rộng trên nhiều hệ thống.
- Người dùng thường xuyên gặp phishing tinh vi cần cơ chế chống **đánh cắp và chuyển tiếp mã xác thực**, không chỉ thêm một mã dùng một lần.
- Một phương án rất mạnh trong lúc đăng nhập vẫn có thể bị vô hiệu hóa nếu quy trình **đổi thiết bị, khôi phục tài khoản hoặc bỏ MFA** chỉ dựa vào email đã bị chiếm.

Bài học thuộc phạm vi **bảo mật xác thực nói chung**, áp dụng cho dịch vụ trực tuyến, tổ chức, con người, thiết bị và quy trình vận hành; không gắn với một ngôn ngữ lập trình hay nền tảng cụ thể.

Sau bài học, người học có thể xác định các yếu tố xác thực độc lập, xây dựng mô hình đe dọa, chọn mức bảo đảm xác thực (Authentication Assurance Level — **AAL**), so sánh phương thức MFA, nhận ra các đường vòng yếu và ghi lại quyết định để có thể kiểm chứng.

## 2. Từ yếu tố xác thực đến mức bảo đảm

### 2.1. Ba họ yếu tố chính

| Họ yếu tố | Câu hỏi kiểm tra | Ví dụ | Rủi ro điển hình |
|---|---|---|---|
| **Điều bạn biết** (*knowledge*) | Bạn biết bí mật nào? | Mật khẩu, PIN sử dụng như bí mật độc lập | Phishing, tái sử dụng mật khẩu, quan sát, lộ dữ liệu |
| **Điều bạn có** (*possession*) | Bạn kiểm soát vật/khóa nào? | Khóa bảo mật, thiết bị tạo OTP, thẻ thông minh, private key được bảo vệ | Mất thiết bị, sao chép hoặc xuất khóa, chiếm số điện thoại |
| **Điều thuộc về bạn** (*inherence*) | Đặc điểm sinh trắc học nào được kiểm tra? | Dấu vân tay, nhận diện khuôn mặt có cơ chế kiểm tra phù hợp | Giả mạo, lỗi nhận dạng, lộ mẫu sinh trắc, chống giả mạo không đủ |

**Hai mật khẩu không tạo MFA** vì đều là yếu tố *biết*. Mật khẩu cộng câu hỏi bí mật hoặc mật khẩu cộng mã PIN do người dùng ghi nhớ cũng không tự trở thành hai loại yếu tố khác nhau. Địa chỉ IP, vị trí địa lý, giờ truy cập và điểm uy tín thiết bị là **tín hiệu rủi ro**, không phải yếu tố xác thực bổ sung.

Sinh trắc học cần được hiểu cẩn thận: theo NIST SP 800-63B-4, một đặc điểm sinh trắc **không phải authenticator hoàn chỉnh khi đứng một mình**. Nó phải gắn với một **physical authenticator** hoặc quá trình kích hoạt authenticator đáp ứng yêu cầu. Người dùng mở khóa điện thoại bằng dấu vân tay không mặc nhiên chứng minh dịch vụ từ xa đã kiểm tra được một yếu tố sinh trắc học hợp lệ; cần xét giao thức và cơ chế bảo vệ khóa bên dưới.

### 2.2. Phân biệt factor, authenticator, channel và bước giao diện

Một **yếu tố** là loại bằng chứng (biết/có/là). Một **authenticator** là đối tượng hoặc cơ chế chứng minh quyền kiểm soát bằng chứng, ví dụ thiết bị chứa private key. Một **kênh** là đường trao đổi thông điệp, chẳng hạn trình duyệt, ứng dụng di động hay mạng viễn thông. Một **bước giao diện** chỉ là tương tác mà người dùng thấy.

Do đó:

- Mật khẩu + PIN trên cùng màn hình: **hai bước nhập**, cùng yếu tố *biết*; không phải MFA.
- Mật khẩu + TOTP từ ứng dụng đã đăng ký: có thể là hai yếu tố *biết* và *có*, nhưng vẫn phải đánh giá phishing và sự phụ thuộc thiết bị.
- Khóa FIDO2/WebAuthn được kích hoạt bằng PIN/sinh trắc: có thể là **một multi-factor cryptographic authenticator** trong một lần xác thực; không cần hai thiết bị tách biệt để được coi là đa yếu tố.
- Mật khẩu + email OTP: có thể tạo thêm một bước kiểm soát, nhưng mức độc lập yếu nếu chính email được phục hồi bằng cùng mật khẩu hoặc cùng tài khoản đã bị chiếm; không nên mặc nhiên gắn nhãn AAL2.

### 2.3. Mức bảo đảm không chỉ là số lượng factor

**AAL** phản ánh mức độ tin cậy rằng người đang xác thực thật sự kiểm soát authenticator đã gắn với tài khoản. Nó bao gồm loại yếu tố, giao thức, khả năng chống phát lại, chống phishing, khóa phần cứng, cách kích hoạt, quản lý authenticator và những yêu cầu khác.

Một phương thức hai yếu tố dễ bị phishing không đương nhiên mạnh hơn một phương thức dùng khóa mật mã gắn với tên dịch vụ và yêu cầu xác minh người dùng. **Đạt AAL** cũng không đồng nghĩa tài khoản không thể bị chiếm qua cookie phiên, malware, hỗ trợ khách hàng hoặc quy trình khôi phục.

## 3. Tính độc lập: phải hỏi 'một sự cố đánh bại được mấy yếu tố?'

MFA phát huy tác dụng khi kẻ tấn công **không dễ dàng vượt qua tất cả bằng cùng một sự kiện**. Đây là câu hỏi về *đường phụ thuộc và cơ chế lỗi chung*, không chỉ về việc hai màn hình sử dụng hai công nghệ khác nhau.

```mermaid
flowchart TD
  A[Kẻ tấn công có một điểm xâm nhập] --> B{Điểm đó kiểm soát gì?}
  B --> C[Mật khẩu hoặc dữ liệu phiên]
  B --> D[Thiết bị, email, SMS, app OTP]
  B --> E[Quy trình đổi/khôi phục authenticator]
  C --> F{Còn yếu tố độc lập phải vượt qua?}
  D --> F
  E --> F
  F -->|Có| G[Khả năng chiếm tài khoản bị giảm]
  F -->|Không| H[MFA bị vô hiệu hóa bởi một lỗi chung]
```

| Kết hợp | Hai loại yếu tố? | Rủi ro phụ thuộc chung | Nhận xét |
|---|---|---|---|
| Mật khẩu + câu hỏi bảo mật | Không, đều là điều biết | Dữ liệu cá nhân lộ, phishing chung | Không gọi là MFA |
| Mật khẩu + SMS OTP | Có thể là biết + có | SIM swap, lừa tổng đài, điện thoại bị chiếm, phishing chuyển tiếp OTP | Có giá trị hơn mật khẩu đơn lẻ trong một số tình huống nhưng không chống phishing |
| Mật khẩu + TOTP | Có thể là biết + có | Malware thiết bị, seed OTP bị sao chép, phishing thời gian thực | Mức bảo vệ tốt hơn mật khẩu đơn lẻ nhưng OTP vẫn bị relay |
| Mật khẩu + email OTP | Không chắc độc lập trên thực tế | Email dùng chung thông tin đăng nhập/khôi phục | Không mặc nhiên coi là MFA mạnh |
| Mật khẩu + push phê duyệt | Thường là biết + có khi triển khai đúng | MFA fatigue, push bombing, đánh cắp session, thiết bị bị chiếm | Cần number matching/ngữ cảnh và chống lặp thông báo; chưa phải phishing-resistant |
| Passkey có user verification | Có thể kết hợp có + biết/là trong một authenticator | Compromise endpoint, khôi phục tài khoản, khóa đồng bộ | Thường chống phishing khi triển khai WebAuthn đúng; đánh giá AAL theo loại khóa và yêu cầu thực tế |
| Khóa bảo mật hardware + PIN hoặc sinh trắc cục bộ | Có + biết/là | Mất khóa, lỗ hổng thiết bị, recovery yếu | Có thể phù hợp yêu cầu cao; **không tự động được chứng nhận AAL3** |

**Một thiết bị không có nghĩa là chỉ một yếu tố.** NIST cho phép *multi-factor authenticator* thực hiện hai yếu tố trong một lần xác thực, chẳng hạn khóa mật mã trong thiết bị được kích hoạt bằng biometric. Nhưng nếu cả mật khẩu và seed TOTP đều nằm dưới cùng một phiên hệ điều hành đã bị malware chiếm, mức độc lập vận hành sẽ kém hơn kỳ vọng.

### 3.1. Kiểm tra bốn kiểu phụ thuộc

1. **Cùng bí mật:** hai bước dùng lại một password, PIN được suy ra từ password, hoặc cùng dữ liệu khôi phục.
2. **Cùng thiết bị/hệ điều hành:** key, OTP, email và session đều có thể bị đọc/điều khiển sau một lần compromise thiết bị.
3. **Cùng quyền quản trị:** một admin hoặc helpdesk có thể bỏ cả hai yếu tố mà không xác minh đủ mạnh.
4. **Cùng quy trình khôi phục:** mất thiết bị nhưng chỉ cần điều khiển inbox để đăng ký authenticator mới hoặc gỡ MFA cũ.

Độ độc lập không phải thuộc tính chỉ tính từ nhãn 'SMS' hay 'app OTP'. Cần đánh giá **đăng ký ban đầu, nơi giữ khóa, phương thức kích hoạt, recovery, quyền quản trị và giao thức xác thực**.

## 4. NIST SP 800-63-4: ba mức AAL và ý nghĩa lựa chọn

Tham chiếu chính của bài là **NIST SP 800-63B-4**, xuất bản chính thức **tháng 7/2025**, thuộc bộ **NIST SP 800-63-4**. Đây là tiêu chuẩn hướng dẫn danh tính số cho các trường hợp áp dụng tương ứng, đặc biệt các hệ thống liên bang Hoa Kỳ; tổ chức khác có thể tham khảo theo rủi ro và nghĩa vụ của mình. **Không tuyên bố mọi doanh nghiệp tại mọi quốc gia bắt buộc tuân thủ toàn bộ NIST**.

| Mức | Ý nghĩa | Yếu tố/giao thức cốt lõi | Chống phishing theo SP 800-63B-4 |
|---|---|---|---|
| **AAL1** | Tin cậy cơ bản vào quyền kiểm soát authenticator | Có thể dùng một yếu tố; khuyến khích cung cấp MFA | Không bắt buộc |
| **AAL2** | Tin cậy cao hơn qua **hai yếu tố phân biệt** | Hai yếu tố hoặc một multi-factor authenticator; cryptography được chấp nhận, chống replay theo yêu cầu | **Phải cung cấp ít nhất một lựa chọn chống phishing**; khuyến khích sử dụng, trừ các nhóm có nghĩa vụ riêng |
| **AAL3** | Tin cậy rất cao vào authenticator đã gắn với tài khoản | Xác thực khóa công khai chống phishing, **private key không xuất được**, bảo vệ bằng phần cứng và yếu tố thứ hai theo cấu hình hợp lệ | **Bắt buộc dùng** cơ chế chống phishing trong lần xác thực đạt AAL3 |

Lưu ý rất dễ bị nhầm: yêu cầu AAL2 **phải cung cấp phương thức chống phishing** không đồng nghĩa **mọi lần đăng nhập AAL2 đều phải dùng phương thức đó** theo quy tắc NIST chung. Một số cơ quan/đối tượng bị áp dụng nghĩa vụ cụ thể nghiêm hơn; tổ chức cũng có thể đặt chính sách bắt buộc FIDO/WebAuthn cho nhóm người dùng rủi ro cao.

### 4.1. AAL1 không đồng nghĩa 'không cần bảo vệ'

AAL1 cho phép đăng nhập một yếu tố nhưng vẫn cần kênh truyền được xác thực và bảo vệ, cơ chế xác thực đáp ứng chuẩn và quản lý phiên phù hợp. Nếu một dịch vụ không có tài khoản/không cần xác thực, tổ chức có thể quyết định **không cần quy trình đăng nhập** cho chức năng đó thay vì gắn nhãn AAL1 một cách hình thức.

Một ứng dụng rủi ro thấp vẫn có thể **tự nguyện triển khai MFA** vì phishing phổ biến và chi phí hỗ trợ sau chiếm tài khoản có thể cao. AAL1 là mức yêu cầu tối thiểu theo đánh giá ban đầu, không phải giới hạn tối đa được phép triển khai.

### 4.2. AAL2: hai yếu tố là điều kiện cần, chưa đủ cho chống phishing

NIST cho phép AAL2 với một multi-factor authenticator hoặc kết hợp hai yếu tố riêng phù hợp. Ví dụ **mật khẩu + TOTP** có thể đáp ứng một phần cấu trúc hai yếu tố ở AAL2, nhưng hệ thống còn phải thỏa các yêu cầu kỹ thuật của authenticator, verifier, giao thức, replay resistance, quản lý vòng đời và **cung cấp lựa chọn chống phishing**.

Nếu một nhà cung cấp chỉ đưa ra password + SMS OTP và không có lựa chọn chống phishing, **không thể chỉ nhìn thấy hai màn hình rồi tuyên bố toàn bộ giải pháp tuân thủ SP 800-63B-4 ở AAL2**. Phải đối chiếu toàn bộ yêu cầu chuẩn và bối cảnh pháp lý cụ thể.

### 4.3. AAL3: không phải 'AAL2 cộng thêm một SMS'

AAL3 đòi hỏi **cryptographic authenticator** bảo vệ private key không cho export, chống phishing, dùng public-key cryptography và đáp ứng các yêu cầu về bảo vệ phần cứng, replay resistance, authentication intent và kiểm định có liên quan. Một **syncable passkey** có khóa được đồng bộ qua hệ sinh thái thiết bị thường có khả năng xuất/khôi phục khóa, vì vậy **không được dùng để đáp ứng AAL3** theo NIST 2025, dù nó vẫn có thể là lựa chọn chống phishing rất tốt cho các trường hợp AAL2 phù hợp.

**Không phải khóa bảo mật nào cũng tự động đạt AAL3.** Cần xem loại authenticator, cấu hình kích hoạt bằng yếu tố thứ hai, khả năng xuất khóa, xác minh intent, chứng cứ kiểm định yêu cầu và vòng đời đăng ký/khôi phục. Chọn sản phẩm chỉ bằng nhãn 'FIDO2' hoặc 'hardware key' là chưa đủ để khẳng định tuân thủ AAL3.

### 4.4. AAL khác IAL và FAL

| Mức bảo đảm | Câu hỏi trả lời | Không được suy ra |
|---|---|---|
| **IAL — Identity Assurance Level** | Người đăng ký đã được xác minh danh tính ngoài đời ở mức nào? | AAL3 không chứng minh người dùng đã trải qua IAL3 |
| **AAL — Authentication Assurance Level** | Phiên xác thực hiện tại tin cậy thế nào vào quyền kiểm soát authenticator? | Không chứng minh danh tính gốc hoặc quyền nghiệp vụ đúng |
| **FAL — Federation Assurance Level** | Assertion/liên kết giữa IdP và dịch vụ tin cậy tới đâu? | SSO đăng nhập thành công không mặc nhiên chuyển AAL mạnh sang mọi RP |

Một tài khoản do kẻ tấn công đăng ký bằng danh tính giả vẫn có thể dùng authenticator rất mạnh. Ngược lại, một danh tính đã kiểm tra giấy tờ nghiêm ngặt vẫn có thể bị chiếm khi mật khẩu bị phishing. Cần chọn **IAL, AAL, FAL riêng theo rủi ro tương ứng**; đây là các trục phối hợp chứ không phải tên gọi thay thế nhau.

## 5. Từ mô hình đe dọa đến AAL ban đầu

NIST SP 800-63-4 mô tả quy trình **Digital Identity Risk Management (DIRM)** theo năm bước: xác định dịch vụ, đánh giá tác động ban đầu, chọn mức bảo đảm ban đầu, điều chỉnh/ghi nhận quyết định và giám sát cải tiến. Cách làm thực tế:

```mermaid
flowchart TD
  A[1. Xác định dịch vụ, nhóm người dùng và giao dịch] --> B[2. Đánh giá hậu quả nếu bị mạo danh]
  B --> C[3. Chọn AAL ban đầu theo mức tác động]
  C --> D[4. Lập mô hình đe dọa và kiểm tra giới hạn MFA]
  D --> E[Chọn authenticator, recovery và kiểm soát bổ trợ]
  E --> F[5. Theo dõi gian lận, lỗi trải nghiệm, thay đổi đe dọa]
  F -->|Cần đánh giá lại| B
```

### Bước 1 — Xác định chính xác quyền và đối tượng

Với một dịch vụ, lập danh sách các **nhóm vai trò** và **giao dịch** thực tế: người xem nội dung, người sở hữu tài khoản, nhân viên hỗ trợ, quản trị viên, đối tác, tài khoản tự động hóa. Cùng một ứng dụng có thể cần mức AAL khác nhau cho người đọc và người có quyền xuất dữ liệu hàng loạt.

Hỏi: người dùng có thể **đọc, thay đổi, xóa, chuyển tiền, xuất dữ liệu, gán quyền hay thêm authenticator** nào? Một quyền tưởng nhỏ như đổi địa chỉ email khôi phục có thể mở đường tới chiếm tài khoản hoàn toàn.

### Bước 2 — Đánh giá tác động nếu người lạ xác thực thành công

Hậu quả cần xét cho **chủ tài khoản, những người bị ảnh hưởng và tổ chức**:

| Loại tác động | Câu hỏi khảo sát | Ví dụ |
|---|---|---|
| Tài chính | Có thể chiếm đoạt tiền, tạo khoản nợ, gây tổn thất lớn? | Lệnh chuyển tiền hoặc thay thông tin nhận thanh toán |
| Riêng tư | Có đọc/tiết lộ dữ liệu cá nhân hoặc dữ liệu nhạy cảm? | Hồ sơ khách hàng, dữ liệu sức khỏe, thông tin liên lạc |
| An toàn/con người | Chiếm quyền có thể làm hệ thống gây nguy hiểm? | Thay cấu hình điều khiển quy trình vật lý |
| Vận hành | Có gián đoạn dịch vụ, phá hủy dữ liệu hoặc ảnh hưởng hàng loạt? | Quản trị viên vô hiệu hóa các tài khoản |
| Pháp lý/uy tín | Có vi phạm nghĩa vụ, thiệt hại niềm tin hoặc hợp đồng? | Rò rỉ dữ liệu quy mô lớn |
| Quyền tự chủ người dùng | Có tước quyền truy cập chính đáng hoặc gây khó khăn đặc biệt cho nhóm dễ bị tổn thương? | Bị khóa tài khoản không có cơ chế cứu trợ |

Phải xem **mức ảnh hưởng nghiêm trọng nhất có cơ sở**, không lấy trung bình các tác động nhỏ để che một hậu quả lớn. Đồng thời không suy luận 'có dữ liệu cá nhân = AAL3' trong mọi hệ thống; cần đánh giá cụ thể và áp dụng các nghĩa vụ pháp luật liên quan.

### Bước 3 — Chọn AAL ban đầu từ mức tác động

Theo quy trình NIST 800-63-4 cho đánh giá ban đầu:

| Mức tác động khi xác thực sai | AAL ban đầu trong DIRM |
|---|---|
| **Thấp (low)** | **AAL1** |
| **Trung bình (moderate)** | **AAL2** |
| **Cao (high)** | **AAL3** |

Đây là **ánh xạ khởi điểm** trong phương pháp NIST, **không phải kết luận cuối** hoặc quy định bắt buộc chung cho mọi tổ chức. Các bước tiếp theo phải xét khả năng triển khai, khả năng tiếp cận, quyền riêng tư, đe dọa hiện thời và kiểm soát bổ sung. Nếu điều chỉnh mức hoặc chọn phương án không đáp ứng chuẩn gốc, phải **ghi rõ căn cứ, rủi ro tồn dư và quyết định chấp nhận rủi ro**; không tự gắn nhãn AAL3 cho một hệ thống thiếu điều kiện của AAL3.

### Bước 4 — Lập mô hình đe dọa thực tế

Với từng đường truy cập, xác định **đối tượng tấn công, tài sản mục tiêu, điểm xâm nhập, năng lực, đường đi và kiểm soát đang có**. Thêm các cuộc tấn công có khả năng xảy ra trong bối cảnh của mình, không chỉ sao chép một danh sách chung.

| Thành phần threat model | Ví dụ cần ghi |
|---|---|
| Tài sản | Tài khoản người dùng, dữ liệu, quyền admin, secret và session |
| Kẻ tấn công | Phishing-as-a-service, kẻ có mật khẩu lộ, insider, người chiếm số điện thoại |
| Entry point | Form login, SSO, API session, reset password, trợ giúp khách hàng |
| Attack path | Phishing → lấy OTP → đăng nhập; malware → lấy session; helpdesk → reset MFA |
| Kiểm soát | WebAuthn, chính sách thiết bị, giám sát đăng nhập, bảo vệ recovery |
| Hậu quả và residual risk | Quyền bị sử dụng trái phép, độ lan rộng, khả năng phát hiện/khôi phục |

Một đường tấn công thường bị bỏ sót là **authentication success → session token bị đánh cắp → hành động nguy hiểm**. MFA tại lúc login không tự bảo vệ cookie phiên đã bị chiếm; cần thêm bảo vệ phiên, step-up và giám sát giao dịch.

### Bước 5 — Theo dõi thực tế và đánh giá lại

Sau triển khai, cần xem số lần chiếm tài khoản, MFA prompt đáng ngờ, khóa thiết bị mất, số lượt reset MFA, thất bại enrollment, hỗ trợ người dùng, tỷ lệ sử dụng khóa chống phishing và mức tiếp cận cho người có nhu cầu đặc biệt. Một chính sách AAL phù hợp ngày ban hành có thể lỗi thời khi quy trình recovery đổi hoặc hình thức tấn công phát triển.

## 6. Ma trận đe dọa và cơ chế xác thực phù hợp

| Đe dọa | Cách tấn công điển hình | Phương án giảm rủi ro | Giới hạn cần nhớ |
|---|---|---|---|
| Mật khẩu lộ/credential stuffing | Dùng password bị rò từ dịch vụ khác | MFA thực sự độc lập; password không tái sử dụng; chống thử hàng loạt | MFA không chặn được việc reset qua kênh yếu |
| Phishing theo thời gian thực | Trang giả thu password và OTP rồi relay tức thời | **Phishing-resistant WebAuthn/FIDO2**, giao thức gắn với verifier | OTP/SMS/push xác nhận thông thường không chống relay |
| SIM swap/chuyển số | Kẻ tấn công chiếm số nhận SMS OTP | Khóa mật mã hoặc app authenticator phù hợp; bảo vệ telecom/recovery | Vẫn có nguy cơ thiết bị bị chiếm hoặc fallback SMS |
| MFA fatigue/push bombing | Gửi liên tục yêu cầu xác nhận, người dùng bấm chấp thuận | Giới hạn tần suất, number matching/ngữ cảnh, phát hiện bất thường; ưu tiên phishing-resistant | Number matching giảm sai sót nhưng không biến push thành WebAuthn |
| Malware thiết bị | Đọc seed OTP, thao tác phiên hoặc đánh cắp cookie | Khóa private key được bảo vệ, xác minh intent, hardening thiết bị, bảo vệ phiên | Thiết bị bị điều khiển có thể gây hành động sau login |
| Mất/đánh cắp authenticator | Kẻ xấu sở hữu điện thoại hoặc security key | Kích hoạt bằng PIN/biometric, revoke, giới hạn thử, backup authenticator | Nếu PIN lộ cùng thiết bị, mức độc lập suy giảm |
| Helpdesk bị lừa | Đổi số điện thoại, gỡ MFA, cấp lại quyền | Quy trình reset mạnh, xác minh nhiều tín hiệu độc lập, giới hạn quyền nhân viên | Đây là đường vòng không giải quyết bằng AAL của màn hình login |
| Chiếm session | Trộm cookie sau khi người dùng đã xác thực | Cookie bảo mật, chống XSS, giới hạn phiên, reauth/step-up cho hành động nhạy cảm | Bắt người dùng nhập OTP thêm mỗi ngày chưa chắc chặn được cookie theft |
| IdP/nhà cung cấp bị xâm nhập | Vượt qua lớp phát hành assertion hoặc enrollment | Kiểm soát đặc quyền IdP, giám sát, xác thực mạnh cho admin, FAL phù hợp | Dịch vụ phụ thuộc tập trung vẫn có rủi ro tồn dư |

**Mô hình đe dọa quyết định thứ tự ưu tiên.** Với người dùng mục tiêu của chiến dịch phishing, một token nhập tay có thể không phù hợp dù có hai yếu tố. Với quản trị viên quyền cao, ngoài phương thức AAL cao còn cần phân tách quyền, thiết bị đáng tin và quy trình phê duyệt thay đổi.

## 7. So sánh các phương thức thường gặp theo mục tiêu bảo vệ

| Phương thức | Bằng chứng chính | Chống phishing? | Điểm mạnh | Hạn chế quan trọng |
|---|---|---|---|---|
| Mật khẩu đơn lẻ | Điều biết | Không | Dễ triển khai, phổ biến | Dễ bị lộ, tái sử dụng, đoán hoặc phishing |
| Password + SMS OTP | Biết + kênh/thiết bị nhận mã | **Không** | Triển khai rộng ở nơi chưa có lựa chọn khác | SIM swap, interception, relay và fallback yếu |
| Password + TOTP app | Biết + authenticator giữ seed | **Không** | Không lệ thuộc tin nhắn viễn thông; dễ phổ biến | Mã nhập tay bị phishing/relay, seed có thể bị sao chép |
| Password + push approve | Biết + thiết bị xác nhận | **Không**, nếu chỉ có push thông thường | Thuận tiện cho người dùng | Fatigue, đánh lừa ngữ cảnh, xác nhận sai |
| Passkey đồng bộ có user verification | Private key + PIN/biometric kích hoạt, tùy triển khai | **Có thể có**, với WebAuthn triển khai đúng | Tránh OTP nhập tay, đăng nhập tiện lợi | Phải đánh giá đồng bộ/khôi phục, không đáp ứng AAL3 do key có thể export |
| Khóa FIDO2 phần cứng với user verification | Private key được bảo vệ + yếu tố kích hoạt | **Có**, nếu đúng giao thức | Chống phishing mạnh, khóa thường không rời thiết bị | Mất khóa, chi phí, enrolment, chứng nhận/AAL cần xác minh |
| Smart card/chứng chỉ mật mã có PIN | Khóa chứng chỉ + điều biết | **Phụ thuộc giao thức và triển khai** | Phù hợp nhiều môi trường quản trị nghiêm ngặt | Quản lý PKI, cấp phát/thu hồi thẻ, verifier binding |

Đây là **bảng đánh giá định tính**, không phải chứng nhận AAL cho một sản phẩm. Phương thức giống nhau về tên vẫn có cấu hình, firmware, cách lưu khóa, giao thức và quy trình khôi phục rất khác. Phải xác minh trên hệ thống thực và theo tiêu chuẩn đang áp dụng.

### 7.1. OTP đúng nhưng phiên đăng nhập vẫn có thể bị lừa

Mã OTP có thời gian sống ngắn và sử dụng một lần làm giảm một số kiểu phát lại, nhưng kẻ tấn công có thể đặt một trang giả trước dịch vụ thật, lấy OTP **ngay lúc người dùng nhập** rồi dùng nó trước khi hết hạn. Đây là **adversary-in-the-middle (AiTM)** hoặc relay theo thời gian thực.

Vì vậy, **OTP không phải phishing-resistant authenticator theo NIST SP 800-63B-4**. Tăng số chữ số OTP hoặc chuyển từ SMS sang TOTP không tự tạo ràng buộc giao thức giữa đáp án và đúng trang/dịch vụ mà người dùng định truy cập.

### 7.2. FIDO2/WebAuthn giúp khác biệt ở đâu?

WebAuthn/FIDO sử dụng **thử thách được ký bằng private key**. Giao thức xác minh ràng buộc với tên dịch vụ (*verifier-name binding*, thường thông qua RP ID/origin), do đó một trang phishing có domain khác không thể đơn giản lấy rồi tái sử dụng lời đáp xác thực hợp lệ cho tên dịch vụ thật.

Đặc tính chống phishing này **không đến từ việc nút xác nhận nhìn đẹp hơn**, mà từ giao thức mật mã và ràng buộc với đúng bên xác minh. Tuy nhiên, WebAuthn không tự ngăn được mọi mã độc trên endpoint, hệ thống cấp quyền sai, social engineering trong recovery hoặc kẻ đã kiểm soát session sau login.

### 7.3. Cùng điện thoại: có thể là MFA nhưng rủi ro tập trung

Một trường hợp phổ biến là người dùng đăng nhập trên điện thoại và nhận TOTP/push cũng trên điện thoại đó. **Không thể kết luận tự động 'không phải MFA' chỉ vì cùng thiết bị**; nếu authenticator và yếu tố kích hoạt đúng chuẩn, hai yếu tố vẫn có thể tồn tại.

Nhưng trong threat model, **compromise hệ điều hành, quyền truy cập khóa, ứng dụng độc hại và tài khoản đồng bộ** là đường lỗi chung. Với đối tượng rủi ro cao, ưu tiên cơ chế khóa mật mã được phần cứng bảo vệ hoặc thiết bị tách biệt, xác minh user intent và yêu cầu bảo vệ khi thay authenticator.

## 8. Khôi phục tài khoản và thay đổi yếu tố: điểm yếu có thể hạ thấp toàn bộ hệ thống

Một phương án xác thực mạnh lúc login sẽ không tạo ra mức bảo đảm tổng thể tương ứng nếu người dùng hoặc kẻ tấn công có thể **bỏ qua** nó thông qua recovery yếu.

```mermaid
flowchart TD
  A[Đăng nhập chính bằng khóa chống phishing] --> B{Không còn authenticator?}
  B -->|Không| C[Phiên xác thực mạnh]
  B -->|Có| D[Quy trình recovery]
  D --> E{Chỉ cần email/SMS bị chiếm?}
  E -->|Có| F[Đường vòng làm suy yếu bảo vệ tài khoản]
  E -->|Không| G[Xác minh và phê duyệt theo mức rủi ro]
  G --> H[Thu hồi thiết bị cũ và đăng ký mới an toàn]
```

Các trường hợp bắt buộc kiểm tra trong thiết kế MFA:

1. **Đăng ký lần đầu:** ai xác minh người đăng ký sở hữu authenticator và liên kết nó với đúng tài khoản? Kẻ đang nắm một phiên bị chiếm có được thêm authenticator của mình không?
2. **Đăng ký thiết bị thứ hai:** phải dùng yếu tố đang đăng ký hoặc quy trình step-up đủ mạnh; thông báo cho chủ tài khoản qua kênh độc lập phù hợp.
3. **Mất hoặc hỏng thiết bị:** chuẩn bị backup authenticator/recovery method an toàn, tránh biến hỗ trợ khách hàng thành cách bỏ mọi yếu tố.
4. **Đổi số điện thoại/email:** coi là hành động nhạy cảm vì nó có thể thay đổi đường recovery, không chỉ là sửa hồ sơ.
5. **Thu hồi:** người dùng/nhân viên có quyền phải loại bỏ authenticator bị mất, chấm dứt phiên đáng ngờ và giám sát thiết bị mới được thêm.
6. **Khôi phục ngoại lệ:** với tài khoản giá trị cao cần quy trình có bằng chứng, giám sát, phê duyệt phù hợp và khả năng khiếu nại; các bản ghi phải tôn trọng quyền riêng tư.

**Quy tắc quyết định:** đường recovery không nên dễ bị lợi dụng hơn login mà nó thay thế. Nếu phương án dự phòng là password + SMS trong khi login chính dùng khóa chống phishing, kẻ tấn công có thể **chủ động chọn đường yếu hơn**. Đánh giá lựa chọn fallback như một phần của **mức bảo đảm thực tế**, không phải một tiện ích phụ.

## 9. Chọn mức AAL cho từng nhóm người dùng và giao dịch

Không phải mọi màn hình trong cùng hệ thống đều có hậu quả giống nhau. Ví dụ một người đọc bài viết miễn phí, một người xem hóa đơn, một nhân viên hỗ trợ và một quản trị viên toàn hệ thống có các quyền rất khác.

| Nhóm/giao dịch giả định | Tác động nếu bị mạo danh | AAL khởi điểm tham khảo | Lựa chọn thực tế cần xem xét |
|---|---|---|---|
| Khách chỉ đọc nội dung công khai | Thấp hoặc không cần đăng nhập | Có thể **không cần xác thực**; nếu tạo tài khoản ít rủi ro thì xét AAL1 | Tránh thu thập thông tin không cần thiết; cung cấp MFA nếu có tài khoản |
| Người dùng xem hồ sơ cá nhân/hóa đơn | Trung bình tùy dữ liệu và nghĩa vụ | Thường xét AAL2 | Phương thức hai yếu tố phù hợp, **có lựa chọn chống phishing**, bảo vệ recovery |
| Người dùng thay phương thức nhận tiền | Có thể cao về tài chính | Có thể cần AAL cao hơn hoặc step-up + kiểm soát giao dịch | Phishing-resistant, reauth, kiểm soát thay đổi người thụ hưởng |
| Nhân viên hỗ trợ đổi authenticator cho người khác | Cao vì có thể mở đường account takeover | Xem xét AAL3 theo đánh giá tác động hoặc chính sách rủi ro cao tương ứng | Phân quyền, audit, hạn chế override, phê duyệt và giám sát |
| Quản trị hệ thống có quyền ảnh hưởng diện rộng | Cao | AAL3 là khởi điểm theo ánh xạ high-impact của NIST | Authenticator đủ tiêu chuẩn, thiết bị quản trị bảo vệ tốt, quyền tối thiểu |
| Dịch vụ chỉ có token API machine-to-machine | Không phải bài toán người dùng nhập MFA trực tiếp | AAL người dùng không ánh xạ máy móc cho mọi workload identity | Thiết kế workload authentication riêng, quản lý khóa, định danh và ủy quyền |

Các lựa chọn trong bảng là **minh họa phân tích rủi ro**, không phải thông báo rằng mọi tài khoản hỗ trợ bắt buộc AAL3 theo luật. Định mức chính thức còn phụ thuộc lĩnh vực, quy định, nghĩa vụ hợp đồng và mức tác động đã được phê duyệt.

### 9.1. Cần tách login khỏi các hành động nhạy cảm

Một người dùng có thể đăng nhập bằng AAL2 cho hoạt động thường ngày nhưng khi **đổi email phục hồi, thêm khóa mới, xuất dữ liệu hàng loạt hoặc cấp quyền quản trị** thì cần bước xác minh mạnh hơn, gọi là **step-up authentication**.

Ví dụ:

```text
Đăng nhập xem thông tin thông thường
   → Phiên có mức bảo đảm phù hợp
   → Người dùng yêu cầu thay tài khoản nhận tiền
   → Kiểm tra ngữ cảnh, tuổi phiên và mức bảo đảm hiện tại
   → Nếu chưa đạt: thực hiện bước xác thực bổ sung đúng yêu cầu
   → Kiểm tra quyền/phê duyệt và nội dung giao dịch
   → Chỉ sau đó mới chấp thuận thay đổi
```

**Không phải cứ hiện một mã OTP nữa là session đạt AAL3.** Step-up chỉ nâng mức bảo đảm khi **toàn bộ phương thức bổ sung và phiên mới** đáp ứng các yêu cầu của mức cao hơn. AAL3 không hình thành từ password + TOTP + SMS nếu thiếu cơ chế khóa không xuất được và chống phishing bắt buộc.

## 10. Giao dịch, phiên và thời điểm tái xác thực

Một phiên có thể còn tồn tại nhiều giờ sau lần login mạnh. Trong khoảng đó, rủi ro session hijacking, thiết bị dùng chung, cookie theft hoặc phân quyền thay đổi khiến quyết định xác thực ban đầu không còn đủ.

Theo NIST SP 800-63B-4, thời gian tái xác thực được định hướng theo mức AAL, với các chi tiết phải đối chiếu tài liệu normative:

| Mức | Giới hạn/thời điểm tái xác thực nổi bật |
|---|---|
| AAL1 | Phải có overall session timeout; **khuyến nghị** tối đa khoảng 30 ngày; inactivity timeout có thể không bắt buộc |
| AAL2 | **Khuyến nghị** overall không quá 24 giờ, inactivity không quá 1 giờ; có quy định về hình thức tái xác thực khi chỉ hết inactivity timeout |
| AAL3 | **Bắt buộc** overall không quá 12 giờ; **khuyến nghị** inactivity không quá 15 phút; tái xác thực phải đáp ứng yêu cầu AAL3 tương ứng |

Đây không phải các giá trị 'copy vào mọi sản phẩm'. Dịch vụ có nguy cơ cao có thể đặt giới hạn ngắn hơn; phải cân bằng an toàn, sự tiếp cận và khả năng làm việc. Tín hiệu như IP mới, thiết bị lạ, phiên lâu hoặc hành động có giá trị lớn có thể kích hoạt kiểm tra lại, nhưng **tín hiệu rủi ro không thay thế yếu tố xác thực** và không tự thay đổi AAL.

Một giao dịch giá trị lớn còn có thể cần **transaction authorization**: người dùng biết chính xác hành động sẽ được phê duyệt, ví dụ số tiền và người nhận. Xác thực danh tính thành công không tự chứng minh người dùng đã phê duyệt **đúng chi tiết** giao dịch nếu malware thay đổi nội dung sau bước đăng nhập.

## 11. Tài khoản giá trị cao: ví dụ threat model có tính toán

Giả sử tổ chức có một cổng quản trị dùng để cấp quyền cho người khác và xem dữ liệu khách hàng. Nhóm phân tích định nghĩa:

| Mục | Giá trị minh họa |
|---|---|
| Tài sản | Quyền quản trị tài khoản và dữ liệu khách hàng |
| Đối tượng | Admin nội bộ, kẻ tấn công có mật khẩu lộ, kẻ phishing tinh vi |
| Đường tấn công chính | Phishing/AiTM, chiếm thiết bị, lừa helpdesk reset factor, cướp session |
| Hậu quả giả định | Cấp quyền trái phép và truy cập dữ liệu diện rộng |
| Mức tác động | **Cao** theo quy trình nội bộ đã đánh giá |
| AAL khởi điểm | **AAL3** theo ánh xạ tác động cao của NIST DIRM |

### 11.1. Đề xuất kiểm soát

Để thực sự đạt AAL3, cần xác minh phương án cryptographic authenticator **có private key không xuất được**, bảo vệ bằng phần cứng, chống phishing, có yếu tố kích hoạt/độc lập phù hợp và các yêu cầu technical/normative khác. Cần đánh giá chứng cứ từ nhà cung cấp và khả năng triển khai. Song song:

- Sử dụng máy quản trị được kiểm soát, cập nhật và giám sát; không tin rằng khóa bảo mật miễn nhiễm malware sau login.
- Giới hạn quyền quản trị theo nhu cầu, phê duyệt thay đổi có ảnh hưởng rộng và ghi audit.
- Chặn đường fallback bằng SMS hoặc khôi phục quá dễ cho admin.
- Đăng ký phương án dự phòng có mức bảo đảm tương ứng, kiểm tra danh tính và quyền khi thu hồi/đổi khóa.
- Thiết kế giới hạn phiên và bước xác thực lại cho thao tác nhạy cảm.

### 11.2. Vì sao không chọn password + TOTP + SMS?

Ba yếu tố xuất hiện trên giao diện không đủ để đáp ứng yêu cầu AAL3. OTP nhập tay bị phishing/relay; SMS và TOTP có thể cùng bị ảnh hưởng bởi thiết bị/điện thoại bị chiếm; phương án này không cung cấp **khóa cryptographic không xuất được** đáp ứng AAL3. Thêm một yếu tố kém độc lập có thể tăng ma sát cho người dùng mà không ngăn được đường tấn công chủ đạo.

### 11.3. Khi tổ chức chưa triển khai được AAL3

Không nên tuyên bố 'đạt AAL3' chỉ bằng cách dùng một khóa FIDO không được thẩm định đầy đủ. Nếu điều kiện tài chính, khả năng cung ứng hoặc tiếp cận tạo trở ngại, cần **ghi nhận khoảng cách**, lựa chọn tạm thời dựa trên đánh giá rủi ro có thẩm quyền, kiểm soát bù và kế hoạch nâng cấp. Rủi ro được chấp nhận có thời hạn **không biến phương thức thấp hơn thành phương thức đạt chuẩn AAL3**.

## 12. Trường hợp người dùng phổ thông: cân bằng mức bảo đảm, chi phí và tiếp cận

Giả sử dịch vụ cung cấp tài khoản người dùng có lịch sử giao dịch và thông tin liên hệ. Một số người dùng không có điện thoại thông minh, một số dùng thiết bị chia sẻ, một số gặp khó khăn với sinh trắc hoặc khóa vật lý.

Đánh giá ban đầu cho một nhóm người dùng có **tác động trung bình** dẫn tới AAL2 theo quy trình NIST. Trong triển khai thực tế, chính sách nên:

1. **Cung cấp phương án chống phishing** như WebAuthn/passkey phù hợp, giải thích lợi ích và hỗ trợ enrollment đơn giản.
2. Cân nhắc các phương án AAL2 khác theo khung áp dụng, nhận diện giới hạn phishing và lựa chọn người dùng có điều kiện khác nhau.
3. Có **phương án dự phòng an toàn** được thiết kế trước; không chỉ mở một đường reset bằng email dễ bị chiếm.
4. Tránh ép người dùng phải cung cấp dữ liệu sinh trắc cho máy chủ nếu không cần; ưu tiên xử lý/cấp quyền kích hoạt **cục bộ** khi phù hợp.
5. Theo dõi tỷ lệ đăng ký, khóa tài khoản và gian lận; kiểm tra nhóm người dùng nào bị ảnh hưởng quá mức.

**MFA mạnh nhưng khiến người dùng hợp pháp không thể truy cập** cũng tạo tác động rủi ro. Mục tiêu không phải giảm AAL không có kiểm soát, mà thiết kế **nhiều phương thức đủ mức bảo đảm**, hỗ trợ thiết bị dự phòng, quy trình trợ giúp và trải nghiệm minh bạch.

### 12.1. Quyền riêng tư và khả năng tiếp cận

Một số cơ chế phân tích rủi ro đăng nhập sử dụng vị trí, đặc điểm thiết bị hay hành vi. Những dữ liệu này có thể nhạy cảm, sai lệch hoặc phân biệt đối xử theo nhóm. Cần có **căn cứ xử lý, mục đích, thời hạn lưu và phương án khi tín hiệu đo sai**. Người dùng có quyền khiếu nại/khắc phục khi bị từ chối nhầm.

Không coi người không có smartphone hoặc người không dùng được cảm biến vân tay là thiếu an toàn. Khi đạt mức AAL yêu cầu, có thể lựa chọn **khóa bảo mật có PIN**, authenticator phù hợp khả năng tiếp cận hoặc quy trình thay thế đã được đánh giá.

## 13. Quy trình quyết định theo rủi ro có thể áp dụng

```mermaid
flowchart TD
  A[Có cần xác thực không?] -->|Không| B[Cho phép truy cập không tài khoản nếu phù hợp]
  A -->|Có| C[Phân nhóm quyền và giao dịch]
  C --> D[Đánh giá mức tác động khi bị mạo danh]
  D --> E{Tác động ban đầu?}
  E -->|Thấp| F[AAL1 khởi điểm]
  E -->|Trung bình| G[AAL2 khởi điểm]
  E -->|Cao| H[AAL3 khởi điểm]
  F --> I[Threat model: phishing, malware, session, recovery]
  G --> I
  H --> I
  I --> J[Chọn phương thức đủ yêu cầu và kiểm tra yếu tố độc lập]
  J --> K[Thiết kế enrollment, recovery, step-up, phiên]
  K --> L[Kiểm chứng kỹ thuật, usability, privacy, audit]
  L --> M{Rủi ro tồn dư chấp nhận được?}
  M -->|Không| N[Tăng kiểm soát hoặc đổi thiết kế]
  N --> I
  M -->|Có| O[Ghi quyết định, rollout và theo dõi]
```

Để vận dụng sơ đồ, dùng danh sách câu hỏi ngắn:

- Người dùng thuộc nhóm quyền nào? Một lần xác thực nhầm có thể làm gì?
- Đường xâm nhập khả dĩ nhất là phishing, credential reuse, SIM swap, malware, helpdesk hay session theft?
- Hai yếu tố có **thực sự khác loại** không? Có cùng điểm lỗi về thiết bị, seed, email, số điện thoại hoặc recovery không?
- Giao thức có gắn với đúng verifier/phòng phishing không? Có chống replay và chứng minh user intent khi cần không?
- Người dùng đã có phương án backup đủ bảo đảm chưa? Ai có quyền bỏ/đổi MFA?
- Một phiên cũ có thực hiện được hành động nguy hiểm mà không reauth không?
- Yêu cầu pháp lý/hợp đồng nào đang áp dụng và bằng chứng đáp ứng chuẩn nào có sẵn?

Định lượng rủi ro nếu tổ chức cần có thể dùng điểm **khả năng xảy ra × hậu quả**, nhưng đây là **mô hình hỗ trợ phân loại do tổ chức tự định nghĩa**, không phải phép tính NIST để tự cấp chứng nhận AAL. Tác động thấp không tự làm phishing biến mất; tác động cao đòi kiểm tra các yêu cầu của AAL3 và các kiểm soát bên cạnh.

## 14. Bảng mẫu ghi lại quyết định về mức bảo đảm

Một quyết định tốt phải có bằng chứng và chủ sở hữu, thay vì câu 'đã bật MFA'. Mẫu có thể đưa vào tài liệu quản trị an ninh:

| Trường cần ghi | Ví dụ minh họa |
|---|---|
| Dịch vụ và phạm vi | Cổng quản trị tài khoản khách hàng |
| Nhóm người dùng | Nhân viên có quyền gán vai trò |
| Giao dịch nguy hiểm nhất | Cấp quyền admin mới, export dữ liệu |
| Mức tác động | Cao, có biên bản đánh giá |
| Đe dọa trọng yếu | Phishing/AiTM, thay authenticator, session theft |
| AAL ban đầu | AAL3 theo ánh xạ impact high |
| Phương thức dự kiến | Authenticator cryptographic không export key, chống phishing, yếu tố kích hoạt phù hợp |
| Chứng cứ | Đánh giá tính phù hợp chuẩn của giải pháp, hồ sơ kiểm thử và nhà cung cấp |
| Recovery / backup | Khóa dự phòng và quy trình thay factor có kiểm soát |
| Biện pháp bổ trợ | Thiết bị quản trị, phân quyền, giám sát, step-up và approval |
| Residual risk | Session hijacking và lỗi quy trình hỗ trợ vẫn cần quản lý |
| Owner, thời hạn review | Người chịu trách nhiệm và ngày đánh giá lại |

Với dịch vụ khác, các dòng phải được **phân tích riêng**, không sao chép quyết định AAL3 chỉ vì một mẫu bảng đã chọn mức đó. Tài liệu nên nêu cả những ngoại lệ hoặc giới hạn tiếp cận và kế hoạch khắc phục nếu chưa triển khai đầy đủ.

## 15. Các quyết định sai thường gặp

| Phát biểu không chính xác | Vì sao sai | Cách diễn đạt/thiết kế đúng hơn |
|---|---|---|
| 'Có hai màn hình nhập là MFA' | Hai màn hình có thể đều thuộc một yếu tố | Xác định các factor độc lập thực sự |
| 'Mật khẩu + câu hỏi bí mật = AAL2' | Cả hai là knowledge | Không gọi là MFA; dùng possession/cryptographic authenticator phù hợp |
| 'OTP chỉ dùng 30 giây nên chống phishing' | AiTM có thể relay trong vài giây | Chọn giao thức chống phishing gắn với verifier |
| 'Bất kỳ passkey nào cũng là AAL3' | Syncable keys có thể export, yêu cầu AAL3 nghiêm ngặt hơn | Đối chiếu nguồn khóa, user verification, hardware và normative requirements |
| 'Dùng khóa cứng thì khỏi bảo vệ recovery' | Helpdesk reset yếu tạo đường vòng | Đánh giá recovery ở mức rủi ro tương ứng |
| 'Dấu vân tay ở điện thoại tự động là hai yếu tố' | Sinh trắc đơn lẻ không phải authenticator đầy đủ | Kiểm tra physical authenticator và cơ chế kích hoạt khóa |
| 'Cùng điện thoại tức là không phải MFA' | Multi-factor authenticator có thể chứa hai factor trong một thiết bị | Phân biệt factor với điểm lỗi chung, kiểm tra threat model |
| 'Đã login bằng MFA thì cookie không thể bị cướp' | Session token là mục tiêu khác | Bảo vệ phiên, reauth và giám sát hoạt động bất thường |
| 'AAL2 bắt buộc mọi người dùng WebAuthn mỗi lần' | NIST 2025 yêu cầu **cung cấp** lựa chọn phishing-resistant; có yêu cầu đặc biệt cho một số nhóm | Nêu rõ normative requirement và chính sách tổ chức đang áp dụng |
| 'AAL càng cao càng phù hợp mọi người' | Chi phí, usability, khả năng tiếp cận và quy trình khôi phục có thể tạo rủi ro mới | Chọn trên threat model, bảo đảm tối thiểu và đánh giá rủi ro tồn dư |

## 16. Bài tập thực hành và câu hỏi tự đánh giá

### Bài tập 1 — Nhận diện loại factor

Một cổng đăng nhập yêu cầu mật khẩu, câu hỏi 'tên trường tiểu học', sau đó một mã PIN người dùng đã đặt. Hệ thống nói có ba yếu tố. Hãy xác định số **họ yếu tố** thật sự và đề xuất loại authenticator khác biệt để cải thiện.

**Đáp án định hướng:** cả ba bước đều là **điều biết**; không cấu thành MFA. Cân nhắc possession-based cryptographic authenticator, chẳng hạn WebAuthn với cách kích hoạt phù hợp, và bảo vệ enrollment/recovery.

### Bài tập 2 — Phishing đánh bại OTP

Người dùng có password + TOTP. Trang phishing lấy mật khẩu rồi yêu cầu mã TOTP và chuyển tiếp ngay tới trang thật. Hãy giải thích vì sao mã dùng một lần vẫn có thể bị khai thác, và đặc tính nào của WebAuthn ngăn một trang khác tên dịch vụ thu được lời đáp hợp lệ cho trang thật.

**Đáp án định hướng:** OTP ràng buộc với thời gian/bí mật nhưng không ràng buộc với **đúng verifier/session**. WebAuthn dùng challenge và xác minh tên dịch vụ/origin/RP ID, làm trang phishing khác domain khó relay authenticator output như với OTP.

### Bài tập 3 — Một điện thoại hay hai thiết bị?

Người dùng đăng nhập và phê duyệt MFA bằng app trên cùng điện thoại. Một đồng nghiệp kết luận 'như vậy chắc chắn không phải hai yếu tố'. Hãy phân biệt **số thiết bị** với **hai factor**, sau đó chỉ ra các lỗi chung cần threat model xét thêm.

**Đáp án:** không thể chỉ nhìn số thiết bị để kết luận. Cần xét user verification, khóa/OTP và authenticator; cùng hệ điều hành, malware, backup đồng bộ, recovery và thiết bị mất có thể làm giảm độc lập.

### Bài tập 4 — Lựa chọn AAL cho ba vai trò

Một dịch vụ có ba vai trò: người xem nội dung công khai, khách xem thông tin liên hệ cá nhân, quản trị viên có quyền xóa và xuất dữ liệu của mọi người. Hãy định nghĩa hậu quả, mức tác động và **AAL khởi điểm** cho từng vai trò; đề xuất ít nhất hai biện pháp bổ trợ ở vai trò quản trị.

**Đáp án định hướng:** nội dung công khai có thể không cần xác thực; tài khoản người dùng có dữ liệu cá nhân cần đánh giá tác động trung bình/AAL2 tùy bối cảnh; quyền quản trị diện rộng có thể có impact cao/AAL3 khởi điểm. Bổ sung hạn chế quyền, thiết bị quản trị, recovery mạnh, step-up/approval, bảo vệ phiên và audit.

### Bài tập 5 — Recovery yếu làm giảm bảo đảm

Tài khoản chính dùng khóa FIDO2 phần cứng, nhưng helpdesk có thể gỡ khóa khi nhận một email đơn giản. Hãy mô tả attack path, giải pháp về xác minh yêu cầu thay authenticator và cách thông báo cho người dùng.

**Đáp án:** kẻ tấn công chiếm hoặc giả mạo email → yêu cầu helpdesk reset → đăng ký khóa của mình. Cần xác minh độc lập, quyền helpdesk hạn chế, phê duyệt/ghi audit cho tài khoản giá trị cao, thông báo qua kênh phù hợp và cơ chế khiếu nại/thu hồi.

### Bài tập 6 — Phân biệt AAL2 và AAL3

Một ứng dụng cung cấp password + TOTP và một phương án passkey đồng bộ qua nhiều thiết bị. Nó quảng cáo 'AAL3 vì có passkey'. Cần kiểm tra những đặc tính nào trước khi chấp nhận tuyên bố đó?

**Đáp án:** AAL3 đòi private key không export, bảo vệ phần cứng/isolated environment, phishing resistance, hai yếu tố hợp lệ, authentication intent và các yêu cầu normative khác. Syncable passkey có khóa export nên **không phù hợp AAL3** theo NIST 2025. Có passkey không tự cấp chứng nhận AAL cho cả dịch vụ.

### Bài tập 7 — Rủi ro phiên và step-up

Một người dùng đăng nhập bằng khóa mạnh buổi sáng, buổi chiều session cookie bị đánh cắp. Kẻ tấn công yêu cầu đổi email khôi phục. Hãy chỉ ra vì sao MFA lúc login chưa đủ và đề xuất kiểm tra cho hành động đổi email.

**Đáp án:** cookie bị chiếm có thể được sử dụng sau xác thực. Cần bảo vệ session, yêu cầu reauth/step-up độc lập khi đổi email, xác thực intent và thông báo thay đổi; không chỉ tin vào session còn hạn.

## 17. Checklist ra quyết định trước khi triển khai MFA

- [ ] Đã xác định dịch vụ, vai trò người dùng, tài sản và quyền của từng nhóm.
- [ ] Đánh giá mức tác động nếu một người mạo danh đăng nhập thành công; không lấy trung bình để bỏ qua hậu quả lớn.
- [ ] Đã chọn AAL **khởi điểm** và ghi rõ căn cứ, nghĩa vụ pháp lý/chính sách áp dụng.
- [ ] Threat model bao gồm phishing/AiTM, credential stuffing, malware, SIM swap, helpdesk, recovery và session theft.
- [ ] Các yếu tố xác thực khác **họ yếu tố**; đã phân tích phụ thuộc chung qua thiết bị, seed, tài khoản, quyền admin và recovery.
- [ ] Nếu chọn AAL2 theo NIST 2025, verifier **cung cấp lựa chọn chống phishing** và thỏa những yêu cầu khác của AAL2.
- [ ] Nếu chọn AAL3, authenticator thực tế có cơ chế khóa private key không export, bảo vệ phần cứng, phishing resistance và các điều kiện normative cần thiết.
- [ ] Không nhầm IAL, AAL và FAL; xem đầy đủ quyền và phiên đăng nhập.
- [ ] Có phương án enrollment, backup, recovery, thay/thu hồi factor được bảo vệ tương ứng với mức rủi ro.
- [ ] Thời gian phiên, reauthentication, step-up và ủy quyền giao dịch phù hợp với dữ liệu/hành động được bảo vệ.
- [ ] Đã đánh giá tính tiếp cận, quyền riêng tư, tác động tới người dùng không có smartphone hoặc không dùng được sinh trắc.
- [ ] Có quy trình phát hiện, ứng phó và thông báo khi authenticator/thiết bị/session bị chiếm.
- [ ] Quyết định và ngoại lệ được ghi lại, có người chịu trách nhiệm và lịch đánh giá lại theo đe dọa thực tế.

## 18. Tóm tắt kiến thức cốt lõi

**Không lựa chọn MFA bằng số nút người dùng nhấn.** Hãy đánh giá hậu quả của account takeover, bản chất của từng yếu tố, khả năng một sự cố phá vỡ nhiều yếu tố, cơ chế chống phishing và toàn bộ đường vòng qua enrollment, recovery và session. NIST SP 800-63-4 đưa ra cách chọn mức **AAL ban đầu theo impact**: thấp → AAL1, trung bình → AAL2, cao → AAL3; quyết định cuối cần đánh giá rủi ro, tuân thủ các yêu cầu kỹ thuật liên quan và ghi nhận kiểm soát bổ trợ.

Mục tiêu không phải 'luôn nhiều yếu tố nhất', mà là **đủ mức bảo đảm cho đe dọa và hậu quả thực tế**, với phương thức có tính độc lập phù hợp, bảo vệ vòng đời authenticator và trải nghiệm sử dụng bền vững.

## Tài liệu tham khảo

- [NIST SP 800-63-4 — Digital Identity Guidelines (bản cuối tháng 7/2025)](https://pages.nist.gov/800-63-4/sp800-63.html): quy trình Digital Identity Risk Management, xác định impact, chọn IAL/AAL/FAL ban đầu và điều chỉnh quyết định.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu xác thực, authenticator, quản lý vòng đời và phiên ở các mức AAL.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): yêu cầu AAL1/AAL2/AAL3, phishing resistance, replay resistance, authentication intent và key exportability.
- [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/): quy trình năm bước để đánh giá và ghi nhận mức bảo đảm.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): giới hạn biometric, các loại authenticator, non-exportable keys và yêu cầu kỹ thuật.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phân loại yếu tố, phòng MFA bypass, recovery, enrollment và thay authenticator.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): giao thức public-key credential, RP ID/origin và cơ sở chống phishing.
- [CISA — Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): hướng triển khai xác thực chống phishing và quản lý rủi ro tài khoản.
