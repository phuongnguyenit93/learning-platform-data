# Tách quyền xem kết quả khỏi quyền làm thay đổi chính sách

Trong continuous inspection, nhiều người cần xem finding, test report, coverage, duplication, complexity và trạng thái quality gate để hoàn thành công việc. Chỉ một số vai trò cần quyền thay đổi rule, quality profile, ngưỡng gate, exclusion hoặc chính sách ngoại lệ. Nếu mọi người có quyền xem đều có thể sửa chính sách, một developer có thể vô tình hoặc cố ý làm yếu điều kiện kiểm tra, khiến pipeline báo đạt mà không còn bảo vệ chất lượng như tổ chức mong muốn.

Vì vậy, quyền đọc kết quả cần được tách khỏi quyền thay đổi chính sách. Developer và reviewer có thể cần xem report để hiểu tác động của thay đổi. Repository maintainer có thể quản lý một số cấu hình trong phạm vi repository. Quality owner hoặc security owner chịu trách nhiệm phê duyệt rule và gate. Platform administrator quản trị nền tảng và quyền truy cập. Service account chỉ cần quyền chạy phân tích và gửi kết quả.

Bài học này giải thích cách thiết kế phân quyền theo vai trò và phạm vi, áp dụng nguyên tắc quyền tối thiểu, bảo vệ cấu hình pipeline, kiểm soát thay đổi policy, quản lý service account và lưu audit trail. Mục tiêu là để mọi người có đủ quyền thực hiện công việc nhưng không thể tự ý làm thay đổi tiêu chuẩn mà họ đang được đánh giá.

## 1. Vì sao phải tách quyền xem và quyền thay đổi chính sách?

Kết quả inspection và chính sách inspection có vai trò khác nhau.

- **Kết quả:** finding, severity, trạng thái issue, coverage report, test report, metric, log và quality gate result của một lần phân tích.
- **Chính sách:** rule được bật, quality profile, threshold, exclusion, điều kiện gate, baseline, quyền suppress và quy trình exception.

Một người đọc kết quả cần biết mã có đạt yêu cầu hay không. Người thay đổi chính sách có quyền quyết định yêu cầu nào được áp dụng. Nếu hai quyền này được cấp mặc định cùng nhau, có thể xảy ra các tình huống:

- Developer tắt rule đang làm PR thất bại để merge thay đổi của mình.
- Người review hạ severity hoặc nới coverage threshold mà không có phê duyệt.
- Pipeline dùng token quản trị để vừa chạy scan vừa sửa quality gate.
- Một PR thay đổi file cấu hình CI và tự bỏ qua bước security scan.
- Người có quyền suppress finding tự đóng finding thuộc phần mã mình vừa sửa mà không có review độc lập.
- Một tài khoản bị lộ có thể đọc report, sửa policy và xóa dấu vết nếu quyền quá rộng.

Tách quyền giúp giảm nguy cơ xung đột lợi ích, hạn chế tác động của tài khoản bị xâm phạm và giữ được tính nhất quán của tiêu chuẩn chất lượng.

### 1.1. Ba câu hỏi cần trả lời

Khi thiết kế quyền, hãy tách ba câu hỏi:

1. Ai được xem dữ liệu inspection?
2. Ai được thay đổi cách hệ thống đánh giá dữ liệu đó?
3. Ai được phê duyệt và đưa thay đổi policy vào hiệu lực?

Không nhất thiết ba nhóm phải hoàn toàn khác nhau trong mọi tổ chức. Tuy nhiên, các quyền cần được xác định riêng để có thể cấp, thu hồi và audit độc lập.

## 2. Phân biệt dữ liệu kết quả với cấu hình chính sách

Không phải mọi thông tin hiển thị trên dashboard đều có cùng mức nhạy cảm hoặc cùng quyền quản trị.

| Đối tượng | Ví dụ | Quyền thường cần |
|---|---|---|
| Summary report | Trạng thái gate, số finding, coverage tổng hợp | Read |
| Finding detail | Rule, severity, file, dòng mã, mô tả | Read finding |
| Source snippet | Đoạn mã nằm trong finding | Read code context theo quyền repository |
| Build/test report | Test pass/fail, stack trace, log | Read report hoặc CI log |
| Quality profile | Danh sách rule và tham số | Read policy |
| Rule activation | Bật/tắt rule, thay tham số | Policy write |
| Quality gate | Điều kiện, ngưỡng, phạm vi đánh giá | Gate administration |
| Exclusion | Loại file, module hoặc đường dẫn khỏi scan | Scope administration |
| Exception/suppression | Chấp nhận finding hoặc loại trừ có kiểm soát | Exception management |
| Baseline | Mốc so sánh finding và mã mới | Baseline administration |
| User/role mapping | Ai có quyền gì | Access administration |
| Audit log | Lịch sử truy cập và thay đổi | Audit read, thường độc lập với policy write |

Một người có quyền đọc quality profile có thể hiểu tiêu chuẩn đang áp dụng mà không có quyền sửa nó. Tương tự, quyền xem finding không mặc nhiên cho phép xem toàn bộ source code hoặc log có thể chứa dữ liệu nhạy cảm.

