# Attack surface baseline

Attack surface baseline là trạng thái tham chiếu đã được xác minh của tài sản, điểm vào, identity, cấu hình, network path, data flow, trust boundary và các kiểm soát bảo mật của một hệ thống tại một thời điểm. Baseline cho biết tổ chức đang quản lý những gì, tài sản nào được phép tồn tại, exposure nào là chủ ý, ai chịu trách nhiệm, cấu hình nào được chấp nhận và bằng chứng nào xác nhận trạng thái đó.

Baseline là cơ sở để nhận biết thay đổi. Khi một domain mới xuất hiện, listener được mở, role được gán, certificate thay đổi, service account được tạo hoặc data flow chuyển sang một trust domain khác, hệ thống có thể so sánh với baseline để xác định đó là thay đổi được phê duyệt, drift cần điều tra hay một exposure mới.

Mục tiêu là tạo baseline có scope rõ, nguồn dữ liệu đáng tin, owner, version, approval, evidence và lịch review; sau đó duy trì nó qua change lifecycle. Baseline không phải danh sách cấu hình tĩnh được lập một lần rồi bỏ quên. Nó cần phản ánh runtime state, desired state và những exception còn hiệu lực.

## 1. Attack surface baseline là gì?

Attack surface baseline là tập hợp thông tin chuẩn được tổ chức chấp nhận làm điểm tham chiếu cho việc quản lý bề mặt tấn công. Nó có thể bao gồm:

- Asset inventory và owner.
- Domain, endpoint, public IP, port và protocol.
- Identity, role, group, service account và external trust.
- Network zone, route, firewall và management access.
- Application/API, version, feature và configuration.
- Data flow, trust boundary, storage và retention.
- Certificate, key reference và encryption policy.
- CI/CD, repository, artifact và dependency.
- Logging, monitoring, alert và response path.
- Exception, risk acceptance, review date và evidence.

Baseline cần phân biệt trạng thái mong muốn với trạng thái đang quan sát. Desired state là cấu hình đã được phê duyệt; observed state là những gì nguồn discovery hoặc runtime telemetry ghi nhận. Chênh lệch giữa hai trạng thái có thể là drift hợp lệ, thay đổi chưa cập nhật baseline hoặc dấu hiệu compromise.

## 2. Vì sao cần baseline?

Không có baseline, tổ chức khó trả lời:

- Asset mới có được phê duyệt không?
- Endpoint public nào là chủ ý?
- Quyền IAM hoặc firewall rule nào vừa thay đổi?
- Certificate hoặc service account nào đã bị thêm?
- Một service có bị mở thêm data flow không?
- Cấu hình hiện tại có khác trạng thái đã review không?
- Tài sản nào không còn owner hoặc không còn mục đích?
- Incident đã làm thay đổi những gì so với trạng thái trước đó?

Baseline tạo điểm so sánh để phát hiện thay đổi, hỗ trợ điều tra, đánh giá impact, lập kế hoạch remediation và chứng minh coverage. Nó cũng giúp phân biệt thay đổi được phê duyệt với drift không rõ nguồn.

## 3. Baseline, inventory, policy và runtime state

| Khái niệm | Vai trò | Câu hỏi |
|---|---|---|
| Inventory | Danh sách tài sản và quan hệ | Những gì tồn tại? |
| Baseline | Trạng thái tham chiếu đã xác minh | Trạng thái nào được chấp nhận? |
| Policy | Quy tắc và tiêu chuẩn | Điều gì được phép? |
| Desired state | Cấu hình dự kiến/được phê duyệt | Hệ thống nên ở trạng thái nào? |
| Observed state | Trạng thái được quan sát | Hệ thống đang ở trạng thái nào? |
| Drift | Khác biệt giữa observed và baseline/desired | Điều gì đã thay đổi? |

Inventory có thể chứa asset chưa được phê duyệt; baseline cần phân loại trạng thái và quyết định xử lý. Policy mô tả quy tắc chung; baseline ghi nhận cách quy tắc được áp dụng cho một scope cụ thể.

## 4. Scope và boundary của baseline

Một baseline phải nêu rõ:

- Module/application/service và business process.
- Environment: development, test, staging, production.
- Cloud account, subscription, project, region và cluster.
- Domain, IP range, network zone và external connection.
- Tenant, identity provider và SaaS integration.
- Data class, crown jewel và resource quan trọng.
- Thành phần do vendor quản lý và phạm vi ủy quyền.
- Nguồn dữ liệu, thời điểm snapshot và limitation.

