# Phân biệt cấu hình toàn tổ chức, dự án, nhánh và lần chạy

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Một pipeline có thể nhận cấu hình từ nhiều nơi: quản trị viên đặt mặc định cho toàn tổ chức, dự án chọn bộ quy tắc và phạm vi mã, nhánh cung cấp ngữ cảnh PR hoặc release, còn mỗi lần chạy mang commit SHA, biến môi trường và tham số thực thi cụ thể.

Nếu không phân biệt các phạm vi này, cấu hình có thể xung đột hoặc bị ghi đè ngoài ý muốn. Ví dụ, dự án hạ ngưỡng coverage dù tổ chức yêu cầu mức tối thiểu; nhánh release vô tình dùng baseline của feature branch; một lần chạy thủ công truyền source exclusion làm mất cả package khỏi phân tích; hoặc lần rerun dùng lại tham số của commit cũ. Khi đó, cùng một repository có thể cho kết quả khác nhau mà nhóm không biết chính sách nào đã được áp dụng.

Quản trị cấu hình cần trả lời bốn câu hỏi: **ai sở hữu thiết lập, thiết lập áp dụng ở phạm vi nào, nó được kế thừa hoặc ghi đè ra sao, và làm thế nào truy vết cấu hình hiệu lực của một analysis**. Bài học này phân biệt cấu hình toàn tổ chức, dự án, nhánh và lần chạy; mô tả cách phối hợp chúng; thiết kế quyền thay đổi, phiên bản hóa, kiểm soát drift và lưu bằng chứng để kết quả inspection có thể tái lập.

## 1. Vì sao cần phân chia cấu hình theo phạm vi?

Không phải mọi dự án đều giống nhau. Một tổ chức có thể quản lý hàng chục repository với nhiều ngôn ngữ, build tool, vòng đời phát hành và mức độ rủi ro khác nhau. Nếu sao chép thủ công toàn bộ cấu hình vào từng repository, chính sách dễ lệch nhau. Nếu áp một cấu hình duy nhất cho tất cả, một số dự án có thể nhận rule hoặc ngưỡng không phù hợp.

Phân chia theo phạm vi giúp đặt mỗi loại quyết định ở đúng nơi:

- Tổ chức quản lý guardrail chung, chuẩn bảo mật, quy ước và mặc định.
- Dự án quản lý cấu hình gắn với codebase, ngôn ngữ, module và nhu cầu sản phẩm.
- Nhánh xác định bối cảnh phát triển như PR, mainline hoặc release.
- Lần chạy cung cấp dữ liệu cụ thể của một execution như revision, PR number, pipeline ID và tham số tạm thời.

### 1.1. Bốn phạm vi không phải bốn bản sao cấu hình

Có thể hình dung một analysis nhận các lớp thông tin:

~~~mermaid
flowchart TD
    O["Tổ chức<br/>Guardrail, defaults, approved tools"] --> P["Dự án<br/>Profile, scope, project policy"]
    P --> B["Nhánh / PR<br/>Branch context, baseline, merge policy"]
    B --> R["Lần chạy<br/>Commit SHA, run ID, runtime inputs"]
    O --> E["Effective configuration"]
    P --> E
    B --> E
    R --> E
    E --> A["Scanner và CI execution"]
    A --> Q["Metrics, findings và Quality Gate"]
~~~

Sơ đồ thể hiện các nguồn đóng góp vào cấu hình hiệu lực. Không phải nền tảng nào cũng có đúng bốn tầng hoặc cùng cơ chế kế thừa. Có hệ thống quản lý branch settings riêng; có hệ thống lấy branch context từ CI; có hệ thống chỉ hỗ trợ project-level settings. Nhóm cần lập bản đồ theo khả năng thực tế của công cụ và quy định rõ quy tắc trong phần mình kiểm soát.

### 1.2. Cấu hình hiệu lực là kết quả hợp nhất có quy tắc

Không nên giả định rằng cấp thấp hơn luôn ghi đè cấp cao hơn. Điều này nguy hiểm với các thiết lập bắt buộc như security rules, scanner version được duyệt, source exclusions bị cấm hoặc required checks.

Một số thuộc tính có thể cho phép override; một số chỉ được kế thừa; một số chỉ được bổ sung theo hướng chặt hơn; một số chỉ cung cấp context mà không thay đổi policy.

Ví dụ:
- Tổ chức quy định không được tắt rule bảo mật bắt buộc.
- Dự án có thể bổ sung rule đặc thù ngôn ngữ.
- Nhánh release có thể yêu cầu điều kiện chặt hơn nhánh phát triển.
- Lần chạy cung cấp commit SHA nhưng không được đổi Quality Gate policy.

Cấu hình hiệu lực cần được tính theo loại thuộc tính, không áp dụng một phép merge tổng quát cho mọi key.

## 2. Cấu hình toàn tổ chức (organization-level)

Cấu hình toàn tổ chức là các thiết lập dùng chung cho nhiều dự án hoặc repository thuộc cùng một đơn vị quản trị. Phạm vi này phù hợp với các quy định cần nhất quán và có owner tập trung.

### 2.1. Những thiết lập thường thuộc cấp tổ chức

