# Đăng ký nhiều yếu tố và chuẩn bị phương thức dự phòng

## 1. Mất một thiết bị không nên đồng nghĩa mất cả tài khoản

Một người dùng đăng nhập bằng mật khẩu và ứng dụng tạo mã trên điện thoại. Điện thoại bị mất; SMS, ứng dụng OTP và thông báo push cũng đều nằm trên chiếc điện thoại đó. Dù dịch vụ hiển thị ba lựa chọn MFA, người dùng thực tế **không còn phương thức nào để hoàn thành đăng nhập**. Khi gọi bộ phận hỗ trợ, họ được đề nghị chỉ gửi email để gỡ MFA. Chính đường tắt này lại có thể giúp kẻ tấn công chiếm tài khoản.

Đăng ký nhiều authenticator ngay từ đầu giúp giảm tình huống phải khôi phục khẩn cấp. Tuy nhiên, mục tiêu không phải **càng nhiều nút MFA càng tốt**: mỗi authenticator phải được gắn đúng người, đúng tài khoản, đủ mức bảo đảm và có **điểm lỗi chung** được phân tích.

Bài này thuộc chương **Đăng ký và vòng đời yếu tố** của chủ đề xác thực đa yếu tố (MFA), tập trung vào ba việc: **đăng ký an toàn**, **chuẩn bị phương thức dự phòng** và **duy trì danh sách authenticator suốt vòng đời tài khoản**. Nội dung là bảo mật chung, không gắn với ngôn ngữ lập trình hay một sản phẩm cụ thể.

Sau bài học, bạn có thể giải thích cách gắn nhiều authenticator với một tài khoản; phân biệt hai yếu tố xác thực với hai đường dự phòng; chọn tập phương thức phù hợp mức bảo đảm (AAL); chuẩn bị trước khi đổi hoặc mất thiết bị; và thiết kế kiểm soát chống đăng ký trái phép, chiếm tài khoản qua recovery.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Nghĩa trong chính sách MFA | Ví dụ |
|---|---|---|
| **Yếu tố (factor)** | Loại bằng chứng: điều biết, điều sở hữu hoặc đặc điểm sinh trắc phù hợp | Mật khẩu; khóa được giữ trong thiết bị; xác minh vân tay tại authenticator |
| **Authenticator** | Cơ chế/đối tượng chứng minh quyền kiểm soát yếu tố | Ứng dụng TOTP, khóa FIDO2, passkey, token phần cứng |
| **Binding/enrollment** | Gắn một authenticator cụ thể với **đúng tài khoản người dùng** | Đăng ký khóa bảo mật mới và xác minh nó hoạt động |
| **Authenticator chính** | Phương thức thường dùng để xác thực | Passkey trên máy cá nhân |
| **Authenticator dự phòng** | Phương thức **đã đăng ký trước**, còn hiệu lực và đủ điều kiện dùng khi phương thức chính không sẵn có | Khóa FIDO2 thứ hai hoặc một authenticator khác được chấp nhận |
| **Account recovery** | Quy trình phục hồi quyền kiểm soát khi không còn đủ authenticator ở mức yêu cầu | Recovery code, recovery contact hoặc xác minh lại danh tính phù hợp |
| **Kênh thông báo** | Đường báo cho chủ tài khoản biết có sự kiện bảo mật | Email/số điện thoại đã xác minh, địa chỉ nhận cảnh báo độc lập |

**Hai yếu tố** không đồng nghĩa **hai authenticator dự phòng**. Mật khẩu cộng một ứng dụng TOTP có thể đủ hai loại yếu tố cho một lần MFA phù hợp, nhưng nếu mất điện thoại thì chưa chắc còn đường đăng nhập. Ngược lại, hai khóa FIDO2 được gắn với cùng tài khoản có thể là **hai phương tiện dự phòng**, và mỗi khóa hỗ trợ hai yếu tố khi có cơ chế xác minh người dùng (PIN/sinh trắc) đáp ứng yêu cầu.

**Một thiết bị cũng không có nghĩa chỉ một yếu tố:** multi-factor cryptographic authenticator có thể xác minh yếu tố sở hữu và yếu tố kích hoạt bên trong thiết bị. Nhưng nhiều phương thức trên **cùng thiết bị, cùng tài khoản đồng bộ hoặc cùng kênh recovery** có thể cùng thất bại khi một sự cố xảy ra.

## 3. Vì sao cần đăng ký nhiều authenticator từ trước?

Hãy xét ba mục tiêu khác nhau:

1. **Bảo đảm:** người đăng nhập vẫn phải chứng minh mức AAL và các đặc tính như chống phishing nếu chính sách yêu cầu.
2. **Khả dụng:** mất một thiết bị, hỏng cảm biến, đổi điện thoại hoặc lỗi nhà cung cấp không khiến mọi đường xác thực biến mất.
3. **Tiếp cận:** người không có smartphone, không dùng được sinh trắc hoặc không thao tác được nút nhỏ có ít nhất một phương thức đáp ứng mức bảo đảm và phù hợp với họ.

