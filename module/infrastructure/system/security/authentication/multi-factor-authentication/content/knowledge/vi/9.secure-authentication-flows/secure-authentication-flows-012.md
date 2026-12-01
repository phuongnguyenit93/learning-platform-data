# Giới hạn thử theo tài khoản, phương tiện và nguồn yêu cầu

Một hệ thống xác thực đa yếu tố (MFA) yêu cầu mật khẩu rồi mã OTP sáu chữ số. Dịch vụ giới hạn năm lần nhập OTP cho mỗi lần gửi mã, nhưng người dùng có thể bấm **“Gửi lại”** để có năm lượt thử mới. Kẻ tấn công cũng có thể đổi địa chỉ IP sau mỗi vài lần thử. Nhìn trên giao diện, hệ thống “có giới hạn thử”; trên thực tế, giới hạn đó có thể bị vượt qua bằng cách **đổi yêu cầu, đổi phương tiện hoặc đổi nguồn gửi**.

Thiết kế an toàn cần kiểm soát số lần thử trên **nhiều chiều đồng thời**: **tài khoản đích**, **phương tiện/bộ xác thực**, **yêu cầu hoặc phiên xác thực**, và **nguồn truy cập**. Các giới hạn phải phối hợp để chặn đoán mật khẩu, đoán OTP, nhồi thông tin đăng nhập, làm phiền bằng push, lạm dụng gửi SMS/email và tấn công phân tán mà không vô tình khóa hàng loạt người dùng hợp lệ.

Bài thuộc chương **Thiết kế luồng xác thực an toàn** trong module xác thực đa yếu tố. Các nguyên tắc áp dụng cho bảo mật nói chung, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giới hạn tốc độ yêu cầu** (*rate limiting*), **giảm tốc/thử lại có kiểm soát** (*throttling/backoff*), **khóa tạm thời** và **khóa tài khoản**.
2. Giải thích tại sao chỉ đếm theo **IP**, chỉ đếm theo **tài khoản** hoặc chỉ đếm theo **mã OTP mới cấp** đều không đủ.
3. Xác định các loại sự kiện cần kiểm soát: đăng nhập mật khẩu, xác minh OTP, phát hành mã, push approval, sử dụng mã dự phòng, recovery và đăng ký authenticator.
4. Thiết kế **ngân sách thử nhiều tầng** phù hợp từng phương thức, bao gồm chặn đường “đổi kênh để được thử lại”.
5. Hiểu xác suất đoán mã ngắn và mối quan hệ giữa **độ dài mã, số mã đang có hiệu lực, cửa sổ chấp nhận và số lượt thử**.
6. Tổ chức bộ đếm, trạng thái yêu cầu, xử lý đồng thời và môi trường nhiều máy chủ sao cho giới hạn không bị vượt khi có nhiều request cùng lúc.
7. Giảm nguy cơ **account enumeration**, **denial-of-service (DoS)**, khóa nhầm người dùng và ảnh hưởng tới người dùng dùng chung mạng.
8. Thiết kế giám sát, xử lý sự cố và bộ kiểm thử để chứng minh giới hạn hoạt động theo đúng đối tượng và trạng thái.

## 2. Mô hình đe dọa: kẻ tấn công đang tiêu thụ “lượt thử” nào?

Trước khi đặt một con số, phải xác định **lượt thử là hành động gì** và **thành công của kẻ tấn công có nghĩa là gì**.

| Kiểu lạm dụng | Hành vi quan sát | Nếu thiếu giới hạn |
| --- | --- | --- |
| **Password guessing** | Thử nhiều mật khẩu với một tài khoản | Đoán được mật khẩu yếu |
| **Credential stuffing** | Thử nhiều cặp tài khoản–mật khẩu đã bị lộ | Chiếm hàng loạt tài khoản dùng lại mật khẩu |
| **Password spraying** | Thử một vài mật khẩu phổ biến trên nhiều tài khoản | Né giới hạn tính riêng theo tài khoản |
| **OTP guessing** | Nhập nhiều mã cho một yêu cầu hoặc tài khoản | Tăng khả năng đoán mã ngắn |
| **Request/OTP rotation** | Tạo yêu cầu OTP mới để được thêm lượt thử | Vượt ngân sách thử nếu bộ đếm chỉ gắn request |
| **MFA bombing/push fatigue** | Gửi liên tục yêu cầu phê duyệt | Người dùng chấp thuận nhầm hoặc bị làm phiền |
| **SMS/email pumping** | Yêu cầu gửi rất nhiều mã | Gây tốn phí, spam hoặc ảnh hưởng uy tín gửi |
| **Recovery guessing** | Thử mã dự phòng, yêu cầu reset hoặc thay điểm nhận | Vượt qua phương thức đăng nhập chính |
| **Distributed attack** | Chia lượt thử giữa IP, proxy, thiết bị hoặc phiên | Né giới hạn chỉ theo nguồn |
| **Deliberate lockout** | Cố nhập sai vào tài khoản nạn nhân | Làm nạn nhân bị khóa và không thể đăng nhập |

Đây là các **mẫu rủi ro để phòng vệ và kiểm thử được cấp quyền**, không phải lời khuyên thực hiện tấn công trên tài khoản thật.

### 2.1. Phân biệt ba loại giới hạn

- **Attempt limit:** giới hạn số lần **kiểm tra bằng chứng** (mật khẩu, OTP, mã khôi phục, phản hồi xác thực) thất bại trong phạm vi thích hợp.
- **Issuance limit:** giới hạn số lần **tạo/gửi yêu cầu mới** như SMS OTP, email OTP, push hoặc enrollment challenge.
- **Resource/traffic limit:** giới hạn số request, kết nối hoặc lượng tài nguyên xử lý theo nguồn và ngữ cảnh để tránh lạm dụng hạ tầng.

Một hệ thống chỉ giới hạn *issuance* vẫn có thể cho đoán OTP quá nhiều; chỉ giới hạn *attempt* vẫn có thể bị spam SMS; chỉ giới hạn traffic theo IP có thể bỏ lọt tấn công phân tán. Cần **phân lớp các ngân sách này**, không dùng một bộ đếm thay cho tất cả.

## 3. Ba chiều chính: tài khoản, phương tiện và nguồn

