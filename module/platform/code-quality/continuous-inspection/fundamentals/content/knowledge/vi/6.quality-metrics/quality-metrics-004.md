# Mật độ phát hiện và giới hạn khi chuẩn hóa theo số dòng

Khi so sánh chất lượng giữa các mô-đun hoặc theo dõi một dự án qua nhiều phiên bản, chỉ đếm tổng số cảnh báo thường chưa đủ. Một mô-đun lớn có thể có nhiều issue hơn mô-đun nhỏ chỉ vì nó chứa nhiều mã hơn. Mật độ phát hiện (issue density hoặc defect density, tùy loại phát hiện được đếm) chuẩn hóa số lượng phát hiện theo quy mô mã nguồn, thường là số dòng mã, để hỗ trợ so sánh trong những phạm vi có kích thước khác nhau.

Trong module **Continuous Inspection Fundamentals**, mật độ phát hiện là một tín hiệu bổ sung cho các chỉ số coverage, duplication và complexity. Chỉ số này hữu ích khi được tính trên phạm vi nhất quán, có định nghĩa rõ về loại issue và cách đếm dòng mã. Tuy nhiên, số dòng mã chỉ là một đại lượng đại diện cho quy mô. Ngôn ngữ, độ phức tạp, mục đích của mã, chất lượng rule và nhiều yếu tố khác có thể làm cho hai tỷ lệ giống nhau mang ý nghĩa rất khác nhau.

## 1. Tổng số phát hiện và mật độ phát hiện

**Tổng số phát hiện** là số issue được ghi nhận trong một phạm vi và thời điểm xác định. Chỉ số này cho biết nhóm cần xem xét bao nhiêu mục, nhưng không tự phản ánh quy mô mã được phân tích.

**Mật độ phát hiện** là số phát hiện trên một đơn vị quy mô mã. Trong phân tích mã tĩnh, đơn vị phổ biến là 1.000 dòng mã (KLOC). Công thức tổng quát:

\[
\text{Mật độ phát hiện} = \frac{\text{Số phát hiện}}{\text{Số dòng mã}} \times \text{Hệ số chuẩn hóa}
\]

Nếu chuẩn hóa theo 1.000 dòng mã:

\[
D_{KLOC} = \frac{N}{LOC} \times 1000
\]

Trong đó:

- `N` là số phát hiện thuộc loại và phạm vi đã chọn.
- `LOC` là số dòng mã được dùng làm mẫu số.
- `D_KLOC` là số phát hiện trên 1.000 dòng mã.

Ví dụ, một mô-đun có 20 issue trên 5.000 LOC:

\[
D_{KLOC} = \frac{20}{5000} \times 1000 = 4
\]

Có thể diễn giải là mô-đun có 4 issue trên mỗi 1.000 dòng mã theo cách đếm đã quy định. Cần ghi rõ đây là issue density, không mặc nhiên gọi là defect density nếu các issue chưa được xác minh là lỗi thực tế.

## 2. Phân biệt issue density và defect density

Hai thuật ngữ này thường bị dùng thay thế nhau, nhưng mẫu số có thể giống nhau trong khi tử số mang ý nghĩa khác nhau.

- **Issue density (mật độ issue/cảnh báo):** đếm các phát hiện do công cụ hoặc quy trình ghi nhận, chẳng hạn bug, vulnerability, code smell hoặc cảnh báo theo rule. Một phát hiện có thể cần xác minh thêm.
- **Defect density (mật độ lỗi đã xác nhận):** đếm các lỗi được xác minh là khiếm khuyết của sản phẩm trong phạm vi xác định. Lỗi có thể được phát hiện qua test, review, vận hành hoặc quy trình kiểm thử khác.

Một công cụ phân tích tĩnh có thể phát hiện code smell hoặc rủi ro bảo trì mà chưa phải lỗi chức năng. Ngược lại, lỗi logic có thể không bị bất kỳ rule tĩnh nào phát hiện. Vì vậy, nếu tử số là tất cả issue của scanner, tên chỉ số chính xác hơn là *mật độ issue* hoặc *mật độ cảnh báo*.

