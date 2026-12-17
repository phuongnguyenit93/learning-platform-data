# Tiếp nhận minh chứng và xác thực với đơn vị cấp

> **Trọng tâm bài học:** Thiết kế việc tiếp nhận, đối chiếu với đơn vị cấp và ra quyết định sử dụng minh chứng cho đúng sinh viên, chương trình, khóa và đợt xét. **Nguyên tắc cốt lõi:** Tách trạng thái tiếp nhận, trạng thái xác thực và kết luận đáp ứng chuẩn; mọi kết luận phải truy lại được phiên bản minh chứng, nguồn xác nhận và chính sách của cơ sở đào tạo đã áp dụng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân tách hồ sơ đề nghị, minh chứng, phiên bản tệp, yêu cầu xác thực và quyết định đáp ứng chuẩn.
- Xác định đầu vào, trách nhiệm, kết quả và các ngoại lệ của việc xác thực với đơn vị cấp.
- Thiết kế trạng thái không đánh đồng “đã nộp”, “đã xác thực” và “đạt chuẩn”.
- Gắn kết quả với chương trình áp dụng cho từng khóa và phiên bản chính sách cụ thể.
- Đặc tả cách xử lý chậm phản hồi, sai thông tin, minh chứng bị thu hồi, cấp lại, phúc khảo và tác động đến các quyết định học vụ liên quan.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một sinh viên tải lên bản chụp chứng chỉ và khai rằng mình đã đạt chuẩn ngoại ngữ. Hệ thống nhận được tệp không có nghĩa là chứng chỉ do đúng đơn vị phát hành; chứng chỉ có thật cũng không có nghĩa là được áp dụng cho chuẩn đầu ra của sinh viên đó.

Trong quản lý đào tạo, quy trình này cần trả lời riêng từng câu hỏi:

1. **Đã nhận được gì, của ai, cho yêu cầu nào?**
2. **Tài liệu có đủ dữ kiện để kiểm tra không?**
3. **Đơn vị cấp có xác nhận việc phát hành và trạng thái hiện tại không?**
4. **Người có tên trong minh chứng có đúng là sinh viên đang nộp không?**
5. **Minh chứng đã xác thực có đáp ứng chuẩn áp dụng cho chương trình, khóa và đợt xét này không?**

Bài học tập trung vào tiếp nhận minh chứng chuẩn đầu ra và xác thực với đơn vị cấp trong phạm vi BUSINESS_DOMAIN_EDUCATION. Không trình bày lại kỹ thuật BA cơ bản, không coi một bộ quy tắc minh họa là quy định chung của ngành giáo dục.

## 2. Phạm vi và thuật ngữ

### 2.1. Các đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Yêu cầu chuẩn đầu ra | Năng lực và điều kiện phải đạt theo chương trình áp dụng | Chuẩn ngoại ngữ O-ENG của chương trình CNTT khóa 2025 |
| Hồ sơ đề nghị | Yêu cầu của một sinh viên được xem xét một hoặc nhiều chuẩn trong một đợt | Hồ sơ HS-025 đề nghị xét O-ENG |
| Minh chứng | Tài liệu hoặc bản ghi dùng để chứng minh kết quả | Chứng chỉ E-LANG mang số SV-01628 |
| Phiên bản minh chứng | Một bản nộp hoặc bản thay thế của cùng minh chứng | Bản chụp lần đầu, bản rõ nét được bổ sung |
| Yêu cầu xác thực | Một công việc liên hệ hoặc tra cứu theo kênh được cơ sở đào tạo chấp nhận | Xác minh số chứng chỉ với đơn vị cấp |
| Kết quả xác thực | Kết luận có giới hạn về nguồn phát hành, chủ thể và tình trạng | Đơn vị cấp xác nhận còn hiệu lực tại ngày trả lời |
| Quyết định áp dụng | Kết luận minh chứng được dùng thế nào cho yêu cầu học vụ | Đáp ứng O-ENG cho đợt xét tháng 6/2027 |

Một hồ sơ có thể chứa nhiều minh chứng. Một minh chứng có thể hỗ trợ nhiều yêu cầu nếu chính sách cho phép, nhưng mỗi yêu cầu phải có kết luận áp dụng riêng. Một yêu cầu xác thực có thể cần nhiều lần trao đổi; không được tính mỗi email nhắc lại là một minh chứng mới.

### 2.2. Ranh giới với các thực thể học vụ

- **Học phần** là đơn vị trong chương trình; có mã, số tín chỉ, nội dung và điều kiện liên quan.
- **Lớp học phần** là lần mở để giảng dạy học phần trong một kỳ học, có lịch và sức chứa.
- **Kỳ học** là khoảng tổ chức đào tạo dùng để quản lý mở lớp, đăng ký và kết quả.
- **Lần đăng ký** là việc một sinh viên đăng ký một lớp học phần cụ thể. Học lại tạo lần đăng ký khác, không ghi đè lần trước.
- **Lần thi** là một lần đánh giá gắn với quy trình khảo thí; có thể có nhiều lần thi trong phạm vi một lần đăng ký theo chính sách của cơ sở đào tạo.

Kết quả một lần thi, điểm học phần và chứng chỉ ngoài trường đều có thể là dữ liệu đầu vào cho xét chuẩn, nhưng không phải một loại đối tượng. Không gán số chứng chỉ ngoài trường làm mã lần thi nội bộ.

Việc công nhận chứng chỉ để đạt chuẩn đầu ra **không tự động** tạo điểm học phần, công nhận tín chỉ hay miễn điều kiện tiên quyết. Nếu có quy định quy đổi, đó phải là một quyết định riêng được căn cứ đúng chương trình áp dụng.

## 3. Bộ quy tắc minh họa có phiên bản

Toàn bộ tên tổ chức, chứng chỉ, mã và quy tắc ở phần ví dụ dưới đây là **giả định để học phân tích nghiệp vụ**, không phải hướng dẫn áp dụng cho một trường có thật.

Cơ sở đào tạo Minh Hòa ban hành bộ quy tắc **CĐR-2027.1**, áp dụng cho xét chuẩn đầu ra của chương trình **CNTT-2025.1**, khóa tuyển sinh **K2025**. Khi mô phỏng, giả định bộ quy tắc này có hiệu lực từ 01/01/2027 và bao gồm:

| Mã quy tắc | Nội dung minh họa |
|---|---|
| R01 | O-ENG chấp nhận chứng chỉ E-LANG mức L3 trở lên do đơn vị cấp nằm trong danh mục được phê duyệt tại thời điểm xét |
| R02 | Chứng chỉ phải còn giá trị tại ngày chốt của đợt xét; thời hạn sử dụng của loại chứng chỉ được lấy từ danh mục chính sách, không tự suy từ mẫu tệp |
| R03 | Việc phát hành phải được xác nhận qua cổng tra cứu hoặc kênh liên hệ chính thức đã được nhà trường kiểm tra |
| R04 | Dữ kiện định danh phải đủ để đối chiếu với sinh viên; khác biệt có ý nghĩa phải được giải quyết trước khi công nhận |
| R05 | Hồ sơ chờ xác thực hoặc phản hồi không rõ ràng chưa được tính là đạt chuẩn |
| R06 | Đạt O-ENG bằng chứng chỉ ngoài trường không đồng nghĩa được công nhận tín chỉ học phần NN201 |
| R07 | Chỉ người có thẩm quyền được phê duyệt kết luận áp dụng; người xử lý xác thực không tự bỏ qua các bước phê duyệt bắt buộc |
| R08 | Quy trình có hạn bổ sung, thời gian nhắc và tuyến xử lý quá hạn riêng; quá hạn phản hồi từ đơn vị cấp không tự biến thành “chứng chỉ giả” |

Trong bài tập, danh mục chính sách quy định E-LANG có thời gian được sử dụng là 24 tháng theo khoảng ngày được xác định cho từng chứng chỉ. Ví dụ này dùng mốc ghi rõ **có giá trị sử dụng đến hết ngày 09/04/2028**, không yêu cầu người học tự tính ngày hết hạn.

Khóa K2024 của cùng ngành có thể dùng chương trình và chính sách khác. Không sao chép kết luận của sinh viên K2025 sang sinh viên K2024 chỉ vì họ nộp cùng loại chứng chỉ. Nếu sinh viên đổi chương trình, bảo lưu hoặc chuyển khóa, cần xác định lại chương trình áp dụng theo quyết định hợp lệ của cơ sở đào tạo.

