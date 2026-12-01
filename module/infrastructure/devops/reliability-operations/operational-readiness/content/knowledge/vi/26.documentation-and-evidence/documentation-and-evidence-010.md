# Xác định hạn sử dụng và điều kiện cần làm mới bằng chứng

Bằng chứng vận hành không có giá trị vô thời hạn. Một báo cáo restore test có thể chứng minh backup đã khôi phục được tại thời điểm kiểm tra, nhưng không chứng minh backup mới nhất vẫn dùng được sau khi thay đổi encryption key, storage, dung lượng hoặc quy trình. Một sơ đồ kiến trúc có thể đúng khi phát hành, nhưng trở nên lỗi thời sau khi thêm region, đổi DNS hoặc chuyển owner. Một chứng nhận của nhà cung cấp có thể còn hiệu lực về ngày tháng nhưng không bao phủ sản phẩm, region hoặc subprocessor mà dịch vụ đang sử dụng.

Vì vậy, hồ sơ và bằng chứng cần có vòng đời rõ ràng: nguồn tạo, phạm vi, ngày thu thập, điều kiện hiệu lực, owner, thời điểm review tiếp theo, hạn sử dụng nếu có và trigger làm bằng chứng mất hiệu lực sớm. Làm mới bằng chứng không đơn giản là thay ngày trên tài liệu hoặc chạy lại một lệnh. Người sở hữu phải xác nhận nội dung vẫn phản ánh thực tế, kiểm tra các điều kiện liên quan và lưu kết quả có thể truy vết.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, bằng chứng hỗ trợ quyết định dịch vụ có sẵn sàng vận hành production hay không. Các nhóm bằng chứng gồm ownership, SLI/SLO, capacity, alerting, runbook, incident response, security, backup/restore, continuity và vendor integration. Operational Readiness Review (ORR) cần đánh giá bằng chứng còn mới và đúng phạm vi, biết khi nào phải làm mới, ai chịu trách nhiệm và cách xử lý khi evidence hết hạn hoặc bị invalidated. Một tài liệu có ngày cập nhật gần đây chưa chắc đã được xác minh; một bằng chứng cũ vẫn có thể hợp lệ nếu điều kiện hiệu lực được chứng minh còn nguyên.

## 1. Vòng đời của bằng chứng vận hành

Bằng chứng (evidence) là thông tin có thể kiểm tra được dùng để hỗ trợ một kết luận hoặc quyết định. Trong readiness review, evidence có thể là test report, dashboard snapshot, audit log, runbook exercise, approval record, configuration export, vendor assurance report hoặc kết quả restore.

### 1.1. Các giai đoạn vòng đời

~~~mermaid
flowchart LR
    A[Create / collect] --> B[Validate source and scope]
    B --> C[Record validity conditions]
    C --> D[Use in readiness decision]
    D --> E[Monitor change and expiry]
    E --> F{Still valid?}
    F -->|Yes| G[Review and retain]
    G --> E
    F -->|No / uncertain| H[Refresh or replace]
    H --> B
    F -->|Superseded| I[Archive with traceability]
~~~

Vòng đời không kết thúc khi ORR đóng. Evidence tiếp tục được theo dõi vì hệ thống, nhà cung cấp, nhân sự và giả định vận hành thay đổi theo thời gian.

### 1.2. Evidence phải gắn với một claim

Một claim là kết luận cần được hỗ trợ, ví dụ:

- Backup của database có thể restore trong RTO đã cam kết.
- Alert critical đến đúng on-call trong thời gian mục tiêu.
- Service chịu được peak traffic dự kiến mà không vượt SLO.
- Runbook rollback có thể được người trực thực hiện.
- Break-glass access hoạt động khi SSO chính không khả dụng.
- Nhà cung cấp có kiểm soát bảo mật phù hợp với phạm vi dịch vụ đang dùng.

Mỗi evidence record cần nêu rõ claim hoặc requirement nào được hỗ trợ. Một file không gắn với quyết định cụ thể sẽ khó biết khi nào cần review hoặc làm mới.

### 1.3. Phân biệt tài liệu, record và evidence

- **Tài liệu hướng dẫn:** mô tả cách thực hiện, như runbook hoặc policy.
- **Record:** ghi lại một sự kiện hoặc quyết định đã diễn ra, như change record hoặc approval.
- **Evidence:** dữ liệu hỗ trợ một claim, có thể là tài liệu, record, test output hoặc kết hợp nhiều nguồn.

Một runbook tồn tại không chứng minh thao tác đã được thử. Một approval record không chứng minh kiểm soát kỹ thuật hoạt động. Cần kết hợp đúng loại evidence cho từng claim.

## 2. Hạn sử dụng, ngày review và điều kiện hiệu lực

Không phải mọi bằng chứng đều có một ngày hết hạn cố định. Cần phân biệt thời hạn do nguồn phát hành quy định, chu kỳ review nội bộ và các sự kiện làm bằng chứng mất hiệu lực trước thời hạn.

### 2.1. Ba khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Expiry date | Ngày bằng chứng hoặc chứng thư hết hiệu lực theo nguồn hoặc policy | Certificate hết hạn ngày 30/06 |
| Review due date | Ngày owner phải xem xét lại bằng chứng | Runbook cần được review sau 6 tháng |
| Validity condition | Điều kiện mà evidence phải tiếp tục đáp ứng để hỗ trợ claim | Cùng artifact, config, region và dependency như lúc test |

Expiry date không thay thế review date. Một vendor report có thể chưa hết hạn theo tài liệu nhưng đã không còn bao phủ region đang dùng. Ngược lại, một sơ đồ không có expiry date vẫn cần review khi topology thay đổi.

### 2.2. Event-driven invalidation

Bằng chứng có thể mất hiệu lực ngay khi xảy ra sự kiện, dù review date còn ở tương lai. Ví dụ:

