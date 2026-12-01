# Cân bằng ma sát sử dụng, quyền riêng tư và mức bảo vệ

Một hệ thống yêu cầu người dùng nhập mật khẩu, chép mã OTP, xác nhận push rồi lặp lại toàn bộ các bước khi chuyển trang có thể trông “rất an toàn”, nhưng chưa chắc chống được phishing hoặc chiếm phiên tốt hơn một phương án xác thực được thiết kế đúng. Ngược lại, việc bỏ MFA cho mọi thiết bị được gắn nhãn “quen thuộc” giúp đăng nhập nhanh hơn nhưng có thể tạo đường vòng nguy hiểm, đặc biệt khi người dùng đổi thông tin khôi phục hoặc cấp quyền cao.

**Thiết kế MFA tốt phải cân bằng ba mục tiêu đồng thời:**

- **Mức bảo vệ:** đối phó đúng mối đe dọa, giữ yêu cầu bảo đảm xác thực và không tạo đường vòng yếu.
- **Ma sát sử dụng:** giảm thao tác, lỗi, gián đoạn và công sức không cần thiết trong đăng ký, đăng nhập và khôi phục.
- **Quyền riêng tư và khả năng tiếp cận:** hạn chế thu thập dữ liệu, tôn trọng quyền kiểm soát thông tin, bảo đảm người có thiết bị và năng lực sử dụng khác nhau vẫn có đường truy cập an toàn.

Bài nằm trong chương **Trải nghiệm và khả năng tiếp cận** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, phục vụ mục tiêu **Hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **bảo mật tổng quát**, không phụ thuộc ngôn ngữ lập trình, framework hoặc sản phẩm định danh cụ thể.

**Sau bài học, người học có thể:** phân tích ma sát hợp lý và ma sát vô ích; chọn phương thức MFA theo mối đe dọa và điều kiện sử dụng; thiết kế luồng hỗ trợ công nghệ trợ năng; áp dụng nguyên tắc giảm thiểu dữ liệu cho risk-based authentication; xây fallback/recovery không phá mức bảo đảm; và đo hiệu quả bằng cả chỉ số bảo mật, tiếp cận lẫn quyền riêng tư.

## 1. Ma sát không đồng nghĩa với bảo mật

**Ma sát xác thực (authentication friction)** là công sức hoặc sự gián đoạn mà người dùng gặp để chứng minh quyền truy cập: phải tìm thiết bị, nhớ mật khẩu, chờ SMS, đổi ứng dụng, đọc mã, nhập lại, xử lý lỗi hay gọi hỗ trợ.

Không phải mọi ma sát đều xấu. Một bước xác nhận rõ nội dung chuyển tiền có thể ngăn nhầm lẫn; một lượt xác minh mới trước khi tắt MFA có thể ngăn kẻ chiếm phiên duy trì quyền truy cập. Nhưng ma sát chỉ có ý nghĩa khi **giảm được rủi ro xác định**.

| Loại ma sát | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Có mục đích bảo mật** | Step-up trước khi đổi email khôi phục | Có thể cần thiết vì hậu quả cao |
| **Không tạo thêm bảo đảm đáng kể** | Nhập TOTP nhiều lần trong một phiên vừa xác thực đủ mới, cùng mục đích | Cần xem lại chính sách |
| **Do thiết kế giao diện** | Không thể dán OTP, báo lỗi chung chung, tự xóa toàn bộ biểu mẫu | Có thể loại bỏ mà không giảm mức bảo vệ |
| **Do hệ sinh thái** | Người dùng không có smartphone, không có sóng hoặc phải dùng thiết bị dùng chung | Cần phương án truy cập tương đương, không chỉ lời nhắc “đổi điện thoại” |
| **Do chính sách phòng vệ** | Hạn chế thử mã, khóa tạm có điều kiện, yêu cầu khôi phục khi nghi xâm nhập | Cần thiết kế cân bằng với chống lạm dụng/khóa oan |

**Đừng lấy số bước thao tác làm đại diện cho mức bảo đảm.** Một phản hồi WebAuthn phù hợp có thể nhanh hơn OTP nhập tay mà chống phishing tốt hơn; một màn hình hỏi mã thêm lần thứ ba có thể chỉ làm tăng lỗi và hỗ trợ.

## 2. Mô hình đe dọa quyết định “mức bảo vệ không được hạ”

Trước khi tối ưu trải nghiệm, cần nói rõ **đang bảo vệ tài sản nào trước ai**. Một chính sách chỉ nhắm giảm tỷ lệ bỏ đăng nhập có thể vô tình cho phép kẻ tấn công chọn nhánh yếu nhất.

Các rủi ro phổ biến:

- **Phishing và chuyển tiếp OTP theo thời gian thực:** trang giả lấy mã đang hiệu lực để đăng nhập tại trang thật.
- **MFA fatigue:** gửi push liên tiếp nhằm ép người dùng bấm chấp thuận.
- **Chiếm phiên/token:** attacker đã có cookie hoặc token, không cần nhập lại MFA ở mọi request.
- **Chiếm kênh khôi phục:** đổi SIM, hộp thư bị chiếm, hỗ trợ bị lừa để tắt MFA.
- **Đăng ký yếu tố trái phép:** một phiên bị chiếm được dùng để thêm passkey/seed của attacker.
- **Lộ dữ liệu định danh và theo dõi:** thu thập quá mức IP, vị trí, device fingerprint hoặc sinh trắc học.
- **Khóa người dùng hợp lệ:** thiết bị mất, công nghệ trợ năng không tương thích, kết nối yếu hoặc chính sách ép một loại thiết bị.

Câu hỏi chính sách cần trả lời:

1. Tài khoản và hành động cần **mức bảo đảm** nào?
2. Có bắt buộc **phương thức chống phishing** không?
3. Tần suất xác thực lại nào là hợp lý và bằng chứng phải mới đến mức nào?
4. Nếu phương thức chính không sử dụng được, **phương án thay thế đạt bảo đảm tương đương** là gì?
5. Nếu có rủi ro cao, hệ thống nên **step-up, hạn chế, trì hoãn hay từ chối**, thay vì chỉ hỏi thêm một mã?

**Đặt mức bảo vệ tối thiểu trước, rồi giảm ma sát bên trong ranh giới đó.** Đặc biệt với tài khoản đặc quyền, chỉ số IP “tin cậy” hoặc tỷ lệ hoàn tất thấp không phải lý do tự cho phép OTP yếu nếu chính sách yêu cầu phương thức chống phishing.

## 3. Xem toàn bộ hành trình, không chỉ màn hình đăng nhập

Trải nghiệm MFA gồm nhiều thời điểm liên kết:

~~~mermaid
flowchart LR
    A[Đăng ký yếu tố] --> B[Đăng nhập bình thường]
    B --> C[Step-up khi nhạy cảm]
    C --> D[Đổi thiết bị / thay yếu tố]
    D --> E[Khôi phục khi mất quyền]
    E --> A
    B --> F[Xử lý lỗi và hỗ trợ]
    F --> E
~~~

| Thời điểm | Mục tiêu của người dùng | Ranh giới bảo mật cần giữ |
| --- | --- | --- |
| **Enrollment** | Thêm authenticator nhanh và đúng | Người thêm yếu tố phải có quyền; thông tin cấp phát không lộ |
| **Đăng nhập** | Truy cập an toàn, ít thao tác | Xác minh đúng credential, MFA và tạo phiên phù hợp |
| **Step-up** | Hoàn tất hành động nhạy cảm | Bằng chứng đủ mạnh, đủ mới, đúng tài khoản và mục đích |
| **Thay thiết bị** | Không mất khả năng truy cập | Thu hồi thiết bị cũ nếu không còn tin cậy; không sao chép seed qua kênh hỗ trợ |
| **Khôi phục** | Lấy lại quyền khi mất yếu tố | Xác minh quyền recovery, không tạo đường vòng dễ bị lừa |
| **Hỗ trợ/lỗi** | Biết vấn đề và cách xử lý | Không yêu cầu tiết lộ OTP, seed, private key hoặc recovery code |

