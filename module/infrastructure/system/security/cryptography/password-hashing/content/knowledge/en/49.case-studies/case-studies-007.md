# Case study: Database hash bị lộ

Một bản sao cơ sở dữ liệu thông tin xác thực bị truy cập trái phép có thể tạo ra rủi ro kéo dài, ngay cả khi hệ thống không lưu mật khẩu rõ. Kẻ tấn công có thể mang các password hash về môi trường riêng và thử đoán mật khẩu ngoại tuyến. Các lần thử này không đi qua endpoint đăng nhập, vì vậy rate limit, CAPTCHA hoặc khóa tài khoản của ứng dụng không thể ngăn chúng.

Case study dưới đây mô tả một tình huống giả định để thực hành đánh giá và ứng phó. Tên dịch vụ, thời gian, dữ liệu và diễn biến đều là ví dụ, không phải báo cáo về một sự cố có thật. Mục tiêu là đưa ra cách suy luận từ bằng chứng, chọn hành động phù hợp và xác nhận hệ thống đã được khôi phục.

## 1. Bối cảnh sự cố

Một dịch vụ trực tuyến lưu thông tin xác thực trong cơ sở dữ liệu riêng. Bản ghi tài khoản gồm định danh người dùng, email, chuỗi password hash tự mô tả và một số metadata phục vụ xác minh. Mật khẩu mới được băm bằng Argon2id với salt riêng; các tài khoản cũ vẫn còn một số hash bcrypt và PBKDF2 do quá trình chuyển đổi chưa hoàn tất. Pepper, nếu được dùng cho nhóm tài khoản mới, được lưu trong dịch vụ quản lý khóa tách biệt với cơ sở dữ liệu.

Nhóm vận hành phát hiện một lượng lớn dữ liệu được đọc từ replica và một bản snapshot được tải ra ngoài qua một tài khoản dịch vụ có quyền rộng hơn mức cần thiết. Điều tra ban đầu cho thấy bản sao có chứa email, định danh tài khoản và password hash. Chưa có bằng chứng cho thấy máy chủ ứng dụng hoặc kho session bị truy cập, nhưng nhóm chưa thể loại trừ việc một số tài khoản đã bị đoán hoặc bị chiếm quyền sau khi dữ liệu bị lấy đi.

Các đặc điểm quan trọng của tình huống:

- Kẻ tấn công có thể giữ bản sao hash ngay cả sau khi tổ chức đã đóng đường truy cập vào database.
- Salt được lưu cùng hash và không phải bí mật. Salt riêng làm giảm hiệu quả của bảng tra cứu dùng chung, nhưng không ngăn kẻ tấn công thử từng mật khẩu ngoại tuyến.
- Pepper được lưu ngoài database có thể giảm lợi thế của kẻ tấn công nếu pepper vẫn bí mật và quy trình xác minh được thiết kế đúng. Nếu cả pepper cũng bị lộ, lợi ích này đối với bản sao đã lấy đi không còn.
- Các thuật toán và tham số khác nhau tạo ra mức chống đoán khác nhau. Không thể đánh giá toàn bộ tài khoản chỉ bằng tên thuật toán hoặc bằng một hash mẫu.
- Rate limit của endpoint đăng nhập vẫn cần thiết để bảo vệ truy cập trực tuyến, nhưng không giới hạn được phép đoán chạy trên bản sao đã bị đánh cắp.

## 2. Dựng timeline từ bằng chứng

Nhóm ứng phó mở một incident record, chỉ định incident commander và người phụ trách kỹ thuật. Các mốc dưới đây minh họa cách ghi nhận thời gian; trong sự cố thật, phải dùng timestamp đã xác minh từ log và ghi rõ múi giờ.

