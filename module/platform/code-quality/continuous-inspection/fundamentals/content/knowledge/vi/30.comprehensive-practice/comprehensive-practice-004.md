# Thiết lập hồ sơ quy tắc và cổng chất lượng theo mục tiêu đã chọn

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Một hệ thống inspection chỉ hữu ích khi các quy tắc và ngưỡng phản ánh mục tiêu chất lượng cụ thể của dự án. Bật càng nhiều rule hoặc đặt ngưỡng càng cao không tự động tạo ra chất lượng tốt hơn; policy cần tập trung vào rủi ro, đặc điểm codebase, khả năng đo lường và cách nhóm sẽ xử lý kết quả.

Bài thực hành này hướng dẫn đi từ mục tiêu đã chọn đến một **Quality Profile** và **Quality Gate** có thể vận hành. Người học sẽ xác định mục tiêu, chọn rule, phân loại mức độ, chọn phạm vi New Code hoặc Overall Code, đặt ngưỡng có căn cứ, kiểm tra dữ liệu đầu vào, hiệu chỉnh trên một số dự án đại diện và tích hợp kết quả vào PR/CI. Bài cũng chỉ ra cách quản lý ngoại lệ, theo dõi hiệu quả và cập nhật policy mà không làm mất tính nhất quán.

Quality Profile và Quality Gate có vai trò khác nhau. Profile xác định scanner cần kiểm tra điều gì và cách từng rule hoạt động. Gate xác định kết quả phân tích nào được xem là đạt hoặc không đạt theo metric và điều kiện đã thống nhất. Một gate tốt không thể bù cho profile thiếu rule phù hợp; một profile tốt cũng không thể kiểm soát merge nếu gate và CI không thực thi kết quả.

## 1. Bài toán thực hành và kết quả cần đạt

Giả sử nhóm phát triển một dịch vụ thanh toán có các module domain, application và API. Dịch vụ được cập nhật thường xuyên qua PR. Nhóm muốn:
- Phát hiện bug và lỗ hổng bảo mật có mức rủi ro cao trước khi merge.
- Không đưa thêm code smell nghiêm trọng vào phần mã mới.
- Bảo đảm phần code mới có test coverage phù hợp.
- Hạn chế duplication mới.
- Theo dõi complexity ở các điểm nóng thường xuyên thay đổi.
- Giữ backlog issue cũ có thể quản lý mà không chặn mọi PR vì các vấn đề tồn tại từ trước.

Kết quả cuối bài thực hành là một bộ policy gồm:

1. Mục tiêu chất lượng có thể đo và có owner.
2. Quality Profile phù hợp với ngôn ngữ, framework và loại ứng dụng.
3. Quality Gate phân biệt điều kiện bắt buộc, điều kiện New Code và metric theo dõi.
4. Định nghĩa baseline và source scope rõ ràng.
5. Quy tắc xử lý dữ liệu thiếu, ngoại lệ và false positive.
6. Quy trình chạy thử, hiệu chỉnh, phê duyệt và rollout.
7. Bằng chứng CI cho thấy gate được đánh giá trên đúng commit và report.

### 1.1. Phân biệt ba câu hỏi thiết kế

| Câu hỏi | Thành phần trả lời | Ví dụ |
|---|---|---|
| Scanner cần phát hiện vấn đề gì? | Quality Profile | Bug, vulnerability, code smell, rule complexity |
| Kết quả nào được xem là đạt? | Quality Gate | Không có issue nghiêm trọng mới, coverage đạt ngưỡng |
| Kiểm soát được thực thi ở đâu? | CI/branch policy | PR check bắt buộc trước khi merge |

Không nên gom ba câu hỏi thành một file cấu hình duy nhất nếu công cụ và quy trình quản trị chúng khác nhau. Cần giữ liên kết giữa profile, gate và required check để có thể truy vết.

### 1.2. Điều kiện hoàn thành

Một policy được xem là sẵn sàng khi:
- Mục tiêu có ý nghĩa với sản phẩm và có thể đo.
- Rule được chọn có lý do, không chỉ bật theo số lượng.
- Gate chỉ dùng metric có định nghĩa và dữ liệu đáng tin cậy.
- Ngưỡng có căn cứ từ baseline, rủi ro hoặc cam kết nội bộ.
- New Code được xác định nhất quán với workflow.
- Các project/module cần thiết đã nằm trong scope.
- Kết quả đã được thử trên dữ liệu đại diện.
- CI chặn đúng trường hợp Failed hoặc thiếu kết quả bắt buộc.
- Ngoại lệ có owner, lý do và thời hạn.
- Nhóm biết cách xem report và xử lý finding.

## 2. Chuyển mục tiêu chất lượng thành tiêu chí đo

Bắt đầu bằng mục tiêu của sản phẩm và rủi ro của codebase. Tránh bắt đầu bằng việc chọn một ngưỡng coverage hoặc bật tất cả rule mặc định.

### 2.1. Viết mục tiêu theo hành vi mong muốn

Ví dụ mục tiêu chưa đủ rõ:
- Code phải sạch.
- Coverage phải cao.
- Không có bug.
- Complexity phải thấp.

