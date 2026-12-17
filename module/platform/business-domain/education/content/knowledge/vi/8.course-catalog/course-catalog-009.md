# Học phần thay thế khi học phần cũ ngừng mở

> **Trọng tâm bài học:** Phân tích con đường hoàn thành nghĩa vụ còn thiếu khi học phần cũ ngừng mở, từ quyết định thay thế đến đăng ký thực tế và ghi nhận kết quả. **Nguyên tắc cốt lõi:** Chỉ dùng kết quả nguồn hợp lệ trong đúng phạm vi chương trình của khóa và phiên bản chính sách được phê duyệt; không đổi lịch sử học tập hoặc cộng trùng tín chỉ để làm khớp chương trình.

## Mục tiêu học tập

- Phân biệt quan hệ thay thế học phần với đổi tên, tương đương, mở lớp vét và công nhận tín chỉ.
- Xác định phạm vi, chiều quan hệ, phiên bản và điều khoản chuyển tiếp của một quyết định thay thế.
- Kiểm chứng quyền đăng ký theo chương trình áp dụng, tiên quyết, lịch học, suất và trạng thái danh sách chờ.
- Thiết kế hồ sơ đáp ứng nghĩa vụ truy được lần đăng ký, kết quả, quyết định và chính sách nguồn mà không tạo lịch sử giả.
- Xử lý tác động của học lại, phúc khảo, công nhận tín chỉ và chênh lệch khối lượng đối với tín chỉ, điểm, học phí.

## 1. Vấn đề nghiệp vụ: không còn lớp để học nhưng nghĩa vụ vẫn còn

Một học phần có thể ngừng mở do đổi chương trình, thay nội dung chuyên môn, tổ chức lại bộ môn hoặc không còn đủ nhu cầu. Điều đó không tự động xóa nghĩa vụ của sinh viên đang theo chương trình cũ.

Nếu chương trình áp dụng cho khóa K23 vẫn yêu cầu học phần `CSDL210`, sinh viên chưa đạt học phần này phải có một con đường hoàn thành được cơ sở đào tạo phê duyệt. Con đường đó có thể là mở lớp vét, học một học phần thay thế, học một tổ hợp học phần hoặc được xử lý theo một quyết định cá biệt. Không thể chỉ đổi tên học phần cũ trong danh mục rồi coi mọi sinh viên đã chuyển sang chương trình mới.

**Bài toán cần phân tích:** ai được dùng học phần nào để hoàn thành nghĩa vụ nào, theo chương trình và chính sách nào, trong thời gian nào, với cách xử lý đăng ký, điểm và tín chỉ ra sao?

Bài này tập trung vào trường hợp **học phần cũ ngừng mở và được phép hoàn thành bằng học phần thay thế**. Các ví dụ là dữ liệu giả định của một cơ sở đào tạo, không phải quy định chung cho mọi trường.

## 2. Tách đúng các đối tượng trước khi thiết kế quy tắc

| Đối tượng | Ý nghĩa trong bài toán thay thế | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị trong danh mục, có mã, nội dung, tín chỉ và phiên bản | Không phải một lớp đang có lịch học |
| Phiên bản học phần | Nội dung, chuẩn đầu ra, khối lượng và cách đánh giá tại một phiên bản | Cùng mã không chắc mọi phiên bản đều dùng thay thế được |
| Chương trình áp dụng cho khóa | Tập nghĩa vụ mà sinh viên phải hoàn thành, gắn ngành, khóa và phiên bản chương trình | Không mặc nhiên là chương trình mới nhất |
| Kỳ học | Khoảng tổ chức đào tạo có lịch và mốc đăng ký | Không phải thời hạn hiệu lực của một chính sách |
| Lớp học phần | Lần mở cụ thể của học phần trong một kỳ, có lịch, giảng viên và chỉ tiêu | Có trong danh mục không có nghĩa có lớp để đăng ký |
| Lần đăng ký | Việc một sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử riêng | Không dùng quan hệ thay thế để sửa mã lớp đã học trong quá khứ |
| Lần thi | Một sự kiện đánh giá cụ thể thuộc quá trình học/đánh giá theo quy định của cơ sở | Không tự trở thành lần đăng ký học lại |
| Kết quả học tập | Kết quả đã công bố hoặc chốt theo quy trình, có thể liên quan nhiều lần thi | Không lấy một điểm thành phần làm kết quả đạt học phần |
| Quan hệ thay thế | Quyền dùng kết quả của học phần hoặc tổ hợp mới để đáp ứng nghĩa vụ cũ trong một phạm vi | Không phải sửa danh mục, chuyển ngành hay công nhận tín chỉ ngoài trường |
| Ghi nhận hoàn thành nghĩa vụ | Kết luận có căn cứ rằng một yêu cầu của chương trình đã được đáp ứng | Không tạo thêm một lần học và một bộ tín chỉ giả cho học phần cũ |

Ví dụ: sinh viên đăng ký lớp `DL220-HK1-27-01`, tức một lớp của học phần `DL220` trong học kỳ 1 năm học 2027–2028. Sinh viên **không đăng ký vào một quan hệ thay thế**. Quan hệ thay thế chỉ cho biết kết quả hợp lệ của `DL220` có thể đáp ứng yêu cầu `CSDL210` trong chương trình đang áp dụng cho sinh viên.

Một lớp học phần có thể phục vụ cả sinh viên học đúng chương trình mới và sinh viên sử dụng nó thay cho học phần cũ. Cùng học một lớp không có nghĩa hai nhóm có cùng nghĩa vụ chương trình hoặc cùng cách tính tín chỉ tích lũy.

## 3. Những quan hệ trông giống nhau nhưng xử lý khác nhau

| Quan hệ hoặc biện pháp | Bản chất | Hệ quả cần làm rõ |
|---|---|---|
| Đổi tên hiển thị | Tên được chỉnh nhưng có thể vẫn là cùng học phần | Có cần phiên bản mới hay chỉ sửa lỗi dữ liệu? |
| Học phần tương đương | Cơ sở đào tạo xác nhận khả năng đáp ứng theo một định nghĩa tương đương cụ thể | Có hai chiều không, áp dụng cho chương trình nào? |
| Học phần thay thế | Cho phép dùng kết quả mới để hoàn thành nghĩa vụ của học phần cũ | Có thể chỉ một chiều và chỉ cho một số khóa |
| Công nhận/chuyển đổi tín chỉ | Dùng kết quả đã học ở nguồn hoặc chương trình khác theo quy trình công nhận | Có quyết định công nhận riêng; không suy ra từ một bảng thay thế |
| Mở lớp vét | Tiếp tục mở lớp của chính học phần cũ trong thời hạn chuyển tiếp | Sinh viên vẫn học học phần cũ, không phát sinh quan hệ thay thế |
| Miễn học hoặc miễn một phần nghĩa vụ | Xử lý theo điều kiện được phê duyệt | Miễn học, có tín chỉ và có điểm là các kết luận khác nhau |
| Chuyển chương trình | Thay đổi chương trình áp dụng cho người học | Có quy trình và ánh xạ nghĩa vụ riêng, không thực hiện ngầm bằng thay thế học phần |

Cần mô tả chiều quan hệ bằng câu đầy đủ: **“Dùng kết quả đạt DL220 để đáp ứng yêu cầu CSDL210 của CT-CNTT-K23-v2.”** Một ký hiệu mũi tên đứng riêng dễ khiến người đọc đảo chiều.

Không mặc định tính đối xứng hay bắc cầu:

- Việc DL220 thay được CSDL210 không chứng minh CSDL210 thay được DL220.
- Việc HP-C thay HP-B và HP-B thay HP-A không chứng minh HP-C thay được HP-A.
- Hai quyết định áp dụng cho hai khóa khác nhau không thể ghép thành một chuỗi thay thế chung.
- Nhiều học phần mới cùng được liệt kê chưa cho biết sinh viên phải đạt **tất cả** hay chỉ **một trong số đó**.

