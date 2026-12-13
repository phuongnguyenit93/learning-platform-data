# Trạng thái hiện tại, xu hướng và phạm vi dữ liệu

Báo cáo chất lượng giúp nhóm hiểu mã nguồn đang ở trạng thái nào, chất lượng thay đổi ra sao và con số được tính trên phần nào của hệ thống. Ba câu hỏi này liên quan nhưng không thể thay thế nhau:

- **Trạng thái hiện tại (snapshot):** kết quả phân tích tại một commit, branch, pull request hoặc thời điểm cụ thể.
- **Xu hướng (trend):** sự thay đổi của findings và metrics qua nhiều lần phân tích theo thời gian.
- **Phạm vi dữ liệu (scope):** tập mã, nhánh, kỳ mã mới, module, loại finding và dữ liệu đầu vào được dùng để tạo báo cáo.

Một dashboard có thể hiển thị coverage 82%, duplication 3,4% và 27 findings đang mở. Những con số đó chỉ có ý nghĩa khi biết chúng thuộc commit nào, nhánh nào, phạm vi mã mới hay toàn dự án, được tạo bằng phiên bản scanner và cấu hình nào, và dữ liệu đã cập nhật đến thời điểm nào.

Trong Continuous Inspection, báo cáo cần hỗ trợ quyết định cụ thể: có thể merge pull request không, nhánh có đủ chất lượng để phát hành không, khu vực nào đang tích lũy nợ kỹ thuật và thay đổi nào cần được ưu tiên. Nếu trộn snapshot, trend và scope hoặc so sánh dữ liệu không cùng cơ sở, nhóm có thể đưa ra kết luận sai dù dashboard hiển thị số liệu chính xác về mặt tính toán.

## 1. Ba lớp thông tin trong báo cáo chất lượng

| Lớp | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Snapshot | Hiện trạng ở phiên bản nào? | Quality Gate của commit A là Passed; coverage mã mới là 84% |
| Trend | Chất lượng thay đổi thế nào qua nhiều lần đo? | Duplication của mã mới giảm qua bốn lần phát hành |
| Scope | Những dữ liệu nào được tính? | Nhánh main, New Code Period từ phiên bản 2.8, mã Java trong thư mục src |

Ba lớp cần xuất hiện cùng nhau hoặc có thể truy cập từ báo cáo. Một biểu đồ trend không ghi baseline và scope sẽ khó diễn giải. Một snapshot không ghi commit SHA có thể bị nhầm với kết quả của phiên bản mới hơn. Một chỉ số tổng hợp không ghi mẫu số có thể che giấu thay đổi do file bị loại trừ.

### Ví dụ đọc một con số

Giả sử dashboard hiển thị:

- Coverage: 84%.
- Duplication: 3,4%.
- Open findings: 27.
- Quality Gate: Passed.

Trước khi kết luận dự án có chất lượng tốt, cần biết:

1. Đây là kết quả của branch nào và commit SHA nào?
2. Coverage và duplication đo trên New Code hay Overall Code?
3. 27 findings gồm bug, vulnerability, code smell hay tất cả loại issue?
4. Finding được tính theo trạng thái nào và tại thời điểm nào?
5. Quality Gate dùng profile, threshold và baseline nào?
6. Test report và coverage report có thuộc cùng commit không?
7. Dữ liệu được cập nhật lần cuối khi nào?

Báo cáo có thể trả lời các câu hỏi đó trực tiếp hoặc cung cấp liên kết tới metadata và trang chi tiết.

## 2. Snapshot: trạng thái tại một thời điểm

Snapshot là kết quả của một lần phân tích hoặc một mốc được chọn. Nó mô tả trạng thái mã tại một phiên bản xác định, không tự cho biết chất lượng đã cải thiện hay suy giảm so với trước.

Một snapshot hữu ích nên có:

- Tên dự án và repository.
- Branch, pull request hoặc release.
- Commit SHA được phân tích.
- Target/base SHA nếu là PR analysis.
- Thời điểm phân tích và pipeline run ID.
- Phiên bản scanner, plugin và Quality Profile.
- Quality Gate cùng kết quả từng điều kiện.
- Baseline hoặc New Code Definition.
- Phạm vi file, ngôn ngữ, module và exclusions.
- Test, coverage report và các artifact đầu vào.
- Trạng thái hoàn tất của build, test và analysis.

### Ví dụ snapshot

| Thuộc tính | Giá trị minh họa |
|---|---|
| Project | order-service |
| Branch | main |
| Commit | a1b2c3d |
| Analysis time | 2026-12-12 10:30 UTC |
| Scope | Overall project |
| New Code Definition | Since version 2.8 |
| Quality Profile | backend-profile-v3 |
| Quality Gate | new-code-gate-v2 |
| Coverage | 84% |
| Duplication | 3,4% |
| Open bugs | 12 |
| Open vulnerabilities | 2 |
| Open code smells | 13 |
| Gate status | Passed |

Các giá trị trên chỉ minh họa cách trình bày. Snapshot phải lấy từ một lần phân tích thật và ghi đúng metadata của lần đó.

### Snapshot mới nhất không nhất thiết là snapshot hợp lệ nhất

Một lần chạy mới hơn theo thời gian có thể:

- Phân tích commit cũ do job chạy chậm.
- Dùng scanner hoặc profile khác.
- Thiếu coverage report.
- Bị đánh dấu stale vì branch đã tiến tới commit mới.
- Hoàn tất build nhưng chưa hoàn tất analysis.
- Chưa có Quality Gate result.

Vì vậy, không nên chọn snapshot chỉ bằng timestamp. Cần kiểm tra commit SHA, trạng thái analysis, cấu hình và tính đầy đủ của dữ liệu. Với branch, kết quả hiện hành thường phải tương ứng với HEAD mà chính sách yêu cầu. Với PR, cần xác minh cả source và target refs.

## 3. Trend: xu hướng qua nhiều lần phân tích

Trend cho biết chỉ số hoặc trạng thái thay đổi qua nhiều snapshot. Nó giúp trả lời:

- Coverage mã mới có đang tăng hay giảm?
- Duplication có được kiểm soát qua các pull request không?
- Số vulnerability đang mở có giảm sau đợt khắc phục không?
- Complexity đang tập trung ở module nào?
- Thời gian xử lý finding có được rút ngắn không?
- Quality Gate có thường xuyên thất bại ở một loại điều kiện nào?

Một trend đáng tin cậy cần chuỗi dữ liệu nhất quán. Nếu giữa các điểm đo có thay đổi baseline, scope, scanner, profile hoặc metric definition, biểu đồ cần đánh dấu thay đổi đó.

### Ví dụ trend

| Lần phân tích | Coverage mã mới | Duplication mã mới | Findings mới | Gate |
|---|---:|---:|---:|---|
| A | 72% | 5,1% | 8 | Failed |
| B | 76% | 4,8% | 6 | Failed |
| C | 81% | 3,9% | 3 | Passed |
| D | 84% | 3,4% | 2 | Passed |

Bảng minh họa cho thấy các chỉ số đang cải thiện trong cùng phạm vi. Tuy nhiên, để kết luận xu hướng có ý nghĩa, cần xác minh bốn lần phân tích dùng cùng định nghĩa metric, baseline phù hợp và cấu hình tương đương. Nếu lần C thay đổi exclusion hoặc New Code Definition, sự cải thiện có thể một phần đến từ cách đo.

### Không diễn giải trend chỉ từ điểm đầu và điểm cuối

Một metric có thể biến động do:

- Commit mới thêm hoặc xóa nhiều file.
- Baseline New Code Period được cập nhật.
- Scanner hoặc rule profile thay đổi.
- Exclusion thay đổi.
- Coverage report thiếu ở một lần chạy.
- Finding được chuyển trạng thái hoặc deduplicate.
- Nhánh tham chiếu thay đổi.

