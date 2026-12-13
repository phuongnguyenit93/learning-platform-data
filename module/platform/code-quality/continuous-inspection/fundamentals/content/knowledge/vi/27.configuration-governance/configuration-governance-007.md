# Ghi nhận lý do thay đổi và thời điểm có hiệu lực

Cấu hình continuous inspection quyết định mã nào được phân tích, rule nào được bật, metric nào được tính và điều kiện nào làm quality gate pass hoặc fail. Một thay đổi nhỏ như nới threshold, thêm exclusion, đổi quality profile hoặc chuyển baseline có thể làm kết quả giữa hai lần scan khác nhau. Nếu lịch sử chỉ lưu giá trị cấu hình mới mà không ghi vì sao thay đổi và từ khi nào nó được áp dụng, nhóm khó giải thích xu hướng, truy vết một quyết định gate hoặc xác định một finding xuất hiện do mã nguồn hay do chính sách.

Mỗi thay đổi cấu hình cần có một bản ghi trả lời được hai câu hỏi: **lý do thay đổi là gì** và **thời điểm hiệu lực là khi nào**. Bản ghi cũng cần cho biết ai đề xuất, ai phê duyệt, phạm vi nào bị ảnh hưởng, giá trị trước/sau, cách xác minh và cách quay lui. Các thông tin này biến cấu hình từ một tập giá trị rời rạc thành một lịch sử quyết định có thể kiểm toán.

Trong continuous inspection, cần đặc biệt phân biệt thời điểm thay đổi được ghi nhận, được phê duyệt, được triển khai và thực sự có hiệu lực. Bốn thời điểm có thể khác nhau. Ví dụ, pull request thay đổi quality gate được merge hôm nay nhưng cấu hình server chỉ được cập nhật vào đầu sprint sau. Nếu báo cáo chỉ lưu ngày merge, người đọc có thể hiểu nhầm gate mới đã được áp dụng cho các analysis chạy trước thời điểm triển khai.

## 1. Vì sao phải ghi lý do và thời điểm hiệu lực?

Một cấu hình không chỉ điều khiển scanner. Nó ảnh hưởng đến quyết định trong CI, cách nhóm hiểu finding và khả năng so sánh chất lượng qua thời gian.

Ghi nhận đầy đủ giúp:

- Giải thích vì sao finding hoặc metric thay đổi dù source code không đổi.
- Xác định policy nào đã được áp dụng cho một commit hoặc analysis cụ thể.
- Phân biệt thay đổi chính sách với thay đổi công cụ, dữ liệu và mã nguồn.
- Biết ai chịu trách nhiệm cho quyết định và ai đã phê duyệt.
- Xác định các repository/module chịu ảnh hưởng.
- Lập kế hoạch triển khai theo giai đoạn và tránh thay đổi bất ngờ.
- Điều tra sự cố gate, false positive hoặc mất source scope.
- Quay lui có kiểm soát mà vẫn giữ lịch sử kiểm toán.
- Chứng minh một ngoại lệ hoặc threshold đã được phê duyệt đúng thời hạn.

Ví dụ, coverage mã mới giảm từ 84% xuống 76%. Nếu cùng thời điểm nhóm thay đổi cách tính executable lines, thêm generated source vào phạm vi và cập nhật test suite, không thể kết luận chất lượng mã giảm tám điểm chỉ từ dashboard. Change record cho biết các thay đổi cấu hình nào đã có hiệu lực và từ analysis nào.

## 2. Phân biệt các mốc thời gian trong vòng đời thay đổi

Một thay đổi cấu hình thường đi qua nhiều trạng thái. Không nên gộp chúng thành một trường ngày tháng.

| Mốc thời gian | Ý nghĩa | Bằng chứng phù hợp |
| --- | --- | --- |
| Proposed at | Thời điểm thay đổi được đề xuất. | Pull request, ticket hoặc change request được tạo. |
| Reviewed at | Thời điểm reviewer hoàn tất đánh giá. | Review record hoặc approval event. |
| Approved at | Thời điểm người có thẩm quyền phê duyệt. | Approval log và danh tính approver. |
| Merged/committed at | Thời điểm thay đổi được ghi vào repository hoặc nhánh cấu hình. | Commit SHA và merge record. |
| Deployed/applied at | Thời điểm cấu hình được triển khai tới môi trường hoặc scanner server. | Deployment log, API response hoặc config revision đang hoạt động. |
| Effective from | Thời điểm chính sách mới bắt đầu được áp dụng cho đối tượng thuộc phạm vi. | Effective timestamp trong change record và bằng chứng enforcement. |
| Superseded at | Thời điểm thay đổi bị thay thế bởi một phiên bản khác. | Change record kế tiếp. |
| Expired at | Thời điểm một cấu hình tạm thời hoặc ngoại lệ hết hiệu lực. | Expiry field và trạng thái hết hạn. |

Trong một quy trình đơn giản, approved at, merged at và effective from có thể gần nhau. Trong hệ thống có nhiều môi trường, nhiều scanner server hoặc rollout theo cohort, các mốc này thường khác nhau.

