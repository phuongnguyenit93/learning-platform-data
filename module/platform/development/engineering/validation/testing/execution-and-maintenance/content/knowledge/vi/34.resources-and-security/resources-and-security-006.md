# Tách dữ liệu kiểm thử khỏi dữ liệu người dùng thật

Dữ liệu kiểm thử cần đủ thực tế để kiểm tra hành vi của hệ thống, nhưng không nên làm lộ thông tin của người dùng thật. Sao chép nguyên cơ sở dữ liệu production sang môi trường test có thể giúp tái hiện một số tình huống nhanh chóng, song cũng đưa thông tin định danh, dữ liệu nhạy cảm, thông tin giao dịch và đôi khi cả bí mật truy cập vào nơi có ít kiểm soát hơn. Một lần xuất log, ảnh chụp màn hình, bản sao lưu hoặc quyền truy cập quá rộng có thể biến môi trường kiểm thử thành một đường rò rỉ dữ liệu.

Bài học này thuộc phạm vi **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**: chuẩn bị dữ liệu và môi trường, thực thi kiểm thử, lưu bằng chứng, phân tích thất bại và bảo trì test suite. Việc tách dữ liệu kiểm thử khỏi dữ liệu người dùng thật giúp các hoạt động đó có thể tái lập, truy vết và bảo vệ quyền riêng tư. Mục tiêu là cung cấp dữ liệu đủ đáp ứng kịch bản kiểm thử, đồng thời kiểm soát nguồn gốc, quyền truy cập, thời hạn lưu giữ và khả năng nhận diện cá nhân.

Sau bài học, người vận hành có thể:

- Giải thích rủi ro khi dùng bản sao dữ liệu production cho kiểm thử.
- Phân biệt dữ liệu tổng hợp, dữ liệu đã che, dữ liệu giả danh và dữ liệu đã ẩn danh.
- Chọn phương pháp tạo hoặc biến đổi dữ liệu phù hợp với mục tiêu kiểm thử.
- Thiết kế quy trình cấp phát, kiểm tra, truy cập, lưu giữ và hủy dữ liệu test.
- Bảo đảm dữ liệu có thể tái lập và vẫn giữ các ràng buộc cần thiết của ứng dụng.

## 1. Vì sao phải tách dữ liệu

Môi trường kiểm thử thường có nhiều người và hệ thống cùng truy cập: kỹ sư phát triển, QA, nhà cung cấp dịch vụ, runner CI, công cụ phân tích lỗi và hệ thống lưu artifact. Môi trường này có thể được làm mới thường xuyên, có quyền truy cập rộng hơn production hoặc gửi log sang dịch vụ khác. Nếu dữ liệu người dùng thật xuất hiện ở đó, phạm vi có thể tiếp cận thông tin cá nhân sẽ mở rộng theo.

Rủi ro không chỉ nằm trong bảng dữ liệu. Thông tin thật có thể xuất hiện trong:

- Log ứng dụng, stack trace, request/response và dữ liệu debug.
- Screenshot, video kiểm thử giao diện, file tải xuống và báo cáo test.
- Bản dump cơ sở dữ liệu, bản sao lưu, snapshot ổ đĩa và cache.
- Message queue, event stream, dữ liệu phân tích và bản xuất thủ công.
- Fixture, file seed, biến môi trường, script migration hoặc dữ liệu đính kèm ticket defect.
- Prompt, nội dung trao đổi hoặc tệp tải lên công cụ hỗ trợ phát triển.

Tách dữ liệu giúp giới hạn tác động nếu một tài khoản test bị lộ, một artifact được chia sẻ nhầm hoặc một môi trường bị xâm nhập. Việc này cũng giúp test ổn định hơn: dữ liệu được tạo có chủ đích, có phiên bản và không bất ngờ thay đổi khi dữ liệu production được cập nhật.

Các nguyên tắc cần giữ xuyên suốt:

1. Chỉ thu thập và cấp phát những trường dữ liệu cần cho kịch bản.
2. Ưu tiên dữ liệu tổng hợp được tạo riêng cho kiểm thử.
3. Chỉ dùng dữ liệu có nguồn gốc từ người dùng thật khi có căn cứ, phê duyệt và biện pháp bảo vệ phù hợp với chính sách của tổ chức.
4. Tách định danh, bí mật truy cập và dữ liệu nghiệp vụ; không dùng dữ liệu test làm thông tin đăng nhập production.
5. Kiểm tra cả dữ liệu lẫn các bản sao phát sinh như log, báo cáo và backup.
6. Quy định người chịu trách nhiệm, thời hạn sử dụng và cách hủy dữ liệu.

## 2. Phân biệt các loại dữ liệu

Các thuật ngữ sau thường bị dùng lẫn nhau, nhưng mức bảo vệ và khả năng nhận diện lại khác nhau.

| Loại dữ liệu | Ý nghĩa | Lưu ý khi dùng cho test |
| --- | --- | --- |
| Dữ liệu tổng hợp (synthetic data) | Dữ liệu được tạo mới bằng quy tắc, generator hoặc mô hình để phục vụ kịch bản. | Thường là lựa chọn ưu tiên. Cần kiểm tra dữ liệu không vô tình chứa bản ghi thật hoặc bí mật được nhúng trong mẫu. |
| Dữ liệu đã che (masked data) | Một số giá trị được thay thế hoặc ẩn, ví dụ thay tên và email bằng giá trị giả. | Chất lượng bảo vệ phụ thuộc cách che và các trường còn lại. Một vài trường bị che không đồng nghĩa toàn bộ bản ghi an toàn. |
| Dữ liệu giả danh (pseudonymized data) | Định danh trực tiếp được thay bằng mã khác; thông tin ánh xạ hoặc khóa có thể cho phép liên kết lại cá nhân. | Vẫn cần bảo vệ như dữ liệu có khả năng nhận diện. Phải kiểm soát riêng bảng ánh xạ và khóa. |
| Dữ liệu đã ẩn danh (anonymized data) | Dữ liệu đã được xử lý để cá nhân không còn có thể được nhận diện bằng các phương tiện hợp lý trong bối cảnh sử dụng. | Khó bảo đảm tuyệt đối. Các trường kết hợp hoặc nguồn dữ liệu bên ngoài có thể làm xuất hiện nguy cơ tái nhận diện. |
| Dữ liệu production nguyên bản | Bản ghi được lấy trực tiếp từ hệ thống đang phục vụ người dùng. | Không đưa vào môi trường test theo mặc định. Chỉ xem xét khi có quy trình được phê duyệt và biện pháp bảo vệ tương xứng. |

**Che dữ liệu không tự động biến dữ liệu thành dữ liệu ẩn danh.** Ví dụ, thay tên khách hàng bằng `User A` nhưng giữ nguyên email, số điện thoại, địa chỉ, mã đơn hàng hoặc thời điểm giao dịch vẫn có thể nhận diện người đó. Ngay cả khi bỏ các định danh trực tiếp, tổ hợp ngày sinh, khu vực nhỏ, nghề nghiệp và lịch sử giao dịch có thể đủ đặc trưng để liên kết với nguồn khác.

Giả danh cũng không phải ẩn danh: nếu tổ chức giữ bảng ánh xạ hoặc có thể khôi phục bằng khóa, dữ liệu vẫn có thể liên kết với cá nhân. Khi phân loại và cấp quyền, hãy căn cứ vào khả năng nhận diện trong toàn bộ bối cảnh, không chỉ tên kỹ thuật của phép biến đổi.

## 3. Chọn nguồn dữ liệu theo mục tiêu kiểm thử

Không có một loại dữ liệu phù hợp cho mọi test. Hãy bắt đầu từ câu hỏi kiểm thử cần trả lời, sau đó chọn nguồn dữ liệu có mức rủi ro thấp nhất đáp ứng được yêu cầu.

