# Điều kiện được học cải thiện học phần đã đạt

> **Trọng tâm bài học:** Xác định quyền học cải thiện từ kết quả đang có hiệu lực, chương trình theo khóa và chính sách đúng phạm vi cơ sở đào tạo. **Nguyên tắc cốt lõi:** Quyền cải thiện, khả năng đăng ký lớp và sự kiện tiêu thụ lượt là ba kết luận riêng; phải kiểm tra lại dữ liệu thay đổi khi xác nhận, không lấy số lần thi hay tên trong danh sách chờ làm số lượt đã học.

## Mục tiêu học tập

- Phân biệt điều kiện học vụ để được cải thiện với điều kiện để đăng ký thành công vào một lớp cụ thể.
- Xác định đúng kết quả đã đạt, chương trình áp dụng theo khóa và phiên bản chính sách.
- Diễn giải được các trường hợp bị từ chối, chờ xác minh, chờ chỗ hoặc đã đăng ký.
- Kiểm chứng giới hạn lần cải thiện, học phần thay thế, điều kiện tiên quyết và ảnh hưởng của kết quả mới.
- Lập dấu vết quyết định để giải thích việc xét lại khi điểm, chính sách hoặc dữ liệu đăng ký thay đổi.

## 1. Bài toán nghiệp vụ

Một sinh viên đã đạt học phần Cơ sở dữ liệu với điểm D muốn học lại để cải thiện kết quả. Việc đã đạt chỉ chứng minh rằng sinh viên có một kết quả học tập được công nhận. Nó chưa đủ để kết luận sinh viên được phép đăng ký thêm một lần học.

Cơ sở đào tạo còn phải xác định: học phần nào được cải thiện, kết quả nào làm căn cứ, chương trình của khóa nào được áp dụng, sinh viên còn quyền cải thiện hay không, có lớp phù hợp để đăng ký hay không và kết quả mới sẽ được sử dụng thế nào. Các câu hỏi này thuộc nghiệp vụ quản lý đào tạo, không thể giải quyết bằng một cờ chung `allowRetake = true`.

Bài này tập trung vào **điều kiện học cải thiện học phần đã đạt**. Không mặc định học cải thiện giống học lại do chưa đạt, thi lại, phúc khảo hoặc công nhận tín chỉ.

> Toàn bộ tên trường, mã học phần, số lần, ngưỡng điểm và mốc thời gian trong tình huống dưới đây là dữ liệu giả định để học phân tích nghiệp vụ. Đây không phải quy định chung của các cơ sở đào tạo và không thay thế quy chế đang có hiệu lực tại một trường cụ thể.

## 2. Phân biệt các đối tượng trước khi xét điều kiện

### 2.1. Học phần, lớp học phần, kỳ học, lần đăng ký và lần thi

| Đối tượng | Ý nghĩa trong xét học cải thiện | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức và tín chỉ được xác định trong chương trình | CS201, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy của học phần, có lịch, chỉ tiêu và hình thức học | CS201-27A của kỳ 2027-1 |
| Kỳ học | Khoảng tổ chức đào tạo, gắn các đợt đăng ký và giới hạn khối lượng học tập | Kỳ 2027-1 |
| Lần đăng ký | Một lần sinh viên tham gia học phần theo một lớp và mục đích đăng ký cụ thể | Đăng ký REG-104 để cải thiện CS201 |
| Lần thi | Một sự kiện đánh giá thuộc lần đăng ký, nếu chính sách cho phép nhiều lần thi | Thi cuối kỳ lần 1 thuộc REG-104 |
| Kết quả học phần | Kết quả được tổng hợp, phê duyệt và sử dụng theo quy tắc học vụ | Điểm D của REG-021 đã chốt |
| Kết quả được chọn | Kết quả đang có hiệu lực để tính một chỉ số hoặc đáp ứng một yêu cầu | Dùng điểm B để tính điểm trung bình |

Một lần đăng ký có thể có nhiều hoạt động đánh giá hoặc nhiều lần thi. Không được lấy số lần thi làm số lần đã học cải thiện.

Một học phần có thể có nhiều lần đăng ký qua các kỳ. Không được cộng tín chỉ tích lũy lặp lại chỉ vì sinh viên học cùng nội dung nhiều lần.

### 2.2. Những nghiệp vụ dễ bị gọi chung là “học lại”

| Nhu cầu | Điểm xuất phát | Đối tượng cần xử lý |
|---|---|---|
| Học lại do chưa đạt | Chưa có kết quả đạt đáp ứng chương trình | Một lần đăng ký học mới theo diện học lại |
| Học cải thiện | Đã có kết quả đạt nhưng muốn nâng kết quả | Quyền cải thiện và một lần đăng ký mới |
| Thi lại | Được dự thêm lần đánh giá theo quy định của lần học hiện có | Lần thi, không tự tạo thêm lần đăng ký |
| Phúc khảo | Đề nghị xem xét việc chấm một kết quả | Hồ sơ phúc khảo và phiên bản kết quả |
| Công nhận tín chỉ | Đề nghị dùng kết quả từ nguồn khác hoặc chương trình khác | Quyết định công nhận, ánh xạ học phần và phạm vi sử dụng |

Không nên phân loại mục đích chỉ bằng điểm hiện tại. Nếu một kết quả thay đổi do phúc khảo, mục đích của đăng ký đang tồn tại phải được xem xét lại theo quy trình rõ ràng, không bị đổi ngầm.

## 3. Tách hai tầng quyết định

### 3.1. Tầng 1: Có quyền học cải thiện hay không?

Tầng học vụ trả lời sinh viên có thuộc diện được phép học cải thiện học phần hoặc nhóm tương đương hay không.

Các điều kiện thường cần được làm rõ tại cơ sở đào tạo:

- Sinh viên thuộc đối tượng, hệ đào tạo và trạng thái được phép.
- Có kết quả đã đạt hợp lệ, đã đủ mức phê duyệt mà chính sách yêu cầu.
- Học phần thuộc phạm vi được phép cải thiện.
- Điểm hiện có nằm trong dải điểm được cải thiện.
- Chưa vượt giới hạn số lần hoặc thời hạn cải thiện.
- Không thuộc trường hợp loại trừ như đã tốt nghiệp, kết quả chỉ được công nhận dưới dạng miễn học hoặc học phần có quy định riêng.
- Có căn cứ xác định chương trình và chính sách áp dụng.

Kết luận ở tầng này có thể là: đủ điều kiện, không đủ điều kiện hoặc chưa đủ căn cứ để kết luận.

### 3.2. Tầng 2: Có thể đăng ký lớp đang chọn hay không?

Sau khi có quyền cải thiện, đăng ký vào lớp cụ thể còn phụ thuộc:

- Lớp có tổ chức đúng học phần hoặc học phần thay thế được phê duyệt.
- Kỳ học và cửa sổ đăng ký còn hiệu lực.
- Điều kiện tiên quyết, song hành hoặc điều kiện riêng của lớp đã được đáp ứng.
- Không trùng lịch theo định nghĩa xung đột của trường.
- Không vượt số tín chỉ cho phép trong kỳ.
- Không tồn tại một đăng ký đang có hiệu lực gây trùng nội dung.
- Không có chặn đăng ký thuộc phạm vi chính sách.
- Còn chỗ hoặc được tham gia danh sách chờ.

**Đủ điều kiện học cải thiện không đồng nghĩa đã có chỗ trong lớp.** Ngược lại, một lớp còn chỗ không làm sinh viên hết bị giới hạn quyền học cải thiện.

Có thể tách hai kết quả nghiệp vụ như sau:

```text
Quyền cải thiện: ĐỦ ĐIỀU KIỆN
Khả năng đăng ký lớp CS201-27A: KHÔNG THỂ XÁC NHẬN
Lý do: Trùng lịch với lớp đang đăng ký
```

Cách tách này giúp cán bộ học vụ và sinh viên hiểu đúng vấn đề, thay vì nhận một thông báo “không được học lại” cho mọi lỗi.

## 4. Bộ quy định giả định dùng xuyên suốt bài

### 4.1. Ngữ cảnh đào tạo

Cơ sở đào tạo giả định **Trường Đại học An Minh** có sinh viên thuộc hệ đại học chính quy, khóa tuyển sinh 2025, ngành Kỹ thuật phần mềm.

| Thành phần | Giá trị dùng trong tình huống |
|---|---|
| Chương trình áp dụng theo khóa | KTPM-2025.1 |
| Kỳ học đăng ký | 2027-1 |
| Chính sách học cải thiện | AM-CTD-2027.1 |
| Phạm vi chính sách | Sinh viên chính quy khóa 2025, ngành Kỹ thuật phần mềm, đăng ký cải thiện trong kỳ 2027-1 |
| Hạn đăng ký thông thường | 17:00 ngày 15/08/2027 theo giờ của trường |
| Mốc khóa danh sách tính lượt cải thiện | 17:00 ngày 20/08/2027 theo giờ của trường |
| Giới hạn tín chỉ thông thường của tình huống | 18 tín chỉ trong kỳ, gồm cả tín chỉ học cải thiện |
| Học phần gốc | CS201, Cơ sở dữ liệu, 3 tín chỉ |
| Điều kiện tiên quyết theo KTPM-2025.1 | Đã đạt CS101, Nhập môn lập trình |

AM-CTD-2027.1 được dùng vì nó bao phủ đúng cơ sở đào tạo, đối tượng và kỳ đăng ký trong ví dụ. Không suy rằng khóa 2025 phải dùng mãi chính sách ban hành năm 2025, cũng không tự lấy chính sách mới nhất của trường cho mọi sinh viên.

### 4.2. Các điều khoản giả định

1. Chỉ sinh viên có trạng thái đang học mới được tạo đăng ký cải thiện thông thường. Sinh viên đang bảo lưu hoặc đã được công nhận tốt nghiệp không được tạo đăng ký theo luồng này.
2. Kết quả làm căn cứ phải là kết quả học tại trường, đã chốt, còn hiệu lực và có điểm chữ D hoặc C. B và A không thuộc diện cải thiện theo chính sách này.
3. Thang điểm minh họa: A = 4, B = 3, C = 2, D = 1, F = 0; D trở lên là đạt. Chỉ dùng thang này trong tình huống giả định.
4. Kết quả công nhận tín chỉ ký hiệu CR không thuộc diện cải thiện thông thường. Muốn học để có điểm số cần một quy trình riêng, không tự chuyển CR thành D.
5. Tối đa hai lượt cải thiện được tính cho cùng nhóm tương đương trong toàn quá trình học. Lượt được tính khi đăng ký còn hiệu lực tại mốc khóa danh sách của kỳ tương ứng.
6. Vào danh sách chờ hoặc hủy trước mốc khóa danh sách không tiêu thụ lượt. Rút học sau mốc đó vẫn tiêu thụ lượt, trừ khi có quyết định hủy hiệu lực lượt của cấp được phân quyền.
7. Không cho tồn tại đồng thời hai đăng ký đang có hiệu lực trong cùng nhóm tương đương. Đăng ký chờ chỗ chưa phải đăng ký học có hiệu lực.
8. Phải đáp ứng điều kiện tiên quyết của chương trình theo khóa, giới hạn tín chỉ, kiểm tra lịch và các chặn đăng ký đã được quy định.
9. Học phần thay thế chỉ được dùng khi có quyết định tương đương hợp lệ, nêu rõ chương trình, khóa, kỳ áp dụng và mục đích được phép dùng để cải thiện.
10. Với nhóm tương đương trong bài, điểm cao nhất trong các kết quả còn hiệu lực được chọn để tính điểm trung bình. Tín chỉ đáp ứng yêu cầu chương trình chỉ được tích lũy một lần.
11. Học phí của lần cải thiện được xác định theo biểu phí áp dụng cho đăng ký đó. Học phí đã nộp cho lần học trước không tự chuyển sang lần mới.

Những điều khoản này đủ để kiểm chứng ví dụ, không phải bộ quy chế đào tạo hoàn chỉnh. Các trường khác có thể chọn dải điểm, số lượt, cách thay điểm và cách tính học phí khác.

## 5. Xác định kết quả đã đạt để làm căn cứ

### 5.1. Chọn kết quả có hiệu lực, không chọn tùy tiện một dòng điểm cũ

Giả sử lịch sử CS201 của sinh viên có:

| Lần đăng ký | Mục đích | Kết quả | Trạng thái | Có dùng trực tiếp làm căn cứ? |
|---|---|---|---|---|
| REG-010 | Học lần đầu | F | Đã chốt, còn hiệu lực | Không phải kết quả đã đạt |
| REG-021 | Học lại do chưa đạt | D | Đã chốt, còn hiệu lực | Có thể, sau khi chọn kết quả đang được sử dụng |
| REG-037 | Học cải thiện | C | Đã chốt, còn hiệu lực | Có, nếu C đang là kết quả được chọn |
| REG-052 | Học cải thiện | Chưa có | Đang học | Chặn đăng ký mới cùng nhóm, không coi là kết quả mới |

Nếu chỉ tìm “có một dòng D trong lịch sử”, hệ thống có thể cấp quyền sai cho sinh viên đã cải thiện lên B. Phải xác định kết quả học vụ đang được sử dụng theo chính sách, rồi xét dải điểm được phép cải thiện.

Ví dụ theo AM-CTD-2027.1:

- Kết quả được chọn là D hoặc C: tiếp tục xét các điều kiện khác.
- Kết quả được chọn là B: từ chối theo điều kiện dải điểm, dù vẫn còn kết quả D cũ.
- Kết quả duy nhất là F: chuyển sang xác định luồng học lại do chưa đạt, không cấp quyền cải thiện học phần đã đạt.

### 5.2. Điểm tạm, phúc khảo và kết quả bị hủy

Điểm đã công bố không nhất thiết đã đạt trạng thái “đã chốt” mà chính sách yêu cầu. Cần phân biệt:

- Điểm tạm đang chờ tổng hợp hoặc phê duyệt.
- Điểm đã chốt nhưng đang có hồ sơ phúc khảo.
- Điểm đã được điều chỉnh bằng quyết định có hiệu lực.
- Kết quả bị hủy do sai phạm hoặc sai dữ liệu.
- Kết quả đang bị tạm dừng sử dụng theo một quyết định học vụ.

Có hồ sơ phúc khảo chưa tự làm kết quả cũ mất hiệu lực. Cơ sở đào tạo phải quy định kết quả nào tiếp tục được dùng trong thời gian xử lý.

Trong tình huống của bài, sinh viên có thể được kiểm tra bằng kết quả đã chốt còn hiệu lực. Nếu trước lúc xác nhận đăng ký có quyết định phúc khảo làm C thành B, quyền cải thiện phải được kiểm tra lại. Nếu quyết định đến sau khi đã xác nhận đăng ký, hệ thống tạo trường hợp cần xử lý theo quy định chuyển tiếp, không tự xóa đăng ký hay tự thu thêm học phí.

## 6. Xác định đúng chương trình và nhóm tương đương

### 6.1. Chương trình theo khóa quyết định học phần đang đáp ứng yêu cầu nào