Hãy xem các sự kiện trong khoảng thời gian và dữ liệu gốc ở những điểm bất thường. Một đường biểu đồ đi lên hoặc đi xuống không tự giải thích nguyên nhân.

## 4. Phạm vi dữ liệu: xác định báo cáo đang đo phần nào

Các phạm vi phổ biến trong Continuous Inspection:

| Scope | Nội dung | Câu hỏi phù hợp |
|---|---|---|
| Pull request | Diff hoặc phần mã mới của một PR theo công cụ | Thay đổi này có đạt điều kiện merge không? |
| New Code Period | Mã được xác định là mới kể từ baseline hoặc trong kỳ | Các thay đổi gần đây có duy trì chất lượng không? |
| Branch | Kết quả của một nhánh tại commit cụ thể | Nhánh phát triển hoặc release đang ở trạng thái nào? |
| Module / component | Một phần của repository hoặc hệ thống | Khu vực nào cần cải thiện? |
| Overall project | Toàn bộ mã thuộc dự án trong lần phân tích | Nợ kỹ thuật và chất lượng tổng thể ra sao? |
| Organization / portfolio | Tổng hợp nhiều dự án | Nơi nào cần hỗ trợ hoặc ưu tiên đầu tư? |

Không phải mọi công cụ hỗ trợ mọi scope hoặc áp dụng mọi metric theo cùng cách. Báo cáo cần nêu rõ scope thật sự được dùng, không chỉ dựa vào tên tab hoặc dashboard.

### PR diff không giống New Code Period

PR diff thường được xác định từ source branch, target branch và quy tắc so sánh của nền tảng. New Code Period trên branch được xác định theo baseline đã cấu hình, có thể bao gồm nhiều commit hoặc pull request.

Một PR có thể đạt Quality Gate nhưng branch vẫn có findings từ các PR trước trong cùng kỳ. Ngược lại, branch có thể đạt điều kiện tổng hợp dù một PR cụ thể có một finding cần review theo chính sách PR. Hãy đọc từng báo cáo theo đúng phạm vi của nó.

### New Code không đồng nghĩa với file mới

Một file cũ được sửa có thể chứa dòng mã mới và thuộc New Code Period. Một file mới có thể được loại trừ nếu nằm trong thư mục generated hoặc không thuộc phạm vi phân tích. Cách xác định chính xác phụ thuộc SCM, baseline, scanner và cấu hình.

## 5. Phạm vi ảnh hưởng tới từng metric

Cùng một tên metric có thể trả lời những câu hỏi khác nhau tùy scope.

| Metric | PR / New Code | Overall |
|---|---|---|
| Coverage | Mức bao phủ test của mã mới trong phạm vi được công cụ đo | Mức bao phủ của toàn bộ mã đủ điều kiện |
| Duplication | Dòng trùng lặp được tính trên phần mã mới hoặc phạm vi PR | Dòng trùng lặp trên toàn bộ mã đủ điều kiện |
| Complexity | Complexity của hàm hoặc thành phần mới/thay đổi nếu công cụ hỗ trợ scope này | Complexity của các thành phần trong toàn dự án |
| Bugs | Finding mới hoặc thuộc phạm vi thay đổi | Các bug đang được theo dõi trong toàn bộ dự án |
| Vulnerabilities | Phát hiện mới thuộc PR/New Code | Phát hiện còn tồn tại trong phạm vi tổng thể |
| Code smells | Vấn đề mới trong phần mã được đánh giá | Các vấn đề bảo trì tích lũy |
| Technical debt estimate | Công sức remediation được ước lượng cho phạm vi mã mới | Ước lượng cho các finding trong toàn dự án |

Không phải mọi metric đều có phép tính New Code tương tự. Một số metric là tỷ lệ, một số là số lượng, một số được tính ở cấp function hoặc issue. Hãy đọc định nghĩa metric trong công cụ trước khi đưa vào báo cáo tổng hợp.

## 6. So sánh phần trăm cần giữ đúng mẫu số

