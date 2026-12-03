# Phishing simulation

## 1. Phishing simulation là gì?

**Phishing simulation (mô phỏng lừa đảo qua mạng)** là hoạt động kiểm tra có kiểm soát, trong đó tổ chức tạo ra các tình huống giả lập giống một số dấu hiệu của email, tin nhắn hoặc trang web lừa đảo để đánh giá khả năng nhận diện, báo cáo và xử lý của người tham gia. Mục tiêu là giúp nhân viên nhận biết rủi ro, thực hành phản ứng an toàn và cải thiện chương trình bảo vệ con người trong hệ thống an toàn thông tin.

Một chương trình mô phỏng có thể gửi thông điệp giả lập đến một nhóm đã được phê duyệt, quan sát hành vi ở mức tối thiểu cần thiết như mở thông điệp, nhấp vào liên kết mô phỏng hoặc sử dụng nút báo cáo phishing, sau đó cung cấp hướng dẫn phù hợp. Mô phỏng cần dùng hạ tầng và nội dung được kiểm soát, không triển khai mã độc, không thu thập mật khẩu thật và không đưa người tham gia vào một giao dịch có hậu quả thực tế.

Ví dụ, nhân viên nhận được một email giả lập thông báo có tài liệu nội bộ cần xem. Liên kết dẫn đến trang huấn luyện do tổ chức kiểm soát, giải thích dấu hiệu cần chú ý và cách báo cáo. Hệ thống ghi nhận sự kiện nhấp ở mức cần thiết để đánh giá xu hướng, nhưng không yêu cầu hoặc lưu mật khẩu thật. Người tham gia được hướng dẫn ngay về cách kiểm tra người gửi, địa chỉ liên kết và tính bất thường của yêu cầu.

Trong module **SECURITY_GOVERNANCE_RISK**, phishing simulation là một biện pháp hỗ trợ văn hóa an toàn thông tin và quản lý rủi ro con người. Kết quả cần được liên kết với nhận thức, quy trình báo cáo, kiểm soát email, incident response và cải tiến đào tạo; không nên sử dụng một tỷ lệ nhấp đơn lẻ để kết luận một cá nhân hoặc toàn tổ chức có mức rủi ro cao.

## 2. Mục tiêu của chương trình mô phỏng

Phishing simulation có thể hỗ trợ các mục tiêu sau:

- Đánh giá khả năng nhận diện dấu hiệu lừa đảo trong bối cảnh công việc.
- Kiểm tra nhân viên có biết cách báo cáo email hoặc tin nhắn đáng ngờ không.
- Đánh giá mức độ dễ bị ảnh hưởng của các nhóm, quy trình hoặc kênh giao tiếp.
- Kiểm tra quy trình tiếp nhận, phân loại và xử lý báo cáo phishing.
- Xác định nhu cầu đào tạo theo vai trò và tình huống.
- Đo sự thay đổi hành vi qua nhiều đợt mô phỏng có thiết kế nhất quán.
- Kiểm tra phối hợp giữa nhân viên, service desk, SOC và nhóm ứng phó.
- Cung cấp dữ liệu tổng hợp để cải thiện chính sách, công cụ và quy trình.

Mục tiêu chính là cải thiện năng lực phòng vệ và khả năng báo cáo sớm. Mô phỏng không phải cuộc thi tìm người “mắc bẫy”, không phải công cụ duy nhất để đánh giá hiệu suất cá nhân và không thay thế kiểm soát kỹ thuật như xác thực đa yếu tố, lọc email, bảo vệ trình duyệt hoặc quản lý danh tính.

## 3. Phân biệt phishing simulation với phishing thực tế

| Đặc điểm | Phishing simulation | Phishing thực tế |
|---|---|---|
| Mục đích | Đào tạo, kiểm tra quy trình và cải thiện kiểm soát | Lừa người nhận để chiếm thông tin, tiền, quyền truy cập hoặc dữ liệu |
| Phê duyệt | Có phạm vi, chủ sở hữu, thời gian và người phê duyệt | Không có sự chấp thuận hợp lệ của tổ chức hoặc người nhận |
| Hạ tầng | Domain, trang đích và hệ thống đo lường được kiểm soát | Hạ tầng do đối tượng tấn công kiểm soát hoặc thay đổi |
| Dữ liệu | Thu thập tối thiểu các sự kiện mô phỏng | Có thể tìm cách thu thập thông tin xác thực hoặc dữ liệu nhạy cảm |
| Tác động | Được giới hạn, có kế hoạch dừng và hỗ trợ | Có thể gây thiệt hại tài chính, dữ liệu và vận hành |
| Kết thúc | Có thông tin giải thích và hướng dẫn học tập | Có thể tiếp tục khai thác hoặc tái sử dụng thông tin |

Người tham gia không nhất thiết biết chính xác thời điểm diễn ra một chiến dịch, nhưng tổ chức cần có cơ chế quản trị và truyền thông phù hợp để hoạt động được thực hiện hợp pháp, tương xứng và không gây tổn hại. Cần phân biệt mô phỏng đã được phê duyệt với một email lừa đảo thật để nhân viên không mất niềm tin vào kênh thông báo nội bộ.

## 4. Nguyên tắc thiết kế có trách nhiệm

Một chương trình mô phỏng cần tuân thủ các nguyên tắc:

1. **Mục tiêu học tập rõ ràng:** mỗi chiến dịch phải kiểm tra một hoặc một số hành vi cụ thể.
2. **Phạm vi được phê duyệt:** xác định nhóm, kênh, thời gian, nhà cung cấp và người chịu trách nhiệm.
3. **Tác động tối thiểu:** không làm gián đoạn công việc, gây hoảng sợ hoặc tạo hậu quả thực tế.
4. **Không thu thập bí mật:** không yêu cầu hoặc lưu mật khẩu, mã OTP, token, khóa hay dữ liệu nhạy cảm thật.
5. **Không triển khai payload gây hại:** không dùng mã độc, exploit, macro độc hại hoặc tệp thực thi.
6. **Bảo vệ quyền riêng tư:** thu thập dữ liệu tối thiểu, giới hạn truy cập và thời hạn lưu.
7. **Không làm nhục người tham gia:** không công khai danh sách người nhấp, không dùng kết quả để bêu tên.
8. **Có đường hỗ trợ:** người tham gia có thể báo cáo nhầm, yêu cầu giải thích hoặc cần hỗ trợ sau mô phỏng.
9. **Có khả năng dừng:** có kill switch, đầu mối liên hệ và quy trình xử lý khi chiến dịch gây tác động ngoài dự kiến.
10. **Đo lường để cải thiện:** kết quả được dùng để cải tiến nội dung, đào tạo và kiểm soát kỹ thuật.

