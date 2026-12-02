# So sánh phương thức theo khả năng chống tấn công và chi phí sử dụng

Một tổ chức muốn triển khai xác thực đa yếu tố (MFA) thường hỏi: **Nên chọn SMS, ứng dụng tạo mã, thông báo push, passkey hay khóa bảo mật?** Không thể trả lời chính xác chỉ bằng cách đếm số thao tác đăng nhập hoặc so sánh giá của thiết bị. Một phương thức rẻ khi triển khai có thể gây nhiều chi phí hỗ trợ và gian lận; một phương thức chống phishing tốt có thể không phù hợp nếu người dùng không có thiết bị tương thích hoặc không có đường khôi phục an toàn.

Bài học thuộc chương **Lựa chọn phương thức và chính sách** trong học phần về bản chất MFA và các yếu tố liên quan. Chúng ta sẽ so sánh **khả năng chống các mối đe dọa thực tế, chi phí sở hữu, trải nghiệm, khả năng tiếp cận và rủi ro vòng đời** để lựa chọn phương thức theo nhóm người dùng và mức độ nhạy cảm của tài nguyên. Nội dung là bảo mật tổng quát, **không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay nhà cung cấp cụ thể**.

Sau bài học, bạn sẽ có thể:

1. Xác định những mối đe dọa mà từng phương thức MFA có thể giảm và những điều nó **không** giải quyết.
2. So sánh SMS/thoại, TOTP, push, passkey và khóa FIDO2 theo tính chống phishing, phụ thuộc thiết bị, khôi phục, riêng tư và chi phí.
3. Phân biệt **giá mua ban đầu** với **tổng chi phí sử dụng (total cost of ownership, TCO)**.
4. Thiết kế một chính sách theo rủi ro cho người dùng phổ thông, nhân viên và tài khoản đặc quyền.
5. Chọn phương thức dự phòng, triển khai dần và đo hiệu quả mà không làm suy yếu chính sách chính.

## 1. Nguyên tắc ra quyết định: không có một phương thức tối ưu cho tất cả

Cần cân bằng ít nhất năm mục tiêu:

| Mục tiêu | Câu hỏi phải trả lời |
| --- | --- |
| **Chống tấn công** | Phương thức giảm được loại tấn công nào, đặc biệt là phishing, chiếm kênh, chiếm phiên và giả mạo người dùng? |
| **Mức đảm bảo** | Có bằng chứng phù hợp về việc người dùng kiểm soát authenticator và đã thực hiện xác minh người dùng khi yêu cầu không? |
| **Khả năng sử dụng** | Người dùng cần bao nhiêu bước, bao nhiêu thời gian, có sử dụng được khi mất mạng hoặc đổi thiết bị không? |
| **Khả năng tiếp cận** | Người không có smartphone, người khuyết tật, người dùng thiết bị dùng chung và người ở vùng kết nối yếu có lựa chọn phù hợp không? |
| **Chi phí vòng đời** | Thiết bị, giấy phép, tin nhắn, đào tạo, hỗ trợ, thay thế, khôi phục, vận hành và tổn thất rủi ro là bao nhiêu? |

Một lựa chọn có thể **thuận tiện cho đa số** nhưng không đáp ứng yêu cầu với quản trị viên hệ thống quan trọng. Ngược lại, buộc toàn bộ khách hàng phải mua khóa bảo mật vật lý có thể tạo rào cản tiếp cận lớn mà lợi ích tăng thêm không tương xứng với từng loại tài khoản.

**Điểm xuất phát nên là mức rủi ro của tài khoản và hành động**, sau đó mới chọn phương thức đáp ứng được chính sách với chi phí phù hợp.

## 2. Trước khi so sánh: thế nào mới là MFA?

Ba nhóm yếu tố xác thực thường được dùng:

- **Thứ người dùng biết:** mật khẩu, PIN.
- **Thứ người dùng có hoặc kiểm soát:** thiết bị/khóa mật mã, ứng dụng tạo OTP đã đăng ký.
- **Thuộc tính sinh học:** vân tay, khuôn mặt được xác minh qua cơ chế được thiết kế đúng.

**Hai thao tác không tự động là hai yếu tố độc lập.** Mật khẩu cộng một PIN khác vẫn chủ yếu là hai bằng chứng thuộc nhóm “biết”. Một email có mã xác nhận cũng không tự trở thành yếu tố mạnh nếu email nằm cùng phiên đã bị chiếm.

### Phân biệt phương thức xác thực và điều kiện mở khóa

Trong hệ thống passkey/FIDO2:

- Authenticator giữ hoặc có khả năng sử dụng **khóa riêng** để tạo chữ ký mật mã.
- Người dùng có thể phải mở khóa authenticator bằng **PIN hoặc sinh trắc học cục bộ**.
- Dịch vụ xác minh chữ ký và những thuộc tính của giao thức, thường **không nhận ảnh vân tay**.

Khi một authenticator vừa được kiểm soát như yếu tố sở hữu, vừa yêu cầu **user verification (UV)** phù hợp, một lần đăng nhập có thể đáp ứng chính sách đa yếu tố **mà không cần hai màn hình riêng**. Nhưng không phải mọi lần dùng security key hoặc passkey đều có cùng mức bảo đảm: cần kiểm tra có UV hay chỉ **user presence (UP)**, đặc tính bảo vệ khóa và vòng đời đăng ký/khôi phục.

**MFA không đồng nghĩa phân quyền.** Người dùng vượt qua xác thực mạnh vẫn không được phép đọc hoặc sửa tài nguyên ngoài quyền được cấp.

## 3. Mô hình đe dọa dùng làm cơ sở so sánh

Trước khi chấm điểm phương thức, hãy xem ai có thể tấn công:

| Mối đe dọa | Mô tả | Câu hỏi đánh giá |
| --- | --- | --- |
| **Lộ mật khẩu / credential stuffing** | Đối thủ có mật khẩu do lộ dữ liệu hoặc tái sử dụng | Chỉ biết mật khẩu có đủ hoàn tất đăng nhập không? |
| **Phishing thời gian thực (AiTM)** | Trang trung gian giả mạo lấy và chuyển tiếp mật khẩu, OTP hoặc thao tác xác nhận | Bằng chứng có được **ràng buộc với đúng dịch vụ/origin** không? |
| **Chiếm kênh liên lạc** | SIM swap, chuyển tiếp cuộc gọi, chiếm email | Đối thủ nhận được mã hợp lệ bằng cách kiểm soát kênh không? |
| **Push fatigue/social engineering** | Gửi nhiều yêu cầu rồi lừa người dùng chấp thuận | Có chống phê duyệt mù quáng, giới hạn push và ngữ cảnh không? |
| **Mất hoặc đánh cắp thiết bị** | Người khác có điện thoại/khóa vật lý | Khóa có yêu cầu UV/PIN và có thu hồi được không? |
| **Malware hoặc thiết bị đã bị xâm nhập** | Can thiệp giao diện, đánh cắp dữ liệu/phiên hoặc lợi dụng thiết bị | Bí mật có thể bị sao chép, phiên có bị lấy cắp không? |
| **Chiếm phiên sau xác thực** | Đối thủ lấy cookie/token sau khi chủ tài khoản hoàn thành MFA | Có bảo vệ session và step-up cho hành động nhạy cảm không? |
| **Lạm dụng đăng ký/khôi phục** | Thêm authenticator lạ, đổi phương tiện qua helpdesk yếu | Đường recovery có phá hỏng chính sách mạnh nhất không? |

