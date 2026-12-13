# Tổng hợp mã mới và toàn bộ mã mà không đánh đồng

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã liên tục vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Báo cáo chất lượng cần giúp hai nhóm người đọc trả lời hai câu hỏi: thay đổi hiện tại có đưa thêm rủi ro vào codebase không, và chất lượng tổng thể của codebase đang ở mức nào?

Hai câu hỏi này liên quan nhưng không giống nhau. **New Code** phản ánh phần mã được xác định là mới so với baseline; **Overall Code** phản ánh toàn bộ phạm vi mã hiện được phân tích. New Code thường là một tập con của Overall Code. Vì vậy, báo cáo cần trình bày hai phạm vi riêng, giải thích định nghĩa và mốc so sánh, không cộng hai tập số liệu như thể chúng không giao nhau.

Nếu chỉ nhìn Overall Code, một dự án lâu năm có thể có nhiều nợ kỹ thuật khiến mọi thay đổi mới bị chìm trong số liệu cũ. Nếu chỉ nhìn New Code, nhóm có thể giữ được chất lượng thay đổi mới nhưng không nhận ra nợ kỹ thuật tổng thể đang tăng hoặc các hotspot cũ chưa được xử lý. Báo cáo hữu ích cần đặt hai góc nhìn cạnh nhau, giải thích cách tính metric và chỉ ra hành động phù hợp với từng phạm vi.

Bài học này trình bày cách phân biệt New Code và Overall Code, chọn baseline, tổng hợp issue và metric, đọc xu hướng, tránh đếm trùng, thiết kế dashboard và báo cáo cho PR, module và toàn dự án.

## 1. Hai phạm vi trả lời hai câu hỏi khác nhau

### 1.1. New Code là gì?

New Code là phần mã được công cụ xác định là mới theo một mốc tham chiếu (baseline) và chính sách của dự án. Phạm vi này có thể được xác định từ:

- Dòng được thêm hoặc sửa so với nhánh đích của PR.
- Thay đổi kể từ một commit hoặc phiên bản phát hành.
- Mã được tạo trong một khoảng thời gian cấu hình.
- Quy tắc xác định New Code riêng của nền tảng.

Định nghĩa cụ thể phụ thuộc công cụ và cấu hình. Có nền tảng tính dòng được thêm và sửa; có nền tảng tập trung vào dòng mới; một số metric chỉ hỗ trợ New Code theo một số loại phân tích nhất định. Không nên mặc định mọi scanner đều dùng cùng một thuật toán.

New Code thường được dùng để đánh giá chất lượng thay đổi hiện tại, ví dụ:

- Có issue mới nghiêm trọng không?
- Coverage của phần thay đổi có đạt yêu cầu không?
- PR có đưa thêm duplication không?
- Các rule quan trọng có bị vi phạm trong phần mới không?
- Quality Gate của PR có Passed không?

### 1.2. Overall Code là gì?

Overall Code là toàn bộ phạm vi mã được đưa vào lần phân tích hiện tại, theo source scope, ngôn ngữ, exclusions và cấu hình của dự án.

Phạm vi này có thể bao gồm:

- Mã cũ chưa thay đổi.
- Mã được thêm hoặc sửa gần đây.
- Mã trong các module được phân tích.
- Các tệp được tính vào metric tương ứng.
- Các khu vực vẫn còn issue từ những lần phân tích trước.

Overall Code giúp trả lời:

- Dự án còn bao nhiêu issue đang mở?
- Coverage toàn bộ mã đủ điều kiện đang ở mức nào?
- Duplication tổng thể có xu hướng tăng hay giảm?
- Module nào có complexity hoặc issue density cao?
- Nợ kỹ thuật cũ đang tập trung ở đâu?
- Chất lượng codebase thay đổi ra sao qua các release?

### 1.3. New Code thường nằm bên trong Overall Code

Có thể hình dung tập mã được phân tích như sau:

~~~text
Overall Code
+--------------------------------------------------+
|                                                  |
|   Legacy / Existing Code                         |
|   +------------------------------------------+   |
|   |                                          |   |
|   |       New Code theo baseline             |   |
|   |       +--------------------------+       |   |
|   |       | Dòng thêm hoặc sửa       |       |   |
|   |       +--------------------------+       |   |
|   |                                          |   |
|   +------------------------------------------+   |
|                                                  |
+--------------------------------------------------+
~~~

Sơ đồ chỉ mô tả quan hệ khái niệm. Tùy cách nền tảng phân loại dòng và issue, ranh giới có thể khác. Điểm quan trọng là New Code không phải một tập độc lập để cộng thêm vào Overall Code. Khi báo cáo cả hai, phải nêu rõ quan hệ tập con và định nghĩa đang dùng.

### 1.4. Hai phạm vi cần hai loại hành động

| Phạm vi | Câu hỏi chính | Hành động thường phù hợp |
|---|---|---|
| New Code | Thay đổi hiện tại có làm chất lượng xấu đi hoặc tạo vấn đề mới không? | Sửa trong PR, bổ sung test, review rule, đáp ứng Quality Gate |
| Overall Code | Nợ kỹ thuật và chất lượng tổng thể đang ở đâu? | Lập backlog, ưu tiên hotspot, lập kế hoạch cải thiện theo module |
| Cả hai | Thay đổi mới tác động thế nào đến tình trạng tổng thể? | So sánh snapshot trước/sau và ghi nhận thay đổi scope |