Có thể chuyển thành mục tiêu rõ hơn:
- Không merge PR nếu analysis phát hiện vulnerability mới thuộc mức nghiêm trọng theo policy.
- Không đưa thêm bug hoặc code smell thuộc nhóm blocker vào New Code.
- Coverage của New Code đạt mức tối thiểu đã hiệu chỉnh trên các module có test scope phù hợp.
- Duplication mới không vượt ngưỡng cho phép trong source scope.
- Các hàm complexity cao trong module thanh toán phải có owner và kế hoạch xử lý.
- Mọi PR phải có analysis hoàn tất và kết quả gate gắn với head commit hiện tại.

Mục tiêu nên mô tả hành vi, phạm vi, cách đo và người chịu trách nhiệm.

### 2.2. Lập ma trận mục tiêu và bằng chứng

| Mục tiêu | Bằng chứng | Phạm vi | Hành động khi không đạt |
|---|---|---|---|
| Ngăn vulnerability mới nghiêm trọng | Finding theo security category/severity | New Code | Chặn merge, review và sửa |
| Ngăn bug mới nghiêm trọng | Bug findings | New Code | Sửa trước merge |
| Kiểm soát maintainability | Code smell theo rule và severity | New Code | Sửa hoặc tạo exception được duyệt |
| Bảo đảm test cho thay đổi | New Code coverage | New Code | Bổ sung test |
| Hạn chế copy/paste mới | Duplication metric | New Code | Refactor phần lặp |
| Kiểm soát độ phức tạp | Complexity rule/metric | New Code và hotspot | Review hoặc chia nhỏ |
| Giảm nợ kỹ thuật | Issue inventory, aging, Overall metrics | Overall Code | Backlog remediation |

Không phải mọi mục tiêu đều nên trở thành điều kiện chặn PR. Một số metric như complexity hoặc Overall coverage có thể phù hợp hơn với dashboard và remediation plan, đặc biệt khi định nghĩa metric khác nhau giữa analyzer.

### 2.3. Chọn metric có thể hành động

Một metric tốt cần:
- Có định nghĩa rõ ràng.
- Có source scope xác định.
- Có report đầu vào đáng tin.
- Có owner có thể tác động.
- Có hành động tiếp theo khi thay đổi.
- Có thể so sánh qua thời gian trong điều kiện tương đương.

Nếu metric không có dữ liệu, chưa có denominator hợp lệ hoặc không áp dụng cho project, hãy biểu diễn đúng trạng thái đó. Không tự thay Missing hoặc Unknown bằng 0.

### 2.4. Chọn mức ưu tiên theo rủi ro

Có thể xếp mục tiêu theo ba lớp:

- **Bắt buộc:** security, reliability hoặc policy có tác động lớn; cần điều kiện merge rõ.
- **Chất lượng New Code:** coverage, duplication và maintainability của phần thay đổi.
- **Cải tiến dài hạn:** Overall coverage, debt ratio, complexity hotspots và issue aging.

Cách chia này giúp PR gate phản hồi nhanh và tập trung, trong khi dashboard vẫn theo dõi sức khỏe codebase.

## 3. Xác định phạm vi trước khi chọn rule và gate

Rule và metric chỉ có ý nghĩa khi scanner phân tích đúng code. Trước khi cấu hình, hãy xác định project, module, source roots, test roots và exclusions.

### 3.1. Xác định project và module

Ghi lại:
- Repository/project key.
- Ngôn ngữ và analyzer.
- Build tool.
- Module/subproject.
- Source directories.
- Test directories.
- Generated code và vendor code.
- Quan hệ giữa module.
- Owner của từng module.

Với multi-module, quyết định gate ở cấp module hay project. Không lấy report của một vài module rồi gọi là Overall project.

### 3.2. Chọn New Code hay Overall Code

**New Code** giúp đánh giá phần mới theo baseline được công cụ xác định, ví dụ PR diff, target branch, release reference hoặc khoảng thời gian. Đây thường là phạm vi phù hợp để ngăn PR đưa thêm vấn đề.

**Overall Code** phản ánh toàn bộ source scope hiện tại. Nó hữu ích để theo dõi nợ kỹ thuật, nhưng có thể chứa issue tồn tại từ trước.

| Metric | New Code gate | Overall tracking |
|---|---|---|
| Issue mới | Thường phù hợp | Có thể theo dõi tổng backlog |
| Coverage | Thường phù hợp nếu report và baseline đúng | Theo dõi xu hướng theo project/module |
| Duplication | Có thể kiểm soát phần mới | Theo dõi hotspot lâu dài |
| Complexity | Rule mới có thể chặn; hotspot tổng thường theo dõi | Phân tích và ưu tiên refactor |
| Issue aging | Không phải điều kiện chính của PR | Phù hợp cho backlog |

### 3.3. Chốt baseline

Ghi rõ:
- Baseline type.
- Target/reference branch hoặc commit.
- Merge base policy.
- Release version nếu dùng previous version.
- Ngày hiệu lực.
- Cách cập nhật baseline.

Nếu PR analysis dùng sai target branch hoặc checkout thiếu SCM history, New Code có thể bị phân loại sai. Không đổi baseline chỉ để gate Passed.

### 3.4. Quản lý exclusions

Exclusions có thể cần cho generated code hoặc vendor code, nhưng chúng làm thay đổi metric. Mỗi exclusion cần:
- Pattern hẹp.
- Lý do.
- Module áp dụng.
- Owner.
- Người review.
- Ngày xem xét lại.

