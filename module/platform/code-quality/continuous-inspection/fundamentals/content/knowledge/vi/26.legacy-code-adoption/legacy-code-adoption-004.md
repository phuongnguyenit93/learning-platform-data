# Thiết lập đường cơ sở và ngăn vấn đề mới

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã liên tục vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Với một codebase đã tồn tại lâu năm, việc bật toàn bộ quy tắc kiểm tra và yêu cầu mọi issue cũ phải được xử lý ngay có thể khiến pipeline liên tục thất bại, làm nhóm mất khả năng phân biệt rủi ro mới với khoản nợ kỹ thuật tích lũy từ trước.

Một cách tiếp cận có thể triển khai từng bước là **thiết lập đường cơ sở (baseline) cho chất lượng hiện tại**, ghi nhận các vấn đề đã tồn tại tại một revision xác định, rồi đặt chính sách ngăn thay đổi mới đưa thêm vấn đề vào codebase. Nhóm vẫn nhìn thấy và quản lý nợ kỹ thuật cũ, nhưng PR được đánh giá theo phần mã mới hoặc phần thay đổi theo định nghĩa đã công bố.

Baseline không phải danh sách miễn trừ vô thời hạn. Nó là một mốc đo có nguồn gốc, phạm vi và phiên bản cấu hình rõ ràng. Nếu baseline được tạo tùy tiện, thay đổi source scope, tắt rule hoặc bỏ qua report, số liệu có thể trông tốt hơn mà chất lượng không cải thiện. Vì vậy, cần kết hợp baseline với quality profile, New Code definition, Quality Gate, quy trình xử lý issue cũ và kiểm soát ngoại lệ.

Bài học này trình bày cách chụp lại trạng thái chất lượng hiện tại, chọn revision và phạm vi phù hợp, phân loại issue legacy, thiết kế gate cho New Code, xử lý khi sửa mã cũ, theo dõi xu hướng nợ kỹ thuật và quản lý việc cập nhật baseline có kiểm soát.

## 1. Vì sao cần baseline khi áp dụng inspection cho mã cũ?

Một repository lâu năm thường có nhiều loại vấn đề:
- Bug hoặc điểm yếu đã tồn tại trước khi nhóm bật continuous inspection.
- Code smell và cấu trúc khó bảo trì tích lũy qua nhiều năm.
- Coverage thấp ở các module cũ.
- Duplication giữa những khu vực phát triển độc lập.
- Hàm hoặc module có complexity cao.
- Finding chưa được phân loại, chưa có owner hoặc đã được chấp nhận theo rủi ro.

Nếu áp dụng ngay một Quality Gate dựa trên toàn bộ codebase, nhiều PR nhỏ có thể bị chặn bởi issue không liên quan đến thay đổi của PR. Nhóm sẽ phải xử lý một backlog rất lớn trước khi có thể dùng pipeline để kiểm soát thay đổi mới.

Baseline giúp chia mục tiêu thành hai luồng:

1. **Ngăn phát sinh vấn đề mới:** thay đổi hiện tại phải đáp ứng tiêu chí chất lượng đã thống nhất.
2. **Cải thiện vấn đề đã tồn tại:** nợ kỹ thuật cũ được phân loại, ưu tiên và xử lý theo kế hoạch.

Hai luồng này cùng tồn tại. Baseline không làm issue cũ biến mất, không chứng minh chúng an toàn và không thay thế kế hoạch giảm nợ kỹ thuật.

### 1.1. Ví dụ về khó khăn khi không có baseline

Một hệ thống thanh toán có 1.200 issue đang mở, coverage toàn bộ là 58% và duplication density là 11%. Nhóm bắt đầu yêu cầu mọi PR phải làm toàn bộ codebase đạt coverage 80% và không còn issue nghiêm trọng.

Một PR chỉ thêm kiểm tra giới hạn hoàn tiền có thể bị chặn bởi:
- Issue cũ trong module báo cáo.
- Coverage thấp của package lịch sử không được PR sửa.
- Duplication ở một thư viện dùng chung.
- Rule mới được bật trên toàn repository nhưng chưa có kế hoạch xử lý các finding đã tồn tại.

Kết quả là nhóm khó xác định PR có làm chất lượng xấu đi hay không. Baseline cho phép đo phần thay đổi theo chính sách New Code, đồng thời giữ số liệu Overall để quản lý backlog cũ.

### 1.2. Baseline không phải là mục tiêu chất lượng

Baseline ghi nhận tình trạng tại một thời điểm. Nó không nói rằng tình trạng đó là tốt hoặc được chấp nhận mãi mãi.

Ví dụ:
- Baseline có 1.200 issue mở.
- Sau một quý, nhóm xử lý 150 issue.
- Analysis hiện tại còn 1.050 issue.

Số liệu này cho thấy backlog giảm nếu scope, rule và cách đếm không đổi. Nếu nhóm chỉ đổi exclusions để 150 issue biến khỏi báo cáo, đó không phải cải thiện thực chất.

### 1.3. New Code Gate và Overall trend có vai trò khác nhau

