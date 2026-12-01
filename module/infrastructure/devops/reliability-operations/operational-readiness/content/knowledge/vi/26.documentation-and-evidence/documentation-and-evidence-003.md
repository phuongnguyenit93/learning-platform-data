# Phân biệt tài liệu mô tả kế hoạch với kết quả đã kiểm chứng

Một bộ hồ sơ vận hành có thể chứa kế hoạch triển khai, kiến trúc dự kiến, checklist, biên bản họp và nhiều trạng thái được đánh dấu “hoàn thành”. Tuy nhiên, các tài liệu đó chưa tự chứng minh hệ thống đã được triển khai đúng, kiểm thử đã chạy, backup có thể restore, alert đến đúng người hay đội trực có thể phục hồi dịch vụ. Nếu người review coi ý định và cam kết là kết quả, quyết định đưa dịch vụ vào production có thể dựa trên giả định chưa được xác minh.

**Phân biệt tài liệu mô tả kế hoạch với kết quả đã kiểm chứng** là việc xác định rõ một tài liệu đang mô tả điều dự kiến sẽ làm, cấu hình mong muốn, hành động đã thực hiện hay kết quả được quan sát và xác nhận bằng bằng chứng. Mỗi kết luận về mức sẵn sàng cần liên kết với tiêu chí chấp nhận, nguồn bằng chứng, phạm vi, thời điểm, phiên bản, người thực hiện và người review phù hợp.

Trong module DevOps Reliability Operations, hồ sơ và bằng chứng là nền tảng để đánh giá ownership, SLI/SLO, capacity, security, backup/restore, monitoring, incident response và Operational Readiness Review (ORR). Kế hoạch cho biết đội dự định vận hành ra sao; bằng chứng cho biết một kiểm soát đã hoạt động thế nào trong điều kiện cụ thể. ORR cần kiểm tra cả hai loại tài liệu, nhưng chỉ kết luận “đã xác minh” khi có kết quả có thể truy xuất, đúng phạm vi và còn hiệu lực.

## 1. Phân biệt ý định, thực thi, kết quả và chấp nhận

Một tài liệu thường đi qua nhiều trạng thái. Nếu không đặt tên rõ, một câu như “backup đã sẵn sàng” có thể chỉ có nghĩa kế hoạch backup đã được viết, job đã được cấu hình hoặc restore đã chạy thành công.

### Bốn loại thông tin

- **Planned / Intended:** điều được dự định hoặc cam kết sẽ thực hiện. Ví dụ: “Service sẽ có hai replica ở hai availability zone.”
- **Configured / Implemented:** cấu hình hoặc thay đổi đã được tạo. Ví dụ: manifest khai báo hai replica và topology spread rule.
- **Observed / Executed:** hành động đã chạy hoặc trạng thái đã được quan sát. Ví dụ: deployment rollout tạo đủ hai replica ở hai zone.
- **Verified / Accepted:** kết quả được đối chiếu với tiêu chí, bằng chứng và người có thẩm quyền review hoặc chấp nhận. Ví dụ: test xác nhận một zone bị mất nhưng service vẫn đạt SLO đã định.

Các trạng thái này không tự động suy ra lẫn nhau. Cấu hình tồn tại không chứng minh runtime đã áp dụng; job chạy không chứng minh dữ liệu restore được; test pass trong staging không chứng minh production đã được kiểm tra.

### Ví dụ cùng một chủ đề

| Chủ đề | Kế hoạch | Cấu hình/triển khai | Kết quả quan sát | Bằng chứng xác minh |
|---|---|---|---|---|
| Backup | “Backup mỗi ngày” | Schedule và policy đã tạo | Job chạy lúc 02:00 | Backup artifact, integrity result và restore test |
| Alert | “P1 được page on-call” | Alert rule và route đã cấu hình | Test alert được phát | Delivery record đến đúng rotation và acknowledgement |
| Capacity | “Chịu được 2.000 request/s” | Replica/quota đã khai báo | Load test tạo 2.000 request/s | Test report với latency, error rate, saturation và workload profile |
| DR | “RTO dưới 60 phút” | Warm standby đã dựng | Failover exercise hoàn tất | Timeline đo RTO, recovery point và business validation |
| Security | “Chỉ dùng image đã ký” | Admission policy đã bật | Deployment thử bị từ chối khi signature sai | Policy test record và audit event |
| Ownership | “Team A sở hữu service” | Service catalog ghi Team A | Alert được route tới team | On-call delivery test, owner acknowledgement và escalation record |

### Dùng động từ chính xác

Tài liệu nên dùng từ phản ánh đúng trạng thái:

- “Dự kiến”, “đề xuất”, “mục tiêu”, “sẽ” cho kế hoạch.
- “Đã khai báo”, “đã cấu hình”, “đã merge” cho implementation.
- “Đã chạy”, “đã quan sát”, “đã ghi nhận” cho execution.
- “Đã đối chiếu”, “đạt tiêu chí”, “đã xác minh” cho verification.
- “Đã chấp nhận ngoại lệ” cho risk acceptance có thẩm quyền.

Tránh dùng “đã hoàn tất” nếu không nêu hoàn tất bước nào và evidence ở đâu.

## 2. Xác định claim cần chứng minh

Bằng chứng chỉ có ý nghĩa khi gắn với một claim cụ thể. Một file log lớn hoặc ảnh dashboard không tự nói rõ điều gì đã được chứng minh.

### Claim và evidence

- **Claim:** điều người viết muốn người đọc tin là đúng.
- **Acceptance criterion:** điều kiện có thể kiểm tra để xác định claim đạt hay không.
- **Evidence:** dữ liệu, artifact, record hoặc kết quả quan sát hỗ trợ claim.
- **Verification method:** cách người review kiểm tra evidence so với criterion.
- **Scope:** service, environment, region, workload, phiên bản và thời gian áp dụng.
- **Reviewer:** người có trách nhiệm xem xét kết quả.
- **Decision:** pass, fail, accepted with exception hoặc not assessed.