Khi báo cáo defect density, cần mô tả cách xác nhận defect, nguồn phát hiện và thời điểm ghi nhận. Ví dụ, có thể tính số lỗi đã xác nhận trong giai đoạn kiểm thử tích hợp trên 1.000 LOC của phiên bản được kiểm thử. Không nên cộng issue, test failure và production incident vào một tử số mà không có quy tắc loại trùng và phân loại rõ ràng.

### 2.1. Vì sao cần phân loại theo loại issue?

Các loại phát hiện phản ánh rủi ro khác nhau:

| Nhóm phát hiện | Ví dụ | Cách diễn giải |
|---|---|---|
| Bug | Có khả năng gây hành vi sai | Cần xác minh điều kiện kích hoạt và tác động chức năng |
| Vulnerability | Có thể tạo lỗ hổng bảo mật | Cần đánh giá khả năng khai thác và mức độ ảnh hưởng |
| Code smell | Cấu trúc làm tăng chi phí bảo trì | Cần xem ngữ cảnh thiết kế và chi phí sửa |
| Security hotspot | Mẫu mã cần review bảo mật | Chưa mặc nhiên là vulnerability; cần đánh giá thủ công |
| Test failure | Trường hợp kiểm thử không đạt | Là bằng chứng về hành vi hoặc môi trường, không nhất thiết là issue tĩnh |

Nếu gộp tất cả nhóm thành một con số, thay đổi trong tỷ trọng các loại phát hiện có thể bị che khuất. Nên báo cáo mật độ tổng quan cùng với mật độ theo nhóm hoặc theo mức độ nghiêm trọng khi dữ liệu cho phép.

## 3. Chọn tử số: đếm những gì?

Trước khi tính mật độ, nhóm phải xác định chính xác một “phát hiện” là gì. Nếu hai lần phân tích dùng cách đếm khác nhau, tỷ lệ không thể so sánh đáng tin cậy.

### 3.1. Đếm issue duy nhất

Thông thường, tử số nên là số issue duy nhất trong project, branch, commit hoặc tập mã được chọn tại một thời điểm. Không nên đếm số lần scanner in cùng một cảnh báo vào log, số lần issue xuất hiện trong các lần chạy, hoặc số dòng mô tả issue.

Một issue có thể xuất hiện lại ở nhiều lần phân tích vì nó chưa được sửa. Khi tính mật độ tại một thời điểm, chỉ đếm issue đang tồn tại trong snapshot đó. Khi tính số issue mới phát sinh trong một khoảng thời gian, phải dùng định nghĩa riêng để chỉ đếm issue được tạo trong khoảng đó và loại trùng theo định danh hoặc quy tắc tương đương.

### 3.2. Phân loại theo mức độ nghiêm trọng

Có thể tính riêng mật độ issue mức Blocker/Critical, Major/High, Minor/Low hoặc theo hệ phân loại mà công cụ cung cấp. Tên mức độ và cách ánh xạ phụ thuộc sản phẩm. Không nên so sánh mức độ giữa hai công cụ nếu chưa thống nhất cách phân loại.

Ví dụ, hai mô-đun đều có 6 issue/KLOC, nhưng một mô-đun chủ yếu có code smell nhỏ trong khi mô-đun kia có nhiều cảnh báo bảo mật nghiêm trọng. Mật độ tổng giống nhau không có nghĩa mức rủi ro giống nhau.

### 3.3. Xử lý false positive và issue đã chấp nhận

Một cảnh báo được đánh dấu false positive hoặc accepted risk có thể vẫn xuất hiện trong dữ liệu lịch sử. Khi tính mật độ, nhóm cần quy định rõ:

- Đếm tất cả issue được scanner ghi nhận hay chỉ issue đang mở/actionable?
- False positive có bị loại khỏi tử số không?
- Issue được chấp nhận có chủ đích có được báo cáo riêng không?
- Issue đã sửa nhưng chưa được phân tích lại có còn được tính không?

Không nên loại issue khỏi phép đo chỉ để cải thiện chỉ số. Mọi trạng thái loại trừ phải có lý do, người chịu trách nhiệm và quy trình review. Nếu báo cáo nhiều nhóm trạng thái, hãy giữ số liệu gốc để người đọc hiểu cách tính.