Các tỷ lệ như coverage và duplication phụ thuộc mẫu số. Khi mẫu số thay đổi, phần trăm có thể thay đổi ngay cả khi tử số không thay đổi.

### Coverage

Một mô hình đơn giản:

`Coverage = Covered executable lines / Coverable executable lines × 100%`

Giả sử snapshot A có 800 dòng được cover trên 1.000 dòng có thể đo: coverage là 80%.

Ở snapshot B, nhóm thêm 500 dòng mã được cover đầy đủ. Khi đó:

`(800 + 500) / (1.000 + 500) × 100% = 86,7%`

Coverage tăng vì phần mã mới có test, nhưng vẫn cần xem các dòng cũ chưa được cover có quan trọng hay không. Một tỷ lệ tổng thể tăng không chứng minh mọi luồng rủi ro đã có test.

### Duplication

Mô hình khái quát:

`Duplication = Duplicated lines / Eligible lines × 100%`

Nếu duplicated lines vẫn là 100 nhưng eligible lines tăng từ 2.000 lên 3.000, tỷ lệ giảm từ 5% xuống 3,3%. Nhóm chưa loại bỏ đoạn mã trùng lặp nào; mẫu số chỉ tăng.

### Không lấy trung bình các tỷ lệ một cách tùy tiện

Giả sử hai module:

| Module | Covered / coverable | Coverage |
|---|---:|---:|
| A | 90 / 100 | 90% |
| B | 10 / 100 | 10% |

Trung bình đơn giản của hai tỷ lệ là 50%, cũng trùng với tỷ lệ tổng hợp trong ví dụ này vì hai mẫu số bằng nhau.

Nếu module A có 900/1.000 dòng và module B có 10/100 dòng:

- A coverage = 90%.
- B coverage = 10%.
- Trung bình đơn giản = 50%.
- Coverage tổng hợp = 910/1.100 = 82,7%.

Khi tổng hợp tỷ lệ, thường phải cộng tử số và mẫu số theo định nghĩa metric rồi tính lại, nếu công cụ cho phép. Không lấy trung bình phần trăm của các module có quy mô khác nhau trừ khi mục tiêu báo cáo thực sự là “trung bình mỗi module có trọng số ngang nhau”.

Cũng cần lưu ý rằng một số metric không thể cộng hoặc tổng hợp trực tiếp. Complexity trung bình, số finding đã deduplicate hoặc các metric cấp function cần cách tổng hợp riêng theo định nghĩa của công cụ.

## 7. Chọn baseline để trend có thể so sánh

Trend của New Code phụ thuộc New Code Definition. Các cách phổ biến gồm:

- Previous version.
- Specific analysis.
- Number of days.
- Reference branch.

Nếu baseline thay đổi, tập mã được coi là mới có thể thay đổi. Khi đó, điểm dữ liệu trước và sau có thể không cùng phạm vi.

Một báo cáo nên ghi:

- Baseline type và baseline identifier.
- Reference branch hoặc version nếu có.
- Ngày baseline có hiệu lực.
- Thời điểm thay đổi baseline.
- Lý do và người phê duyệt.
- Các finding hoặc metrics bị ảnh hưởng.

Khi baseline đổi, có thể bắt đầu một chuỗi trend mới hoặc đánh dấu mốc chuyển đổi trên biểu đồ. Không nên nối các điểm không cùng định nghĩa rồi trình bày như một xu hướng liên tục.

## 8. Tính mới và độ đầy đủ của dữ liệu

Báo cáo có thể chính xác tại thời điểm được tạo nhưng đã cũ so với mã nguồn hiện tại. Vì vậy, freshness là thông tin quan trọng.

Nên hiển thị:

- Thời điểm phân tích gần nhất.
- Commit SHA đã phân tích.
- HEAD hiện tại của branch nếu có thể xác minh.
- Trạng thái pipeline và analysis.
- Thời điểm nhận test report, coverage report và artifact.
- Dữ liệu nào đang thiếu hoặc chưa được đánh giá.
- Kết quả có bị đánh dấu stale/superseded hay không.