Mọi phương thức đều có **giới hạn**: không phương thức MFA nào tự sửa được lỗi phân quyền, tài khoản dịch vụ quá nhiều đặc quyền, máy đầu cuối bị xâm nhập hoàn toàn hoặc session/token bị đánh cắp sau đăng nhập.

Đây cũng là lý do một bảng “phương thức nào an toàn nhất?” mà **không nêu mối đe dọa và giả định** sẽ dễ gây hiểu nhầm.

## 4. Bảng so sánh nhanh các lựa chọn phổ biến

Bảng dùng đánh giá **định tính có điều kiện**, không phải điểm chứng nhận. “Cao” nghĩa phương thức có đặc tính tốt hơn đối với đúng kiểu tấn công **khi được triển khai và xác minh đúng**; không có nghĩa miễn nhiễm.

| Phương thức | Chống việc chỉ lộ mật khẩu | Chống phishing chuyển tiếp mã | Rủi ro đặc thù | Chi phí sử dụng đặc trưng |
| --- | --- | --- | --- | --- |
| **SMS OTP + mật khẩu** | Có, nếu OTP bắt buộc | **Thấp** | SIM swap, chuyển số, tin trễ, phishing | Phí tin nhắn, retry, gian lận cước, hỗ trợ |
| **Cuộc gọi thoại + mật khẩu** | Có | **Thấp** | Chuyển cuộc gọi/voicemail, lừa đảo, chi phí | Cước cuộc gọi, vận hành, hỗ trợ |
| **TOTP + mật khẩu** | Có | **Thấp** trước phishing thời gian thực | Nhập mã vào trang giả, mất thiết bị/seed | Đăng ký ứng dụng, hỗ trợ khi đổi máy |
| **Push xác nhận đơn giản** | Có trong thiết kế phù hợp | **Thấp đến trung bình**, tùy cơ chế | Blind approval, push fatigue | Ứng dụng, notification service, hỗ trợ |
| **Push có number matching/ngữ cảnh** | Có | **Vẫn không tự chống phishing bằng ràng buộc origin** | Người dùng có thể bị lừa đọc/chọn số | Triển khai app, đào tạo, xử lý thiết bị |
| **Passkey WebAuthn có UV** | Có, thường hỗ trợ đăng nhập không mật khẩu | **Cao** nhờ ràng buộc với RP/origin | Chiếm thiết bị/tài khoản đồng bộ, recovery | Hỗ trợ nền tảng, quản lý credential, helpdesk |
| **Khóa bảo mật FIDO2 + UV** | Có | **Cao** nhờ ràng buộc với RP/origin | Mất khóa, quản lý khóa dự phòng và cấp phát | Mua/cấp phát/thay khóa, quản lý vòng đời |
| **Thẻ thông minh / xác thực chứng thư** | Có thể mạnh tùy cơ chế | **Phụ thuộc giao thức và cấu hình** | PKI, thiết bị đọc, khóa và chứng thư | Hạ tầng chứng thư, thiết bị, cấp/thu hồi |

Để tránh hiểu sai:

- **Email OTP/link** có thể hữu ích để xác minh địa chỉ email hoặc phục hồi nhưng **không nên mặc định xem là một authenticator ngoài băng độc lập đạt chuẩn MFA**. Nó không được đặt ngang hàng với FIDO2 trong yêu cầu chống phishing.
- **Mã dự phòng** dùng khi khôi phục tài khoản không phải lựa chọn MFA thường nhật; phải xem là một **đường cấp lại quyền truy cập** có mô hình rủi ro riêng.
- **Sinh trắc học** thường là cách xác minh cục bộ nhằm kích hoạt authenticator; không mặc định dịch vụ nhận dữ liệu sinh trắc học hoặc rằng sinh trắc học đơn lẻ luôn đạt MFA.
- **Security key chỉ yêu cầu chạm (UP)** có thể là yếu tố sở hữu; muốn kết luận nó là phương tiện đa yếu tố cần xem thêm UV/PIN/sinh trắc học hoặc yếu tố khác trong luồng.

## 5. SMS và cuộc gọi thoại: độ phủ rộng, giới hạn an ninh rõ rệt

### 5.1. Điểm mạnh

- Số điện thoại là kênh liên lạc quen thuộc của nhiều người.
- Người dùng có điện thoại phổ thông có thể nhận SMS hoặc cuộc gọi mà không cần cài ứng dụng xác thực.
- Phù hợp làm phương án chuyển tiếp khi một phần người dùng chưa thể dùng phương thức mạnh hơn, **nếu chính sách rủi ro cho phép**.

### 5.2. Điểm yếu

- **SIM swap/chuyển hướng số:** đối thủ có thể nhận tin nhắn/cuộc gọi mà không kiểm soát điện thoại gốc.
- **Phishing:** mã OTP có thể bị lừa nhập vào trang giả và chuyển tiếp ngay đến dịch vụ thật.
- **Phụ thuộc nhà mạng:** tin nhắn chậm, thất bại, vùng không có sóng, roaming hoặc số bị tái cấp.
- **Chi phí biến thiên:** mỗi lần gửi và gửi lại có thể tạo cước, kể cả các cuộc tấn công SMS pumping.
- **Recovery qua số điện thoại:** nếu thay số quá dễ, đường hồi phục có thể phá vỡ MFA chính.

### 5.3. Khi nào cân nhắc?

Dùng khi độ phủ và khả năng tiếp cận là yêu cầu lớn, rủi ro ở mức cho phép và có kiểm soát như TTL, dùng một lần, giới hạn thử/gửi, bảo vệ thay số và theo dõi bất thường.

Đối với quản trị viên hệ thống trọng yếu hoặc thao tác tài chính có rủi ro cao, **không nên dựa vào SMS như phương thức ưu tiên** nếu có khả năng triển khai phương thức chống phishing phù hợp.

**Lưu ý:** mã SMS đúng chỉ chứng minh ai đó đã lấy được mã được gửi đến kênh đã đăng ký trong ngữ cảnh cụ thể. Nó **không chứng minh chắc chắn số điện thoại vẫn do chủ tài khoản thật kiểm soát**.

## 6. TOTP: chi phí gửi mã thấp, vẫn có nguy cơ phishing

**TOTP (Time-Based One-Time Password)** là mã được tạo từ bí mật chung và bước thời gian. Ứng dụng tạo mã trên thiết bị thường có thể hoạt động khi **không có kết nối mạng**, miễn đã được đăng ký và đồng hồ nằm trong khoảng sai lệch cho phép.