Một PR có thể đạt New Code Gate trong khi Overall Code vẫn có nhiều issue cũ. Điều này không mâu thuẫn: PR đã không làm tăng vấn đề theo chính sách mới, còn nợ kỹ thuật cũ vẫn cần được quản lý.

## 2. Baseline quyết định phạm vi New Code

Baseline là mốc so sánh để xác định phần mã mới. Chọn baseline không rõ ràng sẽ làm báo cáo New Code thiếu nhất quán, khiến cùng một thay đổi có thể bị phân loại khác nhau giữa các lần phân tích.

### 2.1. Các cách xác định baseline

| Cách xác định | Ý nghĩa | Trường hợp thường dùng |
|---|---|---|
| So sánh với nhánh đích | Đo phần thay đổi của PR so với target branch | PR validation |
| So sánh với commit | Dùng một revision cụ thể làm mốc | Branch hoặc migration có mốc cố định |
| So sánh với release | Đo thay đổi kể từ phiên bản phát hành | Theo dõi chất lượng trong chu kỳ release |
| Theo khoảng thời gian | Xác định mã mới theo ngày hoặc thời gian | Dashboard theo chu kỳ |
| Cơ chế tự động của nền tảng | Nền tảng chọn mốc theo cấu hình dự án | Dự án dùng mặc định của sản phẩm |

Nhóm nên chọn baseline phù hợp với workflow Git, nhịp phát hành và cách quality gate được áp dụng. Không nên thay baseline chỉ để làm số liệu New Code đẹp hơn.

### 2.2. Baseline của PR và baseline của dashboard có thể khác nhau

PR thường so sánh nhánh nguồn với nhánh đích. Dashboard dự án có thể dùng release baseline hoặc khoảng thời gian. Vì vậy, con số New Code trên PR không nhất thiết bằng con số New Code trên dashboard toàn dự án.

Khi trình bày báo cáo, phải ghi rõ:
- Phạm vi project và branch.
- Baseline hoặc target branch.
- Commit hoặc release mốc.
- Khoảng thời gian nếu có.
- Thời điểm analysis.
- Định nghĩa New Code của công cụ.

Nếu báo cáo không ghi baseline, người đọc khó biết metric đang đo thay đổi nào.

### 2.3. Baseline sai có thể làm lệch cả báo cáo

Một số nguyên nhân:

- Pipeline checkout sai target branch.
- Shallow clone thiếu lịch sử Git hoặc merge base.
- Main branch thay đổi nhưng cấu hình dự án chưa cập nhật.
- Release baseline không được cập nhật sau phát hành.
- SCM metadata không được truyền vào scanner.
- Rename hoặc move file không được nhận diện như mong đợi.
- Formatter làm diff xuất hiện nhiều dòng thay đổi ngoài ý muốn.

Khi New Code tăng đột biến, hãy kiểm tra diff, lịch sử SCM, branch metadata và baseline trước khi kết luận code vừa thêm nhiều vấn đề.

### 2.4. Ghi lại thay đổi baseline

Mỗi lần đổi baseline nên lưu:

- Mốc cũ và mốc mới.
- Lý do thay đổi.
- Project và branch bị ảnh hưởng.
- Ngày hiệu lực.
- Người phê duyệt.
- Metric hoặc issue nào có thể được phân loại lại.

Báo cáo theo thời gian cần đánh dấu lần thay đổi này. Nếu không, người đọc có thể hiểu nhầm biến động do baseline là cải thiện hoặc suy giảm chất lượng mã.

## 3. Không cộng New Code và Overall Code thành một tổng

Đây là lỗi diễn giải phổ biến. Nếu New Code là tập con của Overall Code, cộng hai số đếm sẽ đếm một phần dữ liệu hai lần.

Ví dụ:

- Overall Code có 120 issue đang mở.
- Trong đó 18 issue được phân loại thuộc New Code.

Không thể kết luận dự án có 138 issue bằng cách cộng 120 và 18. Số 18 đã nằm trong 120 nếu hai báo cáo dùng cùng phạm vi và cùng định nghĩa issue.

Cách trình bày phù hợp:

| Chỉ số | New Code | Overall Code | Cách hiểu |
|---|---:|---:|---|
| Open issues | 18 | 120 | 18 là phần issue thuộc New Code trong tổng 120 |
| Coverage | 86% | 74% | Hai tỷ lệ dùng phạm vi dòng khác nhau |
| Duplication density | 2,1% | 9,4% | New Code phản ánh phần mới, Overall phản ánh toàn phạm vi |
| Complexity | Theo khả năng báo cáo của công cụ | Theo khả năng báo cáo của công cụ | Phải nêu metric và đơn vị; không phải nền tảng nào cũng hỗ trợ cùng cách tính |

Không phải mọi công cụ đều có metric New Code cho mọi loại chỉ số. Nếu không có số liệu, hãy ghi “không được hỗ trợ” hoặc “không áp dụng” theo đúng nguyên nhân; không tự suy ra bằng cách lấy Overall trừ một phần khác.