Nếu cơ sở cho phép suy diễn chuỗi, chính sách phải quy định điều kiện và cách kiểm chứng từng mắt xích. Phương án dễ kiểm soát hơn là phê duyệt rõ ánh xạ cuối cùng đối với nghĩa vụ chương trình cần hoàn thành.

## 4. Hợp đồng nghiệp vụ của một quyết định thay thế

Một dòng “CSDL210 → DL220” là chưa đủ để vận hành. Quyết định cần trả lời các nhóm câu hỏi sau.

### 4.1. Phạm vi và căn cứ

- Cơ sở đào tạo, đơn vị phê duyệt và mã quyết định nào chịu trách nhiệm?
- Áp dụng cho ngành, cơ sở học, hình thức đào tạo, khóa và phiên bản chương trình nào?
- Áp dụng cho tất cả sinh viên trong phạm vi hay chỉ danh sách cá biệt đã được duyệt?
- Học phần nguồn và học phần đích là những phiên bản nào?
- Có loại trừ sinh viên đã hoàn thành nghĩa vụ, đang có đăng ký còn hiệu lực hoặc đang chờ công nhận tín chỉ không?

Quyết định thay thế và chính sách học vụ có thể là hai tài liệu khác nhau. Quyết định chỉ ra ánh xạ được phê duyệt; chính sách quy định cách dùng ánh xạ đó trong đăng ký, học lại, xét điều kiện và tính kết quả. Cần lưu cả hai căn cứ, không coi một mã quyết định là bao trùm mọi quy tắc.

### 4.2. Hiệu lực và thời điểm kiểm tra

Ít nhất phải phân biệt:

1. Ngày ký/phê duyệt.
2. Khoảng kỳ học được phép đăng ký theo quyết định.
3. Khoảng kết quả học tập được chấp nhận, nếu có.
4. Mốc chấm dứt tiếp nhận đăng ký mới.
5. Cách xử lý người đã đăng ký hợp lệ trước khi quyết định hết hiệu lực.
6. Ngày hệ thống ghi nhận hoặc sửa dữ liệu quyết định.

Ví dụ, quyết định ngừng nhận đăng ký mới từ HK1 năm học 2028–2029 không nhất thiết làm mất hiệu lực kết quả của sinh viên đã học hợp lệ ở HK1 năm học 2027–2028. Không dùng duy nhất điều kiện “ngày hôm nay nằm trong khoảng hiệu lực” khi xét tốt nghiệp.

Cũng không lấy ngày nhập liệu thay cho ngày hiệu lực. Một quyết định được nhập muộn có thể cần xử lý hồi tố có kiểm soát, kèm thẩm quyền, phạm vi ảnh hưởng và lịch sử điều chỉnh.

### 4.3. Cấu trúc nghĩa vụ và kết quả

Cần xác định đây là dạng nào:

| Dạng | Ví dụ giả định | Câu hỏi phải trả lời |
|---|---|---|
| Một thay một | Đạt DL220 đáp ứng CSDL210 | Chênh lệch tín chỉ, điểm và tiên quyết được xử lý thế nào? |
| Nhiều thay một | Phải đạt cả DL220A và TH220B để đáp ứng CSDL210 | Đạt một phần có tác dụng gì; khi nào kết luận hoàn thành? |
| Một thay nhiều | Đạt HP-X được phép đáp ứng hai yêu cầu cũ | Có phê duyệt rõ cả hai nghĩa vụ và giới hạn tín chỉ không? |
| Chọn một phương án | Đạt DL220 hoặc đạt tổ hợp DL220A + TH220B | Có được trộn các phần từ hai phương án không? |
| Thay thế có điều kiện | Đạt DL220 và hoàn thành nội dung bổ sung đã duyệt | Ai xác nhận nội dung bổ sung, bằng chứng nằm ở đâu? |

Với nhiều thay một, mỗi lần học và kết quả của từng học phần vẫn được lưu riêng. Một kết luận hoàn thành nghĩa vụ không phải là một “học phần tổng hợp” tự sinh có điểm trung bình tùy ý.

### 4.4. Các quy tắc liên quan

Quyết định hoặc chính sách được viện dẫn cần làm rõ:

- Chuẩn đạt của từng kết quả; có yêu cầu điểm tối thiểu cao hơn chuẩn đạt thông thường không?
- Quan hệ thay thế có được dùng khi kiểm tra tiên quyết của học phần khác không?
- Điểm của lần học thay thế được tính vào điểm trung bình thế nào?
- Tín chỉ học thực tế, tín chỉ đáp ứng chương trình và khối lượng tính học phí được xác định ra sao?
- Học lại, cải thiện điểm, kết quả đang phúc khảo và kết quả được công nhận xử lý thế nào?
- Thẩm quyền xử lý ngoại lệ, giới hạn ngoại lệ và yêu cầu lưu bằng chứng là gì?

**Một giá trị “được thay thế” không nên gánh tất cả các ý nghĩa trên.** Cho phép đăng ký, cho phép đáp ứng nghĩa vụ, cho phép dùng làm tiên quyết và cho phép tính điểm là những quyết định có liên quan nhưng cần được xác định riêng.

## 5. Sản phẩm mẫu: phương án thay thế tại cơ sở đào tạo giả định An Phú

Các mã và quy tắc dưới đây chỉ phục vụ học tập.

### 5.1. Dữ kiện đã được phê duyệt

| Thành phần | Dữ kiện |
|---|---|
| Cơ sở | An Phú |
| Nhóm người học | Ngành CNTT, khóa K23 |
| Chương trình áp dụng | CT-CNTT-K23-v2 |
| Yêu cầu cũ | CSDL210 phiên bản 2023, bắt buộc, 3 tín chỉ |
| Lý do cần phương án | CSDL210 không tiếp nhận đăng ký mới từ HK1 năm học 2027–2028 |
| Quyết định thay thế | QD-TT-27-05, phiên bản 1 |
| Chính sách đi kèm | HV-AP-2027.1 |
| Phương án được duyệt | Dùng kết quả đạt DL220 phiên bản 2027, 4 tín chỉ, để đáp ứng CSDL210 |
| Kỳ được đăng ký theo phương án | HK1 và HK2 năm học 2027–2028 |
| Điều kiện kết quả | Kết quả DL220 phải là kết quả đạt đã chốt; kết quả của lần đăng ký hợp lệ tiếp tục được dùng sau thời hạn nhận đăng ký |
| Tín chỉ cho nghĩa vụ cũ | Đáp ứng yêu cầu bắt buộc CSDL210 với 3 tín chỉ; 1 tín chỉ chênh lệch không tự bổ sung vào nhóm tự chọn hay tổng tích lũy của chương trình này |
| Lưu kết quả | Bảng kết quả học tập giữ DL220 và khối lượng học thực tế 4 tín chỉ; hồ sơ hoàn thành chương trình liên kết kết quả này với yêu cầu CSDL210 |
| Điểm trung bình | Theo HV-AP-2027.1, kết quả DL220 được tính một lần với trọng số 4 tín chỉ; không tạo thêm điểm CSDL210 từ cùng kết quả |
| Lịch sử chưa đạt | Nếu đã có kết quả CSDL210 chưa đạt, giữ nguyên lịch sử; HV-AP-2027.1 quy định lần DL220 đạt hợp lệ được dùng thay đóng góp CSDL210 chưa đạt trong phép tính điểm trung bình liên quan |
| Tiên quyết của DL220 | Phải đạt LT100 |
| Sử dụng làm tiên quyết tiếp theo | Khi đã có kết luận hợp lệ đáp ứng CSDL210, được dùng để thỏa điều kiện “đạt CSDL210” của PT300 trong đúng chương trình này |
| Học phí | Lần đăng ký DL220 tính theo khối lượng 4 tín chỉ và biểu phí áp dụng cho sinh viên, trừ miễn giảm được duyệt riêng |