### Điểm mạnh

- Không tốn cước gửi mã ở mỗi lần đăng nhập.
- Không phụ thuộc tin nhắn tới chậm như SMS.
- Hỗ trợ nhiều loại thiết bị/ứng dụng, có thể phù hợp với lực lượng nhân viên.
- Kết hợp với mật khẩu tạo lớp cản trở cho kẻ chỉ có mật khẩu.

### Điểm yếu

- **Mã vẫn có thể bị phishing/chuyển tiếp thời gian thực.** TOTP không ràng buộc mật mã với tên miền như WebAuthn.
- **Bí mật cấp phát** (seed) cần được bảo vệ; QR chứa seed không phải hình ảnh công khai.
- Mất/đổi điện thoại có thể dẫn đến khối lượng hỗ trợ đáng kể nếu không có credential dự phòng.
- Khi bí mật được lưu hoặc đồng bộ không an toàn, lợi ích yếu tố sở hữu có thể suy giảm.
- Cần kiểm soát sai số đồng hồ, giới hạn số lần thử và chống dùng lại mã trong bước thời gian đã được chấp nhận.

**Ứng dụng TOTP được mở khóa bằng vân tay không tự làm TOTP chống phishing.** Vân tay có thể chỉ bảo vệ giao diện ứng dụng tại thiết bị; mã TOTP vẫn là một chuỗi người dùng có thể bị lừa nhập vào website giả.

TOTP thường là **bước nâng cấp khả thi từ SMS** khi muốn giảm phụ thuộc nhà mạng và chi phí tin nhắn. Tuy nhiên, với mục tiêu chống phishing thời gian thực, nên chuyển sang phương thức mật mã ràng buộc với dịch vụ.

## 7. Push: thuận tiện nhưng phải chống phê duyệt mù quáng

Push authentication gửi một yêu cầu tới ứng dụng đã đăng ký. Người dùng có thể phê duyệt hoặc từ chối mà không nhập mã.

### Push đơn giản

Nếu màn hình chỉ có **Chấp nhận/Từ chối**, đối thủ có thể tạo hàng loạt yêu cầu (push bombing/fatigue) hoặc giả vờ là bộ phận hỗ trợ để thúc người dùng bấm chấp nhận.

### Push có number matching

Người dùng phải đối chiếu số trên thiết bị đăng nhập với số trong ứng dụng xác thực. Cơ chế này hạn chế **chấp nhận nhầm khi không nhìn vào phiên đăng nhập chính**. Hiển thị thêm tên ứng dụng, hành động, thông tin thiết bị và vị trí ước lượng có thể giúp người dùng phát hiện bất thường.

Nhưng **number matching không biến push thành phương thức chống phishing mật mã như WebAuthn**: trang giả vẫn có thể lừa người dùng thực hiện thao tác hoặc cung cấp con số tương ứng. Đừng xem số trùng nhau là bằng chứng rằng website đang dùng là đúng tên miền.

### Điều kiện vận hành cần thiết

- Liên kết yêu cầu với đúng tài khoản, phiên, thiết bị và hành động.
- Đảm bảo phản hồi push được xác thực, không chỉ tin một cờ `approved=true` do client tự khai.
- Có TTL, giới hạn gửi và cơ chế dừng spam.
- Hiển thị ngữ cảnh rõ ràng, khuyến khích từ chối yêu cầu không do mình khởi tạo.
- Bảo vệ quy trình thêm thiết bị mới và khôi phục khi mất điện thoại.

Push có thể mang lại **trải nghiệm tốt**, nhưng chi phí phát triển ứng dụng, notification infrastructure, thiết bị mất và hỗ trợ người dùng phải được tính vào TCO.

## 8. Passkey và FIDO2/WebAuthn: ưu thế trước phishing thời gian thực

FIDO2/WebAuthn sử dụng **mật mã khóa công khai**. Dịch vụ giữ thông tin credential/khóa công khai; authenticator dùng khóa riêng để ký thử thách phù hợp. Giao thức ràng buộc bằng chứng với relying party/origin và ngữ cảnh, giảm khả năng một trang giả lấy mã rồi dùng tại website thật.

### Lợi ích chính

- **Phishing resistance:** website giả thường không thể lấy một assertion hợp lệ cho relying party thật chỉ bằng cách yêu cầu người dùng gõ mã.
- Không có **bí mật chia sẻ dạng OTP** mà người dùng phải đọc và nhập vào một trang.
- Có thể giảm việc nhập mật khẩu và số lần quên mật khẩu nếu triển khai trải nghiệm passwordless phù hợp.
- Hỗ trợ xác minh người dùng cục bộ bằng PIN hoặc sinh trắc học; sinh trắc học thường không phải gửi về server.
- Nền tảng ngày càng cung cấp cách đăng ký credential và đồng bộ giữa thiết bị, nhưng chính sách mỗi hệ sinh thái có thể khác.

### Hai mô hình vòng đời cần phân biệt

| Khía cạnh | Passkey đồng bộ (*synced*) | Khóa/credential gắn thiết bị (*device-bound*) |
| --- | --- | --- |
| Trải nghiệm đổi thiết bị | Có thể dễ hơn nếu hệ sinh thái đồng bộ hỗ trợ | Cần đăng ký khóa khác hoặc recovery |
| Phạm vi bản sao khóa | Phụ thuộc cơ chế đồng bộ và bảo vệ tài khoản đồng bộ | Bị hạn chế theo đặc tính authenticator |
| Rủi ro thêm thiết bị mới | Phải xem an toàn tài khoản đồng bộ và kênh recovery | Phải xem enrollment/thiết bị dự phòng |
| Quản trị tài sản | Có thể phù hợp khách hàng phổ thông | Thường hữu ích nơi cần kiểm soát thiết bị nghiêm ngặt |
| Chống phishing của WebAuthn | Có, nếu dùng/kiểm tra đúng giao thức | Có, nếu dùng/kiểm tra đúng giao thức |

Không kết luận **mọi passkey đồng bộ đều yếu** hoặc **mọi khóa gắn thiết bị đều đáp ứng cấp bảo đảm cao nhất**. Các yêu cầu kiểm toán/chứng nhận, user verification, cách bảo vệ khóa và quy trình cấp/thu hồi mới quyết định kết luận chính sách.

### Vì sao vẫn phải bảo vệ tài khoản và thiết bị?

Phương thức chống phishing không tự loại bỏ:

- Malware hoặc quyền điều khiển thiết bị của người dùng.
- Chiếm session/token sau khi đăng nhập.
- Social engineering khiến người dùng thêm authenticator lạ.
- Quy trình phục hồi yếu hoặc account sync bị chiếm.
- Quyền truy cập ứng dụng bị cấu hình sai.

Do đó, triển khai passkey cần cùng lúc thiết kế **đăng ký, thu hồi, phương tiện dự phòng, step-up và phát hiện bất thường**.

## 9. Khóa FIDO2 vật lý và thẻ thông minh: chi phí thiết bị đổi lấy kiểm soát