### 2.1. Read-only không có nghĩa mọi dữ liệu đều công khai

Quyền xem cũng cần phân cấp:
- Xem trạng thái tổng hợp.
- Xem finding chi tiết.
- Xem code snippet.
- Xem build log và artifact.
- Xem security finding hoặc dữ liệu restricted.
- Xem audit log.

Một reviewer có thể cần đọc finding trong PR nhưng không cần quyền export toàn bộ source hoặc xem report của repository khác. Cần áp dụng phạm vi repository, project, team và độ nhạy dữ liệu.

## 3. Nguyên tắc quyền tối thiểu

Least privilege yêu cầu mỗi người và mỗi service chỉ có quyền cần thiết để thực hiện nhiệm vụ được giao, trong phạm vi và thời gian phù hợp.

Khi áp dụng vào continuous inspection:

- Developer được xem kết quả của repository họ làm việc và xử lý finding theo workflow.
- Reviewer được đọc report và xác nhận thay đổi mã.
- Repository maintainer có thể quản lý cấu hình repository trong phạm vi được giao.
- Quality owner quản lý chuẩn rule/profile/gate.
- Security owner phê duyệt thay đổi liên quan đến security policy.
- Platform administrator vận hành dịch vụ và quản lý integration.
- Auditor đọc lịch sử và bằng chứng nhưng không sửa chính sách.
- CI service account chỉ chạy analysis và publish status.

### 3.1. Cấp quyền theo nhiệm vụ

Không cấp quyền quản trị toàn cục chỉ vì một người cần xử lý một tác vụ cụ thể. Ví dụ:
- Cần xem report: cấp report read.
- Cần xác nhận false positive: cấp quyền disposition theo phạm vi hoặc dùng approval workflow.
- Cần sửa threshold: yêu cầu policy change permission.
- Cần thêm repository: cấp project onboarding permission.
- Cần cấu hình token: dùng quyền integration administration.

### 3.2. Quyền có phạm vi

Một quyền có thể được giới hạn theo:
- Tổ chức hoặc tenant.
- Project/repository.
- Nhóm hoặc team.
- Branch hoặc môi trường.
- Loại finding.
- Loại policy.
- Thời gian hiệu lực.

Quyền sửa rule toàn tổ chức có tác động lớn hơn quyền sửa một cấu hình dự án. Nên cấp phạm vi hẹp nhất đáp ứng công việc.

### 3.3. Quyền tạm thời

Một số thao tác cần quyền cao nhưng không thường xuyên, như migration profile hoặc thay đổi gate toàn tổ chức. Có thể cấp quyền tạm thời theo quy trình:
1. Người dùng yêu cầu quyền kèm mục đích.
2. Owner phê duyệt phạm vi và thời hạn.
3. Hệ thống cấp quyền đúng scope.
4. Ghi audit event.
5. Tự động thu hồi khi hết hạn hoặc hoàn thành công việc.
6. Review kết quả và thay đổi đã thực hiện.

Quyền tạm thời giảm nguy cơ tài khoản giữ quyền cao không cần thiết trong thời gian dài.

## 4. RBAC: phân quyền theo vai trò

Role-Based Access Control (RBAC) gán tập quyền cho role, sau đó gán role cho người dùng hoặc nhóm. Cách này giúp quản lý nhất quán thay vì cấp từng permission thủ công cho từng tài khoản.

Một mô hình role có thể gồm:

- **Viewer:** xem trạng thái tổng hợp và report được phép.
- **Developer:** xem finding, report của repository được cấp quyền và cập nhật trạng thái xử lý được cho phép.
- **Reviewer:** đọc diff, finding, test và quality gate; thực hiện review.
- **Repository maintainer:** quản lý một số cấu hình repository, thành viên và workflow.
- **Quality policy owner:** quản lý rule, profile, gate và baseline theo phạm vi được giao.
- **Security policy owner:** review và phê duyệt security rule, security exception.
- **Platform administrator:** quản trị analyzer, runner, integration, storage và hệ thống identity.
- **Auditor:** đọc audit log, policy history và evidence.
- **CI service account:** chạy scan, tải artifact cần thiết và cập nhật status.

Tên role trong sản phẩm có thể khác. Cần ánh xạ permission thực tế thay vì dựa vào tên role do vendor đặt.

### 4.1. Ma trận quyền minh họa

