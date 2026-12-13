# Xử lý nhãn hoặc thang phân loại khác nhau giữa công cụ

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Khi một dự án dùng nhiều công cụ, cùng một vấn đề có thể được gọi tên hoặc xếp mức độ khác nhau. Linter có thể báo warning, công cụ phân tích tĩnh gọi đó là code smell, công cụ bảo mật gắn CWE và mức High, trong khi nền tảng quản lý chất lượng lại dùng nhãn Major hoặc Critical.

Nếu nhóm so sánh trực tiếp các nhãn này, kết quả có thể sai lệch. Một cảnh báo High của công cụ này không nhất thiết tương đương High của công cụ khác; tên Bug, Error, Vulnerability hoặc Critical cũng có thể mang định nghĩa riêng. Cần có cách đọc nhãn theo ngữ cảnh, giữ nguyên dữ liệu gốc và ánh xạ về một mô hình chung đủ rõ để ưu tiên, báo cáo và áp dụng quality gate.

Bài học này hướng dẫn cách xử lý khác biệt về loại phát hiện, mức độ nghiêm trọng, độ tin cậy và trạng thái; cách xây dựng quy tắc ánh xạ; cách xử lý phát hiện trùng lặp; và cách duy trì phân loại nhất quán qua commit, PR và CI.

## 1. Vì sao các công cụ dùng nhãn khác nhau?

Mỗi công cụ được xây dựng cho một mục tiêu và một phương pháp phân tích cụ thể:

- **Linter và formatter** tập trung vào quy ước, cấu trúc, lỗi cú pháp hoặc cách viết có vấn đề. Kết quả thường là error, warning, suggestion hoặc note.
- **Static analyzer** phân tích mã mà không cần chạy toàn bộ ứng dụng để tìm lỗi tiềm ẩn, luồng dữ liệu nguy hiểm, vấn đề bảo trì hoặc cách dùng API không phù hợp.
- **Công cụ SAST** tìm dấu hiệu điểm yếu bảo mật trong mã nguồn, thường liên kết phát hiện với CWE, quy tắc bảo mật hoặc nhóm rủi ro.
- **Công cụ SCA** kiểm tra thư viện và thành phần phụ thuộc, có thể phân loại theo CVE, mức độ ảnh hưởng, phiên bản bị lỗi và tình trạng bản vá.
- **Công cụ phát hiện secret** tìm thông tin xác thực hoặc khóa có thể bị lộ trong repository.
- **Công cụ phân tích chất lượng** tổng hợp issue, metric và trạng thái gate theo mô hình riêng của nền tảng.

Khác biệt không chỉ nằm ở từ ngữ. Các công cụ có thể khác nhau về:

1. **Định nghĩa loại vấn đề:** một công cụ gọi là Bug, công cụ khác gọi là Reliability issue hoặc Error.
2. **Thang severity:** có nơi dùng Blocker/Critical/Major/Minor/Info, nơi khác dùng Critical/High/Medium/Low/Informational.
3. **Cách tính severity:** có công cụ dựa vào tác động tiềm tàng, có công cụ kết hợp khả năng khai thác, điểm CVSS hoặc mức ảnh hưởng tới khả năng bảo trì.
4. **Độ tin cậy:** một số kết quả là phát hiện chắc chắn, một số chỉ là dấu hiệu cần người xem xét.
5. **Vòng đời:** tên trạng thái như Open, Confirmed, Accepted, Resolved hoặc Suppressed có thể không cùng ý nghĩa.
6. **Phạm vi:** kết quả có thể áp dụng cho dòng mã, tệp, thành phần phụ thuộc, container image, cấu hình hạ tầng hoặc toàn dự án.

Vì vậy, không nên chỉ đổi tên nhãn cho giống nhau. Trước tiên cần hiểu định nghĩa và ngữ cảnh của nguồn phát hiện.

## 2. Tách các chiều phân loại trước khi ánh xạ

Một lỗi phổ biến là gộp loại vấn đề, mức độ nghiêm trọng và trạng thái vào một trường. Ví dụ, coi Critical là loại issue hoặc coi Accepted là severity. Các khái niệm này trả lời những câu hỏi khác nhau.

| Chiều thông tin | Câu hỏi | Ví dụ |
|---|---|---|
| Category / Type | Vấn đề thuộc nhóm nào? | Bug, Vulnerability, Code smell, Secret exposure |
| Severity | Nếu vấn đề xảy ra, tác động nghiêm trọng đến mức nào theo thang của công cụ? | Critical, High, Major, Minor |
| Priority | Nhóm nên xử lý việc này trước đến đâu? | P0, P1, P2, P3 |
| Confidence | Công cụ hoặc người đánh giá chắc chắn đến mức nào? | High, Medium, Low |
| Status / Disposition | Phát hiện đang ở trạng thái xử lý nào? | Open, Confirmed, False positive, Accepted risk, Resolved |
| Scope | Phát hiện áp dụng cho phạm vi nào? | New Code, toàn dự án, PR diff, dependency |
| Origin | Phát hiện đến từ đâu? | Rule ID, scanner, phiên bản công cụ, pipeline |
| Evidence | Vì sao có kết luận này? | Vị trí mã, luồng dữ liệu, CVE, log, mô tả rule |