Không loại source chỉ vì coverage thấp hoặc duplication cao. Trước khi gate, xác nhận exclusions không che mã viết tay thuộc trách nhiệm nhóm.

## 4. Thiết kế Quality Profile

Quality Profile là bộ rule áp dụng cho một ngôn ngữ hoặc analyzer. Profile quyết định scanner tìm loại vấn đề nào, với tham số nào và mức phân loại ra sao.

### 4.1. Chọn profile nền phù hợp

Bắt đầu từ profile được tổ chức hoặc nền tảng khuyến nghị cho ngôn ngữ. Sau đó:
1. Kiểm tra rule đang bật và tắt.
2. Đối chiếu với framework và coding standards.
3. Xác định rule có nhiều false positive.
4. Bổ sung rule đặc thù sản phẩm.
5. Ghi lại profile version.
6. Thử trên module đại diện.

Không tạo profile riêng cho mỗi repository nếu chúng có cùng công nghệ và yêu cầu. Profile dùng chung giúp chuẩn hóa, còn project-specific differences nên được kiểm soát có chủ đích.

### 4.2. Phân nhóm rule theo mục tiêu

| Nhóm rule | Mục tiêu | Ví dụ loại vấn đề |
|---|---|---|
| Correctness/Bug | Phát hiện hành vi sai | Null handling, logic lỗi, resource misuse |
| Security | Giảm điểm yếu bảo mật | Injection, hardcoded credential, unsafe API |
| Reliability | Giảm lỗi runtime | Exception handling, resource lifecycle |
| Maintainability | Dễ đọc và sửa | Code smell, naming, dead code |
| Complexity | Giảm logic khó kiểm soát | Cognitive/cyclomatic complexity |
| Duplication | Hạn chế logic lặp | Duplicated blocks |
| Testing support | Hỗ trợ kiểm soát test | Rule liên quan test code nếu có |

Tên category và rule cụ thể phụ thuộc scanner. Cần giữ ID rule gốc trong tài liệu policy để tránh nhầm khi tên hiển thị thay đổi.

### 4.3. Chọn rule theo giá trị, không theo số lượng

Với từng rule, hỏi:
- Rule phát hiện rủi ro nào?
- Có áp dụng cho ngôn ngữ/framework hiện tại không?
- Finding có thể xác minh và sửa được không?
- Có false positive thường gặp không?
- Có trùng với kiểm soát khác không?
- Có owner xử lý không?
- Có phù hợp làm điều kiện chặn PR không?

Một rule ít finding nhưng phát hiện lỗi nghiêm trọng có thể quan trọng hơn nhiều rule tạo cảnh báo nhiễu.

### 4.4. Severity và impact

Severity giúp ưu tiên nhưng không phải lúc nào cũng phản ánh đầy đủ rủi ro nghiệp vụ. Cần phân biệt:
- Severity do analyzer cung cấp.
- Impact hoặc likelihood theo taxonomy của nền tảng.
- Mức ưu tiên do tổ chức đặt.
- Quyết định chặn merge.

Không tự ánh xạ mọi severity thành cùng một hành động. Ví dụ, một security hotspot có thể yêu cầu review chuyên môn thay vì tự động được coi là vulnerability đã xác nhận.

### 4.5. Rule parameters

Một rule có thể có tham số như:
- Maximum complexity.
- Maximum nesting depth.
- Minimum naming length.
- Allowed exception patterns.
- Maximum method length.

Giá trị tham số cần căn cứ vào ngôn ngữ, style và codebase. Tránh đặt ngưỡng quá thấp khiến rule tạo noise hoặc quá cao khiến rule không còn tác dụng.

### 4.6. Tắt rule và ngoại lệ

Chỉ tắt rule khi:
- Không áp dụng cho loại project.
- Rule bị thay thế hoặc trùng với kiểm soát khác.
- Có bằng chứng false positive có tính hệ thống.
- Có quyết định được owner phê duyệt.

Ghi:
- Rule ID.
- Phạm vi.
- Lý do.
- Người phê duyệt.
- Ngày xem xét lại.
- Rule hoặc kiểm soát thay thế nếu có.

Không tắt rule chỉ vì backlog hiện tại lớn. Với legacy code, có thể giữ rule hoạt động và đánh giá finding mới theo New Code.

### 4.7. Profile nên có version và owner

Mỗi profile nên có:
- Tên và ngôn ngữ.
- Version hoặc immutable identifier.
- Owner.
- Danh sách rule và parameters.
- Rule bắt buộc.
- Rule tùy chọn.
- Change history.
- Project sử dụng profile.
- Quy trình rollout và rollback.

## 5. Thiết kế Quality Gate

Quality Gate là tập điều kiện đánh giá metric của một analysis. Gate cần trả lời rõ kết quả nào cho phép merge, kết quả nào chặn merge và trạng thái nào chưa đủ dữ liệu để đánh giá.

### 5.1. Tách điều kiện chất lượng khỏi điều kiện sẵn sàng dữ liệu

Có hai lớp:

- **Data readiness:** analysis hoàn tất, report bắt buộc có mặt, đúng revision và đúng scope.
- **Quality conditions:** metric đo được có đạt ngưỡng hay không.

Nếu coverage report thiếu, gate không nên Passed. Nhưng trạng thái đó là Missing/Not evaluated, không phải coverage 0%.

### 5.2. Nhóm điều kiện gate

Một gate có thể gồm:

1. Build/test checks bắt buộc.
2. Analysis status hoàn tất.
3. Không có finding mới bị cấm.
4. New Code coverage đạt ngưỡng.
5. New Code duplication không vượt ngưỡng.
6. Security review hoặc hotspot review hoàn tất khi cần.
7. Required reports và metadata hợp lệ.

Chỉ đưa vào gate các điều kiện scanner/CI thực sự có thể đánh giá nhất quán.

### 5.3. Minimum và maximum threshold

Với metric dạng minimum, ví dụ coverage:

\[
Coverage \geq T_{min}
\]

Với metric dạng maximum, ví dụ duplication density:

\[
Duplication \leq T_{max}
\]

Với issue count:

\[
NewCriticalIssues = 0
\]

Đây là cách biểu diễn policy. Cần xác minh công cụ dùng đúng metric, đúng phạm vi và đúng đơn vị. Đặc biệt, complexity có thể là số tuyệt đối, phân bố hoặc số finding theo rule; không nên áp một công thức tỷ lệ chung cho mọi metric.

### 5.4. Không đặt ngưỡng theo cảm tính

Để chọn ngưỡng:
1. Thu thập baseline từ các project/module đại diện.
2. Kiểm tra metric và denominator.
3. Xem phân bố giữa các module.
4. Đánh giá rủi ro khi không đạt.
5. Xác định khả năng cải thiện trong một PR.
6. Thử ngưỡng ở chế độ quan sát.
7. Chốt ngưỡng và ngày hiệu lực.
8. Theo dõi tỷ lệ gate fail và lý do.

Một ngưỡng có thể khác nhau theo loại project nếu policy cho phép và có giải thích. Không nên tạo ngoại lệ tùy tiện cho từng repository.

### 5.5. New Code gate và Overall gate

New Code gate phù hợp để ngăn thay đổi mới làm xấu chất lượng. Overall gate có thể dùng khi tổ chức yêu cầu toàn bộ codebase đạt tiêu chuẩn nhất định, nhưng với legacy code lớn, điều kiện đó có thể chặn mọi thay đổi.

Có thể tách:
- PR gate: điều kiện New Code và required checks.
- Main branch monitoring: Overall metrics và trend.
- Release gate: điều kiện bổ sung trước phát hành.
- Remediation target: mục tiêu giảm backlog theo chu kỳ.

### 5.6. Gate phải xử lý đúng trạng thái

| Trạng thái đầu vào | Kết quả nên có |
|---|---|
| Report đầy đủ, metric đạt | Passed nếu các điều kiện khác đạt |
| Report đầy đủ, metric không đạt | Failed |
| Report bắt buộc bị thiếu | Missing/Not evaluated; pipeline không cho merge theo required policy |
| Analysis đang chạy | Pending |
| Report sai revision hoặc không hợp lệ | Invalid |
| Metric N/A có căn cứ | Xử lý theo policy đã công bố |
| Scanner/hạ tầng lỗi | Error, cần điều tra hoặc retry có giới hạn |

Không chuyển Missing, Pending hoặc Error thành Passed. Cũng không biến một metric đo được bằng 0 thành Missing.

## 6. Chọn ngưỡng coverage, duplication và complexity

### 6.1. Coverage

Coverage đo phần code đủ điều kiện được thực thi bởi test. Trước khi đặt threshold, xác định:
- Line, branch hay condition coverage.
- New Code hay Overall.
- Module hoặc project scope.
- Test suites nào đóng góp execution data.
- Report format và source mapping.
- Denominator.

Ví dụ policy minh họa:
- New Code coverage phải đạt ít nhất 80% cho module backend có test scope đầy đủ.
- Với module không áp dụng, N/A cần được xác minh và ghi lý do.
- Overall coverage được theo dõi theo module, chưa dùng làm điều kiện chặn mọi PR trong giai đoạn đầu.

Không lấy coverage trung bình cộng của các module. Coverage tổng phải dựa trên tổng covered items chia tổng eligible items.

### 6.2. Duplication

Duplication thường đo duplicated blocks/lines hoặc density theo analyzer. Cần hiểu:
- Minimum block size.
- Ngôn ngữ và file được tính.
- Generated code exclusions.
- New Code hay Overall.
- Cách aggregate nhiều module.

Ngưỡng nên tập trung vào duplication mới. Nếu codebase có duplication legacy lớn, theo dõi Overall trend và tạo remediation backlog riêng.

### 6.3. Complexity

Complexity có thể được biểu diễn bằng:
- Cyclomatic complexity của function/method.
- Cognitive complexity.
- Số function vượt ngưỡng.
- Complexity finding count.
- Phân bố theo module.

Hãy chọn metric mà nhóm hiểu và có thể hành động. Một hàm có complexity cao có thể cần review, test bổ sung hoặc refactor; không nhất thiết phải chặn mọi PR chỉ vì một module cũ còn hotspot.

### 6.4. Issue conditions

Với bug, vulnerability và code smell:
- Chọn category.
- Chọn severity/impact.
- Quy định finding nào chặn merge.
- Xác định cách review security hotspot.
- Phân biệt issue mới và issue legacy.
- Ghi exception có thời hạn nếu policy cho phép.

Không dùng một điều kiện chung “không có issue” nếu scanner taxonomy có nhiều loại finding với mức độ khác nhau.

## 7. Ví dụ cấu hình profile và gate

