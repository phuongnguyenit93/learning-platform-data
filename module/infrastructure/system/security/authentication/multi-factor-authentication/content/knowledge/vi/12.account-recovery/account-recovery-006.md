# Thông báo khôi phục, thu hồi yếu tố cũ và vô hiệu hóa phiên liên quan

Một người bị mất điện thoại chứa ứng dụng tạo mã TOTP. Sau khi xác minh danh tính qua quy trình khôi phục tài khoản, họ đăng ký một authenticator mới. Giao diện báo **“Khôi phục thành công”**. Nhưng nếu ứng dụng vẫn chấp nhận mã từ seed cũ, hoặc những phiên đăng nhập trên điện thoại bị mất vẫn còn hiệu lực, thì khôi phục chưa thực sự cắt quyền truy cập của thiết bị cũ. Trái lại, nếu người yêu cầu khôi phục là kẻ tấn công, việc thay yếu tố và đóng hết phiên của nạn nhân có thể trở thành cách **chiếm tài khoản và loại chủ sở hữu ra ngoài**.

Vì vậy, **khôi phục quyền truy cập (account recovery)** không kết thúc ở việc cấp một phương thức đăng nhập mới. Một quy trình đáng tin cậy phải phối hợp ba nhóm kiểm soát:

1. **Thông báo khôi phục** đến các kênh đủ tin cậy để chủ tài khoản nhận biết và phản ứng nếu không tự yêu cầu.
2. **Thu hồi yếu tố cũ** đã mất, bị nghi sao chép, bị thay thế hoặc không còn được tin cậy.
3. **Vô hiệu hóa các phiên và thông tin cấp quyền liên quan** để phương thức cũ hoặc phiên bị chiếm không tiếp tục duy trì quyền truy cập.

Bài thuộc chương **Khôi phục quyền truy cập** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **bảo mật tổng quát**, không phụ thuộc ngôn ngữ lập trình, ứng dụng hoặc nhà cung cấp hệ thống định danh cụ thể.

**Mục tiêu học tập:** sau bài này, người học có thể thiết kế thứ tự khôi phục an toàn; phân biệt thông báo với chứng minh danh tính; xác định đúng phạm vi thu hồi authenticator, mã khôi phục, phiên và token; xử lý các tình huống phiên phân tán và liên kết SSO; cũng như kiểm thử kết quả thu hồi thay vì chỉ tin thông báo thành công.

## 1. Ba khái niệm dễ bị nhầm khi khôi phục

| Khái niệm | Tác động chính | Không tự làm được điều gì? |
| --- | --- | --- |
| **Khôi phục tài khoản** | Xác minh quyền sở hữu và thiết lập lại khả năng truy cập hợp lệ | Không mặc nhiên thu hồi mọi seed, passkey, session hay token cũ |
| **Thu hồi yếu tố (factor revocation)** | Không còn chấp nhận authenticator/secret cụ thể để xác thực tương lai | Không tự đóng phiên đã đăng nhập bằng yếu tố đó |
| **Vô hiệu hóa phiên (session invalidation)** | Làm cookie/session/token liên quan mất khả năng truy cập theo chính sách | Không tự ngăn authenticator cũ tạo lượt đăng nhập mới nếu nó vẫn active |
| **Thông báo bảo mật** | Giúp chủ tài khoản phát hiện thay đổi và yêu cầu hỗ trợ | Không phải bằng chứng người nhận đã đồng ý, cũng không phải biện pháp thu hồi |

Ví dụ: một người xóa TOTP của điện thoại cũ. Server từ chối mọi OTP mới tính bằng seed đó, nhưng một cookie phiên đã được cấp trước đây có thể **vẫn được chấp nhận**. Đây là trạng thái **factor đã thu hồi, phiên chưa thu hồi**.

Ngược lại, đăng xuất toàn bộ thiết bị có thể chặn phiên hiện tại nhưng **không vô hiệu seed cũ**. Người giữ seed và có điều kiện xác thực khác vẫn có thể tạo phiên mới.

**Bài học cốt lõi:** phải kiểm tra **cả khả năng xác thực tiếp theo và những quyền truy cập đã được cấp**.

## 2. Mô hình đe dọa: mất thiết bị khác với mất quyền kiểm soát tài khoản

Trước khi quyết định thu hồi, cần đánh giá tình trạng thực tế. Không nên coi mọi yêu cầu “quên MFA” có cùng mức rủi ro.

| Tình huống | Giả định rủi ro | Hướng đánh giá |
| --- | --- | --- |
| **Điện thoại hỏng, không truy cập được** | Có thể chỉ mất tính sẵn sàng của authenticator | Xác minh recovery, thay yếu tố; đánh giá phiên theo chính sách |
| **Điện thoại thất lạc không rõ ai giữ** | Thiết bị và phiên trên thiết bị có thể bị truy cập | Thu hồi authenticator bị mất và phiên thiết bị liên quan; cân nhắc phạm vi rộng hơn |
| **Nghi seed TOTP hoặc recovery code bị sao chép** | Kẻ khác có thể tạo OTP hoặc dùng mã dự phòng | Thu hồi secret/mã cũ, rà soát phiên và thay đổi sau đăng nhập |
| **Tài khoản email khôi phục bị chiếm** | Kênh thông báo và recovery có thể bị attacker đọc/điều khiển | Không dựa duy nhất vào email đó để xác minh hoặc thông báo |
| **Kẻ tấn công đã đăng nhập, thêm passkey riêng** | Có persistence qua authenticator và phiên mới | Điều tra toàn bộ yếu tố mới, phiên, token và thay đổi bảo mật |
| **Người dùng tự thay phương thức theo kế hoạch** | Thường không có dấu hiệu xâm nhập | Thực hiện có kiểm soát, bảo vệ yếu tố cũ trong thời gian chuyển tiếp phù hợp |
| **Recovery do hỗ trợ thủ công** | Nguy cơ social engineering và vượt chính sách MFA | Kiểm danh tính độc lập, phân quyền hỗ trợ, phê duyệt và audit |

Các tài sản cần bảo vệ không chỉ là màn hình đăng nhập: **authenticator đã đăng ký, seed TOTP/HOTP, số điện thoại/email xác thực, recovery codes, cookie phiên, access/refresh tokens, OAuth grants, thiết bị đáng tin và quyền quản trị**.

Đặc biệt, một kẻ tấn công có thể **khởi tạo yêu cầu recovery giả** để kích hoạt thông báo, đánh lừa bộ phận hỗ trợ hoặc ép nạn nhân cung cấp mã. Bởi vậy, thông báo phải rõ về trạng thái yêu cầu và hướng dẫn an toàn, nhưng **không thay thế việc xác minh quyền thực hiện recovery**.

## 3. Luồng trạng thái khôi phục an toàn

Một quy trình tốt có trạng thái riêng cho **yêu cầu khôi phục**, thay vì chuyển trực tiếp từ “nhận được form” sang “đã thay MFA”.