Mô phỏng không được giả danh cơ quan nhà nước, cơ quan thực thi pháp luật, tổ chức y tế hoặc cá nhân cụ thể theo cách có thể gây hoảng sợ hay tạo hậu quả. Cần tránh các chủ đề nhạy cảm như mất việc, bệnh tật, tang lễ, khủng hoảng gia đình hoặc tình huống khẩn cấp cá nhân. Không sử dụng nội dung có tính phân biệt, đe dọa hoặc khai thác hoàn cảnh riêng tư.

## 5. Xác định mục tiêu hành vi và nhóm tham gia

Trước khi chọn kịch bản, cần xác định hành vi muốn quan sát. Ví dụ:

- Nhận diện tên miền người gửi không khớp với tổ chức.
- Kiểm tra địa chỉ liên kết trước khi mở.
- Không cung cấp thông tin xác thực qua liên kết trong email.
- Xác minh yêu cầu thanh toán hoặc thay đổi tài khoản qua kênh độc lập.
- Báo cáo thông điệp đáng ngờ bằng nút hoặc quy trình chính thức.
- Không chuyển tiếp email đáng ngờ theo cách làm lộ thêm nội dung.
- Liên hệ service desk hoặc SOC khi đã nhấp vào liên kết hoặc cung cấp thông tin.

Nhóm tham gia có thể được phân theo vai trò và mức độ tiếp xúc:

| Nhóm | Bối cảnh rủi ro | Trọng tâm học tập |
|---|---|---|
| Nhân viên văn phòng | Email, tài liệu chia sẻ, lịch họp và thông báo nội bộ | Xác minh người gửi, liên kết và tệp đính kèm |
| Tài chính/kế toán | Hóa đơn, thanh toán, thay đổi tài khoản nhận tiền | Xác minh yêu cầu qua kênh độc lập và tuân thủ quy trình phê duyệt |
| Nhân sự | Hồ sơ nhân viên, tuyển dụng, bảng lương | Bảo vệ dữ liệu cá nhân và xác minh yêu cầu truy cập |
| Quản trị hệ thống | Cảnh báo kỹ thuật, yêu cầu quyền và thông báo nhà cung cấp | Kiểm tra nguồn, giới hạn quyền và báo cáo hành vi bất thường |
| Lãnh đạo/quản lý | Lịch họp, báo cáo, yêu cầu phê duyệt | Xác minh yêu cầu có thẩm quyền và chống giả mạo danh tính |
| Nhóm hỗ trợ khách hàng | Yêu cầu hỗ trợ, khiếu nại và tài liệu khách hàng | Xác minh danh tính, bảo vệ dữ liệu và báo cáo dấu hiệu lừa đảo |

Không nên mặc định một nhóm có mức độ rủi ro cao chỉ dựa trên chức danh. Cần kết hợp nhiệm vụ thực tế, quyền truy cập, loại dữ liệu và kết quả đánh giá rủi ro. Nếu nhóm quá nhỏ, dữ liệu báo cáo cần được tổng hợp để tránh nhận diện cá nhân ngoài mục đích đã thông báo.

## 6. Quản trị chương trình và phê duyệt

Một chiến dịch cần có chủ sở hữu, mục tiêu, phạm vi, kịch bản, phương pháp đo, lịch thực hiện và kế hoạch ứng phó. Trước khi gửi mô phỏng, cần phê duyệt tối thiểu:

- Mục tiêu học tập và hành vi được đánh giá.
- Nhóm tham gia và nhóm được loại trừ.
- Kênh, nội dung, domain và trang đích mô phỏng.
- Nhà cung cấp hoặc nền tảng được sử dụng.
- Dữ liệu được thu thập, mục đích, quyền truy cập và thời hạn lưu.
- Cách thông báo, hỗ trợ và đào tạo sau mô phỏng.
- Tiêu chí dừng chiến dịch và người có quyền dừng.
- Phương án nếu email bị hiểu là sự cố thật.
- Cách báo cáo kết quả và người nhận báo cáo.

### 6.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Bảo trợ chương trình, phê duyệt mục tiêu và nguồn lực |
| Security awareness/program owner | Thiết kế chiến dịch, quản lý lịch, nội dung và kết quả |
| CISO/security governance | Bảo đảm chương trình phù hợp chính sách, khẩu vị rủi ro và cơ chế giám sát |
| SOC/incident response | Tiếp nhận báo cáo, phân biệt mô phỏng với phishing thật và xử lý sự cố |
| HR/People team | Tư vấn tác động nhân sự, truyền thông và nguyên tắc công bằng |
| Legal/Privacy/Compliance | Rà soát cơ sở xử lý dữ liệu, thông báo, hợp đồng và giới hạn sử dụng kết quả |
| IT/email administrator | Cấu hình nền tảng, bảo đảm gửi nhận an toàn và xử lý allowlist cần thiết |
| Business owner/manager | Xác nhận nhóm, bối cảnh công việc và nhu cầu đào tạo |
| Vendor manager | Quản lý nhà cung cấp mô phỏng và evidence của họ |
| Internal audit/assurance | Đánh giá độc lập khi thuộc phạm vi được giao |

Một người có thể kiêm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng quyền phê duyệt, vận hành, truy cập dữ liệu và đánh giá kết quả cần được xác định rõ. Người vận hành chiến dịch không nên tự mở rộng phạm vi hoặc thay đổi mục tiêu sau khi được phê duyệt.

### 6.2. RACI tham khảo

| Hoạt động | Program owner | Security/SOC | HR/Legal/Privacy | Business owner | Executive sponsor |
|---|---|---|---|---|---|
| Xác định mục tiêu | R | C | C | C | A |
| Phê duyệt phạm vi | R | C | C | C | A |
| Thiết kế kịch bản | R | C | C | C | I |
| Rà soát quyền riêng tư | C | C | A/R | I | I |
| Vận hành chiến dịch | A/R | C | I | I | I |
| Tiếp nhận báo cáo | I | A/R | I | I | I |
| Phân tích kết quả | A/R | C | C | C | I |
| Phê duyệt cải tiến | R | C | C | C | A |

R = thực hiện; A = chịu trách nhiệm cuối cùng; C = tham vấn; I = được thông báo. Tổ chức cần điều chỉnh ma trận theo cơ cấu thực tế.

## 7. Chọn kênh và loại kịch bản

