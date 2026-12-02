# Khởi tạo MFA và xác minh danh tính trước khi đăng ký

Một tài khoản chưa từng bật xác thực đa yếu tố (MFA) muốn đăng ký ứng dụng tạo mã hoặc passkey. Dịch vụ phải quyết định **ai được phép gắn bộ xác thực đầu tiên với tài khoản**. Nếu kẻ tấn công tạo hoặc chiếm phiên trước rồi đăng ký thiết bị của mình, MFA có thể vô tình **bảo vệ quyền truy cập của kẻ tấn công**, thay vì bảo vệ chủ tài khoản hợp pháp.

Vì thế, **khởi tạo MFA (*MFA bootstrap*) là thiết lập một quan hệ tin cậy**, không chỉ hiện mã QR hoặc nút “Thêm passkey”. Dịch vụ phải biết đang đăng ký cho **tài khoản nào**, dựa vào **bằng chứng nào để tin người yêu cầu**, bộ xác thực mới có thực sự nằm trong quyền kiểm soát của người được phép hay không và những đường phục hồi nào còn tồn tại.

Bài thuộc chương **Đăng ký và vòng đời yếu tố**, trong module xác thực đa yếu tố. Nội dung là nguyên lý bảo mật chung, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **xác minh danh tính (*identity proofing*)**, **xác thực tài khoản (*authentication*)** và **đăng ký/gắn bộ xác thực (*authenticator enrollment/binding*)**.
2. Giải thích vấn đề *bootstrap trust*: vì sao yếu tố đầu tiên không thể được bảo đảm chỉ bằng chính yếu tố đang chờ đăng ký.
3. Thiết kế điều kiện đăng ký MFA cho tài khoản phổ thông, nhân viên tổ chức và tài khoản đặc quyền theo **mức rủi ro**.
4. Mô tả luồng đăng ký an toàn cho **TOTP, passkey/WebAuthn, khóa bảo mật và phương thức qua kênh liên lạc**, không nhầm kiểm tra số/email với chứng minh danh tính con người.
5. Nhận diện những đường tấn công như **đăng ký trước bởi kẻ gian, chiếm phiên để thêm yếu tố, đánh cắp liên kết mời, đăng ký chéo tài khoản, thay yếu tố qua hỗ trợ viên**.
6. Xác định yêu cầu về **challenge, hạn dùng, trạng thái pending/active, xác thực lại, chống phát lại, quyền riêng tư và audit**.
7. Lập ma trận kiểm thử để chứng minh **MFA chỉ có hiệu lực sau khi xác minh đăng ký thành công** và không có đường bổ sung yếu tố yếu hơn chính sách.

## 2. Ba câu hỏi khác nhau trong một quy trình đăng ký

| Câu hỏi | Quá trình tương ứng | Bằng chứng thường gặp | Không tự chứng minh |
| --- | --- | --- | --- |
| **Đây là ai trong bối cảnh dịch vụ?** | Xác minh danh tính/đối tượng được cấp tài khoản | Hồ sơ đã thẩm tra, quan hệ nhân sự, quy trình danh tính phù hợp rủi ro | Người đó đang kiểm soát thiết bị đăng ký |
| **Người yêu cầu có quyền truy cập tài khoản hiện tại không?** | Xác thực tài khoản | Mật khẩu, authenticator hiện có, phiên đáng tin và điều kiện xác thực lại | Danh tính ngoài đời thực đã được chứng minh ở mức cao |
| **Bộ xác thực mới có được gắn đúng tài khoản và thực sự dùng được không?** | Enrollment/binding | Mã kiểm chứng TOTP, WebAuthn registration, bằng chứng kiểm soát authenticator | Người đăng ký chắc chắn là chủ hợp pháp nếu bước trước sai |

Một quy trình chỉ mạnh khi **cả ba câu hỏi cần thiết cho dịch vụ được giải quyết đúng mức**. Có thể xác minh rất chính xác một khóa bảo mật mới thuộc quyền kiểm soát người đang thao tác, nhưng vẫn **gắn nhầm khóa đó vào tài khoản của người khác** vì bước xác minh quyền đăng ký ban đầu bị bỏ qua.

### 2.1. Xác minh email không phải lúc nào cũng là chứng minh danh tính

Người nhập đúng mã gửi đến một địa chỉ email chủ yếu chứng minh **khả năng truy cập mã/hộp thư tại thời điểm đó**. Điều này hữu ích để xác minh địa chỉ liên lạc, nhưng **không tự khẳng định** người dùng là một cá nhân cụ thể ngoài đời thực, là nhân viên đã được tuyển dụng hay là chủ sở hữu hợp pháp của một tài khoản doanh nghiệp đã tồn tại.

Tương tự, mã SMS xác nhận quyền nhận tin qua một số điện thoại, **không tự chứng minh** danh tính dân sự hoặc sở hữu vĩnh viễn số đó. Những kết luận mạnh hơn cần bằng chứng bổ sung phù hợp với mục tiêu và mô hình rủi ro.

### 2.2. Không phải hệ thống nào cũng cần kiểm tra giấy tờ tùy thân

Một dịch vụ cho phép dùng bí danh, không xử lý dữ liệu nhạy cảm có thể chỉ cần xác minh quyền kiểm soát tài khoản mới tạo và thiết lập yếu tố đăng nhập phù hợp. Ngược lại, hệ thống tài chính, nhân sự hoặc tài khoản quản trị có thể cần **quy trình xác minh danh tính có mức bảo đảm cao hơn**.

**Quy tắc:** yêu cầu mức xác minh **tương xứng với loại tài khoản và thiệt hại có thể xảy ra**, không mặc định cứ bật MFA là phải thu thập ảnh giấy tờ; cũng không dùng email verification làm thay thế cho identity proofing khi chính sách đòi hỏi thẩm tra danh tính thực.

## 3. Vấn đề gốc: lấy niềm tin ban đầu từ đâu?

Ở lần đăng ký yếu tố đầu tiên, tài khoản **chưa có yếu tố đó để dùng xác thực người đăng ký**. Đây là vấn đề *bootstrap trust*.

~~~text
                 Chủ thể yêu cầu đăng ký
                             |
                             v
                   Tài khoản có sẵn?
                       /         \
                     Không        Có
                      |           |
                      v           v
              Xác lập tài khoản   Xác minh người yêu cầu
              và quyền sở hữu     đủ mạnh so với trạng thái
              theo chính sách     tài khoản hiện tại
                      \           /
                       \         /
                        v       v
                Cho phép tạo yêu cầu
                đăng ký authenticator
                             |
                             v
                 Chứng minh quyền kiểm soát
                 authenticator mới
                             |
                             v
                   Gắn đúng tài khoản
                      và kích hoạt
~~~

Với tài khoản mới, **nguồn tin ban đầu** có thể là quy trình tạo tài khoản và xác minh địa chỉ liên lạc. Với nhân viên, nguồn tin có thể là danh sách nhân sự đã xác nhận và quy trình bàn giao onboarding. Với tài khoản đặc quyền, nguồn tin có thể yêu cầu **phê duyệt độc lập, thiết bị do tổ chức quản lý hoặc xác minh trực tiếp**.

**Không được suy vòng tròn:** “MFA đã đăng ký nên người đăng ký là chủ thật”, khi chính bước đăng ký chưa có nguồn tin đáng tin nào để chứng minh quyền đó.

