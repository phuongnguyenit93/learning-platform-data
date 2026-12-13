# Thiết kế báo cáo theo người đọc và quyết định cần đưa ra

Một hệ thống continuous inspection có thể tạo ra rất nhiều dữ liệu: findings từ rule, severity, coverage, duplication, complexity, trạng thái quality gate, lịch sử phân tích và thời gian pipeline. Tuy nhiên, một báo cáo dài với hàng trăm con số chưa chắc giúp nhóm ra quyết định tốt hơn. Developer cần biết dòng mã nào cần sửa; reviewer cần biết PR có rủi ro gì; tech lead cần xác định hotspot và kế hoạch cải tiến; quản lý sản phẩm cần hiểu chất lượng ảnh hưởng thế nào đến release và khách hàng.

Vì vậy, báo cáo chất lượng cần bắt đầu từ **người đọc và quyết định họ phải đưa ra**, sau đó mới chọn metric, cách trình bày và mức chi tiết. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn thiết kế báo cáo cho từng nhóm người đọc, trình bày bằng chứng đúng ngữ cảnh và biến kết quả phân tích thành hành động có thể theo dõi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định người đọc, câu hỏi và quyết định cần hỗ trợ trước khi chọn metric.
- Phân biệt báo cáo điều hành, báo cáo nhóm phát triển và báo cáo kỹ thuật chi tiết.
- Chọn metric phù hợp với mục tiêu và giải thích đúng giới hạn của chúng.
- Trình bày chất lượng mã mới và chất lượng toàn codebase theo hai phạm vi riêng.
- Thiết kế báo cáo có baseline, xu hướng, ngưỡng, nguồn dữ liệu và thời điểm cập nhật rõ ràng.
- Tổ chức thông tin theo lớp tổng quan, drill-down và liên kết đến bằng chứng gốc.
- Tránh điểm tổng hợp gây hiểu nhầm, biểu đồ thiếu ngữ cảnh và metric không có hành động.
- Xây dựng mẫu báo cáo PR, báo cáo vận hành và báo cáo chất lượng theo release.
- Quản lý quyền truy cập, dữ liệu nhạy cảm và vòng đời báo cáo.

## 2. Bắt đầu từ quyết định, không bắt đầu từ dashboard

Trước khi tạo báo cáo, hãy trả lời ba câu hỏi:

1. **Ai sẽ đọc?** Developer, reviewer, tech lead, engineering manager, product owner, security/operations hay người phụ trách release?
2. **Họ cần quyết định điều gì?** Sửa finding, cho phép merge, ưu tiên trả nợ, điều chỉnh kế hoạch release hay đầu tư cải thiện pipeline?
3. **Bằng chứng nào đủ để quyết định?** Một finding ở dòng mã, xu hướng theo tháng, trạng thái gate hay phân tích chi tiết về nguyên nhân?

Nếu chưa xác định được quyết định, rất dễ đưa quá nhiều metric vào cùng một dashboard. Báo cáo tốt chỉ giữ những thông tin giúp người đọc hiểu tình hình, đánh giá lựa chọn và biết bước tiếp theo.

### Ma trận người đọc và quyết định

| Người đọc | Câu hỏi chính | Quyết định cần hỗ trợ | Thông tin nên ưu tiên |
|---|---|---|---|
| **Developer** | Tôi cần sửa gì trong thay đổi hiện tại? | Sửa finding, bổ sung test, cập nhật code hoặc yêu cầu review. | File/dòng, rule ID, giải thích, severity, gợi ý sửa và trạng thái CI. |
| **Reviewer** | PR có rủi ro hoặc vi phạm điều kiện nào? | Approve, yêu cầu sửa, yêu cầu thêm bằng chứng hoặc escalation. | Findings mới, test result, coverage mã mới, gate conditions và diff. |
| **Tech lead** | Module nào đang khó thay đổi hoặc tạo lỗi lặp lại? | Ưu tiên refactor, thay đổi profile, phân công owner và chia nhỏ remediation. | Hotspot, complexity, duplication, coverage, bug history và change frequency. |
| **Engineering manager** | Chất lượng và độ ổn định đang ảnh hưởng đến năng lực giao hàng thế nào? | Phân bổ năng lực, xử lý bottleneck, cải thiện quy trình và theo dõi rủi ro. | Xu hướng, thời gian xử lý, nợ kỹ thuật, pipeline reliability và nhóm rủi ro. |
| **Product owner** | Rủi ro kỹ thuật ảnh hưởng release hoặc trải nghiệm khách hàng ra sao? | Điều chỉnh scope, thứ tự tính năng hoặc thời điểm release. | Rủi ro nghiệp vụ, khả năng phát hành, incident và điều kiện release. |
| **Security/operations** | Có lỗ hổng, cấu hình yếu hoặc rủi ro vận hành nào cần hành động? | Incident response, remediation, containment và chấp nhận rủi ro có kiểm soát. | Vulnerability, exploitability, affected component, exposure, owner và deadline. |
| **Release owner** | Bản phát hành có thỏa các điều kiện bắt buộc không? | Cho phép phát hành, trì hoãn hoặc xin ngoại lệ theo thẩm quyền. | Required checks, quality gate, unresolved blocking issues và trạng thái artifact. |