| Chiều | Đối tượng khóa/đếm gợi ý | Ngăn được | Giới hạn |
| --- | --- | --- | --- |
| **Tài khoản đích** | ID tài khoản chuẩn hóa, ID tenant + tài khoản | Thử phân tán nhắm cùng một người dùng | Có thể bị lợi dụng gây khóa tài khoản |
| **Phương tiện/authenticator** | Credential ID, enrollment binding, loại factor và ID liên quan | Thử tập trung vào một OTP authenticator hay phương thức phục hồi | Kẻ tấn công có thể chuyển sang factor khác |
| **Nguồn yêu cầu** | IP nguồn, dải mạng, tín hiệu thiết bị/phiên và uy tín nguồn | Tải lớn từ nguồn đơn lẻ, spraying và abuse | NAT/VPN/di động chia sẻ IP; IP có thể thay |

**Bổ sung quan trọng:** hầu hết luồng cần thêm **request/challenge ID** hoặc **transaction ID** làm phạm vi giới hạn **cho một yêu cầu**. Nhưng bộ đếm request **không được đứng một mình**, vì tạo request mới phải không làm mất ngân sách thử ở tầng tài khoản.

~~~text
                   Request đăng nhập
                           |
                           v
             +-------------+-------------+
             |             |             |
             v             v             v
        Theo tài khoản   Theo factor   Theo nguồn
             |             |             |
             +-------------+-------------+
                           |
                           v
                   Theo request/phiên
                           |
                           v
                 Kiểm tra policy tổng
                           |
                 +---------+---------+
                 |                   |
                 v                   v
           Được phép thử      Trì hoãn/Từ chối
                 |
                 v
          Xác minh bằng chứng
          + ghi nhận kết quả
~~~

**Nguyên tắc:** quyết định được phép kiểm tra phải xét **tất cả giới hạn có liên quan**. Nếu một giới hạn quan trọng đã chạm ngưỡng, đổi IP hoặc chuyển sang yêu cầu OTP mới không được tự cấp lại lượt thử ở chiều khác.

### 3.1. Định danh tài khoản phải ổn định

- Dùng **ID tài khoản nội bộ** sau khi xác định tài khoản; với hệ thống đa tenant, bao gồm **tenant/realm** phù hợp.
- Chuẩn hóa đầu vào đăng nhập theo quy tắc của hệ thống để tránh cùng tài khoản được đếm dưới nhiều biểu diễn tương đương.
- Không tự đồng nhất hai tài khoản thuộc hai tenant chỉ vì có cùng địa chỉ email.
- Với tài khoản chưa tồn tại, vẫn áp dụng **giới hạn nguồn/yêu cầu** và xử lý phản hồi không tiết lộ sự tồn tại; tránh lưu tràn lan định danh mà người lạ nhập.

### 3.2. “Theo phương tiện” phải đủ cụ thể

Ví dụ một tài khoản có hai ứng dụng TOTP đã đăng ký và một passkey:

- Có thể cần đếm riêng các lần thử TOTP **theo binding** nếu hệ thống phân biệt được.
- Cần một **ngân sách OTP tổng của tài khoản** để kẻ tấn công không chuyển qua từng TOTP mà nhận được nhiều lượt thử gấp đôi/gấp ba.
- Với passkey/WebAuthn, không áp dụng máy móc giới hạn thử **PIN cục bộ** như OTP: PIN/UV có thể được chính authenticator giới hạn, còn verifier phải kiểm soát luồng challenge, lỗi xác minh và abuse phía dịch vụ.
- Với recovery code, phải có ngân sách/throttling tương xứng và **không để thử hết các phương thức dự phòng như những nhóm hoàn toàn độc lập**.

### 3.3. Nguồn là tín hiệu, không phải danh tính

Một IP có thể đại diện hàng nghìn người dùng qua **NAT, VPN, mạng cơ quan hoặc mạng di động**. Nếu chặn cứng toàn bộ IP ngay sau vài lỗi, kẻ tấn công có thể khiến người dùng hợp lệ chung mạng không đăng nhập được.

Ngược lại, kẻ tấn công có thể thay IP liên tục. Vì vậy:

- Giới hạn theo nguồn hữu ích cho chống abuse **nhưng không thay** giới hạn theo tài khoản.
- Có thể kết hợp uy tín mạng, tốc độ theo dải nguồn, tín hiệu phiên/thiết bị và biện pháp giảm tải có điều kiện.
- Không dùng dấu vân tay thiết bị thụ động như **yếu tố xác thực thứ hai**; nó là tín hiệu rủi ro và có thể không ổn định.

## 4. Vì sao OTP ngắn cần ngân sách thử được kiểm soát?

Giả sử một OTP gồm **sáu chữ số ngẫu nhiên, phân bố đều**. Không gian mã có \(10^6\) khả năng. Nếu chỉ có **một mã hợp lệ** và một lượt đoán độc lập:

\[
\Pr(\text{đoán đúng một lượt})=\frac{1}{10^6}
\]

Nếu cho \(q\) lượt đoán các mã khác nhau, với \(q\) nhỏ so với không gian mã:

\[
\Pr(\text{thành công})\approx \frac{q}{10^6}
\]

Ví dụ minh họa, **năm lượt đoán** cho một mã ngẫu nhiên sẽ có xác suất xấp xỉ \(5/10^6\), **không phải** một mức rủi ro thực tế có thể dùng nguyên xi cho mọi hệ thống.

### 4.1. Những yếu tố làm thay đổi phép tính

- **Nhiều mã hợp lệ đồng thời:** TOTP có thể được chấp nhận ở nhiều bước thời gian; các mã pending khác nhau có thể cùng còn hiệu lực nếu thiết kế cho phép.
- **Độ dài mã và phân bố:** sáu chữ số không thể so sánh trực tiếp với tám chữ số nếu cách sinh mã không an toàn hoặc phân bố bị lệch.
- **Số lượt thử tích lũy:** mỗi lần “Gửi lại”, mỗi phương thức dự phòng hay mỗi IP có thể cộng thêm lượt thử nếu không có ngân sách chung.
- **Giá trị mã bị lộ qua phishing:** đối tượng tấn công biết mã hợp lệ không cần đoán; giới hạn thử **không thay** biện pháp chống phishing.

Với \(w\) mã hợp lệ khác nhau trong cùng thời điểm, ước lượng rất thô cho \(q\) lượt đoán có thể là \(qw/10^d\) với mã dài \(d\) chữ số, khi các giá trị nhỏ so với không gian mã. Đây chỉ là **khung tư duy**, không thay kiểm chứng thuật toán sinh mã, cửa sổ thời gian và trạng thái xác minh.

**Kết luận:** mã ngắn có thể dùng được trong một giao thức được thiết kế đúng **vì** có ngân sách thử, thời hạn, chống phát lại và các kiểm soát khác. Không thể lấy câu “mã có một triệu khả năng” để bỏ qua giới hạn thử.

## 5. Những biện pháp kiểm soát thường dùng