## 4. Đăng ký đầu tiên, thêm yếu tố, thay yếu tố và khôi phục khác nhau

| Tình huống | Điều đang xảy ra | Rủi ro đặc trưng | Kiểm soát nên cân nhắc |
| --- | --- | --- | --- |
| **Đăng ký MFA lần đầu** | Chưa có authenticator mạnh đã gắn để dùng làm bằng chứng | Kẻ gian chiếm thời điểm khởi tạo | Xác minh quyền đăng ký theo nguồn tin ban đầu và chính sách |
| **Thêm authenticator thứ hai** | Tài khoản đã có yếu tố mạnh | Kẻ chiếm phiên thêm thiết bị của mình | Yêu cầu xác thực lại/step-up bằng yếu tố hiện có |
| **Thay authenticator** | Người dùng chuyển máy hoặc thay khóa | Yếu tố cũ có thể còn hoạt động hoặc bị lộ | Kiểm tra chủ thể, quản lý song song và thu hồi đúng |
| **Mất tất cả authenticator** | Không thể dùng yếu tố cũ để chứng minh quyền | Kẻ gian giả yêu cầu recovery | Quy trình khôi phục danh tính độc lập, có audit và kiểm soát tương ứng |
| **Nhân viên mới** | Tài khoản được cấp trước ngày bắt đầu làm việc | Kẻ nhận nhầm lời mời hoặc tự nhận là nhân viên | Kết nối với nguồn hồ sơ nhân sự đã xác minh và bàn giao an toàn |
| **Tài khoản quản trị** | Có quyền gây tác động lớn | Một lỗi đăng ký dẫn đến chiếm đặc quyền | Phê duyệt nhiều lớp, authenticator mạnh, giám sát và giới hạn recovery |

**Điểm quan trọng:** việc đã đăng nhập vào tài khoản không tự cho phép thêm mọi yếu tố mới mà không có bước kiểm tra bổ sung. Một phiên có thể được cấp từ lâu, trên thiết bị không còn an toàn hoặc thông qua phương thức ban đầu yếu.

## 5. Mô hình đe dọa trước khi thiết kế enrollment

Hãy bắt đầu bằng mục tiêu của kẻ tấn công:

~~~text
Mục tiêu: gắn authenticator do kẻ gian kiểm soát
         với tài khoản của nạn nhân
|
+-- A. Chiếm nguồn tin ban đầu
|    +-- Tạo trước tài khoản bằng định danh người khác
|    +-- Chiếm hoặc chuyển tiếp lời mời kích hoạt
|    +-- Có quyền truy cập email/số điện thoại khôi phục
|
+-- B. Chiếm luồng đang đăng nhập
|    +-- Dùng mật khẩu đã lộ/phiên bị chiếm
|    +-- Lợi dụng session không yêu cầu xác thực lại
|    +-- Đăng ký nhầm vào tài khoản đang mở khác
|
+-- C. Chiếm bước xác minh authenticator mới
|    +-- Sao chép QR chứa seed TOTP
|    +-- Thay đổi binding tài khoản/credential
|    +-- Dùng lại yêu cầu registration đã hết hạn
|
+-- D. Đi vòng qua hỗ trợ/khôi phục
     +-- Yêu cầu gỡ MFA bằng thông tin dễ đoán
     +-- Đăng ký khóa mới qua email/đường yếu
     +-- Giả danh quản trị viên hoặc nhân viên hỗ trợ
~~~

Đánh giá phải trả lời **ở bước nào hệ thống không còn phân biệt người hợp pháp với kẻ gian**. Chỉ nâng độ mạnh thuật toán OTP hoặc chữ ký không giải quyết được việc **xác minh sai chủ thể đăng ký**.

### 5.1. Bốn ranh giới cần bảo vệ

1. **Nguồn danh tính/tài khoản:** hồ sơ gốc và quyền được cấp một tài khoản.
2. **Phiên được phép đăng ký:** người nào, dùng phương thức nào, xác thực gần đây hay không.
3. **Kênh đưa authenticator vào tài khoản:** challenge, seed, QR, thiết bị, browser/origin.
4. **Kho trạng thái tại verifier:** từ yêu cầu chưa hoàn thành đến credential hoạt động, cùng nhật ký và quyền sửa binding.

## 6. Xác minh danh tính theo mức rủi ro

**Identity proofing** là quá trình xác lập độ tin cậy rằng thông tin định danh được gắn với đúng một chủ thể. **Authentication** là kiểm tra chủ thể hiện tại có thể sử dụng authenticator đã được ràng buộc với tài khoản hay không. Hai quá trình liên quan nhưng khác mục tiêu.

| Loại tài khoản | Nguồn xác lập ban đầu có thể phù hợp | Không nên chỉ dựa vào |
| --- | --- | --- |
| **Tài khoản tự đăng ký ít rủi ro** | Quy trình tạo tài khoản, xác minh email/điểm nhận và xác nhận người dùng chủ động đăng ký MFA | Tuyên bố đã xác minh danh tính pháp lý chỉ từ email |
| **Khách hàng có tài sản/dữ liệu nhạy cảm** | Quy trình nhận biết khách hàng hoặc xác minh chủ tài khoản theo nghĩa vụ/chính sách áp dụng | Một địa chỉ email/số điện thoại có thể chuyển quyền dễ dàng |
| **Nhân viên nội bộ** | Hồ sơ nhân sự đã thẩm tra, mã nhân sự/tài khoản được cấp, bàn giao qua kênh chính thức | Tin nhắn “Tôi là nhân viên mới”, mã nhân sự công khai |
| **Nhà thầu/đối tác** | Người bảo trợ được ủy quyền, hồ sơ hợp đồng và quy trình cấp danh tính | Người tự khai tổ chức làm việc |
| **Quản trị viên đặc quyền** | Nguồn danh tính được xác minh, phê duyệt có trách nhiệm và quy trình cấp thiết bị/khóa | Một email mời có thể chuyển tiếp hoặc ticket không có kiểm chứng |

**Không có một tổ hợp giấy tờ, cuộc gọi hoặc gặp trực tiếp nào mặc nhiên đúng cho mọi tổ chức.** Phương pháp cụ thể phải tuân thủ yêu cầu pháp lý, bảo vệ dữ liệu cá nhân, khả năng tiếp cận và tiêu chuẩn bảo đảm mà tổ chức áp dụng.

### 6.1. Phân biệt IAL và AAL

Trong các khung hướng dẫn danh tính số như NIST Digital Identity Guidelines:

- **Identity Assurance Level (IAL)** liên quan đến độ tin cậy của quá trình xác minh danh tính.
- **Authentication Assurance Level (AAL)** liên quan đến độ tin cậy của cơ chế xác thực người đang truy cập.

Một tài khoản có thể dùng passkey bảo vệ rất tốt nhưng được tạo từ một bí danh chưa được thẩm tra pháp lý; điều đó **không biến IAL thành cao**. Ngược lại, hồ sơ danh tính được thẩm tra kỹ nhưng chỉ dùng mật khẩu yếu khi đăng nhập cũng **không tự tạo AAL cao**.

Khi cần tuyên bố tuân thủ, phải đối chiếu **đúng phiên bản tiêu chuẩn, loại authenticator và toàn bộ quy trình**; không tự cấp IAL/AAL bằng cách đếm giấy tờ hoặc số nút đăng nhập.

## 7. Luồng khởi tạo MFA từ tài khoản mới

Ví dụ quy trình tổng quát:

~~~text
1. Người dùng yêu cầu tạo hoặc kích hoạt tài khoản
                         |
                         v
2. Dịch vụ xác lập/kiểm tra danh tính hoặc quyền
   sử dụng tài khoản theo chính sách rủi ro
                         |
                         v
3. Người dùng xác thực tại phiên được phép đăng ký,
   dịch vụ kiểm tra account ID và trạng thái onboarding
                         |
                         v
4. Tạo yêu cầu enrollment duy nhất, ngắn hạn,
   ràng buộc tài khoản, loại authenticator và phiên
                         |
                         v
5. Bộ xác thực mới tạo/nhận bí mật hoặc khóa,
   trình bằng chứng chứng minh đã thiết lập thành công
                         |
                         v
6. Verifier kiểm tra bằng chứng, trạng thái chưa dùng,
   thời hạn, challenge và quyền đăng ký
                         |
                         v
7. Ghi binding đúng tài khoản, ACTIVE và audit
                         |
                         v
8. Cấp/đăng ký phương thức dự phòng an toàn,
   thông báo thay đổi và kiểm tra đăng nhập tiếp theo
~~~

**Trước bước 7, không nên coi MFA đã hoạt động.** Việc người dùng nhìn thấy mã QR hoặc cửa sổ “Đã thêm thiết bị” ở client không phải bằng chứng rằng verifier đã xác minh thành công và ghi binding đúng tài khoản.

### 7.1. Điều kiện tiên quyết tối thiểu

- Tài khoản **tồn tại và được phép kích hoạt**; không bị khóa hoặc tranh chấp quyền sở hữu.
- Phiên yêu cầu đăng ký có **căn cứ xác thực và mức tin cậy phù hợp** với ngữ cảnh tài khoản.
- Người dùng nhìn thấy **tài khoản, tổ chức và loại authenticator** đang được thêm.
- Các thông tin nhạy cảm được truyền qua kênh được bảo vệ, không có lỗ hổng chuyển tiếp hoặc gắn chéo tài khoản.
- Trạng thái đăng ký chưa hoàn tất **không được dùng để đăng nhập**.
- Có phương án xử lý thất bại, hết hạn và hủy yêu cầu mà không để tồn tại binding không rõ trạng thái.

## 8. Lời mời khởi tạo: không được biến link mời thành “chìa khóa vạn năng”

Tổ chức có thể gửi **liên kết hoặc mã mời** để nhân viên mới thiết lập phương thức xác thực. Lời mời chỉ là một **thành phần chuyển giao quyền khởi tạo**, không tự là chứng minh danh tính mức cao.

Một lời mời tốt nên:

1. Được phát hành **từ quy trình cấp tài khoản đã được phê duyệt**.
2. Gắn với **đúng account ID, tenant, mục đích và phạm vi enrollment**.
3. Có **giá trị khó đoán**, thời hạn ngắn phù hợp và trạng thái sử dụng một lần.
4. Được chuyển qua kênh phù hợp, có chính sách hạn chế chuyển tiếp và phát hiện sử dụng sai.
5. Khi được dùng, hệ thống **xác minh thêm** các thuộc tính theo mức rủi ro; không coi possession của link là toàn bộ bằng chứng.
6. Không để lộ token trong log, đường dẫn chia sẻ công khai, công cụ phân tích hoặc ticket hỗ trợ.
7. Có khả năng **thu hồi và phát hành lại** khi token bị gửi nhầm hoặc nghi bị lộ.

### 8.1. Ví dụ bản ghi kế hoạch — không phải API cụ thể

~~~yaml
# Chỉ là mô hình dữ liệu minh họa, không phải định dạng chuẩn của sản phẩm
enrollment_invitation:
  invitation_id: "invite-example-019"
  target_account_id: "<account-id-da-xac-minh>"
  tenant_id: "<to-chuc>"
  purpose: "initial_mfa_enrollment"
  requested_authenticator: "phishing_resistant"
  state: "pending"
  expires_at: "<server-time>"
  single_use: true
  required_proofing_policy: "<policy-reference>"
~~~

Không lưu **token bí mật thực** ở dạng dễ đọc trong hồ sơ hoặc ví dụ. Bản ghi server phải kiểm tra được trạng thái, hạn dùng, tài khoản đích và quyền của người gọi; không tin các trường do client có thể tự sửa.

### 8.2. Lời mời bị gửi nhầm phải làm gì?

Không chỉ gửi thêm email “hãy bỏ qua link cũ”. Cần **vô hiệu lời mời cũ ở hệ thống cấp phát**, kiểm tra nó đã được sử dụng để đăng ký authenticator nào chưa, điều tra binding bất thường và phát hành lời mời mới qua quy trình xác minh phù hợp.

## 9. Phiên đăng ký: xác thực gần đây và đúng quyền

**Enrollment là thao tác nhạy cảm** vì nó tạo quyền đăng nhập trong tương lai. Một phiên đăng nhập đang tồn tại không nhất thiết là bằng chứng đủ mạnh để thêm authenticator.

Các kiểm soát nên xem xét:

| Kiểm soát | Mục đích |
| --- | --- |
| **Recent authentication / step-up** | Người dùng vừa xác minh lại theo phương thức đủ mạnh, không chỉ dựa vào cookie lâu ngày |
| **Quyền thao tác** | Chỉ chính chủ tài khoản hoặc vai trò hỗ trợ được ủy quyền qua quy trình riêng được thêm yếu tố |
| **Binding account/tenant** | Không gắn credential tạo trong phiên A vào tài khoản B |
| **Bảo vệ CSRF và phiên** | Không để bên thứ ba kích hoạt thay đổi tài khoản ngoài ý muốn |
| **Hạn dùng và nonce/challenge** | Không dùng lại yêu cầu đăng ký cũ |
| **Trạng thái giao dịch nhất quán** | Không ghi active nếu chứng minh possession chưa đạt |
| **Phê duyệt tăng cường** | Tài khoản đặc quyền hoặc thay yếu tố cuối cùng có thể cần kiểm soát bổ sung |

Với tài khoản **chưa từng có MFA**, có thể chưa có yếu tố mạnh để step-up. Khi ấy quy trình phải dựa trên **nguồn tin ban đầu đã thiết kế cho bootstrap** (chẳng hạn quy trình onboarding được thẩm tra và một phiên tạm cấp có giới hạn), thay vì yêu cầu một yếu tố chưa đăng ký hoặc lặng lẽ bỏ mọi kiểm soát.

### 9.1. Tránh lạm dụng session đã bị chiếm

Nếu người dùng đăng nhập từ lâu và kẻ tấn công chiếm cookie phiên, giao diện “Thêm MFA” không có xác thực lại có thể tạo đường chiếm tài khoản lâu dài. Phòng vệ là:

- Yêu cầu xác thực lại theo policy khi thêm/xóa/thay authenticator.
- Đánh giá tín hiệu thiết bị, phiên và hoạt động bất thường trước khi cho binding.
- Thông báo thay đổi qua kênh đã đăng ký; cho phép báo cáo nhanh.
- Thu hồi phiên và credential mới nếu phát hiện enrollment trái phép.

**Xác thực lại** cũng phải có ngữ cảnh đáng tin; yêu cầu người dùng bấm chấp thuận một push lạ không phải giải pháp an toàn.

## 10. Máy trạng thái của enrollment: pending chưa phải active