Một người có thể đảm nhiệm nhiều vai trò, nhưng vẫn nên thiết kế các góc nhìn khác nhau. Không phải mọi người đọc đều cần xem toàn bộ raw findings.

## 3. Thiết kế báo cáo theo ba lớp thông tin

Một cấu trúc dễ sử dụng là chia báo cáo thành ba lớp, từ tổng quan đến bằng chứng chi tiết.

### Lớp 1: Tổng quan để ra quyết định

Lớp này trả lời nhanh:

- Trạng thái hiện tại là gì?
- Có điều kiện blocking hoặc rủi ro nghiêm trọng nào không?
- Chất lượng đang cải thiện, ổn định hay suy giảm?
- Quyết định hoặc hành động nào cần thực hiện tiếp?

Nội dung nên ngắn, có ngày cập nhật, phạm vi và link đến phần chi tiết. Tránh đưa quá nhiều biểu đồ hoặc hàng chục chỉ số lên đầu báo cáo.

### Lớp 2: Phân tích theo nhóm, module hoặc thời gian

Lớp này giúp tech lead và manager xác định nơi cần tập trung:

- Findings theo severity, loại issue và module.
- Mã mới so với toàn codebase.
- Coverage, duplication và complexity theo module.
- Hotspot thay đổi và lịch sử bug.
- Thời gian triage/remediation và tình trạng backlog.
- Pipeline duration, failure rate và flaky tests.

### Lớp 3: Bằng chứng kỹ thuật

Lớp này dành cho developer, reviewer và người xử lý:

- Finding cụ thể, rule ID và vị trí source.
- Test report, coverage details và clone groups.
- Log scanner, analysis ID và commit SHA.
- Dependency graph, stack trace hoặc đường dữ liệu nếu có.
- Owner, trạng thái xử lý, PR liên quan và acceptance criteria.

Lớp tổng quan không cần chứa toàn bộ chi tiết. Nó cần liên kết đến bằng chứng gốc để người đọc có thể drill-down khi cần.

## 4. Phân biệt báo cáo theo mục đích

| Loại báo cáo | Nhịp cập nhật thường gặp | Người đọc chính | Câu hỏi cần trả lời |
|---|---|---|---|
| **PR quality summary** | Mỗi lần CI chạy hoặc PR cập nhật. | Developer, reviewer. | Thay đổi này có đạt điều kiện chất lượng không? |
| **Team quality report** | Hằng tuần hoặc theo sprint. | Tech lead, team. | Finding mới, hotspot và backlog nào cần xử lý? |
| **Engineering quality report** | Hằng tháng hoặc theo chu kỳ quản trị. | Engineering manager, leadership. | Xu hướng chất lượng và bottleneck có ảnh hưởng năng lực giao hàng không? |
| **Release readiness report** | Trước release. | Release owner, product, engineering, security. | Các điều kiện phát hành và rủi ro còn lại là gì? |
| **Security/remediation report** | Theo chính sách và mức rủi ro. | Security, service owner, operations. | Vulnerability nào cần containment hoặc remediation? |
| **Technical debt report** | Theo sprint/quý hoặc khi lập kế hoạch. | Tech lead, architecture owner. | Nợ nào tạo interest cao và nên trả trước? |

Nhịp cập nhật phải phù hợp với tốc độ thay đổi và mức độ rủi ro. Một PR report cần gần thời gian thực; báo cáo xu hướng có thể tổng hợp theo tuần/tháng. Với security finding nghiêm trọng, không nên chờ đến kỳ báo cáo định kỳ mới thông báo.

## 5. Chọn metric phù hợp với câu hỏi

Không có metric đơn lẻ nào đại diện cho toàn bộ chất lượng mã. Mỗi metric phản ánh một khía cạnh và có giới hạn riêng.