Ví dụ:

- Claim: “Production backup có thể phục hồi database trong RTO 2 giờ.”
- Criterion: “Restore từ backup production-like hoàn tất trong tối đa 120 phút; database mở được; integrity checks đạt; application smoke test thành công.”
- Evidence: “Restore exercise record, backup ID, database version, start/end timestamps, integrity report và smoke-test result.”
- Verification: “Reviewer đối chiếu thời gian, recovery point và test output với criterion.”
- Decision: “Pass” hoặc “Fail” cùng lý do.

Claim càng quan trọng thì criterion càng cần cụ thể. “Có monitoring tốt” là claim quá mơ hồ. “Alert cho p99 latency vượt ngưỡng được gửi đến primary on-call trong vòng 5 phút và được acknowledgement trong vòng 10 phút trong test” có thể kiểm tra được.

### Một claim có thể cần nhiều evidence

Để chứng minh dịch vụ có thể phục hồi, một ảnh chụp dashboard không đủ. Có thể cần:
- Backup policy và backup job record.
- Artifact ID và thời điểm backup.
- Restore execution record.
- Integrity/reconciliation result.
- RTO/RPO measurement.
- Runbook và người thực hiện.
- Incident hoặc exercise review.

Bằng chứng nên bao phủ cả điều kiện trước, quá trình thực hiện và kết quả cuối.

## 3. Phân loại tài liệu trong hồ sơ readiness

Mỗi tài liệu nên có loại và mục đích rõ để người đọc biết nó chứng minh điều gì.

| Loại tài liệu | Nội dung chính | Điều nó có thể chứng minh |
|---|---|---|
| Strategy / Plan | Mục tiêu, lựa chọn, lịch, trách nhiệm | Ý định và cách tiếp cận đã được đề xuất/phê duyệt |
| Design / Architecture | Thành phần, luồng, boundary, dependency | Thiết kế dự kiến hoặc thiết kế được review |
| Procedure / Runbook | Các bước, precondition, rollback, escalation | Cách thao tác được tài liệu hóa |
| Configuration / IaC | Desired state, policy và parameter | Cấu hình được khai báo trong revision cụ thể |
| Execution record | Lệnh/job/test đã chạy và context | Hành động thực tế đã diễn ra |
| Result / Report | Output, metric, pass/fail và finding | Kết quả của lần thực thi cụ thể |
| Audit record | Actor, action, resource, timestamp | Sự kiện được hệ thống ghi nhận |
| Review / Approval | Reviewer, decision, scope và rationale | Một người có thẩm quyền đã xem xét/chấp nhận |
| Exception / Risk acceptance | Gap, impact, mitigation, expiry | Rủi ro còn lại được chấp nhận có điều kiện |
| Operational record | Alert, incident, restore, deployment hoặc maintenance | Cách hệ thống vận hành trong một khoảng thời gian |

Một tài liệu có thể chứa nhiều loại thông tin, nhưng cần phân biệt rõ phần nào là kế hoạch, phần nào là kết quả. Ví dụ runbook mô tả quy trình backup/restore; execution record riêng chứng minh quy trình đã được chạy.

## 4. Viết acceptance criteria trước khi thu thập evidence

Nếu chỉ thu thập những gì công cụ tình cờ xuất ra, hồ sơ có thể rất dày nhưng vẫn không trả lời câu hỏi readiness.

### Tiêu chí cần có

Một acceptance criterion tốt thường xác định:
- Đối tượng cần kiểm tra.
- Điều kiện hoặc workload.
- Phương pháp kiểm thử/đo lường.
- Ngưỡng hoặc expected outcome.
- Phạm vi môi trường.
- Khoảng thời gian hoặc số lần lặp.
- Cách xử lý kết quả không đạt.

Ví dụ:

~~~text
Claim:
  Alert P1 đến đúng primary on-call.

Scope:
  service=order-api, environment=production-equivalent.

Method:
  Fire a controlled synthetic alert through the production routing configuration.

Acceptance:
  Notification delivered to the active primary rotation within 5 minutes.
  The intended recipient acknowledges within 10 minutes.
  Incident link and runbook link resolve to the correct service.

Evidence:
  Alert event ID, delivery log, acknowledgement record,
  rotation snapshot and test timestamp.
~~~

Các ngưỡng 5 và 10 phút chỉ là ví dụ. Ngưỡng thực tế phải dựa trên incident policy và mức criticality đã phê duyệt.

### Tiêu chí phải kiểm tra được

Tránh:
- “Performance tốt.”
- “Backup ổn.”
- “Security đầy đủ.”
- “Đội trực đã sẵn sàng.”
- “DR hoạt động.”

Nên viết:
- “Ở workload mix đã định, throughput đạt 1.500 transaction/s trong 60 phút; p99 latency dưới 400 ms và error rate dưới 0,1%.”
- “Restore từ backup được chọn hoàn tất trong 90 phút; recovery point không cũ hơn 5 phút; integrity và business reconciliation đạt.”
- “Image có signature không hợp lệ bị admission policy từ chối; event có actor, digest và policy reason.”
- “Primary on-call nhận page test, acknowledgement được ghi nhận và escalation hoạt động khi không phản hồi.”
- “Failover exercise đo RTO 42 phút và RPO 2 phút trong kịch bản region loss đã định.”

## 5. Gắn bằng chứng với đúng service, môi trường và phiên bản

Evidence không có context có thể bị áp dụng nhầm. Một test pass của staging, một dashboard của region khác hoặc một config revision cũ không chứng minh production hiện tại đạt yêu cầu.

### Context tối thiểu