| Góc nhìn | Mục tiêu | Câu hỏi |
|---|---|---|
| New Code | Ngăn thay đổi mới làm chất lượng suy giảm | PR này có đưa thêm issue hoặc vi phạm metric không? |
| Overall Code | Quản lý sức khỏe codebase và nợ kỹ thuật | Những vấn đề tích lũy đang ở đâu và giảm ra sao? |
| Baseline | Ghi nhận mốc tham chiếu | Tình trạng ban đầu tại revision và cấu hình nào? |
| Remediation plan | Biến nợ kỹ thuật thành công việc có owner | Vấn đề cũ nào cần được xử lý tiếp theo? |

Không cộng New Code với Overall như hai tập độc lập. New Code thường là phần nằm trong Overall theo baseline của công cụ.

## 2. Baseline là gì và cần ghi nhận những gì?

Baseline là mốc tham chiếu dùng để phân biệt phần mã hoặc finding đã tồn tại với phần được xem là mới theo chính sách. Một baseline có thể dựa trên commit, release, nhánh tham chiếu, snapshot phân tích hoặc cơ chế do nền tảng inspection cung cấp.

Một baseline có thể tái lập cần ghi ít nhất:

- Project/repository và branch.
- Commit SHA hoặc release tag.
- Thời điểm phân tích.
- Source scope, module list và exclusions.
- Scanner và analyzer versions.
- Quality profile và rule parameters.
- Quality Gate configuration.
- New Code definition.
- Danh sách metric và issue được ghi nhận.
- Artifact hoặc analysis ID để truy vết.

Nếu thiếu các thông tin này, nhóm khó giải thích vì sao kết quả thay đổi hoặc dựng lại trạng thái ban đầu.

### 2.1. Chọn mốc revision

Các cách thường dùng:

| Cách chọn mốc | Ý nghĩa | Phù hợp khi |
|---|---|---|
| Commit SHA | Một revision bất biến | Chụp baseline ban đầu hoặc điều tra |
| Release tag | Trạng thái đã phát hành | Theo dõi cải thiện qua release |
| Nhánh chính tại một commit | Mốc chung cho PR | PR analysis và merge policy |
| Snapshot analysis | Bộ metric và issue của một lần phân tích | Lưu trạng thái ban đầu có thể đối chiếu |
| Ngày hoặc khoảng thời gian | Xác định New Code theo thời gian | Dashboard theo chu kỳ, nếu nền tảng hỗ trợ |

Với PR, baseline thường được xác định bằng target branch hoặc merge base. Với quản lý legacy dài hạn, nhóm có thể dùng release hoặc snapshot ban đầu làm mốc theo dõi nợ kỹ thuật. Cần nêu rõ hai mục đích này để không dùng một baseline không phù hợp cho mọi báo cáo.

### 2.2. Chụp baseline trên revision ổn định

Trước khi chụp:
1. Chọn commit hoặc release đã được xác nhận.
2. Checkout đúng revision.
3. Xác nhận source scope và module list.
4. Chạy build/test và scanner theo quy trình đã chuẩn hóa.
5. Chờ analysis hoàn tất.
6. Kiểm tra report và metric bắt buộc.
7. Lưu analysis ID và metadata.
8. Xuất issue inventory hoặc snapshot nếu công cụ hỗ trợ.

Không nên chụp baseline từ một lần chạy thiếu module, thiếu coverage report hoặc đang Pending. Một snapshot thiếu dữ liệu sẽ trở thành mốc sai cho những lần so sánh sau.

### 2.3. Lưu baseline như một artifact có provenance

Ví dụ manifest khái niệm:

~~~yaml
quality_baseline:
  project: payment-platform
  branch: main
  commit_sha: "7f2a91c"
  release: "2026.04"
  analysis_id: "analysis-1842"
  captured_at: "2026-04-18T09:30:00Z"
  source_scope: "scope-v3"
  exclusions_version: "exclude-v2"
  scanner_version: "pinned-version"
  quality_profile: "java-backend-v5"
  quality_gate: "new-code-gate-v2"
  new_code_definition: "reference-branch-main"
  metrics:
    open_issues: 1200
    overall_coverage: 58.0
    duplication_density: 11.0
~~~

Các giá trị chỉ minh họa. Không dùng manifest này như schema của một sản phẩm cụ thể. Trong hệ thống thực tế, lưu liên kết đến report và dữ liệu gốc; không chỉ lưu vài con số tổng hợp.

### 2.4. Baseline cần bất biến trong một giai đoạn so sánh

Nếu nhóm thay baseline giữa kỳ mà không ghi nhận, trend có thể mất ý nghĩa. Nên giữ baseline ổn định trong chu kỳ đã chọn và chỉ thay đổi khi có lý do được phê duyệt, chẳng hạn chuyển sang release baseline mới hoặc sửa một sai lệch nghiêm trọng trong source scope.

Mỗi lần thay baseline cần có:
- Mốc cũ và mốc mới.
- Lý do.
- Phạm vi bị ảnh hưởng.
- Người phê duyệt.
- Ngày hiệu lực.
- Metric có thể thay đổi do phân loại lại.
- Báo cáo trước/sau để giải thích chênh lệch.

## 3. Phân biệt baseline của New Code với snapshot nợ kỹ thuật

Hai khái niệm thường bị gọi chung là baseline nhưng phục vụ mục tiêu khác nhau.

**New Code baseline** giúp công cụ xác định phần mã được coi là mới trong một PR, branch hoặc khoảng thời gian. Nó có thể dựa trên target branch, previous version, specific analysis hoặc số ngày theo cấu hình sản phẩm.