## 4. Các bên và quyền quyết định

| Bên tham gia | Trách nhiệm chính | Không nên tự quyết |
|---|---|---|
| Sinh viên | Khai dữ kiện, nộp bản rõ, bổ sung và giải trình khác biệt | Tự xác nhận tính hợp lệ chỉ bằng cam kết cá nhân |
| Bộ phận tiếp nhận | Kiểm tra tính đầy đủ, phân loại, ghi nhận thời điểm nhận | Coi tệp đầy đủ là đã đạt chuẩn |
| Bộ phận xác thực | Gửi yêu cầu, lưu bằng chứng phản hồi, đối chiếu nguồn và định danh | Tự tạo quy tắc quy đổi ngoài chính sách |
| Đơn vị cấp | Xác nhận dữ kiện phát hành, kết quả, trạng thái theo phạm vi thẩm quyền | Quyết định thay trường rằng sinh viên được tốt nghiệp |
| Đơn vị quản lý chương trình | Làm rõ chuẩn, danh mục và quy tắc theo khóa | Sửa dữ kiện phát hành của đơn vị cấp |
| Người phê duyệt | Ra quyết định áp dụng, nêu căn cứ và phạm vi hiệu lực | Phê duyệt không lưu dấu vết khi có yêu cầu kiểm tra chéo |
| Bộ phận khảo thí/đào tạo liên quan | Xử lý kết quả học phần, lần thi, công nhận tín chỉ hoặc xét tốt nghiệp trong phạm vi được giao | Dùng kết quả xác thực thay mọi quyết định học vụ khác |

Cần xác định ai xử lý trường hợp người cấp chứng chỉ cũng là đối tác đào tạo của trường, ai giải quyết khiếu nại và ai có quyền thu hồi quyết định công nhận. Các vai trò này phải được cấu hình theo cơ cấu từng cơ sở đào tạo, không mặc định tên phòng ban giống nhau ở mọi nơi.

## 5. Tiếp nhận minh chứng: chốt đúng dữ kiện trước khi liên hệ

### 5.1. Tập dữ kiện tối thiểu

**Ở cấp hồ sơ đề nghị:**

- Mã sinh viên và tham chiếu hồ sơ định danh đang được quản lý.
- Chương trình áp dụng, khóa tuyển sinh, phiên bản chuẩn và đợt xét.
- Chuẩn đang đề nghị xét; mục đích sử dụng: xét chuẩn, miễn học, công nhận tín chỉ hay việc khác.
- Ngày giờ nộp, kênh nộp, trạng thái tiếp nhận và thời hạn bổ sung được thông báo.
- Người nộp; nếu nộp thay, căn cứ đại diện theo quy trình của cơ sở đào tạo.

**Ở cấp minh chứng:**

- Loại tài liệu, tên đơn vị cấp và mã đơn vị cấp trong danh mục.
- Số chứng chỉ hoặc mã tra cứu, ngày cấp, kết quả/mức đạt được khai.
- Họ tên, ngày sinh hoặc dữ kiện đối chiếu tối thiểu thực sự cần thiết.
- Thời hạn được ghi trên tài liệu nếu có và thời hạn được chính sách chấp nhận, lưu riêng hai khái niệm này.
- Phiên bản tệp, thời điểm tải lên, người tải và liên kết với bản trước.
- Nguồn minh chứng, phương thức xác thực dự kiến, phạm vi thông tin được phép gửi.

Không yêu cầu mọi hồ sơ đều phải có ảnh giấy tờ tùy thân. Chọn dữ kiện tối thiểu theo kênh xác thực, chính sách dữ liệu và yêu cầu đối chiếu của từng cơ sở đào tạo. Nếu cần thêm dữ kiện, phải biết lý do và giới hạn người được xem.

### 5.2. Kiểm tra tiếp nhận không phải xác thực

Bộ phận tiếp nhận có thể kiểm tra:

- Đã có đủ các mặt/trang cần thiết, tệp mở được và chữ có đọc được không.
- Số chứng chỉ trên biểu mẫu có khớp bản nộp không.
- Đơn vị cấp và loại chứng chỉ có định danh được không.
- Minh chứng đã được nộp trong hồ sơ khác của cùng sinh viên chưa.
- Cùng số chứng chỉ có đang xuất hiện ở sinh viên khác không.
- Hồ sơ đang nằm trong đúng đợt và đúng mục đích đề nghị không.

Phát hiện ảnh mờ dẫn đến yêu cầu bổ sung, không phải kết luận “không thật”. Phát hiện hai người dùng cùng số chứng chỉ là dấu hiệu cần xác minh; chưa đủ để kết luận gian lận, vì số có thể chỉ duy nhất trong một đơn vị cấp hoặc trong một loại chứng chỉ.

### 5.3. Không mất dấu bản gốc khi bổ sung

Khi sinh viên nộp bản rõ hơn:

1. Giữ phiên bản đã nhận cùng mốc nộp ban đầu.
2. Tạo phiên bản mới, ghi lý do bổ sung và quan hệ thay thế.
3. Xác định bản nào đang là bản được xét.
4. Nếu dữ kiện trọng yếu thay đổi, đánh giá lại yêu cầu xác thực đang xử lý.
5. Không để phản hồi xác thực của số cũ tự động gắn sang số chứng chỉ mới.

Mốc hoàn tất hồ sơ và mốc nộp lần đầu cần lưu riêng. Quy tắc hồ sơ bổ sung sau hạn có còn được xét đợt hiện tại hay không phải thuộc chính sách của cơ sở đào tạo.

## 6. Xác thực với đơn vị cấp

### 6.1. Xác định kênh trước khi gửi

Các kênh có thể được cơ sở đào tạo chấp nhận gồm cổng tra cứu chính thức, kết nối dữ liệu có thỏa thuận, văn bản phản hồi hoặc email từ đầu mối đã được kiểm tra. Không mặc định kênh nào luôn đủ cho mọi loại chứng chỉ.

Một mã QR chỉ chứa đường dẫn hoặc dữ liệu. Việc quét được QR chưa chứng minh được đơn vị nào kiểm soát nơi tra cứu, bản ghi còn hiệu lực hay người cầm tài liệu là chủ thể thật.

Danh mục đơn vị cấp cần thể hiện:

- Định danh tổ chức, tên cũ/tên mới và phạm vi được xác minh.
- Các loại chứng chỉ tương ứng; nếu có đại lý tổ chức thi thì phân biệt với chủ thể phát hành.
- Kênh và đầu mối chính thức được phê duyệt, thời gian có hiệu lực của thông tin liên hệ.
- Căn cứ kiểm tra kênh, người duyệt và ngày kiểm tra gần nhất.
- Cách xử lý khi cổng hỏng, đơn vị đổi tên, ngừng hoạt động hoặc chuyển đơn vị lưu trữ.

Không sử dụng duy nhất địa chỉ email do sinh viên nhập để coi đó là đầu mối chính thức. Cần kiểm tra nguồn độc lập theo quy trình của trường. Không gửi dữ kiện nhạy cảm đến đường dẫn lạ chỉ vì xuất hiện trên bản chứng chỉ.

### 6.2. Nội dung yêu cầu phải đủ và có giới hạn

Một yêu cầu xác thực nên có mã tham chiếu, mục đích, thông tin liên hệ của bộ phận xử lý, căn cứ chia sẻ dữ liệu theo quy trình đã được phê duyệt và dữ kiện cần đối chiếu.

Ví dụ nội dung nghiệp vụ, không phải mẫu gửi áp dụng mặc định:

> Đề nghị xác nhận chứng chỉ E-LANG số SV-01628 được khai cấp ngày 10/04/2026 cho người có dữ kiện định danh đính kèm có do đơn vị phát hành không; mức kết quả được ghi nhận là gì; bản ghi hiện có bị sửa, cấp lại hoặc thu hồi không. Vui lòng phản hồi theo mã yêu cầu XT-048.

Thông tin định danh đính kèm chỉ gồm những trường cần thiết qua kênh đã được chấp nhận. Không gửi toàn bộ hồ sơ học tập, bảng điểm, công nợ hoặc thông tin gia đình khi việc xác minh không cần đến chúng.