Các đoạn dưới đây là **mô hình policy minh họa**, không phải schema native dùng trực tiếp cho mọi scanner. Khi triển khai, ánh xạ chúng sang UI, API hoặc file cấu hình của nền tảng đang dùng.

### 7.1. Mục tiêu của payment service

- Java service có ba module.
- Security finding nghiêm trọng mới phải bằng 0.
- Bug nghiêm trọng mới phải bằng 0.
- New Code coverage tối thiểu 80%.
- Duplication New Code tối đa 3%.
- Complexity vượt ngưỡng cần được review.
- Overall issue backlog được theo dõi, không chặn PR trong giai đoạn adoption.
- Mọi analysis cần đúng commit và có JaCoCo XML.

### 7.2. Profile policy

~~~yaml
quality_profile:
  name: java-payment-profile
  version: 3
  language: java
  owner: payments-quality-owner
  rule_groups:
    security:
      enabled: true
      mandatory: true
    correctness:
      enabled: true
      mandatory: true
    reliability:
      enabled: true
    maintainability:
      enabled: true
    complexity:
      enabled: true
  parameters:
    complexity_review_threshold: project_calibrated
  exclusions:
    generated_code:
      pattern: "build/generated/**"
      approved: true
~~~

Profile trên minh họa nhóm rule và ownership. Trong sản phẩm thực tế, cần khai báo rule ID, parameters và trạng thái chính xác.

### 7.3. Gate policy

~~~yaml
quality_gate:
  name: payment-new-code-gate
  version: 2
  scope: new_code
  readiness:
    analysis_completed: required
    coverage_report: required
    revision_matches: required
  conditions:
    new_critical_vulnerabilities:
      operator: equals
      value: 0
    new_blocker_bugs:
      operator: equals
      value: 0
    new_code_coverage:
      operator: greater_than_or_equal
      value: 80
    new_duplication_density:
      operator: less_than_or_equal
      value: 3
    complexity_findings:
      action: review_required
  legacy_tracking:
    overall_issue_inventory: monitored
    overall_coverage: trend_only
~~~

Cần xác định chính xác category, severity, metric key và operator mà nền tảng hỗ trợ. Không sao chép nguyên YAML này vào scanner nếu hệ thống không dùng schema đó.

### 7.4. Effective policy

Khi triển khai, tạo một bản effective policy thể hiện:
- Profile ID/version thực tế.
- Gate ID/version thực tế.
- Source scope version.
- Baseline reference.
- Ngưỡng đã resolve.
- Project/branch/commit.
- Required report và trạng thái readiness.

Bản này giúp reviewer xác nhận PR đang được đánh giá theo policy nào.

## 8. Hiệu chỉnh profile và gate trên dữ liệu đại diện

Không nên bật enforcement ngay trên toàn bộ tổ chức khi chưa biết rule và threshold tạo ra bao nhiêu finding.

### 8.1. Chọn project mẫu

Chọn một số project đại diện:
- Project mới, codebase nhỏ.
- Project lâu năm có legacy issues.
- Project nhiều module.
- Project có nhiều test và coverage report ổn định.
- Project có rủi ro nghiệp vụ hoặc bảo mật cao.

Không chỉ thử trên project sạch vì nó không phản ánh noise và khó khăn ở codebase thực tế.

### 8.2. Chạy baseline analysis

Trên mỗi project mẫu:
1. Chọn commit ổn định.
2. Xác minh source scope.
3. Chạy test và tạo report.
4. Chạy scanner với profile dự kiến.
5. Chờ analysis hoàn tất.
6. Xuất issue inventory và metric.
7. Ghi profile/gate version.
8. Phân loại false positive và rule gây noise.

### 8.3. Quan sát gate ở chế độ chưa chặn

Nếu nền tảng hỗ trợ, chạy gate ở chế độ quan sát hoặc không bắt buộc trước khi enforce. Theo dõi:
- Tỷ lệ PR fail theo từng condition.
- Finding nào thường xuyên false positive.
- Metric có thiếu report không.
- Ngưỡng có quá dễ hoặc quá khó không.
- Module nào có denominator nhỏ làm tỷ lệ dao động mạnh.
- Developer có thể hiểu và sửa finding không.

Chế độ quan sát không có nghĩa bỏ qua finding. Kết quả vẫn cần được review và dùng để hiệu chỉnh.

### 8.4. Hiệu chỉnh rule

Với mỗi rule gây noise:
- Kiểm tra ví dụ finding.
- Xác nhận analyzer và rule version.
- Xem code context.
- Xác định false positive hay issue thật.
- Điều chỉnh parameter nếu hợp lý.
- Tạo exception có giới hạn nếu cần.
- Không tắt toàn bộ category để xử lý một vài finding.

### 8.5. Hiệu chỉnh threshold

Nếu New Code coverage threshold làm phần lớn PR fail:
- Kiểm tra report có đủ và đúng scope.
- Kiểm tra baseline có chính xác.
- Xem module có denominator nhỏ hay không.
- Xem test policy có phù hợp với loại thay đổi.
- Xác định threshold nên áp dụng đồng nhất hay theo project class.
- Chỉ thay đổi khi có dữ liệu và phê duyệt.

Không hạ threshold chỉ để đạt tỷ lệ pass mong muốn. Cần xem nguyên nhân chất lượng thực tế và năng lực test.

## 9. Tích hợp Quality Gate vào PR và CI