| Cơ chế | Cách hoạt động | Phù hợp với | Rủi ro vận hành |
| --- | --- | --- | --- |
| **Cửa sổ cố định** (*fixed window*) | Đếm trong từng khoảng thời gian | Giới hạn dễ triển khai cho tải thông thường | Có thể dồn request sát ranh giới hai cửa sổ |
| **Cửa sổ trượt** (*sliding window*) | Tính sự kiện gần nhất trong khoảng trượt | Giới hạn nhạy với burst theo tài khoản | Tốn lưu trạng thái/chi phí xử lý hơn |
| **Token bucket** | Token hồi theo tốc độ; request tiêu token | Điều tiết traffic có burst được kiểm soát | Cấu hình sai có thể cho burst lớn |
| **Backoff tăng dần** | Tăng thời gian chờ sau nhiều thất bại | Giảm đoán trực tuyến; hạn chế khóa cứng | Có thể kéo dài thời gian truy cập của người dùng thật |
| **Cooldown/temporary suspension** | Tạm dừng một loại thử trong thời gian hữu hạn | Khi vượt ngưỡng nghiêm trọng | Dễ bị kẻ gian gây DoS nếu áp dụng vô điều kiện |
| **Risk-based challenge/step-up** | Yêu cầu kiểm tra mạnh hơn khi rủi ro tăng | Phiên bất thường, abuse từ nguồn lớn | Có thể ảnh hưởng trải nghiệm/khả năng tiếp cận |

**Không có một thuật toán đơn lẻ nào bảo vệ tất cả các chiều.** Một cách thiết kế thường hiệu quả là kết hợp:

- **Ngân sách xác minh** theo tài khoản và factor.
- **Ngân sách phát hành** theo tài khoản, kênh/điểm nhận và nguồn.
- **Giới hạn traffic hạ tầng** theo nguồn và tài nguyên.
- **Biện pháp thích ứng** khi có dấu hiệu tấn công phân tán.

### 5.1. Thất bại, thành công và reset bộ đếm

Không nên áp dụng quy tắc **“hễ có một lần thành công thì đặt lại mọi bộ đếm của tài khoản về 0”**. Điều đó có thể cho kẻ tấn công sử dụng một phiên/yếu tố yếu để làm mới ngân sách cho phương thức khác.

Thiết kế cần quy định rõ:

- Thành công ở **bước nào** và do **authenticator nào** chứng minh?
- Có được xóa bộ đếm thất bại tương ứng không, hay vẫn giữ ngân sách rủi ro theo cửa sổ?
- Sau **reset password, cấp OTP mới, đổi IP hoặc retry một request**, bộ đếm nào phải được giữ lại?
- Khi **hết hạn cooldown**, tốc độ thử có được tăng đột ngột trở lại không?

Thành công của một yêu cầu **không phải** bằng chứng mọi hành vi đáng ngờ trước đó đã chấm dứt.

## 6. Đặt giới hạn ở đúng giai đoạn của luồng MFA

Một phiên xác thực có thể gồm:

~~~text
START
  |
  v
Nhận diện tài khoản và kiểm tra tiền điều kiện
  |
  v
Xác minh mật khẩu / yếu tố thứ nhất
  |
  v
Tạo một yêu cầu MFA đang chờ
  |
  +--> Phát hành SMS/email/push nếu cần
  |
  v
Xác minh OTP / phản hồi authenticator
  |
  v
Chống replay + tiêu thụ yêu cầu
  |
  v
Cấp phiên theo policy
~~~

Mỗi mũi tên tạo một **ranh giới trạng thái**. Giới hạn phải được áp dụng **trước khi thực hiện công việc tốn tài nguyên hoặc trước khi kiểm tra mã nhạy cảm**, chứ không chỉ ghi nhận thất bại sau khi đã cấp quyền.

### 6.1. Bước mật khẩu

Nên kết hợp:

- Ngân sách thất bại theo **tài khoản** để chặn đoán phân tán vào một nạn nhân.
- Kiểm soát **nguồn** và mẫu thử nhiều tài khoản để phát hiện spraying/stuffing.
- Chính sách cho tài khoản chưa tồn tại mà không tiết lộ tồn tại tài khoản qua thông báo hoặc khác biệt rõ rệt về xử lý.
- Backoff hoặc step-up khi nghi vấn thay vì chỉ khóa vĩnh viễn sau vài lỗi.

**Không chuyển sang bước MFA chỉ vì một request trước đó từng kiểm tra mật khẩu đúng**. Trạng thái đã vượt yếu tố thứ nhất phải được ràng buộc với đúng account/session/challenge, có hạn dùng và không thể tự khai từ client.

### 6.2. Bước xác minh HOTP/TOTP

- Đếm **lỗi nhập mã** theo **factor hoặc binding**, nhưng cũng có **ngân sách OTP tổng theo tài khoản**.
- Đếm thêm **theo challenge/session** để ngăn một yêu cầu bị thử quá nhiều.
- Bảo vệ **độ lệch thời gian** của TOTP và **cửa sổ đồng bộ bộ đếm** của HOTP; không mở rộng vô hạn để “chữa lỗi đăng nhập”.
- Khi một OTP được chấp nhận, xử lý **dùng lại mã/counter/time-step** theo chính sách và cập nhật trạng thái nhất quán.
- Không để tạo challenge mới hoặc thay device ID làm mất bộ đếm thất bại.

Với HOTP, cần cân nhắc giới hạn riêng quy trình **đồng bộ lại bộ đếm**, vì việc cho thử nhiều mã liên tiếp để resync có thể mở thêm đường đoán nếu không được bảo vệ.

### 6.3. Mã SMS/email do máy chủ phát hành

Đây là hai vấn đề riêng:

1. **Số lần gửi mã:** chống SMS pumping, spam email, chi phí và gây phiền.
2. **Số lần kiểm tra mã:** chống đoán mã; cần ràng buộc mã với **account, purpose, request, expiry** và đánh dấu đã dùng khi thành công.

Người dùng yêu cầu **“Gửi lại mã”** không được mặc nhiên có thêm toàn bộ lượt đoán mới. Nếu phát hành mã mới, quy tắc vô hiệu mã cũ phải rõ và **ngân sách xác minh cấp tài khoản vẫn còn hiệu lực**.

Hãy giới hạn theo **account/điểm nhận/kênh/nguồn**, nhưng cẩn trọng với điểm nhận dùng chung (ví dụ email nhóm) và quyền riêng tư khi phản hồi.

### 6.4. Push approval

Push thường có nguy cơ **mệt mỏi vì phê duyệt** hơn là đoán số. Cần giới hạn:

- Tần suất **tạo request MFA**, tổng push cho tài khoản và thiết bị nhận.
- Số **request pending đồng thời** và số lần gửi lại thông báo cho cùng một request.
- Tình huống người dùng liên tục chọn **Deny/Report suspicious**.
- Nguy cơ spam từ một nguồn hoặc qua nhiều nguồn khác nhau.

**Một push được gửi không đồng nghĩa một lần xác thực đã thành công.** Mỗi approval phải gắn đúng **account, action, request, authenticator, thời hạn** và không dùng lại.

Number matching, hiển thị ngữ cảnh và xác minh người dùng giúp giảm phê duyệt nhầm, nhưng **không thay giới hạn gửi** và không tự biến mọi push thành phương thức chống phishing.

### 6.5. Passkey/WebAuthn và khóa FIDO2

Không áp đặt mô hình OTP lên mọi authenticator:

- **PIN/UV cục bộ** có thể được authenticator/thiết bị giới hạn; verifier không nhất thiết biết hoặc được quyền tự đặt số lần nhập PIN ở thiết bị.
- Verifier vẫn cần giới hạn **tạo challenge**, số lần thử assertion, số phiên chờ và các request gây tốn tài nguyên.
- Assertion hợp lệ phải được kiểm tra theo **challenge, chữ ký, RP ID/origin, UP/UV và chính sách**, không chỉ dựa vào rate limiting.
- Nếu request WebAuthn sai hoặc hết hạn, từ chối; không biến **thử lại với challenge cũ** thành quyền thực hiện vô hạn.

Xác thực mật mã chống nhiều kiểu phishing tốt hơn OTP nhập tay, nhưng **không loại bỏ** nhu cầu chống DoS, abuse API hoặc chiếm phiên sau đăng nhập.

### 6.6. Mã dự phòng, đăng ký và khôi phục

Mã khôi phục có thể ít được sử dụng nhưng có sức ảnh hưởng lớn. Yêu cầu:

- Giới hạn thử **theo tài khoản và đường recovery**, không chỉ từng mã.
- Mã đã dùng không được chấp nhận lần nữa; tránh tiết lộ mã nào trong danh sách còn hợp lệ.
- Giới hạn số lần **gửi yêu cầu khôi phục, thêm phương tiện, thay điểm nhận**.
- Có chính sách chặt chẽ cho trường hợp tài khoản đặc quyền và hỗ trợ viên.

**Đường recovery không được có ngân sách thử vô hạn** khi đường đăng nhập chính đã bị chặn. Đồng thời, giới hạn không được biến thành công cụ dễ dàng để kẻ tấn công khóa vĩnh viễn chủ tài khoản hợp pháp.

## 7. Chính sách minh họa: các ngân sách nhiều tầng

Bảng dưới đây là **ví dụ để thảo luận/kiểm thử trong lab**, không phải ngưỡng bắt buộc, mức NIST mặc định hay khuyến nghị phổ quát cho hệ thống production.

| Phạm vi | Ví dụ trong lab | Kết quả khi chạm giới hạn |
| --- | --- | --- |
| **Một yêu cầu OTP** | Tối đa 5 lần kiểm tra mã sai cho request | Kết thúc request; người dùng phải tạo luồng mới hợp lệ |
| **Một tài khoản – mọi TOTP/SMS** | Tối đa 10 lần kiểm tra OTP sai trong 60 phút | Cooldown/step-up hoặc từ chối theo policy, không reset do “gửi lại” |
| **Một tài khoản – phát hành SMS** | Tối đa 3 lần gửi trong 10 phút | Không gửi thêm, hướng dẫn thử lại an toàn |
| **Một tài khoản – push** | Tối đa 3 yêu cầu chờ trong 10 phút | Không tạo push mới, giám sát push fatigue |
| **Một nguồn truy cập** | Áp dụng token bucket riêng cho traffic xác thực | Giảm tải/thách thức bổ sung, tránh chặn toàn bộ NAT không cần thiết |
| **Recovery** | Ngân sách riêng, chặt theo chính sách và tài khoản | Dừng tự động, chuyển quy trình xác minh được kiểm soát |

**Cách diễn giải đúng:** nếu request mới còn dưới năm lần thử nhưng tài khoản đã vượt ngân sách OTP tổng, yêu cầu **không được tiếp tục kiểm tra mã** chỉ vì request mới chưa có lỗi. Cùng lúc, nguồn traffic đang quá tải có thể bị điều tiết dù tài khoản đó chưa chạm ngưỡng.

### 7.1. Một ví dụ có nhiều đường thử

Giả sử tài khoản **U** có hai phương thức: TOTP A và SMS B.

~~~text
Request 1: TOTP A, 4 mã sai
Request 2: TOTP A, 3 mã sai
Request 3: SMS B, 3 mã sai
-----------------------------
Tổng thử OTP sai của tài khoản U = 10
~~~

Nếu chỉ giới hạn mỗi request năm lượt hoặc mỗi phương thức năm lượt, kẻ tấn công có thể liên tục đổi request/phương thức. Với ngân sách tổng, hệ thống có thêm lớp bảo vệ dù nguồn gửi có thay đổi.

**Nhưng:** nếu toàn bộ tài khoản bị khóa không có lối khôi phục hợp lệ, kẻ tấn công có thể gây DoS cho U bằng các lần nhập sai. Vì vậy giới hạn theo tài khoản nên phối hợp **cooldown hữu hạn, phân tầng độ mạnh và quy trình mở lại an toàn**.

## 8. Tình trạng đồng thời và nhiều máy chủ

Giới hạn chỉ đúng khi **mọi request trong phạm vi phải nhìn thấy cùng trạng thái**.

### 8.1. Lỗi race condition

Giả sử chỉ còn một lượt thử. Hai request đến gần như cùng lúc:

~~~text
Request A                      Request B
   |                              |
   v                              v
Đọc bộ đếm = 4                 Đọc bộ đếm = 4
   |                              |
   v                              v
Cho phép lượt thứ 5            Cho phép lượt thứ 5
   |                              |
   +--------------+---------------+
                  |
                  v
       Ngân sách đã bị vượt
~~~

**Yêu cầu thiết kế:** thao tác **kiểm tra và tiêu thụ lượt thử phải nhất quán/atomic** theo phạm vi cần giới hạn. Tương tự, khi xác minh thành công, cập nhật **OTP đã sử dụng**, **trạng thái request** và **quyền cấp phiên** phải tránh chấp nhận hai lần hoặc cập nhật sai khi hai request đồng thời.