Không gộp production và development vào một baseline nếu chúng có trust boundary hoặc policy khác nhau. Ghi rõ phần ngoài scope và dependency liên quan để tránh hiểu nhầm coverage.

## 5. Các lớp cần có trong attack surface baseline

| Lớp | Nội dung tham chiếu |
|---|---|
| Asset | ID, type, owner, purpose, lifecycle |
| Exposure | Endpoint, port, protocol, public/internal |
| Identity | Principal, role, scope, federation, MFA |
| Configuration | Version, feature, hardening setting |
| Network | Zone, route, firewall, egress |
| Data flow | Source, destination, payload, trust boundary |
| Cryptography | TLS, certificate, key reference, rotation |
| Supply chain | Repository, build, artifact, dependency |
| Operations | Logging, monitoring, backup, recovery |
| Governance | Approval, exception, risk owner, review |

Không phải mọi trường đều áp dụng cho mọi asset. Schema baseline nên hỗ trợ thuộc tính theo loại asset nhưng vẫn giữ các trường chung để correlate.

## 6. Asset inventory và ownership baseline

Mỗi asset cần:

- Unique asset ID.
- Asset type, product/model và version.
- Environment, region, account hoặc tenant.
- Business purpose và data classification.
- Technical owner, business owner và support contact.
- Lifecycle state: planned, active, deprecated, retired.
- Dependencies và consumer/provider relationships.
- Exposure và last verified timestamp.
- Source of truth và evidence reference.

Asset không owner, không purpose hoặc không có nguồn xác minh cần được đánh dấu là unknown/orphaned. Không tự gán owner chỉ dựa vào hostname hoặc tên project.

## 7. External và internal exposure baseline

Baseline exposure cần ghi:

- Domain, subdomain, DNS record và certificate.
- Public IP, listener, port và protocol.
- API, web app, admin portal và webhook.
- VPN, bastion, remote access và management endpoint.
- Private service có thể truy cập từ subnet/cluster nào.
- Partner route, peering, private link và external integration.
- Public storage, snapshot, registry và artifact.

Exposure phải gắn với business purpose, owner, authentication, authorization, network restriction và monitoring. Một endpoint public có thể hợp lệ nếu được phê duyệt và bảo vệ đúng policy.

## 8. Identity và access baseline

Ghi nhận:

- Human user, group, service account và workload identity.
- Role, permission, scope và assignment source.
- Direct, nested group, inherited và federated access.
- Privileged, JIT/PIM và break-glass identity.
- MFA, session policy, token lifetime và credential type.
- External trust, vendor account và SaaS integration.
- Owner, justification, expiry và access review date.

Baseline cần phản ánh effective access, không chỉ direct assignment. Ghi các principal có khả năng tạo role, thay trust policy hoặc cấp credential mới.

## 9. Configuration và hardening baseline

Theo loại asset, ghi:

- OS/runtime/product version và patch level.
- Enabled feature, module, plugin và service.
- Default/demo account và trạng thái.
- Admin interface, debug endpoint và management port.
- TLS version, certificate validation và protocol policy.
- Authentication, authorization, session và rate limit.
- File permission, secret reference và key storage.
- Logging, audit, backup và recovery setting.

Baseline cần gắn với version cụ thể và môi trường. Một hardening profile phù hợp web server không nhất thiết phù hợp database, IoT hoặc legacy appliance.

## 10. Network và trust boundary baseline

Ghi:

- Network zone, subnet, route và peering.
- Firewall/security group/network policy.
- Ingress/egress allowlist.
- Management network và workload network.
- DNS resolver, zone ownership và record policy.
- VPN, bastion, private endpoint và transit gateway.
- Trust boundary giữa tenant, account, region và vendor.

Với mỗi rule, ghi owner, purpose, source, destination, protocol, port, approval và expiry nếu tạm thời. Rule rộng hoặc không owner cần được review.

## 11. Data flow và data handling baseline

Ghi:

- Producer, consumer, API, broker và storage.
- Payload/data classification và purpose.
- Source/destination, region và tenant.
- Encryption in transit/at rest.
- Data retention, deletion, archive và backup.
- Retry queue, DLQ, cache và replication.
- Trust boundary và điểm plaintext.
- Owner và legal/business requirement.

