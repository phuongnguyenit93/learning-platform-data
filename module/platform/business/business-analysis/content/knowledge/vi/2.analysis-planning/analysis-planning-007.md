# Xác định tiêu chí chất lượng và mức độ chi tiết của tài liệu

Tài liệu BA có chất lượng khi giúp đúng người hiểu, quyết định hoặc thực hiện đúng công việc cần làm. Độ dài, số sơ đồ và hình thức trình bày chỉ hỗ trợ mục đích đó. Một tài liệu ngắn có thể đủ cho quyết định phạm vi; cùng tài liệu ấy có thể chưa đủ để phát triển, kiểm thử hoặc vận hành một quy tắc quan trọng.

Trong chương Lập kế hoạch phân tích của module BUSINESS_ANALYSIS, bài này hướng dẫn xác định tiêu chí chất lượng trước khi viết và chọn mức chi tiết theo người sử dụng. Những nguyên tắc này áp dụng cho kết quả khảo sát, BPMN, DMN, đặc tả, tiêu chí nghiệm thu, tài liệu đối soát SQL, phân tích phương án và kế hoạch đánh giá giá trị.

Sau bài học, bạn có thể:

- Chuyển nhận xét chung như “tài liệu phải rõ và đủ” thành tiêu chí có thể kiểm tra.
- Chọn mức chi tiết theo mục đích, độ chưa chắc chắn, mức tác động và cách bàn giao.
- Phân biệt dữ kiện, giả định, quyết định và câu hỏi chưa giải đáp.
- Rà soát một đặc tả bằng các trường hợp cụ thể và ghi nhận điều kiện chấp nhận.

## 1. Chất lượng phải gắn với mục đích sử dụng

Trước khi chọn mẫu hoặc bắt đầu viết, cần trả lời:

1. Ai sẽ sử dụng tài liệu?
2. Họ cần quyết định hoặc thực hiện việc gì?
3. Nếu hiểu sai, hậu quả là gì?
4. Họ đã có kiến thức và nguồn tham chiếu nào?
5. Tài liệu cần sẵn sàng cho bản nháp, rà soát, triển khai hay vận hành?

Ví dụ, người quyết định phạm vi cần thấy mục tiêu, ranh giới, phương án và điều chưa biết. Người kiểm thử cần xác định được điều kiện đầu vào và kết quả mong muốn. Người vận hành cần nhận biết trạng thái, trách nhiệm xử lý và đường đi khi có ngoại lệ.

Các nhóm có thể dùng chung một kho nội dung với nhiều góc nhìn. Không nhất thiết tạo nhiều bản sao chỉ vì có nhiều đối tượng đọc; các bản sao không được kiểm soát dễ gây mâu thuẫn.

### Chất lượng của bản nháp khác điều kiện sẵn sàng triển khai

Bản nháp có thể chứa câu hỏi mở nếu chúng được đánh dấu rõ. Khi dùng để phát triển, các câu hỏi ảnh hưởng trực tiếp đến hành vi cần được giải quyết hoặc có quyết định giới hạn phần triển khai.

Viết “chưa xác nhận danh mục chứng từ” là thông tin trung thực. Viết như thể danh mục đã thống nhất trong khi thực tế chưa có là lỗi nội dung. Mức hoàn thiện phải thể hiện đúng trạng thái hiểu biết.

## 2. Bộ tiêu chí chất lượng cốt lõi

