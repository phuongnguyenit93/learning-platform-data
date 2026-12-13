# Tránh bảng điểm gây hiểu nhầm hoặc che mất dữ liệu thiếu

## 1. Vì sao bảng điểm chất lượng có thể gây hiểu nhầm?

Báo cáo continuous inspection thường tổng hợp coverage, duplication, complexity, findings, dependency risk và quality gate thành dashboard hoặc scorecard. Bảng điểm giúp người đọc nắm tình hình nhanh, nhưng cũng có thể khiến họ đưa ra kết luận sai nếu số liệu thiếu, cũ, khác phạm vi hoặc được gộp theo cách không phù hợp.

Một dashboard hiển thị “92/100” có vẻ rõ ràng, nhưng người xem cần biết:

- Những chỉ số nào đã được đo?
- Chỉ số nào bị thiếu hoặc chưa cập nhật?
- Mẫu số và phạm vi tính có giống giữa các module không?
- Một finding nghiêm trọng có bị điểm tốt ở chỉ số khác che lấp không?
- Điểm tổng hợp có phản ánh rủi ro thực tế hay chỉ phản ánh cách chọn trọng số?
- Số liệu có thuộc cùng commit, cùng thời điểm và cùng cấu hình không?

Một scorecard tốt phải giúp người đọc hiểu cả điều đã biết lẫn điều chưa biết. **Dữ liệu thiếu phải được thể hiện là thiếu; không được âm thầm biến thành zero, pass hoặc điểm trung bình tốt.**

Mục tiêu của bài này là thiết kế báo cáo trung thực, có thể giải thích và hỗ trợ hành động. Điểm tổng hợp chỉ là cách trình bày phụ trợ; bằng chứng, định nghĩa measure và trạng thái dữ liệu vẫn phải có thể truy xuất.

## 2. Phân biệt scorecard, metric và quality gate

Ba khái niệm này phục vụ những mục đích khác nhau:

- **Metric/measure:** một giá trị được đo theo định nghĩa cụ thể, ví dụ new-code coverage là 84% hoặc số blocker finding mới là 1.
- **Quality gate:** tập điều kiện chính sách để quyết định một analysis có đạt hay không. Gate có thể có điều kiện bắt buộc và không nên bị thay thế bằng điểm trung bình.
- **Scorecard:** cách trình bày một nhóm metrics, trạng thái, xu hướng và mức độ đầy đủ để người đọc đánh giá.

| Thành phần | Câu hỏi chính | Ví dụ |
|---|---|---|
| Metric | Đã đo được điều gì? | Coverage 84%, duplication 3.2% |
| Gate condition | Có đáp ứng ngưỡng bắt buộc không? | New-code coverage >= 80% |
| Scorecard | Tình hình tổng thể và dữ liệu có đáng tin không? | Coverage đạt, security có finding mới, dependency scan stale |

Một dự án có thể có scorecard nhìn chung tốt nhưng vẫn fail quality gate vì một điều kiện bảo mật bắt buộc. Điều đó không mâu thuẫn: scorecard cung cấp bức tranh nhiều chiều, gate thực thi chính sách cụ thể.

Không nên biến quality gate thành một con số tổng hợp rồi cho phép điểm tốt ở coverage bù trừ cho vulnerability nghiêm trọng. Những điều kiện có tính bắt buộc cần được thể hiện riêng.

## 3. Sáu trạng thái dữ liệu cần phân biệt

Trước khi tính điểm hoặc vẽ biểu đồ, hãy xác định trạng thái của từng measure.

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| Measured value | Có dữ liệu hợp lệ, kể cả khi giá trị bằng 0 | Hiển thị số và đơn vị |
| Missing / Not reported | Đáng lẽ có dữ liệu nhưng report không được tạo hoặc không được nhập | Hiển thị “Thiếu dữ liệu” |
| Pending | Phân tích hoặc xử lý report chưa hoàn tất | Hiển thị “Đang xử lý” |
| Stale | Có dữ liệu nhưng đã quá thời hạn freshness quy định | Hiển thị “Dữ liệu cũ” kèm thời điểm |
| Not applicable (N/A) | Measure không áp dụng cho phạm vi này theo quy tắc đã định | Hiển thị “Không áp dụng” và lý do |
| Failed / Invalid | Có report nhưng không hợp lệ, không đọc được hoặc không qua validation | Hiển thị “Lỗi dữ liệu” |

