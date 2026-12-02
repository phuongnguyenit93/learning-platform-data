# Kiểm tra nghĩa vụ tuân thủ và lưu giữ bằng chứng theo yêu cầu tổ chức

Một bản phát hành phần mềm không chỉ cần chạy đúng. Tổ chức còn phải chứng minh ai yêu cầu thay đổi, ai phê duyệt, artifact nào được triển khai, kiểm soát nào đã chạy, dữ liệu nào bị tác động, ai thực hiện cutover và kết quả sau triển khai ra sao. Nếu bằng chứng chỉ nằm rải rác trong terminal, chat, log ngắn hạn hoặc tài khoản cá nhân, đội vận hành có thể không tái dựng được sự kiện khi kiểm toán, điều tra sự cố hay cần chứng minh một release tuân thủ quy trình nội bộ.

Bài học này thuộc chương **Bảo mật và kiểm soát** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ chuyển nghĩa vụ tuân thủ của tổ chức thành deployment control có thể kiểm chứng, xác định bộ bằng chứng cần thu thập theo từng release, bảo vệ tính toàn vẹn và quyền truy cập, thiết lập thời hạn lưu giữ, xử lý legal hold, và chuẩn bị hồ sơ có thể truy xuất cho Recreate, Rolling Update, Blue-Green hoặc Canary trên Kubernetes/cloud.

## 1. Tuân thủ trong deployment có nghĩa là gì?

Tuân thủ không chỉ là có một tài liệu chính sách hoặc một ô checklist được đánh dấu. Với hoạt động triển khai, tổ chức cần chứng minh các kiểm soát được thiết kế và vận hành đúng trong phạm vi áp dụng.

Ví dụ, một quy trình có thể yêu cầu:

- Mọi production change phải gắn với change request hoặc release record.
- Người tạo thay đổi không được tự phê duyệt thay đổi rủi ro cao.
- Artifact production phải truy xuất được về source revision và pipeline run.
- Security scan, test và policy gate phải hoàn tất trước promotion.
- Secret không được ghi vào log, ticket hoặc evidence package.
- Cutover và rollback phải có người chịu trách nhiệm, thời điểm và kết quả.
- Log/audit evidence phải được bảo vệ khỏi sửa/xóa trái phép.
- Bằng chứng phải được giữ theo lịch retention được phê duyệt.
- Exception phải có lý do, người chấp thuận, phạm vi và ngày hết hạn.

Các yêu cầu cụ thể phụ thuộc ngành, hợp đồng, khu vực pháp lý, loại dữ liệu và chính sách nội bộ. Bài học này cung cấp phương pháp kỹ thuật để triển khai và chứng minh kiểm soát; nó không thay thế việc diễn giải nghĩa vụ pháp lý hoặc xác nhận phạm vi áp dụng bởi bộ phận compliance, legal, privacy và security của tổ chức.

### Phân biệt policy, control và evidence

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Policy | Tổ chức yêu cầu điều gì? | Production deployment phải được phê duyệt |
| Control | Hệ thống/quy trình thực hiện yêu cầu đó bằng cách nào? | Pipeline chặn promotion nếu thiếu approval hợp lệ |
| Evidence | Có thể chứng minh control đã vận hành ra sao? | Approval record, pipeline run và promotion event |
| Exception | Khi nào được phép khác quy trình chuẩn? | Emergency change có thời hạn và approver được chỉ định |
| Retention | Bằng chứng được giữ bao lâu và theo cơ chế nào? | Evidence store có retention schedule và access audit |

Một policy chỉ có giá trị vận hành khi được chuyển thành control có owner, phạm vi, trigger, tiêu chí pass/fail và bằng chứng. Một control không có evidence đáng tin cậy sẽ khó chứng minh khi cần.

## 2. Xác định nghĩa vụ trước khi thiết kế release workflow

Không nên bắt đầu bằng việc thu thập mọi log có thể có. Trước tiên, xác định yêu cầu nào áp dụng cho hệ thống và loại thay đổi đang thực hiện.

### Nguồn yêu cầu thường gặp

- Chính sách bảo mật và quản lý thay đổi nội bộ.
- Quy trình SDLC, release management và incident management.
- Hợp đồng khách hàng hoặc yêu cầu của đối tác.
- Quy định về dữ liệu cá nhân, dữ liệu tài chính hoặc dữ liệu nhạy cảm.
- Yêu cầu kiểm toán nội bộ/độc lập.
- Tiêu chuẩn an toàn thông tin mà tổ chức đã chọn áp dụng.
- Quy tắc lưu trữ hồ sơ, log và bằng chứng.
- Yêu cầu về phân tách nhiệm vụ và quyền truy cập.

Mỗi yêu cầu cần được ghi nhận bằng nguồn chính thức, phiên bản policy, owner và ngày hiệu lực. Không tự suy ra thời hạn retention hoặc tiêu chí pháp lý từ một ví dụ kỹ thuật.

### Tạo control inventory

Một control inventory tối thiểu có thể gồm:

| Trường | Nội dung |
| --- | --- |
| Control ID | Mã định danh ổn định |
| Requirement source | Policy, hợp đồng hoặc tiêu chuẩn nguồn |
| Control objective | Kết quả kiểm soát cần đạt |
| Scope | Service, environment, data class và deployment type |
| Owner | Nhóm chịu trách nhiệm vận hành |
| Approver | Vai trò được phép phê duyệt |
| Frequency/trigger | Mỗi release, định kỳ hoặc khi có sự kiện |
| Pass criteria | Điều kiện kiểm soát đạt |
| Evidence | Bằng chứng cần tạo và lưu |
| Retention class | Nhóm retention đã được phê duyệt |
| Exception path | Cơ chế ngoại lệ và thời hạn |

### Ví dụ control mapping cho deployment

| Control objective | Control thực thi | Evidence |
| --- | --- | --- |
| Chỉ deploy artifact được duyệt | Pipeline chỉ lấy artifact đã ký/định danh | Artifact digest, signature verification result |
| Thay đổi có phê duyệt | Promotion gate kiểm tra approval | Change ID, approver identity, timestamp |
| Code được kiểm tra trước production | CI chạy test, scan và policy gate | Pipeline run, report ID, gate result |
| Quyền production được giới hạn | RBAC/IAM và deployment identity | Access policy snapshot, audit event |
| Có khả năng phục hồi | Release phải có rollback/roll-forward plan | Runbook version, rollback target, exercise result |
| Phát hiện thay đổi trái phép | Audit log và drift detection | Audit events, configuration drift report |
| Bằng chứng không bị sửa | Evidence store immutable/versioned | Object version, retention lock, digest |