NIST **SP 800-63B-4 (2025)** quy định nhà cung cấp dịch vụ danh tính (**CSP**) **phải cho phép gắn nhiều authenticator** với một tài khoản, đồng thời **nên khuyến khích người dùng duy trì ít nhất hai cách xác thực riêng** để giảm nhu cầu khôi phục tài khoản. Đây là yêu cầu và khuyến nghị trong phạm vi áp dụng của NIST; tổ chức khác nên đối chiếu chính sách, nghĩa vụ và rủi ro cụ thể.

Ví dụ hai bộ phương thức có cùng số lượng nhưng **mức dự phòng rất khác**:

| Bộ phương thức | Khi mất điện thoại | Rủi ro chung cần đánh giá |
|---|---|---|
| Mật khẩu + SMS + push + TOTP trên cùng điện thoại | Có thể mất cả ba đường sở hữu | Cùng thiết bị, số điện thoại, hệ điều hành và khôi phục tài khoản |
| Passkey đồng bộ trên hai thiết bị | Có thể tiếp tục ở thiết bị còn lại | Cùng tài khoản đồng bộ hoặc cơ chế phục hồi của nhà cung cấp |
| Khóa FIDO2 chính + **khóa dự phòng riêng** được giữ an toàn | Còn khóa thứ hai khi mất khóa đầu | Cần bảo vệ PIN, việc cấp phát và nơi cất khóa |
| Passkey phù hợp + khóa FIDO2 độc lập với hệ sinh thái đồng bộ | Giảm một số lỗi chung | Tương thích thiết bị, user verification và AAL của từng lựa chọn |
| TOTP app + token OTP phần cứng riêng | Giảm phụ thuộc điện thoại | OTP nhập tay vẫn có thể bị phishing; xét mức AAL/chính sách |

**Số lượng không thay thế tính độc lập.** Một bản sao của cùng seed TOTP trên hai ứng dụng không nhất thiết là hai authenticator có vòng đời độc lập: nếu seed bị lộ, cả hai bản sao đều bị ảnh hưởng. Đối với passkey đồng bộ, việc có nhiều thiết bị giúp phục hồi khi mất một thiết bị nhưng **không tự loại bỏ rủi ro tài khoản đồng bộ bị chiếm**.

```mermaid
flowchart TD
  A[Tài khoản có phương thức chính] --> B[Đánh giá rủi ro mất hoặc lộ authenticator]
  B --> C[Chọn phương thức bổ sung đủ mức bảo đảm]
  C --> D{Có cùng điểm lỗi với phương thức chính?}
  D -->|Có| E[Điều chỉnh hoặc bổ sung đường dự phòng độc lập hơn]
  D -->|Không hoặc đã kiểm soát| F[Gắn authenticator mới an toàn]
  E --> F
  F --> G[Thử đăng nhập bằng cả chính và dự phòng]
  G --> H[Thông báo, lưu sự kiện và rà soát định kỳ]
```

## 4. Chọn bộ authenticator theo mức bảo đảm và mô hình đe dọa

Trước khi cho người dùng đăng ký, tổ chức phải xác định **những phương thức nào được chấp nhận cho vai trò và hành động tương ứng**. Không cho rằng đăng ký thêm một phương thức yếu là cải thiện nếu kẻ tấn công có thể cố ý chọn đường đó để vào cùng quyền.

| Mức/yêu cầu tham khảo | Điều kiện nổi bật | Hệ quả khi chọn phương thức dự phòng |
|---|---|---|
| **AAL1** | Có thể dùng một yếu tố hợp lệ | Dự phòng vẫn cần binding đúng tài khoản, chống lạm dụng và bảo vệ vòng đời |
| **AAL2** | Hai loại yếu tố hoặc multi-factor authenticator phù hợp; đáp ứng yêu cầu verifier | Theo NIST 2025, verifier **phải cung cấp ít nhất một lựa chọn chống phishing**; đánh giá loại giao thức từng authenticator |
| **AAL3** | Chống phishing, khóa riêng không xuất được, bảo vệ phần cứng, xác minh yếu tố và các yêu cầu khác | Dự phòng để truy cập ở AAL3 cũng phải thỏa điều kiện, không hạ xuống SMS/TOTP chỉ vì mất khóa |
| **Tài khoản đặc quyền** | Tác động chiếm tài khoản có thể rất cao | Ưu tiên khóa mật mã chống phishing, dự phòng đủ mức, thiết bị quản trị và recovery được kiểm soát |

Một **syncable passkey** có thể hữu ích cho AAL2 theo cấu hình phù hợp và thường chống phishing khi dùng WebAuthn đúng cách; do private key có thể xuất/đồng bộ, nó **không đáp ứng yêu cầu khóa không xuất được của AAL3**. Khóa có nhãn FIDO2 cũng không tự chứng minh AAL3: phải xem khả năng export, bảo vệ phần cứng, user verification và yêu cầu chuẩn liên quan.

Khi chính sách bắt buộc **phishing-resistant MFA**, không nên dùng **mật khẩu + mã SMS/TOTP** làm đường fallback vào **cùng quyền**. OTP nhập tay có thể bị kẻ tấn công chuyển tiếp trong lúc còn hiệu lực, kể cả khi được tạo bởi token phần cứng.

## 5. Quy trình đăng ký authenticator đầu tiên