Ví dụ, một phát hiện có thể đồng thời có các thuộc tính:

- Category: Vulnerability.
- Source severity: High.
- Confidence: Medium.
- Priority nội bộ: P1.
- Status: Confirmed.
- Scope: New Code trong PR.

Các trường này không mâu thuẫn. Chúng mô tả các khía cạnh riêng của cùng một phát hiện.

### 2.1. Category không phải Severity

Category cho biết bản chất vấn đề; Severity thể hiện mức độ tác động theo định nghĩa của công cụ.

Ví dụ:

- Một Bug có thể có mức độ Blocker hoặc Minor.
- Một Vulnerability có thể có mức Critical hoặc Low.
- Một Code smell có thể được xếp Major vì làm tăng đáng kể chi phí bảo trì.
- Một Security hotspot có thể cần review dù chưa được xác nhận là lỗ hổng.

Không nên suy luận rằng mọi Vulnerability đều Critical hoặc mọi Code smell đều ít quan trọng. Cần đọc cả category, severity và bối cảnh.

### 2.2. Severity không phải Priority

Severity thường mô tả tác động của vấn đề theo thang đánh giá của công cụ hoặc chính sách bảo mật. Priority là quyết định sắp xếp công việc của nhóm.

Một issue severity High có thể được xử lý sau một issue severity Medium nếu issue thứ hai đang ảnh hưởng trực tiếp đến luồng thanh toán, có khả năng xảy ra cao và cần sửa trước khi phát hành. Ngược lại, một lỗ hổng High trong thành phần ít được triển khai có thể cần đánh giá thêm về khả năng khai thác và phạm vi phơi lộ.

Priority cần xem severity cùng:

- Khả năng xảy ra hoặc khai thác.
- Phạm vi người dùng và dữ liệu bị ảnh hưởng.
- Mức độ phơi lộ của thành phần.
- Thời điểm phát hiện và việc vấn đề có nằm trong mã mới không.
- Khả năng khắc phục và biện pháp giảm thiểu hiện có.

### 2.3. Confidence không phải Severity

Confidence phản ánh độ chắc chắn rằng phát hiện là đúng hoặc điều kiện được mô tả thực sự tồn tại. Severity phản ánh tác động nếu vấn đề là thật.

Một phát hiện có thể có tác động tiềm tàng rất cao nhưng confidence thấp vì công cụ chỉ nhận diện được một mẫu mã đáng ngờ. Khi đó, hành động phù hợp có thể là điều tra nhanh để xác nhận, thay vì tự động gán thành một lỗ hổng đã được chứng minh.

Không nên hạ severity chỉ vì confidence thấp. Hãy giữ riêng hai trường và xác định quy trình review tương ứng.

## 3. Xây dựng taxonomy chung cho nhóm

Taxonomy chung là tập hợp khái niệm và nhãn nội bộ dùng để thống nhất cách báo cáo các kết quả từ nhiều nguồn. Taxonomy cần đủ đơn giản để mọi nhóm sử dụng, nhưng vẫn giữ được thông tin đặc thù của công cụ gốc.

Một mô hình cơ bản có thể gồm các nhóm:

| Category nội bộ | Ý nghĩa | Nguồn phát hiện thường gặp |
|---|---|---|
| Bug / Reliability | Có thể làm chương trình hoạt động sai hoặc mất ổn định | Linter, static analyzer, test, quality platform |
| Vulnerability | Điểm yếu bảo mật có thể bị khai thác | SAST, SCA, secret scanner, container scanner |
| Security review | Mẫu mã hoặc cấu hình cần người đánh giá về bảo mật | Security hotspot, policy scanner |
| Maintainability | Cấu trúc làm tăng chi phí đọc, thay đổi hoặc bảo trì | Code quality analyzer, linter |
| Duplication | Đoạn mã trùng lặp theo tiêu chí công cụ | Duplication analyzer |
| Complexity | Độ phức tạp hoặc khó hiểu vượt ngưỡng | Complexity analyzer |
| Style / Convention | Vi phạm quy ước mã hoặc định dạng | Linter, formatter |
| Dependency / License | Rủi ro thư viện, phiên bản hoặc điều khoản sử dụng | SCA, license scanner |
| Secret exposure | Khả năng lộ token, khóa hoặc thông tin xác thực | Secret scanner |
| Configuration / IaC | Cấu hình ứng dụng hoặc hạ tầng không phù hợp | IaC scanner, policy checker |