## 3. Phân loại release theo mức rủi ro và dữ liệu

Không phải mọi release cần cùng một bộ approval và evidence. Một thay đổi log level ở service nội bộ có thể có mức rủi ro khác với thay đổi payment flow, authorization, encryption, data retention hoặc schema chứa dữ liệu cá nhân.

Phân loại dựa trên:

- Mức độ quan trọng của service và business process.
- Loại dữ liệu mà service đọc, ghi hoặc truyền.
- Quyền truy cập và trust boundary bị thay đổi.
- Tác động tới authentication, authorization và encryption.
- Mức độ ảnh hưởng của downtime hoặc lỗi dữ liệu.
- Khả năng rollback và mức tương thích phiên bản.
- Phạm vi người dùng, tenant, region và dependency.
- Yêu cầu hợp đồng, pháp lý hoặc kiểm toán áp dụng.

### Ví dụ risk tier

| Tier minh họa | Đặc điểm | Kiểm soát có thể yêu cầu |
| --- | --- | --- |
| Low | Thay đổi ít tác động, không đổi dữ liệu/quyền truy cập | CI gate, release record, automated health check |
| Medium | Thay đổi behavior/API hoặc dependency | Peer review, test evidence, deployment approval, rollback plan |
| High | Thay đổi payment, identity, encryption, sensitive data hoặc schema quan trọng | Independent approval, security review, migration plan, staged rollout, enhanced monitoring |
| Emergency | Cần xử lý nhanh để khắc phục incident hoặc lỗ hổng nghiêm trọng | Emergency authorization, scope giới hạn, audit trail đầy đủ và retrospective |

Đây chỉ là mô hình minh họa. Tổ chức phải định nghĩa tier và approval matrix chính thức. Không dùng nhãn High/Emergency để bỏ qua các kiểm soát bắt buộc; emergency path cần cơ chế kiểm soát tương đương hoặc bù trừ đã được phê duyệt.

## 4. Bộ bằng chứng tối thiểu cho một release

Một release evidence package nên cho phép người khác tái dựng release mà không phải dựa vào trí nhớ của người triển khai.

### Nhóm bằng chứng đề xuất

1. **Change context:** change ID, mục đích, scope, risk tier và owner.
2. **Source provenance:** repository, commit/tag, pull request và review record.
3. **Build provenance:** pipeline run, builder identity, artifact digest và build result.
4. **Security/testing:** test report, vulnerability scan, policy gate và exception.
5. **Approval:** approver identity, thời điểm, quyết định và phạm vi phê duyệt.
6. **Deployment plan:** strategy, target environment, release window, traffic plan và rollback plan.
7. **Execution:** deployment event, actor/service identity, artifact/version, config revision và target inventory.
8. **Health/observation:** readiness, health check, error/latency/capacity và business validation.
9. **Recovery:** pause/rollback/roll-forward event, trạng thái trước/sau và reconciliation nếu có.
10. **Closure:** kết quả, exception, incident link, owner và thời điểm kết thúc.

Không phải mọi service đều cần cùng số lượng report. Hãy liên kết bằng ID ổn định và chỉ lưu phần bằng chứng cần thiết cho control objective.

### Release record mẫu

~~~yaml
release:
  release_id: checkout-2026-11-30.2
  service: checkout-api
  environment: production
  change_id: CHG-4821
  risk_tier: high
  source:
    repository: platform/checkout-api
    commit: 4b6d2e8
    pull_request: PR-913
  artifact:
    image: registry.example.com/checkout-api
    digest: sha256:example-digest
    signature_verified: true
  deployment:
    strategy: canary
    target_region: ap-southeast-1
    config_revision: R42
    started_at: 2026-11-30T08:00:00Z
  approvals:
    - role: service-owner
      decision: approved
      approval_ref: APR-119
  evidence:
    pipeline_run: RUN-7821
    test_report: TEST-332
    security_report: SEC-220
    deployment_event: DEP-981
  outcome: completed
~~~

Đây là ví dụ minh họa. Không đặt secret, token, dữ liệu khách hàng hoặc thông tin nhạy cảm vào release record. Dùng reference tới hệ thống nguồn có access control. Timestamp phải có timezone và được lấy từ hệ thống thời gian đáng tin cậy.

## 5. Provenance: chứng minh artifact đến từ đâu

Khi điều tra một release, cần trả lời chính xác artifact nào đã được chạy và artifact đó được tạo ra từ source/build nào.

Provenance nên liên kết:

~~~text
Source commit
    |
    v
Pull request + review
    |
    v
CI pipeline run
    |
    +--> Unit/integration/security tests
    |
    v
Build artifact + digest
    |
    v
Signature / attestation
    |
    v
Promotion approval
    |
    v
Production deployment event
    |
    v
Runtime inventory
~~~

### Thông tin cần lưu

- Repository và immutable commit ID.
- Pull request/review IDs.
- Pipeline definition version và run ID.
- Builder/service identity.
- Build timestamp.
- Artifact name, version và cryptographic digest.
- Base image/dependency references nếu cần.
- SBOM reference và scan report.
- Signature/attestation verification result.
- Environment và deployment target.
- Runtime observation xác nhận digest/version đang chạy.

Không chỉ lưu image tag như latest hoặc stable. Tag có thể bị di chuyển; digest giúp định danh nội dung artifact cụ thể. Khi cần chứng minh artifact đang chạy, đối chiếu digest trong registry/provenance với digest runtime của Pod/VM/function.

### SBOM và vulnerability evidence

Software Bill of Materials (SBOM) mô tả các thành phần phần mềm trong artifact theo định dạng mà tổ chức lựa chọn. Bằng chứng scan nên gắn với artifact digest, scanner/version, thời điểm scan, policy threshold và trạng thái exception.

Một report scan chỉ chứng minh kết quả tại thời điểm và với cơ sở dữ liệu vulnerability lúc đó. Không nên diễn giải report cũ là bảo đảm artifact không có lỗ hổng hiện tại. Với service quan trọng, có thể cần tái đánh giá vulnerability theo lịch và khi có advisory mới.