### 6.3. Các lớp xác thực cần được phân biệt

| Lớp kiểm tra | Câu hỏi | Kết quả có thể có |
|---|---|---|
| Nguồn phản hồi | Phản hồi có từ kênh được xác nhận của đơn vị có thẩm quyền không? | Đủ tin cậy / cần kiểm tra lại nguồn |
| Bản ghi phát hành | Có bản ghi khớp số và loại chứng chỉ không? | Tìm thấy / không tìm thấy / chưa tra được |
| Nội dung | Ngày cấp, mức đạt và dữ kiện chính có khớp không? | Khớp / sai khác / phản hồi chưa đủ |
| Chủ thể | Người được cấp có tương ứng với sinh viên nộp không? | Khớp / cần bổ sung / không khớp sau xác minh |
| Tình trạng | Có cấp lại, điều chỉnh, hủy hoặc thu hồi không? | Còn được xác nhận / bị thay thế / bị thu hồi / chưa rõ |
| Phạm vi kết luận | Kết quả xác nhận được dùng cho phiên bản nào và tại thời điểm nào? | Xác định được / cần làm rõ |

“Không tìm thấy” có thể do sai mã, dữ liệu cũ chưa số hóa hoặc tra nhầm đơn vị. Cần phân biệt với “đơn vị cấp xác nhận không phát hành”. Cả hai đều không được âm thầm chuyển thành “đã xác thực”.

### 6.4. Lưu dấu vết đủ để giải thích lại

Mỗi lần xác thực cần lưu:

- Mã yêu cầu, mã minh chứng và phiên bản dữ kiện đã gửi.
- Kênh, đơn vị/đầu mối được liên hệ, thời điểm gửi, mốc nhắc và thời điểm nhận.
- Phạm vi các trường được yêu cầu xác nhận.
- Phản hồi gốc hoặc tham chiếu có kiểm soát đến phản hồi gốc.
- Kết quả đối chiếu từng trường, điểm khác biệt và người xử lý.
- Kết luận, căn cứ kết luận, người duyệt nếu quy trình yêu cầu.
- Thời điểm mà kết luận phản ánh trạng thái của bản ghi.

Một bản chụp màn hình tra cứu cần đi kèm ngữ cảnh tra cứu và thời điểm; không nên đứng một mình như bằng chứng không thể kiểm tra lại. Dấu vân tay tệp giúp nhận biết tệp có thay đổi, nhưng không tự chứng minh chứng chỉ do đơn vị cấp thật sự phát hành.

## 7. Trạng thái và chuyển trạng thái

### 7.1. Dùng ba trục trạng thái độc lập

| Trục | Giá trị minh họa |
|---|---|
| Hồ sơ tiếp nhận | Nháp → Đã nộp → Cần bổ sung → Đủ để xử lý; có thể Rút hồ sơ |
| Xác thực minh chứng | Chưa khởi tạo → Đang xác thực → Đã xác thực; hoặc Cần làm rõ / Không được xác nhận / Bị thu hồi |
| Áp dụng chuẩn | Chưa đánh giá → Chờ đủ căn cứ → Đáp ứng / Không đáp ứng / Cần xem xét lại |

Ba trục giải thích được các tình huống như:

- Tệp đầy đủ, đang chờ đơn vị cấp phản hồi: tiếp nhận đủ, chưa xác thực, chưa được công nhận.
- Chứng chỉ đúng nhưng hết giá trị tại ngày chốt: đã xác thực, không đáp ứng đợt xét đó.
- Chứng chỉ đáp ứng O-ENG nhưng không được quy đổi NN201: đạt chuẩn, chưa có quyết định công nhận tín chỉ.
- Chứng chỉ bị thu hồi sau khi đã công nhận: giữ lịch sử công nhận, mở xem xét lại theo thẩm quyền.

### 7.2. Điều kiện chuyển quan trọng

| Chuyển trạng thái | Điều kiện và kiểm soát |
|---|---|
| Đã nộp → Cần bổ sung | Có danh sách thiếu/sai cụ thể, thời hạn và người chịu trách nhiệm |
| Đủ để xử lý → Đang xác thực | Đã chọn đúng kênh và chốt phiên bản dữ kiện được gửi |
| Đang xác thực → Đã xác thực | Nguồn phản hồi được kiểm tra, nội dung và chủ thể đủ căn cứ, không còn khác biệt trọng yếu chưa giải quyết |
| Đang xác thực → Cần làm rõ | Có phản hồi thiếu hoặc mâu thuẫn; ghi rõ cần ai trả lời gì |
| Đang xác thực → Không được xác nhận | Có căn cứ đủ theo chính sách; phải ghi phân loại lý do, không dùng nhãn này cho mọi trường hợp quá hạn |
| Đã xác thực → Đáp ứng | Chương trình, chuẩn, danh mục, mức đạt và mốc hiệu lực phù hợp; người có thẩm quyền phê duyệt |
| Đáp ứng → Cần xem xét lại | Có thông tin thu hồi, sai chủ thể hoặc thay đổi trọng yếu; không âm thầm xóa quyết định cũ |

Hết thời gian chờ có thể chuyển công việc sang tuyến xử lý quá hạn, nhưng không cho phép tự kết luận chứng chỉ thật hay giả. Nếu trường cho phép xét có điều kiện, phải có trạng thái và quyết định riêng, điều kiện hết hiệu lực rõ ràng; không giả lập bằng cách đánh dấu “đáp ứng”.

### 7.3. Luồng xử lý và các điểm dừng

```mermaid
flowchart TD
    A["Nhận hồ sơ và phiên bản minh chứng"] --> B{"Dữ kiện đủ để xử lý?"}
    B -->|Không| C["Yêu cầu bổ sung có hạn và lý do"]
    C --> A
    B -->|Có| D["Chốt phiên bản và chọn kênh đã phê duyệt"]
    D --> E["Gửi yêu cầu hoặc tra cứu đơn vị cấp"]
    E --> F{"Nguồn, nội dung và chủ thể đủ căn cứ?"}
    F -->|Chưa rõ hoặc quá hạn| G["Cần làm rõ hoặc chuyển tuyến quá hạn"]
    G --> E
    F -->|Có căn cứ không xác nhận| H["Ghi kết luận và lý do không được xác nhận"]
    F -->|Khớp| I["Lưu kết quả xác thực đúng phiên bản"]
    I --> J["Đối chiếu chương trình, khóa, chính sách và mốc xét"]
    J --> K{"Đủ điều kiện áp dụng?"}
    K -->|Không| L["Không đáp ứng đợt xét và thông báo căn cứ"]
    K -->|Có| M["Người có thẩm quyền phê duyệt đáp ứng chuẩn"]
    M --> N["Lưu quyết định và thông báo phạm vi công nhận"]
```

Sơ đồ không có đường đi thẳng từ nhận tệp sang công nhận chuẩn. Khi bổ sung làm đổi số chứng chỉ, vòng quay lại phải tạo liên kết phiên bản mới; phản hồi đã nhận cho bản cũ không được chuyển sang bản mới. Nút “không được xác nhận” ghi đúng phạm vi kết luận của đơn vị cấp, không tự gán nhãn gian lận cho sinh viên.

## 8. Từ xác thực đến quyết định áp dụng chuẩn

### 8.1. Thứ tự kiểm tra

Sau khi xác thực, người đánh giá vẫn cần đối chiếu:

1. Sinh viên đang thuộc chương trình áp dụng và khóa nào?
2. Chuẩn nào được yêu cầu trong chương trình đó? Có quy định chuyển tiếp không?
3. Bộ chính sách và danh mục chứng chỉ nào điều chỉnh đợt xét?
4. Loại chứng chỉ, đơn vị cấp, mức đạt có được chấp nhận không?
5. Minh chứng có còn đáp ứng điều kiện thời gian tại mốc xét không?
6. Có ngoại lệ đã được người có thẩm quyền phê duyệt không?
7. Quyết định này chỉ xác nhận chuẩn hay đồng thời dẫn đến một thủ tục khác?

Bản ghi quyết định cần lưu **phiên bản chính sách và dữ kiện đã dùng tại lúc quyết định**, không chỉ tham chiếu đến danh mục hiện tại có thể bị sửa về sau.