Những quy tắc về điểm, tín chỉ và học phí ở đây là lựa chọn minh họa của An Phú. Một cơ sở khác có thể chọn cách khác; người phân tích phải lấy chính sách đã phê duyệt của đúng cơ sở thay vì mang nguyên bảng này sang áp dụng.

### 5.2. Lớp dự kiến mở và trạng thái sinh viên

- Kỳ đang đăng ký: HK1 năm học 2027–2028.
- Lớp `DL220-01`: học thứ Ba và thứ Năm, 08:00–10:00, còn đúng một suất.
- Lớp `DL220-02`: học thứ Hai và thứ Tư, 14:00–16:00, còn ba suất.
- Sinh viên Lan: CT-CNTT-K23-v2, đã đạt LT100, chưa đạt CSDL210, không trùng lịch.
- Sinh viên Minh: cùng chương trình và đã đạt LT100 nhưng có lớp đang đăng ký thứ Ba, 09:00–11:00.
- Sinh viên Huy: cùng chương trình, đã đạt LT100, từng có CSDL210 chưa đạt và cần học lại.
- Sinh viên Mai: thuộc CT-CNTT-K24-v1; chưa có quyết định nào cho phép dùng QD-TT-27-05 đối với chương trình này.

Từ dữ kiện trên:

- Lan có cơ sở xét đăng ký theo phương án thay thế, nhưng vẫn phải qua các kiểm tra đăng ký thông thường.
- Minh không được bỏ qua trùng lịch chỉ vì CSDL210 đã ngừng mở; DL220-02 là một lựa chọn cần kiểm tra tiếp.
- Huy có thể được xét học lại thông qua DL220 theo chính sách đã nêu; lịch sử CSDL210 không bị xóa.
- Mai không đủ căn cứ dùng quyết định dành cho K23. Việc DL220 có nằm trong chương trình của Mai hay không là câu hỏi riêng, không thể kết luận chỉ từ quyết định này.

### 5.3. Hồ sơ hoàn chỉnh từ yêu cầu đăng ký đến đáp ứng nghĩa vụ

Xét một nhánh độc lập: Lan có mã `SV_K23_017`, chọn DL220-01 ở HK1 năm học 2027–2028. Tại thời điểm xác nhận vẫn còn một suất, không có đăng ký trùng cho nghĩa vụ này và mọi điều kiện tải học, học lại, tài chính còn lại đều đã qua kiểm tra theo HV-AP-2027.1. Sau quá trình học và đánh giá, kết quả DL220 của Lan được chốt là **đạt**. Đây là phần tiếp nối minh họa, không giả định Lan luôn thắng nếu có tranh suất.

**Sản phẩm đầu ra: bộ tiêu chí chấp nhận đã điền kết quả của nhánh Lan.**

| Mã | Given: dữ kiện đã có | When: sự kiện xét | Then: đầu ra nghiệm thu |
|---|---|---|---|
| AP-01 | Lan thuộc CT-CNTT-K23-v2, còn thiếu REQ-CSDL210; QD-TT-27-05-v1 áp dụng DL220 phiên bản 2027 | Tra phương án hoàn thành | Hiển thị DL220 là phương án được phép, kỳ HK1/HK2 năm học 2027–2028; nghĩa vụ vẫn chưa hoàn thành |
| AP-02 | Đạt LT100, không trùng lịch; các điều kiện còn lại đã đạt; suất còn ở mốc xác nhận | Xác nhận đăng ký DL220-01 | Tạo một lần đăng ký DK-DL220-017 ở HK1-2027-2028, gắn quyết định và chính sách; chưa tạo kết luận đạt CSDL210 |
| AP-03 | DK-DL220-017 đã xác nhận | Nhận lại cùng yêu cầu đăng ký | Trả lại kết quả đăng ký cũ, không thêm suất, lần đăng ký hoặc khoản thu trùng |
| AP-04 | Lan học DL220; điểm thành phần và các lần thi được lưu trên lần học thực tế | Có kết quả tạm đạt nhưng chưa chốt | Giữ nghĩa vụ CSDL210 chưa hoàn thành; không sao chép điểm tạm sang mã cũ |
| AP-05 | KQ-DL220-017-v1 đạt đã chốt, thuộc lần đăng ký hợp lệ | Xét đáp ứng REQ-CSDL210 | Ghi DA_XAC_NHAN, liên kết nguồn và căn cứ như bản ghi ở mục 9; yêu cầu 3 tín chỉ được đáp ứng, tín chỉ tự chọn tăng thêm bằng 0 |
| AP-06 | Kết luận AP-05 hợp lệ | Xét điều kiện PT300, tiến độ và phép tính điểm | Thành phần tiên quyết CSDL210 được đáp ứng; vẫn xét điều kiện khác của PT300. Điểm DL220 tính một lần với trọng số 4; học phí theo khối lượng 4 và biểu phí áp dụng, không sinh điểm CSDL210 thứ hai |

Hồ sơ cuối cùng giữ **học phần thực học DL220, lớp DL220-01, kỳ HK1-2027-2028, lần đăng ký DK-DL220-017 và kết quả KQ-DL220-017-v1**. Mỗi lần thi có mã riêng gắn với quá trình đánh giá của lần học này; kết luận hoàn thành dựa trên kết quả học phần đã chốt, không dựa riêng một lần thi. Người xem tiến độ thấy “REQ-CSDL210 được đáp ứng bằng DL220 theo QD-TT-27-05-v1”, không thấy một lần học CSDL210 tự sinh.

**Bốn lựa chọn thiết kế và lý do:**

1. Gắn ánh xạ vào nghĩa vụ của CT-CNTT-K23-v2 thay vì thay mã trong danh mục toàn trường, để không áp nhầm cho Mai thuộc K24.
2. Tách xác nhận đăng ký khỏi xác nhận đáp ứng, vì có chỗ học chưa chứng minh đã đạt chuẩn đầu ra.
3. Liên kết kết quả nguồn và phiên bản căn cứ, vì phúc khảo có thể buộc xét lại và phải giải thích được kết luận cũ.
4. Tách ba đại lượng 4 tín chỉ thực học, 3 tín chỉ đáp ứng nghĩa vụ và khối lượng tính phí, để không tạo tổng 7 tín chỉ hoặc tự phân bổ phần dư.

**Nhánh ngoại lệ hoàn chỉnh:** Nếu Minh chọn DL220-01 thì xung đột với lớp thứ Ba 09:00–11:00 ở khoảng 09:00–10:00. Đầu ra là từ chối xác nhận theo luồng thông thường, nêu lớp và khoảng xung đột, giữ nguyên nghĩa vụ CSDL210; có thể đề xuất kiểm tra DL220-02 nhưng không tự đăng ký thay. Nếu Lan mất suất ngay trước xác nhận, AP-02 không đạt: trả hết suất hoặc vào danh sách chờ theo chính sách đã duyệt, không tạo hồ sơ đăng ký thành công hay tự vượt chỉ tiêu.

## 6. Luồng từ ngừng mở đến ghi nhận hoàn thành

```mermaid
flowchart TD
    A["Xác định nghĩa vụ theo chương trình của khóa"] --> B["Đối chiếu quyết định và phiên bản chính sách"]
    B --> C{"Đúng phạm vi và kỳ tiếp nhận?"}
    C -->|Không| X["Dừng và tìm phương án được phê duyệt khác"]
    C -->|Có| D["Kiểm tra tiên quyết, lịch và điều kiện đăng ký"]
    D --> E{"Điều kiện hợp lệ?"}
    E -->|Không| Y["Nêu lý do và xử lý ngoại lệ đúng thẩm quyền"]
    E -->|Có| F{"Còn suất tại lúc xác nhận?"}
    F -->|Không| G["Hết suất hoặc danh sách chờ theo chính sách"]
    G -->|Có suất và đến lượt| D
    F -->|Có| H["Xác nhận lần đăng ký học phần thực tế"]
    H --> I["Học, thi và chốt kết quả nguồn"]
    I --> J{"Kết quả đạt và đủ căn cứ sử dụng?"}
    J -->|Chưa| K["Giữ nghĩa vụ chưa hoàn thành hoặc chờ xử lý"]
    J -->|Có| L["Ghi kết luận đáp ứng và liên kết bằng chứng"]
    L --> M["Xét tiên quyết, tiến độ và tốt nghiệp theo chính sách"]
```