Một hệ thống có luồng đăng nhập nhanh nhưng **khó thay thiết bị đến mức phải gửi QR qua chat** vẫn có trải nghiệm kém và làm suy yếu bảo mật.

### Đo thời gian đến quyền truy cập an toàn

Không chỉ đếm số giây từ khi bấm nút đăng nhập tới trang chủ. Cần xét **người dùng có thiết lập được phương thức tin cậy, hoàn thành thao tác và có thể khôi phục an toàn khi xảy ra sự cố hay không**.

## 4. So sánh phương thức MFA theo ba mục tiêu

Không có một phương thức phù hợp mọi người và mọi tình huống. Bảng sau nêu **đặc điểm điển hình**, không phải xếp hạng tuyệt đối cho mọi triển khai.

| Phương thức | Trải nghiệm | Bảo vệ | Quyền riêng tư/tiếp cận |
| --- | --- | --- | --- |
| **Passkey/WebAuthn với user verification phù hợp** | Thường ít bước; hỗ trợ thiết bị và hệ điều hành tương thích | Chữ ký gắn với dịch vụ, chống nhiều kiểu phishing; kiểm đúng origin/RP ID/challenge | Có thể dùng PIN/sinh trắc cục bộ; cần hỗ trợ nhiều thiết bị và cách thay thế |
| **Khóa FIDO rời** | Cần mang khóa, kết nối/chạm/xác minh | Chống phishing tốt khi chính sách và verifier đúng | Giải pháp cho người không muốn dùng smartphone; cần lựa chọn thiết bị/đầu nối và phương án dự phòng |
| **TOTP trong ứng dụng** | Phải mở ứng dụng, đọc/dán mã; có thể dùng offline | Tốt hơn chỉ mật khẩu, nhưng mã nhập tay có thể bị phishing relay | Có thể khó khi chuyển ứng dụng, thị lực/hạn thao tác; seed cần bảo vệ |
| **Push approval** | Một thao tác trên thiết bị khác | Dễ bị fatigue; number matching giảm nhấn nhầm nhưng không tự chống phishing | Phụ thuộc thông báo, kết nối, tương tác; tránh hiển thị dữ liệu nhạy cảm trên màn hình khóa |
| **SMS OTP** | Dễ tiếp cận một số người dùng | Rủi ro SIM swap, chuyển hướng và chuyển tiếp mã | Không cần smartphone nhưng cần số/sóng; có chi phí, rủi ro thay số và lộ nội dung |
| **Email OTP** | Có thể dùng trên nhiều thiết bị | Phụ thuộc bảo mật mailbox; không mặc nhiên là yếu tố độc lập | Có thể thuận tiện nhưng thêm rủi ro khi email cũng là kênh recovery |
| **Mã khôi phục một lần** | Dự phòng khi mất yếu tố | Có giá trị như bí mật dự phòng, phải giới hạn dùng | Cần hướng dẫn lưu an toàn, có phương án tiếp cận và thay thế |
| **Tái nhập mật khẩu** | Quen thuộc nhưng mất công | Không tự tạo yếu tố thứ hai; dễ phishing | Hỗ trợ password manager/paste tốt hơn ép ghi nhớ |

**Điểm khác biệt:** passkey/WebAuthn có cơ chế mật mã khóa công khai gắn với dịch vụ; TOTP/SMS là giá trị mà người dùng có thể đọc rồi bị lừa nhập vào trang giả. Không tuyên bố number matching hoặc OTP theo giao dịch mặc nhiên ngang mức **phishing-resistant authentication**.

### MFA không chỉ là “hai lần hỏi”

Hai thao tác cùng dựa vào **một bí mật hoặc một kênh bị chiếm** có thể thiếu tính độc lập. Ví dụ mã OTP gửi tới hộp thư đang mở trong cùng phiên bị chiếm chưa chắc tạo ra một yếu tố sở hữu độc lập. Mức bảo đảm phải được đánh giá **theo phương thức và mô hình rủi ro**, không cộng số bước.

## 5. Thiết kế passkey thuận tiện mà không che giấu rủi ro

Passkey có thể giảm nhu cầu nhớ mật khẩu và nhập mã. Nhưng một luồng thiếu giải thích có thể gây nhầm lẫn khi người dùng thấy yêu cầu dùng **PIN hoặc vân tay của thiết bị**.

### Nội dung cần giải thích rõ

- Người dùng đang **tạo** hay **dùng** passkey, cho tài khoản/dịch vụ nào.
- PIN hoặc sinh trắc học thường được **kiểm tra cục bộ bởi authenticator**; website WebAuthn thông thường không nhận vân tay thô.
- Passkey có thể **được đồng bộ hoặc gắn với thiết bị**, tùy hệ sinh thái và chính sách; không tuyên bố mọi passkey chỉ ở một điện thoại.
- Đăng ký thêm passkey là **thay đổi bảo mật quan trọng** cần xác minh quyền thực hiện.
- Cách **đặt tên, xem, thu hồi** từng credential và xử lý khi mất thiết bị.
- Có phương án phù hợp khi người dùng không có sinh trắc học, không dùng điện thoại hoặc muốn khóa phần cứng.

### Những lỗi UX cần tránh

1. Chỉ hiện “Không thành công” khi người dùng hủy hộp thoại của trình duyệt.
2. Hiểu việc người dùng hủy là “có dấu hiệu tấn công” và khóa tài khoản ngay.
3. Không phân biệt **tạo credential mới** với **đăng nhập bằng credential hiện có**.
4. Không giải thích passkey ở thiết bị khác/thiết bị gần đó và phương thức dự phòng.
5. Yêu cầu người dùng cung cấp ảnh vân tay cho dịch vụ hỗ trợ để “sửa passkey”.
6. Không thông báo khi một passkey mới được thêm/xóa.
7. Không có cách quản lý credential bị mất hoặc lưu trong hệ sinh thái đồng bộ.

**Độ tiện lợi không được dựa vào việc bỏ kiểm chứng verifier**: server vẫn phải xác minh chữ ký, challenge, origin, RP ID hash, tài khoản và các cờ như user verification theo chính sách.

## 6. OTP, push và những ma sát có thể loại bỏ

### Nhập OTP

Một form OTP có thể giảm lỗi mà không làm giảm yêu cầu kiểm tra ở server bằng cách:

- Cho phép **dán mã** từ trình quản lý hoặc ứng dụng xác thực.
- Sử dụng **autocomplete/one-time-code** ở môi trường hỗ trợ, cân nhắc rủi ro đi kèm.
- Có nhãn rõ **mã được gửi tới kênh nào** nhưng che bớt thông tin cá nhân.
- Giữ giao diện tương thích **bàn phím, trình đọc màn hình và autofill**.
- Không tự xóa toàn bộ form khi người dùng nhập thiếu một chữ số.
- Thông báo mã **hết hạn, sai hoặc đã dùng** theo cách đủ hữu ích mà không làm lộ thông tin về tài khoản.
- Có nút **gửi lại** với giới hạn phù hợp, không tạo vô hạn mã đang hoạt động.
- Hiển thị lựa chọn **phương thức khác** nếu kênh SMS/push không khả dụng.