### 3.4. Đếm issue trên mã mới và mã hiện hữu

Có thể tính mật độ cho toàn bộ mã nguồn hoặc riêng phần mã mới. Với mã mới, tử số là issue được xác định thuộc phạm vi new code theo baseline; mẫu số cũng phải là LOC của chính phạm vi mã mới đó.

Không được lấy số issue mới chia cho tổng LOC toàn repository, hoặc lấy toàn bộ issue chia cho LOC mã mới. Hai cách ghép tử số và mẫu số khác phạm vi sẽ tạo ra tỷ lệ sai ý nghĩa.

## 4. Chọn mẫu số: số dòng mã được tính như thế nào?

LOC (Lines of Code) là cách ước lượng quy mô bằng số dòng mã. Nhưng “một dòng mã” có nhiều định nghĩa. Công cụ có thể đếm dòng vật lý, dòng chứa câu lệnh, dòng mã có thể thực thi hoặc một loại dòng mã theo quy tắc riêng.

### 4.1. Physical LOC

Physical LOC đếm dòng vật lý trong tệp, thường dựa trên ký tự xuống dòng. Kết quả có thể bao gồm dòng trống và comment tùy cách công cụ định nghĩa. Chỉ số dễ tính nhưng bị ảnh hưởng bởi định dạng, xuống dòng và phong cách trình bày.

Ví dụ, một đoạn mã được viết trên nhiều dòng có thể có physical LOC cao hơn đoạn tương đương được viết gọn trên một dòng, dù cấu trúc logic không đổi.

### 4.2. Logical LOC và executable LOC

Logical LOC cố gắng đếm các câu lệnh hoặc đơn vị logic thay vì dòng vật lý. Executable LOC tập trung vào dòng/câu lệnh có thể thực thi theo cách công cụ xác định. Các cách đếm này có thể loại bỏ comment, dòng trống hoặc cấu trúc không thực thi.

Không có một định nghĩa LOC duy nhất phù hợp cho mọi ngôn ngữ. Ví dụ, một câu lệnh có thể trải trên nhiều dòng; cú pháp khai báo, macro, template hoặc generated code cũng khiến cách đếm khác nhau. Khi báo cáo mật độ, cần ghi rõ công cụ và loại LOC được dùng.

### 4.3. KLOC và đơn vị chuẩn hóa

KLOC thường được dùng để chỉ 1.000 dòng mã trong các phép đo mật độ. Một số tổ chức dùng 1.000 dòng, một số tài liệu dùng 1.024 hoặc quy ước khác. Để tránh mơ hồ, hãy ghi rõ hệ số chuẩn hóa. Trong bài học này, KLOC được hiểu là 1.000 LOC.

Ví dụ:

| LOC | KLOC theo quy ước 1.000 LOC |
|---:|---:|
| 500 | 0,5 |
| 1.000 | 1 |
| 2.500 | 2,5 |
| 12.000 | 12 |

Mật độ issue có thể tính trực tiếp bằng `N / KLOC`, tương đương `N / LOC * 1000`.

## 5. Ví dụ tính và so sánh mật độ

Giả sử có hai mô-đun trong cùng một sản phẩm:

| Mô-đun | Issue đang mở | LOC | Issue/KLOC |
|---|---:|---:|---:|
| A – Customer API | 24 | 6.000 | 4 |
| B – Billing API | 15 | 1.500 | 10 |

Mô-đun A có nhiều issue tuyệt đối hơn (24 so với 15), nhưng mật độ thấp hơn. Mô-đun B có 10 issue trên 1.000 LOC, cao gấp 2,5 lần mật độ của A. Điều này gợi ý B cần được xem xét kỹ hơn theo quy mô mã, nhưng chưa đủ để kết luận B có chất lượng kém hơn: cần xem loại issue, mức độ, ngôn ngữ, độ phức tạp, chức năng và phạm vi đo.

### 5.1. Mật độ có thể tăng dù số issue giảm

Giả sử một phiên bản trước có 20 issue trên 5.000 LOC:

\[
D_1 = \frac{20}{5000} \times 1000 = 4
\]

