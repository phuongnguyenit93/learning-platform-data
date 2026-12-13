# Tổng hợp theo mô-đun mà không lấy trung bình tỷ lệ sai cách

Khi một repository có nhiều mô-đun, nhóm thường muốn xem coverage, duplication và complexity ở cả cấp mô-đun lẫn toàn repository. Một lỗi tổng hợp phổ biến là lấy trung bình cộng các tỷ lệ phần trăm của từng mô-đun. Cách tính đó có thể làm sai lệch bức tranh chung vì các mô-đun có quy mô rất khác nhau.

Để tổng hợp đúng, cần giữ lại số lượng đứng sau mỗi tỷ lệ: tử số, mẫu số và phạm vi đo. Với các tỷ lệ có cùng định nghĩa và đơn vị, hãy cộng tử số, cộng mẫu số rồi tính tỷ lệ một lần ở cấp cần báo cáo. Với complexity, cần tổng hợp số đo theo đơn vị phù hợp như tổng điểm trên số hàm, đồng thời xem phân bố và các điểm nóng. Không phải chỉ số nào cũng có thể cộng hoặc lấy trung bình theo cùng một cách.

## Phân biệt tỷ lệ của mô-đun và tỷ lệ của toàn hệ thống

Giả sử mô-đun A có coverage 90% và mô-đun B có coverage 10%. Trung bình cộng là 50%. Nhưng nếu A có 90 dòng được chạy trên 100 dòng có thể thực thi, còn B có 10 dòng được chạy trên 1.000 dòng, coverage chung là:

\[
\frac{90+10}{100+1000}\times100\%=9.09\%
\]

Con số 50% trả lời câu hỏi “trung bình không trọng số của hai tỷ lệ mô-đun là bao nhiêu?”. Con số 9,09% trả lời câu hỏi “bao nhiêu phần trăm tổng số dòng có thể thực thi trong phạm vi đã chọn được chạy?”. Nếu dashboard ghi “coverage toàn repository”, thông thường người đọc mong đợi câu hỏi thứ hai.

Với một tỷ lệ được định nghĩa là:

\[
R_i=\frac{N_i}{D_i}
\]

trong đó \(N_i\) là tử số và \(D_i\) là mẫu số của mô-đun \(i\), tỷ lệ gộp trên các mô-đun có cùng phạm vi đo là:

\[
R_{gộp}=\frac{\sum_i N_i}{\sum_i D_i}
=\frac{\sum_i (R_i\times D_i)}{\sum_i D_i}
\]

Đây là trung bình có trọng số theo mẫu số. Mẫu số thể hiện quy mô dữ liệu thực sự tham gia vào tỷ lệ; nó là trọng số tự nhiên của phép tổng hợp.

Trung bình cộng đơn giản vẫn có thể hữu ích nếu câu hỏi là “một mô-đun điển hình có tỷ lệ trung bình bao nhiêu?” Khi đó, mỗi mô-đun được cố ý cho trọng số bằng nhau, bất kể quy mô. Cần đặt tên chỉ số rõ ràng, chẳng hạn **trung bình coverage theo mô-đun (không trọng số)**, và không gọi nó là coverage toàn repository.

## Chuẩn bị dữ liệu trước khi tổng hợp

Phép tính đúng vẫn cho kết quả sai nếu dữ liệu đầu vào không cùng phạm vi. Trước khi roll-up, hãy thống nhất:

- **Đơn vị tổng hợp:** file, package, mô-đun, service hay toàn repository. Mỗi báo cáo cần nói rõ cấp nào đang được hiển thị.
- **Định nghĩa chỉ số:** cùng công thức, cùng loại coverage, cùng cách đếm dòng trùng lặp hoặc cùng loại complexity.
- **Phạm vi mã:** mã sản phẩm, mã kiểm thử, mã sinh tự động, vendor và file cấu hình có được tính hay loại trừ theo chính sách nào.
- **Ảnh chụp dữ liệu:** các mô-đun phải được phân tích trên cùng commit hoặc cùng snapshot CI, với cùng phiên bản scanner và cấu hình rule/profile tương ứng.
- **Ranh giới mô-đun:** mỗi file được gán vào một mô-đun theo quy ước ổn định. File dùng chung không được tính hai lần khi tổng hợp toàn repository.
- **Dữ liệu thiếu:** phân biệt mô-đun không áp dụng, chưa phân tích, lỗi nhập báo cáo và mẫu số bằng không.