## 6. Phân tách nhiệm vụ và approval evidence

Phân tách nhiệm vụ (separation of duties) giảm nguy cơ một cá nhân tự tạo, tự duyệt và tự triển khai thay đổi nhạy cảm mà không có kiểm tra độc lập.

Một luồng tham khảo:

| Vai trò | Trách nhiệm |
| --- | --- |
| Author | Tạo thay đổi và mô tả tác động |
| Reviewer | Review code/config và test |
| Security/compliance reviewer | Đánh giá thay đổi có tác động tới security/control |
| Change approver | Phê duyệt production change theo risk tier |
| Release operator/pipeline identity | Thực hiện deployment |
| Service owner/on-call | Theo dõi health và quyết định xử lý |
| Auditor | Đọc evidence, không sửa record nguồn |

Một người có thể đảm nhiệm nhiều vai trò ở release rủi ro thấp nếu policy cho phép. Với thay đổi rủi ro cao, policy có thể yêu cầu approver độc lập với author/operator.

### Approval record cần có

- Người hoặc identity phê duyệt.
- Vai trò và quyền hạn tại thời điểm phê duyệt.
- Change/release ID.
- Nội dung/scope được phê duyệt.
- Môi trường và cửa sổ thời gian.
- Quyết định approve/reject/conditional approval.
- Điều kiện hoặc exception kèm theo.
- Timestamp và nguồn audit.

Không coi emoji, tin nhắn rời rạc hoặc một dòng “OK” không có context là approval evidence đầy đủ nếu quy trình tổ chức yêu cầu record có định danh và scope.

### Pipeline identity

Deployment production nên dùng identity dành riêng cho automation, có quyền tối thiểu và audit được. Không nhúng credential cá nhân vào script hoặc pipeline variable không được bảo vệ. Ghi lại identity thực hiện action và nguồn khởi tạo pipeline.

## 7. Policy gate và bằng chứng pass/fail

Policy-as-code giúp kiểm tra điều kiện nhất quán trước promotion. Ví dụ:

- Artifact phải có digest và signature hợp lệ.
- Change ID phải tồn tại và được approve.
- Required tests phải pass.
- Security finding vượt ngưỡng phải được xử lý hoặc có exception hợp lệ.
- Deployment target phải nằm trong scope được phép.
- Rollback plan phải được đính kèm.
- Production identity phải là identity được cấp phép.

### Kết quả gate cần lưu

Một gate evidence record nên chứa:

| Trường | Mục đích |
| --- | --- |
| Gate ID/version | Xác định rule set đã chạy |
| Evaluation ID | ID của lần đánh giá |
| Subject | Artifact/release/change được đánh giá |
| Inputs | Reference tới input đã kiểm tra |
| Result | Pass, fail, skipped hoặc exception |
| Reason | Lý do và rule cụ thể |
| Evaluator | Pipeline/service identity |
| Timestamp | Thời điểm đánh giá |
| Exception reference | Approval/expiry nếu được miễn |

Không chỉ lưu một giá trị Boolean pass. Khi policy thay đổi, cần biết phiên bản rule nào đã đánh giá release tại thời điểm đó.

### Fail closed và fail open

Với control bắt buộc, nếu hệ thống không thể xác minh approval/signature/policy result thì thường cần chặn promotion hoặc chuyển sang quy trình exception được phê duyệt. Không tự coi “không kiểm tra được” là pass.

Một số kiểm tra có thể cho phép fail open trong emergency path nếu policy đã định nghĩa biện pháp bù trừ, owner và thời hạn. Quyết định đó phải được ghi lại, không thực hiện ngầm.

## 8. Lưu giữ bằng chứng: xác định retention schedule

Không có một thời hạn lưu giữ duy nhất áp dụng cho mọi loại evidence. Thời hạn phụ thuộc nghĩa vụ pháp lý/hợp đồng, loại dữ liệu, mục đích sử dụng, chính sách tổ chức và yêu cầu điều tra.

Các nhóm cần xem xét:

- Release/change records.
- Approval và exception records.
- CI/CD pipeline logs.
- Artifact provenance, signature và SBOM.
- Security scan và vulnerability exception.
- Deployment events và runtime inventory.
- Access/IAM audit logs.
- Application/operational logs.
- Incident, rollback và post-incident review.
- Data migration/reconciliation evidence.

### Retention matrix mẫu

| Evidence class | Owner đề xuất | Retention decision cần dựa vào |
| --- | --- | --- |
| Change/approval record | Change management | Policy change record, audit scope, contract |
| Pipeline/build provenance | Platform engineering | Release lifecycle, traceability và audit |
| Security scan/exception | Security | Vulnerability policy, remediation và audit |
| Deployment/rollback event | SRE/platform | Incident investigation và release traceability |
| Access audit | Security/IAM | Access policy và nghĩa vụ áp dụng |
| Application logs | Service owner/privacy | Operational need, data class và privacy policy |
| Incident evidence | Incident/security owner | Investigation, litigation hold và incident policy |
| Data migration evidence | Data/service owner | Data governance, reconciliation và audit need |

Điền thời hạn thực tế từ policy được phê duyệt. Không tự đặt số ngày trong code hoặc pipeline rồi coi đó là nghĩa vụ pháp lý. Nếu các nguồn yêu cầu khác nhau, owner compliance/legal cần quyết định lịch áp dụng và cách xử lý xung đột.

### Retention phải có owner

Mỗi evidence class cần:

- Owner chịu trách nhiệm.
- Nguồn tạo và kho lưu trữ.
- Retention duration/class.
- Trigger bắt đầu tính thời hạn.
- Cơ chế archive/expire/delete.
- Legal hold override.
- Access control và audit.
- Quy trình kiểm tra định kỳ.

Nếu không có owner, bằng chứng có thể bị xóa theo mặc định của công cụ hoặc giữ vô hạn gây rủi ro privacy và chi phí.

## 9. Immutable storage, versioning và tính toàn vẹn

Evidence cần được bảo vệ khỏi sửa/xóa trái phép. Một số cơ chế:

- Object versioning.
- Retention lock hoặc write-once/read-many (WORM) khi phù hợp.
- Object lock/legal hold theo khả năng của storage.
- Hash/digest để phát hiện thay đổi.
- Digital signature hoặc attestation.
- Audit log riêng cho thao tác đọc, ghi, xóa và thay đổi policy.
- Quyền ghi tách biệt với quyền đọc/kiểm toán.
- Replication/backup và kiểm tra phục hồi.