Sau refactor, số issue còn 16 nhưng LOC giảm còn 3.000:

\[
D_2 = \frac{16}{3000} \times 1000 \approx 5{,}33
\]

Tổng issue đã giảm 20%, nhưng mật độ tăng từ 4 lên khoảng 5,33 issue/KLOC. Điều này xảy ra vì mẫu số giảm nhanh hơn tử số. Không thể kết luận chất lượng xấu đi chỉ từ sự tăng của mật độ; cần xem những issue còn lại, phần mã bị xóa và phạm vi phân tích có giữ nguyên không.

### 5.2. Mật độ có thể giảm dù số issue tăng

Một mô-đun có 10 issue trên 1.000 LOC có mật độ 10 issue/KLOC. Sau khi thêm 2.000 LOC và 10 issue mới, mô-đun có 20 issue trên 3.000 LOC:

\[
D_2 = \frac{20}{3000} \times 1000 \approx 6{,}67
\]

Mật độ giảm, nhưng tổng số issue đã tăng gấp đôi. Vì vậy, luôn xem đồng thời số issue tuyệt đối, LOC và mật độ.

### 5.3. Mẫu số nhỏ khiến tỷ lệ biến động mạnh

Với mô-đun chỉ có 100 LOC, một issue tương đương 10 issue/KLOC. Nếu thêm một issue nữa, mật độ tăng lên 20 issue/KLOC. Một thay đổi nhỏ ở tử số làm tỷ lệ tăng gấp đôi.

Với các phạm vi nhỏ, nên hiển thị cả số đếm và LOC, tránh xếp hạng máy móc theo tỷ lệ. Có thể đặt ngưỡng kích thước tối thiểu hoặc gộp theo một phạm vi có ý nghĩa, nhưng quy tắc đó phải được công bố trước khi so sánh.

## 6. Giới hạn khi chuẩn hóa theo số dòng mã

LOC là đại lượng tiện dụng, nhưng không đo trực tiếp độ khó, giá trị nghiệp vụ, mức độ rủi ro hay công sức cần để hiểu mã. Do đó, mật độ issue/KLOC chỉ hỗ trợ so sánh khi bối cảnh tương đối tương đồng.

### 6.1. Ngôn ngữ và phong cách lập trình khác nhau

Cùng một chức năng có thể được triển khai bằng số dòng rất khác nhau ở Java, Python, SQL, JavaScript hoặc ngôn ngữ khai báo. Một ngôn ngữ có cú pháp ngắn gọn có thể dùng ít LOC hơn nhưng không nhất thiết ít logic hoặc ít rủi ro hơn.

So sánh mật độ giữa các ngôn ngữ khác nhau có thể bị lệch vì:

- Mức độ biểu đạt của ngôn ngữ khác nhau.
- Quy ước formatter và cách xuống dòng khác nhau.
- Analyzer hỗ trợ số lượng rule và loại issue khác nhau.
- Một số ngôn ngữ cần nhiều mã cấu hình hoặc boilerplate hơn.
- Cách công cụ tính LOC và phân loại generated code khác nhau.

Khi có thể, hãy so sánh trong cùng ngôn ngữ, cùng loại mã và cùng bộ rule. Nếu cần báo cáo đa ngôn ngữ, nên tách nhóm hoặc mô tả giới hạn rõ ràng.

### 6.2. LOC không phản ánh độ phức tạp

Một hàm ngắn có nhiều nhánh lồng nhau, điều kiện kết hợp và trạng thái ngầm có thể khó kiểm thử hơn một tệp dài nhưng tuyến tính. Hai mô-đun cùng 2.000 LOC có thể có complexity rất khác nhau.

Mật độ issue/KLOC không thay thế complexity. Hãy đọc cùng các chỉ số như cyclomatic complexity, cognitive complexity, số hàm phức tạp, độ sâu lồng nhau và dependency coupling nếu công cụ cung cấp.

### 6.3. Mã sinh tự động, vendor và test code

Generated code có thể chứa nhiều dòng nhưng ít được con người sửa trực tiếp. Vendor code có thể làm tăng LOC và mang theo issue mà nhóm không thể chỉnh sửa trực tiếp. Test code có mục đích và cấu trúc khác production code.