Có thể bao gồm:
- Danh sách scanner, analyzer, plugin và phiên bản được phép sử dụng.
- Rule hoặc security policy bắt buộc.
- Mẫu Quality Profile theo ngôn ngữ.
- Mẫu Quality Gate tối thiểu.
- Quy tắc bảo vệ secret và token.
- Repository nguồn artifact được phép.
- Quy định lưu report và thời hạn lưu trữ.
- Yêu cầu required checks cho repository thuộc phạm vi quản lý.
- Chuẩn naming cho project key, branch và check name.
- Quy trình phê duyệt ngoại lệ.
- Chính sách audit, retention và quyền truy cập.

Không nhất thiết mọi thiết lập trên đều nằm trong một sản phẩm scanner. Một số được quản lý trong CI platform, artifact repository, identity provider hoặc hệ thống governance.

### 2.2. Guardrail và default cần được phân biệt

**Guardrail** là ràng buộc không được vi phạm hoặc chỉ được thay đổi qua quy trình đặc biệt. Ví dụ:
- Không được tắt rule phát hiện vulnerability bắt buộc.
- Không được dùng scanner version chưa được duyệt.
- Không được đưa token vào file cấu hình công khai.
- Không được bỏ required security check khỏi nhánh protected.

**Default** là giá trị khởi tạo có thể điều chỉnh trong phạm vi được phép. Ví dụ:
- Quality Profile mặc định cho Java.
- Mẫu coverage threshold ban đầu.
- Thời gian timeout mặc định.
- Bộ report format mặc định.

Nếu đánh đồng default với guardrail, dự án có thể bị hạn chế quá mức. Nếu biến guardrail thành default, dự án có thể vô tình làm yếu kiểm soát.

### 2.3. Quyền sở hữu cấp tổ chức

Nên giao owner rõ:
- Platform/DevEx team quản lý CI templates và runner standards.
- AppSec hoặc security governance quản lý security rules và exception policy.
- Quality engineering quản lý profile/gate templates và metric definitions.
- Repository administrators quản lý quyền và branch protection theo policy.
- Nhóm quản trị công cụ quản lý scanner server, license và upgrade.

Một thiết lập có thể có nhiều bên tham gia, nhưng cần một owner chịu trách nhiệm cho thay đổi và vận hành.

### 2.4. Ví dụ cấu hình tổ chức

~~~yaml
organization_policy:
  approved_scanners:
    java:
      tool: "approved-java-scanner"
      version_policy: "pinned-and-reviewed"
  mandatory_controls:
    security_analysis: required
    publish_analysis_status: required
    verify_report_revision: required
  quality_defaults:
    java_profile: "java-standard-v4"
    gate_template: "new-code-baseline-v2"
  restrictions:
    allow_disable_security_rules: false
    allow_unreviewed_source_exclusions: false
    allow_run_level_gate_override: false
  governance:
    exception_requires_owner: true
    exception_requires_expiry: true
~~~

Đây là ví dụ khái niệm, không phải schema chuẩn của một công cụ. Các key cần được ánh xạ vào hệ thống thực tế và được kiểm tra tự động nếu có thể.

## 3. Cấu hình cấp dự án (project-level)

Cấu hình dự án mô tả cách áp dụng continuous inspection cho một codebase cụ thể. Nó kế thừa các chuẩn chung và bổ sung thông tin về ngôn ngữ, module, build tool, source scope và mục tiêu chất lượng.

### 3.1. Những thiết lập thường thuộc cấp dự án

- Project key và repository identity.
- Ngôn ngữ, framework và build tool.
- Quality Profile được chọn từ danh sách được duyệt.
- Quality Gate áp dụng.
- Source directories và test directories.
- Module list và dependency mapping.
- Generated code/vendor exclusions có lý do.
- Coverage report path và format.
- Duplication/complexity analysis settings.
- Baseline mặc định cho project.
- Scanner properties không chứa secret.
- Thời gian timeout hoặc resource profile theo project.
- Owner và team chịu trách nhiệm.

### 3.2. Vì sao project cần quyền tùy chỉnh?

Một thư viện Java, một ứng dụng Kotlin và một dịch vụ đa ngôn ngữ có thể cần analyzer và test setup khác nhau. Một project có nhiều module có thể cần aggregate report; project khác chỉ có một module.

Tuy vậy, project chỉ nên tùy chỉnh các thuộc tính được policy tổ chức cho phép. Ví dụ, dự án có thể chọn profile Java phù hợp nhưng không tự ý tắt toàn bộ rule bảo mật bắt buộc.

### 3.3. Source scope là cấu hình có ảnh hưởng lớn

Source scope xác định file nào được phân tích. Exclusions có thể làm thay đổi coverage, duplication, issue count và complexity metrics.

Cấu hình dự án cần ghi:
- Source roots.
- Test roots.
- Generated source.
- Vendor code.
- Exclusion patterns.
- Module ownership.
- File extensions hoặc language settings.
- Phiên bản scope.

Không nên thêm exclusion rộng chỉ để làm Quality Gate Passed. Mọi thay đổi scope cần review và được thể hiện trong lịch sử metric.

### 3.4. Ví dụ cấu hình dự án