Taxonomy này là ví dụ. Nhóm có thể gộp hoặc tách category tùy hệ thống, nhưng cần định nghĩa rõ tiêu chí đưa một phát hiện vào từng nhóm.

### 3.1. Giữ category nguồn và category chuẩn

Không nên ghi đè nhãn gốc sau khi ánh xạ. Hãy lưu song song:

- Source category: tên loại do công cụ phát ra.
- Canonical category: loại đã ánh xạ theo taxonomy nội bộ.
- Mapping rule: phiên bản quy tắc đã dùng để chuyển đổi.

Ví dụ:

| Tool | Source category | Canonical category |
|---|---|---|
| Linter A | no-unused-variable | Maintainability |
| Analyzer B | BUG | Bug / Reliability |
| SAST C | CWE-89 | Vulnerability |
| Quality platform D | CODE_SMELL | Maintainability |
| Secret scanner E | credential-in-source | Secret exposure |

Cùng một category nguồn có thể cần phân loại sâu hơn dựa trên rule ID. Chẳng hạn, nhóm Security chung có thể chứa cả vulnerability đã xác nhận và hotspot cần review. Nếu chỉ ánh xạ theo tên category, hai loại kết quả này có thể bị gộp sai.

### 3.2. Phân loại theo mã tham chiếu

Nếu nguồn phát hiện cung cấp định danh chuẩn hoặc gần chuẩn, hãy giữ nó để hỗ trợ đối chiếu:

- CWE mô tả loại điểm yếu phần mềm.
- CVE định danh một lỗ hổng đã được công bố trong sản phẩm hoặc thành phần cụ thể.
- CVSS cung cấp điểm và vector đánh giá mức độ nghiêm trọng của một lỗ hổng theo phiên bản tiêu chuẩn tương ứng.
- OWASP Top 10 hoặc các nhóm OWASP khác giúp tổ chức và truyền đạt các nhóm rủi ro ứng dụng.
- Rule ID của công cụ xác định chính xác quy tắc đã tạo ra cảnh báo.

Các mã tham chiếu này phục vụ những mục đích khác nhau. CWE không phải severity; CVE không tự động cho biết mức ưu tiên nội bộ; OWASP category không thay thế định danh rule. Hãy lưu chúng ở trường riêng và ghi rõ phiên bản hoặc nguồn khi cần.

## 4. Chuẩn hóa thang Severity mà không làm mất ý nghĩa

Các công cụ có thể dùng những thang mức độ khác nhau. Ví dụ:

| Thang A | Thang B | Thang C |
|---|---|---|
| Blocker | Critical | Critical |
| Critical | High | High |
| Major | Medium | Medium |
| Minor | Low | Low |
| Info | Informational | Info |

Bảng trên chỉ cho thấy các nhãn thường gặp, không khẳng định các mức cùng hàng có cùng định nghĩa. Một công cụ có thể dùng Blocker cho lỗi làm pipeline hoặc ứng dụng không thể tiếp tục; công cụ khác dùng Critical theo điểm CVSS hoặc mức rủi ro khai thác. Vì vậy, không nên ánh xạ chỉ bằng tên.

### 4.1. Đọc định nghĩa trước khi chuyển đổi

Với từng công cụ, cần thu thập:

- Tài liệu định nghĩa severity.
- Rule hoặc nhóm rule có thể tạo phát hiện.
- Cách tính hoặc tiêu chí xếp mức.
- Phiên bản công cụ và phiên bản taxonomy.
- Các trường bổ sung như exploitability, impact, likelihood hoặc confidence.

Sau đó, nhóm xác định mức tương ứng theo chính sách nội bộ. Nếu thiếu thông tin để ánh xạ chắc chắn, hãy gắn nhãn Unmapped hoặc Needs review và chuyển người phụ trách đánh giá. Không nên tự suy diễn mức độ.

### 4.2. Ma trận severity nội bộ tham khảo

Một taxonomy nội bộ có thể định nghĩa các mức như sau:

| Mức nội bộ | Ý nghĩa | Ví dụ tác động |
|---|---|---|
| Critical | Có thể gây hậu quả rất nghiêm trọng và cần phản ứng ngay | Lộ thông tin xác thực có quyền cao; điểm yếu nghiêm trọng trên luồng công khai |
| High | Tác động lớn đến bảo mật, tính đúng đắn hoặc độ sẵn sàng | Bỏ qua kiểm soát quyền trên chức năng quan trọng; lỗi làm sai dữ liệu trọng yếu |
| Medium | Tác động có giới hạn hoặc cần điều kiện cụ thể để xảy ra | Lỗi xử lý trong một nhánh ít phổ biến; code smell lớn trên thành phần thường xuyên thay đổi |
| Low | Tác động nhỏ, khó xảy ra hoặc chủ yếu ảnh hưởng khả năng bảo trì | Vi phạm quy ước cục bộ, cấu trúc nhỏ có thể cải thiện |
| Informational | Thông tin để xem xét, không tự nó khẳng định có lỗi | Gợi ý tối ưu hoặc khuyến nghị không bắt buộc |