| Metric | Câu hỏi có thể trả lời | Cần giải thích thêm |
|---|---|---|
| **New issues/findings** | Thay đổi mới tạo ra vấn đề gì? | Rule, severity, confidence, baseline và phạm vi scan. |
| **Vulnerabilities** | Có điểm yếu bảo mật nào cần xử lý? | Exposure, exploitability, dữ liệu, quyền và xác minh false positive. |
| **Coverage** | Phần mã nào được thực thi trong test? | Line/branch/instruction coverage, mẫu số, source scope và assertion quality. |
| **Duplication** | Có bao nhiêu mã lặp theo cách đo của công cụ? | Clone definition, loại file, generated code và ý nghĩa nghiệp vụ. |
| **Complexity** | Khu vực nào có luồng điều khiển hoặc cấu trúc phức tạp? | Loại complexity, đơn vị đo, hotspot và tần suất thay đổi. |
| **Technical debt/remediation effort** | Ước lượng effort xử lý các finding/debt là bao nhiêu? | Mô hình ước lượng, giả định và khác biệt giữa tool. |
| **Quality gate status** | Các điều kiện bắt buộc đã đạt chưa? | Policy version, failed conditions, error/unknown và ngoại lệ. |
| **Change frequency/churn** | Khu vực nào thường xuyên thay đổi? | Khoảng thời gian, cách đếm, generated code và bug history. |
| **Pipeline duration/reliability** | Feedback có nhanh và ổn định không? | Queue time, execution time, retry, flaky test và lỗi hạ tầng. |
| **Time to triage/remediate** | Finding được xác minh và xử lý nhanh đến đâu? | Mức rủi ro, trạng thái chờ owner và thời điểm bắt đầu tính. |

### Chọn ít metric nhưng có ý nghĩa

Một PR summary có thể chỉ cần gate status, test result, coverage mã mới và blocking findings. Một team report có thể cần thêm duplication, complexity và hotspot. Một báo cáo điều hành có thể chỉ hiển thị xu hướng rủi ro, thời gian xử lý và độ ổn định pipeline.

Không nên thêm metric chỉ vì công cụ có thể xuất nó. Nếu người đọc không biết quyết định nào sẽ thay đổi khi con số tăng hoặc giảm, metric đó có thể không cần nằm ở góc nhìn chính.

## 6. Luôn ghi rõ định nghĩa và phạm vi metric

Một con số chỉ có ý nghĩa khi người đọc biết nó được tính như thế nào.

Mỗi metric nên có metadata:

- Tên và định nghĩa.
- Đơn vị đo và cách tính.
- Numerator/denominator nếu là tỷ lệ.
- Phạm vi: project, module, file, PR, mã mới hay toàn codebase.
- Baseline và khoảng thời gian.
- Công cụ, phiên bản analyzer và cấu hình rule/profile.
- Exclusions và cách xử lý generated/vendor/test code.
- Ngưỡng hoặc mục tiêu, cùng owner của chính sách.
- Thời điểm dữ liệu được thu thập và lần phân tích tương ứng.

Ví dụ, “coverage 82%” chưa đủ thông tin. Cần biết đây là line hay branch coverage, toàn codebase hay mã mới, report có đầy đủ test suite không và được tạo từ commit nào.

### Ví dụ chú thích metric

| Trường | Giá trị minh họa |
|---|---|
| Metric | New-code branch coverage |
| Value | 84% |
| Definition | Số nhánh có thể thực thi đã chạy / tổng số nhánh có thể thực thi trong phạm vi mã mới |
| Scope | PR `#248`, source thuộc module `pricing` |
| Baseline | Merge base với `main` |
| Target | Tối thiểu 80% theo policy của module |
| Source | Coverage report từ test run `ci-248-3` |
| Freshness | Tạo từ commit SHA hiện tại của PR |

Các giá trị là ví dụ minh họa. Khi báo cáo thật, dùng giá trị từ report và policy hiện hành.

## 7. Tách mã mới và toàn bộ codebase

Đây là một trong những phân biệt quan trọng nhất khi thiết kế báo cáo.

**Mã mới (new code)** cho biết chất lượng của phần thay đổi kể từ baseline đã chọn. Nó hỗ trợ quyết định trên PR và theo dõi việc nhóm có tạo thêm nợ hay không.

**Toàn bộ codebase (overall code)** cho biết trạng thái tích lũy của repository. Nó hỗ trợ lập kế hoạch trả nợ, quản lý hotspot và hiểu rủi ro dài hạn.

| Câu hỏi | Phạm vi phù hợp |
|---|---|
| PR này có tạo thêm vulnerability hoặc issue blocking không? | Mã mới/PR diff theo baseline. |
| Coverage của phần code vừa thêm có đạt mục tiêu không? | Coverage mã mới. |
| Repository còn bao nhiêu issue đang tồn tại? | Toàn codebase. |
| Module nào có duplication hoặc complexity tích lũy lớn? | Toàn codebase, phân nhóm theo module. |
| Nợ cũ đang giảm hay tăng qua các release? | Xu hướng toàn codebase với baseline và cấu hình nhất quán. |