Mô phỏng có thể tập trung vào một hoặc nhiều kênh, nhưng cần bắt đầu từ rủi ro và hành vi mục tiêu.

### 7.1. Email simulation

Email thường được dùng để kiểm tra khả năng nhận diện người gửi, tên miền, liên kết, tệp đính kèm và yêu cầu bất thường. Kịch bản nên dùng nội dung giả lập an toàn, liên kết đến trang đích thuộc quyền kiểm soát của tổ chức và không yêu cầu người dùng đăng nhập bằng thông tin thật.

### 7.2. SMS hoặc messaging simulation

Mô phỏng tin nhắn có thể giúp đánh giá việc xác minh yêu cầu, liên kết rút gọn và danh tính người gửi. Cần xác định rõ nhóm tham gia, thiết bị cá nhân hay thiết bị công ty, quy tắc bảo vệ số điện thoại và cách tránh chi phí hoặc tin nhắn ngoài dự kiến.

### 7.3. QR-code simulation

QR code có thể được dùng trong tài liệu hoặc thông báo giả lập để kiểm tra người dùng có xem xét nguồn trước khi quét hay không. Trang đích cần được kiểm soát, không thu thập dữ liệu thiết bị quá mức và không chuyển hướng đến website bên ngoài không được phê duyệt.

### 7.4. Voice hoặc social engineering exercise

Mô phỏng qua điện thoại hoặc tương tác trực tiếp có thể tác động mạnh hơn email. Chỉ thực hiện khi có phê duyệt riêng, phạm vi rõ, kịch bản không gây áp lực hoặc đe dọa và có cách dừng ngay. Không giả danh cơ quan chức năng, người thân hoặc tình huống khẩn cấp cá nhân.

Không cần triển khai tất cả kênh cùng lúc. Nên bắt đầu với kênh có rủi ro phù hợp, sau đó mở rộng khi quy trình, năng lực hỗ trợ và biện pháp bảo vệ dữ liệu đã sẵn sàng.

## 8. Thiết kế kịch bản mô phỏng an toàn

Kịch bản tốt phản ánh dấu hiệu thường gặp nhưng không tạo hậu quả thực tế. Có thể xây dựng theo cấu trúc:

1. **Learning objective:** hành vi cần đánh giá.
2. **Scenario context:** bối cảnh công việc phù hợp và không nhạy cảm.
3. **Observable cues:** dấu hiệu người tham gia có thể nhận ra.
4. **Simulation action:** hành động an toàn được ghi nhận, ví dụ nhấp vào liên kết mô phỏng hoặc báo cáo email.
5. **Learning response:** thông tin giải thích ngay sau hành động.
6. **Measurement:** chỉ số cần thu thập.
7. **Safeguards:** nhóm loại trừ, thời gian dừng, giới hạn dữ liệu và hỗ trợ.

### 8.1. Dấu hiệu nên đưa vào nội dung học

- Tên miền hoặc địa chỉ người gửi không phù hợp.
- Yêu cầu hành động gấp nhưng không có lý do xác minh được.
- Liên kết có đích đến khác với nội dung hiển thị.
- Yêu cầu cung cấp mật khẩu, mã OTP hoặc thông tin thanh toán.
- Tệp hoặc tài liệu không nằm trong quy trình dự kiến.
- Yêu cầu thay đổi tài khoản nhận tiền hoặc thông tin nhà cung cấp.
- Lời chào, chữ ký hoặc cách diễn đạt không phù hợp với ngữ cảnh.
- Thông điệp yêu cầu bỏ qua quy trình phê duyệt thông thường.

### 8.2. Nội dung cần tránh

- Đe dọa mất việc, giảm lương, xử lý kỷ luật hoặc ảnh hưởng đánh giá cá nhân.
- Giả mạo thông báo bệnh tật, tai nạn, tang lễ hoặc khủng hoảng gia đình.
- Khai thác vấn đề sức khỏe, tôn giáo, chính trị, tài chính cá nhân hoặc hoàn cảnh riêng tư.
- Giả danh cơ quan nhà nước, cơ quan thực thi pháp luật hoặc tổ chức y tế.
- Yêu cầu cung cấp mật khẩu thật, OTP, mã khôi phục hoặc dữ liệu khách hàng.
- Tải tệp có macro, script, exploit hoặc mã độc.
- Tạo giao dịch, thay đổi tài khoản thanh toán hoặc gửi dữ liệu ra bên ngoài.
- Gây áp lực khiến người tham gia bỏ qua quy trình an toàn thực tế.

### 8.3. Ví dụ kịch bản trung tính

Một thông điệp giả lập thông báo rằng có tài liệu hướng dẫn quy trình mới được chia sẻ. Nội dung có một số dấu hiệu để người nhận kiểm tra: địa chỉ gửi không khớp tên miền nội bộ và liên kết hiển thị khác với đích đến. Nếu người dùng chọn báo cáo, hệ thống ghi nhận hành vi báo cáo. Nếu người dùng nhấp, trang đích mô phỏng giải thích các dấu hiệu và hướng dẫn cách kiểm tra trước khi mở liên kết.

Ví dụ này kiểm tra khả năng xác minh thông điệp công việc, không cần yêu cầu người tham gia nhập thông tin xác thực hoặc tải tệp.

## 9. Thiết kế trang đích và phản hồi học tập

Trang đích sau hành động mô phỏng là cơ hội đào tạo quan trọng. Nội dung nên:

- Thông báo đây là hoạt động mô phỏng đã được tổ chức phê duyệt.
- Giải thích mục tiêu học tập một cách tôn trọng.
- Chỉ ra dấu hiệu có thể quan sát trong thông điệp.
- Hướng dẫn hành động an toàn lần sau.
- Nêu cách báo cáo email hoặc tin nhắn đáng ngờ.
- Cung cấp đầu mối hỗ trợ nếu người tham gia đã thực hiện hành động gây lo lắng.
- Không hiển thị thông tin nhạy cảm hoặc so sánh cá nhân với đồng nghiệp.

Phản hồi nên xuất hiện kịp thời, ngắn gọn và có ví dụ. Tránh ngôn ngữ như “bạn đã thất bại” hoặc “bạn là mắt xích yếu”. Có thể diễn đạt: “Đây là mô phỏng phishing. Trước khi mở liên kết, hãy kiểm tra người gửi, tên miền và đích đến; nếu chưa chắc chắn, dùng nút Report Phishing.”

Nếu người tham gia báo cáo đúng, cần ghi nhận hành vi tích cực. Có thể gửi lời cảm ơn hoặc phản hồi rằng báo cáo đã được tiếp nhận; tránh tiết lộ liệu một chiến dịch đang chạy ở nhóm khác.