Mỗi evidence cần ghi:
- Service và owner.
- Environment.
- Region/zone/cluster/account/project.
- Workload hoặc capability.
- Application version/build ID.
- Configuration/IaC revision.
- Artifact digest nếu liên quan.
- Test/tool version.
- Thời điểm bắt đầu và kết thúc.
- Timezone.
- Test data hoặc workload profile.
- Actor/identity thực hiện.
- Reviewer và decision.
- Liên kết đến change/incident/ORR record.

### Staging và production

Evidence staging có thể hỗ trợ đánh giá nhưng cần ghi rõ giới hạn:
- Staging có cùng topology không?
- Data volume và traffic profile có đại diện không?
- IAM, network policy và dependency có giống production không?
- Quota, instance type và storage tier có tương đương không?
- Có feature flag hoặc integration sandbox khác biệt không?
- Những kiểm soát nào chỉ có thể xác minh ở production?

Không chuyển nhãn “production verified” từ kết quả staging. Có thể ghi “staging validation passed; production validation pending” nếu chưa kiểm tra production.

### Phiên bản và drift

Nếu service đã thay đổi sau test, evidence có thể mất hiệu lực. Cần liên kết với commit, build, artifact digest và configuration revision. Khi có thay đổi ảnh hưởng criterion, phải đánh giá lại hoặc chứng minh thay đổi không làm mất tính áp dụng của evidence.

## 6. Đánh giá chất lượng evidence

Không phải mọi artifact đều có độ tin cậy như nhau. Evidence cần đủ chính xác, có nguồn, có context và có thể kiểm tra lại.

### Các thuộc tính chất lượng

- **Authenticity:** có thể xác định nguồn tạo và actor.
- **Integrity:** có cơ sở tin rằng nội dung không bị sửa đổi ngoài kiểm soát.
- **Relevance:** trực tiếp hỗ trợ claim.
- **Completeness:** có đủ context, result và phạm vi.
- **Accuracy:** dữ liệu phản ánh đúng điều đã xảy ra.
- **Timeliness:** còn phù hợp với trạng thái hiện tại.
- **Reproducibility:** có thể chạy lại hoặc tái dựng phương pháp khi cần.
- **Traceability:** truy được từ claim đến source, artifact, change và reviewer.
- **Independence:** mức độ reviewer độc lập với người thực hiện khi cần.
- **Confidentiality:** được chia sẻ đúng audience và bảo vệ theo classification.

### Ví dụ evidence yếu và mạnh

| Evidence yếu | Vì sao yếu | Evidence tốt hơn |
|---|---|---|
| Ảnh dashboard không timestamp | Không rõ thời điểm và scope | Dashboard permalink có time range, environment, query và data freshness |
| Comment “test passed” | Không có test case/output | Test run ID, version, result, logs và acceptance criteria |
| Checklist được tick | Chưa chứng minh bước đã thực hiện | Execution record và reviewer sign-off |
| File cấu hình hiện tại | Không biết runtime đã áp dụng chưa | Config revision cùng runtime observation |
| Email nói “backup OK” | Không biết backup nào, restore chưa | Backup artifact ID và restore exercise report |
| Ảnh chụp console | Có thể thiếu context và khó truy xuất | Audit record hoặc export có actor, resource và timestamp |
| Link “latest build” | Có thể trỏ sang lần chạy khác sau này | Build ID và artifact digest cố định |

Ảnh chụp có thể hữu ích khi giao diện là bằng chứng cần thiết, nhưng nên kèm link nguồn, timestamp, scope và record gốc.

## 7. Phân biệt cấu hình mong muốn với trạng thái thực tế

Một trong các nhầm lẫn phổ biến nhất là coi IaC hoặc YAML đã merge như bằng chứng hệ thống đang chạy đúng.

### Desired state

Desired state có thể được mô tả trong:
- Infrastructure as Code.
- Kubernetes manifest/Helm values.
- Deployment specification.
- Network/security policy.
- Autoscaling configuration.
- Backup schedule.
- Alert rule.
- IAM/RBAC policy.

Những tài liệu này chứng minh cấu hình đã được khai báo trong revision cụ thể và có thể đã được review.

### Actual state

Actual state cần quan sát từ:
- Runtime inventory.
- Cluster/cloud control plane.
- Deployment status.
- Effective policy.
- Resource configuration.
- Network flow.
- Backup execution.
- Alert delivery.
- Identity audit.
- Service telemetry.

### Reconciliation

Để xác minh desired và actual:
1. Chọn resource và revision.
2. Xác định thời điểm quan sát.
3. Lấy actual state từ nguồn có thẩm quyền.
4. So sánh các field liên quan.
5. Ghi drift và exception.
6. Xác minh controller đã reconcile hay chưa.
7. Lưu kết quả và người review.

Một manifest khai báo ba replica nhưng runtime chỉ có hai replica chưa đạt criterion về capacity. Tài liệu cần phản ánh actual state và hành động khắc phục, không chỉ trỏ đến YAML.

## 8. Dùng bằng chứng kiểm thử đúng cách

Test result chỉ chứng minh hành vi trong điều kiện đã kiểm thử. Không suy rộng một kết quả thành cam kết tổng quát.

### Test evidence cần có

- Test ID và mục tiêu.
- Requirement/claim được kiểm tra.
- Test case và precondition.
- Environment và version.
- Input/workload profile.
- Tool và tool version.
- Start/end timestamp.
- Expected result.
- Actual result.
- Pass/fail và assertion.
- Logs/metrics/traces liên quan.
- Defects và exception.
- Người thực hiện và reviewer.
- Link đến source/config/artifact.
- Giới hạn của test.

### Các loại test

- Unit/integration test: xác minh hành vi thành phần và tương tác.
- Contract test: xác minh schema/protocol với dependency.
- Load/stress/soak test: xác minh hiệu năng và giới hạn dưới workload cụ thể.
- Failover/recovery test: xác minh hành vi khi mất thành phần/site.
- Backup/restore test: xác minh khả năng phục hồi dữ liệu.
- Security test: xác minh policy và hành vi allow/deny.
- Alert delivery test: xác minh detection, routing và acknowledgement.
- Operational exercise: xác minh con người, runbook và phối hợp.