### 2.1. Recorded time và effective time

Hai khái niệm cần được giữ riêng:

- **Recorded time** là lúc hệ thống ghi nhận sự kiện hoặc bản ghi thay đổi.
- **Effective time** là lúc giá trị mới được xem là có hiệu lực đối với việc đánh giá chất lượng.

Một bản ghi có thể được nhập muộn nhưng có effective time trong quá khứ. Ví dụ, quản trị viên khôi phục change ticket sau một sự cố và ghi nhận rằng cấu hình đã được áp dụng từ 09:00. Trường recorded time cho biết bản ghi được tạo lúc 11:30; effective time cho biết cấu hình thực tế bắt đầu tác động từ 09:00. Không được sửa recorded time để làm lịch sử trông như đã ghi nhận sớm hơn.

### 2.2. Thời điểm bắt đầu và kết thúc hiệu lực

Với cấu hình có thời hạn, dùng khoảng hiệu lực:

- valid from: thời điểm bắt đầu.
- valid until: thời điểm kết thúc, nếu có.

Một cấu hình thường trực có thể không có valid until, nhưng vẫn cần được liên kết với phiên bản kế tiếp thay thế nó. Một exception hoặc threshold tạm thời cần ngày hết hạn rõ ràng để tránh tiếp tục áp dụng ngoài dự kiến.

### 2.3. Múi giờ và định dạng thời gian

Lưu timestamp theo một chuẩn nhất quán, ưu tiên ISO 8601 có múi giờ hoặc UTC. Ví dụ:

~~~text
2026-12-15T02:00:00Z
2026-12-15T09:00:00+07:00
~~~

Hai giá trị trên biểu diễn cùng một thời điểm. Khi hiển thị cho người dùng, có thể chuyển sang múi giờ địa phương, nhưng dữ liệu gốc phải giữ offset hoặc UTC để tránh nhầm lẫn khi team và CI runner ở nhiều vùng.

Không lưu một chuỗi như 15/12/2026 9:00 mà không ghi múi giờ. Không giả định thời gian của máy developer, CI runner và scanner server đã đồng bộ. Hệ thống nên dùng đồng hồ đồng bộ và ghi timestamp từ nguồn có thẩm quyền.

## 3. Những loại cấu hình cần có change record

Không phải mọi thay đổi đều có mức rủi ro như nhau, nhưng các thay đổi ảnh hưởng tới kết quả phân tích hoặc quyết định gate cần được ghi nhận.

| Nhóm cấu hình | Ví dụ thay đổi | Tác động cần đánh giá |
| --- | --- | --- |
| Rule | Bật/tắt rule, đổi severity hoặc parameter. | Finding mới, false positive, độ bao phủ control. |
| Quality profile | Thêm/xóa rule, đổi profile mặc định hoặc kế thừa. | Kết quả analysis giữa các project/module. |
| Quality gate | Đổi threshold, condition hoặc trạng thái blocking. | Quyết định merge/release. |
| Source scope | Thêm source root, test root hoặc exclusions. | Số file/LOC và tập mã được phân tích. |
| New-code definition | Đổi baseline, reference branch hoặc ngày bắt đầu. | Phân loại new/existing findings và metrics. |
| Coverage | Đổi report path, denominator hoặc loại source được tính. | Coverage percentage và điều kiện gate. |
| Duplication | Đổi minimum block size hoặc file filter. | Duplication metric và issue phát hiện. |
| Complexity | Đổi metric, threshold hoặc loại function được tính. | Số cảnh báo và xu hướng maintainability. |
| Branch/PR analysis | Đổi branch mapping hoặc PR parameters. | Revision và phạm vi so sánh. |
| Scanner integration | Đổi scanner/analyzer version hoặc plugin. | Semantics rule, report format và processing behavior. |
| Exception/suppression | Thêm, sửa hoặc hết hạn ngoại lệ. | Finding nào được bỏ qua và trong khoảng thời gian nào. |
| CI enforcement | Đổi required check, timeout hoặc điều kiện fail-closed. | Luồng merge và độ tin cậy của bằng chứng. |

Thay đổi documentation không làm đổi hành vi có thể dùng quy trình nhẹ hơn. Tuy nhiên, nếu tài liệu mô tả một ngưỡng hoặc hành vi khác với cấu hình đang chạy, cần sửa và ghi nhận để tránh hướng dẫn sai.

## 4. Một change record cần chứa những gì?

Change record là bản ghi có cấu trúc cho một thay đổi hoặc một nhóm thay đổi có liên quan. Nó cần đủ thông tin để người khác hiểu ý định, xem xét tác động và tái dựng cấu hình tại một thời điểm.

### 4.1. Các trường cơ bản

