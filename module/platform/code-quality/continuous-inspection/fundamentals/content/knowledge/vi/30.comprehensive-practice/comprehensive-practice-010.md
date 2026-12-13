# So sánh hai lần phân tích và giải thích biến động chỉ số

Continuous inspection tạo ra nhiều chỉ số sau mỗi lần phân tích: coverage, duplication, complexity, số finding theo mức độ, trạng thái quality gate và thời gian chạy. Khi so sánh hai lần phân tích, nhóm có thể thấy một chỉ số tăng, giảm hoặc không đổi. Tuy nhiên, con số chỉ có ý nghĩa khi hai lần chạy được đặt trong đúng ngữ cảnh: chúng phân tích repository và revision nào, dùng cùng baseline hay không, có cùng analyzer/rule profile không, source scope có thay đổi không và report có đầy đủ không.

Nếu bỏ qua những điều kiện này, nhóm có thể kết luận sai rằng code đã tốt lên hoặc xấu đi. Coverage có thể tăng vì file khó test bị loại khỏi phạm vi; finding có thể giảm vì rule bị tắt; duplication có thể thay đổi do nâng analyzer; gate có thể chuyển từ pass sang fail vì threshold mới. Ngược lại, một thay đổi code thực sự có thể làm metric tổng thể gần như không đổi vì phần mã cũ chiếm tỷ trọng lớn.

Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, chương **Thực hành tổng hợp**. Bạn sẽ thực hiện một bài tập đầu-cuối: kiểm tra tính so sánh của hai analysis runs, tính chênh lệch và tỷ lệ chuẩn hóa, giải thích biến động coverage/duplication/complexity/findings, xác định nguyên nhân cần điều tra và viết kết luận dựa trên bằng chứng.

## 1. Mục tiêu thực hành

Sau bài học, bạn có thể:

- Xác định hai lần phân tích có đủ điều kiện để so sánh trực tiếp hay không.
- Đối chiếu repository, commit SHA, branch, baseline, analyzer, rule profile và source scope.
- Phân biệt thay đổi metric do source với thay đổi do cách đo hoặc môi trường.
- Tính chênh lệch tuyệt đối, chênh lệch tương đối, percentage points và mật độ finding.
- Diễn giải coverage, duplication, complexity, findings và quality gate trong cùng một bức tranh.
- Phát hiện report thiếu, stale, incomplete hoặc gắn sai commit.
- Xây dựng giả thuyết cho biến động bất thường và xác minh bằng report/source/test.
- Ưu tiên hành động dựa trên severity, impact và bằng chứng.
- Viết báo cáo so sánh có kết luận, giới hạn và next actions rõ ràng.

## 2. Câu hỏi cần trả lời khi so sánh hai analysis runs

Trước khi nhìn vào con số, hãy xác định mục đích của phép so sánh:

1. **Code có thay đổi không?** Hai lần phân tích dùng cùng commit hay hai commit khác nhau?
2. **Cách đo có giống nhau không?** Analyzer, language plugin, rule profile, threshold và exclusions có giữ nguyên?
3. **Phạm vi có giống nhau không?** Cùng repository, module, source set và định nghĩa new code?
4. **Dữ liệu có đầy đủ không?** Build, test, analyzer và report upload có hoàn tất?
5. **Metric nào thực sự thay đổi?** Giá trị tuyệt đối, tỷ lệ, density và phân bố theo severity ra sao?
6. **Nguyên nhân nào có thể giải thích thay đổi?** Source diff, test changes, profile changes, baseline hay môi trường?
7. **Quyết định nào cần đưa ra?** Pass/fail gate, remediation, điều tra thêm hay điều chỉnh cách đo?

Một so sánh tốt không chỉ trả lời “chỉ số tăng hay giảm”. Nó phải cho biết kết quả có đáng tin không, biến động có ý nghĩa gì và cần làm gì tiếp theo.

## 3. Xác định danh tính của từng lần phân tích

Mỗi lần phân tích nên được xem là một bản ghi có danh tính riêng. Không nên so sánh hai ảnh chụp dashboard chỉ dựa vào ngày chạy.

| Trường cần đối chiếu | Ý nghĩa |
|---|---|
| Repository/project | Đảm bảo hai report thuộc cùng codebase. |
| Commit SHA | Xác định chính xác source revision được phân tích. |
| Branch/PR và target branch | Xác định ngữ cảnh thay đổi và baseline. |
| Analysis/run ID | Truy xuất report gốc và log của lần chạy. |
| Analyzer engine/version | Phát hiện thay đổi cách phân tích. |
| Language plugin/rule engine | Kiểm tra parser, detector và semantics. |
| Quality profile/ruleset revision | Xác định rule nào được bật và tham số nào được dùng. |
| Build tool/JDK/compiler | Xác minh class files, language level và build model. |
| Source scope/exclusions | Xác định file nào được tính hoặc bị bỏ qua. |
| New-code baseline | Xác định tập mã được dùng để tính new-code metrics. |
| Gate policy/threshold | Giải thích pass/fail của quality gate. |
| Report completeness | Xác nhận scan và report có hoàn tất, không thiếu module. |
| Timestamp/environment | Hỗ trợ điều tra runner, cache, dependency và thời điểm. |