- Artifact, configuration hoặc infrastructure version thay đổi.
- Database schema hoặc data retention thay đổi.
- DNS, identity, network hoặc certificate path thay đổi.
- Vendor thay đổi API, quota, subprocessor hoặc region.
- SLO, RTO, RPO hoặc business requirement thay đổi.
- Incident chứng minh giả định trước đó không đúng.
- Owner, on-call, approval authority hoặc quy trình vận hành thay đổi.
- Test environment không còn đại diện cho production.

### 2.3. Evidence không có expiry date

Nếu nguồn không công bố expiry, không tự đặt ngày hết hạn như thể đó là quy định của nguồn. Thay vào đó, xác định:

- Review cadence nội bộ.
- Điều kiện hiệu lực.
- Trigger cần làm mới.
- Owner xác nhận.
- Mức độ rủi ro nếu evidence trở nên stale.

Ví dụ, sơ đồ kiến trúc không nhất thiết hết hạn sau 90 ngày. Nó cần được cập nhật khi dependency, trust boundary, data flow hoặc deployment topology thay đổi và được review định kỳ để phát hiện thay đổi chưa được phản ánh.

## 3. Metadata tối thiểu của một evidence record

Evidence cần đủ metadata để người khác xác minh nguồn, phạm vi và tính mới mà không phải suy đoán.

### 3.1. Các trường khuyến nghị

| Trường | Mục đích |
|---|---|
| Evidence ID | Định danh ổn định |
| Title/type | Tên và loại bằng chứng |
| Related claim/control | Requirement hoặc readiness claim được hỗ trợ |
| Service/scope | Service, environment, region, tenant và resource |
| Source/issuer | Hệ thống hoặc tổ chức tạo bằng chứng |
| Owner | Người chịu trách nhiệm về tính đúng và review |
| Collected/issued date | Ngày tạo hoặc phát hành |
| Valid from / valid until | Khoảng hiệu lực nếu có |
| Review due date | Ngày xem xét tiếp theo |
| Validity conditions | Phiên bản, cấu hình, topology hoặc điều kiện nền |
| Trigger events | Thay đổi làm evidence cần review ngay |
| Method | Cách thu thập hoặc kiểm thử |
| Result/status | Kết quả và trạng thái hiện tại |
| Limitations | Phạm vi không được chứng minh |
| Integrity/reference | Hash, URI, version hoặc record ID |
| Approval | Reviewer/approver và thời điểm |
| Supersedes/superseded by | Liên kết phiên bản cũ và mới |

Không phải evidence nào cũng cần tất cả trường. Tuy nhiên, owner, nguồn, ngày, phạm vi, claim và điều kiện hiệu lực là thông tin cốt lõi đối với bằng chứng quan trọng.

### 3.2. Ví dụ evidence record

~~~yaml
evidence:
  id: EVD-BACKUP-RESTORE-014
  title: "Restore test cho database checkout"
  type: recovery-test
  service: checkout
  scope:
    environment: dr-test
    region: region-b
    database_class: managed-postgresql
  supports:
    - "Restore database trong RTO 60 phút"
    - "Data loss không vượt RPO 5 phút"
  source:
    system: recovery-test-runner
    run_id: restore-2026-11-12-01
  owner: database-operations
  collected_at: "2026-11-12T09:00:00Z"
  review_due: "2027-02-12"
  validity_conditions:
    - "Database engine major version không thay đổi"
    - "Backup encryption key và restore permission còn hiệu lực"
    - "Restore target có capacity tương đương"
  triggers:
    - "Backup policy hoặc storage class thay đổi"
    - "Encryption key rotation"
    - "Database version upgrade"
    - "Backup volume tăng vượt test envelope"
  result:
    status: pass
    restore_duration_minutes: 42
    observed_data_loss_minutes: 2
  limitations:
    - "Chưa kiểm thử restore toàn bộ multi-region dependency"
~~~

Các giá trị trên chỉ minh họa cấu trúc. Ngày review và giới hạn thực tế phải theo policy, RTO/RPO và workload của dịch vụ.

### 3.3. Không lưu secret trong evidence

Evidence có thể chứa thông tin nhạy cảm như token, account ID, internal hostname, customer data hoặc security configuration. Cần:

- Làm sạch token, password, private key và session cookie.
- Dùng reference đến secret store thay vì copy secret.
- Hạn chế dữ liệu cá nhân và payload nghiệp vụ.
- Phân quyền truy cập theo nhu cầu.
- Ghi rõ classification và retention.
- Dùng hash hoặc immutable storage khi cần chứng minh tính toàn vẹn.

Làm sạch dữ liệu không được xóa mất thông tin cần để đánh giá claim. Nếu phải che một trường, giữ metadata đủ để người reviewer hiểu phạm vi và phương pháp kiểm tra.

## 4. Xác định chu kỳ review theo loại bằng chứng

Một chu kỳ cố định cho mọi evidence sẽ không phù hợp. Certificate có expiry chính xác; restore test phụ thuộc tốc độ thay đổi dữ liệu và backup; runbook phụ thuộc mức độ thay đổi quy trình; vendor assurance phụ thuộc kỳ báo cáo và scope.

### 4.1. Các nhóm evidence

| Nhóm evidence | Ví dụ | Cơ sở xác định review/expiry |
|---|---|---|
| Certificate/credential | TLS certificate, signing certificate, key metadata | Ngày hết hạn, rotation schedule, revocation |
| Vendor assurance | SOC report, ISO certificate, penetration test summary | Kỳ báo cáo, scope, expiry của chứng nhận |
| Technical test | Load, failover, restore, security test | Thay đổi hệ thống, workload, dependency và test envelope |
| Operational exercise | Game day, incident tabletop, access test | Thay đổi owner, runbook, tool, role và incident process |
| Configuration evidence | IAM policy, firewall rule, DNS zone, alert config | Drift, change event và review access/config |
| Architecture/design | Dependency map, data flow, topology | Thay đổi thành phần, trust boundary, region hoặc integration |
| Process/documentation | Runbook, escalation matrix, continuity plan | Thay đổi quy trình, owner, tool và kết quả diễn tập |
| Performance baseline | Capacity model, latency profile, queue behavior | Traffic growth, data growth, tier/quota và workload mix |
| Approval/risk acceptance | Risk sign-off, exception, waiver | Expiry, scope change, trigger và authority delegation |