**Khóa bảo mật FIDO2** thường có lợi cho quản trị viên, người có quyền cao hoặc môi trường không muốn phụ thuộc vào tài khoản đồng bộ cá nhân.

Chi phí cần xét:

- Mua khóa chính và khóa dự phòng.
- Phân phối tới nhân viên ở nhiều địa điểm.
- Hỗ trợ đầu nối/tương thích thiết bị (USB, NFC hoặc phương thức được phép).
- Đăng ký, thay thế, thu hồi khi mất.
- Đào tạo khi người dùng lần đầu dùng khóa.
- Quy trình cho người làm việc từ xa và người dùng có nhu cầu tiếp cận đặc biệt.

**UP so với UV:** khóa chỉ yêu cầu chạm để xác nhận hiện diện không tự cung cấp cùng mức đảm bảo với khóa yêu cầu PIN hoặc xác minh người dùng. Chính sách có thể dùng **mật khẩu + khóa FIDO2** như hai yếu tố, hoặc quy định phương tiện phải có UV nếu đăng nhập không mật khẩu.

Thẻ thông minh và chứng thư số có thể phù hợp hạ tầng doanh nghiệp đã có PKI. Nhưng nếu chỉ thấy “có certificate” rồi mặc định chống mọi kiểu phishing là sai: tính chất chống giả mạo phụ thuộc **giao thức, cách xác minh endpoint và quy trình bảo vệ khóa**. Chi phí quản trị chứng thư, thiết bị đọc và thu hồi cũng có thể lớn.

## 10. Một phương thức có thể mạnh trước tấn công này nhưng yếu trước tấn công khác

Ma trận sau tập trung vào **những khả năng khác nhau**, giả định hệ thống có chính sách bắt buộc MFA và không có lỗi nghiêm trọng trong triển khai. Đây là đánh giá tương đối, không phải tỷ lệ thành công đo được.

| Kịch bản đe dọa | SMS OTP | TOTP | Push + number matching | WebAuthn/passkey với UV |
| --- | --- | --- | --- | --- |
| **Chỉ lộ mật khẩu** | Cản trở đáng kể | Cản trở đáng kể | Cản trở đáng kể | Cản trở đáng kể hoặc bỏ hẳn phụ thuộc mật khẩu |
| **Phishing chuyển tiếp thời gian thực** | Dễ bị lạm dụng mã | Dễ bị lạm dụng mã | Vẫn có thể bị lừa xác nhận | Có đặc tính chống phishing nhờ ràng buộc dịch vụ |
| **SIM swap** | Bị ảnh hưởng trực tiếp | Không phụ thuộc trực tiếp số nhận mã | Thường không phụ thuộc SMS cho phê duyệt, tùy recovery | Không dựa SMS khi dùng credential, nhưng recovery có thể dựa SMS |
| **Push fatigue** | Không phải dạng tấn công push | Không phải dạng tấn công push | Có thể xảy ra; cần giới hạn và ngữ cảnh | Không có mô hình spam phê duyệt tương tự trong luồng WebAuthn thông thường |
| **Mất điện thoại** | Phụ thuộc quyền nhận số và phục hồi | Cần quản lý seed/thiết bị dự phòng | Cần đăng ký ứng dụng thay thế | Phụ thuộc mô hình synced/device-bound và credential dự phòng |
| **Chiếm session đã xác thực** | Không tự giải quyết | Không tự giải quyết | Không tự giải quyết | Không tự giải quyết |
| **Recovery yếu** | Có thể bị vượt qua | Có thể bị vượt qua | Có thể bị vượt qua | Có thể bị vượt qua |

Phương thức không nên được đánh giá chỉ qua **đăng nhập thành công**. Nếu người dùng có thể gọi helpdesk để xóa toàn bộ MFA bằng thông tin dễ biết, kẻ tấn công sẽ chọn đường recovery yếu hơn thay vì phá FIDO2.

### Trường hợp một thiết bị chứa nhiều yếu tố

Nếu người dùng vừa giữ mật khẩu trong password manager vừa tạo TOTP trên cùng thiết bị, cả hai vẫn có thể thuộc những nhóm yếu tố khác nhau về lý thuyết. Nhưng **rủi ro điểm lỗi chung** tăng khi cùng malware hoặc kẻ có quyền điều khiển thiết bị có thể lấy cả hai.

Chọn phương thức cần xét **khả năng cùng bị chiếm**; không chỉ đánh dấu “đủ hai yếu tố” trên biểu mẫu.

## 11. Chi phí sử dụng: nhìn toàn vòng đời, không chỉ giá mua

Một mô hình tổng chi phí sở hữu (TCO) có thể viết:

\[
\text{TCO} =
\text{Triển khai}
+\text{Thiết bị}
+\text{Giấy phép}
+\text{Gửi thông điệp}
+\text{Hỗ trợ}
+\text{Vận hành}
+\text{Khôi phục}
+\text{Chi phí rủi ro}
\]

Đây là công thức **phân tích**, không có nghĩa mọi tổ chức luôn lượng hóa chính xác được từng khoản. Tổn thất rủi ro cần ước tính thận trọng, không lấy cảm giác an toàn làm giá trị tiền tệ chắc chắn.

### 11.1. Chi phí trực tiếp và gián tiếp

| Nhóm | Ví dụ thực tế |
| --- | --- |
| **Triển khai tích hợp** | Kết nối IdP/ứng dụng, cập nhật luồng đăng nhập, chính sách và kiểm thử |
| **Thiết bị/hạ tầng** | Khóa bảo mật, đầu đọc thẻ, thiết bị được quản lý, kho khóa |
| **Chi phí biến đổi** | SMS/thoại theo lượt gửi, chi phí nhà cung cấp, roaming, retry |
| **Giấy phép/dịch vụ** | Phí người dùng, tính năng enterprise, quản trị và giám sát |
| **Đào tạo** | Hướng dẫn đăng ký, sử dụng, chống phishing, trợ năng |
| **Hỗ trợ** | Quên PIN, mất thiết bị, ứng dụng OTP không đồng bộ, khóa bị hỏng |
| **Thời gian người dùng** | Các bước đăng nhập, chờ mã, gián đoạn công việc, thất bại đăng ký |
| **Khôi phục** | Helpdesk, xác minh người thật, thay authenticator, xử lý mất tài khoản |
| **Giám sát và ứng phó** | Log, phát hiện đăng nhập lạ, điều tra sự cố |
| **Rủi ro còn lại** | Chiếm tài khoản, gian lận, mất dữ liệu, thời gian ngừng dịch vụ |

### 11.2. Cơ cấu chi phí điển hình theo phương thức