| Tiêu chí | Ý nghĩa thực tế | Cách kiểm tra |
|---|---|---|
| Đúng | Phản ánh đúng nhu cầu, quy tắc và quyết định có thẩm quyền | Đối chiếu nguồn, người xác nhận và ví dụ nghiệp vụ |
| Đủ cho mục đích | Bao phủ nội dung cần để thực hiện quyết định hoặc công việc trong phạm vi | So với phạm vi, câu hỏi phân tích, các nhánh và tình huống quan trọng |
| Rõ nghĩa | Người sử dụng xác định được cùng một cách hiểu | Yêu cầu người đọc diễn giải hoặc xác định kết quả cho cùng tình huống |
| Nhất quán | Không mâu thuẫn giữa văn bản, sơ đồ, bảng quy tắc, ví dụ và thuật ngữ | Kiểm tra cùng một quy tắc xuất hiện ở các sản phẩm liên quan |
| Có thể kiểm chứng | Có căn cứ để xác nhận hành vi hoặc kết quả đạt yêu cầu | Nêu đầu vào, điều kiện và bằng chứng đầu ra; tránh các từ không có định nghĩa đo |
| Có thể truy vết | Biết nội dung đến từ đâu, phục vụ mục tiêu nào và liên quan tới gì | Gắn mã ổn định hoặc liên kết với nhu cầu, quy tắc, quyết định và ca kiểm tra |
| Khả thi | Có khả năng thực hiện trong các điều kiện đã thống nhất | Rà soát với người hiểu nghiệp vụ, dữ liệu, công nghệ và vận hành |
| Cần thiết và phù hợp phạm vi | Có lý do tồn tại trong sản phẩm bàn giao | Xác định người dùng, nhu cầu hoặc quyết định được phục vụ |
| Dễ sử dụng và duy trì | Người đọc tìm được nội dung cần thiết và cập nhật không tạo mâu thuẫn | Kiểm tra cấu trúc, thuật ngữ, liên kết, phiên bản và nguồn quy tắc chính |

Không thể xác nhận tất cả tiêu chí chỉ bằng cách đọc câu chữ. Tính đúng cần nguồn nghiệp vụ; tính khả thi cần người thực hiện; tính đủ cần ranh giới rõ. Người viết tự kiểm tra là cần thiết nhưng không thay thế các góc nhìn này.

### Chuyển tiêu chí chung thành điều kiện cụ thể

Thay vì “tài liệu quy tắc đầy đủ”, có thể yêu cầu:

- Mỗi quy tắc có điều kiện áp dụng và kết quả.
- Các trường hợp số tiền sai, thiếu chứng từ, dưới ngưỡng và đúng ngưỡng đều có kết quả xác định.
- Không có cùng một điều kiện mà văn bản và bảng quyết định đưa ra hai cấp duyệt khác nhau.
- Mỗi câu hỏi còn mở có người phụ trách và ảnh hưởng tới bước tiếp theo.

Thay vì “tài liệu dễ hiểu”, có thể kiểm tra người phát triển và người kiểm thử có độc lập xác định cùng kết quả cho các ví dụ cốt lõi không. Một bản đẹp nhưng hai người diễn giải khác nhau chưa đạt mục tiêu này.

## 3. Chọn mức độ chi tiết theo công việc tiếp theo

### 3.1. Những yếu tố làm tăng nhu cầu chi tiết

- Có điều kiện biên hoặc điều kiện tiên quyết dễ bị bỏ qua.
- Sai sót ảnh hưởng đến tiền, thẩm quyền, thông tin quan trọng hoặc nhiều nhóm vận hành.
- Nhiều vai trò hoặc hệ thống tham gia, đặc biệt khi bàn giao không đồng thời.
- Thuật ngữ chưa thống nhất hoặc có ngoại lệ gây tranh luận.
- Nhóm thực hiện ít cơ hội hỏi trực tiếp người nắm nghiệp vụ.
- Yêu cầu cần dùng lại để nghiệm thu, đối soát hoặc duy trì về sau.

Chi tiết nên tập trung vào phần dễ hiểu sai và ảnh hưởng lớn. Không cần mô tả dài những điều đã có một nguồn tham chiếu rõ, ổn định và dùng được với người đọc.

### 3.2. Những mức chi tiết thường gặp

| Mục đích sử dụng | Nội dung tối thiểu cần có | Nội dung có thể chưa cần |
|---|---|---|
| Quyết định có tiếp tục phân tích không | Vấn đề, bên chịu tác động, phạm vi sơ bộ, bằng chứng ban đầu và điều chưa biết | Mọi trường dữ liệu hoặc mọi thao tác giao diện |
| Thống nhất hướng và phạm vi | Luồng chính, ranh giới, vai trò, quy tắc quan trọng, phương án và đánh đổi | Chi tiết triển khai chưa ảnh hưởng lựa chọn |
| Phát triển và kiểm thử | Điều kiện, dữ liệu, trạng thái, kết quả, ngoại lệ trong phạm vi và tiêu chí nghiệm thu | Thiết kế kỹ thuật nội bộ không thuộc trách nhiệm hoặc quyết định BA |
| Vận hành và đối soát | Trách nhiệm, nguồn dữ liệu, dấu vết, cách xử lý sai lệch và thông tin cần tra cứu | Lịch sử mọi bản nháp không phục vụ công việc hiện tại |