| Hành động | Viewer | Developer | Reviewer | Repo maintainer | Quality owner | Security owner | Platform admin | Auditor | CI account |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Xem summary report | Có | Có | Có | Có | Có | Có | Có | Có | Theo nhu cầu |
| Xem finding chi tiết | Có | Có | Có | Có | Có | Có | Có | Có | Không cần |
| Xem code snippet | Theo scope | Theo scope | Theo scope | Theo scope | Theo scope | Theo scope | Theo policy | Theo policy | Không cần |
| Xem quality profile | Có | Có | Có | Có | Có | Có | Có | Có | Không cần |
| Sửa rule/profile | Không | Không | Không | Theo ủy quyền | Có | Theo phạm vi security | Có thể vận hành, không tự phê duyệt policy | Không | Không |
| Sửa quality gate | Không | Không | Không | Theo ủy quyền | Có | Với gate security | Có thể triển khai theo phê duyệt | Không | Không |
| Tạo exception | Không | Yêu cầu | Đề xuất | Theo policy | Theo policy | Với security finding | Không mặc nhiên | Không | Không |
| Phê duyệt exception | Không | Không | Theo policy | Theo phạm vi | Theo phạm vi | Với security risk | Không mặc nhiên | Không | Không |
| Quản lý user/role | Không | Không | Không | Theo project | Không mặc nhiên | Không mặc nhiên | Có | Không | Không |
| Chạy analysis | Không | Có thể yêu cầu | Có thể yêu cầu | Có thể yêu cầu | Có thể yêu cầu | Có thể yêu cầu | Có thể vận hành | Không | Có |
| Publish status | Không | Không | Không | Không | Không | Không | Theo integration | Không | Có |
| Đọc audit log | Không | Theo scope | Theo scope | Theo scope | Theo scope | Theo scope | Có | Có | Không |

Đây là ma trận tham khảo. Một số sản phẩm gộp nhiều quyền vào cùng role hoặc không hỗ trợ tách nhỏ. Nếu sản phẩm không thể tách quyền quan trọng, cần xem xét workflow approval bên ngoài hoặc chọn phương án khác.

### 4.2. Tránh role quá rộng

Role như Admin hoặc Owner thường có nhiều quyền hơn mức công việc cần. Không nên gán role đó cho tất cả maintainer chỉ để họ có thể xem dashboard hoặc retry scan.

Nếu nền tảng chỉ cung cấp role rộng, hãy:
- Tách nhóm người dùng theo project.
- Dùng service account riêng cho integration.
- Đưa policy change qua repository có protected branch.
- Yêu cầu approval độc lập.
- Ghi audit và review quyền định kỳ.
- Đánh giá giới hạn sản phẩm trong PoC.

## 5. ABAC và điều kiện truy cập theo ngữ cảnh

Attribute-Based Access Control (ABAC) quyết định quyền dựa trên thuộc tính của người dùng, tài nguyên và ngữ cảnh truy cập.

Ví dụ thuộc tính:
- User thuộc team Payments.
- Repository được gắn nhãn Restricted.
- Finding thuộc nhóm Security.
- Branch là main.
- Request đến từ CI runner đã xác thực.
- Quyền tạm thời còn hiệu lực.
- Người yêu cầu không phải người phê duyệt.

ABAC có thể bổ sung cho RBAC khi tổ chức cần kiểm soát theo mức nhạy cảm, môi trường hoặc trạng thái workflow.

### 5.1. Ví dụ chính sách

- Developer thuộc team Payments được xem finding của repository Payments.
- Developer không được xem report restricted của team khác.
- Security owner được review security finding trên các repository trong phạm vi tổ chức.
- Chỉ policy owner mới được sửa threshold production gate.
- Một người không được tự phê duyệt exception do chính mình tạo nếu quy trình yêu cầu độc lập.
- CI account chỉ được publish status cho repository đã được cấp quyền.

Không nên tạo policy quá phức tạp đến mức không thể giải thích hoặc audit. Mỗi điều kiện nên có owner và lý do.

## 6. Separation of duties: tách người đề xuất, thực hiện và phê duyệt

Separation of duties (SoD) là nguyên tắc phân chia các bước nhạy cảm cho nhiều vai trò để giảm khả năng một người tự thay đổi kiểm soát rồi tự xác nhận rằng kiểm soát đã đạt.

Ví dụ với thay đổi quality gate:
1. Developer hoặc maintainer đề xuất thay đổi.
2. Quality owner review tác động.
3. Security owner tham gia nếu thay đổi liên quan security gate.
4. Reviewer độc lập phê duyệt.
5. Pipeline có quyền triển khai cấu hình đã được duyệt.
6. Audit log ghi lại policy revision và người phê duyệt.

Không phải mọi thay đổi đều cần nhiều cấp phê duyệt. Mức SoD nên tỷ lệ với tác động. Thay đổi mô tả dashboard có thể không cần cùng quy trình với việc tắt rule bảo mật toàn tổ chức.

### 6.1. Các tình huống nên yêu cầu phê duyệt độc lập

- Tắt hoặc hạ severity của security rule.
- Nới coverage threshold bắt buộc.
- Thay đổi điều kiện quality gate trên main/release.
- Mở rộng exclusion cho source path.
- Tạo exception cho vulnerability.
- Thay đổi quyền quản trị.
- Xóa hoặc sửa audit evidence.
- Thay đổi pipeline để bỏ qua analyzer.
- Thay đổi retention hoặc export dữ liệu restricted.

### 6.2. Người triển khai không nhất thiết là người phê duyệt

Platform administrator có thể triển khai policy đã được phê duyệt mà không có quyền tự quyết định policy. Điều này tách trách nhiệm vận hành khỏi trách nhiệm đặt chuẩn.