Nếu mẫu số gồm generated/vendor code nhưng tử số chỉ đếm issue trong production source, mật độ sẽ bị pha loãng. Ngược lại, nếu tử số có issue của mọi loại tệp nhưng mẫu số chỉ gồm production LOC, mật độ sẽ bị thổi phồng. Tử số và mẫu số phải thuộc cùng phạm vi.

Nên công bố cách xử lý riêng cho production source, test source, generated code và third-party code. Nếu loại trừ, hãy áp dụng nhất quán và ghi lại lý do.

### 6.4. Một issue có thể tác động nhiều dòng hoặc nhiều tệp

Một cảnh báo có thể gắn với một dòng, một đoạn mã hoặc một luồng dữ liệu xuyên qua nhiều tệp. Đếm issue không phản ánh trực tiếp số dòng bị ảnh hưởng. Một issue bảo mật nghiêm trọng có thể đáng ưu tiên hơn hàng chục code smell nhỏ.

Vì vậy, không nên hiểu “5 issue/KLOC” là 5 dòng lỗi trên 1.000 dòng mã. Đây là số phát hiện trên một đơn vị LOC, không phải tỷ lệ dòng sai.

### 6.5. Chất lượng rule và độ chính xác của analyzer

Số phát hiện phụ thuộc rule được bật, phiên bản analyzer, quality profile, ngưỡng và khả năng nhận diện của công cụ. Nếu nhóm bật thêm nhiều rule, issue density có thể tăng dù source không thay đổi. Nếu thay đổi profile hoặc tắt rule, mật độ có thể giảm mà không có cải tiến mã thực tế.

Khi so sánh theo thời gian, hãy ghi nhận phiên bản scanner, profile, rule, exclusions và cách tính LOC. Nếu có thay đổi lớn, cần đánh dấu điểm thay đổi hoặc tính lại dữ liệu lịch sử nếu có thể.

### 6.6. Mật độ không phản ánh mức độ nghiêm trọng hoặc khả năng khai thác

Một mô-đun có mật độ thấp vẫn có thể chứa một lỗ hổng nghiêm trọng. Một mô-đun có mật độ cao có thể chủ yếu chứa cảnh báo nhỏ. Mật độ chỉ là số lượng tương đối; nó không thay thế đánh giá severity, exploitability, business impact hoặc mức độ ưu tiên sửa.

Hãy báo cáo theo mức độ nghiêm trọng và loại issue, đồng thời giữ danh sách các phát hiện rủi ro cao để không bị che khuất bởi chỉ số tổng hợp.

### 6.7. Dễ bị thao túng nếu dùng làm mục tiêu duy nhất

Nếu nhóm chỉ được đánh giá theo issue/KLOC, có thể xuất hiện hành vi không mong muốn như:

- Tăng LOC bằng mã boilerplate để làm loãng mật độ.
- Xóa hoặc loại trừ tệp có nhiều issue mà không xử lý nguyên nhân.
- Tắt rule hoặc thay đổi profile để giảm tử số.
- Chia nhỏ hoặc gộp project để thay đổi mẫu số.
- Tránh ghi nhận issue hoặc đánh dấu false positive thiếu bằng chứng.

Để hạn chế, không dùng mật độ làm chỉ tiêu thưởng/phạt đơn lẻ. Kết hợp review cấu hình, theo dõi số liệu tuyệt đối, phân loại issue và kiểm tra thay đổi phạm vi. Mọi exclusion hoặc thay đổi profile phải có lý do và người phê duyệt theo quy trình nhóm.

## 7. Các nguồn biến động làm mật độ khó so sánh

Ngoài giới hạn của LOC, mật độ còn chịu ảnh hưởng bởi thời điểm và phạm vi lấy dữ liệu.