~~~yaml
project:
  key: "payment-service"
  repository: "payments/payment-service"
  language: "java"
  build_tool: "gradle"
  profile: "java-standard-v4"
  quality_gate: "new-code-baseline-v2"
  modules:
    - "payment-domain"
    - "payment-application"
    - "payment-api"
  source_scope:
    roots:
      - "src/main/java"
    tests:
      - "src/test/java"
    exclusions:
      - "build/generated/**"
  coverage:
    report_format: "jacoco-xml"
    report_path: "build/reports/jacoco/test/jacocoTestReport.xml"
  ownership:
    team: "payments-platform"
~~~

Đường dẫn và giá trị chỉ minh họa. Dự án thực tế cần xác minh source root, report path và module structure từ build output.

## 4. Cấu hình cấp nhánh (branch-level)

Nhánh thể hiện ngữ cảnh phát triển. Cùng một project có thể có main branch, feature branches, release branches và hotfix branches. Chúng có thể dùng chung profile nhưng khác baseline, merge policy hoặc mức độ kiểm tra.

### 4.1. Các loại nhánh thường gặp

| Loại nhánh | Mục đích | Cấu hình có thể khác |
|---|---|---|
| Main/default branch | Trạng thái tích hợp chính | Full analysis, project trend, default baseline |
| Feature branch | Phát triển thay đổi | PR metadata, diff analysis, New Code checks |
| Release branch | Ổn định phiên bản phát hành | Gate chặt hơn, regression suite, release baseline |
| Hotfix branch | Sửa lỗi khẩn cấp | Required checks tối thiểu không thể bỏ, quy trình phê duyệt nhanh |
| Maintenance branch | Duy trì phiên bản cũ | Analyzer/profile tương thích, baseline riêng nếu được duyệt |

Không phải dự án nào cũng cần tất cả loại nhánh. Điều quan trọng là policy phân biệt rõ ngữ cảnh, tránh để branch name tự quyết định các quyền nhạy cảm mà không có kiểm soát.

### 4.2. Branch context ảnh hưởng New Code

PR thường so sánh source branch với target branch. Nếu target branch sai hoặc SCM history thiếu, New Code scope có thể bị tính sai.

Cần xác minh:
- Branch nguồn và đích.
- PR identifier.
- Head SHA.
- Merge base hoặc reference branch.
- SCM metadata.
- Trạng thái base branch khi PR cập nhật.

Release branch có thể có baseline riêng theo phiên bản. Không nên dùng baseline feature branch để đánh giá release nếu policy yêu cầu so sánh với release predecessor.

### 4.3. Branch policy không nên làm yếu guardrail

Có thể yêu cầu release branch chạy full regression hoặc kiểm tra thêm coverage/issue. Hotfix có thể có quy trình nhanh, nhưng các kiểm soát bắt buộc về security hoặc artifact integrity vẫn phải được giữ.

Nếu cần ngoại lệ do sự cố khẩn cấp:
- Phạm vi ngoại lệ phải cụ thể.
- Người phê duyệt phải có thẩm quyền.
- Lý do và rủi ro phải được ghi nhận.
- Ngoại lệ có thời hạn.
- Có bước kiểm tra bù sau khi hotfix được triển khai.

### 4.4. Branch name không phải định danh policy đáng tin duy nhất

Tên branch có thể do developer tạo và có thể không tuân theo quy ước. Nên dùng branch protection, repository rules, PR target metadata và trusted CI context để xác định policy.

Ví dụ, không nên chỉ dựa vào tiền tố release/ trong tên nhánh để cấp quyền bỏ qua test hoặc dùng secret nhạy cảm.

## 5. Cấu hình cấp lần chạy (run-level)

Run-level configuration là dữ liệu và tham số cụ thể cho một lần thực thi CI hoặc analysis. Nó thường có thời gian sống ngắn và gắn với một pipeline run, job hoặc scanner invocation.

### 5.1. Những dữ liệu thường thuộc cấp lần chạy

- Commit SHA và branch/PR metadata.
- Pipeline run ID và attempt number.
- Build number.
- Analysis task ID.
- Workspace hoặc artifact path.
- Runner label và resource allocation.
- Thời gian bắt đầu, timeout và retry count.
- Biến môi trường không nhạy cảm.
- Đường dẫn report được tạo trong run.
- Feature flag phục vụ chẩn đoán nếu policy cho phép.
- Token được inject an toàn vào process, không ghi vào file/log.

### 5.2. Run-level không phải nơi lưu policy lâu dài

Một lần chạy có thể truyền commit SHA, PR number hoặc report path. Nó không nên âm thầm thay:
- Quality Profile.
- Quality Gate.
- Rule severity bắt buộc.
- Source exclusions dùng chung.
- Scanner version được duyệt.
- Required check policy.
- Baseline chính thức.

Nếu cần thay đổi các thiết lập đó, phải sửa cấu hình ở đúng scope và qua review. Nếu cho phép một tham số runtime override, cần allowlist cụ thể và ghi lại giá trị thực tế.

### 5.3. Ví dụ metadata của một lần chạy