**Legacy inventory snapshot** ghi nhận issue và metric hiện hữu tại thời điểm chụp để quản lý backlog và đo tiến độ xử lý nợ kỹ thuật.

| Thuộc tính | New Code baseline | Legacy inventory snapshot |
|---|---|---|
| Mục đích | Phân loại mã mới và đánh giá PR | Ghi nhận tình trạng nợ kỹ thuật |
| Phạm vi | Phần mới theo định nghĩa công cụ | Toàn bộ scope được phân tích tại mốc |
| Thường thay đổi khi | Target branch, release hoặc cấu hình New Code thay đổi | Chụp snapshot mới theo lịch hoặc milestone |
| Đầu ra | New Code metrics/issues | Issue inventory và Overall metrics |
| Dùng cho | PR gate, branch quality | Backlog, trend và remediation planning |

Không nên dùng một file issue snapshot để tự thay thế logic New Code của scanner nếu sản phẩm đã có cơ chế baseline chính thức. Cũng không nên dùng PR diff làm đại diện cho toàn bộ legacy inventory.

## 4. Chọn định nghĩa New Code phù hợp

Công cụ inspection có thể hỗ trợ nhiều cách xác định New Code. Cách chọn phụ thuộc workflow phát triển và mục tiêu kiểm soát.

### 4.1. So sánh với nhánh đích

Với PR, so sánh nhánh nguồn với target branch thường phù hợp vì reviewer muốn biết thay đổi của PR có đưa vấn đề mới vào không.

Cần bảo đảm:
- Target branch chính xác.
- SCM history đủ để tìm merge base.
- Scanner nhận đúng branch/PR metadata.
- PR analysis chạy trên revision hiện tại.
- Base branch update được xử lý theo chính sách.

### 4.2. So sánh với phiên bản trước

Một số nền tảng hỗ trợ previous version hoặc mốc release. Cách này phù hợp để theo dõi chất lượng của phần phát triển kể từ release trước.

Cần cập nhật mốc sau release theo quy trình. Nếu mốc cũ không được cập nhật, New Code scope có thể ngày càng rộng và không phản ánh chu kỳ hiện tại.

### 4.3. Khoảng thời gian

Một số công cụ cho phép xác định New Code theo số ngày. Cách này thuận tiện cho dashboard hoặc nhóm phát triển có nhịp phát hành liên tục.

Tuy nhiên, khoảng thời gian có thể khiến cùng một commit được phân loại khác nhau theo ngày chạy analysis. Với PR gate, target branch hoặc release baseline thường dễ giải thích hơn nếu nền tảng hỗ trợ.

### 4.4. Không thay đổi định nghĩa chỉ để gate Passed

Nếu coverage New Code thấp, đổi baseline hoặc tăng khoảng thời gian có thể làm phần mã được đánh giá thay đổi. Đây là thay đổi policy, không phải cách khắc phục coverage.

Mọi thay đổi định nghĩa New Code phải:
- Có lý do kỹ thuật.
- Được review.
- Có ghi nhận trước/sau.
- Được áp dụng nhất quán.
- Không nhằm loại bỏ finding hoặc metric bất lợi khỏi phạm vi.

## 5. Phân loại và quản lý issue đã tồn tại

Sau khi chụp baseline, nhóm cần biết backlog gồm những loại vấn đề nào. Không nên coi mọi issue có cùng mức độ hoặc cùng cách xử lý.

### 5.1. Phân loại theo loại finding

Có thể nhóm theo:
- Bug: hành vi có thể sai hoặc gây lỗi.
- Vulnerability: điểm yếu bảo mật.
- Security hotspot: vị trí cần review bảo mật theo ngữ cảnh.
- Code smell: vấn đề cấu trúc hoặc khả năng bảo trì.
- Duplication: đoạn mã lặp.
- Complexity: hàm hoặc module khó kiểm soát.
- Coverage gap: mã chưa được test thực thi.
- Reliability/maintainability issue theo taxonomy của công cụ.

Tên và taxonomy phụ thuộc nền tảng. Khi tổng hợp, cần giữ category gốc hoặc mapping đã công bố.

### 5.2. Phân loại theo mức độ rủi ro

Severity của scanner là một tín hiệu. Nhóm nên bổ sung bối cảnh:
- Tác động đến người dùng hoặc dữ liệu.
- Khả năng khai thác hoặc kích hoạt.
- Mức độ phơi nhiễm.
- Tần suất thay đổi của khu vực mã.
- Lịch sử incident.
- Mức độ quan trọng nghiệp vụ.
- Chi phí và độ khó khắc phục.

Một code smell có severity thấp ở module ít thay đổi có thể xếp sau một issue reliability mức trung bình trong luồng thanh toán thường xuyên được sửa.

### 5.3. Phân loại theo tuổi và trạng thái

Issue inventory nên phân biệt:
- Open: đang tồn tại và chưa được xử lý.
- Confirmed: đã xác nhận là vấn đề thực.
- False positive: finding không đúng trong ngữ cảnh đã kiểm tra.
- Accepted risk: tổ chức chấp nhận rủi ro có kiểm soát.
- Resolved/Fixed: đã được sửa và xác minh.
- Reopened: vấn đề xuất hiện lại hoặc bị mở lại.
- Unknown/Untriaged: chưa được người có trách nhiệm đánh giá.