Các trạng thái này không thể thay thế lẫn nhau.

### 3.1. Zero là một kết quả đo, không phải dữ liệu thiếu

Ví dụ, report coverage hợp lệ cho biết có 100 dòng executable và không dòng nào được thực thi. Coverage bằng 0% là kết quả đo hợp lệ.

Ngược lại, nếu test không chạy hoặc XML không được tạo, không có bằng chứng để kết luận coverage bằng 0%. Trường hợp này phải hiển thị missing hoặc failed tùy nguyên nhân.

Tương tự, zero blocker finding chỉ có ý nghĩa khi scanner đã phân tích thành công đúng phạm vi. Nếu scanner không chạy, không được hiển thị “0 blocker”.

### 3.2. N/A cần có lý do

Một repository chỉ chứa tài liệu hoặc cấu hình có thể không có dòng Java executable để tính line coverage. Coverage có thể là N/A nếu quy tắc đo xác nhận không có đối tượng áp dụng.

Không dùng N/A để che việc report bị thiếu. Nếu module có source và đáng lẽ phải có coverage report nhưng pipeline không tạo report, trạng thái phải là missing hoặc failed.

### 3.3. Stale khác với missing

Stale có nghĩa dữ liệu từng được tạo thành công nhưng không còn đủ mới để đại diện cho trạng thái hiện tại. Ví dụ, dashboard hiển thị dependency scan từ 20 ngày trước trong khi policy yêu cầu quét hằng ngày.

Dữ liệu stale vẫn có thể hữu ích cho lịch sử, nhưng không nên được trình bày như kết quả mới nhất.

## 4. Xác định data contract cho mỗi measure

Một metric chỉ có ý nghĩa khi định nghĩa và nguồn dữ liệu rõ ràng. Với mỗi measure, cần ghi:

- Tên và mô tả.
- Đơn vị.
- Công thức hoặc cách tính.
- Numerator và denominator nếu là tỷ lệ.
- Phạm vi source/module/branch.
- Nguồn report hoặc API.
- Điều kiện để dữ liệu được xem là hợp lệ.
- Tần suất cập nhật và freshness threshold.
- Quy tắc xử lý zero, missing, stale và N/A.
- Tool/version và thời điểm đo.
- Owner của dữ liệu.

Ví dụ data contract:

~~~yaml
metric:
  name: new_code_line_coverage
  unit: percent
  numerator: covered_executable_lines
  denominator: executable_lines_to_cover
  scope: pull_request_new_code
  source: coverage_xml
  required: true
  freshness_max_age: 24h
  missing_state: NOT_REPORTED
  zero_denominator_state: NOT_APPLICABLE
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Tên trường và cách tính phải theo công cụ thực tế. Điểm quan trọng là người đọc có thể biết 84% được tính từ dữ liệu nào và phạm vi nào.

## 5. Luôn hiển thị mẫu số và phạm vi đo

Tỷ lệ phần trăm mà không có mẫu số có thể gây hiểu nhầm.

Ví dụ:

| Module | Covered lines | Lines to cover | Coverage |
|---|---:|---:|---:|
| Auth | 90 | 100 | 90% |
| Shared utility | 9 | 10 | 90% |
| Payment | 40 | 100 | 40% |

Auth và Shared utility đều có 90%, nhưng quy mô và mức ảnh hưởng có thể khác nhau. Một module nhỏ có thể dao động mạnh chỉ vì vài dòng được thêm hoặc xóa.

Khi hiển thị tỷ lệ, nên cho phép xem số lượng covered/total, số file hoặc số module tham gia tính toán. Với finding, hiển thị số lượng theo severity và phạm vi thay vì chỉ một điểm.