**Cho phép dán OTP không phải cho phép bỏ kiểm OTP.** Verifier vẫn cần kiểm tuổi mã, giới hạn thử, chính sách chống dùng lại và ràng buộc phiên/ngữ cảnh.

### Push

- Hiển thị **yêu cầu từ đâu và làm gì**, không chỉ hai nút Approve/Deny.
- Có lựa chọn **“Không phải tôi”**, từ chối và thông báo sự kiện lạ.
- Tránh push liên tiếp khi người dùng đã từ chối; có rate limiting và giám sát.
- Với hành động nhạy cảm, hiển thị **nội dung cần xác nhận** nếu cơ chế được thiết kế để phê duyệt giao dịch.
- Không coi “đã bấm Approve” là bằng chứng người dùng đọc đúng nội dung nếu thiết kế không ràng buộc dữ liệu.

**Đừng đánh đổi an toàn bằng cách tự động chấp nhận push hoặc kéo dài thời gian mã vô điều kiện**. Nên cải thiện UX trong giới hạn an toàn của từng loại bằng chứng.

## 7. Khả năng tiếp cận là yêu cầu chất lượng, không phải ngoại lệ bảo mật

**Accessibility (khả năng tiếp cận)** là thiết kế để người có khác biệt về thị giác, thính giác, vận động, nhận thức, ngôn ngữ và điều kiện thiết bị có thể sử dụng luồng xác thực.

Các tiêu chí tiếp cận web như **WCAG 2.2**, đặc biệt nhóm yêu cầu **Accessible Authentication**, khuyến khích tránh ép người dùng hoàn thành các bài kiểm tra chức năng nhận thức nếu không có phương án thay thế hoặc hỗ trợ thích hợp. Đây là hướng dẫn thiết kế; việc đánh giá tuân thủ cụ thể phải theo **tiêu chí và mức WCAG áp dụng**, không chỉ gắn nhãn “có hỗ trợ trợ năng”.

### Các nguyên tắc có thể kiểm chứng

| Nhu cầu | Rào cản thường gặp | Thiết kế tốt hơn |
| --- | --- | --- |
| **Thị giác hạn chế** | QR không có hướng dẫn hoặc OTP hiển thị khó đọc | Hỗ trợ phương thức thay thế, nhãn rõ, tương thích screen reader |
| **Hạn chế vận động** | Nhiều ô OTP nhỏ, tự chuyển focus, giới hạn thời gian ngắn | Một trường nhập có cấu trúc rõ, dán/autofill, điều hướng bàn phím |
| **Khó ghi nhớ/đọc mã** | Bắt nhớ chuỗi ký tự rồi chuyển ứng dụng | Password manager, copy/paste, passkey hoặc cách khác đạt policy |
| **Khiếm thính** | Xác minh chỉ qua cuộc gọi thoại | Có phương thức không dựa vào nghe |
| **Không dùng smartphone** | Bắt buộc quét QR hoặc xác nhận ứng dụng điện thoại | Khóa bảo mật, phương án tương đương hoặc quy trình được duyệt |
| **Kết nối yếu/không có sóng** | SMS/push không tới kịp | Phương án không cần kết nối cùng kiểu, ví dụ TOTP hoặc khóa FIDO khi phù hợp |
| **Thiết bị dùng chung** | “Remember me” làm lộ tài khoản | Không ép ghi nhớ thiết bị, có đăng xuất rõ và session hợp lý |
| **Thời gian thao tác dài hơn** | Mã hết hạn hoặc session timeout mà không báo | Cảnh báo rõ, cho bắt đầu lại an toàn và thời hạn được thiết kế phù hợp |

**Không có “một phương thức cho tất cả”.** Một passkey với sinh trắc học có thể thuận tiện cho người này nhưng khó dùng với người khác; một khóa bảo mật hữu ích cho người không có smartphone nhưng thiết bị/đầu nối của họ có thể không hỗ trợ. Cần **nhiều con đường có mức bảo đảm phù hợp**, thay vì yêu cầu một nhóm người chấp nhận phương thức yếu.

## 8. Xác thực không nên biến thành bài kiểm tra trí nhớ

Một số lỗi UX không làm tăng bảo vệ chống tấn công mà chỉ tạo rào cản:

- Chặn dán mật khẩu hoặc OTP.
- Buộc người dùng nhớ rồi gõ một mã dài từ ứng dụng khác.
- Dùng CAPTCHA phụ thuộc hoàn toàn vào nhận diện hình ảnh/âm thanh mà không có cách thay thế thích hợp.
- Hiển thị câu hỏi bí mật dựa trên thông tin cá nhân công khai như cách recovery chính.
- Đòi nhận dạng một đối tượng chỉ bằng màu sắc hoặc cử chỉ không có phương án khác.
- Thiết lập thời hạn quá ngắn cho thao tác thủ công nhưng không có cách gia hạn hoặc bắt đầu lại rõ ràng.

**Cho phép password manager, paste và autofill** thường giúp giảm phụ thuộc vào trí nhớ và lỗi nhập. Cần đánh giá mọi autofill theo ranh giới ứng dụng, nhưng việc chặn những hỗ trợ đó **không mặc nhiên chống phishing tốt hơn**.

### Phân biệt thời hạn của bằng chứng và thời gian giao diện

TOTP có thời gian hiệu lực theo thuật toán và chính sách verifier. **Không nhất thiết phải kéo dài cửa sổ OTP** để hỗ trợ người dùng thao tác chậm hơn. Có thể:

1. Cung cấp **passkey/khóa FIDO** hoặc phương thức phù hợp khác.
2. Hỗ trợ **dán hoặc autofill mã**.
3. Cho bắt đầu một **challenge mới** khi hết hạn, với thông báo dễ hiểu.
4. Giữ dữ liệu biểu mẫu không nhạy cảm nếu xác minh lại thất bại.
5. Quản lý session timeout và cảnh báo thời gian một cách tiếp cận được, không bỏ giới hạn an toàn.

Như vậy, **khả năng tiếp cận và giới hạn bảo mật** có thể được thiết kế cùng nhau.

## 9. Bàn phím, trình đọc màn hình và lỗi biểu mẫu

Giao diện MFA phải có thể vận hành **không cần chuột**, phù hợp với trình đọc màn hình và công nghệ hỗ trợ được sử dụng thực tế.

Các kiểm soát hữu ích:

- Trường nhập có **nhãn mô tả rõ**: “Mã xác thực sáu chữ số”, không chỉ placeholder.
- Thứ tự focus hợp lý; không tự di chuyển focus gây mất kiểm soát.
- Thông báo lỗi có liên kết ngữ nghĩa với trường và được công bố phù hợp cho công nghệ hỗ trợ.
- Không dùng **màu đỏ đơn độc** để báo mã sai hoặc hết hạn.
- Nút hiện/ẩn mật khẩu, gửi lại mã, chuyển phương thức và hủy có **tên dễ hiểu**.
- Các thành phần có khả năng kích hoạt bằng **bàn phím**, không dựa chỉ vào kéo/thả hoặc thao tác vuốt.
- Khi nhập sai, không xóa những dữ liệu không nhạy cảm mà người dùng đã điền.
- Khi thay màn hình MFA, focus chuyển đến tiêu đề/trạng thái theo cách có thể hiểu được.
- Trên màn hình nhỏ/phóng to, nội dung không bị che hoặc buộc cuộn ngang không cần thiết.