| Phương thức | Chi phí ban đầu | Chi phí lặp lại đáng chú ý |
| --- | --- | --- |
| SMS/thoại | Tích hợp gateway, xác minh số | Cước gửi, resend, chống gian lận, hỗ trợ số đổi |
| TOTP | Onboarding ứng dụng, hỗ trợ seed và thiết bị | Đổi điện thoại, khôi phục, trợ giúp mã sai |
| Push | Ứng dụng/IdP có push, quản lý thiết bị | Vận hành thông báo, đăng ký lại, xử lý fatigue |
| Passkey đồng bộ | Hỗ trợ nền tảng/luồng đăng ký, thiết kế UX | Helpdesk khi mất quyền tài khoản đồng bộ, quản lý credential |
| Khóa FIDO2 vật lý | Mua/cấp phát khóa, đào tạo | Thay khóa hỏng/mất, quản lý dự phòng và vận chuyển |
| Smart card/PKI | PKI, cấp thẻ, đầu đọc/phần mềm | Gia hạn/thu hồi chứng thư, thẻ và hỗ trợ thiết bị |

**Rẻ về cước không có nghĩa rẻ về tổng thể.** TOTP không có phí gửi tin nhưng có thể tạo nhiều ticket khi nhân viên đổi điện thoại. Khóa vật lý có chi phí ban đầu nhưng có thể giảm số sự cố phishing và chi phí ứng phó. Passkey có thể giảm thời gian nhập mã nhưng vẫn cần hỗ trợ các trường hợp recovery khó.

### Ví dụ tính chi phí gửi mã, không phải báo giá

Giả sử có **1.000 tài khoản** sử dụng SMS OTP, trung bình **2 tin nhắn được gửi mỗi tháng cho mỗi tài khoản**:

```text
1.000 tài khoản × 2 lượt/tháng × 12 tháng
= 24.000 lượt gửi/năm

Nếu phát sinh thêm 10% số lượt gửi do retry/resend:
24.000 × 1,10 = 26.400 lượt gửi/năm
```

Chi phí vận chuyển bằng **26.400 nhân đơn giá thực tế theo đích/kênh**, cộng phí tích hợp, hỗ trợ và kiểm soát gian lận. Ví dụ không áp đặt một giá SMS hoặc mức dùng cho mọi thị trường.

Đối với TOTP, **chi phí gửi mã gần như không có** nhưng số ticket đổi thiết bị có thể trở thành khoản đáng kể. Đối với khóa FIDO2, cần phân bổ **giá mua và phí logistics trong thời gian sử dụng**; người dùng có thể cần ít nhất một phương án dự phòng.

Khi lập ngân sách, nên so sánh **cùng thời gian** (ví dụ ba năm), cùng số người dùng và các giả định được ghi rõ, thay vì so một lần mua khóa với một tháng phí SMS.

## 12. Chi phí trải nghiệm: không chỉ số giây đăng nhập

Tính thuận tiện ảnh hưởng đến mức sử dụng thật của MFA. Một phương thức bảo mật tốt nhưng liên tục thất bại có thể khiến người dùng tìm cách né chính sách hoặc hỗ trợ phải cấp ngoại lệ thiếu kiểm soát.

Các tiêu chí cần xem:

- **Tỷ lệ hoàn tất đăng ký:** bao nhiêu người tự đăng ký thành công?
- **Tỷ lệ đăng nhập thành công:** bao nhiêu người hoàn tất MFA mà không cần hỗ trợ?
- **Thời gian hoàn thành:** trung vị và thời gian ở nhóm chậm, không chỉ trung bình.
- **Số lần phải gửi lại/thử lại:** đặc biệt với SMS hoặc push.
- **Mức độ phụ thuộc thiết bị/mạng:** mất sóng, mất Internet, thiết bị cũ.
- **Khả năng tiếp cận:** người suy giảm thị giác, vận động, nghe nói hoặc không dùng sinh trắc học.
- **Tần suất bị yêu cầu xác thực:** chính sách session và step-up có gây gián đoạn không?
- **Gánh nặng khôi phục:** phải gọi hỗ trợ, có bị khóa tài khoản lâu không?
- **Mức độ hiểu ngữ cảnh:** người dùng có biết đang xác nhận **đăng nhập hay giao dịch** nào không?

Ví dụ, một người dùng không có smartphone nên có đường **khóa vật lý hoặc phương thức hợp lệ khác** nếu chính sách cho phép. Người không thể dùng vân tay cần có PIN/phương thức xác minh khác phù hợp. Tránh đặt chính sách mặc định khiến nhóm người dùng này không thể làm việc.

**Phương thức dự phòng phải đáp ứng rủi ro tương xứng.** Không nên ép dùng khóa FIDO2 chống phishing ở bước chính rồi cho bất kỳ ai gọi hỗ trợ để chuyển sang SMS mà không có xác minh mạnh.

## 13. Quy trình lựa chọn phương thức theo rủi ro

Một quy trình ra quyết định thực tế:

```mermaid
flowchart TD
    A["Xác định tài khoản, tài sản và hành động"] --> B["Phân tích mối đe dọa chính"]
    B --> C["Xác định yêu cầu mức đảm bảo/chống phishing"]
    C --> D["Lọc phương thức đáp ứng yêu cầu bảo mật"]
    D --> E["Kiểm tra độ phủ thiết bị và trợ năng"]
    E --> F["Tính TCO và gánh nặng khôi phục"]
    F --> G["Thiết kế phương tiện dự phòng/ngoại lệ"]
    G --> H["Thử nghiệm với nhóm người dùng đại diện"]
    H --> I["Ban hành chính sách, đo lường, cải tiến"]
```

**Không nên chọn phương thức rẻ nhất trước rồi hạ yêu cầu bảo mật để khớp.** Hãy xác định tiêu chí tối thiểu bắt buộc, sau đó so sánh chi phí và trải nghiệm **giữa các phương thức còn đủ điều kiện**.

### Bước 1 — Phân nhóm rủi ro

Một dịch vụ có thể có:

- Người đọc nội dung công khai.
- Người dùng tài khoản cá nhân thông thường.
- Nhân viên có quyền truy cập dữ liệu nội bộ.
- Người xử lý dữ liệu nhạy cảm hoặc phê duyệt giao dịch.
- Quản trị viên hạ tầng và người quản lý hệ thống xác thực.

Các nhóm này khác nhau về **hậu quả khi chiếm tài khoản**. Hành động đổi phương tiện MFA hoặc tạo giao dịch lớn cũng có thể cần kiểm soát cao hơn việc đọc một trang thông thường.

### Bước 2 — Chọn yêu cầu tối thiểu

Ví dụ:

- Cần MFA trước khi truy cập dữ liệu nội bộ.
- Cần phương thức **phishing-resistant** cho vai trò đặc quyền.
- Cần xác thực lại trước khi thêm hoặc xóa authenticator.
- Cần credential dự phòng được đăng ký trước cho nhóm có rủi ro bị khóa tài khoản cao.
- Cần phương thức tiếp cận được với nhóm không có smartphone.

### Bước 3 — Kiểm tra các đường vòng

Nếu một nhóm bắt buộc FIDO2, hãy kiểm tra xem họ còn có thể:

- Đăng nhập bằng mật khẩu + SMS như một lựa chọn tùy ý không.
- Tắt MFA chỉ bằng email không.
- Thêm khóa mới bằng một phiên đã cũ không.
- Dùng recovery code hoặc helpdesk để vượt qua mọi kiểm chứng không.

**Một phương thức mạnh không giữ được mức bảo đảm mong muốn nếu người dùng/đối thủ có thể chọn đường đăng nhập hoặc recovery yếu hơn.**

## 14. Ma trận chính sách minh họa theo nhóm người dùng

Bảng dưới đây chỉ là **mẫu thảo luận**. Không xem đây là luật hay chuẩn bắt buộc cho mọi tổ chức.

| Nhóm/hành động | Phương thức ưu tiên có thể cân nhắc | Lựa chọn dự phòng cần thiết kế | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| **Tài khoản phổ thông, rủi ro vừa** | Passkey có UV khi hỗ trợ; TOTP như lựa chọn khác tùy rủi ro | Phương án phù hợp thiết bị và trợ năng, recovery bảo vệ | Giới hạn thử, giám sát và bảo vệ session |
| **Nhân viên doanh nghiệp** | Passkey/WebAuthn hoặc phương thức MFA theo mô hình đe dọa | Khóa dự phòng/thiết bị thứ hai, helpdesk được kiểm soát | Quản lý vòng đời nhân sự, thu hồi quyền |
| **Quản trị viên có quyền cao** | Security key FIDO2 có UV hoặc phương thức chống phishing được tổ chức chấp nhận | Khóa dự phòng được quản lý nghiêm, break-glass có kiểm toán | Thiết bị quản lý, step-up, phân tách nhiệm vụ |
| **Đổi mật khẩu hoặc thêm MFA** | Xác thực lại gần thời điểm bằng phương thức đủ mạnh | Recovery riêng nếu mất phương tiện | Cảnh báo kênh cũ, audit, giới hạn lạm dụng |
| **Phê duyệt giao dịch nhạy cảm** | Phương thức chống phishing, có xác nhận đúng hành động theo thiết kế | Phê duyệt thay thế tương xứng với rủi ro | Ràng buộc dữ liệu giao dịch, hạn mức, phát hiện gian lận |
| **Người dùng thiếu smartphone** | Khóa vật lý hoặc phương án tương thích theo chính sách | Hỗ trợ tiếp cận và khôi phục đã kiểm chứng | Không tạo đường miễn MFA không kiểm soát |

**Step-up** chỉ nâng độ tin cậy của xác thực; nó không cấp thêm quyền nghiệp vụ. Một người không được quyền phê duyệt giao dịch vẫn phải bị từ chối dù đã xác thực lại mạnh.

### Khi nào dùng chính sách thích ứng theo rủi ro?

Một số hệ thống áp dụng chính sách thích ứng dựa trên tín hiệu như thiết bị mới, hoạt động bất thường, hành động có giá trị cao hoặc phiên đã cũ.

Phương án này giúp **giảm số lần yêu cầu MFA không cần thiết** nhưng phải tránh suy luận rằng một IP “quen” hoặc thiết bị “đã tin” là bằng chứng đủ cho thao tác nhạy cảm. Thiết bị tin cậy vẫn có thể bị chiếm; vị trí có thể thay đổi do VPN, du lịch hoặc mạng di động.

Đối với yêu cầu **phishing-resistant bắt buộc**, chính sách thích ứng không nên hạ cấp xuống một phương thức phishing được chỉ vì điểm rủi ro tạm thời thấp.

## 15. Phương thức dự phòng và phục hồi quyết định sức mạnh thực tế

Người dùng có thể mất thiết bị, đổi điện thoại, không dùng được sinh trắc học hoặc gặp lỗi kết nối. Chính sách cần giúp họ khôi phục mà **không mở đường chiếm tài khoản**.

### Các đường dự phòng thường gặp

| Cách dự phòng | Lợi ích | Điều cần kiểm soát |
| --- | --- | --- |
| **Khóa bảo mật thứ hai** | Khôi phục nhanh mà vẫn dùng phương thức mạnh | Bảo quản riêng, đăng ký và thu hồi khi mất |
| **Passkey trên thiết bị khác** | Thuận tiện khi thiết bị cũ hỏng | Quy trình liên kết thiết bị và bảo vệ tài khoản đồng bộ |
| **TOTP thứ hai có đăng ký trước** | Độc lập với SMS, phù hợp một số môi trường | Bí mật/counter theo phương thức, bảo vệ seed và thiết bị |
| **Recovery code** | Dùng khi không thể dùng phương tiện chính | Mã khó đoán, dùng một lần, lưu an toàn, giới hạn thử |
| **Helpdesk phục hồi** | Phục vụ các trường hợp không thể tự phục hồi | Xác minh danh tính phù hợp, phân quyền nhân viên, phê duyệt và audit |
| **SMS/Email cho recovery** | Có thể thuận tiện với người dùng nhất định | Không dùng làm đường yếu mặc định cho tài khoản yêu cầu chống phishing |

**Recovery code không tự trở thành MFA hai yếu tố** chỉ vì là một chuỗi bí mật khác. Nó phải được xem như một phương thức đặc biệt để phục hồi, có ngân sách thử, thông báo và kiểm soát phù hợp.

### Quy tắc quản lý vòng đời

1. Người dùng cần được **khuyến khích hoặc yêu cầu đăng ký dự phòng** theo rủi ro trước khi mất thiết bị.
2. **Thêm phương tiện mới** phải có xác minh quyền kiểm soát phương tiện và xác thực lại theo chính sách.
3. **Xóa yếu tố cũ** không được làm mất khả năng truy cập một cách bất ngờ hoặc mở đường yếu trái chính sách.
4. **Thu hồi credential bị mất** phải có hiệu lực ở dịch vụ xác minh, không chỉ biến mất trên giao diện.
5. Sau khi recovery, phải đánh giá **phiên đang hoạt động, quyền đặc biệt và thông báo**.
6. Đường hỗ trợ thủ công cần bảo vệ trước social engineering và quyền quản trị bị lạm dụng.

Một phương thức “rẻ khi sử dụng” nhưng mỗi trường hợp mất điện thoại đều cần nhiều ngày chờ hỗ trợ có thể không còn rẻ khi tính TCO và tác động tới công việc.

## 16. Ba tình huống lựa chọn thực tế

### Tình huống A — Nền tảng khách hàng với hàng trăm nghìn người dùng

**Bài toán:** người dùng sử dụng thiết bị rất đa dạng; nhóm không có smartphone vẫn cần tiếp cận.

**Cách tiếp cận:** ưu tiên đăng nhập bằng passkey khi nền tảng hỗ trợ và trải nghiệm phù hợp; duy trì lựa chọn hợp lệ khác theo rủi ro, có kế hoạch giảm phụ thuộc SMS nếu chi phí và gian lận cao. Đầu tư vào onboarding dễ hiểu và quy trình recovery có bảo vệ.