### 4.2. Chu kỳ review là chính sách nội bộ

Tần suất tham khảo có thể được tổ chức dùng để bắt đầu thiết kế policy:

| Mức quan trọng | Review tham khảo | Ví dụ |
|---|---|---|
| Critical, biến động cao | Hàng tháng hoặc theo mỗi thay đổi lớn | Emergency access, critical alert route, backup/restore |
| High | Hàng quý hoặc theo trigger | Runbook production, vendor dependency, capacity model |
| Medium | Nửa năm | Architecture overview, operational process, support contact |
| Low, ít thay đổi | Hàng năm hoặc khi có thay đổi | Tài liệu tham khảo ổn định, hướng dẫn ít tác động |

Đây không phải thời hạn bắt buộc chung. Tổ chức cần điều chỉnh theo risk appetite, regulatory obligations, service tier, tốc độ thay đổi và yêu cầu của nguồn phát hành. Nếu policy quy định thời hạn ngắn hơn, phải theo policy.

### 4.3. Xác định chu kỳ từ rủi ro

Review cadence nên ngắn hơn khi:

- Evidence hỗ trợ một control critical hoặc readiness gate.
- Hệ thống thay đổi thường xuyên.
- Hậu quả nếu evidence sai là lớn.
- Dependency nằm ngoài quyền kiểm soát.
- Không có cơ chế tự động phát hiện drift.
- Evidence đã từng phát hiện sai lệch.
- Thời gian cần khắc phục dài.

Có thể dùng mô hình đơn giản:

~~~text
Review urgency increases with:
  criticality
  x change frequency
  x impact if stale
  x uncertainty
~~~

Không dùng công thức này như phép tính risk score chính thức nếu tổ chức chưa phê duyệt phương pháp định lượng. Nó chỉ giúp suy nghĩ về các yếu tố ảnh hưởng đến tần suất review.

## 5. Xác định điều kiện làm mới theo loại bằng chứng

Điều kiện làm mới cần cụ thể hơn một ngày trên lịch. Mỗi evidence type cần trigger phù hợp với điều mà nó đang chứng minh.

### 5.1. Architecture và dependency map

Làm mới khi:

- Thêm/bỏ service, database, queue hoặc external integration.
- Thay đổi region, availability zone, network path hoặc trust boundary.
- Thay đổi data flow, data classification hoặc retention.
- Thay đổi identity provider, DNS, KMS hoặc secrets path.
- Thay đổi owner hoặc support boundary.
- Incident cho thấy dependency hoặc failure mode chưa được ghi nhận.

Kiểm tra lại các node, edge, direction, protocol, owner, failure domain và điểm lỗi chung. Không chỉ cập nhật hình vẽ; cần xác nhận với owner của thành phần.

### 5.2. Runbook và operating procedure

Làm mới khi:

- Command/API thay đổi syntax hoặc semantics.
- Resource name, namespace, label, endpoint hoặc permission thay đổi.
- Recovery sequence hoặc rollback strategy thay đổi.
- On-call, approver hoặc escalation contact thay đổi.
- Incident hoặc game day phát hiện bước không thực hiện được.
- Công cụ hoặc phiên bản nền tảng không còn được hỗ trợ.

Bằng chứng làm mới nên bao gồm owner review và kết quả thử thao tác quan trọng. Chỉ đổi ngày cập nhật mà không xác minh nội dung không làm runbook trở nên current.

### 5.3. Backup và restore evidence

Làm mới khi:

- Backup policy, schedule, retention hoặc storage class thay đổi.
- Dung lượng hoặc tốc độ tăng trưởng dữ liệu vượt test envelope.
- Encryption key, KMS policy hoặc restore identity thay đổi.
- Database engine, schema hoặc topology thay đổi.
- Backup location, region hoặc replication path thay đổi.
- Restore test thất bại hoặc không đạt RTO/RPO.
- Incident cho thấy backup thiếu dữ liệu hoặc không thể truy cập.

Kiểm tra restore với volume và dependency đại diện. Một backup job thành công chỉ chứng minh dữ liệu đã được ghi theo cơ chế backup; restore test mới chứng minh khả năng khôi phục trong điều kiện đã thử.

### 5.4. Capacity và performance evidence

Làm mới khi:

- Traffic forecast, peak, burst hoặc tenant mix thay đổi.
- Compute/database tier, quota hoặc autoscaling policy thay đổi.
- Payload size, data volume, cardinality hoặc hot key thay đổi.
- Dependency hoặc network latency thay đổi.
- SLO/latency target thay đổi.
- Production metrics lệch khỏi model vượt tolerance.

So sánh workload profile hiện tại với test profile cũ. Không chỉ so sánh tổng RPS; xem concurrency, read/write ratio, request mix, queue age, connection pool và thời lượng peak.

### 5.5. Alerting và observability evidence

Làm mới khi:

- SLI, SLO hoặc alert threshold thay đổi.
- Metric name, label, sampling hoặc pipeline thay đổi.
- Alert route, paging provider hoặc on-call rotation thay đổi.
- Dashboard hoặc query backend đổi version.
- Incident không được phát hiện hoặc alert tạo noise.
- Synthetic check không còn đại diện cho user journey.

Kiểm thử end-to-end từ tín hiệu đến đúng người nhận, không chỉ xác minh alert rule tồn tại.

### 5.6. Identity, security và access evidence

Làm mới khi:

- IAM policy, role, group mapping hoặc MFA thay đổi.
- Identity provider/federation hoặc token TTL thay đổi.
- Credential, certificate, KMS key hoặc secret rotation.
- Security baseline, vulnerability hoặc threat model thay đổi.
- Break-glass path hoặc privileged access process thay đổi.
- Owner hoặc người được phép phê duyệt thay đổi.

Kiểm tra cả quyền được cấp và quyền bị từ chối. Một screenshot cho thấy đăng nhập thành công không chứng minh authorization đúng hoặc least privilege được duy trì.