| Mốc minh họa | Sự kiện | Quyết định hoặc bằng chứng cần giữ |
|---|---|---|
| 09:10 | Cảnh báo phát hiện lượt đọc dữ liệu bất thường trên replica | Alert gốc, query/audit event, principal và nguồn truy cập |
| 09:25 | Xác nhận tài khoản dịch vụ có quyền đọc phạm vi lớn | IAM policy trước sự cố, lịch sử thay đổi quyền và phiên truy cập |
| 09:40 | Phát hiện snapshot được tải ra khỏi vùng lưu trữ | Cloud audit log, object access log, egress metadata và mã snapshot |
| 10:00 | Thu hồi thông tin xác thực của tài khoản dịch vụ và giới hạn quyền truy cập replica | Bản ghi thay đổi, người phê duyệt, thời điểm và kết quả xác minh |
| 11:30 | Xác định snapshot có chứa password hash và dữ liệu định danh | Schema, danh sách bảng/cột, phạm vi thời gian và số bản ghi đã đối chiếu |
| Trong ngày | Đánh giá thuật toán, tham số, salt, pepper và hash legacy | Runtime/config evidence, inventory định dạng và kết quả kiểm tra khóa |
| Sau đánh giá | Chốt nhóm tài khoản cần đặt lại mật khẩu, thu hồi session hoặc xác minh bổ sung | Quyết định có căn cứ, owner, thời hạn và thông điệp đã duyệt |
| Giai đoạn khôi phục | Theo dõi đăng nhập bất thường, reset và rehash | Metric tổng hợp, test xác nhận và báo cáo sau sự cố |

Không sửa hoặc xóa log gốc để làm timeline dễ đọc. Tạo bản sao dẫn xuất đã làm sạch, giữ nguồn, checksum, thời điểm thu thập và người thực hiện. Nếu thời gian trên các hệ thống lệch nhau, ghi cả event time và collection time để tránh suy luận sai thứ tự.

## 3. Xác định phạm vi dữ liệu bị lộ

Trước khi quyết định buộc đặt lại mật khẩu, nhóm cần biết chính xác dữ liệu nào có trong bản sao và những hệ thống nào bị truy cập. Phạm vi không chỉ là số hàng trong một bảng.

### Câu hỏi điều tra

1. Kẻ tấn công đã truy cập database trực tiếp, replica, backup hay snapshot?
2. Có bằng chứng dữ liệu đã được tải ra ngoài, hay chỉ có truy vấn đọc bất thường?
3. Những bảng và cột nào nằm trong phạm vi? Có email, username, password hash, salt, pepper reference, MFA recovery data, session hoặc refresh token không?
4. Bản sao chứa dữ liệu của tất cả tài khoản hay chỉ một phân vùng hoặc khoảng thời gian?
5. Có bản backup hoặc replica khác dùng cùng credential hoặc quyền truy cập không?
6. Thời điểm đầu tiên có thể bị truy cập là khi nào, và thời điểm cuối cùng đã xác nhận là khi nào?
7. Có dấu hiệu truy cập trái phép vào KMS/HSM, secret manager, hệ thống CI/CD hoặc máy chủ ứng dụng không?
8. Có đăng nhập thành công bất thường, reset password, thay đổi email/MFA hoặc sử dụng token đáng ngờ sau thời điểm lộ lọt không?

### Phân biệt mức độ chắc chắn

| Kết luận | Cách ghi nhận |
|---|---|
| Đã xác nhận bị truy cập | Có audit log hoặc bằng chứng độc lập cho thấy dữ liệu được đọc/tải ra |
| Có khả năng bị truy cập | Có quyền và đường truy cập phù hợp cùng dấu hiệu bất thường, nhưng thiếu bằng chứng trực tiếp về việc lấy dữ liệu |
| Chưa tìm thấy bằng chứng | Trong phạm vi log và thời gian đã kiểm tra chưa thấy hoạt động; không đồng nghĩa chứng minh không xảy ra |
| Không nằm trong phạm vi | Có bằng chứng nguồn dữ liệu hoặc bản sao không chứa thành phần đó |

Không tuyên bố “chỉ có hash bị lộ” nếu chưa kiểm tra snapshot, backup, log và các bảng liên quan. Một số hệ thống lưu refresh token, API key hoặc recovery code trong cùng database; cần xác minh schema và cách lưu thực tế.

## 4. Đánh giá khả năng đoán mật khẩu ngoại tuyến

Khi kẻ tấn công có bản sao hash, họ có thể thử một mật khẩu dự đoán bằng cách chạy cùng thuật toán và tham số, sau đó so sánh kết quả. Hoạt động này diễn ra trên thiết bị của họ và không tạo request tới dịch vụ. Vì vậy, việc tăng rate limit sau sự cố không làm chậm các phép thử trên bản sao đã lấy đi.

Đánh giá rủi ro cần xem đồng thời nhiều yếu tố:

| Yếu tố | Tác động tới rủi ro | Bằng chứng cần xem |
|---|---|---|
| Thuật toán | KDF chuyên dụng làm phép đoán tốn kém hơn hash nhanh tổng quát | Định dạng hash, algorithm ID và phiên bản thư viện |
| Tham số chi phí | Chi phí CPU/bộ nhớ cao hơn làm giảm số lần thử trong một đơn vị thời gian | Memory/time cost, iterations, parallelism hoặc cost factor thực tế |
| Salt | Salt riêng làm mỗi bản ghi cần được tính riêng và ngăn tái sử dụng bảng tra cứu chung hiệu quả | Cách sinh salt, độ dài và metadata của thư viện |
| Pepper | Bí mật tách biệt có thể khiến database dump riêng lẻ không đủ để kiểm tra ứng viên mật khẩu | KMS/HSM audit, quyền truy cập và bằng chứng pepper không bị lộ |
| Độ mạnh mật khẩu | Mật khẩu phổ biến hoặc ngắn dễ nằm trong tập đoán hơn | Chính sách mật khẩu, kết quả kiểm tra tổng hợp và dữ liệu vi phạm đã được phép sử dụng |
| Hash legacy | Thuật toán nhanh, tham số thấp hoặc salt dùng chung làm tăng rủi ro | Inventory theo thuật toán/parameter version và số lượng tài khoản |
| Dữ liệu định danh | Email/username có thể giúp kẻ tấn công ưu tiên các mật khẩu gắn với người dùng | Phạm vi cột bị lộ và dữ liệu công khai liên quan |

Salt không cần giữ bí mật. Không cần xoay salt chỉ vì database bị lộ; khi mật khẩu được đổi hoặc hash được tạo lại, thư viện sẽ sinh salt mới. Pepper là bí mật và cần được đánh giá riêng. Nếu pepper không nằm trong phạm vi lộ lọt, không nên kết luận rằng kẻ tấn công chắc chắn có thể xác minh ứng viên mật khẩu từ hash. Tuy nhiên, cũng không nên xem pepper là bảo đảm tuyệt đối: quyền sử dụng pepper, bản sao cấu hình, log và hệ thống ứng dụng đều cần được kiểm tra.

Nếu pepper hoặc khóa liên quan bị nghi lộ, xác định phiên bản và nhóm hash phụ thuộc nó. Việc tạo pepper mới không làm bản sao hash cũ an toàn trở lại đối với kẻ tấn công đã có cả hash và pepper cũ. Cần kết hợp reset password/rehash theo kế hoạch và giữ phiên bản cũ chỉ trong thời gian cần thiết để chuyển đổi an toàn.

Không chạy thử đoán mật khẩu trên dữ liệu production như một cách “đo mức độ an toàn” trong lúc ứng phó. Dùng benchmark KDF trên dữ liệu thử nghiệm, inventory tham số và phương pháp đánh giá được phê duyệt. Nếu cần kiểm tra mật khẩu yếu, dùng dịch vụ kiểm tra mật khẩu bị lộ hoặc bộ dữ liệu đã được phê duyệt theo cách không gửi mật khẩu thật ra bên ngoài.

## 5. Ngăn truy cập tiếp diễn và bảo toàn bằng chứng

Ưu tiên đóng đường truy cập mà không phá hủy bằng chứng:

1. Thu hồi hoặc xoay vòng credential của tài khoản dịch vụ bị lạm dụng; giới hạn quyền database, replica và object storage theo nguyên tắc tối thiểu.
2. Tắt chia sẻ công khai hoặc quyền tải snapshot không cần thiết; kiểm tra các bản sao và endpoint có thể tiếp tục lộ dữ liệu.
3. Kiểm tra các principal khác có cùng quyền, key, token hoặc policy; thu hồi quyền dư thừa và xác nhận thay đổi đã lan tới mọi môi trường.
4. Bảo toàn audit log, cloud access log, database log, snapshot metadata, IAM change history và thông tin egress theo quy trình evidence.
5. Kiểm tra quyền truy cập KMS/HSM và secret manager; thu hồi quyền bất thường. Nếu có bằng chứng pepper hoặc khóa bị lộ, kích hoạt quy trình xoay vòng tương ứng.
6. Kiểm tra các backup/replica khác để ngăn cùng đường truy cập tiếp tục bị khai thác.
7. Theo dõi truy cập mới và xác nhận không còn principal hoặc đường mạng trái phép.