**Enrollment lần đầu** gắn authenticator với người dùng vừa được tạo/được xác minh theo yêu cầu hệ thống. Cách xác minh danh tính khi tạo tài khoản là một chủ đề riêng; ở đây tập trung vào ràng buộc authenticator.

Quy trình mẫu:

1. **Xác định đúng tài khoản và mức yêu cầu:** ai đang đăng ký, tài khoản thuộc nhóm quyền nào, phương thức dự kiến có đáp ứng AAL không?
2. **Cấp/chọn authenticator được chấp nhận:** thiết bị riêng hoặc thiết bị do tổ chức cấp; tránh tiếp nhận công nghệ chưa đủ bảo đảm chỉ vì người dùng đã sở hữu nó.
3. **Thiết lập liên kết an toàn:** dùng kênh xác thực và được bảo vệ; không nhận bí mật hoặc khóa từ tin nhắn lạ.
4. **Xác minh quyền kiểm soát:** yêu cầu authenticator thực hiện đúng giao thức xác thực hoặc chứng minh mã hợp lệ trước khi hoàn tất binding.
5. **Ghi nhận trạng thái:** chỉ đánh dấu *active* sau khi đã xác minh; lưu thông tin cần thiết để thu hồi và điều tra, không ghi plaintext seed/private key vào log.
6. **Thông báo và hướng dẫn tiếp:** giải thích cách dùng, mất thiết bị, kênh hỗ trợ chính thức và **khuyến khích đăng ký backup ngay lúc còn truy cập hợp lệ**.

Đối với **WebAuthn/FIDO2**, dịch vụ đăng ký public-key credential rồi kiểm tra thử thách và thuộc tính phù hợp; **private key phải ở phía authenticator**, không được đưa lên dịch vụ dưới dạng plaintext. Đối với **TOTP/HOTP**, seed dùng chung cần được sinh ngẫu nhiên, chuyển qua kênh bảo vệ, tránh log/chụp QR provisioning và **kiểm tra mã đầu tiên** trước khi kích hoạt.

## 6. Gắn authenticator thứ hai: bước nhạy cảm nhất của bài học

Việc thêm một khóa hoặc app mới thực chất là **mở thêm đường vào tài khoản**. Nếu kẻ tấn công đang giữ một session bị chiếm có thể tự gắn authenticator của họ, phương thức MFA chính mạnh đến đâu cũng có thể bị đi vòng.

Theo **NIST SP 800-63B-4, mục 4.1.2.1**, khi gắn một authenticator bổ sung, CSP phải yêu cầu xác thực ở mức **thấp hơn trong hai mức**: (a) AAL tối đa đang có trên tài khoản và (b) AAL tối đa mà authenticator mới sẽ được dùng. Ví dụ, tài khoản có khả năng AAL2 khi thêm một authenticator dùng tại AAL2 cần xác thực tại AAL2. **Không coi riêng session cookie đang hoạt động là đủ bằng chứng** nếu chính sách binding yêu cầu xác thực lại.

### 6.1. Luồng đăng ký bổ sung được khuyến nghị

```mermaid
sequenceDiagram
  participant U as Chủ tài khoản
  participant S as Dịch vụ/CSP
  participant N as Authenticator mới
  participant C as Kênh thông báo đã lưu
  U->>S: Yêu cầu thêm authenticator
  S->>S: Kiểm tra quyền, AAL và dấu hiệu bất thường
  S->>U: Yêu cầu xác thực lại ở mức quy định
  U->>S: Hoàn tất xác thực bằng authenticator hiện có
  S->>N: Khởi tạo binding qua kênh được bảo vệ
  N->>S: Chứng minh quyền kiểm soát/challenge hợp lệ
  S->>S: Gắn đúng tài khoản và lưu sự kiện
  S-->>C: Gửi thông báo độc lập về authenticator vừa thêm
  S-->>U: Xác nhận và mời thử đăng nhập bằng backup
```

Điểm cần kiểm tra từng bước:

- **Đúng người yêu cầu:** tài khoản, phiên, trạng thái rủi ro và quyền đổi MFA phải được xác minh ở máy chủ; bảo vệ cả đường API và ứng dụng di động.
- **Đúng authenticator mới:** kiểm chứng challenge/đáp án được liên kết với đúng phiên binding, đúng tài khoản; mã/challenge có hạn và không tái sử dụng.
- **Đủ mức bảo đảm:** biết authenticator có user verification, khóa được bảo vệ ra sao; chỉ ghi nhận AAL đã chứng minh được.
- **Thông báo độc lập:** theo NIST, sự kiện gắn mới **phải được thông báo qua cơ chế độc lập với chính giao dịch binding**. Người dùng có cơ hội phát hiện đăng ký trái phép.
- **Không lộ bí mật:** mã binding, QR chứa seed và recovery code không xuất hiện trong ticket, analytics, log hoặc ảnh chụp màn hình công khai.

### 6.2. Đăng ký trên một thiết bị khác và mã binding

Khi phiên đã xác thực nằm trên máy tính, còn authenticator mới ở điện thoại, NIST có quy định riêng cho **binding across endpoints**: sử dụng mã binding được tạo ngẫu nhiên, chuyển giữa hai thiết bị qua thao tác thủ công hoặc phương thức cục bộ như QR, được dùng **một lần**, thời hạn **không quá 10 phút**, đồng thời bảo vệ kênh kết nối của endpoint mới với CSP.