### 5.7. Vendor assurance và hợp đồng

Làm mới khi:

- Báo cáo assurance mới được phát hành hoặc báo cáo cũ hết kỳ.
- Phạm vi chứng nhận thay đổi hoặc có ngoại lệ mới.
- Vendor đổi product, region, subprocessor hoặc data residency.
- SLA, support tier, quota hoặc API contract thay đổi.
- Vendor có incident nghiêm trọng hoặc lặp lại.
- Hợp đồng gia hạn, chấm dứt hoặc điều khoản exit thay đổi.

Kiểm tra ngày phát hành, kỳ báo cáo, phạm vi sản phẩm và ngoại lệ. Một chứng nhận còn hạn có thể không bao phủ tenant hoặc dịch vụ đang sử dụng.

### 5.8. Ownership, escalation và incident exercise

Làm mới khi:

- Service Owner, technical owner hoặc support team đổi.
- On-call rotation, paging schedule hoặc contact path đổi.
- Incident severity hoặc escalation policy đổi.
- Team chuyển địa điểm, múi giờ hoặc mô hình hỗ trợ.
- Diễn tập cho thấy người trực không tìm được owner hoặc không có quyền.

Kiểm tra contact path bằng test có kiểm soát, không chỉ đọc tên trong danh sách.

## 6. Event trigger và scheduled review

Scheduled review giúp phát hiện evidence cũ theo lịch. Event-driven review giúp phản ứng ngay khi điều kiện nền tảng thay đổi. Cả hai cần được kết hợp.

### 6.1. Scheduled review

Scheduled review phù hợp khi:

- Nguồn có kỳ phát hành hoặc expiry cố định.
- Evidence ít thay đổi nhưng vẫn cần xác nhận định kỳ.
- Không có event stream đáng tin cậy để phát hiện drift.
- Chính sách yêu cầu review theo chu kỳ.

Ví dụ: xem lại vendor assurance hàng năm, review architecture theo nửa năm hoặc kiểm tra contact list theo quý. Chu kỳ phải được xác định từ policy và rủi ro của dịch vụ.

### 6.2. Event-driven review

Event trigger có thể đến từ:

- Change management hoặc deployment pipeline.
- Infrastructure/config drift detection.
- Incident, problem record hoặc postmortem.
- Vendor notice, status page hoặc security advisory.
- Certificate/credential expiry monitor.
- SLO breach hoặc capacity threshold.
- Access review hoặc personnel change.
- Backup/restore test failure.
- Risk acceptance expiry.

Khi trigger xảy ra, không phải lúc nào cũng cần chạy lại test ngay. Trước tiên xác định evidence và claim bị ảnh hưởng; sau đó chọn refresh phù hợp.

### 6.3. Trigger matrix

| Trigger | Evidence cần review | Hành động ban đầu |
|---|---|---|
| Release/runtime upgrade | Compatibility, performance, security test | Truy vết artifact và regression evidence |
| Infrastructure resize | Capacity, latency, backup/restore | Đối chiếu fingerprint và chọn load/restore test |
| IAM/SSO change | Access review, break-glass, runbook | Kiểm tra AuthN/AuthZ và emergency access |
| DNS/network change | Dependency map, failover test | Kiểm tra resolution từ các failure domain |
| Vendor API/quota change | Integration test, vendor risk, fallback | Contract/load test và cập nhật risk |
| Backup policy/key change | Backup/restore evidence | Thực hiện restore test theo phạm vi |
| Alert/on-call change | Paging evidence, escalation matrix | Test notification end-to-end |
| Incident/postmortem | Runbook, assumption, control evidence | Đánh giá finding và revalidation |
| Owner/team change | RACI, contact, approval record | Xác nhận ownership và access |
| Evidence review due | Evidence theo inventory | Owner xác nhận còn hiệu lực hoặc refresh |

### 6.4. Tránh trigger storm

Một thay đổi lớn có thể phát sinh nhiều event và làm hàng trăm evidence bị đánh dấu review cùng lúc. Cần:

- Gom event theo change ID hoặc component.
- Loại bỏ duplicate notification.
- Phân loại criticality và dependency.
- Ưu tiên evidence hỗ trợ readiness gate hoặc control critical.
- Gán owner và deadline theo mức rủi ro.
- Theo dõi các evidence đang chờ review.

Không tự động đánh dấu tất cả evidence là invalid chỉ vì có event bất kỳ. Event cần khởi tạo impact analysis, không thay thế quyết định chuyên môn.

## 7. Phân loại trạng thái freshness và validity

Trạng thái evidence cần cho biết có thể dùng nó để hỗ trợ quyết định hiện tại hay không.

### 7.1. Trạng thái đề xuất

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Current | Còn trong scope và validity conditions đã xác minh | Có thể dùng cho claim |
| Due for review | Đến kỳ xem xét nhưng chưa xác nhận hết hiệu lực | Giao owner review |
| Needs refresh | Có thay đổi cần cập nhật hoặc chạy lại một phần | Tạo refresh task và xác định scope |
| Stale | Quá cũ hoặc không đủ căn cứ để hỗ trợ claim hiện tại | Không dùng như bằng chứng current |
| Invalidated | Trigger làm điều kiện nền tảng không còn đúng | Đánh giá lại claim và revalidate |
| Expired | Đã qua expiry theo nguồn hoặc policy | Thay thế hoặc gia hạn theo quy trình hợp lệ |
| Superseded | Có phiên bản mới thay thế | Giữ bản cũ để truy vết |
| Inconclusive | Không đủ dữ liệu để xác định hiệu lực | Bổ sung evidence hoặc ghi risk |
| Retired | Claim hoặc control không còn áp dụng | Lưu lý do và tham chiếu thay thế |

### 7.2. Stale khác expired

Một evidence có thể stale trước expiry date nếu điều kiện đã thay đổi. Ngược lại, evidence không có expiry date vẫn có thể current nếu owner xác minh validity conditions còn đúng và review cadence chưa đến.