| Trường | Nội dung cần ghi |
| --- | --- |
| Change ID | Định danh duy nhất của yêu cầu thay đổi. |
| Title | Tên ngắn mô tả nội dung. |
| Reason/rationale | Vấn đề hoặc mục tiêu khiến thay đổi cần thiết. |
| Evidence | Số liệu, finding, sự cố, yêu cầu hoặc quyết định làm căn cứ. |
| Scope | Project, repository, branch, module, môi trường và loại analysis bị ảnh hưởng. |
| Configuration area | Rule, profile, gate, source scope, baseline hoặc integration. |
| Before/after | Giá trị cũ và giá trị mới hoặc diff tương ứng. |
| Risk/impact | Rủi ro, tác động tới finding, metrics, CI và người dùng. |
| Proposed by | Người hoặc nhóm đề xuất. |
| Reviewed/approved by | Người review và người có thẩm quyền phê duyệt. |
| Effective from/until | Khoảng thời gian cấu hình có hiệu lực. |
| Applied evidence | Commit, deployment ID, server config revision hoặc log xác nhận. |
| Validation | Kiểm tra trước/sau và kết quả. |
| Rollback plan | Cách khôi phục nếu thay đổi gây lỗi. |
| Status | Draft, approved, scheduled, applied, rejected, superseded hoặc rolled back. |

### 4.2. Ghi lý do cụ thể

Lý do cần mô tả vấn đề và kết quả mong đợi. Những câu như “cải thiện chất lượng”, “tối ưu scanner” hoặc “theo yêu cầu team” không đủ để đánh giá sau này.

Một lý do tốt có thể nêu:

- Finding/rule nào đang tạo false positive và bằng chứng từ triage.
- PR analysis p95 vượt SLO trong bao nhiêu kỳ.
- Coverage report đang tính nhầm generated source.
- Threshold hiện tại không phù hợp với mục tiêu new-code policy.
- Một framework mới chưa được đưa vào source model.
- Một exception đã hết hạn hoặc không còn đúng với code.
- Một thay đổi policy được yêu cầu bởi tiêu chuẩn nội bộ hoặc quyết định có mã tham chiếu.

Ghi cả mục tiêu và giới hạn. Ví dụ: “Loại thư mục generated/client khỏi duplication scope vì file được tạo tự động và không do nhóm sửa trực tiếp; vẫn giữ generated source trong compile và các kiểm soát bảo mật đã được yêu cầu.” Cách viết này rõ hơn “thêm exclusion generated”.

### 4.3. Ghi bằng chứng thay vì chỉ ghi ý kiến

Bằng chứng có thể là:

- Link tới issue/ticket hoặc incident.
- Analysis ID và commit SHA.
- Dashboard snapshot với khoảng thời gian đo.
- Finding IDs đã được triage.
- Report coverage/duplication.
- Kết quả fixture hoặc conformance test.
- Log CI/server chứng minh thời gian và phạm vi.
- Review record của owner chuyên môn.

Không cần sao chép toàn bộ report vào change record. Lưu tham chiếu ổn định, quyền truy cập và thời điểm tạo để người kiểm toán có thể mở đúng bằng chứng.

## 5. Ghi nhận giá trị trước và sau thay đổi

Một change record chỉ có lý do mà không có diff thì khó xác định chính xác điều gì đã thay đổi.

Với mỗi cấu hình, ghi:

- Tên cấu hình hoặc control ID.
- Giá trị trước thay đổi.
- Giá trị sau thay đổi.
- Đơn vị và semantics của giá trị.
- Phạm vi áp dụng.
- Nguồn cấu hình (repository, server, CI variable hoặc policy registry).
- Phiên bản công cụ có liên quan.

Ví dụ:

| Thuộc tính | Trước | Sau |
| --- | --- | --- |
| Control | REL-COVERAGE-NEW | REL-COVERAGE-NEW |
| Metric | Line coverage | Line coverage |
| Threshold | 75% | 80% |
| Scope | Production new code | Production new code |
| Generated source | Excluded | Excluded |
| Gate action | Warning | Blocking |

Ví dụ này cho thấy chỉ threshold và gate action thay đổi. Nếu đồng thời đổi scope hoặc công thức metric, cần ghi riêng vì tác động không còn chỉ là tăng ngưỡng.

### 5.1. Diff phải có thể tái dựng

Nếu cấu hình được quản lý bằng code, commit diff là bằng chứng quan trọng nhưng không thay thế change record. Diff cho biết dòng nào đổi; change record giải thích vì sao, phạm vi nào bị ảnh hưởng và từ lúc nào có hiệu lực.

Nếu cấu hình được lưu trên server hoặc giao diện quản trị, hãy export snapshot trước/sau nếu nền tảng hỗ trợ. Lưu config revision hoặc hash để xác định chính xác nội dung đã áp dụng.

### 5.2. Không ghi đè lịch sử

Khi thay đổi tiếp, tạo change record mới và liên kết với bản ghi trước. Không sửa lại bản ghi cũ để nó phản ánh trạng thái hiện tại. Nếu bản ghi trước sai, thêm correction event hoặc superseding record có lý do, người thực hiện và thời điểm.

## 6. Phân biệt thời điểm được phê duyệt, triển khai và hiệu lực