### 8.2. Bảng quyết định minh họa theo CĐR-2027.1

| Tình huống | Kết quả xác thực | Kết luận cho O-ENG |
|---|---|---|
| Đúng người, E-LANG L3, đơn vị được chấp nhận, còn giá trị tại mốc xét | Đã xác thực | Có thể phê duyệt đáp ứng sau các bước bắt buộc |
| Đúng người, E-LANG L2 | Đã xác thực | Không đáp ứng mức yêu cầu |
| Đúng người, E-LANG L3 nhưng hết giá trị tại mốc xét | Đã xác thực | Không đáp ứng điều kiện thời gian |
| Chưa có phản hồi chính thức | Chưa đủ căn cứ | Chờ đủ căn cứ, không tự công nhận |
| Đơn vị xác nhận bản ghi nhưng dữ kiện người được cấp không khớp | Cần làm rõ chủ thể | Chưa công nhận; yêu cầu đối chiếu có kiểm soát |
| Chứng chỉ do đơn vị không thuộc danh mục của chính sách áp dụng | Có thể đã xác thực | Không đáp ứng điều kiện chấp nhận, trừ ngoại lệ được phê duyệt hợp lệ |
| Đơn vị xác nhận chứng chỉ đã bị thu hồi | Bị thu hồi | Không dùng để công nhận mới; rà soát quyết định cũ nếu có |

“Không đáp ứng” phải kèm lý do và căn cứ. Sinh viên cần biết phải bổ sung để xác minh, nộp minh chứng khác hay khiếu nại việc áp dụng chính sách; ba hướng này không thể thay thế nhau.

## 9. Sản phẩm mẫu: một chứng chỉ, hai mốc xét

### 9.1. Dữ kiện

Sinh viên **SV-K25-084**, thuộc chương trình **CNTT-2025.1**, nộp hồ sơ **HS-025** để xét O-ENG:

- Chính sách: CĐR-2027.1, mức yêu cầu E-LANG L3 trở lên.
- Chứng chỉ: E-LANG, số SV-01628, mức L3.
- Đơn vị cấp: Trung tâm khảo thí Sao Việt, một tổ chức giả định đang nằm trong danh mục của ví dụ.
- Ngày cấp: 10/04/2026; thời gian được sử dụng: đến hết ngày 09/04/2028.
- Ngày nộp hồ sơ: 05/06/2027.
- Ngày chốt đợt xét thứ nhất: 30/06/2027.
- Đơn vị cấp phản hồi qua kênh đã được phê duyệt ngày 12/06/2027: đúng số, đúng người, mức L3, chưa có thông tin thu hồi.
- Chương trình không có quy tắc tự quy đổi chứng chỉ này thành tín chỉ NN201.

### 9.2. Kết luận cho đợt thứ nhất

- Hồ sơ có đủ dữ kiện để xử lý.
- Bản chứng chỉ được xác thực theo phản hồi ngày 12/06/2027.
- Tại ngày chốt 30/06/2027, minh chứng còn giá trị sử dụng theo quy tắc minh họa.
- Sau phê duyệt, SV-K25-084 được ghi nhận đáp ứng O-ENG cho đợt đó.
- Không tự tạo điểm NN201, không tự xóa lần đăng ký NN201, không tự thay đổi điểm của bất kỳ lần thi nào.

### 9.3. Nếu xét một hồ sơ mới tại mốc 30/06/2028

Giả định chính sách vẫn yêu cầu chứng chỉ còn giá trị tại mốc xét và **không có điều khoản bảo lưu kết quả đạt chuẩn trước đó**:

- Minh chứng đã qua ngày 09/04/2028.
- Lịch sử xác thực năm 2027 vẫn có ý nghĩa lịch sử nhưng không làm kéo dài thời hạn sử dụng.
- Minh chứng không đáp ứng điều kiện thời gian của hồ sơ xét mới.

Nếu chính sách thực tế cho bảo lưu kết quả O-ENG đã được công nhận, hệ thống phải xử lý theo điều khoản bảo lưu đó. Không tự suy từ ví dụ rằng mọi trường đều bắt sinh viên nộp lại chứng chỉ, cũng không tự suy kết quả công nhận luôn tồn tại vĩnh viễn.

### 9.4. Sản phẩm đầu ra: hồ sơ quyết định có thể kiểm tra lại

Tiếp tục kịch bản HS-025: giả định bản nộp v1 rõ nét, đủ dữ kiện; người duyệt được phân quyền là NPD-01 phê duyệt ngày 30/06/2027. Các mã sau là mã minh họa trong hồ sơ, không phải đường dẫn hay tài liệu thực tế.

| Thành phần | Nội dung đã hoàn tất cho đợt 30/06/2027 |
|---|---|
| Phạm vi hồ sơ | HS-025; SV-K25-084; Minh Hòa; K2025; CNTT-2025.1; chuẩn O-ENG |
| Tiếp nhận | Nhận ngày 05/06/2027; đủ để xử lý; MC-025-v1 là bản được xét, số SV-01628, ngày cấp 10/04/2026, mức L3 |
| Căn cứ kênh | DM-MH-2027.1, danh mục giả định thuộc CĐR-2027.1, ghi Trung tâm khảo thí Sao Việt và kênh được phê duyệt; lưu tham chiếu bản danh mục đã dùng |
| Yêu cầu xác thực | XT-048 gắn MC-025-v1; gửi ngày 06/06/2027 qua kênh trong danh mục; chỉ gửi số, ngày cấp, mức khai và dữ kiện định danh cần đối chiếu |
| Phản hồi và đối chiếu | PH-048 ngày 12/06/2027; nguồn đã kiểm tra; đúng người, đúng số, L3, chưa có thông tin thu hồi; lưu phản hồi gốc có kiểm soát và kết quả đối chiếu |
| Đánh giá áp dụng | R01–R07 của CĐR-2027.1; đúng chương trình/khóa; danh mục chấp nhận; L3 đạt ngưỡng; còn giá trị đến hết 09/04/2028 nên đáp ứng mốc 30/06/2027 |
| Quyết định | QD-OENG-025; NPD-01 duyệt ngày 30/06/2027: đáp ứng O-ENG cho đợt xét này, dựa trên MC-025-v1 và PH-048 |
| Trạng thái sau quyết định | Tiếp nhận: đủ để xử lý; xác thực: đã xác thực; áp dụng O-ENG: đáp ứng. Không suy thành đã tốt nghiệp |
| Tác động học vụ | Không công nhận NN201, không tạo điểm hay sửa lần thi; lần đăng ký học lại nếu có vẫn xử lý theo quy trình riêng |
| Thông báo | “Hồ sơ HS-025 được công nhận đáp ứng O-ENG, chương trình CNTT-2025.1, khóa K2025, đợt 30/06/2027 theo CĐR-2027.1; không bao gồm công nhận tín chỉ NN201.” |
| Lưu vết | Giữ bản nộp, dữ kiện gửi, phản hồi, người đối chiếu, NPD-01, thời điểm duyệt và phiên bản chính sách; quyền xem tệp khác quyền xem trạng thái |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách ba trục trạng thái:** Nếu hồ sơ xét mới năm 2028 hết giá trị sử dụng, chỉ kết luận áp dụng cho hồ sơ mới thay đổi; không sửa lịch sử xác thực năm 2027 thành “không có thật”.
2. **Chốt phiên bản dữ kiện và chính sách:** MC-025-v1, PH-048 và danh mục DM-MH-2027.1 đủ để giải thích quyết định dù sau này sinh viên cấp lại chứng chỉ hoặc trường cập nhật danh mục. Một liên kết đến danh mục hiện tại không thay thế bản phiên bản đã dùng.
3. **Giới hạn phạm vi quyết định:** QD-OENG-025 chỉ giải quyết O-ENG, tránh để hệ thống đăng ký coi như đã hoàn thành NN201, sửa lần đăng ký hoặc giành suất lớp CN301 mà không có căn cứ.

**Nhánh biên có đầu ra cụ thể:** Với hồ sơ xét mới ngày 30/06/2028 và giả định không bảo lưu ở mục 9.3, tạo kết luận riêng “Không đáp ứng điều kiện thời gian, R02”, tham chiếu xác thực lịch sử nếu được chính sách cho tái sử dụng và thực hiện kiểm tra cập nhật cần thiết. Giữ QD-OENG-025 cho đợt 2027; thông báo sinh viên cần minh chứng phù hợp đợt mới, không âm thầm hủy quyết định cũ. Nếu thay bằng phản hồi thu hồi, chuyển sang quy trình xem xét lại tại mục 10.5, không áp dụng nhánh hết hạn này.