Sơ đồ không coi danh sách chờ là một lần đăng ký đã xác nhận. Khi đến lượt, luồng quay lại kiểm tra điều kiện thay vì đi thẳng đến bước học; nếu kết quả nguồn bị điều chỉnh thì quay lại xét căn cứ theo mục 7.4.

### Bước 1. Xác định nghĩa vụ còn tồn

Từ từng chương trình đang áp dụng, xác định sinh viên còn yêu cầu CSDL210 và tách ít nhất các nhóm:

- Chưa từng học.
- Đã học nhưng chưa đạt.
- Đang có lần đăng ký còn hiệu lực.
- Đang chờ công bố/chốt kết quả hoặc phúc khảo.
- Đang chờ quyết định công nhận tín chỉ.
- Đã hoàn thành bằng một căn cứ hợp lệ khác.

Không gộp tất cả thành “chưa có điểm đạt”. Người đang chờ chốt kết quả có thể không cần một lần đăng ký mới; người đã được công nhận có thể đã hoàn thành nghĩa vụ dù không có lần học nội bộ.

### Bước 2. Đánh giá khoảng trống và phê duyệt phương án

Đơn vị chuyên môn đối chiếu nội dung, chuẩn đầu ra, khối lượng và phương thức đánh giá. Đơn vị quản lý đào tạo xác định phạm vi khóa/chương trình và quy tắc chuyển tiếp. Thẩm quyền cụ thể tùy cơ sở.

Đầu ra phải cho biết phương án giúp hoàn thành nghĩa vụ nào và còn thiếu gì. Không suy ra tính phù hợp chỉ vì tên gần giống hoặc cùng số tín chỉ.

### Bước 3. Công bố phương án cùng khả năng học thực tế

Danh mục có học phần thay thế nhưng không có lớp, không đủ suất hoặc mọi lớp đều trùng lịch bắt buộc thì sinh viên vẫn bị kẹt tiến độ. Cần nối phương án với kế hoạch mở lớp và nhu cầu theo từng nhóm.

Thông tin sinh viên cần nhìn thấy gồm:

- Yêu cầu còn thiếu trong chương trình của mình.
- Phương án thay thế được phép, căn cứ và kỳ được dùng.
- Lớp có thể đăng ký, lịch, chỉ tiêu và điều kiện.
- Ảnh hưởng đến tín chỉ, điểm, học phí và thời gian hoàn thành.
- Kênh xử lý nếu không có lựa chọn khả thi.

### Bước 4. Kiểm tra tại lúc đăng ký

Hệ thống xác định chương trình áp dụng cho sinh viên và tìm đúng quyết định, phiên bản chính sách. Sau đó kiểm tra:

1. Sinh viên thuộc phạm vi được duyệt.
2. Đúng phiên bản học phần và kỳ được tiếp nhận.
3. Nghĩa vụ chưa được hoàn thành hoặc chưa bị trùng đăng ký theo chính sách.
4. Tiên quyết LT100 đã đạt bằng căn cứ được chấp nhận.
5. Không trùng lịch với các lần đăng ký còn hiệu lực.
6. Chưa vượt tải học tập hoặc vướng hạn chế đăng ký theo chính sách.
7. Lớp còn suất hoặc có thể vào danh sách chờ.
8. Các điều kiện học lại, cải thiện và tài chính cần thiết đã được xử lý.

Thay thế CSDL210 không tự miễn tiên quyết LT100 của DL220. Một ngoại lệ tiên quyết phải có căn cứ riêng nếu cơ sở cho phép.

### Bước 5. Học, đánh giá và chốt kết quả trên học phần thực tế

Mọi hoạt động học, điểm thành phần, lần thi, xử lý vắng thi và phúc khảo tiếp tục gắn với DL220 và lần đăng ký thực tế. Không chuyển điểm thi sang CSDL210 để “khớp chương trình”.

Đạt DL220 là một đầu vào cho việc xét hoàn thành nghĩa vụ, không phải lý do sửa lại toàn bộ lịch sử học tập.

### Bước 6. Ghi nhận và dùng kết luận

Khi có kết quả phù hợp, hệ thống tạo hoặc cập nhật kết luận đáp ứng yêu cầu CSDL210, liên kết với:

- Sinh viên và chương trình áp dụng.
- Yêu cầu CSDL210 cụ thể.
- Kết quả DL220 được sử dụng.
- Quyết định QD-TT-27-05 và chính sách HV-AP-2027.1.
- Thời điểm, chủ thể và trạng thái kết luận.

Sau đó mới sử dụng kết luận cho kiểm tra tiên quyết PT300, xét tiến độ và xét tốt nghiệp theo chính sách tương ứng. Một kết luận hoàn thành học phần không đồng nghĩa sinh viên đã đáp ứng mọi điều kiện tốt nghiệp khác.

## 7. Những tình huống biên phải giải quyết rõ

### 7.1. Hai sinh viên tranh suất cuối

Lan và Huy có thể đồng thời nhìn thấy một suất ở DL220-01. Màn hình báo “đủ điều kiện” không phải cam kết giữ chỗ.

Nghiệp vụ phải định nghĩa thời điểm xác lập suất, thời hạn giữ chỗ nếu có và cách xử lý yêu cầu gửi lại. Khi hai yêu cầu hợp lệ tranh một suất:

- Chỉ một lần đăng ký được xác nhận giữ suất theo cơ chế phân bổ đã công bố.
- Yêu cầu còn lại nhận kết quả hết suất hoặc vào danh sách chờ theo chính sách.
- Không được mở rộng chỉ tiêu ngầm vì cả hai đang cần hoàn thành học phần cũ.
- Một yêu cầu gửi lại không tạo thêm lần đăng ký, thêm suất hoặc thêm khoản thu.

Ưu tiên sinh viên cuối khóa chỉ được áp dụng nếu cơ sở đã phê duyệt tiêu chí và thứ tự phân bổ. Không tự đặt ưu tiên vì cảm thấy trường hợp đó cấp bách.

### 7.2. Danh sách chờ không phải đăng ký thành công

Cần tách trạng thái “đang chờ” khỏi “đã đăng ký”. Tùy chính sách, một vị trí chờ có thể không giữ suất, chưa tính tải học và chưa phát sinh học phí.

Khi có suất và đến lượt Minh, phải kiểm tra lại điều kiện tại mốc mời nhận suất hoặc xác nhận đăng ký theo chính sách. Minh có thể đã đăng ký thêm lớp gây trùng lịch trong thời gian chờ. Thứ hạng chờ không phải giấy phép bỏ qua điều kiện mới phát sinh.

Cần quy định thêm thời hạn phản hồi, cách đi tiếp nếu từ chối, hết hạn hoặc không còn đủ điều kiện, và sinh viên có được giữ nhiều vị trí chờ cho cùng một nghĩa vụ hay không.

### 7.3. Học lại và cải thiện điểm

Huy đã có một kết quả CSDL210 chưa đạt. Khi học DL220:

- Lần học CSDL210 cũ vẫn tồn tại.
- Lần đăng ký DL220 có trạng thái và kết quả riêng.
- Quan hệ sử dụng DL220 để hoàn thành CSDL210 phải được lưu rõ.
- Cách loại hoặc giữ đóng góp của điểm cũ trong phép tính điểm trung bình phải theo HV-AP-2027.1.
- Số lần học lại, điều kiện cảnh báo học tập và cách đếm nỗ lực hoàn thành nghĩa vụ cần có quy tắc riêng; không mặc định đổi mã học phần là “lần học đầu”.