Tương tự, developer có thể đề xuất exception và cung cấp bằng chứng nhưng người sở hữu rủi ro hoặc reviewer độc lập cần quyết định theo chính sách.

## 7. Bảo vệ rule, quality profile và quality gate

Policy là một phần của hệ thống kiểm soát. Thay đổi policy cần được quản lý như thay đổi mã quan trọng.

### 7.1. Rule và quality profile

Rule xác định mẫu vấn đề được phát hiện. Quality profile chọn rule, tham số và cấu hình áp dụng cho ngôn ngữ hoặc dự án.

Những thay đổi nhạy cảm:
- Tắt rule.
- Hạ mức severity.
- Nới threshold.
- Thay tham số để giảm số finding.
- Thay đổi ngôn ngữ hoặc phạm vi áp dụng.
- Thêm exclusion.
- Thay đổi cách xử lý generated code.
- Thay đổi rule mapping khi nâng analyzer.

Nên lưu profile trong version control hoặc export snapshot có version để review diff và phục hồi.

### 7.2. Quality gate

Quality gate xác định điều kiện để một commit, PR hoặc branch được coi là đạt. Những thay đổi gate có thể ảnh hưởng trực tiếp đến việc merge hoặc release.

Cần bảo vệ:
- Điều kiện bắt buộc.
- Threshold coverage.
- Finding severity được phép.
- Điều kiện new-code.
- Security condition.
- Trạng thái khi thiếu report hoặc scan error.
- Phạm vi branch/repository.
- Cơ chế exception.

Một thay đổi gate không nên được thực hiện bằng thao tác UI không có lịch sử. Nếu sản phẩm chỉ cho phép sửa qua UI, cần bật audit log, quy trình approval và export policy revision sau thay đổi.

### 7.3. Policy as code

Khi có thể, lưu policy và cấu hình pipeline trong repository được bảo vệ. Ví dụ:

~~~yaml
quality_policy:
  version: 4
  scope:
    repositories:
      - order-service
  required_checks:
    unit_tests: required
    coverage_report: required
    static_analysis: required
  gates:
    new_critical_findings: 0
    min_new_code_coverage: 0.80
  policy_change:
    require_review: true
    required_owners:
      - quality-platform
      - security
~~~

Đây là ví dụ minh họa cấu trúc, không phải schema chuẩn của một analyzer cụ thể. Ngưỡng và tên trường cần được chuyển sang định dạng mà công cụ hỗ trợ.

Policy as code giúp:
- Review thay đổi qua diff.
- Gắn policy revision với commit.
- Dùng CODEOWNERS hoặc approval rule.
- Chạy validation trước khi áp dụng.
- Rollback khi policy mới gây lỗi.
- Audit người đề xuất và người phê duyệt.

## 8. Bảo vệ chính pipeline khỏi việc tự hạ tiêu chuẩn

Nếu PR có thể sửa file pipeline để bỏ bước scan hoặc đổi điều kiện gate rồi tự merge, việc kiểm tra chất lượng có thể bị vô hiệu hóa ngay trong thay đổi đang được kiểm tra.

Cần bảo vệ các thành phần:
- CI workflow definitions.
- Build scripts và plugin configuration.
- Quality profile và policy files.
- Scanner invocation và report upload.
- Branch protection và required checks.
- CODEOWNERS hoặc approval configuration.
- Secret, token và service connection.
- Script có quyền thay đổi trạng thái gate.

### 8.1. Protected branch và required review

Có thể áp dụng:
- Branch protection cho main và release branch.
- Required review của code owner đối với file pipeline/policy.
- Required status checks.
- Không cho phép force push hoặc xóa branch được bảo vệ.
- Yêu cầu cập nhật branch trước merge nếu cần.
- Giới hạn quyền bypass cho một nhóm rất nhỏ.
- Audit mọi lần bypass.

Các tính năng cụ thể phụ thuộc Git hosting. Cần kiểm tra policy thực tế, vì chỉ có file CODEOWNERS mà không bật required review thì chưa chắc đã bảo vệ được thay đổi.

### 8.2. Pipeline definition từ nhánh tin cậy

Với PR đến từ fork hoặc source branch không tin cậy, không nên cấp secret hoặc quyền ghi rộng cho code do PR kiểm soát. Có thể:
- Chạy job untrusted với quyền read-only.
- Dùng runner cô lập.
- Không đưa secret vào job chạy code không tin cậy.
- Tách bước build/test với bước publish status có quyền ghi.
- Chỉ dùng policy từ protected branch hoặc trusted context.
- Yêu cầu maintainer approval trước job cần quyền cao.

Không nên để PR sửa pipeline rồi tự cấp quyền truy cập secret hoặc thay đổi policy đang được áp dụng cho chính PR đó.

### 8.3. Required checks phải được quản lý độc lập

Một PR không nên tự bỏ required check bằng cách đổi tên job hoặc xóa workflow mà không có approval. Branch protection cần tham chiếu status check ổn định và được quản lý bởi owner có trách nhiệm.

Khi đổi tên workflow hoặc job, cần cập nhật branch protection có kiểm soát và xác minh required check mới thực sự chạy.