Đây là định nghĩa ví dụ để nhóm thảo luận và phê duyệt. Tổ chức cần điều chỉnh theo loại sản phẩm, chính sách bảo mật, tác động nghiệp vụ và quy trình ứng phó.

### 4.3. Ánh xạ nhiều nguồn về một mức nội bộ

Không phải lúc nào cũng có ánh xạ một-một. Một mức nguồn có thể được chia thành nhiều mức nội bộ khi có thêm thông tin; nhiều nhãn nguồn cũng có thể được gom về một mức nội bộ nếu định nghĩa và bằng chứng tương thích.

Ví dụ:

- Critical từ scanner phát hiện secret có thể được ánh xạ mức nội bộ Critical nếu secret còn hiệu lực và có quyền nhạy cảm.
- Critical từ một rule style có thể không mang ý nghĩa bảo mật hoặc vận hành tương đương; cần dựa trên tác động của rule.
- High từ SCA có thể cần xem CVSS, trạng thái khai thác, phiên bản bị ảnh hưởng và việc package có được sử dụng trong runtime hay không.
- Major từ quality analyzer có thể là vấn đề maintainability, không nên tự động chuyển thành High security.

Nếu dữ liệu không đủ để quyết định, giữ mức nguồn và trạng thái chưa ánh xạ cho đến khi có review.

### 4.4. Không dùng điểm số như một quy đổi máy móc

Một số công cụ dùng thang số, chẳng hạn điểm CVSS. Không nên lấy điểm số đó rồi chuyển trực tiếp thành mức ưu tiên nội bộ mà không xem ngữ cảnh.

CVSS mô tả mức độ nghiêm trọng của lỗ hổng theo các thuộc tính trong vector và phiên bản tiêu chuẩn. Rủi ro thực tế còn phụ thuộc môi trường triển khai, khả năng khai thác trong hệ thống, biện pháp giảm thiểu và tài sản bị ảnh hưởng. Priority của nhóm cần bổ sung các thông tin này.

## 5. Quy tắc ánh xạ từ công cụ về taxonomy chung

Một mapping rule tốt cần xác định điều kiện, kết quả, phiên bản và người chịu trách nhiệm.

Có thể xây dựng theo thứ tự:

1. Nhận diện nguồn và phiên bản công cụ.
2. Đối chiếu rule ID hoặc mã tham chiếu.
3. Xác định category nguồn.
4. Đọc định nghĩa severity và confidence.
5. Ánh xạ category nội bộ.
6. Ánh xạ severity nội bộ nếu đủ dữ liệu.
7. Ghi lý do và trạng thái mapping.
8. Kiểm thử mapping bằng các phát hiện mẫu trước khi áp dụng cho toàn bộ pipeline.

Không nên chỉ dựa vào chuỗi văn bản của nhãn. Hãy ưu tiên rule ID, mã tham chiếu, tài liệu định nghĩa và metadata có cấu trúc.

### 5.1. Ví dụ mapping dạng YAML

~~~yaml
finding_mapping:
  version: "1.0"
  source:
    tool: "Example-SAST"
    tool_version: "4.x"
    rule_id: "SQL-INPUT-001"
    source_category: "Security"
    source_severity: "High"
    confidence: "Medium"
  canonical:
    category: "Vulnerability"
    severity: "High"
    confidence: "Medium"
    mapping_status: "reviewed"
  references:
    - type: "CWE"
      id: "CWE-89"
  rationale: "Rule phát hiện dữ liệu đầu vào được ghép vào câu truy vấn"
~~~

Đây là cấu trúc minh họa, không phải schema dùng trực tiếp cho một sản phẩm. Một số nguồn không cung cấp confidence hoặc mã tham chiếu; khi thiếu, không tự tạo giá trị.

### 5.2. Thứ tự ưu tiên khi mapping

Khi có nhiều trường cùng mô tả phát hiện, nhóm có thể ưu tiên:

1. Rule ID cụ thể và tài liệu của rule.
2. Mã tham chiếu chuẩn như CWE hoặc CVE khi phù hợp.
3. Category và severity do công cụ cung cấp.
4. Bằng chứng và ngữ cảnh của mã.
5. Kết quả review của người có trách nhiệm.