Không xóa snapshot hoặc log có thể là bằng chứng trước khi người phụ trách điều tra xác nhận cách bảo toàn. Nếu phải cô lập hệ thống, ghi lại trạng thái trước và sau thao tác, người thực hiện và tác động tới dịch vụ.

## 6. Quyết định đặt lại mật khẩu và thu hồi session

Không phải mọi sự cố database đều đòi hỏi cùng một hành động cho mọi tài khoản. Quyết định cần dựa trên phạm vi hash bị lộ, chất lượng KDF, tình trạng pepper và bằng chứng chiếm quyền. Một chính sách có thể phân nhóm như sau:

| Tình huống | Hướng xử lý thường phù hợp |
|---|---|
| Hash của tài khoản được xác nhận nằm trong bản sao bị lấy đi | Đánh giá rủi ro đoán offline và yêu cầu đổi mật khẩu cho nhóm bị ảnh hưởng theo mức độ rủi ro; thông báo rõ lý do |
| Hash dùng thuật toán nhanh, không salt hoặc tham số rất thấp | Ưu tiên đặt lại mật khẩu khẩn cấp cho toàn bộ nhóm dùng cấu hình đó; cân nhắc thu hồi session nếu nguy cơ chiếm quyền cao |
| Hash dùng KDF mạnh, salt riêng và pepper được xác nhận vẫn tách biệt | Vẫn xem xét reset theo phạm vi và dữ liệu định danh bị lộ; không khẳng định không có rủi ro chỉ vì KDF mạnh |
| Pepper hoặc secret xác minh cũng bị lộ | Coi lợi thế bổ sung của pepper đối với bản sao đã lấy là mất; ưu tiên reset/rehash nhóm phụ thuộc khóa và chuyển phiên bản khóa |
| Có bằng chứng tài khoản đã bị chiếm quyền | Đặt lại mật khẩu, thu hồi session/token liên quan, kiểm tra MFA và phương thức khôi phục |
| Chỉ có database hash bị lộ, không có dấu hiệu session/token bị truy cập | Quyết định thu hồi toàn bộ session theo đánh giá rủi ro và chính sách; giải thích rằng hash dump tự nó không chứng minh cookie hoặc token đã lộ |

Nếu toàn bộ database credential bị lấy đi hoặc không thể xác định chính xác tập tài khoản, tổ chức có thể cần áp dụng biện pháp rộng hơn. Nếu chỉ một phân vùng bị ảnh hưởng và có thể xác định đáng tin cậy, hành động có thể tập trung vào nhóm đó. Ghi rõ căn cứ, ngoại lệ, người phê duyệt và thời điểm đánh giá lại.

Đổi mật khẩu và thu hồi session giải quyết hai vấn đề khác nhau. Đổi mật khẩu bảo vệ các lần xác thực tiếp theo và giảm giá trị của hash bị lấy đi khi mật khẩu mới được dùng. Thu hồi session chấm dứt quyền truy cập đã cấp trước đó. Nếu hệ thống lưu session/token trong database bị lộ hoặc có dấu hiệu chiếm quyền, cần thu hồi các phiên liên quan; nếu chỉ có hash bị lộ, hãy quyết định theo bằng chứng và mức độ rủi ro thay vì giả định mọi token đều đã bị đánh cắp.

## 7. Rehash và xử lý các tài khoản legacy

Không thể tạo hash mới từ một password hash cũ mà không biết mật khẩu gốc. Cách nâng cấp đúng là xác minh mật khẩu người dùng nhập, sau đó tạo hash mới từ mật khẩu rõ đó bằng thuật toán và tham số hiện hành. Khi người dùng buộc đặt lại mật khẩu, hệ thống tạo hash mới ngay trong luồng đặt lại.

Quy trình cho tài khoản vẫn đăng nhập được:

1. Chỉ cho phép xác minh hash cũ nếu định dạng và tham số nằm trong allowlist, còn được chính sách cho phép.
2. Sau khi verify thành công, đánh giá `needs_rehash`.
3. Tạo hash mới với salt mới, thuật toán và tham số hiện hành; nếu dùng pepper, áp dụng phiên bản pepper mới theo kế hoạch.
4. Cập nhật bản ghi có điều kiện để không ghi đè việc đổi mật khẩu đồng thời.
5. Ghi metric tổng hợp về kết quả rehash và cập nhật phân bố hash legacy.