| Thay đổi | Tác động có thể xảy ra | Cách kiểm soát |
|---|---|---|
| Bật thêm rule | Tử số tăng dù mã không đổi | Ghi phiên bản profile và đánh dấu thời điểm thay đổi |
| Thay đổi exclusions | Tử số hoặc mẫu số thay đổi | Review diff cấu hình và so sánh file inventory |
| Refactor/xóa mã | LOC giảm, mật độ có thể tăng | Xem đồng thời số issue và phạm vi mã bị xóa |
| Thêm generated code | LOC tăng, mật độ có thể bị pha loãng | Phân loại generated code nhất quán |
| Đổi ngôn ngữ hoặc framework | Cách đếm LOC và rule thay đổi | So sánh theo nhóm ngôn ngữ hoặc lập baseline mới |
| Đổi phiên bản analyzer | Issue được nhận diện khác | Ghi phiên bản và xem release notes khi cần |
| Thay đổi baseline mã mới | Tử số/mẫu số new code thay đổi | Ghi rõ định nghĩa baseline và target branch |
| Chạy trên revision khác | Phạm vi source không còn giống nhau | Lưu commit SHA cho từng lần phân tích |

Nếu một chỉ số thay đổi đột ngột, hãy kiểm tra cả thay đổi mã lẫn thay đổi cách đo trước khi kết luận nhóm đã cải thiện hoặc suy giảm.

## 8. Chọn đơn vị chuẩn hóa phù hợp

LOC/KLOC phổ biến vì dễ lấy từ công cụ phân tích và thuận tiện cho báo cáo. Tuy nhiên, một số bối cảnh cần đơn vị khác hoặc nhiều đơn vị bổ sung.

| Đơn vị | Có thể phù hợp khi | Giới hạn cần lưu ý |
|---|---|---|
| Issue/KLOC | So sánh phạm vi mã tương đối đồng nhất | Nhạy với ngôn ngữ, formatter và cách đếm LOC |
| Issue trên 100 file hoặc module | So sánh các thành phần có cấu trúc tương tự | Kích thước và độ phức tạp mỗi file/module có thể khác nhau |
| Issue trên function/method | Phân tích codebase thiên về hàm/phương thức | Định nghĩa function khác nhau giữa ngôn ngữ; một hàm có thể rất khác quy mô |
| Issue trên changed LOC | Theo dõi rủi ro của thay đổi trong PR | Changed LOC nhỏ làm tỷ lệ biến động mạnh; rename/move cần xử lý |
| Defect trên function point | So sánh hệ thống theo chức năng nghiệp vụ khi có quy trình đo function point | Cần công sức và chuyên môn để đo nhất quán |
| Issue theo module hoặc service | Gán trách nhiệm và theo dõi thành phần | Cần xét quy mô và vai trò từng module |

Không có đơn vị chuẩn hóa thay thế hoàn hảo LOC. Hãy chọn đơn vị gần với câu hỏi cần trả lời, công bố cách tính và tránh so sánh các nhóm không tương đồng.

### 8.1. Dùng changed LOC cho PR một cách thận trọng

Mật độ issue trên changed LOC có thể giúp phát hiện PR có nhiều cảnh báo trên phần mã vừa thay đổi. Tuy nhiên, PR rất nhỏ có thể tạo tỷ lệ cực lớn chỉ từ một issue; PR rename hoặc di chuyển tệp có thể làm changed LOC bị tính khác nhau giữa công cụ.

Với PR, nên xem cùng:

- Số issue mới trong PR.
- Severity và loại issue.
- Số dòng mã được thêm/sửa theo định nghĩa của hệ thống SCM.
- Phạm vi file và module bị ảnh hưởng.
- Kết quả quality gate trên mã mới.

Không dùng issue/changed LOC để xếp hạng PR nếu chưa có quy tắc xử lý PR nhỏ, file rename, generated code và thay đổi định dạng.

## 9. Kết hợp mật độ với các chỉ số chất lượng khác

Mật độ trả lời câu hỏi “có bao nhiêu phát hiện trên một đơn vị mã?”, nhưng không trả lời “mã có dễ thay đổi không?”, “test đã kiểm tra đủ chưa?” hoặc “rủi ro nào nghiêm trọng nhất?”. Một bức tranh chất lượng cần nhiều bằng chứng.