## 10. Quy trình triển khai chiến dịch

### Bước 1. Xác định mục tiêu và cơ sở rủi ro

Chọn hành vi cần cải thiện dựa trên đánh giá rủi ro, sự cố, báo cáo phishing thật, kết quả đào tạo trước và thay đổi môi trường. Tránh chạy chiến dịch chỉ vì đến lịch mà không xác định mục tiêu.

### Bước 2. Xác định nhóm và phạm vi

Ghi nhóm tham gia, quy mô, đơn vị, kênh, thời gian và nhóm cần loại trừ. Xác định các yếu tố ảnh hưởng như nhân viên mới, nghỉ phép, ca trực, thiết bị dùng chung hoặc nhóm đang xử lý tình huống đặc biệt.

### Bước 3. Rà soát quyền riêng tư và tác động nhân sự

Xác định dữ liệu được thu thập, cơ sở xử lý, người truy cập, thời hạn lưu, cách báo cáo và giới hạn sử dụng. Tham vấn HR, Legal, Privacy hoặc đại diện phù hợp theo quy định nội bộ.

### Bước 4. Thiết kế kịch bản và safeguards

Chọn bối cảnh trung tính, dấu hiệu học tập, hành động mô phỏng và phản hồi. Xác nhận không có payload gây hại, không thu thập bí mật và không tạo giao dịch thật.

### Bước 5. Phê duyệt và kiểm tra kỹ thuật

Phê duyệt nội dung, phạm vi, lịch, domain, trang đích, nền tảng và kế hoạch dừng. Kiểm thử nội bộ để xác minh liên kết, hiển thị, logging, báo cáo và xử lý lỗi.

### Bước 6. Thông báo các nhóm vận hành cần biết

SOC, service desk, IT và incident manager cần biết cách phân biệt hoạt động mô phỏng với phishing thật trong phạm vi được phép. Không công khai danh sách người nhận hoặc chi tiết kịch bản rộng hơn nhu cầu.

### Bước 7. Thực hiện chiến dịch

Gửi theo lịch đã duyệt, giám sát tình trạng gửi, trang đích, báo cáo và phản hồi. Dừng nếu có tác động ngoài dự kiến, nhầm lẫn diện rộng hoặc dấu hiệu ảnh hưởng hệ thống thật.

### Bước 8. Cung cấp phản hồi và đào tạo

Hiển thị trang đích học tập, gửi hướng dẫn phù hợp và cung cấp đào tạo bổ sung theo nhu cầu. Đảm bảo người tham gia biết cách báo cáo email thật.

### Bước 9. Phân tích kết quả

Đánh giá các chỉ số theo nhóm và mục tiêu, xem xét giới hạn đo lường, yếu tố gây nhiễu và mức độ đại diện. Không kết luận từ một chỉ số duy nhất.

### Bước 10. Cải tiến và báo cáo

Ghi nhận bài học, cập nhật chương trình đào tạo, quy trình báo cáo, cấu hình email và kế hoạch kiểm tra tiếp theo. Báo cáo kết quả tổng hợp cho đúng đối tượng.

~~~mermaid
flowchart TD
    A[Chọn mục tiêu từ rủi ro] --> B[Xác định nhóm và phạm vi]
    B --> C[Rà soát privacy và tác động]
    C --> D[Thiết kế kịch bản và safeguards]
    D --> E[Phê duyệt và kiểm tra kỹ thuật]
    E --> F[Thông báo nhóm vận hành cần biết]
    F --> G[Triển khai và giám sát]
    G --> H[Phản hồi và đào tạo]
    H --> I[Phân tích kết quả]
    I --> J[Cải tiến và báo cáo]
~~~

## 11. Bảo vệ quyền riêng tư và dữ liệu người tham gia

Kết quả mô phỏng có thể liên quan đến nhân viên và hành vi của họ. Tổ chức cần xác định mục đích, cơ sở xử lý, phạm vi dữ liệu và quyền truy cập trước khi triển khai.

### 11.1. Nguyên tắc tối thiểu hóa dữ liệu

Chỉ thu thập những gì cần thiết cho mục tiêu, ví dụ:

- Mã chiến dịch và nhóm tham gia.
- Thời điểm gửi và trạng thái gửi ở mức cần thiết.
- Sự kiện báo cáo hoặc tương tác mô phỏng.
- Nhóm vai trò hoặc đơn vị ở mức tổng hợp.
- Trạng thái hoàn thành đào tạo.

Không thu thập mật khẩu, OTP, token, nội dung hộp thư cá nhân, dữ liệu khách hàng hoặc nội dung không liên quan. Nếu nền tảng có khả năng ghi nhận IP, thiết bị hoặc dữ liệu định danh chi tiết, cần đánh giá tính cần thiết, thông báo, giới hạn truy cập và thời hạn lưu.

### 11.2. Phân quyền truy cập

Kết quả định danh cá nhân chỉ nên được xem bởi những vai trò có nhu cầu công việc hợp lệ, chẳng hạn người quản lý chương trình hoặc nhóm hỗ trợ đào tạo được ủy quyền. Báo cáo lãnh đạo thường nên dùng dữ liệu tổng hợp theo nhóm đủ lớn để tránh nhận diện cá nhân.

### 11.3. Thời hạn lưu và hủy

Xác định thời hạn lưu dữ liệu chiến dịch, hồ sơ đào tạo và bằng chứng phê duyệt. Khi hết mục đích hoặc thời hạn, xóa hoặc ẩn danh theo chính sách. Nếu cần lưu để so sánh xu hướng, ưu tiên dữ liệu tổng hợp hoặc mã hóa định danh.

### 11.4. Công bằng và hỗ trợ

Không dùng một lần nhấp vào liên kết làm căn cứ duy nhất cho kỷ luật hoặc đánh giá hiệu suất. Cần xem vai trò, ngữ cảnh, khả năng tiếp cận, thời điểm, chất lượng nội dung và các yếu tố kỹ thuật. Người tham gia phải có kênh để đặt câu hỏi, báo cáo sự cố hoặc yêu cầu xem xét dữ liệu.

## 12. Phân biệt tương tác tự động và hành vi người dùng

Các hệ thống bảo vệ email, cổng an toàn, preview bot và công cụ quét liên kết có thể tự động mở hoặc kiểm tra URL. Vì vậy, số lần mở hoặc nhấp không luôn phản ánh hành vi của con người.

Khi thiết kế đo lường, cần:

- Xác định nền tảng có nhận diện bot hoặc link scanner không.
- Dùng chỉ số có thể phân biệt tương tác tự động và người dùng nếu có cơ sở kỹ thuật.
- Không coi pixel mở email là chỉ số đáng tin cậy duy nhất.
- Kiểm tra sự kiện bất thường, thời điểm và chuỗi tương tác.
- Ghi rõ giới hạn đo lường trong báo cáo.
- Không cố vượt qua cơ chế bảo vệ của thiết bị hoặc nền tảng chỉ để tăng độ chính xác thống kê.

Nếu không thể phân biệt đáng tin cậy, báo cáo nên nêu số liệu là tương tác được ghi nhận, không khẳng định tất cả là hành vi của người dùng.

## 13. Chỉ số đánh giá hiệu quả

Một chương trình tốt đánh giá nhiều hành vi và kết quả. Các chỉ số có thể gồm:

| Chỉ số | Cách hiểu | Giới hạn cần lưu ý |
|---|---|---|
| Delivery rate | Tỷ lệ thông điệp được hệ thống ghi nhận gửi thành công | Không chứng minh người dùng đã nhận hoặc nhìn thấy |
| Report rate | Tỷ lệ người tham gia báo cáo thông điệp mô phỏng | Cần xác định mẫu số và cách xử lý báo cáo trùng |
| Click rate | Tỷ lệ có sự kiện nhấp được ghi nhận | Có thể bị ảnh hưởng bởi link scanner hoặc preview bot |
| Interaction rate | Tỷ lệ thực hiện hành động mô phỏng đã định nghĩa | Phải mô tả rõ hành động và cách đo |
| Time to report | Thời gian từ khi gửi đến khi báo cáo hợp lệ đầu tiên hoặc báo cáo của từng người | Phụ thuộc thời điểm người dùng làm việc và nhịp gửi |
| Training completion | Tỷ lệ hoàn thành nội dung học tập sau mô phỏng | Hoàn thành không đồng nghĩa đã thay đổi hành vi |
| Repeat interaction | Tỷ lệ tái diễn hành vi trong các đợt so sánh được | Cần cùng định nghĩa và xem xét khác biệt kịch bản |
| Correct reporting quality | Mức độ báo cáo có đủ thông tin và đúng kênh | Không khuyến khích gửi dữ liệu nhạy cảm trong báo cáo |
| Incident handling time | Thời gian SOC/service desk tiếp nhận và phân loại báo cáo | Cần tách thời gian mô phỏng và phishing thật |

### 13.1. Không dùng click rate làm thước đo duy nhất

Click rate dễ hiểu nhưng không phản ánh đầy đủ năng lực phòng vệ. Một người có thể nhấp rồi nhận ra dấu hiệu và báo cáo ngay; người khác không nhấp nhưng cũng không biết cách báo cáo. Chỉ số report rate và thời gian báo cáo có thể cho thấy hành vi phòng vệ tích cực hơn.

Không nên đặt mục tiêu “click rate bằng không” nếu điều đó khiến nhân viên sợ báo cáo hoặc che giấu sai sót. Một môi trường có nhiều báo cáo đáng tin cậy có thể phản ánh văn hóa an toàn tốt hơn, ngay cả khi chiến dịch vẫn ghi nhận một số tương tác.

### 13.2. Xác định mẫu số

Khi báo cáo tỷ lệ, phải nêu rõ mẫu số là số thông điệp gửi thành công, số người tham gia hợp lệ hay số người thực sự có cơ hội tương tác. Cần xử lý tài khoản nghỉ phép, email lỗi, người dùng trùng, nhóm được loại trừ và sự kiện tự động.

Ví dụ:

\[
\text{Report rate} =
\frac{\text{Số người tham gia có báo cáo hợp lệ}}
{\text{Số người tham gia đủ điều kiện}}
\times 100\%
\]

Tổ chức cần định nghĩa “báo cáo hợp lệ” và “đủ điều kiện” nhất quán giữa các chiến dịch.

## 14. Phân tích kết quả và so sánh theo thời gian

Không nên so sánh trực tiếp hai chiến dịch nếu kịch bản, nhóm tham gia, thời điểm, kênh hoặc cách đo khác nhau đáng kể. Khi so sánh, cần xem:

- Nhóm người tham gia có tương đồng không?
- Kịch bản có độ khó và dấu hiệu tương đương không?
- Cách gửi, thời gian và môi trường có thay đổi không?
- Nền tảng có thay đổi cách nhận diện bot hoặc link scanner không?
- Người tham gia đã được đào tạo trước đó chưa?
- Có thay đổi trong quy trình báo cáo hoặc công cụ email không?
- Tỷ lệ có thay đổi thực chất hay do mẫu số khác nhau?

### 14.1. Phân tích theo nhóm

Có thể tổng hợp theo đơn vị, vai trò hoặc mức độ tiếp xúc nếu nhóm đủ lớn và việc phân tích đã được phê duyệt. Mục tiêu là xác định nơi cần hỗ trợ thêm, không gắn nhãn cá nhân hoặc tạo bảng xếp hạng mang tính trừng phạt.

### 14.2. Kết hợp dữ liệu định lượng và định tính

Số liệu nên được kết hợp với:

- Phản hồi người tham gia về mức độ rõ ràng của hướng dẫn.
- Các câu hỏi thường gặp sau mô phỏng.
- Lý do nhân viên không báo cáo hoặc không biết kênh báo cáo.
- Thời gian SOC/service desk xử lý báo cáo.
- Sự cố phishing thật và bài học liên quan.
- Đánh giá hiệu quả của email security và quy trình xác minh thanh toán.

Phân tích này giúp xác định vấn đề nằm ở nhận thức, thiết kế quy trình, công cụ hay áp lực công việc.

## 15. Đào tạo sau mô phỏng

Đào tạo cần gắn với hành vi cụ thể và có thể áp dụng ngay:

1. Kiểm tra tên người gửi và tên miền.
2. Đưa con trỏ hoặc xem trước địa chỉ liên kết theo cách an toàn.
3. Không nhập mật khẩu hoặc OTP qua liên kết trong thông điệp không được xác minh.
4. Xác minh yêu cầu thanh toán hoặc thay đổi tài khoản qua kênh độc lập đã biết.
5. Dùng nút Report Phishing hoặc quy trình báo cáo chính thức.
6. Nếu đã nhấp hoặc cung cấp thông tin, báo cáo ngay và làm theo hướng dẫn của SOC/IT.
7. Không xóa hoặc chuyển tiếp tùy tiện thông điệp có thể là bằng chứng.