## 9. Quyền của service account và automation

Service account là danh tính máy dùng cho CI, scanner, webhook hoặc đồng bộ dữ liệu. Tài khoản này không nên dùng quyền của một người quản trị.

### 9.1. Tách quyền chạy scan và quyền quản trị policy

Một CI account thường chỉ cần:
- Đọc source của repository được cấp.
- Tải dependency hoặc artifact cần thiết.
- Gửi analysis report.
- Cập nhật status/check cho commit.
- Đọc policy cần thiết để chạy scan.

Nó thường không cần:
- Tạo hoặc xóa user.
- Sửa quality profile.
- Thay đổi quality gate.
- Suppress finding.
- Xóa report history.
- Sửa audit log.
- Quản trị toàn bộ tổ chức.

### 9.2. Tách service account theo chức năng

Có thể dùng danh tính riêng cho:
- Scanner execution.
- Report upload.
- PR status publishing.
- Policy deployment.
- Dashboard data export.
- User provisioning.

Nếu một token bị lộ, phạm vi ảnh hưởng sẽ nhỏ hơn. Việc phân tách cũng giúp log xác định chính xác automation nào thực hiện hành động.

### 9.3. Quản lý token và secret

Token cần:
- Scope tối thiểu.
- Giới hạn repository/project.
- Thời hạn và rotation.
- Lưu trong secret manager.
- Không commit vào source.
- Không in ra log.
- Có owner và quy trình thu hồi.
- Được audit khi tạo, dùng hoặc thay đổi.

Không chia sẻ token cá nhân cho pipeline. Không dùng token quản trị toàn cục chỉ vì integration ban đầu dễ cấu hình hơn.

### 9.4. OIDC và workload identity

Nếu Git hosting, cloud và analyzer hỗ trợ, có thể dùng workload identity hoặc OIDC để cấp credential ngắn hạn cho CI. Cách này giảm nhu cầu lưu token dài hạn.

Cần giới hạn:
- Issuer và audience.
- Repository và branch được phép.
- Workflow identity.
- Environment.
- Thời hạn token.
- Permission khi publish result.

Không nên tin mọi workflow trong repository nếu chỉ một workflow được phép thay đổi policy.

## 10. Quản lý exception và suppression

Exception cho phép xử lý trường hợp finding không áp dụng, false positive hoặc rủi ro được chấp nhận. Vì exception có thể làm finding không còn chặn gate, quyền này cần được phân tách.

### 10.1. Phân biệt các hành động

- **False positive disposition:** xác nhận finding không phản ánh vấn đề thật.
- **Accepted risk:** vấn đề có thật nhưng được chấp nhận có kiểm soát.
- **Suppression:** yêu cầu analyzer không báo finding trong phạm vi cụ thể.
- **Resolution:** finding đã được khắc phục và xác minh.

Các trạng thái không thể thay thế cho nhau. Người có quyền đọc report không mặc nhiên được suppress; người tạo exception không nhất thiết được phê duyệt exception của chính mình.

### 10.2. Quyền đề xuất và phê duyệt

Một workflow có thể là:
1. Developer gửi yêu cầu exception.
2. Ghi finding ID, rule, vị trí và phạm vi.
3. Nêu lý do và bằng chứng.
4. Nêu rủi ro còn lại và mitigation.
5. Security/quality owner review theo loại finding.
6. Người được ủy quyền phê duyệt hoặc từ chối.
7. Hệ thống áp dụng exception và ghi audit.
8. Đến hạn, owner đánh giá lại.

Với finding bảo mật, reviewer nên thuộc vai trò có trách nhiệm security. Không nên để người tạo finding hoặc người thực hiện thay đổi tự phê duyệt nếu policy yêu cầu độc lập.

### 10.3. Exception có thời hạn

Exception nên có:
- Owner.
- Scope nhỏ nhất.
- Lý do.
- Finding/rule liên quan.
- Ngày tạo và ngày hết hạn.
- Điều kiện review.
- Mitigation.
- Người phê duyệt.

Exception hết hạn cần được xem xét hoặc tự chuyển về trạng thái cần review. Không nên để ngoại lệ tồn tại vô thời hạn mà không có người chịu trách nhiệm.

## 11. Phân quyền đối với report và dữ liệu nhạy cảm

Report có thể chứa source snippet, đường dẫn nội bộ, stack trace, dependency metadata hoặc tên hệ thống. Quyền xem cần xét đến độ nhạy dữ liệu.

### 11.1. Phân tầng quyền đọc

Ví dụ:
- Summary viewer: xem trạng thái gate và metric tổng hợp.
- Finding reader: xem rule, severity, vị trí và mô tả.
- Code-context reader: xem snippet hoặc source link theo quyền repository.
- CI log reader: xem log và artifact.
- Security report reader: xem finding restricted theo vai trò.
- Auditor: xem audit evidence và policy history.

Không phải ai được xem dashboard cũng cần tải report đầy đủ hoặc xem source snippet.

### 11.2. Kiểm soát export