### 3.1. Phân biệt số mới phát sinh và số đang tồn tại

Một báo cáo có thể chứa ít nhất ba loại số liệu issue:

- **New issues introduced:** số issue mới được tạo trong kỳ hoặc trong thay đổi.
- **Open issues in New Code:** issue hiện còn mở và thuộc phạm vi New Code theo baseline.
- **Open issues in Overall Code:** toàn bộ issue hiện còn mở trong phạm vi phân tích.

Ba số này không thể thay thế lẫn nhau. Một issue được tạo trong PR trước có thể vẫn là issue mới trong phạm vi release, nhưng không còn thuộc PR hiện tại. Một issue mới được sửa và đóng trong cùng kỳ có thể xuất hiện trong số phát sinh nhưng không còn nằm trong số open cuối kỳ.

Khi báo cáo, cần ghi rõ đây là flow (phát sinh trong kỳ) hay stock (tồn tại tại thời điểm snapshot).

### 3.2. Tránh cộng số issue giữa các lần phân tích

Một PR có thể được phân tích nhiều lần khi developer push thêm commit. Cùng một finding có thể xuất hiện trong nhiều analysis snapshot. Nếu cộng số issue của tất cả lần chạy, báo cáo sẽ đếm lặp.

Để tổng hợp phát sinh, cần chọn quy tắc:
- Chỉ tính analysis cuối cùng của mỗi revision được chấp nhận.
- Theo dõi issue bằng định danh ổn định nếu nền tảng hỗ trợ.
- Phân biệt issue được tạo, cập nhật, chuyển trạng thái và đóng.
- Không cộng các snapshot như thể chúng là sự kiện độc lập.

## 4. Cách tổng hợp các metric theo từng phạm vi

Không phải metric nào cũng được tổng hợp bằng cùng một phép tính. Số đếm, tỷ lệ, điểm complexity và phân bố cần được xử lý riêng.

### 4.1. Issue count

Với issue count, có thể đếm issue duy nhất theo project hoặc module nếu:

- Cùng một bộ lọc trạng thái.
- Cùng định nghĩa severity và category.
- Cùng thời điểm snapshot.
- Không trùng issue giữa các module hoặc branch.
- Có quy tắc xác định issue thuộc New Code hay Overall.

Nếu cùng một finding xuất hiện ở nhiều branch hoặc analysis, cần chọn phạm vi duy nhất để tránh đếm lặp.

### 4.2. Coverage

Coverage là tỷ lệ phần mã đủ điều kiện được test thực thi, theo định nghĩa công cụ. Khi tổng hợp nhiều module, không nên lấy trung bình phần trăm coverage của từng module nếu quy mô module khác nhau.

Ví dụ:

| Module | Lines to cover | Covered lines | Coverage |
|---|---:|---:|---:|
| A | 100 | 60 | 60% |
| B | 400 | 360 | 90% |
| Tổng | 500 | 420 | 84% |

Trung bình cộng 60% và 90% là 75%, nhưng không phản ánh tỷ lệ trên tổng số dòng. Coverage tổng được tính:

\[
\text{Coverage tổng} =
\frac{\sum \text{Covered lines}}
{\sum \text{Lines to cover}}
\times 100\%
\]

\[
= \frac{60 + 360}{100 + 400} \times 100\% = 84\%
\]

Khi tính New Code coverage, phải dùng numerator và denominator thuộc đúng New Code scope. Không lấy coverage Overall trừ coverage New Code hoặc lấy trung bình hai tỷ lệ.

### 4.3. Duplication

Duplication density thường dựa trên số dòng được tính là trùng lặp và tổng số dòng đủ điều kiện trong phạm vi. Cách đếm cụ thể phụ thuộc nền tảng.

Khi tổng hợp các module, nếu metric có numerator và denominator rõ, nên cộng các thành phần rồi tính lại tỷ lệ:

\[
\text{Duplication density} =
\frac{\sum \text{Duplicated lines}}
{\sum \text{Eligible lines}}
\times 100\%
\]

Không lấy trung bình phần trăm duplication của từng module nếu kích thước module khác nhau. Đồng thời cần bảo đảm các clone group xuyên module không bị đếm lặp hoặc bỏ sót theo cách công cụ định nghĩa.

### 4.4. Complexity

Complexity có nhiều loại: cyclomatic, cognitive, nesting hoặc metric riêng của analyzer. Cần nêu:
- Loại complexity.
- Đơn vị đo (hàm, phương thức, lớp hay module).
- Cách tổng hợp.
- Ngưỡng hoặc phân loại.
- Phạm vi New Code hay Overall.

Tổng điểm complexity của nhiều hàm không tự động thể hiện khả năng bảo trì. Trung bình cũng có thể che khuất một vài hotspot rất cao. Báo cáo nên xem phân bố, số hàm vượt ngưỡng, giá trị cao nhất và vị trí các hotspot.

Nếu nền tảng chỉ cung cấp issue complexity trên từng hàm, không tự tạo một “complexity tổng” bằng cách cộng điểm rồi coi đó là thước đo duy nhất.

### 4.5. Không phải mọi metric đều có thể tổng hợp