Baseline phải bao gồm đường phụ. Một event có thể được copy sang analytics, DLQ, archive hoặc vendor connector ngoài data path chính.

## 12. Certificate, key và encryption baseline

Theo dõi:

- Certificate issuer, SAN, expiry và key usage.
- Private key reference, owner và storage.
- Trust store/CA bundle.
- TLS version, cipher profile và hostname verification.
- mTLS identity và trust domain.
- IPsec/VPN policy và peer identity.
- Key rotation, revocation và renewal.
- Legacy protocol exception.

Không lưu private key hoặc secret value trong baseline. Dùng reference và metadata đủ để xác định owner, consumer và lifecycle.

## 13. Supply chain và deployment baseline

Ghi:

- Repository, branch protection và code owner.
- CI/CD workflow, runner và identity.
- Dependency/package/container image.
- Artifact signing, provenance và digest.
- Registry ACL và deployment source.
- IaC module, state backend và policy gate.
- Production approval và rollback.
- Third-party action/plugin/connector.

Baseline phải mô tả nguồn nào được tin để đưa code vào production và identity nào có quyền publish, sign hoặc deploy.

## 14. Logging, monitoring và recovery baseline

Ghi:

- Audit source và event coverage.
- Log destination, retention và integrity control.
- Alert rule, owner và escalation path.
- Asset/configuration drift detection.
- Backup, replication và restore test.
- Incident response contact và runbook.
- Recovery identity và break-glass process.
- Evidence location và review date.

Không chỉ ghi “logging enabled”. Cần xác minh event có được gửi tới nơi lưu độc lập và có thể truy xuất khi incident hay không.

## 15. Nguồn dữ liệu và source of truth

Baseline có thể lấy dữ liệu từ:

- CMDB/service catalog.
- Cloud resource API và tag.
- DNS, certificate và network inventory.
- Identity provider/IAM export.
- IaC, repository và deployment pipeline.
- Container/Kubernetes inventory.
- Vulnerability scanner và endpoint management.
- Monitoring, flow log và audit log.
- Owner attestation và vendor inventory.

Mỗi trường cần xác định source of truth. Ví dụ owner có thể lấy từ service catalog, runtime version từ agent, role assignment từ IAM API và approval từ change system. Khi nguồn mâu thuẫn, ghi conflict thay vì chọn giá trị tùy ý.

## 16. Data quality và normalization

Baseline cần chuẩn hóa:

- Asset ID và resource identifier.
- Domain, hostname, IP và certificate fingerprint.
- Principal, issuer, subject và tenant.
- Environment, region và data classification.
- Timestamp và time zone.
- Lifecycle status và owner reference.
- Protocol, port và configuration field.

Deduplicate dựa trên identifier có ý nghĩa, không chỉ hostname hoặc IP. Shared IP, alias, CNAME và autoscaling resource có thể làm nhiều record trông giống nhau.

## 17. Baseline versioning và evidence

Mỗi baseline snapshot cần:

- Baseline ID/version.
- Scope và environment.
- Snapshot time và source timestamps.
- Creator/reviewer/approver.
- Source references và collection method.
- Known limitation và confidence.
- Change reference so với version trước.
- Next review date.

Giữ version history để biết asset, role, endpoint hoặc data flow thay đổi khi nào. Evidence cần có integrity và access control; không ghi secret hoặc payload nhạy cảm.

## 18. Ownership và approval

Baseline cần được xác nhận bởi:

- Technical owner xác nhận cấu hình và dependency.
- Business owner xác nhận purpose, criticality và exposure.
- Security/IAM/network owner xác nhận control theo domain.
- Data owner xác nhận classification và data flow.
- Risk owner phê duyệt exception còn lại.

Approval không nên chỉ là một chữ ký chung. Ghi rõ ai xác nhận trường nào và phạm vi trách nhiệm. Thay đổi quan trọng cần approval độc lập với người tạo thay đổi.

## 19. Tạo baseline ban đầu

Quy trình:

1. Xác định scope, crown jewel và trust boundary.
2. Thu thập asset từ nguồn authoritative.
3. Correlate và deduplicate.
4. Gán owner, purpose, environment và classification.
5. Thu thập endpoint, identity, network, config và data flow.
6. So sánh với policy/baseline hardening.
7. Xác minh runtime state và các điểm chưa rõ.
8. Ghi finding, exception và coverage gap.
9. Review với owner và phê duyệt.
10. Lưu version, evidence và ngày review tiếp theo.