Một quy trình có thể dùng cùng một thời điểm cho merge và effective from nếu triển khai tự động, tức thời và có xác nhận. Nhưng với cấu hình server, rollout theo nhóm hoặc lịch bảo trì, cần biểu diễn riêng.

Ví dụ:

| Sự kiện | Thời điểm |
| --- | --- |
| Change đề xuất | 2026-12-14 10:00 +07:00 |
| Security owner phê duyệt | 2026-12-14 14:00 +07:00 |
| Config commit được merge | 2026-12-14 16:00 +07:00 |
| Scanner server được cập nhật | 2026-12-15 08:30 +07:00 |
| Gate mới bắt đầu áp dụng | 2026-12-15 09:00 +07:00 |

Analysis chạy lúc 08:45 vẫn phải được diễn giải theo gate cũ nếu hệ thống thực tế chưa áp dụng gate mới. Không gắn policy mới chỉ dựa trên ngày merge.

### 6.1. Effective time có thể là lịch tương lai

Một thay đổi có thể được phê duyệt hôm nay nhưng có hiệu lực vào ngày bắt đầu sprint hoặc sau khi tất cả repository hoàn tất rollout. Change record cần lưu thời điểm dự kiến và thời điểm thực tế.

Nếu triển khai muộn hơn dự kiến, cập nhật trạng thái applied/effective bằng sự kiện mới. Không âm thầm giữ ngày dự kiến như thể rollout đã diễn ra.

### 6.2. Hiệu lực theo từng cohort

Nếu policy mới được áp dụng cho nhiều repository theo từng wave, một change ID có thể có nhiều application records:

| Cohort | Applied at | Effective from | Config revision |
| --- | --- | --- | --- |
| Pilot repositories | 15/12 09:00 | 15/12 09:00 | cfg-104 |
| Wave 1 | 17/12 10:00 | 17/12 10:30 | cfg-107 |
| Wave 2 | 20/12 08:00 | 20/12 09:00 | cfg-112 |

Đây là ví dụ minh họa. Việc ghi nhận theo cohort giúp xác định repository nào đã dùng policy mới tại thời điểm một analysis chạy.

## 7. Quy trình thay đổi có kiểm soát

Một quy trình điển hình gồm các bước sau:

~~~text
Xác định nhu cầu và bằng chứng
            |
            v
Tạo change record
            |
            v
Phân tích phạm vi và tác động
            |
            v
Review kỹ thuật/chuyên môn
            |
            v
Phê duyệt và xác định effective time
            |
            v
Triển khai theo cohort hoặc môi trường
            |
            v
Xác minh cấu hình thực tế
            |
            v
Theo dõi kết quả sau thay đổi
            |
            v
Đóng change / supersede / rollback
~~~

### Bước 1: Xác định nhu cầu

Mô tả vấn đề bằng dữ liệu hoặc yêu cầu có nguồn gốc. Xác định thay đổi thuộc loại sửa lỗi cấu hình, điều chỉnh policy, nâng cấp tool, thay đổi scope hay ngoại lệ.

### Bước 2: Tạo change record

Gán Change ID, owner, phạm vi, lý do, evidence, before/after, rủi ro và effective time dự kiến. Liên kết với ticket hoặc pull request chứa diff.

### Bước 3: Phân tích tác động

Đánh giá:

- Rule/finding nào có thể xuất hiện hoặc biến mất?
- Metric nào có thể thay đổi và có giữ được khả năng so sánh không?
- Repository/module nào bị ảnh hưởng?
- Gate có thể chặn thêm hoặc ít hơn bao nhiêu thay đổi?
- Có ảnh hưởng tới source scope, coverage hoặc new-code baseline không?
- Có cần cập nhật tài liệu, test fixture hoặc CI template không?
- Cần chạy dual analysis hay canary không?

### Bước 4: Review và phê duyệt

Người review kiểm tra semantics, phạm vi, bằng chứng và rollback plan. Thay đổi gate/security cần owner có thẩm quyền tương ứng. Người thực hiện không nên tự phê duyệt thay đổi có rủi ro cao nếu chính sách yêu cầu separation of duties.

### Bước 5: Xác định effective time

Chọn thời điểm có hiệu lực, múi giờ, cohort và điều kiện kích hoạt. Nếu hiệu lực phụ thuộc triển khai thành công, ghi rõ điều kiện này thay vì coi ngày dự kiến là ngày thực tế.

### Bước 6: Triển khai

Thực hiện qua cơ chế đã được duyệt: merge config-as-code, API quản trị, deployment pipeline hoặc thay đổi trên scanner server. Ghi lại deployment ID, config revision và người thực hiện.

### Bước 7: Xác minh

Đọc lại cấu hình thực tế từ nguồn có thẩm quyền. Chạy fixture hoặc analysis thử trên revision đại diện. Kiểm tra gate, source scope, rule state và timestamp. Nếu cấu hình không đúng, không đánh dấu applied.

### Bước 8: Theo dõi và đóng change