Một số metric có cách tính hoặc mẫu số riêng. Trước khi tổng hợp, xác định:
- Metric là số đếm, tỷ lệ, thời gian, điểm hay trạng thái.
- Có numerator/denominator hay không.
- Có thể cộng các thành phần không.
- Có bị overlap giữa module không.
- Có cùng analyzer và phiên bản không.
- Có cùng source scope và exclusions không.

Nếu không thể tổng hợp có ý nghĩa, hãy báo cáo theo module hoặc dùng phân bố thay vì tạo một số tổng giả tạo.

## 5. Báo cáo issue theo New Code và Overall Code

Issue report nên tách các góc nhìn nhưng giữ được liên kết giữa chúng.

### 5.1. New Code issue

New Code issue giúp reviewer biết thay đổi hiện tại đưa vào vấn đề gì. Có thể nhóm theo:
- Severity hoặc impact.
- Category: bug, vulnerability, code smell hoặc nhóm của nền tảng.
- Rule ID.
- Module và file.
- Trạng thái.
- Owner.
- PR hoặc commit tạo issue.

Với PR, ưu tiên issue mới và issue bị thay đổi trực tiếp. Không nên làm người review phải đọc toàn bộ backlog legacy để hiểu gate hiện tại.

### 5.2. Overall issue

Overall issue report phục vụ quản lý nợ kỹ thuật. Nên hiển thị:
- Tổng issue đang mở.
- Phân bố theo severity/category.
- Module có nhiều issue hoặc issue nghiêm trọng.
- Issue aging.
- Issue được tạo, xử lý và đóng trong kỳ.
- Issue có owner và ticket.
- Các ngoại lệ hoặc accepted risk còn hiệu lực.

Số issue tổng thể không tự cho biết chất lượng tốt hay xấu nếu không có quy mô và rủi ro. Một module lớn có thể có nhiều issue hơn module nhỏ nhưng mật độ thấp hơn; một issue bảo mật nghiêm trọng có thể cần ưu tiên hơn hàng chục code smell nhỏ.

### 5.3. Phân biệt stock và flow

- **Stock:** số issue đang mở tại một thời điểm.
- **Flow:** số issue mới, số issue được xử lý hoặc số issue đóng trong một khoảng thời gian.

Ví dụ, đầu tháng có 100 issue mở; trong tháng phát sinh 15 issue mới và đóng 22 issue. Nếu không có thay đổi phân loại hoặc scope khác, cuối tháng còn 93 issue. Báo cáo nên thể hiện cả phát sinh và xử lý, không chỉ một snapshot cuối kỳ.

### 5.4. Issue cũ vẫn có thể ảnh hưởng New Code khi được sửa

Một dòng mã cũ được chỉnh sửa có thể được xem là New Code theo cách công cụ xác định. Khi đó, finding liên quan có thể được phân loại lại hoặc xuất hiện trong scope mới. Điều này không có nghĩa toàn bộ issue cũ trong tệp tự động trở thành issue mới.

Báo cáo cần nêu baseline và quy tắc nhận diện. Khi issue chuyển trạng thái, hãy phân biệt:
- Finding cũ đã được sửa.
- Finding mới phát sinh trong phần thay đổi.
- Finding cũ vẫn còn tồn tại.
- Finding được di chuyển hoặc fingerprint thay đổi.
- Finding bị suppress hoặc accepted theo ngoại lệ.

## 6. Báo cáo coverage mà không che khuất nợ cũ

Coverage là metric dễ bị diễn giải sai nếu chỉ hiển thị một tỷ lệ.

### 6.1. New Code coverage

New Code coverage trả lời: phần mã được xác định là mới đã được test thực thi đến mức nào? Metric này hữu ích cho PR và release vì khuyến khích test phần logic vừa thêm hoặc sửa.

Cần xem:
- Lines to cover hoặc điều kiện cần cover.
- Covered lines.
- Branch coverage nếu được báo cáo.
- Report có thuộc đúng commit không.
- New Code scope có đúng không.
- Các file có bị loại khỏi coverage không.

Coverage cao không chứng minh test assertions tốt hoặc mọi trường hợp nghiệp vụ đã được kiểm tra. Cần xem test cases và rủi ro của logic.

### 6.2. Overall coverage

Overall coverage phản ánh phạm vi mã đủ điều kiện trong toàn bộ project. Nó giúp theo dõi nợ test cũ và xu hướng dài hạn.

Overall coverage có thể giảm khi:
- Thêm nhiều mã chưa có test.
- Scope được mở rộng.
- Exclusions được thu hẹp.
- Report mới đầy đủ hơn và đưa thêm source vào mẫu số.

Overall coverage có thể tăng khi:
- Bổ sung test cho mã cũ.
- Xóa mã không còn sử dụng.
- Scope hoặc exclusions thay đổi.
- Report thiếu trước đó được khôi phục.

Vì vậy, cần đọc cùng số dòng đủ điều kiện và covered lines, không chỉ tỷ lệ phần trăm.

### 6.3. Ví dụ New Code đạt nhưng Overall thấp

Giả sử một service có:
- Overall coverage: 58%.
- New Code coverage trong PR: 92%.
- Quality Gate New Code: Passed.