Sinh viên đã đạt CSDL210 nhưng muốn học DL220 để cải thiện không tự có quyền dùng quyết định dành cho người còn thiếu nghĩa vụ. Phải kiểm tra phạm vi cải thiện điểm và cách chọn kết quả của cơ sở.

### 7.4. Phúc khảo làm thay đổi kết quả dùng để thay thế

Giả sử kết quả DL220 chưa đạt chuyển thành đạt sau phúc khảo được duyệt. Hệ thống phải xét lại nghĩa vụ CSDL210 và các báo cáo tiến độ có liên quan.

Ở chiều ngược lại, nếu một kết quả đã dùng bị điều chỉnh hoặc thu hồi theo quy trình có thẩm quyền, cần phát hiện các kết luận phụ thuộc: hoàn thành CSDL210, đủ tiên quyết PT300, xét tốt nghiệp. Không âm thầm sửa hồ sơ đã chốt.

Đối với hồ sơ đã xét tốt nghiệp, cần một luồng xử lý được kiểm soát, xác định người quyết định và kết quả xử lý. Phát hiện phụ thuộc không tự cho phép hệ thống hủy quyết định tốt nghiệp hoặc hủy đăng ký đang học.

Chính sách cũng phải nêu kết quả đang chờ phúc khảo có được sử dụng tạm không. Trong tình huống An Phú, điều kiện là kết quả đạt đã chốt; không dự đoán kết quả phúc khảo để đánh dấu hoàn thành.

### 7.5. Kết quả công nhận tín chỉ có đi qua quan hệ thay thế không?

Sinh viên có thể nộp kết quả từ nơi khác xin công nhận tương ứng DL220. Có hai câu hỏi tách biệt:

1. Kết quả bên ngoài có được công nhận thành DL220 không?
2. Kết quả DL220 có nguồn từ công nhận có được dùng để đáp ứng CSDL210 không?

QD-TT-27-05 trong ví dụ chưa quy định câu hỏi thứ hai. Vì vậy không được suy ra tự động. Cần căn cứ bổ sung hoặc quyết định phù hợp, bao gồm cách tính tín chỉ, điểm và giới hạn công nhận.

Một quyết định công nhận trực tiếp CSDL210 lại là con đường khác. Khi nghĩa vụ đã được hoàn thành bằng con đường đó, không cộng thêm một lần hoàn thành từ DL220 để tăng tín chỉ tích lũy.

### 7.6. Phiên bản mới, hết hiệu lực và thu hồi

Nếu DL220 phiên bản 2028 thay đổi đáng kể nội dung, việc trùng mã không đủ để áp dụng QD-TT-27-05 vốn chỉ nêu phiên bản 2027.

Khi quyết định cũ hết thời hạn đăng ký:

- Chặn đăng ký mới ngoài phạm vi thời gian đã duyệt.
- Bảo toàn quyền sử dụng của những lần đăng ký hợp lệ theo điều khoản chuyển tiếp.
- Chuyển người chưa có lần đăng ký phù hợp sang phương án mới được phê duyệt.
- Không dùng quyết định đã hết hạn để hợp thức hóa một lần đăng ký ngoài phạm vi.

Hết hạn tiếp nhận, thay bằng phiên bản mới và thu hồi do sai sót là các sự kiện khác nhau. Thu hồi cần nêu rõ xử lý người đang học, người đã có kết quả và người đã được xét hoàn thành.

## 8. Tín chỉ, điểm và học phí: ba phép tính khác nhau

Trong ví dụ, DL220 có 4 tín chỉ nhưng yêu cầu CSDL210 có 3 tín chỉ. Phải tránh ba lỗi:

1. Ghi 4 tín chỉ DL220 rồi tạo thêm 3 tín chỉ CSDL210 để báo sinh viên tích lũy 7 tín chỉ từ một kết quả.
2. Tự lấy 1 tín chỉ dư bù cho nhóm tự chọn mà chương trình chưa cho phép.
3. Thu theo 3 tín chỉ chỉ vì nghĩa vụ cũ có 3 tín chỉ, dù lần đăng ký thực tế có 4 tín chỉ và chính sách phí quy định khác.

Cách diễn giải theo dữ kiện An Phú:

| Góc nhìn | Kết quả |
|---|---|
| Khối lượng học thực tế | Học DL220, 4 tín chỉ |
| Yêu cầu bắt buộc CSDL210 | Được ghi nhận hoàn thành yêu cầu 3 tín chỉ |
| Tín chỉ tăng thêm ở nhóm tự chọn | 0 |
| Điểm học phần được lưu | Điểm DL220, không sao chép thành điểm CSDL210 |
| Trọng số điểm trung bình của kết quả DL220 | 4 tín chỉ theo HV-AP-2027.1 |
| Căn cứ học phí | Khối lượng 4 tín chỉ và biểu phí, miễn giảm áp dụng |

Nếu cần hiển thị CSDL210 là “được đáp ứng bằng DL220”, nhãn đó phải đi cùng căn cứ thay thế. Không trình bày thành “đã học CSDL210” khiến người đọc hiểu sai lịch sử.

Với một học phần được phép đáp ứng nhiều nghĩa vụ, quyền đáp ứng nhiều yêu cầu và quyền cộng nhiều lần tín chỉ là hai điều khác nhau. Cần quy tắc phân bổ tín chỉ và chống sử dụng trùng theo chương trình; không để thao tác ghép quan hệ quyết định tổng tín chỉ.

## 9. Dữ liệu cần giữ để giải thích được một kết luận

Không cần biến mọi quy tắc thành một bảng duy nhất. Tuy nhiên, hồ sơ nghiệp vụ nên bảo đảm truy được các nhóm dữ liệu sau.

| Nhóm dữ liệu | Nội dung tối thiểu cần truy được |
|---|---|
| Nghĩa vụ chương trình | Mã yêu cầu, chương trình/phiên bản, học phần cũ/phiên bản, nhóm và tín chỉ yêu cầu |
| Quyết định thay thế | Mã, phiên bản, cơ sở, thẩm quyền, phạm vi, hiệu lực, điều khoản chuyển tiếp và trạng thái |
| Phương án thay thế | Học phần mới/phiên bản, điều kiện đạt, phép AND/OR, điều kiện bổ sung nếu có |
| Chính sách sử dụng | Căn cứ đăng ký, tiên quyết, học lại, tín chỉ, điểm, công nhận và học phí liên quan |
| Lần đăng ký thực tế | Sinh viên, kỳ, lớp học phần, trạng thái, thời điểm và căn cứ xác nhận |
| Kết quả được sử dụng | Kết quả học tập và phiên bản, nguồn học nội bộ/công nhận, trạng thái chốt/điều chỉnh |
| Kết luận đáp ứng | Nghĩa vụ được đáp ứng, kết quả nguồn, quyết định và chính sách đã áp dụng, trạng thái và lịch sử |
| Ngoại lệ | Người phê duyệt, phạm vi, lý do, bằng chứng và thời hạn; không chỉ một cờ bỏ kiểm tra |

Ví dụ bản ghi giải thích nghiệp vụ:

```yaml
co_so: AN_PHU
sinh_vien: SV_K23_017
chuong_trinh_ap_dung: CT-CNTT-K23-v2
yeu_cau_duoc_dap_ung: REQ-CSDL210
ket_qua_nguon: KQ-DL220-017-v1
lan_dang_ky: DK-DL220-017
lop_hoc_phan: DL220-01
ky_hoc: HK1-2027-2028
quyet_dinh_thay_the: QD-TT-27-05-v1
chinh_sach: HV-AP-2027.1
trang_thai: DA_XAC_NHAN
tin_chi_dap_ung_yeu_cau: 3
```