Một thiết kế dễ kiểm tra nên mô tả vòng đời yêu cầu:

~~~text
NOT_STARTED
     |
     v
ELIGIBILITY_AND_IDENTITY_CHECK
     |
     v
PENDING_AUTHENTICATOR
     |             \
     |              +----> EXPIRED / CANCELLED
     v
PROOF_VERIFIED
     |
     v
BOUND_TO_ACCOUNT
     |
     v
ACTIVE ----> REVOKED / REPLACED
~~~

Khi tài khoản mới đang ở `PENDING_AUTHENTICATOR`:

- Không ghi nhận “MFA enabled” nếu chưa kiểm tra hoàn tất.
- Không cho credential chưa kích hoạt đăng nhập.
- Không cho người dùng tự đổi target account giữa chừng.
- Không giữ seed/challenge chưa sử dụng vô thời hạn.
- Khi có lỗi giao tiếp hoặc hủy giữa chừng, phải có **quy tắc dọn trạng thái** và cách bắt đầu lại an toàn.

### 10.1. Chống các yêu cầu đồng thời

Giả sử hai tab hoặc hai trình duyệt cùng đăng ký MFA cho một tài khoản. Hệ thống phải biết **yêu cầu nào**, **authenticator nào** và **bằng chứng nào** tương ứng; không lấy “mã đúng gần nhất” rồi gắn tùy tiện.

Thao tác chuyển từ pending sang active nên được kiểm tra **một lần và nhất quán**, chống trường hợp một phản hồi cũ được tái sử dụng để tạo hai credential hoặc cập nhật trạng thái không đồng bộ giữa nhiều nút.

## 11. Đăng ký TOTP: bảo vệ seed và chứng minh đã thiết lập

Với TOTP (*time-based one-time password*), server và authenticator phải có **bí mật gốc dùng chung**. Lúc đăng ký:

1. Verifier tạo **seed mới đủ ngẫu nhiên**, dành riêng cho authenticator/tài khoản theo thiết kế.
2. Seed được chuyển qua kênh được bảo vệ, thường dưới dạng QR/URI thiết lập trong một **phiên enrollment hợp lệ**.
3. Người dùng cấu hình ứng dụng TOTP trên thiết bị được phép.
4. Ứng dụng sinh mã từ seed và thời gian; người dùng nhập mã kiểm chứng.
5. Verifier xác minh mã phù hợp seed, cửa sổ thời gian, giới hạn thử và trạng thái yêu cầu.
6. **Chỉ sau khi kiểm chứng thành công**, verifier mới kích hoạt binding TOTP cho tài khoản và thông báo hoàn tất.

~~~text
Tài khoản A                     Authenticator
  |                                  |
  |--- QR/seed K_A trong phiên ------>|
  |                                  | Lưu K_A
  |<--------- Mã TOTP(K_A,t) ---------|
  |                                  |
  |-- Kiểm tra K_A + account A ------>|
  |                                  |
  |       PASS?  -> binding ACTIVE    |
~~~

**Việc quét QR chưa phải bằng chứng đăng ký thành công.** Cần có bước kiểm chứng mã và ghi binding ở phía verifier.

### 11.1. Các lỗi cần phòng ngừa

- **Seed/QR lọt vào ảnh chụp, log, telemetry hoặc ticket:** ai giữ bản sao seed có thể sinh mã tương lai.
- **Một seed tái dùng cho nhiều tài khoản** hoặc giữa những lần đăng ký không được phép: tăng ảnh hưởng khi lộ và dễ gắn nhầm.
- **Mã TOTP của tài khoản A dùng để kích hoạt B:** lỗi binding nghiêm trọng.
- **Không giới hạn thử mã:** mã ngắn có thể bị đoán hàng loạt.
- **Dùng lại cùng mã ngoài chính sách:** làm yếu bảo đảm một lần.
- **Không thu hồi seed pending bị lộ/hết hạn:** trạng thái khó kiểm soát.

Một mã TOTP hợp lệ chứng minh khả năng **tạo/nhận mã từ seed**, không chứng minh chỉ có một chiếc điện thoại duy nhất giữ seed. Vì vậy chính sách sao lưu/đồng bộ ứng dụng TOTP phải được xem xét riêng.

## 12. Đăng ký passkey/khóa FIDO2: chứng minh khóa được tạo và gắn đúng RP

Passkey/WebAuthn dùng **mật mã khóa công khai**. Authenticator tạo cặp khóa tương ứng với dịch vụ; bên xác minh thường lưu **public key** và credential ID, không cần nhận private key.

Luồng đăng ký ở mức nguyên lý:

~~~text
Người dùng đã đủ điều kiện enrollment
                 |
                 v
RP tạo challenge mới + RP ID + policy
                 |
                 v
Trình duyệt/ứng dụng gọi authenticator
                 |
                 v
Authenticator tạo credential phù hợp
và thực hiện UP/UV theo yêu cầu
                 |
                 v
Trả dữ liệu đăng ký (attestation object/
client data) cho RP
                 |
                 v
RP xác minh challenge, origin, RP ID,
credential, UP/UV, attestation nếu yêu cầu
                 |
                 v
Lưu public key + credential ID vào
đúng tài khoản; kích hoạt & audit
~~~

**Lưu ý:** đây là **sơ đồ học thuật**, không thay cho quy trình kiểm tra đầy đủ của WebAuthn. Việc triển khai thực tế nên dùng thư viện/protocol được kiểm chứng và chính sách phù hợp với loại authenticator.

### 12.1. UP, UV, sinh trắc và attestation

- **User Presence (UP):** có sự hiện diện hoặc tương tác theo cơ chế authenticator, không tự chứng minh người dùng đã nhập PIN hoặc kiểm tra sinh trắc.
- **User Verification (UV):** authenticator xác minh người dùng cục bộ (ví dụ PIN hoặc sinh trắc) và đưa thuộc tính tương ứng vào bằng chứng để RP kiểm tra theo chính sách.
- **Attestation:** trong tình huống phù hợp, có thể hỗ trợ xác minh loại/thuộc tính authenticator. Không tự chứng minh danh tính người đang đăng ký hoặc khóa chỉ có đúng một bản.

**Sinh trắc cục bộ không phải là việc dịch vụ bắt buộc thu thập ảnh khuôn mặt/vân tay thô.** Với passkey, RP thường xác minh dữ liệu giao thức và UV, còn dữ liệu sinh trắc được xử lý bởi cơ chế tại thiết bị theo thiết kế.

### 12.2. Passkey đồng bộ và passkey gắn thiết bị

Một passkey có thể được **đồng bộ** giữa nhiều thiết bị theo cơ chế nhà cung cấp; một credential khác có thể được bảo vệ **gắn với thiết bị**. Cả hai có thể tạo assertion WebAuthn hợp lệ, nhưng ranh giới khôi phục khác nhau:

| Đặc điểm | Device-bound credential | Syncable credential |
| --- | --- | --- |
| Khả năng có bản dùng trên thiết bị khác | Theo thiết kế thường bị giới hạn | Có thể có sau đồng bộ/khôi phục |
| Mất một thiết bị | Có thể cần credential dự phòng/đăng ký lại | Có thể còn bản sử dụng trên thiết bị khác |
| Rủi ro bổ sung | Thiết bị, bảo vệ khóa, thay thế vật lý | Tài khoản đồng bộ, quyền thêm máy, recovery |
| Điều không được mặc định | “Không thể bị xâm nhập” | “Không còn kháng phishing” hoặc “chắc chắn seed/khóa bị lộ” |