Export có thể làm dữ liệu rời khỏi nền tảng kiểm soát. Cần phân biệt:
- Xem trong giao diện.
- Download report.
- Gọi API.
- Export toàn bộ repository findings.
- Đồng bộ sang ticket system.
- Gửi dữ liệu qua email hoặc chat.

Quyền export có thể cần chặt hơn quyền read. API token cũng cần scope và audit riêng.

### 11.3. Multi-tenant và project isolation

Với nền tảng nhiều tenant hoặc project, cần xác minh người dùng không thể truy cập report ngoài scope qua:
- URL đoán được.
- API endpoint.
- Search toàn tổ chức.
- Export.
- Dashboard tổng hợp.
- Link chia sẻ.
- Service account dùng chung.

Không nên chỉ kiểm tra giao diện. Hãy thử permission ở API và luồng tích hợp trong PoC.

## 12. Audit trail và khả năng truy nguyên thay đổi policy

Mọi thay đổi quan trọng cần có lịch sử để trả lời ai đã thay đổi, thay đổi gì, khi nào, vì sao và ai phê duyệt.

### 12.1. Sự kiện cần ghi

- User hoặc service account được tạo, đổi role hoặc thu hồi.
- Repository được kết nối hoặc ngắt kết nối.
- Rule được bật/tắt hoặc thay tham số.
- Quality profile được sửa.
- Gate threshold được thay đổi.
- Exclusion được thêm hoặc mở rộng.
- Exception được tạo, duyệt, sửa, hết hạn hoặc thu hồi.
- Baseline được tạo hoặc thay thế.
- Required check hoặc branch protection được thay đổi.
- Token được tạo, rotation hoặc thu hồi.
- Report được export hoặc xóa.
- Quyền bypass được sử dụng.

### 12.2. Trường dữ liệu audit

Một audit event nên có:
- Actor ID và loại danh tính.
- Hành động.
- Resource và scope.
- Giá trị trước/sau nếu phù hợp.
- Thời gian.
- Request/correlation ID.
- Lý do hoặc ticket/change reference.
- Approver nếu có.
- Kết quả thành công/thất bại.
- Nguồn truy cập hoặc workflow.

Audit log cần được bảo vệ khỏi sửa/xóa bởi người có quyền thay đổi policy thông thường. Auditor nên có quyền đọc độc lập.

### 12.3. Gắn policy revision với kết quả analysis

Mỗi analysis nên lưu:
- Analyzer version.
- Rule/profile revision.
- Quality gate revision.
- Exclusion configuration revision.
- Commit SHA.
- Analysis ID.
- Kết quả gate.

Nhờ vậy, khi một PR đạt gate, nhóm có thể biết nó đã được đánh giá theo chính sách nào. Nếu policy thay đổi sau đó, report lịch sử vẫn giải thích được quyết định tại thời điểm phân tích.

## 13. Quy trình thay đổi policy an toàn

Một thay đổi rule/profile/gate nên đi qua workflow có thể review.

~~~mermaid
flowchart TD
    A[Đề xuất policy change] --> B[Ghi lý do và phạm vi]
    B --> C[Review tác động và rủi ro]
    C --> D{Có cần approval độc lập?}
    D -- Có --> E[Quality/Security owner phê duyệt]
    D -- Không --> F[Approval theo policy thông thường]
    E --> G[Kiểm tra cấu hình trên môi trường thử]
    F --> G
    G --> H[Deploy policy revision]
    H --> I[Chạy analysis và xác minh]
    I --> J[Lưu audit và revision]
    J --> K[Theo dõi gate và rollback nếu cần]
~~~

### 13.1. Nội dung một change request

Change request nên nêu:
- Policy hoặc rule bị thay đổi.
- Giá trị trước và sau.
- Repository/branch áp dụng.
- Lý do kinh doanh hoặc kỹ thuật.
- Finding và metric bị ảnh hưởng.
- Rủi ro nếu thay đổi.
- Kết quả thử nghiệm.
- Kế hoạch triển khai và rollback.
- Người đề xuất, reviewer và approver.

### 13.2. Thử nghiệm trước khi áp dụng rộng

Với thay đổi lớn, có thể:
- Áp dụng trên project thử.
- Chạy ở advisory mode.
- So sánh finding trước/sau.
- Kiểm tra false positive.
- Đánh giá ảnh hưởng đến thời gian pipeline.
- Review exception hiện tại.
- Rollout theo nhóm repository.

Không nên bật một rule mới ở chế độ blocking trên toàn tổ chức khi chưa hiểu tác động.

### 13.3. Rollback

Nếu policy mới làm pipeline sai hoặc tạo quá nhiều nhiễu:
- Xác định revision cần rollback.
- Phê duyệt theo quy trình khẩn cấp.
- Khôi phục policy revision trước.
- Chạy lại analysis để xác minh.
- Ghi lý do và thời gian rollback.
- Tạo follow-up để xử lý nguyên nhân.

Rollback không nên xóa lịch sử thay đổi. Cần giữ audit trail của cả deploy và rollback.

## 14. Bảo vệ cấu hình trong repository