Đây có thể là kết quả hợp lý: PR có test tốt, nhưng nhiều mã cũ vẫn thiếu test. Báo cáo cần cho thấy hai điều:
- PR hiện tại đáp ứng mục tiêu coverage cho thay đổi.
- Dự án còn khoản debt coverage cần được lập kế hoạch.

Không nên làm PR fail chỉ vì toàn bộ legacy code chưa đạt một ngưỡng mới nếu chính sách của nhóm tập trung vào New Code. Đồng thời cũng không nên coi Overall coverage 58% là vấn đề đã được giải quyết chỉ vì PR Passed.

### 6.4. Khi Overall tăng nhưng New Code giảm

Điều này có thể xảy ra khi nhóm bổ sung test cho mã cũ, nhưng PR mới có một phần logic chưa được bao phủ. Hai xu hướng không mâu thuẫn vì scope khác nhau.

Báo cáo nên chỉ ra:
- Overall coverage tăng do bao phủ thêm mã hiện hữu.
- New Code coverage giảm do phần thay đổi gần đây thiếu test.
- PR cần bổ sung test nếu gate hoặc policy yêu cầu.
- Backlog legacy vẫn đang được cải thiện.

## 7. Báo cáo duplication theo hai phạm vi

Duplication trên New Code giúp ngăn PR thêm bản sao mới. Duplication Overall cho biết mức độ lặp lại trong toàn codebase.

### 7.1. New Code duplication

Cần xác định:
- Số duplicated lines hoặc blocks trong New Code.
- Tổng số dòng đủ điều kiện của New Code.
- Ngưỡng gate.
- Các vị trí clone.
- Có phải boilerplate hoặc generated code không.
- Có cùng quy tắc nghiệp vụ và lý do thay đổi không.

Một PR có duplication thấp không chứng minh toàn bộ thiết kế tốt. Logic nghiệp vụ giống nhau nhưng viết khác cấu trúc có thể không được công cụ phát hiện.

### 7.2. Overall duplication

Overall duplication giúp xác định module có nhiều clone group và nợ bảo trì. Có thể xếp ưu tiên theo:
- Mức duplication.
- Số vị trí bản sao.
- Tần suất các bản sao cùng được sửa.
- Lịch sử lỗi do hành vi không nhất quán.
- Tầm quan trọng nghiệp vụ.
- Khả năng trích xuất abstraction phù hợp.

Không nên refactor chỉ để giảm tỷ lệ. Hai đoạn giống nhau nhưng thuộc hai miền nghiệp vụ thay đổi độc lập có thể nên giữ riêng.

### 7.3. Cùng tỷ lệ nhưng quy mô khác nhau

Module A có 5% duplication trên 1.000 dòng, tương đương khoảng 50 dòng được tính trùng. Module B có 5% trên 20.000 dòng, tương đương khoảng 1.000 dòng. Tỷ lệ giống nhau nhưng quy mô và vị trí cần điều tra có thể khác.

Báo cáo nên cho phép drill down đến số dòng, clone group và vị trí thay vì chỉ hiển thị density.

## 8. Báo cáo complexity theo New Code và Overall Code

Complexity có thể được báo cáo theo hàm, phương thức, lớp hoặc rule issue. Không phải công cụ nào cũng cung cấp cùng metric trên New Code.

### 8.1. New Code complexity

Khi có hỗ trợ, New Code complexity giúp review những hàm mới hoặc phần thay đổi tạo ra nhánh và luồng điều khiển khó hiểu. Cần xem:
- Hàm mới hoặc hàm bị sửa.
- Loại complexity.
- Số nhánh và nesting.
- Trách nhiệm của hàm.
- Test cho các đường đi quan trọng.
- Complexity có tăng vì logic nghiệp vụ cần thiết hay do thiết kế chưa rõ.

### 8.2. Overall complexity

Overall view giúp tìm hotspot lâu năm. Không nên chỉ sắp xếp theo điểm cao nhất. Hãy kết hợp:
- Complexity.
- Change frequency.
- Defect history.
- Coverage.
- Coupling/fan-out.
- Tác động nghiệp vụ.

Một hàm phức tạp nhưng ổn định và có test tốt có thể xếp sau hàm complexity vừa phải nhưng thay đổi thường xuyên và hay gây lỗi.

### 8.3. Tránh tạo một điểm tổng hợp thiếu ý nghĩa

Nếu báo cáo trộn cyclomatic và cognitive complexity thành một số mà không có cách chuẩn hóa rõ ràng, người đọc không thể diễn giải. Hãy hiển thị metric riêng, đơn vị và ngưỡng tương ứng.

Nếu cần một chỉ số hotspot nội bộ, phải công bố cách tính, trọng số và giới hạn; không gọi nó là metric gốc của scanner.

## 9. Cấu trúc một báo cáo chất lượng hữu ích

Một báo cáo tốt không chỉ là bảng số liệu. Nó cần cho biết phạm vi, thời điểm, baseline, thay đổi và hành động.

### 9.1. Phần tổng quan điều hành