Đây là các góc sử dụng, không phải thang điểm bắt buộc mà mọi tài liệu phải đi hết. Một sáng kiến có thể duy trì nội dung ở nhiều mức đồng thời, với liên kết giữa phần tổng quan và phần chi tiết.

### 3.3. Tăng chi tiết đúng chỗ

Phát biểu “hệ thống xử lý số tiền hợp lệ” cần được làm rõ vì kết quả có thể khác nhau với 0, số âm, số có phần thập phân hoặc giá trị thiếu.

Ngược lại, chưa cần quyết định màu nút nếu câu hỏi hiện tại là cấp nào có thẩm quyền duyệt. Một nguyên mẫu có thể dùng để kiểm tra cách tương tác sau đó, khi mục đích phân tích yêu cầu.

Không dùng số trang làm ngưỡng chất lượng. Cũng không lấy lý do “linh hoạt” để để trống các điều kiện mà người thực hiện buộc phải tự đoán.

## 4. Ví dụ: nâng chất lượng đặc tả phiếu đề nghị chi

### 4.1. Dữ kiện nghiệp vụ đã cho

Bài sử dụng các quy tắc giả lập bắt buộc:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.**
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng**, thuộc trưởng bộ phận.
4. Phiếu hợp lệ và đủ chứng từ, **từ 20.000.000 đồng**, thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các nội dung chưa có gồm danh mục chứng từ, vai trò kiểm tra, thời hạn xử lý, quy tắc ủy quyền và công cụ triển khai. Phải đánh dấu để khảo sát; không tự điền vào như quyết định đã được xác nhận.

### 4.2. Đặc tả mơ hồ

> Hệ thống tự động gửi phiếu hợp lệ tới người quản lý thích hợp. Phiếu dưới 20 triệu gửi trưởng bộ phận, còn lại gửi giám đốc. Nếu thiếu giấy tờ thì yêu cầu bổ sung. Quy trình phải nhanh và hạn chế sai sót.

Đoạn này có nhiều điểm chưa đạt:

- “Hợp lệ” chưa có định nghĩa kiểm tra.
- “Còn lại” có thể bị hiểu bao gồm số tiền âm, thiếu hoặc có phần thập phân.
- Chưa thể hiện thiếu chứng từ được xử lý trước chọn cấp.
- “Người quản lý thích hợp” chưa nói rõ cấp nghiệp vụ và cách nhận diện người đảm nhiệm vai trò.
- “Nhanh” và “hạn chế sai sót” chưa có định nghĩa đo hoặc mức mục tiêu.
- Chưa phân biệt quy tắc đã biết với chi tiết còn cần xác nhận.

Không thể khắc phục chỉ bằng cách đổi câu chữ cho trôi chảy. Cần làm rõ nội dung và cách kiểm chứng.

### 4.3. Cách diễn đạt có cấu trúc hơn

| Mã | Nội dung nghiệp vụ |
|---|---|
| BR-01 | Khi tiếp nhận, kiểm tra số tiền tính bằng đồng là số nguyên dương trước các bước xác định chứng từ và cấp duyệt |
| BR-02 | Nếu số tiền không đáp ứng BR-01, phiếu chưa đủ điều kiện chuyển duyệt; không xác định cấp từ giá trị không hợp lệ |
| BR-03 | Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung và chưa chọn cấp duyệt |
| BR-04 | Nếu số tiền hợp lệ, đủ chứng từ và dưới 20.000.000 đồng, cấp duyệt là trưởng bộ phận |
| BR-05 | Nếu số tiền hợp lệ, đủ chứng từ và từ 20.000.000 đồng trở lên, cấp duyệt là giám đốc |