~~~yaml
run:
  pipeline_id: "ci-5832"
  attempt: 1
  project_key: "payment-service"
  branch: "feature/refund-limit"
  pull_request: 418
  commit_sha: "c91d82a"
  target_branch: "main"
  analysis_id: "analysis-9201"
  reports:
    coverage: "build/reports/jacoco/test/jacocoTestReport.xml"
  started_at: "2026-12-13T10:15:00Z"
~~~

Các giá trị minh họa. Metadata cần được lấy từ CI platform và gắn với đúng run. Không dùng chuỗi thủ công không xác minh làm bằng chứng revision.

### 5.4. Run-specific parameters phải được kiểm tra

Một tham số như report path có thể được truyền lúc chạy. Cần xác minh:
- File thực sự tồn tại.
- File thuộc run hiện tại.
- File có định dạng hợp lệ.
- File đại diện đúng commit.
- Path không trỏ sang workspace hoặc artifact không được tin cậy.

Một tham số runtime sai có thể khiến scanner phân tích nhầm dữ liệu dù cấu hình project đúng.

## 6. Cách các phạm vi kế thừa và ghi đè lẫn nhau

Không có một thứ tự precedence duy nhất áp dụng cho mọi sản phẩm và mọi thuộc tính. Tổ chức cần lập bảng quyết định cho từng loại cấu hình.

Một mô hình tham khảo:

1. Tổ chức cung cấp guardrail và default.
2. Dự án chọn giá trị trong phạm vi được phép.
3. Nhánh bổ sung policy theo ngữ cảnh, có thể chặt hơn.
4. Lần chạy cung cấp context và tham số tạm thời đã được allowlist.
5. Hệ thống tạo effective configuration và ghi nhận nguồn của từng giá trị.

### 6.1. Phân loại thuộc tính theo chiến lược hợp nhất

| Loại thuộc tính | Chiến lược đề xuất | Ví dụ |
|---|---|---|
| Mandatory guardrail | Không được cấp dưới tắt | Security rule bắt buộc |
| Default | Cấp dưới được chọn giá trị khác nếu cho phép | Timeout mặc định |
| Allowlisted override | Chỉ override các key được liệt kê | Project chọn profile Java |
| Restrictive merge | Chỉ được bổ sung hoặc làm chặt hơn | Required checks, minimum threshold |
| Context-only | Cấp dưới cung cấp dữ liệu, không đổi policy | Commit SHA, PR number |
| Secret reference | Lấy từ secret manager theo quyền | Scanner token |
| Immutable version | Phải pin hoặc tham chiếu version đã duyệt | Scanner/analyzer version |

### 6.2. Ví dụ precedence cho threshold

Giả sử tổ chức yêu cầu New Code coverage tối thiểu 75%. Project có thể đặt 82% nếu muốn tiêu chuẩn cao hơn. Branch release có thể yêu cầu 85%. Run-level không được truyền giá trị 60% để làm gate dễ đạt.

Một cách hợp nhất là lấy mức tối thiểu nghiêm ngặt nhất trong các policy áp dụng:

\[
T_{\text{effective}} = \max(T_{\text{organization}}, T_{\text{project}}, T_{\text{branch}})
\]

Công thức này chỉ phù hợp với threshold dạng “minimum phải đạt”. Với maximum duplication, logic thường ngược lại:

\[
D_{\text{effective}} = \min(D_{\text{organization}}, D_{\text{project}}, D_{\text{branch}})
\]

Đây là mô hình policy minh họa; sản phẩm thực tế có thể không hỗ trợ hợp nhất tự động như vậy. Nếu không có chức năng, CI cần kiểm tra effective policy hoặc dùng cấu hình trung tâm.

### 6.3. Ví dụ rule enablement

Nếu tổ chức bắt buộc rule security X, project không được tắt rule đó. Project có thể bật thêm rule Y. Nhánh release có thể yêu cầu thêm rule Z hoặc gate nghiêm hơn. Lần chạy không được truyền tham số để bỏ X.

Cần phân biệt:
- Rule bị tắt bởi policy.
- Rule không áp dụng cho ngôn ngữ.
- Rule không có dữ liệu vì scanner lỗi.
- Finding không được phát hiện.

Không dùng trạng thái “không có finding” để che việc rule không được chạy.

### 6.4. Conflict phải tạo lỗi rõ ràng

Nếu project khai báo giá trị trái guardrail, hệ thống nên báo conflict và từ chối cấu hình hoặc áp dụng policy theo quy tắc đã công bố. Không nên âm thầm chọn một giá trị mà không để lại dấu vết, vì người vận hành sẽ không biết cấu hình nào thực sự có hiệu lực.

## 7. Quản trị Quality Profile và Quality Gate theo scope

Quality Profile và Quality Gate là hai cấu hình quan trọng nhưng có vai trò khác nhau.

### 7.1. Quality Profile

Profile định nghĩa rule và tham số phân tích:
- Rule ID.
- Enabled/disabled state.
- Severity hoặc impact.
- Parameters.
- Ngôn ngữ/analyzer.
- Profile version.
- Parent/template nếu có.

Tổ chức có thể cung cấp profile chuẩn; dự án chọn profile phù hợp và bổ sung rule được phép. Nếu profile được kế thừa, cần hiểu thay đổi ở profile cha có ảnh hưởng đến project nào.

### 7.2. Quality Gate