### Test pass không chứng minh mọi thứ

Một integration test pass không chứng minh service chịu được peak traffic. Một load test pass không chứng minh backup restore được. Một vulnerability scan sạch không chứng minh không có lỗ hổng. Ghi rõ phạm vi và giới hạn để tránh overclaim.

### Failed test cũng là evidence

Không xóa test fail khỏi hồ sơ. Nó cho biết:
- Criterion chưa đạt.
- Môi trường/test harness có vấn đề.
- Có defect cần xử lý.
- Có giả định sai.
- Cần retest sau remediation.

Lưu cả lần chạy fail và lần chạy pass sau đó giúp reviewer thấy được quá trình khắc phục và xác nhận lại.

## 9. Bằng chứng cho các miền Operational Readiness

Mỗi miền readiness có loại bằng chứng phù hợp. Cần gắn claim với evidence trực tiếp, thay vì dùng một checklist tổng quát để kết luận mọi thứ đã sẵn sàng.

### Ownership và support

Claim: “Service có owner và đội trực có thể tiếp nhận incident.”

Evidence có thể gồm:
- Service catalog record và owner.
- On-call rotation hiện hành.
- Page test và acknowledgement.
- Escalation test.
- Support agreement/contact verification.
- Handover record và training exercise.

### SLI/SLO và observability

Claim: “Đội có thể đo trải nghiệm dịch vụ và phát hiện vi phạm SLO.”

Evidence:
- SLI definition và query.
- SLO target/window.
- Dashboard có data freshness.
- Alert rule và routing.
- Synthetic test.
- Alert delivery/acknowledgement.
- Sample incident hoặc exercise record.

### Capacity và performance

Claim: “Service xử lý workload mục tiêu.”

Evidence:
- Workload model và data set.
- Load test report.
- p50/p95/p99 latency, throughput và error rate.
- CPU/memory/IOPS/network saturation.
- Autoscaling/quota evidence.
- Capacity forecast và headroom.
- Degraded-mode test.

### Security và network

Claim: “Chỉ workload và identity được phép mới có thể truy cập.”

Evidence:
- Network policy/firewall revision.
- Effective rule/flow log.
- IAM/RBAC review.
- Allow/deny test.
- Artifact signature/provenance verification.
- Secret rotation/revoke exercise.
- Audit event.

### Backup, restore và DR

Claim: “Dữ liệu và dịch vụ có thể phục hồi trong mục tiêu.”

Evidence:
- Backup policy và job record.
- Backup artifact identity/integrity.
- Restore test.
- Recovery point measurement.
- RTO/RPO timeline.
- Data reconciliation.
- Failover/failback exercise.
- Residual risk approval.

### Incident response và continuity

Claim: “Đội có thể điều phối và phục hồi khi incident xảy ra.”

Evidence:
- Incident policy và severity rubric.
- Runbook revision.
- Tabletop/simulation record.
- Incident timeline.
- Communications test.
- Escalation acknowledgement.
- Post-incident action closure.

## 10. Phân biệt tài liệu runbook với bằng chứng runbook đã dùng được

Runbook mô tả cách xử lý; nó không chứng minh các bước còn đúng hoặc người trực có thể thực hiện.

### Runbook plan

Cần có:
- Trigger và triệu chứng.
- Scope/precondition.
- Required role/access.
- Diagnostic steps.
- Mitigation và recovery.
- Expected result.
- Stop condition.
- Rollback.
- Escalation.
- Evidence to collect.

### Runbook validation

Để chứng minh runbook có thể dùng:
1. Chọn một kịch bản đại diện.
2. Giao cho người trực hoặc người không viết runbook thực hiện.
3. Dùng quyền và môi trường phù hợp.
4. Ghi thời gian, bước thành công/thất bại và câu hỏi phát sinh.
5. Xác minh expected result.
6. Ghi lỗi, thiếu quyền hoặc link hỏng.
7. Cập nhật runbook và chạy lại phần bị ảnh hưởng.
8. Lưu reviewer và revision đã xác nhận.

Nếu chỉ tác giả có thể thực hiện vì họ biết các bước ngầm, runbook chưa đủ rõ để bàn giao.

## 11. Bằng chứng từ production và dữ liệu vận hành

Production evidence thường phản ánh hệ thống thật, nhưng cần cẩn trọng với dữ liệu nhạy cảm, sampling và giới hạn quan sát.

### Operational evidence

- Metrics theo service/environment/region.
- Log và trace với correlation ID.
- Deployment và configuration history.
- Alert event và acknowledgement.
- Incident record.
- Backup/restore execution.
- Capacity/resource inventory.
- Error budget consumption.
- Change record.
- Access/audit event.
- Customer-impact measurement đã được kiểm chứng.

### Context và data freshness

Mỗi dashboard hoặc export cần:
- Time range và timezone.
- Query/filter.
- Service/environment.
- Region/tenant scope nếu có.
- Data source.
- Sampling/aggregation caveat.
- Data-through timestamp.
- Export/generated timestamp.

Một dashboard hiện tại không chứng minh trạng thái ở thời điểm incident cũ. Một log query với time range rộng có thể chứa nhiều service hoặc environment. Evidence phải chỉ rõ filter và khoảng thời gian.

### Synthetic và real-user evidence

Synthetic test kiểm tra hành trình được định nghĩa từ góc nhìn probe. Real-user telemetry phản ánh trải nghiệm traffic thực nhưng có thể sampling hoặc thiếu nhóm người dùng. Hai loại bổ trợ nhau; không dùng một loại để thay thế hoàn toàn loại còn lại.

## 12. Bảo đảm provenance và integrity của evidence