Bộ quy tắc này rõ hơn nhưng chưa phải toàn bộ đặc tả triển khai. Còn phải làm rõ cách báo lỗi, thao tác sửa và gửi lại, nguồn danh mục chứng từ, cách xác định người giữ chức danh và các dữ liệu phải lưu. Những nội dung đó có thể được bổ sung ở mức chi tiết tiếp theo theo phạm vi đã thống nhất.

Nếu giao tiếp kỹ thuật dùng chuỗi ký tự để truyền số tiền, cần định nghĩa cách kiểm tra và chuyển đổi trong giao diện dữ liệu. Không tự suy ra định dạng truyền hoặc cách làm tròn từ quy tắc nghiệp vụ “số nguyên dương”. Đặc biệt, không làm tròn ngầm một giá trị sai rồi coi nó là hợp lệ.

### 4.4. Thêm ví dụ để kiểm tra nghĩa

| Số tiền, đồng | Đủ chứng từ | Kết quả mong muốn |
|---:|---|---|
| 0 | Có | Không phải số nguyên dương; chưa chuyển duyệt |
| -100 | Có | Không hợp lệ; chưa chuyển duyệt |
| 20.000.000,5 | Có | Có phần thập phân; không hợp lệ, chưa chuyển duyệt |
| 19.999.999 | Có | Trưởng bộ phận |
| 20.000.000 | Có | Giám đốc |
| 25.000.000 | Không | Trả lại bổ sung trước khi chọn cấp |

Dấu phẩy trong 20.000.000,5 là dấu thập phân. Trường hợp thiếu số tiền cũng không vượt qua kiểm tra số nguyên dương và cần được bổ sung vào bộ nghiệm thu phù hợp.

Các ví dụ giúp kiểm tra ngưỡng và thứ tự, nhưng không thay thế quy tắc tổng quát. Người đọc cần hiểu vì sao kết quả đúng, không chỉ ghi nhớ sáu dòng mẫu.

## 5. Giữ nhất quán giữa các loại tài liệu

Một quy tắc có thể xuất hiện ở văn bản, BPMN, bảng quyết định, yêu cầu và ca nghiệm thu. Cần xác định nơi giữ nội dung chính cùng quan hệ tham chiếu; hạn chế chép lại nguyên văn ở nhiều chỗ rồi cập nhật không đồng bộ.

| Sản phẩm | Cần kiểm tra về chất lượng | Ví dụ sai cần phát hiện |
|---|---|---|
| Mô hình BPMN | Luồng, vai trò, điều kiện, nhánh quay lại và ý nghĩa nghiệp vụ | Đi thẳng từ thiếu chứng từ đến chọn giám đốc |
| Bảng quyết định hoặc DMN | Đầu vào, kiểu dữ liệu, điều kiện tiên quyết, phạm vi các dòng và kết quả | Dòng “còn lại” nhận cả số tiền không hợp lệ |
| Đặc tả yêu cầu | Điều kiện, hành vi, dữ liệu và liên hệ với quy tắc | Gọi cùng một trạng thái bằng hai tên mang nghĩa khác nhau |
| Tiêu chí nghiệm thu | Đầu vào và kết quả quan sát được | Chỉ kiểm tra thông báo, không kiểm tra phiếu đã bị giao cấp hay chưa |
| Tài liệu đo lường | Công thức, đơn vị đếm, tập đo, mốc thời gian, nguồn và cách xử lý dữ liệu thiếu | Gọi thời gian từ nộp đến hoàn tất là thời gian chờ tại cấp duyệt |

Đúng ký pháp là một phần chất lượng của mô hình, không bảo đảm nội dung đã đúng. Một sơ đồ BPMN có thể hợp lệ về hình thức mà vẫn thể hiện sai quy tắc. Một bảng quyết định có thể dễ đọc nhưng chưa xử lý được dữ liệu sai kiểu.

### Thay đổi phải được kiểm tra theo quan hệ

Nếu ngưỡng tiền thay đổi trong một tình huống thực tế, không chỉ sửa một câu. Cần xem lại quy tắc, bảng quyết định, ví dụ biên, tiêu chí nghiệm thu và cách đối chiếu cấp chuẩn theo thời gian.