Khi dịch vụ yêu cầu **credential không đồng bộ hoặc thiết bị doanh nghiệp được quản lý**, phải có cơ chế kiểm tra và policy tương ứng. Không dùng tên “passkey” hoặc hình ảnh thiết bị để tự khẳng định đã đạt yêu cầu.

### 12.3. Ngăn credential bị gắn nhầm tài khoản

Enrollment cần ràng buộc server-side với:

- **Account ID/tenant** đã được xác lập quyền đăng ký.
- **Challenge** chỉ dành cho yêu cầu hiện tại và chưa dùng.
- **RP ID và origin** được cho phép.
- **Credential ID/public key** được kiểm tra hợp lệ; quản lý trường hợp ID trùng/theo chính sách.
- **Trạng thái đăng ký và mức xác thực** trước khi kích hoạt.

Không cho browser gửi `target_account_id` tùy ý rồi RP chấp nhận gắn khóa của phiên này vào tài khoản khác.

## 13. Đăng ký phương thức qua kênh liên lạc: SMS, thoại, email và push

**Chứng minh truy cập kênh nhận** không tự là chứng minh danh tính pháp lý hoặc quyền sở hữu độc lập một authenticator.

| Phương thức | Điều được xác minh trong bước thiết lập | Giới hạn cần hiểu |
| --- | --- | --- |
| **SMS OTP** | Có khả năng nhận mã tại số đã đăng ký ở thời điểm thử | SIM swap, chuyển số, chuyển tiếp tin, phishing |
| **Cuộc gọi thoại** | Có khả năng nhận mã qua cuộc gọi tới số đích | Chuyển tiếp cuộc gọi, hộp thư thoại, rủi ro mạng |
| **Email code/link** | Có khả năng truy cập hộp thư hoặc token gửi tới đó | Email có thể là cùng kênh khôi phục hoặc bị chiếm |
| **Ứng dụng push** | Tùy thiết kế, kiểm tra app/credential trên thiết bị được đăng ký và phản hồi xác nhận | Giao push thành công hoặc bấm nút đơn thuần không tự đủ làm bằng chứng mạnh |

### 13.1. SMS/email thường hữu ích nhưng phải gọi đúng vai trò

Email verification rất có ích để xác nhận **địa chỉ liên lạc**. Nhưng nếu email đồng thời cho phép reset mật khẩu và thay MFA, việc dùng cùng email làm “yếu tố thứ hai độc lập” có thể tạo **điểm phụ thuộc chung**.

SMS có thể có vai trò ở một số nhóm người dùng nhưng bị giới hạn bởi hạ tầng điện thoại, quyền chuyển số và khả năng chuyển tiếp mã. Với tài khoản nhạy cảm, nên cân nhắc **authenticator mật mã kháng phishing** thay cho việc mặc định SMS/email đủ mức bảo đảm.

### 13.2. Đăng ký ứng dụng push phải chứng minh quyền kiểm soát

Một push token là dữ liệu phục vụ **chuyển thông báo**, không tự chứng minh ai sở hữu thiết bị. Quy trình cần:

1. Liên kết **ứng dụng/thiết bị hoặc credential** với tài khoản qua một phiên enrollment hợp lệ.
2. Có challenge/yêu cầu xác nhận và phản hồi được bảo vệ, ràng buộc đúng tài khoản.
3. Bảo vệ việc cấp lại token, thay thiết bị và kích hoạt app mới.
4. Không coi “notification delivered” hoặc “user đã mở banner” là hoàn thành đăng ký MFA.

## 14. Giao diện enrollment: người dùng phải biết mình đang đăng ký gì

Một màn hình tốt cần thể hiện rõ:

> **Thêm phương thức đăng nhập cho tài khoản**  
> Tài khoản: **n***@example.invalid**  
> Tổ chức: **Khối vận hành**  
> Phương thức: **Khóa bảo mật hoặc passkey**  
> Bạn đang cho phép phương thức này đăng nhập vào tài khoản trên trong tương lai. Chỉ tiếp tục nếu chính bạn vừa khởi tạo thao tác.

Những yêu cầu UX nên có:

- Phân biệt **đăng ký MFA lần đầu**, **thêm phương thức dự phòng** và **thay thế phương thức bị mất**.
- Hiển thị đúng **tài khoản/tenant**, không chỉ “Đăng ký bảo mật”.
- Giải thích MFA mới cho phép điều gì; không trình bày việc thêm authenticator như thao tác thông thường ít rủi ro.
- Chỉ xác nhận thành công **sau khi backend đã kiểm tra và kích hoạt**.
- Có nút **Hủy/Báo cáo thao tác không phải của tôi** và kênh hỗ trợ rõ ràng.
- Bảo vệ mã QR, recovery code và dữ liệu nhạy cảm khỏi màn hình khóa, ảnh/log hoặc chia sẻ không cần thiết.
- Hỗ trợ khả năng tiếp cận, không bắt buộc một phương thức sinh trắc hay thiết bị đặc thù nếu chính sách cung cấp lựa chọn phù hợp.

Một tên thiết bị tự khai như “Điện thoại của tôi” **không phải bằng chứng** rằng thiết bị thật sự thuộc quyền kiểm soát của chủ tài khoản.

## 15. Bắt đầu với yếu tố dự phòng và recovery ngay khi enrollment

Một trải nghiệm “Đăng ký MFA thành công” mà không chuẩn bị mất thiết bị có thể đẩy người dùng vào **đường khôi phục yếu** sau này.

### 15.1. Phương án dự phòng

Tùy loại tài khoản, nên cân nhắc:

- Đăng ký **authenticator thứ hai độc lập**, có mức bảo vệ phù hợp.
- Phát hành **mã khôi phục một lần** đủ ngẫu nhiên, yêu cầu người dùng cất giữ an toàn.
- Cung cấp quy trình recovery có xác minh người yêu cầu, audit và thông báo.
- Hướng dẫn thu hồi hoặc thay thế authenticator khi mất máy, đổi số hoặc nghi secret bị lộ.

**Không mặc định** một passkey đồng bộ trên ba máy là ba credential độc lập. Nó có thể là **một credential được sao chép/đồng bộ**, cùng phụ thuộc vào một hệ sinh thái quản lý khóa.

### 15.2. Recovery là một lần enrollment có rủi ro cao

Khi mất yếu tố cũ, không thể yêu cầu người dùng luôn chứng minh quyền bằng chính yếu tố đã mất. Thay vào đó, cần **đường khôi phục được thiết kế trước**, xác minh danh tính/quyền sở hữu phù hợp mức rủi ro và kiểm soát việc đăng ký credential mới.

Không được cho một người gọi điện tới helpdesk, đọc vài thông tin dễ tìm rồi **xóa toàn bộ MFA** đối với tài khoản đặc quyền. Nếu dùng hỗ trợ viên, nên có phân tách quyền, phê duyệt độc lập khi cần, ghi audit và cơ chế cảnh báo tới chủ tài khoản.

### 15.3. Mã khôi phục không phải “MFA thứ hai mặc định”

Recovery code thường là **bí mật dùng một lần** dành cho trường hợp khẩn cấp. Nó cần được bảo vệ, giới hạn sử dụng và thu hồi sau khi dùng. **Không mặc định** một mã giấy hoặc file lưu chung mật khẩu là yếu tố sở hữu độc lập. Đánh giá recovery code theo **vai trò phục hồi và chính sách chấp nhận rủi ro**.