Không dùng Accepted Risk như trạng thái thay thế cho Fixed. Số issue mở giảm vì được chấp nhận rủi ro không có nghĩa rủi ro đã biến mất.

### 5.4. Gán owner cho backlog

Mỗi issue hoặc nhóm issue nên có:
- Module hoặc component.
- Team/owner.
- Priority.
- Ticket hoặc remediation item.
- Due date hoặc kỳ xem xét.
- Trạng thái.
- Lý do ngoại lệ nếu có.

Có thể gán owner theo module thay vì từng issue khi backlog lớn, nhưng vẫn cần khả năng drill down đến finding cụ thể.

## 6. Thiết lập Quality Profile và Quality Gate cho New Code

Quality Profile định nghĩa rule nào được áp dụng và cách rule hoạt động. Quality Gate định nghĩa điều kiện để đánh giá metric của một analysis.

Khi bắt đầu áp dụng cho legacy code, nên chuẩn hóa rule profile trước khi chụp baseline. Nếu chụp baseline rồi mới thay nhiều rule, issue inventory sẽ thay đổi vì cách đo thay đổi.

### 6.1. Chốt rule profile trước baseline

Quy trình:
1. Chọn ngôn ngữ và analyzer.
2. Chọn rule có giá trị với codebase.
3. Xác định severity và parameters.
4. Thử trên một số module đại diện.
5. Review false positive và noise.
6. Chốt profile version.
7. Chạy full analysis và chụp baseline.

Nếu rule profile thay đổi lớn sau đó, cần đánh giá lại baseline hoặc tạo annotation về thay đổi rule. Không so sánh số issue trước/sau như thể bộ rule không đổi.

### 6.2. Gate cho New Code

Các điều kiện có thể gồm:
- Không có bug hoặc vulnerability mới ở mức nghiêm trọng được policy quy định.
- New Code coverage đạt ngưỡng.
- New Code duplication dưới giới hạn.
- Không có issue mới thuộc nhóm cấm.
- Security review hoàn tất cho hotspot mới.
- Các report bắt buộc đã được tạo và analysis hoàn tất.

Ngưỡng cụ thể cần dựa trên khả năng đo, rủi ro và baseline của dự án. Không nên sao chép cùng một ngưỡng cho mọi module nếu chúng có đặc điểm khác nhau.

### 6.3. Giữ Overall metrics để theo dõi legacy

Gate PR có thể tập trung vào New Code, trong khi dashboard vẫn theo dõi:
- Overall open issues.
- Overall coverage.
- Overall duplication.
- Complexity hotspots.
- Issue aging.
- Nợ kỹ thuật theo module.

Nếu tổ chức có điều kiện Overall bắt buộc vì yêu cầu pháp lý hoặc an toàn, có thể giữ điều kiện đó trong gate riêng. Điều quan trọng là phân biệt policy New Code với policy toàn codebase và giải thích lý do.

### 6.4. Ví dụ policy hai luồng

~~~text
PR / New Code gate
- Required build and tests: Passed
- New critical issues: 0
- New Code coverage: >= agreed threshold
- New duplication: <= agreed threshold
- Required analysis inputs: complete
- Analysis revision: current PR head

Legacy remediation tracking
- Open issue inventory: measured every release
- Critical legacy findings: assigned owner and due date
- Overall coverage: trend by module
- Duplication hotspots: prioritized backlog
- Accepted risks: owner, rationale and expiry/review date
~~~

Đây là ví dụ khái niệm. Cấu hình thực tế cần khớp khả năng của scanner và CI provider.

## 7. Ngăn vấn đề mới trong PR và CI

Một baseline chỉ có tác dụng khi pipeline kiểm tra mọi thay đổi cần thiết và publish kết quả đúng revision.

### 7.1. Luồng PR

Một luồng thường gặp:

1. Checkout đúng head và target branch.
2. Xác định merge base hoặc New Code reference.
3. Build và chạy test bắt buộc.
4. Tạo coverage và static analysis reports.
5. Chạy scanner với PR metadata.
6. Chờ server analysis hoàn tất.
7. Đánh giá New Code Quality Gate.
8. Publish check status cho đúng commit.
9. Chặn merge nếu required check Failed hoặc chưa có kết quả.

Không coi scanner upload thành công là Quality Gate Passed. Phải đọc kết quả analysis cuối cùng của đúng PR revision.

### 7.2. Đảm bảo mọi PR có check ổn định

Nếu workflow bị bỏ qua do path filter hoặc branch filter, required check có thể không xuất hiện. Cần có check tổng hợp hoặc quy tắc trigger phù hợp để mọi PR đều nhận được kết quả rõ ràng.

Các trạng thái cần phân biệt:
- Passed: dữ liệu hợp lệ và điều kiện đạt.
- Failed: dữ liệu hợp lệ nhưng điều kiện chất lượng không đạt.
- Pending: analysis chưa hoàn tất.
- Missing: report hoặc check bắt buộc không có.
- Invalid: report sai định dạng hoặc sai revision.
- Skipped: job không chạy theo điều kiện.
- Not applicable: có căn cứ policy xác nhận không áp dụng.

Không biến Missing, Skipped hoặc Pending thành Passed.