| Nhu cầu kiểm thử | Nguồn nên ưu tiên | Ví dụ |
| --- | --- | --- |
| Kiểm tra quy tắc nghiệp vụ, phân quyền và luồng thông thường | Dữ liệu tổng hợp có cấu trúc rõ ràng | Tài khoản giả, đơn hàng giả, trạng thái thanh toán mô phỏng. |
| Kiểm tra biên, lỗi và dữ liệu bất thường | Generator hoặc fixture chuyên biệt | Chuỗi rỗng, ký tự Unicode, số lượng bằng 0, giới hạn tối đa, bản ghi trùng. |
| Kiểm tra tải và hiệu năng | Dữ liệu tổng hợp với quy mô và phân bố được kiểm soát | Tập dữ liệu lớn có thể tạo lại bằng seed và cấu hình generator. |
| Tái hiện defect phụ thuộc cấu trúc phức tạp | Fixture tổng hợp mô phỏng cấu trúc gây lỗi; nếu chưa đủ, cân nhắc bản dữ liệu đã biến đổi theo quy trình được phê duyệt | Chuỗi quan hệ nhiều bảng, lịch sử trạng thái, sự kiện theo thời gian. |
| Kiểm tra migration và tương thích phiên bản | Dữ liệu tổng hợp theo phiên bản schema, hoặc fixture đã được làm sạch và phê duyệt | Bản ghi cũ thiếu trường mới, dữ liệu có giá trị legacy. |

Thứ tự cân nhắc thông thường là: dữ liệu tổng hợp được tạo riêng; fixture hoặc snapshot tổng hợp có kiểm soát; dữ liệu đã biến đổi được phê duyệt khi có lý do rõ ràng. Nếu một kịch bản chỉ chạy được trên dữ liệu production, cần mô tả chính xác điều kiện không thể mô phỏng, người phê duyệt, trường dữ liệu cần thiết, môi trường được phép và thời gian sử dụng. Không coi sự tiện lợi của việc sao chép dữ liệu là lý do đầy đủ.

## 4. Xác định trường cần bảo vệ

Trước khi tạo dataset, lập danh mục trường và phân loại theo mức nhạy cảm. Phân loại cần xét cả dữ liệu đơn lẻ và tổ hợp trường có thể nhận diện hoặc tiết lộ thông tin.

| Nhóm trường | Ví dụ | Cách xử lý thường dùng trong test |
| --- | --- | --- |
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ, địa chỉ chi tiết | Sinh giá trị giả hoặc thay bằng token; không giữ giá trị thật nếu kịch bản không cần. |
| Định danh gián tiếp | Ngày sinh, mã bưu chính, đơn vị, chức danh, thời điểm giao dịch | Tổng quát hóa, tạo lại hoặc giảm độ chính xác; đánh giá nguy cơ khi kết hợp nhiều trường. |
| Dữ liệu nhạy cảm | Hồ sơ tài chính, thông tin sức khỏe, dữ liệu vị trí chi tiết hoặc thông tin riêng tư khác | Không dùng dữ liệu thật trong test thông thường; mô phỏng bằng các trường hợp tổng hợp. |
| Bí mật và thông tin xác thực | Mật khẩu, API key, access token, private key, cookie phiên | Không sao chép. Dùng secret riêng cho test, có phạm vi quyền hạn và thời hạn ngắn. |
| Dữ liệu nghiệp vụ | Giá, số dư, trạng thái đơn hàng, hạn mức, mã sản phẩm | Tạo giá trị tổng hợp phù hợp quy tắc và ràng buộc nghiệp vụ. |
| Dữ liệu tự do | Ghi chú, nội dung chat, mô tả, tệp đính kèm | Sinh nội dung giả; kiểm tra log và artifact để tránh văn bản thật bị đưa vào. |

Hãy ghi lại tối thiểu tên trường, mục đích sử dụng, phân loại, phương pháp tạo hoặc biến đổi, nơi lưu, người được truy cập và thời hạn lưu. Nếu không có mục đích kiểm thử cụ thể cho một trường, loại trường đó khỏi dataset.