Sinh viên khóa 2025 phải được đối chiếu với KTPM-2025.1 hoặc phiên bản thay thế đã chính thức áp dụng cho chính sinh viên đó. Không dùng danh mục môn của khóa 2027 chỉ vì đang đăng ký trong năm 2027.

Trước khi xác nhận cải thiện, cần trả lời:

1. CS201 đang đáp ứng yêu cầu nào trong chương trình của sinh viên?
2. Yêu cầu đó còn hiệu lực sau khi chuyển ngành, chuyển chương trình hoặc điều chỉnh chương trình hay không?
3. Lớp được chọn giảng dạy đúng CS201 hay một học phần khác?
4. Nếu là học phần khác, quyết định nào cho phép dùng kết quả để cải thiện CS201?
5. Số tín chỉ, điều kiện tiên quyết và cách tính kết quả sau thay thế là gì?

Nếu chưa có ánh xạ được phê duyệt thì kết luận là chưa đủ căn cứ cho lớp thay thế, không phải tự coi hai môn có tên gần giống nhau là tương đương.

### 6.2. Ví dụ về học phần thay thế

Quyết định giả định **EQ-DB-2027** cho phép CS205, Cơ sở dữ liệu ứng dụng, 3 tín chỉ, được dùng để cải thiện CS201 cho KTPM-2025.1 trong kỳ 2027-1. Hai học phần cùng thuộc nhóm **DB-CORE** phục vụ việc kiểm soát lượt và chọn kết quả.

Quyết định này không tự áp dụng cho mọi ngành, mọi khóa hoặc mọi kỳ.

| Tình huống | Kết luận theo dữ kiện của bài |
|---|---|
| Khóa 2025, KTPM-2025.1, đăng ký CS205 kỳ 2027-1 | Có thể xét tiếp theo EQ-DB-2027 |
| Khóa 2024, chưa có quyết định tương đương phù hợp | Chưa có căn cứ dùng CS205 để cải thiện CS201 |
| Hai môn chỉ trùng tên nhưng khác mã | Không tự kết luận tương đương |
| Đã có một lượt cải thiện CS201 và một lượt CS205 cùng DB-CORE | Đã dùng hai lượt của nhóm, không được làm lại giới hạn theo mã mới |
| Đang học CS201 và muốn đăng ký thêm CS205 để cùng cải thiện | Bị chặn đăng ký đồng thời cùng nhóm |

Phải kiểm tra phạm vi và mục đích của quyết định tương đương. Một quyết định chỉ cho phép dùng môn để đáp ứng điều kiện tốt nghiệp chưa chắc đã cho phép dùng điểm đó để cải thiện điểm trung bình.

## 7. Ma trận điều kiện xét quyền học cải thiện

| Nhóm điều kiện | Dữ liệu cần có | Kết luận khi không đáp ứng |
|---|---|---|
| Phạm vi chính sách | Trường, hệ, khóa, ngành, kỳ, chính sách có hiệu lực | Chưa xác định được chính sách hoặc không thuộc đối tượng |
| Trạng thái sinh viên | Trạng thái học vụ và quyết định liên quan | Không được đăng ký theo luồng thông thường |
| Kết quả đã đạt | Kết quả đã chốt, còn hiệu lực, nguồn kết quả | Chưa đủ căn cứ, không phải diện cải thiện hoặc thuộc quy trình khác |
| Dải điểm được cải thiện | Kết quả đang được chọn và thang điểm tương ứng | Điểm không thuộc phạm vi được cải thiện |
| Học phần trong chương trình | Chương trình áp dụng và yêu cầu được đáp ứng | Cần xác minh quan hệ với chương trình |
| Số lượt | Các đăng ký thuộc nhóm tương đương và quyết định điều chỉnh lượt | Hết quyền cải thiện theo giới hạn |
| Thời hạn hoặc tình trạng tốt nghiệp | Mốc chính sách và trạng thái xét, công nhận tốt nghiệp | Bị chặn hoặc cần quy trình ngoại lệ đúng thẩm quyền |
| Đăng ký đang tồn tại | Đăng ký còn hiệu lực trong cùng nhóm | Không tạo đăng ký trùng |
| Lớp và học phần thay thế | Lớp đang mở, quyết định tương đương nếu có | Không có lớp hợp lệ để đăng ký theo lựa chọn hiện tại |

Các cột “không đáp ứng” không nên bị gom thành một mã lỗi duy nhất. Sinh viên hết lượt khác với sinh viên có hồ sơ điểm chưa được chốt; hai tình huống cần cách xử lý khác nhau.

### 7.1. Tránh suy diễn điều kiện không có trong chính sách

Không tự thêm các điều kiện như:

- Chỉ được cải thiện khi điểm trung bình tích lũy dưới một ngưỡng bất kỳ.
- Có công nợ là luôn bị cấm đăng ký mọi học phần.
- Chỉ được cải thiện ngay kỳ kế tiếp.
- Phải có sự đồng ý của giảng viên phụ trách lớp.
- Bắt buộc học lại toàn bộ các thành phần đánh giá hoặc mặc định được bảo lưu điểm quá trình.

Nếu trường có các điều kiện đó, cần ghi nhận văn bản, phạm vi, phiên bản và người có thẩm quyền áp dụng. Nếu chưa rõ, trạng thái là cần làm rõ chính sách, không biến suy đoán thành điều kiện từ chối.

### 7.2. Ngoại lệ phải có quyết định, không có “bỏ qua mọi kiểm tra”

Ví dụ một quyết định cho phép sinh viên cải thiện lần thứ ba chỉ có thể bỏ qua giới hạn số lượt trong phạm vi được duyệt. Nó không tự cho phép trùng lịch, vượt sức chứa phòng hoặc đăng ký sau khi đã tốt nghiệp.

Hồ sơ ngoại lệ nên nêu đối tượng, học phần hoặc nhóm tương đương, kỳ áp dụng, điều kiện được miễn, thời hạn và người phê duyệt. Quyết định cuối cùng vẫn phải chỉ ra các kiểm tra nào đã đạt và kiểm tra nào được thay bằng ngoại lệ.

## 8. Từ đủ điều kiện đến đăng ký được một lớp

### 8.1. Điều kiện tiên quyết

KTPM-2025.1 yêu cầu đạt CS101 trước khi học CS201. Khi học cải thiện CS201:

- Không chỉ kiểm tra rằng sinh viên từng học CS201.
- Phải kiểm tra CS101 hiện có kết quả đáp ứng yêu cầu theo chương trình áp dụng.
- Nếu CS101 được công nhận tín chỉ, cần xác định quyết định công nhận có cho phép dùng để đáp ứng tiên quyết hay không.
- Nếu kết quả CS101 bị hủy, việc đã từng được học CS201 không tự duy trì quyền đăng ký cải thiện.

Không áp điều kiện tiên quyết của một chương trình khác nếu chưa có căn cứ chuyển tiếp. Với lớp thay thế CS205, cần xác định bộ điều kiện phải dùng theo EQ-DB-2027 và quy định của trường, không tùy tiện chọn bộ dễ hơn.

### 8.2. Giới hạn tín chỉ

Sinh viên đang có 15 tín chỉ trong kỳ, muốn cải thiện CS201 có 3 tín chỉ. Tổng khối lượng sau đăng ký là:

```text
15 + 3 = 18 tín chỉ đăng ký trong kỳ
```

Theo giới hạn giả định 18 tín chỉ, điều kiện này đạt. Dù CS201 đã từng tích lũy, lần học mới vẫn làm tăng khối lượng học tập trong kỳ theo chính sách này.

Nếu đang có 16 tín chỉ thì tổng là 19, vượt giới hạn. Việc sinh viên không được tích lũy thêm tín chỉ tốt nghiệp không có nghĩa lần cải thiện không tính vào tải học tập.