Với nhóm hash quá yếu hoặc không an toàn để tiếp tục verify, không chờ người dùng tự đăng nhập để nâng cấp. Yêu cầu reset theo luồng khôi phục có xác minh danh tính. Tài khoản không hoạt động cần thời hạn và quy trình xử lý riêng; không tự động coi việc không đăng nhập là bằng chứng tài khoản không bị ảnh hưởng.

Không đưa hash cũ vào một KDF mới như thể đó là mật khẩu người dùng. Việc “hash lại hash” tạo ra một chuỗi khác nhưng không làm tăng độ an toàn của mật khẩu gốc theo cách mong muốn và không tương thích với người dùng nhập mật khẩu ban đầu.

## 8. Bảo vệ tài khoản sau khi reset

Hướng dẫn người dùng truy cập trang hoặc ứng dụng chính thức để đổi mật khẩu. Khuyến nghị dùng mật khẩu dài, riêng biệt và được tạo/lưu bằng password manager. Nếu họ đã tái sử dụng cùng mật khẩu ở dịch vụ khác, cần đổi ở các dịch vụ đó qua kênh chính thức. Không yêu cầu người dùng gửi mật khẩu, OTP hoặc recovery code cho bộ phận hỗ trợ.

Sau khi reset, kiểm tra các phương thức có thể giúp kẻ tấn công quay lại:

- Email và số điện thoại khôi phục có còn thuộc quyền kiểm soát của chủ tài khoản không?
- MFA có bị thêm, xóa hoặc thay đổi ngoài ý muốn không?
- Có thiết bị, session, refresh token hoặc remember-me token không nhận ra không?
- Có API key, personal access token hoặc tích hợp bên thứ ba được tạo trong khoảng thời gian đáng ngờ không?
- Có thay đổi quyền, địa chỉ nhận thông báo hoặc thông tin thanh toán không?

Bật hoặc yêu cầu MFA theo chính sách, ưu tiên phương thức chống phishing khi được hỗ trợ. MFA làm giảm rủi ro chiếm quyền qua mật khẩu đơn lẻ nhưng không thay thế việc xử lý hash bị lộ, session bị đánh cắp hoặc token có quyền cao.

## 9. Thông báo người dùng và phối hợp hỗ trợ

Thông báo cần phân biệt điều đã xác nhận và điều đang điều tra. Nếu hash bị lộ, giải thích rằng dữ liệu hash không phải mật khẩu rõ nhưng có thể bị dùng để thử đoán ngoại tuyến. Tránh khẳng định “không có mật khẩu nào bị lộ” khi chưa có bằng chứng về khả năng đoán hoặc phạm vi dữ liệu.

Một thông báo có thể gồm:

- Sự cố được phát hiện khi nào và hệ thống nào liên quan.
- Loại dữ liệu được xác nhận có trong bản sao, ví dụ email và password hash.
- Những gì chưa xác định, ví dụ có hay không việc truy cập trái phép vào session hoặc pepper.
- Biện pháp đã thực hiện, ví dụ thu hồi quyền database, bảo vệ snapshot và yêu cầu đặt lại mật khẩu cho nhóm bị ảnh hưởng.
- Hành động người dùng cần làm, thời điểm và kênh chính thức.
- Cách báo cáo hoạt động lạ và thời điểm cập nhật tiếp theo.

Thông báo qua email hoặc SMS không nên yêu cầu người dùng trả lời bằng mật khẩu, OTP hay mã khôi phục. Liên kết reset phải dùng tên miền chính thức, token một lần có thời hạn và không chứa mật khẩu mới trong URL. Bộ phận hỗ trợ cần có FAQ, quy trình xác minh danh tính và hướng dẫn chuyển cấp; chuẩn bị trước để tránh nhân viên đưa ra kết luận khác nhau.

Việc thông báo cho người dùng, cơ quan quản lý hoặc đối tác phải được đánh giá theo luật, hợp đồng và chính sách áp dụng cho phạm vi thực tế. Ghi lại người chịu trách nhiệm đánh giá, căn cứ, quyết định và thời hạn; không tự suy ra nghĩa vụ hoặc thời hạn pháp lý chỉ từ case study này.

## 10. Khôi phục và xác nhận đã kiểm soát sự cố

