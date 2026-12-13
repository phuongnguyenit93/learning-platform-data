# Quản lý phiên bản quy tắc, ngưỡng và phạm vi phân tích

Continuous inspection chỉ tạo ra kết quả đáng tin khi nhóm biết chính xác cấu hình nào đã được dùng để phân tích mã. Một finding xuất hiện hoặc biến mất có thể do source code thay đổi, nhưng cũng có thể do rule được bật/tắt, tham số rule thay đổi, quality gate đổi ngưỡng hoặc phạm vi phân tích bị mở rộng/thu hẹp.

Nếu không quản lý phiên bản cấu hình, nhóm khó trả lời những câu hỏi quan trọng: vì sao cùng một commit có kết quả khác nhau, PR đã được đánh giá theo tiêu chuẩn nào, module nào thực sự được scan, ngưỡng coverage nào có hiệu lực và ai đã phê duyệt việc thay đổi. Điều này làm giảm khả năng tái lập, audit và giải thích quyết định merge.

Quản trị cấu hình inspection cần quản lý ít nhất ba nhóm có liên quan nhưng khác mục đích:

- **Quy tắc và quality profile:** xác định loại vấn đề nào được phát hiện và cách analyzer đánh giá mã.
- **Ngưỡng và quality gate:** xác định kết quả nào được xem là đạt, cảnh báo hoặc chặn bước tiếp theo.
- **Phạm vi phân tích:** xác định repository, module, source set, file, branch và loại mã nào được đưa vào phép đo.

Các nhóm cấu hình này cần được version hóa, review, kiểm thử, triển khai có kiểm soát và liên kết với từng analysis. Bài học này trình bày cách thiết kế cấu hình có thể truy nguyên, kiểm soát thay đổi và giữ kết quả nhất quán trong commit, pull request (PR) và CI.

## 1. Vì sao cấu hình inspection cần được quản trị?

Cấu hình quyết định hệ thống sẽ nhìn thấy gì và đánh giá kết quả theo tiêu chuẩn nào. Thay đổi nhỏ trong cấu hình có thể làm thay đổi hàng loạt finding hoặc trạng thái quality gate mà source code không hề đổi.

Ví dụ:
- Bật thêm rule có thể làm số finding tăng.
- Hạ severity của rule có thể khiến PR không còn bị block.
- Nới coverage threshold có thể làm gate chuyển từ fail sang pass.
- Exclude một thư mục có thể làm tỷ lệ coverage hoặc duplication thay đổi.
- Chuyển baseline có thể làm finding cũ biến mất khỏi danh sách mã mới.
- Đổi cách phân tích branch có thể làm phạm vi diff khác trước.

Nếu không có lịch sử cấu hình, nhóm có thể nhầm thay đổi kết quả do policy với cải thiện thực tế của mã.

### 1.1. Cấu hình là một phần của bằng chứng

Một report chỉ có thể giải thích đầy đủ khi đi kèm:
- Commit SHA được phân tích.
- Analyzer và phiên bản.
- Rule/profile revision.
- Quality gate revision.
- Threshold set.
- Scope/exclusion revision.
- Baseline hoặc định nghĩa new code.
- Build/test toolchain.
- Analysis ID và thời điểm chạy.

Thiếu các thông tin này, hai report có thể không so sánh được dù cùng repository và commit.

### 1.2. Quản trị không chỉ là lưu file

Version control là nền tảng hữu ích nhưng chưa đủ. Cần thêm:
- Quyền đề xuất và phê duyệt.
- Kiểm tra hợp lệ trước khi áp dụng.
- Kiểm thử ảnh hưởng trên dữ liệu đại diện.
- Lịch triển khai và thông báo.
- Theo dõi drift giữa cấu hình mong muốn và cấu hình đang chạy.
- Rollback về revision đã biết.
- Lưu audit evidence.

## 2. Ba lớp cấu hình cần phân biệt

| Lớp cấu hình | Nội dung | Câu hỏi chính |
|---|---|---|
| Rule/profile | Rule, severity, tham số, language profile | Hệ thống tìm loại vấn đề nào? |
| Threshold/gate | Ngưỡng coverage, duplication, finding, điều kiện pass/fail | Kết quả nào được chấp nhận? |
| Analysis scope | Repository, module, file, source/test, branch, exclusions | Phần mã nào được đánh giá? |

Các lớp có thể được lưu ở nhiều nơi: repository, central quality platform, CI template hoặc policy service. Dù vị trí lưu khác nhau, cần có revision rõ ràng cho từng lớp.