Tên hiển thị trên dashboard chỉ là thông tin hỗ trợ. Nếu hai trường xung đột, giữ nguyên dữ liệu nguồn và ghi nhận cần review, thay vì âm thầm chọn một nhãn.

### 5.3. Mapping phải có phiên bản

Khi nhóm đổi định nghĩa category hoặc severity, kết quả lịch sử có thể được diễn giải khác. Vì vậy, mapping cần có phiên bản, ngày hiệu lực và lịch sử thay đổi.

Ví dụ:

- 1.0: taxonomy ban đầu cho Bug, Vulnerability và Maintainability.
- 1.1: tách Secret exposure thành category riêng.
- 2.0: thay đổi tiêu chí ánh xạ severity sau khi cập nhật chính sách bảo mật.

Không nên thay đổi mapping cũ mà không lưu dấu vết. Khi báo cáo xu hướng qua nhiều giai đoạn, cần biết kết quả đã được chuẩn hóa theo phiên bản nào.

## 6. Xử lý trạng thái và quyết định của con người

Trạng thái mô tả vòng đời phát hiện, không phải mức độ nghiêm trọng. Một số công cụ dùng Open, Confirmed, Resolved, Closed, Suppressed hoặc Accepted; cách định nghĩa có thể khác nhau.

Taxonomy nội bộ có thể dùng các trạng thái khái niệm:

| Trạng thái nội bộ | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| New | Phát hiện mới được nhập | Đã lưu metadata và nguồn |
| Needs triage | Chưa được xác minh hoặc phân loại đầy đủ | Có người nhận review |
| Confirmed | Phát hiện hợp lệ | Đã xác minh bằng chứng |
| False positive | Phát hiện không đúng trong ngữ cảnh | Có lý do và bằng chứng |
| Accepted risk | Phát hiện có thật nhưng được chấp nhận có kiểm soát | Có người phê duyệt và thời hạn xem xét |
| Deferred | Hợp lệ nhưng xử lý sau | Có ticket, owner và mốc thời gian |
| Resolved | Bản phân tích mới cho thấy vấn đề đã được xử lý | Có bằng chứng trên revision mới |
| Closed | Không còn cần theo dõi theo quy trình | Đã hoàn tất xác minh và lưu dấu vết |

Không nên coi Suppressed là đồng nghĩa với Fixed. Suppressed có thể chỉ có nghĩa cảnh báo bị ẩn hoặc loại khỏi một báo cáo. Cần biết lý do, phạm vi và thời hạn của suppression.

### 6.1. False positive

False positive nghĩa là công cụ báo vấn đề nhưng bằng chứng trong ngữ cảnh cho thấy điều kiện không thực sự xảy ra. Cần ghi:

- Rule ID và phiên bản công cụ.
- Mô tả điều kiện bị nghi ngờ.
- Bằng chứng tại sao phát hiện không đúng.
- Tệp, thành phần và phạm vi áp dụng.
- Người xác minh và thời điểm.

Không dùng false positive chỉ vì cảnh báo khó sửa hoặc không phù hợp với thời hạn PR.

### 6.2. Accepted risk

Accepted risk là quyết định có chủ ý về một vấn đề có thật. Hồ sơ cần có tác động, lý do chấp nhận, biện pháp giảm thiểu, người phê duyệt, phạm vi và thời điểm xem xét lại. Rủi ro bảo mật cần được phê duyệt theo thẩm quyền của tổ chức.

### 6.3. Resolved và Closed

Một issue chỉ nên được coi là Resolved khi có kết quả phân tích hoặc bằng chứng phù hợp cho thấy điều kiện không còn tồn tại. Closed là trạng thái quy trình sau khi người phụ trách xác nhận không cần tiếp tục theo dõi. Các nền tảng có thể gộp hai trạng thái; nhóm cần ghi rõ ý nghĩa khi tích hợp dữ liệu.

## 7. Phát hiện trùng lặp giữa các công cụ

Khi nhiều công cụ kiểm tra cùng một mã, chúng có thể phát hiện cùng một vấn đề bằng rule khác nhau. Ví dụ, SAST và quality analyzer cùng cảnh báo một truy vấn SQL ghép chuỗi; linter và analyzer cùng báo biến không sử dụng.

Nếu đếm tất cả cảnh báo như các vấn đề độc lập, dashboard sẽ phóng đại số lượng issue và tạo nhiều ticket trùng nhau.

### 7.1. Phân biệt cùng nguyên nhân và cùng biểu hiện

Hai cảnh báo có thể:

- Cùng vị trí và cùng nguyên nhân.
- Cùng nguyên nhân nhưng chỉ ra vị trí khác nhau.
- Cùng vị trí nhưng mô tả hai rủi ro khác nhau.
- Chỉ giống tên hoặc category nhưng không liên quan về bản chất.