Gate định nghĩa điều kiện đánh giá:
- New Code coverage.
- New issues theo severity/category.
- Duplication.
- Security conditions.
- Complexity thresholds nếu nền tảng hỗ trợ.
- Required analysis completeness.
- Các điều kiện theo loại project hoặc branch.

Gate template có thể được tổ chức quản lý, còn project chỉ được chọn một gate trong danh sách được duyệt. Nếu cho phép project tạo gate riêng, cần có giới hạn và audit.

### 7.3. Branch-specific gate

Không phải nền tảng nào cũng hỗ trợ gate riêng theo nhánh. Nếu cần policy khác nhau cho release branch, có thể:
- Dùng branch-aware conditions nếu sản phẩm hỗ trợ.
- Dùng CI workflow riêng có required checks tương ứng.
- Dùng policy engine bên ngoài.
- Tạo project configuration riêng nếu kiến trúc và license cho phép.

Không nên giả định một thuộc tính branch-level tồn tại chỉ vì CI có branch name.

### 7.4. Run-level gate override nên bị hạn chế

Một pipeline run không nên tự thay Quality Gate bằng cách truyền property không được kiểm soát. Nếu có chế độ diagnostic hoặc dry-run, kết quả phải được gắn nhãn rõ và không được publish như required production check.

## 8. Quản trị source scope, baseline và exclusions

Source scope và baseline ảnh hưởng trực tiếp đến việc scanner đo phần mã nào và phân loại New Code ra sao.

### 8.1. Source scope chủ yếu thuộc project

Project xác định source roots, test roots, module list và exclusions. Tổ chức có thể đặt quy tắc cấm exclusion quá rộng hoặc yêu cầu review. Nhánh không nên tự thay source scope chỉ vì một PR muốn giảm metric.

### 8.2. Baseline có thể phụ thuộc branch

PR thường dùng target branch hoặc merge base. Main branch có thể dùng reference version hoặc previous analysis. Release branch có thể dùng release baseline theo chính sách.

Cần ghi rõ:
- Loại baseline.
- Branch/reference.
- Commit SHA hoặc version.
- Thời điểm hiệu lực.
- Quy tắc cập nhật.

### 8.3. Exclusion phải có owner và lý do

Ví dụ exclusion generated code có thể hợp lệ nếu source of truth là schema và code được sinh tự động. Tuy nhiên, exclusion không nên che code viết tay hoặc module có rủi ro.

Mọi thay đổi exclusion nên lưu:
- Pattern.
- Lý do.
- Người yêu cầu.
- Người phê duyệt.
- Project/module áp dụng.
- Ngày hiệu lực.
- Ngày review lại.

### 8.4. Run-level diff không được tự biến thành project scope

Một lần chạy PR có thể chỉ phân tích New Code hoặc một tập module bị ảnh hưởng. Điều đó không có nghĩa project source scope lâu dài đã thay đổi. Cần phân biệt:
- Project source scope.
- Branch analysis scope.
- Run-specific changed files.
- Incremental scanner scope.

Báo cáo phải ghi rõ loại scope để không nhầm partial result với Overall metric.

## 9. Quản trị biến môi trường, secret và quyền truy cập

Cấu hình inspection thường cần token để scanner gửi kết quả hoặc CI truy cập artifact. Phạm vi lưu và cấp secret cần được quản trị cẩn thận.

### 9.1. Phân cấp secret

Secret có thể được quản lý ở:
- Tổ chức: credential dùng chung cho runner hoặc service.
- Dự án/repository: token chỉ có quyền trên project đó.
- Environment: credential riêng cho release hoặc production-like job.
- Lần chạy: secret được inject vào process từ secret store theo context và permission.

Nên cấp quyền tối thiểu. Token chỉ đọc artifact không nên có quyền quản trị project; scanner token không nên có quyền thay đổi Quality Gate nếu chỉ cần submit analysis.

### 9.2. Không lưu secret trong file cấu hình

Không commit:
- Scanner token.
- Access token.
- Password.
- Private key.
- Credential của artifact repository.
- Webhook secret.

File cấu hình chỉ nên tham chiếu tên secret hoặc environment variable. Secret manager/CI platform chịu trách nhiệm cung cấp giá trị ở runtime.

### 9.3. Fork PR và untrusted code

PR từ fork hoặc nguồn không tin cậy có thể chạy code do bên ngoài đóng góp. Không tự động cấp secret nhạy cảm cho job chạy untrusted code. Cần tách:
- Job kiểm tra an toàn không cần secret.
- Job cần credential nhưng chỉ chạy trong trust boundary phù hợp.
- Job publish status bằng token có quyền tối thiểu.
- Approval hoặc protected environment nếu cần.

### 9.4. Không in secret vào log

Tránh echo biến môi trường, dump toàn bộ process environment hoặc bật debug log chứa token. Cần dùng masking của CI và kiểm tra công cụ không ghi credential vào report/artifact.

## 10. Cấu hình dưới dạng mã (configuration as code)

Khi có thể, nên lưu các thiết lập có thể version hóa trong repository hoặc repository cấu hình trung tâm. Điều này giúp review, audit và tái tạo thay đổi.

### 10.1. Những gì nên được version hóa