Không nên so sánh trực tiếp hai tỷ lệ có mẫu số khác nhau. Một repository có overall coverage 61% và new-code coverage 88% có thể đang cải thiện phần mới, nhưng vẫn còn nhiều test debt cũ. Báo cáo cần cho thấy cả hai để người đọc không hiểu nhầm rằng nợ cũ đã được giải quyết.

## 8. Trình bày xu hướng theo thời gian

Một snapshot cho biết trạng thái tại một thời điểm. Xu hướng giúp người đọc biết tình hình đang thay đổi theo hướng nào.

Khi vẽ trend, hãy:

- Dùng khoảng thời gian và nhịp tổng hợp nhất quán.
- Giữ nguyên định nghĩa metric, baseline và source scope trong chuỗi so sánh.
- Đánh dấu thời điểm nâng analyzer, thay profile, thay ngưỡng hoặc thay baseline.
- Hiển thị cả giá trị tuyệt đối và tỷ lệ khi cần.
- Không trộn dữ liệu PR, release và full scan thành một chuỗi nếu phạm vi khác nhau.
- Giải thích những thay đổi lớn bằng release, migration, incident hoặc thay đổi quy trình.

Ví dụ, số findings giảm sau khi đổi analyzer version có thể do rule thay đổi hoặc exclusion rộng hơn, không nhất thiết do code tốt lên. Báo cáo nên ghi chú thay đổi cấu hình để người đọc diễn giải đúng.

### Metric tăng/giảm cần có ngữ cảnh

- Coverage tăng có thể do test tốt hơn, nhưng cũng có thể do loại bớt source khỏi mẫu số.
- Duplication giảm có thể do refactor, nhưng cũng có thể do generated code được loại khỏi phạm vi.
- Complexity giảm có thể do tách hàm, nhưng cần xem liệu logic có bị chuyển sang nơi khác.
- Finding count giảm có thể do sửa lỗi, suppression hoặc thay đổi rule.
- Pipeline nhanh hơn có thể do tối ưu cache, nhưng cũng có thể do bỏ qua test.

Đừng chỉ tô xanh một metric tăng hoặc tô đỏ một metric giảm. Hãy ghi rõ hướng tốt/xấu theo định nghĩa và bằng chứng liên quan.

## 9. Thiết kế báo cáo PR cho developer và reviewer

PR report cần trả lời nhanh liệu thay đổi hiện tại có đạt yêu cầu và developer cần làm gì tiếp.

### Nội dung đề xuất

1. **Revision:** PR number, source/target branch, commit SHA và thời điểm phân tích.
2. **Overall status:** pass, fail, error, pending hoặc skipped với lý do.
3. **Blocking conditions:** điều kiện nào không đạt, giá trị hiện tại và ngưỡng.
4. **New findings:** số lượng theo severity/category và link đến vị trí.
5. **Tests:** test suite đã chạy, pass/fail/skipped và link report.
6. **Coverage:** loại metric, giá trị mã mới, baseline và exclusions.
7. **Advisory:** cảnh báo cần review nhưng không chặn merge.
8. **Next action:** owner hoặc bước sửa tiếp theo.

### Mẫu PR summary

```text
PR Quality Summary
Repository: orders-service
PR: #248  |  Commit: 9f2a...  |  Target: main
Analysis: 2026-12-13 14:20 UTC

Overall: FAIL

Blocking conditions
- New critical vulnerability: 1 (see finding SEC-104)
- New-code branch coverage: 78% (target: 80%)

Tests
- Unit tests: 246 passed, 0 failed
- Integration tests: 38 passed, 0 failed

Quality metrics
- New-code branch coverage: 78%
- New duplicated lines: 2.1%
- New high-severity maintainability issues: 0

Advisory
- 1 function exceeds the team's complexity guideline

Next actions
- Fix SEC-104 and add a regression test for the affected path.
- Add tests for the uncovered branch in PricingPolicy.

Reports: [analysis link] [test report] [coverage details]
```

Đây là mẫu giả định. Giá trị, tên rule và trạng thái trong báo cáo thật phải lấy từ CI report; không sao chép số liệu mẫu vào quyết định thực tế.

### Không biến PR summary thành bản sao toàn bộ scanner log

Chỉ hiển thị những finding có liên quan đến PR và điều kiện gate. Finding cũ hoặc advisory có thể được liên kết đến dashboard toàn repository. Nếu một finding có vị trí chính xác, dùng annotation; nếu metric tổng hợp không có dòng cụ thể, dùng summary/report thay vì tạo inline comment giả.

## 10. Thiết kế báo cáo cho team và tech lead

Team report nên giúp xác định nơi đầu tư cải tiến trong sprint hoặc chu kỳ gần.

Thông tin hữu ích:

- Findings mới theo module, severity và owner.
- Finding cũ chưa xử lý theo tuổi và mức rủi ro.
- Hotspot kết hợp change frequency, churn, bug history và complexity.
- Duplication ở các module thường xuyên thay đổi.
- Coverage của mã mới và vùng nghiệp vụ quan trọng.
- Technical debt items, principal/interest ước lượng và trạng thái remediation.
- Thời gian triage/remediation, số finding quá hạn và tỷ lệ reopen.
- Các vấn đề pipeline gây chậm feedback hoặc flaky test.

### Câu hỏi cần trả lời

- Module nào tạo nhiều finding mới trong kỳ?
- Có khoản nợ nào thường xuyên cản trở feature work?
- Finding nào lặp lại do cùng một nguyên nhân gốc?
- Nợ nào có interest cao hoặc ảnh hưởng nghiệp vụ lớn?
- PR nào cần hỗ trợ từ nhóm khác?
- Việc cải tiến ở kỳ trước có làm giảm bug, review time hoặc change friction không?

Không nên chỉ xếp hạng module theo số lượng findings. Hãy kết hợp với số file, LOC, tần suất thay đổi, business criticality và chất lượng dữ liệu để tránh so sánh lệch giữa module lớn và nhỏ.

## 11. Thiết kế báo cáo điều hành

Người quản lý cần hiểu tác động đến delivery, rủi ro và nguồn lực. Họ thường không cần raw finding ở từng dòng, nhưng cần có thể truy cập bằng chứng khi cần.

Một báo cáo điều hành có thể gồm:

- **Release/portfolio risk:** số release hoặc service có điều kiện blocking chưa giải quyết.
- **New-code health:** xu hướng issue nghiêm trọng mới, coverage và gate pass/fail.
- **Legacy debt:** hotspot hoặc debt item có impact cao và đang quá hạn.
- **Delivery friction:** thời gian CI, thời gian chờ feedback, flaky test và remediation lead time.
- **Trend:** thay đổi theo tháng/quý, có ghi chú baseline và policy changes.
- **Decisions needed:** nguồn lực, owner, deadline hoặc quyết định chấp nhận rủi ro.

### Báo cáo điều hành không nên

- Đưa hàng trăm finding vào trang đầu.
- Dùng một “quality score” duy nhất mà không giải thích thành phần.
- So sánh các team bằng số finding tuyệt đối mà không xét quy mô và scope.
- Che giấu uncertainty, report lỗi hoặc dữ liệu cũ.
- Dùng số liệu kỹ thuật để kết luận năng suất cá nhân.

Mục tiêu là giúp quản lý ra quyết định về rủi ro và đầu tư, không biến metric thành bảng xếp hạng con người.

## 12. Thiết kế release readiness report

Trước release, người chịu trách nhiệm cần biết các điều kiện bắt buộc đã đạt chưa và rủi ro nào còn được chấp nhận.

| Phần | Nội dung |
|---|---|
| **Release identity** | Version, commit/tag, nhánh, thời điểm và artifact. |
| **Required checks** | Build, tests, security scans, quality gate và compatibility checks. |
| **Blocking findings** | Finding chưa xử lý, mức rủi ro, owner và quyết định. |
| **Quality metrics** | Coverage, duplication, complexity theo scope đã định nghĩa. |
| **Known limitations** | Test chưa chạy, component không được phân tích, dữ liệu chưa đủ. |
| **Accepted risks** | Lý do, biện pháp giảm thiểu, approver và thời hạn review. |
| **Go/no-go decision** | Quyết định, người phê duyệt và bằng chứng hỗ trợ. |

Một release report phải phân biệt “đã đạt gate” với “được phép phát hành theo ngoại lệ”. Nếu có accepted risk, không nên hiển thị như một pass hoàn toàn; hãy ghi rõ rủi ro còn lại và người chịu trách nhiệm.

## 13. Trình bày trạng thái và màu sắc có ý nghĩa

Màu sắc và biểu tượng giúp quét nhanh nhưng không thay thế nhãn và giải thích.

Gợi ý:

- Dùng trạng thái rõ ràng như `PASS`, `FAIL`, `ERROR`, `PENDING` hoặc `ACCEPTED RISK`.
- Luôn kèm nội dung giải thích điều kiện nào làm trạng thái đó xuất hiện.
- Không dùng cùng màu cho trạng thái fail và trạng thái chưa có dữ liệu.
- Không dùng màu duy nhất để truyền ý nghĩa; thêm text/icon để hỗ trợ accessibility.
- Đặt ngưỡng và đơn vị cạnh metric, không bắt người đọc tìm trong tài liệu khác.
- Dùng màu nhất quán giữa PR summary, dashboard và release report.