Không dùng một trường status đơn lẻ để diễn đạt cả expiry, review và validity. Nếu hệ thống quản lý cho phép, lưu riêng:

- Validity status.
- Review status.
- Expiry date.
- Next review date.
- Last verified date.

### 7.3. Xử lý evidence không rõ trạng thái

Nếu không xác định được nguồn, ngày, scope hoặc owner, đánh dấu Needs review/Unknown theo quy ước. Không mặc định Current. Với claim quan trọng, cần tìm nguồn thay thế hoặc thực hiện kiểm tra mới.

## 8. Quy trình làm mới bằng chứng

Làm mới cần giữ được liên kết giữa evidence cũ, trigger, phạm vi thay đổi và kết quả mới.

### Bước 1 — Nhận trigger hoặc đến kỳ review

Ghi evidence ID, trigger source, thời điểm, owner và claim liên quan.

### Bước 2 — Kiểm tra nguồn và bản hiện tại

Xác minh nguồn gốc, version, scope, expiry, review due và lịch sử thay đổi. Không ghi đè evidence cũ.

### Bước 3 — Đánh giá validity conditions

So sánh artifact, config, environment, dependency, data, owner và policy hiện tại với điều kiện lúc tạo evidence.

### Bước 4 — Xác định impact

Tìm readiness claim, control, runbook và risk register phụ thuộc evidence. Xác định phần nào còn hợp lệ.

### Bước 5 — Chọn cách refresh

Có thể là xác nhận lại từ nguồn, review tài liệu, chạy targeted test, lặp test đầy đủ, diễn tập hoặc yêu cầu vendor phát hành report mới.

### Bước 6 — Xác định acceptance criteria

Ghi rõ điều kiện PASS/FAIL, scope, dữ liệu, môi trường, người review, stop condition và evidence cần lưu.

### Bước 7 — Thu thập evidence mới

Thực hiện kiểm tra và lưu output đã làm sạch, timestamp, actor, version, source và limitation.

### Bước 8 — Review và phê duyệt

Owner và reviewer phù hợp xác nhận result. Với evidence assurance bên ngoài hoặc risk acceptance, dùng đúng thẩm quyền.

### Bước 9 — Cập nhật trạng thái và liên kết phiên bản

Đánh dấu bản cũ Superseded hoặc Invalidated, liên kết đến bản mới và giữ lịch sử.

### Bước 10 — Cập nhật readiness và lịch tiếp theo

Đồng bộ claim, risk, ORR decision, review due date và trigger. Gán owner cho action còn mở.

## 9. Chọn mức làm mới theo rủi ro

Không phải evidence nào đến kỳ cũng cần tạo lại từ đầu. Có thể review nguồn, xác minh điều kiện hoặc thực hiện test mới tùy mức thay đổi.

### 9.1. Các mức refresh

| Mức | Cách làm | Ví dụ |
|---|---|---|
| Level 0 — Confirm | Owner xác nhận nguồn và validity conditions còn đúng | Contact list hoặc document reference |
| Level 1 — Review | Reviewer kiểm tra nội dung, scope và change history | Architecture map, vendor report |
| Level 2 — Targeted check | Chạy phép kiểm tra hẹp cho một claim | DNS lookup, RBAC test, alert delivery |
| Level 3 — Re-test | Lặp test chức năng hoặc phi chức năng đại diện | Load, failover, restore, security test |
| Level 4 — Exercise/review | Diễn tập hoặc mở lại readiness review | DR exercise, incident game day, ORR re-review |

Mức refresh phải đủ để xác nhận claim. Một review văn bản không thể thay thế restore test khi cần chứng minh backup có thể khôi phục.

### 9.2. Các yếu tố lựa chọn

- Mức độ critical của claim/control.
- Hậu quả nếu evidence sai hoặc stale.
- Quy mô và loại thay đổi.
- Tốc độ thay đổi của dependency.
- Chất lượng và độ độc lập của nguồn.
- Khả năng tự động xác minh.
- Thời gian cần để khắc phục nếu phát hiện lỗi.
- Thời gian còn lại trước go-live hoặc review gate.

### 9.3. Xử lý khi không thể refresh đúng hạn

Nếu evidence quan trọng không thể làm mới trước review:

- Ghi rõ lý do và dependency gây chậm.
- Đánh giá rủi ro khi tiếp tục dựa trên evidence cũ.
- Xem xét giới hạn rollout, feature hoặc tenant.
- Tăng monitoring hoặc dùng control bù đã được kiểm chứng.
- Giao owner, deadline và authority chấp nhận nếu policy cho phép.
- Đặt ngày hết hạn cho ngoại lệ và trigger mở lại.

Không tự kéo dài expiry hoặc thay ngày review chỉ để tránh một finding. Việc gia hạn phải theo quy trình và thẩm quyền tương ứng.

## 10. Kiểm tra tính toàn vẹn và provenance

Evidence chỉ hữu ích khi có thể tin rằng nó đến từ nguồn đúng, không bị thay đổi ngoài kiểm soát và đại diện cho phạm vi đã nêu.

### 10.1. Provenance

Ghi:

- Hệ thống hoặc tổ chức phát hành.
- Người hoặc identity tạo record.
- Phương pháp thu thập.
- Thời điểm, timezone và khoảng dữ liệu.
- Version của công cụ hoặc test harness.
- Scope resource và environment.
- Liên kết đến change, test run hoặc vendor report.

### 10.2. Integrity

Với evidence quan trọng, có thể dùng:

- Version control và protected branch.
- Immutable object storage hoặc retention lock.
- Hash/checksum của artifact.
- Digital signature hoặc issuer validation.
- Audit trail của hệ thống quản lý evidence.
- Access control và change history.

Hash chứng minh nội dung không đổi so với hash đã lưu; nó không chứng minh nội dung ban đầu đúng. Cần kiểm tra cả nguồn và phương pháp tạo.

### 10.3. Vendor evidence

Khi nhận report từ vendor, kiểm tra:

- Issuer và tính xác thực.
- Kỳ báo cáo và ngày phát hành.
- Product, region, tenant hoặc service scope.
- Subprocessor và exception.
- Control gap và remediation statement.
- Thời hạn chứng nhận nếu có.
- Thay đổi kể từ kỳ báo cáo.

Không suy luận rằng chứng nhận hoặc report còn hiệu lực đồng nghĩa integration của tổ chức đã được kiểm thử. Cần evidence riêng cho cấu hình, data flow, identity và fallback của chính dịch vụ.

## 11. Tự động hóa theo dõi expiry và refresh

Quản lý evidence ở quy mô lớn cần inventory có cấu trúc và cơ chế nhắc việc. Automation hỗ trợ phát hiện và điều phối; owner vẫn phải xác nhận hiệu lực và quyết định phạm vi làm mới.

### 11.1. Các chức năng nên có

- Lưu metadata và link đến evidence.
- Tính ngày review/expiry theo policy.
- Gửi nhắc owner trước hạn.
- Tạo task khi đến hạn hoặc trigger event xảy ra.
- Đánh dấu evidence Needs review khi dependency thay đổi.
- Theo dõi overdue, owner chưa phản hồi và evidence thiếu metadata.
- Cảnh báo certificate/credential sắp hết hạn.
- Liên kết evidence với claim, control và ORR.
- Lưu audit khi trạng thái được đổi.

### 11.2. Mẫu nhắc việc

~~~text
Evidence ID: EVD-ALERT-021
Claim: Critical alert reaches the assigned on-call
Owner: Operations Team
Review due: 2027-02-01
Trigger: On-call provider and escalation route changed
Required action: Run end-to-end notification test
Evidence required: Test timestamp, receiver acknowledgement, route version
Escalation: Service Owner if not completed by due date
~~~

### 11.3. Không tự động gia hạn

Automation không nên tự chuyển evidence Expired thành Current chỉ vì owner không phản hồi hoặc một link vẫn truy cập được. Có thể tự động:

- Tính due date.
- Phát hiện certificate expiry.
- Đối chiếu version/config drift.
- Tạo reminder hoặc task.
- Đánh dấu Needs review theo trigger đã định.

Việc xác nhận nội dung, chấp nhận rủi ro hoặc gia hạn ngoại lệ cần người có thẩm quyền và evidence phù hợp.

### 11.4. Tránh alert fatigue

Nhắc việc cần:

- Gom theo owner/service và ưu tiên criticality.
- Có lead time phù hợp với thời gian refresh.
- Escalate khi quá hạn thay vì gửi lặp liên tục.
- Tắt reminder khi evidence được thay thế hợp lệ.
- Không gửi page cho review hành chính thông thường.
- Có dashboard theo dõi backlog evidence overdue.

## 12. Ví dụ: làm mới bằng chứng backup và restore

Một restore test đạt RTO 45 phút với database 2 TB. Sau ba tháng, dữ liệu tăng lên 3.5 TB, storage class đổi và KMS key được rotate.

### 12.1. Evidence cũ

- Test run có timestamp và database version.
- Restore duration 45 phút.
- Data loss quan sát 3 phút.
- Claim: restore trong RTO 60 phút và RPO 5 phút.
- Validity condition: dung lượng không vượt 2.2 TB, cùng storage class và key access path.

### 12.2. Trigger

Dung lượng tăng vượt test envelope, storage class và encryption key thay đổi. Evidence cũ không còn đủ để hỗ trợ claim hiện tại.

### 12.3. Refresh plan

1. Xác nhận backup mới nhất và retention.
2. Kiểm tra quyền đọc backup và KMS decrypt.
3. Chuẩn bị restore target có capacity tương ứng.
4. Chạy restore với dữ liệu đại diện.
5. Đo thời gian tải backup, decrypt, restore, replay và validation.
6. Kiểm tra data consistency và RPO thực tế.
7. Lưu test run, resource fingerprint, key reference và limitation.
8. Cập nhật claim, risk register và review date.

Nếu restore duration vượt 60 phút, không chỉ cập nhật report thành FAIL. Cần phân tích bottleneck, xác định có thể tối ưu hay cần thay đổi RTO/capacity, rồi đưa ra quyết định theo governance.

## 13. Ví dụ: làm mới bằng chứng alerting sau thay đổi on-call

Một alert test trước đây chứng minh page được gửi đến primary on-call. Tổ chức đổi paging provider và chuyển sang lịch trực theo vùng.

### 13.1. Điều kiện cũ

- Alert rule và route version cũ.
- Primary on-call nhận page trong 40 giây.
- Acknowledgement được ghi trong hệ thống cũ.
- Escalation sau 5 phút.

### 13.2. Trigger

Paging provider, schedule và escalation policy thay đổi. Evidence cũ không còn chứng minh đường alert hiện tại.

### 13.3. Refresh

- Kiểm tra alert rule và routing labels.
- Tạo canary alert với nhãn service/severity/region.
- Xác minh đúng primary on-call nhận.
- Đo delivery và acknowledgement time.
- Kiểm tra escalation khi primary không acknowledge.
- Kiểm tra secondary/backup contact.
- Xác nhận audit record và silence policy.
- Cập nhật runbook và evidence version.

Một email thông báo test được gửi thành công không chứng minh người trực đã nhận, hiểu và acknowledge page.

## 14. Ví dụ: làm mới vendor assurance

Một dịch vụ dùng SaaS xử lý dữ liệu. Vendor gửi chứng nhận và assurance report định kỳ.

### 14.1. Kiểm tra trước khi dùng lại report

- Report có đúng pháp nhân và product đang sử dụng không?
- Kỳ báo cáo có bao phủ thời gian cần đánh giá không?
- Region và subprocessor liên quan có nằm trong scope không?
- Có exception, qualification hoặc control gap nào không?
- Vendor có thông báo incident hoặc thay đổi sau ngày phát hành không?
- Data processing terms và retention có thay đổi không?

### 14.2. Khi report chưa được phát hành