Nếu một repository dùng nhiều ngôn ngữ hoặc nhiều công cụ, cần kiểm tra metric có thực sự so sánh được không. Ví dụ, cách đo coverage hoặc complexity có thể khác giữa công cụ và ngôn ngữ. Không nên gộp các đại lượng có định nghĩa khác nhau chỉ vì chúng cùng được hiển thị dưới dạng phần trăm hoặc số nguyên.

## Tổng hợp coverage đúng cách

Coverage cho biết phần mã có thể thực thi được chạy trong kiểm thử. Công cụ có thể cung cấp line coverage, branch coverage hoặc condition coverage. Mỗi loại có tử số và mẫu số riêng, vì vậy cần tổng hợp từng loại độc lập.

Với line coverage:

\[
Coverage_{line}=\frac{Số\ dòng\ có\ dữ\ liệu\ được\ chạy}{Tổng\ số\ dòng\ có\ thể\ thực\ thi}\times100\%
\]

Ở cấp repository:

\[
Coverage_{repo}=\frac{\sum CoveredLines_i}{\sum ExecutableLines_i}\times100\%
\]

Ví dụ:

| Mô-đun | Dòng được chạy | Dòng có thể thực thi | Coverage mô-đun |
|---|---:|---:|---:|
| Đơn hàng | 900 | 1.000 | 90% |
| Danh tính | 100 | 10.000 | 1% |
| **Tổng** | **1.000** | **11.000** | **9,09%** |

Trung bình cộng hai tỷ lệ là 45,5%, nhưng coverage chung là 9,09%. Mô-đun Danh tính có nhiều dòng hơn nên đóng góp nhiều hơn vào tổng số dòng được đo. Cả hai tỷ lệ mô-đun vẫn cần hiển thị vì chúng chỉ ra mô-đun nào có coverage thấp; tỷ lệ chung giúp đánh giá toàn bộ phạm vi mã.

Branch coverage phải được tính bằng tổng số nhánh đã được chạy chia cho tổng số nhánh được đo. Không cộng số dòng với số nhánh, cũng không lấy trung bình line coverage và branch coverage thành một tỷ lệ chung. Nếu một file không có nhánh có thể đo, hãy tuân theo cách công cụ biểu diễn trường hợp không áp dụng.

Coverage không chứng minh test xác nhận đúng hành vi. Khi tổng hợp, nên hiển thị thêm số dòng có thể thực thi, phạm vi file có dữ liệu và các mô-đun có tỷ lệ thấp. Một tỷ lệ chung cao có thể che giấu một mô-đun quan trọng chưa có test; tỷ lệ chung thấp có thể bị chi phối bởi một mô-đun lớn đang được bổ sung kiểm thử.

## Tổng hợp duplication đúng cách

Duplication thường được biểu diễn bằng số dòng trùng lặp hoặc tỷ lệ dòng trùng lặp trên tổng số dòng mã thuộc phạm vi. Công thức cụ thể phụ thuộc công cụ; cần dùng đúng định nghĩa numerator và denominator trong báo cáo.

Nếu công cụ cung cấp tỷ lệ dòng trùng lặp:

\[
DuplicationRate_{repo}=\frac{\sum DuplicatedLines_i}{\sum LinesOfCode_i}\times100\%
\]

Ví dụ:

| Mô-đun | Dòng trùng lặp | Tổng dòng mã | Tỷ lệ mô-đun |
|---|---:|---:|---:|
| Thanh toán | 50 | 1.000 | 5% |
| Báo cáo | 300 | 3.000 | 10% |
| **Tổng** | **350** | **4.000** | **8,75%** |

Trung bình cộng là 7,5%, còn tỷ lệ gộp là 8,75%. Mẫu số lớn hơn của mô-đun Báo cáo khiến tỷ lệ của nó có trọng số lớn hơn trong phép tính toàn repository.

Duplication có một điểm cần chú ý về ranh giới mô-đun: cùng một khối mã có thể xuất hiện ở hai hoặc nhiều mô-đun. Một công cụ có thể đếm dòng trùng lặp theo file, theo khối hoặc theo cách phân bổ riêng. Nếu cộng số liệu mô-đun mà mỗi mô-đun đã tính toàn bộ khối trùng lặp dùng chung, tổng có thể đếm lặp cùng một bằng chứng. Hãy xác định chính sách attribution của công cụ, hoặc chạy phân tích ở cấp repository để lấy số tổng theo đúng thuật toán của nó. Không tự cộng các số đếm nếu chúng không độc lập.

Ngoài tỷ lệ, nên xem số khối trùng lặp, vị trí xuất hiện và mô-đun liên quan. Mã sinh tự động, cấu hình khai báo hoặc đoạn mã giống nhau nhưng thuộc các miền nghiệp vụ độc lập có thể cần xử lý khác nhau. Chỉ số là tín hiệu để điều tra; không phải mọi đoạn giống nhau đều nên được hợp nhất.

## Tổng hợp complexity mà không che khuất điểm nóng

Complexity thường được đo ở cấp hàm hoặc phương thức. Cyclomatic complexity ước lượng số đường đi độc lập qua cấu trúc điều khiển; cognitive complexity ước lượng mức khó hiểu của luồng logic theo quy tắc của công cụ. Hai chỉ số này khác nhau và không được gộp chung.

Giả sử mỗi hàm có điểm cyclomatic complexity \(C_j\). Có thể tính:

- **Tổng complexity:** \(\sum_j C_j\), hữu ích để biết tổng khối lượng độ phức tạp trong phạm vi.
- **Complexity trung bình mỗi hàm:** \(\frac{\sum_j C_j}{Số\ hàm}\), hữu ích để so sánh mức trung bình khi phạm vi và cách đo tương đương.
- **Số hàm vượt ngưỡng:** đếm hàm có complexity cao hơn ngưỡng nhóm đã chọn, hữu ích để xác định điểm nóng cần review.
- **Phân vị hoặc phân bố:** cho biết phần đuôi của phân bố, chẳng hạn các hàm thuộc nhóm phức tạp nhất.

Ví dụ:

| Mô-đun | Tổng complexity | Số hàm | Trung bình mỗi hàm |
|---|---:|---:|---:|
| Đơn hàng | 30 | 10 | 3,0 |
| Tài khoản | 100 | 100 | 1,0 |
| **Tổng** | **130** | **110** | **1,18** |

Trung bình cộng của hai mức trung bình mô-đun là 2,0. Trung bình theo số hàm của toàn hệ thống là 130 / 110 = 1,18. Nếu muốn mỗi mô-đun có trọng số ngang nhau, 2,0 có thể trả lời câu hỏi về “mô-đun trung bình”; nó không phải complexity trung bình của một hàm trong toàn repository.

Không nên chỉ nhìn tổng complexity: mô-đun lớn thường có tổng điểm cao hơn vì có nhiều hàm hơn. Cũng không nên chỉ nhìn trung bình: một vài hàm cực kỳ phức tạp có thể bị che khuất bởi nhiều hàm đơn giản. Hãy kết hợp tổng, trung bình theo số hàm, số hàm vượt ngưỡng, giá trị lớn nhất và phân bố. Nếu cần tính phân vị toàn repository, phải có dữ liệu ở cấp hàm hoặc phân bố đủ chi tiết; không thể lấy trung bình các percentile của từng mô-đun để suy ra percentile chung.