Nhiều chính sách inspection nằm trong file version control: workflow CI, build script, config scanner, rule profile hoặc policy file. Các file này cần được bảo vệ như mã hạ tầng quan trọng.

### 14.1. CODEOWNERS và required review

Có thể yêu cầu owner chuyên trách review các file:
- .github/workflows hoặc cấu hình pipeline tương đương.
- Jenkinsfile, GitLab CI YAML hoặc pipeline definition.
- Build scripts và plugin configuration.
- Scanner configuration.
- Quality policy.
- Security rules và exception manifest.
- Branch protection configuration nếu được quản lý bằng code.

CODEOWNERS cần kết hợp với required review và branch protection. Chỉ khai báo owner mà không yêu cầu approval thì chưa bảo đảm kiểm soát.

### 14.2. Kiểm tra thay đổi có thể vô hiệu hóa scan

Review cần chú ý:
- Job analyzer bị xóa hoặc đổi điều kiện chạy.
- Lệnh scan bị thay bằng lệnh không thực thi.
- Rule/profile path bị đổi.
- Secret hoặc permission bị mở rộng.
- Report upload bị bỏ.
- Gate result bị hard-code.
- Job failure bị chuyển thành continue-on-error.
- Test hoặc coverage task bị skip.
- Exclusion được mở rộng đáng kể.

Các pattern này không phải lúc nào cũng sai, nhưng cần lý do và review phù hợp.

### 14.3. Không tin policy từ source branch chưa được tin cậy

Một PR có thể thay đổi file policy trong chính source branch. Nếu pipeline dùng policy đó để đánh giá PR, developer có thể hạ gate rồi nhận kết quả pass.

Có thể lấy policy chuẩn từ:
- Protected target branch.
- Repository policy riêng được bảo vệ.
- Central policy service với revision đã phê duyệt.
- Trusted pipeline template.

Nếu PR cần đề xuất policy change, chạy validation trên policy candidate nhưng giữ policy hiện hành làm chuẩn đánh giá PR cho đến khi thay đổi được phê duyệt và có hiệu lực.

## 15. Quyền bypass và quy trình khẩn cấp

Một số tình huống cần merge hoặc phát hành khi inspection service gặp sự cố hoặc có deadline khẩn cấp. Quyền bypass cần được kiểm soát chặt.

### 15.1. Bypass không phải quyền thông thường

Chỉ một số vai trò được ủy quyền mới nên bypass required check. Quyền này nên:
- Hạn chế số người.
- Dùng cho tình huống cụ thể.
- Yêu cầu lý do.
- Ghi ticket hoặc incident reference.
- Có approval độc lập khi khả thi.
- Có thời hạn hoặc chỉ áp dụng cho một lần.
- Tạo follow-up để chạy lại scan.

### 15.2. Phân biệt bypass với accepted risk

- **Bypass:** bỏ qua một kiểm tra hoặc trạng thái gate trong tình huống cụ thể.
- **Accepted risk:** quyết định có chủ đích tiếp tục chịu một rủi ro kỹ thuật đã xác định.
- **False positive:** kết luận finding không phản ánh vấn đề thật.

Ba trạng thái cần được lưu riêng. Bypass một lần không tự động chấp nhận mọi finding trong PR.

### 15.3. Review sau bypass

Sau khi hệ thống phục hồi hoặc sự cố kết thúc:
1. Chạy lại kiểm tra trên revision đã merge.
2. Xem các finding mới.
3. Xác nhận không có report bắt buộc bị thiếu.
4. Ghi kết quả follow-up.
5. Đóng waiver hoặc tạo remediation task.
6. Review vì sao bypass cần thiết và cách giảm khả năng lặp lại.

## 16. Ví dụ: developer được xem report nhưng không được sửa gate

Một developer tạo PR thay đổi module Order. Quality gate thất bại vì coverage mã mới dưới ngưỡng. Developer cần:
- Xem coverage report.
- Xem test nào chưa chạy qua nhánh mới.
- Đọc finding và log liên quan.
- Bổ sung test.
- Push commit mới và xem kết quả.

Developer không cần quyền:
- Giảm coverage threshold.
- Tắt coverage check.
- Exclude toàn bộ module.
- Sửa quality profile.
- Bypass required check.

Nếu developer cho rằng ngưỡng không phù hợp, họ tạo policy change request hoặc exception request theo quy trình. Quality owner review dữ liệu lịch sử và rủi ro rồi quyết định.

Cách phân quyền này cho phép developer hoàn thành công việc mà vẫn giữ tiêu chuẩn do tổ chức quản lý.

## 17. Ví dụ: tách quyền của CI account

Một pipeline cần chạy analyzer và cập nhật PR status.

Thiết kế quyền:

| Thành phần | Quyền |
|---|---|
| Build job | Checkout source và resolve dependency |
| Scanner job | Đọc source, thực thi analyzer, gửi report |
| Status publisher | Cập nhật check/status trên commit |
| Policy repository | CI chỉ đọc revision đã được phê duyệt |
| Policy deployment job | Dùng identity riêng, chỉ chạy từ protected branch |
| Administrator | Quản trị integration và credential |
| Auditor | Đọc lịch sử thay đổi và execution |