Trạng thái error khác fail: error nghĩa là chưa có kết quả đáng tin cậy do hệ thống không hoàn tất; fail nghĩa là đã đánh giá và không đạt điều kiện. Unknown hoặc stale data cũng cần được thể hiện rõ.

## 14. Biểu đồ và cách trình bày dữ liệu

Chọn dạng biểu đồ theo câu hỏi, không theo sở thích của người tạo dashboard.

| Câu hỏi | Cách trình bày phù hợp | Tránh |
|---|---|---|
| Xu hướng theo thời gian? | Line chart với baseline, chú thích thay đổi policy. | Nối các điểm thuộc phạm vi khác nhau mà không ghi chú. |
| Phân bố theo severity/module? | Bar chart hoặc bảng có sort/filter. | Pie chart quá nhiều lát nhỏ. |
| Module nào cần chú ý? | Bảng hotspot có impact, change frequency và owner. | Xếp hạng chỉ theo một metric. |
| Gate fail vì điều kiện nào? | Danh sách điều kiện với actual value, threshold và link. | Một gauge tổng thể không giải thích nguyên nhân. |
| Issue đang ở trạng thái nào? | Stacked bar hoặc bảng theo trạng thái/tuổi. | Tổng số issue không phân biệt open, accepted risk và resolved. |
| So sánh mã mới và overall? | Hai cột/series riêng với mẫu số được ghi rõ. | Gộp thành một phần trăm duy nhất. |

### Bảng thường tốt hơn biểu đồ

Khi người đọc cần tìm module, owner, rule ID hoặc action, bảng có thể hữu ích hơn biểu đồ. Cho phép sort/filter theo severity, age, module và owner; cung cấp link đến finding gốc. Không nên dùng biểu đồ để che chi tiết cần thiết cho remediation.

## 15. Chất lượng và độ mới của dữ liệu báo cáo

Một báo cáo đẹp nhưng dữ liệu sai hoặc cũ có thể dẫn đến quyết định tệ hơn không có báo cáo.

Mỗi report nên ghi:

- Thời điểm cập nhật cuối và trạng thái đồng bộ.
- Commit SHA, branch, PR hoặc release được phân tích.
- Analysis ID/run ID và tool/analyzer version.
- Quality profile/policy version.
- Baseline và source scope.
- Số module/file đã phân tích và các phạm vi bị loại trừ.
- Report bắt buộc nào bị thiếu hoặc không hoàn tất.
- Các giới hạn đã biết của dữ liệu.

### Xử lý dữ liệu thiếu hoặc lỗi

- Không thay metric thiếu bằng 0 nếu 0 có nghĩa là không có finding.
- Không coi report scanner rỗng là pass nếu chưa xác minh source scope.
- Không dùng coverage report cũ cho commit mới.
- Không trộn kết quả từ nhiều SHA vào cùng một snapshot.
- Ghi trạng thái error/unknown khi analyzer hoặc dịch vụ không hoàn tất.
- Nếu phải dùng dữ liệu gần nhất, hiển thị rõ tuổi dữ liệu và lý do.

### Kiểm tra tính nhất quán

Trước khi công bố, kiểm tra report có cùng revision, cùng phạm vi và cùng định nghĩa metric hay không. Với dashboard xu hướng, lưu lại thay đổi analyzer, profile, baseline và exclusions để giải thích bước nhảy bất thường.

## 16. Từ metric đến hành động

Metric chỉ hữu ích khi dẫn đến một quyết định hoặc câu hỏi có thể điều tra.

Ví dụ:

| Quan sát | Câu hỏi tiếp theo | Hành động có thể phù hợp |
|---|---|---|
| New-code coverage giảm | Module nào có nhánh mới chưa được test? | Bổ sung test cho luồng rủi ro; xem lại test scope. |
| Duplication tăng ở hotspot | Các đoạn clone có cùng ý nghĩa nghiệp vụ không? | Xác minh và refactor có test bảo vệ nếu phù hợp. |
| Complexity cao và bug fix lặp lại | Có nguyên nhân gốc ở trách nhiệm hoặc dependency không? | Tạo debt item, tách logic và bổ sung regression tests. |
| Critical finding mới | Đường thực thi và phạm vi ảnh hưởng là gì? | Triage khẩn cấp, containment và remediation. |
| CI duration tăng | Bước nào chậm hoặc retry nhiều? | Tối ưu task graph, cache hoặc runner sau khi xác minh. |
| Nhiều finding quá hạn | Thiếu owner, effort hay quyết định ưu tiên? | Escalation, chia nhỏ remediation hoặc xem lại capacity. |

Báo cáo nên có owner hoặc nơi tiếp nhận hành động. Một biểu đồ cho thấy duplication tăng nhưng không có module, owner hoặc link đến clone groups thường chỉ tạo nhận thức mà không thúc đẩy cải tiến.