Nên tóm tắt:
- Project và branch.
- Revision hoặc release.
- Thời điểm analysis.
- Baseline New Code.
- Quality Gate status.
- Các rủi ro mới đáng chú ý.
- Xu hướng Overall Code.
- Quyết định hoặc hành động cần thực hiện.

Tổng quan cần trả lời “có điều gì cần chú ý?” trước khi đi vào chi tiết.

### 9.2. Bảng New Code

Ví dụ cấu trúc:

| Metric | Giá trị | Ngưỡng/chính sách | Trạng thái |
|---|---:|---:|---|
| New issues nghiêm trọng | 0 | 0 | Passed |
| New Code coverage | 88% | Tối thiểu 80% | Passed |
| New Code duplication | 1,4% | Tối đa 3% | Passed |
| New Code complexity violations | 1 | Review theo rule | Review required |
| Analysis status | Completed | Completed | Passed |

Các con số chỉ minh họa. Trong báo cáo thực tế cần liên kết report và xác định công cụ hỗ trợ metric nào.

### 9.3. Bảng Overall Code

| Metric | Snapshot hiện tại | Snapshot trước | Xu hướng | Hành động |
|---|---:|---:|---|---|
| Open issues | 120 | 134 | Giảm | Tiếp tục xử lý hotspot |
| Overall coverage | 74% | 71% | Tăng | Ưu tiên module còn thiếu test |
| Duplication density | 9,4% | 10,1% | Giảm | Theo dõi clone group còn lại |
| Hàm vượt ngưỡng complexity | 17 | 19 | Giảm | Review các hotspot thay đổi thường xuyên |

Các giá trị cần cùng định nghĩa, scope, analyzer và điều kiện so sánh. Nếu baseline hoặc exclusions thay đổi, hãy chú thích để người đọc không diễn giải xu hướng sai.

### 9.4. Phần giải thích biến động

Báo cáo nên nêu vì sao số liệu thay đổi:
- Thay đổi mã.
- Thêm hoặc xóa module.
- Bổ sung test.
- Đổi baseline.
- Đổi source scope hoặc exclusions.
- Nâng cấp scanner hoặc rule profile.
- Sửa trạng thái issue.
- Khôi phục report bị thiếu.

Không phải mọi thay đổi metric đều phản ánh code quality. Một phần có thể đến từ cấu hình hoặc cách đo.

### 9.5. Phần hành động

Mỗi hành động nên có:
- Mô tả vấn đề.
- Bằng chứng.
- Phạm vi.
- Owner.
- Ưu tiên.
- Ticket hoặc PR liên quan.
- Tiêu chí hoàn thành.
- Thời điểm xem lại.

New Code issues thường gắn trực tiếp với PR. Overall debt có thể gắn với backlog module hoặc kế hoạch kỹ thuật.

## 10. So sánh snapshot và xu hướng theo thời gian

Một snapshot cho biết tình trạng tại một thời điểm. Trend cho biết tình trạng thay đổi ra sao. Cả hai đều cần thiết.

### 10.1. So sánh cùng phạm vi

Khi so sánh hai snapshot, giữ ổn định:
- Project và branch.
- Source scope và exclusions.
- Baseline hoặc định nghĩa New Code.
- Analyzer và rule profile.
- Metric definition.
- Trạng thái issue được tính.
- Phương pháp tổng hợp.

Nếu không giữ được, phải ghi chú thay đổi và tránh kết luận nhân quả.

### 10.2. New Code theo từng PR khác New Code theo release

New Code của từng PR thường là diff với target branch. New Code của release có thể là toàn bộ thay đổi kể từ release trước. Một issue có thể xuất hiện trong nhiều PR analysis nhưng chỉ nên được tính một lần trong một báo cáo phát sinh theo quy tắc đã chọn.

Nếu tổng hợp New Code theo nhiều PR:
- Xác định mỗi PR được tính theo head revision cuối cùng nào.
- Tránh đếm lặp issue giữa các lần push.
- Phân biệt PR đã merge với PR bị đóng.
- Chọn một mốc release hoặc thời gian cho báo cáo tổng hợp.
- Theo dõi issue duy nhất bằng định danh nền tảng khi có thể.

### 10.3. Tốc độ phát sinh và xử lý issue

Một báo cáo có thể theo dõi:
- Issue mới tạo trong kỳ.
- Issue được sửa hoặc đóng trong kỳ.
- Issue còn mở cuối kỳ.
- Issue reopened.
- Issue được chuyển sang false positive hoặc accepted risk.
- Issue được tạo lại do fingerprint hoặc vị trí thay đổi.

Cần nêu rõ trạng thái nào được tính vào tổng. Nếu một finding chuyển từ Open sang Accepted Risk, số Open giảm nhưng rủi ro có thể vẫn tồn tại. Không nên báo cáo như thể vấn đề đã được khắc phục.

### 10.4. Chú thích sự kiện làm thay đổi số liệu

Ví dụ:
- Ngày 05: cập nhật baseline theo release mới.
- Ngày 10: thêm module payment vào source scope.
- Ngày 15: nâng cấp analyzer và quality profile.
- Ngày 20: loại thư mục generated khỏi coverage.

Các sự kiện này cần được chú thích trên trend chart hoặc trong báo cáo. Nếu không, người đọc có thể cho rằng coverage giảm là do code mới, trong khi mẫu số tăng vì scope được mở rộng.