Evidence cần có nguồn đáng tin cậy và được bảo vệ khỏi thay đổi không kiểm soát.

### Provenance

Ghi:
- Hệ thống tạo artifact.
- Actor hoặc workload identity.
- Tool/version.
- Job/run ID.
- Source revision.
- Artifact/config digest nếu phù hợp.
- Timestamp và timezone.
- Parent record hoặc change ID.
- Cách artifact được export.
- Reviewer.

### Integrity

Có thể dùng:
- Artifact storage có versioning.
- Read-only access sau khi review.
- Checksum/hash cho file export.
- Digital signature/attestation nếu phù hợp.
- Audit log cho upload/download/delete.
- Retention/immutability policy.
- Change history.
- Backup và access review.

Checksum chứng minh nội dung không đổi so với checksum đã ghi; nó không chứng minh nội dung ban đầu là đúng hoặc nguồn tạo đáng tin. Cần provenance và verification cùng nhau.

### Tránh evidence tự xác nhận

Người viết kế hoạch không nên chỉ tự đánh dấu “verified” mà không có kết quả hoặc reviewer. Với claim critical, nên có reviewer độc lập hoặc role có thẩm quyền. Mức độc lập cần theo policy, rủi ro và separation of duties.

## 13. Quản lý thời điểm hiệu lực và freshness

Bằng chứng có thể đúng tại thời điểm thu thập nhưng không còn đúng sau một thay đổi. Cần quản lý thời hạn và điều kiện hết hiệu lực.

### Freshness theo loại evidence

- On-call rotation: thay đổi liên tục, cần link tới directory hiện hành và test định kỳ.
- Certificate: theo dõi expiry/rotation.
- Load test: review lại khi workload, instance type hoặc architecture thay đổi.
- Backup/restore: diễn tập theo cadence và sau thay đổi dữ liệu/engine.
- Security policy: review sau thay đổi IAM, network hoặc admission.
- Dependency/contact: review khi vendor hoặc owner thay đổi.
- Cost baseline: cập nhật khi traffic, pricing hoặc allocation thay đổi.

Không có một thời hạn chung cho mọi evidence. Owner cần đặt review date hoặc trigger theo loại kiểm soát.

### Evidence hết hiệu lực

Khi evidence cũ:
- Đánh dấu stale hoặc superseded.
- Giữ bản cũ để truy vết lịch sử.
- Tạo yêu cầu retest/review.
- Liên kết phiên bản mới.
- Không dùng bản cũ để khẳng định trạng thái hiện tại.
- Ghi rõ claim nào bị ảnh hưởng.

Một evidence có thể vẫn hữu ích cho postmortem lịch sử dù không còn dùng để đánh giá readiness hiện tại.

## 14. Xử lý gap, exception và risk acceptance

Không phải mọi tiêu chí đều đạt ngay. Hồ sơ cần mô tả chính xác gap và cách quyết định, không biến “có kế hoạch khắc phục” thành “đã đạt”.

### Các trạng thái quyết định

- **Pass:** evidence đáp ứng criterion trong scope đã xác định.
- **Fail:** evidence cho thấy criterion không đạt.
- **Not tested:** chưa thực hiện kiểm tra.
- **Not applicable:** có lý do rõ vì sao criterion không áp dụng.
- **Accepted exception:** criterion chưa đạt nhưng người có thẩm quyền chấp nhận rủi ro có giới hạn.
- **Pending:** đang chờ evidence/review.
- **Stale:** evidence không còn đủ mới để hỗ trợ claim.

### Exception record

Cần ghi:
- Criterion bị ảnh hưởng.
- Gap và bằng chứng hiện có.
- Impact/likelihood và phạm vi.
- Compensating control.
- Owner và remediation deadline.
- Expiry/review date.
- Người chấp nhận rủi ro và thẩm quyền.
- Điều kiện thu hồi exception.
- Quyết định có ảnh hưởng đến go-live hay không.

Một action item “sẽ kiểm tra sau go-live” không phải evidence và không tự động là risk acceptance. Nếu tiêu chí là blocker, phải có quyết định rõ từ authority được phép chấp nhận hoặc hoãn triển khai.

### Không che giấu fail

Giữ lại kết quả fail, defect và retest. Hồ sơ chỉ chứa bản pass cuối có thể che mất phạm vi test hoặc vấn đề chưa được xử lý. Ghi quan hệ giữa failed run, remediation change và successful retest.

## 15. Thiết kế evidence repository và cấu trúc liên kết

Evidence cần dễ tìm, có quyền phù hợp và có liên kết bền vững.

### Cấu trúc tham khảo

~~~text
service-readiness/
  service-profile/
    ownership-and-support
    architecture-and-dependencies
  reliability/
    sli-slo
    capacity-and-performance
    backup-and-restore
    disaster-recovery
  operations/
    dashboards-and-alerts
    runbooks
    incident-exercises
  security/
    network-and-identity
    artifact-provenance
    access-reviews
  release/
    build-and-deployment-records
    change-approvals
  orr/
    criteria-matrix
    evidence-index
    decisions
    exceptions
~~~

Cấu trúc thực tế có thể theo công cụ tổ chức đang dùng. Điều quan trọng là mỗi item có stable ID/link và metadata, không phụ thuộc bookmark cá nhân.

### Evidence index

Một index nên cho biết:
- Evidence ID.
- Claim/criterion ID.
- Title và type.
- Canonical location.
- Service/environment/version.
- Owner.
- Timestamp.
- Reviewer/status.
- Classification/access.
- Freshness/expiry.
- Related change/incident.
- Supersedes/superseded by.

### Link không thay thế nội dung mô tả

Không chỉ liệt kê 30 URL. Với mỗi link, nói rõ nó hỗ trợ claim nào và người review cần kiểm tra phần gì. Nếu link là dynamic dashboard, ghi query/time range; nếu là artifact bất biến, ghi build ID/digest.