## 16. Ví dụ ba chính sách bootstrap theo bối cảnh

### 16.1. Tài khoản cá nhân rủi ro thấp

Một người dùng tự tạo tài khoản bằng email, xác nhận quyền truy cập hộp thư, đăng nhập vào một phiên vừa tạo rồi đăng ký passkey hoặc TOTP.

**Có thể phù hợp** khi dịch vụ chấp nhận tài khoản bí danh và rủi ro thấp. Hệ thống cần:

- Không gọi thao tác xác minh email là **thẩm tra danh tính pháp lý**.
- Bảo đảm phiên yêu cầu enrollment xuất phát từ quy trình tạo tài khoản hợp lệ.
- Kiểm tra bằng chứng possession/credential mới trước khi kích hoạt.
- Có recovery phù hợp và thông báo đăng ký thành công.

### 16.2. Nhân viên mới tại tổ chức

Tổ chức đã có hồ sơ nhân sự được duyệt. IT/IdP tạo tài khoản nhân viên, bàn giao lời mời qua quy trình onboarding được kiểm soát và yêu cầu đăng ký authenticator trước khi truy cập hệ thống nhạy cảm.

**Điểm cần chứng minh:**

1. Tài khoản được tạo từ **nguồn nhân sự hợp lệ**, gắn đúng cá nhân.
2. Lời mời không thể bị chuyển tiếp để một người bất kỳ chiếm quyền đăng ký.
3. Người thực hiện enrollment **đã qua bước xác minh onboarding** theo chính sách.
4. Credential được gắn vào **đúng identity/tenant**, không nhầm tài khoản cá nhân hoặc tổ chức khác.
5. Tài khoản chỉ được mở quyền tương ứng sau khi MFA đăng ký và kiểm thử thành công.

### 16.3. Tài khoản quản trị đặc quyền

Quản trị viên có quyền thay đổi hệ thống quan trọng. Quy trình có thể yêu cầu:

- Xác minh quyền/đối tượng được cấp tài khoản bởi nguồn quản trị danh tính đáng tin.
- Phê duyệt độc lập hoặc giám sát trong buổi cấp khóa.
- Authenticator mật mã kháng phishing, bảo vệ khóa và UV/phương thức kích hoạt tương xứng.
- Khóa dự phòng được quản lý và phương án break-glass có kiểm toán.
- Không cho dùng email/SMS recovery yếu để tự động xóa các yếu tố bắt buộc.

**Không cần áp dụng quy trình quá nặng của tài khoản đặc quyền cho mọi tài khoản thông thường**; cần thống nhất mức bảo đảm theo chính sách và tác động rủi ro.

## 17. Liên kết với IdP, SSO và hệ thống danh tính bên ngoài

Ở tổ chức có Single Sign-On (SSO), dịch vụ ứng dụng có thể tin vào hệ thống **Identity Provider (IdP)** để đăng nhập và quản lý MFA. Tuy nhiên, **IdP cũng phải có quy trình enrollment đáng tin**.

Những câu hỏi cần trả lời:

- **Ai là nơi lưu danh tính gốc?** HR, hệ thống quản lý khách hàng hoặc IdP?
- Ứng dụng có nhận được **thông tin về mức xác thực** và kiểm tra theo yêu cầu, hay chỉ biết “SSO thành công”?
- Khi IdP thêm hoặc xóa authenticator, các ứng dụng phụ thuộc có cần **thu hồi session** hay yêu cầu step-up lại không?
- Một người dùng có nhiều **tenant/organization** thì enrollment có bị gắn nhầm nơi không?
- Quy trình **joiner–mover–leaver** (vào, chuyển vai trò, rời tổ chức) có cập nhật binding và quyền không?
- Nếu mất quyền truy cập IdP hoặc tài khoản gốc, cơ chế recovery của IdP có là **đường đi vòng của toàn bộ hệ thống** không?

**Federation không tự tạo ra danh tính mạnh hoặc MFA mạnh.** Độ tin cậy phụ thuộc cách IdP xác minh và đăng ký authenticator, các thuộc tính/assertion mà RP kiểm tra và chính sách xử lý phiên sau đăng nhập.

## 18. Thu hồi, thay thế và thông báo sau đăng ký

Sau lần bootstrap, MFA bước vào vòng đời liên tục:

~~~text
REGISTERED -> ACTIVE -> USED -> ROTATED/REPLACED -> REVOKED
                 |                       |
                 |                       v
                 |             New authenticator enrollment
                 |
                 v
             LOST/COMPROMISED
                 |
                 v
          Recovery + revoke old
~~~

Những điều phải quản lý:

1. **Thêm yếu tố:** kiểm tra quyền từ phiên đã xác thực đủ mạnh.
2. **Đổi máy:** xác định seed/credential cũ có thể còn trên thiết bị khác không.
3. **Mất thiết bị:** thu hồi đúng credential tại dịch vụ và xem xét phiên đã cấp.
4. **Thay số/email:** kiểm tra lại vì đây là thay đổi của kênh liên lạc/khôi phục.
5. **Xóa yếu tố cuối cùng:** tránh vô tình làm mất khả năng truy cập hoặc hạ bảo mật dưới chính sách.
6. **Chủ tài khoản rời tổ chức:** khóa quyền truy cập và xử lý authenticator/session liên quan.

**Thu hồi một credential không tự thu hồi session đã cấp trước đó.** Với passkey đồng bộ, xóa khỏi một thiết bị cũng không đồng nghĩa dịch vụ đã từ chối credential trên mọi bản sử dụng. Runbook cần nêu rõ phạm vi từng thao tác.

## 19. Kiểm toán và quyền riêng tư

Một sự kiện enrollment được kiểm toán tốt phải giúp người điều tra xác định **ai yêu cầu, tài khoản nào, dựa vào bằng chứng gì, credential nào đã được kích hoạt và ai phê duyệt** mà không làm lộ bí mật.

| Trường nên ghi | Mục đích | Lưu ý |
| --- | --- | --- |
| Tài khoản/tenant và nguồn danh tính | Xác định đích binding | Giới hạn quyền xem dữ liệu định danh |
| Loại thao tác | Initial/add/replace/recovery | Tránh đánh đồng đổi yếu tố với lần đầu |
| Thời gian, request ID, trạng thái | Tái dựng chuỗi xử lý và phát hiện replay | Không lưu token/challenge ở dạng có thể lạm dụng |
| Phương thức xác minh trước enrollment | Chứng minh đã đạt điều kiện đăng ký | Không ghi mật khẩu, OTP hoặc dữ liệu sinh trắc thô |
| Authenticator/credential tham chiếu | Theo dõi binding và thu hồi | Không lưu private key hay seed ở log |
| Thiết bị/ngữ cảnh rủi ro khi phù hợp | Điều tra hành vi bất thường | Phân biệt dữ liệu được kiểm tra với tự khai |
| Người phê duyệt hoặc quy trình recovery | Truy trách nhiệm | Phân quyền và thời hạn lưu hợp lý |
| Kết quả kích hoạt/thông báo | Xác nhận trạng thái cuối | Thông báo không đồng nghĩa đã có chứng cứ người dùng xem |