## 10. Ngoại lệ và quy tắc xử lý

### 10.1. Tên khác do thay đổi thông tin cá nhân

Khác dấu, thứ tự họ tên hoặc đổi tên hợp lệ không được xử lý bằng một quy tắc “gần giống là đủ”. Cần xác định mức khác biệt, dữ kiện hỗ trợ, người có thẩm quyền xác nhận quan hệ giữa hai tên và kết luận đối chiếu.

Không sửa tên gốc trên chứng chỉ trong hệ thống để làm cho nó khớp. Giữ dữ kiện phát hành và dữ kiện sinh viên riêng, liên kết bằng kết quả đối chiếu có căn cứ.

### 10.2. Cổng tra cứu không có dữ liệu hoặc đang lỗi

Phân loại ít nhất:

- Không truy cập được.
- Truy cập được nhưng không tìm thấy.
- Tìm thấy nhưng thiếu dữ kiện.
- Có phản hồi chính thức không phát hành.
- Có phản hồi chính thức bản ghi bị thu hồi.

Mỗi loại có hướng xử lý khác nhau. Có thể chuyển sang đầu mối chính thức khác đã được kiểm tra; không yêu cầu sinh viên tự tìm bất kỳ người nào ký xác nhận thay.

### 10.3. Đơn vị tổ chức thi khác đơn vị phát hành

Một trung tâm tổ chức buổi thi có thể không có thẩm quyền xác nhận toàn bộ chứng chỉ. Danh mục phải chỉ ra đơn vị nào nắm bản ghi gốc và ai được ủy quyền trả lời việc gì.

Nếu trung tâm chỉ xác nhận sinh viên có dự thi, chưa đủ để khẳng định đã đạt mức L3. Phải lấy đúng nội dung xác nhận cần thiết cho chuẩn.

### 10.4. Cấp lại hoặc điều chỉnh sau phúc khảo

Sinh viên có thể được điều chỉnh kết quả do phúc khảo từ đơn vị khảo thí. Không coi email “đã nộp đơn phúc khảo” là kết quả điều chỉnh.

Cần lưu liên kết bản cũ/bản cấp lại, xác minh mức kết quả mới và ngày hiệu lực. Quyết định dùng bản mới cho đợt đã chốt hay đợt tiếp theo phụ thuộc chính sách cơ sở đào tạo, bao gồm quy tắc hồi tố và thẩm quyền mở lại hồ sơ.

Đối với phúc khảo lần thi nội bộ, kết quả phải đi từ quy trình khảo thí đúng lần thi; bộ phận tiếp nhận chuẩn đầu ra không tự sửa điểm lần thi để khớp ảnh chụp sinh viên nộp.

### 10.5. Chứng chỉ bị thu hồi sau khi công nhận

Sự kiện thu hồi cần dẫn đến:

1. Xác thực thông tin thu hồi và phạm vi bị ảnh hưởng.
2. Nhận diện các hồ sơ/quyết định đã sử dụng minh chứng.
3. Ghi nhận trường hợp cần xem xét lại và giao đúng người có thẩm quyền.
4. Xác định có cần tạm dừng bước học vụ tiếp theo theo chính sách hay không.
5. Thông báo, tiếp nhận giải trình và ra quyết định mới theo quy trình.
6. Lưu lịch sử quyết định trước và sau, lý do, người duyệt, thời điểm hiệu lực.

Không tự động hủy quyết định tốt nghiệp chỉ vì một công việc xác thực chuyển trạng thái. Đó là quyết định có hệ quả lớn, phải theo thẩm quyền và quy trình của cơ sở đào tạo.

### 10.6. Nộp trùng, xác thực trùng và phản hồi đến muộn

- Gửi lại cùng yêu cầu không được tạo hai lần công nhận.
- Có thể tái sử dụng bằng chứng xác thực còn phù hợp nếu chính sách cho phép; vẫn phải đánh giá lại chương trình, chuẩn, mốc xét và tình trạng.
- Phản hồi phải gắn với đúng mã yêu cầu, đúng phiên bản minh chứng.
- Nếu hồ sơ đã rút hoặc chuyển sang đợt khác, phản hồi muộn được lưu vào lịch sử nhưng không tự kích hoạt quyết định cũ.
- Phản hồi trái ngược nhau phải mở xử lý mâu thuẫn, không mặc định phản hồi mới nhất luôn đúng.

## 11. Tác động đến đăng ký, lịch học và công nhận tín chỉ

Phần này xác định ranh giới liên thông, không mở rộng thẩm quyền của quy trình xác thực.

### 11.1. Điều kiện tiên quyết

Giả sử học phần CN301 yêu cầu đã hoàn thành NN201. Việc đạt O-ENG bằng chứng chỉ không đủ để vượt điều kiện này nếu CNTT-2025.1 không có quy tắc công nhận NN201 tương ứng.

Nếu trường có quy trình công nhận tín chỉ riêng, phải có quyết định công nhận, phạm vi học phần và hiệu lực trước khi hệ thống dùng nó để đánh giá điều kiện tiên quyết. Quyết định áp dụng cho chương trình khác không được lấy nhầm cho sinh viên đang xét.

### 11.2. Trùng lịch, tranh suất cuối và danh sách chờ

Được công nhận chuẩn không có nghĩa tự có chỗ trong lớp học phần khác. Khi sinh viên đủ điều kiện nhờ một quyết định công nhận hợp lệ:

- Vẫn phải kiểm tra trùng lịch trên các lớp học phần và kỳ học liên quan.
- Vẫn phải phân bổ suất cuối theo quy tắc đăng ký, không ưu tiên ngầm người vừa hoàn tất xác thực.
- Nếu lớp đầy, xử lý danh sách chờ theo thứ tự và tiêu chí đã công bố.
- Nếu hủy lớp học phần không còn cần học, chỉ giải phóng suất sau khi thao tác hủy được chấp nhận, không ngay khi tệp minh chứng được tải lên.

Hai sinh viên đồng thời hoàn tất điều kiện không được cùng nhận một suất cuối. Đây là trách nhiệm của nghiệp vụ đăng ký và phân bổ chỗ, không phải của nhãn “đã xác thực”.

### 11.3. Học lại và kết quả cũ

Sinh viên đã đăng ký học lại NN201 rồi mới nộp chứng chỉ vẫn có hai vấn đề riêng: hồ sơ chuẩn đầu ra và lần đăng ký học lại đang tồn tại.

Cần kiểm tra quy định hủy đăng ký, học phí, bảo lưu kết quả và công nhận tín chỉ trước khi thay đổi. Không xóa lịch sử học lại hay điểm cũ để trình bày hồ sơ “sạch” hơn. Mỗi tác động phải liên kết đến quyết định đủ thẩm quyền.

## 12. Quyền truy cập và thông tin cho sinh viên

Hồ sơ chuẩn đầu ra có dữ liệu định danh và kết quả học tập. Cần quy định theo cơ sở đào tạo và chính sách dữ liệu áp dụng:

- Ai được xem toàn bộ tệp, ai chỉ thấy trạng thái.
- Ai được xuất hồ sơ, gửi yêu cầu ra ngoài, thay đổi kết luận.
- Thông tin nào được gửi cho từng đầu mối xác thực.
- Thời gian lưu tệp, phản hồi, lịch sử; cách xử lý hết thời hạn lưu theo chính sách.
- Kênh để sinh viên giải trình, yêu cầu sửa thông tin hoặc khiếu nại.
- Việc ghi nhật ký xem, tải và sửa dữ liệu theo mức nhạy cảm cần kiểm soát.

Thông báo cho sinh viên nên chỉ rõ việc cần làm:

| Trạng thái thực | Thông báo hữu ích |
|---|---|
| Ảnh thiếu trang có số chứng chỉ | Cần bổ sung trang có số chứng chỉ trước mốc được thông báo |
| Đã gửi xác thực, chưa có phản hồi | Hồ sơ đang chờ đơn vị cấp; chưa có kết luận đáp ứng chuẩn |
| Khác ngày sinh với phản hồi | Cần đối chiếu dữ kiện ngày sinh theo hướng dẫn riêng, không gửi hồ sơ cá nhân lên nhóm công khai |
| Chứng chỉ đúng nhưng không thuộc danh mục áp dụng | Đã xác thực bản ghi; chưa đáp ứng điều kiện chấp nhận theo chính sách được nêu |
| Đã công nhận O-ENG | Nêu chuẩn, chương trình/khóa, đợt xét và phạm vi công nhận; không gây hiểu nhầm đã được tốt nghiệp |

## 13. Tiêu chí kiểm chứng nghiệp vụ

Các tiêu chí dưới đây được kiểm tra với CĐR-2027.1 và dữ kiện minh họa, không phải quy tắc chung cho mọi trường.

| Mã | Tình huống | Kết quả cần kiểm chứng |
|---|---|---|
| AC01 | Sinh viên tải chứng chỉ rõ nét, đủ trường | Chỉ chuyển tiếp nhận; chưa tự đánh dấu xác thực hoặc đạt chuẩn |
| AC02 | Cùng số chứng chỉ nhưng khác đơn vị cấp | Không kết luận trùng duy nhất chỉ dựa vào số |
| AC03 | Bản nộp có QR tới nguồn chưa được trường xác nhận | Không dùng kết quả quét để tự công nhận |
| AC04 | Đơn vị cấp xác nhận đúng người, L3, còn giá trị | Có thể chuyển xác thực thành công; quyết định chuẩn vẫn qua bước đánh giá/phê duyệt |
| AC05 | Chứng chỉ đã xác thực nhưng hết giá trị trước mốc xét | Giữ kết quả xác thực, từ chối áp dụng với lý do thời gian |
| AC06 | Phản hồi thiếu dữ kiện chủ thể | Chuyển cần làm rõ, không tự gộp người chỉ vì trùng tên |
| AC07 | Đơn vị cấp không phản hồi đúng thời gian mục tiêu | Ghi quá hạn và xử lý theo tuyến; không tự kết luận giả |
| AC08 | Sinh viên thay số chứng chỉ khi bổ sung | Phản hồi của số cũ không làm bản mới được xác thực |
| AC09 | Phản hồi được nhận hai lần | Không tạo hai quyết định hay nhân đôi số chuẩn đã đạt |
| AC10 | K2024 nộp loại chứng chỉ được K2025 chấp nhận | Đánh giá theo chương trình và chính sách thực sự áp dụng cho K2024 |
| AC11 | E-LANG đủ cho O-ENG nhưng chưa có quyết định NN201 | Không tự tạo tín chỉ, không tự vượt điều kiện tiên quyết |
| AC12 | Kết quả phúc khảo làm thay đổi mức chứng chỉ | Xác minh bản điều chỉnh, giữ bản cũ và áp dụng quy tắc mở lại hồ sơ nếu có |
| AC13 | Có xác nhận thu hồi sau công nhận | Tạo trường hợp xem xét lại; không xóa lịch sử hoặc tự hủy tốt nghiệp |
| AC14 | Sinh viên đủ điều kiện đăng ký sau công nhận riêng, lớp còn một chỗ | Hệ thống đăng ký xử lý sức chứa, trùng lịch và danh sách chờ; không bỏ qua vì vừa được xác thực |

Bổ sung kiểm chứng quyền hạn: người tiếp nhận không thể tự phê duyệt ngoại lệ; người không có quyền xem tệp vẫn không thấy dữ kiện cá nhân qua thông báo hoặc bản xuất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi trạng thái thành đạt chuẩn ngay khi tải tệp thành công | Gộp tệp, hồ sơ và quyết định; sinh viên được tính đủ điều kiện dù chưa xác thực | Tải lên → chỉ ghi nhận phiên bản; đủ hồ sơ → xác thực; chỉ người có thẩm quyền mới duyệt kết luận áp dụng |
| Coi ảnh đẹp, con dấu, QR mở được hoặc dấu vân tay tệp là đủ | Các dấu hiệu hình thức không xác định được nguồn phát hành; có thể gửi dữ liệu đến trang giả mạo | Kiểm tra kênh từ danh mục được trường phê duyệt, đối chiếu bản ghi và lưu căn cứ; dấu vân tay chỉ dùng nhận diện thay đổi tệp |
| Gộp quá hạn, không tìm thấy và xác nhận không phát hành | Chuyển một hạn chế tra cứu thành cáo buộc không có căn cứ | Ghi ba lý do riêng; quá hạn → chuyển tuyến; không tìm thấy → làm rõ mã/kho dữ liệu; phản hồi không phát hành → lưu phạm vi xác nhận và xử lý theo chính sách |
| Chỉ khớp số chứng chỉ, không khớp chủ thể | Chứng chỉ có thật có thể thuộc người khác; số cũng có thể trùng giữa đơn vị cấp | Đối chiếu số cùng loại, đơn vị cấp và dữ kiện định danh tối thiểu; khác biệt trọng yếu → cần làm rõ, không tự hợp nhất người |
| Dùng danh mục mới nhất thay cho phiên bản đã áp dụng | Mất căn cứ quyết định lịch sử, áp nhầm chương trình K2025 cho K2024 | Lưu chương trình/khóa, phiên bản chính sách và bản danh mục đã dùng tại mốc xét; cập nhật mới không ghi đè quyết định cũ |
| Gộp hết giá trị sử dụng tại mốc xét với bị thu hồi | Nhầm điều kiện chấp nhận của trường với tình trạng do đơn vị cấp xác nhận | Hết hạn → không đáp ứng điều kiện thời gian cho đợt; thu hồi → xác minh sự kiện và mở xem xét lại các quyết định liên quan |
| Tự đổi chứng chỉ thành điểm, tín chỉ hoặc ưu tiên suất học | Đạt O-ENG bị dùng sai làm bằng chứng hoàn thành NN201, bỏ qua tiên quyết và sức chứa | Chỉ dùng quyết định công nhận NN201 riêng có hiệu lực nếu chính sách cho phép; đăng ký lớp vẫn kiểm tra kỳ học, lịch, suất cuối và danh sách chờ |
| Ghi đè bản cũ khi cấp lại, phúc khảo hoặc bổ sung số mới | Phản hồi số cũ bị áp vào bản mới; không giải thích được quyết định trước đó | Tạo phiên bản liên kết, chốt dữ kiện của từng yêu cầu xác thực, xác minh bản điều chỉnh và quy tắc hồi tố trước khi ra quyết định mới |
| Gửi toàn bộ bảng điểm, công nợ hoặc giấy tờ cá nhân cho đầu mối xác thực | Mở rộng chia sẻ vượt mục đích, tăng rủi ro lộ thông tin | Chọn trường dữ liệu tối thiểu, kiểm tra quyền và kênh được chấp thuận; không công khai tệp qua thông báo hoặc bản xuất trạng thái |
| Đổi một trạng thái minh chứng rồi tự hủy công nhận hoặc tốt nghiệp | Bỏ qua thẩm quyền, giải trình và phạm vi tác động của quyết định học vụ | Tạo trường hợp xem xét lại, liên kết quyết định bị ảnh hưởng; người có thẩm quyền ra quyết định mới và giữ lịch sử trước/sau |

## Bài thực hành

### Bài 1. Phân loại ba hồ sơ độc lập

Sử dụng cơ sở đào tạo Minh Hòa, chương trình CNTT-2025.1, khóa K2025 và chính sách CĐR-2027.1 nêu trong bài. Ngày chốt xét là 30/06/2027. Mọi chứng chỉ bên dưới đều thuộc đơn vị được chấp nhận, trừ khi dữ kiện nói khác.

Xử lý **ba hồ sơ độc lập**, không cộng gộp minh chứng giữa các sinh viên:

| Hồ sơ | Dữ kiện |
|---|---|
| A | E-LANG L3, có giá trị sử dụng đến hết 09/04/2028; đơn vị cấp xác nhận đúng người, đúng dữ kiện và chưa thu hồi qua kênh đã được phê duyệt |
| B | E-LANG L3, có giá trị sử dụng đến hết 09/04/2028; ảnh rõ, QR mở được một trang tra cứu nhưng trường chưa xác nhận nguồn của trang; chưa có phản hồi qua kênh được phê duyệt |
| C | E-LANG L3, có giá trị sử dụng đến hết 09/04/2027; đơn vị cấp xác nhận bản ghi đúng và chưa thu hồi; sinh viên đang có lần đăng ký học lại NN201 |