### 5.1. Định nghĩa denominator nhất quán

Các công cụ có thể khác nhau về cách tính dòng executable, branch, generated code, test code và file exclusions. Không so sánh hai tỷ lệ nếu mẫu số hoặc phạm vi không tương đương.

Khi thay đổi exclusions hoặc source scope, hãy đánh dấu mốc thay đổi trên dashboard. Một mức tăng coverage do loại module khó kiểm thử khỏi phạm vi không phải là cải thiện test.

### 5.2. Phân biệt tỷ lệ mã mới và toàn bộ mã

New-code coverage trả lời câu hỏi về phần thay đổi trong PR; overall coverage phản ánh toàn bộ mã trong phạm vi project. Hai số liệu nên được đặt cạnh nhau nhưng không được dùng thay thế nhau.

Ví dụ, new-code coverage 90% và overall coverage 54% có thể cùng đúng. PR mới được kiểm thử tốt trong khi repository còn nợ test lịch sử.

## 6. Không gộp các metric khác đơn vị một cách tùy tiện

Coverage là tỷ lệ phần trăm; complexity có thể là số nhánh hoặc điểm theo công cụ; vulnerability có severity; duplication là tỷ lệ hoặc số dòng; debt có thể là thời gian ước tính.

Không thể cộng trực tiếp các đại lượng này thành một điểm có ý nghĩa nếu chưa có mô hình chuẩn hóa được giải thích.

Ví dụ, phép tính 85% coverage + 4 blocker + 12 complexity points không tạo ra một tổng số có đơn vị rõ ràng. Trước khi kết hợp, cần xác định:

- Mỗi metric đo khía cạnh nào?
- Giá trị cao là tốt hay xấu?
- Có ngưỡng hoặc thang chuẩn hóa nào?
- Trọng số dựa trên rủi ro hay chỉ là lựa chọn trình bày?
- Một metric có thể bù trừ cho metric khác không?
- Dữ liệu thiếu có làm thay đổi mẫu số điểm tổng không?

Trong nhiều trường hợp, scorecard theo từng chiều có ý nghĩa hơn một composite score.

## 7. Rủi ro của composite score và trọng số

Một số tổ chức muốn có điểm 0–100 để theo dõi xu hướng. Có thể xây dựng điểm tổng hợp, nhưng phải công khai cách tính và giới hạn của nó.

Giả sử một mô hình minh họa gồm:

- Coverage score.
- Maintainability score.
- Security score.
- Test reliability score.

Mỗi thành phần được chuẩn hóa về cùng thang điểm và có trọng số. Tuy nhiên, lựa chọn trọng số là quyết định chính sách. Nó có thể làm thay đổi thứ hạng dù dữ liệu gốc không thay đổi.

### 7.1. Điểm cao có thể che giấu vấn đề nghiêm trọng

Giả sử coverage và maintainability rất tốt, nhưng có một vulnerability nghiêm trọng đã xác nhận. Nếu điểm tổng lấy trung bình, hai chiều tốt có thể bù cho rủi ro bảo mật.

Đối với các điều kiện bắt buộc, cần dùng hard gate hoặc trạng thái riêng. Không nên để điểm tổng hợp làm lu mờ blocker, critical vulnerability hoặc điều kiện release bắt buộc.

### 7.2. Công khai công thức và trọng số

Nếu sử dụng composite score, hãy công bố:

- Metrics được đưa vào.
- Công thức chuẩn hóa từng metric.
- Trọng số và lý do chọn.
- Cách xử lý giá trị vượt ngưỡng.
- Cách xử lý missing, stale và N/A.
- Ngày hiệu lực và version của mô hình.
- Các giới hạn khi so sánh giữa project hoặc thời kỳ.

Không thay trọng số âm thầm giữa các kỳ. Khi mô hình thay đổi, cần đánh dấu phiên bản scorecard và tránh nối chuỗi xu hướng như thể công thức vẫn giữ nguyên.

## 8. Không biến dữ liệu thiếu thành điểm trung bình tốt