Một policy chỉ có tác dụng khi pipeline thực thi nó trên đúng revision và publish trạng thái cho hệ thống quản lý source.

### 9.1. Luồng CI khuyến nghị

~~~mermaid
flowchart TD
    A["PR được tạo hoặc cập nhật"] --> B["Checkout đúng head và target"]
    B --> C["Validate effective policy"]
    C --> D["Build và test"]
    D --> E["Tạo coverage và test reports"]
    E --> F["Pre-scan data readiness"]
    F --> G{"Đủ dữ liệu bắt buộc?"}
    G -->|Không| H["Missing / Invalid / Error"]
    G -->|Có| I["Chạy static analysis"]
    I --> J["Chờ analysis hoàn tất"]
    J --> K["Đánh giá Quality Gate"]
    K --> L["Publish status cho đúng commit"]
    H --> L
    L --> M["Required check quyết định merge"]
~~~

### 9.2. Kiểm tra đầu vào trước scanner

Trước khi scanner chạy, xác nhận:
- Test report bắt buộc tồn tại.
- Coverage XML tồn tại, parse được và đúng revision.
- Source scope đầy đủ.
- Module bắt buộc có dữ liệu.
- Project key và PR metadata đúng.
- Profile/gate version hợp lệ.

Nếu dữ liệu bắt buộc thiếu, trả trạng thái rõ ràng và chặn merge theo required check policy. Không đánh giá gate như thể metric bằng 0 hoặc tự động Passed.

### 9.3. Chờ analysis hoàn tất

Một số scanner upload report rồi server xử lý bất đồng bộ. CI cần:
- Lưu analysis task ID.
- Poll hoặc chờ theo cơ chế nền tảng.
- Xác nhận task hoàn tất.
- Đọc gate result của đúng task.
- Kiểm tra project, branch, PR và commit.
- Publish trạng thái cho đúng head SHA.

Không dùng kết quả từ analysis cũ hoặc từ một PR khác.

### 9.4. Branch protection

Cấu hình repository để yêu cầu check tương ứng trước merge. Nếu pipeline có nhiều job, có thể dùng một check tổng hợp chỉ Passed khi:
- Data readiness hợp lệ.
- Analysis hoàn tất.
- Quality Gate Passed.
- Các build/test checks bắt buộc Passed.

Đảm bảo check luôn được publish cả khi job fail hoặc bị skip. Một required check không xuất hiện cần được xử lý như trạng thái chưa đạt.

### 9.5. Phân biệt failure types

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Gate Passed | Dữ liệu hợp lệ và điều kiện đạt | Có thể tiếp tục theo branch policy |
| Gate Failed | Dữ liệu hợp lệ nhưng metric không đạt | Sửa code/test |
| Missing | Report hoặc kết quả bắt buộc không có | Sửa pipeline/data flow |
| Invalid | Report hoặc revision sai | Tạo lại đúng dữ liệu |
| Pending | Analysis chưa xong | Chờ task hiện tại |
| Error | Scanner/server/hạ tầng lỗi | Điều tra và retry có giới hạn |
| Not applicable | Metric không áp dụng có căn cứ | Áp dụng policy N/A đã duyệt |

## 10. Quản lý ngoại lệ và false positive

Không có profile nào hoàn hảo ngay từ đầu. Ngoại lệ là một phần của vận hành nhưng cần kiểm soát.

### 10.1. False positive

Một finding là false positive khi kiểm tra ngữ cảnh cho thấy rule không phản ánh vấn đề thực. Cần lưu:
- Finding ID.
- Rule ID.
- Code location.
- Lý do kỹ thuật.
- Người review.
- Thời điểm.
- Cơ chế đánh dấu theo nền tảng.

Không dùng false positive cho issue thật nhưng chưa có thời gian sửa.

### 10.2. Accepted risk

Accepted risk nghĩa là tổ chức chấp nhận rủi ro sau khi đánh giá. Ghi:
- Mô tả rủi ro.
- Tác động.
- Lý do chấp nhận.
- Owner.
- Biện pháp giảm thiểu.
- Người phê duyệt.
- Ngày xem xét lại.

Với vulnerability nghiêm trọng, cần tuân thủ quy trình security exception riêng.

### 10.3. Waiver có thời hạn

Nếu cần miễn một điều kiện gate trong trường hợp cụ thể:
- Giới hạn vào PR/module/finding.
- Ghi lý do và bằng chứng.
- Có người phê duyệt.
- Có ngày hết hạn.
- Có ticket remediation.
- Theo dõi waiver hết hạn.

Không dùng một waiver toàn project vô thời hạn để giải quyết backlog.

### 10.4. Không suppress hàng loạt

Nếu nhiều finding cùng một rule gây noise, hãy xem xét profile calibration hoặc rule parameter. Suppress hàng loạt có thể che cả finding thật. Mọi thay đổi profile phải được review và có version mới.

## 11. Vận hành và theo dõi hiệu quả policy

Sau rollout, cần đánh giá cả chất lượng code lẫn chất lượng của chính policy.

### 11.1. Metric vận hành

Có thể theo dõi:
- Tỷ lệ PR analysis hoàn tất.
- Tỷ lệ report Missing/Invalid.
- Tỷ lệ PR gate Passed/Failed.
- Số lần gate fail theo condition.
- Thời gian từ commit đến gate result.
- Số finding mới theo category/severity.
- Tỷ lệ false positive.
- Số waiver đang hiệu lực và hết hạn.
- Tỷ lệ project dùng đúng profile/gate version.