Không thu thập giấy tờ, ảnh mặt hoặc dữ liệu sinh trắc nếu không thực sự cần cho yêu cầu identity proofing. Nếu cần thẩm tra danh tính, việc xử lý dữ liệu phải có **mục đích rõ ràng, bảo vệ, phân quyền và thời hạn lưu theo chính sách/pháp luật áp dụng**.

## 20. Ma trận kiểm thử enrollment trong môi trường được phép

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **T1** | Người dùng đủ điều kiện đăng ký MFA lần đầu | Tạo yêu cầu đúng account/tenant; kích hoạt chỉ sau chứng minh authenticator |
| **T2** | TOTP QR đã hiển thị nhưng chưa nhập mã kiểm chứng | MFA vẫn pending, chưa được coi là active |
| **T3** | Mã TOTP sai hoặc quá số lần thử | Không kích hoạt; áp dụng giới hạn thử và ghi sự kiện |
| **T4** | Challenge WebAuthn sai, cũ hoặc hết hạn | Không tạo binding |
| **T5** | WebAuthn registration từ origin/RP không hợp lệ | Verifier từ chối |
| **T6** | Policy yêu cầu UV nhưng authenticator không đáp ứng | Không kích hoạt credential theo policy |
| **T7** | Yêu cầu đăng ký phát cho A nhưng cố gắn vào B | Bị từ chối, không đổi binding A/B |
| **T8** | Một lời mời được sử dụng lại sau khi hoàn tất | Từ chối lần dùng lại |
| **T9** | Lời mời bị thu hồi hoặc quá hạn | Không cho đăng ký, ghi nhận từ chối |
| **T10** | Hai tab tạo enrollment song song | Không trộn seed, challenge hoặc credential giữa hai request |
| **T11** | Thêm yếu tố từ session cũ không đạt recent-auth/step-up | Bị yêu cầu xác minh lại hoặc từ chối |
| **T12** | Người dùng hủy giữa quy trình | Không còn credential active không rõ nguồn |
| **T13** | Thêm khóa mới vào tài khoản đặc quyền thiếu phê duyệt | Không kích hoạt cho tới khi đủ policy |
| **T14** | Email/SMS được xác minh nhưng danh tính pháp lý chưa đạt yêu cầu | Không gắn nhãn identity-proofed cao hoặc cấp quyền cần IAL cao |
| **T15** | Recovery không có yếu tố cũ | Chỉ đi qua chính sách recovery độc lập, có audit và thông báo |
| **T16** | Thu hồi yếu tố vừa được đăng ký sai | Credential cũ bị từ chối; kiểm tra session và quyền |
| **T17** | Thiết bị push nhận được thông báo nhưng chưa có bằng chứng phê duyệt | Enrollment vẫn chưa hoàn tất |
| **T18** | Nhiều tenant cùng định danh email | Không đăng ký nhầm sang tenant khác |

Thử nghiệm chỉ trên **tài khoản, thiết bị và môi trường lab được cấp quyền**, không thử đăng ký vào tài khoản người khác. Trong kiểm tra kết quả, cần xem **dữ liệu trạng thái phía verifier** và khả năng sử dụng credential, không chỉ màn hình UI thông báo thành công.

### 20.1. Các bất biến cần giữ

- **Không có quyền đăng ký được xác minh** → không được tạo binding active.
- **Không có bằng chứng authenticator mới hợp lệ** → enrollment còn pending hoặc thất bại.
- **Bằng chứng cho tài khoản A** → không thể kích hoạt cho tài khoản B.
- **Challenge/token hết hạn hoặc đã dùng** → không thể kích hoạt lại.
- **Xóa MFA hoặc đăng ký mới qua recovery** → phải qua chính sách tương ứng, không bị đánh tráo thành luồng dễ hơn.
- **Thêm yếu tố thành công** → có audit và thông báo, không xuất bí mật.
- **Thu hồi credential** → không tự giả định mọi session/token hiện tại đã kết thúc.

## 21. Ba tình huống thực tế và cách xử lý

### Tình huống A — Đăng ký trước khi chủ tài khoản thực hiện onboarding

Một email của nhân viên mới đã được biết trước. Kẻ gian dùng email đó để tạo một tài khoản cùng định danh trên hệ thống chưa kiểm tra hồ sơ gốc, rồi gắn TOTP của mình. Khi nhân viên thật bắt đầu làm việc, dịch vụ nhìn thấy “MFA đã bật”.

**Nguyên nhân:** hệ thống đánh đồng **email tự khai/kiểm soát tạm thời** với **quan hệ tài khoản nhân sự đã được phê duyệt**. Cơ chế MFA hoạt động đúng về mặt tạo mã, nhưng **binding được đặt vào sai chủ thể**.

**Khắc phục:** kiểm tra nguồn cấp danh tính gốc, chặn cấp quyền trước khi xác minh onboarding, điều tra credential đã thêm, thu hồi binding sai, phát hành lại yêu cầu đăng ký từ nguồn đáng tin và audit sự kiện.

### Tình huống B — Session bị chiếm rồi thêm passkey

Người dùng đã bật MFA từ lâu nhưng dịch vụ cho thêm passkey chỉ bằng cookie phiên. Một phiên đang hoạt động bị chiếm và kẻ gian đăng ký credential mới.

**Nguyên nhân:** xem **một phiên đã từng đăng nhập thành công** là đủ bằng chứng cho thao tác có ảnh hưởng lâu dài.

**Khắc phục:** yêu cầu recent-auth/step-up tương xứng trước khi thêm credential, kiểm tra ngữ cảnh rủi ro, thông báo thay đổi và có cơ chế thu hồi credential mới nếu không được chủ tài khoản xác nhận.

### Tình huống C — Mất thiết bị và helpdesk bỏ MFA quá dễ

Một quản trị viên báo mất khóa. Nhân viên hỗ trợ chỉ hỏi ngày sinh và tên phòng ban rồi xóa mọi yếu tố, sau đó gửi link đăng ký khóa mới qua email.

**Nguyên nhân:** recovery được thiết kế yếu hơn nhiều so với đăng nhập bằng khóa mạnh. Kẻ tấn công có thể **đi vòng qua MFA** thay vì phá khóa.

**Khắc phục:** quy trình recovery có xác minh quyền sở hữu đủ mạnh, phê duyệt đúng vai trò, audit, thông báo, thu hồi phiên và cấp credential mới từ kênh được bảo vệ.

## 22. Checklist triển khai và vận hành

### Trước enrollment

- [ ] Xác định rõ loại tài khoản, nguồn danh tính và chính sách mức bảo đảm.
- [ ] Phân biệt xác minh email/số điện thoại với thẩm tra danh tính người.
- [ ] Biết đây là **initial enrollment, thêm yếu tố, thay yếu tố hay recovery**.
- [ ] Kiểm tra người yêu cầu có quyền đăng ký cho **đúng tài khoản/tenant**.
- [ ] Có recent-auth/step-up hoặc cơ chế bootstrap thay thế đã được duyệt.
- [ ] Thông báo rõ tác động của việc thêm authenticator.

### Trong enrollment

- [ ] Yêu cầu/challenge có thời hạn, khó đoán và chống dùng lại.
- [ ] Seed/QR, public key/credential, token không bị gắn nhầm tài khoản.
- [ ] TOTP chỉ active sau khi chứng minh mã được tính từ seed.
- [ ] WebAuthn kiểm tra challenge, origin, RP ID, UP/UV và policy phù hợp.
- [ ] Push/SMS/email được phân loại đúng về loại bằng chứng và hạn chế.
- [ ] Không lộ seed, private key, OTP hoặc mã recovery trong log/ticket.
- [ ] Trạng thái pending không cho quyền đăng nhập và có cơ chế dọn khi lỗi.