Đây là minh họa khả năng truy vết, không phải schema kỹ thuật bắt buộc. Điểm quan trọng là không chỉ lưu một ô “đã đạt CSDL210 = có” rồi mất nguồn kết quả và phiên bản căn cứ.

Khi xét lại, hệ thống có thể dùng dữ liệu hiện tại để phát hiện thay đổi, nhưng không được âm thầm viết lại căn cứ lịch sử. Cần phân biệt kết luận tại thời điểm trước, kết luận mới và lý do điều chỉnh.

## 10. Ma trận kiểm chứng phương án trước khi đưa vào vận hành

| Ca kiểm chứng | Dữ kiện chính | Kết quả mong đợi |
|---|---|---|
| Đúng phạm vi, đúng điều kiện | Lan, K23-v2, đạt LT100, còn suất, không trùng lịch | Có thể xác nhận đăng ký DL220 theo quyết định; chưa đánh dấu hoàn thành CSDL210 |
| Khác chương trình | Mai, K24-v1 | Không áp dụng QD-TT-27-05 cho nghĩa vụ của Mai |
| Sai phiên bản học phần | Lớp mở DL220 phiên bản 2028 | Không tự dùng ánh xạ chỉ duyệt phiên bản 2027 |
| Thiếu tiên quyết | Chưa đạt LT100 | Từ chối hoặc đi luồng ngoại lệ được phép; không miễn tự động |
| Trùng lịch | Minh chọn DL220-01 | Báo xung đột cụ thể; không xác nhận đăng ký thông thường |
| Tranh suất cuối | Lan và Huy cùng gửi yêu cầu hợp lệ | Chỉ một người nhận suất; người kia nhận kết quả theo chính sách chờ |
| Gửi lại yêu cầu | Sinh viên gửi lại cùng yêu cầu đăng ký | Không tạo lần đăng ký hoặc khoản thu trùng |
| Có suất từ danh sách chờ | Đến lượt nhưng đã phát sinh trùng lịch | Kiểm tra lại, xử lý theo chính sách; không chuyển thẳng thành đăng ký |
| Kết quả đạt chưa chốt | Có điểm tạm đạt DL220 | Chưa xác nhận hoàn thành CSDL210 theo dữ kiện An Phú |
| Kết quả đạt đã chốt | Lần đăng ký hợp lệ, kết quả DL220 đạt | Xác nhận đáp ứng CSDL210, liên kết đúng nguồn và căn cứ |
| Học lại | Huy đạt DL220 sau CSDL210 chưa đạt | Hoàn thành nghĩa vụ; giữ lịch sử; tính điểm theo HV-AP-2027.1 |
| Phúc khảo đổi kết quả | Kết quả chưa đạt thành đạt và được chốt lại | Xét lại nghĩa vụ và phụ thuộc bằng phiên bản kết quả mới |
| Công nhận từ nguồn ngoài | Có quyết định công nhận DL220 nhưng chưa có quyền dùng tiếp | Không tự suy ra hoàn thành CSDL210; yêu cầu căn cứ còn thiếu |
| Đăng ký hợp lệ, xét sau khi hết hạn | Học đúng kỳ 2027–2028, xét tiến độ năm sau | Vẫn dùng kết quả nếu đủ điều kiện chuyển tiếp của quyết định |
| Đăng ký mới sau thời hạn | Chưa đăng ký, đã sang kỳ ngoài phạm vi | Không dùng quyết định cũ; cần phương án mới |
| Đã hoàn thành bằng nguồn khác | CSDL210 đã được công nhận hợp lệ | Không cộng thêm tín chỉ từ một kết luận thay thế trùng |
| Nghĩa vụ làm tiên quyết | Đã xác nhận đáp ứng CSDL210 và muốn học PT300 | Thỏa thành phần tiên quyết CSDL210 theo chính sách; vẫn kiểm tra điều kiện khác của PT300 |

Ma trận cần được chạy theo từng chương trình áp dụng thực tế, không chỉ một sinh viên mẫu của chương trình mới nhất.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi mọi CSDL210 thành DL220 trong danh mục và hồ sơ cũ | Nhầm thay thế nghĩa vụ với đổi mã; làm mất bằng chứng thực học và áp sai cho chương trình khác | Sai: sửa mã kết quả cũ. Đúng: giữ CSDL210 và DL220 riêng, tạo quan hệ đáp ứng cho CT-CNTT-K23-v2 kèm phiên bản quyết định |
| Cứ thấy DL220 trong danh mục là báo sinh viên có thể học | Bỏ qua lớp mở, tiên quyết và lịch; phương án trên giấy không giúp sinh viên hoàn thành | Đối chiếu lớp đúng kỳ, phiên bản, LT100 và lịch từng sinh viên; với Minh, báo khoảng xung đột DL220-01 trước khi gợi ý kiểm tra lớp 02 |
| Hai sinh viên cùng đủ điều kiện đều được xác nhận suất cuối | Nhầm quyền đăng ký với quyền giữ chỗ; vượt chỉ tiêu và có thể phát sinh thu trùng khi gửi lại | Xác lập đúng một kết quả giữ suất tại mốc xác nhận, trả hết suất/chờ cho người còn lại; cùng yêu cầu gửi lại trả kết quả cũ |
| Đưa danh sách chờ vào số đã đăng ký và tự chuyển khi có chỗ | Bỏ qua biến động lịch, tải học và thời hạn phản hồi; sinh viên có thể bị ghi danh sai điều kiện | Tách trạng thái chờ, quy định rõ tác động phí/tải học; đến lượt phải kiểm tra lại theo chính sách rồi mới xác nhận |
| Cộng 4 tín chỉ DL220 và 3 tín chỉ CSDL210 từ cùng kết quả | Nhầm khối lượng học với tín chỉ đáp ứng; tổng tích lũy sai, xét tốt nghiệp sai | Đúng ở An Phú: thực học 4, đáp ứng nghĩa vụ 3, tự chọn tăng thêm 0; điểm DL220 chỉ đóng góp một lần theo HV-AP-2027.1 |
| Loại mọi kết quả cũ khi quyết định hết thời hạn nhận đăng ký mới | Dùng ngày xét thay mốc đăng ký và bỏ điều khoản chuyển tiếp; bắt sinh viên học lại không đúng căn cứ | Kiểm tra kỳ của lần đăng ký cùng điều khoản bảo lưu quyền sử dụng; chặn đăng ký mới ngoài kỳ nhưng vẫn xét kết quả hợp lệ cũ |
| Tự suy từ công nhận DL220 sang hoàn thành CSDL210 hoặc đoán trước kết quả phúc khảo | Nhầm hai quyền khác nhau và dùng bằng chứng chưa đủ; kết luận tiến độ không giải thích được | Giữ hồ sơ chờ căn cứ: cần quyền sử dụng nguồn công nhận, hoặc kết quả đạt đã chốt sau phúc khảo; không tạo kết luận đạt tạm khi chính sách không cho phép |

## Bài thực hành

Dùng đúng dữ kiện An Phú ở mục 5. Năm bài là các nhánh độc lập, không cộng dồn kết quả đăng ký hoặc thay đổi lịch từ bài này sang bài khác. Trình tự đi từ áp dụng quy tắc đến xử lý biên và thiết kế hồ sơ.

### Bài 1. Tín chỉ và điều khoản chuyển tiếp (nhánh C)

Lan đăng ký hợp lệ ở HK2 năm học 2027–2028, kết quả đạt DL220 đã chốt. Việc xét hoàn thành chương trình diễn ra ở năm học 2028–2029. Quyết định không còn tiếp nhận đăng ký mới. Có phải yêu cầu Lan học lại theo phương án mới không? Lan được cộng bao nhiêu tín chỉ để đáp ứng yêu cầu CSDL210 và bao nhiêu tín chỉ vào nhóm tự chọn từ phần chênh lệch?