Không giả định report cũ tự động kéo dài hiệu lực. Ghi evidence status là Due for review hoặc Expired theo policy, yêu cầu vendor cung cấp thông tin thay thế phù hợp và đánh giá residual risk. Nếu cần tiếp tục sử dụng, phải có decision đúng thẩm quyền, scope, guardrail và expiry.

### 14.3. Evidence thay thế

Tùy yêu cầu có thể gồm:

- Letter/bridge statement của vendor.
- Security advisory và remediation evidence.
- Updated subprocessor list.
- Contractual attestation.
- Integration-specific control test.
- Data flow/configuration review.

Evidence thay thế chỉ hỗ trợ các claim nằm trong phạm vi nó chứng minh; không được coi là tương đương report đầy đủ nếu thiếu nội dung.

## 15. Quản lý evidence quá hạn hoặc không thể làm mới

Evidence hết hạn không nên bị xóa hoặc âm thầm giữ trạng thái current. Cần đánh giá tác động và quyết định rõ cách xử lý.

### 15.1. Các trường hợp

| Tình trạng | Hành động |
|---|---|
| Đến kỳ review, điều kiện chưa đổi | Owner xác nhận và lưu review evidence |
| Đến kỳ review, có thay đổi nhỏ | Impact analysis và targeted refresh |
| Evidence expired theo issuer | Yêu cầu bản mới hoặc evidence thay thế |
| Trigger làm invalidated | Đánh dấu invalidated và revalidate claim |
| Không tìm thấy owner | Escalate Service Owner, chỉ định owner mới |
| Nguồn không còn tồn tại | Tìm evidence thay thế, ghi limitation |
| Không thể refresh trước go-live | Đánh giá risk, giới hạn scope hoặc blocker theo policy |
| Claim không còn áp dụng | Retire evidence với lý do và liên kết |

### 15.2. Không xóa lịch sử

Giữ:

- Evidence cũ và metadata gốc.
- Lý do hết hạn/invalidated.
- Ngày phát hiện.
- Người thay đổi status.
- Evidence mới hoặc action thay thế.
- Quyết định và approver nếu chấp nhận ngoại lệ.

Lịch sử giúp giải thích vì sao readiness decision tại một thời điểm khác với quyết định hiện tại.

### 15.3. Gia hạn ngoại lệ

Nếu policy cho phép gia hạn, cần:

- Lý do chưa thể làm mới.
- Risk statement và impact nếu evidence không còn current.
- Guardrail hoặc control bù.
- Authority phê duyệt.
- Phạm vi và thời hạn gia hạn.
- Trigger kết thúc sớm.
- Owner và deadline để hoàn thành refresh.

Không gia hạn lặp lại mà không xem xét vì sao refresh liên tục bị trễ. Việc trễ có thể là dấu hiệu thiếu owner, nguồn evidence không ổn định hoặc quy trình không khả thi.

## 16. Ownership và trách nhiệm review

Evidence phải có người chịu trách nhiệm, kể cả khi dữ liệu được tạo tự động hoặc phát hành bởi vendor.

### 16.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Evidence Owner | Xác nhận nguồn, scope, validity và refresh |
| Service Owner | Đảm bảo evidence hỗ trợ readiness claim của dịch vụ |
| Control Owner | Duy trì và kiểm tra hiệu lực của control |
| Technical Owner | Xác nhận version, configuration và dependency |
| Reviewer | Kiểm tra tính đầy đủ, mới và phù hợp |
| Approver/Risk Authority | Phê duyệt ngoại lệ hoặc residual risk theo policy |
| ORR Chair | Xem evidence và readiness decision tổng thể |

Một automation có thể tạo report nhưng không tự chịu trách nhiệm về tính phù hợp của report với claim. Phải có owner nhận kết quả và xử lý ngoại lệ.

### 16.2. Owner handover

Khi owner rời nhóm hoặc đổi vai trò:

- Chuyển ownership của evidence inventory.
- Chuyển reminder và task đang mở.
- Xác nhận quyền truy cập nguồn.
- Xem lại evidence quá hạn và risk acceptance.
- Cập nhật contact/escalation.
- Ghi người bàn giao và người nhận.

Evidence không có owner cần được coi là governance gap. Không để một thư mục tài liệu chung trở thành nơi không ai chịu trách nhiệm.

## 17. Runbook xử lý evidence đến hạn

### Bước 1 — Nhận thông báo

Nhận reminder, expiry event, change event hoặc finding. Xác định evidence ID và deadline.

### Bước 2 — Xác minh scope

Kiểm tra claim, service, environment, region, vendor và control mà evidence hỗ trợ.

### Bước 3 — Kiểm tra validity conditions

So sánh điều kiện hiện tại với fingerprint, version, policy và assumptions lúc tạo evidence.

### Bước 4 — Chọn trạng thái

Giữ Current nếu có căn cứ; chuyển Needs review, Stale, Invalidated hoặc Expired theo tiêu chí.

### Bước 5 — Đánh giá impact

Xác định readiness gate, risk, user impact và action nếu không thể refresh ngay.

### Bước 6 — Làm mới

Review nguồn, chạy test, diễn tập hoặc yêu cầu issuer phát hành bằng chứng mới theo scope.

### Bước 7 — Review và phê duyệt

Owner và reviewer xác nhận kết quả; ngoại lệ cần đúng authority.

### Bước 8 — Cập nhật inventory

Liên kết evidence mới với bản cũ, cập nhật status, next review và trigger.

### Bước 9 — Đóng task

Chỉ đóng khi có evidence và reviewer xác nhận, không chỉ vì owner đã phản hồi reminder.

## 18. Đưa freshness vào Operational Readiness Review

ORR cần kiểm tra không chỉ có đủ hồ sơ mà còn có thể chứng minh hồ sơ phản ánh trạng thái hiện tại. Evidence quan trọng phải có owner, validity condition và phương pháp làm mới.

### 18.1. Câu hỏi ORR