## 16. Quy trình thu thập và xác minh evidence

Có thể dùng workflow sau cho từng claim:

1. **Xác định claim.** Viết kết luận cần chứng minh.
2. **Định nghĩa criterion.** Nêu ngưỡng và điều kiện pass/fail.
3. **Xác định scope.** Service, environment, region, version và thời gian.
4. **Chọn nguồn.** Xác định hệ thống authoritative tạo evidence.
5. **Thực hiện kiểm tra.** Chạy test hoặc quan sát theo method đã định.
6. **Thu thập artifact.** Lưu result, logs, metrics, audit và metadata.
7. **Kiểm tra chất lượng.** Xác minh provenance, integrity, completeness và freshness.
8. **Đối chiếu criterion.** Pass/fail/not tested/exception.
9. **Review.** Người có thẩm quyền xác nhận kết quả và giới hạn.
10. **Liên kết.** Gắn evidence vào index, requirement, change và ORR.
11. **Theo dõi gap.** Tạo owner, deadline và retest.
12. **Revalidate.** Thực hiện lại khi có thay đổi ảnh hưởng claim.

~~~mermaid
flowchart TD
    A["Readiness claim"] --> B["Acceptance criterion"]
    B --> C["Scope and method"]
    C --> D["Execute or observe"]
    D --> E["Collect evidence artifact"]
    E --> F["Check provenance, integrity and freshness"]
    F --> G["Compare with criterion"]
    G --> H{"Result"}
    H -->|Pass| I["Reviewer verifies and links evidence"]
    H -->|Fail| J["Record gap and remediation"]
    H -->|Not tested| K["Keep pending; do not claim verified"]
    J --> L["Retest after change"]
    L --> E
    I --> M["ORR decision"]
~~~

## 17. Mẫu evidence record

Mẫu sau minh họa cách ghi một claim, criterion và artifact. Các ID, URL và giá trị cần thay bằng nguồn thật.

~~~yaml
evidence_record:
  evidence_id: EV-ORDER-ALERT-001
  service: order-api
  owner: commerce-platform
  claim:
    id: ORR-OBS-004
    statement: "P1 alert reaches the active primary on-call"
    state: verified

  criterion:
    description: "Notification delivered within 5 minutes and acknowledged within 10 minutes"
    scope:
      environment: production-equivalent
      region: region-a
      configuration_revision: "git-sha-or-config-version"
    method: "Controlled synthetic alert through configured routing"

  execution:
    run_id: "alert-test-run-2026-12-01-001"
    actor: "synthetic-test-identity"
    tool: "approved-alert-test-tool"
    tool_version: "x.y.z"
    started_at: "2026-12-01T10:00:00Z"
    completed_at: "2026-12-01T10:04:00Z"
    result: pass

  artifacts:
    - type: alert-event
      reference: "immutable-alert-event-reference"
      checksum: "sha256:example"
    - type: delivery-record
      reference: "delivery-log-reference"
    - type: acknowledgement
      reference: "ack-record-reference"

  verification:
    reviewer: "reliability-reviewer"
    reviewed_at: "2026-12-01T11:00:00Z"
    decision: pass
    limitations:
      - "Exercise used the production-equivalent routing configuration"

  lifecycle:
    collected_at: "2026-12-01T10:05:00Z"
    last_verified: "2026-12-01"
    review_due: "YYYY-MM-DD"
    status: current
    related_change: "change-reference"
    classification: internal
~~~

Mẫu chỉ là cấu trúc tham khảo. Không đưa token, secret, raw customer payload hoặc URL có quyền truy cập nhạy cảm vào record. Checksum ví dụ không thay thế checksum thật của artifact.

## 18. Ví dụ: kế hoạch backup không đồng nghĩa restore đã được xác minh

Một service profile ghi: “Database được backup mỗi ngày và có thể phục hồi trong hai giờ.” ORR cần phân rã thành các claim nhỏ.

### Tài liệu kế hoạch

- Backup policy quy định daily full backup và log backup.
- RPO mục tiêu là 15 phút.
- RTO mục tiêu là 2 giờ.
- Runbook mô tả cách restore vào DR environment.
- Team database được chỉ định owner.

Những tài liệu này chứng minh ý định, thiết kế và ownership đã được mô tả. Chúng chưa chứng minh backup job chạy, artifact hợp lệ hoặc restore đạt RTO/RPO.

### Evidence thực thi

- Backup job record chỉ ra run thành công và backup ID.
- Storage metadata xác nhận artifact tồn tại và retention.
- Integrity check xác nhận artifact đọc được.
- Restore exercise ghi start/end time và recovery point.
- Database validation và business reconciliation đạt.
- Application smoke test hoàn tất.
- Reviewer đối chiếu kết quả với RTO/RPO.

### Kết luận đúng phạm vi

Nếu backup job thành công nhưng chưa restore, claim phù hợp là “backup execution observed; restore capability not yet verified”. Không được ghi “backup/restore ready”.

Nếu restore pass ở staging nhưng chưa có bằng chứng môi trường production-equivalent, cần ghi rõ scope. ORR có thể đánh giá risk hoặc yêu cầu test bổ sung tùy criticality.

## 19. Ví dụ: kế hoạch capacity không đồng nghĩa đạt throughput

Một architecture document dự kiến Order API chạy 20 pod, mỗi pod xử lý 100 request/s, tổng cộng 2.000 request/s.

### Những gì tài liệu thiết kế chứng minh

- Mô hình capacity được đề xuất.
- Số replica và resource request được khai báo.
- HPA có target metric.
- Database connection pool có giới hạn dự kiến.

### Những gì cần kiểm chứng

- Cluster có đủ quota và node capacity không?
- Runtime có thực sự tạo đủ pod không?
- Pod placement có đáp ứng zone requirement không?
- Database, cache và network có chịu được workload không?
- Load test có đạt throughput, p99 latency và error-rate target không?
- Autoscaling có hoàn tất trong thời gian yêu cầu không?
- Khi một dependency chậm, retry có làm tăng tải dây chuyền không?