Trong bài này ngưỡng vẫn là 20.000.000 đồng. Ví dụ về thay đổi chỉ nhằm chỉ ra cách duy trì tài liệu, không tạo thêm một quy tắc mới.

## 6. Chất lượng tài liệu đo lường và đối soát

Để đo thời gian chờ và tỷ lệ sai cấp, một câu “làm báo cáo theo dõi” chưa đủ. Người viết truy vấn và người sử dụng báo cáo cần cùng hiểu đại lượng được đo.

Một định nghĩa làm việc của bài tập:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải được báo riêng tuổi chờ đến thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa được giao không thuộc mẫu số của tỷ lệ trên. Khi mẫu số bằng 0, kết quả là chưa có dữ liệu để tính, không mặc định 0%.

Đặc tả đủ cho người đối soát cần trả lời:

| Nội dung | Câu hỏi chất lượng |
|---|---|
| Đơn vị dòng | Một dòng là một phiếu, một lượt giao hay một sự kiện? |
| Khóa nhận diện | Dùng mã nào để tránh đếm lại khi bản tin hoặc bản ghi trùng? |
| Mốc thời gian | Thời điểm thuộc nguồn nào, múi giờ nào và có thể thiếu không? |
| Cấp chuẩn | Suy ra từ quy tắc nào, với dữ kiện của thời điểm nào? |
| Phạm vi đo | Kỳ nào, nhóm phiếu nào, trạng thái nào được đưa vào? |
| Dữ liệu thiếu | Khi chưa có sự kiện hoặc kết quả cuối, báo như thế nào? |
| Kiểm tra kết quả | Có dữ liệu mẫu và phép tính đối chiếu không? |

Một truy vấn SQL chạy thành công chưa chứng minh chỉ số đúng. Có thể truy vấn đếm các lần giao trong khi người đọc tưởng đang đếm số phiếu, hoặc phép nối làm nhân số dòng. Tài liệu phải giúp người thực hiện nhận ra các điều kiện đó.

Không đưa một mức mục tiêu như “dưới 5 phút” hoặc “sai cấp dưới 1%” vào đặc tả như thể đã được thống nhất. Đề bài chưa cung cấp dữ liệu nền và mức chấp nhận; cần xác nhận riêng với người có thẩm quyền.

## 7. Tổ chức rà soát theo vai trò và mục đích

### 7.1. Kết hợp các cách kiểm tra

- **Tự kiểm tra:** thuật ngữ, cấu trúc, nguồn tham chiếu, mã và tính nhất quán cơ bản.
- **Đi qua tình huống:** lấy một phiếu cụ thể, lần theo điều kiện và yêu cầu người đọc xác định kết quả.
- **Rà soát nghiệp vụ:** kiểm tra nội dung với người hiểu và có quyền xác nhận quy tắc.
- **Rà soát khả thi:** kiểm tra dữ liệu, tích hợp và cách vận hành với người thực hiện liên quan.
- **Rà soát khả năng kiểm chứng:** để người kiểm thử hoặc đối soát xác định bằng chứng cần thu thập.

Không nhất thiết tổ chức năm cuộc họp riêng. Có thể kết hợp theo phạm vi và số người, nhưng không bỏ mất góc nhìn quan trọng.

### 7.2. Ghi nhận phát hiện để xử lý được

Một phát hiện hữu ích cần chỉ ra vị trí, nội dung chưa đạt, tiêu chí liên quan và tác động. Ví dụ:

> BR-05 trong văn bản ghi “từ 20 triệu”, nhưng bảng quyết định ghi “trên 20 triệu”. Điều này làm phiếu đúng 20 triệu không có kết quả nhất quán. Cần thống nhất theo dữ kiện đã cho là giám đốc duyệt từ 20 triệu đồng.

Nhận xét “đoạn này chưa rõ” chưa đủ giúp người viết sửa đúng. Ngược lại, không cần buộc mọi góp ý hình thức vào một thủ tục nặng. Ưu tiên vấn đề làm sai hành vi, thiếu kết quả hoặc gây mâu thuẫn trước các điều chỉnh trình bày.