### Hash và manifest

Có thể tạo manifest liệt kê file evidence và digest:

~~~json
{
  "release_id": "checkout-2026-11-30.2",
  "created_at": "2026-11-30T08:30:00Z",
  "files": [
    {
      "name": "pipeline-summary.json",
      "sha256": "example-digest-1"
    },
    {
      "name": "deployment-events.json",
      "sha256": "example-digest-2"
    },
    {
      "name": "health-window.json",
      "sha256": "example-digest-3"
    }
  ]
}
~~~

Digest giúp phát hiện nội dung thay đổi so với manifest, nhưng không tự chứng minh manifest ban đầu là thật. Cần bảo vệ manifest bằng signature, trusted timestamp hoặc storage control phù hợp.

### Chain of custody

Khi evidence được dùng trong audit hoặc incident investigation, cần biết:

1. Hệ thống nào tạo evidence.
2. Identity nào thu thập.
3. Thời điểm thu thập và timezone.
4. Bằng chứng được chuyển vào kho nào.
5. Ai có quyền đọc/sửa/xóa.
6. Có thao tác export/transform nào không.
7. Digest/signature có được xác minh không.
8. Legal hold hoặc retention lock có áp dụng không.

Nếu evidence được export để phân tích, giữ bản gốc và ghi lại bản dẫn xuất, công cụ và thao tác transform. Không chỉnh sửa bản gốc để làm đẹp báo cáo.

## 10. Đồng bộ thời gian và timeline sự kiện

Audit trail cần timestamp có thể so sánh giữa source control, pipeline, cloud control plane, Kubernetes, load balancer và application.

Kiểm soát:

- Dùng NTP/time synchronization cho hệ thống liên quan.
- Lưu timestamp ở UTC hoặc có timezone rõ.
- Không bỏ offset/timezone khi export.
- Phân biệt event time với ingestion time.
- Ghi clock skew hoặc nguồn thời gian nếu có nghi vấn.
- Dùng ID tương quan thay vì chỉ dựa vào timestamp để nối sự kiện.

### Release timeline mẫu

| Thời điểm UTC | Event | Source | Evidence reference |
| --- | --- | --- | --- |
| 07:40 | Pull request approved | Source control | PR-913 |
| 07:52 | Build và scan hoàn tất | CI pipeline | RUN-7821 |
| 08:00 | Production approval | Change system | APR-119 |
| 08:05 | Candidate deployed | Deployment controller | DEP-981 |
| 08:10 | Health gate passed | Monitoring | GATE-221 |
| 08:15 | Traffic ramp 10% | Gateway | ROUTE-554 |
| 08:25 | Traffic ramp 50% | Gateway | ROUTE-557 |
| 08:35 | Promotion complete | Release controller | REL-301 |
| 09:05 | Soak window closed | Monitoring | SLO-991 |

Timeline này là ví dụ. Hệ thống thực tế cần lấy event từ nguồn authoritative và không tạo timestamp giả chỉ để lấp khoảng trống.

## 11. Quyền truy cập, mã hóa và bảo vệ dữ liệu trong evidence

Evidence có thể chứa thông tin nhạy cảm như hostname nội bộ, account ID, IP, tên người dùng, request metadata, cấu hình bảo mật hoặc một phần payload. Không mặc định mọi log đều được phép chia sẻ với auditor hoặc lưu ở cùng một kho.

### Phân loại dữ liệu

Trước khi lưu:

- Xác định data classification.
- Loại bỏ secret, token, private key và credential.
- Redact dữ liệu cá nhân hoặc payload không cần thiết.
- Dùng ID/reference thay vì sao chép dữ liệu gốc.
- Hạn chế query string/header có thể chứa token.
- Tách evidence vận hành khỏi dữ liệu nghiệp vụ nếu không cần.

### Access control

- Dùng role riêng cho evidence writer, reader, auditor và retention administrator.
- Áp dụng least privilege.
- Yêu cầu MFA/strong auth theo policy.
- Audit việc đọc/export và thay đổi retention.
- Tách quyền xóa khỏi quyền ghi thông thường.
- Hạn chế quyền cross-environment.
- Review access định kỳ và thu hồi khi nhân sự/role thay đổi.

### Encryption

Mã hóa khi truyền và khi lưu theo chuẩn tổ chức. Quản lý key có owner, rotation và audit. Nếu evidence store dùng customer-managed key, kiểm tra quyền decrypt và khả năng truy cập khi key rotation hoặc account recovery.

Không lưu secret value vào evidence package chỉ vì muốn tái tạo environment. Lưu secret version/reference và cách xác minh an toàn; secret recovery phải theo quy trình riêng.

## 12. Privacy, data minimization và evidence redaction

Mục tiêu là giữ đủ bằng chứng để chứng minh control, đồng thời không thu thập dữ liệu cá nhân hoặc payload nhiều hơn cần thiết.

Ví dụ:

- Lưu event ID đã pseudonymize thay vì toàn bộ request body.
- Lưu status code, route, latency và release ID thay vì header đầy đủ.
- Lưu secret version ID thay vì secret value.
- Lưu actor ID theo directory reference thay vì copy thông tin cá nhân vào nhiều kho.
- Lưu kết quả kiểm tra quyền thay vì dump toàn bộ policy chứa thông tin không liên quan.

### Redaction phải có thể kiểm chứng

Nếu report được redacted trước khi chia sẻ:

- Giữ bản gốc ở kho có quyền hạn phù hợp nếu policy cho phép và cần thiết.
- Ghi ai thực hiện redaction, thời điểm và công cụ.
- Ghi rule/version redaction.
- Không làm mất các trường cần để xác minh control.
- Kiểm tra bản redacted không còn secret hoặc dữ liệu cá nhân ngoài scope.

Không dùng redaction để che lỗi hoặc thay đổi ý nghĩa bằng chứng.

## 13. Legal hold và exception đối với retention

Legal hold là yêu cầu giữ lại một số hồ sơ/bằng chứng liên quan tới tranh chấp, điều tra hoặc nghĩa vụ pháp lý. Khi legal hold áp dụng, lịch xóa thông thường có thể phải tạm dừng theo chỉ đạo có thẩm quyền.