Không đánh dấu baseline hoàn chỉnh khi còn asset critical chưa owner hoặc chưa có bằng chứng. Dùng trạng thái partial/under-review và ghi rõ gap.

## 20. Desired state và observed state

Desired state là cấu hình được phê duyệt hoặc khai báo trong IaC/policy. Observed state là trạng thái thu được từ API, agent, scanner hoặc runtime telemetry.

So sánh:

- Resource tồn tại trong desired nhưng không có trong runtime.
- Runtime có asset không được khai báo.
- Role/permission khác policy.
- Listener hoặc DNS record mới.
- Certificate/key/secret reference thay đổi.
- Data flow hoặc consumer mới.
- Logging/monitoring bị tắt hoặc đổi destination.

Không tự động overwrite drift trước khi xác định nguồn thay đổi. Nếu source of truth bị compromise, reconcile mù quáng có thể duy trì trạng thái độc hại.

## 21. Lifecycle state của baseline

Baseline và asset có lifecycle:

- Draft: đang thu thập dữ liệu.
- Under review: chờ owner xác minh.
- Approved: đã được chấp nhận làm reference.
- Active: được dùng để so sánh drift.
- Superseded: có version mới thay thế.
- Exception: có deviation được chấp nhận tạm thời.
- Retired: asset hoặc baseline không còn sử dụng.

Giữ liên kết giữa version cũ và mới để audit. Không xóa baseline cũ khi asset đã retired; giữ evidence theo retention policy.

## 22. Change trigger và change record

Baseline cần được cập nhật khi:

- Thêm/xóa domain, endpoint, service hoặc cloud resource.
- Mở listener, route, public access hoặc partner connection.
- Thay IdP, role, group, federation hoặc service account.
- Thay data flow, schema, broker hoặc storage.
- Thêm repository, pipeline, registry hoặc dependency.
- Nâng cấp firmware/runtime hoặc thay image.
- Thay certificate, key, TLS policy hoặc trust store.
- Incident, acquisition, vendor onboarding hoặc decommission.

Change record cần actor, resource, before/after, purpose, approval, test, rollback và monitoring. Baseline update phải theo sau change approval nhưng cũng cần đối chiếu runtime để phát hiện thay đổi ngoài workflow.

## 23. Drift detection và reconciliation

Drift detection so sánh observed state với approved baseline. Phân loại:

- Approved change: có change record và evidence.
- Expected transient: autoscaling, ephemeral resource hoặc rollout.
- Unapproved drift: thay đổi chưa được phê duyệt.
- Unknown: thiếu dữ liệu để kết luận.
- Potential compromise: thay đổi bất thường có dấu hiệu attacker.

Reconciliation cần owner và decision. Một số drift có thể được tự động sửa; thay đổi identity, network, audit hoặc production access cần kiểm tra tác động trước khi revert.

## 24. Impact analysis trước change

Trước khi thay đổi, xác định:

- Asset, service và tenant bị ảnh hưởng.
- Entry point và attack path thay đổi.
- Permission, identity và trust boundary bị mở rộng/thu hẹp.
- Data flow, classification và retention thay đổi.
- Certificate, key và encryption dependency.
- Monitoring, audit và recovery.
- Downstream consumer và vendor integration.

Change có thể giảm attack surface nhưng đồng thời làm hỏng availability hoặc tạo bypass mới. Impact analysis cần xét security và vận hành cùng lúc.

## 25. Baseline cho external attack surface

Ghi:

- Domain/subdomain, DNS, certificate và public IP.
- Public web/API/admin endpoint.
- Cloud resource và public storage.
- VPN/remote access và partner gateway.
- SaaS tenant, OAuth app và vendor integration.
- Owner, authorization và active monitoring.

Đối chiếu passive discovery, DNS zone, certificate transparency và cloud inventory. Tài sản mới chưa rõ owner phải được xác minh; không active scan ngoài scope.

## 26. Baseline cho internal attack surface

Ghi:

- Internal service, listener, port và network path.
- Shared cluster, namespace và service mesh policy.
- Database, broker, cache và storage.
- Management API, metadata endpoint và admin network.
- Service account, workload identity và secret access.
- Internal DNS, peering và egress.