Trong trường hợp mã binding đi kèm một định danh được nhập theo quy trình, chuẩn yêu cầu ít nhất **40 bit**; trường hợp không có định danh đó yêu cầu ít nhất **112 bit**. Đây là mức cụ thể của mô hình NIST tương ứng, **không phải hướng dẫn tự tạo mã sáu chữ số để thay thế**. Không truyền binding code bằng email hay kênh không an toàn. Mã để **đăng ký authenticator** cũng không đồng nghĩa mã OTP để **đăng nhập**.

### 6.3. Giả mạo QR đăng ký là một đường tấn công

Kẻ xấu có thể gửi mã QR giả, yêu cầu người dùng 'quét để cập nhật bảo mật', rồi liên kết authenticator với phiên của kẻ tấn công. Người dùng chỉ nên bắt đầu từ **trang quản lý bảo mật đáng tin do họ tự truy cập**, kiểm tra đúng tên dịch vụ và hiểu **mình đang thêm thiết bị nào**. QR provisioning TOTP còn có thể chứa **seed bí mật dài hạn**; không chụp và gửi cho người hỗ trợ.

## 7. Đăng ký nhiều phương thức, nhưng kiểm soát được điểm lỗi chung

Các lựa chọn hay gặp:

| Phương thức | Vai trò dự phòng | Rủi ro/phụ thuộc chung |
|---|---|---|
| **Khóa bảo mật FIDO2 thứ hai** | Dự phòng khi mất khóa chính, có thể chống phishing | Cất hai khóa cùng túi, dùng cùng PIN dễ đoán hoặc không quản lý thu hồi |
| **Passkey trên thiết bị thứ hai** | Tiếp tục khi thiết bị thứ nhất hỏng | Nếu đồng bộ qua cùng tài khoản cloud, không phải một đường phục hồi độc lập hoàn toàn |
| **Khóa FIDO2 ngoài hệ sinh thái passkey đồng bộ** | Giảm phụ thuộc một tài khoản đồng bộ hoặc điện thoại | Khả năng tương thích, chi phí, thao tác sử dụng và cấp phát |
| **Ứng dụng TOTP** | Tạo mã khi SMS/push không tới, nếu app và seed còn | Điện thoại mất, malware, seed sao chép; OTP không chống phishing |
| **Token OTP phần cứng** | Không cần smartphone để tạo mã | Mất/hết pin, chép mã khó, vẫn có phishing/relay OTP |
| **SMS/voice OTP** | Đôi khi là lựa chọn cho người dùng có điều kiện thiết bị hạn chế | PSTN *restricted* theo NIST, SIM swap, roaming, nhà mạng và relay |

Đối với người dùng có rủi ro phishing cao, ưu tiên tập phương thức **chống phishing** và đảm bảo **mọi phương thức được phép truy cập cùng tài nguyên đều đủ mức**. Không cần bắt mọi người có cùng số lượng thiết bị: người dùng có khả năng tiếp cận, kết nối và hoàn cảnh rất khác nhau.

### 7.1. Câu hỏi kiểm tra tính độc lập

1. Nếu **mất một điện thoại**, có mất tất cả mã SMS, push, TOTP và passkey không?
2. Nếu **mất quyền tài khoản đồng bộ**, có bị khóa hoặc khôi phục trái phép nhiều passkey cùng lúc không?
3. Nếu **nhà cung cấp IdP ngừng hoạt động**, nhiều authenticator khác nhau có còn xác thực được với chính IdP đó không?
4. Nếu **email recovery bị chiếm**, kẻ tấn công có thể gỡ cả hai phương thức MFA không?
5. Nếu **kẻ tấn công có session hiện tại**, họ có được thêm khóa mới mà không xác thực lại không?

**Có hai authenticator không bảo đảm luôn online** khi verifier chung ngừng hoạt động; đây là vấn đề dự phòng hạ tầng và khôi phục dịch vụ, không thể xử lý chỉ bằng thêm TOTP hoặc khóa FIDO.

## 8. Gắn phương thức dự phòng trong những trường hợp thực tế

### 8.1. Người dùng đăng nhập chủ yếu bằng passkey đồng bộ

Một passkey đồng bộ giúp đăng nhập trên nhiều thiết bị trong hệ sinh thái phù hợp, giảm nguy cơ mất truy cập do mất một thiết bị. Để dự phòng điểm lỗi chung của **tài khoản đồng bộ**, cân nhắc gắn thêm khóa FIDO2 độc lập hoặc một authenticator khác **được chính sách chấp nhận**. Kiểm tra xem tài khoản đồng bộ/cloud có quy trình recovery yếu hoặc lộ credential nào không.

### 8.2. Nhân viên có quyền quản trị cao

Với các nhóm được đánh giá cần xác thực chống phishing ở mức cao, có thể cấp **hai khóa bảo mật đủ yêu cầu**, một khóa dùng thường xuyên và một khóa được cất riêng trong nơi được kiểm soát. Kiểm tra thiết bị, user verification, thông tin attestation khi cần và bằng chứng đáp ứng AAL thực tế. **Đừng cho phép fallback bằng SMS hoặc mã email** để cấp cùng quyền nếu không đáp ứng chính sách.