Quy trình nên xác định:

1. Ai có quyền ban hành/giải phóng legal hold.
2. Scope gồm service, release, user, date range và evidence class nào.
3. Kho nào cần khóa xóa hoặc thay đổi retention.
4. Cách xác nhận hold đã áp dụng trên mọi bản sao/replica liên quan.
5. Cách audit việc truy cập và export trong thời gian hold.
6. Cách kết thúc hold và quay lại retention schedule.

Không tự quyết định có legal hold chỉ dựa trên phỏng đoán. Chuyển yêu cầu tới legal/compliance owner theo quy trình tổ chức. Không xóa evidence khi có hold đang hiệu lực.

### Exception cho retention hoặc control

Exception cần:

- Control/policy bị ảnh hưởng.
- Lý do và phạm vi cụ thể.
- Risk assessment.
- Compensating control nếu có.
- Người phê duyệt đủ thẩm quyền.
- Ngày bắt đầu và ngày hết hạn.
- Owner khắc phục.
- Bằng chứng theo dõi và đóng exception.

Exception không nên trở thành trạng thái vĩnh viễn. Hệ thống cần cảnh báo exception sắp hết hạn và chặn promotion nếu exception hết hạn mà control vẫn chưa được khôi phục, theo policy.

## 14. Bằng chứng riêng cho Recreate

Recreate dừng nhóm instance cũ trước khi tạo nhóm mới. Bằng chứng cần cho thấy maintenance/downtime được dự kiến và việc phục hồi đã hoàn tất.

Thu thập:

- Change approval và maintenance window.
- Source/artifact/config revision trước và sau.
- Số instance cũ và thời điểm bắt đầu terminate.
- Drain result, active request/job còn lại và exception.
- Thời điểm instance mới được tạo và Ready.
- Health check và smoke/business test.
- Thời gian không có endpoint phục vụ nếu có.
- Traffic phục hồi và SLO sau khi khởi động.
- Rollback/restore action nếu release thất bại.

Không chỉ ghi “deployment successful”. Nếu có downtime, lưu thời gian bắt đầu/kết thúc, phạm vi ảnh hưởng và đối chiếu với mục tiêu đã phê duyệt.

## 15. Bằng chứng riêng cho Rolling Update

Rolling Update thay instance theo batch và có thể chạy nhiều phiên bản đồng thời. Evidence cần thể hiện quá trình thay thế và availability theo thời gian.

Thu thập:

- Deployment strategy và maxSurge/maxUnavailable hoặc thông số tương đương.
- Revision/ReplicaSet/instance inventory trước, trong và sau rollout.
- Image digest và config revision của từng batch.
- Readiness/health result trước khi instance cũ bị loại.
- Pod/instance unavailable, Pending, restart và termination events.
- Error rate, latency, capacity và dependency load trong mỗi bước.
- Compatibility evidence giữa phiên bản cũ/mới.
- Pause/resume/rollback event và lý do.

Với Kubernetes, có thể liên kết Deployment revision, ReplicaSet, Pod UID, event và rollout status. Không chỉ lưu output của một lệnh tại thời điểm cuối vì nó có thể bỏ qua trạng thái trung gian.

## 16. Bằng chứng riêng cho Blue-Green

Blue-Green duy trì hai môi trường. Evidence cần chứng minh Green đã được kiểm tra trước cutover, điểm routing đổi đúng và Blue còn khả năng rollback trong window đã cam kết.

Thu thập:

- Blue/Green inventory, image digest và config revision.
- Health/smoke/capacity evidence của Green trước cutover.
- Shared dependency compatibility và migration status.
- Listener/backend pool/route configuration trước và sau.
- Cutover timestamp và traffic convergence.
- Connection draining và in-flight request result.
- Metric theo Blue/Green sau cutover.
- Rollback target health và rollback window.
- Quyết định giữ, scale-down hoặc cleanup Blue.

Nếu traffic được chuyển qua DNS, lưu record change, TTL, resolver checks và thời gian hội tụ quan sát được. Không coi DNS change accepted là bằng chứng mọi client đã chuyển.

## 17. Bằng chứng riêng cho Canary

Canary tăng dần traffic tới candidate. Evidence cần cho thấy từng bước có gate, sample đủ và quyết định promote/hold/rollback có cơ sở.

Thu thập:

- Candidate release ID và target cohort/region.
- Traffic weight cấu hình và traffic share quan sát thực tế.
- Thời điểm bắt đầu/kết thúc từng step.
- Sample size và soak window.
- Error/latency/business metric theo candidate và stable.
- Capacity/autoscaling event theo pool.
- Shared dependency saturation.
- Gate result, threshold version và exception.
- Người/automation identity quyết định promote hoặc rollback.

Một tỷ lệ traffic 5% không đủ làm bằng chứng nếu sample quá nhỏ hoặc không đại diện. Lưu số request/operation, route mix và khoảng thời gian để người đọc đánh giá mức tin cậy.

## 18. Bằng chứng cho Kubernetes, VM và serverless

Các nền tảng có nguồn evidence khác nhau. Cần thống nhất schema/metadata chung để nối được release với runtime.

### Kubernetes

Evidence có thể gồm:

- Cluster/namespace/workload identity.
- Deployment/StatefulSet/Job revision và manifest digest.
- ReplicaSet/Pod UID, image digest và config revision.
- RBAC/service account và audit event.
- Rollout event, readiness và termination.
- Admission/policy decision.
- Node/pod capacity và health.

Không export toàn bộ Secret YAML hoặc environment chứa credential vào evidence package. Chỉ lưu reference/version và kết quả kiểm tra quyền truy cập.

### VM/server

Evidence có thể gồm:

- Image ID/golden image version.
- Instance ID, group/zone/region và machine inventory.
- Package/build version và config revision.
- IAM role/security group/firewall policy.
- Load balancer target health và listener change.
- Service startup/drain/shutdown log.
- Provisioning/patch/automation run.

### Serverless

Evidence có thể gồm:

- Function name, published version và alias configuration.
- Artifact digest, runtime và config reference.
- Event source mapping/trigger state.
- Concurrency, invocation version và retry/DLQ metrics.
- Permission/resource policy.
- Deployment/traffic routing event.
- Cold start, duration, throttling và error metric.

Không phải provider nào cũng cung cấp log hoặc event giống nhau. Ghi rõ source system, API/query, export time và các giới hạn dữ liệu.