### 15.1. Đào tạo theo nhu cầu

Nhóm tài chính có thể cần bài học về xác minh thay đổi tài khoản nhận tiền; nhóm quản trị hệ thống cần nội dung về yêu cầu cấp quyền và token; nhóm chăm sóc khách hàng cần nhận diện giả mạo khách hàng hoặc nhà cung cấp. Nội dung cần phù hợp vai trò, không giả định mọi nhân viên đối mặt với cùng loại tình huống.

### 15.2. Học tập lặp lại

Một chiến dịch đơn lẻ thường không đủ để tạo thay đổi bền vững. Có thể kết hợp microlearning, hướng dẫn ngắn, diễn tập báo cáo, thông điệp nhắc lại và nội dung onboarding. Tần suất cần hợp lý để tránh gây mệt mỏi hoặc làm giảm niềm tin vào email nội bộ.

## 16. Khi người tham gia báo cáo phishing thật

Một chương trình mô phỏng không được làm suy yếu quy trình báo cáo sự cố thật. Khi nhân viên gửi báo cáo, SOC hoặc service desk cần:

- Tiếp nhận qua kênh chính thức và cấp mã tham chiếu nếu phù hợp.
- Xác minh thông điệp là mô phỏng hay đáng ngờ thực sự.
- Không yêu cầu nhân viên chuyển tiếp thông tin xác thực hoặc dữ liệu nhạy cảm.
- Nếu là phishing thật, kích hoạt quy trình incident response.
- Nếu là mô phỏng, ghi nhận hành vi báo cáo tích cực và phản hồi phù hợp.
- Nếu chưa xác định, xử lý thận trọng như một báo cáo cần xác minh.

Không nên công khai danh sách người báo cáo hoặc nói rằng một thông điệp “chắc chắn là mô phỏng” khi chưa xác minh. Trong thời gian chưa rõ, ưu tiên xử lý theo quy trình bảo vệ.

## 17. Xử lý sự cố ngoài dự kiến trong chiến dịch

Chiến dịch có thể gây tác động ngoài dự kiến, ví dụ:

- Nhân viên chuyển tiếp mô phỏng đến khách hàng hoặc đối tác.
- Một người dùng báo cáo chiến dịch như sự cố thật và SOC mở incident.
- Trang đích không hoạt động hoặc chuyển hướng sai.
- Thông điệp đến nhóm được loại trừ.
- Dữ liệu người tham gia bị truy cập ngoài phạm vi.
- Domain mô phỏng bị chặn hoặc bị một bên thứ ba hiểu nhầm.
- Nội dung gây lo lắng hoặc ảnh hưởng đến hoạt động nghiệp vụ.

Kế hoạch cần có:

1. Đầu mối nhận báo cáo và người có quyền dừng.
2. Điều kiện kích hoạt kill switch.
3. Cách ngừng gửi và vô hiệu hóa trang đích nếu cần.
4. Kênh thông báo cho SOC, IT, HR, Legal/Privacy và business owner.
5. Cách xử lý dữ liệu đã thu thập và bảo toàn bằng chứng cần thiết.
6. Cách giải thích với người tham gia bị ảnh hưởng.
7. Hậu kiểm và quyết định có tiếp tục chiến dịch hay không.

Nếu có dấu hiệu dữ liệu bị lộ hoặc hệ thống bị xâm nhập, cần kích hoạt quy trình incident response thực tế; không coi đó chỉ là lỗi của chiến dịch mô phỏng.

## 18. Quản lý nhà cung cấp mô phỏng

Nếu dùng nền tảng hoặc vendor bên ngoài, cần đánh giá:

- Dữ liệu nào được gửi cho nhà cung cấp.
- Vị trí lưu trữ và xử lý dữ liệu.
- Subprocessor và quyền truy cập hỗ trợ.
- Cơ chế xác thực quản trị và phân quyền.
- Mã hóa, logging, retention và xóa dữ liệu.
- Quy trình thông báo và xử lý sự cố.
- Khả năng xuất dữ liệu, kiểm toán và chấm dứt dịch vụ.
- Domain, email infrastructure và các cấu hình gửi nhận được sử dụng.
- Khả năng cấu hình giới hạn, nhóm loại trừ và dừng chiến dịch.

Không nên cấp quyền đọc hộp thư hoặc thu thập dữ liệu vượt quá mục tiêu mô phỏng. Hợp đồng cần quy định mục đích xử lý, bảo mật, quyền kiểm tra, thông báo sự cố, thời hạn lưu và xóa dữ liệu.

## 19. Ví dụ thực tế: chiến dịch mô phỏng email tài liệu nội bộ

### 19.1. Bối cảnh và mục tiêu

Một doanh nghiệp muốn cải thiện khả năng nhận diện email chia sẻ tài liệu không rõ nguồn và tăng tỷ lệ báo cáo qua nút Report Phishing. Chiến dịch được phê duyệt cho một nhóm nhân viên văn phòng; loại trừ tài khoản dịch vụ, hộp thư dùng chung, nhân viên đang nghỉ dài hạn và nhóm đang tham gia diễn tập sự cố khác.

### 19.2. Kịch bản an toàn

Thông điệp mô phỏng có nội dung trung tính về một tài liệu hướng dẫn công việc. Các dấu hiệu học tập gồm địa chỉ gửi không thuộc tên miền nội bộ và liên kết có đích đến khác với tên hiển thị. Liên kết dẫn đến trang đích do tổ chức kiểm soát, không yêu cầu đăng nhập và không tải tệp.

### 19.3. Hành vi được ghi nhận

- Báo cáo thông điệp qua kênh chính thức.
- Nhấp vào liên kết mô phỏng.
- Hoàn thành nội dung hướng dẫn sau mô phỏng.
- Thời gian báo cáo ở mức cần thiết để đánh giá quy trình.

Không thu thập mật khẩu, OTP hoặc nội dung hộp thư. Dữ liệu cá nhân được giới hạn quyền truy cập và báo cáo lãnh đạo theo nhóm tổng hợp.

### 19.4. Kết quả minh họa

Giả sử có 400 người đủ điều kiện tham gia; 380 thông điệp được ghi nhận gửi thành công; 76 người có báo cáo hợp lệ; 38 người có sự kiện nhấp được xác định là tương tác người dùng sau khi loại trừ bot theo khả năng của nền tảng; 35 người hoàn thành hướng dẫn ngay sau mô phỏng.