### 7.3. Coverage report phải đúng commit

Coverage cần được tạo từ test và class files của revision đang phân tích. Trong CI nhiều job, artifact phải được gắn với pipeline run ID và commit SHA. Không lấy report mới nhất của branch vì có thể là dữ liệu của commit trước.

### 7.4. Kiểm tra thay đổi trong quality configuration

PR có thể sửa:
- Quality profile mapping.
- Scanner properties.
- Source exclusions.
- Coverage exclusions.
- Gate thresholds.
- Baseline reference.
- CI workflow.
- Build plugin hoặc analyzer version.

Các thay đổi này ảnh hưởng chính sách đo lường và cần review riêng. Không nên để một PR thay đổi code đồng thời âm thầm nới gate hoặc loại package khỏi scope.

## 8. Xử lý khi PR chạm vào legacy code

New Code policy không có nghĩa mọi dòng cũ đều được miễn kiểm tra. Khi PR sửa khu vực legacy, cần có quy tắc để ngăn vấn đề mới và khuyến khích cải thiện trong phạm vi thay đổi.

### 8.1. Sửa đúng vấn đề trong vùng thay đổi

Nếu developer sửa một hàm legacy và scanner phát hiện issue mới trong phần thay đổi, issue đó cần được xử lý theo New Code policy. Không nên viện dẫn rằng file đã cũ để bỏ qua finding mới.

### 8.2. Không yêu cầu refactor toàn bộ file

Một file lớn có thể chứa hàng chục issue cũ. Nếu PR chỉ sửa một nhánh nhỏ, yêu cầu xử lý toàn bộ file có thể làm scope tăng và tăng rủi ro regression.

Có thể áp dụng nguyên tắc:
- Bắt buộc sửa issue mới trong phần thay đổi.
- Khi thay đổi trực tiếp một issue cũ, ưu tiên sửa nếu rủi ro và chi phí hợp lý.
- Không mở rộng refactor toàn file nếu không cần cho mục tiêu PR.
- Ghi backlog cho phần legacy còn lại.

### 8.3. Boy Scout Rule có kiểm soát

Nguyên tắc “để khu vực mã tốt hơn khi rời đi” hữu ích nếu được áp dụng vừa sức. Ví dụ, khi sửa hàm tính phí, developer có thể thêm test cho nhánh đang thay đổi và tách một điều kiện khó hiểu.

Tuy nhiên, không nên biến nguyên tắc này thành yêu cầu refactor không giới hạn. Hãy giới hạn theo:
- Phạm vi nghiệp vụ.
- Khả năng kiểm thử.
- Rủi ro thay đổi.
- Thời gian review.
- Tiêu chí hoàn thành rõ.

### 8.4. Finding cũ xuất hiện trên dòng được sửa

Cách công cụ phân loại issue trên New Code phụ thuộc baseline và fingerprint. Một finding cũ có thể được phân loại lại khi dòng bị di chuyển, method đổi tên hoặc source diff thay đổi. Khi điều đó xảy ra:
- Đối chiếu issue key/fingerprint.
- Xem lịch sử finding.
- Xác định đây là vấn đề mới hay vấn đề cũ bị nhận diện lại.
- Không tự động suppress.
- Nếu cần điều chỉnh phân loại, ghi lý do và evidence.

### 8.5. PR sửa nợ kỹ thuật có thể làm số liệu thay đổi mạnh

Một PR refactor lớn có thể làm:
- Nhiều issue cũ được đóng.
- Finding được di chuyển hoặc fingerprint thay đổi.
- Coverage tăng do bổ sung test.
- Duplication giảm.
- Complexity phân bố lại.

Báo cáo nên tách thay đổi thực chất khỏi biến động do scope hoặc cách nhận diện. Ghi rõ issue được fixed, accepted, suppressed hay chỉ không còn xuất hiện trong scope.

## 9. Phân biệt xử lý issue cũ, ngoại lệ và loại trừ

Không phải mọi finding cũ đều có thể sửa ngay, nhưng mỗi cách xử lý cần được ghi nhận khác nhau.

### 9.1. Sửa issue

Issue được xem là fixed khi:
- Mã được thay đổi.
- Test hoặc kiểm tra phù hợp xác minh hành vi.
- Scanner phân tích lại và không còn finding tương ứng, hoặc finding chuyển trạng thái resolved.
- Không tạo lỗi mới nghiêm trọng hơn.

Không đóng ticket chỉ vì finding tạm thời không xuất hiện trong report thiếu dữ liệu.

### 9.2. False positive

False positive là finding không phản ánh vấn đề thực trong ngữ cảnh đã kiểm tra. Cần:
- Lưu lý do kỹ thuật.
- Chỉ rõ finding và rule.
- Có người review.
- Dùng cơ chế false-positive/suppress được nền tảng hỗ trợ.
- Xem lại khi code hoặc rule thay đổi.

Không dùng false positive để xử lý vấn đề chỉ vì việc sửa tốn thời gian.

### 9.3. Accepted risk

Accepted risk là rủi ro được tổ chức chấp nhận sau khi đánh giá. Cần:
- Mô tả rủi ro.
- Lý do chấp nhận.
- Owner có thẩm quyền.
- Biện pháp giảm thiểu.
- Thời hạn hoặc ngày xem xét lại.
- Điều kiện khiến quyết định phải được xem xét lại.