## 19. Evidence package và cấu trúc lưu trữ

Một release evidence package có thể được tổ chức theo release ID:

~~~text
evidence/
  checkout-2026-11-30.2/
    manifest.json
    change/
      change-record.json
      approvals.json
    source/
      source-provenance.json
      review-reference.json
    build/
      build-attestation.json
      artifact-digest.txt
      sbom-reference.json
    security/
      scan-summary.json
      policy-evaluation.json
      exceptions.json
    deployment/
      plan.json
      execution-events.json
      runtime-inventory.json
      routing-timeline.json
    validation/
      health-summary.json
      test-summary.json
      slo-window.json
    recovery/
      rollback-plan.json
      recovery-events.json
    closure/
      release-outcome.json
      reconciliation.json
~~~

Đây là cấu trúc gợi ý. Tổ chức có thể dùng GRC platform, ticket system, artifact repository, log platform hoặc evidence vault. Không cần sao chép tất cả dữ liệu vào một nơi nếu liên kết tham chiếu có kiểm soát và tồn tại đủ lâu.

### Manifest

Manifest nên ghi:

- Release ID.
- Evidence package schema version.
- Source systems và evidence reference IDs.
- Digest của từng file nếu export.
- Created timestamp và collector identity.
- Retention class/expiry reference.
- Legal hold status reference nếu có.
- Signature/attestation reference.

Không lưu một manifest có thể sửa tùy ý trong cùng quyền với các file mà nó kiểm chứng. Bảo vệ bằng signature, immutable storage hoặc control tương đương.

## 20. Thu thập bằng chứng tự động trong pipeline

Thu thập tự động giúp giảm phụ thuộc vào thao tác thủ công và tạo evidence nhất quán. Tuy nhiên, pipeline chỉ đáng tin khi identity, log, timestamp và storage được bảo vệ.

Một workflow tham khảo:

1. Khi tạo release, cấp release ID duy nhất.
2. Thu thập change request và approval references.
3. Ghi source commit và review references.
4. Build artifact, tạo digest và provenance.
5. Chạy test/security/policy gate và lưu report reference.
6. Xác minh approval trước promotion.
7. Ghi deployment plan, strategy và target scope.
8. Thu thập execution events và runtime inventory.
9. Thu thập health/SLO và business validation.
10. Ghi kết quả, exception, rollback hoặc closure.
11. Tạo manifest/digest và ghi evidence vào kho có retention.
12. Kiểm tra package có thể đọc lại bằng role auditor.

### Pseudocode thu thập evidence

~~~text
release_id = create_release_record(change_id)

evidence.add(source_provenance(commit, pull_request))
evidence.add(build_attestation(artifact_digest))
evidence.add(test_and_security_results(artifact_digest))

assert approvals_valid(change_id, risk_tier)
assert policy_gate_passed(release_id)

deployment = execute_strategy(release_id, strategy)
evidence.add(deployment.events)
evidence.add(runtime_inventory())
evidence.add(health_and_slo_window())

if deployment.rollback:
    evidence.add(rollback_events())
    evidence.add(reconciliation_result())

manifest = create_manifest(evidence)
sign_and_store_immutably(manifest, evidence)
verify_readback_as_auditor(manifest)
~~~

Pseudocode chỉ mô tả luồng. Trong triển khai thực tế, từng thao tác phải có error handling, retry, access control và cơ chế chống ghi thiếu evidence. Nếu kho evidence unavailable, release workflow cần áp dụng fail behavior theo policy; không âm thầm bỏ qua việc lưu.

## 21. Kiểm tra tính đầy đủ và chất lượng evidence

Một evidence package có thể tồn tại nhưng vẫn không đủ để chứng minh control. Kiểm tra:

- **Authenticity:** nguồn tạo có đáng tin và identity có thể xác minh?
- **Integrity:** có phát hiện được sửa đổi sau khi tạo?
- **Completeness:** có đủ bằng chứng cho control objective?
- **Traceability:** liên kết release, change, artifact, environment và actor?
- **Timeliness:** timestamp và thời điểm thu thập có phù hợp?
- **Relevance:** evidence có đúng scope và đúng release?
- **Readability:** auditor có thể hiểu mà không cần truy cập quyền production?
- **Retention:** evidence được giữ theo lịch đã duyệt?
- **Confidentiality:** không lộ secret hoặc dữ liệu ngoài scope?

### Evidence completeness check

Ví dụ cho một production release:

| Kiểm tra | PASS khi |
| --- | --- |
| Change link | Change ID tồn tại và scope khớp release |
| Approval | Có approver hợp lệ trước thời điểm promotion |
| Artifact provenance | Digest runtime khớp artifact được build/approve |
| Test/security | Gate result và report reference có thể truy xuất |
| Execution | Có event start/end và target inventory |
| Health | Có cửa sổ quan sát và metric theo candidate/stable |
| Recovery | Có rollback plan và kết quả nếu rollback xảy ra |
| Retention | Package có retention class và storage policy |
| Integrity | Manifest/signature/digest xác minh được |
| Access | Reader/auditor role có thể đọc, không có quyền sửa/xóa ngoài policy |

Nếu một trường hợp không áp dụng, ghi N/A cùng lý do và owner. Không bỏ trống khiến auditor không biết đó là không áp dụng hay thiếu evidence.

## 22. Khi evidence thiếu, sai hoặc không truy cập được

Không sửa log nguồn hoặc tạo lại approval sau sự kiện để làm hồ sơ trông đầy đủ. Phân loại gap và ghi nhận minh bạch.

Các trường hợp:

- Pipeline không tạo report.
- Approval reference không tồn tại.
- Runtime digest khác artifact đã duyệt.
- Timestamp không đồng bộ.
- Audit log bị thiếu do retention/ingestion outage.
- Evidence store không truy cập được.
- Package chứa secret hoặc dữ liệu cá nhân.
- Manifest digest không khớp file.

### Quy trình xử lý gap

1. Ghi nhận evidence ID, release ID và gap.
2. Xác định nguồn authoritative và khả năng khôi phục từ nguồn gốc.
3. Giữ lại log/audit liên quan trước khi hết retention.
4. Không tạo dữ liệu thay thế giả mạo hoặc chỉnh sửa record gốc.
5. Đánh giá ảnh hưởng tới control và release risk.
6. Báo owner compliance/security/service theo policy.
7. Tạo exception/remediation record nếu được cho phép.
8. Bổ sung evidence nguồn có provenance rõ ràng nếu có thể.
9. Ghi root cause và preventive action.