Một lỗi phổ biến là tính điểm tổng trên những metric hiện có rồi hiển thị như điểm đầy đủ.

Ví dụ, scorecard dự kiến có ba chiều bằng trọng số nhau:

| Chiều | Điểm |
|---|---:|
| Coverage | 90 |
| Security | 100 |
| Duplication | Missing |

Nếu bỏ chiều duplication và lấy trung bình hai chiều còn lại, điểm hiển thị là 95/100. Người xem có thể tưởng hệ thống rất tốt dù một chiều quan trọng chưa được đo.

Có ba cách xử lý minh bạch:

1. **Không tính composite score:** hiển thị từng metric và trạng thái thiếu.
2. **Hiển thị điểm một phần:** ghi rõ “95/100 trên 2/3 chiều”, trạng thái tổng là Partial.
3. **Chỉ tính điểm khi đủ dữ liệu bắt buộc:** nếu thiếu một chiều quan trọng, không công bố điểm tổng.

Nếu tổ chức chọn cách chuẩn hóa lại trọng số trên phần dữ liệu hiện có, phải công bố rõ số chiều được dùng và không so sánh trực tiếp với điểm đầy đủ.

### 8.1. Missing không phải là zero

Gán missing thành 0 có thể làm điểm thấp giả tạo; bỏ missing khỏi mẫu số có thể làm điểm cao giả tạo. Cả hai đều che giấu chất lượng dữ liệu.

Hãy tách hai câu hỏi:

- Chất lượng mã hiện tại ra sao?
- Bằng chứng cần thiết đã được thu thập đầy đủ chưa?

Một scorecard có thể có metrics tốt nhưng evidence completeness thấp. Trạng thái tổng nên thể hiện cả hai.

## 9. Xử lý dữ liệu thiếu theo nguyên nhân

Không nên hiển thị tất cả trường hợp missing bằng một nhãn chung nếu nguyên nhân có thể xác định.

| Nguyên nhân | Trạng thái đề xuất | Hành động |
|---|---|---|
| Test task chưa chạy | Pending hoặc Missing | Chạy test hoặc chờ task |
| Coverage XML không được tạo | Missing | Kiểm tra task và output path |
| XML không parse được | Failed/Invalid | Sửa schema hoặc định dạng |
| Scanner chưa phân tích module | Missing | Kiểm tra module scope |
| Module không có executable source | N/A | Ghi lý do |
| Analysis đang xử lý trên server | Pending | Chờ trạng thái cuối |
| Dữ liệu cũ hơn freshness threshold | Stale | Chạy lại scan |
| API không truy cập được | Unavailable | Báo lỗi nguồn dữ liệu |
| Report bị thiếu một phần module | Partial | Hiển thị module đã có và module thiếu |

Trạng thái phải phản ánh đúng nơi lỗi xảy ra. Ví dụ, scanner upload thành công nhưng server task vẫn pending thì không nên hiển thị “0 findings”; kết quả chưa sẵn sàng.

## 10. Kiểm tra tính đầy đủ của dữ liệu trước khi chấm điểm

Trước khi tạo scorecard, cần một bước data validation.

Có thể kiểm tra:

- Tất cả module bắt buộc có trong build graph đã được phân tích chưa?
- Test task bắt buộc đã chạy chưa?
- Test report có tồn tại và parse được không?
- Coverage report có thuộc đúng commit/build không?
- Scanner analysis có hoàn tất không?
- Các measure bắt buộc có giá trị và denominator hợp lệ không?
- Report có quá cũ không?
- Source exclusions có thay đổi không?
- Module mới có được thêm vào danh sách expected scope không?
- Có task nào bị timeout hoặc fail nhưng dashboard vẫn giữ dữ liệu cũ không?

### 10.1. Data completeness là một chỉ số riêng

Có thể theo dõi tỷ lệ module có đủ dữ liệu bắt buộc:

~~~text
Evidence completeness
= Số module có đủ dữ liệu hợp lệ
  / Tổng số module bắt buộc
  x 100%
~~~