Vulnerability hoặc vấn đề an toàn nghiêm trọng có thể cần quy trình phê duyệt riêng.

### 9.4. Exclusion

Exclusion loại một file, package hoặc phạm vi khỏi phân tích hoặc metric. Nó có thể hợp lệ với generated code, vendor code hoặc thành phần không thuộc trách nhiệm repository.

Exclusion phải:
- Có pattern hẹp.
- Có lý do.
- Có owner.
- Được review.
- Có ngày xem xét lại.
- Được phản ánh trong source scope version.

Không loại cả module chỉ để làm coverage hoặc duplication đạt ngưỡng.

### 9.5. Waiver hoặc exception có thời hạn

Waiver là ngoại lệ tạm thời cho một điều kiện hoặc finding. Cần xác định:
- Phạm vi cụ thể.
- Điều kiện được miễn.
- Người phê duyệt.
- Lý do.
- Hạn hết hiệu lực.
- Ticket khắc phục.
- Cách hiển thị trên dashboard.

Khi hết hạn, pipeline hoặc quy trình review phải đưa finding trở lại trạng thái cần xử lý. Không nên có waiver vô thời hạn không owner.

## 10. Lập kế hoạch giảm nợ kỹ thuật legacy

Baseline tạo ra inventory. Để biến inventory thành cải thiện, nhóm cần ưu tiên theo rủi ro và khả năng xử lý.

### 10.1. Ưu tiên theo rủi ro và tần suất thay đổi

Có thể xem xét:
- Severity/impact.
- Exposure hoặc khả năng kích hoạt.
- Module criticality.
- Change frequency.
- Defect/incident history.
- Coverage.
- Complexity.
- Duplication.
- Chi phí remediation.

Một module có issue cao nhưng ít thay đổi có thể xếp sau khu vực có issue vừa phải nhưng được chỉnh sửa mỗi tuần và thường phát sinh lỗi.

### 10.2. Tạo backlog theo hotspot

Thay vì tạo một ticket khổng lồ “sửa tất cả code smell”, hãy nhóm theo:
- Module.
- Business capability.
- Issue category.
- Hotspot hoặc package.
- Nhóm nguyên nhân gốc.
- Đợt remediation.

Mỗi ticket nên có scope và tiêu chí hoàn thành. Có thể xử lý một nhóm issue cùng nguyên nhân bằng một refactor có kiểm soát.

### 10.3. Đặt mục tiêu theo chu kỳ

Ví dụ mục tiêu:
- Xử lý toàn bộ vulnerability legacy thuộc mức rủi ro cao trong kỳ.
- Giảm số issue nghiêm trọng mở theo module.
- Tăng coverage ở một số luồng nghiệp vụ trọng yếu.
- Giảm hotspot complexity thường xuyên thay đổi.
- Xử lý duplication ở các khu vực hay phát sinh lỗi không nhất quán.

Mục tiêu nên đo được nhưng không khuyến khích tối ưu số liệu bằng cách thay scope.

### 10.4. Không chỉ theo dõi số issue mở

Nên theo dõi:
- Issue mới phát sinh.
- Issue được sửa.
- Issue đóng.
- Issue reopened.
- Issue accepted/suppressed.
- Issue aging.
- Debt ratio hoặc remediation effort nếu công cụ hỗ trợ.
- Metric coverage/duplication/complexity theo module.

Số issue mở giảm vì được sửa là cải thiện. Số issue mở giảm vì đổi rule hoặc exclusions là biến động phương pháp đo, cần báo riêng.

## 11. Theo dõi xu hướng mà không làm sai lệch baseline

### 11.1. So sánh cùng điều kiện

Để so sánh hai snapshot, cố gắng giữ:
- Project và branch.
- Source scope.
- Exclusions.
- Scanner/analyzer versions.
- Quality profile.
- Issue status filters.
- Metric definitions.
- Baseline definition.

Nếu có thay đổi, ghi chú và tránh diễn giải toàn bộ biến động là do code.

### 11.2. Phân biệt stock và flow

- **Stock:** số issue đang mở tại thời điểm snapshot.
- **Flow:** số issue được tạo, xử lý hoặc đóng trong kỳ.

Ví dụ:
- Đầu quý: 1.200 issue mở.
- Phát sinh: 35 issue mới.
- Đã sửa: 110 issue.
- Cuối quý: 1.125 issue mở, giả sử không có thay đổi phân loại hoặc scope.

Báo cáo cần cho biết cả phát sinh và xử lý. Nếu chỉ báo số issue cuối kỳ, nhóm có thể bỏ qua việc New Code đang tạo thêm vấn đề.

### 11.3. Đo tốc độ xử lý nợ kỹ thuật

Có thể theo dõi:
- Số issue được xử lý mỗi sprint.
- Tỷ lệ issue cũ còn mở.
- Tuổi trung vị của issue.
- Tỷ lệ issue có owner.
- Số ngoại lệ hết hạn.
- Tỷ lệ issue tái xuất hiện.
- Thời gian từ phát hiện đến remediation.

Không nên dùng một chỉ số duy nhất để đánh giá hiệu quả cá nhân. Các metric này phục vụ quản lý rủi ro và ưu tiên đầu tư kỹ thuật.