| Chỉ số/bằng chứng | Câu hỏi hỗ trợ trả lời | Mối liên hệ với mật độ |
|---|---|---|
| Tổng issue | Có bao nhiêu phát hiện cần xử lý? | Cho biết quy mô tuyệt đối phía sau tỷ lệ |
| Severity/type | Phát hiện nghiêm trọng đến mức nào? | Phân biệt issue nhỏ và rủi ro cao |
| Coverage | Mã đã được thực thi trong test đến đâu? | Cho biết bằng chứng kiểm thử, không thay thế mật độ issue |
| Duplication | Có bao nhiêu mã trùng lặp? | Trùng lặp có thể làm tăng chi phí sửa và số nơi phát sinh issue |
| Complexity | Mã có nhiều nhánh hoặc khó hiểu không? | Complexity cao có thể khiến issue khó phát hiện và sửa |
| Churn/change frequency | Khu vực nào thay đổi thường xuyên? | Mã hay thay đổi có thể cần ưu tiên xem xét |
| Defect/incident history | Lỗi thực tế đã xảy ra ở đâu? | Giúp kiểm chứng issue density có liên hệ với rủi ro thực tế không |

Ví dụ, một module có mật độ issue cao, complexity cao và coverage thấp có thể cần được ưu tiên review và bổ sung test. Một module có mật độ cao nhưng phần lớn là code smell nhỏ, complexity thấp và không có lịch sử sự cố có thể được xử lý theo kế hoạch bảo trì. Quyết định cần dựa trên chi tiết issue và bối cảnh sản phẩm.

## 10. Quy trình tính và báo cáo mật độ nhất quán

Có thể dùng quy trình sau để đưa mật độ vào dashboard hoặc báo cáo chất lượng:

1. **Xác định câu hỏi đo lường.** Muốn theo dõi issue tĩnh, defect đã xác nhận, issue mới trong PR hay issue tồn tại của toàn project?
2. **Chọn tử số.** Quy định loại issue, severity, trạng thái, cách loại trùng và cách xử lý false positive/accepted risk.
3. **Chọn mẫu số.** Xác định production LOC, test LOC, changed LOC hay đơn vị khác; ghi rõ cách đếm.
4. **Khớp phạm vi.** Tử số và mẫu số phải cùng project, branch/revision, ngôn ngữ, loại mã và khoảng thời gian.
5. **Chọn hệ số chuẩn hóa.** Ví dụ 1.000 LOC; ghi rõ KLOC được định nghĩa là 1.000 dòng.
6. **Tính tỷ lệ và lưu số liệu gốc.** Giữ cả issue count, LOC và mật độ để người đọc kiểm tra được phép tính.
7. **Phân nhóm kết quả.** Tách theo module, ngôn ngữ, severity và mã mới/mã hiện hữu khi hữu ích.
8. **Ghi metadata đo lường.** Lưu commit SHA, phiên bản analyzer, quality profile, exclusions và thời điểm phân tích.
9. **Diễn giải cùng bằng chứng khác.** Đọc với coverage, duplication, complexity, lịch sử defect và thay đổi mã.
10. **Review khi phương pháp thay đổi.** Nếu đổi rule, LOC definition hoặc scope, đánh dấu thay đổi và cân nhắc thiết lập baseline mới.

### 10.1. Ví dụ bản ghi phép đo

| Trường | Giá trị minh họa |
|---|---|
| Project | `billing-api` |
| Branch/commit | `main` / `a1b2c3d` |
| Scope | Production source, Java |
| Issue type | Bug + vulnerability đang mở |
| Numerator | 12 issue duy nhất |
| LOC definition | Executable LOC theo analyzer đã cấu hình |
| Denominator | 3.000 LOC |
| Normalization | 1.000 LOC/KLOC |
| Density | 4 issue/KLOC |
| Analyzer/profile | Ghi phiên bản và profile thực tế |
| Exclusions | Ghi danh sách và lý do |

Đây là bản ghi minh họa. Trong báo cáo thật, cần dùng số liệu từ cùng lần phân tích và không điền giá trị suy đoán.

## 11. Lỗi diễn giải thường gặp