- CI workflow.
- Build tool configuration.
- Scanner properties không chứa secret.
- Module/source manifest.
- Rule profile reference hoặc profile export nếu sản phẩm hỗ trợ.
- Quality Gate template reference.
- Exclusion patterns.
- Baseline metadata.
- Policy validation scripts.
- Version catalog, dependency lock và wrapper metadata.

Không phải cấu hình nào cũng nên lưu cùng repository source. Credential và thiết lập server-side có thể nằm trong hệ thống quản trị riêng; cần lưu reference và version để truy vết.

### 10.2. Central templates và project overlays

Một cấu trúc tham khảo:

~~~text
quality-governance/
  organization/
    mandatory-policy.yml
    approved-tools.yml
  templates/
    java-profile.yml
    new-code-gate.yml
  projects/
    payment-service.yml
    reporting-worker.yml
  schemas/
    project-config.schema.json
  scripts/
    validate-effective-config
~~~

Project overlay chỉ khai báo những khác biệt được phép. Khi template thay đổi, CI có thể phát hiện project nào bị ảnh hưởng và yêu cầu review nếu effective configuration thay đổi.

### 10.3. Validate cấu hình trước khi chạy scanner

Có thể kiểm tra:
- Schema và kiểu dữ liệu.
- Project key hợp lệ.
- Profile/gate nằm trong danh sách được duyệt.
- Exclusion không vượt policy.
- Scanner version được pin.
- Secret chỉ là reference.
- Branch policy được định nghĩa.
- Run metadata có các trường bắt buộc.

Nếu validation thất bại, pipeline nên dừng trước bước analysis và thông báo key xung đột.

### 10.4. Không tạo cấu hình hiệu lực bằng merge mơ hồ

YAML merge, environment substitution hoặc CLI properties có thể làm giá trị cuối khác file được review. Nên có bước xuất effective configuration đã resolve (đã loại bỏ secret) để reviewer biết chính xác những gì scanner sẽ nhận.

## 11. Quản lý phiên bản và thay đổi cấu hình

Cấu hình là một phần của hệ thống kiểm soát chất lượng. Thay đổi rule, gate hoặc scope có thể làm kết quả analysis thay đổi dù source không đổi.

### 11.1. Version hóa các thành phần quan trọng

Nên quản lý phiên bản cho:
- Quality Profile.
- Quality Gate.
- Scanner và analyzer.
- Build plugin.
- Source scope/exclusions.
- Baseline definition.
- CI template.
- Policy schema.

Tên version có thể là tag, revision hoặc immutable ID tùy hệ thống. Tránh dùng alias như **latest** cho pipeline cần tái lập nếu alias có thể trỏ sang nội dung khác theo thời gian.

### 11.2. Thay đổi cấu hình cần review như code

Một pull request sửa gate threshold hoặc exclusions có thể ảnh hưởng nhiều repository. Review nên xem:
- Mục đích thay đổi.
- Dự án/nhánh bị ảnh hưởng.
- Metric nào thay đổi.
- Kết quả trước/sau trên sample project.
- Tương thích với scanner version.
- Cách rollback.
- Owner và ngày hiệu lực.

### 11.3. Rollout theo giai đoạn

Với thay đổi lớn:
1. Thử trên một repository đại diện.
2. Chạy ở chế độ quan sát nếu có.
3. So sánh effective configuration và metric.
4. Thu thập false positive hoặc lỗi tích hợp.
5. Điều chỉnh template.
6. Mở rộng theo nhóm project.
7. Bật enforcement sau khi xác minh.

Không nên đổi đồng loạt mọi repository mà không có kiểm tra tác động, trừ khi thay đổi là biện pháp khẩn cấp đã được phê duyệt.

### 11.4. Rollback

Cần biết:
- Version cấu hình trước.
- Project và branch đã nhận version mới.
- Cách khôi phục template hoặc profile.
- Có cần rerun analysis không.
- Required checks có bị ảnh hưởng không.
- Metric lịch sử có cần chú thích không.

Rollback cấu hình không xóa analysis cũ. Cần giữ audit trail để biết kết quả trước và sau được tạo theo policy nào.

## 12. Drift detection và kiểm tra cấu hình hiệu lực

Configuration drift xảy ra khi cấu hình thực tế lệch khỏi cấu hình được phê duyệt. Drift có thể do thay đổi thủ công trên giao diện, project override không được review, scanner CLI truyền tham số khác hoặc template trung tâm đã đổi nhưng project chưa cập nhật.

### 12.1. Những dấu hiệu drift

- Profile của project không còn khớp template.
- Quality Gate bị đổi threshold.
- Rule bắt buộc bị tắt.
- Exclusion mới xuất hiện.
- Scanner version thay đổi ngoài lịch.
- Branch protection mất required check.
- CI workflow dùng template cũ.
- Run-level property ghi đè policy.
- Baseline reference thay đổi.
- Project không còn gửi metric bắt buộc.

### 12.2. So sánh desired state và actual state

Có thể duy trì hai bản:
- **Desired state:** cấu hình đã được review và phê duyệt.
- **Actual/effective state:** cấu hình thực tế mà scanner và CI sử dụng.