Nếu scanner job bị compromise, token của nó không thể thay quality gate hoặc xóa audit history. Nếu status publisher bị lộ, nó không có quyền đọc toàn bộ repository hoặc sửa rule.

Tách job và identity làm giảm blast radius. Cần kiểm tra quyền thực tế của token và app integration thay vì chỉ dựa trên tên service account.

## 18. Đo hiệu quả của mô hình phân quyền

Sau khi triển khai, có thể theo dõi:
- Số tài khoản có quyền policy write.
- Số service account có quyền admin.
- Tỷ lệ permission được review đúng kỳ.
- Số policy change có approval hợp lệ.
- Số exception được tạo và hết hạn.
- Số lần bypass và lý do.
- Số thay đổi pipeline bị từ chối vì thiếu review.
- Số token quá hạn hoặc không có owner.
- Thời gian xử lý policy change.
- Số sự cố do permission sai hoặc token bị lộ.

Không nên đặt mục tiêu giảm quyền đến mức developer không thể xem report hoặc xử lý finding. Mục tiêu là giảm quyền thay đổi kiểm soát không cần thiết trong khi giữ feedback dễ tiếp cận.

## 19. Những lỗi thường gặp khi phân quyền

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Ai xem report cũng sửa được gate | Tiêu chuẩn dễ bị thay đổi ngoài kiểm soát | Tách read và policy write |
| Cấp Admin cho mọi maintainer | Tăng blast radius | Dùng role theo nhiệm vụ và scope |
| Dùng token cá nhân trong CI | Khó rotation và audit | Dùng service identity riêng |
| Một token quản trị cho mọi job | Pipeline bị compromise có thể chiếm toàn nền tảng | Tách token theo chức năng |
| PR tự sửa workflow để bỏ scan | Kiểm tra có thể bị vô hiệu hóa | Protected workflow và required review |
| Policy lấy từ source branch không tin cậy | PR có thể hạ gate của chính nó | Dùng trusted policy revision |
| Người tạo exception tự phê duyệt | Thiếu kiểm soát độc lập | Separation of duties |
| Exception không có thời hạn | Ngoại lệ tồn tại vô hạn | Owner, expiry và review |
| Audit log cho admin sửa/xóa | Mất bằng chứng | Bảo vệ log và tách auditor |
| Không kiểm tra quyền API | UI đúng nhưng API vẫn lộ dữ liệu | Test authorization ở API |
| Không review token cũ | Credential tồn tại sau khi integration kết thúc | Inventory và rotation |
| Bypass không có follow-up | Required checks bị bỏ qua vĩnh viễn | Waiver có thời hạn và post-merge scan |

## 20. Checklist tách quyền xem và quyền thay đổi policy

- [ ] Đã liệt kê report, finding, source snippet, log và policy thành các tài nguyên riêng.
- [ ] Quyền xem summary được tách khỏi quyền xem code context và export.
- [ ] Quyền đọc quality profile được tách khỏi quyền sửa profile.
- [ ] Quyền sửa rule được quản lý riêng với quyền chạy analysis.
- [ ] Quyền sửa quality gate có owner và approval.
- [ ] Exclusion và suppression có phạm vi, lý do và audit.
- [ ] RBAC role có nhiệm vụ và scope rõ ràng.
- [ ] Quyền quản trị toàn cục được giới hạn.
- [ ] ABAC được dùng khi cần kiểm soát theo repository, team, sensitivity hoặc context.
- [ ] Policy change nhạy cảm có separation of duties.
- [ ] CI service account chỉ có quyền cần cho scan và publish status.
- [ ] Policy deployment dùng identity riêng với scanner execution.
- [ ] Token có scope tối thiểu, owner, rotation và secret storage.
- [ ] PR không thể tự hạ policy đang dùng để đánh giá chính nó.
- [ ] Workflow, build script và policy file được bảo vệ bằng branch protection và required review.
- [ ] Exception có người đề xuất, người phê duyệt, thời hạn và mitigation.
- [ ] Bypass chỉ dành cho vai trò được ủy quyền và có audit.
- [ ] Audit log ghi actor, action, scope, before/after và approval.
- [ ] Report gắn với analyzer, profile, gate revision và commit SHA.
- [ ] Quyền user, service account và integration được review định kỳ.
- [ ] API authorization được kiểm tra ngoài giao diện.
- [ ] Có quy trình thu hồi quyền và credential khi thay đổi nhân sự hoặc integration.

Tách quyền xem kết quả khỏi quyền làm thay đổi chính sách giúp continuous inspection giữ được tính minh bạch và độc lập. Developer cần dễ dàng xem finding, report và quality gate để cải thiện mã; quyền thay đổi rule, profile, threshold, exclusion và exception cần được giới hạn theo vai trò, phạm vi và quy trình phê duyệt. Khi kết hợp RBAC/least privilege, separation of duties, service identity riêng, protected pipeline và audit trail, tổ chức có thể bảo vệ tiêu chuẩn chất lượng mà vẫn duy trì feedback nhanh trong commit, PR và CI.