### 2.1. Rule và profile không giống gate

Rule xác định pattern hoặc điều kiện cần phát hiện. Profile chọn tập rule và tham số áp dụng cho một ngôn ngữ hoặc project. Gate dùng kết quả phân tích để quyết định đạt hay không đạt.

Ví dụ:
- Rule phát hiện khả năng null dereference.
- Profile bật rule đó và đặt severity là Major.
- Gate quy định không chấp nhận finding mới thuộc nhóm Blocker.

Nếu chỉ thay gate mà không thay rule, analyzer vẫn phát hiện cùng vấn đề nhưng quyết định merge có thể khác. Nếu thay profile, tập finding có thể thay đổi trước khi gate được đánh giá.

### 2.2. Scope ảnh hưởng đến ý nghĩa metric

Coverage 85% trên 10 module không thể so sánh trực tiếp với coverage 85% trên 7 module nếu ba module bị loại trừ. Tương tự, duplication giảm có thể chỉ vì thư mục chứa nhiều clone bị loại khỏi scan.

Mọi metric cần được đọc cùng scope revision và danh sách exclusions.

## 3. Thiết kế version cho rule và quality profile

Một quality profile cần có danh tính và lịch sử phiên bản rõ. Không nên chỉ lưu tên như Default Java Profile rồi sửa trực tiếp mà không ghi revision.

### 3.1. Thông tin tối thiểu của một profile revision

- Profile ID ổn định.
- Revision hoặc version.
- Ngôn ngữ và phiên bản ngôn ngữ.
- Analyzer/plugin version tương thích.
- Rule key được bật.
- Rule key bị tắt và lý do nếu cần.
- Severity và tham số từng rule.
- Scope áp dụng.
- Người tạo và người phê duyệt.
- Thời điểm có hiệu lực.
- Change request hoặc ticket tham chiếu.

### 3.2. Không sửa lịch sử tại chỗ

Khi profile đã được dùng cho các analysis, nên tạo revision mới thay vì ghi đè lịch sử. Ví dụ:
- java-profile revision 12 được dùng cho các analysis trước ngày triển khai.
- revision 13 bổ sung rule kiểm tra xử lý resource.
- revision 13 được áp dụng từ một mốc cụ thể sau khi kiểm thử.

Các report cũ tiếp tục tham chiếu revision 12. Không diễn giải lại report lịch sử theo profile mới nếu không chạy lại analysis.

### 3.3. Version number và ý nghĩa thay đổi

Có thể dùng version dạng major/minor/patch hoặc revision tăng dần. Quan trọng là tổ chức định nghĩa ý nghĩa:

- **Major:** thay đổi có thể làm policy hoặc kết quả thay đổi rộng, có breaking behavior.
- **Minor:** bổ sung rule hoặc điều kiện theo hướng tương thích với workflow hiện tại.
- **Patch:** sửa metadata, mô tả hoặc lỗi cấu hình không làm thay đổi semantics; nếu có thay đổi kết quả, cần phân loại lại mức ảnh hưởng.

Đây là quy ước quản trị tham khảo. Không phải mọi analyzer đều hỗ trợ semantic versioning cho profile. Nếu công cụ chỉ có revision ID, nhóm có thể duy trì quy ước tương đương trong repository hoặc policy registry.

### 3.4. Tách profile nền và profile chuyên biệt

Có thể tổ chức:
- Core profile chứa rule bắt buộc dùng chung.
- Language profile chứa rule theo ngôn ngữ.
- Framework profile bổ sung rule đặc thù.
- Repository overlay chứa ngoại lệ hẹp đã được duyệt.

Không nên sao chép toàn bộ profile cho từng repository rồi để chúng trôi dạt độc lập. Cần có cơ chế kế thừa hoặc đồng bộ revision và biết chính xác overlay nào đã thay đổi.

## 4. Quản lý rule activation, severity và tham số

Mỗi thay đổi rule cần làm rõ nó thay đổi khả năng phát hiện hay chỉ thay đổi cách hiển thị/ưu tiên.

### 4.1. Các loại thay đổi

- Bật một rule mới.
- Tắt một rule.
- Đổi severity.
- Thay ngưỡng hoặc tham số.
- Thay language scope.
- Thay cách nhận diện pattern.
- Thay rule key do nâng cấp analyzer.
- Thay trạng thái deprecated/replaced.

Những thay đổi này có thể làm finding count và gate result thay đổi. Cần ghi lý do, phạm vi và ảnh hưởng dự kiến.