### Hai chế độ so sánh khác nhau

**So sánh cùng commit, khác môi trường/công cụ:** source không đổi nhưng analyzer, JDK, plugin hoặc profile có thể thay đổi. Mục tiêu là đo tool drift và compatibility.

**So sánh hai commit khác nhau, cùng cách đo:** source đã thay đổi trong khi analyzer, profile, scope và baseline policy được giữ ổn định. Mục tiêu là đánh giá biến động chất lượng qua quá trình phát triển.

Nếu cả source và toolchain cùng thay đổi, không thể quy toàn bộ chênh lệch cho code. Cần tách biến bằng cách chạy lại một commit cố định với cả cấu hình cũ và mới, hoặc ghi rõ giới hạn nếu không thể tái hiện.

## 4. Quyết định hai report có so sánh trực tiếp được không

Phân loại trước khi tính toán:

| Mức so sánh | Điều kiện | Cách diễn giải |
|---|---|---|
| **Comparable** | Cùng metric definition, scope, profile, baseline policy và report completeness; source revision có thể khác theo mục đích. | Có thể so sánh biến động và điều tra tác động của code. |
| **Comparable with caveats** | Có khác biệt nhỏ đã biết, có thể định lượng hoặc tách riêng. | So sánh được nhưng phải nêu rõ caveat và tác động. |
| **Not directly comparable** | Analyzer, rule, source scope, baseline hoặc metric definition thay đổi đáng kể. | Không nối hai giá trị thành một trend duy nhất; cần dual-run hoặc tạo mốc mới. |
| **Invalid/incomplete** | Sai repository/SHA, report thiếu, scan lỗi hoặc artifact stale. | Không dùng để kết luận chất lượng; sửa dữ liệu hoặc chạy lại. |

### Checklist tính so sánh

- Repository và module scope giống nhau.
- Commit SHA được ghi chính xác cho từng run.
- Cùng cách xác định new code/merge base.
- Analyzer và language plugin không thay đổi, hoặc có dual-run.
- Rule profile, severity mapping và parameters được giữ nguyên.
- Exclusions và generated-code handling giống nhau.
- Build/test/analyzer hoàn tất theo yêu cầu.
- Report gắn với đúng run và không dùng artifact cũ.
- Gate threshold và policy revision được ghi riêng.

Nếu một điều kiện không đạt, đừng che khác biệt bằng cách chỉ nhìn tổng số. Hãy đánh dấu so sánh có điều kiện hoặc không hợp lệ.

## 5. Chọn metric và hiểu cách tính

Các metric thường gặp không có cùng đơn vị và không nên so sánh theo cùng một cách.

| Metric | Dạng giá trị | Cách so sánh phù hợp | Lưu ý |
|---|---|---|---|
| Line/branch coverage | Phần trăm | Percentage points và scope/mẫu số. | Phân biệt overall với new-code coverage. |
| Duplication | Phần trăm hoặc số clone | Percentage points, clone groups và source scope. | Threshold/token rules có thể ảnh hưởng kết quả. |
| Complexity | Điểm hoặc số function vượt ngưỡng | Cùng định nghĩa, phân bố và module/hotspot. | Không trộn cyclomatic với cognitive complexity. |
| Bugs/vulnerabilities | Số finding theo severity/status | Count, density và finding identity. | Không xem mọi finding có mức rủi ro như nhau. |
| Code smells | Số finding hoặc effort estimate | Count, density, age và remediation status. | Cần phân biệt issue mới với issue cũ. |
| Technical debt | Thời gian ước tính hoặc ratio | Cùng model và rule set. | Ước tính phụ thuộc công cụ và policy. |
| Analysis duration | Thời gian | Seconds/minutes và p50/p95 qua nhiều runs. | Tách queue time khỏi execution time. |
| Quality gate | Pass/fail | Conditions, actual values và policy revision. | Gate có thể đổi do threshold hoặc baseline. |

### Percentage points và phần trăm tương đối

Khi một tỷ lệ đổi từ 84% xuống 76%, chênh lệch là:

\[
\Delta_{\text{pp}} = 76\% - 84\% = -8 \text{ percentage points}
\]

Mức thay đổi tương đối là:

\[
\frac{76 - 84}{84}\times 100 \approx -9.5\%
\]

Trong báo cáo coverage/duplication, nên ưu tiên ghi percentage points để tránh nhầm lẫn. Nếu cần ghi thay đổi tương đối, phải nói rõ.