## 11. Tổng hợp từ module lên project và portfolio

Khi báo cáo nhiều module, cần tránh làm mất ý nghĩa do cách tổng hợp không phù hợp.

### 11.1. Tổng hợp số đếm

Issue count có thể cộng theo module nếu mỗi issue chỉ thuộc một module trong phạm vi báo cáo và không bị đếm trùng qua branch hoặc clone. Cần giữ bộ lọc severity, category và trạng thái giống nhau.

### 11.2. Tổng hợp tỷ lệ

Coverage và duplication density cần dùng tử số/mẫu số tổng hợp nếu công cụ cung cấp thành phần cần thiết. Không lấy trung bình phần trăm của các module có quy mô khác nhau.

Ví dụ coverage:
- Module A: 60/100 = 60%.
- Module B: 360/400 = 90%.
- Project: 420/500 = 84%.

Trung bình cộng 75% không phải coverage tổng.

### 11.3. Tổng hợp complexity

Không nên cộng hoặc lấy trung bình complexity một cách máy móc. Nên báo:
- Số hàm vượt ngưỡng.
- Phân bố theo dải complexity.
- Top hotspot.
- Module có nhiều hotspot.
- Hotspot kết hợp change frequency và defect history.

### 11.4. Portfolio cần giữ ngữ cảnh

Nếu một tổ chức có nhiều repository, không nên so sánh tỷ lệ mà không xét ngôn ngữ, analyzer, rule profile và loại sản phẩm. Báo cáo portfolio nên phân nhóm theo loại project và hiển thị metadata đo lường.

### 11.5. Tránh xếp hạng đơn giản

Xếp hạng team theo số issue hoặc coverage tuyệt đối có thể tạo hành vi tối ưu metric. Nhóm có codebase lớn hoặc legacy lâu năm có thể bị bất lợi. Hãy dùng báo cáo để xác định hỗ trợ, rủi ro và xu hướng, không dùng một số duy nhất để đánh giá năng suất cá nhân.

## 12. Ví dụ xuyên suốt: một PR và báo cáo tổng thể của service

Một service thanh toán có 40.000 dòng mã đủ điều kiện. Báo cáo Overall hiện tại cho thấy:
- 72% coverage.
- 8,5% duplication density.
- 95 issue đang mở.
- 14 hàm vượt ngưỡng complexity nội bộ.

Một PR thêm luồng hoàn tiền có 180 dòng New Code theo baseline nhánh đích. Analysis PR cho thấy:
- New Code coverage 90%.
- New Code duplication 1,1%.
- Không có issue nghiêm trọng mới.
- Một issue code smell mức thấp cần review.

### 12.1. Diễn giải đúng

PR có thể Passed Quality Gate nếu các điều kiện bắt buộc đều đạt. Điều đó có nghĩa thay đổi hiện tại đáp ứng policy. Nó không có nghĩa:
- Overall coverage đã tăng lên 90%.
- Duplication toàn service chỉ còn 1,1%.
- Tổng issue của service chỉ còn một.
- 14 hàm phức tạp đã được xử lý.

Các con số New Code mô tả phần thay đổi của PR. Các số Overall mô tả toàn bộ service.

### 12.2. Bảng báo cáo cạnh nhau

| Chỉ số | New Code của PR | Overall service |
|---|---:|---:|
| Coverage | 90% | 72% |
| Duplication density | 1,1% | 8,5% |
| Issue | 0 issue nghiêm trọng mới; 1 code smell cần review | 95 issue đang mở |
| Complexity | Một finding mới cần xem xét | 14 hàm vượt ngưỡng nội bộ |
| Kết luận | Đạt gate theo policy giả định | Còn debt cần kế hoạch |

Không cộng các cột. New Code là một lát cắt của Overall và dùng scope khác.

### 12.3. Hành động sau PR

- Review code smell mới và quyết định sửa hoặc ghi nhận có lý do.
- Giữ test của luồng hoàn tiền.
- Tạo backlog cho module có coverage thấp.
- Ưu tiên các hàm complexity cao thường xuyên thay đổi.
- Xem xét clone group gây lệch chính sách thanh toán.
- Theo dõi xu hướng Overall trong các release tiếp theo.

## 13. Thiết kế dashboard có hai góc nhìn

Dashboard nên giúp người dùng chuyển từ tổng quan sang hành động.

### 13.1. Khu vực New Code

Có thể hiển thị:
- Quality Gate status.
- New issues theo severity/category.
- Coverage và duplication New Code.
- Rule violations trong PR.
- Commit, branch, baseline và analysis time.
- Liên kết đến finding cụ thể.

Mục tiêu là hỗ trợ quyết định merge và review thay đổi hiện tại.

### 13.2. Khu vực Overall Code

Có thể hiển thị:
- Tổng issue mở và issue nghiêm trọng.
- Overall coverage.
- Overall duplication.
- Complexity hotspots.
- Issue aging.
- Xu hướng theo release hoặc thời gian.
- Module có debt cần ưu tiên.

Mục tiêu là quản lý sức khỏe codebase và kế hoạch cải thiện.