### 8.2. Triển khai nhiều nút

- Bộ đếm chỉ nằm trong bộ nhớ cục bộ của mỗi máy chủ sẽ bị phân mảnh khi traffic được cân bằng tải.
- Một cơ chế lưu trạng thái tập trung hoặc nhất quán có thể phù hợp; cần xác định **tính sẵn dùng, độ trễ và hành vi khi backend rate-limit lỗi**.
- Nếu kho bộ đếm không hoạt động, không nên mặc định **cho phép xác minh không giới hạn**. Phải thiết kế cơ chế an toàn khi suy giảm (*fail-safe/degraded mode*) phù hợp dịch vụ.
- TTL của bộ đếm/cửa sổ phải khớp chính sách; lỗi đồng hồ hoặc khôi phục trạng thái không được làm mới toàn bộ ngân sách ngoài ý muốn.
- Ở hệ thống đa vùng, cần hiểu độ trễ đồng bộ hoặc mô hình nhất quán để tránh **mỗi vùng cấp thêm lượt riêng**.

### 8.3. Trình tự kiểm soát ở mức khái niệm

~~~text
function verify_evidence(account, factor, source, request, evidence):
    keys = relevant_limits(account, factor, source, request)

    reservation = atomic_check_and_reserve_attempt(keys, request)
    if not reservation.allowed:
        record_throttled_event()
        return safe_throttled_response()

    result = verify_evidence_with_correct_protocol(evidence)

    outcome = atomic_finalize_result(
        reservation, request, result,
        verify_still_active_and_not_consumed = true,
        update_counters_and_consume_on_success = true
    )

    if outcome.accepted:
        return authenticated_response()
    return safe_failure_response()
~~~

Đây là **giả mã nguyên lý**, không phải mã chạy được hoặc khuôn mẫu giao dịch phân tán hoàn chỉnh. Trong hệ thống thật, phải thiết kế **thứ tự khóa, giao dịch, trạng thái trung gian, idempotency và xử lý lỗi** sao cho không cấp phiên nếu request đã hết hạn/được sử dụng trong lúc kiểm tra.

## 9. Chống dò sự tồn tại tài khoản qua giới hạn thử

**Account enumeration** xảy ra khi kẻ tấn công phân biệt tài khoản tồn tại và không tồn tại qua phản hồi hoặc hành vi ứng dụng.

Những khác biệt có thể làm lộ thông tin:

- “Tài khoản này đã bị khóa” so với “Không có tài khoản”.
- Số lần thử còn lại chỉ xuất hiện cho account thật.
- Tốc độ xử lý/challenge khác biệt quá rõ giữa tài khoản có và không tồn tại.
- Yêu cầu gửi OTP trả lời “Đã gửi tới số ***1234” cho tài khoản tồn tại nhưng trả lỗi cụ thể cho tài khoản khác.

### 9.1. Cách xử lý

- Dùng thông báo bên ngoài **không tiết lộ quá mức**, ví dụ “Không thể hoàn tất xác thực; hãy kiểm tra thông tin hoặc thử lại sau”.
- Ghi lý do chi tiết ở **log bảo mật có kiểm soát**, không đưa toàn bộ ra UI/API công khai.
- Áp dụng **giới hạn nguồn và yêu cầu** cả cho tài khoản chưa xác định.
- Cân nhắc mức đồng đều của luồng xử lý và dữ liệu phản hồi, nhưng không tuyên bố có thể triệt tiêu tuyệt đối mọi kênh thời gian.
- Nếu cần báo hết lượt cho người dùng hợp lệ, cung cấp qua **luồng đã xác thực hoặc kênh khôi phục phù hợp**.

**Không được hi sinh an toàn vận hành** bằng cách trả phản hồi giống hệt nhưng âm thầm gửi hàng loạt tin nhắn cho địa chỉ thật. Cần kiểm soát phát hành độc lập.

## 10. Khóa tài khoản và DoS: chặn tấn công mà không khóa nạn nhân

Kẻ tấn công không cần biết mật khẩu để gửi nhiều yêu cầu sai vào một tài khoản công khai. Nếu chính sách **khóa cứng vô thời hạn sau vài lỗi**, họ có thể biến cơ chế bảo mật thành công cụ từ chối dịch vụ.

Những lựa chọn giảm thiểu:

1. **Backoff/cooldown có thời hạn** thay vì khóa vĩnh viễn vô điều kiện.
2. **Tách ngân sách theo yếu tố và nguồn**, kết hợp ngân sách tổng để vẫn chống distributed attack.
3. **Thách thức tăng cường** cho traffic bất thường khi phù hợp; không để phương án này dễ bị bypass.
4. **Thông báo có kiểm soát** tới chủ tài khoản khi nhiều lỗi đáng ngờ; tránh spam thông báo.
5. Có **đường khôi phục an toàn** để người thật lấy lại quyền truy cập mà không hạ mức bảo đảm.
6. Tối ưu khả năng nhận diện tấn công **spraying từ một nguồn nhắm nhiều tài khoản** mà không chặn hàng loạt account vô tội.

**Không có quy tắc “đạt X lỗi thì khóa tất cả trong Y giờ” phù hợp mọi hệ thống.** Độ dài cooldown, ngân sách và hành động phản ứng phải được hiệu chỉnh theo rủi ro, tải thực tế, khả năng tiếp cận và chi phí vận hành.

### 10.1. CAPTCHA là lớp bổ trợ, không phải yếu tố xác thực

CAPTCHA có thể giúp giảm một số dạng request tự động, nhưng:

- Không xác minh quyền kiểm soát authenticator đã đăng ký.
- Có thể ảnh hưởng người dùng cần hỗ trợ tiếp cận.
- Không thay giới hạn thử **phía verifier**.
- Không nên trở thành cách mặc định để **bỏ qua ngân sách xác minh đã cạn**.

## 11. Không cho đổi đường đi để thoát khỏi giới hạn

Một luồng MFA thường có **fallback**. Đây là nơi dễ xuất hiện lỗ hổng:

~~~text
Tài khoản U
   |
   +--> TOTP A: đã đạt giới hạn
   |
   +--> SMS B: vẫn còn lượt riêng?
   |
   +--> Email recovery: thử tiếp?
   |
   +--> Mã dự phòng: thử tiếp?
   |
   +--> Tạo session mới: có reset không?
~~~

**Nguyên tắc thiết kế:** chuyển phương thức vì nhu cầu hợp lệ phải được cho phép theo chính sách, nhưng **không tự tái tạo không giới hạn ngân sách xác minh**. Cần có:

- **Ngân sách tổng cấp tài khoản** hoặc cấp luồng bảo đảm, áp dụng cho các phương thức rủi ro tương đương.
- Giới hạn riêng theo **factor** để một phương thức bị spam không kéo sập hoàn toàn các phương thức khác mà không xét rủi ro.
- Quy định rõ **khi nào được dùng fallback** và có cần xác minh tăng cường hay recovery.
- Ngân sách riêng cho **đổi điểm nhận** và **đăng ký authenticator mới** để tránh được thêm đường truy cập sau khi thử sai.

Đừng áp dụng một bộ đếm chung thô khiến mọi lỗi nhập SMS làm vô hiệu vĩnh viễn một **khóa mật mã mạnh** của người dùng. Thiết kế phải giữ cân bằng giữa chống lạm dụng và khả năng phục hồi.

## 12. Phương án phòng vệ theo tình huống

### 12.1. Kẻ tấn công đổi IP sau mỗi lần thử OTP

**Nếu chỉ giới hạn IP:** mỗi nguồn mới có ngân sách riêng, tài khoản mục tiêu vẫn bị thử liên tục.

**Thiết kế tốt hơn:** giữ ngân sách theo account/factor/request **bất kể nguồn**, đồng thời dùng giới hạn nguồn để giảm tải và phân tích mô hình phân tán.

### 12.2. Kẻ tấn công bấm “Gửi lại SMS” liên tục

**Nếu chỉ giới hạn số mã sai:** dịch vụ vẫn có thể gửi rất nhiều SMS.

**Thiết kế tốt hơn:** tách **issuance** và **verification**; giới hạn gửi theo account/điểm nhận/nguồn, xử lý mã cũ rõ ràng và không cấp lại ngân sách thử khi gửi mã mới.

### 12.3. Nhiều người dùng trong văn phòng bị giới hạn theo IP

**Nếu chặn IP cứng:** một người nhập sai hoặc kẻ tấn công dùng chung mạng có thể ảnh hưởng cả tổ chức.

**Thiết kế tốt hơn:** dùng ngưỡng nguồn có khả năng chịu burst, kết hợp tín hiệu account và hành vi; ưu tiên throttle/challenge theo mức độ thay vì chặn toàn bộ người dùng hợp lệ.

### 12.4. Người dùng nhận nhiều push dù đã chọn Deny

**Nếu chỉ đếm phê duyệt thành công:** hệ thống không thấy mức độ quấy rối.

**Thiết kế tốt hơn:** đếm **yêu cầu push được tạo/gửi, số pending, kết quả Deny/Report**; giới hạn và cảnh báo khi có dấu hiệu push fatigue. Không yêu cầu người dùng bấm Approve để dừng thông báo.

### 12.5. Kẻ tấn công thử nhiều mã dự phòng

**Nếu đếm theo từng mã:** mỗi mã có thể vô tình được cấp một ngân sách riêng.

**Thiết kế tốt hơn:** giới hạn theo **account/recovery flow**, kiểm tra từng mã an toàn và đánh dấu đã dùng; không trả phản hồi tiết lộ mã nào còn hợp lệ.

## 13. Ghi nhận sự kiện, đo lường và cảnh báo

Không có quan sát vận hành, chính sách rate limiting có thể **chặn nhầm người thật** hoặc **bỏ lọt tấn công phân tán** mà đội vận hành không nhận ra.

| Chỉ số/sự kiện | Ý nghĩa |
| --- | --- |
| Số lỗi theo tài khoản, factor và cửa sổ | Nhận diện đoán mã vào một account hoặc factor |
| Số account bị cùng một nguồn nhắm tới | Nhận diện password spraying/stuffing |
| Tỷ lệ challenge bị throttled theo tuyến | Phát hiện sai cấu hình hoặc abuse |
| Số mã SMS/email/push được phát hành | Chi phí, spam và push fatigue |
| Số lần Deny/Report suspicious | Tín hiệu yêu cầu MFA không chủ động |
| Thời gian cooldown và số trường hợp recovery | Đánh giá ảnh hưởng tới người dùng hợp lệ |
| Tỷ lệ đăng nhập thành công sau backoff | Kiểm tra chính sách gây cản trở quá mức |
| Sự kiện thiếu bộ đếm hoặc lỗi kho trạng thái | Phát hiện tình huống giới hạn có thể bị bỏ qua |

### 13.1. Ghi log đủ điều tra, không ghi bí mật

Nên giữ **event ID, timestamp, account reference được bảo vệ, factor type/credential reference, request ID, kết quả, policy version, nguồn đã được xử lý phù hợp và lý do throttling**.

Tránh log:

- Mật khẩu, OTP đang hiệu lực, seed TOTP, recovery code hoặc private key.
- Session token hay challenge nhạy cảm ở dạng có thể tái sử dụng.
- Địa chỉ IP/định danh thiết bị ở mức chi tiết không cần thiết hoặc ngoài chính sách riêng tư.

Quyền truy cập log, thời hạn lưu và cách tổng hợp dữ liệu cần phù hợp quy định bảo vệ dữ liệu cá nhân và nhu cầu điều tra.

### 13.2. Cảnh báo nên dựa trên chuỗi tín hiệu

Một mã OTP sai **không đủ kết luận tấn công**. Một người dùng có đồng hồ TOTP lệch hoặc nhập nhầm cũng có thể tạo nhiều lỗi. Ngược lại, **lỗi ít trên hàng trăm tài khoản** có thể đáng lo hơn nhiều lỗi trên một người dùng.

Hãy phân tích theo **nguồn, thời gian, tài khoản, phương thức, kết quả sau đó** và những dấu hiệu như yêu cầu đổi điểm nhận, recovery hoặc thay authenticator trái phép.

## 14. Runbook khi giới hạn bị vượt hoặc người dùng bị chặn

1. **Phân loại tín hiệu:** đoán mật khẩu/OTP, spam phát hành, push fatigue, abuse từ nguồn hay lỗi vận hành.
2. **Xác minh phạm vi:** một tài khoản, một factor, một nguồn, một dải mạng hay nhiều tenant.
3. **Kiểm tra trạng thái chống bypass:** có request mới được tạo, factor mới được dùng hoặc nguồn mới tiếp tục thử sau giới hạn không?
4. **Xử lý tài khoản đáng ngờ:** khi có chỉ báo chiếm quyền, kiểm tra phiên, thay đổi authenticator và hoạt động nhạy cảm; thu hồi quyền truy cập nếu cần.
5. **Hỗ trợ người dùng hợp lệ:** cho biết cách thử lại an toàn qua kênh phù hợp, không tiết lộ số lần thử còn lại cho người chưa được xác minh.
6. **Mở lại theo quy trình:** xác minh người yêu cầu trước khi thay/reset các giới hạn ảnh hưởng tới tài khoản nhạy cảm.
7. **Điều chỉnh policy có kiểm soát:** ghi nguyên nhân, chỉ số trước/sau và thời điểm thay đổi; tránh “tắt rate limit tạm thời” rồi quên bật lại.
8. **Rà soát độ tin cậy của bộ đếm:** nếu có lỗi lưu trạng thái hoặc race condition, kiểm tra khả năng request đã được xác minh khi ngân sách phải bị từ chối.