~~~mermaid
flowchart TD
    A[Yêu cầu recovery] --> B[Đánh giá chính sách, danh tính và rủi ro]
    B --> C{Đủ bằng chứng và được phép?}
    C -- Không --> D[Từ chối / xác minh bổ sung / hỗ trợ]
    C -- Có --> E[Recovery pending, thông báo kênh đã tin]
    E --> F{Chống gian lận hoặc thời gian chờ cần thiết?}
    F -- Có --> G[Review / hạn chế quyền theo chính sách]
    F -- Không --> H[Chấp thuận thay đổi]
    G --> H
    H --> I[Thu hồi yếu tố cũ bị ảnh hưởng]
    I --> J[Vô hiệu phiên/token liên quan]
    J --> K[Đăng ký yếu tố mới và xác minh]
    K --> L[Phiên mới có quyền phù hợp]
    L --> M[Thông báo kết quả, audit, giám sát]
~~~

Sơ đồ thể hiện **thứ tự kiểm soát logic**, không phải thứ tự bắt buộc của mọi giao dịch kỹ thuật. Một số hệ thống đăng ký yếu tố mới trong trạng thái hạn chế rồi **commit việc thay thế và thu hồi cũ** theo một quá trình được kiểm soát. Điều không được phép là **cấp quyền đầy đủ cho yếu tố mới trong khi yếu tố cũ bị nghi chiếm vẫn có quyền không kiểm soát**, hoặc phát thông báo thành công khi thu hồi thực tế chưa có hiệu lực.

### Những điều kiện quan trọng

- **Yêu cầu đang chờ** có ID, tài khoản, mục đích, thời hạn và trạng thái; không được dùng lại tùy tiện.
- **Bằng chứng phục hồi** được xác minh theo chính sách, không chỉ xác thực quyền sở hữu email/số mới do người yêu cầu tự nhập.
- **Chỉ bên được phép** chuyển trạng thái pending → approved/committed.
- **Thông báo trước và sau** có nội dung, kênh và thời điểm phù hợp.
- **Thu hồi và cấp mới** phải có cơ chế xử lý lỗi/partial completion rõ.
- **Phiên recovery hạn chế** không được tự trở thành phiên toàn quyền chỉ vì tạo được authenticator mới.

## 4. Thông báo khôi phục: phát hiện, không phải cấp phép

Thông báo là một lớp **phát hiện và phản ứng**. Nó giúp chủ tài khoản nhận ra yêu cầu hoặc thay đổi trái phép, kể cả khi họ không còn truy cập được authenticator chính.

Nên phân biệt ít nhất ba loại sự kiện:

| Thời điểm | Mục đích thông báo | Lưu ý |
| --- | --- | --- |
| **Khi yêu cầu recovery được mở** | Cảnh báo có người đang tìm cách khôi phục | Không tuyên bố đã đổi yếu tố nếu chưa thực hiện |
| **Khi thay đổi được chấp thuận hoặc bắt đầu có hiệu lực** | Cho biết những yếu tố/phiên sẽ bị ảnh hưởng | Nêu rõ hướng phản ứng an toàn |
| **Khi hoàn tất hoặc bị hủy** | Giúp đối soát trạng thái cuối | Không gửi seed, OTP, recovery code hoặc token |

Không phải mọi hệ thống đều cần gửi cả ba thông báo tới mọi kênh. Tần suất và nội dung cần cân nhắc **độ nhạy thao tác, tránh spam, khả năng liên hệ và quyền riêng tư**.

### Thông báo không được tự chứng minh quyền sở hữu

Nếu attacker kiểm soát email khôi phục, họ cũng có thể **đọc, xóa hoặc trả lời thông báo**. Vì vậy:

- Việc email gửi thành công **không chứng minh chủ tài khoản đã nhận**.
- Việc có người bấm một liên kết trong email **không mặc nhiên chứng minh danh tính**, đặc biệt khi kênh đã bị nghi chiếm.
- Việc không có phản đối trong một khoảng thời gian **không tự biến yêu cầu rủi ro cao thành hợp lệ**.
- Thông báo tới **chính địa chỉ vừa đổi** không thay thế việc cảnh báo qua **kênh cũ còn tin cậy**.
- Với recovery rủi ro cao, có thể cần **điều kiện xác minh độc lập, thời gian chờ hoặc phê duyệt tăng cường**.

**Tách hai câu hỏi:** *Ai được quyền thực hiện recovery?* và *Ai cần biết recovery đã xảy ra?*

## 5. Chọn kênh thông báo và nội dung phù hợp

Các kênh có thể gồm email cũ đã xác minh, ứng dụng/thiết bị đã đăng ký, thông báo bảo mật nội bộ, số điện thoại liên hệ hoặc kênh hỗ trợ doanh nghiệp đã được xác thực. Mỗi kênh có rủi ro riêng.

| Kênh | Lợi ích | Giới hạn |
| --- | --- | --- |
| **Email cũ** | Chủ tài khoản có thể thấy thay đổi kênh recovery | Email có thể bị chiếm hoặc đã mất quyền truy cập |
| **Thông báo trong phiên/ứng dụng** | Hiển thị bối cảnh và lịch sử bảo mật | Phiên hiện tại có thể bị chiếm hoặc sẽ bị thu hồi |
| **Thiết bị xác thực còn tin cậy** | Có thể liên hệ kênh độc lập | Thiết bị đã mất hoặc thông báo có thể bị giả |
| **SMS đến số cũ** | Dễ tiếp cận một số nhóm người dùng | SIM swap, chuyển số và lộ nội dung trên thiết bị |
| **Hỗ trợ/đầu mối tổ chức** | Có cơ chế xác minh và escalation | Nhân viên có thể bị social engineering nếu quy trình yếu |

**Nguyên tắc ưu tiên:** dùng những kênh **đã được xác lập trước yêu cầu recovery** và còn có căn cứ tin cậy; không chỉ dùng một kênh mới do người yêu cầu cung cấp.

### Thông báo nên nói gì?

- **Loại sự kiện:** yêu cầu khôi phục, xóa authenticator, thay email, đăng xuất phiên hay hoàn tất khôi phục.
- **Thời điểm** và ứng dụng/tài khoản liên quan, với dữ liệu cá nhân được hạn chế phù hợp.
- **Trạng thái thực:** đang chờ, đã được chấp thuận, đã hoàn tất hoặc bị từ chối.
- **Tác động:** yếu tố nào bị thay thế (mô tả không nhạy cảm), những thiết bị/phiên nào có thể phải đăng nhập lại.
- **Nếu không phải bạn:** hướng dẫn tự truy cập ứng dụng/trang chính thức hoặc đầu mối hỗ trợ được xác minh.
- **Không bao giờ yêu cầu:** đọc OTP, gửi QR/seed, recovery code, mật khẩu hoặc xác nhận push do người khác khởi tạo.

Tránh đưa **liên kết chứa token nhạy cảm** hoặc dữ liệu đủ để tiếp quản tài khoản vào thông báo. Nếu cần liên kết đến trang trạng thái, nên yêu cầu xác thực thích hợp trước khi cho phép thay đổi bảo mật; có thể hướng dẫn người dùng **tự mở ứng dụng/trang đã biết** thay vì tin đường dẫn trong thông điệp bất ngờ.

## 6. Tránh lộ thông tin và tạo công cụ quấy rối qua recovery

Thông báo recovery có thể bị lạm dụng nếu người không xác thực được tài khoản cũng có thể kích hoạt hàng loạt yêu cầu.