### 11.2. Metric chất lượng code

Theo dõi:
- New Code coverage.
- Overall coverage theo module.
- New/Overall duplication.
- Complexity hotspots.
- New issues và resolved issues.
- Issue aging.
- Technical debt hoặc remediation effort nếu có.

Không dùng một metric duy nhất để đánh giá thành công. Ví dụ, gate pass tăng có thể do chất lượng cải thiện, nhưng cũng có thể do threshold bị nới hoặc scope bị thu hẹp.

### 11.3. Review policy định kỳ

Mỗi chu kỳ, xem:
- Rule nào tạo nhiều noise?
- Rule nào phát hiện issue có giá trị?
- Threshold có phù hợp?
- Module nào có report không ổn định?
- Có ngoại lệ quá hạn?
- Project nào lệch template?
- Có cần cập nhật analyzer hoặc profile?
- Gate có đang chặn đúng rủi ro?

Mọi thay đổi cần ghi version, lý do, phạm vi và ngày hiệu lực.

## 12. Thực hành hoàn chỉnh: từ mục tiêu đến gate

Phần này đưa ra một bài tập có thể làm trong workshop hoặc trên một repository mẫu.

### 12.1. Bối cảnh

Một nhóm có dịch vụ checkout gồm:
- checkout-domain.
- checkout-application.
- checkout-api.

Dịch vụ dùng Java, Gradle và JaCoCo. PR được merge vào main sau khi required checks Passed. Codebase có issue legacy và coverage Overall chưa cao.

Mục tiêu đã chọn:
1. Không thêm vulnerability nghiêm trọng mới.
2. Không thêm blocker bug mới.
3. New Code coverage tối thiểu 80%.
4. Duplication New Code tối đa 3%.
5. Complexity finding mới phải được review.
6. Không dùng Overall issue count để chặn mọi PR trong giai đoạn adoption.
7. Report phải đầy đủ và thuộc đúng commit.

### 12.2. Bước A — Xác định scope

Tạo inventory:
- Project key.
- Ba module.
- Source roots và test roots.
- Generated source exclusions.
- JaCoCo XML report path cho từng module hoặc aggregate.
- Owner.
- Main branch và PR target.

Kiểm tra report thực tế trước khi đặt coverage threshold.

### 12.3. Bước B — Chọn profile

Chọn profile Java được tổ chức duyệt. Bật rule bắt buộc về security và correctness. Bổ sung rule maintainability và complexity phù hợp coding standard. Với từng rule tùy chỉnh, ghi ID, parameter, lý do và owner.

Chạy profile trên main branch hoặc commit baseline để xem issue inventory. Review một tập finding đại diện và phân loại false positive.

### 12.4. Bước C — Định nghĩa gate

Tạo gate New Code với các điều kiện:
- Analysis task phải hoàn tất.
- Coverage report phải hợp lệ.
- Revision phải khớp PR head.
- Vulnerability nghiêm trọng mới bằng 0.
- Blocker bug mới bằng 0.
- New Code coverage ít nhất 80%.
- New Code duplication không quá 3%.
- Complexity finding theo rule được review theo policy.

Các ngưỡng là mục tiêu của bài tập; trong dự án thực tế phải hiệu chỉnh từ dữ liệu và phê duyệt.

### 12.5. Bước D — Chạy thử không chặn

Chạy một số PR đại diện. Ghi:
- Gate result giả định.
- Condition fail.
- Finding thực và false positive.
- Report completeness.
- Thời gian analysis.
- Tác động đến developer workflow.

Nếu report thiếu, sửa pipeline trước khi hiệu chỉnh coverage threshold.

### 12.6. Bước E — Hiệu chỉnh và phê duyệt

Review với developer, quality owner và security owner:
- Rule nào cần thay parameter?
- Finding nào được xác nhận?
- Threshold có đo đúng New Code?
- Exclusion có hợp lệ?
- Có ngoại lệ cần thời hạn?
- Gate nào phải là required check?

Sau khi thống nhất, lưu profile/gate version và rollout.

### 12.7. Bước F — Enforce

Bật required check cho PR. Xác nhận:
- Gate Passed cho PR đạt.
- Gate Failed cho metric không đạt.
- Missing report không được coi Passed.
- Analysis Pending không được coi Passed.
- Status gắn đúng head SHA.
- Rerun cập nhật đúng check.
- Main branch có Overall trend riêng.

### 12.8. Bước G — Đánh giá sau rollout

Sau một chu kỳ, xem:
- Gate fail có tập trung vào condition nào?
- Có issue mới nào lọt qua?
- Có quá nhiều false positive?
- Developer mất bao lâu để khắc phục?
- Report có ổn định?
- Có project/module cần policy riêng?
- Overall backlog có được giảm theo kế hoạch?

Không thay đổi ngưỡng chỉ dựa vào số lượng PR bị chặn; phải xem chất lượng và nguyên nhân.

## 13. Tình huống và cách ra quyết định