**Không coi “unlock account” là thao tác hành chính vô hại.** Nếu hỗ trợ viên có thể xóa giới hạn và cấp lại yếu tố bằng một yêu cầu thiếu xác minh, chính đường hỗ trợ có thể trở thành kênh bypass.

## 15. Ma trận kiểm thử an toàn

Thử nghiệm phải dùng **tài khoản, thiết bị, nguồn và dịch vụ lab được cấp quyền**; không thử đoán mã hoặc gây tải trên tài khoản người khác.

| ID | Tình huống lab | Kết quả cần chứng minh |
| --- | --- | --- |
| **T1** | Nhập OTP sai quá ngân sách của một request | Request bị kết thúc/throttled đúng chính sách |
| **T2** | Tạo request OTP mới sau khi dùng hết ngân sách tài khoản | Không được cấp lại toàn bộ lượt thử cấp tài khoản |
| **T3** | Đổi IP/thiết bị nhưng giữ tài khoản đích | Ngân sách tài khoản vẫn có hiệu lực |
| **T4** | Chuyển từ TOTP sang SMS sau nhiều lỗi | Ngân sách tổng/fallback policy được thực thi |
| **T5** | Một nguồn thử ít mật khẩu trên nhiều tài khoản test | Giới hạn/giám sát theo nguồn phát hiện spraying |
| **T6** | Nhiều người dùng hợp lệ dùng chung IP lab | Không bị khóa đồng loạt do một account nhập sai |
| **T7** | Gửi lại SMS nhiều lần | Có giới hạn phát hành; chính sách mã cũ/mới rõ ràng |
| **T8** | Nhập lại OTP đã dùng thành công | Bị từ chối theo chống replay |
| **T9** | TOTP ở ranh giới thời gian | Cửa sổ được chấp nhận đúng cấu hình, không mở quá rộng |
| **T10** | HOTP lệch bộ đếm và resync | Có giới hạn thử riêng, không cho dò vô hạn |
| **T11** | Nhiều request OTP đồng thời khi gần hết ngân sách | Bộ đếm atomic, không cấp lượt vượt ngưỡng |
| **T12** | Nhiều nút/vùng xử lý cùng một tài khoản | Tổng ngân sách vẫn được thực thi |
| **T13** | Lỗi kho lưu bộ đếm trong lab | Hành vi suy giảm an toàn theo thiết kế, không xác minh vô hạn |
| **T14** | Gửi push liên tục rồi Deny/Report | Push rate limit, hạn chế pending và cảnh báo hoạt động |
| **T15** | Thử mã khôi phục sai nhiều lần | Recovery throttling độc lập, không lộ mã hợp lệ |
| **T16** | Tài khoản chưa tồn tại và tài khoản thật | Phản hồi không tiết lộ rõ sự tồn tại qua thông báo/limit |
| **T17** | Cùng email ở hai tenant | Không đếm nhầm hoặc hợp nhất sai tài khoản |
| **T18** | Một lần login thành công sau chuỗi lỗi | Không xóa toàn bộ trạng thái rủi ro ngoài policy |
| **T19** | Dùng đường API khác bỏ qua UI xác thực | API vẫn áp dụng cùng policy chống brute force |
| **T20** | Thay đổi cấu hình giới hạn có hiệu lực | Có version/audit và kiểm tra không làm mới ngân sách trái phép |

### 15.1. Bất biến cần giữ

- **Một giới hạn bắt buộc đã cạn** → không tiếp tục xác minh bằng chứng trong phạm vi đó.
- **Đổi request, IP, factor hoặc resend** → không tự xóa ngân sách tổng theo tài khoản.
- **Nguồn chung NAT** → không bị coi là một người dùng duy nhất để khóa mọi account.
- **OTP đã dùng hoặc hết hạn** → không được chấp nhận lại.
- **Request đồng thời** → không có hai lượt vượt hạn mức vì cùng đọc bộ đếm cũ.
- **Failover giữa máy chủ/vùng** → không tạo lượt thử mới ngoài chính sách.
- **Không có quyền dùng recovery** → không thể vượt qua giới hạn bằng đường hỗ trợ thiếu xác minh.
- **Hết ngân sách** → không làm rò rỉ sự tồn tại tài khoản hoặc bí mật xác thực.

## 16. Ba bài toán thiết kế thực tế

### 16.1. Đăng nhập trên mạng di động dùng IP chung

Một hệ thống khóa IP sau ba lần nhập OTP sai. Nhiều người dùng hợp lệ đi qua cùng một IP do hạ tầng nhà mạng. Khi một người nhập sai, những người khác cũng bị chặn.

**Chẩn đoán:** dùng nguồn làm danh tính và áp dụng khóa quá thô.

**Cải thiện:** giới hạn account/request/factor để kiểm soát đoán mã; điều tiết IP theo chính sách chịu burst hợp lý và dùng thêm tín hiệu khi nghi lạm dụng, tránh khóa hàng loạt.

### 16.2. “Gửi lại mã” làm mới lượt đoán

Ứng dụng cho tối đa năm lượt nhập SMS OTP sai, nhưng mỗi lần gửi lại tạo một request mới với năm lượt mới; người dùng có thể yêu cầu gửi lại không giới hạn.

**Chẩn đoán:** chỉ có ngân sách per-request; thiếu ngân sách **account verification** và **issuance**.

**Cải thiện:** giới hạn thử OTP tổng theo tài khoản, giới hạn phát hành theo account/điểm nhận/nguồn, định nghĩa rõ mã nào còn hiệu lực và không reset ngân sách khi resend.

### 16.3. Push fatigue xuyên nhiều nguồn

Một tài khoản nhận rất nhiều push từ các yêu cầu đăng nhập do nhiều IP khác nhau gửi. Giới hạn theo IP đều chưa chạm ngưỡng nên hệ thống tiếp tục gửi.

**Chẩn đoán:** thiếu ngân sách phát hành và pending **theo tài khoản/thiết bị nhận**.