### 8.3. Trùng lịch

Giả sử CS201-27A học thứ Ba 08:00–10:00 và sinh viên đã có lớp khác thứ Ba 09:00–11:00 trên cùng các tuần học. Lịch giao nhau nên không xác nhận đăng ký theo quy định không cho phép trùng lịch của tình huống.

Để kiểm tra đúng, cần biết tuần bắt đầu, tuần kết thúc, các ngày học thực tế và những ngoại lệ lịch. Chỉ so hai nhãn “thứ Ba” chưa đủ để kết luận xung đột.

Lớp CS201-27B học thứ Năm 13:00–15:00, không giao với các lớp đã đăng ký, có thể là lựa chọn phù hợp nếu các điều kiện khác cũng đạt.

Lịch thi cũng cần được kiểm tra theo quy định riêng khi đã có dữ liệu. Nếu lịch thi chưa công bố, không được khẳng định rằng đăng ký hiện tại bảo đảm không trùng lịch thi trong tương lai.

### 8.4. Suất cuối và danh sách chờ

Lớp CS201-27B có chỉ tiêu 40, đã có 39 đăng ký được xác nhận. Hai sinh viên cùng nhìn thấy còn một chỗ và đều đủ điều kiện học vụ.

Kết quả hợp lệ phải là:

1. Chỉ một sinh viên được xác nhận ở suất còn lại.
2. Sinh viên còn lại nhận kết quả hết chỗ hoặc vào danh sách chờ theo chính sách lớp.
3. Không có 41 đăng ký được xác nhận nếu không có quyết định tăng chỉ tiêu.
4. Việc đưa vào danh sách chờ chưa tiêu thụ lượt cải thiện và chưa tạo kết quả học tập.
5. Khi có chỗ trống, kiểm tra lại điều kiện trước khi chuyển người chờ thành đăng ký được xác nhận.

Thứ tự ưu tiên danh sách chờ phải do trường quy định. Không mặc định người học cải thiện được ưu tiên hơn người học lần đầu hoặc ngược lại.

Nếu việc xét danh sách chờ diễn ra sau hạn đăng ký thông thường, phải có cơ chế nhận chỗ muộn được chính sách cho phép. Không coi tên trong danh sách chờ là giấy phép bỏ qua mọi thời hạn.

## 9. Kiểm đếm số lượt cải thiện

Theo chính sách giả định, đơn vị giới hạn là **lượt đăng ký cải thiện được tính trong nhóm tương đương**, không phải số dòng điểm hay số lần bấm đăng ký.

| Sự kiện | Có tiêu thụ lượt theo AM-CTD-2027.1? | Giải thích |
|---|---|---|
| Xem trước điều kiện | Không | Chưa có đăng ký |
| Gửi yêu cầu nhưng bị từ chối | Không | Không hình thành đăng ký hợp lệ |
| Vào danh sách chờ | Không | Chưa có chỗ học được xác nhận |
| Đăng ký rồi hủy trước mốc khóa danh sách | Không | Không còn hiệu lực tại mốc tính lượt |
| Đăng ký còn hiệu lực tại mốc khóa danh sách | Có | Đã thỏa sự kiện tiêu thụ lượt |
| Rút học sau mốc khóa danh sách | Có | Trừ khi có quyết định hủy hiệu lực lượt |
| Thi hai lần trong cùng lần học cải thiện | Một lượt | Số lần thi không đổi số lượt đăng ký |
| Điểm cải thiện thấp hơn điểm cũ | Có | Không đạt mục tiêu tăng điểm vẫn đã dùng lượt |
| Chuyển từ lớp A sang lớp B trước mốc khóa danh sách | Một lượt nếu chỉ còn một đăng ký hợp lệ | Không đếm cả hai lớp như hai lần cải thiện |
| Có quyết định hủy hiệu lực lượt | Theo nội dung quyết định | Giữ lịch sử lượt cũ và quyết định điều chỉnh |

### 9.1. Chưa đến mốc tính lượt nhưng đã có đăng ký được xác nhận

Không được chỉ đếm lượt đã chốt rồi bỏ qua đăng ký đang hoạt động. Nếu sinh viên đã dùng một lượt trước đây và đang có một đăng ký cải thiện được xác nhận, đăng ký đó chiếm quyền cho lượt còn lại.

Trong tình huống này, quy tắc cấm hai đăng ký đang có hiệu lực cùng nhóm ngăn việc đăng ký thêm lần thứ ba trước ngày khóa danh sách. Khi đăng ký bị hủy hợp lệ, quyền sử dụng lượt còn lại được xét lại.

### 9.2. Không làm mới giới hạn bằng mã học phần khác

Nếu CS201 và CS205 cùng thuộc DB-CORE cho mục đích cải thiện, một lượt CS201 cộng một lượt CS205 đã dùng hết giới hạn hai lượt. Không tính mỗi mã có riêng hai lượt, trừ khi chính sách thực sự quy định như vậy.

Ngược lại, không tự gom mọi học phần có nội dung gần nhau thành một nhóm. Phạm vi nhóm phải có căn cứ từ quyết định tương đương áp dụng cho chương trình và đối tượng liên quan.

## 10. Luồng nghiệp vụ và trạng thái quyết định

```mermaid
flowchart TD
    A[Yêu cầu học cải thiện] --> B[Xác định chương trình và chính sách]
    B --> C{Đủ căn cứ?}
    C -- Không --> D[Chờ xác minh hồ sơ hoặc chính sách]
    C -- Có --> E[Kiểm tra quyền cải thiện]
    E --> F{Đạt điều kiện học vụ?}
    F -- Không --> G[Từ chối với lý do cụ thể]
    F -- Có --> H[Kiểm tra lớp, lịch, tải học và chặn đăng ký]
    H --> I{Lớp hợp lệ?}
    I -- Không --> J[Không đăng ký được lớp đang chọn]
    I -- Có --> K{Còn chỗ khi xác nhận?}
    K -- Có --> L[Xác nhận đăng ký cải thiện]
    K -- Không --> M[Hết chỗ hoặc danh sách chờ]
    M --> N{Có chỗ và được xét nhận chỗ?}
    N -- Có --> B
```

### 10.1. Thời điểm kiểm tra

Nên phân biệt ba mốc:

- **Xem trước:** cho biết khả năng đăng ký dựa trên dữ liệu hiện tại, chưa giữ chỗ và chưa cam kết.
- **Xác nhận:** kiểm tra lại dữ liệu có thể thay đổi, gồm kết quả có hiệu lực, trạng thái sinh viên, đăng ký đồng thời và số chỗ.
- **Khóa danh sách:** ghi nhận đăng ký nào tiêu thụ lượt và dữ liệu liên quan theo chính sách.

Khi người dùng gửi lại cùng một yêu cầu vì mạng chậm, kết quả không được tạo thêm đăng ký hoặc trừ thêm lượt. Đây là yêu cầu bảo toàn kết quả nghiệp vụ, dù cách triển khai kỹ thuật có thể khác nhau.

### 10.2. Những trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa đủ căn cứ | Thiếu dữ liệu hoặc chưa xác định được quy tắc áp dụng |
| Không đủ điều kiện cải thiện | Vi phạm điều kiện học vụ của chính sách |
| Đủ điều kiện, chưa chọn lớp | Có quyền nhưng chưa có đăng ký |
| Không đăng ký được lớp đang chọn | Vướng lớp, lịch, tải học hoặc điều kiện đăng ký cụ thể |
| Chờ chỗ | Có yêu cầu chờ, chưa phải người học được xác nhận |
| Đã xác nhận đăng ký | Có một lần đăng ký cải thiện, chưa đồng nghĩa đã hoàn thành |
| Đã tính lượt | Đăng ký đạt sự kiện tiêu thụ lượt của chính sách |
| Đã có kết quả | Đã hoàn thành hoặc phát sinh kết quả theo quy định đánh giá |