### 8.3. Nhân viên làm việc ở nơi không có smartphone

Có thể cân nhắc token OTP phần cứng hoặc khóa bảo mật tương thích máy trạm/thiết bị, tùy rủi ro. **Token OTP nhập tay không chống phishing**, nên nếu chính sách yêu cầu chống phishing thì phải tìm phương thức đủ mức và phù hợp khả năng tiếp cận, không chỉ chọn token vì nó độc lập với điện thoại.

### 8.4. Người dùng có nhu cầu tiếp cận khác nhau

Một người không dùng được cảm biến vân tay có thể dùng **PIN/activation secret** trên multi-factor authenticator phù hợp; người không thao tác được nút khóa nhỏ có thể cần phương thức hoặc thiết bị khác. Cần thử cả **enrollment**, cách đăng nhập và cách gọi hỗ trợ, không chỉ xét giao diện lúc nhập mật khẩu. Không ép người dùng tiết lộ thông tin sức khỏe hoặc mẫu sinh trắc để được cấp phương thức thay thế.

## 9. Chuẩn bị recovery: khác với backup authenticator

Tình huống *mất phương thức chính nhưng còn khóa dự phòng đủ mức* là **xác thực thông thường bằng authenticator khác đã gắn**. Tình huống *mất mọi authenticator đủ mức* là **account recovery**, với quy tắc riêng. Không ghi nhãn một mã email đơn lẻ là 'MFA dự phòng' rồi dùng nó để cấp lại toàn bộ quyền.

NIST SP 800-63B-4 mô tả bốn nhóm phương thức recovery: **saved recovery codes**, **issued recovery codes**, **recovery contacts** và **repeated identity proofing** khi tài khoản có điều kiện áp dụng. Phương án khác do nhà cung cấp thiết kế phải dựa trên **phân tích rủi ro và được ghi nhận**.

| Lựa chọn recovery | Cách dùng đúng | Rủi ro/giới hạn |
|---|---|---|
| **Mã lưu sẵn** | Cấp lúc đăng ký nếu hỗ trợ, hướng dẫn cất an toàn ngoài thiết bị dễ mất | Nếu mã bị lộ, kẻ xấu có thể dùng; mã phải có vòng đời, giới hạn thử, sử dụng một lần |
| **Mã được cấp lúc cần** | Gửi qua địa chỉ recovery đã đăng ký và xác minh theo quy trình | Nếu chỉ còn địa chỉ đã mất quyền hoặc bị chiếm, không đủ an toàn |
| **Recovery contact** | Người liên hệ được đăng ký trước hỗ trợ theo quy trình | Phải bảo vệ chống mạo danh/cấu kết, cho người dùng quản lý liên hệ |
| **Xác minh lại danh tính** | Dùng với tài khoản đã được identity-proofing theo mức phù hợp | Không thể tự 'chứng minh lại' danh tính chưa từng được kiểm chứng trước đó |

### 9.1. Đừng nhầm recovery code với OTP đăng nhập

Theo NIST 2025, **saved recovery code** phải chứa ít nhất **64 bit** từ bộ sinh ngẫu nhiên được phê duyệt, verifier lưu dạng **hash**, giới hạn thử, vô hiệu hóa sau khi dùng và cấp mã thay thế. Quy tắc **issued recovery code** có thời hạn riêng (ví dụ email tối đa **24 giờ**, SMS/voice tối đa **10 phút**). Đây là yêu cầu cho **account recovery** trong tình huống áp dụng, **không có nghĩa email được chấp nhận như out-of-band authenticator cho lần đăng nhập thường ngày**.

Với một tài khoản đạt tối đa **AAL2**, NIST yêu cầu recovery dùng một trong các hướng: **hai recovery code thuộc hai loại phương pháp khác nhau**, hoặc **một recovery code kết hợp một single-factor authenticator vẫn còn gắn**, hoặc **lặp lại identity proofing** khi tài khoản đã được proofing. Các tài khoản AAL3 có yêu cầu phụ thuộc IAL cần xem riêng; **không suy mọi trường hợp đều được phục hồi bằng một mã sáu chữ số**.

### 9.2. Hướng dẫn lưu mã dự phòng trước sự cố

- Cung cấp mã trong **phiên/kênh bảo vệ**; yêu cầu người dùng xác nhận đã lưu, không gửi mã bí mật lên chat/ticket.
- Khuyến khích cất tại nơi chỉ người có quyền truy cập được và **độc lập với thiết bị dễ mất**; có thể là bản lưu ngoại tuyến an toàn hoặc kho bảo mật được quản lý phù hợp rủi ro.
- Giải thích **mất mã hoặc nghi bị lộ phải thu hồi/tạo lại**, không chia sẻ với nhân viên hỗ trợ qua điện thoại.
- Không cho tính năng *tạo recovery code mới* trở thành đường bypass qua một session bị chiếm; bảo vệ như một thao tác nhạy cảm.

## 10. Thông báo và hồ sơ vòng đời authenticator

Một hệ thống muốn người dùng phát hiện đăng ký trái phép cần có **hồ sơ liên kết authenticator** và **thông báo tách biệt với chính hành động đăng ký**.