### Các trạng thái dữ liệu nên phân biệt

| Trạng thái | Ý nghĩa |
|---|---|
| Complete | Các bước và dữ liệu bắt buộc đã có |
| Pending | Phân tích hoặc nhập dữ liệu chưa hoàn tất |
| Partial | Một phần dữ liệu có nhưng thiếu thành phần khác |
| Failed | Bước thu thập hoặc phân tích lỗi |
| Stale | Kết quả thuộc commit hoặc cấu hình không còn hiện hành |
| Not applicable | Metric không áp dụng cho phạm vi đó theo định nghĩa |
| No data | Không có dữ liệu để tính; không đồng nghĩa với giá trị 0 |

Không nên hiển thị No data như 0%. Ví dụ, không có coverage report không có nghĩa coverage bằng 0; nó có nghĩa chưa có dữ liệu để đánh giá. Tương tự, scanner không chạy không có nghĩa dự án không có finding.

## 9. Chọn khoảng thời gian cho trend

Khoảng thời gian nên phù hợp với nhịp phát triển và câu hỏi cần trả lời.

| Khoảng thời gian | Phù hợp với |
|---|---|
| Theo commit hoặc mỗi lần analysis | Điều tra biến động gần đây và phản hồi PR |
| Theo ngày hoặc tuần | Theo dõi vận hành CI và tốc độ xử lý finding |
| Theo sprint | Review chất lượng trong chu kỳ phát triển |
| Theo release | So sánh chất lượng giữa các phiên bản |
| Theo quý | Đánh giá cải thiện dài hạn và đầu tư giảm nợ kỹ thuật |

Không nên chọn khoảng thời gian quá ngắn nếu số lần phân tích không đủ hoặc dữ liệu dao động lớn. Cũng không nên tổng hợp theo quý nếu nhóm cần phát hiện một Quality Gate thất bại ngay trong pull request.

Một báo cáo có thể cung cấp nhiều mức thời gian, nhưng mỗi biểu đồ phải ghi rõ cách nhóm dữ liệu: snapshot cuối kỳ, trung bình, tổng số finding mới, số finding còn mở hay số sự kiện phát sinh trong kỳ.

### Phân biệt tồn lượng và phát sinh

- **Open findings (backlog):** số finding đang mở tại một thời điểm.
- **New findings:** số finding mới phát sinh trong một khoảng thời gian.
- **Resolved findings:** số finding được giải quyết trong khoảng thời gian.
- **Reopened findings:** số finding được tái mở trong khoảng thời gian.

Ví dụ, backlog giảm từ 100 xuống 80 không cho biết nhóm đã sửa 20 finding nếu trong kỳ có finding mới, finding bị loại trừ hoặc thay đổi trạng thái do cách tracking. Cần xem cả luồng phát sinh và xử lý để hiểu biến động.

## 10. Đọc xu hướng findings đúng cách

Một báo cáo finding nên phân biệt:

- Số finding theo loại: bug, vulnerability, code smell, hotspot.
- Severity hoặc priority.
- Status và resolution.
- Finding mới, đang mở, đã sửa, false positive, accepted risk và reopened.
- Tuổi finding và thời gian xử lý.
- Branch, module và owner.
- Finding thuộc New Code hay Overall.

### Ví dụ backlog theo thời gian

| Tuần | Open đầu kỳ | Finding mới | Resolved | Reopened | Open cuối kỳ |
|---|---:|---:|---:|---:|---:|
| W1 | 100 | 12 | 15 | 2 | 99 |
| W2 | 99 | 8 | 20 | 1 | 88 |
| W3 | 88 | 14 | 10 | 3 | 95 |

Bảng chỉ minh họa luồng đơn giản. Trong dữ liệu thực tế, số lượng còn có thể thay đổi do false-positive review, issue deduplication, rule profile hoặc phạm vi phân tích. Cần xác định quy tắc đếm của công cụ để công thức tồn lượng đầu kỳ + phát sinh - xử lý + tái mở khớp với tồn lượng cuối kỳ.