Sau khi đóng đường truy cập, xử lý nhóm tài khoản và triển khai biện pháp bảo vệ, nhóm cần kiểm tra hệ thống đã trở lại trạng thái an toàn:

1. Xác nhận credential và quyền bị lạm dụng đã bị thu hồi; không còn đường truy cập snapshot hoặc replica trái phép.
2. Xác minh các bản backup, replica và kho lưu trữ liên quan đã được rà soát và có quyền truy cập phù hợp.
3. Nếu pepper bị ảnh hưởng, xác nhận phiên bản mới được triển khai, nhóm hash cũ được xử lý và không xóa khóa cũ trước khi hoàn tất chuyển đổi.
4. Xác nhận reset password hoạt động đúng, token reset dùng một lần và không rò rỉ qua log hoặc URL.
5. Kiểm thử session/token cũ bị từ chối theo quyết định thu hồi; xác minh trên mọi instance và gateway liên quan.
6. Đo tỷ lệ reset hoàn tất, lỗi rehash, lỗi đăng nhập và lượng tài khoản còn dùng hash legacy.
7. Theo dõi đăng nhập bất thường, credential stuffing và các hoạt động khôi phục tài khoản trong giai đoạn tăng cường.
8. Kiểm tra cảnh báo về truy cập database, export snapshot, quyền dịch vụ và truy cập KMS/HSM đã hoạt động.
9. Ghi nhận thời điểm kết thúc containment, thời điểm khôi phục và các rủi ro còn lại.

Một lệnh thu hồi quyền thành công chưa đủ chứng minh sự cố đã được kiểm soát. Cần kiểm tra lại bằng một principal thử nghiệm hoặc truy vấn được phê duyệt để xác nhận đường truy cập cũ bị từ chối. Không dùng bản sao dữ liệu thật để thử nghiệm nếu không có phê duyệt và biện pháp bảo vệ phù hợp.

## 11. Chỉ số theo dõi sau sự cố

Các metric tổng hợp giúp nhóm theo dõi cả hiệu quả xử lý và tác động tới người dùng:

| Metric | Mục đích |
|---|---|
| `credential_store_access_anomalies_total` | Theo dõi truy cập bất thường vào kho credential hoặc snapshot |
| `password_reset_required_accounts` | Số tài khoản thuộc nhóm được yêu cầu reset |
| `password_reset_completed_total` | Tiến độ hoàn tất reset theo nhóm và thời gian |
| `password_hash_rehash_operations_total` | Kết quả nâng cấp hash sau verify thành công |
| `password_hash_legacy_records` | Số hash còn dùng thuật toán/tham số cũ |
| `pepper_access_failures_total` | Lỗi truy cập pepper/KMS/HSM |
| `revoked_session_reuse_total` | Số lần session/token đã thu hồi tiếp tục được gửi lên |
| `suspicious_login_events_total` | Sự kiện đăng nhập bất thường sau thời điểm sự cố |

Không dùng email, user ID, password hash, salt, pepper hoặc token làm nhãn metric. Nếu cần theo dõi nhóm tài khoản, dùng cohort tổng hợp có quyền truy cập hạn chế. Cảnh báo khi tiến độ reset chậm hơn kế hoạch, hash legacy không giảm, xuất hiện truy cập snapshot mới hoặc token đã thu hồi vẫn được chấp nhận.

## 12. Những sai lầm thường gặp trong case này

- **Cho rằng hash bị lộ đồng nghĩa mật khẩu rõ đã bị lấy:** hash không phải plaintext, nhưng vẫn có nguy cơ đoán ngoại tuyến.
- **Cho rằng hash mạnh nghĩa là không cần hành động:** KDF mạnh làm tăng chi phí đoán, không xóa bỏ rủi ro từ mật khẩu yếu, dữ liệu định danh hoặc pepper bị lộ.
- **Tăng rate limit để ngăn offline cracking:** rate limit chỉ kiểm soát request đi qua hệ thống, không kiểm soát bản sao hash ở bên ngoài.
- **Cho rằng salt là bí mật:** salt thường được lưu cùng hash; vai trò của nó là làm phép đoán riêng cho từng bản ghi và chống bảng tra cứu dùng chung.
- **Xoay pepper nhưng không xử lý hash cũ:** kẻ tấn công đã có bản sao hash và pepper cũ vẫn có thể tiếp tục thử đoán.
- **Băm lại hash cũ:** không thay thế việc xác minh mật khẩu gốc và có thể làm người dùng mất khả năng đăng nhập.
- **Buộc tất cả người dùng reset mà không xác định phạm vi:** có thể gây gián đoạn lớn; quyết định cần dựa trên bằng chứng và rủi ro, đồng thời có thể mở rộng nếu phạm vi không xác định được.
- **Không thu hồi session khi đã có bằng chứng chiếm quyền:** đổi mật khẩu không tự động vô hiệu hóa mọi session hoặc refresh token đang tồn tại.
- **Không kiểm tra backup/replica:** cùng một đường truy cập có thể tiếp tục làm lộ bản sao khác.
- **Đưa hash hoặc token vào ticket/log điều tra:** tạo thêm bản sao credential và mở rộng phạm vi sự cố.