### Ba nguy cơ

1. **Account enumeration:** thông báo khác biệt quá rõ có thể giúp đoán tài khoản có tồn tại hay không.
2. **Notification bombing:** gửi lặp SMS/email/push khiến chủ tài khoản mệt mỏi, mất cảnh giác hoặc khó phân biệt cảnh báo thật.
3. **Social engineering:** attacker gọi giả danh hỗ trợ, lấy chính thông báo recovery làm bằng chứng “hệ thống đang gặp lỗi”.

### Các kiểm soát

- Đối với giao diện chưa xác thực, dùng **phản hồi không tiết lộ sự tồn tại tài khoản** khi thích hợp.
- Giới hạn yêu cầu theo tài khoản/nguồn/hành vi, có chống tự động hóa và giám sát.
- Gộp hoặc giới hạn thông báo giống nhau mà **không bỏ những cảnh báo quan trọng về thay đổi đã có hiệu lực**.
- Có cách **từ chối/báo cáo yêu cầu trái phép**, nhưng nút đó không được tự trở thành một kênh chiếm tài khoản.
- Không đưa OTP, đường reset có quyền quá rộng hoặc thông tin định danh dư thừa vào email/SMS.
- Không để hỗ trợ dùng một “mã sự cố” từ email như bằng chứng sở hữu tài khoản nếu mã đó không được thiết kế cho việc xác minh.

**Giảm spam không có nghĩa được tắt cảnh báo về một thay đổi bảo mật quan trọng.** Cần thiết kế phân loại ưu tiên và giới hạn gửi một cách có trách nhiệm.

## 7. Thu hồi yếu tố: cần biết chính xác đang thu hồi gì

Một tài khoản có thể đăng ký **nhiều authenticator độc lập**. Khi thu hồi, hệ thống phải định danh đúng yếu tố và loại bí mật/cơ chế tương ứng.

| Phương thức | Đối tượng cần thu hồi | Kiểm tra sau thu hồi |
| --- | --- | --- |
| **TOTP/HOTP** | Shared secret/seed và trạng thái factor | OTP mới tính bằng seed cũ không còn được chấp nhận |
| **Khóa FIDO/WebAuthn/passkey** | Credential ID/public key registration tại RP | Assertion ký bằng credential đã thu hồi bị từ chối |
| **Push MFA** | Thiết bị/ứng dụng đăng ký và khóa hoặc kênh ràng buộc | Thiết bị cũ không phê duyệt được challenge mới |
| **SMS OTP** | Số/kênh nhận mã đã đăng ký cho mục đích MFA | Mã không còn được gửi/nhận để xác thực qua số cũ |
| **Email OTP/recovery** | Kênh email hoặc quyền dùng email đó cho xác minh/khôi phục | Email cũ không tiếp tục là đường recovery nếu bị thu hồi |
| **Recovery codes** | Bộ mã hoặc từng mã dự phòng chưa dùng | Mã cũ không thể dùng lại; bộ mới được cấp an toàn |
| **Authenticator dự phòng** | Từng thiết bị/credential theo danh sách đăng ký | Chỉ những yếu tố cần thu hồi bị vô hiệu |

**Thu hồi passkey tại RP** là xóa/vô hiệu **đăng ký credential của dịch vụ**, không mặc nhiên xóa bản passkey trên mọi thiết bị đồng bộ của người dùng. Người dùng có thể vẫn nhìn thấy mục passkey trong trình quản lý, nhưng **RP phải từ chối chữ ký của credential đã revoked**.

**Thu hồi TOTP seed** không có nghĩa chờ mã OTP hiện tại hết hạn. Seed cũ vẫn sinh mã tương lai cho đến khi verifier ngừng chấp nhận nó.

### Không xóa nhầm toàn bộ phương thức tốt

Nếu người dùng chỉ mất một khóa bảo mật nhưng vẫn giữ khóa dự phòng, chính sách có thể thu hồi **riêng credential của khóa mất** mà không bắt họ thay mọi khóa còn tin cậy. Ngược lại, nếu có dấu hiệu attacker thêm nhiều credential trái phép hoặc toàn tài khoản đã bị chiếm, cần xem xét thu hồi **tất cả yếu tố không thể xác minh nguồn gốc tin cậy** và yêu cầu đăng ký lại có kiểm soát.

## 8. Thu hồi phải có hiệu lực ở phía verifier

Một trạng thái giao diện **“Đã xóa phương thức MFA”** không đủ để chứng minh thực sự thu hồi.

Các thuộc tính cần có:

1. Mỗi yếu tố có **định danh và trạng thái** riêng: pending, active, revoked, replaced hoặc tương đương.
2. Verifier kiểm **trạng thái hiện tại** trước khi chấp nhận OTP, assertion hoặc push response.
3. Những **challenge đang chờ** gắn với yếu tố bị thu hồi cũng được hủy hoặc bị từ chối.
4. Thao tác thu hồi được xử lý **nhất quán** qua các node, cache và hệ thống vệ tinh.
5. Việc **khôi phục database từ bản backup cũ** không được vô tình kích hoạt lại yếu tố đã revoked.
6. Việc đăng ký yếu tố mới có **xác minh và binding** phù hợp, không tái sử dụng seed bị nghi lộ.
7. Sự kiện thu hồi có audit, nhưng không ghi seed, OTP, khóa riêng hoặc recovery code.

~~~text
factor_id: factor-EXAMPLE-04
type: totp
account_id: account-EXAMPLE
state: active
revoked_at: null

Sau quyết định thu hồi:
state: revoked
revoked_at: <mốc thời gian>
reason: recovery_lost_device

Bất kỳ lần xác minh sau đó:
  require state == active
  nếu khác active -> reject
~~~

Ví dụ chỉ minh họa **trạng thái nghiệp vụ**, không phải cấu trúc lưu trữ bắt buộc hay cú pháp của một hệ thống cụ thể.

### Điều cần lưu ý khi đổi đồng thời

Nếu một request OTP bắt đầu kiểm ngay lúc một phiên thu hồi yếu tố được commit, hệ thống cần quy định **điểm có hiệu lực** và cách xử lý cạnh tranh. Những hành động nhạy cảm phải **kiểm lại assurance/quyền trước khi thực thi**, để challenge đã kiểm tra một phần không tiếp tục cho quyền vượt quá chính sách.

## 9. Thu hồi yếu tố cũ không tự đóng phiên đang hoạt động

Sau khi một người đăng nhập bằng MFA, dịch vụ thường cấp **cookie phiên hoặc token**. Những bằng chứng này có thể tiếp tục hoạt động mà không yêu cầu OTP cho mỗi request.

Giả sử điện thoại bị mất chứa:

- Một ứng dụng TOTP.
- Một ứng dụng dịch vụ đã đăng nhập.
- Một hoặc nhiều **refresh token** còn hiệu lực.

Khi chỉ thu hồi seed TOTP, người giữ điện thoại có thể **không cần nhập OTP mới** để tiếp tục dùng phiên đã có. Chính vì thế, quy trình recovery phải quyết định riêng **phiên và token nào cần bị vô hiệu hóa**.