**Đầu ra:** bảng gồm quyết định dùng/không dùng kết quả, điều khoản căn cứ, tín chỉ thực học, tín chỉ đáp ứng và tín chỉ tự chọn tăng thêm; viết thêm nhãn hiển thị trên hồ sơ tiến độ.

### Bài 2. Kiểm tra lại khi đến lượt chờ (nhánh B)

Minh được đưa vào danh sách chờ DL220-02. Trước khi có suất, Minh đăng ký thêm một lớp khác học thứ Hai 15:00–17:00. Khi đến lượt, hệ thống có được tự xác nhận đăng ký DL220-02 không?

**Đầu ra:** xác định chính xác ngày và khoảng trùng lịch; viết thông báo lý do chưa xác nhận và liệt kê các bước xử lý cần căn cứ chính sách nhận suất. Không tự đặt thời hạn hoặc tự hủy lớp đang học.

### Bài 3. Tranh suất cuối và yêu cầu gửi lại (nhánh A)

Lan và Huy cùng đủ điều kiện, cùng đăng ký DL220-01 còn một suất. Cơ sở chưa có quy định ưu tiên sinh viên cần học lại. Có thể cho Huy vượt chỉ tiêu vì CSDL210 đã ngừng mở không? Cần phân biệt những trạng thái nào của kết quả đăng ký?

**Đầu ra:** hai tiêu chí Given–When–Then: một tiêu chí cho kết quả của hai yêu cầu đồng thời, một tiêu chí cho việc người đã nhận kết quả gửi lại cùng yêu cầu. Nêu điều gì chưa đủ dữ kiện để kết luận, thay vì tự chọn người thắng.

### Bài 4. Học lại và phúc khảo (nhánh D)

Huy có một lần học CSDL210 chưa đạt, sau đó học DL220 nhưng điểm đang ở trạng thái chờ phúc khảo. Người vận hành đề nghị xóa kết quả CSDL210 và đánh dấu CSDL210 đã đạt để kịp xét tiến độ. Những thao tác nào không phù hợp, và hồ sơ cần chờ điều gì?

**Đầu ra:** bảng hành động bị chặn, lý do và điều kiện cho phép bước tiếp theo; mô tả thêm trình tự xét lại khi kết quả DL220 mới được chốt đạt, bao gồm kết luận nghĩa vụ, điểm trung bình và các hồ sơ phụ thuộc.

### Bài 5. Thiết kế quyết định cho nguồn công nhận (nhánh E)

Một sinh viên K23 được công nhận kết quả bên ngoài tương ứng DL220. Quyết định công nhận không nói đến CSDL210; QD-TT-27-05 không quy định việc dùng kết quả công nhận. Có đủ căn cứ xác nhận hoàn thành nghĩa vụ CSDL210 không?

**Đầu ra:** kết luận hiện tại và bộ trường tối thiểu của căn cứ bổ sung cần được cấp có thẩm quyền quyết định; viết một tiêu chí chấp nhận khi có căn cứ hợp lệ và một tiêu chí khi vẫn thiếu. Không tự cấp quyền thay thế thay cho cơ sở.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1 (C):** Không chỉ vì quyết định hết thời hạn đăng ký mà bắt học lại. Điều khoản đã cho phép tiếp tục sử dụng kết quả từ lần đăng ký hợp lệ. Bảng kết quả: được dùng kết quả; căn cứ QD-TT-27-05-v1 và HV-AP-2027.1; thực học 4 tín chỉ; đáp ứng CSDL210 3 tín chỉ; tự chọn tăng thêm 0. Nhãn phù hợp là “CSDL210 được đáp ứng bằng DL220”, không phải “đã học CSDL210”, vì lịch sử thực tế vẫn là DL220.
2. **Bài 2 (B):** Không được chuyển thẳng thành đăng ký khi đã có xung đột. Minh trùng lịch 15:00–16:00 thứ Hai. Thông báo mẫu: “Chưa thể xác nhận DL220-02: trùng lớp đang đăng ký vào thứ Hai 15:00–16:00. Vui lòng xử lý xung đột theo quy trình nhận suất.” Cần xác định thời hạn phản hồi, quyền giữ vị trí chờ, cách xử lý từ chối/hết hạn và kiểm tra lại điều kiện theo chính sách. Không tự hủy lớp khác, vì vị trí chờ chưa trao quyền thay đổi lịch của sinh viên.
3. **Bài 3 (A):** Không có căn cứ vượt chỉ tiêu hoặc tự đặt ưu tiên. Tiêu chí thứ nhất: **Given** hai yêu cầu hợp lệ tranh đúng một suất, **When** xử lý xác nhận theo cơ chế phân bổ đã duyệt, **Then** chỉ một lần đăng ký giữ suất, yêu cầu kia nhận hết suất/chờ theo chính sách. Tiêu chí thứ hai: **Given** một yêu cầu đã có kết quả, **When** gửi lại cùng yêu cầu, **Then** trả kết quả ấy, không thêm đăng ký, suất hay khoản thu. Tách đang xử lý, đã xác nhận, hết suất/bị từ chối và đang chờ. Chưa thể khẳng định Lan hay Huy thắng vì đề không cho thứ tự hoặc cơ chế phân bổ cụ thể; cùng đủ điều kiện không đồng nghĩa cùng có suất.
4. **Bài 4 (D):** Chặn xóa lịch sử CSDL210 vì đó là lần học thật; chặn đánh dấu đạt khi chưa có kết quả nguồn phù hợp vì An Phú yêu cầu đạt đã chốt. Hồ sơ chờ kết quả xử lý phúc khảo và chốt hợp lệ. Nếu phiên bản mới của kết quả DL220 đã chốt đạt, tạo/cập nhật kết luận đáp ứng CSDL210 gắn nguồn và căn cứ, giữ kết luận cũ cùng lý do thay đổi; áp dụng cách thay đóng góp CSDL210 chưa đạt bằng DL220 một lần theo HV-AP-2027.1. Sau đó phát hiện và xét lại phụ thuộc tiên quyết, tiến độ, xét tốt nghiệp theo thẩm quyền, không tự hủy hồ sơ đã chốt.
5. **Bài 5 (E):** Chưa đủ. Công nhận tương ứng DL220 và cho phép dùng kết quả đó thay CSDL210 là hai quyền khác nhau, không suy diễn qua hai quan hệ. Căn cứ bổ sung cần chỉ rõ cơ sở, người có thẩm quyền, mã/phiên bản quyết định, sinh viên hoặc phạm vi khóa/chương trình, DL220 phiên bản nào và nguồn công nhận nào được dùng, nghĩa vụ CSDL210 được đáp ứng, hiệu lực, cách tính tín chỉ/điểm và giới hạn sử dụng trùng. Tiêu chí đạt: **Given** có quyền sử dụng nguồn công nhận hợp lệ và các điều kiện đều được kiểm chứng, **When** xét REQ-CSDL210, **Then** tạo kết luận có liên kết cả quyết định công nhận và căn cứ thay thế. Tiêu chí thiếu: **Given** chưa có quyền dùng tiếp, **When** xét cùng nghĩa vụ, **Then** giữ chưa xác nhận và nêu căn cứ còn thiếu, không tự tạo tín chỉ.

</details>

## Câu hỏi tự kiểm tra