- Claim readiness nào đang dựa trên evidence này?
- Evidence được tạo khi nào, bởi ai và trong môi trường nào?
- Có expiry date từ issuer hoặc policy không?
- Next review date được xác định dựa trên rủi ro nào?
- Điều kiện nào làm evidence mất hiệu lực sớm?
- Có trigger từ change, incident, drift hoặc vendor notice không?
- Owner có quyền truy cập nguồn để refresh không?
- Evidence đã được thử hoặc xác minh trong phạm vi hiện tại chưa?
- Nếu evidence quá hạn, readiness decision và risk được xử lý thế nào?
- Có lịch sử version và liên kết evidence cũ/mới không?

### 18.2. Evidence cần xem

| Hạng mục | Bằng chứng | Câu hỏi readiness |
|---|---|---|
| Evidence inventory | Danh mục ID, type, claim, owner, scope | Biết những bằng chứng nào hỗ trợ readiness không? |
| Validity metadata | Issued, expiry, review due và validity conditions | Biết evidence còn hiệu lực trong điều kiện nào không? |
| Review policy | Cadence theo criticality và risk | Tần suất review có phù hợp mức rủi ro không? |
| Event triggers | Change/drift/incident/vendor trigger mapping | Evidence có được xem lại khi điều kiện thay đổi không? |
| Provenance/integrity | Issuer, actor, timestamp, version, hash/audit | Có xác minh nguồn và tính toàn vẹn không? |
| Ownership | Owner, backup owner, reviewer và escalation | Ai chịu trách nhiệm làm mới và phê duyệt? |
| Refresh workflow | Task, test result, review và status history | Có quy trình thực hiện và lưu kết quả không? |
| Expired/stale handling | Overdue report, risk decision, exception | Evidence không còn current có được xử lý minh bạch không? |
| Supersession | Link bản cũ và bản mới | Có giữ lịch sử để truy vết không? |
| Readiness linkage | Claim, control, ORR decision và residual risk | Kết luận readiness có dùng evidence current không? |

### 18.3. Checklist readiness

- [ ] Mỗi readiness claim quan trọng có evidence ID và owner.
- [ ] Evidence có nguồn, timestamp, scope và method.
- [ ] Expiry date được phân biệt với review due date.
- [ ] Validity conditions và event triggers được ghi rõ.
- [ ] Review cadence dựa trên criticality, change rate và impact nếu stale.
- [ ] Có scheduled review và event-driven review.
- [ ] Evidence status phân biệt Current, Stale, Invalidated, Expired và Superseded.
- [ ] Có provenance và integrity phù hợp với mức độ quan trọng.
- [ ] Secret và dữ liệu nhạy cảm được bảo vệ.
- [ ] Owner nhận reminder và có quyền truy cập nguồn.
- [ ] Refresh có acceptance criteria và reviewer.
- [ ] Evidence cũ được giữ và liên kết với phiên bản mới.
- [ ] Evidence quá hạn có risk decision, guardrail hoặc blocker phù hợp.
- [ ] Ngoại lệ có authority, rationale, scope và expiry.
- [ ] ORR chỉ dựa trên evidence current hoặc residual risk được chấp nhận đúng thẩm quyền.

Nếu một readiness gate quan trọng chỉ có bằng chứng hết hạn, stale hoặc không rõ phạm vi, ORR cần yêu cầu làm mới, bổ sung evidence thay thế hoặc chuyển thành blocker/risk theo policy. Không được coi việc có file trong kho tài liệu là bằng chứng rằng control vẫn hoạt động.

## 19. Những sai lầm thường gặp

- **Dùng một expiry date cho mọi loại evidence:** certificate, restore test và architecture map có vòng đời khác nhau. Xác định cadence theo loại và rủi ro.
- **Chỉ nhìn ngày phát hành:** evidence mới vẫn có thể sai scope. Kiểm tra product, region, artifact và claim.
- **Chỉ nhìn expiry date:** trigger có thể làm evidence stale sớm hơn. Theo dõi change và incident.
- **Đổi ngày cập nhật mà không xác minh:** tạo cảm giác evidence current giả tạo. Ghi nội dung đã review và bằng chứng kiểm tra.
- **Coi reminder đã gửi là review hoàn tất:** reminder chỉ là tín hiệu. Owner phải xác nhận hoặc tạo refresh evidence.
- **Tự động gia hạn:** ngày hết hạn thay đổi nhưng control chưa được kiểm tra. Chỉ authority mới được chấp nhận ngoại lệ.
- **Không có owner:** không ai chịu trách nhiệm khi đến hạn. Gán owner và backup owner.
- **Không liên kết với claim:** không biết evidence hỗ trợ quyết định nào. Gắn claim/control/readiness gate.
- **Không giữ bản cũ:** mất lịch sử và không thể giải thích quyết định trước. Version hóa và đánh dấu superseded.
- **Dùng chứng nhận vendor thay cho integration test:** chứng nhận không kiểm tra cấu hình tenant. Bổ sung evidence riêng cho integration.
- **Coi backup job thành công là restore proof:** chưa chứng minh khả năng khôi phục. Thực hiện restore test đại diện.
- **Không có event-driven refresh:** thay đổi lớn nhưng evidence vẫn current theo lịch. Tích hợp trigger từ change, drift và incident.
- **Review quá thường xuyên không theo rủi ro:** tạo alert fatigue và hình thức. Ưu tiên evidence critical và biến động cao.
- **Không xử lý evidence overdue:** readiness decision tiếp tục dựa trên dữ liệu cũ. Ghi risk, guardrail và authority.
- **Đóng task khi tài liệu đã sửa:** chưa chứng minh control hoạt động. Cần test hoặc review evidence.

Xác định hạn sử dụng và điều kiện làm mới giúp bằng chứng luôn gắn với đúng hệ thống, đúng phạm vi và đúng thời điểm. Khi mỗi evidence có owner, claim, nguồn, validity conditions, review cadence và trigger, tổ chức có thể phát hiện sớm bằng chứng stale, chọn phạm vi refresh phù hợp và giữ lịch sử quyết định. ORR nhờ đó đánh giá được khả năng vận hành dựa trên evidence hiện hành, thay vì dựa vào hồ sơ đã từng đúng trong một môi trường hoặc thời điểm khác.