### Các lớp cần phân biệt

| Đối tượng | Ví dụ | Ý nghĩa của thu hồi |
| --- | --- | --- |
| **Server-side session ID** | Cookie opaque trỏ đến session store | Session bị đánh dấu revoked hoặc xóa hiệu lực ở server |
| **Cookie browser** | Cookie mang session ID | Xóa cookie trên browser hiện tại giúp UX, **không thay việc thu hồi server-side** |
| **Access token** | Token API ngắn hạn hoặc JWT | Cần cơ chế hết hạn/thu hồi/kiểm phiên tương ứng |
| **Refresh token** | Token dùng cấp access token mới | Phải vô hiệu hóa các refresh token liên quan, có thể cả token family |
| **Phiên trên thiết bị** | App mobile, desktop, browser khác | Cần tìm những phiên liên quan tới thiết bị hoặc sự cố |
| **OAuth grant** | Ủy quyền cho ứng dụng bên thứ ba | Không tự mất hiệu lực khi đổi TOTP; đánh giá có cần thu hồi riêng |
| **Remembered/trusted device** | Cơ chế ghi nhớ thiết bị hoặc miễn hỏi lại MFA | Xóa trust nếu thiết bị mất hoặc bị nghi chiếm |

**Không nhầm cookie bị xóa trong một tab với mọi phiên toàn hệ thống đã bị thu hồi.** Trách nhiệm thu hồi nằm ở phía dịch vụ hoặc authorization/session server có quyền quyết định token còn hợp lệ.

## 10. Xác định phạm vi “phiên liên quan”

Không phải mọi sự cố đều cần xóa toàn bộ phiên, nhưng **không được thu hồi quá hẹp** khi tài khoản thực sự có dấu hiệu bị chiếm.

| Trường hợp | Phạm vi tối thiểu cần đánh giá | Có thể mở rộng khi nào? |
| --- | --- | --- |
| **Mất điện thoại chỉ chứa authenticator** | Credential trên điện thoại, phiên của thiết bị nếu có | Khi không chắc thiết bị có phiên/secret khác |
| **Mất điện thoại có ứng dụng đang đăng nhập** | Phiên/token trên thiết bị và authenticator bị mất | Nếu có dấu hiệu đăng nhập lạ, token bị sao chép hoặc thay đổi bảo mật |
| **Nghi TOTP seed bị lộ** | Seed, challenge đang chờ, phiên có nguồn gốc/hoạt động đáng ngờ | Nếu không thể phân biệt phiên hợp lệ và trái phép |
| **Recovery do chủ tài khoản yêu cầu, không có dấu hiệu xâm nhập** | Những phiên/phương thức bị chính sách thay thế | Nếu chính sách ngành hoặc mức quyền yêu cầu tái xác thực toàn bộ |
| **Bằng chứng tài khoản đã bị chiếm** | Toàn bộ phiên người dùng, refresh tokens, credential trái phép và grants liên quan | Có thể mở rộng tới ứng dụng liên kết và tài khoản khác bị ảnh hưởng |
| **Thay chính sách đặc quyền hoặc revoke admin** | Phiên/token mang đặc quyền bị thu hồi | Nếu phát hiện cấp quyền rộng, token khác hoặc service identities liên quan |

**Phạm vi dựa trên bằng chứng rủi ro.** Với sự cố nghi chiếm tài khoản nặng, **đăng xuất tất cả phiên và thu hồi token liên quan** thường phù hợp. Với một thay đổi có kiểm soát không có dấu hiệu xâm nhập, có thể giữ những phiên còn tin cậy theo chính sách.

Điểm bắt buộc là phải nêu rõ **phiên nào được giữ, phiên nào bị đóng, vì sao**, không đơn giản coi mọi trường hợp “đổi MFA” là hành động giống nhau.

## 11. Thiết kế vô hiệu hóa phiên và token

### Phiên server-side

Với cookie chứa ID ngẫu nhiên tham chiếu tới session store, dịch vụ có thể:

1. Xác định các session thuộc tài khoản/thiết bị hoặc sự kiện cần thu hồi.
2. Đánh dấu **revoked** hoặc xóa hiệu lực của session IDs.
3. Bảo đảm mọi request tiếp theo **kiểm trạng thái hiện tại**, không chỉ tin cookie.
4. Đóng quyền step-up/assurance gắn với phiên bị thu hồi.
5. Phát hành phiên mới sau recovery bằng **session ID mới**, mức bảo đảm và thời hạn phù hợp.

### Access token tự chứa

Nếu API chấp nhận JWT **không tra trạng thái server**, token cũ đã phát hành có thể còn hiệu lực tới khi hết hạn, dù tài khoản vừa recovery.

Các phương án cần đánh giá:

- **Access token có thời hạn ngắn**; hiểu rõ cửa sổ phơi nhiễm còn lại.
- **Introspection** hoặc kiểm trạng thái khi chính sách yêu cầu thu hồi gần thời gian thực.
- **Denylist** theo token ID hoặc **session/account version** được resource server kiểm.
- Thu hồi **refresh token/token family**, không để tiếp tục cấp access token mới.
- Chặn hoặc hạn chế các API nhạy cảm theo trạng thái sự cố/recovery.

**Không thể hứa “thu hồi tức thì” khi resource server vẫn chấp nhận một JWT offline chưa hết hạn mà không kiểm bất kỳ trạng thái thu hồi nào.** Thiết kế phải nói rõ độ trễ thu hồi chấp nhận được và cơ chế để đạt mục tiêu đó.

### Token và phiên khác

Ngoài cookie đăng nhập, hệ thống có thể có:

- OAuth access/refresh tokens của ứng dụng bên thứ ba.
- Token mobile hoặc desktop lâu hạn.
- Session của ứng dụng khác cùng tổ chức.
- API tokens do người dùng tạo, có quyền rộng.
- Các remembered-device grants và step-up permissions.

Không cần thu hồi **mọi service account của tổ chức** chỉ vì một người dùng mất điện thoại. Nhưng phải rà soát **các quyền đã được cấp dưới danh tính hoặc phiên bị ảnh hưởng**. Với sự cố quyền cao, phạm vi điều tra có thể rộng hơn tài khoản người dùng ban đầu.

## 12. Recovery trong SSO/federation: IdP khác RP

Trong hệ thống đăng nhập tập trung, **Identity Provider (IdP)** xác thực người dùng, còn mỗi **Relying Party/Service Provider (RP/SP)** có thể tạo **phiên ứng dụng riêng**.

~~~mermaid
flowchart LR
    U[Người dùng] --> I[IdP: tài khoản và MFA]
    I --> A[Ứng dụng A / phiên A]
    I --> B[Ứng dụng B / phiên B]
    I --> C[Ứng dụng C / phiên C]
    I --> R[Recovery: thu hồi yếu tố]
    R -.->|Cần cơ chế phối hợp| A
    R -.->|Cần cơ chế phối hợp| B
    R -.->|Cần cơ chế phối hợp| C
~~~

Khi thu hồi một authenticator tại IdP:

- IdP có thể ngừng chấp nhận authenticator cũ cho **lần đăng nhập mới**.
- Phiên hiện tại của IdP có thể bị thu hồi theo chính sách.
- Các RP có thể **vẫn còn cookie phiên riêng** hoặc access token đã cấp trước đó.
- Không được giả định rằng đổi MFA tại IdP **tự động** đăng xuất người dùng khỏi mọi ứng dụng.

### Kiểm soát liên kết phù hợp

- Xác định các ứng dụng nào cần biết sự kiện **recovery, credential revoked, session revoked hoặc account compromised**.
- Dùng cơ chế federation/logout/event phù hợp mà các bên **thực sự hỗ trợ và kiểm chứng**.
- Với **OpenID Connect**, có thể xem xét các cơ chế như **back-channel logout** hoặc những phương thức quản lý phiên/sự kiện tương thích.
- Với **SAML**, xem xét khả năng **Single Logout** và trạng thái phiên SP; không mặc định mọi SP triển khai đầy đủ.
- Với OAuth, kiểm soát hiệu lực token và **token revocation** phù hợp kiến trúc.
- Mỗi RP vẫn phải tự **thu hồi hoặc kiểm lại phiên của chính mình**, đặc biệt với tài nguyên nhạy cảm.

**Đừng nhầm “người dùng phải MFA lại tại IdP” với “mọi phiên RP cũ đã bị vô hiệu hóa”.** Hai kết quả này phải được kiểm thử riêng.

## 13. Recovery session phải bị giới hạn quyền

Để người dùng đang mất authenticator có thể thiết lập lại yếu tố, hệ thống thường cần một **phiên khôi phục tạm**. Phiên này có thể đã qua một số bước xác minh, nhưng **không nên tự đồng nhất với phiên đăng nhập toàn quyền**.

| Khả năng | Trong recovery session |
| --- | --- |
| Xem trạng thái yêu cầu khôi phục của chính mình | Có thể cho phép sau xác minh phù hợp |
| Đăng ký authenticator thay thế trong luồng đã duyệt | Cho phép theo phạm vi kiểm soát |
| Xem dữ liệu nhạy cảm toàn tài khoản | Không mặc nhiên |
| Xuất dữ liệu, chuyển tiền, cấp vai trò | Không cho phép chỉ vì có recovery session |
| Tạo API token quyền rộng | Không mặc nhiên |
| Xem hoặc xuất seed/QR cũ | Không |
| Vô hiệu cơ chế giám sát và thông báo | Không |

Khi khôi phục thành công:

1. Xác minh **authenticator mới thực sự được đăng ký và kiểm tra**, không chỉ nhận yêu cầu.
2. Cắt quyền của authenticator/secret cũ cần thu hồi.
3. Vô hiệu các phiên/token liên quan.
4. Cấp **session ID mới** với mức xác thực phù hợp; có thể cần xác thực lại hoàn chỉnh trước thao tác rủi ro cao.
5. Vô hiệu **challenge, liên kết và recovery session** tạm đã tiêu thụ.
6. Gửi thông báo hoàn tất và lưu audit.

Nếu chỉ dùng email khôi phục để tạo yếu tố mới, **không được tự suy luận** mức bảo đảm của phiên mới tương đương một lần phishing-resistant MFA. Phải kiểm đúng chính sách bảo đảm và phương thức thực sự đã sử dụng.

## 14. Phòng tránh lỗi đồng thời và trạng thái thu hồi không nhất quán

Trong một hệ thống phân tán, recovery có thể tác động đến nhiều kho và dịch vụ. Có những lỗi khó phát hiện:

- Yếu tố TOTP đã revoked ở database chính nhưng một verifier khác còn cache **active**.
- Một challenge OTP/push được phát trước thu hồi, sau đó được chấp nhận khi yếu tố đã revoked.
- Session ID đã bị thu hồi nhưng một node API còn cache phiên có quyền.
- Refresh token bị thu hồi nhưng access token còn dùng được theo thiết kế.
- Hai yêu cầu recovery đồng thời thêm hai authenticator mới.
- Retry sau lỗi mạng tạo lại factor hoặc gửi thông báo “hoàn tất” nhiều lần.
- Backup cũ được restore làm yếu tố/session bị thu hồi **sống lại**.

### Những thuộc tính cần thiết

**Một điểm có hiệu lực rõ ràng:** biết từ thời điểm nào yếu tố hoặc phiên phải bị từ chối. Các hệ thống phải có cách đồng bộ trạng thái hoặc kiểm nguồn tin cậy phù hợp với độ trễ thu hồi cho phép.

**Chuyển trạng thái nguyên tử tại phạm vi có thể:** thao tác duyệt và thu hồi trong cùng kho phải tránh race. Với nhiều dịch vụ không có transaction chung, cần quy trình **có bước, giám sát, retry an toàn và xử lý từng phần**.

**Idempotency:** gửi lặp cùng yêu cầu recovery không được thêm liên tục authenticator mới hoặc làm lại thao tác gây nguy hiểm.

**Recheck trước hành động nhạy cảm:** nếu một bước xác thực đã được kiểm trước thu hồi, hệ thống vẫn phải kiểm trạng thái phiên/yếu tố theo chính sách trước khi commit giao dịch.

**Restore an toàn:** khôi phục dữ liệu không được vô tình đảo ngược quyết định thu hồi; cần reconcile các sự kiện bảo mật hoặc một nguồn trạng thái có độ tin cậy phù hợp.

### Khi thu hồi không thành công một phần

Không nên gửi thông báo **“đã an toàn hoàn toàn”** nếu việc vô hiệu session/token quan trọng chưa hoàn tất. Cần hiển thị **trạng thái đang xử lý**, tiếp tục retry có kiểm soát, hạn chế chức năng nhạy cảm và chuyển sự cố tới đội vận hành khi cần.

## 15. Thứ tự thay thế yếu tố và cắt phiên theo mức rủi ro

Có một khác biệt vận hành đáng kể:

- **Thiết bị mất nhưng chưa có dấu hiệu xâm nhập:** ưu tiên không làm người dùng mất lối vào cuối cùng; có thể thiết lập phương thức thay thế trong **recovery session được kiểm soát**, sau đó thu hồi yếu tố cũ và phiên liên quan trước khi cấp quyền đầy đủ.
- **Nghi tài khoản đang bị chiếm hoặc seed/phiên đã lộ:** nên **hạn chế/thu hồi các quyền nguy hiểm sớm**, sau đó mới cho thiết lập authenticator mới qua quy trình phục hồi đủ mạnh.

Không có một thứ tự tuyệt đối cho mọi hệ thống. Nhưng quy trình phải có **điều kiện kiểm soát không thể bỏ qua**:

1. Attacker không thể sử dụng **factor cũ bị thu hồi** để đăng nhập lại.
2. Phiên/token được xác định là rủi ro không còn cấp quyền theo chính sách.
3. Factor mới chỉ được kích hoạt sau **xác minh quyền đăng ký**.
4. Không có khoảng thời gian mà **factor cũ không còn tin cậy** và **phiên mới của attacker** được coi là hợp lệ chỉ vì quá trình chuyển đổi.
5. Nếu bị gián đoạn, hệ thống có trạng thái an toàn và cách phục hồi hợp lệ, không tự **bỏ MFA để hoàn tất**.

### Tránh “cửa sổ song song” thiếu kiểm soát