Một backlog nhỏ không tự có nghĩa chất lượng tốt nếu các finding nghiêm trọng chưa được xử lý. Hãy phân tích theo severity, tuổi và tác động.

## 11. Phân rã báo cáo theo module và nhóm sở hữu

Báo cáo tổng thể giúp nhìn toàn cảnh, nhưng có thể che giấu khu vực đang có vấn đề. Nên hỗ trợ drill-down theo:

- Module hoặc component.
- Ngôn ngữ.
- Repository và branch.
- Team hoặc CODEOWNERS.
- Finding type và severity.
- New Code và Overall.
- Release hoặc sản phẩm.

Ví dụ, coverage tổng thể của hệ thống có thể đạt 85%, nhưng module xử lý quyền truy cập chỉ đạt 55%. Một con số trung bình có thể che khu vực rủi ro cao.

Khi phân rã, cần bảo đảm mỗi finding hoặc dòng mã chỉ được tính đúng theo quy tắc. Nếu module chồng lấn hoặc cùng file xuất hiện ở nhiều nhóm, tổng số từ các nhóm có thể lớn hơn số tổng của dự án. Báo cáo cần nói rõ dữ liệu có thể cộng lại hay không.

### Phân rã không đồng nghĩa xếp hạng con người

Dữ liệu theo team hoặc owner nên dùng để xác định nơi cần hỗ trợ, cải thiện rule, test hoặc kiến trúc. Không nên dùng số finding thô để đánh giá năng suất cá nhân vì độ phức tạp, phạm vi mã, loại công việc và mức độ rủi ro giữa các nhóm khác nhau.

## 12. Thiết kế dashboard theo người sử dụng

Không phải mọi người cần cùng một dashboard. Nội dung nên phù hợp quyết định mà người xem phải đưa ra.

| Người xem | Câu hỏi chính | Nội dung nên ưu tiên |
|---|---|---|
| Developer | Tôi cần sửa gì trong thay đổi này? | Finding mới, vị trí, evidence, action, test và gate |
| Reviewer | PR có đủ điều kiện merge không? | PR diff, Quality Gate, finding nghiêm trọng, coverage mã mới |
| Tech lead | Module nào đang tạo chi phí bảo trì? | Complexity, duplication, hotspot, backlog và trend |
| Engineering manager | Chất lượng có cải thiện theo thời gian không? | Trend, risk distribution, remediation time, gate pass rate |
| Security team | Rủi ro bảo mật nào cần xử lý? | Vulnerabilities, hotspots, severity, exposure, owner và age |
| Release manager | Bản phát hành dựa trên dữ liệu nào? | Commit/tag, snapshot, gate, test status, exceptions và freshness |

Một dashboard tốt không chỉ có nhiều biểu đồ. Nó cần cho phép người xem đi từ chỉ số tổng hợp tới module, finding, commit và bằng chứng.

## 13. Báo cáo Quality Gate và quyết định phát hành

Quality Gate là quyết định dựa trên các điều kiện đã cấu hình. Báo cáo nên hiển thị:

- Passed, Failed, Pending hoặc Not Evaluated.
- Điều kiện nào đạt và không đạt.
- Metric, operator, threshold và actual value.
- Scope của từng điều kiện.
- Baseline và New Code Definition.
- Commit SHA được đánh giá.
- Ngoại lệ hoặc resolution ảnh hưởng tới cách tính.
- Thời điểm và phiên bản policy.

Ví dụ:

| Điều kiện | Scope | Actual | Threshold | Kết quả |
|---|---|---:|---:|---|
| New code coverage | New Code | 84% | >= 80% | Passed |
| New code duplication | New Code | 2,1% | <= 3% | Passed |
| Critical vulnerabilities | New Code | 0 | = 0 | Passed |
| Overall open vulnerabilities | Overall | 2 | Theo dõi | Informational |