### Count và density

Khi lượng code thay đổi, số finding tuyệt đối có thể tăng chỉ vì có nhiều code mới hơn. Một cách chuẩn hóa là:

\[
\text{Finding density} =
\frac{\text{Số finding}}{\text{KLOC được phân tích}}
\]

hoặc dùng số finding trên 1.000 dòng mã mới:

\[
\text{New-code finding density} =
\frac{\text{Finding mới}}{\text{New LOC}}\times 1000
\]

Chỉ dùng density khi tử số và mẫu số có cùng scope, cùng revision và cùng quy tắc đếm. Density bổ sung ngữ cảnh, không thay thế việc xem severity và từng finding cụ thể.

### Khi giá trị ban đầu bằng 0

Không thể tính phần trăm thay đổi tương đối bằng cách chia cho giá trị ban đầu bằng 0. Hãy báo count delta, ví dụ “tăng từ 0 lên 1 vulnerability high”, và diễn giải severity. Không ghi “tăng vô hạn phần trăm” như một kết luận hữu ích.

## 6. Bài tập tình huống: hai lần phân tích của dịch vụ Orders

Một nhóm phát triển dịch vụ Java Orders và muốn đánh giá thay đổi sau một PR lớn. Hai lần phân tích được tạo trên cùng repository:

- **Analysis A:** commit baseline của nhánh feature trước thay đổi.
- **Analysis B:** commit mới sau khi thêm chức năng tính giá và điều chỉnh luồng xử lý đơn hàng.

Thông tin môi trường:

| Thuộc tính | Analysis A | Analysis B |
|---|---|---|
| Repository | orders-service | orders-service |
| Commit | a1b2c3d | d4e5f6a |
| Branch | feature/new-pricing | feature/new-pricing |
| Analyzer | 6.2.1 | 6.2.1 |
| Java plugin | 4.5.0 | 4.5.0 |
| JDK/compiler toolchain | JDK 17 | JDK 17 |
| Quality profile | qp-java-17 | qp-java-17 |
| Gate policy | gate-v12 | gate-v12 |
| Source scope | src/main/java | src/main/java |
| Generated code exclusion | Giống nhau | Giống nhau |
| New-code baseline | c0ffee1 | c0ffee1 |
| Build/analyzer report | Complete | Complete |

Hai report có cùng cách đo và scope; source revision khác nhau. Vì vậy, đây là so sánh có thể dùng để đánh giá biến động qua thay đổi code, với điều kiện kiểm tra thêm rằng baseline và report metadata thực sự khớp.

### Dữ liệu thô

| Chỉ số | Analysis A | Analysis B |
|---|---:|---:|
| Tổng LOC được phân tích | 10.000 | 10.500 |
| New LOC | 500 | 700 |
| Overall coverage | 78% | 78% |
| New-code coverage | 84% | 76% |
| Overall duplication | 3,8% | 4,1% |
| New-code duplication | 2,0% | 4,5% |
| Bug mới | 4 | 6 |
| Vulnerability mới mức High | 0 | 1 |
| Code smell mới | 8 | 11 |
| Tổng finding đang mở | 38 | 42 |
| Function vượt ngưỡng complexity | 12 | 14 |
| Thời gian phân tích | 8 phút 20 giây | 9 phút 10 giây |
| Quality gate | PASS | FAIL |

Gate policy trong bài tập:

- New-code coverage phải đạt ít nhất 80%.
- New-code duplication không vượt 3%.
- Không có vulnerability High mới.
- Scanner phải hoàn tất và report phải gắn đúng commit.

Các con số là dữ liệu giả lập để thực hành. Khi làm với dự án thật, cần lấy dữ liệu từ raw reports và metadata của hai lần chạy.

## 7. Tính chênh lệch giữa hai lần phân tích

Quy ước:

- A là lần phân tích trước.
- B là lần phân tích sau.
- Delta tuyệt đối = B trừ A.
- Với phần trăm, delta được ghi theo percentage points.
- Delta tương đối chỉ tính khi A khác 0 và có ý nghĩa với metric đó.

| Chỉ số | A | B | Delta | Diễn giải ban đầu |
|---|---:|---:|---:|---|
| Tổng LOC | 10.000 | 10.500 | +500 | Scope có thêm 5% code. |
| New LOC | 500 | 700 | +200 | Khối lượng mã mới tăng 40%. |
| Overall coverage | 78% | 78% | 0 pp | Không đổi ở mức toàn codebase. |
| New-code coverage | 84% | 76% | -8 pp | Giảm rõ trên phần code mới. |
| Overall duplication | 3,8% | 4,1% | +0,3 pp | Duplication tổng thể tăng nhẹ. |
| New-code duplication | 2,0% | 4,5% | +2,5 pp | Mã mới vượt ngưỡng gate. |
| Bug mới | 4 | 6 | +2 | Count tăng 50%. |
| Vulnerability High mới | 0 | 1 | +1 | Có finding nghiêm trọng mới. |
| Code smell mới | 8 | 11 | +3 | Count tăng 37,5%. |
| Tổng finding mở | 38 | 42 | +4 | Cần xem issue lifecycle và scope. |
| Function complexity cao | 12 | 14 | +2 | Count tăng; cần thêm mẫu số để tính tỷ lệ. |
| Thời gian phân tích | 500 giây | 550 giây | +50 giây | Tăng 10%. |