Internal baseline giúp phát hiện lateral movement path và service mới mà external scan không thấy.

## 27. Baseline cho identity và control plane

Ghi:

- IdP, federation, tenant và issuer.
- User/group/service account/workload identity.
- Role assignment, effective access và privileged role.
- Management API, controller, operator và automation.
- CI/CD trust, runner và deployment identity.
- Secret manager, KMS, CA và audit administration.

Đặc biệt theo dõi principal có thể tạo role, thay trust, cấp credential hoặc tắt audit. Quyền quản trị control plane cần owner, MFA/JIT và review cadence.

## 28. Exception và risk acceptance

Exception cần:

- Asset/field/deviation cụ thể.
- Lý do kỹ thuật/nghiệp vụ.
- Risk owner và approver.
- Compensating control.
- Exposure/data scope.
- Expiry và review date.
- Remediation roadmap.
- Trigger thu hồi exception.

Exception không được làm mờ baseline. Lưu trạng thái desired/observed và deviation được chấp nhận để có thể phát hiện khi scope hoặc điều kiện thay đổi.

## 29. Baseline cho legacy và unmanaged asset

Với asset legacy:

- Ghi version, owner và support status.
- Xác định protocol/config không thể harden.
- Hạn chế network và data scope.
- Thêm monitoring và compensating control.
- Có exception expiry và replacement plan.
- Theo dõi firmware/patch support.

Với unmanaged asset, ưu tiên xác minh owner và business purpose. Không tự gỡ asset chưa biết dependency; escalate để owner nhận hoặc decommission theo quy trình.

## 30. Continuous baseline và monitoring

Một mô hình duy trì:

- Event-driven update từ cloud/IAM/DNS/change system.
- Scheduled discovery và reconciliation.
- Daily/weekly drift detection theo criticality.
- Review owner/exception theo lịch.
- Trigger review khi deployment, acquisition hoặc incident.
- Snapshot định kỳ và version control.

Không cần cập nhật mọi trường cùng tần suất. Critical exposure, identity và public endpoint cần freshness cao hơn metadata ít thay đổi.

## 31. Kiểm thử baseline có phạm vi

Kiểm thử cần xác định asset, source, desired state, observed state và quyền được phép.

Kế hoạch nên ghi:

- Scope, environment và owner.
- Baseline version và source of truth.
- Field/configuration cần so sánh.
- Read-only inspection hay test có thay đổi.
- Không sửa production state hoặc revert drift khi chưa phê duyệt.
- Giới hạn query/rate và thời gian.
- Điều kiện dừng, rollback và contact.
- Evidence và cách mask dữ liệu.

Các bước:

1. Chọn baseline snapshot đã được phê duyệt.
2. Thu thập observed state từ nguồn được phép.
3. Normalize và correlate identifier.
4. So sánh desired/observed.
5. Phân loại approved, transient, unapproved hoặc unknown drift.
6. Xác minh owner/change record.
7. Kiểm tra control và attack path bị ảnh hưởng.
8. Tạo finding/exception hoặc cập nhật baseline sau approval.
9. Retest và lưu evidence.

Không tự động sửa mọi drift hoặc active scan ngoài scope.

## 32. Incident response và baseline snapshot

Baseline là bằng chứng quan trọng khi điều tra:

1. Lấy baseline version trước thời điểm incident.
2. So sánh asset, identity, policy, route và data flow hiện tại.
3. Xác định asset/permission mới và thay đổi ngoài workflow.
4. Bảo toàn audit, change record và observed state.
5. Xác định attacker đã thay đổi source of truth hoặc automation không.
6. Khôi phục từ baseline đã xác minh, không từ snapshot có thể đã bị compromise.
7. Cập nhật baseline sau containment và review.

Baseline không thay backup hoặc forensic evidence. Giữ cả snapshot trước incident và trạng thái sau remediation.

## 33. Metrics và quality

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ asset có owner và last verified | Đo coverage |
| Tỷ lệ critical asset có approved baseline | Đo completeness |
| Tỷ lệ field có source of truth | Đo data quality |
| Số unknown/unapproved drift | Đo configuration risk |
| Thời gian từ change tới baseline update | Đo freshness |
| Số exception quá hạn | Đo governance |
| Tỷ lệ baseline được review đúng hạn | Đo lifecycle |
| Tỷ lệ finding có evidence và retest | Đo verification |
| Số asset ngoài inventory | Đo discovery gap |
| Tỷ lệ change có impact analysis | Đo change control |