## 5. Phương pháp tạo và biến đổi dữ liệu

### Dữ liệu tổng hợp

Generator tạo bản ghi mới từ schema và quy tắc nghiệp vụ. Có thể dùng fixture viết tay cho tình huống nhỏ, factory trong mã test hoặc công cụ tạo dữ liệu cho tập lớn. Dữ liệu nên có đặc điểm rõ ràng để người đọc biết đó là dữ liệu giả, chẳng hạn email dùng miền dành riêng cho ví dụ như `example.test`, mã khách hàng bắt đầu bằng `TEST-` và tên hiển thị được tạo theo quy ước test.

Generator tốt cần kiểm soát được seed, phiên bản và tham số. Cùng một seed và cùng phiên bản generator nên tạo ra dataset tương đương để có thể tái hiện defect. Khi cần dữ liệu ngẫu nhiên, hãy ghi lại seed của lần chạy và không dùng giá trị ngẫu nhiên làm định danh duy nhất nếu hệ thống cần tham chiếu ổn định.

### Che hoặc thay thế giá trị

Data masking thay một trường bằng giá trị giả hoặc giá trị đã biến đổi. Có thể dùng che toàn bộ, che một phần, thay thế theo danh mục hoặc biến đổi theo quy tắc. Ví dụ, email thật được thay bằng địa chỉ tổng hợp; số điện thoại được thay bằng số test; tên được thay bằng tên giả.

Nếu test cần kiểm tra định dạng, độ dài hoặc tính duy nhất, giá trị thay thế phải tuân theo các ràng buộc đó. Nếu nhiều bảng cùng tham chiếu một khách hàng, cần thay thế nhất quán để khóa ngoại vẫn hợp lệ. Việc thay giá trị tùy tiện từng dòng có thể phá vỡ quan hệ dữ liệu và làm test không phản ánh đúng ứng dụng.

### Giả danh và tokenization

Giả danh thay định danh bằng một mã thay thế. Tokenization dùng token đại diện cho giá trị gốc và thường cần dịch vụ hoặc kho ánh xạ để khôi phục. Nếu có khả năng khôi phục hoặc liên kết lại, cần bảo vệ khóa, bảng ánh xạ và quyền sử dụng như thông tin nhạy cảm. Môi trường test thông thường không nên có quyền truy cập kho ánh xạ production.

Không dùng hash đơn giản của email, số điện thoại hoặc mã định danh làm biện pháp ẩn danh. Các giá trị có không gian khả năng đoán được có thể bị dò từ điển; nếu cần liên kết ổn định, hãy dùng cơ chế token hoặc HMAC có khóa được quản lý riêng theo chính sách bảo mật, và đánh giá nguy cơ liên kết. Không đưa khóa bí mật vào repository, fixture hoặc log.

### Tổng quát hóa và giảm độ chính xác

Tổng quát hóa làm giảm mức chi tiết, ví dụ thay ngày sinh chính xác bằng nhóm tuổi, địa chỉ chi tiết bằng khu vực rộng hơn hoặc thời điểm chính xác bằng ngày. Cách này có thể giữ được xu hướng cần kiểm thử mà giảm nguy cơ nhận diện. Tuy nhiên, phải xem xét tổ hợp trường còn lại và yêu cầu của test: nếu cần kiểm tra tính toán theo thời gian đến từng giây thì tổng quát hóa thời gian sẽ không phù hợp.

### Xóa dữ liệu không cần thiết

Loại bỏ trường hoặc bản ghi không phục vụ kịch bản thường là biện pháp giảm rủi ro đơn giản và hiệu quả. Xóa cột định danh không có nghĩa bản ghi chắc chắn ẩn danh; vẫn cần xem xét các trường còn lại và dữ liệu liên kết. Xóa phải áp dụng cả bản sao phát sinh theo chính sách lưu giữ, gồm artifact và backup.

## 6. Giữ chất lượng dữ liệu mà không mang theo dữ liệu thật