## 17. Tránh điểm chất lượng tổng hợp gây hiểu nhầm

Một số dashboard tạo một điểm số chung bằng cách cộng hoặc lấy trung bình coverage, issue, duplication và complexity. Cách này dễ hiểu nhưng có rủi ro lớn: một metric tốt có thể bù cho một rủi ro nghiêm trọng.

Ví dụ, coverage cao không thể bù cho một vulnerability critical. Duplication thấp không chứng minh API an toàn. Complexity thấp không chứng minh dữ liệu được bảo vệ.

Nếu tổ chức vẫn cần một chỉ số tổng hợp:

- Công bố công thức, trọng số và giới hạn.
- Giữ các điều kiện bắt buộc riêng, không cho phép bù trừ.
- Hiển thị các thành phần và trend, không chỉ một số cuối.
- Không dùng điểm đó để xếp hạng cá nhân hoặc team khi quy mô/scope khác nhau.
- Kiểm tra xem thay đổi điểm có tương ứng với cải thiện thực tế không.

Thông thường, một bảng điều khiển gồm một số chỉ số riêng và trạng thái gate rõ ràng sẽ đáng tin cậy hơn một điểm tổng hợp duy nhất.

## 18. Ví dụ xuyên suốt: báo cáo chất lượng cho một release

Một nhóm chuẩn bị phát hành `orders-service 4.2.0`. Các báo cáo từ CI cho thấy:

- Build và unit/integration tests đều pass trên release candidate SHA.
- Không có vulnerability blocking mới.
- Một finding high cũ vẫn tồn tại trong module legacy và có accepted-risk record còn hiệu lực.
- New-code branch coverage đạt mục tiêu 82%; overall line coverage là 64%.
- Duplication trong mã mới giảm nhẹ; duplication toàn codebase vẫn cao ở module legacy.
- Pipeline có một job flaky được retry thành công, nhưng tỷ lệ flaky trong tháng đang tăng.

### Góc nhìn cho release owner

Trạng thái: các required checks đã đạt; có một accepted risk cũ cần được ghi trong quyết định release. Release owner xem approver, biện pháp giảm thiểu và ngày review của ngoại lệ trước khi quyết định.

### Góc nhìn cho tech lead

Ưu tiên tiếp theo: lập debt item cho module legacy, xem xét hotspot duplication và xác định vì sao job flaky tăng. Coverage mã mới đạt mục tiêu, nhưng overall coverage thấp cho thấy vẫn còn test debt tích lũy.

### Góc nhìn cho developer/reviewer

PR report chỉ hiển thị findings mới, test result, coverage mã mới và các điều kiện gate. Người xử lý module legacy mở dashboard chi tiết để xem finding cũ và lịch sử.

Một bộ dữ liệu được trình bày theo ba góc nhìn giúp mỗi người đưa ra quyết định phù hợp mà không cần tạo ba hệ thống số liệu mâu thuẫn.

## 19. Mẫu cấu trúc báo cáo chất lượng

Một báo cáo team hoặc release có thể dùng cấu trúc sau:

```markdown
# Quality Report — <project / release>

## 1. Decision summary
- Overall status:
- Main risks:
- Decisions required:
- Data freshness / analyzed revision:

## 2. Scope and method
- Repositories / modules:
- Commit, branch or release:
- New-code baseline:
- Analyzer and profile versions:
- Exclusions / limitations:

## 3. Quality gate and required checks
- Pass / fail / error / accepted risk:
- Failed or waived conditions:
- Owners and due dates:

## 4. New-code health
- New findings by severity:
- New-code coverage:
- New duplication / complexity:

## 5. Overall codebase and technical debt
- Open findings and age:
- Hotspots:
- Principal / interest estimates:
- Remediation progress:

## 6. Delivery and pipeline health
- CI duration:
- Failure / retry / flaky test trends:
- Time to triage / remediate:

## 7. Actions and decisions
- Action:
- Owner:
- Priority:
- Due date:
- Acceptance criteria:

## 8. Evidence links
- Analysis reports:
- Test / coverage reports:
- Findings / PRs / incidents:
```

Đây là cấu trúc gợi ý. PR summary có thể ngắn hơn nhiều; báo cáo điều hành có thể đưa phần decision summary và risk trend lên đầu. Giữ nguyên nguồn dữ liệu và định nghĩa metric để các góc nhìn có thể đối chiếu.

## 20. Bảo mật và quyền truy cập báo cáo

Quality report có thể chứa tên module nội bộ, cấu trúc dependency, đường dẫn source, vulnerability details, thông tin vận hành hoặc dữ liệu về hệ thống production. Không phải người đọc nào cũng cần quyền xem tất cả chi tiết.