### 4.2. Không tắt rule để làm gate xanh

Nếu rule tạo false positive, hãy:
1. Xác minh finding trong ngữ cảnh.
2. Kiểm tra analyzer version và rule configuration.
3. Ghi bằng chứng false positive.
4. Dùng exception hẹp hoặc điều chỉnh rule nếu được phép.
5. Review tác động trên các project khác.
6. Ghi revision mới và kế hoạch xem xét lại.

Tắt rule toàn cục để giải quyết một finding cụ thể có thể làm mất khả năng phát hiện ở mọi repository.

### 4.3. Severity cần có quy ước chung

Nếu các profile dùng cùng severity label nhưng hiểu khác nhau, dashboard portfolio sẽ gây hiểu nhầm. Cần định nghĩa:
- Ý nghĩa của Blocker/Critical/Major/Minor/Info hoặc hệ nhãn đang dùng.
- Khi nào cần chặn merge.
- Ai có quyền thay đổi severity.
- Cách mapping severity giữa analyzer khác nhau.
- Cách xử lý khi vendor đổi taxonomy.

Severity là thuộc tính của finding; gate policy mới quyết định điều kiện chặn.

## 5. Quản lý threshold và quality gate

Threshold là giá trị hoặc điều kiện dùng để đánh giá metric. Quality gate kết hợp nhiều điều kiện thành kết quả pass/fail hoặc trạng thái tương đương.

### 5.1. Những ngưỡng thường gặp

- Minimum new-code coverage.
- Maximum duplication trên mã mới.
- Maximum new blocker/critical findings.
- Security condition.
- Test failure condition.
- Complexity threshold.
- Required report completeness.
- Inspection status freshness.
- Điều kiện cho nhánh main/release.

Mỗi threshold cần ghi rõ:
- Metric được đo.
- Phạm vi áp dụng.
- Công thức hoặc cách diễn giải.
- Giá trị và đơn vị.
- So sánh lớn hơn/nhỏ hơn hay bằng.
- Baseline.
- Điều kiện thiếu dữ liệu.
- Ngày có hiệu lực.

### 5.2. Không chỉ lưu một con số

Ví dụ, “coverage >= 80%” chưa đủ nếu không nói:
- Line coverage hay branch coverage?
- Toàn repository hay new code?
- Test source nào được chạy?
- Generated code có tính không?
- Report thiếu thì gate làm gì?
- Threshold áp dụng cho mọi module hay chỉ module production?

Threshold không có scope và metric definition rõ sẽ tạo ra các cách hiểu khác nhau giữa nhóm.

### 5.3. Threshold phải có căn cứ

Có thể chọn ngưỡng dựa trên:
- Baseline hiện tại.
- Mức rủi ro của module.
- Khả năng kiểm thử.
- Quy định tổ chức.
- Lịch sử defect.
- Thời gian và năng lực remediation.
- Mục tiêu cải thiện theo giai đoạn.

Không nên sao chép một ngưỡng phổ biến từ nơi khác mà chưa xem định nghĩa metric và khả năng thực tế của dự án.

### 5.4. Quản lý thay đổi threshold

Một threshold change request nên ghi:
- Giá trị hiện tại và giá trị đề xuất.
- Lý do.
- Metric và scope.
- Dữ liệu lịch sử hỗ trợ.
- Số PR/module bị ảnh hưởng.
- Rủi ro nếu nới hoặc siết.
- Kế hoạch thử nghiệm.
- Người đề xuất và phê duyệt.
- Ngày hiệu lực và ngày review.

Nới ngưỡng có thể làm giảm số lần gate fail nhưng không tự cải thiện chất lượng. Siết ngưỡng quá nhanh có thể làm pipeline block hàng loạt. Cả hai đều cần đánh giá tác động.

## 6. Version hóa phạm vi phân tích

Scope xác định chính xác phần mã được đưa vào analysis. Thay đổi scope có thể ảnh hưởng trực tiếp đến finding và metric.

### 6.1. Thành phần của scope

- Repository/project.
- Module hoặc subproject.
- Source roots.
- Test source roots.
- Ngôn ngữ và phiên bản.
- Generated code.
- Vendor/third-party code.
- File patterns.
- Exclusions.
- Branch và PR diff.
- New-code definition.
- Submodule hoặc shared component.
- Build target được phân tích.

### 6.2. Scope revision cần có inventory