| Tình huống | Quyết định phù hợp |
|---|---|
| Profile phát hiện vulnerability mới nghiêm trọng | Giữ rule và chặn merge theo security policy |
| Rule maintainability tạo nhiều false positive có cùng nguyên nhân | Điều tra rule/parameter, thử profile version mới |
| Coverage report thiếu | Sửa test/report/artifact pipeline; gate chưa được đánh giá |
| Coverage đo được 0% trên New Code | Gate Failed nếu ngưỡng lớn hơn 0; bổ sung test |
| Overall coverage thấp do legacy code | Theo dõi backlog và đặt mục tiêu cải thiện theo module |
| Duplication mới vượt threshold | Refactor phần mới hoặc xem lại phạm vi nếu mapping sai |
| Complexity hotspot cũ nằm ngoài PR | Ghi backlog và ưu tiên theo risk/change frequency |
| PR thay đổi source exclusions | Review scope change riêng và chạy analysis đầy đủ |
| Release branch cần gate chặt hơn | Áp branch/release policy được phê duyệt |
| Scanner version mới làm finding tăng mạnh | So sánh analyzer behavior và rollout có kiểm soát |
| Waiver hết hạn | Đưa condition trở lại enforcement hoặc phê duyệt lại có căn cứ |
| Project dùng profile không đúng template | Sửa drift hoặc tạo exception có owner |

## 14. Anti-pattern khi thiết lập profile và gate

1. **Bật mọi rule ngay lập tức:** tạo noise và backlog không thể xử lý.
2. **Đặt threshold theo cảm tính:** gate không phản ánh khả năng đo hoặc rủi ro.
3. **Dùng Overall metric để chặn mọi PR legacy:** vấn đề cũ chặn thay đổi không liên quan.
4. **Chỉ dùng New Code và bỏ Overall tracking:** nợ kỹ thuật không được quản lý.
5. **Coi Quality Profile là Quality Gate:** rule và điều kiện pass/fail bị lẫn.
6. **Dùng một profile không phù hợp mọi ngôn ngữ:** analyzer không kiểm tra đúng.
7. **Tắt rule để giảm số finding:** làm mất kiểm soát thay vì xử lý noise.
8. **Không kiểm tra report completeness:** gate có thể Passed với dữ liệu thiếu.
9. **Coi Missing là 0:** biến lỗi pipeline thành phép đo giả.
10. **Không pin baseline:** New Code scope thay đổi khó giải thích.
11. **Không review exclusions:** metric có thể đẹp giả tạo.
12. **Không thử trên project legacy:** rollout gặp nhiều finding bất ngờ.
13. **Không có owner cho finding:** developer không biết ai xử lý.
14. **Waiver không có expiry:** ngoại lệ trở thành vĩnh viễn.
15. **Không version hóa profile/gate:** không tái lập được kết quả.
16. **Không chờ analysis hoàn tất:** đọc gate status cũ hoặc Pending.
17. **Không gắn status với commit:** PR có thể hiển thị kết quả sai revision.
18. **Chỉ đo tỷ lệ gate Passed:** có thể khuyến khích nới policy để tăng tỷ lệ.

## 15. Checklist nghiệm thu policy

Trước khi bật enforcement, hãy xác nhận:

- [ ] Mục tiêu chất lượng được viết rõ và có owner.
- [ ] Mỗi mục tiêu có metric hoặc bằng chứng phù hợp.
- [ ] Project/module/source scope đã xác định.
- [ ] New Code definition và baseline đã được chốt.
- [ ] Quality Profile phù hợp ngôn ngữ và framework.
- [ ] Rule bắt buộc và rule tùy chọn được phân biệt.
- [ ] Rule parameters có căn cứ.
- [ ] False positive và exception có quy trình.
- [ ] Quality Gate có điều kiện data readiness.
- [ ] Gate phân biệt New Code và Overall.
- [ ] Coverage report có mặt, parse được và đúng revision.
- [ ] Duplication metric dùng đúng source scope.
- [ ] Complexity condition có đơn vị và cách hiểu rõ.
- [ ] Threshold đã được thử trên project đại diện.
- [ ] Gate đã chạy quan sát trước enforcement nếu phù hợp.
- [ ] Required checks được cấu hình trên branch protection.
- [ ] Pending/Missing/Invalid/Error không bị coi Passed.
- [ ] Kết quả gắn với đúng project, PR và commit SHA.
- [ ] Profile và gate có version, owner và change history.
- [ ] Dashboard theo dõi cả New Code và Overall.
- [ ] Ngoại lệ có owner, lý do và ngày hết hạn.
- [ ] Có lịch review policy và quy trình rollback.

## Kết luận

Thiết lập Quality Profile và Quality Gate cần bắt đầu từ mục tiêu chất lượng đã chọn, sau đó chuyển mục tiêu thành rule, metric, phạm vi và hành động cụ thể. Profile xác định scanner kiểm tra điều gì; gate xác định điều kiện đạt; CI thực thi kết quả trên đúng revision. Nên ưu tiên các rule có giá trị, phân biệt New Code với Overall, chọn ngưỡng dựa trên dữ liệu đại diện và kiểm tra report readiness trước khi đánh giá metric. Chạy thử, hiệu chỉnh false positive, quản lý ngoại lệ có thời hạn, version hóa policy và theo dõi cả kết quả chất lượng lẫn độ ổn định của pipeline. Khi các bước này được thực hiện có chủ đích, nhóm có thể thiết lập một bộ kiểm soát phù hợp với rủi ro và mục tiêu dự án, đồng thời duy trì được phản hồi rõ ràng trong commit, PR và CI.