### 11.4. Chú thích sự kiện làm thay đổi số liệu

Ghi nhận:
- Thay đổi baseline.
- Thêm hoặc loại module.
- Nâng cấp analyzer.
- Thay quality profile.
- Thay exclusions.
- Sửa source mapping.
- Thay đổi cách tính metric.

Các sự kiện này nên xuất hiện trên dashboard hoặc release report để người đọc hiểu biến động.

## 12. Khi nào cần rebaseline?

Rebaseline là tạo hoặc chuyển sang một mốc tham chiếu mới. Đây là thao tác có ảnh hưởng lớn vì có thể làm thay đổi cách phân loại New Code và so sánh nợ kỹ thuật.

Có thể cần rebaseline khi:
- Dự án chuyển sang release baseline mới theo quy trình.
- Repository được tách/gộp hoặc cấu trúc module thay đổi lớn.
- Source scope ban đầu sai và được sửa có phê duyệt.
- Scanner/analyzer thay đổi làm metric cũ không còn so sánh trực tiếp.
- Branch chính hoặc chiến lược phát triển thay đổi.
- Baseline ban đầu thiếu dữ liệu hoặc gắn sai revision.

### 12.1. Không rebaseline chỉ để xóa vấn đề

Không nên rebaseline chỉ vì:
- Gate đang Failed.
- Coverage New Code thấp.
- Có nhiều issue mới.
- Backlog legacy gây khó chịu.
- PR cần merge gấp.

Đây là các lý do để sửa mã, bổ sung test, điều chỉnh policy qua quy trình review hoặc xử lý ngoại lệ có thời hạn. Rebaseline không phải remediation.

### 12.2. Quy trình rebaseline

1. Ghi nhận baseline hiện tại và analysis ID.
2. Nêu lý do cần thay đổi.
3. Xác định project, branch, module và metric bị ảnh hưởng.
4. Xác minh source scope và rule profile mới.
5. Chạy full analysis trên revision đã chọn.
6. So sánh kết quả trước/sau.
7. Giải thích issue hoặc metric được phân loại lại.
8. Review và phê duyệt.
9. Lưu baseline mới cùng provenance.
10. Thông báo ngày hiệu lực và cập nhật dashboard.

### 12.3. Giữ lịch sử baseline

Không xóa snapshot cũ. Giữ lịch sử giúp:
- Điều tra quyết định trước đây.
- Giải thích trend.
- So sánh các giai đoạn.
- Kiểm toán ngoại lệ.
- Khôi phục mốc khi rebaseline mới sai.

## 13. Ví dụ xuyên suốt: áp dụng gate cho service hoàn tiền

Một service hoàn tiền có:
- 420 issue legacy đang mở.
- Overall coverage 61%.
- Duplication density 8,7%.
- 12 method có complexity vượt ngưỡng nội bộ.

Nhóm chọn một commit trên nhánh chính làm baseline. Sau khi xác minh đủ module, report và scanner analysis, nhóm lưu issue inventory, metric, profile version, exclusions và analysis ID.

Quality Gate mới yêu cầu:
- Build và test bắt buộc Passed.
- Không có vulnerability nghiêm trọng mới.
- New Code coverage đạt ngưỡng đã thống nhất.
- Duplication mới không vượt policy.
- Analysis và report phải đầy đủ, đúng commit.

### 13.1. PR đầu tiên

PR thêm kiểm tra giới hạn số tiền hoàn:
- Có unit test cho số tiền hợp lệ.
- Có test cho giao dịch tranh chấp.
- New Code coverage đạt 91%.
- Không có issue nghiêm trọng mới.
- Quality Gate Passed.

PR được merge dù service vẫn có 420 issue legacy và Overall coverage 61%. Điều này có nghĩa PR đáp ứng policy cho phần thay đổi; backlog cũ vẫn còn và tiếp tục được theo dõi.

### 13.2. PR thứ hai sửa legacy method

Developer sửa một hàm tính phí cũ:
- Scanner phát hiện một issue mới trong phần thay đổi.
- Một issue cũ nằm ở cùng method nhưng ngoài phần thay đổi vẫn còn.
- New Code Gate Failed do issue mới.
- Overall issue count gần như không đổi.

Developer sửa issue mới và thêm test cho nhánh thay đổi. PR chạy lại, New Code Gate Passed. Issue legacy còn lại được gắn vào backlog với owner và priority.

### 13.3. Remediation sprint

Trong sprint kỹ thuật, nhóm:
- Sửa các issue có rủi ro cao.
- Bổ sung test cho module hoàn tiền.
- Refactor một hotspot complexity cao.
- Xử lý duplication trong hai service có cùng quy tắc phí.
- Đóng finding sau khi analysis xác nhận.

Cuối sprint, Overall coverage và issue inventory được so sánh với baseline snapshot. Báo cáo ghi rõ thay đổi source scope hoặc profile nếu có.

## 14. Thiết kế dashboard cho baseline và legacy adoption

Dashboard cần cho thấy hai luồng công việc.

### 14.1. Khu vực New Code

Hiển thị:
- PR Quality Gate.
- Issue mới theo severity/category.
- New Code coverage.
- New Code duplication.
- Analysis status và commit SHA.
- PR hoặc owner liên quan.

Mục tiêu là phát hiện và xử lý vấn đề ngay trong thay đổi.