Cần lưu lý do ở mức đủ để sinh viên biết phải chọn lớp khác, chờ chốt điểm hay làm hồ sơ ngoại lệ. Không công khai dữ liệu nhạy cảm không cần thiết trong thông báo cho các đối tượng khác.

## 11. Hệ quả điểm số phải được thông báo trước khi xác nhận

Điều kiện đầu vào không tách rời hậu quả của lần học mới. Sinh viên cần biết trước:

- Có phải học và được đánh giá lại toàn bộ hay được bảo lưu thành phần nào.
- Điểm mới có luôn thay điểm cũ, chỉ thay khi cao hơn hay dùng quy tắc khác.
- Một lần cải thiện không thành công có tiêu thụ lượt hay không.
- Học phí và nghĩa vụ thanh toán phát sinh ở bước nào.
- Đăng ký mới có ảnh hưởng tiến độ xét tốt nghiệp hay không.

Các nội dung chưa được quy định không nên được hệ thống tự trả lời theo thói quen.

### 11.1. Minh họa chọn kết quả theo chính sách của bài

CS201 có 3 tín chỉ, điểm đang được chọn là D = 1. Chưa xét các học phần khác.

| Kết quả cải thiện | Kết quả được chọn để tính điểm trung bình | Điểm quy đổi nhân tín chỉ của học phần | Tín chỉ tích lũy cho yêu cầu CS201 |
|---|---|---:|---:|
| B = 3 | B | 3 × 3 = 9 | 3 |
| C = 2 | C | 2 × 3 = 6 | 3 |
| F = 0 | D cũ | 1 × 3 = 3 | 3 |

Trước cải thiện, đóng góp của CS201 là 1 × 3 = 3. Nếu kết quả mới là B thì phần đóng góp tăng từ 3 lên 9, tức tăng 6 điểm quy đổi nhân tín chỉ. Không thể tính điểm trung bình tích lũy mới nếu chưa có đầy đủ các học phần được đưa vào mẫu số và tử số theo chính sách.

Nếu kết quả mới là F, AM-CTD-2027.1 vẫn giữ D cũ cho mục đích tính điểm trung bình và đáp ứng yêu cầu CS201. Lượt cải thiện vẫn bị tiêu thụ. Một trường dùng “điểm lần học cuối” có thể cho kết quả khác, vì vậy tuyệt đối không áp quy tắc cao nhất như mặc định chung.

Lịch sử D và kết quả mới phải được giữ. “Chọn kết quả sử dụng” không có nghĩa ghi đè hoặc xóa kết quả lần trước.

### 11.2. Trường hợp sát thời điểm tốt nghiệp

Cần phân biệt đang dự kiến xét tốt nghiệp, đang được xét và đã có quyết định công nhận tốt nghiệp. Không tự coi ba trạng thái này giống nhau.

Theo chính sách giả định, sinh viên đã được công nhận tốt nghiệp không thuộc luồng cải thiện thông thường. Với sinh viên đang xét tốt nghiệp nhưng chưa có quyết định, cần kiểm tra quy định của trường về việc tiếp tục xét khi có đăng ký đang học, mốc chốt bảng điểm và khả năng rút yêu cầu xét tốt nghiệp. Nếu chưa có quy định này, hồ sơ cần xác minh, không hứa điểm cải thiện sẽ kịp đưa vào đợt xét.

## 12. Dữ liệu cần giữ để giải thích một quyết định

Một quyết định “đủ điều kiện” nên có thể được tái hiện từ dữ liệu tại thời điểm xét.

| Nhóm dữ liệu | Nội dung nghiệp vụ cần giữ |
|---|---|
| Đối tượng | Sinh viên, cơ sở đào tạo, hệ, khóa, ngành, trạng thái học vụ |
| Chương trình | Mã và phiên bản chương trình đang áp dụng, yêu cầu mà học phần đáp ứng |
| Chính sách | Mã phiên bản, phạm vi, mốc hiệu lực và điều khoản được áp dụng |
| Căn cứ điểm | Lần đăng ký nguồn, phiên bản kết quả, trạng thái chốt, điểm đang được chọn |
| Tương đương | Nhóm tương đương và quyết định cho phép dùng học phần thay thế |
| Lịch sử lượt | Các lượt đã tính, đăng ký đang chiếm quyền và quyết định điều chỉnh lượt |
| Lớp đích | Học phần, lớp, kỳ, lịch, chỉ tiêu và kết quả kiểm tra chỗ |
| Điều kiện | Tiên quyết, tải học, trùng lịch, chặn đăng ký và ngoại lệ được duyệt |
| Kết quả xét | Trạng thái, lý do, thời điểm, người hoặc quy trình thực hiện |
| Xác nhận của sinh viên | Những hậu quả điểm số và nghĩa vụ học phí đã được thông báo theo quy trình |

Không dùng chính sách mới để âm thầm giải thích lại quyết định cũ. Khi chính sách thay đổi, cần xác định điều khoản chuyển tiếp, đối tượng chịu tác động và việc có phải xét lại đăng ký đã xác nhận hay không.

## Sản phẩm mẫu: Hồ sơ xét cải thiện từ yêu cầu đến kết quả

### Dữ kiện và diễn tiến hoàn chỉnh

Sinh viên **SV-AM-125** thuộc đúng phạm vi Trường Đại học An Minh, chính quy khóa 2025, KTPM-2025.1 và AM-CTD-2027.1 tại mục 4. CS201 có kết quả D đã chốt còn hiệu lực từ REG-125-01, chưa có lượt cải thiện DB-CORE nào được tính, CS101 đã đạt; sinh viên đang học, chưa tốt nghiệp, có 15 tín chỉ trong kỳ và không có chặn đăng ký hoặc đăng ký khác cùng nhóm.

Ngày 10/08/2027, sinh viên chọn CS201-27A nhưng trùng lịch như mục 8.3: hồ sơ ghi **có quyền cải thiện, không xác nhận lớp đang chọn**. Ngày 12/08/2027, sinh viên đổi sang CS201-27B, lịch không xung đột, còn đúng một chỗ ở mức 39/40. Giả sử tại thời điểm xác nhận không có người khác nhận chỗ trước, mọi điều kiện vẫn đạt và sinh viên đã được thông báo cách chọn điểm, tính lượt, nghĩa vụ học phí theo biểu phí của đăng ký mới. Hồ sơ được xác nhận thành **REG-125-02**, tải học 18 tín chỉ; lớp đạt 40/40. Đến mốc 17:00 ngày 20/08/2027, đăng ký vẫn có hiệu lực nên tính một lượt DB-CORE. Khi kết quả mới B đã chốt, B được chọn tính điểm trung bình, đóng góp của CS201 thành 9 điểm quy đổi nhân tín chỉ; yêu cầu CS201 vẫn chỉ tích lũy 3 tín chỉ, không phải 6.

### Sản phẩm đầu ra: Bảng quyết định và tiêu chí chấp nhận hồ sơ