Đánh giá metrics sau thay đổi, ghi sự cố hoặc chênh lệch dự kiến, liên kết change với các analysis đầu tiên dùng policy mới và đóng bản ghi khi đủ bằng chứng.

## 8. Ví dụ change record dạng YAML

Một định dạng có cấu trúc giúp truy vấn và tự động hóa. Schema thực tế cần được tổ chức thống nhất.

~~~yaml
change:
  id: CFG-2026-0142
  title: Tang threshold coverage cho new code
  category: quality-gate
  status: applied

  rationale:
    summary: >
      Nâng yêu cầu coverage cho mã mới sau khi pilot chứng minh
      test pipeline và report mapping đã ổn định.
    evidence:
      - type: dashboard
        ref: quality-dashboard-snapshot-2026-W50
      - type: analysis
        ref: analysis-8f31
      - type: decision
        ref: architecture-review-221

  scope:
    projects:
      - billing-service
      - identity-service
    branches:
      - pull-request
      - main
    code: production-new-code

  configuration:
    control_id: REL-COVERAGE-NEW
    before:
      threshold_percent: 75
      gate_action: warning
    after:
      threshold_percent: 80
      gate_action: blocking

  approval:
    proposed_by: team-quality
    approved_by:
      - engineering-owner
      - qa-owner
    approved_at: 2026-12-14T14:00:00+07:00

  timing:
    recorded_at: 2026-12-14T10:00:00+07:00
    planned_effective_at: 2026-12-15T09:00:00+07:00
    applied_at: 2026-12-15T08:30:00+07:00
    effective_from: 2026-12-15T09:00:00+07:00

  implementation:
    config_revision: cfg-104
    deployment_id: deploy-551
    commit: 4e92a1b

  validation:
    status: passed
    checks:
      - config-readback
      - coverage-fixture
      - gate-condition

  rollback:
    change_ref: CFG-2026-0143
    trigger: unexpected gate failures above agreed threshold
~~~

Ví dụ trên chỉ minh họa cách tổ chức dữ liệu. Không dùng tên người, ID hoặc thời điểm ví dụ như dữ liệu thật. Một change record thực tế cần liên kết tới hệ thống định danh và bằng chứng của tổ chức.

### 8.1. Tách planned time và actual time

Trong ví dụ, planned effective time là 09:00. Cấu hình được triển khai lúc 08:30, nhưng gate chỉ bắt đầu áp dụng từ 09:00. Nếu triển khai thất bại và chỉ thành công lúc 09:20, actual effective time phải được cập nhật thành 09:20 cùng bằng chứng; không giữ 09:00 chỉ vì đó là lịch ban đầu.

### 8.2. Không lưu bí mật trong change record

Không ghi token, mật khẩu, private key hoặc giá trị credential vào bản ghi. Chỉ tham chiếu secret name hoặc hệ thống quản lý secret khi cần. Change record phải đủ thông tin audit mà không trở thành nơi lưu dữ liệu nhạy cảm.

## 9. Ghi nhận thay đổi theo loại cấu hình

Các loại thay đổi khác nhau cần bằng chứng và đánh giá tác động khác nhau.

### 9.1. Thay đổi rule hoặc quality profile

Ghi:

- Rule ID và phiên bản analyzer.
- Profile trước/sau.
- Tham số trước/sau.
- Ngôn ngữ/framework và source scope.
- Lý do bật/tắt hoặc thay đổi rule.
- Fixture hoặc finding mẫu dùng để xác minh.
- Tác động dự kiến tới finding count, severity và runtime.

Nếu rule bị tắt do false positive, lưu các finding đã triage và lý do. Nếu rule được thay bằng rule mới, ghi mapping giữa rule cũ và mới để lịch sử không bị đứt đoạn.

### 9.2. Thay đổi quality gate

Ghi:

- Gate condition trước/sau.
- Metric và định nghĩa metric.
- Threshold, operator và đơn vị.
- Phạm vi new code hoặc toàn branch.
- Hành động khi fail: warning, block merge hoặc block release.
- Người phê duyệt và effective time.
- Kết quả mô phỏng trên các PR/analysis đại diện.

Gate thay đổi cần được thông báo trước khi hiệu lực nếu có thể ảnh hưởng tới merge workflow. Không thay đổi gate trong lúc release mà không có kế hoạch và người chịu trách nhiệm.

### 9.3. Thay đổi source scope và exclusions

Ghi pattern thêm/bỏ, mục đích, file/module bị ảnh hưởng và số lượng trước/sau. Exclusion rộng có thể làm giảm finding count mà không cải thiện mã. Vì vậy cần kiểm tra danh sách file thực tế bị loại và owner phê duyệt.

### 9.4. Thay đổi new-code baseline

Ghi:

- Baseline cũ và mới.
- Reference branch, version hoặc date.
- Lý do thay đổi.
- Commit/analysis dùng làm mốc.
- Finding/metric nào được phân loại lại.
- Tác động tới quality gate.

Không đổi baseline chỉ để đưa finding khó xử lý ra khỏi new-code period. Nếu thay đổi do release/versioning hoặc mô hình phát triển, ghi rõ logic và ngày hiệu lực.