**Đừng bỏ qua:** khách hàng dùng thiết bị dùng chung, người chưa có passkey, người có nhu cầu trợ năng và việc tài khoản đồng bộ có thể bị chiếm.

### Tình huống B — Đội quản trị hệ thống nội bộ

**Bài toán:** tài khoản có thể thay đổi cấu hình hạ tầng hoặc truy cập dữ liệu quan trọng; phishing có tác động nghiêm trọng.

**Cách tiếp cận:** đặt tiêu chí chống phishing làm yêu cầu bắt buộc, lựa chọn khóa FIDO2 với UV hoặc phương thức tương đương được đánh giá; cấp khóa dự phòng và quản lý thiết bị. Tách quyền quản trị thường xuyên khỏi quyền khẩn cấp.

**Đừng bỏ qua:** break-glass phải có bảo vệ, hạn thời gian, giám sát, phê duyệt và đánh giá sau sử dụng. Không dùng email hoặc SMS làm đường reset không kiểm chứng.

### Tình huống C — Dịch vụ tài chính xác nhận giao dịch

**Bài toán:** một kẻ tấn công có thể không cần đăng nhập lâu dài mà chỉ cần khiến người dùng xác nhận nhầm một giao dịch.

**Cách tiếp cận:** ngoài xác thực tài khoản, cần **liên kết yêu cầu xác nhận với đúng thông tin giao dịch** và chính sách phân quyền/hạn mức; dùng phương thức đủ mạnh trước phishing và lừa đảo. Giảm thao tác dễ chấp thuận mù quáng.

**Đừng bỏ qua:** một lần đăng nhập bằng passkey không tự chứng minh người dùng đã hiểu hoặc đồng ý với **người nhận và số tiền** của giao dịch. Đây là bài toán kết hợp xác thực, xác nhận ý định và kiểm soát nghiệp vụ.

## 17. Triển khai theo giai đoạn thay vì áp một lần cho tất cả

Một chương trình MFA khả thi thường có các giai đoạn:

**Giai đoạn 1 — Khảo sát.** Phân loại tài khoản, kiểm kê phương thức đang dùng, phát hiện tài khoản không MFA, thống kê rủi ro phishing, thiết bị và sự cố hỗ trợ.

**Giai đoạn 2 — Thí điểm.** Dùng nhóm đại diện gồm người dùng kỹ thuật, nhân viên không chuyên, người làm việc từ xa, người dùng thiết bị cũ và người cần hỗ trợ tiếp cận. Test đăng ký, xác thực, mất thiết bị và phục hồi.

**Giai đoạn 3 — Chốt chính sách.** Xác định phương thức đạt yêu cầu cho từng nhóm, không chấp nhận hạ cấp tự do và xây dựng quy trình ngoại lệ/break-glass.

**Giai đoạn 4 — Mở rộng.** Cấp phương tiện và hướng dẫn, hỗ trợ người chưa đăng ký, giám sát lỗi. Không tự động tắt tài khoản có vấn đề nếu chưa có đường hỗ trợ hợp lệ.

**Giai đoạn 5 — Đo và cải tiến.** So sánh tỷ lệ hoàn tất đăng ký/đăng nhập, thời gian, chi phí hỗ trợ, số sự cố và mức rủi ro còn lại.

### Số liệu nên theo dõi

| Chỉ số | Giúp trả lời |
| --- | --- |
| Tỷ lệ tài khoản có phương thức đáp ứng chính sách | Độ phủ bảo mật thực tế là bao nhiêu? |
| Tỷ lệ đăng nhập bằng phương thức chống phishing | Có đang chuyển khỏi cơ chế dễ bị chuyển tiếp mã không? |
| Tỷ lệ hoàn tất đăng ký và đăng nhập | Người dùng có thực sự sử dụng được không? |
| Trung vị và p95 thời gian đăng nhập | Ai đang mất nhiều thời gian hoặc gặp sự cố? |
| Số lần resend và xác thực thất bại | Kênh/phương thức có ổn định không? |
| Ticket mất thiết bị, đổi máy và recovery | TCO hỗ trợ đang tăng ở đâu? |
| Chi phí gửi SMS/thoại và số lần gửi bị chặn | Có lạm dụng hoặc tốn phí bất thường không? |
| Sự cố phishing/chiếm tài khoản và thời gian khắc phục | Lợi ích bảo mật có xuất hiện không? |
| Tỷ lệ sử dụng phương án dự phòng yếu | Có đường hạ cấp cần khắc phục không? |

Không ghi **OTP đang còn hiệu lực, khóa riêng, mã recovery hay dữ liệu sinh trắc học** để làm báo cáo. Dữ liệu đo lường cũng cần được giới hạn quyền truy cập và thời gian giữ.

## 18. Sai lầm thường gặp khi so sánh phương thức

| Nhận định sai | Cách sửa |
| --- | --- |
| “Có hai màn hình nên chắc chắn là MFA” | Kiểm tra **nhóm yếu tố** và tính độc lập thực tế |
| “Ứng dụng OTP không có cước nên miễn phí” | Tính thêm hỗ trợ, thiết bị, mất quyền và recovery |
| “SMS rẻ và tiện nên phù hợp mọi tài khoản” | Xem SIM swap, phishing, cước gửi và rủi ro vai trò đặc quyền |
| “Number matching làm push chống phishing như FIDO2” | Number matching giảm blind approval; **không tự ràng buộc origin** |
| “Dùng vân tay nghĩa máy chủ đã xác minh mẫu vân tay” | Có thể chỉ là UV cục bộ để dùng khóa |
| “Passkey nào cũng có cùng mức đảm bảo” | Phân biệt UV/UP, synced/device-bound, bảo vệ khóa và recovery |
| “Khóa vật lý đắt nên chắc chắn TCO cao nhất” | So chi phí nhiều năm và tổn thất do phishing/hỗ trợ |
| “Thay mật khẩu là đủ khi mất authenticator” | Phải quản lý **credential và session** liên quan |
| “Đã dùng FIDO2 thì không cần chống malware/chiếm phiên” | Vẫn cần bảo vệ thiết bị, session, phân quyền và quản lý vòng đời |
| “Có recovery qua email thì mọi người đều được phục hồi an toàn” | Đánh giá chiếm email và chính sách xác minh người thật |
| “Phương thức phổ biến nhất chắc chắn tốt nhất” | Phải phù hợp threat model, thiết bị và tiêu chí bảo đảm |
| “Cần một cách duy nhất cho mọi đối tượng” | Phân nhóm theo rủi ro, tiếp cận, hệ thống và vai trò |

## 19. Bài tập thực hành và thảo luận

**Bài 1 — Lập bảng đánh giá.** Chọn bốn phương thức SMS, TOTP, push number matching và passkey. Chấm theo các tiêu chí: chống phishing, phụ thuộc kênh, rủi ro mất thiết bị, khả năng tiếp cận và hỗ trợ. Ghi rõ giả định thay vì chỉ xếp hạng tuyệt đối.