| Mốc kiểm chứng | Kết luận được lưu | Căn cứ hoặc hệ quả bắt buộc |
|---|---|---|
| Xác định phạm vi | Dùng KTPM-2025.1 và AM-CTD-2027.1 | Đúng cơ sở, hệ, khóa, ngành và kỳ 2027-1 |
| Xét quyền cải thiện | Đủ điều kiện | D đã chốt còn hiệu lực, sinh viên đang học, chưa dùng lượt |
| Chọn CS201-27A | Không xác nhận lớp này | Xung đột lịch; không tạo đăng ký và không tính lượt |
| Xác nhận CS201-27B ngày 12/08 | Tạo REG-125-02, mục đích cải thiện | Kiểm tra lại điểm, tiên quyết, lịch, tải học, trùng nhóm và chỗ; 15 + 3 = 18 |
| Chốt chỗ | 40 đăng ký được xác nhận | Chỉ một người được nhận suất cuối; gửi lại cùng yêu cầu trả về REG-125-02 |
| Trước mốc khóa danh sách | Chưa ghi nhận lượt đã tính | REG-125-02 đang chiếm quyền; không được tạo đăng ký khác cùng nhóm |
| Mốc khóa danh sách | DB-CORE đã dùng 1/2 lượt | REG-125-02 còn hiệu lực tại đúng mốc tính lượt |
| Chốt B sau khi học | Chọn B, giữ lịch sử D và B | Điểm cao nhất theo chính sách giả định; tín chỉ tích lũy không lặp |

1. **AC-01:** Cho hồ sơ còn D hợp lệ, khi chỉ lớp 27A bị trùng lịch, thì thông báo phải phân biệt quyền cải thiện với việc không nhận được lớp; số lượt và số đăng ký không tăng.
2. **AC-02:** Cho hồ sơ đạt mọi điều kiện và 27B còn một chỗ, khi xác nhận thành công, thì có đúng một REG-125-02, tải học 18 và lớp 40/40; xác nhận lại cùng yêu cầu không nhân đôi kết quả.
3. **AC-03:** Cho REG-125-02 vẫn có hiệu lực tại mốc khóa danh sách, khi tính lượt, thì DB-CORE tăng từ 0 lên 1; hai lần thi thuộc REG-125-02 nếu có cũng không tạo lượt thứ hai.
4. **AC-04:** Cho kết quả mới B đã chốt, khi chọn kết quả, thì dùng B = 3 cho 3 tín chỉ, giữ D cũ để giải thích lịch sử và không cộng thêm tín chỉ tốt nghiệp.
5. **AC-05, nhánh ngoại lệ:** Cho quyết định phúc khảo đổi D thành B có hiệu lực trước lúc xác nhận ngày 12/08, khi xét lại quyền, thì không xác nhận cải thiện theo dải điểm D/C. Nếu quyết định đến sau xác nhận, tạo hồ sơ cần xử lý chuyển tiếp; không tự hủy REG-125-02, hoàn phí hoặc thu phí bổ sung khi chưa có căn cứ.

Ba lựa chọn thiết kế cần bảo vệ:

- **Tách quyền khỏi chỗ:** Sinh viên được đổi lớp khi trùng lịch mà không phải giả vờ rằng mình không đủ điều kiện học vụ; đồng thời quyền hợp lệ không bảo đảm suất cuối.
- **Tách chiếm quyền khỏi tính lượt:** Đăng ký đã xác nhận ngăn trùng nhóm ngay, còn lượt chỉ ghi nhận tại mốc chính sách. Hủy đúng hạn và rút sau mốc vì thế có thể cho hệ quả khác nhau mà không đếm sai.
- **Giữ phiên bản căn cứ:** Gắn hồ sơ với REG-125-01, kết quả có hiệu lực và chính sách lúc xét để giải thích thay đổi do phúc khảo; điểm được chọn không xóa lịch sử hoặc làm tín chỉ tích lũy tăng đôi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy D trong lịch sử là cho cải thiện | Bỏ qua kết quả đang được chọn; người đã đạt B vẫn lọt vào dải D/C | Sai: tìm bất kỳ D. Đúng: chọn kết quả còn hiệu lực theo AM-CTD-2027.1 rồi xét dải điểm; B bị từ chối dù còn dòng D |
| Đếm hai lần thi thành hai lượt cải thiện | Nhầm sự kiện đánh giá với lần đăng ký; sinh viên bị mất quyền oan | Gắn lần thi vào lần đăng ký; chỉ tính đăng ký thỏa mốc khóa danh sách, hai lần thi cùng đăng ký vẫn một lượt |
| Áp chính sách mới nhất cho mọi sinh viên | Không đối chiếu cơ sở, khóa, chương trình và điều khoản chuyển tiếp; quyết định không tái hiện được | Lưu KTPM-2025.1, AM-CTD-2027.1 và phạm vi áp dụng trong hồ sơ; chuyển phiên bản chỉ khi có căn cứ cho đối tượng đó |
| Đổi CS201 sang CS205 là được thêm hai lượt | Đếm theo mã thay vì nhóm tương đương; vượt giới hạn toàn quá trình | Tra EQ-DB-2027 đúng phạm vi, gộp lượt DB-CORE, không tự gộp các môn chỉ giống tên |
| Đủ quyền thì bỏ qua lịch hoặc xác nhận cả hai người tranh suất cuối | Nhầm kiểm tra học vụ với chốt lớp; phát sinh trùng lịch hoặc vượt 40 chỗ | Xét lớp riêng, kiểm tra lại lúc xác nhận, chỉ một người nhận chỗ cuối; người còn lại hết chỗ hoặc chờ theo quy định |
| Vào hàng chờ là đã dùng lượt và chắc chắn được nhận sau hạn | Nhầm yêu cầu chờ với đăng ký hiệu lực; mất lượt oan và vượt cửa sổ đăng ký | Chưa tính lượt khi chờ; lúc có chỗ phải xét lại quyền, lịch, tải học và căn cứ nhận chỗ muộn nếu đã hết hạn |
| Ghi đè D bằng B rồi cộng thêm 3 tín chỉ | Nhầm chọn kết quả sử dụng với tạo thành tích mới; mất dấu vết và tăng sai tín chỉ | Giữ cả hai kết quả, chọn B theo chính sách, yêu cầu CS201 vẫn đáp ứng bằng đúng 3 tín chỉ |

## Bài thực hành

### Dữ kiện dùng chung

Dùng đúng KTPM-2025.1 và AM-CTD-2027.1 ở mục 4. Các tình huống độc lập, không cộng dồn số lượt giữa các dòng.

Ngoại trừ dữ kiện thay đổi trong bảng, giả sử sinh viên đang học, chưa được công nhận tốt nghiệp; CS101 đã đạt; CS201 có kết quả D đã chốt còn hiệu lực; chưa dùng lượt cải thiện nào; không có chặn tài chính; không có đăng ký đang hoạt động cùng nhóm; đang trong hạn đăng ký; lớp được chọn không trùng lịch, còn chỗ và được mở hợp lệ. Sinh viên đã có 15 tín chỉ trong kỳ, học phần đăng ký có 3 tín chỉ. Mỗi ca là một hồ sơ riêng thuộc đúng cơ sở và phạm vi chính sách tại mục 4, không dùng lịch sử của sản phẩm mẫu cho các bài này.

| Ca | Dữ kiện thay đổi |
|---|---|
| A | Chưa có lượt cải thiện nào được tính |
| B | Kết quả đang được chọn là B; trong lịch sử vẫn có một kết quả D |
| C | Đã dùng hai lượt cải thiện thuộc DB-CORE |
| D | Có một lần đăng ký cải thiện trước đây còn hiệu lực tại mốc khóa danh sách, trong đó đã thi hai lần; không có lượt nào khác |
| E | Kết quả nguồn là CR do công nhận tín chỉ, không có điểm chữ D hoặc C tại trường |
| F | Đã dùng một lượt; lượt thứ hai chỉ đang ở danh sách chờ, chưa được xác nhận |
| G | Lớp được chọn trùng một buổi học bắt buộc cùng tuần của lớp đã đăng ký |
| H | CS201 không mở, muốn dùng CS205 theo EQ-DB-2027 đúng phạm vi |
| I | Điểm D mới là điểm tạm, chưa chốt |
| J | Lớp chỉ còn một chỗ, hai sinh viên độc lập cùng đủ điều kiện và cùng xác nhận |
| K | Đang có 16 tín chỉ trong kỳ thay vì 15 |
| L | Sinh viên đang bảo lưu, các điều kiện khác không đổi |