Hãy áp dụng:

- Quyền truy cập theo vai trò và nhu cầu công việc.
- Báo cáo điều hành dùng thông tin tổng hợp; chi tiết bảo mật chỉ chia sẻ cho nhóm được phép.
- Không đưa secret, token, dữ liệu cá nhân hoặc payload nhạy cảm vào report.
- Link đến hệ thống gốc có kiểm soát truy cập thay vì sao chép toàn bộ log.
- Quy định retention và xóa report theo chính sách tổ chức.
- Ghi audit cho thay đổi accepted risk, gate override và quyền truy cập nhạy cảm khi cần.
- Cẩn thận khi chia sẻ report trong PR công khai hoặc fork không tin cậy.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một dashboard cho mọi người đọc. | Developer thiếu chi tiết; quản lý bị quá tải raw findings. | Thiết kế các góc nhìn theo quyết định. |
| Bắt đầu từ tất cả metric công cụ xuất ra. | Báo cáo dài nhưng không có hành động rõ. | Bắt đầu từ câu hỏi và quyết định của người đọc. |
| Chỉ hiển thị phần trăm mà không có định nghĩa. | Người đọc so sánh sai scope hoặc mẫu số. | Ghi loại metric, baseline, scope và nguồn. |
| Gộp new code và overall code. | Nợ cũ bị che hoặc PR mới bị đánh giá không công bằng. | Hiển thị hai phạm vi riêng. |
| Dùng một quality score duy nhất. | Metric tốt bù cho rủi ro nghiêm trọng. | Hiển thị điều kiện bắt buộc và metric thành phần. |
| So sánh team bằng số finding tuyệt đối. | Team lớn hoặc repository rộng bị bất lợi. | Chuẩn hóa theo scope và xem xét bối cảnh. |
| Không hiển thị thời điểm và commit. | Người đọc dùng report cũ để ra quyết định mới. | Gắn SHA, analysis ID và freshness. |
| Xem metric giảm là chất lượng tốt lên. | Thay đổi exclusions hoặc analyzer có thể tạo xu hướng giả. | Ghi chú thay đổi cấu hình và xác minh bằng chứng. |
| Không có owner hoặc next action. | Báo cáo chỉ tạo nhận thức, không thay đổi kết quả. | Gắn finding/debt item với owner và tiêu chí hoàn tất. |
| Chia sẻ chi tiết nhạy cảm quá rộng. | Lộ thông tin về source, vulnerability hoặc hệ thống. | Phân quyền và liên kết đến nguồn có kiểm soát. |

## 22. Checklist thiết kế báo cáo theo người đọc

### Người đọc và quyết định

- [ ] Đã xác định rõ người đọc chính và quyết định họ cần đưa ra.
- [ ] Báo cáo có mức tổng quan phù hợp và không đưa raw findings lên mọi góc nhìn.
- [ ] Có liên kết từ summary đến bằng chứng chi tiết.
- [ ] Nhịp cập nhật phù hợp với tốc độ thay đổi và mức rủi ro.

### Metric và ngữ cảnh

- [ ] Mỗi metric có định nghĩa, đơn vị, scope và baseline.
- [ ] New-code và overall metrics được trình bày riêng.
- [ ] Có thời điểm cập nhật, commit SHA, analysis ID và tool/profile version.
- [ ] Ngưỡng và trạng thái pass/fail/error/unknown được giải thích.
- [ ] Thay đổi analyzer, profile, exclusion hoặc baseline được chú thích trong trend.
- [ ] Không dùng điểm tổng hợp để che rủi ro bắt buộc.

### Hành động và quản trị

- [ ] Findings và debt items có owner hoặc nhóm tiếp nhận.
- [ ] Báo cáo nêu next action, priority và thời hạn khi cần.
- [ ] Accepted risks và ngoại lệ có approver, mitigation và review date.
- [ ] Dữ liệu thiếu hoặc stale được đánh dấu rõ, không thay bằng giá trị gây hiểu nhầm.
- [ ] Quyền truy cập, dữ liệu nhạy cảm và retention được quản lý.
- [ ] Có cách đánh giá xem báo cáo có giúp quyết định và cải thiện kết quả hay không.

Báo cáo chất lượng hiệu quả không phải là báo cáo có nhiều metric nhất. Nó là báo cáo giúp đúng người hiểu đúng tình hình, thấy được bằng chứng và đưa ra quyết định tiếp theo. Khi thiết kế từ người đọc, tách rõ mã mới với toàn codebase, giải thích định nghĩa và độ mới của dữ liệu, đồng thời gắn kết quả với owner và hành động, continuous inspection trở thành một phần của quy trình cải tiến thay vì chỉ là nguồn tạo dashboard.