Một chỉ số complexity trên KLOC có thể hỗ trợ so sánh mật độ khi cách đo và ngôn ngữ tương đương, nhưng cần ghi rõ cách tính KLOC và loại dòng được dùng. So sánh trực tiếp giữa các ngôn ngữ hoặc công cụ có quy tắc complexity khác nhau có thể dẫn đến kết luận sai.

## Các phép tổng hợp khác: đếm, tỷ lệ và trạng thái

Không phải mọi metric đều là tỷ lệ. Cần chọn phép tổng hợp phù hợp với bản chất dữ liệu:

| Loại metric | Cách tổng hợp thường dùng | Lưu ý |
|---|---|---|
| Số bug, vulnerability hoặc issue | Cộng số lượng các issue duy nhất trong phạm vi. | Khử trùng lặp nếu cùng issue xuất hiện ở nhiều báo cáo hoặc module; phân nhóm severity riêng. |
| Issue trên KLOC | Tổng issue duy nhất chia tổng KLOC cùng phạm vi. | Không lấy trung bình tỷ lệ issue/KLOC của từng mô-đun nếu muốn mật độ toàn repository. |
| Số hàm vượt ngưỡng complexity | Cộng số hàm duy nhất vượt ngưỡng. | Đảm bảo mỗi hàm chỉ thuộc một mô-đun trong phép roll-up. |
| Thời gian xử lý cảnh báo | Tính từ các bản ghi sự kiện ở cấp issue. | Nên xem trung vị và phân vị, không chỉ trung bình nếu có ngoại lệ kéo dài. |
| Quality Gate | Đánh giá theo chính sách ở cấp cần quyết định. | Không lấy trung bình trạng thái đạt/trượt của các mô-đun. |

Một repository có thể có coverage chung đạt mục tiêu nhưng một mô-đun quan trọng vẫn có coverage thấp. Vì vậy, dashboard cấp cao nên kết hợp tỷ lệ gộp với danh sách mô-đun có rủi ro hoặc không đạt điều kiện bắt buộc. Quality Gate toàn repository có thể yêu cầu mọi mô-đun quan trọng đạt ngưỡng tối thiểu, hoặc áp dụng quy tắc riêng cho từng nhóm; chính sách cần được nêu rõ.

## Ví dụ truy vấn để roll-up từ dữ liệu gốc

Giả sử dữ liệu được lưu theo snapshot và mô-đun. Trước tiên, cần bảo đảm mỗi dòng dữ liệu đã được gán đúng module, đúng commit và không bị nhân bản do join. Có thể tổng hợp coverage như sau:

```sql
SELECT
  SUM(covered_lines) AS covered_lines,
  SUM(executable_lines) AS executable_lines,
  100.0 * SUM(covered_lines)
    / NULLIF(SUM(executable_lines), 0) AS coverage_percent
FROM module_coverage
WHERE snapshot_id = :snapshot_id;
```

Duplication có thể được tổng hợp tương tự nếu các dòng đếm là độc lập và cùng tuân theo định nghĩa của công cụ:

```sql
SELECT
  SUM(duplicated_lines) AS duplicated_lines,
  SUM(lines_of_code) AS lines_of_code,
  100.0 * SUM(duplicated_lines)
    / NULLIF(SUM(lines_of_code), 0) AS duplication_percent
FROM module_duplication
WHERE snapshot_id = :snapshot_id;
```

Trung bình complexity theo hàm cần tổng điểm và số hàm:

```sql
SELECT
  SUM(total_cyclomatic_complexity) AS total_complexity,
  SUM(function_count) AS function_count,
  1.0 * SUM(total_cyclomatic_complexity)
    / NULLIF(SUM(function_count), 0) AS average_per_function
FROM module_complexity
WHERE snapshot_id = :snapshot_id;
```