Nếu thiếu approval bắt buộc trước promotion, một approval được tạo sau đó không biến sự kiện trước thành đã được phê duyệt đúng thời điểm. Cần ghi nhận deviation và xử lý theo quy trình.

## 23. Audit log và application log không giống nhau

Audit log ghi lại ai/thành phần nào thực hiện hành động có ý nghĩa kiểm soát: tạo, sửa, phê duyệt, deploy, thay quyền, truy cập evidence hoặc thay đổi retention. Application log hỗ trợ vận hành và debug request.

| Loại log | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Identity/IAM audit | Role grant, token use, policy change | Bảo vệ khỏi sửa/xóa, access review |
| Source control audit | Review, merge, branch protection change | Gắn user/service identity |
| CI/CD audit | Build, approval, promotion, deployment | Ghi pipeline identity và artifact digest |
| Cloud control plane | VM, load balancer, storage, network change | Centralized collection và retention |
| Kubernetes audit | API request, actor, verb, resource | Policy audit level và cluster access |
| Application log | Request, error, business event | Redaction, data minimization và retention |
| Security telemetry | Scan, detection, policy violation | Severity, owner và response evidence |

Không dựa duy nhất vào application log để chứng minh ai đã thay đổi quyền production. Dùng audit source của identity/control plane phù hợp.

## 24. Retention, archive và deletion lifecycle

Lưu giữ bằng chứng là một lifecycle, không chỉ là đặt TTL.

### Các giai đoạn

1. **Create:** evidence được tạo từ nguồn có identity.
2. **Collect:** collector lấy dữ liệu và ghi metadata.
3. **Validate:** kiểm tra completeness, digest và schema.
4. **Store:** ghi vào kho có access control và retention.
5. **Use:** phục vụ audit, incident hoặc investigation.
6. **Archive:** chuyển tầng lưu trữ theo policy.
7. **Hold:** tạm dừng xóa khi có legal hold.
8. **Expire:** hết retention và không có hold.
9. **Dispose:** xóa an toàn hoặc xử lý theo policy.

### Kiểm tra deletion

Khi tới hạn:

- Xác nhận không có legal hold hoặc investigation hold.
- Xác nhận retention schedule và trigger đúng.
- Xác định bản sao, replica, export và backup liên quan.
- Thực hiện deletion theo policy và storage capability.
- Ghi deletion event, actor/service identity và phạm vi.
- Xác minh kết quả theo cơ chế được phép.

Không hứa rằng một object đã bị xóa khỏi mọi backup tức thời nếu storage có backup/replication lifecycle riêng. Policy phải mô tả rõ các bản sao và thời gian hết hạn tương ứng.

## 25. Bằng chứng cho rollback, roll-forward và incident

Khi release bị rollback hoặc roll-forward, evidence cần thể hiện cả quyết định và trạng thái sau recovery.

Thu thập:

- Trigger/alert và metric dẫn tới quyết định.
- Người hoặc automation identity ra quyết định.
- Release/version đang chạy và recovery target.
- Tính tương thích database/schema/event/config.
- Thời điểm pause traffic/pipeline.
- Traffic routing trước và sau.
- Rollback/roll-forward execution events.
- Request/job đang in-flight và cách xử lý.
- Data reconciliation/compensation nếu có.
- SLO/business validation sau recovery.
- Incident ID, postmortem và remediation owner.

Rollback không phải lúc nào cũng là khôi phục state cũ. Nếu release đã tạo side effect hoặc migration không đảo được, evidence cần chỉ rõ dữ liệu nào được sửa, operation nào được bù trừ và ai xác nhận kết quả.

## 26. Kiểm tra tuân thủ trong từng chiến lược triển khai

| Strategy | Control cần nhấn mạnh | Evidence quan trọng |
| --- | --- | --- |
| Recreate | Maintenance approval, downtime plan, backup/recovery và xác nhận service trở lại | Change window, terminate/start events, health recovery, downtime record |
| Rolling Update | Availability budget, batch gate, compatibility và readiness | Replica/instance timeline, surge/unavailable, health theo batch, artifact inventory |
| Blue-Green | Green validation, traffic switch authorization, rollback readiness và shared-state compatibility | Blue/Green inventory, pre-cutover test, route change, traffic convergence, rollback window |
| Canary | Cohort/weight, sample sufficiency, threshold và promotion decision | Traffic share, candidate/stable metrics, gate evaluation, approver/automation decision |

### Recreate

Evidence cần chứng minh downtime được dự kiến và chấp thuận, nhóm cũ được dừng theo kế hoạch, nhóm mới đạt readiness và service phục hồi. Nếu có backup/restore, ghi backup ID, thời điểm, kiểm tra restore và owner.

### Rolling Update

Evidence cần thể hiện mỗi batch chỉ tiến khi gate đạt. Lưu trạng thái replica theo thời gian, readiness, unavailable count, capacity và compatibility. Nếu rollout pause, ghi lý do và quyết định resume/rollback.

### Blue-Green

Evidence cần cho thấy Green đã được kiểm tra trước khi chuyển production, listener/route đổi đúng, Blue vẫn sẵn sàng trong rollback window và shared state tương thích. Nếu cleanup Blue, lưu approval/decision và bằng chứng rollback window đã đóng.

### Canary

Evidence cần gắn mỗi bước traffic với metric, sample size, soak duration và gate version. Lưu cả cấu hình traffic weight lẫn traffic thực tế quan sát được. Promotion tự động vẫn cần log policy evaluation và identity của controller.

## 27. Kiểm toán quyền truy cập vào evidence

Kho bằng chứng có thể chứa thông tin nhạy cảm và có giá trị trong điều tra. Access control cần tách theo nhiệm vụ:

- Collector: chỉ được ghi vào prefix/bucket/release scope được phép.
- Release operator: đọc kết quả cần cho release, không được xóa audit evidence.
- Auditor: read-only và có thể truy xuất manifest/metadata.
- Compliance/legal: quyền truy cập theo scope và hold.
- Retention administrator: quản lý policy theo cơ chế phê duyệt độc lập.
- Security incident responder: quyền khẩn cấp có audit và thời hạn.