Yêu cầu:

1. Xác định trạng thái tiếp nhận, xác thực và áp dụng chuẩn của từng hồ sơ.
2. Nêu căn cứ còn thiếu hoặc điều kiện không thỏa mãn.
3. Chọn tác động được phép đối với NN201 và điều kiện tiên quyết CN301.
4. Liệt kê dữ kiện cần lưu để giải thích kết luận sau này.
5. Với B, đề xuất bước xử lý tiếp theo mà không đánh giá minh chứng là thật hoặc giả khi chưa đủ căn cứ.

### Bài 2. Thay đổi dữ kiện trong lúc đang xác thực

Hồ sơ HS-052 của SV-K25-052, Minh Hòa, CNTT-2025.1, K2025, xét O-ENG theo CĐR-2027.1 ngày 30/06/2027. MC-052-v1 khai số EL-410, L3, được gửi trong yêu cầu XT-052. Ngày 15/06, sinh viên nộp MC-052-v2 sửa số thành EL-419; các dữ kiện khác không đổi. Ngày 16/06, phản hồi chính thức PH-052 xác nhận số EL-410 đúng người, L3, chưa thu hồi, còn giá trị đến hết 31/12/2028; cùng phản hồi được nhận lại ngày 17/06. Chưa có phản hồi cho EL-419. Giả định v2 là bản sinh viên đề nghị dùng để xét.

Yêu cầu: lập bảng xử lý v1/v2 và hai lần nhận PH-052; nêu trạng thái hồ sơ, xác thực, áp dụng chuẩn; xác định bước tiếp theo và dữ kiện cần liên kết để không công nhận nhầm hoặc công nhận trùng.

### Bài 3. Bản điều chỉnh sau phúc khảo đến sau ngày chốt

Hồ sơ HS-063 của Minh Hòa, K2025, CNTT-2025.1 có bản chứng chỉ E-LANG L2 đã xác thực, còn giá trị đến hết 31/12/2028. Hồ sơ bị kết luận không đáp ứng mức O-ENG ngày 30/06/2027. Ngày 05/07, đơn vị cấp gửi qua kênh được phê duyệt bản cấp lại v2 đạt L3, hiệu lực 04/07/2027 do phúc khảo và nêu rõ thay thế v1; thông tin chủ thể khớp. Trong tình huống độc lập này, phụ lục CĐR-2027.1-MH-A quy định không hồi tố vào đợt đã chốt; sinh viên được nộp hồ sơ xét mới ngày 31/07/2027 và bản mới được dùng nếu đủ điều kiện tại mốc này.

Yêu cầu: viết kết luận cho đợt 30/06 và hướng xử lý đợt 31/07, chỉ ra liên kết phiên bản phải giữ; giải thích có được sửa điểm một lần thi nội bộ hoặc xóa lần đăng ký học lại NN201 từ bản cấp lại hay không. Không giả định bản cấp lại tự tạo hồ sơ xét mới.

### Bài 4. Ranh giới từ công nhận chuẩn sang đăng ký lớp

Hai sinh viên P và Q của Minh Hòa, K2025, CNTT-2025.1 đã được phê duyệt đáp ứng O-ENG theo CĐR-2027.1. Cả hai còn có quyết định riêng công nhận NN201 hợp lệ và có hiệu lực trước lúc đăng ký. Học phần CN301 yêu cầu hoàn thành NN201. Lớp học phần CN301-01 thuộc kỳ HK1-2027 còn đúng một chỗ, lịch thứ Ba 08:00–10:00. P đang có lần đăng ký lớp khác cùng khung giờ; Q không trùng lịch. Hai yêu cầu đến cùng lúc.

Quy tắc minh họa DK-MH-2027.2 của Minh Hòa yêu cầu kiểm tra tiên quyết, trùng lịch rồi mới phân bổ chỗ bằng một lần xác nhận không vượt sức chứa; yêu cầu trùng lịch bị từ chối, không vào danh sách chờ. Chỉ yêu cầu đủ điều kiện nhưng hết chỗ mới vào danh sách chờ theo thứ tự trường công bố. P còn một lần đăng ký học lại NN201 chưa được chấp nhận hủy, có lịch sử điểm của lần đăng ký cũ; chưa có quyết định điều chỉnh học phí.

Yêu cầu: xác định kết quả P/Q, trạng thái chỗ cuối, trường hợp nào mới được vào danh sách chờ; nêu các dữ kiện đăng ký, điểm và học phí không được tự sửa từ kết quả xác thực chứng chỉ. Tách kết quả này khỏi kết luận O-ENG để không cho bộ phận xác thực quyền phân chỗ.

## Câu hỏi tự kiểm tra

1. Vì sao cùng một minh chứng có thể “đã xác thực” nhưng “không đáp ứng” O-ENG?
2. Kênh chính thức xác nhận số chứng chỉ tồn tại có đủ để kết luận đúng sinh viên không? Cần đối chiếu thêm điều gì?
3. Vì sao phải lưu riêng ngày nộp lần đầu, ngày đủ hồ sơ và ngày chốt xét?
4. Nếu danh mục đơn vị cấp thay đổi sau khi phê duyệt, vì sao không thể chỉ đọc danh mục hiện tại để giải thích quyết định cũ?
5. Khi đơn vị cấp không phản hồi trong hạn mục tiêu, vì sao không được tự công nhận hoặc tự kết luận minh chứng giả?
6. Xác thực chứng chỉ ngoài trường khác phúc khảo một lần thi nội bộ ở chủ thể có thẩm quyền và phạm vi sửa dữ liệu như thế nào?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.**

| Hồ sơ | Hướng xử lý |
|---|---|
| A | Đủ để xử lý, có căn cứ xác thực; đủ điều kiện nội dung/thời gian cho O-ENG, chờ hoặc hoàn tất phê duyệt đúng thẩm quyền. Không tự công nhận tín chỉ NN201 |
| B | Có thể đủ để bắt đầu xử lý nhưng chưa đủ căn cứ xác thực; cần kiểm tra kênh chính thức và gửi/tra cứu theo quy trình được chấp nhận. Chưa công nhận O-ENG |
| C | Đã xác thực bản ghi nhưng không đáp ứng thời hạn tại mốc 30/06/2027. Không tự hủy lần đăng ký học lại NN201 hoặc xóa điểm cũ |

Với cả ba hồ sơ, chưa có quyết định công nhận NN201 thì không lấy chứng chỉ làm bằng chứng hoàn thành NN201 để tự cho qua điều kiện tiên quyết của CN301.

Dữ kiện giải thích quyết định phải gồm chương trình áp dụng, phiên bản chính sách/danh mục, mốc xét, bản minh chứng, phản hồi và nguồn xác thực, kết quả đối chiếu, căn cứ kết luận, người quyết định và thời điểm.

**Bài 2.**

| Đối tượng | Kết quả cần lưu và xử lý |
|---|---|
| MC-052-v1 / XT-052 | PH-052 chỉ xác nhận số EL-410 của v1; giữ kết quả và lịch sử yêu cầu cũ, không chuyển nó sang v2 |
| MC-052-v2 | Đã tiếp nhận bản thay thế nhưng số EL-419 chưa được xác thực; tạo yêu cầu mới hoặc điều chỉnh có phiên bản theo quy trình, chốt rõ dữ kiện gửi mới |
| Hai lần nhận PH-052 | Liên kết cùng phản hồi/cùng yêu cầu, ghi sự kiện nhận lại; không tạo hai kết luận áp dụng hay hai lần đạt chuẩn |
| Hồ sơ xét | Bản v2 đủ dữ kiện có thể được tiếp nhận để xử lý, xác thực v2 đang chờ, áp dụng O-ENG chờ đủ căn cứ; chưa được duyệt đáp ứng |

Cần lưu quan hệ v1→v2, thời điểm đổi số, bản đang xét, mã yêu cầu/phản hồi và người đối chiếu. Lý do chưa công nhận là phản hồi không khớp số của bản đang xét, không phải suy đoán EL-419 giả. Nếu không làm rõ kịp hạn, xử lý hạn hồ sơ theo chính sách; không lấy phản hồi v1 lấp chỗ trống.