`NULLIF` giúp tránh chia cho 0. Nếu mẫu số bằng 0, kết quả cần được biểu diễn là không áp dụng hoặc không có dữ liệu theo ngữ cảnh, thay vì tự động thay bằng 0%. Các truy vấn chỉ mang tính minh họa; tên bảng và trường cần thay theo hệ thống lưu trữ thực tế.

Nếu cần join nhiều bảng, hãy tổng hợp từng metric về đúng cấp trước rồi mới kết hợp kết quả. Join bảng coverage với bảng issues có quan hệ một-nhiều có thể nhân số dòng coverage và làm `SUM` bị phóng đại. CTE hoặc bảng trung gian theo snapshot/module giúp giữ đúng hạt dữ liệu. Luôn kiểm tra số lượng dòng và đối chiếu một vài mô-đun trước khi tin vào tổng.

## Dữ liệu thiếu, mẫu số bằng không và phạm vi chồng lấn

Ba tình huống sau phải được phân biệt:

- **Có dữ liệu và mẫu số dương:** tính tỷ lệ theo tử số và mẫu số.
- **Có dữ liệu nhưng mẫu số bằng không:** tỷ lệ không xác định hoặc không áp dụng, ví dụ mô-đun không có dòng thực thi để đo coverage.
- **Không có dữ liệu hoặc lần phân tích thất bại:** chưa có căn cứ để tính; không được coi như mô-đun có tỷ lệ 0% hoặc 100%.

Khi một mô-đun chưa có dữ liệu, dashboard cần thể hiện rõ trạng thái thiếu hoặc chưa áp dụng. Nếu chỉ bỏ mô-đun đó khỏi phép tổng hợp mà không hiển thị, người đọc có thể tưởng rằng toàn repository đã được đo đầy đủ. Có thể báo thêm tỷ lệ hoàn tất phân tích, ví dụ số mô-đun có snapshot hợp lệ trên tổng số mô-đun dự kiến; chỉ số này mô tả độ đầy đủ của dữ liệu, không phải chất lượng mã.

Phạm vi mô-đun chồng lấn cũng gây sai số. Nếu cùng một file được gán vào hai module hoặc một package dùng chung được tính vào cả service và thư viện, tổng dòng mã, số hàm và tử số có thể bị đếm hai lần. Hãy quy định một chủ sở hữu duy nhất cho file dùng chung, tách chúng thành module shared riêng, hoặc dùng phép roll-up ở cấp repository từ tập file duy nhất. Cần chọn một chính sách nhất quán và ghi rõ cách phân bổ.

## So sánh xu hướng giữa các snapshot

Một tỷ lệ thay đổi có thể do chất lượng thay đổi, nhưng cũng có thể do mẫu số hoặc phạm vi thay đổi. Ví dụ, coverage giảm sau khi thêm một mô-đun lớn chưa có test không nhất thiết có nghĩa các mô-đun cũ vừa suy giảm. Ngược lại, loại bỏ nhiều dòng chưa được kiểm thử có thể làm coverage tăng dù test không được cải thiện.

Khi so sánh theo thời gian:

1. Dùng cùng định nghĩa metric, scanner, Quality Profile và chính sách include/exclude; nếu cấu hình thay đổi, ghi rõ mốc thay đổi.
2. So sánh snapshot trên commit và phạm vi có thể xác định; không ghép báo cáo của các commit khác nhau thành một kết quả duy nhất.
3. Lưu cả tử số và mẫu số theo từng snapshot, không chỉ lưu phần trăm.
4. Theo dõi mô-đun được thêm, xóa, đổi ranh giới hoặc chuyển quyền sở hữu.
5. Xem đồng thời tỷ lệ gộp và kết quả từng mô-đun để nhận diện tác động thành phần.
6. Tách chỉ số mã mới khỏi chỉ số toàn bộ mã; hai nhóm trả lời hai câu hỏi khác nhau.