### Sau enrollment

- [ ] Credential active được kiểm tra bằng một lượt sử dụng hợp lệ.
- [ ] Người dùng nhận thông báo đăng ký hoặc thay đổi yếu tố.
- [ ] Có phương thức dự phòng/recovery an toàn tương ứng rủi ro.
- [ ] Có audit để truy vết loại thao tác, tài khoản, credential và chính sách.
- [ ] Có khả năng thu hồi credential và xử lý session khi nghi đăng ký trái phép.
- [ ] Quy trình thay thiết bị không âm thầm hạ mức bảo đảm đã yêu cầu.

## 23. Bài tập vận dụng

**Bài 1 — Chọn nguồn tin ban đầu.** Một diễn đàn không yêu cầu danh tính pháp lý, một hệ thống hồ sơ nhân sự và một bảng điều khiển quản trị đều cần MFA. Viết chính sách xác minh trước đăng ký phù hợp cho từng loại, tránh áp dụng một quy trình giống nhau.

**Bài 2 — Sơ đồ bootstrap.** Vẽ state machine của enrollment TOTP gồm kiểm tra quyền, cấp seed, pending, xác minh mã, active, expired và revoked. Đặt rõ thời điểm hệ thống mới được hiển thị “MFA enabled”.

**Bài 3 — Phân biệt bằng chứng.** So sánh email verification, một SMS OTP và WebAuthn registration: mỗi phương thức chứng minh gì, không chứng minh gì, và cần những điều kiện nào trước khi binding vào tài khoản?

**Bài 4 — Enrollment từ session cũ.** Một người dùng đã đăng nhập trên máy công cộng từ một tuần trước; phiên chưa hết hạn. Hệ thống cho phép thêm khóa FIDO không cần xác thực lại. Hãy liệt kê nguy cơ và đề xuất kiểm soát.

**Bài 5 — Kế hoạch kiểm thử.** Chọn sáu ca từ mục 20, viết test ID, điều kiện đầu, thao tác trong lab, trạng thái backend kỳ vọng và bằng chứng audit cần lưu.

**Bài 6 — Recovery an toàn.** Một nhân viên mất tất cả các authenticator. Thiết kế quy trình xác minh lại, phê duyệt, thu hồi credential cũ, thu hồi phiên, cấp mới và thông báo sau phục hồi.

## 24. Câu hỏi tự kiểm tra

**Hỏi:** Xác minh email thành công có nghĩa đã chứng minh danh tính pháp lý của người đăng ký chưa?

**Đáp:** Chưa. Nó chủ yếu chứng minh khả năng truy cập email/mã gửi tới email. Xác minh danh tính ngoài đời cần quy trình phù hợp mục tiêu, rủi ro và tiêu chuẩn áp dụng.

**Hỏi:** Vì sao không thể dùng chính TOTP chưa đăng ký để xác minh người có quyền đăng ký TOTP đó?

**Đáp:** Vì chưa có binding tin cậy giữa seed, tài khoản và chủ thể. Phải có **nguồn tin ban đầu** khác để cho phép enrollment, rồi mới kiểm tra việc authenticator mới được thiết lập đúng.

**Hỏi:** Quét QR TOTP thành công có đồng nghĩa MFA đã active không?

**Đáp:** Không. Verifier cần kiểm tra mã hoặc bằng chứng thiết lập phù hợp và hoàn tất binding; trước đó enrollment nên còn pending.

**Hỏi:** Có phải mọi tài khoản đều cần trình giấy tờ tùy thân trước khi bật MFA?

**Đáp:** Không. Mức xác minh danh tính phụ thuộc yêu cầu dịch vụ. Tài khoản bí danh ít rủi ro có thể không cần thẩm tra pháp lý, còn tài khoản có quyền/tài sản nhạy cảm có thể cần nguồn xác minh mạnh hơn.

**Hỏi:** Tài khoản đã đăng nhập bằng MFA rồi thì thêm passkey không cần kiểm tra lại đúng không?

**Đáp:** Không mặc nhiên. Session có thể cũ hoặc bị chiếm; thêm authenticator là thao tác nhạy cảm, cần recent-auth/step-up hoặc kiểm soát tương đương theo chính sách.

**Hỏi:** Khi đăng ký WebAuthn, verifier phải nhận private key không?

**Đáp:** Không. Authenticator giữ private key; verifier lưu public key/credential ID và kiểm tra dữ liệu đăng ký theo giao thức, cùng quyền người được phép gắn credential.

**Hỏi:** Vì sao recovery yếu có thể làm vô hiệu MFA mạnh?

**Đáp:** Nếu người giả danh có thể xóa MFA và thêm authenticator qua một đường hỗ trợ yếu, họ không cần vượt qua yếu tố đăng nhập gốc. Recovery phải được kiểm soát như một lần cấp quyền nhạy cảm.

**Hỏi:** Tại sao cần kiểm tra đúng tenant khi cùng email tồn tại ở nhiều tổ chức?

**Đáp:** Vì credential phải được liên kết với đúng tài khoản/phạm vi. Cùng địa chỉ email không cho phép tự gắn authenticator giữa những tenant hoặc identity khác nhau.

**Hỏi:** Hệ thống chỉ cần lưu “MFA enabled” mà không cần lưu bằng chứng enrollment có đủ không?

**Đáp:** Không đủ cho kiểm toán và ứng cứu. Cần lưu tham chiếu an toàn về credential, loại thao tác, thời gian, quyền xác minh, kết quả và trạng thái; không lưu seed, private key hoặc OTP đang còn hiệu lực trong log.

## 25. Tổng kết

**Khởi tạo MFA** không phải thao tác kỹ thuật đơn lẻ mà là một chuỗi **thiết lập niềm tin**:

1. **Xác lập đúng chủ thể/tài khoản:** nguồn danh tính và mức thẩm tra tương xứng rủi ro.
2. **Cho phép đăng ký đúng người:** phiên, quyền và bằng chứng bootstrap hoặc xác thực lại phù hợp.
3. **Chứng minh authenticator mới:** TOTP cần kiểm chứng seed qua mã; WebAuthn cần xác minh dữ liệu đăng ký, challenge, RP/origin và policy.
4. **Gắn đúng tài khoản:** chống gắn chéo tenant, lặp challenge, request hết hạn và trạng thái pending không rõ.
5. **Kích hoạt có kiểm toán:** chỉ công bố MFA hoạt động khi verifier đã hoàn tất binding, có thông báo và phương thức dự phòng.
6. **Bảo vệ toàn vòng đời:** thêm, thay, mất, thu hồi và khôi phục phải duy trì mức bảo đảm phù hợp.

**Ghi nhớ:** **MFA bảo vệ tài khoản chỉ khi authenticator được đăng ký cho đúng người có quyền.** Xác minh quyền truy cập email không tự là xác minh danh tính pháp lý; quét QR không tự hoàn tất enrollment; một phiên đăng nhập cũ không tự có quyền thêm yếu tố mới. Cần đặt **kiểm tra danh tính/quyền đăng ký trước binding**, xác minh authenticator mới trước khi kích hoạt và bảo vệ đường khôi phục để không biến MFA thành lớp bảo vệ của kẻ đã chiếm tài khoản.