Theo NIST SP 800-63B-4, CSP phải duy trì danh sách các authenticator đã gắn và thời gian của những sự kiện vòng đời quan trọng; **thông báo khi gắn mới** được gửi độc lập với giao dịch đăng ký. Với chính sách thông báo của NIST, CSP còn phải hỗ trợ **ít nhất hai địa chỉ thông báo** cho mỗi tài khoản, để người dùng vẫn có cơ hội nhận cảnh báo khi một kênh không dùng được.

| Trường quản lý | Mục đích | Điều không nên lưu/hiển thị |
|---|---|---|
| Tên phương thức, định danh thiết bị/credential đã chuẩn hóa | Phân biệt khóa chính, khóa dự phòng, app cũ | Không công khai serial, fingerprint hoặc metadata chi tiết không cần thiết |
| Trạng thái `pending/active/revoked/expired` | Không dùng nhầm thiết bị chưa xác minh hoặc đã thu hồi | Không cho `pending` xác thực như `active` |
| Thời gian, nguồn gắn và lần sử dụng gần đây | Audit, phát hiện đăng ký bất thường | Tránh thu thập vị trí/thiết bị quá mức |
| Khả năng đáp ứng AAL và loại authenticator | Enforce chính sách theo quyền và giao dịch | Không suy AAL chỉ từ nhãn 'MFA đã bật' |
| Sự kiện thay, thu hồi, khôi phục | Điều tra chiếm tài khoản, hỗ trợ người dùng | Không ghi OTP, PIN, private key hoặc plaintext seed vào log |

Các địa chỉ thông báo **không tự trở thành authenticator**: email xác nhận có thêm khóa mới là cơ chế **phát hiện gian lận**, không phải bằng chứng đủ để gắn khóa hoặc đăng nhập AAL cao.

## 11. Quản lý suốt vòng đời: gia hạn, mất, xâm phạm và thu hồi

| Sự kiện | Hành động được khuyến nghị | Điểm cần kiểm chứng |
|---|---|---|
| **Đổi điện thoại** | Đăng ký/di chuyển theo cơ chế được phép khi còn thiết bị cũ; kiểm tra thiết bị mới rồi thu hồi đường cũ không còn tin cậy | Không để bản sao seed mất kiểm soát |
| **Khóa sắp hết hạn** | Nhắc đăng ký khóa thay thế **trước** khi hết hạn | Có thể dùng backup nếu khóa chính hết hạn không? |
| **Mất thiết bị/khóa** | Báo mất, đình chỉ/thu hồi authenticator đó; dùng backup còn hiệu lực | Các phiên còn mở có cần thu hồi/đánh giá không? |
| **Nghi seed/private key bị lộ** | Thu hồi thiết bị/credential liên quan, gắn mới qua quy trình an toàn | Không chỉ chuyển seed cũ sang thiết bị mới |
| **Đăng ký trái phép** | Chặn/thu hồi binding, điều tra account takeover và các phiên | Có đường API/helpdesk đã đi vòng kiểm tra? |
| **Nhân viên nghỉ việc/đổi vai trò** | Thu hồi quyền, phiên và authenticator gắn với tài khoản thuộc tổ chức theo chính sách | Tránh để token còn hoạt động sau khi mất quyền |
| **Thay phương thức vì không tiếp cận được** | Cấp phương thức tương đương đủ AAL và có hỗ trợ phù hợp | Không ép người dùng xuống đường yếu hơn |

Việc **hủy một authenticator bị mất** và việc **khôi phục cho người đang tự xưng là chủ tài khoản** là hai quyết định khác nhau. Nên hỗ trợ kênh báo mất nhằm hạn chế lạm dụng nhanh chóng, nhưng người báo mất không mặc nhiên được cấp quyền đăng nhập đặc biệt cho đến khi vượt qua quy trình phù hợp.

## 12. Chính sách mẫu: ai nên có phương thức nào?

| Nhóm người dùng | Bộ phương thức có thể cân nhắc | Lý do và điều kiện |
|---|---|---|
| Người dùng phổ thông, thiết bị hiện đại | Passkey có user verification + lựa chọn dự phòng độc lập khi khả thi | Thuận tiện, chống phishing; kiểm tra tương thích và recovery |
| Người không có smartphone | Khóa bảo mật hoặc token phù hợp, với phương án thứ hai đủ mức | Đảm bảo tiếp cận; không bắt buộc app di động |
| Nhân viên thường xuyên mất sóng di động | WebAuthn hoặc TOTP/token đã đăng ký | Không phụ thuộc SMS để tạo mã; verifier vẫn phải hoạt động |
| Quản trị viên có quyền cao | Hai authenticator chống phishing đáp ứng AAL/chính sách, cất giữ độc lập | Tránh downgrade, bảo vệ việc thay khóa và phê duyệt đặc quyền |
| Người có nhu cầu trợ năng | Phương thức dùng được với PIN/thiết bị hỗ trợ, quy trình đăng ký tiếp cận được | Không ép sinh trắc, chép mã nhanh hoặc thao tác nút quá nhỏ |

Không tự áp một bộ phương thức cho tất cả. Hãy hỏi **người dùng có thể đăng ký, sử dụng và dự phòng một cách an toàn không**, rồi kiểm chứng khả năng dùng với thiết bị và công cụ hỗ trợ thực tế.