### Access review

Định kỳ:

1. Xuất danh sách principal/role có quyền.
2. Đối chiếu owner và business need.
3. Kiểm tra quyền wildcard/public/cross-account.
4. Thu hồi quyền thừa và credential cũ.
5. Xác minh audit log vẫn được thu thập.
6. Ghi review result, reviewer và remediation.

Không cho cùng một identity vừa sửa evidence, vừa thay retention lock, vừa xóa audit trail mà không có kiểm soát độc lập.

## 28. Runbook chuẩn bị evidence cho một production release

### Trước release

1. Xác định control inventory và risk tier áp dụng.
2. Gắn change ID, service owner và release ID.
3. Xác minh approval matrix và separation of duties.
4. Ghi source commit, review, artifact digest và provenance.
5. Thu thập test, security scan, SBOM và policy gate.
6. Xác nhận retention class và evidence destination.
7. Kiểm tra secret/data redaction và quyền collector.
8. Ghi deployment strategy, target scope, health gate và rollback plan.

### Trong release

1. Ghi actor/pipeline identity và timestamp.
2. Ghi artifact/config revision thực tế được deploy.
3. Thu thập instance/Pod/function inventory.
4. Ghi từng bước traffic/cutover và gate result.
5. Thu thập health/SLO, capacity và business validation.
6. Ghi pause, exception, rollback hoặc roll-forward nếu xảy ra.
7. Tránh đưa secret và payload nhạy cảm vào log/evidence.

### Sau release

1. Xác nhận runtime inventory khớp release record.
2. Kiểm tra package đủ evidence và manifest digest.
3. Xác minh auditor role đọc được package.
4. Lưu vào kho đúng retention class.
5. Ghi closure, exception và owner.
6. Mở remediation nếu có evidence gap.
7. Giữ package theo retention/legal hold policy.

## 29. Thực hành: tạo evidence package cho Canary Checkout API

**Bối cảnh:** Checkout API v5 được phát hành theo Canary ở production. Release bắt đầu với 5% traffic, sau đó tăng 20%, 50% và 100%. Service xử lý dữ liệu đơn hàng và thanh toán, nên release được xếp vào risk tier cao theo policy giả định của bài tập. Pipeline tạo artifact có digest; change system lưu approval; gateway và monitoring ghi traffic/health.

### Phần A — Xác định control

1. Lập danh sách control về change approval, source review, artifact provenance, security scan, deployment permission và rollback.
2. Xác định data class và phạm vi service/region.
3. Gán owner, approver, pass criteria và retention class cho từng control.
4. Xác định exception path nếu một gate không thể chạy.

### Phần B — Thu thập trước deploy

1. Ghi change ID và release ID.
2. Liên kết commit, pull request và reviewer.
3. Ghi pipeline run, image digest, signature và SBOM reference.
4. Thu thập test/security report và policy evaluation.
5. Xác minh approval độc lập theo risk tier.
6. Kiểm tra rollback plan và data compatibility.

### Phần C — Thu thập trong Canary

1. Ghi candidate inventory, image digest và config revision.
2. Lưu traffic weight cấu hình và traffic share thực tế.
3. Với mỗi bước 5%, 20%, 50%, 100%, ghi thời gian, sample size và soak window.
4. Lưu candidate/stable error, latency, capacity và business metric.
5. Ghi gate result, threshold version và promotion decision.
6. Nếu rollback, lưu trigger, actor, route change và reconciliation.

### Phần D — Đóng evidence package

1. Tạo manifest liên kết tất cả evidence references.
2. Tính digest cho file export và ký manifest theo cơ chế tổ chức.
3. Lưu vào evidence store với retention class đã duyệt.
4. Xác minh role auditor có thể đọc và kiểm tra integrity.
5. Kiểm tra package không chứa secret hoặc dữ liệu khách hàng không cần thiết.
6. Ghi exception/remediation nếu thiếu evidence.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Control mapping | Control ID, source policy, owner, pass criteria |
| Change | Change ID, risk tier, scope và release ID |
| Approval | Approver identity, role, decision và timestamp |
| Provenance | Commit, PR, pipeline, artifact digest, signature và SBOM |
| Security/testing | Scan/test report, gate version, result và exception |
| Deployment | Strategy, target inventory, version/config revision |
| Canary | Traffic weight/share, sample size, soak window và gate |
| Health | Error, latency, capacity và business validation |
| Recovery | Rollback/roll-forward event và reconciliation |
| Retention/integrity | Retention class, manifest digest, storage policy và readback |
| Privacy/access | Redaction result, reader role và access audit |
| Closure | Outcome, evidence gap, owner và remediation |

## 30. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt policy, control, evidence, exception và retention.
2. Xác định nghĩa vụ tuân thủ từ nguồn chính thức và control inventory.
3. Phân loại release theo risk tier, service và data scope.
4. Xây dựng release evidence package có traceability.
5. Liên kết source commit, review, build provenance, artifact digest và runtime.
6. Thu thập approval, policy gate và separation-of-duties evidence.
7. Thiết lập retention schedule có owner, trigger, archive và disposal.
8. Bảo vệ integrity bằng manifest, digest, signature và immutable storage.
9. Quản lý access, encryption, redaction và data minimization.
10. Xử lý legal hold và exception theo quy trình có thẩm quyền.
11. Phân biệt evidence cần thiết cho Recreate, Rolling Update, Blue-Green và Canary.
12. Kiểm tra completeness, authenticity, traceability và readback của evidence package.
13. Lập runbook xử lý evidence gap mà không làm sai lệch record nguồn.
14. Tạo hồ sơ Canary release có thể truy xuất cho audit và incident review.

Một release có thể được xem là hoàn tất về kỹ thuật nhưng vẫn chưa đủ hồ sơ để chứng minh các control đã vận hành. Khi nghĩa vụ được ánh xạ thành control có owner, evidence được liên kết với release/artifact/runtime, và kho lưu trữ có integrity, access và retention rõ ràng, tổ chức có thể tái dựng quyết định triển khai và đánh giá kết quả mà không phụ thuộc vào trí nhớ của người thực hiện. Thời hạn lưu giữ và phạm vi pháp lý phải lấy từ policy/owner có thẩm quyền của tổ chức; hệ thống kỹ thuật có trách nhiệm thực thi và lưu bằng chứng đúng quyết định đó.