Nên lưu danh sách module/file pattern dự kiến được phân tích và đối chiếu với kết quả analyzer. Khi module mới được thêm vào build nhưng chưa có trong scope, hệ thống cần cảnh báo.

Ví dụ:
- Repository có 14 module.
- Scope revision 8 khai báo 14 module.
- Analysis chỉ nhận 13 module.
- Gate không nên báo đầy đủ nếu module còn lại là required scope.

Scope completeness là một phần của độ tin cậy phép đo.

### 6.3. Quản lý exclusion

Mỗi exclusion nên có:
- Pattern hoặc path cụ thể.
- Lý do.
- Loại mã được loại.
- Owner.
- Người phê duyệt.
- Thời điểm bắt đầu.
- Ngày review hoặc hết hạn nếu phù hợp.
- Cách kiểm tra thay thế nếu vùng mã vẫn có rủi ro.

Không dùng exclusion rộng như toàn bộ src để loại một finding riêng lẻ. Không mở rộng exclusion chỉ để cải thiện coverage hoặc duplication.

### 6.4. Source và test scope

Cần phân biệt:
- Production source.
- Test source.
- Generated source.
- Integration test.
- Test fixture.
- Benchmark/performance test.

Nếu analyzer tính cả test code vào maintainability metric nhưng coverage chỉ tính production source, report cần thể hiện rõ. Một thay đổi scope test có thể làm metric biến động mà không phải chất lượng production code thay đổi.

## 7. Quản lý baseline và định nghĩa mã mới

Baseline giúp phân biệt finding đã tồn tại với finding mới do thay đổi hiện tại tạo ra.

### 7.1. Các kiểu baseline

Có thể dùng:
- Merge base với target branch.
- Phiên bản release.
- Ngày bắt đầu áp dụng policy.
- Snapshot baseline được phê duyệt.
- Mốc phân tích ban đầu của repository.

Cách xác định new code phải được ghi rõ và ổn định trong phạm vi so sánh.

### 7.2. Baseline revision

Khi baseline thay đổi, cần lưu:
- Baseline ID/revision.
- Commit hoặc release reference.
- Thời điểm tạo.
- Người phê duyệt.
- Phạm vi.
- Lý do thay đổi.
- Finding được xem là cũ/mới theo baseline mới.

Không reset baseline chỉ để làm finding cũ biến mất. Baseline update cần có bằng chứng và approval phù hợp.

### 7.3. Baseline khác với suppression

Baseline đánh dấu mốc so sánh để nhận diện mã mới. Suppression hoặc exception thay đổi cách một finding được xử lý. Không dùng hai khái niệm thay thế nhau.

## 8. Cấu hình theo môi trường và loại branch

Một số policy có thể khác giữa local, PR, main và release, nhưng khác biệt phải được quản lý.

Ví dụ:
- IDE/local: feedback nhanh, có thể advisory.
- PR: kiểm tra mã mới và required checks.
- Main: full verification theo chính sách.
- Release: thêm security và dependency checks.

Không nên để cấu hình môi trường drift ngoài ý muốn. Hãy xác định:
- Core rules dùng chung.
- Gate conditions theo branch type.
- Scope theo job.
- Threshold riêng nếu có căn cứ.
- Những check bắt buộc không được bỏ qua.
- Policy revision của từng môi trường.

Nếu PR gate yếu hơn main gate, cần giải thích rõ vì sao và cách bảo đảm main vẫn được kiểm tra trước khi release.

## 9. Policy as code và nguồn cấu hình chuẩn

Khi có thể, lưu cấu hình trong version control để review và tái lập. Nguồn cấu hình chuẩn có thể là repository policy riêng, thư mục cấu hình trong repo hoặc policy registry được version hóa.

### 9.1. Ví dụ cấu hình tổng quát

~~~yaml
inspection_policy:
  id: java-service-default
  revision: 7
  analyzer:
    name: java-analyzer
    version: 5.4
  profile:
    id: java-core
    revision: 12
  gate:
    id: pull-request-gate
    revision: 4
    conditions:
      new_blocker_findings: 0
      min_new_code_line_coverage: 80
  scope:
    revision: 9
    modules:
      - orders-api
      - orders-domain
    exclusions:
      - path: "**/generated/**"
        reason: "Generated source maintained by schema tooling"
  baseline:
    id: main-baseline-2026-12
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một công cụ cụ thể. Đơn vị, metric key và cách biểu diễn cần khớp với hệ thống thực tế.

### 9.2. Một nguồn chuẩn, nhiều cách phân phối