**Kiểm thử với người dùng và công nghệ trợ năng thật** quan trọng hơn việc chỉ chạy công cụ kiểm tra tự động. Công cụ tự động có thể tìm một số lỗi nhãn/contrast, nhưng không chứng minh trải nghiệm nhập mã, chuyển thiết bị hoặc khôi phục thực sự dùng được.

## 10. Đa dạng ngôn ngữ, thiết bị và môi trường sử dụng

Một hệ thống MFA có thể phục vụ người dùng với:

- Ngôn ngữ giao diện và định dạng số/ngày khác nhau.
- Điện thoại đơn giản, smartphone cũ, máy tính công cộng hoặc thiết bị quản lý doanh nghiệp.
- Mạng di động không ổn định, không có roaming hoặc bị gián đoạn.
- Nhiều thiết bị cùng dùng chung một số liên hệ trong gia đình.
- Hạn chế tài chính khi mua khóa bảo mật hoặc thiết bị mới.
- Không thể tiếp cận kênh hỗ trợ vào thời điểm cần khôi phục.

### Nguyên tắc thiết kế

**Thứ nhất:** tránh chỉ hỗ trợ một nền tảng nếu chính sách không bắt buộc. Cần thông báo **thiết bị/phương thức được hỗ trợ và yêu cầu thực tế** trước khi người dùng bắt đầu.

**Thứ hai:** khi lựa chọn phương thức thay thế, đánh giá **mức bảo đảm tương đương**, không tự hạ yêu cầu thành “chỉ cần SMS” cho mọi nhóm không dùng passkey.

**Thứ ba:** ngôn ngữ thông báo nên mô tả **đúng hành động**. Chẳng hạn “Dùng khóa bảo mật để xác minh việc thay đổi email” rõ hơn “Lỗi AAL” hoặc “Hãy hoàn tất xác thực”.

**Thứ tư:** thiết kế quy trình hỗ trợ và recovery có thể sử dụng qua kênh hợp lệ khi thiết bị chính bị mất, không buộc người dùng **cung cấp OTP hoặc QR seed cho nhân viên hỗ trợ**.

## 11. Giảm thu thập dữ liệu trong MFA và risk-based authentication

Phương thức MFA và các hệ thống đánh giá rủi ro có thể xử lý dữ liệu về thiết bị, mạng, tài khoản, lịch sử đăng nhập và hành vi. Thu nhiều dữ liệu hơn **không đồng nghĩa an toàn hơn**.

| Loại dữ liệu | Có thể phục vụ mục đích gì? | Giới hạn cần xét |
| --- | --- | --- |
| **IP/mạng** | Phát hiện thay đổi kết nối, abuse, bất thường | NAT, VPN, mạng di động; không là yếu tố MFA |
| **Vị trí gần đúng** | Gợi ý đăng nhập bất thường | Có thể sai; tránh thu GPS chính xác khi không cần |
| **Device token / remembered device** | Giảm hỏi lại trong phạm vi chính sách | Có thể bị sao chép, mất hoặc dùng chung |
| **Device fingerprint** | Phân biệt rủi ro trong một số mô hình | Có nguy cơ theo dõi, độ bền không ổn định, nhầm người |
| **Hành vi đăng nhập** | Phát hiện thử đăng nhập hàng loạt hoặc tấn công | Có sai số và có thể gây false positive |
| **Thông tin authenticator** | Kiểm credential, trạng thái và yêu cầu bảo đảm | Chỉ lưu metadata cần thiết; bảo vệ seed/credential |
| **Sinh trắc học cục bộ của passkey** | Authenticator xác minh người dùng trên thiết bị | RP WebAuthn thông thường **không cần thu ảnh/vân tay thô** |
| **Log xác thực** | Điều tra, chống gian lận, phát hiện bypass | Không ghi OTP, seed, session cookie, token thô |

### Nguyên tắc giảm thiểu dữ liệu

1. **Mục đích rõ:** thu dữ liệu vì một kiểm soát xác thực/rủi ro cụ thể.
2. **Tối thiểu cần thiết:** không lấy GPS chính xác chỉ để biết có thay đổi quốc gia đăng nhập.
3. **Giới hạn truy cập:** chỉ hệ thống/nhân sự cần thiết xem được dữ liệu.
4. **Thời hạn lưu phù hợp:** không giữ lâu vô hạn vì “có thể hữu ích”.
5. **Tách mục đích:** dữ liệu chống gian lận không mặc nhiên được dùng để quảng cáo hoặc theo dõi ngoài dự kiến.
6. **Minh bạch:** giải thích dữ liệu nào được xử lý và lý do, theo yêu cầu quy định áp dụng.
7. **Đánh giá tác động:** có thể có sai lệch hoặc ảnh hưởng không tương xứng đến nhóm người dùng nào?

**Quyền riêng tư không chỉ là mã hóa dữ liệu.** Một hệ thống có thể mã hóa log rất tốt nhưng vẫn thu thập định danh và dấu vân tay thiết bị vượt mức cần thiết.

## 12. Sinh trắc học: tránh hiểu sai về dữ liệu website nhận

Trong trải nghiệm passkey, người dùng thường thấy lời nhắc **vân tay, nhận diện khuôn mặt hoặc PIN** của thiết bị.

Với mô hình **WebAuthn thông thường**, authenticator thực hiện user verification và tạo **chữ ký bằng khóa riêng**. RP nhận kết quả giao thức để kiểm tra, bao gồm những cờ xác thực liên quan, **không phải mẫu vân tay hoặc ảnh khuôn mặt thô**.

Tuy nhiên cần tránh suy diễn quá rộng:

- Một ứng dụng khác có thể dùng **nhận diện sinh trắc học từ xa** và tự thu dữ liệu; đó không phải mặc định của WebAuthn.
- Thiết bị/hệ điều hành có quy trình quản lý sinh trắc riêng; cần đánh giá bảo mật và quyền riêng tư của môi trường đó.
- **Attestation** và metadata authenticator có thể làm tăng khả năng nhận diện thiết bị/loại thiết bị trong những triển khai cụ thể; chỉ thu và lưu khi chính sách thật sự cần.
- Sinh trắc học **không phải bí mật có thể thay đổi tùy ý** như một mật khẩu; tránh thu thêm mẫu riêng chỉ để “kiểm tra lại” passkey.

### Cách giải thích trong sản phẩm

> “Bạn có thể dùng PIN hoặc cách mở khóa trên thiết bị để xác minh. Dịch vụ sử dụng kết quả xác thực bằng khóa mật mã; chúng tôi không yêu cầu bạn gửi ảnh vân tay qua biểu mẫu.”

Lời giải thích phải **đúng với kiến trúc thực tế**, không được cam kết “không có dữ liệu nào được xử lý” nếu hệ thống thực tế còn thu log thiết bị hoặc rủi ro.

## 13. MFA thích ứng: dùng tín hiệu rủi ro nhưng đừng biến chúng thành yếu tố

**Adaptive/risk-based authentication** điều chỉnh yêu cầu xác minh theo hành động và ngữ cảnh, ví dụ một phiên mới trên thiết bị chưa được biết đến có thể cần kiểm tra mạnh hơn.

Một chính sách khái niệm:

~~~text
Nếu hành động = xem nội dung thông thường:
    cần phiên hợp lệ và quyền tương ứng

Nếu hành động = thay kênh khôi phục / tắt MFA / cấp đặc quyền:
    cần mức bảo đảm tối thiểu của hành động
    cần step-up đủ mới khi chính sách yêu cầu

Nếu phát hiện rủi ro cao:
    yêu cầu xác minh bổ sung, hạn chế hoặc từ chối
    không giả định rằng một OTP đúng sẽ xóa mọi rủi ro