## 13. Các đường tấn công cần kiểm tra trước khi đưa vào vận hành

| Đường tấn công | Biểu hiện | Phòng vệ tại điểm đăng ký/vòng đời |
|---|---|---|
| **Unauthorized binding** | Kẻ xấu có session bị chiếm tự thêm khóa của mình | Reauth đúng AAL, kiểm tra quyền máy chủ, cảnh báo độc lập |
| **Provisioning QR/seed bị lấy** | Người lạ có thể tạo TOTP giống chủ tài khoản | Bảo vệ seed, không log/chụp QR, xoay seed khi nghi lộ |
| **Phishing mã binding** | Kẻ lừa người dùng chuyển mã sang phiên giả | Chỉ khởi tạo từ dịch vụ tin cậy, thử thách gắn phiên và dùng một lần |
| **Downgrade qua backup** | Hệ thống cho dùng SMS khi login chính yêu cầu chống phishing | Enforce mức bảo đảm cho **từng lần xác thực**, không chỉ đăng ký |
| **Chiếm cloud sync** | Nhiều passkey/seed cùng bị khôi phục trái phép | Bảo vệ tài khoản đồng bộ, cân nhắc backup ngoài hệ sinh thái |
| **Mất cả thiết bị và recovery** | Không thể xác thực hợp lệ, helpdesk bị áp lực bỏ bước | Khuyến khích backup trước, recovery có kiểm soát |
| **Thu hồi không nhất quán** | Khóa đã báo mất vẫn dùng được ở một hệ thống/replica | Đồng bộ trạng thái revocation, kiểm tra phiên và quyền |

Đừng chỉ đưa thông báo *đã thêm MFA thành công* trên **cùng phiên** rồi coi là đã cảnh báo. Nếu phiên bị chiếm, kẻ tấn công cũng thấy thông báo đó. Hãy dùng **địa chỉ liên hệ đã xác minh và kênh độc lập** theo chính sách, đồng thời cho chủ tài khoản cách báo đăng ký không do mình thực hiện.

## 14. Runbook thực hành: đăng ký backup và diễn tập mất thiết bị

Các bước dưới đây chỉ dành cho **môi trường thử nghiệm/tài khoản giả**, không yêu cầu tạo hoặc dùng credential thật.

### Phần A — Đăng ký authenticator thứ hai

1. Tạo tài khoản lab với một phương thức chính đáp ứng mức mục tiêu; ghi rõ AAL dự kiến.
2. Từ **phiên được xác thực**, mở chức năng thêm authenticator; hệ thống yêu cầu reauth ở mức phù hợp.
3. Gắn một thiết bị/phương thức thứ hai đã được phép và **chứng minh quyền kiểm soát bằng challenge hợp lệ**.
4. Xác nhận trạng thái **active**, hiển thị tên nhận biết phương thức không chứa secret.
5. Kiểm tra thông báo sự kiện đến một kênh **khác với phiên đang gắn**.
6. Đăng xuất rồi đăng nhập bằng **authenticator dự phòng** trên thiết bị/tình huống được phép; kiểm tra rằng mức bảo đảm không bị hạ ngoài chính sách.
7. Thử trường hợp sai: dùng lại challenge, mã hết hạn, thay đổi tài khoản trong lúc đăng ký, gọi đường API khi chưa reauth — tất cả phải bị từ chối đúng cách.

### Phần B — Mô phỏng mất phương thức chính

1. Trên tài khoản lab, mô phỏng thiết bị chính bị mất/không sử dụng được.
2. Dùng phương thức dự phòng đã gắn để đăng nhập; **không dùng chức năng bỏ qua MFA**.
3. Thu hồi authenticator chính trong danh sách; kiểm tra nó không thể dùng lại.
4. Đăng ký authenticator thay thế trong phiên đủ mức, nhận thông báo độc lập.
5. Thử mất **cả hai** phương thức và quan sát: hệ thống phải chuyển sang **account recovery**, không cấp ngay phiên đặc quyền bằng một email không đủ điều kiện.

### Bảng tiêu chí đạt

| Phép thử | Kết quả mong đợi |
|---|---|
| Có một phương thức active, thêm phương thức thứ hai | Yêu cầu reauth theo quy tắc binding; không chỉ dựa vào cookie |
| Authenticator mới chưa hoàn tất challenge | Không được dùng để đăng nhập |
| Hoàn tất binding thành công | Gắn đúng tài khoản, lưu sự kiện, gửi thông báo độc lập |
| Mất phương thức chính | Backup đủ mức vẫn đăng nhập được |
| Bỏ/thu hồi phương thức cũ | Phương thức cũ bị từ chối, không có đường vào còn sót |
| TOTP seed nghi bị lộ | Vô hiệu hóa seed cũ, tạo seed mới, không sao chép nguyên secret |
| Mất hết phương thức | Recovery theo yêu cầu áp dụng; không bypass MFA |
| Tài khoản admin có backup yếu | Không cho dùng backup yếu để vào cùng mức đặc quyền |

## 15. Bài tập tự đánh giá

### Bài 1 — Hai lựa chọn có thật sự dự phòng?

Người dùng có SMS, TOTP và push trên một điện thoại. Khi mất điện thoại, các cách xác thực còn lại là gì? Hãy đề xuất một thay đổi **trước sự cố** để giảm điểm lỗi chung.