**Cải thiện:** tính toàn bộ push cho account và authenticator nhận, giới hạn pending, xử lý Deny/Report, kiểm tra nguồn bất thường và hướng người dùng từ chối yêu cầu không tự khởi tạo.

## 17. Bài tập vận dụng

**Bài 1 — Vẽ luồng:** thiết kế luồng password → TOTP với bộ đếm theo account, factor, request và source. Ghi thời điểm tiêu lượt thử, đánh dấu OTP đã dùng và cấp phiên.

**Bài 2 — Tính xác suất:** trong mô hình lý tưởng có một mã sáu chữ số hợp lệ, ước lượng nguy cơ khi có 5 và 100 lượt thử. Giải thích vì sao phép tính không mô tả đầy đủ thực tế nếu TOTP chấp nhận nhiều bước thời gian.

**Bài 3 — Ngân sách chéo:** tài khoản có TOTP, SMS và recovery code. Lập bảng ngân sách per-factor/per-account và mô tả cách fallback hợp lệ không bị khóa vô lý nhưng không cho thử vô hạn.

**Bài 4 — Giới hạn theo nguồn:** một công ty có 3.000 nhân viên truy cập qua NAT chung. Đề xuất cách throttle theo nguồn mà không khiến một nhân viên nhập sai làm cả tổ chức bị chặn.

**Bài 5 — Kiểm thử concurrency:** hai request OTP cùng đến khi chỉ còn một lượt. Nêu trạng thái trước, kết quả đúng của thao tác atomic và bằng chứng cần lấy từ log trong lab.

**Bài 6 — Thiết kế error response:** viết hai thông điệp lỗi dành cho người chưa xác thực để tránh tiết lộ account tồn tại, đồng thời tạo hướng dẫn đủ rõ cho người hợp lệ bị throttled.

**Bài 7 — Quan sát và vận hành:** chọn năm chỉ số trong mục 13, nêu cảnh báo mẫu và hành động ứng cứu; mô tả cách tránh log seed/OTP hoặc IP quá mức cần thiết.

## 18. Câu hỏi tự kiểm tra

**Hỏi:** Chỉ giới hạn số lượt sai theo IP có đủ để chống đoán OTP không?

**Đáp:** Không. Kẻ tấn công có thể đổi IP; đồng thời nhiều người hợp lệ chia sẻ IP. Cần ngân sách theo **tài khoản/factor/request** và bổ sung kiểm soát nguồn.

**Hỏi:** Tại sao resend SMS không nên tự cấp năm lượt đoán mới cho tài khoản?

**Đáp:** Vì như vậy kẻ tấn công có thể tăng số lượt thử bằng cách tạo yêu cầu mới. Ngân sách **per-account verification** phải không bị reset theo resend; giới hạn phát hành là lớp riêng.

**Hỏi:** OTP sáu chữ số có một triệu khả năng thì còn cần throttling không?

**Đáp:** Có. Mã ngắn bị thử trực tuyến; nhiều lượt đoán, cửa sổ có nhiều mã hợp lệ và nhiều phương thức có thể tăng xác suất thành công. Rate limiting là kiểm soát trọng yếu.

**Hỏi:** Khi mật khẩu đúng, có thể bỏ ngân sách OTP sai đã tích lũy không?

**Đáp:** Không mặc định. Thành công ở bước mật khẩu không chứng minh những lần thử OTP trước đó là vô hại. Phải theo chính sách reset/decay và risk state cụ thể.

**Hỏi:** Có nên dùng số lần nhập sai PIN của khóa FIDO như số lần sai OTP trên server không?

**Đáp:** Không máy móc. PIN/UV thường được xử lý và giới hạn tại authenticator; server quản lý request/challenge, chính sách xác minh assertion và lạm dụng tài nguyên của nó.

**Hỏi:** Vì sao khóa cứng tài khoản sau vài lỗi có thể nguy hiểm?

**Đáp:** Kẻ tấn công có thể cố ý thử sai để ngăn chủ tài khoản đăng nhập. Cần thiết kế cooldown/backoff hoặc biện pháp phù hợp, cùng recovery được bảo vệ.

**Hỏi:** CAPTCHA có thay thế giới hạn thử của verifier không?

**Đáp:** Không. CAPTCHA chủ yếu hỗ trợ chống bot, không phải yếu tố xác thực và không bảo đảm chặn mọi yêu cầu đoán mã.

**Hỏi:** Vì sao phải cập nhật bộ đếm theo cách atomic?

**Đáp:** Nếu hai request đồng thời đều đọc “còn một lượt”, cả hai có thể được cho thử. Kiểm tra và tiêu ngân sách nhất quán giúp ngăn vượt hạn mức do race condition.

**Hỏi:** Các tài khoản chưa tồn tại có cần rate limiting không?

**Đáp:** Có thể áp dụng theo nguồn/yêu cầu, đồng thời bảo vệ phản hồi để không tiết lộ sự tồn tại tài khoản. Không cần tạo hồ sơ tài khoản thật cho mọi tên do kẻ lạ nhập.

## 19. Tổng kết

Giới hạn thử an toàn trong MFA phải là **chính sách nhiều tầng**, không phải một bộ đếm đặt ở một màn hình:

1. **Theo tài khoản:** chặn thử phân tán vào cùng nạn nhân và tổng hợp ngân sách qua nhiều yêu cầu/phương thức.
2. **Theo phương tiện:** kiểm soát đặc tính OTP, push, passkey hoặc recovery riêng; không nhầm số lượt PIN cục bộ với kiểm tra mã phía máy chủ.
3. **Theo nguồn:** giảm lạm dụng traffic và phát hiện spraying, nhưng tránh coi IP là danh tính duy nhất.
4. **Theo request và mục đích:** mỗi challenge có hạn dùng, lượt kiểm tra và trạng thái chống phát lại.
5. **Theo loại sự kiện:** giới hạn **gửi mã/push** tách khỏi giới hạn **nhập/xác minh bằng chứng**.
6. **Theo vận hành:** trạng thái atomic trên nhiều máy chủ, không lộ thông tin tài khoản, tránh khóa nhầm và có recovery được bảo vệ.

**Ghi nhớ:** **Một giới hạn theo IP bị vượt bằng đổi nguồn; một giới hạn theo request bị vượt bằng tạo yêu cầu mới; một giới hạn theo factor bị vượt bằng chuyển phương thức.** Bảo vệ thực sự đến từ việc **kết hợp ngân sách thử theo tài khoản, phương tiện, nguồn và yêu cầu**, kiểm tra nhất quán ở verifier, giám sát lạm dụng và duy trì đường truy cập hợp lệ cho người dùng thật.