| Cách hiểu sai | Vì sao không chính xác | Cách diễn giải phù hợp |
|---|---|---|
| Mật độ thấp luôn có nghĩa chất lượng tốt | Có thể có ít LOC, ít rule hoặc issue nghiêm trọng chưa được phát hiện | Xem số issue, severity, coverage và phạm vi |
| Mật độ cao luôn có nghĩa chất lượng kém | Mẫu số nhỏ, rule mới hoặc thay đổi scope có thể làm tỷ lệ tăng | Kiểm tra cách đo và bối cảnh trước khi kết luận |
| 5 issue/KLOC nghĩa là 5 dòng lỗi trên 1.000 dòng | Issue không tương đương một dòng mã lỗi | Diễn giải là số phát hiện trên mỗi 1.000 LOC |
| Hai ngôn ngữ có cùng mật độ thì chất lượng tương đương | Analyzer và cách đếm LOC có thể khác nhau | So sánh trong nhóm tương đồng hoặc tách theo ngôn ngữ |
| Số issue giảm thì mật độ phải giảm | LOC có thể giảm nhanh hơn số issue | Theo dõi đồng thời tử số và mẫu số |
| Coverage cao sẽ làm issue density thấp | Hai chỉ số đo các khía cạnh khác nhau | Đọc song song, không suy ra trực tiếp |
| Có thể loại trừ thư mục nhiều issue để cải thiện mật độ | Làm sai phạm vi và che khuất vấn đề | Chỉ loại trừ khi có lý do và phê duyệt rõ ràng |

## 12. Checklist trước khi sử dụng mật độ trong quyết định

- [ ] Tên chỉ số phân biệt rõ issue density với defect density.
- [ ] Đã định nghĩa loại phát hiện được đếm và cách loại trùng.
- [ ] Đã quy định xử lý false positive, accepted risk và issue đã sửa.
- [ ] Tử số và mẫu số dùng cùng project, branch/revision và phạm vi.
- [ ] LOC definition và công cụ đếm LOC được ghi lại.
- [ ] KLOC được định nghĩa rõ, ví dụ 1.000 LOC.
- [ ] Production code, test code, generated code và vendor được phân loại nhất quán.
- [ ] Kết quả có số issue và LOC tuyệt đối bên cạnh mật độ.
- [ ] Mật độ được tách theo severity/type khi cần.
- [ ] Các thay đổi rule, profile, scanner và exclusions được ghi nhận.
- [ ] Mô-đun nhỏ được diễn giải thận trọng do tỷ lệ dễ biến động.
- [ ] Không dùng mật độ làm chỉ tiêu duy nhất hoặc khuyến khích tăng LOC/loại issue.
- [ ] Kết quả được đọc cùng coverage, duplication, complexity và dữ liệu defect thực tế.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Issue density | Số issue/cảnh báo trên một đơn vị quy mô mã |
| Defect density | Số defect đã xác nhận trên một đơn vị quy mô mã |
| LOC | Lines of Code – số dòng mã theo định nghĩa đã chọn |
| KLOC | 1.000 LOC theo quy ước được công bố |
| Physical LOC | Số dòng vật lý trong tệp |
| Logical LOC | Số câu lệnh hoặc đơn vị logic theo quy tắc đếm |
| Executable LOC | Số dòng/câu lệnh có thể thực thi theo công cụ |
| Numerator | Tử số, ở đây là số phát hiện được đếm |
| Denominator | Mẫu số, ở đây là quy mô mã được dùng để chuẩn hóa |
| False positive | Cảnh báo được xác minh là không phải vấn đề thực tế theo rule |
| Accepted risk | Rủi ro được xem xét và chấp nhận theo quy trình |
| New code | Phần mã mới theo baseline và định nghĩa của công cụ |

Mật độ phát hiện giúp đặt số issue vào bối cảnh quy mô mã, nhưng không biến LOC thành thước đo hoàn hảo của chất lượng. Chỉ số đáng tin cậy cần tử số được định nghĩa rõ, mẫu số nhất quán, phạm vi tương ứng và metadata đủ để tái lập. Hãy dùng mật độ như một tín hiệu để đặt câu hỏi và tìm khu vực cần điều tra; quyết định cải tiến vẫn cần dựa trên loại issue, mức độ rủi ro, bằng chứng kiểm thử, cấu trúc mã và lịch sử thực tế của hệ thống.