## 13. Bài học và cải tiến dài hạn

Sau khi sự cố được kiểm soát, tổ chức cần chuyển các phát hiện thành thay đổi có người chịu trách nhiệm:

- Thu hẹp quyền đọc database, replica và backup; dùng tài khoản dịch vụ riêng và rà soát quyền định kỳ.
- Tách kho password hash khỏi secret manager/KMS/HSM; không để pepper hoặc key material nằm cùng bản sao database.
- Chuẩn hóa KDF cho mật khẩu mới, ưu tiên Argon2id khi phù hợp và benchmark tham số theo phần cứng thực tế.
- Đặt kế hoạch có thời hạn để nâng cấp hash legacy bằng verify-then-rehash hoặc reset password cho nhóm không thể tiếp tục hỗ trợ an toàn.
- Kiểm tra parser và giới hạn tham số để bản ghi bị sửa không thể ép máy chủ chạy KDF với chi phí bất thường.
- Cải thiện cảnh báo truy cập hàng loạt, export snapshot, thay đổi quyền và truy cập KMS/HSM.
- Diễn tập thu hồi session/token, reset password, thông báo người dùng và phục hồi bằng chứng.
- Rà soát retention và quyền truy cập audit log; giữ đủ bằng chứng nhưng không tạo thêm kho chứa mật khẩu/hash thật.
- Đưa bài học vào threat model, runbook, quy trình cấp quyền và kiểm thử bảo mật định kỳ.

## 14. Tiêu chí đóng case study

Đội ứng phó chỉ nên đề xuất đóng sự cố khi có bằng chứng rằng:

- Phạm vi database, snapshot, replica và trường dữ liệu bị ảnh hưởng đã được xác định hoặc giới hạn chưa biết đã được ghi rõ.
- Đường truy cập trái phép đã bị chặn; credential, quyền và principal liên quan đã được xử lý.
- Tình trạng pepper và các secret phụ thuộc đã được xác minh; kế hoạch xoay vòng/reset được thực hiện nếu cần.
- Nhóm tài khoản bị ảnh hưởng có quyết định rõ về reset password, rehash và thu hồi session/token.
- Người dùng nhận được thông báo phù hợp và có kênh hỗ trợ chính thức.
- Các hash legacy nguy hiểm được xử lý theo kế hoạch có thời hạn.
- Log, evidence, timeline và chain of custody được bảo toàn; không có secret hoặc hash thật trong tài liệu chia sẻ ngoài phạm vi.
- Kiểm thử sau khắc phục xác nhận quyền cũ bị từ chối, reset hoạt động, session/token cần thu hồi bị chặn và cảnh báo hoạt động.
- Phát hiện còn lại có owner, deadline, kiểm soát tạm thời và người chấp nhận rủi ro nếu có ngoại lệ.
- Báo cáo sau sự cố nêu nguyên nhân, tác động, thời gian phát hiện/containment/khôi phục và cải tiến cần hoàn thành.

Case này cho thấy việc bảo vệ password hash không kết thúc ở lựa chọn KDF. Quyền truy cập database, quản lý pepper, định dạng lưu, hash legacy, luồng reset, session, audit và khả năng ứng phó đều quyết định mức độ thiệt hại khi credential store bị lộ. Chuẩn bị trước các cơ chế này giúp đội ngũ phản ứng dựa trên bằng chứng và giảm nguy cơ kẻ tấn công tiếp tục khai thác bản sao đã lấy đi.