Không nên tự động gộp chỉ vì cùng tệp hoặc cùng dòng. Cần so sánh rule ID, loại vấn đề, vị trí, bằng chứng và tác động.

### 7.2. Khóa định danh để deduplicate

Một khóa gợi ý có thể kết hợp:

- Project key.
- Repository và commit hoặc branch context.
- Tệp và vùng mã.
- Category chuẩn.
- Rule ID hoặc mã tham chiếu.
- Dấu vân tay phát hiện (fingerprint) nếu công cụ cung cấp.

Ví dụ khóa khái niệm:

~~~text
project + canonical-category + file + code-region + root-cause-reference
~~~

Không nên đưa toàn bộ commit SHA vào khóa dedup lâu dài nếu muốn theo dõi cùng một issue qua nhiều commit. SHA hữu ích để xác định revision đã phát hiện; fingerprint hoặc định danh issue ổn định phù hợp hơn để theo dõi vòng đời.

### 7.3. Giữ nguồn gốc khi gộp

Khi xác định nhiều cảnh báo cùng một nguyên nhân, có thể tạo một issue nội bộ đại diện và liên kết các cảnh báo nguồn. Cần giữ:

- Tất cả tool name và rule ID.
- Link hoặc ID của phát hiện gốc.
- Phiên bản công cụ.
- Bằng chứng riêng của từng nguồn.
- Quy tắc và thời điểm gộp.
- Trạng thái xử lý được đồng bộ như thế nào.

Nếu một cảnh báo đã được xử lý nhưng công cụ khác vẫn báo, cần kiểm tra xem chúng có thực sự mô tả cùng điều kiện hay không trước khi đóng cả hai.

## 8. Áp dụng taxonomy trong Quality Gate

Quality gate cần dựa trên category, severity và trạng thái đã được chuẩn hóa theo chính sách. Nếu mỗi công cụ dùng thang khác nhau, việc đặt một điều kiện như “không có High issue” có thể không nhất quán.

Một chính sách có thể xác định:

- Không có Vulnerability mới thuộc mức nội bộ Critical hoặc High đã được xác nhận.
- Không có Secret exposure mới chưa xử lý.
- Bug mới trên luồng quan trọng phải được xử lý hoặc có ngoại lệ được phê duyệt.
- Code smell và duplication được đánh giá theo ngưỡng riêng.
- Phát hiện chưa ánh xạ không được âm thầm bỏ qua; chúng cần được review hoặc xử lý theo chính sách.

### 8.1. Ví dụ chính sách khái niệm

~~~yaml
quality_gate:
  scope: new_code
  conditions:
    - category: Vulnerability
      severity_in:
        - Critical
        - High
      allowed_status:
        - Resolved
      max_open: 0
    - category: Secret exposure
      max_open: 0
    - category: Bug
      severity_in:
        - Critical
        - High
      max_open: 0
  unmapped_findings:
    action: require_review
~~~

Đây là ví dụ mô tả ý tưởng. Tên trường, category, trạng thái và khả năng cấu hình tùy nền tảng. Cần xác định rõ cách xử lý Accepted risk, Deferred và False positive theo quy trình phê duyệt.

### 8.2. Không để mapping làm giảm mức bảo vệ

Khi ánh xạ về taxonomy chung, tránh làm mất mức độ nghiêm trọng hoặc bỏ sót category quan trọng.

Ví dụ, nếu một nguồn có mức Critical nhưng mapping không nhận diện rule ID, không nên mặc định chuyển thành Informational. Hãy đánh dấu Unmapped và yêu cầu review. Với các phát hiện bảo mật, có thể cần quy tắc tạm thời bảo toàn mức nghiêm trọng nguồn cho đến khi mapping được xác minh.

### 8.3. New Code và issue cũ

Gate của PR thường tập trung vào New Code để ngăn vấn đề mới. Tuy nhiên, taxonomy và mapping cũng cần áp dụng nhất quán cho issue cũ để dashboard toàn dự án không bị chia thành nhiều cách phân loại.

Khi thay đổi mapping, cần xác định có tính lại dữ liệu lịch sử hay chỉ áp dụng cho các analysis mới. Nếu không, xu hướng issue theo category hoặc severity có thể thay đổi do chính sách phân loại, không phải do mã được cải thiện.

## 9. Tích hợp dữ liệu từ nhiều công cụ trong CI