### Bài 1. Phân loại căn cứ và quyền cải thiện

Dùng riêng các ca A, B, I, L trong bảng. Lập bốn dòng kết quả gồm: quyền cải thiện, khả năng xác nhận lớp hiện tại, căn cứ quyết định và bước tiếp theo. Phân biệt rõ từ chối theo chính sách với chưa đủ căn cứ; tính tải học nếu có thể xác nhận.

### Bài 2. Kiểm đếm lượt và phân biệt nguồn kết quả

Dùng riêng các ca C, D, E, F. Lập bảng số lượt đã tính, số lượt còn có thể dùng và kết luận luồng xử lý. Với F, bổ sung hai mốc: đang chờ chỗ và sau khi được nhận chỗ nhưng chưa tới khóa danh sách; giải thích lúc nào lượt mới phát sinh. Với E, không quy đổi CR thành điểm chữ để lấp dữ liệu thiếu.

### Bài 3. Xét lớp có xung đột hoặc học phần thay thế

Dùng riêng các ca G, H, K. Mỗi ca cần hai kết luận tách biệt về quyền và lớp. Tính tải học của K; với H, nêu căn cứ cho phép dùng CS205 và dữ liệu còn phải kiểm tra trước xác nhận, đặc biệt bộ tiên quyết của học phần thay thế. Không tự suy rằng EQ-DB-2027 miễn mọi điều kiện lớp.

### Bài 4. Nghiệm thu suất cuối và tái xét khi nhận chỗ

Dùng ca J với lớp chỉ tiêu 40 đang có 39 đăng ký được xác nhận. Hai hồ sơ đều chưa dùng lượt, cùng đủ điều kiện và gửi yêu cầu độc lập. Viết bốn tiêu chí chấp nhận cho: tranh chỗ cuối, gửi lại cùng yêu cầu, người thua vào danh sách chờ và chuyển chờ sang nhận chỗ. Trong một nhánh kiểm thử riêng, trước lúc người chờ nhận chỗ, phúc khảo làm D thành B đã chốt có hiệu lực; nêu kết quả xét lại và số lượt của người này. Không mặc định được nhận chỗ muộn sau hạn đăng ký.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Ca | Kết luận và căn cứ | Bước tiếp theo |
|---|---|---|
| A | Đủ quyền, lớp có thể xác nhận; 15 + 3 = 18 tín chỉ đạt giới hạn | Kiểm tra lại lúc xác nhận; chưa tính lượt cho đến mốc khóa danh sách |
| B | Không đủ quyền vì B đang được chọn ngoài dải D/C | Không dùng D lịch sử để vượt quy tắc, không tạo đăng ký cải thiện |
| I | Chưa đủ căn cứ vì D chưa chốt, khác với đã chốt nhưng không đủ điều kiện | Chờ kết quả được phê duyệt rồi xét lại; không bảo đảm giữ chỗ |
| L | Bảo lưu không thuộc trạng thái đang học của luồng thông thường | Xử lý trạng thái học vụ đúng thẩm quyền, không tự bỏ chặn để đăng ký |

**Bài 2.**

| Ca | Lượt và kết luận | Giải thích |
|---|---|---|
| C | Đã dùng 2, còn 0; không đủ quyền | Giới hạn theo DB-CORE trong toàn quá trình học, không theo từng mã môn |
| D | Đã dùng 1, còn 1; có thể xét lượt thứ hai | Lần đăng ký trước còn hiệu lực tại khóa danh sách nên tính một lượt, dù đã thi hai lần |
| E | Theo dữ kiện chung đã dùng 0, nhưng không thuộc luồng cải thiện thông thường | CR không phải D/C học tại trường; số lượt còn trống không tạo quyền cho nguồn kết quả bị loại trừ, cần quy trình riêng nếu trường cho phép |
| F | Đã dùng 1, còn 1; danh sách chờ chưa bảo đảm đăng ký | Khi nhận chỗ phải xét lại; nếu xác nhận thì đăng ký chiếm quyền còn lại, nhưng chỉ ghi lượt thứ hai khi còn hiệu lực tại khóa danh sách |

Ở F, vào hàng chờ, được xác nhận và bị tính lượt là ba mốc khác nhau; không lấy lần thi hay yêu cầu chờ làm lượt đã dùng.

**Bài 3.**

| Ca | Quyền và lớp | Hướng xử lý có căn cứ |
|---|---|---|
| G | Đủ quyền cải thiện nhưng không xác nhận lớp trùng lịch | Chọn lớp khác rồi kiểm tra lại toàn bộ; đủ quyền không miễn xung đột thời gian |
| H | Có căn cứ xét CS205 thay CS201 nhờ EQ-DB-2027 đúng phạm vi | Xác minh bộ tiên quyết áp dụng, lịch, tải học, chỗ và các chặn trước xác nhận; không kết luận chắc chắn có chỗ chỉ từ quyết định tương đương |
| K | Đủ quyền nhưng 16 + 3 = 19 vượt 18 tín chỉ | Giảm tải học bằng thay đổi đăng ký hợp lệ hoặc có ngoại lệ đúng phạm vi; không bỏ 3 tín chỉ cải thiện khỏi tải kỳ |

**Bài 4.** Bốn tiêu chí chấp nhận tương ứng:

1. Hai hồ sơ hợp lệ cùng xác nhận một chỗ thì chỉ một hồ sơ được nhận; lớp đạt 40/40, không 41/40. Dữ kiện không đủ xác định người thắng cụ thể vì chưa nêu quy tắc ưu tiên.
2. Người đã nhận chỗ gửi lại cùng yêu cầu thì trả về đăng ký đã có, không tạo đăng ký thứ hai hoặc tiêu thụ thêm lượt, vì không có một sự kiện tham gia học mới.
3. Người chưa nhận chỗ được thông báo hết chỗ hoặc chờ theo chính sách; khi đang chờ, chưa có đăng ký học được xác nhận và số lượt đã tính vẫn là 0.
4. Có chỗ trống thì người chờ chỉ được xác nhận sau khi xét lại quyền, tiên quyết, lịch, tải học, chặn, trùng nhóm và thời hạn. Nếu nhận chỗ thành công, lượt vẫn chỉ được ghi khi đăng ký còn hiệu lực tại khóa danh sách. Trong nhánh phúc khảo, B mới có hiệu lực làm mất quyền theo dải D/C nên không chuyển sang xác nhận, số lượt đã tính vẫn 0; không được dùng D cũ. Nếu đã hết hạn, cần căn cứ nhận chỗ muộn, không suy ra quyền đó từ vị trí hàng chờ.

</details>

## 14. Các câu hỏi nghiệp vụ phải chốt với cơ sở đào tạo

Trước khi đưa chức năng vào sử dụng, cần có câu trả lời có căn cứ cho các câu hỏi sát nghiệp vụ sau:

1. Học phần đã đạt nào được cải thiện? Có loại học phần bị loại trừ không?
2. Xét dải điểm trên kết quả đang dùng hay một kết quả cụ thể trong lịch sử?
3. Kết quả đang phúc khảo có tiếp tục làm căn cứ không? Khi đổi điểm thì xử lý đăng ký mới thế nào?
4. Giới hạn tính theo học phần, nhóm tương đương, chương trình hay toàn quá trình học?
5. Sự kiện nào tiêu thụ lượt? Hủy, rút học, chuyển lớp và lớp bị trường hủy được xử lý ra sao?
6. Có cho cải thiện kết quả công nhận tín chỉ, miễn học hoặc học ở chương trình khác không?
7. Khi chương trình của khóa thay đổi hoặc học phần ngừng mở, quyết định nào cho phép dùng học phần thay thế?
8. Điều kiện tiên quyết nào áp dụng khi cải thiện và khi học phần thay thế có yêu cầu khác?
9. Học cải thiện được tính vào giới hạn tín chỉ, học phí và ưu tiên xếp chỗ như thế nào?
10. Kết quả thấp hơn, bằng điểm cũ hoặc không đạt sẽ ảnh hưởng kết quả được sử dụng ra sao?
11. Có thể cải thiện trong thời gian xét tốt nghiệp không? Điểm được chốt vào đợt nào?
12. Ai được phê duyệt ngoại lệ, và ngoại lệ được miễn chính xác điều kiện nào?

Mục tiêu là có một quyết định học vụ giải thích được: **đúng sinh viên, đúng kết quả, đúng chương trình theo khóa, đúng phiên bản chính sách và đúng lần đăng ký**. Sau đó mới xét đến lớp cụ thể và xác nhận chỗ học. Cách phân tách này bảo vệ cả quyền lợi sinh viên lẫn tính nhất quán của dữ liệu đào tạo.

## Câu hỏi tự kiểm tra

1. Vì sao sinh viên có quyền cải thiện nhưng vẫn có thể không đăng ký được lớp còn hiển thị chỗ trống?
2. Lần thi, lần đăng ký và lượt cải thiện được tính khác nhau như thế nào?
3. Khi sinh viên đăng ký năm 2027, có được tự dùng chương trình khóa 2027 thay cho KTPM-2025.1 không? Vì sao?
4. Phúc khảo đang được xử lý có tự làm kết quả đã chốt mất hiệu lực không? Cần dựa vào điều gì?
5. Vì sao quyết định tương đương dùng cho tốt nghiệp chưa đủ để kết luận được cải thiện điểm bằng môn thay thế?
6. Với chính sách giả định, điểm cải thiện F ảnh hưởng điểm được chọn, tín chỉ tích lũy và số lượt như thế nào nếu đăng ký đã qua mốc tính lượt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quyền là tầng học vụ; lớp còn phụ thuộc lịch, tiên quyết, tải học, chặn và số chỗ tại thời điểm xác nhận. Hiển thị còn chỗ chỉ là dữ liệu xem trước, người khác có thể đã nhận suất cuối nên phải kiểm tra lại.
2. Lần thi là sự kiện đánh giá thuộc lần đăng ký; lần đăng ký ghi nhận việc tham gia học một lớp với mục đích cụ thể. Lượt cải thiện được tính từ đăng ký thỏa sự kiện chính sách, ở đây là còn hiệu lực tại khóa danh sách; vì thế không đếm mỗi lần thi hay lần gửi yêu cầu thành một lượt.
3. Không. Năm đăng ký không đổi chương trình theo khóa; phải dùng KTPM-2025.1 hoặc phiên bản đã có quyết định áp dụng chính thức cho sinh viên. Chính sách đăng ký cũng cần đúng cơ sở, đối tượng, kỳ và điều khoản chuyển tiếp chứ không chỉ đúng năm ban hành.
4. Không tự động. Phải dựa vào quy định về hiệu lực kết quả và quyết định phúc khảo hoặc tạm dừng sử dụng; hồ sơ đang chờ xử lý khác với kết quả đã bị thay thế. Nếu kết quả đổi, cần xét tác động theo mốc trước hay sau xác nhận.
5. Mỗi quyết định có phạm vi và mục đích riêng. Cho dùng tín chỉ đáp ứng tốt nghiệp chưa chắc cho dùng điểm để cải thiện điểm trung bình, hoặc gộp lượt giữa hai mã; cần căn cứ nêu rõ mục đích, chương trình, khóa và kỳ áp dụng.
6. AM-CTD-2027.1 giữ D cũ nếu D vẫn còn hiệu lực vì chọn điểm cao nhất; yêu cầu CS201 vẫn tích lũy đúng 3 tín chỉ. Lượt vẫn đã tiêu thụ vì đăng ký qua mốc tính lượt; cải thiện không thành công không tự hoàn lại lượt, cũng không xóa F khỏi lịch sử.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ xác định được cơ sở đào tạo, hệ, khóa, ngành, kỳ, chương trình và phiên bản chính sách đúng phạm vi.
- [ ] Kết quả nguồn có lần đăng ký, phiên bản, trạng thái chốt và hiệu lực; kiểm tra dải điểm trên kết quả đang được chọn.
- [ ] Điểm tạm, phúc khảo đang xử lý, điểm đã thay thế và CR dẫn đến kết luận khác nhau có căn cứ.
- [ ] Lượt tính theo đơn vị của chính sách và nhóm tương đương đã duyệt; hai lần thi không bị tính thành hai lượt.
- [ ] Phân biệt danh sách chờ, đăng ký chiếm quyền, lượt đã tính và xử lý hủy trước / rút sau mốc khóa danh sách.
- [ ] CS205 chỉ được dùng khi EQ-DB-2027 đúng phạm vi, đúng mục đích và đã xác minh bộ tiên quyết phải áp dụng.
- [ ] Kiểm tra trùng lịch theo ngày, tuần và giờ thực tế; chưa có lịch thi thì không hứa đã loại hết xung đột thi.
- [ ] Tải học tính cả tín chỉ cải thiện; các ca 15 + 3 và 16 + 3 cho kết luận lần lượt 18 đạt và 19 vượt giới hạn.
- [ ] Ca tranh suất cuối không vượt chỉ tiêu; gửi lại cùng yêu cầu không nhân đôi đăng ký hoặc lượt; chuyển hàng chờ luôn xét lại điều kiện và thời hạn.
- [ ] Thay điểm do phúc khảo sau xác nhận tạo hồ sơ xử lý chuyển tiếp, không tự hủy đăng ký hoặc thay đổi học phí khi chưa có căn cứ.
- [ ] Cách dùng điểm mới và học phí được thông báo trước xác nhận; giữ lịch sử kết quả, không nhân đôi tín chỉ tích lũy và không hứa điểm kịp kỳ xét tốt nghiệp khi chưa có mốc chốt.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu và so sánh quy tắc, không phải căn cứ gán AM-CTD-2027.1 cho một trường thực tế. Khi phân tích hồ sơ thật phải lấy quy chế, quyết định và phiên bản áp dụng tại cơ sở đó.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**, phần đánh giá kết quả học tập và học lại để cải thiện điểm. Tra cứu khung quy định để tách kết quả đã đạt, việc đăng ký học lại và cách dùng điểm theo quy chế cơ sở đào tạo; tìm văn bản và sửa đổi liên quan tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
2. **Arizona State University, Academic Catalog, “Repeating courses” trong Undergraduate Academic Policies.** Tra cứu cách một cơ sở quy định phạm vi học lại, giới hạn và tác động của điểm lần học mới; dùng làm ví dụ đối chiếu, không chuyển quy tắc sang tình huống An Minh. Nguồn chính thức: [ASU Academic Catalog](https://catalog.asu.edu/).
3. **University of California, Berkeley, Academic Senate, Regulation A201: Grades.** Tra cứu phần học lại học phần và cách xử lý điểm, lịch sử học tập để phân biệt quyền đăng ký với kết quả được dùng tính điểm trung bình; không mặc định chính sách của Berkeley là quy định Việt Nam. Nguồn chính thức: [Berkeley Academic Senate](https://academic-senate.berkeley.edu/).