Nếu cấu hình nằm ở nhiều nơi, cần xác định source of truth. Ví dụ:
- Policy repository lưu revision chuẩn.
- CI template tải revision đã phê duyệt.
- Analyzer nhận profile tương ứng.
- Dashboard hiển thị revision được dùng.

Không để người dùng sửa UI trực tiếp mà không đồng bộ về nguồn chuẩn. Nếu phải cấu hình qua UI, cần export snapshot và ghi lại revision để tránh drift.

### 9.3. Không để PR tự hạ policy đang đánh giá nó

PR có thể đề xuất thay đổi policy, nhưng pipeline nên đánh giá PR theo policy hiện hành từ protected branch hoặc registry đã phê duyệt. Policy candidate được kiểm tra riêng và chỉ có hiệu lực sau khi review/approval.

Điều này ngăn một PR thay đổi threshold hoặc exclusion để làm chính PR đó pass.

## 10. Quy trình thay đổi cấu hình

Thay đổi rule, threshold hoặc scope nên đi qua quy trình có thể review.

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi] --> B[Phân loại rule, gate hay scope]
    B --> C[Ghi lý do và phạm vi]
    C --> D[Review tác động và rủi ro]
    D --> E[Validate cấu hình]
    E --> F[Chạy thử trên dữ liệu đại diện]
    F --> G{Kết quả đạt tiêu chí?}
    G -- Không --> H[Điều chỉnh hoặc từ chối]
    G -- Có --> I[Phê duyệt và tạo revision]
    I --> J[Triển khai theo giai đoạn]
    J --> K[Theo dõi và audit]
    K --> L{Có regression?}
    L -- Có --> M[Rollback revision]
    L -- Không --> N[Đóng change request]
~~~

### 10.1. Change request

Mỗi thay đổi nên có:
- Mục tiêu.
- Cấu hình hiện tại.
- Cấu hình đề xuất.
- Diff dễ review.
- Repository/module áp dụng.
- Lý do và bằng chứng.
- Kết quả thử nghiệm.
- Rủi ro và kế hoạch rollback.
- Người đề xuất, reviewer, approver.
- Ngày hiệu lực.

### 10.2. Review theo mức tác động

Có thể phân loại:
- **Low impact:** sửa mô tả, metadata hoặc lỗi chính tả không ảnh hưởng semantics.
- **Medium impact:** thêm rule advisory hoặc điều chỉnh scope hẹp.
- **High impact:** thay đổi blocking rule, threshold, baseline hoặc exclusion rộng.
- **Critical impact:** tắt security control, thay đổi policy toàn tổ chức hoặc bypass required checks.

Mức impact quyết định ai phải review và cần thử nghiệm sâu đến đâu. Đây là quy ước nội bộ cần được định nghĩa rõ.

### 10.3. Kiểm tra cấu hình trước khi merge

Có thể tự động kiểm tra:
- Schema hợp lệ.
- Rule key tồn tại.
- Severity nằm trong tập được phép.
- Threshold có đơn vị và phạm vi.
- Exclusion không quá rộng.
- Module scope tồn tại.
- Profile revision tương thích analyzer.
- Required rule không bị tắt.
- Policy candidate không làm mất required check.
- Có owner và approval theo policy.

Validation cấu hình giúp phát hiện lỗi trước khi triển khai lên hệ thống thật.

## 11. Rollout cấu hình mới an toàn

Không phải mọi thay đổi cần áp dụng đồng thời cho toàn bộ repository.

### 11.1. Các giai đoạn rollout

1. **Draft:** tạo revision và review nội bộ.
2. **Validate:** kiểm tra schema, rule key, scope và compatibility.
3. **Observe:** chạy advisory hoặc shadow analysis để xem tác động.
4. **Pilot:** áp dụng trên một số repository đại diện.
5. **Enforce:** bật blocking theo policy đã phê duyệt.
6. **Monitor:** theo dõi finding, gate failure, duration và false positive.
7. **Expand:** mở rộng theo nhóm repository.

### 11.2. Shadow analysis

Shadow analysis chạy policy mới để thu thập kết quả nhưng chưa dùng nó để block merge. Có thể so sánh:
- Finding mới được thêm.
- Finding bị loại.
- Severity thay đổi.
- Gate pass/fail khác nhau.
- Scope completeness.
- Thời gian phân tích.
- False positive được review.

Shadow mode giúp dự đoán ảnh hưởng trước khi policy trở thành required check.

### 11.3. Rollout theo nhóm