### Kết luận

Nếu load test chỉ đạt 1.600 request/s, không thể dùng capacity model để tuyên bố 2.000 request/s đã được chứng minh. Ghi rõ test profile, bottleneck và gap; sau khi điều chỉnh cần retest cùng criterion.

## 20. Ví dụ: kế hoạch incident response không đồng nghĩa đội trực sẵn sàng

Một runbook ghi primary on-call phải nhận P1 page và bắt đầu điều tra trong 10 phút. Tài liệu có contact, escalation và severity rubric.

Để xác minh:
- Trigger một alert test.
- Xác nhận routing chọn đúng active rotation.
- Ghi notification delivery.
- Xác nhận acknowledgement.
- Thử escalation khi primary không phản hồi trong test window.
- Kiểm tra runbook link và quyền truy cập.
- Ghi thời gian, actor, result và gap.

Nếu alert rule tồn tại nhưng notification không tới đúng rotation, claim “P1 response ready” chưa đạt. Nếu test được thực hiện với một user admin có quyền rộng, cần xác minh lại bằng role thực tế của on-call.

## 21. Phân biệt evidence với approval và risk acceptance

Approval là quyết định của người có thẩm quyền; evidence là thông tin hỗ trợ quyết định. Một chữ ký không làm cho kết quả kỹ thuật trở thành đúng nếu không có dữ liệu.

### Ba lớp cần giữ riêng

1. **Evidence:** điều gì đã xảy ra và được quan sát ra sao.
2. **Assessment:** kết quả có đáp ứng criterion không, có giới hạn gì.
3. **Decision/approval:** người có thẩm quyền quyết định pass, exception, defer hoặc reject.

Ví dụ, load test có p99 latency vượt mục tiêu là evidence. Reviewer kết luận performance criterion fail là assessment. Business/service authority chấp nhận degraded launch với traffic cap và expiry là risk acceptance. Không đổi kết quả test thành pass chỉ vì exception đã được duyệt.

### Approval cần có context

- Người duyệt và role.
- Phạm vi và phiên bản.
- Claim/criterion được duyệt.
- Evidence đã xem.
- Decision và rationale.
- Điều kiện hoặc giới hạn.
- Expiry/review date.
- Người chịu trách nhiệm follow-up.

## 22. Bảo vệ dữ liệu và quyền truy cập evidence

Evidence có thể chứa dữ liệu nhạy cảm hơn tài liệu kế hoạch: log, trace, screenshot, customer impact, security finding, identity audit hoặc cấu hình nội bộ.

### Phân loại và tối thiểu hóa

- Không lưu secret/token/private key.
- Redact dữ liệu cá nhân và payload không cần thiết.
- Dùng synthetic/test data khi có thể.
- Chỉ trích xuất đoạn log hoặc metric cần cho claim.
- Giới hạn thông tin exploit hoặc topology theo audience.
- Không đưa credential vào URL.
- Ghi classification và owner.

### Access control

- Reviewer có quyền đọc đúng scope.
- Editor và approver được phân biệt khi cần.
- Audit download/share/delete.
- Dùng link có quyền thay vì copy file ra kênh rộng.
- Có quy trình JIT cho evidence restricted.
- Thu hồi access khi hết mục đích.
- Bảo đảm evidence cần cho incident không bị mất do cleanup tự động.

### Retention

Retention phải phù hợp với policy, hợp đồng và nhu cầu điều tra/audit. Evidence lịch sử có thể cần giữ lâu hơn dashboard live. Khi xóa, cần bảo đảm không vi phạm legal hold hoặc incident investigation.

## 23. Giữ evidence index cập nhật và có thể truy vết

Một ORR có nhiều claim, owner và artifact. Index giúp reviewer biết mỗi claim đang ở trạng thái nào và bằng chứng nằm ở đâu.

### Traceability matrix

| Claim ID | Claim | Criterion | Evidence ID | Status | Reviewer |
|---|---|---|---|---|---|
| ORR-OWN-001 | Service có owner và on-call | Owner được xác nhận; page test đạt | EV-OWN-001 | Pass | Ops reviewer |
| ORR-SLO-002 | SLI/SLO có thể đo | Query và dashboard có data freshness | EV-SLO-002 | Pass | SRE reviewer |
| ORR-CAP-003 | Capacity đạt peak target | Load test đạt throughput/latency | EV-CAP-003 | Pending | Performance reviewer |
| ORR-BKP-004 | Restore đạt RTO/RPO | Restore và integrity test đạt | EV-BKP-004 | Fail | Data owner |
| ORR-SEC-005 | Unauthorized deployment bị chặn | Negative test bị deny | EV-SEC-005 | Pass | Security reviewer |

Status cần phản ánh kết quả hiện tại. Pending hoặc Fail không được trình bày như Pass chỉ vì action đã được tạo.

### Link hai chiều

- Claim trỏ đến evidence.
- Evidence trỏ lại claim/criterion.
- Evidence gắn change/test/incident.
- Decision gắn evidence đã review.
- Exception gắn gap và remediation.
- Phiên bản mới chỉ rõ bản cũ bị supersede.

Điều này giúp người review truy được lý do của quyết định và giúp đội cập nhật hồ sơ sau thay đổi.

## 24. Đưa phân biệt plan/evidence vào Operational Readiness Review

ORR cần kiểm tra từng claim quan trọng có bằng chứng đúng loại, đúng scope và còn hiệu lực hay không.

Các câu hỏi cần trả lời:

- Hồ sơ có phân biệt planned, configured, observed, verified và accepted không?
- Mỗi claim có criterion có thể kiểm tra không?
- Evidence có trực tiếp hỗ trợ claim hay chỉ là tài liệu liên quan?
- Có source, actor, timestamp, environment và version không?
- Test report có expected/actual result, workload và limitation không?
- Failed test và remediation history có được giữ không?
- Desired state có được đối chiếu với actual state không?
- Evidence staging có bị ghi nhầm thành production verified không?
- Runbook đã được người vận hành thử chưa?
- Backup/restore, DR, alert routing và access đã có execution record không?
- Provenance, integrity, access và retention của evidence có được bảo vệ không?
- Evidence có review date hoặc trigger hết hiệu lực không?
- Exception có owner, rationale, compensating control và expiry không?
- Approval có tách khỏi evidence và assessment không?
- Traceability matrix có liên kết claim, criterion, evidence và decision không?
- Người review có thể mở lại artifact và tái dựng kết quả không?

Có thể dùng ba trạng thái tổng quát:

| Trạng thái | Điều kiện liên quan đến hồ sơ và evidence |
|---|---|
| **Ready** | Claim quan trọng có criterion và evidence phù hợp, được review, còn hiệu lực và truy xuất được |
| **Ready with actions** | Gap không chặn đã được ghi rõ, có evidence giới hạn, owner, deadline và risk acceptance hợp lệ |
| **Not ready** | Kết luận quan trọng chỉ dựa trên kế hoạch, cấu hình chưa xác minh hoặc evidence thiếu scope/provenance |

ORR cần lưu decision record và evidence index tại nguồn chuẩn. Một checklist đầy đủ nhưng toàn bộ ô được tick từ tự khai không thay thế verification.

## 25. Duy trì bằng chứng sau khi go-live

Readiness evidence là ảnh chụp có thời điểm. Sau khi production thay đổi, một số claim cần được xác minh lại.

### Trigger revalidation

- Release hoặc artifact digest mới.
- Thay đổi topology, quota hoặc resource profile.
- Thay đổi dependency, network hoặc IAM.
- Thay đổi SLI/SLO hoặc alert threshold.
- Thay đổi backup, retention hoặc replication.
- Thay đổi on-call rotation hoặc escalation.
- Thay đổi vendor/contract/subprocessor.
- Incident hoặc failed recovery.
- Security finding hoặc policy update.
- Drift được phát hiện.
- Evidence quá hạn review.

### Evidence từ vận hành liên tục

Sau go-live, có thể bổ sung:
- SLO trend và error budget.
- Actual capacity/traffic.
- Alert delivery và incident records.
- Backup/restore execution.
- Access review và audit.
- Change success/failure.
- DR exercise.
- Cost/resource trend.
- Post-incident action closure.

Không cần lặp lại toàn bộ ORR sau mỗi thay đổi nhỏ. Xác định claim nào bị ảnh hưởng và revalidate theo risk.

### Đóng vòng phản hồi

Khi incident hoặc exercise phát hiện runbook sai:
1. Ghi finding và evidence.
2. Xác định claim/criterion liên quan.
3. Cập nhật tài liệu hoặc cấu hình.
4. Chạy lại kiểm tra.
5. Review kết quả.
6. Cập nhật evidence index và freshness.
7. Ghi bài học vào quy trình phát hành tiếp theo.

## 26. Những sai lầm thường gặp

**Đánh dấu checklist là bằng chứng.** Tick box chỉ thể hiện người điền đã chọn trạng thái. Cần link đến execution/result record.

**Dùng kế hoạch làm kết luận.** Từ “sẽ” hoặc “được thiết kế để” bị chuyển thành “đã đạt”. Cần phân biệt trạng thái và verb chính xác.

**Coi cấu hình là runtime.** Manifest đã merge không chứng minh workload thực tế đang chạy đúng. Cần đối chiếu actual state.

**Không ghi scope và version.** Test pass có thể thuộc môi trường hoặc artifact cũ. Cần service, environment, revision và timestamp.

**Chỉ giữ kết quả pass.** Mất lịch sử defect và remediation. Cần giữ failed run, fix và retest.

**Dùng ảnh chụp thiếu context.** Không rõ filter, thời điểm hoặc nguồn. Cần permalink và metadata.

**Dùng staging evidence như production evidence.** Khác biệt quota, network, data và identity có thể làm kết quả không áp dụng. Cần ghi rõ giới hạn.

**Coi approval là bằng chứng kỹ thuật.** Người duyệt chấp nhận rủi ro không làm criterion tự động đạt. Giữ evidence, assessment và decision riêng.

**Không review freshness.** Evidence cũ có thể không phản ánh service hiện tại. Cần expiry hoặc trigger revalidation.

**Thu thập quá nhiều dữ liệu nhạy cảm.** Evidence trở thành nguồn rò rỉ mới. Cần minimization, redaction và access control.

**Không liên kết claim với artifact.** Reviewer không thể biết tài liệu nào hỗ trợ quyết định. Cần evidence index và traceability matrix.

**Không thử runbook bằng người vận hành.** Tài liệu có thể chỉ tác giả hiểu. Cần exercise và record.

## Kết luận

Tài liệu kế hoạch mô tả điều đội dự định xây dựng, cấu hình hoặc thực hiện. Bằng chứng đã kiểm chứng cho biết hành động nào thực sự diễn ra, trong môi trường và phiên bản nào, kết quả có đáp ứng tiêu chí hay không và ai đã review. Hai loại tài liệu đều cần thiết, nhưng phải được gắn nhãn đúng để không biến ý định thành kết luận readiness.

Một hồ sơ đáng tin cần liên kết claim với acceptance criterion, evidence có provenance và context, assessment, reviewer, decision và thời hạn hiệu lực. Khi ORR kiểm tra được đường truy vết này cho ownership, SLO, capacity, security, backup/restore, incident response và continuity, tổ chức có thể quyết định triển khai dựa trên kết quả đã quan sát, hiểu rõ gap và quản lý minh bạch rủi ro còn lại.