Một job định kỳ có thể:
1. Đọc cấu hình server-side qua API hoặc export.
2. Resolve project overlays.
3. Loại secret value, giữ secret reference.
4. So sánh với desired state.
5. Báo khác biệt.
6. Chặn thay đổi nguy hiểm hoặc tạo remediation task.

Không nên chỉ so sánh file trong Git nếu một số cấu hình có thể được thay đổi trực tiếp trên UI.

### 12.3. Phân loại drift

| Mức | Ví dụ | Xử lý |
|---|---|---|
| Critical | Tắt security gate bắt buộc | Khôi phục hoặc chặn pipeline |
| High | Bỏ required analysis check | Điều tra và sửa ngay |
| Medium | Project dùng profile cũ | Lập kế hoạch nâng cấp |
| Low | Timeout khác default nhưng được cho phép | Ghi nhận hoặc giữ theo exception |
| Informational | Description hoặc label khác | Cập nhật khi phù hợp |

Mức độ cụ thể cần theo risk model của tổ chức.

## 13. Lưu effective configuration và bằng chứng của mỗi analysis

Khi kết quả Quality Gate bị tranh luận, nhóm cần tái tạo được các điều kiện mà analysis đã sử dụng.

### 13.1. Effective configuration snapshot

Nên lưu hoặc tham chiếu:
- Organization policy version.
- Project config revision.
- Branch policy/version.
- Run metadata.
- Scanner/analyzer versions.
- Quality Profile ID/version.
- Quality Gate ID/version.
- Source scope/exclusions version.
- Baseline reference.
- Các tham số runtime đã resolve.
- Trạng thái validation.

Không lưu secret value. Chỉ lưu tên secret reference, scope và version/rotation identifier nếu hệ thống cho phép.

### 13.2. Analysis manifest

Ví dụ:

~~~yaml
analysis:
  project_key: "payment-service"
  branch: "feature/refund-limit"
  commit_sha: "c91d82a"
  pipeline_run_id: "ci-5832"
  configuration:
    organization_policy: "org-policy-v7"
    project_config_revision: "8b12f0d"
    branch_policy: "pr-policy-v3"
    quality_profile: "java-standard-v4"
    quality_gate: "new-code-baseline-v2"
    source_scope: "scope-v5"
    scanner_version: "approved-version"
  baseline:
    reference: "main"
    commit_sha: "6a0b31d"
  result:
    data_readiness: "passed"
    analysis_status: "completed"
    quality_gate: "passed"
~~~

Ví dụ này không phải schema của một scanner cụ thể. Manifest cần dùng định danh thực tế do CI và analysis platform trả về.

### 13.3. Gắn report với cấu hình và revision

Coverage report, test report và scanner result phải gắn với cùng commit/run. Nếu report thuộc commit cũ nhưng effective config snapshot thuộc commit mới, analysis không thể tái lập.

Cần lưu:
- Artifact ID hoặc checksum.
- Pipeline run ID.
- Commit SHA.
- Analysis task ID.
- Timestamp.
- Config version.

### 13.4. Bảo vệ integrity của manifest

Nếu manifest được dùng làm bằng chứng audit:
- Chỉ job tin cậy được ghi.
- Lưu ở artifact store có kiểm soát quyền.
- Có retention policy.
- Không chứa secret.
- Có thể dùng checksum hoặc chữ ký nếu quy trình yêu cầu.
- Không cho phép job chạy untrusted PR sửa manifest sau khi tạo.

## 14. Ví dụ xuyên suốt: cấu hình inspection cho payment service

Một tổ chức quản lý nhiều Java service. Chính sách chung quy định:
- Security rules bắt buộc không được tắt.
- Scanner version phải nằm trong danh sách đã duyệt.
- Mọi PR cần publish analysis status.
- New Code coverage phải đạt ngưỡng tối thiểu chung.
- Exclusion phải có owner và review.

Dự án payment service:
- Chọn profile Java chuẩn.
- Thêm rule riêng cho module payment-domain.
- Khai báo ba module và source roots.
- Dùng JaCoCo XML cho coverage.
- Theo dõi Overall metrics trên main branch.

Nhánh feature:
- Gửi PR metadata và target branch.
- Dùng New Code scope so với main.
- Chạy unit test và consumer checks liên quan.

Lần chạy:
- Nhận commit SHA, PR number, pipeline ID.
- Tải coverage report của đúng run.
- Inject scanner token từ secret store.
- Gửi analysis và chờ Quality Gate result.

### 14.1. Một xung đột cấu hình

Giả sử project config khai báo coverage minimum 70%, trong khi tổ chức quy định tối thiểu 75%. Run-level parameter lại truyền 60%.

Nếu policy quy định organization minimum là guardrail:
- Project 70% không đáp ứng guardrail.
- Run-level 60% không được phép ghi đè.
- Effective minimum phải là 75% hoặc cấu hình phải bị từ chối với lỗi rõ ràng.
- Analysis không được báo Passed dựa trên threshold 60%.

Nếu project muốn đặt 82%, giá trị này có thể được chấp nhận vì chặt hơn mức tổ chức. Nếu release branch yêu cầu 85%, branch policy có thể nâng mức theo mô hình restrictive merge đã công bố.

### 14.2. Một lần chạy sai revision