Có thể áp dụng lần lượt:
- Repository pilot.
- Nhóm cùng ngôn ngữ.
- Nhóm cùng build system.
- Repository có rủi ro cao hơn.
- Toàn bộ portfolio.

Cần có tiêu chí dừng rollout nếu error rate, false positive hoặc gate failure vượt mức đã thống nhất.

## 12. Theo dõi cấu hình drift

Configuration drift xảy ra khi cấu hình đang chạy khác với revision chuẩn đã được phê duyệt.

Nguyên nhân:
- Người dùng sửa trực tiếp trong UI.
- CI template cũ chưa được cập nhật.
- Một repository dùng profile revision khác.
- Exclusion được thêm thủ công.
- Analyzer tự cập nhật hoặc plugin version khác nhau.
- Một environment dùng threshold cũ.
- Policy deployment thất bại giữa chừng.

### 12.1. Drift detection

Có thể định kỳ:
1. Export cấu hình thực tế từ analyzer/platform.
2. Chuẩn hóa thứ tự và giá trị mặc định.
3. So sánh với source of truth.
4. Phát hiện rule, threshold, scope hoặc exclusion khác biệt.
5. Báo owner và tạo change record.
6. Khôi phục revision chuẩn hoặc phê duyệt thay đổi mới.

### 12.2. Không tự động ghi đè drift chưa hiểu

Nếu phát hiện drift, cần xác định:
- Có phải thay đổi khẩn cấp đã được phê duyệt?
- Có phải UI tự chuẩn hóa cấu hình?
- Có khác biệt do phiên bản analyzer?
- Có repository overlay hợp lệ?
- Có deployment dở dang?

Sau khi hiểu nguyên nhân, mới quyết định reconcile. Tự động ghi đè có thể xóa một thay đổi hợp lệ hoặc che giấu sự cố.

### 12.3. Drift dashboard

Theo dõi:
- Repository đang dùng profile revision nào.
- Gate revision nào có hiệu lực.
- Scope revision và exclusion count.
- Analyzer version.
- Revision chuẩn mong muốn.
- Drift age.
- Owner xử lý.
- Trạng thái exception.

## 13. Liên kết cấu hình với từng analysis

Mỗi lần phân tích cần lưu snapshot hoặc tham chiếu bất biến đến cấu hình đã dùng.

### 13.1. Analysis metadata

Tối thiểu nên có:
- Repository/project.
- Branch/PR.
- Commit SHA.
- Merge SHA nếu có.
- Analysis ID.
- Analyzer version.
- Rule/profile revision.
- Gate revision.
- Scope revision.
- Baseline ID.
- Build/test toolchain.
- Thời điểm bắt đầu/kết thúc.
- Report artifact IDs.

### 13.2. Vì sao cần cả revision và nội dung snapshot?

Revision ID giúp tra cứu nhanh nhưng chỉ có ý nghĩa nếu lịch sử revision được giữ nguyên. Snapshot hoặc digest giúp xác minh cấu hình không bị thay đổi sau khi analysis chạy.

Có thể lưu:
- Revision ID.
- Config digest.
- Snapshot/export artifact.
- Link đến change request và approval.

Nếu nền tảng không hỗ trợ snapshot, có thể lưu file policy đã dùng cùng commit hoặc export configuration trong CI.

### 13.3. Tái lập kết quả

Khi cần điều tra một finding hoặc quyết định gate, nhóm cần tái dựng:
- Source commit.
- Analyzer version.
- Rule/profile.
- Gate threshold.
- Scope/exclusions.
- Baseline.
- Build/test environment.

Không nhất thiết phải chạy lại mọi analysis lịch sử, nhưng phải có đủ dữ liệu để giải thích vì sao kết quả được tạo ra.

## 14. Quản lý compatibility khi nâng analyzer

Nâng analyzer có thể thay đổi:
- Rule key.
- Rule behavior.
- Default severity.
- Metric calculation.
- Supported language version.
- Exclusion semantics.
- Report format.
- API compatibility.

Không nên cập nhật analyzer độc lập mà không đánh giá profile và gate.

### 14.1. Upgrade matrix

Có thể lưu ma trận:
- Analyzer version.
- Profile revision tương thích.
- Rule deprecated/replaced.
- Gate condition bị ảnh hưởng.
- Report schema.
- CI plugin version.
- Kết quả regression test.

### 14.2. Upgrade rehearsal