Nếu tín hiệu rủi ro bị thiếu:
    không tự động bỏ yêu cầu bảo mật tối thiểu
~~~

Đây là **mô hình chính sách tổng quát**, không phải đoạn mã thực thi.

### Rủi ro của chính hệ thống chấm điểm

- **IP/VPN:** người du lịch hoặc dùng mạng doanh nghiệp có thể đổi địa chỉ mà không gian lận.
- **Vị trí:** dữ liệu gần đúng có thể thiếu chính xác, đặc biệt qua mobile network/VPN.
- **Device fingerprint:** thay trình duyệt, cập nhật hệ điều hành hoặc tính năng hỗ trợ riêng tư có thể bị hiểu là thiết bị lạ.
- **Hành vi:** thời gian thao tác chậm hơn do công nghệ hỗ trợ không nên mặc định bị coi đáng ngờ.
- **Thiếu dữ liệu:** người dùng từ chối quyền vị trí hoặc chặn tracking không nên tự bị coi là attacker.

**Risk signals là tín hiệu, không phải bằng chứng xác thực độc lập.** Hệ thống cần có cách xử lý **false positive, quyền riêng tư và phương án xác minh thay thế** khi thuật toán gây chặn nhầm.

### Kiểm soát tác động không cân xứng

Đánh giá tỷ lệ thất bại, yêu cầu step-up và recovery giữa **những loại thiết bị, kết nối, phương thức và tình huống sử dụng**, đồng thời tránh thu thập dữ liệu nhạy cảm chỉ để phân nhóm. Nếu cần phân tích tác động theo nhóm, phải có mục đích rõ và bảo vệ dữ liệu tương ứng.

## 14. “Ghi nhớ thiết bị” có thể hữu ích nhưng không phải MFA

Tính năng **Remember this device** có thể giảm số lần hỏi MFA trên thiết bị cá nhân. Nó thường dựa vào **cookie, token hoặc trạng thái thiết bị** có thể được lưu lâu hơn một lượt đăng nhập.

Các rủi ro:

- Cookie/token có thể bị đánh cắp hoặc sao chép.
- Thiết bị có thể bị bán, mất hoặc dùng chung.
- Người dùng có thể quên mình đã đánh dấu tin cậy ở máy công cộng.
- Thu thập fingerprint để nhận diện thiết bị có thể xâm phạm quyền riêng tư.

### Thiết kế phù hợp

- Chỉ cho ghi nhớ khi **đã hoàn thành xác thực đủ mức**.
- Không tự bật mặc định trên thiết bị dùng chung; lựa chọn phải có ý nghĩa.
- Có **thời hạn, phạm vi và khả năng thu hồi** từng thiết bị/phiên tin cậy.
- Khi thay mật khẩu, mất thiết bị hoặc nghi chiếm tài khoản, xem xét **vô hiệu trạng thái tin cậy liên quan**.
- Với thao tác nhạy cảm, vẫn **step-up theo mức bảo đảm bắt buộc**, kể cả khi thiết bị được ghi nhớ.
- Giải thích ngắn gọn lợi ích và rủi ro của tính năng, không ép người dùng bật.

**Thiết bị quen thuộc và vị trí quen thuộc không tự là nhóm yếu tố kiến thức/sở hữu/sinh trắc học.** Chúng có thể hỗ trợ phân tích rủi ro, nhưng không được đếm thành một yếu tố MFA chỉ vì người dùng bấm “Nhớ tôi”.

## 15. Step-up đúng thời điểm: ít hỏi lại nhưng không duyệt mù quáng

Thay vì bắt MFA sau mọi click, hệ thống nên xác định các **điểm có tác động bảo mật cao**:

- Thay email/số khôi phục.
- Thêm hoặc xóa authenticator.
- Đổi mật khẩu khi chính sách yêu cầu xác minh mới.
- Cấp quyền quản trị, tạo token đặc quyền.
- Chuyển tiền hoặc thay người nhận.
- Xuất/xóa dữ liệu nhạy cảm.

**Step-up** có thể yêu cầu authenticator mạnh hơn hoặc bằng chứng mới hơn. Nhưng **xác nhận giao dịch** là một nhu cầu bổ sung: người dùng cần biết **đúng hành động và nội dung** sắp được thực hiện.

~~~mermaid
flowchart TD
    A[Phiên đang hoạt động] --> B[Yêu cầu hành động]
    B --> C[Kiểm quyền và mức bảo đảm hiện tại]
    C --> D{Đủ mạnh và đủ mới?}
    D -- Không --> E[Step-up bằng phương thức phù hợp]
    E --> F{Thành công?}
    F -- Không --> G[Từ chối / phục hồi an toàn]
    F -- Có --> H[Hiển thị nội dung nhạy cảm cần xác nhận]
    D -- Có --> H
    H --> I[Kiểm lại nội dung, phiên, quyền]
    I --> J[Thực thi đúng hành động một lần]
~~~

**Độ mới xác thực** không có một con số phù hợp mọi ứng dụng. Hạn thời gian và tần suất nên gắn với rủi ro, policy và khả năng sử dụng. Nếu một lần step-up còn hợp lệ trong phạm vi được duyệt, có thể tránh hỏi lặp không cần thiết.

**Không dùng kết quả MFA chung chung** để phê duyệt một giao dịch có người nhận/số tiền khác với giao dịch người dùng đã xem.

## 16. Khôi phục tài khoản phải dễ tiếp cận nhưng không yếu hơn lối chính

Khôi phục thường là khâu gây ma sát lớn nhất: người dùng mất điện thoại, thay số, bị khóa email, không nhận push hoặc không thể sử dụng sinh trắc học.

Một giải pháp bền vững gồm:

1. **Khuyến khích đăng ký phương án dự phòng** trước khi có sự cố: khóa dự phòng, credential thứ hai, recovery codes được bảo vệ.
2. Hiển thị **cách lấy lại quyền truy cập** từ giao diện đăng nhập mà không làm lộ tài khoản có tồn tại hay không.
3. Khi người dùng mất yếu tố, có **quy trình xác minh quyền recovery riêng**, không chỉ kiểm thông tin cá nhân dễ tìm trên mạng.
4. Không ép người dùng tiết lộ OTP, seed QR hoặc recovery code cho nhân viên hỗ trợ.
5. Khi thay authenticator, **thu hồi phương thức cũ không còn tin cậy** và các phiên/token liên quan theo rủi ro.
6. Gửi thông báo bảo mật qua các **kênh có căn cứ tin cậy**, đặc biệt khi đổi thông tin khôi phục.
7. Với trường hợp rủi ro cao, có thể cần **thời gian chờ, duyệt độc lập hoặc hạn chế quyền tạm thời**.
8. Có giải pháp cho người **không còn thiết bị/kênh chính** mà không coi điều này là lý do tắt mọi kiểm tra.

### Hạn chế đường vòng

Nếu tài khoản đặc quyền dùng FIDO2 để đăng nhập nhưng có thể **tắt FIDO qua câu hỏi bí mật đơn giản**, attacker sẽ chọn recovery. Thiết kế khả năng tiếp cận không có nghĩa phải cung cấp một nhánh yếu không giám sát.

**Phương án dự phòng có thể khác về thao tác nhưng phải đạt yêu cầu bảo đảm phù hợp**, hoặc được xem như một quy trình ngoại lệ rủi ro cao với các lớp kiểm soát bổ sung.

## 17. Thông điệp lỗi: rõ ràng cho người dùng, không tiết lộ quá mức