**Đáp án định hướng:** ba cách đều phụ thuộc cùng thiết bị; cần một authenticator độc lập được đăng ký sẵn, chẳng hạn khóa bảo mật hoặc thiết bị phù hợp khác đủ mức bảo đảm.

### Bài 2 — Thêm khóa từ một session bị chiếm

Một kẻ tấn công lấy được session cookie và gọi API để gắn khóa mới, không cần chứng minh lại bất kỳ yếu tố nào. Vì sao đây là lỗi nghiêm trọng dù tài khoản đã dùng WebAuthn?

**Đáp án:** attacker có thể đăng ký một authenticator do mình kiểm soát, tạo đường đăng nhập lâu dài. Binding phải yêu cầu xác thực ở mức thích hợp, kiểm tra challenge đúng tài khoản và gửi thông báo độc lập.

### Bài 3 — Passkey đồng bộ và khóa ngoài hệ sinh thái

Người dùng có hai điện thoại với passkey được đồng bộ qua cùng tài khoản cloud. Điều này giúp trong trường hợp nào, và còn rủi ro nào? Nếu threat model đặc biệt lo bị chiếm tài khoản đồng bộ, bạn bổ sung gì?

**Đáp án:** giúp khi hỏng/mất một thiết bị nhưng còn thiết bị khác; có điểm lỗi chung ở sync fabric/recovery. Cân nhắc khóa FIDO2 độc lập hoặc authenticator khác được chính sách chấp nhận.

### Bài 4 — Chọn phương thức dự phòng cho quyền cao

Admin đang dùng khóa FIDO2 đáp ứng chính sách chống phishing. Hệ thống đề xuất dùng password + SMS khi mất khóa để vào lại đầy đủ quyền. Hãy đánh giá và nêu phương án phù hợp hơn.

**Đáp án:** fallback SMS không chống phishing, có thể hạ mức bảo đảm. Dùng backup authenticator chống phishing đủ chuẩn, hoặc quy trình recovery được kiểm soát và chỉ cấp lại quyền sau khi gắn phương thức hợp lệ.

### Bài 5 — Nhầm recovery code với backup authenticator

Người dùng mất cả hai khóa, chỉ còn mã khôi phục đã lưu trước. Mã đó có tự cho phép đăng nhập mọi hệ thống ở AAL2/AAL3 không? Cần xem gì trước khi cấp quyền?

**Đáp án:** không. Mã thuộc quy trình recovery có yêu cầu theo IAL/AAL, có thể cần yếu tố/mã/phương pháp bổ sung. Chỉ sau khi recovery đủ điều kiện mới gắn lại authenticator, kiểm tra các phiên và thu hồi phương thức cũ khi cần.

## 16. Checklist trước khi công bố chính sách đăng ký nhiều yếu tố

- [ ] Tài khoản có thể gắn nhiều authenticator và người dùng được khuyến khích **ít nhất hai cách xác thực riêng** khi phù hợp.
- [ ] Các phương thức được chấp nhận được xác định theo **AAL, đe dọa và quyền**, không theo tên công nghệ đơn thuần.
- [ ] Có đánh giá điểm lỗi chung: cùng điện thoại, cùng cloud account, cùng seed, cùng IdP hoặc cùng kênh recovery.
- [ ] Enrollment và binding mới xác minh **đúng chủ tài khoản, đúng authenticator và đúng mức**; bảo vệ đường API.
- [ ] Mã binding/challenge có giới hạn, dùng một lần, gắn với phiên, không gửi qua kênh không an toàn.
- [ ] Có thông báo **độc lập** khi thêm authenticator; quản lý ít nhất hai địa chỉ thông báo theo phạm vi chuẩn áp dụng.
- [ ] Authenticator chỉ thành `active` sau khi chứng minh quyền kiểm soát; người dùng đã kiểm tra backup hoạt động thực tế.
- [ ] QR provisioning, seed, private key, mã khôi phục và PIN được bảo vệ; không xuất vào log/support ticket.
- [ ] Recovery khác với xác thực bằng backup đã đăng ký, không trở thành đường bypass AAL/chống phishing.
- [ ] Có cơ chế thay, gia hạn, báo mất, thu hồi và đánh giá phiên liên quan.
- [ ] Người dùng không có smartphone, không dùng được sinh trắc hoặc cần trợ năng có lựa chọn đủ mức và tiếp cận được.
- [ ] Đã diễn tập mất một thiết bị, mất tất cả authenticator, rò seed và đăng ký trái phép trên tài khoản thử nghiệm.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding/enrollment, binding across endpoints, gia hạn, mất/thu hồi và account recovery.
- [NIST SP 800-63B-4 — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications): thông báo độc lập khi gắn mới/khôi phục và quản lý địa chỉ thông báo.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): yêu cầu AAL1/2/3 và phương thức chống phishing.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, cryptographic authenticators, bảo vệ bí mật và các yếu tố kích hoạt.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): đăng ký/đổi yếu tố, recovery, rủi ro bypass và tương tác người dùng.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): đăng ký khóa công khai và xác thực dựa trên challenge.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): thiết kế quy trình đăng ký và xác thực tiếp cận được.