### 14.2. Khu vực Legacy inventory

Hiển thị:
- Overall open issues.
- Phân bố severity/category.
- Issue aging.
- Overall coverage.
- Duplication hotspots.
- Complexity hotspots.
- Issue có owner hoặc chưa có owner.
- Accepted risks và waiver sắp hết hạn.
- Trend so với baseline.

Mục tiêu là điều phối remediation và quản lý rủi ro còn tồn tại.

### 14.3. Hiển thị thay đổi do phương pháp đo

Dashboard nên phân biệt:
- Cải thiện do sửa code.
- Thay đổi do source scope.
- Thay đổi do rule profile.
- Thay đổi do scanner version.
- Thay đổi do baseline.
- Thay đổi do issue classification.

Không gộp các nguyên nhân này thành một đường xu hướng duy nhất mà không chú thích.

## 15. Các anti-pattern cần tránh

1. **Coi baseline là danh sách miễn trừ vĩnh viễn:** issue cũ không còn được quản lý.
2. **Chụp baseline từ analysis thiếu dữ liệu:** mốc tham chiếu sai.
3. **Thay baseline để gate xanh:** che giấu vấn đề mới.
4. **Đổi exclusions mà không ghi nhận:** làm metric đẹp giả tạo.
5. **Chỉ theo dõi New Code:** bỏ quên nợ kỹ thuật tổng thể.
6. **Chỉ theo dõi Overall:** PR mới có thể liên tục tạo issue.
7. **Yêu cầu sửa toàn bộ file legacy trong mỗi PR:** scope và rủi ro tăng không kiểm soát.
8. **Coi Accepted Risk là Fixed:** rủi ro vẫn tồn tại.
9. **Dùng False Positive cho issue khó sửa:** phân loại sai.
10. **Waiver không có owner hoặc expiry:** ngoại lệ tồn tại vô thời hạn.
11. **Thay Quality Profile sau baseline mà không chú thích:** so sánh issue không còn đồng nhất.
12. **Coi scanner upload thành gate Passed:** server analysis có thể chưa hoàn tất.
13. **Dùng report của commit trước:** quyết định sai revision.
14. **Chỉ đếm số issue mở:** không thấy issue mới và tốc độ remediation.
15. **Dùng một ngưỡng coverage cho mọi module:** bỏ qua baseline và đặc điểm module.
16. **Tắt rule để giảm backlog:** làm suy yếu khả năng phát hiện vấn đề.
17. **Không chạy full analysis định kỳ:** bỏ sót issue hoặc sai lệch của incremental analysis.

## 16. Checklist thiết lập baseline và ngăn vấn đề mới

Trước khi bật New Code Gate, hãy kiểm tra:

- [ ] Đã chọn commit/release ổn định làm mốc.
- [ ] Baseline có project, branch, commit SHA và analysis ID.
- [ ] Source scope, module list và exclusions được ghi nhận.
- [ ] Scanner/analyzer version được cố định hoặc lưu lại.
- [ ] Quality Profile và rule parameters được chốt.
- [ ] Quality Gate configuration được lưu phiên bản.
- [ ] Baseline analysis đã hoàn tất và đủ dữ liệu.
- [ ] Issue inventory có trạng thái, severity, category và owner.
- [ ] New Code definition phù hợp workflow PR/release.
- [ ] PR metadata và SCM history được truyền đúng.
- [ ] Build, test và report bắt buộc được kiểm tra.
- [ ] New Code Gate chỉ đánh giá metric được hỗ trợ và có dữ liệu.
- [ ] Missing, Invalid, Pending và N/A không bị coi là Passed.
- [ ] Thay đổi legacy được xử lý theo phạm vi và rủi ro.
- [ ] Issue cũ có backlog và remediation owner.
- [ ] Accepted risk và waiver có lý do, owner và thời hạn.
- [ ] Exclusions có phạm vi hẹp và được review.
- [ ] Overall metrics vẫn được theo dõi.
- [ ] Trend ghi chú thay đổi baseline, scope và rule profile.
- [ ] Rebaseline có quy trình phê duyệt và giữ lịch sử.
- [ ] Có full analysis định kỳ để xác minh kết quả.

## Kết luận

Thiết lập baseline giúp nhóm áp dụng continuous inspection cho codebase lâu năm mà vẫn kiểm soát được thay đổi mới. Baseline cần gắn với revision, source scope, exclusions, scanner version, quality profile và analysis ID để có thể tái lập. New Code Gate ngăn PR đưa thêm vấn đề theo định nghĩa baseline, còn Overall metrics và issue inventory tiếp tục phản ánh nợ kỹ thuật hiện hữu. Issue cũ cần được phân loại, gán owner, ưu tiên và xử lý theo kế hoạch; ngoại lệ phải có lý do và thời hạn. Khi sửa legacy code, nhóm nên xử lý vấn đề mới trong vùng thay đổi và cải thiện phần cũ trong phạm vi hợp lý. Rebaseline chỉ thực hiện khi có lý do đo lường hoặc thay đổi dự án được phê duyệt, không dùng để né một gate thất bại. Với hai luồng New Code và remediation được theo dõi song song, nhóm có thể ngăn chất lượng suy giảm trong khi giảm dần nợ kỹ thuật bằng bằng chứng.