Không phải mọi delta dương đều xấu và mọi delta âm đều tốt. LOC tăng có thể phản ánh tính năng mới; finding count tăng cần được chuẩn hóa theo lượng code và phân loại theo severity. Coverage giảm và vulnerability High mới là tín hiệu cần ưu tiên điều tra.

## 8. Chuẩn hóa finding theo lượng code mới

New LOC tăng từ 500 lên 700, tức tăng 40%. Vì vậy, chỉ nhìn bug count từ 4 lên 6 có thể phóng đại mức suy giảm.

### Bug density

Analysis A:

\[
\frac{4}{500}\times1000 = 8
\]

Analysis B:

\[
\frac{6}{700}\times1000 \approx 8.57
\]

Bug density tăng từ 8 lên khoảng 8,57 bug trên 1.000 LOC mới, tương đương tăng khoảng 7,1%. Count tăng 50%, nhưng density tăng khoảng 7,1%. Cả hai số đều cần được báo cáo để người đọc thấy tác động của quy mô.

### Code smell density

Analysis A:

\[
\frac{8}{500}\times1000 = 16
\]

Analysis B:

\[
\frac{11}{700}\times1000 \approx 15.71
\]

Code smell count tăng từ 8 lên 11, nhưng density giảm nhẹ từ 16 xuống khoảng 15,71 trên 1.000 LOC mới. Không thể chỉ dựa vào count để kết luận code smell rate đã xấu đi. Cần xem từng rule, severity, effort và finding nào thực sự thuộc mã mới.

### Overall issue density

Analysis A:

\[
\frac{38}{10000}\times1000 = 3.8
\]

Analysis B:

\[
\frac{42}{10500}\times1000 = 4.0
\]

Density finding đang mở tăng từ 3,8 lên 4,0 trên 1.000 LOC. Đây là tín hiệu cần xem xét, nhưng tổng issue mở có thể chứa finding cũ, finding mới và thay đổi trạng thái. Hãy kiểm tra issue identity và lịch sử trước khi quy nguyên nhân cho PR.

## 9. Diễn giải coverage đúng phạm vi

Trong dữ liệu tình huống:

- Overall coverage giữ nguyên ở 78%.
- New-code coverage giảm từ 84% xuống 76%, tức giảm 8 percentage points.
- Gate yêu cầu new-code coverage ít nhất 80%, vì vậy Analysis B không đạt điều kiện này.

Điều này cho thấy metric tổng thể có thể che sự suy giảm ở phần code mới. Phần mã cũ chiếm đa số nên tỷ lệ overall ít thay đổi dù test coverage của thay đổi mới giảm đáng kể.

### Cần kiểm tra gì tiếp theo?

- Test mới có được thêm cùng với chức năng mới không?
- Các nhánh tính giá, rounding, boundary và error paths có được kiểm tra?
- Test có assertion về kết quả nghiệp vụ hay chỉ gọi method?
- Test task có hoàn tất và report có đầy đủ không?
- New-code baseline có đúng là c0ffee1 không?
- Source/test exclusions có giống nhau giữa hai run không?
- Có file production nào bị chuyển sang generated/test scope không?

Coverage là tín hiệu về mức thực thi code, không chứng minh test đủ tốt. Để kết luận chất lượng test, cần xem test cases, assertions, branch behavior và regression evidence.

## 10. Diễn giải duplication và complexity

### Duplication

New-code duplication tăng từ 2,0% lên 4,5%, vượt ngưỡng 3%. Điều tra:

- Clone groups mới nằm ở file/module nào?
- Các đoạn trùng có cùng ý nghĩa nghiệp vụ hay chỉ giống cú pháp?
- Có logic validation/tính giá được copy-paste không?
- Có thể tạo abstraction dùng chung mà không tăng coupling không?
- Generated code hoặc exclusions có thay đổi không?

Không nên refactor chỉ để làm giảm tỷ lệ. Một abstraction sai có thể làm module phụ thuộc chặt hơn hoặc che khác biệt nghiệp vụ. Hãy dùng clone report, review và tests để quyết định.

### Complexity

Số function vượt ngưỡng tăng từ 12 lên 14. Chưa có tổng số function hoặc phân bố theo module nên không thể tính tỷ lệ. Cần lấy:

- Tổng số function được đo.
- Complexity value của từng function trước/sau.
- Module và file có thay đổi.
- Function mới hay function cũ vừa vượt ngưỡng.
- Loại complexity được sử dụng.

Nếu complexity tăng ở logic tính giá, hãy xem nhánh điều kiện, nested flow và cách xử lý rounding. Chia method nhỏ không tự động giảm complexity tổng thể; cần đánh giá readability, cohesion, coupling và khả năng test.

## 11. Diễn giải findings theo severity và trạng thái

Analysis B có:

- 6 bug mới, tăng 2 so với A.
- 1 vulnerability High mới, trong khi A không có.
- 11 code smells mới, tăng 3.
- Tổng finding mở tăng từ 38 lên 42.

Không nên gom tất cả thành “4 issue xấu hơn” hoặc dùng density để hạ thấp mức độ của vulnerability High. Finding cần được phân loại:

| Nhóm | Cách xử lý |
|---|---|
| Vulnerability High mới | Triage ưu tiên cao; xác minh exploitability, data flow, affected component và remediation. |
| Bug mới | Đọc rule, location, caller và test; phân biệt true positive với false positive. |
| Code smell mới | Đánh giá maintainability, hotspot và effort; có thể ưu tiên theo impact. |
| Finding cũ còn mở | Theo dõi backlog riêng; không gán cho PR mới nếu không có bằng chứng. |
| Finding biến mất | Kiểm tra remediation, suppression, scope và rule status trước khi đóng. |

Đối chiếu finding identity giữa hai report để biết issue nào mới, issue nào còn tồn tại và issue nào đã được giải quyết. Không dùng chênh lệch tổng count để suy ra từng finding.

## 12. Giải thích biến động quality gate

Analysis A đạt gate; Analysis B không đạt. Theo policy giả định:

| Điều kiện | Ngưỡng | A | B | Kết quả B |
|---|---:|---:|---:|---|
| New-code coverage | >= 80% | 84% | 76% | FAIL |
| New-code duplication | <= 3% | 2,0% | 4,5% | FAIL |
| New High vulnerabilities | = 0 | 0 | 1 | FAIL |
| Scanner/report completeness | Complete | Complete | Complete | PASS |

Gate B fail vì ba điều kiện chất lượng không đạt. Scanner đã hoàn tất nên đây không phải lỗi vận hành hay report thiếu.

### Không nhầm gate fail với analyzer error

- **Gate fail:** report đầy đủ, metric/finding được đánh giá và ít nhất một điều kiện policy không đạt.
- **Analyzer error:** công cụ không thể hoàn tất hoặc report không đáng tin.
- **Incomplete/unknown:** thiếu dữ liệu, thiếu module hoặc report không khớp revision.
- **Pass:** tất cả điều kiện bắt buộc được đánh giá và đạt.

Nếu scanner lỗi, không được diễn giải zero findings. Nếu gate fail vì finding thật, không được bỏ qua chỉ để PR xanh.

## 13. Kiểm tra tính toàn vẹn trước khi giải thích biến động

Trước khi quy thay đổi cho source, hãy xác minh report:

1. Commit SHA của A và B đúng với hai revision cần so sánh.
2. Hai report thuộc cùng repository và branch context.
3. Analyzer/language plugin version giống nhau.
4. Quality profile và rule parameters không thay đổi.
5. New-code baseline giống nhau và có ý nghĩa.
6. Source scope, exclusions và generated-code handling không đổi.
7. Build và test hoàn tất; không có module bị skip ngoài dự kiến.
8. Scanner không báo parser error, missing class hoặc partial analysis.
9. Report không lấy từ cache hoặc artifact cũ.
10. Gate policy và threshold được lưu riêng.

Nếu phát hiện khác biệt, phân loại ảnh hưởng:

- **Không ảnh hưởng metric đang xem:** ghi nhận nhưng vẫn có thể so sánh metric khác.
- **Ảnh hưởng một phần:** so sánh có caveat, tách metric bị ảnh hưởng.
- **Ảnh hưởng trực tiếp:** chạy lại hoặc tạo mốc so sánh mới.

Ví dụ, nếu scanner version đổi nhưng coverage report vẫn được tạo bởi cùng JaCoCo version và cùng test data, có thể coverage vẫn so sánh được trong khi issue count không so sánh trực tiếp. Không cần loại bỏ toàn bộ dữ liệu nếu chỉ một metric bị ảnh hưởng; cần tách đúng phạm vi.

## 14. Phân biệt source change với tool/configuration drift

Khi một metric thay đổi bất thường, kiểm tra các nhóm nguyên nhân:

| Nhóm nguyên nhân | Dấu hiệu | Bằng chứng |
|---|---|---|
| Source change | Diff có logic mới, test hoặc module mới. | Commit diff, changed LOC, file/module list. |
| Analyzer upgrade | Finding xuất hiện/mất đi trên cùng source. | Tool versions, release notes, dual-run. |
| Rule/profile change | Một nhóm rule thay đổi số lượng hoặc severity. | Profile revision, enabled rules, parameters. |
| Baseline change | New-code metrics đổi dù diff tương tự. | Baseline SHA, merge base và new-code definition. |
| Scope/exclusion change | LOC hoặc file count thay đổi bất thường. | Source inventory, exclusion list, generated-code rules. |
| Build/test change | Coverage hoặc class analysis thay đổi. | Test results, compiler/JDK, execution data. |
| Environment drift | Runtime hoặc report completeness biến động. | Runner image, cache, memory, timeout và logs. |
| Issue lifecycle change | Finding count giảm/tăng mà source không tương ứng. | Issue status history, suppression và deduplication. |

### Cách cô lập ảnh hưởng của tool

Nếu nghi ngờ analyzer upgrade:

1. Chọn một commit cố định.
2. Chạy analyzer cũ và mới trên cùng source scope.
3. Giữ profile tương đương hoặc ghi rõ khác biệt.
4. So sánh finding IDs, rule mapping, severity và report completeness.
5. Triage finding mới/mất đi.
6. Chỉ sau đó mới diễn giải chênh lệch giữa hai commit như thay đổi source.

Đây là dual-run trên cùng commit. Nó giúp tách tool drift khỏi code change.

## 15. Khi nào không nên so sánh trực tiếp?

| Thay đổi giữa hai lần chạy | Vấn đề | Cách xử lý |
|---|---|---|
| Analyzer version thay đổi | Detector/parser có thể khác. | Dual-run cùng commit hoặc đánh dấu metric không tương đương. |
| Rule profile thay đổi | Finding set và severity thay đổi. | Lưu profile revision, mapping rule và tạo baseline mới khi cần. |
| Source scope/exclusions thay đổi | Mẫu số và tập file khác. | So sánh trên scope giao nhau hoặc báo riêng hai scope. |
| Baseline thay đổi | New-code set khác. | Xác định lại baseline và không nối trend cũ một cách máy móc. |
| JDK/compiler thay đổi | Bytecode, API model và coverage mapping có thể khác. | Kiểm tra compatibility và chạy lại trên toolchain được chốt. |
| Report không đầy đủ | Thiếu findings hoặc metrics. | Không dùng làm kết luận; chạy lại hoặc đánh dấu incomplete. |
| Commit/repository không khớp | So sánh sai đối tượng. | Loại report và lấy đúng artifact. |

Có thể so sánh một phần nếu biết chính xác metric nào không bị ảnh hưởng. Nhưng phải ghi rõ điều kiện và không tạo một kết luận tổng quát vượt quá bằng chứng.

## 16. Từ biến động đến giả thuyết nguyên nhân

Mỗi biến động nên dẫn đến một giả thuyết có thể kiểm tra.

Ví dụ:

| Quan sát | Giả thuyết | Cách kiểm tra |
|---|---|---|
| New-code coverage giảm 8 pp | PR thêm logic nhưng thiếu test cho nhánh mới. | Xem diff, test cases, branch report và assertions. |
| New-code duplication tăng 2,5 pp | Logic tính giá được copy giữa service và handler. | Xem clone groups và dependency graph. |
| Bug density tăng nhẹ | Một số pattern lỗi mới được thêm. | Review 6 findings và xác minh true positives. |
| Có vulnerability High mới | Luồng dữ liệu mới tạo đường vào sink nguy hiểm. | Xem source/sink, data flow, dependency và exploitability. |
| Complexity count tăng 2 | Method tính giá có thêm nhiều nhánh. | Xem complexity report và control-flow diff. |
| Scan duration tăng 10% | Source tăng hoặc analyzer xử lý thêm data-flow. | Tách queue/execution, module time và runner resources. |

Không kết luận nguyên nhân chỉ từ metric. Giả thuyết cần được kiểm tra bằng raw report, source diff, tests hoặc dữ liệu môi trường.

## 17. Ưu tiên hành động sau so sánh

Không phải mọi biến động đều cần cùng mức ưu tiên. Dùng impact, severity, confidence và effort để sắp xếp.

Một thứ tự tham khảo cho tình huống:

1. **Vulnerability High mới:** triage ngay theo quy trình security; xác định affected path và remediation.
2. **Coverage mã mới dưới gate:** bổ sung test cho nhánh nghiệp vụ và error paths quan trọng.
3. **Duplication mã mới vượt ngưỡng:** review clone groups và refactor nếu các đoạn có cùng trách nhiệm.
4. **Bug findings mới:** xác minh từng finding và thêm regression tests cho true positives.
5. **Complexity tăng:** ưu tiên hotspot thay đổi thường xuyên hoặc có impact lớn.
6. **Analysis duration tăng:** điều tra nếu vượt SLO hoặc ảnh hưởng developer feedback.