Trước khi rollout:
- Chạy version mới trên một số commit cố định.
- So sánh finding trước/sau.
- Review rule có thay đổi semantics.
- Kiểm tra report schema.
- Kiểm tra API và status check.
- Đo thời gian.
- Xác minh scope và metric.
- Ghi quyết định chấp nhận hoặc trì hoãn.

Nếu số finding thay đổi, phải xác định thay đổi đến từ source, rule semantics hay tool version.

## 15. Quản lý ngoại lệ trong cấu hình

Một số repository cần overlay hoặc exception do framework, generated code hay yêu cầu đặc thù. Exception không nên làm mất tính truy nguyên.

Mỗi exception cần:
- Rule hoặc threshold liên quan.
- Repository/module/path cụ thể.
- Lý do.
- Owner.
- Người phê duyệt.
- Thời gian hiệu lực.
- Ngày review/hết hạn.
- Mitigation hoặc kiểm tra thay thế.

### 15.1. Exception không phải thay đổi mặc định

Nếu một repository cần exception, không nên sửa core profile để phù hợp với repository đó. Hãy dùng overlay hẹp nếu hệ thống hỗ trợ, hoặc policy exception được quản lý.

### 15.2. Review exception định kỳ

Theo dõi:
- Exception còn cần thiết không?
- Scope có bị mở rộng không?
- Owner còn chịu trách nhiệm không?
- Điều kiện ban đầu còn đúng không?
- Có thể loại bỏ exception sau remediation không?

Exception hết hạn cần được review trước khi tiếp tục có hiệu lực.

## 16. Rollback và phục hồi policy

Một revision mới có thể làm gate thất bại hàng loạt, tạo false positive hoặc loại nhầm source khỏi scope. Cần có kế hoạch rollback trước khi triển khai.

### 16.1. Điều kiện rollback

- Analyzer không còn nhận diện đúng source.
- Scope completeness giảm bất thường.
- Gate block sai nhiều PR.
- Required rule bị vô hiệu hóa ngoài ý muốn.
- Report schema/API không tương thích.
- Analysis duration vượt giới hạn vận hành.
- Finding tăng/giảm bất thường không giải thích được.
- Cấu hình được triển khai khác revision đã duyệt.

### 16.2. Quy trình rollback

1. Xác định revision hiện hành và revision cuối cùng đã biết là tốt.
2. Ghi sự cố và phạm vi ảnh hưởng.
3. Phê duyệt rollback theo quy trình khẩn cấp.
4. Khôi phục revision trước hoặc deploy bản sửa.
5. Chạy analysis trên commit đại diện.
6. Xác minh scope, finding, metric và gate.
7. Ghi audit event.
8. Tạo follow-up để xử lý nguyên nhân gốc.

Rollback không được xóa lịch sử revision lỗi. Giữ lại bằng chứng để giải thích các report đã được tạo trong thời gian policy lỗi.

## 17. Ví dụ: cùng commit nhưng kết quả gate thay đổi

Giả sử commit C được phân tích hai lần:

- Analysis A dùng profile revision 10, gate revision 3 và scope revision 5.
- Analysis B dùng profile revision 11, gate revision 4 và scope revision 6.

Source code không đổi, nhưng:
- Profile 11 bật thêm rule về resource handling.
- Gate 4 yêu cầu coverage mã mới cao hơn.
- Scope 6 bổ sung module adapter trước đó bị bỏ sót.

Analysis B có thể tạo thêm finding, coverage khác và gate fail. Đây không phải bằng chứng commit C vừa suy giảm chất lượng. Nó phản ánh tiêu chuẩn và phạm vi đo đã thay đổi.

Để giải thích chính xác, report phải hiển thị các revision khác nhau. Nếu chỉ hiển thị “Analysis failed”, người review không thể biết nguyên nhân.

## 18. Ví dụ: thay đổi exclusion làm coverage tăng giả tạo

Một repository có coverage 72%. Một thay đổi cấu hình loại package legacy khỏi scope; coverage hiển thị tăng lên 84%.

Metric tăng không có nghĩa test được cải thiện. Phạm vi đo đã thu hẹp.

Quy trình review cần:
- Xem diff exclusion.
- Xác định package nào bị loại.
- Kiểm tra lý do và owner.
- So sánh scope completeness.
- Xem package có còn chứa production code không.
- Yêu cầu approval phù hợp.
- Hiển thị scope revision trong dashboard.

Nếu exclusion hợp lệ, report phải thể hiện rõ phạm vi mới. Không so sánh trực tiếp 72% và 84% như cùng một metric trên cùng scope.