### 7.3. Quy định điều kiện chấp nhận tài liệu

Một bộ điều kiện phù hợp cho đặc tả mẫu có thể là:

1. Tất cả quy tắc cốt lõi đã cho được thể hiện nhất quán.
2. Các ví dụ trọng yếu có kết quả duy nhất và đúng thứ tự kiểm tra.
3. Các câu hỏi còn mở không bị che thành giả định đã xác nhận.
4. Nội dung chưa giải quyết có người phụ trách, tác động và quyết định về phần được phép làm tiếp.
5. Người sử dụng có thể tìm đúng phiên bản và nguồn quy tắc.

Gửi tài liệu, kết thúc cuộc họp hoặc nhận phản hồi “đã xem” chưa tự đồng nghĩa với chấp nhận. Cần biết ai có quyền chấp nhận và họ chấp nhận phần nào, ở mức sẵn sàng nào.

## 8. Thực hành: rà soát mức chi tiết và tiêu chí chất lượng

### Đề bài

Bạn nhận bản nháp sau cho một chức năng phiếu đề nghị chi. Dùng đúng quy tắc ở phần 4 để kiểm tra. Đây là tài liệu giả lập cố ý chứa lỗi và phần chưa đủ rõ.

> **S1.** Phiếu dưới 20 triệu đồng do trưởng bộ phận duyệt; các phiếu khác do giám đốc duyệt.
>
> **S2.** Hệ thống chọn cấp ngay khi nhận số tiền, sau đó yêu cầu người đề nghị bổ sung giấy tờ nếu thiếu.
>
> **S3.** Mọi số tiền nhập vào đều được làm tròn đến đồng gần nhất để dễ xử lý.
>
> **S4.** Báo cáo sai cấp lấy số lần giao sai chia tổng số phiếu nhận được.
>
> **S5.** Tài liệu hoàn tất khi đủ 15 trang và đã gửi cho nhóm phát triển. Quy trình sau triển khai phải nhanh.

Danh mục chứng từ và người xác nhận nghiệp vụ chưa được cung cấp. Nhóm phát triển chuẩn bị dùng bản này để thực hiện, còn nhóm kiểm thử cần kết quả mong muốn cho các ca:

| Ca | Số tiền, đồng | Đủ chứng từ |
|---|---:|---|
| T01 | 0 | Có |
| T02 | 19.999.999 | Có |
| T03 | 20.000.000 | Có |
| T04 | 25.000.000 | Không |
| T05 | 20.000.000,5 | Có |

Dấu phẩy trong T05 là dấu thập phân.

Hãy thực hiện:

1. Chỉ ra ít nhất năm vấn đề của bản nháp, gắn với tiêu chí chất lượng và tác động.
2. Viết lại phần quy tắc cốt lõi để người thực hiện không phải đoán.
3. Xác định kết quả mong muốn của T01–T05.
4. Nêu nội dung phải làm rõ trước khi phát triển phần kiểm tra chứng từ.
5. Đề xuất điều kiện hoàn thành thay cho số trang và việc đã gửi tài liệu.
6. Giải thích thông tin nào có thể rút gọn nếu tài liệu chỉ dùng để quyết định phạm vi sơ bộ.

### Tự đối chiếu: phát hiện chất lượng

| Vị trí | Vấn đề | Tiêu chí và tác động |
|---|---|---|
| S1 | “Các phiếu khác” không giới hạn ở phiếu có số tiền hợp lệ và đủ chứng từ | Thiếu điều kiện và rõ nghĩa; có thể giao giám đốc cả phiếu không đủ điều kiện |
| S2 | Chọn cấp trước khi kiểm tra chứng từ | Sai quy tắc và không nhất quán với thứ tự bắt buộc |
| S3 | Tự làm tròn dữ liệu có phần thập phân | Sai quy tắc số nguyên dương; biến đầu vào không hợp lệ thành hợp lệ |
| S4 | Tử số đếm lần giao còn mẫu số đếm phiếu nhận; không cùng đơn vị và phạm vi | Chỉ số không nhất quán, không phản ánh tỷ lệ giao lần đầu sai cấp đã định nghĩa |
| S5 | Số trang và việc gửi không chứng minh đủ nội dung hoặc đã được chấp nhận | Điều kiện hoàn thành không gắn mục đích sử dụng |
| S5 | “Nhanh” chưa có định nghĩa và bằng chứng | Không kiểm chứng được; cần định nghĩa chỉ số và xác nhận mục tiêu nếu có |
| Toàn bản | Chưa có danh mục chứng từ và người có quyền xác nhận | Chưa đủ để triển khai chi tiết phần kiểm tra hồ sơ; phải ghi là câu hỏi mở |