| Chỉ số | Kết quả minh họa | Cách diễn giải |
|---|---:|---|
| Delivery rate | 380/400 = 95% | 20 trường hợp không gửi thành công cần được loại khỏi mẫu số phù hợp |
| Report rate | 76/380 = 20% | Một phần người nhận đã dùng kênh báo cáo |
| Click rate | 38/380 = 10% | Cần xem giới hạn nhận diện tương tác tự động |
| Training completion | 35/38 = 92,1% | Phần lớn người có tương tác đã hoàn thành hướng dẫn |

Các con số chỉ minh họa cách tính, không phải ngưỡng đánh giá phổ quát. Tổ chức cần xem thêm báo cáo trùng, thời điểm, nhóm, chất lượng báo cáo và phản hồi người dùng.

### 19.5. Hành động cải tiến

- Làm rõ cách dùng nút Report Phishing trên máy tính và thiết bị di động.
- Bổ sung hướng dẫn kiểm tra tên miền và liên kết vào onboarding.
- Đánh giá các trường hợp gửi thất bại để kiểm tra cấu hình mail.
- Cải thiện thời gian SOC tiếp nhận và phân loại báo cáo.
- Thực hiện đợt tiếp theo với mục tiêu khác, giữ cách đo đủ nhất quán để theo dõi xu hướng.

Kết quả không được dùng để công khai tên người nhấp hoặc kết luận một đơn vị “yếu”. Nếu nhóm có tỷ lệ báo cáo thấp, cần tìm hiểu nguyên nhân về nhận thức, công cụ và quy trình trước khi quyết định đào tạo bổ sung.

## 20. Mẫu kế hoạch phishing simulation

YAML dưới đây minh họa hồ sơ quản lý một chiến dịch. Mã, ngày, số lượng và ngưỡng chỉ là dữ liệu giả định phục vụ học tập.

~~~yaml
campaign:
  campaign_id: PHISH-SIM-2026-01
  title: Mô phỏng nhận diện email chia sẻ tài liệu
  program_owner: Security awareness team
  service_name: SECURITY_GOVERNANCE_RISK
  objective:
    - Đánh giá khả năng nhận diện người gửi và liên kết bất thường
    - Tăng hành vi báo cáo qua kênh chính thức
  status: Approved

scope:
  channel: Email
  eligible_groups:
    - Nhân viên văn phòng
  excluded_groups:
    - Tài khoản dịch vụ
    - Hộp thư dùng chung
    - Nhóm đang tham gia diễn tập sự cố khác
  planned_population: 400
  send_window:
    start: 2026-12-10
    end: 2026-12-12

scenario:
  scenario_id: SCN-DOC-SHARE-01
  context: Thông báo tài liệu hướng dẫn công việc
  learning_cues:
    - Địa chỉ gửi không thuộc tên miền nội bộ
    - Đích liên kết không khớp tên hiển thị
  landing_page: Trang học tập do tổ chức kiểm soát
  credential_collection: false
  malicious_payload: false
  external_transaction: false

privacy:
  data_collected:
    - Campaign ID
    - Nhóm tham gia
    - Sự kiện báo cáo
    - Sự kiện tương tác mô phỏng
    - Thời điểm sự kiện
  prohibited_data:
    - Password
    - OTP
    - Access token
    - Nội dung hộp thư cá nhân
  access_roles:
    - Program owner
    - Authorized security analyst
  retention_period: Theo chính sách lưu giữ dữ liệu nội bộ
  reporting_level: Aggregated by eligible group

safeguards:
  - Không dùng nội dung đe dọa hoặc khai thác hoàn cảnh riêng tư
  - Không giả danh cơ quan nhà nước hoặc cơ quan y tế
  - Không dùng mã độc hoặc tệp thực thi
  - Có trang đích giải thích và hướng dẫn
  - Có kill switch và đầu mối xử lý sự cố
  - Không công khai danh sách cá nhân

approvals:
  - role: Security governance
    status: Approved
  - role: HR and privacy review
    status: Approved
  - role: Business owner
    status: Approved
  - role: Executive sponsor
    status: Approved

metrics:
  - delivery_rate
  - report_rate
  - click_rate_with_measurement_limitations
  - time_to_report
  - training_completion

stop_conditions:
  - Tác động đến khách hàng hoặc đối tác
  - Gửi nhầm nhóm bị loại trừ
  - Trang đích hoặc liên kết hoạt động sai
  - Nghi ngờ dữ liệu bị truy cập ngoài phạm vi
  - SOC hoặc incident manager yêu cầu dừng

post_campaign:
  analysis_owner: Security awareness team
  report_audience:
    - Security leadership
    - HR
    - Business owners
  actions:
    - Cải thiện hướng dẫn báo cáo phishing
    - Bổ sung đào tạo theo vai trò
    - Rà soát quy trình SOC tiếp nhận báo cáo
  next_review: Sau khi hoàn thành phân tích chiến dịch
~~~

Hồ sơ thực tế cần được phê duyệt theo quy trình của tổ chức và dùng ngày, nhóm, nền tảng cùng thời hạn lưu đã xác nhận. Không đưa thông tin xác thực hoặc dữ liệu cá nhân không cần thiết vào hồ sơ.

## 21. Báo cáo kết quả cho quản lý

Báo cáo cần giúp người quản lý hiểu mức độ cải thiện và hành động cần thiết. Nội dung nên gồm:

- Mục tiêu và phạm vi chiến dịch.
- Nhóm đủ điều kiện và số lượng gửi thành công.
- Định nghĩa, mẫu số và giới hạn của từng chỉ số.
- Tỷ lệ báo cáo, tương tác và hoàn thành đào tạo.
- Xu hướng so với các chiến dịch tương đương.
- Nhóm cần hỗ trợ thêm ở mức tổng hợp phù hợp.
- Vấn đề trong quy trình tiếp nhận và xử lý báo cáo.
- Phản hồi người tham gia và tác động ngoài dự kiến.
- Hành động cải tiến, owner và thời hạn.