Dữ liệu test cần mô phỏng đúng các thuộc tính có ảnh hưởng đến hành vi hệ thống. Khi thay dữ liệu, cần giữ những đặc điểm phục vụ kiểm thử và loại bỏ chi tiết không cần thiết có thể nhận diện người dùng.

Các thuộc tính cần cân nhắc:

- **Schema và kiểu dữ liệu:** độ dài, kiểu, định dạng, trường bắt buộc và giá trị null.
- **Ràng buộc:** khóa chính, khóa ngoại, tính duy nhất, miền giá trị, trạng thái hợp lệ và quy tắc nghiệp vụ.
- **Quan hệ:** một khách hàng có nhiều đơn hàng, một giao dịch có nhiều sự kiện hoặc một tài khoản thuộc nhiều vai trò.
- **Phân bố:** tỷ lệ trạng thái, số lượng bản ghi, kích thước giao dịch và tần suất sự kiện khi test cần đặc điểm thống kê.
- **Trường hợp biên:** dữ liệu rỗng, cực đại, cực tiểu, ký tự đặc biệt, Unicode, múi giờ, dữ liệu trùng và thứ tự sự kiện bất thường.
- **Tính tái lập:** seed, phiên bản schema, phiên bản generator và tham số tạo dữ liệu.

Không nên cố tái tạo mọi phân bố production nếu điều đó đòi hỏi giữ các nhóm dữ liệu hiếm có khả năng nhận diện cao. Hãy mô hình hóa đúng đặc tính cần kiểm tra ở mức tổng hợp, ví dụ tạo một nhóm giao dịch lớn để kiểm tra hiệu năng thay vì sao chép các giao dịch hiếm của một khách hàng thật.

Ví dụ, để kiểm thử quy trình đặt hàng, có thể tạo khách hàng `TEST-CUST-001`, email `customer-001@example.test`, ba đơn hàng giả với các trạng thái `CREATED`, `PAID` và `CANCELLED`, cùng các dòng hàng tham chiếu đến sản phẩm test. Dataset vẫn kiểm tra được quan hệ khách hàng–đơn hàng–sản phẩm và quy tắc chuyển trạng thái mà không cần tên, email hay lịch sử mua hàng thật.

## 7. Kiến trúc và kiểm soát truy cập

Dataset an toàn cần được bảo vệ trong toàn bộ vòng đời, từ nơi tạo đến nơi hủy. Các biện pháp sau nên được áp dụng theo mức độ rủi ro và chính sách của tổ chức:

| Khu vực | Kiểm soát cần có |
| --- | --- |
| Nguồn tạo dữ liệu | Generator chạy bằng tài khoản riêng; không cần quyền đọc production nếu chỉ tạo dữ liệu tổng hợp. |
| Kho dữ liệu test | Phân tách với production; mã hóa khi lưu và truyền; phân quyền theo vai trò và dự án. |
| Tài khoản và secret | Dùng thông tin xác thực riêng cho test, quyền tối thiểu, thời hạn ngắn và có thể thu hồi. |
| Mạng và dịch vụ | Giới hạn kết nối từ môi trường test; tránh kết nối nhầm endpoint production hoặc gửi thông báo thật. |
| Log và artifact | Lọc hoặc che dữ liệu nhạy cảm; giới hạn quyền xem và thời gian lưu; không đính kèm dữ liệu thật vào ticket. |
| Bản sao lưu và cache | Áp dụng cùng phân loại, kiểm soát truy cập và lịch hết hạn như dataset gốc. |
| Truy cập con người | Cấp quyền theo nhu cầu, ghi nhận truy cập, rà soát định kỳ và thu hồi khi đổi vai trò hoặc kết thúc công việc. |
| Nhà cung cấp | Xác định dữ liệu nào được chia sẻ, mục đích, quyền truy cập, vị trí lưu và cách xóa theo thỏa thuận, chính sách áp dụng. |

Tài khoản test phải được nhận diện rõ và không có quyền vượt quá môi trường test. Dịch vụ gửi email, SMS, thanh toán hoặc webhook nên được thay bằng sandbox, mock hoặc sink nội bộ để test không tác động người dùng thật. Cấu hình môi trường phải ngăn việc dùng nhầm khóa, endpoint và tenant production.