**Bài 3.** Giữ kết luận đợt 30/06 là không đáp ứng mức L3 vì khi đó bản được xét là L2; không hồi tố theo phụ lục đã cho và bản mới chỉ hiệu lực 04/07. Lưu v2 thay thế v1, nguồn phản hồi, căn cứ phúc khảo, ngày hiệu lực và liên kết quyết định cũ. Hướng dẫn nộp hồ sơ xét mới 31/07; kiểm tra nguồn, chủ thể, danh mục, thời hạn và mức L3 theo chính sách trước khi người có thẩm quyền phê duyệt hồ sơ mới, không tự coi là đã nộp hoặc đã công nhận. Bản cấp lại ngoài trường không cho bộ phận tiếp nhận quyền sửa điểm lần thi nội bộ, xóa lần đăng ký học lại hoặc công nhận NN201 vì phạm vi O-ENG khác phạm vi các quyết định đó.

**Bài 4.** Cả hai thỏa tiên quyết nhờ quyết định NN201 riêng, không phải chỉ nhờ O-ENG. P bị từ chối do trùng lịch và không vào danh sách chờ theo DK-MH-2027.2; Q không trùng lịch nên được xác nhận một chỗ cuối. Sức chứa không bị vượt và không có hai lần đăng ký thành công cho một chỗ. Nếu có yêu cầu khác đủ điều kiện đến khi đã hết chỗ, yêu cầu đó mới đủ điều kiện vào danh sách chờ theo quy tắc công bố. Không tự hủy lần đăng ký học lại NN201 của P, giải phóng chỗ lớp đó, xóa điểm lần đăng ký cũ/lần thi, hoặc điều chỉnh học phí khi chưa có quyết định đúng phạm vi. Kết luận xác thực và O-ENG của P vẫn được giữ; việc bị từ chối đăng ký CN301-01 không phủ nhận chứng chỉ.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Xác thực trả lời về nguồn, nội dung, chủ thể và tình trạng; áp dụng chuẩn còn phụ thuộc mức yêu cầu, danh mục, chương trình và mốc xét. Chứng chỉ L2 có thật hoặc L3 đã hết thời hạn sử dụng tại mốc xét đều có thể không đáp ứng.
2. Chưa đủ. Cần đối chiếu loại chứng chỉ, đơn vị cấp và dữ kiện định danh tối thiểu với hồ sơ sinh viên; số đúng nhưng chủ thể khác không tạo quyền công nhận cho người nộp.
3. Ba mốc có mục đích khác nhau: chứng minh đã nộp khi nào, đủ điều kiện xử lý khi nào và kiểm tra điều kiện học vụ tại ngày nào. Gộp chúng có thể làm hồ sơ bổ sung sau hạn bị xét nhầm hoặc tính thời hạn chứng chỉ sai mốc.
4. Danh mục hiện tại có thể thay đơn vị được chấp nhận hoặc kênh xác thực. Cần phiên bản đã dùng, hiệu lực và quy định chuyển tiếp để kiểm tra quyết định tại thời điểm đó; thay đổi mới chỉ dẫn đến xem xét lại nếu có căn cứ chính sách tương ứng.
5. Chậm phản hồi không chứng minh bản ghi tồn tại hay không tồn tại. Cần ghi quá hạn, nhắc/chuyển tuyến và áp dụng hạn đợt xét; nếu có cơ chế xét có điều kiện phải có quyết định riêng, không đổi trạng thái thành đã xác thực.
6. Với chứng chỉ ngoài trường, đơn vị cấp xác nhận bản ghi hoặc bản điều chỉnh, còn trường quyết định chấp nhận cho chuẩn. Phúc khảo lần thi nội bộ do quy trình khảo thí có thẩm quyền xử lý đúng lần thi; người tiếp nhận chuẩn không được lấy bản chụp để sửa điểm thay họ.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ chỉ rõ cơ sở đào tạo, sinh viên, chương trình áp dụng, khóa, chuẩn và đợt xét, không dùng mặc định của khóa khác.
- [ ] Lưu phiên bản chính sách/danh mục và mốc xét dùng để kiểm tra mức đạt, loại chứng chỉ, đơn vị cấp, thời hạn và chuyển tiếp.
- [ ] Phân biệt hồ sơ, minh chứng, phiên bản minh chứng, yêu cầu xác thực và quyết định áp dụng; bản bổ sung không ghi đè bản trước.
- [ ] Kênh và thẩm quyền của đơn vị cấp đã được kiểm tra; QR hoặc email do sinh viên khai không tự trở thành nguồn tin cậy.
- [ ] Đã đối chiếu nguồn phản hồi, số/loại chứng chỉ, nội dung, chủ thể và tình trạng, ghi rõ mọi khác biệt chưa xử lý.
- [ ] Trạng thái tiếp nhận, xác thực và áp dụng chuẩn độc lập; quá hạn, không tìm thấy, không phát hành và thu hồi có lý do riêng.
- [ ] Phản hồi liên kết đúng yêu cầu và phiên bản dữ kiện; nhận lại phản hồi không tạo công nhận trùng, phản hồi muộn không kích hoạt hồ sơ đã rút.
- [ ] Quyết định có căn cứ, phạm vi, người duyệt và thời điểm; bản điều chỉnh do phúc khảo/thu hồi đi qua đúng quy tắc hồi tố hoặc xem xét lại.
- [ ] Không tự tạo tín chỉ, điểm, sửa lần thi hay xóa lần đăng ký học lại; tác động NN201 phải có quyết định riêng theo chương trình.
- [ ] Luồng đăng ký vẫn kiểm tra kỳ học, lớp học phần, tiên quyết, trùng lịch, một chỗ cuối và danh sách chờ, không dùng nhãn xác thực để bỏ qua kiểm soát.
- [ ] Yêu cầu gửi đơn vị cấp chỉ gồm dữ liệu tối thiểu qua kênh được phép; quyền xem tệp, xuất dữ liệu và duyệt quyết định được tách rõ.
- [ ] Thông báo nêu việc cần làm và phạm vi kết luận; có thể truy lại phiên bản minh chứng, phản hồi, chính sách và lịch sử quyết định mà không lộ dữ liệu qua kênh công khai.

## 16. Kết luận

Tiếp nhận minh chứng là xác định đúng hồ sơ và dữ kiện. Xác thực với đơn vị cấp là thiết lập căn cứ về bản ghi, chủ thể và tình trạng. Công nhận chuẩn đầu ra là quyết định học vụ theo chương trình, khóa, mốc xét và phiên bản chính sách cụ thể.

Một quy trình tốt bảo toàn ba lớp này, giữ lịch sử có thể giải thích và chỉ chuyển tác động sang tín chỉ, đăng ký, khảo thí hoặc tốt nghiệp khi có quyết định đúng phạm vi và thẩm quyền.

## Tài liệu tham khảo

Các nguồn chuẩn dưới đây hỗ trợ thiết kế dữ liệu và cơ chế xác minh, không thay thế quy chế học vụ của cơ sở đào tạo. Với hồ sơ thật, luôn lấy quy chế, danh mục và thỏa thuận xác thực đã được ban hành cho đúng chương trình/khóa; CĐR-2027.1 và các mã trong bài chỉ là giả định.

1. **W3C — Verifiable Credentials Data Model v2.0**, tại [W3C](https://www.w3.org/). Tra cứu mô hình minh chứng số, chủ thể cấp và chủ thể được chứng nhận; dùng để phân biệt việc kiểm tra minh chứng với quyết định chấp nhận của đơn vị sử dụng.
2. **1EdTech — Open Badges 3.0**, tại [1EdTech](https://www.1edtech.org/). Tra cứu thông tin đơn vị cấp, người nhận, thành tích và bằng chứng trong chứng nhận số; đối chiếu các trường dữ kiện cần giữ khi tiếp nhận thay vì chỉ giữ ảnh tệp.
3. **European Commission, Europass — European Digital Credentials for Learning**, tại [Europass](https://europass.europa.eu/). Tra cứu phát hành, chia sẻ và kiểm tra chứng nhận học tập điện tử; tham khảo cách trình bày kết quả kiểm tra và nguồn cấp mà không suy thành tự động công nhận tín chỉ.