Đây là thứ tự ưu tiên cho dữ liệu giả lập. Trong dự án thật, security policy, exploitability, business criticality và khả năng giảm thiểu có thể thay đổi thứ tự.

## 18. Kế hoạch xác minh sau remediation

Sau khi sửa, không chỉ xem dashboard có xanh hay không. Hãy:

- Tạo commit mới và ghi SHA.
- Chạy build/test đầy đủ theo policy.
- Chạy analyzer trên đúng source scope.
- Xác minh report không thiếu module hoặc bị stale.
- Kiểm tra finding identity đã xử lý.
- Xác nhận coverage/duplication/complexity dùng cùng định nghĩa.
- Kiểm tra gate conditions và actual values.
- Lưu report trước/sau cùng metadata.
- Ghi các finding còn lại, suppression hoặc accepted risk.

Nếu remediation làm thay đổi source scope hoặc baseline, ghi rõ thay đổi đó. Không so sánh số liệu mới với cũ như thể cách đo hoàn toàn giống nhau.

## 19. Quy trình thực hành từng bước

Thực hiện bài tập theo thứ tự sau:

### Bước 1 — Xác minh metadata

- Điền repository, commit SHA, branch, run ID và timestamp của A/B.
- So sánh analyzer, plugin, JDK, profile, gate policy, baseline và exclusions.
- Đánh dấu mức comparability.

**Đầu ra:** bảng metadata có trạng thái comparable/not comparable và caveat.

### Bước 2 — Chuẩn hóa dữ liệu

- Xác nhận LOC và New LOC.
- Xác định coverage là overall hay new-code.
- Xác định duplication là overall hay new-code.
- Phân loại findings theo bug, vulnerability, code smell và severity.
- Xác định complexity metric và threshold.
- Xác nhận report completeness.

**Đầu ra:** bảng metric đã chuẩn hóa và định nghĩa rõ.

### Bước 3 — Tính biến động

- Tính delta tuyệt đối cho từng metric.
- Với tỷ lệ, tính percentage points.
- Với finding count, tính density theo KLOC/New LOC nếu phù hợp.
- Không tính relative percentage khi giá trị gốc bằng 0.
- Ghi riêng pass/fail và condition gây gate failure.

**Đầu ra:** bảng so sánh A/B có delta và diễn giải ban đầu.

### Bước 4 — Xác minh nguyên nhân

- Đọc source diff và danh sách file thay đổi.
- Mở raw reports cho finding mới/mất đi.
- Kiểm tra test results, coverage details và clone groups.
- Kiểm tra tool/profile/baseline/scope changes.
- Phân biệt source regression với measurement drift.

**Đầu ra:** danh sách giả thuyết, bằng chứng xác nhận và điều chưa rõ.

### Bước 5 — Ưu tiên remediation

- Xếp theo severity, impact, confidence và effort.
- Gán owner và thời hạn.
- Xác định test/evidence cần có để đóng finding.
- Ghi accepted risk nếu chưa xử lý được, kèm approver và review date.

**Đầu ra:** action plan có owner và acceptance criteria.

### Bước 6 — Báo cáo

- Nêu kết quả quan sát.
- Giải thích biến động có bằng chứng.
- Công bố giới hạn dữ liệu.
- Nêu gate decision và next actions.

**Đầu ra:** báo cáo so sánh có thể review và tái lập.

## 20. Mẫu bảng so sánh dùng trong dự án

Có thể dùng bảng sau làm cấu trúc chuẩn:

| Metric | Definition/scope | Run A | Run B | Delta | Normalized delta | Evidence | Interpretation/action |
|---|---|---:|---:|---:|---:|---|---|
| New-code coverage | Branch coverage, new code |  |  |  |  | Coverage XML |  |
| Overall coverage | Line coverage, main source |  |  |  |  | Coverage report |  |
| New-code duplication | Same threshold/profile |  |  |  |  | Clone report |  |
| New bugs | Confirmed findings |  |  |  | Per 1k New LOC | Analyzer report |  |
| New vulnerabilities | Severity grouped |  |  |  | Không chuẩn hóa severity | Security report |  |
| Code smells | Rule set fixed |  |  |  | Per KLOC | Analyzer report |  |
| High-complexity functions | Same metric/threshold |  |  |  | Per total functions nếu có | Complexity report |  |
| Analysis duration | Execution time only |  |  |  | Relative % | CI logs |  |
| Quality gate | Same policy revision |  |  |  | N/A | Gate response |  |

Không điền số nếu report thiếu. Dùng trạng thái **missing**, **partial**, **not applicable** hoặc **not comparable** thay vì điền 0.

## 21. Mẫu báo cáo kết quả

~~~markdown
# So sánh hai lần phân tích — <repository/module>