Một pipeline có thể nhận kết quả từ nhiều nguồn:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["CI build và test"]
    A --> C["Linter"]
    A --> D["Static analysis / SAST"]
    A --> E["SCA / Secret / IaC scan"]
    B --> F["Coverage report"]
    C --> G["Finding ingestion"]
    D --> G
    E --> G
    F --> H["Quality metrics"]
    G --> I["Preserve source findings"]
    I --> J["Normalize category / severity / status"]
    J --> K["Deduplicate và correlate"]
    H --> L["Quality evaluation"]
    K --> L
    L --> M["Quality Gate / PR status"]
    M --> N["Review, fix hoặc documented decision"]
~~~

Một quy trình tích hợp nên thực hiện:

1. Thu thập artifact hoặc kết quả API từ từng công cụ.
2. Kiểm tra kết quả có thuộc đúng project, branch, PR và commit không.
3. Lưu dữ liệu gốc hoặc tham chiếu nguồn.
4. Chuẩn hóa category, severity, confidence và status theo mapping có phiên bản.
5. Phát hiện trùng lặp và liên kết các nguồn.
6. Đánh giá điều kiện gate.
7. Hiển thị kết quả cùng nguồn gốc, bằng chứng và lý do mapping.

### 9.1. Phân biệt lỗi công cụ với phát hiện chất lượng

CI cần phân biệt:

- Công cụ chạy thành công và phát hiện vấn đề.
- Công cụ chạy thành công nhưng không phát hiện vấn đề.
- Công cụ không chạy hoặc không thể nhập kết quả.
- Mapping không nhận diện được nhãn nguồn.
- Phân tích đang chờ xử lý.

Nếu SAST không chạy do lỗi xác thực, không thể kết luận “0 vulnerability”. Nếu scanner chạy thành công và không phát hiện trong phạm vi đã xác định, có thể ghi nhận 0 theo giới hạn của công cụ. Nếu một nhãn mới chưa có mapping, cần đánh dấu Unmapped chứ không bỏ qua.

### 9.2. Metadata cần giữ

Với mỗi phát hiện, lưu hoặc tham chiếu tối thiểu:

| Trường | Mục đích |
|---|---|
| Source tool và version | Xác định nguồn và cách diễn giải |
| Source finding ID | Truy xuất phát hiện gốc |
| Rule ID | Xác định quy tắc cụ thể |
| Source category/severity/status | Giữ nguyên ý nghĩa ban đầu |
| Canonical category/severity/status | Báo cáo theo taxonomy chung |
| Confidence | Biết mức chắc chắn |
| File, line hoặc component | Xác định vị trí |
| Commit SHA, branch, PR | Gắn với đúng revision |
| Mapping version | Tái lập cách chuẩn hóa |
| Evidence và references | Hỗ trợ review và điều tra |
| Owner, decision và timestamps | Theo dõi vòng đời xử lý |

Không nhất thiết phải sao chép mọi nội dung của công cụ vào một kho mới. Có thể lưu ID và liên kết nguồn nếu dữ liệu được truy cập ổn định, nhưng phải bảo đảm người xử lý có thể mở lại bằng chứng.

## 10. Ví dụ xuyên suốt: nhiều công cụ báo cùng một vấn đề

Một PR thêm chức năng tìm kiếm đơn hàng. Pipeline nhận được ba kết quả:

| Nguồn | Nhãn nguồn | Mức nguồn | Nội dung |
|---|---|---|---|
| Linter | Warning | Warning | Hàm tạo truy vấn có chuỗi nối trực tiếp |
| SAST | CWE-89 / Security | High | Dữ liệu đầu vào có thể đi vào truy vấn SQL |
| Quality analyzer | Vulnerability | Critical | Mẫu truy vấn không an toàn theo rule của nền tảng |

Nhóm không nên đếm ba kết quả này như ba lỗ hổng độc lập. Họ kiểm tra vị trí và bằng chứng, xác nhận cả ba cùng chỉ đến một truy vấn và cùng một nguyên nhân.

Quy trình xử lý:

1. Giữ ba phát hiện gốc và rule ID riêng.
2. Ánh xạ chúng về category nội bộ Vulnerability.
3. Đối chiếu định nghĩa severity của từng công cụ và bằng chứng dữ liệu đầu vào.
4. Tạo một issue đại diện liên kết cả ba nguồn.
5. Đánh giá tác động, khả năng khai thác và phạm vi sử dụng của truy vấn.
6. Giao sửa theo cơ chế truy vấn tham số hóa và bổ sung test.
7. Chạy lại test và các scanner trên commit mới.
8. Xác nhận các phát hiện nguồn đã được xử lý, sau đó đóng issue đại diện.

Giả sử linter không còn warning, SAST không còn cảnh báo và quality analyzer không còn vulnerability trên revision mới. Nhóm lưu liên kết giữa issue đại diện và ba phát hiện nguồn để truy vết lịch sử.

Nếu một công cụ vẫn báo, không tự động đóng cảnh báo còn lại. Hãy kiểm tra rule đó có phát hiện một luồng dữ liệu khác hay chỉ cập nhật chậm.