## 19. Chỉ số quản trị cấu hình

Có thể theo dõi:
- Tỷ lệ analysis có đủ policy revision metadata.
- Số repository lệch khỏi revision chuẩn.
- Số thay đổi policy không có approval.
- Thời gian review policy change.
- Số lần rollback.
- Số exception còn hiệu lực và tuổi exception.
- Số exclusion mới/mở rộng.
- Tỷ lệ analyzer version được hỗ trợ.
- Số report không thể tái lập do thiếu snapshot.
- Tỷ lệ scope completeness.
- Số lần threshold thay đổi trong kỳ.

Các chỉ số này phản ánh chất lượng quản trị, không thay thế metric chất lượng mã. Một tổ chức có ít policy change không nhất thiết quản trị tốt nếu cấu hình không được review hoặc không có audit.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Sửa profile trực tiếp không lưu revision | Không giải thích được finding thay đổi | Version hóa và lưu audit |
| Dùng một profile tên chung nhưng sửa liên tục | Report lịch sử mất ngữ cảnh | Tạo revision bất biến |
| Chỉ lưu threshold mà không lưu metric/scope | So sánh sai kết quả | Ghi định nghĩa và phạm vi |
| Exclude thư mục để gate xanh | Metric đẹp giả tạo | Review scope và yêu cầu approval |
| Reset baseline tùy tiện | Finding cũ biến mất | Version hóa baseline |
| Nâng analyzer không kiểm tra profile | Rule semantics thay đổi ngoài dự kiến | Upgrade rehearsal |
| UI và policy repository lệch nhau | Drift không kiểm soát | Chọn source of truth và reconcile |
| PR tự thay policy để pass | Tự hạ tiêu chuẩn | Dùng policy từ protected revision |
| Không có rollback | Sự cố gate kéo dài | Giữ revision cuối đã biết là tốt |
| Không gắn config revision với analysis | Không tái lập được kết quả | Lưu metadata/snapshot |
| Mọi repository tự tạo profile riêng | Policy drift và khó vận hành | Core profile và overlay có kiểm soát |
| Exception không có thời hạn | Ngoại lệ trở thành vĩnh viễn | Owner, expiry và periodic review |

## 21. Checklist quản lý phiên bản rule, threshold và scope

- [ ] Rule, profile, gate và scope được quản lý thành các lớp cấu hình riêng.
- [ ] Mỗi profile có ID và revision bất biến.
- [ ] Analyzer version và profile compatibility được ghi nhận.
- [ ] Rule activation, severity và tham số có change history.
- [ ] Threshold có metric definition, đơn vị, scope và baseline.
- [ ] Gate có trạng thái rõ khi thiếu report hoặc scan incomplete.
- [ ] Scope có inventory module/source/test và exclusions.
- [ ] Exclusion có lý do, owner, approval và review date.
- [ ] Baseline có revision, commit/release reference và approval.
- [ ] Policy source of truth được xác định.
- [ ] PR không thể tự hạ policy dùng để đánh giá chính nó.
- [ ] Change request có diff, impact analysis và rollback plan.
- [ ] Cấu hình được validate và thử trên dữ liệu đại diện.
- [ ] Thay đổi lớn có shadow/pilot rollout.
- [ ] Drift giữa cấu hình thực tế và revision chuẩn được phát hiện.
- [ ] Analysis lưu rule/profile/gate/scope/baseline revision.
- [ ] Analyzer upgrade được kiểm thử tương thích.
- [ ] Exception có scope hẹp, owner và thời hạn.
- [ ] Rollback giữ lại lịch sử và audit.
- [ ] Dashboard hiển thị revision để giải thích thay đổi finding/metric.
- [ ] Có thể tái dựng policy đã áp dụng cho một commit cụ thể.

Quản lý phiên bản quy tắc, ngưỡng và phạm vi phân tích giúp continuous inspection tạo ra kết quả nhất quán, có thể giải thích và tái lập. Rule/profile quyết định vấn đề nào được phát hiện; threshold/gate quyết định kết quả nào được chấp nhận; scope quyết định phần mã nào thực sự được đo. Khi mỗi thay đổi có revision, owner, review, kiểm thử, ngày hiệu lực và rollback plan, đồng thời từng analysis lưu metadata cấu hình tương ứng, nhóm có thể phân biệt cải thiện thực sự của mã với thay đổi do chính sách hoặc phạm vi đo. Đây là nền tảng để áp dụng quality gate đáng tin cậy qua commit, PR và CI.