### 9.5. Nâng cấp scanner hoặc analyzer

Ghi phiên bản cũ/mới, thay đổi tương thích, plugin, rule behavior, report format, runtime requirement và kết quả benchmark. Chạy fixture/conformance tests và so sánh trên cùng revision khi có thể. Nếu semantics thay đổi, đánh dấu điểm chuyển đổi trong trend.

### 9.6. Thay đổi exception hoặc suppression

Ghi finding/control liên quan, lý do, loại ngoại lệ, phạm vi, approver, mitigation, review date và expiry. Khi gia hạn, tạo quyết định mới hoặc sự kiện gia hạn có lý do; không tự kéo dài expiry mà không review.

## 10. Gắn change record với từng analysis

Để giải thích một kết quả scan, cần biết chính xác bộ cấu hình nào được áp dụng cho analysis đó.

Mỗi analysis nên lưu hoặc tham chiếu:

- Analysis ID.
- Project, branch và commit SHA.
- Scanner/analyzer version.
- Quality profile và rule set revision.
- Quality gate revision.
- Source scope/exclusion revision.
- New-code baseline ID.
- Coverage/metric definition version.
- Change IDs có hiệu lực tại thời điểm analysis.
- Thời điểm bắt đầu và hoàn tất analysis.

Một bản ghi liên kết có thể có dạng:

~~~yaml
analysis:
  id: analysis-8f31
  revision: 4e92a1b
  analyzed_at: 2026-12-15T09:12:00+07:00
  configuration:
    policy_version: 7
    profile_revision: profile-22
    gate_revision: gate-104
    scope_revision: scope-18
    baseline_id: baseline-release-2026-12
  changes_effective:
    - CFG-2026-0142
~~~

Ví dụ chỉ minh họa. Nếu nhiều change record có hiệu lực đồng thời, lưu toàn bộ danh sách liên quan hoặc một config bundle revision bất biến có thể tra ngược tới các change đó.

### 10.1. Không chỉ lưu tên profile

Tên profile có thể giữ nguyên trong khi rule hoặc parameter bên trong thay đổi. Cần lưu revision, version hoặc snapshot/hash của cấu hình thực tế. Tương tự, quality gate tên “Default” có thể có condition khác nhau theo thời gian.

### 10.2. Liên kết với finding và dashboard

Khi một finding xuất hiện hoặc biến mất sau thay đổi, người triage có thể xem:

1. Analysis trước và sau.
2. Commit SHA tương ứng.
3. Change record có hiệu lực.
4. Rule/profile/gate diff.
5. Lý do và bằng chứng phê duyệt.

Điều này giúp xác định finding thay đổi do code, rule, scope hay baseline.

## 11. Kiểm soát thay đổi khẩn cấp

Đôi khi cần thay đổi ngay để xử lý sự cố, ví dụ scanner gây block toàn bộ PR do lỗi cấu hình hoặc rule mới tạo false positive diện rộng. Quy trình khẩn cấp có thể rút gọn nhưng không được bỏ dấu vết.

Change record khẩn cấp vẫn cần:

- Lý do và sự cố liên quan.
- Phạm vi thay đổi tối thiểu.
- Người thực hiện và người phê duyệt theo emergency policy.
- Thời điểm bắt đầu và thời điểm dự kiến kết thúc.
- Biện pháp giảm thiểu trong thời gian áp dụng.
- Kế hoạch khôi phục hoặc thay thế.
- Hậu kiểm và phê duyệt bổ sung nếu quy trình yêu cầu.

Ví dụ, tạm chuyển một rule gây block sai sang warning trong một repository có thể là biện pháp giảm tác động. Phải ghi rõ repository, rule, expiry ngắn, owner và cách kiểm tra lại. Không tắt toàn bộ quality gate nếu chỉ một rule gặp sự cố.

Sau sự cố, thực hiện post-change review: thay đổi có đúng phạm vi không, có làm mất kiểm soát nào không, thời gian hiệu lực thực tế là gì và cần sửa nguyên nhân gốc nào?

## 12. Rollback cũng là một thay đổi có lịch sử

Rollback không nên xóa hoặc sửa change record trước đó. Nó là một sự kiện mới có liên kết tới thay đổi bị quay lui.

Một rollback record cần:

- Change ID được rollback.
- Lý do và bằng chứng kích hoạt rollback.
- Cấu hình cần khôi phục.
- Thời điểm phê duyệt và thời điểm thực tế khôi phục.
- Người thực hiện.
- Kết quả xác minh sau rollback.
- Các analysis bị ảnh hưởng trong khoảng thời gian cấu hình lỗi có hiệu lực.
- Hành động follow-up để tránh lặp lại.

### 12.1. Khôi phục giá trị không đồng nghĩa xóa lịch sử

Nếu gate threshold từ 75% đổi lên 80% rồi được rollback về 75%, lịch sử cần thể hiện ba giai đoạn:

1. Gate 75% có hiệu lực trước thay đổi.
2. Gate 80% có hiệu lực trong khoảng đã ghi nhận.
3. Gate 75% có hiệu lực trở lại sau rollback.

Không viết lại bản ghi cũ thành “75% luôn có hiệu lực”. Điều đó sẽ làm mất khả năng giải thích các PR đã bị gate 80% đánh giá.

### 12.2. Đánh giá analysis trong khoảng thay đổi

Nếu cấu hình mới có lỗi, xác định các analysis đã dùng nó. Có thể cần chạy lại analysis trên revision liên quan sau khi cấu hình được sửa. Ghi rõ kết quả nào bị supersede và kết quả nào vẫn là bằng chứng lịch sử.

## 13. Lưu trữ audit trail và bảo đảm tính toàn vẹn

Audit trail cần cho biết ai làm gì, khi nào, trên phạm vi nào và kết quả ra sao.

Nên lưu:

- Change ID và liên kết parent/superseding/rollback.
- Người đề xuất, reviewer, approver và implementer.
- Recorded, approved, applied và effective timestamps.
- Before/after diff hoặc config snapshot.
- Evidence references.
- Commit/deployment/config revision.
- Validation results.
- Status transitions và lý do.

### 13.1. Quyền chỉnh sửa

Không phải ai có quyền sửa code cũng nên có quyền thay quality gate hoặc policy toàn tổ chức. Phân quyền theo rủi ro:

- Module owner có thể đề xuất thay đổi phạm vi module.
- Policy owner phê duyệt control và threshold.
- Security owner phê duyệt thay đổi security controls hoặc accepted risk.
- Platform owner triển khai scanner/server configuration.
- Auditor hoặc người có quyền phù hợp có thể đọc lịch sử và bằng chứng.

### 13.2. Lịch sử bất biến hoặc có thể truy vết

Dùng version control, audit log hoặc change management system có lịch sử. Nếu nền tảng cho phép chỉnh sửa bản ghi, cần giữ version trước và ghi ai sửa, khi nào, lý do gì. Không dựa vào một file cấu hình hiện tại để tái dựng lịch sử đã bị ghi đè.

### 13.3. Retention và khả năng truy cập

Giữ change record và evidence ít nhất theo thời hạn audit/engineering policy. Các link tới dashboard hoặc artifact cần có retention phù hợp. Nếu artifact hết hạn, lưu metadata hoặc snapshot cần thiết để vẫn giải thích được quyết định.

Không đưa secret, dữ liệu cá nhân hoặc source snippets nhạy cảm vào audit record nếu không cần. Dùng reference có kiểm soát quyền truy cập.

## 14. Phát hiện cấu hình đã thay đổi nhưng không có change record

Một rủi ro phổ biến là cấu hình trên scanner server bị chỉnh trực tiếp ngoài repository. Điều này tạo drift và khiến không rõ ai đã thay đổi.

Có thể phát hiện bằng cách:

- Định kỳ export cấu hình thực tế và so với policy/config-as-code.
- So sánh profile/gate revision với version được phê duyệt.
- Theo dõi audit events của scanner server.
- Cảnh báo khi rule, parameter hoặc exclusion thay đổi ngoài deployment pipeline.
- Kiểm tra config hash tại thời điểm analysis.
- Đối chiếu change IDs đang có hiệu lực với deployment records.

Nếu phát hiện thay đổi không có record:

1. Ghi nhận snapshot hiện tại và thời điểm phát hiện.
2. Xác định người thực hiện qua audit log nếu có.
3. Đánh giá phạm vi và analysis bị ảnh hưởng.
4. Tạo corrective change record, ghi rõ đây là phát hiện sau sự kiện.
5. Khôi phục cấu hình đã duyệt hoặc phê duyệt thay đổi theo quy trình.
6. Bổ sung kiểm soát để ngăn chỉnh sửa ngoài luồng.

Không tự điền một lý do giả định hoặc backdate approval. Nếu không xác định được người hoặc thời điểm chính xác, ghi là unknown và nêu giới hạn điều tra.

## 15. Báo cáo tác động của thay đổi theo thời gian

Dashboard chất lượng nên có khả năng đánh dấu các mốc cấu hình để người xem hiểu trend.

Ví dụ:

| Thời điểm | Thay đổi | Tác động cần diễn giải |
| --- | --- | --- |
| 01/12 | Bật thêm rule security | Finding security có thể tăng do độ bao phủ rule. |
| 05/12 | Sửa source exclusions | LOC và tổng finding có thể thay đổi do scope. |
| 10/12 | Đổi new-code baseline | New/existing classification thay đổi. |
| 15/12 | Coverage threshold tăng 75% lên 80% | Gate pass rate có thể giảm dù coverage thực tế không đổi. |
| 20/12 | Nâng analyzer version | Finding và processing time có thể thay đổi. |

Đây là các ví dụ minh họa. Dashboard nên có marker gắn với Change ID, effective time và config revision. Người đọc có thể lọc trend trước/sau thay đổi và mở record để xem lý do.