## 11. Quản trị taxonomy và xử lý thay đổi

Taxonomy chung là một phần của chính sách chất lượng, nên cần có người sở hữu và quy trình thay đổi.

### 11.1. Ai chịu trách nhiệm?

Có thể phân chia vai trò:

- **Platform hoặc DevEx:** duy trì schema dữ liệu, tích hợp CI và mapping kỹ thuật.
- **Security team:** định nghĩa cách phân loại vulnerability, secret, mức rủi ro và ngoại lệ bảo mật.
- **Engineering leads:** xác định category về reliability, maintainability và ưu tiên nghiệp vụ.
- **Project owners:** xác nhận phạm vi mã, rule profile và điều kiện gate phù hợp.
- **Reviewers:** kiểm tra mapping chưa rõ và quyết định có cần điều tra thêm.

Một người hoặc nhóm cần chịu trách nhiệm cuối cùng về taxonomy để tránh mỗi dự án tự định nghĩa nhãn riêng mà không thể so sánh.

### 11.2. Khi thêm công cụ hoặc nâng cấp phiên bản

Trước khi đưa nguồn mới vào pipeline:

1. Lập danh sách category, severity, confidence và status mà công cụ phát ra.
2. Đọc tài liệu định nghĩa và ví dụ của công cụ.
3. Tạo mapping cho các rule quan trọng.
4. Đánh dấu rõ các trường chưa có ánh xạ.
5. Kiểm thử bằng một tập phát hiện mẫu đã được review.
6. Kiểm tra ảnh hưởng tới dashboard và quality gate.
7. Ghi phiên bản mapping và ngày hiệu lực.

Sau khi nâng cấp scanner, rule có thể đổi ID, category hoặc cách xếp mức. Hãy so sánh kết quả trước và sau nâng cấp để xác định thay đổi đến từ mã, công cụ hay taxonomy.

### 11.3. Rà soát mapping định kỳ

Nên rà soát khi:

- Có category hoặc severity mới.
- Tỷ lệ Unmapped tăng.
- Nhiều false positive xuất hiện ở cùng rule.
- Gate fail bất thường sau nâng cấp.
- Chính sách bảo mật hoặc nghiệp vụ thay đổi.
- Một category nội bộ trở nên quá rộng và khó ưu tiên.

Mapping không nên trở thành một danh sách tĩnh không ai chịu trách nhiệm. Cần theo dõi phiên bản, người phê duyệt và lý do thay đổi.

## 12. Checklist xử lý nhãn khác nhau giữa công cụ

Khi nhận kết quả từ nhiều công cụ, hãy kiểm tra:

- [ ] Đã xác định nguồn, phiên bản và rule ID của từng phát hiện.
- [ ] Đã giữ nguyên category, severity và status gốc.
- [ ] Category, severity, priority và confidence được lưu thành các trường riêng.
- [ ] Định nghĩa nhãn nguồn đã được đọc trước khi mapping.
- [ ] Category chuẩn phản ánh đúng bản chất vấn đề.
- [ ] Severity nội bộ dựa trên tác động và tiêu chí đã thống nhất.
- [ ] Phát hiện chưa ánh xạ được đánh dấu Unmapped hoặc Needs review.
- [ ] CWE, CVE, CVSS hoặc OWASP reference được lưu đúng mục đích.
- [ ] Các cảnh báo trùng nguyên nhân được liên kết mà không làm mất nguồn gốc.
- [ ] False positive, Accepted risk và Deferred có lý do, owner và thời hạn.
- [ ] Quality gate dùng taxonomy và mapping version đã được phê duyệt.
- [ ] Lỗi scanner hoặc thiếu dữ liệu không bị hiểu thành không có issue.
- [ ] Mapping được kiểm thử và có lịch sử thay đổi.
- [ ] PR và dashboard hiển thị được bằng chứng cùng revision tương ứng.

## Kết luận

Nhãn và thang phân loại của các công cụ không thể so sánh trực tiếp chỉ dựa trên tên gọi. Nhóm cần tách category, severity, priority, confidence, status và scope; đọc định nghĩa nguồn; rồi ánh xạ về taxonomy nội bộ có phiên bản. Việc chuẩn hóa phải giữ lại nhãn và bằng chứng gốc, đánh dấu các trường hợp chưa ánh xạ, xử lý phát hiện trùng lặp có kiểm soát và áp dụng quality gate theo chính sách đã phê duyệt. Khi CI duy trì được nguồn gốc, mapping và trạng thái xử lý, nhóm có thể ưu tiên cảnh báo nhất quán, tránh đếm trùng và đưa ra quyết định chất lượng dựa trên bằng chứng thay vì tên nhãn của từng công cụ.