Điều kiện Overall trong bảng có thể không thuộc gate cụ thể; nó được hiển thị để cung cấp bối cảnh. Báo cáo cần phân biệt rõ điều kiện gate với chỉ số thông tin.

Passed trên một commit không tự động áp dụng cho commit tiếp theo. Nếu mã, target branch, baseline hoặc policy thay đổi, cần xác định có phải phân tích lại theo quy tắc repository hay không.

## 14. Đánh dấu sự kiện làm thay đổi cách diễn giải trend

Một biểu đồ trend nên có annotation hoặc ghi chú khi xảy ra:

- Baseline được cập nhật.
- Quality Profile hoặc rule parameter thay đổi.
- Scanner hoặc plugin được nâng cấp.
- Quality Gate threshold thay đổi.
- Exclusion hoặc inclusion thay đổi.
- Module được thêm, xóa hoặc tách.
- Dependency hoặc ngôn ngữ được nâng cấp.
- Quy trình tạo test/coverage report thay đổi.
- Finding được deduplicate hoặc workflow status được điều chỉnh.

Các mốc này giúp phân biệt cải thiện do mã với thay đổi do phép đo. Nếu có thể, hãy chạy đối chứng trên cùng commit với cấu hình cũ và mới để hiểu ảnh hưởng của policy hoặc tool version.

## 15. Ví dụ phân tích một dashboard có số liệu trái chiều

Giả sử báo cáo theo quý cho thấy:

- Overall coverage tăng từ 78% lên 83%.
- New Code coverage giảm từ 88% xuống 76%.
- Overall duplication giảm từ 6% xuống 5,2%.
- Duplication của New Code tăng từ 2,5% lên 4,1%.
- Open vulnerabilities giảm từ 12 xuống 8.
- Quality Gate của main vẫn Passed.

Không nên kết luận ngay rằng mọi mặt chất lượng đều cải thiện. Cần đọc theo từng scope:

1. Overall coverage tăng có thể nhờ test bổ sung cho mã cũ, trong khi mã mới của quý lại thiếu test.
2. Overall duplication giảm có thể do refactor mã cũ hoặc mẫu số tăng; New Code duplication tăng cho thấy thay đổi gần đây đang tạo thêm lặp.
3. Vulnerabilities đang mở giảm là tín hiệu tốt, nhưng cần xem severity, accepted risk và finding mới phát sinh.
4. Main gate Passed có thể chỉ đánh giá New Code theo các điều kiện hiện tại; không có nghĩa toàn bộ backlog đã được giải quyết.
5. Nếu baseline hoặc exclusion thay đổi trong quý, phải kiểm tra lại tính so sánh của các điểm đo.

Hành động có thể là tăng kiểm tra coverage và duplication trong PR, chọn module có duplication mới cao để review, đồng thời tiếp tục xử lý vulnerability theo severity và exposure.

## 16. Quy trình tạo và review báo cáo chất lượng

Một quy trình có thể áp dụng:

1. **Xác định câu hỏi:** báo cáo phục vụ review PR, theo dõi branch, phát hành hay quản trị chất lượng?
2. **Chọn scope:** PR, New Code, branch, module hoặc overall.
3. **Xác định snapshot:** repository, commit SHA, target SHA và thời điểm.
4. **Chọn metric:** dùng định nghĩa rõ ràng, đúng mục tiêu.
5. **Xác nhận baseline:** previous version, specific analysis, number of days hoặc reference branch.
6. **Kiểm tra cấu hình:** scanner, profile, gate, exclusions và input reports.
7. **Kiểm tra freshness/completeness:** không coi dữ liệu pending, partial hoặc stale là kết quả hiện hành.
8. **Tổng hợp:** tính đúng tử số/mẫu số và quy tắc aggregation.
9. **Trình bày trend:** đánh dấu sự kiện thay đổi policy hoặc scope.
10. **Drill down:** cho phép mở từ biểu đồ tới module, finding và commit.
11. **Đưa ra quyết định:** gắn kết luận với bằng chứng và giới hạn dữ liệu.
12. **Lưu lịch sử:** giữ metadata và snapshot để có thể truy nguyên lần sau.