Mỗi metric cần mẫu số, source, owner và cadence. Baseline nhiều trường nhưng không có source/evidence không phải baseline đáng tin.

## 34. Ví dụ thực hành: baseline cho API platform production

Một API platform có gateway, backend service, database, message broker, CI/CD pipeline và cloud IAM. Baseline ban đầu chỉ ghi hostname gateway và database. Sau review, nhóm phát hiện service account, broker consumer, deployment role, backend hop và retry queue chưa được ghi.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Backend service không có owner | Không ai review exposure | Bổ sung owner và purpose |
| Deployment role có quyền đọc Secret | Pipeline compromise có thể lấy credential | Tách deploy permission |
| Backend hop plaintext | Data flow không đúng baseline | Bật TLS re-encryption |
| Retry queue không inventory | Payload nhạy cảm tồn tại ngoài retention chính | Thêm DLQ/retention policy |
| Drift không gắn change record | Không phân biệt change hợp lệ | Gắn event với change workflow |

Nhóm lập baseline version mới, gắn owner cho từng asset, ghi identity và data flow, thu hẹp deploy role, mã hóa backend hop và thêm monitoring cho retry/DLQ. Snapshot được phê duyệt và dùng làm reference cho drift detection. Retest xác nhận observed state khớp desired state trong scope.

Ví dụ cho thấy baseline cần bao gồm các thành phần trung gian và quyền điều khiển, không chỉ các endpoint chính.

## 35. Sai lầm thường gặp

- **Coi baseline là inventory tĩnh:** không phát hiện drift và thay đổi.
- **Chỉ lưu desired state:** không biết runtime thực tế khác gì.
- **Không có source of truth:** dữ liệu mâu thuẫn và khó xác minh.
- **Không version baseline:** mất lịch sử trước/sau change.
- **Gộp mọi environment:** che giấu trust boundary và policy khác nhau.
- **Không có owner:** không ai chịu trách nhiệm xác nhận.
- **Exception không expiry:** deviation trở thành vĩnh viễn.
- **Tự động revert mọi drift:** có thể gây outage hoặc che dấu compromise.
- **Không lưu evidence:** không thể tái kiểm tra.
- **Chỉ baselining public endpoint:** bỏ qua internal/control plane.
- **Không gắn baseline với change workflow:** snapshot nhanh lỗi thời.
- **Coi coverage cao là an toàn:** bỏ qua chất lượng và control effectiveness.

## 36. Checklist quản lý attack surface baseline

- [ ] Scope, environment, trust boundary và crown jewel được xác định.
- [ ] Asset inventory có unique ID, owner, purpose và lifecycle.
- [ ] External/internal exposure và entry point được ghi.
- [ ] Identity, role, effective access và external trust được inventory.
- [ ] Network, route, firewall và management access được ghi.
- [ ] Data flow, classification, retention và trust boundary được mô tả.
- [ ] Certificate, key reference và encryption policy có lifecycle.
- [ ] Repository, pipeline, artifact và dependency được đưa vào baseline.
- [ ] Logging, monitoring, backup và recovery được xác minh.
- [ ] Source of truth, timestamp và confidence được lưu.
- [ ] Baseline có version, approval, evidence và next review date.
- [ ] Desired state và observed state được phân biệt.
- [ ] Change trigger và impact analysis được tích hợp.
- [ ] Drift được phân loại và xử lý theo owner.
- [ ] Exception có approver, compensating control và expiry.
- [ ] Legacy/unmanaged asset có owner và replacement plan.
- [ ] Continuous discovery và reconciliation có cadence.
- [ ] Kiểm thử baseline có scope và không tự ý sửa production.
- [ ] Incident response dùng snapshot đã xác minh.
- [ ] Metrics có source, mẫu số, owner và chu kỳ.

Attack surface baseline tạo trạng thái tham chiếu có thể kiểm chứng cho tài sản, exposure, identity, data flow và kiểm soát bảo mật. Khi baseline được version hóa, gắn owner, evidence và change lifecycle, tổ chức có thể nhận biết drift, đánh giá impact trước thay đổi, điều tra incident và giữ bề mặt tấn công trong trạng thái đã được review thay vì dựa vào một snapshot lỗi thời.