Một rerun tải report coverage từ artifact của commit trước:
- Project config vẫn đúng.
- Branch policy vẫn đúng.
- Run metadata có commit mới.
- Coverage artifact có commit SHA cũ.

Data validation phải đánh dấu artifact stale hoặc invalid. Không dùng report cũ chỉ vì project, branch và file path giống nhau.

### 14.3. Một thay đổi thủ công trên UI

Quản trị viên vô tình tắt rule security trên project:
- Desired state trong repository vẫn bật rule.
- Actual state trên server đã tắt.
- Drift detection phát hiện chênh lệch.
- Hệ thống khôi phục hoặc chặn analysis theo policy.
- Audit trail ghi ai thay đổi và khi nào.

Đây là lý do cần so sánh actual configuration thay vì chỉ review file trong Git.

## 15. Anti-pattern trong quản trị cấu hình

1. **Coi mọi cấp đều có quyền ghi đè:** guardrail có thể bị vô hiệu hóa.
2. **Dùng một precedence rule cho mọi key:** threshold, secret, scope và context có semantics khác nhau.
3. **Để run-level override Quality Gate:** một lần chạy có thể làm yếu policy.
4. **Cấu hình thủ công không lưu lịch sử:** không thể tái lập kết quả.
5. **Dùng alias latest cho scanner:** cùng pipeline có thể dùng phiên bản khác nhau theo thời gian.
6. **Để project tự tắt rule bắt buộc:** tạo khoảng trống kiểm soát.
7. **Branch name tự cấp quyền:** tên nhánh không chứng minh trust level.
8. **Lưu secret trong YAML hoặc log:** làm lộ credential.
9. **Không pin baseline hoặc source scope:** New Code metrics thay đổi khó giải thích.
10. **Chỉ so sánh Git config:** bỏ sót thay đổi server-side trên UI.
11. **Không lưu effective configuration:** không biết scanner nhận giá trị nào.
12. **Gộp default với mandatory policy:** hoặc quá cứng hoặc quá lỏng.
13. **Không kiểm tra project overlay:** template trung tâm thay đổi nhưng dự án lệch chuẩn.
14. **Thay gate không thử nghiệm:** nhiều PR có thể bị chặn bất ngờ.
15. **Không có rollback:** thay đổi lỗi kéo dài thời gian gián đoạn.
16. **Không version hóa exclusions:** metric có thể cải thiện giả tạo.
17. **Dùng report của run khác:** kết quả không còn gắn với revision hiện tại.

## 16. Checklist quản trị cấu hình theo bốn phạm vi

Trước khi triển khai hoặc thay đổi cấu hình inspection, hãy kiểm tra:

- [ ] Tổ chức đã phân biệt guardrail với default.
- [ ] Có owner cho policy, profile, gate và CI templates.
- [ ] Danh sách scanner/analyzer/plugin được duyệt và có version.
- [ ] Dự án có project key, owner, ngôn ngữ và build tool rõ ràng.
- [ ] Project profile/gate nằm trong phạm vi được phép.
- [ ] Source roots, test roots, module list và exclusions được version hóa.
- [ ] Branch policy phân biệt main, PR, release và hotfix khi cần.
- [ ] Branch context lấy từ metadata tin cậy, không chỉ từ tên nhánh.
- [ ] Run metadata có commit SHA, pipeline ID và analysis ID.
- [ ] Run-level override chỉ áp dụng với key được allowlist.
- [ ] Secret được inject từ secret store và không ghi vào log.
- [ ] Có quy tắc precedence riêng theo loại thuộc tính.
- [ ] Conflict với mandatory guardrail được phát hiện rõ.
- [ ] Quality Profile và Quality Gate có version hoặc immutable ID.
- [ ] Baseline và New Code definition được xác định rõ.
- [ ] Effective configuration được resolve và lưu không chứa secret.
- [ ] Report/artifact gắn với đúng commit và run.
- [ ] Desired state được so sánh với actual state.
- [ ] Drift có phân loại severity, owner và hành động.
- [ ] Thay đổi cấu hình có review, rollout và rollback.
- [ ] Analysis manifest đủ để tái lập quyết định.
- [ ] Audit trail ghi người thay đổi, thời điểm và lý do.

## Kết luận

Cấu hình toàn tổ chức, dự án, nhánh và lần chạy phục vụ những mục đích khác nhau. Tổ chức đặt guardrail và default; dự án chọn profile, gate và source scope phù hợp; nhánh xác định ngữ cảnh PR hoặc release; lần chạy cung cấp revision và dữ liệu thực thi cụ thể. Cấu hình hiệu lực phải được hợp nhất theo semantics của từng thuộc tính: guardrail không được ghi đè, default có thể tùy chỉnh, threshold có thể chỉ được làm chặt hơn, context chỉ cung cấp dữ liệu và secret phải lấy từ kho an toàn. Khi version hóa profile/gate/scope, kiểm tra drift, lưu effective configuration và gắn report với đúng commit/run, nhóm có thể giải thích và tái lập kết quả inspection. Điều này giúp nhiều dự án dùng chung chuẩn chất lượng mà vẫn giữ được khác biệt hợp lý theo codebase và vòng đời phát triển.