Ví dụ, 8 trong 10 module có đủ coverage và scan result thì completeness là 80%. Không nên chỉ hiển thị scorecard quality của 8 module đó như thể đại diện cho cả repository.

Completeness không thay thế chất lượng mã. Nó cho biết mức độ đầy đủ của bằng chứng đang dùng để đánh giá.

## 11. Độ mới của dữ liệu và thời điểm cập nhật

Dashboard có thể kết hợp dữ liệu từ nhiều nguồn có tần suất khác nhau. Analysis source code có thể chạy mỗi PR, dependency scan chạy hằng ngày và full scan chạy mỗi tuần.

Nếu tất cả được hiển thị cạnh nhau mà không có timestamp, người xem có thể tưởng chúng được cập nhật cùng lúc.

Mỗi metric nên có:

- Thời điểm đo hoặc hoàn tất analysis.
- Thời điểm dữ liệu được nhập vào dashboard.
- Freshness threshold.
- Source system.
- Trạng thái pending/stale nếu quá hạn.

Ví dụ:

| Metric | Giá trị | Thời điểm | Trạng thái |
|---|---:|---|---|
| New-code coverage | 86% | 10:42 UTC | Current |
| Static analysis | 2 new issues | 10:45 UTC | Current |
| Dependency scan | 1 advisory | 3 ngày trước | Stale nếu policy yêu cầu quét hằng ngày |
| Integration test | Pending | Đang chạy | Pending |

Một dashboard có thể hiển thị các nguồn dữ liệu không đồng thời, nhưng phải nói rõ thời điểm và giới hạn so sánh.

## 12. Tổng hợp theo module mà không che giấu rủi ro

Điểm tổng repository có thể che khuất module nhỏ nhưng quan trọng. Ví dụ, coverage tổng cao vì module common lớn có nhiều test, trong khi module payment có coverage thấp.

Nên hiển thị nhiều cấp:

- Toàn repository hoặc sản phẩm.
- Module/service.
- Package hoặc thành phần quan trọng.
- New code của PR.
- Overall code.
- Các module có dữ liệu thiếu.

### 12.1. Không lấy trung bình cộng các tỷ lệ nếu không phù hợp

Ví dụ:

| Module | Covered | To cover | Coverage |
|---|---:|---:|---:|
| Common | 900 | 1.000 | 90% |
| Payment | 40 | 100 | 40% |

Coverage tổng theo số dòng là:

~~~text
(900 + 40) / (1.000 + 100) = 85.45%
~~~

Trung bình cộng đơn giản của 90% và 40% là 65%. Hai phép tính trả lời hai câu hỏi khác nhau. Tỷ lệ theo tổng dòng phản ánh toàn bộ dòng trong phạm vi; trung bình module cho mỗi module trọng số ngang nhau. Dashboard cần ghi rõ cách aggregation và không trộn hai cách.

Nếu muốn đánh giá module quan trọng ngang nhau, có thể hiển thị phân phối module hoặc tỷ lệ module đạt ngưỡng, bên cạnh overall weighted coverage.

### 12.2. Tránh Simpson's paradox

Một tỷ lệ tổng có thể cải thiện trong khi một số module riêng lẻ suy giảm nếu quy mô hoặc tỷ trọng module thay đổi. Ví dụ, thêm một module lớn có coverage cao có thể làm overall coverage tăng dù module payment giảm.

Vì vậy, khi so sánh xu hướng, hãy giữ cùng cohort/module set hoặc đánh dấu module mới, module đã loại bỏ và thay đổi denominator.

## 13. Không dùng scorecard để xếp hạng team một cách máy móc

Scorecard có thể hỗ trợ ưu tiên cải tiến, nhưng xếp hạng team bằng một điểm tổng thường tạo động cơ tối ưu con số thay vì giảm rủi ro.

Các hệ quả có thể có:

- Loại file khó đo khỏi phạm vi để tăng coverage.
- Suppress finding thay vì sửa nguyên nhân.
- Chia nhỏ hoặc chuyển code để thay đổi duplication.
- Chọn test dễ đạt coverage nhưng assertion yếu.
- Trì hoãn nâng dependency để tránh finding mới.
- Tránh thay đổi module phức tạp vì sợ điểm giảm.
- Ưu tiên số lượng finding đóng hơn là mức rủi ro được giảm.

Đây là biểu hiện của việc tối ưu chỉ số thay cho mục tiêu chất lượng.

Nếu dùng scorecard trong review team, hãy xem bối cảnh: độ quan trọng module, quy mô thay đổi, loại công việc, ownership và dữ liệu completeness. Dùng số liệu để đặt câu hỏi và hỗ trợ quyết định, không tự động suy ra năng suất hoặc năng lực cá nhân.

## 14. Chọn metrics cân bằng và có khả năng hành động

Một scorecard nên gồm một số nhóm chỉ số đủ để nhìn các khía cạnh khác nhau.

| Nhóm | Ví dụ measure | Câu hỏi hỗ trợ |
|---|---|---|
| Reliability | Bug mới theo severity, thời gian khắc phục | Có lỗi mới và tồn đọng đáng kể không? |
| Security | Vulnerability, hotspot, dependency advisory | Rủi ro bảo mật nào cần xác minh? |
| Testability | New-code coverage, test failures, flaky rate | Thay đổi có được kiểm tra đáng tin cậy không? |
| Maintainability | Duplication, complexity, code smell/debt | Mã có dễ hiểu và thay đổi không? |
| Delivery | Gate status, analysis success, time to feedback | Kiểm tra có hoàn tất kịp thời không? |
| Evidence quality | Completeness, freshness, mapping validity | Dữ liệu có đủ và đúng thời điểm không? |

Không nhất thiết phải hiển thị mọi metric ở trang đầu. Có thể dùng phần tổng quan với các trạng thái và link drill-down, nhưng không được bỏ mất thông tin về dữ liệu thiếu hoặc điều kiện gate bắt buộc.

## 15. Thiết kế trạng thái tổng thể thay vì chỉ một điểm

Có thể dùng các trạng thái tổng hợp dễ hiểu:

- **Pass:** mọi điều kiện bắt buộc đạt và dữ liệu cần thiết đầy đủ, còn mới.
- **Fail:** có ít nhất một điều kiện bắt buộc không đạt.
- **Partial:** một phần metrics đã có nhưng còn chiều bắt buộc thiếu.
- **Pending:** phân tích hoặc report chưa hoàn tất.
- **Stale:** dữ liệu có nhưng vượt freshness threshold.
- **Unavailable:** nguồn dữ liệu lỗi hoặc không truy cập được.
- **Not applicable:** phạm vi không có đối tượng áp dụng theo quy tắc đã định.

Nếu có composite score, hiển thị nó bên cạnh trạng thái và completeness. Không để số điểm che trạng thái Partial, Stale hoặc Fail.

### 15.1. Thứ tự ưu tiên trạng thái

Khi nhiều điều kiện cùng xuất hiện, cần quy định thứ tự. Ví dụ:

1. Fail nếu có hard gate condition đã được đánh giá và không đạt.
2. Pending nếu analysis bắt buộc chưa hoàn tất.
3. Partial nếu một nguồn bắt buộc thiếu.
4. Stale nếu dữ liệu quan trọng đã quá hạn.
5. Pass chỉ khi đủ dữ liệu bắt buộc, dữ liệu còn mới và gate đạt.
6. N/A chỉ khi toàn bộ measure liên quan thực sự không áp dụng.

Thứ tự cụ thể phụ thuộc policy. Điều quan trọng là pass không thể được gán khi dữ liệu bắt buộc chưa có.

## 16. Trình bày xu hướng mà không tạo ấn tượng sai

Trend chart nên cho biết dữ liệu có thể so sánh được hay không.

Khi so sánh theo tuần/sprint:

- Giữ định nghĩa metric và denominator ổn định.
- Ghi mốc thay đổi scanner, profile, gate và exclusions.
- Đánh dấu module mới hoặc module bị loại khỏi phạm vi.
- Không nối liền khoảng thời gian thiếu dữ liệu như thể giá trị bằng 0.
- Phân biệt actual measure với forecast hoặc estimate.
- Ghi timestamp và timezone.
- Giải thích các đợt thay đổi lớn.

Nếu dữ liệu một tuần thiếu, biểu đồ nên có gap hoặc nhãn missing. Không nội suy tự động nếu người xem có thể hiểu nhầm giá trị ước tính là kết quả đo.

### 16.1. Dùng trung bình trượt có điều kiện

Moving average có thể giảm nhiễu của trend, nhưng không nên làm mờ finding nghiêm trọng mới. Nếu dùng trung bình trượt, hãy giữ raw value và hiển thị cảnh báo riêng cho blocker/vulnerability mới.

### 16.2. So sánh cùng cohort

Khi đo tỷ lệ module đạt coverage target, giữ cùng danh sách module qua các kỳ hoặc giải thích thay đổi. Nếu cohort thay đổi, hiển thị cả số module và tổng số module tham gia.

## 17. Ví dụ: scorecard có dữ liệu thiếu

Giả sử một repository có bốn module bắt buộc. Dashboard nhận được:

| Module | Coverage | Static analysis | Dependency scan | Trạng thái dữ liệu |
|---|---:|---|---|---|
| Auth | 88% | 0 blocker | 0 advisory | Current |
| Payment | 72% | 1 blocker | 1 advisory | Current |
| Catalog | 91% | 2 minor issues | Không có report | Partial |
| Reporting | Không có report | Analysis pending | 0 advisory | Pending |

Không nên hiển thị một điểm trung bình duy nhất cho cả repository. Cần nêu rõ:

- Payment có điều kiện rủi ro cần xử lý.
- Catalog thiếu dependency report.
- Reporting chưa có coverage report và static analysis chưa hoàn tất.
- Auth có dữ liệu đầy đủ ở các chiều được liệt kê.

Trạng thái tổng thể có thể là Fail do blocker ở Payment, đồng thời evidence completeness chưa đạt vì Catalog và Reporting thiếu dữ liệu. Hai thông tin này bổ sung nhau: một là kết quả chất lượng, một là mức đầy đủ của bằng chứng.

## 18. Ví dụ: phân biệt zero, missing và N/A

Ba module có tình trạng coverage khác nhau:

| Module | Tình huống | Giá trị hiển thị đúng |
|---|---|---|
| Module A | Report hợp lệ, 100 dòng executable, 0 dòng covered | 0% |
| Module B | Test task không chạy, không có execution data | Missing |
| Module C | Chỉ chứa file cấu hình, không có executable source trong phạm vi | N/A, kèm lý do |

Nếu cả ba đều được hiển thị là 0%, dashboard nói sai về Module B và Module C. Nếu cả ba đều là N/A, dashboard che giấu vấn đề test của Module A.

## 19. Governance cho định nghĩa scorecard

Mỗi scorecard cần có owner chịu trách nhiệm về định nghĩa và chất lượng dữ liệu.

Owner cần:

- Phê duyệt metrics và công thức.
- Định nghĩa trạng thái missing, stale, pending và N/A.
- Xác định module bắt buộc và nguồn dữ liệu.
- Version hóa trọng số, threshold và cách aggregation.
- Rà soát tác động của thay đổi scanner/profile.
- Kiểm tra tính đầy đủ và freshness.
- Giải thích các thay đổi lớn trong trend.
- Đảm bảo scorecard không thay thế quality gate hoặc review chuyên môn.