Một số hệ thống cho tồn tại đồng thời yếu tố mới và cũ để tránh khóa tài khoản. Điều này có thể hợp lý khi **thay thế có kiểm soát, yếu tố cũ còn tin cậy**, nhưng không phù hợp khi **yếu tố cũ đã bị mất hoặc bị nghi sao chép**. Phải quy định rõ **khi nào chỉ chấp nhận mới, khi nào cũ bị vô hiệu**.

## 16. Nhân viên hỗ trợ và quy trình khôi phục thủ công

Khi người dùng không còn bất kỳ authenticator nào, hỗ trợ thủ công có thể là con đường cần thiết. Đây cũng là mục tiêu **social engineering** thường gặp.

### Những quyền hỗ trợ nên và không nên có

| Hoạt động | Chính sách định hướng |
| --- | --- |
| Xem metadata: yếu tố active/revoked, thời điểm thay đổi | Chỉ vai trò được cấp và theo nhu cầu |
| Hướng dẫn người dùng tự khởi tạo recovery | Được phép, qua quy trình chính thức |
| Yêu cầu người dùng đọc OTP, gửi recovery code/QR seed | **Không** |
| Tự xem/xuất TOTP seed hoặc private key | **Không** |
| Tự tắt MFA chỉ sau câu hỏi thông tin công khai | **Không** |
| Đề nghị khóa tạm khi có dấu hiệu chiếm tài khoản | Có thể trong giới hạn chính sách/kiểm toán |
| Phê duyệt recovery rủi ro cao | Cần xác minh độc lập, phân quyền và có thể **dual control** |
| Thu hồi phiên/token khi xác nhận sự cố | Qua quyền và công cụ được kiểm soát, có audit |

### Khi người yêu cầu tự xưng là chủ tài khoản

Không dùng chỉ **ngày sinh, tên trường học, thông tin hồ sơ công khai hoặc mã OTP do người gọi đưa** làm bằng chứng đủ mạnh. Cần áp dụng phương pháp xác minh đã được tổ chức đánh giá theo mức rủi ro, tránh tiết lộ trạng thái tài khoản cho người chưa được xác minh.

Nhân viên hỗ trợ không nên có một **“nút khôi phục toàn quyền”** không yêu cầu xác minh/quy trình phê duyệt, vì nó sẽ trở thành con đường bypass MFA.

## 17. Giám sát và kiểm toán: chứng minh đã thu hồi thật

Một sự kiện recovery không nên chỉ có log **“request processed”**. Đội vận hành cần biết **thay đổi nào có hiệu lực**, trên những tài nguyên nào và còn bước nào đang chờ.

| Nhóm trường audit | Mục đích |
| --- | --- |
| **recovery_request_id** | Ghép các bước của cùng yêu cầu |
| **account/principal** | Xác định tài khoản liên quan |
| **initiator và approval role** | Phân biệt người dùng tự phục hồi với hỗ trợ |
| **risk/reason category** | Mất thiết bị, nghi lộ seed, sự cố tài khoản |
| **factor IDs và trạng thái** | Biết yếu tố nào bị revoked/replaced |
| **Session/token scope** | Biết thiết bị, phiên, token family hoặc grant nào bị ảnh hưởng |
| **thời điểm có hiệu lực** | Kiểm tra trễ propagation hoặc request cạnh tranh |
| **notification channel/result** | Chứng minh hệ thống đã cố gửi cảnh báo tới kênh nào |
| **recovery outcome** | Pending, rejected, partial, completed |
| **follow-up action** | Thu hồi bổ sung, điều tra hoặc hỗ trợ thủ công |

**Không ghi OTP, password, TOTP seed, QR cấp phát, recovery code, session cookie, raw access/refresh token hoặc private key**. Những trường như factor ID, token family ID và request ID chỉ dùng cho correlation/điều tra; phải được quản lý để **không biến chính chúng thành credential**.

### Tín hiệu cảnh báo đáng chú ý

- Recovery bắt đầu ngay sau đăng nhập từ thiết bị/vị trí bất thường.
- Thay email/số khôi phục rồi lập tức xóa MFA cũ.
- Thêm authenticator mới và cấp API token quyền cao trong thời gian ngắn.
- Request xác thực bằng **factor đã revoked**.
- Refresh token từ **thiết bị bị báo mất** tiếp tục được sử dụng.
- Một RP vẫn chấp nhận session khi IdP đã phát sự kiện thu hồi tương ứng.
- Số yêu cầu recovery/tin nhắn bất thường tăng đột biến.
- Nhiều tài khoản được hỗ trợ bởi cùng một nhân viên theo mẫu bất thường.
- Trạng thái audit nói **completed** nhưng hệ thống phụ còn **active**.

Cảnh báo là tín hiệu **cần đối chiếu ngữ cảnh**, không tự chứng minh gian lận. Nhưng một yếu tố đã revoked vẫn xác thực thành công là lỗi nghiêm trọng cần ưu tiên xử lý.

## 18. Tình huống thực tế

### Tình huống A — Mất điện thoại, còn khóa bảo mật dự phòng

Người dùng mất điện thoại có TOTP nhưng vẫn có khóa FIDO dự phòng đã đăng ký. Không có dấu hiệu tài khoản bị chiếm.

**Hướng xử lý:** dùng khóa dự phòng theo chính sách để xác minh recovery, thu hồi seed TOTP của điện thoại cũ, đánh giá phiên của thiết bị bị mất, đăng ký phương thức mới và gửi thông báo tới các kênh còn tin cậy. Không mặc định phải xóa khóa dự phòng còn an toàn.

### Tình huống B — Seed TOTP bị gửi trong ticket

Người dùng chụp QR cấu hình TOTP đang active và gửi vào hệ thống hỗ trợ nhiều người có quyền xem.

**Hướng xử lý:** seed có nguy cơ bị sao chép lâu dài. Hạn chế việc phát tán, **thu hồi seed cũ**, tạo seed mới qua luồng an toàn và rà soát phiên/tài khoản có dấu hiệu bị lạm dụng. Chờ mã sáu chữ số hiện tại hết hạn là không đủ.

### Tình huống C — Khôi phục qua email đã bị attacker kiểm soát

Kẻ tấn công nắm email khôi phục và đề nghị thay MFA.

**Hướng xử lý:** email là kênh có nguy cơ bị chiếm, không phải bằng chứng độc lập đủ mạnh. Cần xác minh khác phù hợp và thông báo qua kênh có căn cứ tin cậy, không coi người bấm liên kết email chắc chắn là chủ tài khoản.

### Tình huống D — Xóa TOTP nhưng phiên điện thoại vẫn sống

Server từ chối OTP của điện thoại đã mất, nhưng ứng dụng trên điện thoại vẫn có refresh token còn hiệu lực.

**Hướng xử lý:** thu hồi **token/phiên liên quan tới thiết bị**, không chỉ factor. Nếu token đã cấp access token tự chứa, phải xử lý cửa sổ hiệu lực còn lại theo chính sách và khả năng resource server kiểm trạng thái.

### Tình huống E — Đã thu hồi ở IdP nhưng vẫn truy cập được ứng dụng