Mục tiêu của thông điệp là giúp người dùng **biết phải làm gì tiếp theo** mà không tiết lộ thông tin hỗ trợ attacker.

| Tình huống | Thông điệp theo hướng sử dụng | Kiểm soát cần giữ |
| --- | --- | --- |
| OTP hết hạn | “Mã này đã hết hiệu lực. Hãy lấy mã mới hoặc chọn phương thức khác.” | Không nhận lại mã cũ |
| OTP sai | “Chưa xác minh được mã. Kiểm tra lại hoặc thử phương thức khác.” | Rate limiting, tránh tiết lộ quá mức |
| Push không tới | “Không nhận được yêu cầu? Kiểm tra kết nối hoặc dùng phương thức đã đăng ký khác.” | Không auto-approve hoặc gửi vô hạn |
| Người dùng hủy WebAuthn | “Bạn đã hủy xác minh. Có thể thử lại hoặc chọn cách khác.” | Không cấp phiên khi chưa xác minh |
| Không đủ mức bảo đảm | “Hành động này cần xác minh bổ sung.” | Server cưỡng chế step-up, không chỉ UI |
| Mất authenticator | “Chọn phương thức dự phòng hoặc bắt đầu khôi phục tài khoản.” | Recovery được bảo vệ |
| Phiên hết hạn | “Phiên đã hết hạn. Vui lòng đăng nhập lại.” | Không tự tiếp tục phiên cũ trái chính sách |
| Bị hạn chế do rủi ro | “Không thể hoàn tất yêu cầu lúc này. Hãy dùng kênh hỗ trợ chính thức.” | Tránh công bố các quy tắc phát hiện có thể bị lạm dụng |

**Không sử dụng thông điệp lỗi để gây áp lực** như “Nhập mã ngay nếu không sẽ mất tài khoản”. Kẻ tấn công có thể sao chép kiểu ngôn ngữ đó để lừa đảo.

### Khác biệt giữa nhập sai và không đủ quyền

MFA thành công chứng minh danh tính ở một mức nào đó, **không tự cấp quyền** xem dữ liệu của tài khoản khác hay nâng vai trò. Thông báo nên tránh đánh đồng “xác thực thất bại” với “không được phép thực hiện hành động”.

## 18. Bảo vệ từ phía server, không để UX điều khiển chính sách

Tối ưu trải nghiệm phải xảy ra **bên trong cơ chế cưỡng chế server-side**.

Những kiểm tra không được bỏ:

- Bằng chứng MFA hợp lệ, đúng **account/credential/session**, còn hạn và không bị thu hồi.
- Với WebAuthn: chữ ký, challenge, origin, RP ID và user verification theo policy.
- Với OTP: giới hạn thử, chống dùng lại mã và quản lý bí mật/cửa sổ thời gian phù hợp.
- Khi nâng mức: phiên/tokens được cấp hoặc cập nhật an toàn, không để phiên chưa MFA có quyền sau MFA.
- Khi đổi bảo mật/recovery: quyền thực hiện thay đổi phải được kiểm chứng.
- Khi giao dịch: kiểm đúng **người nhận, giá trị và hành động đã xác nhận**, không dùng MFA success thay transaction binding.
- Với API và app mobile: bảo vệ không chỉ bằng việc “ẩn nút” trên UI.
- Đối với khôi phục: giới hạn quyền của recovery session và vô hiệu yếu tố/phiên liên quan.

### Ví dụ anti-pattern

~~~text
Frontend:
    if otpInput.length == 6:
        showProtectedScreen()

Backend:
    không kiểm MFA của session
~~~

Đó chỉ là **điều khiển hiển thị**, không phải bảo mật. Client có thể bị thay đổi hoặc request được gửi trực tiếp.

### Cách đúng ở mức khái niệm

~~~text
Server:
    require session còn hiệu lực
    require MFA/assurance đáp ứng endpoint
    require user được phép truy cập tài nguyên
    nếu hành động nhạy cảm:
        require step-up còn mới và phù hợp
        require approval gắn với hành động khi policy cần
    nếu đủ:
        thực thi; nếu không: từ chối
~~~

Các ví dụ là **pseudocode ngôn ngữ trung lập**, không phải đoạn mã để triển khai nguyên xi.

## 19. Đo đồng thời bảo mật, ma sát và quyền riêng tư

Không thể kết luận một thiết kế tốt chỉ từ **tỷ lệ hoàn tất MFA**. Cần bộ chỉ số cân bằng.

| Trục | Chỉ số có ích | Điều không được suy diễn |
| --- | --- | --- |
| **Trải nghiệm** | Tỷ lệ hoàn tất enrollment, thời gian đăng nhập, số lần thử, tỷ lệ hủy có chủ đích | Hoàn tất nhanh không tự chứng minh an toàn |
| **Tiếp cận** | Lỗi theo loại phương thức/thiết bị, tỷ lệ chuyển phương án, phản hồi công nghệ trợ năng | Nhóm có tỷ lệ lỗi cao không tự đáng ngờ |
| **Bảo mật** | Phishing-related incidents, yêu cầu step-up bất thường, MFA bypass, takeover, false accept | Ít alert không có nghĩa không có tấn công |
| **Tính sẵn sàng** | SMS/push delivery, retry, sự cố IdP, thời gian khôi phục | Tăng timeout không phải biện pháp duy nhất |
| **Khôi phục** | Recovery completion, thời gian khôi phục, hỗ trợ thủ công, tài khoản bị khóa oan | Tỷ lệ phục hồi cao không bảo đảm recovery khó bị lạm dụng |
| **Quyền riêng tư** | Loại dữ liệu được thu, quyền xem log, retention, yêu cầu xóa, sự cố rò dữ liệu | Có consent/banner không chứng minh thu dữ liệu hợp lý |
| **Chất lượng rủi ro** | False positive/negative, tỷ lệ step-up theo bối cảnh, khiếu nại | Risk score không phải bản án về người dùng |

### Ví dụ hai thay đổi chính sách

**Thay đổi A:** chuyển từ TOTP nhập tay sang passkey cho người dùng tương thích.

Kỳ vọng: giảm chuyển ứng dụng và nhập sai; nâng khả năng chống phishing. Nhưng phải kiểm **khả năng dùng bằng công nghệ trợ năng, thiết bị cũ và đường khôi phục**.

**Thay đổi B:** cho “bỏ hỏi MFA vĩnh viễn trên thiết bị quen”.

Kỳ vọng: giảm bước đăng nhập nhưng có thể tăng rủi ro token bị đánh cắp, máy dùng chung và chiếm tài khoản. Không nên đánh giá chỉ từ tỷ lệ hoàn tất.

### Thu thập số liệu mà không cần lưu bí mật

Có thể ghi **event type, thời điểm, phương thức, trạng thái, mã lỗi đã chuẩn hóa và pseudonymous correlation ID** với quyền truy cập phù hợp. Không cần log **OTP, seed TOTP, private key, raw access/refresh token, session cookie hoặc ảnh sinh trắc học**.

## 20. Ma trận kiểm thử trải nghiệm và an toàn

Kiểm thử trên **tài khoản, thiết bị và môi trường được cho phép**; sử dụng dữ liệu thử, không thu mã hoặc thông tin nhạy cảm của người dùng thật.

| Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Đăng nhập** | Dùng passkey hợp lệ trên thiết bị hỗ trợ | Truy cập đúng tài khoản, verifier kiểm đủ chính sách |
| **Phương thức khác** | Không có smartphone | Có đường được duyệt đạt mức bảo đảm phù hợp |
| **Bàn phím** | Chỉ dùng bàn phím để nhập OTP/chuyển phương thức | Hoàn tất được, focus hợp lý |
| **Screen reader** | Đọc nhãn và lỗi OTP | Nghe đúng trường, trạng thái và bước tiếp theo |
| **Cognitive support** | Dán mã hoặc dùng password manager | Không bị chặn vô lý; server vẫn xác minh thật |
| **Thị giác** | Phóng to màn hình, contrast khác biệt | Không mất nút xác nhận và hướng dẫn |
| **Hạn thời gian** | Nhập chậm làm OTP hết hạn | Có thông báo rõ và cách lấy mã mới/phương thức khác |
| **Kết nối yếu** | SMS/push không đến | Có thông báo phù hợp, giới hạn gửi lại, lựa chọn khác |
| **MFA fatigue** | Nhận nhiều push không yêu cầu | Có thể từ chối/báo cáo, hệ thống giới hạn và theo dõi |
| **Thiết bị dùng chung** | Không bật nhớ thiết bị | Không bị ép giữ trạng thái tin cậy |
| **Risk false positive** | IP thay do VPN/roaming | Không tự kết luận gian lận; có bước xác minh phù hợp |
| **Quyền riêng tư** | Từ chối vị trí chính xác | Không tự mất mọi cách xác minh; chính sách xử lý minh bạch |
| **Dữ liệu sinh trắc** | Đăng nhập passkey thông thường | RP không yêu cầu upload ảnh/vân tay thô |
| **Action sensitivity** | Đổi email khôi phục từ phiên thường | Step-up được cưỡng chế tại server |
| **Transaction binding** | Thay người nhận sau xác nhận | Phê duyệt cũ không dùng được cho nội dung mới |
| **API bypass** | Gọi endpoint nhạy cảm trực tiếp không MFA | Từ chối, dù UI có thể ẩn nút |
| **Recovery** | Mất authenticator chính | Có recovery hợp lệ; không dùng câu hỏi công khai làm bằng chứng đủ |
| **Factor revocation** | Dùng seed/credential đã thu hồi | Verifier từ chối |
| **Phiên** | Token của thiết bị mất | Được thu hồi/giới hạn theo chính sách sự cố |
| **Telemetry** | Bật debug/analytics trên màn hình OTP | Không ghi mã OTP, seed, QR, cookie, raw tokens |
| **Trợ giúp** | Gọi hỗ trợ về mất MFA | Không bị yêu cầu đọc mã hoặc gửi QR qua chat |

### Cách đọc kết quả

Một phương án **PASS về chức năng** nhưng **FAIL về tiếp cận** chưa hoàn thành mục tiêu sản phẩm. Một phương án dễ sử dụng nhưng **cho phép bỏ MFA ở API** cũng không đạt. Mỗi lần tối ưu UX phải kiểm lại **mức bảo vệ và dữ liệu được thu thập**.

## 21. Tình huống ứng dụng

### Tình huống A — Người dùng không có smartphone

Một hệ thống bắt buộc mọi người xác minh qua push trên ứng dụng điện thoại.

**Vấn đề:** người không có smartphone bị loại khỏi dịch vụ. **Hướng xử lý:** cung cấp phương thức được phê duyệt khác, ví dụ khóa FIDO tương thích hoặc cơ chế xác thực phù hợp với chính sách; không tự động hạ yêu cầu với mọi người không có điện thoại.

### Tình huống B — OTP không thể dán

Giao diện chặn paste và tạo sáu ô tự nhảy focus. Người dùng công nghệ trợ năng phải chuyển qua lại nhiều lần và thường hết hạn mã.

**Vấn đề:** ma sát do giao diện, không phải lớp chống phishing. **Hướng xử lý:** cho phép paste, thiết kế nhập mã có nhãn rõ, xử lý focus và cung cấp phương thức khác khi cần; giữ giới hạn thử/hạn mã ở server.

### Tình huống C — Bỏ MFA vì IP quen

Ứng dụng cho phép tài khoản đặc quyền bỏ xác minh ở mạng văn phòng, kể cả khi thêm quản trị viên khác.

**Vấn đề:** IP không phải yếu tố MFA và mạng có thể bị chiếm/đi qua VPN. **Hướng xử lý:** giữ mức bảo đảm bắt buộc cho hành động nhạy cảm, dùng IP chỉ làm tín hiệu rủi ro bổ sung.

### Tình huống D — Passkey nhanh nhưng recovery yếu

Người dùng có passkey chống phishing, nhưng một nhân viên hỗ trợ có thể tắt nó chỉ dựa trên ngày sinh và email mới.

**Vấn đề:** attacker chọn nhánh khôi phục dễ hơn. **Hướng xử lý:** xác minh recovery theo mức rủi ro, audit, thông báo kênh cũ và thu hồi yếu tố/phiên liên quan.

### Tình huống E — Device fingerprint gây chặn nhầm

Sau cập nhật trình duyệt, người dùng bị coi là thiết bị lạ và phải làm lại MFA quá nhiều lần.

**Vấn đề:** fingerprint không ổn định và có nguy cơ theo dõi. **Hướng xử lý:** đánh giá false positives, giảm dữ liệu không cần thiết, có xác minh khác; không khẳng định thay fingerprint là gian lận.

### Tình huống F — Push chỉ hiển thị “Đồng ý?”

Người dùng nghĩ đang xác minh đăng nhập, trong khi bên gửi yêu cầu đang cố phê duyệt thay người nhận tiền.

**Vấn đề:** thiếu ngữ cảnh và transaction binding. **Hướng xử lý:** hiển thị đúng nội dung, ràng buộc phê duyệt trên server; với rủi ro cao dùng phương thức và kênh đáng tin phù hợp.

### Tình huống G — Dữ liệu sinh trắc bị thu thêm không cần thiết

Một website dùng passkey nhưng lại yêu cầu upload ảnh khuôn mặt vào hệ thống hỗ trợ để “tăng bảo vệ”.

**Vấn đề:** có thể thu dữ liệu nhạy cảm không liên quan tới xác minh WebAuthn và tạo rủi ro riêng tư mới. **Hướng xử lý:** làm rõ mục đích, bỏ thu dữ liệu không cần và dùng cơ chế authenticator theo thiết kế.

## 22. Bài tập tự đánh giá

**Bài 1.** Phân biệt một **ma sát cần thiết** và một **ma sát vô ích** trong MFA. Hãy nêu tiêu chí đánh giá thay vì chỉ đếm số bước.

**Bài 2.** Người dùng không có smartphone nhưng tài khoản cần phishing-resistant MFA. Hãy đề xuất phương thức thay thế có mức bảo đảm phù hợp và các kiểm tra triển khai.

**Bài 3.** Vì sao **chặn dán OTP** thường không tự nâng khả năng chống phishing? Làm thế nào giảm lỗi nhập mà vẫn bảo vệ verifier?

**Bài 4.** Với passkey dùng xác minh sinh trắc cục bộ, website nhận gì và không nên yêu cầu người dùng cung cấp gì?

**Bài 5.** Một chính sách cho phép “ghi nhớ thiết bị” vô hạn. Hãy phân tích rủi ro, thời hạn, phạm vi và cách thu hồi.

**Bài 6.** IP lạ do người dùng đi công tác. Nên phân biệt **risk signal** và **authenticator** như thế nào để tránh chặn nhầm?

**Bài 7.** Người dùng dùng screen reader và không thể tìm nút “Thử cách khác” sau khi push thất bại. Hãy chỉ ra lỗi UX/tiếp cận và đề xuất phép thử.