## 1. Danh tính analysis
- Run A / commit SHA:
- Run B / commit SHA:
- Branch/PR:
- Analyzer/plugin versions:
- Quality profile/gate revision:
- Baseline/source scope:
- Report completeness:

## 2. Tính so sánh
- Kết luận: comparable / caveats / not comparable
- Khác biệt về toolchain, profile, baseline hoặc exclusions:
- Cách xử lý khác biệt:

## 3. Biến động chỉ số
- Coverage overall và new code:
- Duplication overall và new code:
- Complexity:
- Findings theo severity/type:
- Density/mẫu số:
- Analysis duration:
- Quality gate:

## 4. Giải thích
- Quan sát chính:
- Giả thuyết nguyên nhân:
- Bằng chứng xác nhận:
- Yếu tố chưa xác minh:

## 5. Hành động
- Finding/action:
- Priority:
- Owner:
- Due date:
- Acceptance criteria:

## 6. Giới hạn
- Report thiếu/partial:
- Metric không tương đương:
- Baseline/scope changes:
- Kết luận chưa thể đưa ra:
~~~

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| So sánh dashboard mà không kiểm tra commit SHA. | Có thể so sánh sai revision hoặc repository. | Xác minh run identity và SHA trước. |
| So sánh hai analyzer version khác nhau như cùng cách đo. | Tool drift bị nhầm là source change. | Dual-run trên cùng commit hoặc đánh dấu non-comparable. |
| Dùng overall coverage để kết luận mã mới. | Sự suy giảm ở new code bị che bởi legacy code. | Báo riêng overall và new-code coverage. |
| Chỉ so sánh finding count tuyệt đối. | Không tính đến lượng code thay đổi. | Thêm density và phân loại severity. |
| Chuẩn hóa vulnerability bằng LOC rồi xem nhẹ severity. | Rủi ro nghiêm trọng có thể bị che. | Luôn giữ severity/impact làm điều kiện độc lập. |
| Coi count complexity tăng là đủ kết luận. | Thiếu mẫu số và không biết complexity tập trung ở đâu. | Xem function distribution, metric definition và hotspot. |
| Coi gate fail là scanner error. | Điều tra sai hướng. | Phân biệt policy failure với analyzer/infra error. |
| Dùng report partial như dữ liệu đầy đủ. | Metric và gate không đáng tin. | Đánh dấu incomplete và chạy lại khi cần. |
| Đóng finding chỉ vì nó biến mất. | Suppression hoặc scope change có thể bị nhầm là remediation. | Kiểm tra identity, source diff và report completeness. |
| Kết luận nguyên nhân từ hai snapshot. | Tương quan bị diễn giải thành nhân quả. | Viết giả thuyết và xác minh bằng nhiều bằng chứng. |

## 23. Checklist trước khi công bố so sánh

### Metadata và tính so sánh

- [ ] Hai report thuộc đúng repository và commit SHA.
- [ ] Branch, PR, target và baseline được ghi.
- [ ] Analyzer, plugin, JDK và build tool versions được đối chiếu.
- [ ] Quality profile, rule parameters và gate policy được xác minh.
- [ ] Source scope, exclusions và generated-code handling nhất quán.
- [ ] Report completeness và module coverage được xác nhận.

### Metric và phép tính

- [ ] Overall và new-code metrics được tách riêng.
- [ ] Percentage points được dùng cho chênh lệch tỷ lệ.
- [ ] Count được chuẩn hóa theo LOC/PR khi phù hợp.
- [ ] Không chia cho zero hoặc báo relative percentage gây hiểu nhầm.
- [ ] Complexity dùng cùng metric và threshold.
- [ ] Findings được phân loại theo severity, rule và trạng thái.
- [ ] Gate result đi kèm actual values và policy revision.

### Diễn giải và hành động

- [ ] Biến động được đối chiếu với source diff và raw reports.
- [ ] Tool/configuration drift được kiểm tra.
- [ ] Giả thuyết nguyên nhân có bằng chứng hỗ trợ.
- [ ] Security finding nghiêm trọng được triage độc lập với density.
- [ ] Report thiếu, stale và partial được công bố.
- [ ] Mỗi action có owner, priority và acceptance criteria.
- [ ] Kết luận nêu rõ giới hạn và điều chưa thể chứng minh.

So sánh hai lần phân tích chỉ có giá trị khi nhóm xác minh được hai report đang đo cùng đối tượng theo cách đủ tương đương. Hãy bắt đầu từ commit, toolchain, profile, baseline và source scope; sau đó mới tính delta, percentage points và density. Khi diễn giải coverage, duplication, complexity, findings và gate cùng với raw evidence, nhóm có thể phân biệt thay đổi thực trong code với thay đổi do cách đo, ưu tiên đúng rủi ro và đưa ra hành động cải tiến có thể kiểm chứng.