IdP xóa authenticator và đóng phiên IdP, nhưng ứng dụng tài chính RP vẫn có cookie riêng.

**Hướng xử lý:** cần cơ chế phối hợp thu hồi phiên RP và kiểm thử từng ứng dụng. Không suy ra rằng thao tác tại IdP đã làm mọi ứng dụng liên kết đăng xuất ngay.

### Tình huống F — Attacker đăng ký thêm passkey trước recovery

Chủ tài khoản dùng quy trình recovery để lấy lại quyền truy cập, nhưng trong danh sách có một passkey lạ được đăng ký trước đó.

**Hướng xử lý:** không chỉ thêm passkey mới của chủ tài khoản. Phải rà soát/thu hồi credential lạ, phiên/token và những thay đổi recovery/ủy quyền do attacker có thể đã tạo; cân nhắc điều tra toàn tài khoản.

### Tình huống G — Hai yêu cầu recovery đồng thời

Người dùng mở hai tab, một tab tạo factor mới, tab kia thực hiện hủy yêu cầu. Hai thao tác đến server gần như cùng lúc.

**Hướng xử lý:** cần kiểm trạng thái/phiên bản và thao tác cập nhật nguyên tử. Không để factor vừa bị hủy vừa được active hoặc có hai recovery sessions toàn quyền từ cùng challenge.

### Tình huống H — Mất điện thoại nhưng không còn kênh cũ

Người dùng không thể truy cập email cũ, số cũ và authenticator. Họ cần hỗ trợ để phục hồi.

**Hướng xử lý:** áp dụng recovery thủ công đã định nghĩa với xác minh tương xứng, giới hạn quyền, audit và có thể có thời gian chờ/dual approval. Không tự bỏ MFA hoặc coi việc kiểm soát **email mới** là bằng chứng đủ mạnh.

## 19. Ma trận kiểm thử thông báo, thu hồi và phiên

Chỉ dùng tài khoản, authenticator và môi trường **được cấp quyền**. Mục tiêu là chứng minh **hiệu lực thu hồi** chứ không phải thu thập bí mật của người dùng.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Bắt đầu recovery hợp lệ | Tạo request pending đúng tài khoản, mục đích và TTL |
| Request recovery của người không được xác minh | Không được tự thay MFA hay cấp phiên toàn quyền |
| Thông báo trước recovery | Nêu trạng thái **đang chờ**, không khẳng định hoàn tất |
| Thông báo sau khi hoàn tất | Nêu thay đổi thực tế, không lộ mã/seed/token |
| Đổi email recovery | Thông báo kênh cũ còn tin cậy theo policy, không chỉ kênh mới |
| Kênh email đã bị nghi chiếm | Không xem thao tác trong email là bằng chứng đủ mạnh |
| OTP tạo bằng seed TOTP đã revoked | Verifier từ chối |
| Assertion từ passkey đã revoked | RP từ chối credential |
| Push response từ thiết bị đã thu hồi | Từ chối, kể cả challenge đã phát trước đó |
| Recovery code đã dùng/thu hồi | Không được tái sử dụng |
| Pending MFA challenge của yếu tố cũ | Bị hủy hoặc từ chối sau điểm thu hồi |
| Cookie phiên của thiết bị bị mất | Không còn truy cập theo phạm vi revoke |
| Refresh token bị revoke | Không thể cấp access token mới |
| JWT cũ còn hạn | Được xử lý theo chính sách hết hạn/trạng thái thu hồi; không hứa thu hồi tức thì khi không có cơ chế |
| Grant ứng dụng bên thứ ba bị xác định là rủi ro | Thu hồi theo chính sách và xác minh hiệu lực |
| Phiên recovery chưa đủ bảo đảm | Không được xuất dữ liệu, chuyển tiền hoặc tạo token cao quyền |
| Hai request recovery chạy đồng thời | Không kích hoạt hai yêu cầu trái trạng thái |
| Retry sau lỗi mạng | Idempotent; không thêm yếu tố ngoài dự kiến |
| Restore backup trước khi thu hồi | Không tái kích hoạt yếu tố/phiên đã revoked |
| RP vẫn có phiên riêng sau revoke tại IdP | Phát hiện và xử lý theo hợp đồng liên kết/logout |
| Log chứa OTP, recovery code, cookie hoặc secret | Test bảo mật FAIL |
| Thông báo gửi thất bại nhưng thay đổi đã hiệu lực | Có trạng thái/alert/retry rõ, không báo thành công hoàn chỉnh sai thực tế |
| Phiên đã bị revoke nhưng yêu cầu đang chạy hoàn tất thao tác nhạy cảm | Cần kiểm lại quyền/trạng thái; không cho vượt chính sách |

### Kết quả cần chứng minh bằng kiểm thử

**Không đủ** nếu UI hiện chữ **“Đã xóa yếu tố”** hoặc **“Đã đăng xuất mọi thiết bị”**. Cần chứng minh:

1. Verifier **từ chối yếu tố cũ**.
2. Endpoint bảo vệ **từ chối phiên/token liên quan**.
3. Không có đường recovery/fallback vẫn cấp quyền bằng yếu tố đã thu hồi.
4. Các hệ thống phụ và RP chịu ảnh hưởng **đạt chính sách thu hồi**.
5. Thông báo phản ánh **trạng thái thật** và không chứa bí mật.
6. Xử lý lỗi, retry, backup và yêu cầu đồng thời **không đảo ngược thu hồi**.

## 20. Bài tập tự đánh giá

**Bài 1.** Phân biệt hậu quả của việc **thu hồi seed TOTP** với **thu hồi cookie phiên** trên một điện thoại đã bị mất. Vì sao phải xét cả hai?

**Bài 2.** Người dùng nhận email “Đã đổi MFA” nhưng không tự thực hiện. Hãy mô tả những thao tác an toàn cần làm và lý do **không trả lời email bằng cách gửi OTP**.

**Bài 3.** Một khôi phục được xác minh chỉ qua địa chỉ email mới do người yêu cầu cung cấp. Lỗ hổng tin cậy nằm ở đâu?

**Bài 4.** Một passkey đã bị xóa khỏi danh sách đăng ký ở RP nhưng vẫn còn thấy trong kho passkey trên thiết bị. Liệu nó còn phải được RP chấp nhận không? Vì sao?

**Bài 5.** Một JWT access token cũ được API kiểm hoàn toàn offline và còn hạn. Nếu hệ thống hứa thu hồi tức thì sau recovery, cần có điều kiện kỹ thuật nào?

**Bài 6.** IdP đã revoke MFA và phiên IdP, nhưng một RP vẫn giữ phiên web riêng. Bên nào phải quản lý phiên RP và có thể cần cơ chế phối hợp nào?

**Bài 7.** Hãy chọn phạm vi thu hồi thích hợp cho hai trường hợp: (a) thay điện thoại theo kế hoạch; (b) bằng chứng attacker đã thêm passkey lạ và xuất dữ liệu.

**Bài 8.** Vì sao không nên đánh dấu **completed** khi session revocation còn lỗi ở một hệ thống quan trọng? Cách báo trạng thái đúng là gì?