Một cách báo cáo hữu ích là hiển thị tỷ lệ toàn repository, quy mô mẫu số, độ đầy đủ dữ liệu và một bảng xếp hạng mô-đun theo rủi ro. Không nên dùng một tỷ lệ chung để che khuất mô-đun trọng yếu hoặc thay đổi bất thường.

## Quy trình tổng hợp theo mô-đun

Nhóm có thể áp dụng quy trình sau cho mỗi lần tạo báo cáo chất lượng:

1. **Chốt snapshot:** xác định repository, commit, nhánh, PR, thời điểm và phiên bản scanner.
2. **Chốt ranh giới:** ánh xạ file vào mô-đun, xác định file dùng chung và các quy tắc loại trừ.
3. **Kiểm tra độ đầy đủ:** xác nhận mỗi mô-đun có dữ liệu hợp lệ cho metric cần tổng hợp; đánh dấu rõ phần thiếu hoặc không áp dụng.
4. **Lưu số đo gốc:** giữ numerator, denominator, số hàm, số issue và dữ liệu phân bố cần thiết theo mô-đun.
5. **Khử trùng lặp:** bảo đảm file, issue, function và khối mã dùng chung không bị tính lặp.
6. **Tính lại ở cấp đích:** cộng các đại lượng độc lập rồi mới tính tỷ lệ; tính trung bình theo số hàm khi cần; giữ phân bố cho các metric không thể suy ra từ trung bình.
7. **Đánh giá gate và ngoại lệ:** áp dụng điều kiện cấp repository và các ngưỡng tối thiểu theo mô-đun nếu cần.
8. **Giải thích kết quả:** trình bày công thức, phạm vi, dữ liệu thiếu, mô-đun ngoại lệ và thay đổi cấu hình.

Khi phát hiện số liệu bất thường, hãy kiểm tra lại dữ liệu gốc của một vài mô-đun và tự tính bằng máy tính hoặc truy vấn độc lập. Đối chiếu này thường phát hiện lỗi join, mẫu số bị nhân đôi, mô-đun bị bỏ sót hoặc công thức trung bình không phù hợp.

## Checklist trước khi công bố dashboard

- [ ] Mọi mô-đun thuộc phạm vi đều có snapshot hợp lệ hoặc được đánh dấu rõ là thiếu/không áp dụng.
- [ ] Các tỷ lệ dùng cùng định nghĩa, đơn vị và chính sách phạm vi.
- [ ] Coverage được tính từ tổng dòng/nhánh đã chạy chia tổng dòng/nhánh có thể đo tương ứng.
- [ ] Duplication dùng tử số và mẫu số theo đúng định nghĩa công cụ, có xử lý khối trùng lặp xuyên mô-đun.
- [ ] Complexity được tổng hợp theo số hàm hoặc phân bố; tổng điểm không bị diễn giải như tỷ lệ chất lượng.
- [ ] File và issue không bị đếm lặp khi roll-up.
- [ ] Mẫu số bằng không và dữ liệu thiếu được biểu diễn riêng, không thay bằng 0.
- [ ] Chỉ số mã mới được tách khỏi chỉ số toàn bộ mã.
- [ ] Snapshot so sánh được về commit, scanner, profile và phạm vi.
- [ ] Dashboard trình bày công thức, quy mô mẫu số và các mô-đun rủi ro cao.

Tổng hợp theo mô-đun có giá trị khi nó giữ được cả bức tranh chung lẫn khác biệt giữa các thành phần. Với coverage và duplication, hãy cộng số lượng gốc rồi tính lại tỷ lệ theo tổng mẫu số. Với complexity, hãy tổng hợp điểm theo số hàm và xem phân bố để tìm điểm nóng. Khi giữ ranh giới rõ ràng, xử lý dữ liệu thiếu và công bố công thức minh bạch, nhóm có thể dùng các chỉ số để ưu tiên cải tiến theo bằng chứng mà không bị đánh lừa bởi một phép trung bình sai.