Khi thay đổi mô hình, ghi ngày hiệu lực, lý do, phiên bản cũ/mới và cách so sánh lịch sử. Nếu công thức mới không tương thích, bắt đầu một chuỗi trend mới hoặc đánh dấu điểm chuyển đổi.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Missing được đổi thành 0 | Người xem hiểu nhầm đã đo và không có coverage/finding | Dùng trạng thái missing riêng |
| Bỏ metric thiếu khỏi composite mà không ghi | Điểm tổng tăng giả tạo | Hiển thị Partial và completeness |
| Trung bình cộng tỷ lệ module | Module nhỏ và lớn có trọng số không rõ | Ghi rõ weighted/unweighted aggregation |
| Dùng gate pass làm score tổng | Có thể che dữ liệu thiếu hoặc rủi ro ngoài gate | Hiển thị gate và metrics riêng |
| Để coverage bù cho vulnerability | Rủi ro nghiêm trọng bị điểm tốt che khuất | Dùng hard condition cho rủi ro bắt buộc |
| So sánh trend khác scope | Kết luận cải thiện/suy giảm sai | Giữ cohort hoặc đánh dấu thay đổi |
| Dùng dữ liệu stale như current | Quyết định dựa trên trạng thái cũ | Hiển thị timestamp và freshness |
| Chỉ hiển thị màu xanh/đỏ | Không biết nguyên nhân và bằng chứng | Hiển thị value, threshold, scope và link |
| Xếp hạng team theo điểm | Khuyến khích gaming và né việc khó | Dùng scorecard trong bối cảnh, không làm thước đo cá nhân |
| Thay trọng số âm thầm | Mất khả năng so sánh lịch sử | Version hóa mô hình |
| Che module không có report | Dashboard trông tốt hơn thực tế | Hiển thị expected scope và module thiếu |

## 21. Checklist thiết kế bảng điểm trung thực

### Định nghĩa metric

- [ ] Mỗi metric có mô tả, đơn vị và công thức.
- [ ] Numerator/denominator được xác định.
- [ ] Scope, exclusions và source system được ghi rõ.
- [ ] Có quy tắc cho zero, missing, pending, stale và N/A.
- [ ] Có owner và freshness threshold.

### Tính đầy đủ và độ tin cậy

- [ ] Danh sách module bắt buộc được xác định.
- [ ] Report bắt buộc được kiểm tra tồn tại và hợp lệ.
- [ ] Kết quả thuộc đúng commit, build và analysis.
- [ ] Dữ liệu cũ được đánh dấu stale.
- [ ] Module thiếu dữ liệu vẫn xuất hiện trên dashboard.
- [ ] Completeness được hiển thị riêng với chất lượng mã.

### Score và aggregation

- [ ] Không cộng trực tiếp các metric khác đơn vị.
- [ ] Công thức chuẩn hóa và trọng số được công khai nếu có composite score.
- [ ] Missing không bị âm thầm đổi thành zero hoặc bị bỏ qua.
- [ ] Hard gate không bị điểm tốt ở chiều khác bù trừ.
- [ ] Cách tổng hợp theo module được giải thích.
- [ ] Thay đổi mô hình có version và mốc thời gian.

### Trình bày và governance

- [ ] Có giá trị, trạng thái, timestamp và link bằng chứng.
- [ ] Trend đánh dấu thay đổi scope/policy.
- [ ] Không dùng điểm để xếp hạng cá nhân một cách máy móc.
- [ ] Có owner rà soát định nghĩa và chất lượng dữ liệu.
- [ ] Người xem có thể drill down từ scorecard đến report gốc.

## 22. Nguyên tắc cần nhớ

Bảng điểm chất lượng chỉ hữu ích khi phản ánh trung thực cả kết quả lẫn chất lượng dữ liệu. Zero là kết quả đo; missing là thiếu bằng chứng; stale là dữ liệu cũ; N/A là không áp dụng theo quy tắc. Không được gộp các trạng thái này thành một con số duy nhất mà không giải thích.

Hãy hiển thị metric cùng mẫu số, phạm vi, timestamp và nguồn; tách quality gate khỏi composite score; thể hiện module thiếu dữ liệu; và công khai công thức nếu có điểm tổng hợp. Khi dữ liệu đầy đủ, mới và có thể truy nguyên, scorecard giúp nhóm phát hiện rủi ro và ưu tiên cải tiến. Khi dữ liệu thiếu, bảng điểm tốt phải làm rõ giới hạn đó thay vì che khuất nó.