Không phải mọi vấn đề đều được sửa bằng cách thêm nhiều chữ. S4 cần sửa định nghĩa và đơn vị đo; S3 cần bỏ hành vi sai; phần chứng từ cần quyết định nghiệp vụ thay vì suy đoán.

### Tự đối chiếu: quy tắc và kết quả

Bản viết lại cần giữ đúng trình tự: kiểm tra số tiền là số nguyên dương; nếu hợp lệ thì kiểm tra chứng từ; thiếu thì trả lại trước khi chọn cấp; chỉ phiếu hợp lệ và đủ chứng từ mới áp dụng ngưỡng 20 triệu đồng.

| Ca | Kết quả |
|---|---|
| T01 | Không hợp lệ do số tiền bằng 0; chưa chuyển duyệt |
| T02 | Hợp lệ, đủ chứng từ; trưởng bộ phận |
| T03 | Hợp lệ, đủ chứng từ; giám đốc |
| T04 | Trả lại bổ sung; chưa chọn cấp |
| T05 | Không hợp lệ vì có phần thập phân; không làm tròn để tiếp tục |

Trước khi phát triển kiểm tra chứng từ, cần biết tiêu chí đủ hồ sơ, nguồn danh mục, vai trò kiểm tra và cách ghi nhận kết quả. Tùy phạm vi còn phải làm rõ thông báo, thao tác bổ sung và gửi lại. Không tự tạo danh mục chứng từ từ kinh nghiệm ở một tổ chức khác.

### Tự đối chiếu: điều kiện hoàn thành và mức chi tiết

Có thể thay S5 bằng điều kiện: quy tắc cốt lõi nhất quán giữa các sản phẩm; năm ca mẫu có kết quả đúng; các câu hỏi ảnh hưởng hành vi đã được xử lý hoặc có quyết định giới hạn phần thực hiện; người có thẩm quyền xác nhận nội dung thuộc trách nhiệm của mình; phát triển và kiểm thử có thể sử dụng được bản đã xác định phiên bản.

Nếu chỉ quyết định phạm vi sơ bộ, có thể trình bày ngắn luồng chính, quy tắc ngưỡng, điều kiện tiên quyết, vai trò dự kiến và danh sách chưa biết. Chi tiết từng trường hoặc cấu trúc nhật ký có thể để bước sau. Tuy vậy, không được bỏ điều kiện kiểm tra số nguyên dương hoặc thứ tự chứng từ nếu việc bỏ đó làm người quyết định hiểu sai khả năng được đề xuất.

## 9. Đưa tiêu chí chất lượng vào kế hoạch BA

Trong kế hoạch phân tích, hãy ghi với mỗi nhóm sản phẩm:

- Mục đích và người sử dụng.
- Mức sẵn sàng dự kiến cùng mức chi tiết cần có.
- Tiêu chí nội dung và các ví dụ kiểm tra quan trọng.
- Người rà soát, người có quyền xác nhận và phụ thuộc cần giải quyết.
- Cách quản lý câu hỏi mở, phiên bản và tác động khi thay đổi.

Tiêu chí được xác định sớm giúp người viết tập trung đúng phần cần làm rõ và giúp người rà soát góp ý có căn cứ. Khi mục đích sử dụng thay đổi, phải xem lại mức chi tiết: bản tổng quan đã đủ cho chọn phạm vi chưa chắc đủ cho triển khai; bản chi tiết đã đúng ở một phiên bản cũng cần kiểm tra lại khi quy tắc hoặc bối cảnh thay đổi.