**Bài 9.** Thiết kế một thông báo khôi phục nêu rõ loại sự kiện, thời điểm và cách báo “Không phải tôi” nhưng không có OTP, token hoặc liên kết tự cấp quyền.

**Bài 10.** Một đội hỗ trợ có thể xem metadata factor nhưng người gọi yêu cầu gửi seed TOTP “để xác minh”. Đội hỗ trợ nên phản hồi và xử lý thế nào?

**Bài 11.** Khi hai yêu cầu recovery sử dụng cùng một challenge, cần kiểm những trạng thái và điều kiện nguyên tử nào?

**Bài 12.** Lập một ma trận kiểm thử cho **factor revoked, phiên thiết bị mất, refresh token, pending challenge, recovery code, thông báo email cũ và phiên SSO tại RP**.

### Những kết luận cần đạt

- Thông báo **giúp phát hiện**, không tự chứng minh người nhận là chủ tài khoản.
- Yếu tố bị thu hồi không thể dùng để xác thực tiếp; nhưng **phiên đã cấp cần xử lý riêng**.
- Thu hồi tại IdP **không tự động bảo đảm** mọi RP đã đóng session riêng.
- Phạm vi thu hồi phải **phù hợp bằng chứng rủi ro**, có thể từ thiết bị cụ thể tới toàn tài khoản.
- **Recovery session** là quyền hạn chế, không phải phiên truy cập toàn quyền.
- Kiểm thử phải chứng minh **verifier/API thực sự từ chối** chứ không chỉ kiểm trạng thái giao diện.

## 21. Checklist nghiệm thu quy trình khôi phục

- [ ] Có phân loại **mất thiết bị, mất seed, email bị chiếm, tài khoản bị chiếm và thay thế tự nguyện**.
- [ ] Recovery yêu cầu bằng chứng danh tính phù hợp mức rủi ro; không chỉ dựa thông tin công khai.
- [ ] Yêu cầu khôi phục có ID, TTL, trạng thái và cơ chế chống dùng lại.
- [ ] Kênh thông báo được lựa chọn theo mức tin cậy **trước recovery**, không chỉ kênh mới.
- [ ] Thông báo nêu đúng trạng thái đang chờ/hoàn tất và cách phản ứng khi không phải người dùng.
- [ ] Không sử dụng link/cú nhấp thông báo như bằng chứng sở hữu vượt chính sách.
- [ ] Có rate limiting và giám sát chống notification bombing/account enumeration.
- [ ] Authenticator cũ có định danh rõ và trạng thái **revoked** thực sự được verifier kiểm.
- [ ] TOTP seed cũ, passkey credential, thiết bị push, số/email MFA và recovery codes bị thu hồi đúng phạm vi.
- [ ] Challenge MFA đang chờ của yếu tố bị thu hồi không tiếp tục được sử dụng.
- [ ] Session ID, access/refresh tokens, remembered devices và OAuth grants được đánh giá riêng.
- [ ] Với JWT tự chứa, đã nêu rõ độ trễ revoke và cách resource server biết token bị thu hồi.
- [ ] Có chính sách scope: thiết bị cụ thể, nhóm phiên hoặc toàn tài khoản theo rủi ro.
- [ ] Phiên RP/SP trong SSO được xử lý qua cơ chế phối hợp được hỗ trợ, không giả định IdP đóng hết.
- [ ] Recovery session giới hạn quyền và bị tiêu thụ trước khi cấp phiên đầy đủ.
- [ ] Factor mới chỉ active sau khi người yêu cầu có quyền đăng ký và xác minh thành công.
- [ ] Có kiểm soát concurrent requests, idempotency, cache propagation và phục hồi lỗi một phần.
- [ ] Restore từ backup không làm sống lại factor/session đã revoked.
- [ ] Hỗ trợ thủ công có phân quyền, audit, chống social engineering và bước phê duyệt thích hợp.
- [ ] Không ghi OTP, seed, QR, mã khôi phục, session cookie hoặc bearer token vào log/ticket.
- [ ] Có audit thể hiện factor nào, phiên nào, hệ thống nào đã được thu hồi và từ lúc nào.
- [ ] Kiểm thử đã xác nhận đăng nhập bằng yếu tố cũ **thất bại**, request bằng phiên cũ **bị từ chối**.
- [ ] Thông báo **completed** chỉ được phát khi trạng thái hoàn tất thực sự theo tiêu chí đã định.
- [ ] Có quy trình phát hiện yêu cầu recovery trái phép, hỗ trợ khôi phục quyền và ứng phó sự cố.

## 22. Tổng kết

**Khôi phục quyền truy cập an toàn không phải chỉ là “đăng ký MFA mới”.** Nó cần quản lý cùng lúc ba kết quả:

- **Thông báo:** chủ tài khoản biết có yêu cầu/thay đổi, có kênh phản ứng nếu không tự thực hiện, nhưng thông báo không được coi là xác minh danh tính.
- **Thu hồi yếu tố cũ:** verifier ngừng chấp nhận authenticator, seed hoặc phương thức đã mất tin cậy, kể cả challenge chưa hoàn tất.
- **Vô hiệu phiên liên quan:** những cookie, token, thiết bị và phiên ứng dụng có khả năng duy trì quyền truy cập trái phép phải mất hiệu lực theo chính sách.

Với sự cố mất thiết bị đơn lẻ, có thể khoanh vùng một số yếu tố/phiên. Với dấu hiệu chiếm tài khoản, cần sẵn sàng **mở rộng phạm vi thu hồi**, kiểm tra credential lạ, OAuth grants và phiên trong hệ thống liên kết. Một quy trình còn phải **xử lý lỗi phân tán, retry, sao lưu, khôi phục thủ công và trạng thái thông báo** để không vô tình khôi phục lại quyền của kẻ tấn công.

**Thông điệp cốt lõi:** *Thành công của recovery phải được đo bằng quyền truy cập cũ đã bị cắt đúng phạm vi và chủ tài khoản đã có lại phương thức an toàn — không chỉ bằng việc nút “Khôi phục” đã chạy xong.*

### Tài liệu định hướng

- **NIST Digital Identity Guidelines (SP 800-63B):** authenticator lifecycle, recovery, session management và mức bảo đảm.
- **OWASP Multifactor Authentication Cheat Sheet:** recovery, thay đổi yếu tố và phòng tránh bypass MFA.
- **OWASP Authentication Cheat Sheet và Session Management Cheat Sheet:** tái xác thực, phiên, thu hồi và xử lý sự cố.
- **OAuth 2.0 Token Revocation (RFC 7009):** cơ chế thu hồi token tại authorization server.
- **OpenID Connect Back-Channel Logout / các cơ chế logout được hỗ trợ:** phối hợp đóng phiên trong liên kết định danh.
- **W3C WebAuthn và FIDO Alliance:** quản lý vòng đời credential, bảo vệ enrollment và xác minh authenticator.

Khi triển khai hệ thống cụ thể, cần đối chiếu **phiên bản tiêu chuẩn hiện hành, chính sách tổ chức, khả năng của IdP/RP và yêu cầu pháp lý liên quan**. Những sơ đồ, bảng chính sách và tình huống trên là nội dung đào tạo, không phải một quy trình máy móc áp dụng nguyên vẹn cho mọi dịch vụ.