## 17. Các lỗi thường gặp khi đọc báo cáo

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Xem snapshot như trend | Không biết chất lượng đang cải thiện hay suy giảm | So sánh nhiều snapshot cùng cơ sở |
| Không ghi commit SHA | Nhầm báo cáo cũ với trạng thái hiện tại | Gắn snapshot với commit cụ thể |
| So sánh PR với Overall | Kết luận sai vì scope khác nhau | Ghi rõ PR, New Code, Branch hoặc Overall |
| So sánh trend sau khi đổi baseline mà không đánh dấu | Tạo xu hướng giả | Đánh dấu baseline change hoặc bắt đầu chuỗi mới |
| Lấy trung bình phần trăm không trọng số | Tổng hợp sai khi mẫu số khác nhau | Cộng tử số/mẫu số theo định nghĩa metric |
| Coi No data là 0 | Hiểu sai tình trạng coverage hoặc finding | Hiển thị trạng thái dữ liệu riêng |
| Dùng snapshot mới nhất theo timestamp | Có thể chọn run cũ hoặc stale | Kiểm tra SHA, completeness và policy version |
| Chỉ xem số finding tổng | Bỏ qua severity và tuổi finding | Phân rã theo loại, severity, status và age |
| Coi Gate Passed là toàn dự án sạch | Bỏ qua backlog ngoài gate scope | Hiển thị gate scope cùng overall findings |
| Không ghi scanner/profile version | Không giải thích được thay đổi do công cụ | Lưu cấu hình và phiên bản cùng snapshot |

## 18. Checklist review báo cáo chất lượng

- [ ] Báo cáo phân biệt snapshot, trend và scope.
- [ ] Snapshot có repository, branch/PR, commit SHA và thời điểm phân tích.
- [ ] Scanner, Quality Profile, Quality Gate và baseline được ghi nhận.
- [ ] Scope là PR, New Code, Branch, Module hay Overall được thể hiện rõ.
- [ ] Định nghĩa từng metric và đơn vị được giải thích.
- [ ] Coverage và duplication có mẫu số hoặc phạm vi đủ để diễn giải.
- [ ] Không lấy trung bình phần trăm khi cần tổng hợp có trọng số.
- [ ] Findings được phân rã theo type, severity, status và tuổi.
- [ ] Trend có đánh dấu thay đổi baseline, rule, scanner và exclusions.
- [ ] Freshness và completeness của dữ liệu được hiển thị.
- [ ] Pending, Partial, Failed, Stale và No data không bị hiển thị như số 0.
- [ ] Quality Gate result được gắn với đúng commit và policy.
- [ ] Dashboard hỗ trợ drill-down tới finding, module và bằng chứng.
- [ ] Kết luận nêu rõ giới hạn dữ liệu và không phóng đại ý nghĩa metric.

## Kết luận

Báo cáo chất lượng cần phân biệt trạng thái hiện tại, xu hướng và phạm vi dữ liệu. Snapshot cho biết kết quả tại một commit; trend cho biết chỉ số thay đổi qua nhiều lần phân tích; scope xác định tập mã và finding được đưa vào phép đo. Ba yếu tố phải được trình bày cùng metadata về commit, baseline, scanner, profile, gate và thời điểm cập nhật.

Khi giữ định nghĩa metric, mẫu số và phạm vi nhất quán, nhóm có thể so sánh xu hướng đáng tin cậy, phát hiện khu vực cần cải thiện và đánh giá đúng Quality Gate. Báo cáo tốt cũng phải thể hiện dữ liệu thiếu hoặc stale, cho phép drill-down tới bằng chứng và giải thích rõ giới hạn của từng con số. Nhờ đó, quyết định review, merge, release và trả nợ kỹ thuật dựa trên cùng một bức tranh có thể truy nguyên.