**Bài 2 — Tính TCO.** Với 1.000 người dùng cần hai SMS mỗi tháng, dùng phép tính ở mục 11. Thêm giả định về đơn giá tin, tỷ lệ resend và số ticket hỗ trợ. So với phương án TOTP có phí gửi bằng 0 nhưng tốn hỗ trợ đổi máy; không được bỏ sót khoản nào?

**Bài 3 — Phân tích AiTM.** Một trang giả thu mật khẩu và OTP TOTP rồi chuyển tiếp tới dịch vụ thật. Giải thích vì sao OTP đúng vẫn có thể bị lạm dụng và tại sao WebAuthn có đặc tính phòng vệ khác.

**Bài 4 — Xem lại thông báo push.** Người dùng nhận 20 push đăng nhập trong khi không thao tác gì. Hãy đề xuất giới hạn gửi, nội dung hiển thị, number matching và luồng báo cáo bất thường.

**Bài 5 — Chính sách quản trị viên.** Thiết kế các phương thức được chấp nhận cho người có quyền cao, yêu cầu UV/step-up, khóa dự phòng, đường break-glass và quy trình mất khóa. Giải thích vì sao không để SMS làm fallback tùy ý.

**Bài 6 — Người không có smartphone.** Đề xuất ít nhất hai lựa chọn phù hợp với nhóm người dùng không cài được ứng dụng xác thực; đánh giá chi phí cấp phát và khả năng phục hồi.

**Bài 7 — Khôi phục tài khoản.** Một người mất điện thoại chứa passkey nhưng vẫn có thiết bị dự phòng. Thiết kế luồng đăng nhập, thu hồi phương tiện mất và đăng ký phương tiện mới. Đánh giá trường hợp không còn bất kỳ thiết bị nào.

**Bài 8 — Thiết kế theo giao dịch.** So sánh việc đăng nhập tài khoản với việc phê duyệt giao dịch tài chính. Nêu những trường cần liên kết vào xác nhận và lý do xác thực mạnh chưa tự chứng minh ý định của người dùng.

**Bài 9 — Phân tích điểm lỗi chung.** Người dùng lưu mật khẩu và seed TOTP trên cùng điện thoại. Xác định kiểu tấn công nào có thể ảnh hưởng cả hai và chính sách thiết bị nào giúp giảm rủi ro.

**Bài 10 — Xây dựng lộ trình chuyển đổi.** Một tổ chức đang dùng chủ yếu SMS muốn tăng khả năng chống phishing trong hai năm. Đề xuất ba giai đoạn triển khai, chỉ số thành công, nhóm ưu tiên và cơ chế xử lý người dùng chưa sẵn sàng.

### Câu hỏi tự đánh giá

1. Vì sao không có một phương thức MFA tối ưu cho mọi tài khoản?
2. Chống lộ mật khẩu khác chống phishing thời gian thực ở điểm nào?
3. Vì sao TOTP không bị SIM swap trực tiếp như SMS nhưng vẫn có nguy cơ phishing?
4. Number matching giải quyết điểm yếu nào của push và giới hạn của nó là gì?
5. WebAuthn dùng đặc điểm giao thức nào để giảm nguy cơ chuyển tiếp mã qua trang giả?
6. Vì sao security key có UP chưa chắc đáp ứng yêu cầu UV?
7. Passkey đồng bộ và credential gắn thiết bị khác nhau chủ yếu ở rủi ro vòng đời nào?
8. Chi phí nào cần tính khi so TOTP, SMS và khóa vật lý trong ba năm?
9. Vì sao sinh trắc học thường không cần được gửi về máy chủ để đăng nhập bằng passkey?
10. Người dùng đã xác thực mạnh nhưng không có quyền xóa tài liệu có được phép xóa không?
11. Recovery qua email không được bảo vệ có thể làm yếu FIDO2 như thế nào?
12. Chọn phương thức cho người không có smartphone cần tính tới những yếu tố nào?
13. Step-up có thể yêu cầu lúc nào và có tự cấp quyền nghiệp vụ không?
14. Tại sao nên đo p95 thời gian đăng nhập bên cạnh thời gian trung vị?
15. Chính sách bắt buộc phương thức chống phishing có nên cho hạ cấp xuống SMS chỉ vì IP đang quen thuộc không?

## 20. Checklist lựa chọn và ban hành chính sách

- [ ] Đã phân loại tài khoản, tài sản và hành động theo mức độ rủi ro.
- [ ] Đã xác định kiểu tấn công ưu tiên: phishing, chiếm kênh, malware, chiếm phiên và recovery.
- [ ] Có tiêu chí tối thiểu về MFA, phishing resistance và UV khi cần.
- [ ] Phân biệt **chống lộ mật khẩu** với **chống phishing chuyển tiếp theo thời gian thực**.
- [ ] Đã xem xét khả năng tiếp cận, thiết bị không tương thích và người không có smartphone.
- [ ] Đã tính **TCO nhiều năm**, gồm thiết bị, gửi mã, hỗ trợ, khôi phục và rủi ro còn lại.
- [ ] Phương thức dự phòng và recovery được bảo vệ tương xứng, không tạo đường hạ cấp dễ.
- [ ] Thêm/xóa authenticator có xác thực lại, thông báo, thu hồi và audit.
- [ ] Có chính sách cho tài khoản đặc quyền, step-up và break-glass.
- [ ] Có kế hoạch thí điểm, đào tạo và triển khai theo giai đoạn.
- [ ] Theo dõi tỷ lệ sử dụng phương thức mạnh, thất bại, chi phí hỗ trợ và sự cố thực tế.
- [ ] Có quy trình xem xét lại chính sách khi mối đe dọa, nền tảng và nhu cầu người dùng thay đổi.

## 21. Ghi nhớ

- **Lựa chọn MFA là bài toán rủi ro và chi phí vòng đời**, không chỉ so số bước đăng nhập hoặc giá mua thiết bị.
- **SMS/thoại, TOTP và push** đều có thể tăng bảo vệ trước việc chỉ lộ mật khẩu nhưng không tự chống phishing chuyển tiếp thời gian thực.
- **WebAuthn/passkey và khóa FIDO2** có ưu thế chống phishing nhờ bằng chứng mật mã ràng buộc với dịch vụ; mức bảo đảm còn phụ thuộc UV, bảo vệ khóa và recovery.
- **Chi phí sử dụng gồm cả thời gian, khả năng tiếp cận, thiết bị, hỗ trợ, sự cố và khôi phục**. Phương thức không thu phí mỗi lần dùng vẫn có chi phí.
- **Chính sách cần phân tầng theo rủi ro**: phương thức phù hợp cho người dùng phổ thông không nhất thiết đủ cho quản trị viên hoặc giao dịch nhạy cảm.
- **Phương thức dự phòng là một phần của hệ thống an ninh**. Đường reset yếu có thể làm mất lợi ích của MFA mạnh.
- **MFA không thay thế bảo vệ phiên, phân quyền hoặc xác nhận ý định giao dịch**; cần đo lường hiệu quả và cải tiến sau triển khai.