1. Sinh viên có được coi là “đăng ký quan hệ thay thế” không? Lần thi khác lần đăng ký thế nào trong bài toán này?
2. Vì sao DL220 thay được CSDL210 không chứng minh được quan hệ chiều ngược lại hoặc một chuỗi thay thế qua học phần thứ ba?
3. Quyết định cho phép DL220A **và** TH220B khác quyết định cho phép DL220 **hoặc** tổ hợp DL220A + TH220B thế nào? Khi nào kết luận nghĩa vụ đã hoàn thành?
4. Vì sao cần tách ngày nhập quyết định, kỳ được nhận đăng ký và thời điểm xét tiến độ?
5. Một kết luận đã đáp ứng CSDL210 có đồng nghĩa được đăng ký PT300 và đủ điều kiện tốt nghiệp ngay không?
6. Nếu kết quả nguồn đã dùng bị điều chỉnh hoặc thu hồi sau khi hồ sơ tốt nghiệp đã chốt, vì sao không nên chỉ ghi đè ô “đã đạt” rồi tính lại mọi thứ tự động?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Sinh viên đăng ký lớp cụ thể của học phần thực học trong một kỳ; quan hệ thay thế là căn cứ dùng kết quả cho nghĩa vụ cũ. Một lần đăng ký có quá trình học và có thể nhiều lần thi theo quy định, còn một lần thi chỉ là sự kiện đánh giá, không tự tạo đăng ký học lại hoặc kết quả học phần đạt.
2. Vì ánh xạ được duyệt có phạm vi và chiều riêng, dựa trên chuẩn đầu ra, phiên bản và chương trình cụ thể. Đảo chiều hoặc nối chuỗi có thể làm mất một điều kiện; chỉ dùng nếu chính sách có quy định kiểm chứng hoặc có phê duyệt ánh xạ cuối cùng.
3. Với AND, phải có đủ cả hai kết quả đạt cùng các điều kiện bổ sung trước khi kết luận. Với OR, đạt trọn một phương án được phê duyệt là đủ cho phần yêu cầu ấy; không trộn những phần chưa hoàn chỉnh của các phương án để tự suy ra đạt, vì không có căn cứ bảo đảm chuẩn đầu ra.
4. Ngày nhập là sự kiện quản trị dữ liệu; kỳ tiếp nhận quyết định quyền đăng ký; mốc xét tiến độ quyết định việc sử dụng kết quả theo điều khoản chuyển tiếp. Gộp ba mốc làm một dễ từ chối kết quả học hợp lệ hoặc hợp thức hóa đăng ký ngoài thời hạn.
5. Không. Ở An Phú, kết luận hợp lệ chỉ thỏa thành phần tiên quyết CSDL210 của PT300 trong chương trình đã nêu; vẫn phải xét điều kiện khác, lịch, tải và suất. Tốt nghiệp còn nhiều yêu cầu của chương trình và chính sách, không thể suy từ một nghĩa vụ đã hoàn thành.
6. Vì kết luận cũ, quyết định tốt nghiệp và các quyền đã phát sinh cần được truy vết, không được âm thầm thay đổi. Phải giữ phiên bản kết quả và lịch sử kết luận, phát hiện phụ thuộc, chuyển hồ sơ cho luồng xem xét đúng thẩm quyền; phát hiện thay đổi không tự trao quyền hủy quyết định đã ban hành.

</details>

## Checklist nghiệm thu

- [ ] Truy được học phần cũ, phiên bản và nghĩa vụ trong đúng chương trình áp dụng cho từng khóa, không dùng chương trình mới nhất thay mặc định.
- [ ] Quyết định thay thế có cơ sở, thẩm quyền, mã/phiên bản, chiều quan hệ và danh sách học phần/phiên bản được dùng rõ ràng.
- [ ] Mỗi phương án nhiều học phần nêu rõ AND/OR, điều kiện đạt và bằng chứng bổ sung; không suy diễn đối xứng hoặc bắc cầu.
- [ ] Tách kỳ tiếp nhận đăng ký, mốc xét kết quả và điều khoản chuyển tiếp; kiểm được cả đăng ký ngoài hạn và xét sau hạn.
- [ ] Có lớp mở khả thi và kiểm lại tiên quyết, trùng lịch, tải học cùng điều kiện học lại/tài chính tại mốc chính sách yêu cầu.
- [ ] Ca tranh suất cuối chỉ tạo đúng một đăng ký giữ suất; gửi lại cùng yêu cầu không thêm đăng ký, suất hoặc khoản thu trùng.
- [ ] Danh sách chờ có trạng thái riêng, thời hạn/quy tắc phản hồi và bước kiểm lại điều kiện khi đến lượt; không coi đang chờ là đã học.
- [ ] Lần đăng ký, các lần thi và kết quả thực tế vẫn thuộc học phần đã học; không thay mã hoặc xóa lịch sử để làm khớp chương trình.
- [ ] Kết luận đáp ứng gắn kết quả hợp lệ, quyết định và chính sách có phiên bản; kiểm được tác động khi phúc khảo, điều chỉnh hoặc thu hồi nguồn.
- [ ] Phân biệt tín chỉ thực học, tín chỉ đáp ứng, trọng số điểm và khối lượng tính phí; ca An Phú không cộng trùng hoặc tự dùng 1 tín chỉ dư.
- [ ] Nguồn công nhận tín chỉ chỉ đi qua quan hệ thay thế khi có quyền sử dụng rõ; hồ sơ thiếu căn cứ không được xác nhận đạt.
- [ ] Xét tiên quyết và tốt nghiệp còn kiểm mọi điều kiện khác; thay đổi hồ sơ đã chốt đi qua thẩm quyền và giữ lịch sử quyết định.

## Chốt lại cách phân tích

Một phương án thay thế vận hành được khi trả lời đủ ba tầng:

1. **Quyền được sử dụng:** đúng cơ sở, đúng sinh viên, đúng chương trình, đúng phiên bản học phần và chính sách.
2. **Khả năng hoàn thành thực tế:** có lớp, qua tiên quyết, không trùng lịch, có suất hoặc cơ chế chờ minh bạch.
3. **Kết luận có thể giải thích:** giữ lần học và lần thi thực tế, có kết quả nguồn hợp lệ, tính tín chỉ/điểm/chi phí đúng quy tắc, truy được căn cứ khi xét tiến độ và tốt nghiệp.

Học phần cũ ngừng mở là thay đổi của kế hoạch cung cấp đào tạo. Nó không tự thay đổi chương trình của sinh viên và cũng không tự hoàn thành nghĩa vụ học tập. Phân tích tốt phải nối được ba phần: **nghĩa vụ còn thiếu, con đường học được phép và bằng chứng hoàn thành**.

## Tài liệu tham khảo

1. **European Commission, ECTS Users’ Guide 2015**, mục 3.4–3.5, 4.2.3, 5.2 và 7.1–7.3. Tra cứu mối liên hệ giữa chuẩn đầu ra, khối lượng, cấp/công nhận tín chỉ và bộ tài liệu danh mục học phần, thỏa thuận học tập, bảng kết quả dùng làm bằng chứng. [Bản chính thức](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf).
2. **UNSW Sydney, Changing your enrolment or program**, phần Enrolment requests. Tra cứu cách một cơ sở tách yêu cầu thay thế học phần khỏi công nhận tín chỉ, miễn điều kiện tiên quyết, xử lý trùng lịch và lớp hết chỗ; hữu ích khi xác định các quyền không được gộp thành một cờ “được thay thế”. [Trang chính thức](https://www.unsw.edu.au/student/managing-your-studies/essentials/changing-your-enrolment).
3. **University of California San Francisco, Office of the Registrar, Petition for Substitution of Course**. Tra cứu một quy trình thay thế có phạm vi theo trường/chương trình và hồ sơ đề nghị gửi đơn vị quản lý học vụ, thay vì mặc định mọi chương trình đều cho phép. [Trang chính thức](https://registrar.ucsf.edu/student-records/substitution).

Các nguồn trên phục vụ đối chiếu khái niệm và cách tổ chức quy trình, không phải quy định của An Phú hoặc quy tắc chung cho cơ sở đào tạo Việt Nam. Khi triển khai phải tra quy chế, quyết định thay thế, biểu phí và phiên bản văn bản pháp lý thực sự áp dụng cho cơ sở, khóa và thời điểm đang xét; các mã HV-AP-2027.1 và QD-TT-27-05 trong bài vẫn chỉ là dữ kiện giả định.