Nếu một dataset có chứa dữ liệu giả danh hoặc dữ liệu đã biến đổi từ nguồn thật, hãy quản lý nó theo mức nhạy cảm tương ứng. Chỉ một nhóm được phê duyệt mới được thực hiện bước trích xuất và biến đổi; kỹ sư kiểm thử chỉ nhận kết quả đã qua kiểm tra. Bảng ánh xạ, khóa và dữ liệu nguồn phải nằm trong vùng kiểm soát riêng, không được đưa vào cùng gói dữ liệu test.

## 8. Quy trình cấp phát và vòng đời dữ liệu test

Một quy trình có thể vận hành và kiểm toán nên có các bước rõ ràng:

1. **Xác định mục đích.** Ghi rõ test suite, kịch bản, trường cần có, quy mô và thời gian sử dụng. Loại bỏ trường không liên quan.
2. **Chọn nguồn.** Ưu tiên generator hoặc fixture tổng hợp. Nếu cần biến đổi dữ liệu từ nguồn thật, ghi căn cứ, phạm vi, phê duyệt và môi trường được phép.
3. **Tạo hoặc biến đổi trong vùng kiểm soát.** Dùng tài khoản chuyên biệt, công cụ được quản lý và quy trình có thể lặp lại. Không xuất bản dump nguyên bản ra máy cá nhân hoặc thư mục chia sẻ.
4. **Kiểm tra quyền riêng tư và chất lượng.** Quét các trường nhạy cảm, bí mật, giá trị định danh còn sót; kiểm tra liên kết giữa các bảng, schema, phân bố và kịch bản biên.
5. **Phê duyệt và phát hành dataset.** Gắn mã phiên bản, nguồn, seed hoặc tham số, phiên bản schema, người tạo, người duyệt và ngày hết hạn. Chỉ công bố cho môi trường và nhóm đã xác định.
6. **Cấp quyền và sử dụng.** Cấp quyền tối thiểu; theo dõi truy cập; lưu liên kết dataset version trong run ID để kết quả test có thể truy vết.
7. **Làm mới hoặc thu hồi.** Khi schema, kịch bản hoặc quyền thay đổi, tạo phiên bản mới và thu hồi bản cũ. Không cập nhật âm thầm một dataset đang được nhiều pipeline sử dụng.
8. **Hủy và xác minh.** Xóa dữ liệu khỏi kho, cache và artifact theo lịch; xử lý backup theo chính sách vòng đời; ghi nhận kết quả hủy và ngoại lệ nếu có.

Một manifest đơn giản có thể mô tả dataset đã phát hành:

```yaml
dataset_id: order-flow-smoke
version: 3
classification: synthetic
source: generated
schema_version: orders-v5
generator_version: 2.4.1
seed: 481516
environment: qa-isolated
owner: quality-engineering
created_at: 2026-12-01
expires_at: 2027-01-01
contains_real_user_data: false
```

Đây là ví dụ cấu trúc metadata, không phải quy định tên trường bắt buộc. Không ghi bí mật, khóa hoặc dữ liệu người dùng vào manifest. Nếu dataset có nguồn gốc từ dữ liệu thật đã biến đổi, metadata phải mô tả đúng nguồn gốc và phân loại; không đánh dấu `synthetic` chỉ vì một số trường đã được thay thế.

## 9. Tích hợp kiểm soát vào CI/CD

Pipeline có thể tự động hóa phần lớn kiểm tra trước khi cấp dataset cho test suite. Một luồng tham khảo:

```mermaid
flowchart TD
    A[Định nghĩa kịch bản và trường cần thiết] --> B[Chọn generator hoặc nguồn được phê duyệt]
    B --> C[Tạo dữ liệu tổng hợp hoặc biến đổi trong vùng kiểm soát]
    C --> D[Quét dữ liệu nhạy cảm và secret]
    D --> E{Kiểm tra đạt?}
    E -- Không --> F[Chặn phát hành và điều tra]
    E -- Có --> G[Kiểm tra schema, quan hệ và kịch bản biên]
    G --> H{Chất lượng đạt?}
    H -- Không --> F
    H -- Có --> I[Đóng gói dataset có version và manifest]
    I --> J[Cấp quyền cho môi trường test]
    J --> K[Chạy test và lưu dataset version cùng run ID]
    K --> L[Hết hạn, thu hồi và hủy theo chính sách]
```

Các kiểm tra tự động có thể bao gồm:

- Tìm email, số điện thoại, số giấy tờ hoặc mẫu định danh không thuộc miền dữ liệu giả đã quy ước.
- Phát hiện secret, token, private key hoặc chuỗi credential bị nhúng trong fixture và artifact.
- Kiểm tra trường bắt buộc, khóa ngoại, giá trị duy nhất, trạng thái hợp lệ và số lượng bản ghi.
- Xác nhận dataset được tạo từ generator hoặc pipeline có phiên bản được chấp thuận.
- Kiểm tra endpoint, tài khoản và secret của môi trường test không trỏ đến production.
- Chặn việc tải dataset quá hạn hoặc dataset chưa có chủ sở hữu/phê duyệt.

Quét mẫu theo biểu thức chính quy có thể giúp phát hiện dữ liệu bị lộ, nhưng không chứng minh dataset đã an toàn. Dữ liệu tự do, định danh gián tiếp và tổ hợp trường cần quy trình đánh giá phù hợp. Với dataset có nguồn gốc từ người dùng thật, cần bước kiểm tra và phê duyệt theo chính sách của tổ chức trước khi cấp phát.

Khi test thất bại, artifact nên tham chiếu `dataset_id`, `version`, generator version và seed thay vì đính kèm bản dữ liệu có thể chứa thông tin nhạy cảm. Nếu cần cung cấp dữ liệu tái hiện lỗi, hãy tạo fixture tổng hợp tối thiểu thể hiện điều kiện gây lỗi và liên kết fixture đó với defect.

## 10. Xử lý khi phát hiện dữ liệu thật trong môi trường test

Nếu phát hiện dữ liệu người dùng thật hoặc secret xuất hiện ngoài phạm vi được phép, cần xử lý như một sự cố dữ liệu theo quy trình nội bộ:

1. Ngừng chia sẻ hoặc sử dụng dataset và artifact có liên quan; hạn chế quyền truy cập trong phạm vi có thể.
2. Ghi nhận vị trí, loại dữ liệu, thời điểm phát hiện, hệ thống liên quan và nhóm có quyền truy cập. Không sao chép thêm dữ liệu nhạy cảm vào ticket hoặc cuộc trao đổi.
3. Báo cho đầu mối bảo mật, quyền riêng tư hoặc chủ sở hữu dữ liệu theo quy trình của tổ chức.
4. Thu hồi secret nếu thông tin xác thực bị lộ; đánh giá các bản sao, log, cache và backup có thể bị ảnh hưởng.
5. Xóa hoặc thay thế dữ liệu theo chỉ dẫn được phê duyệt; xác minh phạm vi xử lý và ghi lại bằng chứng phù hợp.
6. Tìm nguyên nhân gốc trong pipeline, quyền truy cập hoặc quy trình tạo dữ liệu; bổ sung kiểm tra để ngăn tái diễn.

Không tự ý gửi dữ liệu nhạy cảm cho người khác để nhờ phân tích. Việc lưu giữ bằng chứng sự cố phải tuân theo hướng dẫn của nhóm có thẩm quyền, vì xóa ngay mọi bản sao có thể làm mất thông tin cần cho điều tra; ngược lại, giữ lại không kiểm soát cũng kéo dài rủi ro.

## 11. Ví dụ thiết kế bộ dữ liệu test cho luồng đăng ký

Giả sử cần kiểm thử đăng ký tài khoản, xác minh email và phân quyền. Bộ dữ liệu có thể được tạo hoàn toàn bằng generator:

| Trường | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| `user_id` | `TEST-USER-001` | Định danh test ổn định. |
| `email` | `user-001@example.test` | Kiểm tra định dạng và luồng xác minh email giả lập. |
| `display_name` | `Test User 001` | Kiểm tra hiển thị tên. |
| `account_status` | `PENDING_VERIFICATION` | Kiểm tra trạng thái trước xác minh. |
| `role` | `CUSTOMER` | Kiểm tra phân quyền người dùng. |
| `created_at` | `2026-12-01T09:00:00Z` | Kiểm tra xử lý thời gian theo múi giờ. |

Tạo thêm các bản ghi riêng cho trường hợp email đã xác minh, tài khoản bị khóa, email trùng, tên rỗng và vai trò không hợp lệ. Dịch vụ gửi thư trỏ đến hộp thư giả lập hoặc sink nội bộ. Test xác minh token dùng token chỉ có giá trị trong môi trường test và được tạo lại theo mỗi lần chạy. Không gửi thư đến địa chỉ người dùng thật và không dùng token hoặc mật khẩu production.

Nếu test cần xác minh dữ liệu được ghi vào cơ sở dữ liệu, có thể seed dữ liệu qua factory hoặc fixture được quản lý:

```sql
INSERT INTO test_users (
    user_id,
    email,
    display_name,
    account_status,
    role
)
VALUES
    ('TEST-USER-001', 'user-001@example.test', 'Test User 001',
     'PENDING_VERIFICATION', 'CUSTOMER'),
    ('TEST-USER-002', 'user-002@example.test', 'Test User 002',
     'ACTIVE', 'CUSTOMER'),
    ('TEST-USER-003', 'user-003@example.test', 'Test User 003',
     'LOCKED', 'CUSTOMER');
```

Tên bảng và giá trị trạng thái chỉ mang tính minh họa, cần điều chỉnh theo schema của ứng dụng. Seed nên chạy trong cơ sở dữ liệu test cô lập, có cơ chế dọn dữ liệu và có thể thực thi lặp lại mà không tạo bản ghi trùng ngoài dự kiến.

## 12. Checklist trước khi dùng dataset

- [ ] Mục đích, suite, kịch bản và trường dữ liệu cần thiết đã được xác định.
- [ ] Nguồn dữ liệu được ghi nhận; dữ liệu tổng hợp được ưu tiên.
- [ ] Không có dữ liệu production nguyên bản hoặc secret trong dataset test thông thường.
- [ ] Trường định danh trực tiếp, gián tiếp và dữ liệu tự do đã được đánh giá.
- [ ] Phương pháp masking/tokenization không phá vỡ ràng buộc cần kiểm thử.
- [ ] Không dựa vào hash đơn giản để tuyên bố dữ liệu đã ẩn danh.
- [ ] Schema, quan hệ, phân bố cần thiết và trường hợp biên đã được xác minh.
- [ ] Dataset có version, seed hoặc tham số, owner, môi trường và thời hạn hết hạn.
- [ ] Quyền truy cập được giới hạn; secret và endpoint chỉ thuộc môi trường test.
- [ ] Log, screenshot, trace, artifact, cache và backup được kiểm soát tương ứng.
- [ ] Pipeline có bước kiểm tra trước khi phát hành dataset.
- [ ] Có quy trình thu hồi, hủy và xử lý khi phát hiện dữ liệu thật.

Tách dữ liệu kiểm thử khỏi dữ liệu người dùng thật là một phần của thiết kế chất lượng và bảo mật. Khi dữ liệu có nguồn gốc rõ ràng, được tạo hoặc biến đổi có kiểm soát, có phiên bản và thời hạn, đội ngũ có thể tái hiện kết quả test mà không mở rộng không cần thiết phạm vi tiếp xúc với thông tin người dùng. Điều đó giúp quá trình kiểm thử, phân tích defect và vận hành CI/CD an toàn, nhất quán và dễ truy vết hơn.