Không nên xếp hạng cá nhân hoặc đơn vị bằng một tỷ lệ duy nhất. Nếu cần phân tích theo nhóm nhỏ, phải xem xét khả năng nhận diện cá nhân và mục đích sử dụng. Báo cáo lãnh đạo nên tập trung vào năng lực phòng vệ, chất lượng quy trình và xu hướng rủi ro.

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đo click rate | Không phản ánh khả năng báo cáo hoặc xử lý an toàn | Dùng nhiều chỉ số và đánh giá chất lượng báo cáo |
| Dùng nội dung gây sợ hãi | Làm giảm niềm tin và gây tổn hại người tham gia | Chọn bối cảnh trung tính, tôn trọng |
| Thu thập mật khẩu hoặc OTP | Tạo rủi ro dữ liệu và thói quen không an toàn | Không thu thập bí mật; dùng trang đích mô phỏng |
| Không có phê duyệt phạm vi | Gây nhầm lẫn với phishing thật hoặc ảnh hưởng nhóm ngoài kế hoạch | Phê duyệt mục tiêu, nhóm, kênh, lịch và safeguards |
| Không thông báo SOC/service desk | Nhóm vận hành có thể xử lý mô phỏng như sự cố thật mà thiếu ngữ cảnh | Cung cấp hướng dẫn nhận diện trong phạm vi need-to-know |
| Bêu tên người nhấp | Làm giảm khả năng báo cáo và tạo văn hóa đổ lỗi | Báo cáo tổng hợp và dùng kết quả cho học tập |
| Coi mọi nhấp là hành vi người dùng | Số liệu sai do bot hoặc link scanner | Ghi giới hạn đo và loại trừ tự động khi có cơ sở |
| Dùng kịch bản không phù hợp vai trò | Đo sai năng lực và gây phản ứng tiêu cực | Thiết kế theo bối cảnh công việc |
| Không có trang đích học tập | Người tham gia không biết dấu hiệu và cách xử lý | Cung cấp phản hồi ngay, cụ thể và tôn trọng |
| Không có kill switch | Khó dừng khi chiến dịch gây tác động ngoài dự kiến | Xác định người dừng, điều kiện và kênh khẩn cấp |
| Không xử lý báo cáo phishing thật | Có thể bỏ sót sự cố thực tế | Duy trì quy trình xác minh và incident response |
| Chạy mô phỏng mà không cải thiện kiểm soát | Chuyển toàn bộ trách nhiệm sang người dùng | Kết hợp đào tạo với email security, MFA và quy trình xác minh |

## 23. Bài tập thực hành

Một doanh nghiệp muốn triển khai chiến dịch mô phỏng phishing cho 600 nhân viên. Mục tiêu là tăng khả năng nhận diện yêu cầu thay đổi tài khoản nhận thanh toán và tăng tỷ lệ báo cáo email đáng ngờ. Doanh nghiệp có các nhóm tài chính, mua sắm, nhân sự, kỹ thuật và chăm sóc khách hàng. SOC hiện tiếp nhận báo cáo qua nút Report Phishing nhưng chưa có SLA rõ ràng.

Hãy thực hiện:

1. Xác định mục tiêu hành vi riêng cho nhóm tài chính và các nhóm còn lại.
2. Đề xuất phạm vi, nhóm loại trừ và vai trò phê duyệt.
3. Thiết kế một kịch bản trung tính, không tạo giao dịch hoặc thay đổi tài khoản thật.
4. Xác định dấu hiệu học tập và phản hồi trên trang đích.
5. Lập danh sách dữ liệu được thu thập và dữ liệu bị cấm thu thập.
6. Đề xuất ít nhất bốn chỉ số và định nghĩa mẫu số.
7. Xác định cách xử lý link scanner, báo cáo trùng và tài khoản nghỉ phép.
8. Thiết kế quy trình SOC xác minh mô phỏng với phishing thật.
9. Đặt điều kiện dừng chiến dịch và cách báo cáo sự cố ngoài dự kiến.
10. Đề xuất hành động cải tiến, owner và thời hạn.

**Gợi ý phân tích:** Với nhóm tài chính, mục tiêu nên tập trung vào xác minh độc lập khi có yêu cầu thay đổi thông tin thanh toán, không tạo yêu cầu chuyển tiền hoặc thay đổi tài khoản thật. Các nhóm khác có thể tập trung vào kiểm tra người gửi, liên kết và báo cáo. Kịch bản cần được phê duyệt, dùng trang đích kiểm soát và không thu thập thông tin xác thực. Nên đo report rate, click/interaction rate có nêu giới hạn, time to report và training completion. SOC cần biết cách xác minh báo cáo và tiếp tục xử lý như phishing thật nếu chưa xác định. Sau chiến dịch, phân tích theo nhóm đủ lớn, cải thiện nút báo cáo, SLA và đào tạo theo vai trò.

## 24. Checklist trước khi phê duyệt phishing simulation

- [ ] Mục tiêu học tập và hành vi cần đo được xác định.
- [ ] Cơ sở rủi ro và nhóm tham gia được mô tả.
- [ ] Phạm vi, thời gian, kênh và nhóm loại trừ được phê duyệt.
- [ ] Kịch bản phù hợp vai trò và không khai thác hoàn cảnh nhạy cảm.
- [ ] Domain, liên kết và trang đích thuộc quyền kiểm soát.
- [ ] Không có mã độc, exploit, macro nguy hiểm hoặc giao dịch thật.
- [ ] Không thu thập mật khẩu, OTP, token hoặc dữ liệu nhạy cảm thật.
- [ ] Quyền riêng tư, cơ sở xử lý, truy cập và thời hạn lưu được rà soát.
- [ ] SOC, service desk và IT biết cách xử lý trong phạm vi cần thiết.
- [ ] Có trang đích giải thích và hướng dẫn hành động an toàn.
- [ ] Có kill switch, stop condition và đầu mối khẩn cấp.
- [ ] Chỉ số có định nghĩa, mẫu số và giới hạn đo lường.
- [ ] Báo cáo không bêu tên hoặc xếp hạng cá nhân.
- [ ] Có kế hoạch đào tạo và cải tiến sau chiến dịch.
- [ ] Nhà cung cấp và nền tảng được đánh giá nếu có sử dụng.
- [ ] Kết quả và bài học được lưu theo chính sách.

## 25. Kết luận

Phishing simulation là công cụ đào tạo và đánh giá có kiểm soát nhằm cải thiện khả năng nhận diện, báo cáo và xử lý thông điệp lừa đảo. Một chương trình có trách nhiệm cần bắt đầu từ mục tiêu hành vi và rủi ro, xác định phạm vi cùng người phê duyệt, thiết kế kịch bản an toàn, bảo vệ dữ liệu người tham gia, phối hợp với SOC và cung cấp phản hồi học tập kịp thời. Hiệu quả cần được đánh giá qua nhiều chỉ số, đặc biệt là chất lượng báo cáo và khả năng xử lý, thay vì chỉ dựa vào tỷ lệ nhấp. Khi kết quả được chuyển thành đào tạo theo vai trò, cải tiến quy trình và tăng cường kiểm soát kỹ thuật, mô phỏng góp phần xây dựng văn hóa an toàn thông tin bền vững.