### 15.1. Không quy mọi biến động cho source code

Khi finding count tăng, kiểm tra:

- Source diff và commit.
- Rule/profile change.
- Scope/exclusion change.
- Scanner/analyzer upgrade.
- Baseline/new-code definition.
- Issue lifecycle và deduplication.

Khi metric giảm hoặc tăng, kiểm tra công thức, denominator, report mapping và source scope. Nếu semantics thay đổi, đánh dấu discontinuity thay vì nối dữ liệu thành một trend liên tục không tương đương.

### 15.2. So sánh trước/sau có kiểm soát

Để đánh giá một thay đổi, chọn revision hoặc cohort phù hợp và giữ các yếu tố khác ổn định khi có thể. Ví dụ, muốn đo tác động của threshold mới, chạy lại một tập analysis đại diện với gate cũ và mới nhưng cùng findings/metrics đầu vào. Không thay đồng thời threshold, source scope và analyzer nếu mục tiêu là cô lập tác động của threshold.

## 16. Những sai lầm thường gặp

**Chỉ ghi ngày merge:** cấu hình có thể được triển khai và có hiệu lực muộn hơn. Lưu riêng approved, applied và effective time.

**Ghi lý do chung chung:** người đọc không hiểu vấn đề nào dẫn tới thay đổi. Liên kết finding, incident, metric hoặc quyết định cụ thể.

**Không lưu before/after:** khó biết chính xác giá trị nào đã đổi. Lưu diff hoặc snapshot có version.

**Backdate bản ghi để khớp ngày triển khai:** làm sai lệch audit trail. Giữ recorded time thật và effective time thực tế như hai trường riêng.

**Dùng ngày giờ không có múi giờ:** các nhóm hiểu khác nhau về thời điểm áp dụng. Dùng ISO 8601 với offset hoặc UTC.

**Coi approval là deployment:** phê duyệt chưa chứng minh cấu hình đã được áp dụng. Lưu deployment/config revision và readback.

**Đổi gate không mô phỏng tác động:** có thể block hàng loạt PR ngoài dự kiến. Chạy thử trên analysis đại diện và thông báo trước.

**Thêm exclusion mà không đếm file bị loại:** có thể vô tình loại cả source tree. Kiểm tra scope và file counts trước/sau.

**Đổi baseline mà không ghi lý do:** finding bị phân loại lại và trend mất ý nghĩa. Lưu baseline cũ/mới, commit và hiệu lực.

**Rollback bằng cách xóa commit/change record:** làm mất lịch sử các analysis đã dùng cấu hình đó. Tạo rollback event liên kết với change gốc.

**Sửa trực tiếp server ngoài luồng:** policy-as-code và cấu hình thực tế lệch nhau. Theo dõi drift và audit events.

**Không gắn change với analysis:** không thể biết một PR đã dùng policy nào. Lưu config revision/change IDs cùng analysis metadata.

## 17. Checklist cho mỗi thay đổi cấu hình

- [ ] Có Change ID duy nhất và title mô tả rõ.
- [ ] Lý do nêu vấn đề, mục tiêu và bằng chứng cụ thể.
- [ ] Scope ghi rõ project, repository, branch, module và loại analysis.
- [ ] Khu vực cấu hình được xác định: rule, profile, gate, scope, baseline, scanner hoặc exception.
- [ ] Giá trị before/after và diff có thể truy vết.
- [ ] Tác động tới findings, metrics, CI và merge flow được đánh giá.
- [ ] Có người đề xuất, reviewer, approver và implementer phù hợp.
- [ ] Recorded time, approved time, applied time và effective time được phân biệt.
- [ ] Timestamp có timezone hoặc được lưu theo UTC.
- [ ] Effective from/until được xác định nếu thay đổi có thời hạn.
- [ ] Rollout theo môi trường/cohort có application record riêng.
- [ ] Có validation, fixture hoặc analysis thử phù hợp.
- [ ] Deployment ID, commit SHA hoặc config revision được lưu.
- [ ] Analysis mới liên kết với policy/profile/gate/scope revision đang có hiệu lực.
- [ ] Dashboard có marker để diễn giải trend trước/sau.
- [ ] Exception có owner, approver, mitigation và expiry.
- [ ] Rollback tạo change record mới và giữ lịch sử bản gốc.
- [ ] Cấu hình thực tế được đối chiếu với nguồn có thẩm quyền.
- [ ] Thay đổi ngoài luồng được phát hiện và xử lý.
- [ ] Change record và evidence có retention, quyền truy cập phù hợp.

Ghi nhận lý do thay đổi và thời điểm có hiệu lực giúp nhóm giải thích chính xác vì sao kết quả continuous inspection thay đổi và policy nào đã được áp dụng cho từng analysis. Khi change record có before/after, evidence, approver, timestamp, phạm vi và config revision, lịch sử cấu hình trở thành một phần của bằng chứng chất lượng. Điều đó hỗ trợ audit, điều tra sự cố, so sánh metrics và rollback mà không làm mất dấu các quyết định trước đây.