### 13.3. Bộ lọc cần có

- Project/repository.
- Branch.
- Module.
- Release.
- Time range.
- Baseline.
- New Code hoặc Overall Code.
- Severity và category.
- Status.
- Analyzer hoặc quality profile version.

Bộ lọc cần hiển thị rõ phạm vi đang áp dụng. Khi người dùng chuyển từ New Code sang Overall, dashboard nên cập nhật nhãn và giải thích metric thay đổi theo scope.

### 13.4. Tránh dashboard chỉ có màu sắc

Màu xanh/đỏ giúp nhận biết nhanh nhưng không đủ để hiểu kết quả. Cần kèm:
- Giá trị và đơn vị.
- Ngưỡng.
- Scope.
- Baseline.
- Thời điểm.
- Xu hướng.
- Liên kết bằng chứng.
- Hành động tiếp theo.

Không dùng một badge Passed để che việc Overall debt vẫn cao hoặc dữ liệu metric bị thiếu.

## 14. Các lỗi thường gặp khi đọc báo cáo

1. **Cộng New Code với Overall Code:** đếm lặp phần New Code vốn đã nằm trong Overall.
2. **Coi New Code là toàn bộ mã mới theo ngày:** bỏ qua định nghĩa baseline của công cụ.
3. **Coi Overall Code là chỉ mã cũ:** Overall thường bao gồm cả mã mới và mã cũ.
4. **So sánh hai PR có baseline khác nhau như cùng một scope:** kết luận trend sai.
5. **Lấy trung bình coverage của các module:** không xét quy mô mẫu số.
6. **Lấy trung bình duplication density:** không xét số dòng đủ điều kiện.
7. **Cộng complexity thành một điểm tổng:** mất phân bố và hotspot.
8. **Đếm mọi analysis snapshot:** issue bị lặp qua nhiều lần push.
9. **Coi issue Accepted là issue Fixed:** số open giảm nhưng rủi ro còn tồn tại.
10. **Coi metric giảm là code tốt hơn:** có thể do exclusions hoặc source scope thay đổi.
11. **Chỉ nhìn Quality Gate:** bỏ qua nợ kỹ thuật Overall.
12. **Chỉ nhìn Overall:** không thấy PR mới đang đưa thêm vấn đề.
13. **Không ghi analyzer/profile version:** không giải thích được biến động.
14. **Xếp hạng team theo một tỷ lệ:** bỏ qua quy mô và đặc điểm codebase.
15. **Không phân biệt stock và flow:** nhầm số issue đang mở với số issue phát sinh trong kỳ.

## 15. Checklist tổng hợp New Code và Overall Code

Khi tạo hoặc review báo cáo chất lượng, hãy kiểm tra:

- [ ] Báo cáo ghi rõ project, branch, commit và thời điểm analysis.
- [ ] Baseline và định nghĩa New Code được nêu rõ.
- [ ] Overall Code được mô tả là toàn bộ scope phân tích.
- [ ] New Code và Overall Code được trình bày riêng.
- [ ] Không cộng hai phạm vi như hai tập không giao nhau.
- [ ] Issue count phân biệt issue mới phát sinh, issue đang mở và issue đã đóng.
- [ ] Không đếm lặp cùng finding qua nhiều analysis snapshot.
- [ ] Coverage dùng numerator/denominator đúng scope.
- [ ] Duplication density dùng mẫu số phù hợp và đúng định nghĩa công cụ.
- [ ] Complexity ghi rõ loại metric, đơn vị và cách tổng hợp.
- [ ] Không lấy trung bình tỷ lệ module khi quy mô khác nhau.
- [ ] Overall debt có owner hoặc hành động theo dõi.
- [ ] New Code issue có liên kết PR/commit và quyết định xử lý.
- [ ] Metric được so sánh trên cùng scope và cấu hình.
- [ ] Baseline, exclusions, source scope và analyzer changes được chú thích.
- [ ] Dashboard cho phép drill down đến module và finding.
- [ ] Accepted, suppressed và resolved được phân biệt.
- [ ] Report có thể truy vết tới artifact và analysis ID.
- [ ] Kết luận không suy diễn chất lượng từ một metric duy nhất.
- [ ] Hành động tiếp theo có owner, ưu tiên và tiêu chí hoàn thành.

## Kết luận

New Code và Overall Code là hai góc nhìn bổ sung, không phải hai tập số liệu độc lập để cộng lại. New Code giúp kiểm soát chất lượng của phần thay đổi theo baseline; Overall Code cho thấy tình trạng hiện tại của toàn bộ phạm vi phân tích và nợ kỹ thuật còn lại. Báo cáo cần ghi rõ baseline, source scope, thời điểm và định nghĩa metric; phân biệt số phát sinh với số đang mở; tổng hợp tỷ lệ bằng numerator và denominator thay vì trung bình phần trăm; và đọc complexity qua phân bố cùng hotspot. Khi trình bày hai phạm vi cạnh nhau, liên kết finding với PR hoặc backlog, chú thích thay đổi cấu hình và đưa ra hành động có owner, nhóm có thể vừa giữ chất lượng mã mới vừa cải thiện codebase theo bằng chứng mà không đánh đồng hai mục tiêu.