**Bài 8.** Một trang MFA thu GPS chính xác để “tăng bảo mật”. Cần trả lời những câu hỏi về mục đích, mức cần thiết, retention và phương án thay thế nào?

**Bài 9.** Một tài khoản dùng khóa FIDO nhưng recovery chỉ cần câu hỏi bí mật. Vì sao mức bảo vệ thực tế của cả tài khoản bị kéo xuống?

**Bài 10.** Thiết kế một bước step-up trước đổi email khôi phục: phương thức, độ mới, nội dung hiển thị, kiểm tra server và thông báo sau đó.

**Bài 11.** So sánh ba chỉ số: **tỷ lệ đăng nhập thành công, sự cố chiếm tài khoản và tỷ lệ người dùng bị khóa oan**. Vì sao không thể chỉ tối ưu một chỉ số?

**Bài 12.** Lập ma trận test gồm **không smartphone, công nghệ trợ năng, mạng yếu, OTP hết hạn, push fatigue, rủi ro giả, API bypass và khôi phục authenticator**.

### Gợi ý lời giải

- Ma sát tốt là ma sát **có lợi ích bảo mật đo được hoặc trực tiếp phục vụ kiểm soát rủi ro**; ma sát do nhập liệu/rào cản hỗ trợ nên giảm.
- Phương thức dự phòng phải đạt **yêu cầu bảo đảm**, không phải nhánh bỏ MFA cho một nhóm người dùng.
- Passkey/WebAuthn thông thường dùng **chữ ký và xác minh cục bộ**; website không cần nhận mẫu sinh trắc thô.
- IP, GPS, fingerprint và remembered-device signals **không tự thành yếu tố MFA**.
- Quyền riêng tư cần **giảm thu thập, hạn chế mục đích, quyền truy cập và thời hạn**, không chỉ mã hóa.
- Bảo mật thực tế phải tính **enrollment, session, step-up, recovery và API**, không chỉ màn hình đăng nhập.

## 23. Checklist thiết kế MFA cân bằng

- [ ] Đã xác định các **mối đe dọa** và mức bảo đảm tối thiểu theo tài khoản/hành động.
- [ ] Không dùng số lượng màn hình OTP làm thước đo độ mạnh xác thực.
- [ ] Có phương thức **phishing-resistant** cho tài nguyên yêu cầu, với đường thay thế tương xứng.
- [ ] Đăng ký và thu hồi authenticator được bảo vệ; không để recovery thành bypass.
- [ ] Có thể dùng phương thức phù hợp khi **không smartphone, không sóng hoặc thiết bị dùng chung**.
- [ ] Luồng MFA có điều hướng bàn phím, nhãn rõ, focus hợp lý và lỗi có thể hiểu.
- [ ] Trình đọc màn hình và công nghệ hỗ trợ được kiểm thử trong đăng ký, đăng nhập và recovery.
- [ ] Không chặn paste/password manager/autofill mà không có lý do bảo mật được đánh giá.
- [ ] OTP hết hạn có cách thử lại/phương thức khác mà không bỏ giới hạn an toàn.
- [ ] Push có ngữ cảnh, nút từ chối và biện pháp giảm MFA fatigue.
- [ ] Passkey được giải thích đúng về sinh trắc/PIN cục bộ và cách quản lý thiết bị.
- [ ] Không yêu cầu thu vân tay/ảnh thô cho WebAuthn thông thường.
- [ ] Risk engine phân biệt **tín hiệu** với **yếu tố xác thực** và có đánh giá false positive.
- [ ] IP, vị trí, device fingerprint chỉ được xử lý khi có mục đích và mức cần thiết rõ.
- [ ] Có thời hạn lưu, quyền truy cập và nguyên tắc không tái dùng dữ liệu rủi ro trái mục đích.
- [ ] Tính năng ghi nhớ thiết bị có thời hạn, giới hạn phạm vi và cách thu hồi.
- [ ] Step-up được yêu cầu đúng lúc, đúng mức bảo đảm và không hỏi lặp vô ích.
- [ ] Giao dịch nhạy cảm có xác nhận đúng nội dung; không dùng MFA success thay approval.
- [ ] Backend/API kiểm xác thực, quyền, assurance; UI không tự quyết định truy cập.
- [ ] Khi mất thiết bị, có recovery được xác minh và thu hồi factor/phiên liên quan.
- [ ] Log/analytics không chứa OTP, seed, QR, cookie, token thô hoặc dữ liệu sinh trắc không cần.
- [ ] Đo cùng lúc **bảo mật, ma sát, tiếp cận, khóa oan, hỗ trợ và quyền riêng tư**.
- [ ] Quy trình thay đổi chính sách có kiểm thử hồi quy và cơ chế xử lý khi tác động tới nhóm người dùng cụ thể.

## 24. Tổng kết

**Cân bằng ma sát, quyền riêng tư và mức bảo vệ không có nghĩa chia ba và giảm mỗi thứ một ít.** Một hệ thống phải giữ **ranh giới an toàn tối thiểu theo rủi ro**, rồi làm cho các bước trong ranh giới ấy **dễ hiểu, tiếp cận được và ít thu thập dữ liệu nhất có thể**.

Điểm cần nhớ:

- **Bảo vệ:** ưu tiên phương thức phù hợp mối đe dọa; phishing resistance và kiểm soát recovery có giá trị hơn việc hỏi OTP lặp lại không mục đích.
- **Trải nghiệm:** giảm lỗi và gián đoạn bằng thiết kế tốt, phương thức dự phòng hợp lệ, thông điệp rõ và step-up đúng lúc.
- **Tiếp cận:** hỗ trợ nhiều cách sử dụng, không để người thiếu smartphone hoặc dùng công nghệ trợ năng buộc phải chọn đường bảo mật yếu.
- **Quyền riêng tư:** chỉ thu dữ liệu rủi ro cần thiết; IP, vị trí và dấu vân tay thiết bị không phải bằng chứng MFA.
- **Vận hành:** đo kết quả trên toàn vòng đời từ đăng ký đến recovery và bảo vệ server-side ở mọi endpoint.

**Thông điệp cốt lõi:** *MFA hiệu quả không bắt mọi người chịu nhiều phiền phức hơn; nó giảm đúng rủi ro, vào đúng thời điểm, bằng bằng chứng phù hợp — trong khi giữ được quyền riêng tư và khả năng truy cập của người dùng hợp lệ.*

### Tài liệu định hướng

- **W3C Web Content Accessibility Guidelines (WCAG) 2.2:** tiêu chí liên quan tới biểu mẫu, điều hướng bàn phím, thời hạn và Accessible Authentication.
- **NIST Digital Identity Guidelines (SP 800-63B):** lựa chọn authenticator, mức bảo đảm, phishing resistance, phiên và khôi phục.
- **OWASP Authentication Cheat Sheet và Multifactor Authentication Cheat Sheet:** thiết kế MFA, retry, step-up, rủi ro phishing và recovery.
- **W3C Web Authentication (WebAuthn) / FIDO Alliance:** passkeys, user verification, authenticator và khả năng chống phishing.
- **Nguyên tắc privacy by design / data minimization:** xác định mục đích, giới hạn thu thập, quyền truy cập và retention theo quy định áp dụng.

Khi áp dụng vào hệ thống thực tế, cần đối chiếu **phiên bản tiêu chuẩn hiện hành, khả năng của trình duyệt/thiết bị, yêu cầu pháp lý và mô hình đe dọa**. Các bảng và tình huống trong bài giúp thiết kế và kiểm thử; chúng không phải cấu hình mặc định cho mọi dịch vụ.
